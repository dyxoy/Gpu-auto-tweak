"""Une seule recherche (ou écriture de réglage) à la fois sur la carte, tous processus confondus.

Sans cela, une fenêtre ouverte pendant la reprise automatique après un plantage pouvait lancer une seconde
recherche sur la même carte : deux moteurs écrivant des réglages différents, dans le même journal.

Verrou du système d'exploitation posé sur un fichier : il disparaît avec le processus, même tué ou emporté par un
plantage du PC (un simple fichier témoin, lui, resterait). Le fichier lui-même ne contient rien.
Windows : `msvcrt.locking` ; Linux (développement) : `fcntl.flock`. À tester sur le PC.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..langue import a_traduire

FICHIER = "verrou"
OCCUPE = a_traduire("Gpu-auto-tweak travaille déjà sur la carte dans une autre fenêtre (par exemple la reprise "
                    "automatique après un plantage). Attendez la fin, ou fermez l'autre fenêtre. Rien n'a été modifié.")


def _bloquer(f: Any) -> None:
    """Lève OSError si un autre tient déjà le verrou."""
    if os.name == "nt":
        import msvcrt

        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)  # type: ignore[attr-defined]
    else:
        import fcntl

        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


class Verrou:
    def __init__(self, dossier: Path, fichier: str = FICHIER) -> None:
        self.chemin = dossier / fichier
        self._f: Any = None

    def prendre(self) -> bool:
        """Vrai si le verrou est à nous (ou l'était déjà)."""
        if self._f is not None:
            return True
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.chemin, "a+b")  # noqa: SIM115 - gardé ouvert tant que le verrou est tenu
        try:
            _bloquer(f)
        except OSError:
            f.close()
            return False
        self._f = f
        return True

    def rendre(self) -> None:
        if self._f is None:
            return
        f, self._f = self._f, None
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)  # type: ignore[attr-defined]
        except OSError:
            pass  # fermé juste après : Windows rend le verrou de toute façon
        finally:
            f.close()

    def __enter__(self) -> bool:
        return self.prendre()

    def __exit__(self, *_: object) -> None:
        self.rendre()


def occupe(dossier: Path, fichier: str = FICHIER) -> bool:
    """Une recherche ou une écriture est en cours, dans ce processus ou un autre."""
    v = Verrou(dossier, fichier)
    try:
        return not v.prendre()
    finally:
        v.rendre()
