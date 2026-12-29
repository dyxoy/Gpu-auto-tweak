"""Cases de l'onglet « Options », gardées dans le dossier des recherches (`options.json`). Jamais touchée : non."""

from __future__ import annotations

from pathlib import Path

from ..fichiers import ecrire_json, lire_json

FICHIER = "options.json"


def lire(dossier: Path, cle: str) -> bool:
    return (lire_json(dossier / FICHIER) or {}).get(cle) is True


def garder(dossier: Path, **choix: bool) -> None:
    ecrire_json(dossier / FICHIER, {**(lire_json(dossier / FICHIER) or {}), **choix})
