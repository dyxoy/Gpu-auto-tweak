"""Compile le programme des ventilateurs (Rust, dossier `ventilateurs/`) et le pose à côté du logiciel compilé.

    python scripts/compiler_ventilateurs.py dist/gpu-tuner

Il tourne en administrateur : la version livrée ne doit pas savoir charger une autre bibliothèque que celle du pilote NVIDIA.
Le raccourci des essais (`--features essai`) est donc cherché dans le fichier produit.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

RUST = Path(__file__).resolve().parents[1] / "ventilateurs"
NOM = "gpu-tuner-ventilateurs.exe" if os.name == "nt" else "gpu-tuner-ventilateurs"
RACCOURCI = b"GPU_TUNER_NVML_ESSAI"
TAILLE_MAX = 1_000_000  # octets : bien plus gros, une dépendance est entrée sans être voulue


def refus(contenu: bytes) -> str | None:
    if any(r in contenu for r in (RACCOURCI, RACCOURCI.decode().encode("utf-16-le"))):
        return "version d'essai : elle accepte une imitation de NVML"
    if len(contenu) > TAILLE_MAX:
        return f"trop gros : {len(contenu)} octets"
    return None


def main(arguments: list[str]) -> int:
    destination = Path(arguments[0])
    if not destination.is_dir():
        print(f"ERREUR : dossier absent : {destination}")
        return 1
    if subprocess.run(["cargo", "build", "--release", "--locked"], cwd=RUST, check=False).returncode != 0:
        return 1
    produit = RUST / "target" / "release" / NOM
    if raison := refus(produit.read_bytes()):
        print(f"ERREUR : {raison}")
        return 1
    shutil.copy2(produit, destination / NOM)
    print(f"OK : {destination / NOM} ({produit.stat().st_size // 1024} Ko)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
