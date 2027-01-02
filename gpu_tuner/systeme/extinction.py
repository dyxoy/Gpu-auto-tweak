"""Case « Éteindre le PC quand c'est fini » (demande de l'utilisateur, 22/12/2026 ; SPEC.md §15 bis).

- Décochée à chaque recherche. Cochée, l'accord est noté (`FICHIER`) : si le PC plante et redémarre, la reprise
  automatique (interface/materiel.py) l'éteint aussi à la fin.
- Avant d'éteindre : compte à rebours de `DELAI_S`, qu'on peut annuler. Une pause ou un arrêt demandé par
  l'utilisateur n'éteint jamais le PC.
- Le texte de fin est gardé (`FICHIER_FIN`) et montré à la prochaine ouverture de la fenêtre.

`shutdown /s /t 0` : arrêt complet, sans `/hybrid` (démarrage rapide). Le délai reste à 0 exprès : d'après Microsoft,
un délai plus grand force la fermeture des applications (`/f`), et un document non enregistré serait perdu.
Statut : testé avec une imitation. À tester sur le PC.
"""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable
from pathlib import Path

from ..fichiers import ecrire_atomique
from ..langue import trt
from .reprise_auto import Executer, executer_reel

DELAI_S = 60
FICHIER = "eteindre_a_la_fin"
FICHIER_FIN = "fin_avant_extinction.txt"
# Reprise automatique : clavier ou souris utilisés depuis moins longtemps que cela, quelqu'un est là : pas d'extinction.
PRESENCE_S = 5 * 60.0

Eteindre = Callable[[], str]


def eteindre(executer: Executer = executer_reel, systeme: str = os.name) -> str:
    """Éteint le PC. Renvoie « » si Windows a accepté, sinon la raison."""
    if systeme != "nt":
        return trt("Windows seulement")
    code = executer(["shutdown", "/s", "/t", "0"])
    return "" if code == 0 else trt("code {code}", code=code)


def noter(dossier: Path, oui: bool) -> None:
    if oui:
        with contextlib.suppress(OSError):  # disque plein : la case vaut pour cette fenêtre, pas après un plantage
            ecrire_atomique(dossier / FICHIER, "oui")
    else:
        (dossier / FICHIER).unlink(missing_ok=True)


def demandee(dossier: Path) -> bool:
    return (dossier / FICHIER).is_file()


def noter_fin(dossier: Path, texte: str) -> None:
    with contextlib.suppress(OSError):  # disque plein : le PC s'éteint quand même
        ecrire_atomique(dossier / FICHIER_FIN, texte)


def reprendre_fin(dossier: Path) -> str:
    """Le texte de la dernière fin avant extinction (« » : rien), montré une seule fois."""
    try:
        texte = (dossier / FICHIER_FIN).read_text(encoding="utf-8").strip()
        (dossier / FICHIER_FIN).unlink()
    except (OSError, ValueError):
        return ""
    return texte
