"""Courbe des ventilateurs (SPEC.md §12 bis) : calcul, garde, effacement, et les vrais programmes (Rust).

Carte et NVML imités. Les règles du conducteur et du gardien ont leurs propres tests, en Rust (`ventilateurs/src`) ; ici, les
programmes sont lancés pour de vrai, avec le logiciel. Sur la vraie carte : à tester sur le PC."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gpu_tuner import ventilation as v
from gpu_tuner.interface import cli
from gpu_tuner.materiel.base import ErreurPilote
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.securite import ventilateurs as sven
from gpu_tuner.securite.garde import GardeVentilateurs, RefusReglage
from gpu_tuner.systeme.tache_demarrage import NOM_TACHE_VENTILATEURS
from gpu_tuner.systeme.verrou import Verrou
from tests.programme_ventilateurs import CarteEssai, attendre, construire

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
    amd_fixes, amd_portable, amd_sans_usine = (creer_carte("amd", 1) for _ in range(3))
    amd_fixes.params["ventilateurs_fixes"] = True
    amd_portable.nom = "AMD Radeon RX 7900M"
    amd_sans_usine.params["courbe_usine"] = []
    for c in (fixes, ancien, portable, amd_fixes, amd_portable, amd_sans_usine):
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


@pytest.fixture
def carte(monkeypatch, tmp_path):
    c = creer_scenario("nvidia-rtx50", 1)
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule([c]))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)
    sv.ecrire_materiel(tmp_path, "nvidia", 0)
    yield c
    sv.fermer_pilote()


# ---------------------------------------------------------------- s'effacer pendant une recherche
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


# ---------------------------------------------------------------- choix, tâche de démarrage
class Taches:
    def __init__(self, code=0):
        self.code, self.vues = code, []

    def __call__(self, arguments):
        self.vues.append(arguments)
        return self.code


def test_choisir_ce_qui_ne_marche_pas_est_dit(tmp_path, carte, monkeypatch):
    def refus(commande):
        raise OSError("refusé")
    assert "Windows n'a pas voulu lancer" in sven.choisir(tmp_path, v.Choix(v.MANUELLE, COURBE), Taches(), refus)
    texte = sven.choisir(tmp_path, v.Choix(v.MANUELLE, COURBE), Taches(1), lambda c: None)
    assert "ne sera pas remise au démarrage" in texte
    monkeypatch.setattr(sven, "rendre", lambda d: False)
    assert "Redémarrez le PC" in sven.choisir(tmp_path, v.Choix(), Taches(), refus)


def test_raison_de_l_arret_gardee_jusqu_au_prochain_lancement(tmp_path):
    v.noter_choix(tmp_path, v.Choix(v.MANUELLE, COURBE))
    (tmp_path / sven.FICHIER_MOTIF).write_text('{"motif": "non_reglables"}', encoding="utf-8")
    assert sven.motif_arret(tmp_path) == sven.NON_REGLABLES
    assert sven.lancer(tmp_path, lambda c: None) and sven.motif_arret(tmp_path) is None
    (tmp_path / sven.FICHIER_MOTIF).write_text('{"motif": ["?"]}', encoding="utf-8")
    assert sven.motif_arret(tmp_path) is None
    textes = {sven.texte_motif(m) for m in (sven.AUTRE_LOGICIEL, sven.SANS_GARDIEN, sven.NON_REGLABLES,
                                            sven.AUTRE_CARTE)}
    assert len(textes) == 4


def test_commande_installee(monkeypatch, tmp_path):
    assert (sven.programme().parents[2] / "Cargo.toml").is_file()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "gpu-tuner.exe"))
    c = sven.commande("lancer", "--dossier", "D")
    assert Path(c[0]).parent == tmp_path and Path(c[0]).stem == "gpu-tuner-ventilateurs"
    assert c[1:] == ["lancer", "--dossier", "D"]


def test_tache_de_la_demo_23_remplacee(monkeypatch, tmp_path):
    """Mise à jour : Windows connaît encore l'ancienne commande au prochain démarrage."""
    taches, lances = Taches(), []
    monkeypatch.setattr(sven.tache_demarrage, "creer_tache_ventilateurs", lambda c: taches(c) or "")
    monkeypatch.setattr(sven, "lancer", lambda d: lances.append(d) or True)
    assert sv.main(["--ventilateurs", "lancer", "--dossier", str(tmp_path)]) == 0
    assert taches.vues == [sven.commande("lancer", "--dossier", str(tmp_path))] and lances == [tmp_path]


# ---------------------------------------------------------------- même calcul que le programme en Rust
def test_memes_vitesses_que_le_programme_en_rust():
    """Les tests qui trouvent les préréglages suivent la courbe en Python, le programme de tous les jours en Rust. Ce
    fichier est vérifié des deux côtés (`ventilateurs/src/courbe.rs`)."""
    r, lignes = None, 0
    for ligne in (RACINE / "tests" / "fixtures" / "regulateur.csv").read_text(encoding="utf-8").splitlines():
        a, b, c = ligne.split(";")
        if a == "courbe":
            r = v.Regulateur(v.Courbe.lue(json.loads(c)), int(b))
            continue
        voulue = r.consigne(float(a), float(b))
        assert ("carte" if voulue is None else str(voulue)) == c, ligne
        lignes += 1
    assert lignes > 1000


# ---------------------------------------------------------------- les vrais programmes, une carte dans des fichiers
@pytest.fixture
def programme(tmp_path, monkeypatch):
    exe, nvml = construire()
    c = CarteEssai(tmp_path / "carte")
    monkeypatch.setenv("FAUX_NVML", str(c.dossier))
    monkeypatch.setenv("GPU_TUNER_NVML_ESSAI", str(nvml))
    monkeypatch.setattr(sven, "programme", lambda: exe)
    dossier = tmp_path / "Zoé 日本" / "materiel"
    dossier.mkdir(parents=True)
    sv.ecrire_materiel(dossier, "nvidia", 0)
    vue = c.vue_par_le_logiciel()
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule([vue]))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    lances: list[subprocess.Popen] = []

    def lanceur(commande):
        lances.append(subprocess.Popen(commande))
    yield dossier, c, lanceur, lances
    v.noter_choix(dossier, v.Choix())
    for p in lances:
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    sv.fermer_pilote()


def enfants(p):
    return Path(f"/proc/{p.pid}/task/{p.pid}/children").read_text().split()


def test_vrais_programmes_de_la_courbe_a_l_automatique(programme):
    dossier, c, lanceur, lances = programme
    taches = Taches()
    assert sven.choisir(dossier, v.Choix(v.MANUELLE, COURBE), taches, lanceur) == ""
    creee = taches.vues[-1]
    assert creee[:4] == ["schtasks", "/Create", "/TN", NOM_TACHE_VENTILATEURS]
    assert "ventilateurs" in creee[creee.index("/TR") + 1] and " lancer --dossier " in creee[creee.index("/TR") + 1]
    assert c.suit(42)
    c.temperature = 91
    assert c.suit(100)
    c.temperature = 70
    assert sven.choisir(dossier, v.Choix(v.FRAIS, v.courbe_manuelle((50,) * 6), au_demarrage=False), taches,
                        lanceur) == ""
    assert c.suit(50) and len(lances) == 1  # le même programme, une autre courbe
    assert taches.vues[-1][:2] == ["schtasks", "/Delete"]
    assert sven.choisir(dossier, v.Choix(), taches, lanceur) == ""
    assert c.ventilateur == -1 and not sven.en_marche(dossier) and lances[0].wait(15) == 0


def test_vrai_programme_lance_au_demarrage_un_seul_a_la_fois(programme):
    dossier, c, lanceur, lances = programme
    rien = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "timeout": 30}
    lancer = sven.commande("lancer", "--dossier", str(dossier))
    assert subprocess.run(lancer, **rien).returncode == 0 and not sven.en_marche(dossier)  # rien de choisi
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    (dossier / sven.FICHIER_MOTIF).write_text('{"motif": "autre_logiciel"}', encoding="utf-8")
    assert subprocess.run(lancer, **rien).returncode == 0  # il rend la main tout de suite, l'autre programme reste
    assert c.suit(42) and sven.motif_arret(dossier) is None
    assert subprocess.run(lancer, **rien).returncode == 0
    assert subprocess.run(sven.commande("conduire", "--dossier", str(dossier)), **rien).returncode == 0  # déjà lancé
    assert c.ventilateur == 42 and sven.en_marche(dossier)
    assert sven.arreter(dossier) and c.ventilateur == -1
    for faux in ([], ["turbo"], ["conduire"], ["conduire", "--dossier"], ["garder", "--index", "x"]):
        assert subprocess.run([str(sven.programme()), *faux], **rien).returncode == 2


def test_vrais_programmes_conducteur_tue_le_gardien_rend_les_ventilateurs(programme):
    dossier, c, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur) and c.suit(42)
    lances[0].kill()
    lances[0].wait()
    assert c.suit(-1, 15) and not sven.en_marche(dossier)


@pytest.mark.skipif(not Path("/proc/self/task").is_dir(), reason="Linux seulement")
def test_vrais_programmes_gardien_tue_un_autre_le_remplace(programme):
    dossier, c, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur) and c.suit(42)
    [gardien] = enfants(lances[0])
    avant = len(c.appels)
    os.kill(int(gardien), 9)
    assert attendre(lambda: len(c.appels) >= avant + 4)
    assert c.appels[avant:avant + 4] == ["rendre 0", "rendre 1", "imposer 0 42", "imposer 1 42"]
    [nouveau] = enfants(lances[0])
    assert nouveau != gardien


def test_vrai_programme_mise_a_jour_et_desinstallation(programme):
    """Le programme s'arrête, la carte reprend ses ventilateurs, la courbe choisie est gardée."""
    dossier, c, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur) and c.suit(42)
    base = str(dossier.parent)
    assert cli.main(["--dossier", base, "arreter-ventilateurs"]) == 0
    assert c.ventilateur == -1 and v.lire_choix(dossier).actif and not (dossier / sven.FICHIER_ARRET).exists()
    assert cli.main(["--dossier", base, "arreter-ventilateurs"]) == 0  # rien ne tourne : rien à faire
    assert sven.arreter(dossier / "absent")


def test_vrai_programme_s_efface_pendant_une_recherche_puis_reprend(programme):
    dossier, c, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur) and c.suit(42)
    e = sven.Effacement(dossier)
    pilote = pilote_pour(c.vue_par_le_logiciel())
    assert e.commencer() and e.attendre_automatique(pilote) and c.ventilateur == -1
    time.sleep(2.5)  # le temps que le gardien, congédié, s'en aille aussi
    lectures, ecritures = c.lectures(), len(c.appels)
    time.sleep(2.5)
    assert c.lectures() == lectures and len(c.appels) == ecritures  # la carte n'est plus touchée du tout
    e.finir()
    assert c.suit(42)
    pilote.fermer()


def test_vrai_programme_carte_reconnue_ou_remplacee(programme):
    dossier, c, lanceur, lances = programme
    pilote = pilote_pour(c.vue_par_le_logiciel())
    carte = pilote.identifier().carte()
    pilote.fermer()
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE, carte=carte))
    assert sven.lancer(dossier, lanceur) and c.suit(42)
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE, carte=carte.replace("2f04", "2f05")))
    assert sven.arreter(dossier) and sven.lancer(dossier, lanceur)
    assert lances[1].wait(15) == 0 and sven.motif_arret(dossier) == sven.AUTRE_CARTE and c.ventilateur == -1


def test_vrai_programme_presque_rien_consomme(programme):
    """Une fois la vitesse en place : aucune écriture sur le disque, et la carte lue une fois toutes les deux secondes au
    plus par chacun des deux programmes."""
    dossier, c, lanceur, lances = programme
    v.noter_choix(dossier, v.Choix(v.MANUELLE, COURBE))
    assert sven.lancer(dossier, lanceur) and c.suit(42)
    time.sleep(1.5)

    def etat():
        return {f.name: f.stat().st_mtime_ns for f in dossier.iterdir()}
    avant, lectures = etat(), c.lectures()
    time.sleep(6)
    assert etat() == avant and 4 <= c.lectures() - lectures <= 8


# ---------------------------------------------------------------- le gardien des tests de ventilation
def test_gardien_des_tests(programme):
    _, c, _, _ = programme
    c.ventilateur = 60
    lien = sven.LienGardien(0)
    lien.demarrer()
    for _ in range(3):
        lien._dernier = float("-inf")
        lien.battement()
        time.sleep(0.1)
    assert lien._sans_reponse == 0  # il répond
    lien.terminer(True)
    assert lien.processus.returncode == 0 and c.ventilateur == 60  # fin normale : rien n'est touché
    lien = sven.LienGardien(0)
    lien.demarrer()
    lien.terminer(False)
    assert c.suit(-1) and lien.processus.wait(15) == 0


def test_gardien_des_tests_disparu_fige_ou_intervenu(programme):
    _, c, _, _ = programme
    c.ventilateur = 60
    lien = sven.LienGardien(0, delai=1.0)  # plus aucun signe de vie de notre part : il rend les ventilateurs
    lien.demarrer()
    assert c.suit(-1)

    def perdu():
        lien._dernier = float("-inf")
        try:
            lien.battement()
        except sven.GardienPerdu:
            return True
        return False
    assert attendre(perdu)
    lien.terminer(True)
    lien = sven.LienGardien(0)
    lien.demarrer()
    lien.processus.kill()
    assert attendre(perdu)
    lien.terminer(True)
    lien = sven.LienGardien(0)
    lien.demarrer()
    lien._sans_reponse = sven.SANS_REPONSE_MAX
    assert perdu()
    lien.terminer(True)


def test_gardien_des_tests_absent(monkeypatch):
    for commande in (["programme-introuvable"], [sys.executable, "-c", "pass"]):
        monkeypatch.setattr(sven.LienGardien, "commande", lambda self, c=commande: c)
        with pytest.raises(sven.GardienPerdu):
            sven.LienGardien(0).demarrer()
