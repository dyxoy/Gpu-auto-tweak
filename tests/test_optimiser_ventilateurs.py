"""Tests qui trouvent les préréglages de ventilation (SPEC.md §12 bis), sur des cartes simulées qui chauffent plus ou
moins, et par tout le chemin de la « vraie » carte (NVML, outils et Windows imités). À tester sur le PC."""

from __future__ import annotations

import argparse

import pytest

from gpu_tuner import config, optimiser_ventilateurs
from gpu_tuner import ventilation as v
from gpu_tuner.config import Options
from gpu_tuner.interface import materiel as reel
from gpu_tuner.journal import Journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Mode, TypeCharge
from gpu_tuner.moteur import ArretRecherche
from gpu_tuner.optimiser_ventilateurs import LIMITE_PALIER_C, TestsVentilateurs
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.securite import ventilateurs as sven
from gpu_tuner.simulation import PAS_SIMULATION_S
from gpu_tuner.systeme import verrou
from gpu_tuner.systeme.simule import SystemeSimule
from tests.test_recherche_reelle import arguments, lancer, preparer

IMPOSER = "nvmlDeviceSetFanSpeed_v2"


def essais_pour(tmp_path, carte, observateur=None, **k):
    paliers: list[v.Palier] = []

    def observer(evt, donnee):
        if evt == "palier":
            paliers.append(donnee)
        if observateur:
            observateur(evt, donnee)
    t = TestsVentilateurs(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "e.jsonl"),
                          Options(mode=Mode.OC), pas_echantillon_s=PAS_SIMULATION_S, observateur=observer, **k)
    return t, paliers


@pytest.mark.parametrize("perte", [0, 0.001, 0.003])
@pytest.mark.parametrize("graine", range(1, 7))
def test_silencieux_sans_perdre_de_performances(tmp_path, graine, perte):
    carte = creer_carte("nvidia", graine)
    carte.params["perte_par_degre"] = perte
    reglage = dict(carte.reglage)
    t, paliers = essais_pour(tmp_path, carte)
    m = t.optimiser()
    duree = carte.t
    assert carte.ventilateur == -1 and carte.reglage == reglage  # ventilateurs rendus, réglage jamais touché
    p = m.prereglages
    assert list(p) == list(v.NIVEAUX)
    assert p["silencieux"].vitesse <= p["equilibre"].vitesse <= p["frais"].vitesse
    assert p["silencieux"].temperature <= v.CIBLES_C["silencieux"] + 1

    # Contrôle indépendant : performances réelles de la carte simulée, à la température de chaque préréglage.
    def performances(temperature):
        carte.temperature = temperature
        return carte.score_vrai("score")
    usine = performances(m.temperature_usine)
    for n, x in p.items():
        assert performances(x.temperature) >= usine * 0.985, n
        assert x.courbe.vitesse(x.temperature) >= x.vitesse
        assert x.courbe.vitesse(90) == 100 and x.courbe.vitesse(60) >= 30
    for q in paliers:
        assert not q.bon or performances(q.temperature) >= usine * 0.985
        assert q.bon or q.temperature >= LIMITE_PALIER_C - 1 or performances(q.temperature) < usine
    assert 35 * 60 < duree < 100 * 60  # « environ 1 heure »


@pytest.mark.parametrize(("score", "frequence", "bon"), [
    (100, 2800, True), (99.1, 2775, True), (98.9, 2800, False), (100, 2770, False), (105, 2900, True)])
def test_aucune_perte_ni_de_score_ni_de_frequence(tmp_path, monkeypatch, score, frequence, bon):
    t, _ = essais_pour(tmp_path, creer_carte("nvidia", 1))
    t.score, t.frequence = 100.0, 2800.0
    monkeypatch.setattr(optimiser_ventilateurs, "_score", lambda charges: score)
    monkeypatch.setattr(optimiser_ventilateurs, "_frequence", lambda charges: frequence)
    assert t._sans_perte([]) is bon


def test_palier_frais_mais_qui_perd_des_performances(tmp_path, monkeypatch):
    t, paliers = essais_pour(tmp_path, creer_carte("nvidia", 1))
    monkeypatch.setattr(t, "_mesurer", lambda limite: [])
    monkeypatch.setattr(optimiser_ventilateurs, "_temperature", lambda charges: 70.0)
    for bon in (True, False):
        monkeypatch.setattr(t, "_sans_perte", lambda charges, bon=bon: bon)
        assert t._palier(40).bon is bon
    monkeypatch.setattr(t, "_mesurer", lambda limite: None)  # trop chaud, abandonné
    assert t._palier(30).bon is False and len(paliers) == 3


def arrete(t, carte):
    with pytest.raises(ArretRecherche) as e:
        t.optimiser()
    assert carte.ventilateur == -1  # quoi qu'il arrive
    return e.value.motif


def test_carte_sans_ventilateurs_reglables(tmp_path):
    carte = creer_carte("nvidia", 1)
    carte.params["ventilateurs_fixes"] = True
    assert "ne laisse pas régler ses ventilateurs" in arrete(essais_pour(tmp_path, carte)[0], carte)
    assert carte.appels_ecriture == []


def test_carte_deja_trop_chaude_toute_seule(tmp_path):
    carte = creer_carte("nvidia", 1, surchauffe=True)
    assert "poussière" in arrete(essais_pour(tmp_path, carte)[0], carte)
    assert not any(a[0] == IMPOSER for a in carte.appels_ecriture)


def test_carte_qui_perd_des_performances_a_chaque_degre(tmp_path):
    """Seules des vitesses aussi rapides que celles de la carte conviennent."""
    carte = creer_carte("nvidia", 2)
    carte.params["perte_par_degre"] = 0.02
    t, _ = essais_pour(tmp_path, carte)
    m = t.optimiser()
    assert m.prereglages["silencieux"].temperature <= m.temperature_usine + 1


def test_arret_demande(tmp_path):
    carte = creer_carte("nvidia", 1)

    def observer(evt, _):
        if evt == "palier":
            t.arret_urgence = True
    t, paliers = essais_pour(tmp_path, carte, observer)
    assert arrete(t, carte).startswith("Tests des ventilateurs arrêtés") and len(paliers) == 1


def test_carte_instable_rien_n_est_garde(tmp_path):
    carte = creer_carte("nvidia", 1)
    carte.reglage.update(decalage_gpu_mhz=900)  # réglage appliqué trop poussé
    motif = arrete(essais_pour(tmp_path, carte)[0], carte)
    assert "n'est pas restée stable" in motif and "revalidez-le" in motif


def test_vitesse_refusee_par_la_carte(tmp_path):
    carte = creer_carte("nvidia", 1)
    carte.pannes.refus = {IMPOSER: 0}
    assert "a refusé la vitesse" in arrete(essais_pour(tmp_path, carte)[0], carte)


def test_reglage_change_pendant_les_tests(tmp_path):
    carte = creer_carte("nvidia", 1)

    def observer(evt, donnee):
        if evt == "palier":
            carte.reglage["decalage_gpu_mhz"] = 15
    assert "Le réglage de la carte a changé" in arrete(essais_pour(tmp_path, carte, observer)[0], carte)


def test_verification_ratee_on_recule(tmp_path, monkeypatch):
    """La courbe la plus silencieuse perd des performances pendant la vérification : elle est abandonnée."""
    carte = creer_carte("nvidia", 2)
    t, paliers = essais_pour(tmp_path, carte)
    mesurer, verifications = t._mesurer, []

    def faux(limite, complete=False):
        charges = mesurer(limite, complete)
        if complete:
            verifications.append({c.charge for c in charges})
            if len(verifications) == 1:
                for c in charges:
                    c.score = c.score and c.score * 0.97
        return charges
    monkeypatch.setattr(t, "_mesurer", faux)
    m = t.optimiser()
    assert len(verifications) == 2 and TypeCharge.LEGERE in verifications[0] and TypeCharge.JEU in verifications[0]
    lents = sorted(p.vitesse for p in paliers if p.temperature <= LIMITE_PALIER_C)
    assert m.prereglages["silencieux"].vitesse > lents[0]


def test_toutes_les_verifications_ratees(tmp_path, monkeypatch):
    carte = creer_carte("nvidia", 2)
    t, _ = essais_pour(tmp_path, carte)
    mesurer = t._mesurer
    monkeypatch.setattr(t, "_mesurer", lambda limite, complete=False: None if complete else mesurer(limite))
    assert "Aucune vitesse plus silencieuse" in arrete(t, carte)


# ---------------------------------------------------------------- toute la chaîne de la « vraie » carte
def outils(o, sans_surveillant=True):
    return argparse.Namespace(sans_surveillant=sans_surveillant, furmark=o.furmark, blender=o.blender,
                              memtest=o.memtest, jeu=None)


def test_chemin_de_la_vraie_carte(tmp_path):
    carte, o, m = preparer(tmp_path)
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    v.noter_choix(dossier, v.Choix(v.MANUELLE, v.courbe_manuelle()))
    carte.ventilateur = 40  # une courbe était suivie
    vus = []
    m.observateur = lambda evt, x: vus.append((evt, x))
    mesures = reel.tester_ventilateurs(outils(o), dossier, m)
    assert carte.ventilateur == -1 and carte.reglage == carte.origine
    assert list(mesures.prereglages) == list(v.NIVEAUX) and "plafond_gpu_mhz" not in mesures.reglage
    assert m.nvml._ouvertures == 0 and m.systeme.veille == [True, False]
    assert any(evt == "palier" for evt, _ in vus)
    for f in (verrou.FICHIER, sven.VERROU_EFFACEMENT):  # rendus : une recherche peut suivre
        assert not verrou.occupe(dossier, f)


def test_vraie_carte_gardien_absent_rien_n_est_ecrit(tmp_path, monkeypatch):
    carte, o, m = preparer(tmp_path)
    monkeypatch.setattr(sven.LienGardien, "commande", lambda self: ["programme-introuvable"])
    with pytest.raises(ArretRecherche, match="n'a pas démarré"):
        reel.tester_ventilateurs(outils(o, sans_surveillant=False), tmp_path, m)
    assert carte.appels_ecriture == [] and m.nvml._ouvertures == 0


def test_vraie_carte_gardien_intervenu(tmp_path, monkeypatch):
    carte, o, m = preparer(tmp_path)
    fins = []
    monkeypatch.setattr(sven.LienGardien, "demarrer", lambda self: None)
    monkeypatch.setattr(sven.LienGardien, "terminer", lambda self, rendus: fins.append(rendus))

    def battement(self):
        if carte.ventilateur >= 0:
            raise sven.GardienPerdu("intervenu")
    monkeypatch.setattr(sven.LienGardien, "battement", battement)
    with pytest.raises(ArretRecherche, match="arrêtés par prudence"):
        reel.tester_ventilateurs(outils(o, sans_surveillant=False), tmp_path, m)
    assert carte.ventilateur == -1 and fins == [True]


def test_deux_a_la_fois_refuse(tmp_path):
    carte, o, m = preparer(tmp_path)
    cle = verrou.Verrou(tmp_path)
    assert cle.prendre()
    with pytest.raises(ArretRecherche):
        reel.tester_ventilateurs(outils(o), tmp_path, m)
    cle.rendre()
    assert carte.appels_ecriture == []


def test_une_recherche_se_fait_avec_les_ventilateurs_de_la_carte(tmp_path, capsys):
    carte, o, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    v.noter_choix(dossier, v.Choix(v.MANUELLE, v.courbe_manuelle()))
    carte.ventilateur = 40
    assert lancer(tmp_path, m, arguments(o)) == 0, capsys.readouterr().out
    assert carte.ventilateur == -1 and not any(a[0] == IMPOSER for a in carte.appels_ecriture)
    assert v.lire_choix(dossier).actif  # suivie de nouveau après la recherche


def test_limite_de_temperature_sous_celle_de_la_recherche():
    assert max(v.CIBLES_C.values()) < config.Temperatures().gpu
