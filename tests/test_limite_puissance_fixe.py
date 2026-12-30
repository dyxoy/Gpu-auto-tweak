"""Mode 1 : la limite de puissance fixée par le BIOS de la carte est respectée, et n'annule plus la recherche (demande de
l'utilisateur, 30/12/2026). Avant : 0 recherche réussie sur 24 dès que la carte refusait ou baissait la limite demandée."""

from __future__ import annotations

import pytest

from gpu_tuner import config
from gpu_tuner.analyse.criteres import ResultatCharge, juger
from gpu_tuner.config import Options
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, TypeCharge, Verdict
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import avec_reglage, problemes

P = "limite_puissance_w"
OC = Options(mode=Mode.OC, duree=Duree.RAPIDE)
FIXE = "ne peut pas être relevée"


def carte_bios(graine, part=1.0, refuse=False):
    """Le pilote annonce +20 %, le BIOS s'arrête à `part` de la limite d'origine."""
    c = creer_carte("nvidia", graine)
    c.params["puissance_max_w"] = round(c.params["puissance_defaut_w"] * 1.2)
    c.params["puissance_bios_w"] = round(c.params["puissance_defaut_w"] * part)
    c.params["puissance_bios_refuse"] = refuse
    return c


def gagne(c, res):
    """Plus rapide qu'à l'origine, sans dépasser la limite de puissance permise."""
    assert res.statut == "valide", (res.statut, res.motif)
    o, f = res.origine.en_dict(), res.final.en_dict()
    assert problemes(c, Mode.OC, f) == [] and c.reglage == c.origine
    avant, apres = (avec_reglage(c, r, lambda: (c.score_vrai(), c.point("score")["p"])) for r in (o, f))
    assert apres[0] > avant[0] * 1.01 and apres[1] <= f[P]
    return f


@pytest.mark.parametrize("graine", [1, 2, 3, 4])
@pytest.mark.parametrize("refuse", [True, False])
def test_bios_qui_ne_laisse_pas_monter(tmp_path, graine, refuse):
    c = carte_bios(graine, refuse=refuse)
    res, _ = rechercher_en_simulation(c, tmp_path, OC)
    f = gagne(c, res)
    assert f[P] == res.origine[P] and f["decalage_gpu_mhz"] >= 30
    # Demandée 3 fois (un pilote qui redémarre peut refuser une fois), puis plus jamais.
    assert [e.reglage[P] > res.origine[P] for e in res.historique] == [True] * 3 + [False] * (len(res.historique) - 3)
    assert [a for a in res.avertissements if FIXE in a]


@pytest.mark.parametrize("graine", [1, 3])
def test_bios_qui_laisse_monter_un_peu(tmp_path, graine):
    c = carte_bios(graine, 1.05)
    res, _ = rechercher_en_simulation(c, tmp_path, OC)
    assert gagne(c, res)[P] == c.params["puissance_bios_w"] > res.origine[P]
    assert not [a for a in res.avertissements if FIXE in a]


@pytest.mark.parametrize("kw", [dict(puissance_deja_max=True), dict(puissance_verrouillee=True)])
def test_limite_basse_qui_freine_meme_la_charge_legere(tmp_path, kw):
    """« Fréquence visée non atteinte » : à chaque essai, la recherche concluait que le réglage ne prouvait rien."""
    c = creer_carte("nvidia", 3, **kw)
    c.params["c_puissance"] *= 2.5
    res, _ = rechercher_en_simulation(c, tmp_path, OC)
    assert res.statut == "valide", (res.statut, res.motif)
    assert res.final["decalage_gpu_mhz"] >= 30 and not [e for e in res.historique if e.verdict == Verdict.NON_CONCLUANT]
    if "puissance_deja_max" in kw:
        gagne(c, res)


def test_reprise_apres_un_refus(tmp_path):
    """Le refus est relu dans le journal : la limite n'est pas redemandée, et la recherche reprend."""
    c = carte_bios(3, refuse=True)

    def pause(s):
        def obs(t, d):
            if t == "essai" and d["numero"] == 6:
                s.pause_demandee = True
        s.observateur = obs
    res, _ = rechercher_en_simulation(c, tmp_path, OC, sur_session=pause)
    assert res.statut == "pause" and [e.puissance_max for e in res.historique[:3]] == [res.origine[P]] * 3
    res, _ = rechercher_en_simulation(c, tmp_path, OC, reprise=True, confirmer_reprise=lambda: True)
    gagne(c, res)
    assert not [e for e in res.historique if e.numero > 6 and e.reglage[P] > res.origine[P]]


def test_revalidation_d_un_reglage_a_puissance_relevee(tmp_path):
    """Trouvé avec une limite relevée, que la carte refuse maintenant (BIOS changé) : revalidé à la limite permise."""
    c = carte_bios(3, 1.2)
    trouve = rechercher_en_simulation(c, tmp_path / "avant", OC)[0].final
    c = carte_bios(3)
    assert trouve[P] > c.reglage[P]
    o = Options(mode=Mode.OC, duree=Duree.RAPIDE, revalider=trouve.en_dict())
    res, _ = rechercher_en_simulation(c, tmp_path / "apres", o)
    assert res.statut == "valide" and res.final[P] == res.origine[P]


@pytest.mark.parametrize("limite,dit", [(None, True), (0, False)])
def test_carte_deja_au_maximum(tmp_path, limite, dit):
    c = creer_carte("nvidia", 3, puissance_deja_max=True)
    o = Options(mode=Mode.OC, duree=Duree.RAPIDE, autoriser_puissance_pct=limite)
    res, _ = rechercher_en_simulation(c, tmp_path, o)
    gagne(c, res)
    assert bool([a for a in res.avertissements if FIXE in a]) == dit  # voulu par l'utilisateur : rien à dire


@pytest.mark.parametrize("mode", [Mode.OC_UV, Mode.UV])
def test_autres_modes_jamais_concernes(tmp_path, mode):
    res, _ = rechercher_en_simulation(carte_bios(3, refuse=True), tmp_path, Options(mode=mode, duree=Duree.RAPIDE))
    assert res.statut == "valide" and {e.reglage[P] for e in res.historique} == {res.origine[P]}
    assert not [a for a in res.avertissements if FIXE in a]


@pytest.mark.parametrize("puissance,chaleur,freq,mode1,attendu", [
    (1.0, 0.0, 2000.0, True, Verdict.STABLE), (1.0, 0.0, 2000.0, False, Verdict.NON_CONCLUANT),
    (1.0, 1.0, 2000.0, True, Verdict.NON_CONCLUANT),  # la chaleur aussi : ce n'est plus la seule limite de puissance
    (0.0, 0.0, 2000.0, True, Verdict.NON_CONCLUANT)])  # rien ne la freine, et elle n'y arrive pas
def test_ce_que_la_limite_de_puissance_excuse(puissance, chaleur, freq, mode1, attendu):
    e = [Echantillon(t=float(i), temp_gpu=60.0, puissance_w=200.0, freq_gpu=freq, freq_vram=1000.0,
                     bride_puissance=i < 20 * puissance, bride_thermique=i < 20 * chaleur) for i in range(20)]
    c = ResultatCharge(TypeCharge.LEGERE, "outil", 60, termine=True, echantillons=e)
    j = juger(Marque.NVIDIA, [c], score_attendu=None, t=config.T_MIN, frequence_visee=2500.0, puissance_respectee=mode1)
    assert j.verdict == attendu
