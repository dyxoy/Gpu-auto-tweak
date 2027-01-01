"""Mode 2 sur une carte loin de sa limite de puissance, comme la RTX 5070 de l'utilisateur (01/01/2027) : elle tourne à son
plafond. Laissé à la fréquence d'origine, il interdisait tout gain : 16 W de moins, score de -0,9 %, aucun réglage validé."""

from __future__ import annotations

import pytest

from gpu_tuner import config
from gpu_tuner.modeles import Mode
from tests.test_cas_limites_strategies import D, P, mode2
from tests.test_uv_origine_remesuree import carte_libre, chercher
from tests.verifications_sim import avec_reglage, problemes


def carte(r, *, casse=lambda r: r[D] > 120, watts=lambda r: 200 + (r[P] - 2400) / 5 - r[D] / 5):
    """Le score suit la fréquence, qui suit le plafond (2400 MHz à l'origine, 200 W, score 100)."""
    f = r[P] or 2400
    return {"stable": not casse(r), "watts": watts(r), "freq": float(f), "score": 100 * f / 2400}


def essayer(**kw):
    r, texte, s = mode2(lambda r: carte(r, **kw), f_score=2400.0, f_legere=2400.0)
    assert not texte
    return r, s


def test_le_plafond_monte_avec_les_watts_economises():
    r, _ = essayer()
    assert r == (120, 2490, 0)  # fréquence d'origine + décalage - 30 MHz : la tension reste sous celle d'origine


def test_le_plafond_s_arrete_aux_watts_d_origine():
    """206 W permis : 200 + (F - 2400)/2 - 120/5 ≤ 206 donne 2460 MHz."""
    r, s = essayer(watts=lambda r: 200 + (r[P] - 2400) / 2 - r[D] / 5)
    assert r == (120, 2460, 0)
    assert (200 + 60 / 2 - 24) <= 200 * (1 + config.TOLERANCE_PUISSANCE_MODE2) < (200 + 75 / 2 - 24)


def test_le_plafond_s_arrete_a_la_stabilite():
    r, _ = essayer(casse=lambda r: r[D] > 120 or r[P] > 2430)
    assert r == (120, 2430, 0)


def test_decalage_a_sa_limite_un_peu_plus_de_tension():
    """À +120, rien au-dessus de 2400 ne tient ; à +90, la carte va jusqu'à 2445 MHz."""
    r, _ = essayer(casse=lambda r: r[D] > 120 or r[P] > 2400 and r[D] > 90 or r[P] > 2445)
    assert r == (90, 2445, 0)


def test_aucun_plafond_plus_haut_le_reglage_reste():
    r, _ = essayer(casse=lambda r: r[D] > 120 or r[P] > 2400)
    assert r == (120, 2400, 0)


def test_trop_peu_de_decalage_pas_de_second_essai():
    """Il resterait moins de deux pas après la marge : le décalage ne baisse pas."""
    _, s = essayer(casse=lambda r: r[D] > 60 or r[P] > 2400)
    assert all(r[D] > 30 or r[P] <= 2400 for _, r in s.vus if r[D])


def test_plus_haut_le_decalage_monte_encore():
    """Plus haut sur la courbe, la carte supporte plus de décalage, qui libère à son tour des watts et de la fréquence."""
    r, _ = essayer(casse=lambda r: r[D] > 120 + (r[P] - 2400) / 3)
    assert r[0] > 120 and r[1] > 2490
    assert r[1] <= 2400 + r[0] - 30


def test_un_plafond_plus_haut_mais_plus_lent_est_refuse():
    r, _, _ = mode2(lambda r: {**carte(r), "score": 100.0 if r[P] <= 2415 else 90.0}, f_score=2400.0, f_legere=2400.0)
    assert r == (120, 2415, 0)


def test_carte_freinee_par_sa_puissance_rien_ne_change():
    """Elle tourne loin sous son plafond : aucun essai au-dessus."""
    r, _, s = mode2(lambda r: {"stable": r[D] <= 120, "freq": 2300.0}, f_score=2300.0, f_legere=2400.0)
    assert r == (120, 2400, 0)
    assert all(r[P] <= 2400 for _, r in s.vus)


@pytest.mark.parametrize("graine", [2, 3, 7, 11, 20, 26, 34, 49])
def test_gain_sur_une_recherche_entiere(graine, tmp_path):
    c = carte_libre(graine)
    res = chercher(c, tmp_path, mode=Mode.OC_UV)
    assert res.statut == "valide" and res.final is not None
    final = res.final.en_dict()
    gain = avec_reglage(c, final, c.score_vrai) / avec_reglage(c, c.origine, c.score_vrai) - 1
    assert gain > 0.003, (final, gain)
    assert not problemes(c, Mode.OC_UV, final)


@pytest.mark.parametrize("graine", [3, 11, 20])
def test_gain_quand_la_carte_tourne_sous_son_plafond(graine, tmp_path):
    """Comme la RTX 5070 : 8 MHz sous le plafond demandé, et un score qui change tout seul d'une heure à l'autre."""
    c = carte_libre(graine, sous_plafond_mhz=8, derive_par_heure=0.01)
    res = chercher(c, tmp_path, mode=Mode.OC_UV)
    assert res.statut == "valide" and res.final is not None
    final = res.final.en_dict()
    assert avec_reglage(c, final, c.score_vrai) > 1.003 * avec_reglage(c, c.origine, c.score_vrai), final
