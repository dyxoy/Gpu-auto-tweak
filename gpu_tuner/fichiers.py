"""Écriture atomique d'un petit fichier partagé avec un autre processus (surveillant, carte simulée).

Sous Windows, remplacer un fichier qu'un autre processus est en train de lire échoue (« Access is denied »,
PermissionError) : la lecture de Python n'autorise pas la suppression pendant qu'elle tient le fichier ouvert.
Le surveillant lit le signal de vie toutes les 0,2 s pendant que le logiciel principal le réécrit toutes les
0,5 s : la collision finit par arriver sur une longue recherche (vue dans la CI Windows le 19/12/2026, sur
`etat_carte.json`). On retente donc pendant une demi-seconde au plus avant d'abandonner.

Ce n'est pas le temps virtuel du moteur : la pause ne sert qu'à laisser l'autre processus fermer le fichier.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

ESSAIS_REMPLACEMENT = 50
PAUSE_REMPLACEMENT_S = 0.01


def ecrire_atomique(chemin: Path, texte: str) -> None:
    """Écrit `texte` dans un fichier temporaire puis le met à la place de `chemin` (jamais à moitié écrit)."""
    tmp = chemin.with_name(chemin.name + f".{os.getpid()}.tmp")
    tmp.write_text(texte, encoding="utf-8")
    for essai in range(ESSAIS_REMPLACEMENT):
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if essai == ESSAIS_REMPLACEMENT - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(PAUSE_REMPLACEMENT_S)
