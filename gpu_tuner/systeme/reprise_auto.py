"""Reprise automatique d'une recherche réelle après un plantage du PC (redémarrage).

Pendant une recherche sur la vraie carte, une tâche planifiée Windows « à l'ouverture de session » relance
Gpu-auto-tweak, une minute après l'ouverture, avec les droits administrateur (`/RL HIGHEST` : pas de demande
d'autorisation à l'écran). Elle est créée au début de la recherche et SUPPRIMÉE à la fin, quelle que soit la
fin (résultat, pause, arrêt, Ctrl+C) : elle ne reste que si le processus est mort avec le PC.

Accord de l'utilisateur : la phrase tapée au début de la recherche vaut pour CETTE recherche seulement. Elle est
notée dans `reprise_auto.json` (dossier de la recherche réelle), avec les chemins des outils. Au lancement
automatique (`reprendre --automatique`), Gpu-auto-tweak reprend sans phrase seulement si ce fichier existe ET si la
dernière session du journal est « interrompue » (jamais une recherche en pause ou terminée), et au plus
`REPRISES_MAX` fois : au-delà, le PC plante sans doute même à l'origine, la recherche s'arrête.

Les réglages NVIDIA s'effacent au redémarrage (vu sur le PC, B2) : la relance démarre toujours de l'origine.
Il faut que la session Windows s'ouvre : si Windows demande un mot de passe ou un code, la reprise attend.

Commandes `schtasks` : /Create /TN /TR /SC ONLOGON /DELAY /RL HIGHEST /F et /Delete /TN /F (documentées par
Microsoft). Statut : testé avec une imitation de schtasks. À tester sur le PC.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..fichiers import ecrire_atomique, lire_json
from ..langue import trt
from .commandes import complete

NOM_TACHE = "gpu-tuner - reprise apres redemarrage"
FICHIER = "reprise_auto.json"
REPRISES_MAX = 5
DELAI_OUVERTURE = "0001:00"  # mmmm:ss après l'ouverture de session : pilote et bureau prêts
LONGUEUR_MAX_TR = 261  # limite de schtasks pour /TR

Executer = Callable[[list[str]], int]


def executer_reel(arguments: list[str]) -> int:
    try:
        return subprocess.run(complete(arguments), capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
    except (OSError, subprocess.TimeoutExpired):
        return -1


def commande_gpu_tuner(base: Path, *arguments: str) -> str:
    """Commande Gpu-auto-tweak lancée par une tâche planifiée (texte de /TR)."""
    if getattr(sys, "frozen", False):  # version installée : gpu-tuner-cli.exe (même lancé depuis l'interface)
        debut = [str(Path(sys.executable).with_name("gpu-tuner-cli.exe"))]
    else:
        debut = [sys.executable, "-m", "gpu_tuner"]
    return subprocess.list2cmdline([*debut, "--dossier", str(base), *arguments])


def commande_relance(base: Path) -> str:
    """Commande lancée par la tâche (texte de /TR)."""
    return commande_gpu_tuner(base, "--hardware", "reprendre", "--automatique")


def creer_tache(base: Path, executer: Executer = executer_reel) -> str:
    """Crée (ou remplace) la tâche. Renvoie « » si c'est fait, sinon la raison."""
    return planifier(NOM_TACHE, commande_relance(base), DELAI_OUVERTURE, executer)


def planifier(nom: str, commande: str, delai: str, executer: Executer) -> str:
    """Tâche « à l'ouverture de session », droits administrateur. Renvoie « » si c'est fait, sinon la raison."""
    if len(commande) > LONGUEUR_MAX_TR:
        return trt("commande trop longue pour une tâche planifiée : {n} caractères", n=len(commande))
    code = executer(["schtasks", "/Create", "/TN", nom, "/TR", commande, "/SC", "ONLOGON",
                     "/DELAY", delai, "/RL", "HIGHEST", "/F"])
    return "" if code == 0 else trt("schtasks a répondu {code}", code=code)


def supprimer_tache(executer: Executer = executer_reel) -> None:
    executer(["schtasks", "/Delete", "/TN", NOM_TACHE, "/F"])


# ---------------------------------------------------------------- accord de l'utilisateur
def noter_accord(dossier: Path, chemins: dict[str, str | None], copie: str | None) -> None:
    ecrire_atomique(dossier / FICHIER, json.dumps({"chemins": chemins, "copie": copie, "reprises": 0},
                                                  ensure_ascii=False))


def lire_accord(dossier: Path) -> dict[str, Any] | None:
    d = lire_json(dossier / FICHIER)
    if d is None:
        return None
    chemins, copie, reprises = d.get("chemins"), d.get("copie"), d.get("reprises")
    return {"chemins": {k: c for k, c in chemins.items() if isinstance(c, str)} if isinstance(chemins, dict) else {},
            # Ce fichier est ouvert à la fin, avec les droits administrateur : le texte du résultat, rien d'autre.
            "copie": copie if isinstance(copie, str) and copie.lower().endswith(".txt") else None,
            "reprises": reprises if type(reprises) is int and reprises >= 0 else REPRISES_MAX}  # inconnu : on arrête


def compter_reprise(dossier: Path, accord: dict[str, Any]) -> int:
    accord["reprises"] += 1
    ecrire_atomique(dossier / FICHIER, json.dumps(accord, ensure_ascii=False))
    return accord["reprises"]


def retirer_accord(dossier: Path) -> None:
    (dossier / FICHIER).unlink(missing_ok=True)
