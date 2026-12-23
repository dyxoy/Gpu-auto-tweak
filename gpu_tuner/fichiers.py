"""Écriture atomique d'un petit fichier partagé avec un autre processus (surveillant, carte simulée).

Sous Windows, remplacer un fichier qu'un autre processus est en train de lire échoue (« Access is denied »,
PermissionError) : la lecture de Python n'autorise pas la suppression pendant qu'elle tient le fichier ouvert.
Le surveillant lit le signal de vie toutes les 0,2 s pendant que le logiciel principal le réécrit toutes les
0,5 s : la collision finit par arriver sur une longue recherche (vue dans la CI Windows le 19/12/2026, sur
`etat_carte.json`). On retente donc pendant une demi-seconde au plus avant d'abandonner.

Ce n'est pas le temps virtuel du moteur : la pause ne sert qu'à laisser l'autre processus fermer le fichier.
"""

from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

ESSAIS_REMPLACEMENT = 50
PAUSE_REMPLACEMENT_S = 0.01


def lire_json(chemin: Path) -> dict[str, Any] | None:
    """Un fichier gardé (profil, résultat, accord…), ou None : absent, ou abîmé. Le PC plante exprès pendant les
    recherches : un fichier peut rester vide, coupé ou rempli de zéros, et ne doit jamais empêcher le logiciel de
    s'ouvrir. Le contenu, lui, reste à vérifier par l'appelant."""
    for essai in range(ESSAIS_REMPLACEMENT):
        try:
            d = json.loads(chemin.read_text(encoding="utf-8"), parse_constant=_refuser)
        except PermissionError:  # Windows : fichier tenu un instant par un autre programme (antivirus)
            if essai == ESSAIS_REMPLACEMENT - 1:
                return None
            time.sleep(PAUSE_REMPLACEMENT_S)
            continue
        except (OSError, ValueError, RecursionError):
            return None
        return d if isinstance(d, dict) else None
    return None


def chemin_lisible(chemin: Path) -> str:
    """« %LOCALAPPDATA%\\gpu-tuner\\… » : l'Explorateur le comprend, et le nom de la personne n'est pas dans la capture
    d'écran envoyée à quelqu'un d'autre."""
    personnel = os.environ.get("LOCALAPPDATA")
    return str(chemin).replace(personnel, "%LOCALAPPDATA%") if personnel else str(chemin)


def _refuser(texte: str) -> Any:
    raise ValueError(f"nombre impossible : {texte}")  # NaN, Infinity : acceptés par Python, jamais écrits par nous


def ecrire_json(chemin: Path, donnees: Any) -> None:
    """Un fichier gardé (profil, résultat) : jamais à moitié écrit, et vraiment sur le disque au retour (un PC qui
    plante juste après laisserait sinon un fichier vide)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    ecrire_atomique(chemin, json.dumps(donnees, ensure_ascii=False, indent=2), synchroniser=True)


def ecrire_atomique(chemin: Path, texte: str, synchroniser: bool = False) -> None:
    """Écrit `texte` dans un fichier temporaire puis le met à la place de `chemin` (jamais à moitié écrit)."""
    tmp = chemin.with_name(chemin.name + f".{os.getpid()}-{threading.get_ident()}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            f.write(texte)
            if synchroniser:
                f.flush()
                os.fsync(f.fileno())
    except OSError:  # disque plein : `chemin` garde son ancien contenu, le fichier temporaire ne traîne pas
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        raise
    for essai in range(ESSAIS_REMPLACEMENT):
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if essai == ESSAIS_REMPLACEMENT - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(PAUSE_REMPLACEMENT_S)
