"""Texte affiché pendant une recherche : un caractère que la sortie ne connaît pas ne l'arrête jamais (29/12/2026 : fenêtre
rouverte par une mise à jour, « → » impossible en cp1252)."""

from __future__ import annotations

import io
import subprocess
import sys

import pytest

from gpu_tuner.interface import materiel
from gpu_tuner.systeme import mise_a_jour

# La vraie entrée du programme, sauf la carte ; la note dit ce que la sortie était, puis ce qu'elle est.
FENETRE = """
import sys
from pathlib import Path
from gpu_tuner.interface import gui
avant = sys.stdout.encoding
def carte(app):
    print("essai 1 → stable ≥ 60 °C", flush=True)
    Path(sys.argv[2], "note.txt").write_text(f"{avant} {sys.stdout.encoding}", encoding="utf-8")
    return 0
gui._vraie_carte, gui.EDITION_PUBLIEE = carte, True
sys.exit(gui.main())
"""


def test_fenetre_rouverte_par_une_mise_a_jour(tmp_path, monkeypatch):
    """Lancée exactement comme après une mise à jour. Windows donne de lui-même cp1252 ; ailleurs, il est imposé."""
    if sys.platform != "win32":
        monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    else:
        monkeypatch.delenv("PYTHONIOENCODING", raising=False)
        monkeypatch.delenv("PYTHONUTF8", raising=False)
    p = mise_a_jour.ouvrir_nouvelle(tmp_path, sys.executable, lambda a, **o: subprocess.Popen(
        [*a, "-c", FENETRE, "--dossier", str(tmp_path)], **o))
    assert p.wait(60) == 0
    avant, apres = (tmp_path / "note.txt").read_text(encoding="utf-8").split()
    assert avant.lower() == "cp1252" and apres == "utf-8"


class _Fermee(io.StringIO):
    def write(self, texte):
        raise OSError("console fermée")

    def flush(self):
        raise OSError("console fermée")


@pytest.mark.parametrize("ecran", ["cp1252", "fermée", "close", None])
def test_ecran_incapable_la_copie_continue(tmp_path, ecran):
    flux = io.TextIOWrapper(io.BytesIO(), encoding="cp1252") if ecran == "cp1252" else _Fermee() if ecran == "fermée" else None
    if ecran == "close":
        flux = io.StringIO()
        flux.close()
    c = materiel._Copie(flux, tmp_path / "sortie.txt", False)
    print("essai 1 → stable", file=c, flush=True)
    print("nom illisible \udc80", file=c)
    print("la suite", file=c)
    c.fermer()
    texte = (tmp_path / "sortie.txt").read_text(encoding="utf-8")
    assert "essai 1 → stable" in texte and "la suite" in texte
