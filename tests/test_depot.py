"""Contrôles du dépôt : écritures uniquement par la garde, fichiers requis, hook de développement."""

import json
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))

import verifier_ecritures  # noqa: E402


def test_toutes_les_ecritures_passent_par_la_garde():
    assert verifier_ecritures.verifier() == []


def test_le_verificateur_detecte_une_ecriture_hors_garde(tmp_path):
    f = tmp_path / "mauvais.py"
    f.write_text("def f(pilote, n, h):\n    pilote.ecrire_reglage(None, {})\n    n.nvmlDeviceSetGpcClkVfOffset(h, 9)\n"
                 "    gfx.SetGPUVoltage(800)\n", encoding="utf-8")
    v = verifier_ecritures.analyser(f, "gpu_tuner/moteur.py")
    assert len(v) == 3


def test_depot_complet():
    r = subprocess.run([sys.executable, "scripts/verifier_depot.py", "--ci"], cwd=RACINE, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stdout


def hook(commande: str) -> str | None:
    entree = json.dumps({"tool_name": "Bash", "tool_input": {"command": commande}})
    r = subprocess.run([sys.executable, ".claude/hooks/garde_materiel.py"], cwd=RACINE, input=entree,
                       capture_output=True, text=True)
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else None


def test_hook_bloque_le_materiel_et_laisse_le_reste():
    for c in ["nvidia-smi -q", "python -m gpu_tuner --hardware diagnostic", "winget install X",
              'python -c "import pynvml; pynvml.nvmlDeviceSetGpcClkVfOffset(h, 1)"', "FurMark.exe --demo x",
              "py outils_pc\\essai_nvml.py", 'python -c "from adlx import ADLX"',
              "supertuxkart.exe --benchmark", "SuperTuxKart --benchmark"]:
        assert hook(c) == "deny", c
    for c in ["python -m pytest -q", "ruff check .", "git status", "python -m gpu_tuner diagnostic",
              "python -m pytest tests/test_jeu_supertuxkart.py"]:
        assert hook(c) is None, c
