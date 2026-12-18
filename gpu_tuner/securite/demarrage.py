"""Tâche de démarrage de Windows (SPEC.md §2.2 et §12).

Une fois un réglage validé, et seulement si l'utilisateur l'accepte, une tâche le réapplique à
l'ouverture de session (les réglages NVML disparaissent au redémarrage). Elle ne réapplique RIEN :
- après un arrêt anormal du PC ;
- si une recherche était en cours (essai interrompu dans le journal) ;
- si le pilote a été mis à jour ou si la carte a changé ;
- si le profil n'est pas validé ou si l'utilisateur n'a pas donné son accord.
Dans ces cas elle remet l'origine (utile pour AMD, dont les réglages survivent au redémarrage)
et demande une nouvelle validation.

La création réelle de la tâche planifiée Windows est faite en partie B (« à tester sur le PC »).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..journal import lire_journal
from ..materiel.base import PiloteGPU
from ..modeles import Reglage
from .bornes import calculer_bornes
from .garde import Garde


@dataclass
class DecisionDemarrage:
    reappliquer: bool
    motif: str
    nouvelle_validation: bool = False


def decider(profil: dict | None, empreinte_actuelle: str, arret_anormal: bool, recherche_interrompue: bool,
            accord: bool) -> DecisionDemarrage:
    if recherche_interrompue:
        return DecisionDemarrage(False, "Une recherche a été interrompue : réglages d'origine. Relancez "
                                        "gpu-tuner pour reprendre (avec confirmation).", True)
    if profil is None or not profil.get("valide"):
        return DecisionDemarrage(False, "Aucun profil validé.")
    if not accord:
        return DecisionDemarrage(False, "Application au démarrage non autorisée par l'utilisateur.")
    if arret_anormal:
        return DecisionDemarrage(False, "Le PC s'est arrêté anormalement : le réglage n'est pas réappliqué. "
                                        "Une nouvelle validation est demandée.", True)
    if profil.get("empreinte") != empreinte_actuelle:
        return DecisionDemarrage(False, "Le pilote ou la carte a changé depuis la validation : le réglage n'est "
                                        "pas réappliqué. Une nouvelle validation est demandée.", True)
    return DecisionDemarrage(True, "Réglage validé réappliqué.")


def executer_tache(pilote: PiloteGPU, dossier: Path, arret_anormal: bool, accord: bool) -> DecisionDemarrage:
    """Ce que fait la tâche à l'ouverture de session. Toute écriture passe par la garde."""
    chemin_profil = dossier / "profil.json"
    profil = json.loads(chemin_profil.read_text(encoding="utf-8")) if chemin_profil.exists() else None
    journal = lire_journal(dossier / "essais.jsonl")
    interrompue = journal.essai_en_cours() is not None
    info = pilote.identifier()
    d = decider(profil, info.empreinte(), arret_anormal, interrompue, accord)
    plages = pilote.plages()
    origine = Reglage(profil["origine"]) if profil and profil.get("origine") else \
        Reglage({k: p.defaut for k, p in plages.items()})
    from ..modeles import Mode
    bornes = calculer_bornes(info.marque, Mode(profil["mode"]) if profil else Mode.OC_UV, plages, origine)
    nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
    garde = Garde(pilote, bornes, None, non_relisibles=nr)
    if d.reappliquer:
        res = garde.appliquer(Reglage(profil["reglage"]))
        if not res.conforme:
            return DecisionDemarrage(False, f"Réapplication refusée ou différente ({res.motif}) : origine remise.",
                                     True)
    else:
        garde.restaurer("tâche de démarrage : " + d.motif)
    return d
