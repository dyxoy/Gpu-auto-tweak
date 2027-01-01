"""Pannes du pilote, de la carte, des outils et du système : jamais de réglage laissé actif."""

import pytest

from gpu_tuner.analyse.criteres import ResultatCharge, juger
from gpu_tuner.config import Options
from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, TypeCharge, Verdict
from gpu_tuner.moteur import Session
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.simulation import PAS_SIMULATION_S, rechercher_en_simulation
from gpu_tuner.systeme.simule import SystemeSimule


def lancer(tmp_path, carte, mode=Mode.OC_UV, **kw):
    return rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE), **kw)


def session_prete(tmp_path, carte, mode=Mode.OC):
    s = Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "j.jsonl"),
                Options(mode=mode, duree=Duree.RAPIDE, vram=True), pas_echantillon_s=PAS_SIMULATION_S)
    s.demarrer()
    s.mesurer_reference()
    return s


# ---------------------------------------------------------------- pilote
@pytest.mark.parametrize("marque,fonction,seuil", [
    ("nvidia", "nvmlDeviceSetGpcClkVfOffset", 90), ("nvidia", "nvmlDeviceSetGpuLockedClocks", 0),
    ("amd", "SetGPUVoltage", 0), ("amd", "SetGPUMaxFrequency", 0)])
def test_pilote_qui_refuse_une_valeur(tmp_path, marque, fonction, seuil):
    carte = creer_carte(marque, 3, refus={fonction: seuil})
    res, s = lancer(tmp_path, carte)
    assert carte.reglage == carte.origine
    refus = [e for e in res.historique if any("refusé" in m for m in e.motifs)]
    assert refus and all(e.verdict == Verdict.NON_CONCLUANT for e in refus)


@pytest.mark.parametrize("marque,fonction", [("nvidia", "nvmlDeviceSetGpcClkVfOffset"),
                                             ("amd", "SetGPUMaxFrequency"), ("amd", "SetGPUVoltage")])
def test_pilote_qui_applique_une_autre_valeur(tmp_path, marque, fonction):
    carte = creer_carte(marque, 4, applique_autre={fonction: 5})
    res, s = lancer(tmp_path, carte, mode=Mode.OC if "Max" in fonction or "Gpc" in fonction else Mode.UV)
    assert carte.reglage == carte.origine
    assert any(any("relecture" in m for m in e.motifs) for e in res.historique)
    assert all(e.verdict == Verdict.NON_CONCLUANT for e in res.historique if any("relecture" in m for m in e.motifs))


def test_fonction_absente_mode_impossible_explique(tmp_path):
    carte = creer_carte("nvidia", 5, fonctions_absentes=["nvmlDeviceSetGpuLockedClocks"])
    res, s = lancer(tmp_path, carte, mode=Mode.OC_UV)
    assert res.statut == "arret" and "plafonner la fréquence" in res.motif
    assert carte.appels_ecriture == []  # aucune écriture, aucun essai à l'aveugle
    res1, _ = lancer(tmp_path / "m1", carte, mode=Mode.OC)  # le mode 1 reste possible
    assert res1.statut == "valide"


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_pilote_qui_change_de_version(tmp_path, marque):
    carte = creer_carte(marque, 6, version_change_apres_ecritures=4)
    res, s = lancer(tmp_path, carte)
    assert res.statut == "pilote_change" and "nouvelle recherche" in res.motif
    assert carte.reglage == carte.origine
    assert lire_journal(tmp_path / "essais.jsonl").entrees[-1]["type"] == "pilote_change"


# ---------------------------------------------------------------- sécurité pendant les tests
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_capteurs_muets(tmp_path, marque):
    carte = creer_carte(marque, 7, capteurs_muets_apres_lectures=60)
    res, s = lancer(tmp_path, carte, soufflerie=None)  # silence pendant une charge (pendant le refroidissement : test_refroidissement.py)
    assert res.statut == "arret" and "capteurs" in res.motif
    assert carte.reglage == carte.origine


def test_surchauffe_a_l_origine(tmp_path):
    carte = creer_scenario("nvidia-surchauffe")
    res, s = lancer(tmp_path, carte)
    assert res.statut == "arret" and "température" in res.motif
    assert carte.reglage == carte.origine


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_surchauffe_pendant_un_essai(tmp_path, marque):
    carte = creer_carte(marque, 8)
    vus = []

    def observateur(evt, d):
        if evt == "essai" and not vus:
            vus.append(d["numero"])
            carte.pannes.surchauffe = True
        if evt == "verdict" and d.numero == (vus[0] if vus else None):
            carte.pannes.surchauffe = False
            carte.temperature = 40.0
            assert d.verdict == Verdict.INSTABLE and d.thermique
            assert carte.reglage == carte.origine  # origine remise immédiatement

    res, s = lancer(tmp_path, carte, observateur=observateur)
    assert vus and carte.reglage == carte.origine


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_test_bloque(tmp_path, marque):
    carte = creer_carte(marque, 9)
    vus = []

    def observateur(evt, d):
        if evt == "essai" and not vus:
            vus.append(d["numero"])
            carte.pannes.outil_bloque = True
        if evt == "verdict" and vus and d.numero == vus[0]:
            carte.pannes.outil_bloque = False
            assert d.verdict == Verdict.INSTABLE and any("bloqué" in m for m in d.motifs)
            assert carte.reglage == carte.origine

    res, s = lancer(tmp_path, carte, observateur=observateur)
    assert vus and res.statut in ("valide", "aucun") and carte.reglage == carte.origine


def test_arret_d_urgence(tmp_path):
    carte = creer_carte("amd", 10)
    s_ref = []

    def observateur(evt, d):
        if evt == "essai" and d["numero"] == 3:
            s_ref[0].arret_urgence = True

    def configurer(systeme):
        pass

    import gpu_tuner.moteur as m
    from gpu_tuner.simulation import rechercher_en_simulation as r
    original = m.Session.__init__

    def init(self, *a, **k):
        original(self, *a, **k)
        s_ref.append(self)

    m.Session.__init__ = init
    try:
        res, s = r(carte, tmp_path, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE), observateur=observateur)
    finally:
        m.Session.__init__ = original
    assert res.statut == "arret" and "urgence" in res.motif
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- critères
def test_vram_qui_perd_en_performance_sans_planter_est_instable(tmp_path):
    carte = creer_carte("nvidia", 11)
    s = session_prete(tmp_path, carte)
    base = s.essai(s.origine.avec(decalage_gpu_mhz=15))
    zone = int(carte.params["vram_ecc"] + 0.5 * (carte.params["vram_crash"] - carte.params["vram_ecc"]))
    assert carte.erreurs_vram() == 0
    e = s.essai(s.origine.avec(decalage_gpu_mhz=15, decalage_vram_mhz=zone), "vram",
                score_minimum=base.score * (1 - s.reference.t))
    assert e.verdict == Verdict.INSTABLE
    assert any("VRAM qui corrige des erreurs" in m for m in e.motifs)


@pytest.mark.parametrize("mode", [Mode.OC, Mode.OC_UV])
def test_frequence_visee_non_atteinte(tmp_path, monkeypatch, mode):
    from gpu_tuner.materiel.simulation import carte as module_carte

    carte = creer_carte("nvidia", 12)
    s = session_prete(tmp_path, carte, mode)
    # Seule la charge légère devient aussi gourmande qu'une charge lourde : bridée par la puissance,
    # elle n'atteint plus la fréquence visée (le score, lui, n'est pas touché).
    monkeypatch.setitem(module_carte.CHARGES, "legere", 1.3)
    faites, executer = [], s.executer_charge
    monkeypatch.setattr(s, "executer_charge", lambda c, *a, **k: faites.append(c) or executer(c, *a, **k))
    plafond = 0 if mode == Mode.OC else s.bornes.plages["plafond_gpu_mhz"].max
    e = s.essai(s.origine.avec(decalage_gpu_mhz=60, plafond_gpu_mhz=plafond))
    assert faites.count(TypeCharge.VRAM) == (mode == Mode.OC)
    if mode == Mode.OC:  # la limite de puissance est respectée : le haut de la courbe est vérifié avec la mémoire
        assert e.verdict == Verdict.STABLE
        return
    assert e.verdict == Verdict.NON_CONCLUANT and e.point_non_atteint
    assert any("non atteinte" in m for m in e.motifs)


def test_juger_point_non_atteint_amd():
    ech = [Echantillon(t=i, temp_gpu=60, puissance_w=100, freq_gpu=2000, freq_vram=2500) for i in range(10)]
    c = ResultatCharge(TypeCharge.LEGERE, "x", 60, termine=True, echantillons=ech)
    j = juger(Marque.AMD, [c], score_attendu=None, t=0.01, frequence_visee=2400)
    assert j.verdict == Verdict.NON_CONCLUANT and j.point_non_atteint


def test_activite_utilisateur_refait_le_test(tmp_path):
    carte = creer_carte("nvidia", 13)

    def configurer(systeme):
        systeme.tests_avec_activite = 3  # pendant la référence : les tests de référence sont refaits ?

    res, s = lancer(tmp_path, carte, configurer_systeme=configurer)
    assert res.statut in ("valide", "aucun")
    assert carte.reglage == carte.origine
