"""Publication : inclut memtest_vulkan (licence zlib, redistribution permise) dans le dossier compilé.

Usage (publication.yml, après PyInstaller, avant Inno Setup) :
    python scripts/outils_inclus.py dist/gpu-tuner/outils

Le fichier est pris dans la version officielle du compte de l'éditeur sur GitHub, et le PROGRAMME n'est
gardé que si son empreinte est celle de la version testée (donnees/outils.toml). La licence de l'éditeur
est copiée à côté. Échec = code 1 : pas de version publiée sans lui.
"""

from __future__ import annotations

import os
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gpu_tuner.installation.automatique import OutilsIndisponibles, gestionnaire_reel, inclure  # noqa: E402
from gpu_tuner.installation.gestionnaire import ErreurTelechargement, HorsLigne  # noqa: E402
from gpu_tuner.installation.reseau import TelechargeurHttps  # noqa: E402

# Licence du dépôt de l'éditeur, à la version incluse (best effort : la licence zlib ne l'exige pas pour un
# programme compilé, mais elle est jointe par correction).
LICENCE = "https://raw.githubusercontent.com/GpuZelenograd/memtest_vulkan/v0.5.0/LICENSE"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        programme = inclure(Path(argv[0]), partial(gestionnaire_reel, jeton=os.environ.get("GITHUB_TOKEN", "")))
    except OutilsIndisponibles as e:
        print(e)
        return 1
    print(f"Inclus : {programme}")
    try:
        TelechargeurHttps().telecharger(LICENCE, programme.parent / "LICENSE.txt")
    except (HorsLigne, ErreurTelechargement) as e:
        print(f"Licence non copiée ({e}) : voir LICENCES_OUTILS.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
