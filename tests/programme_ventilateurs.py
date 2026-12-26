"""Le vrai programme des ventilateurs (Rust, dossier `ventilateurs/`) compilé pour les essais, relié à une carte imitée dont
l'état tient dans quelques fichiers (`ventilateurs/faux_nvml`). Cette version d'essai n'est jamais livrée."""

from __future__ import annotations

import functools
import os
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.materiel.simulation.carte import CarteSimulee

RUST = Path(__file__).resolve().parents[1] / "ventilateurs"
CIBLE = RUST / "target" / "essai"
WINDOWS = os.name == "nt"


@functools.cache
def construire() -> tuple[Path, Path]:
    """(programme, imitation de NVML). Sans Rust sur ce PC : tests sautés, sauf sur GitHub."""
    if shutil.which("cargo") is None and os.environ.get("GITHUB_ACTIONS") != "true":
        pytest.skip("Rust n'est pas installé (https://rustup.rs)")
    r = subprocess.run(["cargo", "build", "--locked", "--workspace", "--features", "essai", "--target-dir", str(CIBLE)],
                       cwd=RUST, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr[-3000:]
    noms = ("gpu-tuner-ventilateurs.exe", "faux_nvml.dll") if WINDOWS else ("gpu-tuner-ventilateurs", "libfaux_nvml.so")
    return CIBLE / "debug" / noms[0], CIBLE / "debug" / noms[1]


def attendre(condition: Callable[[], bool], secondes: float = 10.0) -> bool:
    fin = time.monotonic() + secondes
    while not condition():
        if time.monotonic() > fin:
            return False
        time.sleep(0.01)
    return True


class CarteEssai:
    """La carte vue par l'essai. Elle a la même identité que celle de l'imitation."""

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "lectures").touch()
        self.temperature = 70

    def _lire(self, nom: str, sinon: str) -> str:
        for _ in range(200):
            try:
                if t := (self.dossier / nom).read_text().strip():
                    return t
            except FileNotFoundError:
                return sinon
            except OSError:  # tenu à l'instant par l'autre programme (Windows)
                pass
            time.sleep(0.005)
        raise AssertionError(f"{nom} illisible")

    @property
    def temperature(self) -> int:
        return int(self._lire("temperature", "50"))

    @temperature.setter
    def temperature(self, t: int) -> None:
        (self.dossier / "temperature").write_text(str(t))

    @property
    def ventilateur(self) -> int:
        return int(self._lire("ventilateur", "-1"))

    @ventilateur.setter
    def ventilateur(self, v: int) -> None:
        (self.dossier / "ventilateur").write_text(str(v))

    @property
    def appels(self) -> list[str]:
        return self._lire("appels", "").splitlines()

    def lectures(self) -> int:
        """Combien de fois la température a été lue, tous programmes confondus."""
        return (self.dossier / "lectures").stat().st_size

    def suit(self, vitesse: int, secondes: float = 30.0) -> bool:
        return attendre(lambda: self.ventilateur == vitesse, secondes)

    def vue_par_le_logiciel(self) -> CarteSimulee:
        """La même carte pour `NvmlSimule`, l'imitation en Python."""
        carte = creer_scenario("nvidia-rtx50", 1)
        carte.pci_id, carte.sous_systeme, carte.bios = "10de:2f04", "1043:1234", "98.05.36.00.01"
        carte.uuid = "GPU-00000000-essai"
        ici = self
        ventilateur = property(lambda _: ici.ventilateur, lambda _, v: setattr(ici, "ventilateur", v))
        carte.__class__ = type("CarteDansDesFichiers", (CarteSimulee,), {"ventilateur": ventilateur})
        return carte
