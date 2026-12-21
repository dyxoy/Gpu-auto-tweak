"""Tâche de démarrage de Windows (SPEC.md §2.2 et §12).

Une fois un réglage validé, et seulement si l'utilisateur l'accepte, une tâche le réapplique à
l'ouverture de session (les réglages NVML disparaissent au redémarrage). Elle ne réapplique RIEN :
- après un arrêt anormal du PC ;
- si une recherche était en cours (non terminée dans le journal, même sans essai ouvert) ; une recherche
  en **pause** propre (origine remise et relue) n'empêche pas de remettre un réglage appliqué ensuite par
  l'utilisateur, qui a demandé de le garder ;
- si le pilote a été mis à jour (sauf si l'utilisateur a coché « Même après une mise à jour du pilote » :
  le réglage est alors remis sur la même carte, par la garde, avec les limites du nouveau pilote) ou si la
  carte a changé ;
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
from .bornes import bornes_application, calculer_bornes
from .garde import Garde

# Pourquoi la tâche a décidé ainsi (choix du texte de la notification, systeme/notification.py).
RECHERCHE, AUCUN, SANS_ACCORD, PLANTAGE, PILOTE, CARTE, REFUS, REMIS, REMIS_NOUVEAU_PILOTE = (
    "recherche", "aucun", "sans_accord", "plantage", "pilote", "carte", "refus", "remis", "remis_nouveau_pilote")


@dataclass
class DecisionDemarrage:
    reappliquer: bool
    motif: str
    nouvelle_validation: bool = False
    cause: str = ""


def sans_pilote(empreinte: str) -> str:
    """L'empreinte sans la version du pilote (5e champ de `InfoGPU.empreinte`) : la même carte."""
    champs = str(empreinte or "").split("|")
    return "|".join(champs[:4] + champs[5:]) if len(champs) >= 6 else str(empreinte or "")


def decider(profil: dict | None, empreinte_actuelle: str, arret_anormal: bool, recherche_interrompue: bool,
            accord: bool, garder_pilote: bool = False) -> DecisionDemarrage:
    if recherche_interrompue:
        return DecisionDemarrage(False, "Une recherche a été interrompue : réglages d'origine. Relancez "
                                        "Gpu-auto-tweak pour reprendre (avec confirmation).", True, RECHERCHE)
    if profil is None or not profil.get("valide"):
        return DecisionDemarrage(False, "Aucun profil validé.", cause=AUCUN)
    if not accord:
        return DecisionDemarrage(False, "Application au démarrage non autorisée par l'utilisateur.",
                                 cause=SANS_ACCORD)
    if arret_anormal:
        return DecisionDemarrage(False, "Le PC s'est arrêté anormalement : le réglage n'est pas réappliqué. "
                                        "Une nouvelle validation est demandée.", True, PLANTAGE)
    if profil.get("empreinte") != empreinte_actuelle:
        if sans_pilote(profil.get("empreinte", "")) != sans_pilote(empreinte_actuelle):
            return DecisionDemarrage(False, "La carte graphique a changé depuis la validation : le réglage n'est "
                                            "pas réappliqué.", True, CARTE)
        if garder_pilote:
            return DecisionDemarrage(True, "Pilote mis à jour : réglage réappliqué quand même (option « même "
                                           "après une mise à jour du pilote » cochée).", cause=REMIS_NOUVEAU_PILOTE)
        return DecisionDemarrage(False, "Le pilote a été mis à jour depuis la validation : le réglage n'est "
                                        "pas réappliqué. Une nouvelle validation est demandée.", True, PILOTE)
    return DecisionDemarrage(True, "Réglage validé réappliqué.", cause=REMIS)


def executer_tache(pilote: PiloteGPU, dossier: Path, arret_anormal: bool, accord: bool) -> DecisionDemarrage:
    """Ce que fait la tâche à l'ouverture de session. Toute écriture passe par la garde."""
    chemin_profil = dossier / "profil.json"
    profil = json.loads(chemin_profil.read_text(encoding="utf-8")) if chemin_profil.exists() else None
    journal = lire_journal(dossier / "essais.jsonl")
    # Une recherche non terminée, même sans essai ouvert (PC figé entre deux essais, SPEC.md §16 cas 20).
    interrompue = journal.recherche_en_cours() and not journal.pause_propre()
    info = pilote.identifier()
    d = decider(profil, info.empreinte(), arret_anormal, interrompue, accord,
                garder_pilote=bool(profil and profil.get("garder_maj_pilote")))
    plages = pilote.plages()
    en_cours = journal.origine_en_cours()
    debut = journal.chaine_de_reprise()[-1][0] if en_cours is not None else None
    if en_cours is not None and debut is not None and debut.get("empreinte") == info.empreinte():
        origine = Reglage(en_cours["reglage"])  # l'origine de la recherche interrompue, pas l'état de la carte
    elif profil and profil.get("origine"):
        origine = Reglage(profil["origine"])
    else:
        origine = Reglage({k: p.defaut for k, p in plages.items()})
    from ..modeles import Mode
    if profil and profil.get("mode"):  # résultat d'un mode ou réglage personnalisé
        bornes = bornes_application(info.marque, str(profil["mode"]), plages, origine)
    else:
        bornes = calculer_bornes(info.marque, Mode.OC_UV, plages, origine)
    nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
    garde = Garde(pilote, bornes, None, non_relisibles=nr)
    if d.reappliquer:
        res = garde.appliquer(Reglage(profil["reglage"]))
        if not res.conforme:
            return DecisionDemarrage(False, f"Réapplication refusée ou différente ({res.motif}) : origine remise.",
                                     True, REFUS)
    else:
        garde.restaurer("tâche de démarrage : " + d.motif)
    return d
