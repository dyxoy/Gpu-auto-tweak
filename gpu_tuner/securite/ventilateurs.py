"""La courbe des ventilateurs, côté logiciel (SPEC.md §12 bis) : lancer et arrêter le programme qui la suit, s'en
écarter pendant une recherche, et rendre les ventilateurs à la carte.

NVIDIA n'a pas de courbe : NVML impose une vitesse FIXE, et prévient que c'est alors au logiciel de surveiller la
température. Il faut donc un programme qui tourne en permanence : `gpu-tuner-ventilateurs.exe`, écrit en Rust pour ne presque
rien consommer (dossier `ventilateurs/`). Il a deux rôles, le conducteur, qui suit la courbe, et son gardien, qui rend les
ventilateurs à la carte si le conducteur disparaît ou se fige.

Pendant une recherche ou les tests des ventilateurs, le conducteur s'efface (`Effacement`) : les mesures se font avec
des ventilateurs dont personne d'autre ne s'occupe. Il reprend tout seul ensuite, même si la recherche a planté.

Avant chaque test de performance d'une recherche, la carte est refroidie ventilateurs à fond (`Soufflerie`).

Dossier : celui de la vraie carte (`materiel`). Statut : testé avec une imitation de NVML. À tester sur le PC.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import config
from ..fichiers import ecrire_atomique, lire_json
from ..langue import tr
from ..systeme import tache_demarrage
from ..systeme.verrou import Verrou, occupe
from ..ventilation import Choix, lire_choix, noter_choix
from . import surveillant as sv
from .garde import GardeVentilateurs

VERROU_CONDUITE = "verrou_ventilateurs"  # tenu par le conducteur tant qu'il tourne
VERROU_EFFACEMENT = "verrou_ventilateurs_pause"  # tenu par une recherche ou des tests : le conducteur s'efface
FICHIER_ARRET = "ventilateurs_arret"  # « arrête-toi » : désinstallation, mise à jour du logiciel
FICHIER_MOTIF = "ventilateurs_motif.json"  # pourquoi le conducteur s'est arrêté de lui-même
# Ce que se disent le gardien et celui qui règle les ventilateurs (ventilateurs/src/gardien.rs).
PRET, VIVANT, INTERVENU, FIN = b"P", b".", b"!", b"F"
SANS_REPONSE_MAX = 10  # autant de signes de vie sans réponse : le gardien est figé

AUTRE_LOGICIEL, SANS_GARDIEN, NON_REGLABLES = "autre_logiciel", "sans_gardien", "non_reglables"
AUTRE_CARTE = "autre_carte"


def programme() -> Path:
    """Installé à côté du logiciel. En développement : `cargo build --release` dans `ventilateurs/`."""
    nom = "gpu-tuner-ventilateurs.exe" if os.name == "nt" else "gpu-tuner-ventilateurs"
    if getattr(sys, "frozen", False):
        return Path(sys.executable).with_name(nom)
    return Path(__file__).resolve().parents[2] / "ventilateurs" / "target" / "release" / nom


def commande(role: str, *arguments: str) -> list[str]:
    return [str(programme()), role, *arguments]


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
class GardienPerdu(Exception):
    """Le gardien n'a pas démarré, a disparu, ou est intervenu : plus aucune vitesse ne doit être imposée."""


class LienGardien:
    """Côté des tests des ventilateurs, qui imposent eux aussi des vitesses : le gardien lancé, et ce qu'il dit. Un octet à
    la fois, par son entrée et sa sortie : si ce programme-ci disparaît, Windows ferme les tuyaux et le gardien le sait."""

    def __init__(self, index: int, delai: float = config.SURVEILLANT_DELAI_S, attente_s: float = 15.0,
                 arret_s: float = 10.0) -> None:
        self.index, self.delai, self.attente_s, self.arret_s = index, delai, attente_s, arret_s
        self.processus: subprocess.Popen[bytes] | None = None
        self._dernier = float("-inf")
        self._sans_reponse = 0
        self._pret = threading.Event()
        self._perdu: str | None = None

    def commande(self) -> list[str]:
        return commande("garder", "--index", str(self.index), "--delai", str(self.delai))

    def demarrer(self) -> None:
        """Ne rend la main que quand le gardien veille pour de vrai."""
        sans_fenetre = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self.processus = subprocess.Popen(self.commande(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                              stderr=subprocess.DEVNULL, bufsize=0, creationflags=sans_fenetre)
        except OSError as e:
            raise GardienPerdu("gardien absent") from e
        threading.Thread(target=self._ecouter, args=(self.processus.stdout,), name="gpu-tuner-gardien",
                         daemon=True).start()
        if not self._pret.wait(self.attente_s) or self._perdu:
            self._arreter(0.0)
            raise GardienPerdu("gardien absent")

    def _ecouter(self, sortie: Any) -> None:
        with sortie, contextlib.suppress(OSError):
            while octet := sortie.read(1):
                self._sans_reponse = 0
                if octet == PRET:
                    self._pret.set()
                elif octet == INTERVENU:
                    self._perdu = "gardien intervenu"
        self._perdu = self._perdu or "gardien disparu"
        self._pret.set()

    def battement(self) -> None:
        maintenant = time.monotonic()
        if maintenant - self._dernier < 0.5:
            return
        self._dernier = maintenant
        if self._perdu or self._sans_reponse >= SANS_REPONSE_MAX:
            raise GardienPerdu(self._perdu or "gardien figé")
        self._sans_reponse += 1
        self._dire(VIVANT)

    def _dire(self, octet: bytes) -> None:
        assert self.processus is not None and self.processus.stdin is not None
        try:
            self.processus.stdin.write(octet)
        except OSError as e:
            raise GardienPerdu("gardien disparu") from e

    def terminer(self, rendus: bool) -> None:
        """``rendus`` : la carte s'occupe de nouveau de ses ventilateurs. Sinon, le gardien les rend, et insiste."""
        if rendus:
            with contextlib.suppress(GardienPerdu):
                self._dire(FIN)
        self._arreter(self.arret_s if rendus else None)

    def _arreter(self, attente_s: float | None) -> None:
        if self.processus is None:
            return
        with contextlib.suppress(OSError):
            self.processus.stdin.close()  # type: ignore[union-attr]
        if attente_s is None:
            return
        try:
            self.processus.wait(attente_s)
        except subprocess.TimeoutExpired:
            self.processus.kill()
            self.processus.wait()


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


# ---------------------------------------------------------------- refroidir la carte entre deux tests d'une recherche
# Pourquoi les ventilateurs n'ont pas soufflé (`Soufflerie.raison`), écrit dans le journal et montré dans le rapport.
FIXES, AILLEURS, REFUSES, SANS_PROGRAMME = "fixes", "autre_logiciel", "refuses", "sans_gardien"


class Soufflerie:
    """Les ventilateurs à fond, le temps de refroidir la carte, puis rendus. Jamais un échec : la carte refroidit alors toute
    seule, un peu moins vite. `veilleur` lance le gardien, prêt AVANT l'écriture (None : simulation)."""

    def __init__(self, pilote: Any, veilleur: Callable[[], Any] | None = None) -> None:
        self.pilote, self.veilleur = pilote, veilleur
        self.garde = GardeVentilateurs(pilote)
        self.lien: Any = None
        self.a_rendre = False
        self.raison = ""

    def commencer(self, pendant: Callable[[Callable[[], Any]], Any] = lambda action: action()) -> bool:
        """`pendant` : lance une action lente sans couper le signal de vie. Faux : ventilateurs pas touchés (non réglables,
        ou réglés par un autre logiciel)."""
        if self.a_rendre:  # la carte ne répondait pas la dernière fois
            self.finir()
        v = None
        with contextlib.suppress(Exception):  # carte muette : le moteur le voit en lisant sa température
            v = self.pilote.ventilateurs()
        self.raison = REFUSES if self.a_rendre else FIXES if v is None else AILLEURS if v.manuel is not False else ""
        if self.raison or v is None:
            return False
        if self.veilleur is not None:
            try:
                self.lien = pendant(self.veilleur)
            except (GardienPerdu, OSError):
                self.raison = SANS_PROGRAMME
                return False
        self.a_rendre = True
        try:
            self.garde.regler(v.maxi)
        except Exception:  # noqa: BLE001 - refus, ou pilote qui redémarre
            self.raison = REFUSES
            self.finir()
            return False
        return True

    def battement(self) -> None:
        if self.lien is not None:
            try:
                self.lien.battement()
            except GardienPerdu:  # plus personne ne veille : ventilateurs rendus tout de suite
                self.raison = SANS_PROGRAMME
                self.finir()

    def finir(self) -> None:
        if self.a_rendre:
            self.a_rendre = not self.garde.automatique()
        lien, self.lien = self.lien, None
        if lien is not None:
            lien.terminer(not self.a_rendre)  # pas rendus : le gardien insiste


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
        lanceur(commande("conduire", "--dossier", str(dossier)))
    except OSError:
        return False
    return True


def relancer_ancienne_tache(dossier: Path) -> int:
    """`gpu-tuner-surveillant.exe --ventilateurs lancer` : la commande notée au démarrage de Windows par la démo 23. Lance
    le programme d'aujourd'hui, et le note à sa place."""
    tache_demarrage.creer_tache_ventilateurs(commande("lancer", "--dossier", str(dossier)))
    return 0 if lancer(dossier) else 1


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
    ecrire_atomique(dossier / FICHIER_ARRET, "1")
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
    elif raison := tache_demarrage.creer_tache_ventilateurs(commande("lancer", "--dossier", str(dossier)), taches):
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
