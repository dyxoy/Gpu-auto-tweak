"""Vérifie que le dépôt contient les fichiers attendus et qu'ils sont bien formés.

python scripts/verifier_depot.py        → fichiers présents, manifeste des outils valide, protections en place
python scripts/verifier_depot.py --ci   → en plus : workflows GitHub Actions et modèles de tickets lisibles (YAML)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

REQUIS = ["README.md", "README.fr.md", "docs/TRADUCTIONS.md", "installateur/langues/LICENCE-InnoSetup.txt",
          ".github/notes/demo.md", ".github/notes/version.md", "LICENSE", "NOTICE", "OUTILS_EXTERNES.md", "CONTRIBUTING.md", "SPEC.md", "TESTS_PC.md",
          "CLAUDE.md", ".claude/settings.json", ".claude/hooks/garde_materiel.py", "donnees/outils.toml",
          "donnees/validations.toml", ".github/ISSUE_TEMPLATE/rapport_bug.yml",
          ".github/ISSUE_TEMPLATE/carte_validee.yml", "installateur/gpu-tuner.iss", "installateur/gpu-tuner.spec", "ventilateurs/Cargo.lock", "ventilateurs/rust-toolchain.toml",
          "donnees/LICENCES_OUTILS.txt", "donnees/polices/OFL-chakrapetch.txt", "donnees/polices/OFL-titilliumweb.txt",
          *(f"donnees/licences/{f}.txt" for f in ("LGPL-3.0", "LGPL-2.1", "Python", "Rust", "nvidia-ml-py", "amd-adlx"))]


def verifier(ci: bool) -> list[str]:
    erreurs = [f"fichier manquant : {f}" for f in REQUIS if not (RACINE / f).exists()]
    if "GNU GENERAL PUBLIC LICENSE" not in (RACINE / "LICENSE").read_text(encoding="utf-8")[:200]:
        erreurs.append("LICENSE n'est pas le texte de la GPL")
    try:
        from gpu_tuner.installation.manifeste import charger
        charger(RACINE / "donnees" / "outils.toml")
    except Exception as e:  # noqa: BLE001
        erreurs.append(f"donnees/outils.toml invalide : {e}")
    reglages = json.loads((RACINE / ".claude/settings.json").read_text(encoding="utf-8"))
    if not reglages.get("hooks", {}).get("PreToolUse") or not reglages.get("permissions", {}).get("deny"):
        erreurs.append(".claude/settings.json : hook PreToolUse ou règles deny absents")
    if ci:
        import yaml
        for f in [*RACINE.glob(".github/workflows/*.yml"), *RACINE.glob(".github/ISSUE_TEMPLATE/*.yml")]:
            try:
                d = yaml.safe_load(f.read_text(encoding="utf-8"))
            except yaml.YAMLError as e:
                erreurs.append(f"{f.relative_to(RACINE)} : YAML invalide ({e})")
                continue
            if "workflows" in f.parts and not (isinstance(d, dict) and "jobs" in d):
                erreurs.append(f"{f.relative_to(RACINE)} : pas de « jobs »")
    return erreurs


def main() -> int:
    erreurs = verifier("--ci" in sys.argv)
    for e in erreurs:
        print("ERREUR :", e)
    if not erreurs:
        print("OK : dépôt complet" + (" (workflows et modèles vérifiés)" if "--ci" in sys.argv else ""))
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
