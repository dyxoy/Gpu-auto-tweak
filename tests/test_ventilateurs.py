"""Courbe des ventilateurs (SPEC.md §12 bis) : calcul, garde, programme qui la suit, gardien, effacement.

Carte et NVML imités ; les derniers essais lancent les vrais programmes (conducteur et gardien), reliés à une carte
simulée tenue dans un fichier. Sur la vraie carte : à tester sur le PC."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gpu_tuner import ventilation as v
from gpu_tuner.interface import cli
from gpu_tuner.materiel.base import ErreurPilote
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.carte import CarteSimulee
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.securite import ventilateurs as sven
from gpu_tuner.securite.garde import GardeVentilateurs, RefusReglage
from gpu_tuner.systeme.tache_demarrage import NOM_TACHE_VENTILATEURS
from gpu_tuner.systeme.verrou import Verrou

RACINE = Path(__file__).resolve().parents[1]
COURBE = v.courbe_manuelle()
IMPOSER, RENDRE = "nvmlDeviceSetFanSpeed_v2", "nvmlDeviceSetDefaultFanSpeed_v2"

courbes = st.lists(st.integers(0, 100), min_size=len(v.TEMPERATURES), max_size=len(v.TEMPERATURES)).map(
    lambda x: v.courbe_manuelle(sorted(x)))


# ---------------------------------------------------------------- courbe
@given(courbes, st.floats(0, 130), st.floats(0, 40))
def test_jamais_moins_vite_quand_il_fait_plus_chaud(courbe, t, plus):
    assert courbe.vitesse(t) <= courbe.vitesse(t + plus) <= 100
    assert t < v.PLEIN_C or courbe.vitesse(t) == 100
    assert v.Courbe.lue(courbe.en_liste()) == courbe


def test_vitesses_entre_les_points():
    assert [COURBE.vitesse(t) for t in (40, 60, 62.5, 65, 80, 89, 90, 99)] == [30, 30, 32, 35, 66, 97, 100, 100]


@pytest.mark.parametrize("valeur", [
    None, "60", [], [[90, 100]], [[60, 30], [90, 99]], [[60, 30], [91, 100]], [[59, 30], [90, 100]],
    [[60, 30], [70, 20], [90, 100]], [[60, 30], [60, 40], [90, 100]], [[60, -1], [90, 100]], [[60, True], [90, 100]],
    [[60, 30.0], [90, 100]], [[60], [90, 100]], [[60, 30], [70, 101], [90, 100]],
    [[60, 30], *([t, 40] for t in range(61, 80)), [90, 100]]])
def test_courbe_impossible_refusee(valeur):
    with pytest.raises(ValueError):
        v.Courbe.lue(valeur)


def test_regulateur_sans_a_coups():
    r = v.Regulateur(COURBE, 30)
    assert r.consigne(59, 0) is None  # froid : la carte coupe ses ventilateurs
    assert r.consigne(60, 1) == 30 and r.consigne(75, 2) == 52
    assert r.consigne(73, 3) == 52  # à 3 °C près, la vitesse ne redescend pas
    assert r.consigne(70, 4) == COURBE.vitesse(73)
    assert r.consigne(59, 5) == COURBE.vitesse(62)
    assert r.consigne(57, 10) == 30 and r.consigne(56, 29.9) == 30  # moins de 20 s : pas encore coupés
    assert r.consigne(58, 30) == 30  # il refait chaud : le compte repart
    assert r.consigne(57, 31) == 30 and r.consigne(57, 51) is None
    assert r.consigne(59.9, 52) is None and r.consigne(90, 53) == 100


@given(courbes, st.lists(st.floats(20, 110), min_size=1, max_size=60), st.integers(20, 40))
def test_regulateur_jamais_sous_la_courbe(courbe, temperatures, mini):
    r = v.Regulateur(courbe, mini)
    for i, t in enumerate(temperatures):
        voulue = r.consigne(t, float(i))
        if t >= v.ARRET_C:
            assert voulue is not None and max(mini, courbe.vitesse(t)) <= voulue <= 100
            assert t < v.PLEIN_C or voulue == 100


def test_prereglages_par_niveau_de_silence():
    paliers = [v.Palier(30, 84, False, 1000), v.Palier(40, 78, True, 1360), v.Palier(50, 70, True, 1700),
               v.Palier(60, 64, True, 2040)]
    p = v.prereglages(paliers, 30)
    assert [(n, p[n].vitesse, round(p[n].temperature)) for n in v.NIVEAUX] == [
        ("silencieux", 40, 78), ("equilibre", 47, 73), ("frais", 57, 66)]  # arrondi vers le haut
    assert p["equilibre"].tours == 1598
    for x in p.values():  # au point mesuré, la vitesse mesurée ; elle tient encore 3 °C plus haut
        assert x.courbe.vitesse(x.temperature) >= x.vitesse == x.courbe.vitesse(round(x.temperature) + v.PLATEAU_C)
    assert v.prereglages(paliers[:1], 30) == {}
    assert {x.vitesse for x in v.prereglages(paliers[:2], 30).values()} == {40}  # rien de plus frais n'a été essayé


def test_choix_et_mesures_relus(tmp_path):
    assert not v.lire_choix(tmp_path).actif
    c = v.Choix(v.MANUELLE, COURBE, COURBE, False, "carte A")
    v.noter_choix(tmp_path, c)
    assert v.lire_choix(tmp_path) == c and c.actif
    assert not v.Choix(v.AUTOMATIQUE, COURBE).actif and not v.Choix(v.MANUELLE).actif
    p = v.prereglages([v.Palier(40, 70.5, True, 1360)], 30)
    m = v.Mesures("carte A", {"decalage_gpu_mhz": 90}, "2026-12-26T10:00", p, 66.0, 48, None)
    v.noter_mesures(tmp_path, m)
    assert v.lire_mesures(tmp_path, "carte A") == m
    assert v.lire_mesures(tmp_path, "carte B") is None and v.lire_mesures(tmp_path, "") is None


@pytest.mark.parametrize("contenu", [
    "", "[]", '{"choix": "manuelle"}', '{"choix": "turbo", "courbe": [[60, 30], [90, 100]]}',
    '{"choix": "manuelle", "courbe": [[60, 30], [90, 20]]}', '{"choix": ["manuelle"], "courbe": 3}'])
def test_choix_abime_automatique(tmp_path, contenu):
    (tmp_path / v.FICHIER).write_text(contenu, encoding="utf-8")
    assert v.lire_choix(tmp_path).choix == v.AUTOMATIQUE


@pytest.mark.parametrize("contenu", [
    '{"carte": "A"}', '{"carte": "A", "prereglages": []}', '{"carte": "A", "prereglages": {"frais": 1}}',
    '{"carte": "A", "prereglages": {"frais": {"vitesse": "a", "temperature": 60, "courbe": [[60, 30], [90, 100]]}}}',
    '{"carte": "A", "prereglages": {"frais": {"vitesse": 40, "temperature": 60, "courbe": [[60, 30]]}}}'])
def test_mesures_abimees_ignorees(tmp_path, contenu):
    (tmp_path / v.FICHIER_MESURES).write_text(contenu, encoding="utf-8")
    assert v.lire_mesures(tmp_path, "A") is None


# ---------------------------------------------------------------- pilote et garde
def test_garde_impose_et_rend():
    c = creer_scenario("nvidia-rtx50", 1)
    p = pilote_pour(c)
    g = GardeVentilateurs(p)
    g.regler(45)
    assert [a for a in c.appels_ecriture] == [[IMPOSER, 45]] * 2  # les deux ventilateurs
    etat = p.ventilateurs()
    assert (etat.nombre, etat.mini, etat.maxi, etat.vitesse, etat.demandee, etat.manuel) == (2, 30, 100, 45, 45, True)
    assert g.automatique() and c.ventilateur == -1 and p.ventilateurs().manuel is False


@pytest.mark.parametrize("vitesse", [-1, 0, 19, 29, 101, 45.0, True, None, "45"])
def test_garde_refuse_hors_des_limites_de_la_carte(vitesse):
    c = creer_scenario("nvidia-rtx50", 1)
    with pytest.raises((RefusReglage, TypeError)):
        GardeVentilateurs(pilote_pour(c)).regler(vitesse)
    assert c.appels_ecriture == []


def test_arret_complet_seulement_si_la_carte_l_accepte_et_qu_elle_est_froide():
    c = creer_scenario("nvidia-rtx50", 1)
    c.params["ventilateur_min"] = 0
    g = GardeVentilateurs(pilote_pour(c))
    c.temperature = 59
    g.regler(0)
    assert c.ventilateur == 0
    g.regler(20)
    for vitesse in (1, 19):  # entre l'arrêt et 20 %, un ventilateur peut caler
        with pytest.raises(RefusReglage):
            g.regler(vitesse)
    for t in (60, 0):  # chaude, ou température illisible
        c.temperature = t
        with pytest.raises(RefusReglage):
            g.regler(0)
    assert c.ventilateur == 20


def test_jeton_obligatoire():
    p = pilote_pour(creer_scenario("nvidia-rtx50", 1))
    with pytest.raises(PermissionError):
        p.ecrire_ventilateurs(object(), 50)
    with pytest.raises(PermissionError):
        p.ventilateurs_automatiques(object())


def test_cartes_sans_ventilateurs_reglables():
    fixes = creer_scenario("nvidia-rtx50", 1)
    fixes.params["ventilateurs_fixes"] = True
    ancien = creer_scenario("nvidia-rtx50", 1)
    ancien.pannes.fonctions_absentes = (IMPOSER,)
    portable = creer_scenario("nvidia-rtx50", 1)
    portable.portable = True
    for c in (fixes, ancien, portable, creer_carte("amd", 1)):
        p = pilote_pour(c)
        assert p.ventilateurs() is None
        g = GardeVentilateurs(p)
        with pytest.raises(RefusReglage):
            g.regler(50)
        assert g.automatique() and c.appels_ecriture == []


def test_carte_muette_n_est_pas_une_carte_sans_ventilateurs():
    c = creer_scenario("nvidia-rtx50", 1)
    p = pilote_pour(c)
    c.appels_muets = 1
    with pytest.raises(Exception, match="."):
        p.ventilateurs()
    c.appels_muets = 1
    assert GardeVentilateurs(p).automatique() is False  # à refaire, jamais supposé


def test_vitesse_refusee_par_un_ventilateur_les_autres_sont_ecrits():
    c = creer_scenario("nvidia-rtx50", 1)
    p = pilote_pour(c)
    ecrits = []

    def ecrire(h, i, vitesse):
        ecrits.append(i)
        if i == 0:
            raise p.n.NVMLError(999)
    p.n.nvmlDeviceSetFanSpeed_v2 = ecrire
    with pytest.raises(ErreurPilote):
        GardeVentilateurs(p).regler(50)
    assert ecrits == [0, 1]


# ---------------------------------------------------------------- conducteur, dans ce programme-ci
@pytest.fixture
def carte(monkeypatch, tmp_path):
    c = creer_scenario("nvidia-rtx50", 1)
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule([c]))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)
    sv.ecrire_materiel(tmp_path, "nvidia", 0)
    yield c
    sv.fermer_pilote()


class Lien:
    """Gardien imité : note son ordre par rapport aux écritures."""

    def __init__(self, carte, absent=False):
        self.carte, self.absent = carte, absent
        self.panne = None
        self.fins: list[bool] = []
        self.ecritures_avant = -1

    def demarrer(self):
        if self.absent:
            raise sven.GardienPerdu("absent")
        self.ecritures_avant = sum(a[0] == IMPOSER for a in self.carte.appels_ecriture)

    def battement(self):
        if self.panne:
            raise self.panne

    def terminer(self, rendus):
        self.fins.append(rendus)


def conducteur(tmp_path, carte, **k):
    liens: list[Lien] = []

    def nouveau(index):
        liens.append(Lien(carte, **k))
        return liens[-1]
    c = sven.Conducteur(tmp_path, v.Choix(v.MANUELLE, COURBE), nouveau)
    return c, liens


def test_conducteur_suit_la_courbe(tmp_path, carte):
    c, liens = conducteur(tmp_path, carte)
    vues = []
    for i, t in enumerate((40, 59, 60, 70, 70, 85, 91, 91, 70)):
        carte.temperature = t
        c.tour(float(i))
        vues.append(carte.ventilateur)
    assert vues == [-1, -1, 30, 42, 42, 83, 100, 100, COURBE.vitesse(73)]
    imposees = [a for a in carte.appels_ecriture if a[0] == IMPOSER]
    assert len(imposees) == 2 * 5  # rien n'est réécrit quand la vitesse ne change pas
    assert len(liens) == 1 and liens[0].ecritures_avant == 0  # le gardien d'abord
    carte.temperature = 50
    c.tour(10.0)
    assert carte.ventilateur == 30
    c.tour(31.0)
    assert carte.ventilateur == -1  # la carte coupe elle-même ses ventilateurs
    ecrits = len(carte.appels_ecriture)
    c.tour(32.0)
    assert len(carte.appels_ecriture) == ecrits
    assert c.finir() and liens[0].fins == [True]


def test_conducteur_coupe_lui_meme_si_la_carte_le_permet(tmp_path, carte):
    carte.params["ventilateur_min"] = 0
    carte.temperature = 45
    c, _ = conducteur(tmp_path, carte)
    c.tour(0.0)
    assert carte.ventilateur == 0
    carte.temperature = 60
    c.tour(1.0)
    assert carte.ventilateur == 30
    c.finir()
    assert carte.ventilateur == -1


def test_nouvelle_courbe_suivie_aussitot(tmp_path, carte):
    c, _ = conducteur(tmp_path, carte)
    carte.temperature = 70
    c.tour(0.0)
    c.suivre(v.Choix(v.MANUELLE, v.courbe_manuelle((30, 30, 60, 70, 80, 90))))
    c.tour(1.0)
    assert carte.ventilateur == 60


def test_temperature_illisible_ventilateurs_rendus(tmp_path, carte):
    c, _ = conducteur(tmp_path, carte)
    carte.temperature = 70
    c.tour(0.0)
    carte.temperature = 0
    for i in (1.0, 2.0):
        c.tour(i)
        assert carte.ventilateur == 42  # un relevé raté ne suffit pas
    c.tour(3.0)
    assert carte.ventilateur == -1
    carte.temperature = 70
    c.tour(4.0)
    assert carte.ventilateur == -1  # on attend un peu avant de réessayer
    c.tour(3.0 + sven.ROUVRIR_S)
    assert carte.ventilateur == 42 and c.arret is None


def test_carte_muette_puis_revenue(tmp_path, carte):
    """Le pilote plante et redémarre : la carte a repris ses ventilateurs, la courbe est remise ensuite."""
    c, _ = conducteur(tmp_path, carte)
    carte.temperature = 70
    c.tour(0.0)
    carte.appels_muets, carte.ventilateur = 15, -1
    for i in range(1, 60):
        c.tour(float(i))
    assert carte.ventilateur == 42 and c.arret is None


def test_autre_logiciel_on_lui_laisse_la_place(tmp_path, carte):
    c, liens = conducteur(tmp_path, carte)
    carte.temperature = 70
    c.tour(0.0)
    i = 0
    while c.arret is None and i < 50:
        i += 1
        carte.ventilateur = 60  # il remet la sienne chaque fois
        c.tour(float(i))
    assert c.arret == sven.AUTRE_LOGICIEL and i == sven.CONFLITS_MAX and carte.ventilateur == 60
    c.finir()
    assert liens[0].fins == [True]


def test_un_changement_de_temps_en_temps_n_est_pas_un_conflit(tmp_path, carte):
    c, _ = conducteur(tmp_path, carte)
    carte.temperature = 70
    for n in range(20):
        c.tour(n * 60.0)
        carte.ventilateur = -1  # carte réinitialisée (veille, pilote)
    c.tour(20 * 60.0)
    assert c.arret is None and carte.ventilateur == 42


def test_sans_gardien_jamais_de_vitesse_imposee(tmp_path, carte):
    c, liens = conducteur(tmp_path, carte, absent=True)
    carte.temperature = 85
    i = 0
    while c.arret is None and i < 60:
        c.tour(float(i))
        i += 1
    assert c.arret == sven.SANS_GARDIEN and len(liens) == sven.GARDIENS_MAX
    assert not any(a[0] == IMPOSER for a in carte.appels_ecriture)


def test_gardien_perdu_ventilateurs_rendus_puis_nouveau_gardien(tmp_path, carte):
    c, liens = conducteur(tmp_path, carte)
    carte.temperature = 70
    c.tour(0.0)
    liens[0].panne = sven.GardienPerdu("disparu")
    avant = len(carte.appels_ecriture)
    c.tour(1.0)
    assert carte.appels_ecriture[avant] == [RENDRE, 0]  # rendus avant tout
    assert len(liens) == 2 and liens[0].fins == [True] and carte.ventilateur == 42


def test_autre_carte_ou_carte_non_reglable(tmp_path, carte):
    carte.temperature = 85
    c, _ = conducteur(tmp_path, carte)
    c.suivre(v.Choix(v.MANUELLE, COURBE, carte="une autre"))
    c.tour(0.0)
    assert c.arret == sven.AUTRE_CARTE and carte.appels_ecriture == []
    carte.params["ventilateurs_fixes"] = True
    c, _ = conducteur(tmp_path, carte)
    c.tour(0.0)
    assert c.arret == sven.NON_REGLABLES and c.finir()


# ---------------------------------------------------------------- s'effacer pendant une recherche
def test_conducteur_s_efface_puis_reprend(tmp_path, carte):
    c, _ = conducteur(tmp_path, carte)
    carte.temperature = 70
    c.tour(0.0)
    e = sven.Effacement(tmp_path)
    assert e.commencer()
    c.tour(1.0)
    assert carte.ventilateur == -1
    c.tour(2.0)
    assert carte.ventilateur == -1
    e.finir()
    c.tour(3.0)
    assert carte.ventilateur == 42


def test_effacement_rend_si_le_conducteur_a_disparu(tmp_path, carte):
    p = pilote_pour(carte)
    carte.ventilateur = 40
    e = sven.Effacement(tmp_path)
    assert e.attendre_automatique(p) and carte.ventilateur == 40  # rien de choisi ici : un autre logiciel, on n'y touche pas
    v.noter_choix(tmp_path, v.Choix(v.MANUELLE, COURBE))
    assert e.attendre_automatique(p) and carte.ventilateur == -1
    cle = Verrou(tmp_path, sven.VERROU_CONDUITE)
    assert cle.prendre()
    carte.ventilateur = 40
    debut = time.monotonic()
    assert e.attendre_automatique(p, attente_s=0.3) and carte.ventilateur == -1  # conducteur figé
    assert time.monotonic() - debut >= 0.3
    cle.rendre()


# ---------------------------------------------------------------- boucle, choix, tâche de démarrage
class Taches:
    def __init__(self, code=0):
        self.code, self.vues = code, []

    def __call__(self, arguments):
        self.vues.append(arguments)
        return self.code


def en_fil(tmp_path, carte):
    fil = threading.Thread(target=lambda: sven.conduire(
        tmp_path, tour_s=0.01, conducteur=lambda d, x: sven.Conducteur(d, x, lambda i: Lien(carte))), daemon=True)
    fil.start()
    return fil


def attendre(condition, secondes=10.0):
    fin = time.monotonic() + secondes
    while not condition():
        if time.monotonic() > fin:
            return False
        time.sleep(0.01)
    return True


def test_choisir_puis_automatique(tmp_path, carte):
    carte.temperature = 70
    lances, taches, fils = [], Taches(), []

    def lanceur(commande):
        lances.append(commande)
        fils.append(en_fil(tmp_path, carte))
    assert sven.choisir(tmp_path, v.Choix(v.MANUELLE, COURBE), taches, lanceur) == ""
    assert lances[0][-4:] == ["--ventilateurs", "conduire", "--dossier", str(tmp_path)]
    creee = taches.vues[-1]
    assert creee[:4] == ["schtasks", "/Create", "/TN", NOM_TACHE_VENTILATEURS]
    assert "--ventilateurs lancer" in creee[creee.index("/TR") + 1]
    assert attendre(lambda: carte.ventilateur == 42)
    assert sven.choisir(tmp_path, v.Choix(v.FRAIS, v.courbe_manuelle((50,) * 6), au_demarrage=False), taches,
                        lanceur) == ""
    assert attendre(lambda: carte.ventilateur == 50) and len(lances) == 1  # le même programme, une autre courbe
    assert taches.vues[-1][:2] == ["schtasks", "/Delete"]
    assert sven.choisir(tmp_path, v.Choix(), taches, lanceur) == ""
    assert carte.ventilateur == -1 and not sven.en_marche(tmp_path)
    fils[0].join(5)


def test_choisir_ce_qui_ne_marche_pas_est_dit(tmp_path, carte, monkeypatch):
    def refus(commande):
        raise OSError("refusé")
    assert "Windows n'a pas voulu lancer" in sven.choisir(tmp_path, v.Choix(v.MANUELLE, COURBE), Taches(), refus)
    texte = sven.choisir(tmp_path, v.Choix(v.MANUELLE, COURBE), Taches(1), lambda c: None)
    assert "ne sera pas remise au démarrage" in texte
    monkeypatch.setattr(sven, "rendre", lambda d: False)
    assert "Redémarrez le PC" in sven.choisir(tmp_path, v.Choix(), Taches(), refus)


def test_arret_demande_garde_le_choix(tmp_path, carte):
    """Mise à jour du logiciel : le programme s'arrête, la carte reprend ses ventilateurs, la courbe est gardée."""
    carte.temperature = 70
    v.noter_choix(tmp_path, v.Choix(v.MANUELLE, COURBE))
    fil = en_fil(tmp_path, carte)
    assert attendre(lambda: carte.ventilateur == 42)
    assert sven.conduire(tmp_path) == "déjà lancé"
    assert sven.arreter(tmp_path) and carte.ventilateur == -1
    fil.join(5)
    assert v.lire_choix(tmp_path).actif and not (tmp_path / sven.FICHIER_ARRET).exists()
    assert sven.arreter(tmp_path / "absent")


def test_raison_de_l_arret_gardee_jusqu_au_prochain_lancement(tmp_path, carte):
    carte.params["ventilateurs_fixes"] = True
    v.noter_choix(tmp_path, v.Choix(v.MANUELLE, COURBE))
    assert sven.conduire(tmp_path, tour_s=0) == sven.NON_REGLABLES == sven.motif_arret(tmp_path)
    assert sven.lancer(tmp_path, lambda c: None) and sven.motif_arret(tmp_path) is None
    textes = {sven.texte_motif(m) for m in (sven.AUTRE_LOGICIEL, sven.SANS_GARDIEN, sven.NON_REGLABLES,
                                            sven.AUTRE_CARTE)}
    assert len(textes) == 4


# ---------------------------------------------------------------- gardien
def garder(tmp_path, carte, pendant, vivant=lambda pid: True, delai=60.0):
    fil = threading.Thread(target=lambda: sven.garder(tmp_path, 1, delai, 0.01, vivant), daemon=True)
    fil.start()
    try:
        return pendant()
    finally:
        sv._ecrire_atomique(tmp_path / sv.FICHIER_FIN, "1")
        fil.join(5)
        assert not fil.is_alive()


def test_gardien_programme_disparu(tmp_path, carte):
    carte.ventilateur = 40
    assert sven.garder(tmp_path, 1, 60, 0.01, lambda pid: False) == "processus disparu"
    assert carte.ventilateur == -1


def test_gardien_programme_fige(tmp_path, carte):
    carte.ventilateur, carte.temperature = 40, 50
    assert garder(tmp_path, carte, lambda: attendre(lambda: carte.ventilateur == -1), delai=0.1)
    assert (tmp_path / sv.FICHIER_ALERTE).exists()


@pytest.mark.parametrize(("t", "vitesse", "mini", "trop"), [
    (92, 80, 30, True), (92, 95, 30, False), (91, 30, 30, False), (70, 0, 0, True), (69, 0, 0, False),
    (99, -1, 30, False)])
def test_gardien_ventilateurs_trop_lents(tmp_path, carte, monkeypatch, t, vitesse, mini, trop):
    monkeypatch.setattr(sven, "TROP_LENT_S", 0.05)
    carte.temperature, carte.ventilateur, carte.params["ventilateur_min"] = t, vitesse, mini
    assert sven.trop_lents(tmp_path) is trop
    if trop:
        assert garder(tmp_path, carte, lambda: attendre(lambda: carte.ventilateur == -1))
    else:
        garder(tmp_path, carte, lambda: time.sleep(0.2))
        assert carte.ventilateur == vitesse


# ---------------------------------------------------------------- les vrais programmes, une carte dans un fichier
FAUX_NVML = """
    import os, sys
    sys.path.insert(0, os.environ["RACINE_ESSAI"])
    from gpu_tuner.materiel.simulation import nvml_simule as n
    from gpu_tuner.materiel.simulation.carte import CarteSimulee
    NVMLError = n.NVMLError

    def __getattr__(nom):
        nvml = n.NvmlSimule([CarteSimulee.charger(os.environ["CARTE_ESSAI"])])
        nvml._ouvertures = 1
        return getattr(nvml, nom)
"""


@pytest.fixture
def programme(tmp_path, monkeypatch):
    faux = tmp_path / "faux"
    faux.mkdir()
    (faux / "pynvml.py").write_text(textwrap.dedent(FAUX_NVML), encoding="utf-8")
    c = creer_scenario("nvidia-rtx50", 1)
    c.chemin = str(tmp_path / "carte.json")
    c.temperature = 70
    c.sauvegarder()
    dossier = tmp_path / "Zoé 日本" / "materiel"
    dossier.mkdir(parents=True)
    sv.ecrire_materiel(dossier, "nvidia", 0)
    for nom, valeur in {"RACINE_ESSAI": str(RACINE), "CARTE_ESSAI": c.chemin,
                        "PYTHONPATH": os.pathsep.join((str(faux), str(RACINE)))}.items():
        monkeypatch.setenv(nom, valeur)
    spec = importlib.util.spec_from_file_location("nvml_essai", faux / "pynvml.py")
    ici = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ici)
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: ici)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    lances: list[subprocess.Popen] = []

    def lanceur(commande):
        lances.append(subprocess.Popen(commande, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE))
    yield dossier, c.chemin, lanceur, lances
    v.noter_choix(dossier, v.Choix())
    for p in lances:
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()
        p.stderr.close()
    sv.fermer_pilote()


def vitesse(chemin):
    for _ in range(50):
        try:
            return CarteSimulee.charger(chemin).ventilateur
        except OSError:  # remplacé à l'instant par l'autre programme (Windows)
            time.sleep(0.01)
    raise AssertionError("carte illisible")


def test_vrais_programmes_courbe_suivie_puis_automatique(programme):
    dossier, chemin, lanceur, lances = programme
    assert sven.choisir(dossier, v.Choix(v.MANUELLE, COURBE), Taches(), lanceur) == ""
    assert attendre(lambda: vitesse(chemin) == 42, 30), lances[0].stderr.read() if lances[0].poll() is not None else ""
    assert (dossier / "gardien_conduite" / sv.FICHIER_PRET).exists()
    assert sven.choisir(dossier, v.Choix(), Taches(), lanceur) == ""
    assert vitesse(chemin) == -1 and lances[0].wait(15) == 0


def test_vrais_programmes_conducteur_tue_le_gardien_rend_les_ventilateurs(programme):
    dossier, chemin, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur)
    assert attendre(lambda: vitesse(chemin) == 42, 30)
    lances[0].kill()
    lances[0].wait()
    assert attendre(lambda: vitesse(chemin) == -1, 15)
    assert not sven.en_marche(dossier)


def test_vrai_programme_mise_a_jour_et_desinstallation(programme, monkeypatch):
    dossier, chemin, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur)
    assert attendre(lambda: vitesse(chemin) == 42, 30)
    base = str(dossier.parent)
    assert cli.main(["--dossier", base, "arreter-ventilateurs"]) == 0
    assert vitesse(chemin) == -1 and v.lire_choix(dossier).actif
    assert cli.main(["--dossier", base, "arreter-ventilateurs"]) == 0  # rien ne tourne : rien à faire


def test_commande_installee(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "gpu-tuner.exe"))
    c = sven.commande("lancer", tmp_path)
    assert Path(c[0]).name.startswith("gpu-tuner-surveillant") and c[1:] == ["--ventilateurs", "lancer", "--dossier",
                                                                            str(tmp_path)]
