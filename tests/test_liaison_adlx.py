"""L'imitation d'ADLX et l'adaptateur AMD n'emploient que des noms de la vraie liaison Python `amd-adlx` 1.0.4.

La liste de référence (`fixtures/amd_adlx_1.0.4/methodes.txt`) a été relevée dans le fichier de description
des types livré avec cette liaison. Avant le 21/12/2026, l'adaptateur appelait `GetManualGFXTuning`, qui
n'existe pas : seule une vraie Radeon l'aurait montré.
"""

import re
from pathlib import Path

from gpu_tuner.materiel import amd_adlx
from gpu_tuner.materiel.simulation import adlx_simule as s

RACINE = Path(__file__).resolve().parents[1]
OFFICIELS = {
    ligne for ligne in (RACINE / "tests/fixtures/amd_adlx_1.0.4/methodes.txt").read_text(encoding="utf-8").splitlines()
    if ligne and not ligne.startswith("#")
}
METHODES = {nom.split(".", 1)[1] for nom in OFFICIELS}

CORRESPONDANCE = {
    s.ADLXHelper: "ADLXHelper",
    s.SystemServices: "IADLXSystem",
    s.GPU: "IADLXGPU",
    s.GPUTuningServices: "IADLXGPUTuningServices",
    s.ManualGraphicsTuning2: "IADLXManualGraphicsTuning2",
    s.ManualVRAMTuning2: "IADLXManualVRAMTuning2",
    s.ManualPowerTuning: "IADLXManualPowerTuning",
    s.ManualFanTuning: "IADLXManualFanTuning",
    s.ManualFanTuningStateList: "IADLXManualFanTuningStateList",
    s.ManualFanTuningState: "IADLXManualFanTuningState",
    s.PerformanceMonitoringServices: "IADLXPerformanceMonitoringServices",
    s.Metriques: "IADLXGPUMetrics",
    s.MetriquesPrisesEnCharge: "IADLXGPUMetricsSupport",
}


def test_chaque_methode_imitee_existe_dans_la_vraie_liaison() -> None:
    inconnues = [
        f"{classe.__name__}.{nom} (→ {officielle})"
        for classe, officielle in CORRESPONDANCE.items()
        for nom in vars(classe)
        if nom[:1].isupper() and f"{officielle}.{nom}" not in OFFICIELS
    ]
    assert not inconnues, inconnues


def test_codes_de_resultat_et_types_de_gpu_officiels() -> None:
    for enum, officielle in ((s.ADLX_RESULT, "ADLX_RESULT"), (s.ADLX_GPU_TYPE, "ADLX_GPU_TYPE")):
        for membre in enum:
            assert f"{officielle}.{membre.name}" in OFFICIELS, membre
    # Valeurs numériques données en commentaire dans le fichier officiel (« Real value is … »).
    assert s.ADLX_RESULT.ADLX_NOT_SUPPORTED.value == 12 and s.ADLX_RESULT.ADLX_RESET_NEEDED.value == 18


def test_l_adaptateur_n_appelle_que_des_noms_officiels() -> None:
    code = Path(amd_adlx.__file__).read_text(encoding="utf-8")
    appeles = set(re.findall(r"\.([A-Z]\w*)\(", code)) | set(re.findall(r'"([A-Z]\w*)"', code))
    classes = {nom.split(".", 1)[0] for nom in OFFICIELS}  # ADLX.ADLXHelper() : une classe du module
    # « ADLX » : début d'un message ; les autres : codes de résultat, morceau du type de GPU.
    autorises = METHODES | classes | {"ADLX", "ADLX_OK", "ADLX_RESET_NEEDED", "ADLX_ALREADY_INITIALIZED", "INTEGRATED"}
    assert appeles - autorises == set()
    assert {"GetManualGFXTuning2", "GetManualVRAMTuning2", "GetSupportedGPUMetrics"} <= appeles


def test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire(capsys) -> None:
    """`--hardware diagnostic --amd` et test 7 de « Tester mon PC », ici sur l'imitation : une RX dédiée et le
    GPU intégré d'un Ryzen 7000 (réglage manuel refusé par ADLX, jamais réglé par gpu-tuner)."""
    import json

    from gpu_tuner.interface import cli
    from gpu_tuner.materiel.lecture_amd import diagnostic_amd
    from gpu_tuner.materiel.simulation.carte import creer_amd

    dediee = creer_amd(1)
    integree = creer_amd(2, integree=True, prise_en_charge=False, nom="AMD Radeon(TM) Graphics")
    d = diagnostic_amd(s.AdlxSimule([dediee, integree]))
    assert d["nombre_de_cartes"] == 2
    rx, igpu = d["cartes"]
    assert rx["type"] == "GPUTYPE_DISCRETE" and rx["gpu_tuner"]["prise_en_charge"] is True
    assert rx["reglage_manuel_gpu"] is True and rx["reglages_d_usine"] is True
    assert rx["plages [min, max, pas, defaut]"]["freq_max_gpu"][0] < rx["plages [min, max, pas, defaut]"][
        "freq_max_gpu"][1]
    assert set(rx["reglage_actuel"]) == {"freq_max_gpu", "tension_gpu", "freq_max_vram", "limite_puissance_pct"}
    assert rx["capteurs"]["temp_gpu"] is not None
    assert igpu["type"] == "GPUTYPE_INTEGRATED" and igpu["reglage_manuel_gpu"] is False
    assert igpu["gpu_tuner"]["prise_en_charge"] is False and "intégré" in igpu["gpu_tuner"]["raison"]
    assert "plages [min, max, pas, defaut]" not in igpu
    json.dumps(d)  # tout est enregistrable dans le rapport texte
    assert dediee.appels_ecriture == [] and integree.appels_ecriture == []

    code = cli.cmd_diagnostic_amd(cli.analyser(["--hardware", "diagnostic", "--amd"]), s.AdlxSimule([integree]))
    sortie = capsys.readouterr().out
    assert code == 0 and "AMD Radeon(TM) Graphics" in sortie and "Rien n'a été modifié" in sortie
    assert integree.appels_ecriture == []


def test_diagnostic_amd_sans_pilote_amd(capsys) -> None:
    from gpu_tuner.interface import cli

    class SansPilote:
        class ADLXHelper:
            def Initialize(self):  # noqa: N802
                return s.ADLX_RESULT.ADLX_FAIL

    code = cli.cmd_diagnostic_amd(cli.analyser(["--hardware", "diagnostic", "--amd"]), SansPilote())
    assert code == 3 and "ADLX_FAIL" in capsys.readouterr().out


def test_liaison_incluse_dans_les_trois_programmes() -> None:
    spec = (RACINE / "installateur/gpu-tuner.spec").read_text(encoding="utf-8")
    for lanceur in ("lanceur_gui.py", "lanceur_cli.py", "lanceur_surveillant.py"):
        morceau = spec.split(f'"{lanceur}"', 1)[1].split("PYZ(", 1)[0]
        assert '"adlx.ADLX"' in morceau, lanceur  # module compilé chargé à la demande : PyInstaller ne le voit pas seul
    pyproject = (RACINE / "pyproject.toml").read_text(encoding="utf-8")
    assert 'amd = ["amd-adlx==1.0.4"]' in pyproject  # la version dont les noms ont été relevés
    # Version et empreintes figées de ce qui entre dans l'installateur (tests/test_depot.py).
    assert "amd-adlx==1.0.4 " in (RACINE / "installateur/dependances.txt").read_text(encoding="utf-8")


def test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours() -> None:
    class Metriques:
        def GPUTemperature(self):  # noqa: N802
            return 61.0

        def GPUTotalBoardPower(self):  # noqa: N802
            return None  # GPU intégré : carte entière non mesurée

        def GPUPower(self):  # noqa: N802
            return 18.5

    m = Metriques()
    assert amd_adlx._mesure(m, "GPUTemperature") == 61.0
    assert amd_adlx._mesure(m, "GPUTotalBoardPower") is None
    assert amd_adlx._mesure(m, "GPUHotspotTemperature") is None  # méthode absente


def test_noms_absents_de_la_vraie_bibliotheque_signales() -> None:
    """`scripts/essai_liaison_amd.py`, lancé sur un vrai Windows par la compilation (GitHub)."""
    import importlib.util

    fiche = importlib.util.spec_from_file_location("essai_liaison_amd", RACINE / "scripts/essai_liaison_amd.py")
    essai = importlib.util.module_from_spec(fiche)
    fiche.loader.exec_module(essai)
    complet = type("Module", (), {})
    for nom in OFFICIELS:
        classe, methode = nom.split(".", 1)
        if not hasattr(complet, classe):
            setattr(complet, classe, type(classe, (), {}))
        setattr(getattr(complet, classe), methode, None)
    assert essai.absents(complet) == []
    delattr(complet.IADLXManualFanTuning, "SetFanTuningStates")
    assert essai.absents(complet) == ["IADLXManualFanTuning.SetFanTuningStates"]
