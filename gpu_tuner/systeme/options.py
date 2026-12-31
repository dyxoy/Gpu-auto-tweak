"""Choix de l'onglet « Options », gardés dans le dossier des recherches (`options.json`). Case jamais touchée : non."""

from __future__ import annotations

from pathlib import Path

from ..fichiers import ecrire_json, lire_json

FICHIER = "options.json"


def lire(dossier: Path, cle: str) -> bool:
    return (lire_json(dossier / FICHIER) or {}).get(cle) is True


def lire_texte(dossier: Path, cle: str) -> str:
    texte = (lire_json(dossier / FICHIER) or {}).get(cle)
    return texte if isinstance(texte, str) else ""


def garder(dossier: Path, **choix: bool | str) -> None:
    ecrire_json(dossier / FICHIER, {**(lire_json(dossier / FICHIER) or {}), **choix})
