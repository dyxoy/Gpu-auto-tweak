"""Cartes comme la RTX 5070 mesurée le 19 décembre 2026 (TESTS_PC.md, partie 1) : seules les fonctions de
décalage R555+ (`…ClockOffsets`) répondent, les anciennes (`…VfOffset`) disent « Not Supported » ; limite de
puissance d'origine déjà au maximum du fabricant. Tout est simulé ici ; le vrai comportement des écritures
reste à tester sur le PC."""

import ctypes

import pytest

from gpu_tuner.config import Options
from gpu_tuner.materiel.nvidia_nvml import ANCIENNE, R555, PiloteNvml
from gpu_tuner.materiel.simulation import SCENARIOS, creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import (
    NVML_ERROR_ARGUMENT_VERSION_MISMATCH,
    NVML_SUCCESS,
    NvmlSimule,
    c_nvmlClockOffset_t,
)
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from tests.aides import ecritures_hors_bornes, environnement
from tests.verifications_sim import problemes

RTX50 = {k: v for k, v in SCENARIOS["nvidia-rtx50"].items() if k != "marque"}


def test_rtx50_lit_par_les_fonctions_r555():
    carte = creer_scenario("nvidia-rtx50", 1)
    pilote = pilote_pour(carte)
    assert pilote.identifier().prise_en_charge
    assert pilote.voies == {"decalage_gpu_mhz": R555, "decalage_vram_mhz": R555}
    p = pilote.plages()
    assert (p["decalage_gpu_mhz"].min, p["decalage_gpu_mhz"].max) == (-1000, 1000)
    assert (p["decalage_vram_mhz"].min, p["decalage_vram_mhz"].max) == (-2000, 6000)
    lp = p["limite_puissance_w"]
    assert lp.max == lp.defaut  # déjà au maximum, comme les 250 W de la RTX 5070
    assert pilote.lire_reglage()["decalage_gpu_mhz"] == 0
    assert carte.appels_ecriture == []  # lire ne modifie rien


def test_ancienne_carte_garde_les_fonctions_vfoffset():
    pilote = pilote_pour(creer_carte("nvidia", 3))
    assert pilote.capacites().disponible("decalage_gpu_mhz")
    assert pilote.voies == {"decalage_gpu_mhz": ANCIENNE, "decalage_vram_mhz": ANCIENNE}


def test_carte_qui_a_les_deux_prefere_r555():
    pilote = pilote_pour(creer_carte("nvidia", 3, api_decalages="les_deux"))
    pilote.capacites()
    assert set(pilote.voies.values()) == {R555}


def test_r555_absente_et_ancienne_refusee_explique():
    carte = creer_carte("nvidia", 2, **RTX50, fonctions_absentes=["nvmlDeviceGetClockOffsets"])
    pilote = pilote_pour(carte)
    info = pilote.identifier()
    assert not info.prise_en_charge and "aucun réglage de fréquence" in info.raison
    raison = pilote.capacites().parametres["decalage_gpu_mhz"].explication
    assert "R555+" in raison and "VfOffset" in raison  # les deux tentatives sont expliquées
    assert carte.appels_ecriture == []


def test_structure_et_codes_comme_la_bibliotheque():
    carte = creer_scenario("nvidia-rtx50", 4)
    n = NvmlSimule([carte])
    n.nvmlInit()
    info = c_nvmlClockOffset_t()
    info.version, info.type, info.pstate = 0x1000018, n.NVML_CLOCK_MEM, n.NVML_PSTATE_0
    lire = n._nvmlGetFunctionPointer("nvmlDeviceGetClockOffsets")
    assert lire(0, ctypes.byref(info)) == NVML_SUCCESS
    assert (info.minClockOffsetMHz, info.maxClockOffsetMHz) == (-2000, 6000)
    info.version = 1  # mauvaise version : la fonction C renvoie un code, elle ne lève rien
    assert lire(0, ctypes.byref(info)) == NVML_ERROR_ARGUMENT_VERSION_MISMATCH
    with pytest.raises(n.NVMLError):
        n._nvmlCheckReturn(NVML_ERROR_ARGUMENT_VERSION_MISMATCH)


def test_garde_ecrit_et_restaure_par_r555():
    carte, pilote, garde = environnement("nvidia", 5, Mode.OC, **RTX50)
    assert isinstance(pilote, PiloteNvml)
    voulu = dict(pilote.lire_reglage().en_dict(), decalage_gpu_mhz=90)
    from gpu_tuner.modeles import Reglage
    res = garde.appliquer(Reglage(voulu))
    assert res.conforme, res.motif
    assert ["nvmlDeviceSetClockOffsets:gpu", 90] in carte.appels_ecriture
    assert not any("VfOffset" in f for f, _ in carte.appels_ecriture)
    garde.restaurer("fin de l'essai")
    assert carte.reglage == carte.origine
    assert ecritures_hors_bornes(carte, garde.bornes) == []


def test_refus_r555_journalise_sans_planter():
    carte, pilote, garde = environnement("nvidia", 6, Mode.OC, **RTX50,
                                         refus={"nvmlDeviceSetClockOffsets:gpu": 0})
    from gpu_tuner.modeles import Reglage
    res = garde.appliquer(Reglage(dict(pilote.lire_reglage().en_dict(), decalage_gpu_mhz=60)))
    assert not res.conforme and "refusé" in res.motif
    assert carte.reglage == carte.origine


@pytest.mark.parametrize("mode", list(Mode))
def test_recherche_complete_sur_cartes_rtx50(tmp_path, mode):
    echecs = []
    for graine in range(1, 31):
        carte = creer_carte("nvidia", graine, **RTX50)
        res, _ = rechercher_en_simulation(carte, tmp_path / str(graine), Options(mode=mode, duree=Duree.RAPIDE))
        if res.statut != "valide":
            echecs.append((graine, res.statut, res.motif))
            continue
        pb = problemes(carte, mode, res.final.en_dict())
        if pb:
            echecs.append((graine, pb))
        if carte.reglage != carte.origine:
            echecs.append((graine, "réglage laissé actif", carte.reglage))
        if any("VfOffset" in f for f, _ in carte.appels_ecriture):
            echecs.append((graine, "ancienne fonction utilisée"))
    assert echecs == [], echecs[:5]
