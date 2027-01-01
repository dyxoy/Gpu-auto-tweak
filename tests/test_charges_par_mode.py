"""Charges de test selon le mode (SPEC.md §9.2) et preuve du point visé par les charges haute fréquence.

Constat du PC de test (partie 5, RTX 5070) : sous la charge lourde, la carte est bridée par la puissance
94 % du temps et reste loin de sa fréquence maximale ; le score (Blender) et le contrôle de VRAM tournent à
pleine fréquence sans bridage. Un undervolt échoue au point le plus haut : ce sont eux qui l'éprouvent.
"""

from __future__ import annotations

from dataclasses import asdict

import pytest

from gpu_tuner import config
from gpu_tuner.analyse.criteres import ResultatCharge, juger, passages_compares
from gpu_tuner.config import Options
from gpu_tuner.journal import Journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, Reglage, TypeCharge, Verdict
from gpu_tuner.moteur import Reference, ResultatEssai, Session
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.simulation import PAS_SIMULATION_S
from gpu_tuner.systeme.simule import SystemeSimule

T = TypeCharge


def session(tmp_path, mode: Mode, duree: Duree = Duree.NORMALE, marque: str = "nvidia") -> Session:
    carte = creer_carte(marque, 3)
    return Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "j.jsonl"),
                   Options(mode=mode, duree=duree), pas_echantillon_s=PAS_SIMULATION_S)


def strategie(s, **ref):
    """La stratégie de cette session, sans mesure de référence : seulement les valeurs données."""
    from types import SimpleNamespace

    from gpu_tuner.strategies import strategie_pour

    s.origine = s.pilote.lire_reglage()
    s.bornes = SimpleNamespace(plages=s.pilote.plages())
    s.reference = SimpleNamespace(f_score=2000.0, f_haute=2400.0, **ref)
    return strategie_pour(s)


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


@pytest.mark.parametrize("mode", list(Mode))
def test_rapide_essais_complets_autour_de_la_limite(tmp_path, mode):
    """Recherche rapide : montée et validation plus courtes, mais mêmes essais qu'en normale une fois la limite trouvée."""
    rapide, normale = session(tmp_path / "r", mode, Duree.RAPIDE), session(tmp_path / "n", mode, Duree.NORMALE)
    for phase in ("fin", "vram", "mesure"):
        assert rapide.plan(phase) == normale.plan(phase)
    for phase in ("gros", "validation"):
        assert sum(d for _, d in rapide.plan(phase)) <= 0.55 * sum(d for _, d in normale.plan(phase))


@pytest.mark.parametrize("scores, garde", [
    ({60: 1010.0}, 60),  # plus rapide que l'origine : gardé tout de suite
    ({60: 999.0, 45: 1012.0}, 45),  # même un petit écart est comparé (01/01/2027)
    ({60: 995.0, 45: 990.0}, 60),  # plus petit que le bruit, et rien de mieux plus bas : gardé
    ({60: 990.0, 45: 1012.0}, 45),  # un pas plus bas, il est plus rapide
    ({60: 990.0, 45: 980.0}, 60),  # il est pire : le premier reste
    ({60: 990.0, 45: "trop de watts"}, 60),
    ({60: 990.0, 45: "rien prouvé"}, 60),
    ({60: 990.0, 45: "instable", 30: 1000.0}, 30),  # 45 instable : jamais de retour à 60, plus poussé
    ({60: 990.0, 45: "instable", 30: 985.0}, None),  # comparé une seule fois : 15 n'est pas essayé
    ({30: 990.0, 15: 1000.0}, 15),
    ({15: 990.0}, 15),  # plus rien à baisser
    # Même le meilleur des deux perd plus que le bruit de mesure (1 %) : ce n'est pas « plus de performances ».
    ({60: 989.0, 45: 980.0}, None),
    ({15: 985.0}, None)])
def test_mode_2_jamais_plus_lent_si_possible(tmp_path, scores, garde):
    """Le réglage final, marges prises, est mesuré avant la validation longue ; s'il est plus lent qu'à l'origine, un pas
    de décalage de moins est mesuré aussi. Un seul réglage passe la validation."""
    s = session(tmp_path, Mode.OC_UV)
    r0 = Reglage(decalage_gpu_mhz=max(scores), decalage_vram_mhz=0, plafond_gpu_mhz=2400, limite_puissance_w=200)
    strat, vus = strategie(s, score=1000.0, t=0.01, puissance_w=200.0), []

    def essai(r, phase="gros", score_minimum=None):
        vus.append((phase, r["decalage_gpu_mhz"]))
        x = scores[r["decalage_gpu_mhz"]]
        verdict = {"instable": Verdict.INSTABLE, "rien prouvé": Verdict.NON_CONCLUANT}.get(x, Verdict.STABLE)
        return ResultatEssai(1, r, verdict, score=x if isinstance(x, float) else 1005.0,
                             puissance_w=210.0 if x == "trop de watts" else 200.0, phase=phase)

    s.essai = essai
    s._verifier_jeu = lambda: None  # aucune carte ouverte ici ; voir tests/test_carte_fragile.py
    final, mesure = s.valider_final(strat, r0, marges=False)
    if garde is None:
        assert final is None and mesure is None and strat.explication and not [v for v in vus if v[0] == "validation"]
    else:
        assert final == r0.avec(decalage_gpu_mhz=garde) and mesure.phase == "mesure"
        assert [v for v in vus if v[0] == "validation"] == [("validation", garde)]
    assert {d for _, d in vus} == set(scores)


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


# ---------------------------------------------------------------- validation longue « en boucle »
def jouer(s: Session, plan):
    t0 = s._maintenant()
    charges = s._executer_plan(plan, None)
    return charges, s._maintenant() - t0


@pytest.mark.parametrize("absents", [(), ("jeu",)])
@pytest.mark.parametrize("mode", [Mode.OC, Mode.UV])
def test_validation_vraiment_longue_benchmark_en_boucle(tmp_path, mode, absents):
    """Le benchmark s'arrête tout seul (60 s ici, 34 s de rendu sur la RTX 5070) : il est relancé jusqu'à ses 5 min.
    Sans jeu de test, son temps va aux autres charges au lieu de disparaître."""
    s = session(tmp_path, mode)
    s.banc = banc_simule(s.systeme.carte, absents)
    plan = s.plan("validation")
    charges, duree = jouer(s, plan)
    assert duree >= config.DUREES[Duree.NORMALE]["validation"]
    tours = [c for c, _ in plan].count(T.SCORE)
    assert tours >= 2 and [c.charge for c in charges].count(T.SCORE) == 5 * tours
    assert (T.JEU in {c.charge for c in charges}) == (not absents)


def test_boucle_arretee_au_premier_probleme(tmp_path, monkeypatch):
    s = session(tmp_path, Mode.OC)
    passages: list[float] = []

    def faux(type_, duree, index_outil=0, **k):
        passages.append(duree)
        s.systeme.carte.t += duree_passage
        return ResultatCharge(type_, "outil", duree, termine=True, **resultats[min(len(passages), len(resultats)) - 1])

    monkeypatch.setattr(s, "executer_charge", faux)
    for duree_passage, resultats, attendu in (
            (50.0, [{"score": 1.0}], 6),
            (50.0, [{"score": 1.0}, {"score": 1.0}, {"plantage": True}], 3),  # plantage au 3e passage
            (50.0, [{"score": None}], 1),  # aucun score lu : pas la peine d'insister
            (1.0, [{"score": 1.0}], 1),  # l'outil ne tourne pas vraiment : jamais 300 relances
            (280.0, [{"score": 1.0}], 1)):
        passages.clear()
        s._executer_plan([(T.SCORE, 300.0)], None)
        assert len(passages) == attendu, (duree_passage, resultats)
    passages.clear()
    duree_passage, resultats = 50.0, [{"score": 1.0}]
    s._executer_plan([(T.SCORE, 0.0)] * 3, None)  # essais courts : un passage chacun, comme avant
    assert len(passages) == 3


@pytest.mark.parametrize("prevus,temperatures,attendu,comptes", [
    (3, [70], 3, 3),  # déjà à sa température : rien de plus
    (3, [60, 70], 4, 3),  # premier passage trop froid : il est remplacé
    (3, [60, 65, 70], 5, 3),
    (3, [60, 64, 68, 72, 76, 80], 5, 5),  # ne se stabilise pas : 2 passages de plus au maximum
    (5, [60, 70], 5, 4),  # il en reste assez
    (1, [70], 3, 3)])
def test_toujours_une_moyenne_de_3_passages(tmp_path, monkeypatch, prevus, temperatures, attendu, comptes):
    """Demande de l'utilisateur (30/12/2026) : une perte ou un gain ne se juge jamais sur un ou deux passages."""
    s = session(tmp_path, Mode.UV)
    faits = []

    def faux(type_, duree, index_outil=0, **k):
        faits.append(type_)
        c = charge(type_, 2880.0, score=100.0 if type_ == T.SCORE else None)
        for e in c.echantillons:
            e.temp_gpu = float(temperatures[min(faits.count(T.SCORE), len(temperatures)) - 1])
        return c

    monkeypatch.setattr(s, "executer_charge", faux)
    charges = s._executer_plan([(T.LOURDE, 60.0)] + [(T.SCORE, 0.0)] * prevus + [(T.LEGERE, 60.0)], None)
    assert faits == [T.LOURDE] + [T.SCORE] * attendu + [T.LEGERE]
    assert len(passages_compares(charges)) == comptes


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("duree", list(Duree))
def test_au_moins_3_passages_a_chaque_etape(tmp_path, mode, duree):
    s = session(tmp_path, mode, duree)
    for phase in ("gros", "fin", "vram", "mesure"):
        assert [c for c, _ in s.plan(phase)].count(T.SCORE) >= config.PASSAGES_MIN


def test_carte_qui_chauffe_entre_deux_benchmarks():
    """Validation : la carte chauffe d'un passage à l'autre, ce n'est pas une instabilité (sinon tout serait refusé).
    Une série courte de scores à comparer garde la règle."""
    froid, chaud = charge(T.SCORE, 2880.0, score=1830.0), charge(T.SCORE, 2880.0, score=1830.0)
    for e in chaud.echantillons:
        e.temp_gpu = 68.0
    juge = {s: juger(Marque.NVIDIA, [froid, chaud], score_attendu=1830.0, t=0.01, frequence_visee=None, serie_courte=s)
            for s in (True, False)}
    assert juge[True].verdict == Verdict.NON_CONCLUANT and juge[False].verdict == Verdict.STABLE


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
