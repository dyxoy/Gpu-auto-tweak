"""Programmes qui font suivre la courbe aux ventilateurs (SPEC.md §12 bis).

NVIDIA n'a pas de courbe : NVML impose une vitesse FIXE, et prévient que c'est alors au logiciel de surveiller la
température. Il faut donc un programme qui tourne en permanence, et tout ce qui peut lui arriver doit rendre les
ventilateurs à la carte :

- le **conducteur** (un seul par PC) lit la température chaque seconde et applique la courbe, par la garde. Au moindre
  doute (température illisible, carte muette, courbe abîmée), il rend les ventilateurs à la carte ;
- le **gardien**, un second programme lancé AVANT la première écriture, rend les ventilateurs à la carte si celui qui
  les règle disparaît, se fige, ou les laisse trop lents alors que la carte est très chaude.

Un redémarrage du PC suffit aussi : le pilote NVIDIA oublie la vitesse imposée.

Pendant une recherche ou les tests des ventilateurs, le conducteur s'efface (`Effacement`) : les mesures se font avec
des ventilateurs dont personne d'autre ne s'occupe. Il reprend tout seul ensuite, même si la recherche a planté.

Dossier : celui de la vraie carte (`materiel`). Exécutable : `gpu-tuner-surveillant.exe --ventilateurs ROLE`, sans
fenêtre. Statut : testé avec une imitation de NVML. À tester sur le PC.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import config, langue
from ..fichiers import ecrire_json, lire_json
from ..langue import tr
from ..systeme import tache_demarrage
from ..systeme.verrou import Verrou, occupe
from ..ventilation import PLEIN_C, Choix, Regulateur, lire_choix, noter_choix
from . import surveillant as sv
from .garde import VITESSE_MIN, GardeVentilateurs

VERROU_CONDUITE = "verrou_ventilateurs"  # tenu par le conducteur tant qu'il tourne
VERROU_EFFACEMENT = "verrou_ventilateurs_pause"  # tenu par une recherche ou des tests : le conducteur s'efface
FICHIER_ARRET = "ventilateurs_arret"  # « arrête-toi » : désinstallation, mise à jour du logiciel
FICHIER_MOTIF = "ventilateurs_motif.json"  # pourquoi le conducteur s'est arrêté de lui-même
TOUR_S = 1.0
ECART_REGLE = 5  # % : au-delà, la vitesse visée par la carte n'est plus la nôtre (un autre logiciel la règle)
CONFLITS_MAX = 5  # en une minute : on laisse la place
ERREURS_MAX = 3  # lectures ratées de suite avant de rendre les ventilateurs
ROUVRIR_S = 5.0  # carte muette (pilote qui redémarre, mise à jour) : on la rouvre
GARDIENS_MAX = 3  # gardien perdu autant de fois en une heure : on s'arrête
TROP_LENT_S = 5.0  # carte très chaude et ventilateurs lents : délai avant que le gardien intervienne
CHAUD_C = 70  # à l'arrêt complet au-dessus : anormal

AUTRE_LOGICIEL, SANS_GARDIEN, NON_REGLABLES = "autre_logiciel", "sans_gardien", "non_reglables"
AUTRE_CARTE = "autre_carte"


def commande(role: str, dossier: Path, *arguments: str) -> list[str]:
    args = ["--ventilateurs", role, "--dossier", str(dossier), *arguments]
    if getattr(sys, "frozen", False):
        nom = "gpu-tuner-surveillant.exe" if os.name == "nt" else "gpu-tuner-surveillant"
        return [str(Path(sys.executable).with_name(nom)), *args]
    return [sys.executable, "-m", "gpu_tuner.securite.surveillant", *args]


def rendre(dossier: Path, essais: int = sv.ESSAIS_RESTAURATION) -> bool:
    """Rend les ventilateurs à la carte. Insiste : un pilote qui redémarre refuse tout pendant quelques secondes."""
    for n in range(essais):
        if n:
            time.sleep(sv.PAUSE_RESTAURATION_S)
        with contextlib.suppress(Exception):
            pilote = sv.ouvrir_pilote(dossier)
            if pilote is None or GardeVentilateurs(pilote).automatique():
                return True
        sv.fermer_pilote()  # connexion rouverte à la tentative suivante
    return False


# ---------------------------------------------------------------- gardien
def trop_lents(dossier: Path) -> bool:
    """Carte très chaude, et ventilateurs que quelqu'un impose trop lents."""
    try:
        pilote = sv.ouvrir_pilote(dossier)
        v = None if pilote is None else pilote.ventilateurs()
        if pilote is None or v is None or not v.manuel or v.demandee is None:
            return False
        t = pilote.capteurs(0.0).temp_gpu
    except Exception:  # noqa: BLE001 - carte muette : le conducteur, lui aussi, le verra
        return False
    if t is None:
        return False
    return t >= PLEIN_C + 2 and v.demandee < v.maxi - 2 * ECART_REGLE or t >= CHAUD_C and v.demandee == 0


def garder(dossier: Path, pid: int, delai: float = config.SURVEILLANT_DELAI_S, intervalle: float = 0.5,
           vivant: Callable[[int], bool] = sv.processus_vivant) -> str:
    """Veille sur le processus ``pid`` jusqu'à sa fin normale ou sa disparition. Renvoie ce qui s'est passé."""
    sv._ecrire_atomique(dossier / sv.FICHIER_PRET, str(os.getpid()))
    signal = sv.Silence(dossier / sv.FICHIER_SIGNAL, delai)
    lents_depuis: float | None = None
    while True:
        if (dossier / sv.FICHIER_FIN).exists():
            return "fin normale"
        if not vivant(pid):
            for _ in range(sv.INSISTER_SEUL):
                if rendre(dossier):
                    break
            return "processus disparu"
        muet = signal.tour()
        if muet > delai:
            sv._ecrire_atomique(dossier / sv.FICHIER_ALERTE, "figé")
            rendre(dossier)
            signal.repartir()
        maintenant = time.monotonic()
        if not trop_lents(dossier):
            lents_depuis = None
        elif lents_depuis is None:
            lents_depuis = maintenant
        elif maintenant - lents_depuis >= TROP_LENT_S:
            sv._ecrire_atomique(dossier / sv.FICHIER_ALERTE, "trop lents")
            rendre(dossier)
            lents_depuis = None
        time.sleep(intervalle)


class GardienPerdu(Exception):
    """Le gardien n'a pas démarré, a disparu, ou est intervenu : plus aucune vitesse ne doit être imposée."""


class LienGardien(sv.LienSurveillant):
    """Côté de celui qui règle les ventilateurs. Les fichiers d'échange sont dans un sous-dossier par ``role``."""

    def __init__(self, dossier: Path, role: str, index: int, **options: Any) -> None:
        sous_dossier = dossier / f"gardien_{role}"
        sous_dossier.mkdir(parents=True, exist_ok=True)
        super().__init__(sous_dossier, **options)
        sv.ecrire_materiel(sous_dossier, "nvidia", index)

    def commande(self) -> list[str]:
        return commande("garder", self.dossier, "--pid", str(os.getpid()), "--delai", str(self.delai))

    def demarrer(self) -> None:
        try:
            super().demarrer()
        except (sv.SurveillantAbsent, OSError) as e:
            raise GardienPerdu("gardien absent") from e

    def battement(self) -> None:
        maintenant = time.monotonic()
        if maintenant - self._dernier < 0.5:
            return
        self._dernier = maintenant
        if (self.dossier / sv.FICHIER_ALERTE).exists():
            raise GardienPerdu("gardien intervenu")
        if self.processus is not None and self.processus.poll() is not None:
            raise GardienPerdu("gardien disparu")
        sv.ecrire_signal(self.dossier)


# ---------------------------------------------------------------- s'effacer pendant une recherche ou des tests
class Effacement:
    """Tenu pendant une recherche ou les tests des ventilateurs. Disparaît avec le processus, même tué."""

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier
        self.verrou = Verrou(dossier, VERROU_EFFACEMENT)

    def commencer(self, attente_s: float = 5.0) -> bool:
        """Le conducteur touche ce verrou un instant à chaque tour : on insiste."""
        fin = time.monotonic() + attente_s
        while not self.verrou.prendre():
            if time.monotonic() > fin:
                return False
            time.sleep(0.05)
        return True

    def attendre_automatique(self, pilote: Any, attente_s: float = 8.0) -> bool:
        """Attend que le conducteur ait rendu les ventilateurs. S'il ne le fait pas (disparu), on les rend nous-mêmes."""
        if not lire_choix(self.dossier).actif:
            return True  # Gpu-auto-tweak ne règle rien : un autre logiciel s'en occupe peut-être, on n'y touche pas
        fin = time.monotonic() + attente_s
        while occupe(self.dossier, VERROU_CONDUITE) and time.monotonic() < fin:
            with contextlib.suppress(Exception):
                v = pilote.ventilateurs()
                if v is None or v.manuel is False:
                    return True
            time.sleep(0.1)
        return GardeVentilateurs(pilote).automatique()

    def finir(self) -> None:
        self.verrou.rendre()


# ---------------------------------------------------------------- conducteur
class Conducteur:
    """Un tour par seconde : température → vitesse voulue → écriture, seulement si elle change."""

    def __init__(self, dossier: Path, choix: Choix, nouveau_lien: Callable[[int], Any] | None = None) -> None:
        self.dossier = dossier
        self.choix = choix
        self._nouveau_lien = nouveau_lien or (lambda index: LienGardien(dossier, "conduite", index))
        self.lien: Any = None
        self.gardiens: list[float] = []
        self.regulateur: Regulateur | None = None
        self.ecrite: int | None = None  # vitesse imposée en ce moment ; None : la carte s'en occupe
        self.rendus = False  # vrai si la carte a confirmé qu'elle s'en occupe
        self.erreurs = 0
        self.conflits: list[float] = []
        self.arret: str | None = None  # motif de l'arrêt définitif
        self._rouvrir_a = 0.0
        self._reconnue = False  # la courbe a été choisie pour cette carte-là

    def suivre(self, choix: Choix) -> None:
        if choix.courbe != self.choix.courbe:
            self.regulateur = None
        self.choix = choix

    # ------------------------------------------------------------------ un tour
    def tour(self, maintenant: float) -> None:
        if self.lien is not None:
            try:
                self.lien.battement()
            except (GardienPerdu, OSError):
                self.rendre()
                self._gardien_perdu(maintenant)
        if maintenant < self._rouvrir_a:
            return
        if occupe(self.dossier, VERROU_EFFACEMENT):
            self.rendre()
            return
        try:
            self._regler(maintenant)
            self.erreurs = 0
        except GardienPerdu:  # il n'a pas démarré : rien n'a été écrit
            self._gardien_perdu(maintenant)
            self._rouvrir_a = maintenant + ROUVRIR_S
        except Exception:  # noqa: BLE001 - carte muette, écriture refusée…
            self.erreurs += 1
            if self.erreurs >= ERREURS_MAX or self.ecrite is None:
                self.rendre()
                sv.fermer_pilote()
                self._reconnue = False
                self._rouvrir_a = maintenant + ROUVRIR_S

    def _regler(self, maintenant: float) -> None:
        pilote = sv.ouvrir_pilote(self.dossier)
        v = None if pilote is None else pilote.ventilateurs()
        if pilote is None or v is None:
            self.arret = NON_REGLABLES
            return
        if not self._reconnue:
            if self.choix.carte and pilote.identifier().carte() != self.choix.carte:
                self.arret = AUTRE_CARTE
                return
            self._reconnue = True
        t = pilote.capteurs(maintenant).temp_gpu
        if t is None or t < config.TEMP_PLAUSIBLE_MIN:
            raise ValueError("température illisible")
        if self.choix.courbe is None:
            self.rendre()
            return
        if self.regulateur is None:
            self.regulateur = Regulateur(self.choix.courbe, max(v.mini, VITESSE_MIN))
        voulue = self.regulateur.consigne(t, maintenant)
        if voulue is None:
            if v.mini > 0:  # seule la carte sait arrêter ses ventilateurs
                self.rendre()
                return
            voulue = 0
        voulue = min(voulue, v.maxi)
        if self.ecrite is not None and self._autre_logiciel(v, maintenant):
            return
        if voulue == self.ecrite and v.manuel is not False:
            return
        if self.lien is None:  # le gardien d'abord : jamais une vitesse imposée sans lui
            lien = self._nouveau_lien(_index(self.dossier))
            lien.demarrer()
            self.lien = lien
        self.rendus = False
        garde = GardeVentilateurs(pilote)
        garde.regler(voulue)
        self.ecrite = voulue

    def _autre_logiciel(self, v: Any, maintenant: float) -> bool:
        """La carte ne suit plus notre vitesse : un autre logiciel règle aussi ses ventilateurs (ou la carte a été
        réinitialisée). Quelques fois de suite : on lui laisse la place, sinon les deux se battraient sans fin."""
        if v.manuel is not False and (v.demandee is None or abs(v.demandee - (self.ecrite or 0)) <= ECART_REGLE):
            return False
        self.conflits = [c for c in self.conflits if maintenant - c < 60.0] + [maintenant]
        self.ecrite = None  # à réécrire
        if len(self.conflits) < CONFLITS_MAX:
            return False
        self.arret = AUTRE_LOGICIEL
        return True

    # ------------------------------------------------------------------ rendre les ventilateurs
    def rendre(self) -> bool:
        """À la carte. Déjà fait : rien n'est réécrit."""
        if self.rendus:
            return True
        with contextlib.suppress(Exception):
            pilote = sv.ouvrir_pilote(self.dossier)
            self.rendus = pilote is None or GardeVentilateurs(pilote).automatique()
        if self.rendus:
            self.ecrite = None
        return self.rendus

    def _gardien_perdu(self, maintenant: float) -> None:
        lien, self.lien = self.lien, None
        if lien is not None:
            with contextlib.suppress(Exception):
                lien.terminer(self.rendus)
        self.gardiens = [g for g in self.gardiens if maintenant - g < 3600.0] + [maintenant]
        if len(self.gardiens) >= GARDIENS_MAX:
            self.arret = SANS_GARDIEN

    def finir(self) -> bool:
        """Dernière chose faite. Si la carte refuse, le gardien reste et insiste après nous."""
        rendus = self.arret == NON_REGLABLES or self.rendre() or rendre(self.dossier)
        if self.lien is not None:
            with contextlib.suppress(Exception):
                self.lien.terminer(rendus)
        return rendus


def _index(dossier: Path) -> int:
    d = lire_json(dossier / sv.FICHIER_MATERIEL) or {}
    index = d.get("index")
    return index if type(index) is int else 0


def conduire(dossier: Path, tour_s: float = TOUR_S, fin: threading.Event | None = None,
             conducteur: Callable[[Path, Choix], Conducteur] = Conducteur) -> str:
    """Suit la courbe choisie jusqu'à ce qu'elle soit retirée, ou qu'on lui demande de s'arrêter."""
    fin = fin or threading.Event()
    cle = Verrou(dossier, VERROU_CONDUITE)
    if not _insister(cle):
        return "déjà lancé"
    try:
        choix = lire_choix(dossier)
        c = conducteur(dossier, choix)
        try:
            while True:
                if fin.is_set() or (dossier / FICHIER_ARRET).exists():
                    return "arrêt demandé"
                choix = lire_choix(dossier)
                if not choix.actif:
                    return "automatique"
                c.suivre(choix)
                c.tour(time.monotonic())
                if c.arret is not None:
                    with contextlib.suppress(OSError):
                        ecrire_json(dossier / FICHIER_MOTIF, {"motif": c.arret})
                    return c.arret
                fin.wait(tour_s)
        finally:
            c.finir()
            sv.fermer_pilote()
    finally:
        cle.rendre()


def _insister(cle: Verrou, attente_s: float = 1.0) -> bool:
    """La fenêtre touche ce verrou un instant pour savoir si le conducteur tourne."""
    fin = time.monotonic() + attente_s
    while not cle.prendre():
        if time.monotonic() > fin:
            return False
        time.sleep(0.05)
    return True


# ---------------------------------------------------------------- depuis la fenêtre et la ligne de commande
Lanceur = Callable[[list[str]], Any]


def lancer_detache(arguments: list[str]) -> Any:
    """Programme qui reste après la fermeture de la fenêtre."""
    detache = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=detache, close_fds=True)


def en_marche(dossier: Path) -> bool:
    return occupe(dossier, VERROU_CONDUITE)


def motif_arret(dossier: Path) -> str | None:
    m = (lire_json(dossier / FICHIER_MOTIF) or {}).get("motif")
    return m if m in (AUTRE_LOGICIEL, SANS_GARDIEN, NON_REGLABLES, AUTRE_CARTE) else None


def lancer(dossier: Path, lanceur: Lanceur = lancer_detache) -> bool:
    """Lance le conducteur s'il y a une courbe à suivre et qu'il ne tourne pas déjà. Faux : Windows a refusé."""
    if not lire_choix(dossier).actif or en_marche(dossier):
        return True
    for f in (FICHIER_ARRET, FICHIER_MOTIF):
        (dossier / f).unlink(missing_ok=True)
    try:
        lanceur(commande("conduire", dossier))
    except OSError:
        return False
    return True


def attendre_arret(dossier: Path, attente_s: float = 20.0) -> bool:
    """Vrai si plus aucun conducteur ne tourne."""
    fin = time.monotonic() + attente_s
    while en_marche(dossier):
        if time.monotonic() > fin:
            return False
        time.sleep(0.1)
    return True


def arreter(dossier: Path, attente_s: float = 20.0) -> bool:
    """Arrête le conducteur sans oublier le choix de l'utilisateur (mise à jour du logiciel)."""
    if not dossier.is_dir() or not en_marche(dossier):
        return True
    sv._ecrire_atomique(dossier / FICHIER_ARRET, "1")
    try:
        return attendre_arret(dossier, attente_s)
    finally:
        with contextlib.suppress(OSError):
            (dossier / FICHIER_ARRET).unlink(missing_ok=True)


def choisir(dossier: Path, choix: Choix, taches: tache_demarrage.Executer, lanceur: Lanceur = lancer_detache) -> str:
    """Le choix de l'utilisateur, fait et noté. Renvoie « » ou ce qui n'a pas marché (déjà dit simplement)."""
    noter_choix(dossier, choix)
    if not choix.actif:
        tache_demarrage.supprimer_tache_ventilateurs(taches)
        with contextlib.suppress(OSError):
            (dossier / FICHIER_MOTIF).unlink(missing_ok=True)
        if attendre_arret(dossier) and rendre(dossier):  # encore une fois : il a pu disparaître sans le faire
            return ""
        return tr("Les ventilateurs n'ont pas pu être rendus à la carte. Redémarrez le PC : elle s'en occupera de "
                  "nouveau elle-même.")
    if not lancer(dossier, lanceur):
        return tr("Windows n'a pas voulu lancer le réglage des ventilateurs : la carte s'en occupe elle-même.")
    if not choix.au_demarrage:
        tache_demarrage.supprimer_tache_ventilateurs(taches)
    elif raison := tache_demarrage.creer_tache_ventilateurs(commande("lancer", dossier), taches):
        return tr("La courbe est suivie, mais elle ne sera pas remise au démarrage de Windows ({raison}).",
                  raison=raison)
    return ""


def texte_motif(motif: str | None) -> str:
    """Pourquoi la courbe n'est plus suivie, pour l'utilisateur."""
    if motif == AUTRE_LOGICIEL:
        return tr("Un autre logiciel règle aussi les ventilateurs : Gpu-auto-tweak lui a laissé la place. Fermez-le, "
                  "puis choisissez de nouveau votre courbe.")
    if motif == AUTRE_CARTE:
        return tr("La carte graphique a changé : elle s'occupe elle-même de ses ventilateurs. Choisissez de nouveau "
                  "votre courbe.")
    if motif == NON_REGLABLES:
        return tr("Cette carte ne laisse pas régler ses ventilateurs : elle s'en occupe elle-même.")
    return tr("Le réglage des ventilateurs s'est arrêté : la carte s'en occupe de nouveau elle-même. Choisissez de "
              "nouveau votre courbe pour le relancer.")


# ---------------------------------------------------------------- exécutable
def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Ventilateurs Gpu-auto-tweak")
    p.add_argument("--ventilateurs", choices=("lancer", "conduire", "garder"), required=True)
    p.add_argument("--dossier", required=True)
    p.add_argument("--pid", type=int, default=0)
    p.add_argument("--delai", type=float, default=config.SURVEILLANT_DELAI_S)
    a = p.parse_args(argv)
    dossier = Path(a.dossier)
    if a.ventilateurs == "garder":
        garder(dossier, a.pid, a.delai)
        return 0
    if a.ventilateurs == "lancer":  # tâche de démarrage : elle finit tout de suite, le conducteur reste
        return 0 if lancer(dossier) else 1
    from ..systeme.windows import FinDeSession, priorite_normale

    langue.activer(base=dossier.parent)
    priorite_normale()  # une tâche planifiée tourne en priorité basse
    fin = threading.Event()
    with FinDeSession(fin) as session:
        conduire(dossier, fin=fin)
        session.pret_a_finir()
    return 0

