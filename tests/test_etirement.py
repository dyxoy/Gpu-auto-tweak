"""Undervolting trop profond : stable mais plus lent (« clock stretching »), vu sur la RTX 5070 (partie 6, mode 3).

Avant la correction : le décalage montait jusqu'à la limite de stabilité sans regarder le score, la mesure
finale perdait trop de performances, le plafond remontait jusqu'à celui d'origine, et la recherche finissait
sur « aucun réglage ». Maintenant le décalage s'arrête là où le score baisse.
"""

from __future__ import annotations

import pytest

from gpu_tuner.config import Options
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import problemes


def avec_reglage(carte, reglage, f):
    avant = dict(carte.reglage)
    carte.reglage.update(reglage)
    try:
        return f()
    finally:
        carte.reglage.clear()
        carte.reglage.update(avant)


@pytest.mark.parametrize("graine", [1, 2, 3, 4, 5, 6])
def test_undervolt_s_arrete_quand_la_carte_ralentit(tmp_path, graine):
    # Ralentissement modéré : moins que la « baisse anormale » (qui arrêtait déjà la montée), plus que les 2 %.
    carte = creer_carte("nvidia", graine, etirement_mv=40.0, etirement_k=0.15)
    options = Options(mode=Mode.UV, duree=Duree.RAPIDE)
    res, _ = rechercher_en_simulation(carte, tmp_path, options)
    assert res.statut == "valide", (res.statut, res.motif)
    final = res.final.en_dict()
    # La mesure finale ne doit plus rattraper la perte en remontant le plafond (= moins d'undervolt), comme sur
    # la RTX 5070 où il est remonté jusqu'à celui d'origine : le décalage s'est arrêté avant.
    plafonds = {e.reglage["plafond_gpu_mhz"] for e in res.historique if e.phase in ("validation", "mesure")}
    assert plafonds == {final["plafond_gpu_mhz"]}, plafonds
    origine = avec_reglage(carte, res.origine.en_dict(), carte.score_vrai)
    apres = avec_reglage(carte, final, carte.score_vrai)
    assert apres >= origine * (1 - options.perte_max) - 1e-9, (final, apres / origine)
    assert avec_reglage(carte, final, lambda: carte.facteur_etirement(carte.point("score"))) > 0.97
    assert problemes(carte, Mode.UV, final, options.perte_max) == []
    assert carte.reglage == carte.origine


def test_sans_etirement_rien_ne_change():
    carte = creer_carte("nvidia", 1)
    assert carte.facteur_etirement(carte.point("score")) == 1.0
