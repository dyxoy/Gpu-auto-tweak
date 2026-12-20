"""Remise du réglage appliqué à chaque démarrage de Windows (SPEC.md §12 et §15 bis).

Les réglages NVIDIA s'effacent au redémarrage (vu sur le PC, B2). Si l'utilisateur l'accepte en appliquant un
résultat (« Mes résultats »), une tâche planifiée « à l'ouverture de session » lance
`gpu-tuner --hardware demarrage` avec les droits administrateur. Cette commande ne remet RIEN :
- si le résultat n'est plus appliqué (« Revenir aux réglages d'origine ») ou sans l'accord noté ;
- après un arrêt anormal du PC, si une recherche est interrompue, si le pilote ou la carte ont changé
  (`securite/demarrage.decider`) : l'origine est remise et une revalidation est demandée.

Commandes `schtasks` : les mêmes que la reprise automatique (`reprise_auto`). La tâche est supprimée par
« Revenir aux réglages d'origine » et par la désinstallation. Statut : testé avec une imitation de schtasks.
À tester sur le PC.
"""

from __future__ import annotations

from pathlib import Path

from .reprise_auto import LONGUEUR_MAX_TR, Executer, commande_gpu_tuner, executer_reel

NOM_TACHE = "gpu-tuner - reglage au demarrage"
DELAI_OUVERTURE = "0000:30"  # le pilote est prêt une fois la session ouverte


def commande(base: Path) -> str:
    return commande_gpu_tuner(base, "--hardware", "demarrage")


def creer_tache(base: Path, executer: Executer = executer_reel) -> str:
    """Crée (ou remplace) la tâche. Renvoie « » si c'est fait, sinon la raison."""
    tr = commande(base)
    if len(tr) > LONGUEUR_MAX_TR:
        return f"commande trop longue pour une tâche planifiée ({len(tr)} caractères)"
    code = executer(["schtasks", "/Create", "/TN", NOM_TACHE, "/TR", tr, "/SC", "ONLOGON",
                     "/DELAY", DELAI_OUVERTURE, "/RL", "HIGHEST", "/F"])
    return "" if code == 0 else f"schtasks a répondu {code}"


def supprimer_tache(executer: Executer = executer_reel) -> None:
    executer(["schtasks", "/Delete", "/TN", NOM_TACHE, "/F"])
