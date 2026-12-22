"""Charges de test selon le mode (SPEC.md §9.2) et preuve du point visé par les charges haute fréquence.

Constat du PC de test (partie 5, RTX 5070) : sous la charge lourde, la carte est bridée par la puissance
94 % du temps et reste loin de sa fréquence maximale ; le score (Blender) et le contrôle de VRAM tournent à
pleine fréquence sans bridage. Un undervolt échoue au point le plus haut : ce sont eux qui l'éprouvent.
"""

from __future__ import annotations

from dataclasses import asdict

import pytest

from gpu_tuner import config
from gpu_tuner.analyse.criteres import ResultatCharge, juger
from gpu_tuner.config import Options
from gpu_tuner.journal import Journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, TypeCharge, Verdict
from gpu_tuner.moteur import Reference, Session
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.simulation import PAS_SIMULATION_S
from gpu_tuner.systeme.simule import SystemeSimule

T = TypeCharge


def session(tmp_path, mode: Mode, duree: Duree = Duree.NORMALE) -> Session:
    carte = creer_carte("nvidia", 3)
    return Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "j.jsonl"),
                   Options(mode=mode, duree=duree), pas_echantillon_s=PAS_SIMULATION_S)


def duree_de(plan, type_):
    return sum(d for c, d in plan if c == type_)


# ---------------------------------------------------------------- plans
@pytest.mark.parametrize("mode", [Mode.UV, Mode.OC_UV])
def test_undervolt_charge_lourde_courte_temps_aux_charges_hautes(tmp_path, mode):
    s, oc = session(tmp_path, mode), session(tmp_path / "oc", Mode.OC)
    for phase in ("gros", "fin"):
        plan, plan_oc = s.plan(phase), oc.plan(phase)
        assert plan[0] == (T.LOURDE, config.LOURDE_UV_S)  # préchauffage avant les scores, gardé en tête
        assert duree_de(plan, T.LOURDE) < duree_de(plan_oc, T.LOURDE)
        assert duree_de(plan, T.LEGERE) > duree_de(plan_oc, T.LEGERE)
        assert duree_de(plan, T.CRENEAUX) > duree_de(plan_oc, T.CRENEAUX)
        assert sum(d for _, d in plan) == pytest.approx(sum(d for _, d in plan_oc))  # même durée d'essai
        assert [c for c, _ in plan].count(T.SCORE) == [c for c, _ in plan_oc].count(T.SCORE)


def test_overclocking_garde_la_charge_lourde_entiere(tmp_path):
    plan = session(tmp_path, Mode.OC).plan("gros")
    u = config.DUREES[Duree.NORMALE]["gros"] / 3
    assert plan[0] == (T.LOURDE, u) and duree_de(plan, T.LEGERE) == u


@pytest.mark.parametrize("mode", [Mode.UV, Mode.OC_UV])
def test_undervolt_validation_haute_frequence(tmp_path, mode):
    plan = session(tmp_path, mode).plan("validation")
    types = [c for c, _ in plan]
    assert T.VRAM in types  # même sans réglage de la VRAM : pleine fréquence, jamais bridé
    assert all(d == config.LOURDE_UV_S for c, d in plan if c == T.LOURDE)
    total = sum(d for _, d in plan)
    assert total >= config.DUREES[Duree.NORMALE]["validation"]
    assert duree_de(plan, T.LOURDE) / total < 0.05
    assert duree_de(plan, T.LEGERE) + duree_de(plan, T.CRENEAUX) + duree_de(plan, T.SCORE) > total / 2


def test_overclocking_validation_inchangee(tmp_path):
    types = {c for c, _ in session(tmp_path, Mode.OC).plan("validation")}
    assert {T.LOURDE, T.LEGERE, T.CRENEAUX, T.JEU, T.SCORE} <= types


# ---------------------------------------------------------------- preuve du point visé
def ech(f: float, bride: bool = False) -> Echantillon:
    return Echantillon(t=1.0, temp_gpu=60.0, puissance_w=200.0, freq_gpu=f, freq_vram=10000.0,
                       bride_puissance=bride)


def charge(type_: TypeCharge, f: float, bride: float = 0.0, n: int = 20, score: float | None = None):
    k = round(bride * n)
    return ResultatCharge(type_, "outil", 60, termine=True, score=score,
                          echantillons=[ech(f, i < k) for i in range(n)])


VISEES = {T.LEGERE: 2700.0, T.SCORE: 2880.0}


def test_score_non_bride_prouve_le_point_meme_si_la_charge_legere_reste_en_dessous():
    j = juger(Marque.NVIDIA, [charge(T.LEGERE, 2500.0), charge(T.SCORE, 2880.0, score=1830.0)],
              score_attendu=None, t=0.01, frequence_visee=VISEES)
    assert j.verdict == Verdict.STABLE


def test_charge_legere_bridee_mais_score_atteint():
    j = juger(Marque.NVIDIA, [charge(T.LEGERE, 2700.0, bride=0.5), charge(T.SCORE, 2880.0, score=1830.0)],
              score_attendu=None, t=0.01, frequence_visee=VISEES)
    assert j.verdict == Verdict.STABLE


def test_toutes_les_charges_hautes_bridees_non_concluant():
    j = juger(Marque.NVIDIA, [charge(T.LEGERE, 2700.0, bride=0.5), charge(T.SCORE, 2880.0, bride=0.9, score=1.0)],
              score_attendu=None, t=0.01, frequence_visee=VISEES)
    assert j.verdict == Verdict.NON_CONCLUANT and j.point_non_atteint
    assert "50\u00a0% des mesures bridées" in j.motifs[0] and "90\u00a0% des mesures bridées" in j.motifs[0]


def test_charge_lourde_bridee_ne_compte_pas():
    """La charge lourde n'éprouve pas le point : bridée ou non, elle ne le prouve ni ne l'infirme."""
    j = juger(Marque.NVIDIA, [charge(T.LOURDE, 2450.0, bride=0.94), charge(T.LEGERE, 2700.0)],
              score_attendu=None, t=0.01, frequence_visee=VISEES)
    assert j.verdict == Verdict.STABLE


def test_aucune_charge_haute_n_atteint_le_point():
    j = juger(Marque.NVIDIA, [charge(T.LEGERE, 2500.0), charge(T.SCORE, 2700.0, score=1.0)],
              score_attendu=None, t=0.01, frequence_visee=VISEES)
    assert j.verdict == Verdict.NON_CONCLUANT and j.point_non_atteint
    assert "2500\u00a0MHz mesurés pour 2700\u00a0MHz visés" in j.motifs[0]


def test_plafond_verifie_aussi_par_le_score():
    j = juger(Marque.NVIDIA, [charge(T.SCORE, 2880.0, score=1.0)], score_attendu=None, t=0.01,
              frequence_visee=None, plafond=2600.0)
    assert j.verdict == Verdict.NON_CONCLUANT and j.plafond_depasse


# ---------------------------------------------------------------- référence
def test_reference_frequences_hautes_et_haut_de_courbe(tmp_path):
    s = session(tmp_path, Mode.UV, Duree.RAPIDE)
    s.demarrer()
    ref = s.mesurer_reference()
    assert T.LEGERE.value in ref.f_hautes
    assert ref.f_haute == max([ref.f_legere, *ref.f_hautes.values()])
    visees = s.frequence_visee(s.origine.avec(decalage_gpu_mhz=30))
    assert visees is not None and set(visees) == set(ref.frequences_hautes())
    assert all(visees[c] == f + 30 for c, f in ref.frequences_hautes().items())


def test_reference_d_un_ancien_journal_sans_frequences_hautes():
    d = asdict(Reference(scores=[1.0], score=1.0, t=0.01, puissance_w=None, f_score=2800.0, f_legere=2700.0,
                         freq_vram_legere=None, temp_max_gpu=None, temp_max_memoire=None,
                         temp_max_point_chaud=None, tension_mv=None))
    d.pop("f_hautes")
    ref = Reference(**d)
    assert ref.frequences_hautes() == {T.LEGERE: 2700.0} and ref.f_haute == 2700.0


def test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas():
    """Charge légère synchronisée (partie 5) : la carte peut y tourner sous sa fréquence maximale."""
    ref = Reference(scores=[1.0], score=1.0, t=0.01, puissance_w=None, f_score=2880.0, f_legere=2500.0,
                    freq_vram_legere=None, temp_max_gpu=None, temp_max_memoire=None, temp_max_point_chaud=None,
                    tension_mv=None, f_hautes={"legere": 2500.0, "score": 2880.0})
    assert ref.f_haute == 2880.0
