"""Module de sécurité : rien d'hors bornes n'atteint le pilote, relecture, refus, jeton."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.modeles import Mode, Reglage
from gpu_tuner.securite.garde import RefusReglage
from tests.aides import ecritures_hors_bornes, environnement

valeurs_absurdes = st.one_of(
    st.integers(min_value=-10**9, max_value=10**9), st.floats(allow_nan=True), st.booleans(), st.none(),
    st.text(max_size=8), st.just(math.inf),
)


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@settings(max_examples=150, deadline=None)
@given(donnees=st.data())
def test_aucune_valeur_hors_bornes_n_atteint_le_pilote(marque, donnees):
    mode = donnees.draw(st.sampled_from(list(Mode)))
    carte, pilote, garde = environnement(marque, donnees.draw(st.integers(1, 50)), mode)
    for _ in range(5):
        cles = list(garde.bornes.plages)
        proposition = {k: donnees.draw(valeurs_absurdes) for k in cles}
        if donnees.draw(st.booleans()):
            proposition["parametre_inconnu"] = 1
        try:
            garde.appliquer(proposition)
        except RefusReglage:
            pass
    assert ecritures_hors_bornes(carte, garde.bornes) == []


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_tension_jamais_au_dessus_de_l_origine(marque):
    carte, pilote, garde = environnement(marque, 3, Mode.OC_UV)
    if marque == "amd":
        o = garde.origine
        # La simulation RDNA2/3 accepte jusqu'à +25 mV : nos bornes doivent l'interdire.
        if carte.params["decalages"]:
            haut = o.avec(tension_gpu=10)
        else:
            haut = o.avec(tension_gpu=o["tension_gpu"] + 10)
        with pytest.raises(RefusReglage):
            garde.appliquer(haut)
        assert not any(f == "SetGPUVoltage" for f, _ in carte.appels_ecriture)


def test_jeton_obligatoire():
    carte, pilote, garde = environnement("nvidia", 1)
    with pytest.raises(PermissionError):
        pilote.ecrire_reglage(object(), garde.origine.avec(decalage_gpu_mhz=15))
    assert carte.appels_ecriture == []


@pytest.mark.parametrize("marque,fonction", [("nvidia", "nvmlDeviceSetGpcClkVfOffset"), ("amd", "SetGPUMaxFrequency")])
def test_pilote_qui_applique_une_autre_valeur(tmp_path, marque, fonction):
    j = Journal(tmp_path / "j.jsonl")
    carte, pilote, garde = environnement(marque, 2, Mode.OC, journal=j, applique_autre={fonction: 15})
    cle = "decalage_gpu_mhz" if marque == "nvidia" else "freq_max_gpu"
    r = garde.origine.avec(**{cle: garde.origine[cle] + 30})
    res = garde.appliquer(r)
    assert not res.conforme and "relecture" in res.motif
    assert pilote.lire_reglage() == garde.origine  # aucun réglage actif
    types = [e["type"] for e in lire_journal(tmp_path / "j.jsonl").entrees]
    assert types == ["ecriture", "restauration", "ecriture"]


@pytest.mark.parametrize("marque,fonction", [("nvidia", "nvmlDeviceSetMemClkVfOffset"), ("amd", "SetGPUVoltage")])
def test_pilote_qui_refuse(marque, fonction):
    carte, pilote, garde = environnement(marque, 4, Mode.OC_UV, refus={fonction: 0})
    if marque == "nvidia":
        r = garde.origine.avec(decalage_gpu_mhz=30, plafond_gpu_mhz=1500, decalage_vram_mhz=200)
    else:
        r = garde.origine.avec(tension_gpu=garde.origine["tension_gpu"] - 20)
    res = garde.appliquer(r)
    assert not res.conforme and "refusé" in res.motif
    assert pilote.lire_reglage() == garde.origine


def test_fonction_absente_desactive_l_option():
    carte, pilote, garde = environnement("nvidia", 5, Mode.OC,
                                         fonctions_absentes=["nvmlDeviceSetMemClkVfOffset"])
    cap = pilote.capacites()
    assert not cap.disponible("decalage_vram_mhz")
    assert "absente" in cap.parametres["decalage_vram_mhz"].explication


def test_restauration_relue():
    carte, pilote, garde = environnement("nvidia", 6, Mode.OC_UV)
    garde.appliquer(garde.origine.avec(decalage_gpu_mhz=60, plafond_gpu_mhz=2400))
    assert carte.reglage["plafond_gpu_mhz"] == 2400
    assert garde.restaurer("test")
    assert carte.reglage == carte.origine


def test_reglage_non_entier_refuse():
    carte, pilote, garde = environnement("amd", 7, Mode.OC)
    with pytest.raises(RefusReglage):
        garde.appliquer(Reglage({**garde.origine.en_dict(), "freq_max_gpu": 2500.5}))
    with pytest.raises(RefusReglage):
        garde.appliquer("n'importe quoi")
    assert carte.appels_ecriture == []
