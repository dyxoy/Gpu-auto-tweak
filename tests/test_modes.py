"""Les 3 modes tels que définis (SPEC.md §7) :
- OC : plus de performances, plus de chaleur (limite de puissance relevée au maximum du fabricant) ;
- OC+UV : même chaleur (même consommation), plus de performances ;
- UV : mêmes performances, moins de chaleur.
"""

from __future__ import annotations

import pytest

from gpu_tuner.config import Options, Temperatures
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import avec_reglage

CLE = {"nvidia": "limite_puissance_w", "amd": "limite_puissance_pct"}


def maximum(carte) -> int:
    return carte.params["puissance_max_w"] if carte.marque == "nvidia" else carte.params["plage_puissance"][1]


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_options_de_puissance_par_mode(marque):
    assert Options(mode=Mode.OC).puissance_pct() > 100  # maximum du fabricant (borné ensuite par le pilote)
    assert Options(mode=Mode.OC, autoriser_puissance_pct=0).puissance_pct() == 0
    assert Options(mode=Mode.OC, autoriser_puissance_pct=5).puissance_pct() == 5
    for mode in (Mode.OC_UV, Mode.UV):  # même chaleur / moins de chaleur : jamais de hausse
        assert Options(mode=mode, autoriser_puissance_pct=20).puissance_pct() == 0


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_mode_oc_releve_la_limite_de_puissance(tmp_path, marque):
    carte = next(c for g in range(1, 50) if maximum(c := creer_carte(marque, g)) > c.origine[CLE[marque]])
    res, s = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    assert res.statut == "valide", res.motif
    assert any(e.reglage[CLE[marque]] == maximum(carte) for e in s.historique), "limite jamais relevée"
    assert carte.origine[CLE[marque]] < res.final[CLE[marque]] <= maximum(carte)
    assert carte.reglage == carte.origine  # à la fin, la limite d'origine est remise


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_mode_oc_sans_hausse_de_puissance_si_demande(tmp_path, marque):
    carte = creer_carte(marque, 3)
    _, s = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE,
                                                             autoriser_puissance_pct=0))
    assert all(e.reglage[CLE[marque]] == carte.origine[CLE[marque]] for e in s.historique)


def test_trop_chaud_a_la_fin_baisse_la_puissance_pas_la_frequence(tmp_path):
    # Carte 13 : avec la limite de puissance au maximum, le réglage final dépasse 83 °C. Baisser la fréquence ne
    # refroidirait pas une carte bridée par la puissance : c'est la limite qui redescend.
    carte = creer_carte("nvidia", 13)
    res, s = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE,
                                                               temperatures=Temperatures(gpu=83.0)))
    assert res.statut == "valide", res.motif
    chauds = [e for e in s.historique if e.phase in ("mesure", "validation") and e.thermique]
    assert chauds, "scénario attendu : un échec thermique du réglage final"
    assert res.final["limite_puissance_w"] < chauds[0].reglage["limite_puissance_w"]
    assert all(res.final[k] == chauds[0].reglage[k] for k in ("decalage_gpu_mhz", "decalage_vram_mhz"))


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_les_trois_modes_tiennent_leur_promesse(tmp_path, marque):
    """En moyenne sur 20 cartes : OC = + perfs + watts ; OC+UV = + perfs, watts ≤ origine ; UV = mêmes perfs, − watts quand
    la limite de puissance ne bride pas déjà la carte (ici la charge légère)."""
    bilan = {}
    for mode in Mode:
        perf, watts = [], []
        charge = "legere" if mode == Mode.UV else "score"
        for graine in range(1, 21):
            carte = creer_carte(marque, graine)
            res, _ = rechercher_en_simulation(carte, tmp_path / f"{mode.value}{graine}",
                                              Options(mode=mode, duree=Duree.RAPIDE))
            assert res.statut == "valide", (mode, graine, res.motif)
            o, f = carte.origine, res.final.en_dict()
            perf.append(avec_reglage(carte, f, carte.score_vrai) / avec_reglage(carte, o, carte.score_vrai))
            watts.append(avec_reglage(carte, f, lambda c=carte, x=charge: c.point(x)["p"])
                         / avec_reglage(carte, o, lambda c=carte, x=charge: c.point(x)["p"]))
        bilan[mode] = (sum(perf) / len(perf), sum(watts) / len(watts))
    assert bilan[Mode.OC][0] > 1.03 and bilan[Mode.OC][1] > 1.02
    assert bilan[Mode.OC_UV][0] > 1.01 and bilan[Mode.OC_UV][1] <= 1.02  # tolérance de 3 % par carte
    assert bilan[Mode.UV][0] >= 1 and bilan[Mode.UV][1] < 0.98


def test_mode_uv_garde_exactement_la_frequence(tmp_path):
    """Demande de l'utilisateur (29/12/2026). Cartes que Blender ne bride pas, comme sa RTX 5070 (126 W sur 250) : même
    fréquence au MHz près dans chaque charge, même score, moins de tension et de watts."""
    watts = []
    for graine in range(1, 41):
        carte = creer_carte("nvidia", graine, c_puissance=creer_carte("nvidia", graine).params["c_puissance"] / 2)
        res, _ = rechercher_en_simulation(carte, tmp_path / str(graine), Options(mode=Mode.UV, duree=Duree.RAPIDE))
        assert res.statut == "valide", (graine, res.motif)

        def mesurer(reglage, c=carte):
            return [avec_reglage(c, reglage, lambda x=x: c.point(x)) for x in ("score", "jeu", "legere", "lourde")]
        avant, apres = mesurer(carte.origine), mesurer(res.final.en_dict())
        assert [x["f"] for x in avant] == [x["f"] for x in apres], graine
        assert all(b["v"] <= a["v"] and b["p"] <= a["p"] for a, b in zip(avant, apres, strict=True))
        watts.append(apres[0]["p"] / avant[0]["p"])
    assert sum(watts) / len(watts) < 0.97
