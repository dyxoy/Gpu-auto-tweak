"""Contrôles du dépôt : écritures uniquement par la garde, fichiers requis, hook de développement."""

import json
import re
import subprocess
import sys
import tomllib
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


def test_le_verificateur_lit_aussi_le_programme_en_rust():
    def vues(texte, fichier="conducteur.rs"):
        return len(verifier_ecritures.analyser_rust(texte, fichier))
    assert vues('chercher(&b, c"nvmlDeviceSetFanSpeed_v2")', "nvml.rs") == 0
    assert vues('chercher(&b, c"nvmlDeviceSetFanSpeed_v2")') == 1
    assert vues('chercher(&b, c"nvmlDeviceSetGpcClkVfOffset")', "nvml.rs") == 1  # les ventilateurs, et rien d'autre
    assert vues("carte.imposer(&Jeton(()), 0, 50)") == 1 and vues("&Jeton(())", "garde.rs") == 0
    assert vues("chercher(&b, &nom)", "nvml.rs") == 1 and vues("// Jeton(()) : réservé à la garde") == 0


def test_programme_des_ventilateurs_livre():
    """Il tourne en administrateur : la version d'essai, qui accepte une imitation de NVML, n'est jamais livrée."""
    import compiler_ventilateurs as cv

    assert cv.refus(b"MZ" + bytes(1000)) is None
    assert "essai" in cv.refus(b"..GPU_TUNER_NVML_ESSAI..") and "gros" in cv.refus(bytes(cv.TAILLE_MAX + 1))
    assert cv.RACCOURCI in (cv.RUST / "src" / "systeme" / "mod.rs").read_bytes()
    assert "dependencies" not in tomllib.loads((cv.RUST / "Cargo.toml").read_text(encoding="utf-8"))
    for flux in ("compilation.yml", "publication.yml"):
        texte = (RACINE / ".github" / "workflows" / flux).read_text(encoding="utf-8")
        assert texte.index("pyinstaller inst") < texte.index("compiler_ventilateurs.py dist") < texte.index("ISCC.exe")


def test_depot_complet():
    r = subprocess.run([sys.executable, "scripts/verifier_depot.py", "--ci"], cwd=RACINE, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stdout


def test_dependances_de_l_installateur_figees():
    """L'installateur tourne en administrateur chez les utilisateurs : il ne contient que des paquets connus, vérifiés
    par leur empreinte. Un nouveau besoin de pyproject.toml oublié dans la liste ferait échouer la publication."""
    verrou = (RACINE / "installateur" / "dependances.txt").read_text(encoding="utf-8")
    figes = dict(re.findall(r"^([a-z0-9-]+)==(\S+) \\\n    --hash=sha256:[0-9a-f]{64}", verrou, re.MULTILINE))
    assert len(figes) == len(re.findall(r"^[a-z]", verrou, re.MULTILINE))  # aucun paquet sans empreinte
    projet = tomllib.loads((RACINE / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    for besoin in [*projet["dependencies"], *(b for x in projet["optional-dependencies"].values() for b in x)]:
        nom, signe, version = re.fullmatch(r"([\w-]+)(==|>=)([\d.]+)", besoin).groups()
        fige = figes[nom.lower()]
        assert fige == version if signe == "==" else (
            [int(x) for x in fige.split(".")] >= [int(x) for x in version.split(".")]), besoin
    for flux in ("compilation.yml", "publication.yml"):
        texte = (RACINE / ".github" / "workflows" / flux).read_text(encoding="utf-8")
        assert "pip install --require-hashes --only-binary :all: -r installateur/dependances.txt\n" in texte
        assert texte.count("pip install") == 2 and "pip install --no-deps --no-build-isolation -e .\n" in texte


def test_actions_github_sans_droit_inutile():
    """Seule la publication peut écrire dans le dépôt, et aucun paquet téléchargé ne trouve l'accès sur le disque.
    Les actions sont figées par leur empreinte : une étiquette (« v4 ») peut être déplacée vers du code piraté."""
    import yaml

    for f in (RACINE / ".github" / "workflows").glob("*.yml"):
        flux = yaml.safe_load(f.read_text(encoding="utf-8"))
        publie = f.name == "publication.yml"
        assert flux["permissions"] == ({} if publie else {"contents": "read"}), f.name
        for tache in flux["jobs"].values():
            assert tache.get("permissions") == ({"contents": "write"} if publie else None)
            for etape in tache["steps"]:
                if "uses" in etape:
                    assert re.fullmatch(r"actions/[\w-]+@[0-9a-f]{40}", etape["uses"]), etape["uses"]
                if etape.get("uses", "").startswith("actions/checkout@"):
                    assert etape["with"]["persist-credentials"] is False, f.name
                assert "${{" not in etape.get("run", "")  # un texte de GitHub collé dans une commande serait exécuté


def test_installateur_et_programmes_compiles():
    """Ce que PyInstaller et Inno Setup doivent savoir ; essayé pour de vrai sous Windows par compilation.yml."""
    from gpu_tuner.systeme.windows import OUVERT

    iss = (RACINE / "installateur" / "gpu-tuner.iss").read_text(encoding="utf-8-sig")
    assert f"\nAppMutex={OUVERT}{{param:MISEAJOUR|}}\n" in iss and "\nDisableDirPage=yes\n" in iss
    assert re.search(r"#ifndef SansOutils\nFilename: [^\n]+installer-outils[^\n]+\n#endif", iss)
    spec = (RACINE / "installateur" / "gpu-tuner.spec").read_text(encoding="utf-8")
    assert spec.count("Analysis([") == spec.count("runtime_hooks=AVANT)") == 3
    for flux in ("compilation.yml", "publication.yml"):  # l'installateur d'essai n'est jamais publié
        texte = (RACINE / ".github" / "workflows" / flux).read_text(encoding="utf-8")
        assert texte.count("SansOutils") == (flux == "compilation.yml")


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
