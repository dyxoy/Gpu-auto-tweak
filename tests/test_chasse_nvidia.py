"""Chasse aux bugs avant la v0.1.0 (NVIDIA) : l'adaptateur NVML, sur l'imitation de la bibliothèque."""

from __future__ import annotations

import pytest

from gpu_tuner.config import Options
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Duree, Mode, Reglage
from gpu_tuner.securite.bornes import bornes_application
from gpu_tuner.securite.garde import Garde
from gpu_tuner.simulation import rechercher_en_simulation

GPU, VRAM = "nvmlDeviceSetClockOffsets:gpu", "nvmlDeviceSetClockOffsets:vram"
POSER, ENLEVER = "nvmlDeviceSetGpuLockedClocks", "nvmlDeviceResetGpuLockedClocks"


def garde_pour(carte, mode="personnalise"):
    p = PiloteNvml(NvmlSimule([carte]), 0)
    origine = Reglage({k: pl.defaut for k, pl in p.plages().items()})
    return p, Garde(p, bornes_application(p.marque, mode, p.plages(), origine), None,
                    non_relisibles=("plafond_gpu_mhz",))


def noms(carte):
    return [a[0] for a in carte.appels_ecriture]


# ------------------------------------------------------------------ plafond oublié d'un processus à l'autre
def test_plafond_pose_par_un_autre_processus_est_enleve():
    """La tâche de démarrage remet un undervolting (avec plafond), puis la fenêtre applique un overclocking sans
    plafond : l'ancien plafond ne doit pas rester (NVML ne sait pas le relire)."""
    carte = creer_scenario("nvidia-rtx50")
    p1, g1 = garde_pour(carte)
    o = g1.origine
    assert g1.appliquer(o.avec(decalage_gpu_mhz=150, plafond_gpu_mhz=2400)).conforme
    assert carte.reglage["plafond_gpu_mhz"] == 2400

    p2, g2 = garde_pour(carte)  # un autre processus : il ne sait pas qu'un plafond est posé
    assert g2.appliquer(o.avec(decalage_gpu_mhz=60)).conforme
    assert carte.reglage["plafond_gpu_mhz"] == 0
    assert carte.reglage["decalage_gpu_mhz"] == 60


def test_une_recherche_commence_sans_ancien_plafond(tmp_path):
    carte = creer_scenario("nvidia-rtx50")
    carte.reglage["plafond_gpu_mhz"] = 1500  # laissé par un autre logiciel ou un processus tué
    vu = []

    def observer(evenement, donnees):
        if evenement == "etape" and "référence" in str(donnees):
            vu.append(carte.reglage["plafond_gpu_mhz"])

    rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE), observateur=observer)
    assert vu == [0, 0]  # au début, et avant la mesure finale


# ------------------------------------------------------------------ jamais un grand décalage sans son plafond
def test_ordre_des_ecritures_undervolting_vers_overclocking():
    carte = creer_scenario("nvidia-rtx50")
    _, g = garde_pour(carte)
    o = g.origine
    g.appliquer(o.avec(decalage_gpu_mhz=200, plafond_gpu_mhz=2400))
    assert noms(carte).index(POSER) < noms(carte).index(GPU)  # plafond posé AVANT le grand décalage
    carte.appels_ecriture.clear()
    g.appliquer(o.avec(decalage_gpu_mhz=60))  # le décalage baisse AVANT que le plafond disparaisse
    assert noms(carte) == [GPU, ENLEVER]


def test_ordre_de_la_remise_a_l_origine():
    carte = creer_scenario("nvidia-rtx50")
    _, g = garde_pour(carte)
    g.appliquer(g.origine.avec(decalage_gpu_mhz=200, plafond_gpu_mhz=2400, decalage_vram_mhz=300))
    carte.appels_ecriture.clear()
    assert g.restaurer("test")
    assert noms(carte)[:2] == [GPU, ENLEVER]
    assert carte.reglage == carte.origine


# ------------------------------------------------------------------ portables : limite de puissance verrouillée
@pytest.mark.parametrize("mode", list(Mode))
def test_portable_sans_limite_de_puissance_reglable(tmp_path, mode):
    carte = creer_scenario("nvidia-portable")
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE))
    assert res.statut in ("valide", "aucun"), res.motif
    assert res.origine_remise
    assert "nvmlDeviceSetPowerManagementLimit" not in noms(carte)
    assert any("limite de puissance" in a for a in res.avertissements)


def test_limites_de_puissance_non_entieres():
    """187,5 W d'usine, minimum 112,5 W : jamais sous le minimum, et l'usine est remise au milliwatt près."""
    carte = creer_carte("nvidia", 3, puissance_defaut_w=187.5, puissance_min_w=112.5, puissance_max_w=225.0,
                        reglage={"decalage_gpu_mhz": 0, "plafond_gpu_mhz": 0, "decalage_vram_mhz": 0,
                                 "limite_puissance_w": 187})
    p, g = garde_pour(carte)
    plage = p.plages()["limite_puissance_w"]
    assert (plage.min, plage.max, plage.defaut) == (113, 225, 187)
    for watts in (plage.min, plage.max):
        assert g.appliquer(g.origine.avec(limite_puissance_w=watts)).conforme
    assert g.restaurer("test")
    assert carte.appels_ecriture[-1] == ["nvmlDeviceSetPowerManagementLimit", 187500]


# ------------------------------------------------------------------ capteurs : une mesure absente n'est pas une panne
def test_une_mesure_absente_ne_rend_pas_les_capteurs_muets():
    carte = creer_carte("nvidia", 3, fonctions_absentes=["nvmlDeviceGetPowerUsage",
                                                         "nvmlDeviceGetCurrentClocksEventReasons"])
    e = pilote_pour(carte).capteurs(0.0)
    assert e.temp_gpu and e.freq_gpu
    assert e.puissance_w is None and not e.bride_puissance


def test_raisons_de_bridage_avec_l_ancien_nom():
    carte = creer_carte("nvidia", 3)
    carte.charge = "lourde"
    n = NvmlSimule([carte])
    n.nvmlInit()
    attendu = n.nvmlDeviceGetCurrentClocksEventReasons(0)
    carte.pannes.fonctions_absentes = ["nvmlDeviceGetCurrentClocksEventReasons"]
    n.nvmlDeviceGetCurrentClocksThrottleReasons = lambda h: attendu
    assert attendu & 0x4
    assert PiloteNvml(n, 0).capteurs(0.0).bride_puissance
