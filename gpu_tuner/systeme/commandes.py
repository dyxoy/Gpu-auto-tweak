"""Programmes de Windows lancés par leur chemin complet.

Gpu-auto-tweak tourne en administrateur. Un programme demandé sans chemin (« schtasks ») est cherché par Windows dans
le dossier courant AVANT son propre dossier : un faux schtasks.exe posé dans « Téléchargements » serait lancé avec ces
droits. Le dossier est donné par Windows lui-même (`GetSystemDirectoryW`), pas par une variable qu'un autre programme
peut changer. Statut : testé avec une imitation. À tester sur le PC.
"""

from __future__ import annotations

import ctypes
import os
from collections.abc import Callable
from typing import Any

PROGRAMMES = {
    "schtasks": ("schtasks.exe",),
    "shutdown": ("shutdown.exe",),
    "tasklist": ("tasklist.exe",),
    "powershell": ("WindowsPowerShell", "v1.0", "powershell.exe"),
}
TAILLE_CHEMIN = 260


def powershell(script: str) -> list[str]:
    """Commande PowerShell qui répond en UTF-8, sans le profil de l'utilisateur et avec les seuls modules de Windows :
    il chercherait d'abord dans « Documents », où n'importe quel programme peut poser un faux « ScheduledTasks »."""
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command", "$env:PSModulePath = $PSHOME + '\\Modules'; "
            "[Console]::OutputEncoding = [Text.Encoding]::UTF8; " + script]


def dossier_systeme(kernel32: Any = None) -> str:
    try:
        k = kernel32 if kernel32 is not None else ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        tampon = ctypes.create_unicode_buffer(TAILLE_CHEMIN)
        if 0 < k.GetSystemDirectoryW(tampon, TAILLE_CHEMIN) < TAILLE_CHEMIN:
            return tampon.value
    except (OSError, AttributeError):
        pass
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")


def complete(commande: list[str], systeme: str = os.name,
             dossier: Callable[[], str] = dossier_systeme) -> list[str]:
    """La même commande, le programme de Windows remplacé par son chemin complet (hors de Windows : inchangée)."""
    morceaux = PROGRAMMES.get(commande[0])
    if systeme != "nt" or morceaux is None:
        return commande
    return [os.path.join(dossier(), *morceaux), *commande[1:]]
