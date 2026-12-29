"""Tests du PC intégrés au logiciel (`gpu-tuner-cli tests-pc`) : LECTURE SEULE.

Ici, PowerShell, la bibliothèque NVIDIA et NVAPI sont remplacés par des imitations : rien de réel n'est lancé.
Le vrai fonctionnement sous Windows reste à tester sur le PC.
"""

from __future__ import annotations

import json
import os
import re
import types

from gpu_tuner.interface import cli
from gpu_tuner.materiel import lecture_pc


class FauxNvml(types.SimpleNamespace):
    """Imite pynvml : chaque fonction appelée est notée ; aucune fonction d'écriture n'existe."""

    def __init__(self):
        super().__init__(NVML_CLOCK_GRAPHICS=0, NVML_CLOCK_MEM=2, NVML_TEMPERATURE_GPU=0, NVML_PSTATE_0=0,
                         nvmlClockOffset_v1=1)
        self.appels: list[str] = []

    def __getattr__(self, nom):
        if nom.startswith("__"):
            raise AttributeError(nom)
        if not nom.startswith("nvml") or nom.startswith(("nvmlDeviceSet", "nvmlDeviceReset")):
            raise AttributeError(nom)  # pas de c_nvmlClockOffset_t : la nouvelle API est notée en erreur

        def f(*args):
            self.appels.append(nom)
            return {"nvmlDeviceGetCount": 1, "nvmlDeviceGetName": "NVIDIA GeForce RTX 5070",
                    "nvmlSystemGetDriverVersion": "999.99", "nvmlDeviceGetPowerUsage": 25_000,
                    "nvmlDeviceGetPowerManagementLimitConstraints": [150_000, 250_000]}.get(nom, 0)
        return f


def test_lecture_nvml_seulement_des_lectures():
    n = FauxNvml()
    sortie = lecture_pc.lire_nvml(n)
    assert sortie["pilote"] == "999.99"
    carte = sortie["cartes"][0]
    assert carte["nom"] == "NVIDIA GeForce RTX 5070" and carte["puissance_w"] == 25.0
    assert carte["bornes_puissance_w"] == [150.0, 250.0]
    assert str(carte["decalage_gpu_api_r555"]).startswith("ERREUR")  # une lecture ratée n'arrête pas les autres
    lectures = {a for a in n.appels if a not in ("nvmlInit", "nvmlShutdown")}
    assert lectures and all(re.match(r"nvml(Device|System)Get", a) for a in lectures), lectures
    assert n.appels[0] == "nvmlInit" and n.appels[-1] == "nvmlShutdown"


def test_lecture_seule_note_les_erreurs():
    def absente():
        raise OSError("nvapi64.dll introuvable")
    r = lecture_pc.lecture_seule(nvml=lambda: {"pilote": "1"}, nvapi=absente)
    assert r["nvml"] == {"pilote": "1"}
    assert r["tension_nvapi_mV"].startswith("ERREUR: OSError")


def test_commandes_powershell_en_lecture():
    for script in (lecture_pc.TEST1_POWERSHELL, lecture_pc.TEST4_POWERSHELL):
        sans_textes = re.sub(r"'[^']*'", "''", script)  # 'Microsoft-Windows-WHEA-Logger' n'est pas une commande
        verbes = set(re.findall(r"\b([A-Z][a-z]+)-[A-Z]", sans_textes))
        assert verbes <= {"Get", "Select", "Format", "Out"}, verbes


def test_rapport_complet_et_seulement_des_lectures(tmp_path):
    lancees: list[list[str]] = []

    def executer(commande):
        lancees.append(commande)
        return {"nvidia-smi": "Clocks ...", "winget": "v1.9"}.get(commande[0], "RTX 5070  999.99")

    fichier = lecture_pc.tests_pc(tmp_path, executer=executer, trouver=lambda nom: True,
                                  lecture=lambda: {"nvml": {"pilote": "999.99"}}, afficher=lambda t: None,
                                  diagnostic=lambda: {"fonctions_decalage": {"decalage_gpu_mhz": "R555+"}},
                                  amd=lambda: {"nombre_de_cartes": 1, "cartes": [{"nom": "AMD Radeon(TM) Graphics"}]})
    texte = fichier.read_text(encoding="utf-8")
    assert "R555+" in texte and "AMD Radeon(TM) Graphics" in texte
    for i in range(1, 8):
        assert f"===== Test {i} :" in texte
    assert "Clocks ..." in texte and "v1.9" in texte and "999.99" in texte
    assert json.loads((tmp_path / "05_lecture.json").read_text(encoding="utf-8")) == {"nvml": {"pilote": "999.99"}}
    autorisees = [lecture_pc.powershell(lecture_pc.TEST1_POWERSHELL),
                  ["nvidia-smi", "-q", "-d", "CLOCK,POWER,TEMPERATURE,PERFORMANCE"], ["winget", "--version"],
                  lecture_pc.powershell(lecture_pc.TEST4_POWERSHELL)]
    assert lancees == autorisees


def test_outils_absents_et_erreur_ne_bloquent_pas(tmp_path):
    def executer(commande):
        raise RuntimeError("PowerShell en panne")

    fichier = lecture_pc.tests_pc(tmp_path, executer=executer, trouver=lambda nom: None,
                                  lecture=lambda: {"python": "3.12"}, afficher=lambda t: None,
                                  diagnostic=lambda: (_ for _ in ()).throw(RuntimeError("pas de carte")),
                                  amd=lambda: (_ for _ in ()).throw(ModuleNotFoundError("adlx")))
    texte = fichier.read_text(encoding="utf-8")
    assert "nvidia-smi introuvable" in texte and "winget introuvable" in texte
    assert texte.count("ERREUR : RuntimeError") == 3 and "===== Test 6" in texte
    assert "ERREUR : ModuleNotFoundError" in texte  # PC sans pilote AMD : noté, le rapport est complet


def test_diagnostic_gpu_tuner_comme_la_rtx_5070():
    """Test 6 : l'adaptateur réel, branché ici sur l'imitation d'une carte comme la RTX 5070 ; rien n'est écrit."""
    from gpu_tuner.materiel.simulation import creer_scenario
    from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
    carte = creer_scenario("nvidia-rtx50", 1)
    d = lecture_pc.diagnostic_gpu_tuner(NvmlSimule([carte]), tension=lambda: 965.0)
    assert d["prise_en_charge"] is True
    assert set(d["fonctions_decalage"].values()) == {"R555+ (ClockOffsets)"}
    assert d["plages_pilote [min, max, pas, defaut]"]["decalage_gpu_mhz"][:2] == [-1000, 1000]
    assert d["capacites"]["tension"] == "oui" and d["capteurs"]["tension_mv"] == 965.0
    bornes = d["bornes_de_recherche [min, max, pas, defaut]"]
    assert set(bornes) == {"oc", "oc-uv", "uv"} and all("regle" in b for b in bornes.values())
    assert bornes["oc"]["decalage_gpu_mhz"][:2] == [0, 500]  # nos bornes, plus prudentes que le pilote
    assert bornes["oc"]["decalage_vram_mhz"][:2] == [0, 3000]
    assert bornes["oc"]["plafond_gpu_mhz"][:2] == [0, 0]  # mode 1 : aucun plafond
    assert bornes["uv"]["decalage_vram_mhz"][:2] == [0, 0]  # mode 3 : VRAM d'origine
    p = d["reglage_actuel"]["limite_puissance_w"]
    for mode in ("oc", "oc-uv", "uv"):  # déjà au maximum du fabricant : figée partout
        assert bornes[mode]["limite_puissance_w"][:2] == [p, p]
    json.dumps(d)  # tout est enregistrable dans le fichier texte
    assert carte.appels_ecriture == []


def test_commande_cli_tests_pc(tmp_path, monkeypatch, capsys):
    appel = {}

    def faux_tests(dossier, **kw):
        appel["dossier"] = dossier
        f = dossier / "resultats_partie1.txt"
        dossier.mkdir(parents=True, exist_ok=True)
        f.write_text("ok", encoding="utf-8")
        return f

    monkeypatch.setattr(lecture_pc, "tests_pc", faux_tests)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    sortie = tmp_path / "res"
    code = cli.main(["--dossier", str(tmp_path / "d"), "tests-pc", "--sortie", str(sortie), "--sans-bloc-notes"])
    texte = capsys.readouterr().out
    assert code == 0 and appel["dossier"] == sortie
    assert f"%LOCALAPPDATA%{os.sep}res" in texte and str(tmp_path) not in texte  # une capture d'écran ne dit pas qui c'est
    assert "LECTURE SEULE" in texte and "resultats_partie1.txt" in texte
    assert "mode simulé" not in texte  # ce sont de vraies lectures : pas de bandeau de simulation


def test_resultats_dans_le_dossier_de_donnees(tmp_path, monkeypatch):
    """Lancé en administrateur par le menu Démarrer : jamais dans un dossier qu'un autre compte du PC peut préparer
    (la racine du disque), pour écrire à travers un lien dans un fichier de Windows."""
    dossiers = []

    def faux_tests(dossier, **kw):
        dossiers.append(dossier)
        return dossier / "resultats_partie1.txt"

    monkeypatch.setattr(lecture_pc, "tests_pc", faux_tests)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert cli.main(["tests-pc", "--sans-bloc-notes"]) == 0
    assert cli.main(["--dossier", str(tmp_path / "d"), "tests-pc", "--sans-bloc-notes"]) == 0
    assert dossiers == [tmp_path / "gpu-tuner" / "tests", tmp_path / "d" / "tests"]


def test_installateur_propose_tester_mon_pc():
    from pathlib import Path
    racine = Path(__file__).resolve().parent.parent
    iss = (racine / "installateur" / "gpu-tuner.iss").read_bytes()
    assert iss.startswith(b"\xef\xbb\xbf"), "Inno Setup lit les accents correctement avec un BOM UTF-8"
    texte = iss.decode("utf-8-sig")
    assert ('Name: "{group}\\{cm:TestsAvances}\\{cm:TesterMonPC}"; Filename: "{app}\\gpu-tuner-cli.exe"; '
            'Parameters: "tests-pc"') in texte
    assert "\nfr.TestsAvances=Tests avancés" in texte and "\nfr.TesterMonPC=Tester mon PC (lecture seule)" in texte
    spec = (racine / "installateur" / "gpu-tuner.spec").read_text(encoding="utf-8")
    assert '"pynvml"' in spec


def test_installateur_lance_gpu_tuner_sans_terminal():
    """À la fin de l'installation : gpu-tuner s'ouvre tout seul (pas une case de la dernière page), et plus de
    « Tester mon PC » qui ouvrait un terminal et le Bloc-notes."""
    from pathlib import Path
    racine = Path(__file__).resolve().parent.parent
    texte = (racine / "installateur" / "gpu-tuner.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    run = texte.split("[Run]\n", 1)[1].split("\n[", 1)[0]
    lignes = [ligne for ligne in run.splitlines() if ligne.startswith("Filename:")]
    assert not any("tests-pc" in ligne for ligne in lignes)
    lancement = [ligne for ligne in lignes if ligne.startswith('Filename: "{app}\\gpu-tuner.exe"')]
    assert len(lancement) == 2 and all("postinstall" not in x and "nowait" in x for x in lancement)
    # Une seule des deux sert : à la main, ou mise à jour lancée par le logiciel (fenêtres cachées).
    assert "skipifsilent" in lancement[0] and lancement[1].endswith("skipifnotsilent; Check: MiseAJour")
    assert lignes.index(lancement[0]) > next(i for i, ligne in enumerate(lignes) if "installer-outils" in ligne)


def test_nom_affiche_gpu_auto_tweak():
    """Nom affiché « Gpu-auto-tweak » ; AppId et exécutables gardent l'ancien nom technique (mise à jour en place,
    résultats et réglages retrouvés)."""
    from pathlib import Path

    from gpu_tuner.interface.materiel import TITRE_RETIRE
    racine = Path(__file__).resolve().parent.parent
    texte = (racine / "installateur" / "gpu-tuner.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    assert "\nAppId=gpu-tuner\n" in texte and "\nAppName=Gpu-auto-tweak\n" in texte
    assert "\nDefaultGroupName=Gpu-auto-tweak\n" in texte and "OutputBaseFilename=Gpu-auto-tweak-setup-" in texte
    assert 'Name: "{group}\\Gpu-auto-tweak"; Filename: "{app}\\gpu-tuner.exe"' in texte
    assert 'Name: "{commonprograms}\\gpu-tuner"' in texte  # ancien dossier du menu Démarrer retiré
    assert TITRE_RETIRE.startswith("Gpu-auto-tweak")
