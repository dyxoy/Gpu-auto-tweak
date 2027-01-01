"""Mode 3 sur une carte comme la RTX 5070 de l'utilisateur (30/12/2026) : loin de sa limite de puissance, elle tourne un peu
sous le plafond demandé, et son score change tout seul d'une heure à l'autre. La recherche s'arrêtait à +30 MHz."""

from __future__ import annotations

import pytest

from gpu_tuner import config
from gpu_tuner.config import Options
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.moteur import ORIGINE_MESUREE
from gpu_tuner.rapport.rapport import construire
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import avec_reglage, problemes


def carte_libre(graine, **kw):
    c = creer_carte("nvidia", graine, **kw)
    c.params["c_puissance"] *= 0.5  # jamais bridée par sa puissance : le score suit la fréquence
    c.params["f_score_origine"] = c.point("score")["f"]
    return c


def chercher(c, dossier, mode=Mode.UV, observateur=None):
    return rechercher_en_simulation(c, dossier, Options(mode=mode, duree=Duree.RAPIDE), observateur=observateur)[0]


@pytest.mark.parametrize("graine", [3, 11, 20, 27, 49, 60])
def test_meme_vitesse_et_vrai_undervolting(tmp_path, graine):
    c = carte_libre(graine, sous_plafond_mhz=8, derive_par_heure=0.01)
    res = chercher(c, tmp_path)
    assert res.statut == "valide", res.motif
    final = res.final.en_dict()
    assert problemes(c, Mode.UV, final) == []
    avant, apres = (avec_reglage(c, r, lambda: c.point("score")) for r in (res.origine.en_dict(), final))
    assert avant["f"] <= apres["f"] <= avant["f"] + 15 and apres["v"] <= avant["v"]
    if final["decalage_gpu_mhz"] >= 75:  # la tension simulée va par crans de 12,5 mV (environ 50 MHz)
        assert apres["v"] < avant["v"]
    # Même essai sans ces deux défauts : on ne perd presque plus rien à cause d'eux.
    parfaite = chercher(carte_libre(graine), tmp_path / "parfaite").final
    assert final["decalage_gpu_mhz"] >= parfaite["decalage_gpu_mhz"] - 30


def test_origine_remesuree_juste_avant_et_montree_dans_le_rapport(tmp_path):
    vus = []
    c = carte_libre(3, derive_par_heure=0.01)
    res = chercher(c, tmp_path, observateur=lambda t, d: vus.append((t, d)) if t in ("etape", "essai") else None)
    om = res.mesure_finale.origine_mesuree
    assert set(om) == set(ORIGINE_MESUREE) and om["score"] < res.reference.score * 0.998  # la carte a ralenti toute seule
    score = next(m for m in construire(res)["mesures"] if m["cle"] == "score")
    assert score["avant"] == round(om["score"]) and abs(score["ecart_pct"]) <= 0.5
    # Écrit dans le journal, et relu à la reprise.
    e = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e.get("phase") == "mesure" and e["type"] == "verdict"]
    assert e[-1]["origine_mesuree"] == om
    # L'écran ne reste pas sur « Mesure de référence » pendant la mesure finale.
    i = next(i for i, (t, d) in enumerate(vus) if t == "essai" and d["phase"] == "mesure")
    assert [d for t, d in vus[:i] if t == "etape"][-2:] == ["Mesure de référence aux réglages d'origine",
                                                           "Marges de sécurité, validation longue et mesure finale"]


def test_mesure_recente_gardee(tmp_path, monkeypatch):
    """Carte refroidie avant chaque score, début compris : la première mesure, encore récente, sert pour la fin."""
    monkeypatch.setattr(config, "FRAICHEUR_ORIGINE_S", 1e9)
    vus = []
    res, _ = rechercher_en_simulation(carte_libre(3), tmp_path, Options(mode=Mode.UV, duree=Duree.RAPIDE, refroidir=True),
                                      observateur=lambda t, d: vus.append(d) if t == "etape" else None)
    assert vus.count("Mesure de référence aux réglages d'origine") == 1
    assert res.mesure_finale.origine_mesuree["score"] == res.reference.score


@pytest.mark.parametrize("mode", [Mode.OC, Mode.OC_UV])
def test_autres_modes_origine_remesuree_a_la_fin(tmp_path, mode):
    vus = []
    res = chercher(carte_libre(3), tmp_path, mode, lambda t, d: vus.append(d) if t == "etape" else None)
    assert vus.count("Mesure de référence aux réglages d'origine") == 2  # au début, et à froid avant la mesure finale
    assert {e.phase for e in res.historique if e.origine_mesuree} == {"mesure"}
