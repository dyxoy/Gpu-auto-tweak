"""La courbe des ventilateurs d'une carte AMD (SPEC.md §12 bis).

Le pilote AMD suit la courbe lui-même : Gpu-auto-tweak la lui confie une fois, par la garde, et aucun programme ne reste
ouvert (contrairement à NVIDIA, `ventilateurs.py`). Restent à faire :
- la remettre quand elle a été effacée (pilote planté ou mis à jour, remise d'usine) : à l'ouverture de la fenêtre et au
  démarrage de Windows. Une courbe choisie ailleurs (logiciel d'AMD) n'est jamais écrasée : l'onglet le dit ;
- la retirer pendant une recherche ou les tests des ventilateurs (`Effacement`), puis la reposer ;
- retirer celle d'un test si le programme a disparu au milieu (`EssaisEnCours`). Elle est sans danger en attendant : elle
  finit à 100 %, et c'est le pilote qui la suit.

Statut : testé avec une imitation d'ADLX. Jamais essayé sur une vraie carte AMD : à tester sur le PC.
"""

from __future__ import annotations

import contextlib
import os
import sys
import time
from pathlib import Path
from typing import Any

from ..fichiers import ecrire_atomique, lire_json
from ..langue import tr
from ..materiel.base import ErreurPilote, PiloteGPU
from ..systeme import tache_demarrage
from ..ventilation import Choix, lire_choix, noter_choix
from . import surveillant as sv
from . import ventilateurs as vent
from .garde import GardeVentilateurs, RefusReglage

FICHIER_ESSAIS = "ventilateurs_essais"  # des tests des ventilateurs sont en cours, ou ont été coupés net
ESSAIS_CARTE, PAUSE_CARTE_S = 10, 3.0  # à l'ouverture de session, le pilote peut ne pas être encore prêt


def concerne(dossier: Path) -> bool:
    """La carte de ce dossier est une AMD."""
    return (lire_json(dossier / sv.FICHIER_MATERIEL) or {}).get("marque") == "amd"


class EssaisEnCours:
    """Tenu pendant les tests des ventilateurs, et pendant qu'une recherche refroidit la carte, à la place du gardien de NVIDIA (même usage que `LienGardien`)."""

    def __init__(self, dossier: Path) -> None:
        self.fichier = dossier / FICHIER_ESSAIS
        ecrire_atomique(self.fichier, "1")

    def battement(self) -> None:
        pass

    def terminer(self, rendus: bool) -> None:
        if rendus:
            self.fichier.unlink(missing_ok=True)


def _bonne_carte(pilote: PiloteGPU, choix: Choix) -> bool:
    return not choix.carte or choix.carte == pilote.identifier().carte()


def choisir(pilote: PiloteGPU, dossier: Path, choix: Choix, taches: tache_demarrage.Executer) -> str:
    """Le choix de l'utilisateur, fait et noté. Renvoie « » ou ce qui n'a pas marché (déjà dit simplement)."""
    noter_choix(dossier, choix)
    garde = GardeVentilateurs(pilote)
    if not choix.actif:
        tache_demarrage.supprimer_tache_ventilateurs(taches)
        return "" if garde.automatique() else tr(
            "Les ventilateurs n'ont pas pu être rendus à la carte. Remettez les réglages par défaut dans le logiciel "
            "d'AMD.")
    assert choix.courbe is not None
    try:
        garde.suivre(choix.courbe, choix.decalage)
    except (RefusReglage, ErreurPilote) as e:
        noter_choix(dossier, Choix(manuelle=choix.manuelle, au_demarrage=choix.au_demarrage, carte=choix.carte))
        tache_demarrage.supprimer_tache_ventilateurs(taches)
        return tr("La carte n'a pas accepté cette courbe ({erreur}) : elle s'occupe elle-même de ses ventilateurs.",
                  erreur=e)
    if raison := tache_demarrage.creer_tache_ventilateurs(commande(dossier), taches):
        return tr("La courbe est suivie, mais elle ne sera pas remise au démarrage de Windows ({raison}).",
                  raison=raison)
    return ""


def commande(dossier: Path) -> list[str]:
    """Au démarrage de Windows : remet la courbe si besoin, puis se termine aussitôt (sans fenêtre)."""
    arguments = ["--ventilateurs", "lancer", "--dossier", str(dossier)]
    if getattr(sys, "frozen", False):
        nom = "gpu-tuner-surveillant.exe" if os.name == "nt" else "gpu-tuner-surveillant"
        return [str(Path(sys.executable).with_name(nom)), *arguments]
    return [sys.executable, "-m", "gpu_tuner.securite.surveillant", *arguments]


def arretes(pilote: PiloteGPU, dossier: Path) -> str:
    """Pourquoi la courbe choisie n'est plus suivie ; « » si tout va bien."""
    choix = lire_choix(dossier)
    if not choix.actif:
        return ""
    if not _bonne_carte(pilote, choix):
        return vent.texte_motif(vent.AUTRE_CARTE)
    assert choix.courbe is not None
    try:
        voulus = GardeVentilateurs(pilote).points(choix.courbe, choix.decalage)
    except RefusReglage:
        return vent.texte_motif(vent.NON_REGLABLES)
    if pilote.points_ventilateurs() == voulus:
        return ""
    v = pilote.ventilateurs()
    return vent.texte_motif(vent.AUTRE_LOGICIEL if v is not None and v.manuel else None)


def retirer_essais(pilote: PiloteGPU, dossier: Path) -> bool:
    """Retire la courbe d'un test (ou d'un refroidissement) coupé net. Faux : la carte n'a pas voulu."""
    essais = dossier / FICHIER_ESSAIS
    if pilote.suit_une_courbe and essais.exists():
        if not GardeVentilateurs(pilote).automatique():
            return False
        essais.unlink(missing_ok=True)
    return True


def remettre_courbe(pilote: PiloteGPU, dossier: Path) -> bool:
    """Remet la courbe choisie si la carte est revenue à la sienne, et retire celle d'un test coupé net. NVIDIA : rien à
    faire. Faux : la carte n'a pas voulu, ou ne répond pas. Ne lève rien."""
    if not pilote.suit_une_courbe:
        return True
    try:
        if not retirer_essais(pilote, dossier):
            return False
        choix = lire_choix(dossier)
        if not choix.actif or not _bonne_carte(pilote, choix):
            return True
        v = pilote.ventilateurs()
        if v is not None and not v.manuel:
            assert choix.courbe is not None
            GardeVentilateurs(pilote).suivre(choix.courbe, choix.decalage)
        return True
    except Exception:  # noqa: BLE001 - refus, ou pilote qui redémarre : la carte s'en occupe, l'onglet le dira
        return False


def remettre_si_libre(pilote: PiloteGPU, dossier: Path) -> bool:
    """Jamais pendant une recherche ou des tests : ils mesurent avec les ventilateurs gérés par la carte, et reposent la
    courbe eux-mêmes à la fin."""
    effacement = vent.Effacement(dossier)
    if not effacement.verrou.prendre():
        return True
    try:
        return remettre_courbe(pilote, dossier)
    finally:
        effacement.finir()


def au_demarrage(dossier: Path) -> int:
    """La tâche de démarrage de Windows."""
    for n in range(ESSAIS_CARTE):
        if n:
            time.sleep(PAUSE_CARTE_S)
        with contextlib.suppress(Exception):  # pilote pas encore prêt
            pilote: Any = sv.ouvrir_pilote(dossier)
            if pilote is not None and pilote.identifier() and remettre_si_libre(pilote, dossier):
                sv.fermer_pilote()
                return 0
        sv.fermer_pilote()
    return 1
