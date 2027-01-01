"""Sur GitHub, chaque test raté est aussi écrit en annotation : la raison se lit sur la page de la vérification, sans
ouvrir le journal."""

import os
from typing import Any

import pytest

ANNOTATIONS_MAX = 10  # GitHub n'en garde pas plus par étape
TEXTE_MAX = 3000


@pytest.fixture(autouse=True)
def pawnio_jamais_lance(monkeypatch):
    """Aucun test n'installe un pilote dans Windows, même sur les machines de GitHub."""
    from gpu_tuner.systeme import pawnio

    monkeypatch.setattr(pawnio, "EMPREINTE", "")
    monkeypatch.setattr(pawnio.Pawnio, "_en_recherche", False)


def _ligne(titre: str, texte: str) -> str:
    texte = texte[:TEXTE_MAX].replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    return f"::error title={titre.replace('::', ' ').replace(',', ' ')}::{texte}"  # sans accents : console Windows


def pytest_terminal_summary(terminalreporter: Any) -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    rates = [r for sorte in ("failed", "error") for r in terminalreporter.stats.get(sorte, [])]
    if len(rates) > ANNOTATIONS_MAX:
        reste = rates[ANNOTATIONS_MAX - 1:]
        rates = rates[:ANNOTATIONS_MAX - 1]
        terminalreporter.write_line(_ligne(f"{len(reste)} autres tests en erreur", "\n".join(r.nodeid for r in reste)))
    for r in rates:
        choc = getattr(r.longrepr, "reprcrash", None)
        terminalreporter.write_line(_ligne(r.nodeid, choc.message if choc else str(r.longrepr)))
