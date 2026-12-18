"""Vérifie que TOUTE écriture de réglage passe par le module de sécurité (SPEC.md §12).

Règles contrôlées par analyse du code (AST) :
1. `ecrire_reglage(...)` et `restaurer_origine(...)` d'un pilote ne sont appelées que depuis
   `gpu_tuner/securite/garde.py` (et, pour l'enchaînement interne, depuis l'adaptateur lui-même).
2. Les fonctions d'écriture des bibliothèques (NVML `nvmlDeviceSet*`/`nvmlDeviceReset*`, ADLX `Set*`,
   `ResetToFactory`) ne sont appelées que dans les adaptateurs `materiel/` et leurs imitations.

Code de sortie 0 si tout est conforme, 1 sinon (liste des violations).
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
PAQUET = RACINE / "gpu_tuner"
METHODES_PILOTE = {"ecrire_reglage", "restaurer_origine"}
ADLX_ECRITURE = {"SetGPUMaxFrequency", "SetGPUVoltage", "SetMaxVRAMFrequency", "SetPowerLimit", "ResetToFactory",
                 "SetGPUMinFrequency", "SetMemoryTimingDescription", "SetTDCLimit"}
AUTORISES_PILOTE = {"gpu_tuner/securite/garde.py", "gpu_tuner/materiel/amd_adlx.py",
                    "gpu_tuner/materiel/nvidia_nvml.py"}
AUTORISES_BIBLIOTHEQUE = ("gpu_tuner/materiel/nvidia_nvml.py", "gpu_tuner/materiel/amd_adlx.py",
                          "gpu_tuner/materiel/simulation/")


def ecriture_bibliotheque(nom: str) -> bool:
    return nom.startswith(("nvmlDeviceSet", "nvmlDeviceReset")) or nom in ADLX_ECRITURE


def analyser(fichier: Path, relatif: str) -> list[str]:
    violations = []
    arbre = ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier))
    for noeud in ast.walk(arbre):
        if not isinstance(noeud, ast.Call):
            continue
        f = noeud.func
        nom = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
        if nom is None:
            continue
        if nom in METHODES_PILOTE and relatif not in AUTORISES_PILOTE:
            violations.append(f"{relatif}:{noeud.lineno} appelle {nom}() hors du module de sécurité")
        if ecriture_bibliotheque(nom) and not relatif.startswith(AUTORISES_BIBLIOTHEQUE):
            violations.append(f"{relatif}:{noeud.lineno} appelle {nom}() hors des adaptateurs matériels")
    return violations


def verifier(dossier: Path = PAQUET) -> list[str]:
    violations = []
    for f in sorted(dossier.rglob("*.py")):
        relatif = f.relative_to(RACINE).as_posix() if f.is_relative_to(RACINE) else f.name
        violations += analyser(f, relatif)
    return violations


def main() -> int:
    v = verifier()
    for x in v:
        print("VIOLATION :", x)
    if not v:
        print("OK : toutes les écritures de réglage passent par gpu_tuner/securite/garde.py")
    return 1 if v else 0


if __name__ == "__main__":
    sys.exit(main())
