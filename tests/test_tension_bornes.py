"""Tension NVIDIA lue par NVAPI (lecture seule) et nos propres bornes de recherche (19 décembre 2026).

Tout est simulé ; la lecture répétée de NVAPI pendant une vraie recherche reste à tester sur le PC.
"""

import pytest

from gpu_tuner.materiel.nvapi_tension import lecteur_pour_carte_unique
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Marque, Mode, Plage, Reglage
from gpu_tuner.securite.bornes import BORNES_PROPRES_MAX, calculer_bornes


# ---------------------------------------------------------------- tension
def pilote_avec(tension, graine=1):
    carte = creer_scenario("nvidia-rtx50", graine)
    return carte, PiloteNvml(NvmlSimule([carte]), 0, tension=tension)


def test_tension_lue_par_nvapi():
    _, pilote = pilote_avec(lambda: 965.0)
    cap = pilote.capacites()
    assert cap.tension_lisible and cap.disponible("tension")
    assert pilote.capteurs(0.0).tension_mv == 965.0
    assert not any("tension" in a.lower() for a in cap.explications())


@pytest.mark.parametrize("tension", [lambda: 0.0, lambda: 5000.0])
def test_tension_impossible_ignoree(tension):
    _, pilote = pilote_avec(tension)
    cap = pilote.capacites()
    assert not cap.tension_lisible and "valeur impossible" in cap.parametres["tension"].explication
    assert pilote.capteurs(0.0).tension_mv is None  # jamais une valeur douteuse affichée comme mesure


def test_tension_qui_echoue_ne_rend_pas_les_capteurs_muets():
    appels = []

    def tension():
        appels.append(1)
        if len(appels) > 1:
            raise RuntimeError("NVAPI -5")
        return 960.0
    _, pilote = pilote_avec(tension)
    assert pilote.capacites().tension_lisible
    e = pilote.capteurs(0.0)
    assert e.tension_mv is None and e.temp_gpu > 0  # les autres capteurs répondent toujours


def test_tension_absente_au_demarrage_expliquee():
    def absente():
        raise OSError("nvapi64.dll introuvable")
    _, pilote = pilote_avec(absente)
    cap = pilote.capacites()
    assert not cap.tension_lisible and "nvapi64.dll" in cap.parametres["tension"].explication


class FauxLecteur:
    def __init__(self, nombre):
        self.nombre = nombre

    def lire(self, i):
        return 970.0


def test_tension_seulement_avec_une_seule_carte_nvidia():
    lire, raison = lecteur_pour_carte_unique(1, lambda: FauxLecteur(1))
    assert lire() == 970.0 and raison == ""
    lire, raison = lecteur_pour_carte_unique(2, lambda: FauxLecteur(2))
    assert lire is None and "autre carte" in raison
    lire, raison = lecteur_pour_carte_unique(1, lambda: (_ for _ in ()).throw(OSError("absente")))
    assert lire is None and "NVAPI indisponible" in raison


def test_scenario_rtx50_a_la_tension_et_reste_coherent():
    carte = creer_scenario("nvidia-rtx50", 3)
    pilote = pilote_pour(carte)
    assert pilote.capacites().tension_lisible
    v = pilote.capteurs(0.0).tension_mv
    assert v is not None and 600 <= v <= 1200


# ---------------------------------------------------------------- bornes
def plages_rtx5070():
    return {"decalage_gpu_mhz": Plage(-1000, 1000, 15, 0), "decalage_vram_mhz": Plage(-2000, 6000, 1, 0),
            "plafond_gpu_mhz": Plage(300, 4090, 15, 0), "limite_puissance_w": Plage(175, 250, 1, 250)}


ORIGINE = Reglage(decalage_gpu_mhz=0, decalage_vram_mhz=0, plafond_gpu_mhz=0, limite_puissance_w=250)


@pytest.mark.parametrize("mode", list(Mode))
def test_nos_bornes_plus_prudentes_que_le_pilote(mode):
    b = calculer_bornes(Marque.NVIDIA, mode, plages_rtx5070(), ORIGINE, autoriser_puissance_pct=10_000)
    assert b.plages["decalage_gpu_mhz"].max == BORNES_PROPRES_MAX["decalage_gpu_mhz"] == 500
    vram = b.plages["decalage_vram_mhz"]
    assert (vram.min, vram.max) == ((0, 0) if mode == Mode.UV else (0, 3000))
    plafond = b.plages["plafond_gpu_mhz"]
    assert (plafond.min, plafond.max) == ((0, 0) if mode == Mode.OC else (300, 3590))  # 3090 + 500
    assert (b.plages["limite_puissance_w"].min, b.plages["limite_puissance_w"].max) == (250, 250)


def test_puissance_jamais_sous_l_origine_ni_au_dessus_sauf_mode_1():
    plages = dict(plages_rtx5070(), limite_puissance_w=Plage(150, 300, 1, 220))
    origine = Reglage(dict(ORIGINE.en_dict(), limite_puissance_w=220))
    oc = calculer_bornes(Marque.NVIDIA, Mode.OC, plages, origine, autoriser_puissance_pct=10_000)
    assert (oc.plages["limite_puissance_w"].min, oc.plages["limite_puissance_w"].max) == (220, 300)
    for mode in (Mode.OC_UV, Mode.UV):
        b = calculer_bornes(Marque.NVIDIA, mode, plages, origine)
        assert (b.plages["limite_puissance_w"].min, b.plages["limite_puissance_w"].max) == (220, 220)


def test_l_utilisateur_ne_peut_que_resserrer():
    b = calculer_bornes(Marque.NVIDIA, Mode.OC, plages_rtx5070(), ORIGINE,
                        utilisateur={"decalage_gpu_mhz": (0, 900)})
    assert b.plages["decalage_gpu_mhz"].max == 500
    b = calculer_bornes(Marque.NVIDIA, Mode.OC, plages_rtx5070(), ORIGINE,
                        utilisateur={"decalage_gpu_mhz": (0, 200)})
    assert b.plages["decalage_gpu_mhz"].max == 200


def test_garde_refuse_au_dela_de_nos_bornes():
    from tests.aides import environnement
    carte, pilote, garde = environnement("nvidia", 7, Mode.OC, api_decalages="r555", plage_gpu=[-1000, 1000],
                                         plage_vram=[-2000, 6000])
    from gpu_tuner.securite.garde import RefusReglage
    with pytest.raises(RefusReglage):
        garde.appliquer(Reglage(dict(pilote.lire_reglage().en_dict(), decalage_gpu_mhz=600)))
    assert carte.appels_ecriture == []


def test_amd_undervolting_frequence_max_au_plus_l_origine():
    carte = creer_carte("amd", 2)
    pilote = pilote_pour(carte)
    o = pilote.lire_reglage()
    b = calculer_bornes(Marque.AMD, Mode.UV, pilote.plages(), o)
    assert b.plages["freq_max_gpu"].max <= o["freq_max_gpu"]
    assert b.plages["freq_max_vram"].min == b.plages["freq_max_vram"].max == o["freq_max_vram"]
    oc = calculer_bornes(Marque.AMD, Mode.OC, pilote.plages(), o)
    assert oc.plages["tension_gpu"].min == oc.plages["tension_gpu"].max == o["tension_gpu"]
