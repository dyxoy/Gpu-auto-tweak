"""Recherche sur la VRAIE carte, NVIDIA ou AMD (étapes B6 et B8 de SPEC.md), lancée par l'utilisateur seulement.

Même moteur, même garde et même journal que la simulation. Ce qui change :
- le pilote : `materiel/ouverture.py` choisit la carte et l'ouvre. NVIDIA : NVML (`PiloteNvml`, sa propre connexion),
  tension par NVAPI en lecture si une seule carte. AMD : ADLX (`PiloteAdlx`) ;
- les outils : FurMark 2, Blender Benchmark et memtest_vulkan par leurs adaptateurs (B3, confirmés à la
  partie 5), chemins donnés par le script de la partie 6 ;
- Windows : `SystemeWindows` (B4) ; temps réel ; capteurs relevés au moins chaque seconde ;
- le surveillant ouvre lui aussi la vraie carte (`materiel.json`) pour remettre l'origine si Gpu-auto-tweak se fige
  ou disparaît ;
- un dossier à part (`…\\gpu-tuner\\materiel`) : jamais mélangé avec une simulation.

Blender est préparé AVANT le lancement du surveillant (téléchargements : aucun signal de vie pendant ce temps).
Statut : testé avec une carte simulée derrière les imitations de NVML et d'ADLX. NVIDIA : essayé sur une RTX 5070.
AMD : jamais sur une vraie carte, à tester sur le PC.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import config, resultats
from ..config import Options
from ..fichiers import ecrire_json, lire_json
from ..horloge import Horloge, HorlogeReelle
from ..installation.reseau import ARRET
from ..journal import Journal, lire_journal
from ..langue import OUI, a_traduire, suite, tr, trt
from ..materiel import ouverture
from ..materiel.choix import ChoixImpossible
from ..materiel.point_chaud import PAWNIO_ABSENT
from ..modeles import Duree, Marque, Mode, Reglage
from ..moteur import DISQUE_PLEIN, ArretRecherche, Session
from ..outils.essai_outils import Commande, commande_reelle, preparer_blender
from ..outils.fenetres import sur_ecran
from ..outils.processus import Lanceur, Temps, lancer_reel
from ..outils.reels import CheminsOutils, banc_reel
from ..rapport.rapport import ecrire as ecrire_rapport
from ..rapport.rapport import resume_console, statut_court
from ..securite.garde import GardePuissance
from ..securite.surveillant import LienSurveillant, SurveillantAbsent, ecrire_materiel, restaurer
from ..securite.ventilateurs import Effacement, GardienPerdu, LienGardien, Soufflerie
from ..securite.ventilateurs_amd import EssaisEnCours, remettre_courbe, retirer_essais
from ..systeme import communaute, extinction, navigateurs, puces_integrees, reprise_auto, verrou
from ..systeme import options as options_gardees
from ..systeme.base import Systeme
from ..systeme.ecrans import Ecran
from ..systeme.ecrans import choisi as ecran_choisi
from ..systeme.ecrans import lire as lire_ecrans
from ..systeme.ecrans import voulu as ecran_voulu
from ..systeme.pawnio import pawnio_du_pc
from ..systeme.windows import priorite_normale

SOUS_DOSSIER = "materiel"
ARRETE_AVANT = a_traduire("Arrêté avant de commencer : rien n'a été modifié sur la carte.")


@dataclass
class Materiel:
    """Ce qui touche au vrai PC (remplacé par des imitations dans les tests)."""

    nvml: Any = None  # module pynvml ; None une fois ouvert : absent
    adlx: Any = None  # module ADLX (cartes AMD), de même
    systeme: Systeme | None = None
    lanceur: Lanceur = lancer_reel
    ecrans: Callable[[], list[Ecran]] = lire_ecrans  # où montrer les fenêtres des tests (onglet « Options »)
    temps: Temps = field(default_factory=Temps)
    commande: Commande = commande_reelle
    horloge: Horloge = field(default_factory=HorlogeReelle)
    tension: Callable[[int], Callable[[], float] | None] | None = None  # nb de cartes → lecture NVAPI
    points_chauds: Any = None  # point le plus chaud des cartes NVIDIA (`materiel/point_chaud.py`)
    pawnio: Any = None  # classe `systeme/pawnio.py:Pawnio` : pilote posé le temps d'une recherche (RTX 50)
    taches: reprise_auto.Executer = reprise_auto.executer_reel  # schtasks (reprise après un plantage)
    ouvrir_fichier: Callable[[Path], None] | None = None  # Bloc-notes à la fin d'une reprise automatique
    eteindre: extinction.Eteindre = extinction.eteindre  # reprise automatique, si la case était cochée
    # Partages de GitHub, d'où partent les essais (None : la recherche part de zéro).
    communaute: Callable[[], tuple[bool, list[communaute.Partage]]] | None = None
    # Écran pour débutants : étapes affichées, session (pause, arrêt) et résultat de la recherche.
    observateur: Callable[[str, Any], None] | None = None
    sur_session: Callable[[Any], None] | None = None
    resultat: Any = None
    motif: str = ""  # pourquoi la recherche n'a pas pu démarrer (affiché par l'écran pour débutants)
    signe: int | None = None  # compte les signes de vie du moteur ; None : il ne tourne pas

    def refuser(self, texte: str) -> None:
        self.motif = texte.strip()
        print(f"\n{self.motif}")

    def ouvrir(self) -> None:
        if self.nvml is None and self.adlx is None:
            self.nvml, self.adlx = ouverture.importer()
        if self.systeme is None:
            from ..systeme.windows import SystemeWindows

            self.systeme = SystemeWindows()
        if self.tension is None:
            from ..materiel.nvapi_tension import lecteur_pour_carte_unique

            self.tension = lambda n: lecteur_pour_carte_unique(n)[0]
            if self.points_chauds is None:
                from ..materiel.point_chaud import lecteur_du_pc

                self.points_chauds, self.pawnio = lecteur_du_pc(), pawnio_du_pc()

    def pose_pawnio(self, dossier: Path) -> Any:
        """Qui pose et retire PawnIO pour ce dossier ; None : pas de lecture du point chaud ici."""
        if self.pawnio is None or self.points_chauds is None:
            return None
        pose = self.pawnio(dossier)
        self.points_chauds.reserve = pose.reserve
        return pose

    def choisir(self, voulu: int | None = None) -> tuple[Marque, int]:
        return ouverture.choisir(self.nvml, self.adlx, voulu)

    def pilote(self, marque: Marque, index: int) -> Any:
        return ouverture.ouvrir(marque, index, self.nvml, self.adlx, self.tension, self.points_chauds)


def _ouvrir_reel(chemin: Path) -> None:
    demarrer = getattr(os, "startfile", None)  # Windows seulement
    if demarrer is not None:
        try:
            demarrer(str(chemin))
        except OSError:
            pass


def dossier_materiel(base: Path) -> Path:
    return base / SOUS_DOSSIER


FICHIER_CHEMINS = "outils_chemins.json"


JEU_ESSAYE = "jeu_essaye"  # SuperTuxKart (facultatif) déjà essayé : un échec n'est pas retenté à chaque recherche


def noter_chemins_outils(dossier: Path, chemins: dict[str, str], jeu_essaye: bool = False) -> None:
    """Retient où sont les outils de test (donnés par le script de la partie 6, ou installés seuls)."""
    import json

    d: dict[str, object] = dict(chemins)
    if jeu_essaye:
        d[JEU_ESSAYE] = True
    (dossier / FICHIER_CHEMINS).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _chemins_notes(dossier: Path) -> dict[str, object]:
    return lire_json(dossier / FICHIER_CHEMINS) or {}


def lire_chemins_outils(dossier: Path) -> dict[str, Path] | None:
    """Chemins des trois outils nécessaires, s'ils existent toujours (sinon None), plus « jeu »
    (SuperTuxKart, facultatif) s'il est noté et existe toujours."""
    chemins = _outils_surs(_chemins_notes(dossier), dossier)
    return chemins if all(k in chemins for k in ("furmark", "blender", "memtest")) else None


def _outils_surs(notes: dict[str, object], dossier: Path) -> dict[str, Path]:
    """Les outils retenus qui existent toujours, à un endroit permis (`automatique.emplacement_permis`)."""
    from ..installation.automatique import DOSSIER, emplacement_permis

    chemins = {k: Path(c) for k in ("furmark", "blender", "memtest", "jeu") if isinstance(c := notes.get(k), str) and c}
    return {k: c for k, c in chemins.items()
            if os.path.isfile(c) and emplacement_permis(c, dossier.parent / DOSSIER)}


def jeu_deja_essaye(dossier: Path) -> bool:
    return _chemins_notes(dossier).get(JEU_ESSAYE) is True


def _afficher(texte: str) -> None:
    print(texte, flush=True)


def _confirmer_reprise(a: argparse.Namespace) -> Callable[[], bool]:
    def confirmer() -> bool:
        if getattr(a, "oui", False):
            return True
        if sys.stdin is None or not sys.stdin.isatty():
            print(trt("Une recherche a été interrompue ou mise en pause : reprise NON confirmée (pas de terminal). "
                      "Les réglages d'origine sont remis."))
            return False
        rep = input(trt("Une recherche sur la vraie carte a été interrompue (plantage ou redémarrage) ou mise en "
                        "pause. Après un plantage, l'essai interrompu sera marqué instable ; après une pause, il "
                        "sera refait. Reprendre ? [o/N]") + " ")
        return rep.strip().lower() in OUI
    return confirmer


def _proposer_usine(a: argparse.Namespace) -> Callable[[Reglage, Reglage], bool]:
    def proposer(actuel: Reglage, usine: Reglage) -> bool:
        if getattr(a, "usine", False):
            return True
        if sys.stdin is None or not sys.stdin.isatty():
            return False
        ecarts = ", ".join(f"{k} = {actuel[k]} ≠ {usine[k]}" for k in actuel if actuel[k] != usine.get(k))
        rep = input(trt("Les réglages actuels de la carte ne sont pas ceux d'usine ({ecarts}). Ils sont sauvegardés. "
                        "Partir des réglages d'usine ? [o/N]", ecarts=ecarts) + " ")
        return rep.strip().lower() in OUI
    return proposer


FICHIER_SORTIE = "sortie_recherche.txt"  # tout ce qui est affiché, à renvoyer (script de la partie 6)


class _Copie:
    """Écrit ce qui est affiché à l'écran ET dans un fichier (UTF-8), au fil de l'eau. Fichier verrouillé ou disque
    plein, écran fermé ou qui ne connaît pas un caractère : l'affichage s'arrête là, jamais la recherche."""

    def __init__(self, ecran: Any, chemin: Path, a_la_suite: bool) -> None:
        self.ecran, self.fichier = ecran, None
        with contextlib.suppress(OSError):
            self.fichier = chemin.open("a" if a_la_suite else "w", encoding="utf-8", errors="replace")
            if self.fichier.tell() > 0:
                self._copier("\n" + "=" * 70 + "\n")

    def _copier(self, texte: str) -> None:
        if self.fichier is not None:
            try:
                self.fichier.write(texte)
                self.fichier.flush()
            except OSError:
                self.fermer()

    def fermer(self) -> None:
        if self.fichier is not None:
            with contextlib.suppress(OSError):
                self.fichier.close()
            self.fichier = None

    # Application fenêtrée (écran pour débutants, .exe sans console) : sys.stdout vaut None, seul le fichier reste.
    def write(self, texte: str) -> int:
        self._copier(texte)
        if self.ecran is not None:
            with contextlib.suppress(OSError, ValueError):  # UnicodeEncodeError est une ValueError
                self.ecran.write(texte)
        return len(texte)

    def flush(self) -> None:
        if self.ecran is not None:
            with contextlib.suppress(OSError, ValueError):
                self.ecran.flush()

    def isatty(self) -> bool:
        return self.ecran is not None and bool(self.ecran.isatty())

    @property
    def encoding(self) -> str:
        return str(self.ecran.encoding) if self.ecran is not None else "utf-8"


def rechercher(a: argparse.Namespace, base: Path, options: Options, reprise: bool = False,
               materiel: Materiel | None = None) -> int:
    dossier = dossier_materiel(base)
    dossier.mkdir(parents=True, exist_ok=True)
    m = materiel or Materiel()
    cle = verrou.Verrou(dossier)
    if not cle.prendre():  # une autre recherche tourne : ni son journal, ni sa sortie, ni sa tâche ne sont touchés
        m.refuser(tr(verrou.OCCUPE))
        return 7
    ventilateurs = Effacement(dossier)  # la recherche se fait avec les ventilateurs gérés par la carte
    try:
        ventilateurs.commencer()
        return _rechercher_seul(a, dossier, options, reprise, m, ventilateurs)
    finally:
        ventilateurs.finir()
        cle.rendre()


def _rechercher_seul(a: argparse.Namespace, dossier: Path, options: Options, reprise: bool, m: Materiel,
                     ventilateurs: Effacement) -> int:
    ecran = sys.stdout
    # Une recherche en pause ou interrompue peut être reprise : on garde alors ce qui a déjà été affiché.
    garder = reprise or lire_journal(dossier / "essais.jsonl").recherche_en_cours()
    copie = _Copie(ecran, dossier / FICHIER_SORTIE, garder)
    sys.stdout = copie  # type: ignore[assignment]
    try:
        return _rechercher(a, dossier, options, reprise, m, ventilateurs)
    finally:
        sys.stdout = ecran
        copie.fermer()
        _copier_sortie(a, dossier)


def _copier_sortie(a: argparse.Namespace, dossier: Path) -> None:
    copie = getattr(a, "copie", None)
    if copie is None:
        return
    try:
        Path(copie).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(dossier / FICHIER_SORTIE, copie)
    except OSError as e:
        print(f"Copie du résultat impossible vers {copie} ({e}).")


def _armer_reprise(a: argparse.Namespace, dossier: Path, chemins: CheminsOutils, m: Materiel) -> None:
    """Tâche planifiée : relance après un plantage. L'accord (phrase tapée) vaut pour cette recherche."""
    if not getattr(a, "automatique", False):
        copie = getattr(a, "copie", None)
        reprise_auto.noter_accord(dossier, {"furmark": _texte(chemins.furmark), "blender": _texte(chemins.blender),
                                            "memtest": _texte(chemins.memtest), "jeu": _texte(chemins.jeu)},
                                  None if copie is None else str(copie))
    raison = reprise_auto.creer_tache(dossier.parent, m.taches)
    if raison:
        print(trt("Reprise automatique après un plantage indisponible ({raison}) : après un redémarrage, rouvrez "
                  "Gpu-auto-tweak.", raison=raison))
    else:
        print(trt("Reprise automatique : si le PC plante ou redémarre, Gpu-auto-tweak reprendra seul une minute "
                  "après l'ouverture de la session Windows (au plus {n} fois).", n=reprise_auto.REPRISES_MAX))


def desarmer_reprise(dossier: Path, m: Materiel) -> None:
    reprise_auto.supprimer_tache(m.taches)
    reprise_auto.retirer_accord(dossier)
    extinction.noter(dossier, False)


def _depart_communaute(dossier: Path, options: Options, reprise: bool, carte: str, m: Materiel) -> None:
    """Une nouvelle recherche part du décalage stable des autres joueurs. Hors ligne ou trop peu de partages : de zéro."""
    if (m.communaute is None or reprise or options.revalider is not None
            or not options.coeur_actif()  # leur décalage a été trouvé sans garder la fréquence d'origine
            or lire_journal(dossier / "essais.jsonl").etat_derniere_session() in ("interrompue", "pause")):
        return  # une reprise suit le chemin déjà commencé (journal)
    trouve = communaute.depart(m.communaute()[1], carte, options.mode)
    if trouve is None:
        return
    options.depart_gpu = trouve[1]
    print(tr(communaute.TEXTE_DEPART))
    if m.observateur is not None:
        m.observateur("depart", tr(communaute.TEXTE_DEPART))


def _texte(chemin: object) -> str | None:
    return None if chemin is None else str(chemin)


def _rechercher(a: argparse.Namespace, dossier: Path, options: Options, reprise: bool, m: Materiel,
                ventilateurs: Effacement) -> int:
    from .cli import afficher

    print(trt("Gpu-auto-tweak : recherche sur la vraie carte, mode {mode}, durée {duree}", mode=options.mode.value,
              duree=options.duree.value) + (f" ({trt('reprise')})" if reprise else ""))
    try:
        m.ouvrir()
    except Exception as e:  # noqa: BLE001 - pynvml et ADLX absents, pas Windows…
        m.refuser(tr("Carte graphique ou Windows inaccessibles ({erreur}). Rien n'a été modifié.",
                     erreur=f"{type(e).__name__}: {e}"))
        return 3
    pilote = None
    mort = False  # vrai pendant la recherche : le processus peut mourir avec le PC
    pawnio = m.pose_pawnio(dossier)
    if pawnio is not None:
        pawnio.commencer()
    try:
        try:
            marque, index = m.choisir(getattr(a, "carte", None))
        except ChoixImpossible as e:
            m.refuser(suite(str(e), tr("Rien n'a été modifié.")))
            return 3
        pilote = m.pilote(marque, index)
        info = pilote.identifier()
        print(trt("Carte : {carte} (pilote {pilote}) — VRAIE carte, réglages par la garde.", carte=info.nom,
                  pilote=info.pilote_version))
        if pawnio is not None and _point_chaud_empeche(pilote) and pawnio.poser():
            pilote.fermer()
            pilote = None
            pilote = m.pilote(marque, index)  # une nouvelle connexion, qui lit aussi le point chaud
        ventilateurs.attendre_automatique(pilote)
        retirer_essais(pilote, dossier)  # AMD : refroidissement coupé net par un plantage du PC
        GardePuissance(pilote, dossier).remettre()  # tests des ventilateurs coupés net : elle deviendrait l'origine

        _depart_communaute(dossier, options, reprise, info.nom, m)

        chemins = _chemins(a)
        donnes = {"furmark": chemins.furmark, "blender": chemins.blender, "memtest": chemins.memtest}
        if all(c is not None and Path(c).is_file() for c in donnes.values()):
            if chemins.jeu is not None and Path(chemins.jeu).is_file():
                donnes["jeu"] = chemins.jeu
            noter_chemins_outils(dossier, {k: str(c) for k, c in donnes.items()},
                                 jeu_essaye="jeu" in donnes or jeu_deja_essaye(dossier))
        banc = _banc(chemins, dossier, pilote, info.nom, m)
        if banc is None:  # « Pause », « Arrêter » ou fenêtre fermée pendant la préparation des outils
            m.refuser(tr(ARRETE_AVANT))
            return 1

        # Tâche planifiée AVANT le surveillant : elle peut être lente, et il croirait le logiciel figé.
        _armer_reprise(a, dossier, chemins, m)
        # Le surveillant ouvre la même carte (sa propre connexion) : prêt AVANT la moindre écriture.
        ecrire_materiel(dossier, marque, index)
        lien = None
        if not getattr(a, "sans_surveillant", False):
            lien = LienSurveillant(dossier, temp_max=options.temperatures.gpu)
            try:
                lien.demarrer()
            except SurveillantAbsent as e:
                desarmer_reprise(dossier, m)
                m.refuser(str(e))
                return 6

        def battement() -> None:
            m.signe = (m.signe or 0) + 1
            if lien is not None:
                lien.battement()

        soufflerie = Soufflerie(pilote, _veilleur(a, dossier, pilote, index))
        res = None
        mort = True  # une BaseException maison imite la mort du processus (tests) : la tâche reste alors
        try:
            assert m.systeme is not None
            def observer(evenement: str, donnees: Any) -> None:
                afficher(evenement, donnees)
                if m.observateur is not None:
                    m.observateur(evenement, donnees)

            m.systeme.compter_puce_integree = puces_integrees.compter(dossier)
            m.systeme.navigateurs_permis = options_gardees.lire(dossier, navigateurs.CLE)
            session = Session(pilote, banc, m.systeme, Journal(dossier / "essais.jsonl"), options,
                              horloge=m.horloge, battement=battement, observateur=observer,
                              confirmer_reprise=_confirmer_reprise(a), dossier=dossier,
                              pas_echantillon_s=config.PAS_ECHANTILLON_S, reprise=reprise,
                              proposer_usine=_proposer_usine(a), soufflerie=soufflerie)
            if m.sur_session is not None:
                m.sur_session(session)
            res = session.rechercher()
            m.resultat = res
            mort = False
        except (Exception, KeyboardInterrupt, SystemExit):
            mort = False
            raise
        finally:
            m.signe = None
            soufflerie.finir()  # rien à faire, sauf si la carte n'a pas voulu reprendre ses ventilateurs
            # Fin du processus (résultat, pause, Ctrl+C, erreur) : plus de relance. Seuls la mort du processus
            # avec le PC (plantage) et l'arrêt de Windows pendant la recherche laissent la tâche en place.
            if not mort and not reprise_auto.redemarrage_note(dossier):
                desarmer_reprise(dossier, m)
            if lien is not None:
                lien.terminer(res is not None and res.origine_remise)
    finally:
        if pilote is not None:
            remettre_courbe(pilote, dossier)
            pilote.fermer()
        if pawnio is not None and not mort:
            m.points_chauds.fermer()
            # Windows s'éteint : pas le temps de retirer un pilote. La recherche reprendra avec lui, et le retirera.
            pawnio.finir(retirer=not reprise_auto.redemarrage_note(dossier))
    if pawnio is not None:
        res.pawnio = pawnio.bilan
    try:
        ecrire_rapport(res, dossier)
    except OSError as e:
        print(tr(DISQUE_PLEIN, erreur=e))
    print("\n" + trt("Résultat : {resultat}", resultat=statut_court(res.statut))
          + (f" — {res.motif}" if res.motif else ""))
    for w in res.avertissements:
        print(f"  ⚠ {w}")
    if res.final is not None:
        print(trt("Meilleur réglage validé : {reglage}", reglage=res.final.cle()))
        print(trt("(réglages d'origine remis ; le profil est enregistré dans profil.json)"))
    for ligne in resume_console(res):
        print(ligne)
    print(trt("Rapport : {fichier}", fichier=dossier / "rapport.html"))
    if res.statut == "restauration_echouee":
        return 5
    return 0 if res.statut in ("valide", "aucun") else 4


def _point_chaud_empeche(pilote: Any) -> bool:
    """Il ne manque que PawnIO pour lire le point chaud (RTX 50)."""
    try:
        return pilote.capacites().point_chaud_empeche == PAWNIO_ABSENT
    except Exception:  # noqa: BLE001 - la carte ne répond pas : le moteur le dira mieux
        return False


def _veilleur(a: argparse.Namespace, dossier: Path, pilote: Any, index: int) -> Callable[[], Any] | None:
    """Qui rend les ventilateurs si ce programme disparaît pendant qu'ils refroidissent la carte à fond."""
    if pilote.suit_une_courbe:
        return lambda: EssaisEnCours(dossier)
    if getattr(a, "sans_surveillant", False):
        return None

    def gardien() -> LienGardien:
        lien = LienGardien(index, arret_s=3.0)  # court : le surveillant attend un signe de vie pendant ce temps
        lien.demarrer()
        return lien
    return gardien


def _chemins(a: argparse.Namespace) -> CheminsOutils:
    return CheminsOutils(furmark=getattr(a, "furmark", None), blender=getattr(a, "blender", None),
                         memtest=getattr(a, "memtest", None), jeu=getattr(a, "jeu", None))


def _banc(chemins: CheminsOutils, dossier: Path, pilote: Any, nom: str, m: Materiel) -> Any:
    """Les outils de test, prêts. None : arrêt demandé pendant leur préparation."""
    if chemins.blender is not None and Path(chemins.blender).is_file():
        print("\n" + trt("Préparation de Blender Benchmark (téléchargements la première fois)…"))
        prepare = preparer_blender(Path(chemins.blender), m.commande, _afficher)
        if ARRET.is_set():
            return None
        if prepare is not None:
            chemins.blender_version, chemins.blender_appareil = prepare
    temps = m.temps
    chemins.charge_carte = lambda: pilote.capteurs(temps.maintenant()).charge_pct
    lanceur = sur_ecran(m.lanceur, lambda: ecran_choisi(dossier, m.ecrans), voulu=lambda: ecran_voulu(dossier))
    return banc_reel(chemins, dossier / "outils", nom, lanceur=lanceur, temps=temps)


def tester_ventilateurs(a: argparse.Namespace, dossier: Path, m: Materiel) -> Any:
    """Préréglages de ventilation de cette carte (`optimiser_ventilateurs`). Lève `ArretRecherche` (motif à montrer) :
    les ventilateurs sont alors rendus à la carte. Le réglage appliqué ne change pas."""
    from ..optimiser_ventilateurs import GardienIntervenu, TestsVentilateurs

    cle, effacement = verrou.Verrou(dossier), Effacement(dossier)
    if not cle.prendre():
        raise ArretRecherche(tr(verrou.OCCUPE))
    pilote: Any = None
    lien: LienGardien | EssaisEnCours | None = None
    try:
        effacement.commencer()
        m.ouvrir()
        marque, index = m.choisir()
        pilote = m.pilote(marque, index)
        effacement.attendre_automatique(pilote)
        GardePuissance(pilote, dossier).remettre()  # tests précédents coupés net
        banc = _banc(_chemins(a), dossier, pilote, pilote.identifier().nom, m)
        if banc is None:
            raise ArretRecherche(tr(ARRETE_AVANT))
        if pilote.suit_une_courbe:  # AMD : pas de vitesse fixe à surveiller, seulement une courbe à retirer
            lien = EssaisEnCours(dossier)
        elif not getattr(a, "sans_surveillant", False):
            nouveau = LienGardien(index)  # prêt AVANT la moindre écriture
            try:
                nouveau.demarrer()
            except GardienPerdu:
                raise ArretRecherche(tr("Le programme qui veille sur les ventilateurs n'a pas démarré : tests refusés, "
                                        "rien n'a été modifié.")) from None
            lien = nouveau

        def battement() -> None:
            if lien is not None:
                try:
                    lien.battement()
                except GardienPerdu as e:
                    raise GardienIntervenu(str(e)) from e

        assert m.systeme is not None
        m.systeme.compter_puce_integree = puces_integrees.compter(dossier)
        m.systeme.navigateurs_permis = options_gardees.lire(dossier, navigateurs.CLE)
        tests = TestsVentilateurs(pilote, banc, m.systeme, Journal(dossier / "essais.jsonl"), Options(mode=Mode.OC),
                                  horloge=m.horloge, battement=battement, dossier=dossier, observateur=m.observateur,
                                  pas_echantillon_s=config.PAS_ECHANTILLON_S)
        if m.sur_session is not None:
            m.sur_session(tests)
        return tests.optimiser()
    finally:
        if lien is not None:
            rendus = False
            with contextlib.suppress(Exception):
                v = pilote.ventilateurs()
                rendus = v is None or v.manuel is not True
            lien.terminer(rendus)
        if pilote is not None:
            remettre_courbe(pilote, dossier)
            pilote.fermer()
        effacement.finir()
        cle.rendre()


def reprendre(a: argparse.Namespace, base: Path, materiel: Materiel | None = None) -> int:
    contenu = lire_journal(dossier_materiel(base) / "essais.jsonl")
    chaine = contenu.chaine_de_reprise() if contenu.recherche_en_cours() else []
    if not chaine:
        print(trt("Aucune recherche sur la vraie carte à reprendre."))
        return 1
    d = chaine[-1][0]
    try:
        options = Options(mode=Mode(d["mode"]), duree=Duree(d["duree"]))
    except (KeyError, ValueError):  # journal abîmé
        print(trt("Aucune recherche sur la vraie carte à reprendre."))
        return 1
    if d.get("revalidation"):  # sinon une simple revalidation (1 h) deviendrait une recherche complète
        r = resultats.lire(dossier_materiel(base)).get(options.mode)
        if r is None:
            print(trt("Le résultat à revalider n'existe plus : rien n'est repris."))
            return 1
        options.revalider = r.reglage.en_dict()
    return rechercher(a, base, options, reprise=True, materiel=materiel)


def reprendre_automatique(a: argparse.Namespace, base: Path, materiel: Materiel | None = None) -> int:
    """Lancée par la tâche planifiée à l'ouverture de session. Sans phrase : seulement la recherche qui l'a
    autorisée, seulement si elle a été INTERROMPUE ou mise en pause par l'arrêt de Windows (jamais une pause de
    l'utilisateur), au plus `REPRISES_MAX` fois."""
    m = materiel or Materiel()
    dossier = dossier_materiel(base)
    print(trt("Gpu-auto-tweak : relance automatique après un redémarrage du PC"))
    if verrou.occupe(dossier):  # l'utilisateur a déjà relancé : l'accord et la tâche sont ceux de SA recherche
        print(tr(verrou.OCCUPE))
        return 7
    mort = False  # vrai seulement pendant la recherche reprise (BaseException maison = mort du processus)
    try:
        accord = reprise_auto.lire_accord(dossier)
        if accord is None:
            print(trt("Aucune recherche n'a autorisé la reprise automatique : rien n'est fait."))
            return 1
        etat = lire_journal(dossier / "essais.jsonl").etat_derniere_session()
        if etat != "interrompue" and not (etat == "pause" and accord["redemarrage"]):
            print(trt("Pas de recherche interrompue par un plantage (dernière session : {etat}) : rien n'est fait.",
                      etat=etat))
            return 1
        n = reprise_auto.compter_reprise(dossier, accord)
        if n > reprise_auto.REPRISES_MAX:
            print(trt("Le PC a planté ou redémarré {n} fois pendant cette recherche : plus de reprise automatique. "
                      "Pour continuer quand même, ouvrez Gpu-auto-tweak.", n=n))
            return 4
        print(trt("Reprise automatique n° {n} (au plus {maxi}).", n=n, maxi=reprise_auto.REPRISES_MAX))
        priorite_normale()
        chemins = _outils_surs(accord["chemins"], dossier)
        a.furmark = getattr(a, "furmark", None) or chemins.get("furmark")
        a.blender = getattr(a, "blender", None) or chemins.get("blender")
        a.memtest = getattr(a, "memtest", None) or chemins.get("memtest")
        a.jeu = getattr(a, "jeu", None) or chemins.get("jeu")
        if getattr(a, "copie", None) is None and accord["copie"]:
            a.copie = Path(accord["copie"])
        a.oui = True  # l'accord vaut confirmation de la reprise
        eteindre = extinction.demandee(dossier)
        chaine = lire_journal(dossier / "essais.jsonl").chaine_de_reprise()
        revalidation = bool(chaine and chaine[-1][0].get("revalidation"))
        mort = True
        code = reprendre(a, base, m)
        mort = False
        if eteindre and m.resultat is not None:
            navigateurs.remettre(dossier)
            desarmer_reprise(dossier, m)  # avant : Windows pourrait fermer ce programme sans attendre la suite
            if _eteindre_apres_delai(dossier, resultats.texte_fin(dossier, m.resultat, revalidation), m):
                return code
        copie = getattr(a, "copie", None)
        if copie is not None and Path(copie).is_file():
            (m.ouvrir_fichier or _ouvrir_reel)(Path(copie))
        return code
    except (Exception, KeyboardInterrupt, SystemExit):
        mort = False
        raise
    finally:
        # Le processus se termine normalement : la tâche ne sert plus (elle n'est recréée que par une recherche
        # en cours, et ne survit qu'à la mort du processus). Les retours anticipés passent aussi par ici.
        if not mort:
            # Reprise impossible (outil, surveillant ou disque plein) : une carte AMD a gardé le réglage qui a tout planté.
            if resultats.essai_reste(dossier) and not verrou.occupe(dossier):
                remettre_origine(base)
            desarmer_reprise(dossier, m)
            navigateurs.remettre(dossier)  # réglés par la fenêtre, morte avec le PC
            pose = m.pawnio or (pawnio_du_pc() if materiel is None else None)
            if pose is not None:  # recherche pas reprise : ce que le plantage a laissé
                pose(dossier).nettoyer()


def _eteindre_apres_delai(dossier: Path, texte: str, m: Materiel) -> bool:
    """Fin d'une reprise automatique, case « Éteindre le PC » cochée. Faux : le PC reste allumé."""
    if m.systeme is not None and m.systeme.entree_clavier_souris_depuis(m.temps.maintenant() - extinction.PRESENCE_S):
        print(trt("Clavier ou souris utilisés à l'instant : le PC reste allumé."))
        return False
    print("\n" + trt("Le PC s'éteint dans {n} s. Pour l'éviter : Ctrl+C, ou fermez cette fenêtre.",
                     n=extinction.DELAI_S))
    try:
        for _ in range(extinction.DELAI_S):
            m.temps.dormir(1.0)
    except KeyboardInterrupt:
        print(trt("Extinction annulée."))
        return False
    extinction.noter_fin(dossier, texte)
    raison = m.eteindre()
    if raison:
        extinction.reprendre_fin(dossier)
        print(tr("Windows n'a pas voulu éteindre le PC ({raison}).", raison=raison))
    return not raison


def demarrage(base: Path, pilote: Any = None, arret_anormal: bool | None = None,
              notifier: Callable[[str, str], Any] | None = None) -> int:
    """Tâche de démarrage de Windows sur la vraie carte : remet le résultat appliqué, s'il est toujours valable."""
    return demarrage_dans(dossier_materiel(base), pilote, arret_anormal, notifier)


# Windows coupe une notification à 255 caractères (63 pour le titre) : scripts/traductions.py le contrôle.
TITRE_RETIRE = a_traduire("Gpu-auto-tweak : réglage retiré")
OUVRIR = a_traduire("Cliquez ici pour ouvrir Gpu-auto-tweak.")
NOTIFICATIONS = {
    "pilote": a_traduire("Le pilote de la carte graphique a été mis à jour : par sécurité, votre réglage n'a pas été "
                         "remis (réglages d'origine). Pour le remettre, ouvrez Gpu-auto-tweak, « Mes résultats »."),
    "plantage": a_traduire("Le PC s'est arrêté anormalement : par sécurité, votre réglage n'a pas été remis (réglages "
                           "d'origine). Pour le remettre, ouvrez Gpu-auto-tweak, « Mes résultats »."),
    "carte": a_traduire("La carte graphique a changé : votre réglage n'a pas été remis (réglages d'origine). Ouvrez "
                        "Gpu-auto-tweak pour chercher un réglage pour cette carte."),
    "recherche": a_traduire("Une recherche a été interrompue : réglages d'origine. Ouvrez Gpu-auto-tweak pour la "
                            "reprendre."),
    "refus": a_traduire("Votre réglage n'a pas pu être remis (réglages d'origine). Ouvrez Gpu-auto-tweak, « Mes "
                        "résultats », pour le remettre."),
}
TITRE_REMIS = a_traduire("Gpu-auto-tweak : réglage remis")
NOTIFICATION_REMIS = a_traduire("Le pilote de la carte graphique a été mis à jour. Votre réglage a été remis quand "
                                "même (option « Même après une mise à jour du pilote » cochée). En cas de souci dans "
                                "un jeu : ouvrez Gpu-auto-tweak, « Revenir aux réglages d'origine ».")


def demarrage_dans(dossier: Path, pilote: Any, arret_anormal: bool | None,
                   notifier: Callable[[str, str], Any] | None = None) -> int:
    """``notifier(titre, texte)`` : notification Windows en bas à droite (tâche lancée par gpu-tuner.exe). Montrée
    une fois le verrou rendu : elle reste 20 s, et cliquer dessus ouvre la fenêtre, qui serait sinon refusée."""
    chemin = dossier / "profil.json"
    cle = verrou.Verrou(dossier)
    if not cle.prendre():
        print("Une recherche est en cours : rien n'est remis au démarrage.")
        return 0
    messages: list[tuple[str, str]] = []
    try:
        return _demarrage_seul(dossier, chemin, pilote, arret_anormal, lambda *message: messages.append(message))
    finally:
        cle.rendre()
        if notifier is not None:
            for titre, texte in messages:
                notifier(titre, texte)


def _demarrage_seul(dossier: Path, chemin: Path, pilote: Any, arret_anormal: bool | None,
                    notifier: Callable[[str, str], Any]) -> int:
    from ..securite.demarrage import REMIS_NOUVEAU_PILOTE, executer_tache
    from ..securite.surveillant import fermer_pilote, ouvrir_pilote

    profil = resultats.profil(dossier)
    if profil is None and chemin.exists():  # abîmé : dit une seule fois, le réglage est à remettre à la main
        print("Profil illisible : rien n'a été modifié.")
        with contextlib.suppress(OSError):
            chemin.replace(chemin.with_name("profil.abime.json"))
        notifier(tr(TITRE_RETIRE), suite(tr(NOTIFICATIONS["refus"]), tr(OUVRIR)))
        return 1
    if profil is None or not profil.get("actif") or not profil.get("au_demarrage"):
        print("Aucun réglage à remettre au démarrage.")
        return 0

    def muette(e: Exception) -> int:
        print(f"La carte ne répond pas ({type(e).__name__}: {e}) : aucun réglage n'a été remis.")
        notifier(tr(TITRE_RETIRE), suite(tr(NOTIFICATIONS["refus"]), tr(OUVRIR)))
        return 1

    donne = pilote
    if pilote is None:
        try:
            pilote = _carte_prete(lambda: ouvrir_pilote(dossier))
        except Exception as e:  # noqa: BLE001 - pilote absent ou en cours de mise à jour, carte retirée…
            return muette(e)
        if pilote is None:
            print("Carte introuvable : rien n'a été modifié.")
            return 1
    if arret_anormal is None:
        from ..systeme.windows import SystemeWindows

        arret_anormal = SystemeWindows().arret_anormal_avant_demarrage(_age(profil.get("applique_le")))
    GardePuissance(pilote, dossier).remettre()  # tests des ventilateurs coupés net
    try:
        d = executer_tache(pilote, dossier, arret_anormal, accord=True)
    except Exception as e:  # noqa: BLE001 - la carte s'est tue avant toute écriture (ensuite, la garde s'en occupe)
        return muette(e)
    print(d.motif)
    if d.reappliquer:
        if d.cause == REMIS_NOUVEAU_PILOTE:  # noté : la notification n'est montrée qu'une fois par pilote
            profil["empreinte"] = pilote.identifier().empreinte()
            with contextlib.suppress(OSError):  # disque plein : l'utilisateur est prévenu quand même
                ecrire_json(chemin, profil)
            notifier(tr(TITRE_REMIS), tr(NOTIFICATION_REMIS))
        return 0
    remise = d.origine_remise
    for _ in range(ESSAIS_ORIGINE):  # le pilote a redémarré pile à ce moment-là : personne d'autre ne la remettra
        if remise:
            break
        time.sleep(PAUSE_CARTE_S)
        fermer_pilote()
        with contextlib.suppress(Exception):  # la carte ne répond toujours pas
            remise = executer_tache(donne or ouvrir_pilote(dossier), dossier, arret_anormal, accord=False).origine_remise
    if not remise:  # le réglage reste noté comme appliqué : il l'est peut-être encore en partie
        print("ÉCHEC : les réglages d'origine n'ont pas pu être vérifiés.")
        notifier("Gpu-auto-tweak", suite(tr("Les réglages d'origine n'ont pas pu être vérifiés : redémarrez le PC."),
                                         tr(OUVRIR)))
        return 1
    profil["actif"] = False  # origine remise : « Mes résultats » proposera de revalider ou de réappliquer
    with contextlib.suppress(OSError):
        ecrire_json(chemin, profil)
    if d.cause in NOTIFICATIONS:
        notifier(tr(TITRE_RETIRE), suite(tr(NOTIFICATIONS[d.cause]), tr(OUVRIR)))
    return 3


ESSAIS_CARTE, PAUSE_CARTE_S = 10, 3.0  # à l'ouverture de session, le pilote de la carte peut ne pas être encore prêt
ESSAIS_ORIGINE = 20  # × PAUSE_CARTE_S : une minute pour remettre l'origine


def _carte_prete(ouvrir: Callable[[], Any]) -> Any:
    """La carte, ouverte et qui répond ; réessaie pendant une demi-minute, puis laisse passer l'erreur."""
    for n in range(ESSAIS_CARTE):
        try:
            pilote = ouvrir()
            if pilote is not None:
                pilote.identifier()
            return pilote
        except Exception:  # noqa: BLE001 - erreur propre à la bibliothèque du fabricant
            if n == ESSAIS_CARTE - 1:
                raise
            time.sleep(PAUSE_CARTE_S)
    return None


def _age(applique_le: object) -> float | None:
    """Depuis combien de secondes le réglage a été appliqué par l'utilisateur (None : inconnu, ancien profil)."""
    if not isinstance(applique_le, int | float):
        return None
    age = time.time() - applique_le
    return age if age >= 0 else None  # horloge du PC reculée depuis : on ne sait pas


def remettre_origine(base: Path) -> int:
    """Remet l'origine de la vraie carte, par la garde (sans phrase de confirmation : c'est un retour arrière)."""
    ok = restaurer(dossier_materiel(base), "demande de l'utilisateur")
    if ok is None:
        print("Rien à restaurer : aucune recherche sur la vraie carte dans ce dossier.")
        return 1
    if not ok:
        print("ÉCHEC : les réglages d'origine n'ont pas pu être remis et relus. Redémarrez le PC (les réglages "
              "NVIDIA s'effacent au redémarrage) ; sur une carte AMD, remettez aussi les réglages par défaut dans le "
              "logiciel AMD.")
        return 5
    print("Réglages d'origine remis (relecture confirmée).")
    return 0

