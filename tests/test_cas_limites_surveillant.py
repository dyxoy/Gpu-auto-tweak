"""Le surveillant, seconde par seconde, avec une horloge inventée (aucun vrai temps d'attente).

Les vrais processus sont essayés ailleurs (`test_surveillant_demarrage.py`, `test_vrai_windows.py`)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from gpu_tuner import config
from gpu_tuner.materiel.choix import ChoixImpossible
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.materiel.simulation.nvml_simule import NVMLError, NvmlSimule
from gpu_tuner.moteur import ArretSecurite
from gpu_tuner.securite import surveillant as sv


class Temps:
    """Remplace le module `time` du surveillant : dormir avance l'horloge."""

    def __init__(self) -> None:
        self.t, self.pauses = 1000.0, []

    def monotonic(self) -> float:
        return self.t

    def perf_counter_ns(self) -> int:
        return int(self.t * 1e9)

    def sleep(self, s: float) -> None:
        self.pauses.append(s)
        self.t += s


@pytest.fixture
def temps(monkeypatch):
    t = Temps()
    monkeypatch.setattr(sv, "time", t)
    return t


@pytest.fixture
def m(tmp_path, temps, monkeypatch):
    """Le monde du surveillant : `m.surveiller(scenario)`, où `scenario(age)` est joué à chaque tour (âge en secondes) ;
    vrai = fin de la recherche, « mort » = le logiciel principal a disparu. `m.reponses` : ce que donnent les remises de
    l'origine (réussies ensuite) ; `m.remises` : leur heure et leur motif ; `m.temp` : la température lue."""
    monde = SimpleNamespace(remises=[], reponses=[], temp=50.0, resultat="")

    def restaurer(dossier, motif):
        monde.remises.append((round(temps.t - 1000.0, 1), motif))
        return monde.reponses.pop(0) if monde.reponses else True

    monkeypatch.setattr(sv, "restaurer", restaurer)
    monkeypatch.setattr(sv, "lire_temperature", lambda dossier: monde.temp)

    def surveiller(scenario, delai=10.0, **kw):
        def vivant(pid):
            assert pid == 4321 and temps.t < 100_000
            etat = scenario(round(temps.t - 1000.0, 3))
            if etat is True:
                (tmp_path / sv.FICHIER_FIN).write_text("1")
            return etat != "mort"

        sv.ecrire_signal(tmp_path)
        monde.resultat = sv.surveiller(tmp_path, 4321, delai, vivant=vivant, **kw)

    monde.surveiller = surveiller
    return monde


def alerte(dossier) -> str:
    f = dossier / sv.FICHIER_ALERTE
    return f.read_text(encoding="utf-8") if f.exists() else ""


# ---------------------------------------------------------------- signal de vie
def test_pret_des_le_premier_tour(m, tmp_path):
    def scenario(t):
        assert (tmp_path / sv.FICHIER_PRET).read_text(encoding="utf-8") == str(os.getpid())
        return True

    m.surveiller(scenario)
    assert m.resultat == "fin normale" and not m.remises and not alerte(tmp_path)


@pytest.mark.parametrize("silence,fige", [(9.8, False), (10.4, True)])
def test_dix_secondes_de_silence(m, tmp_path, temps, silence, fige):
    derniers = [0.0]

    def scenario(t):
        if t - derniers[0] >= silence:
            derniers[0] = t
            sv.ecrire_signal(tmp_path)
        return t > 35

    m.surveiller(scenario)
    assert bool(m.remises) == fige == ("figé" in alerte(tmp_path))
    assert m.resultat.count("logiciel figé") == len(m.remises) == (3 if fige else 0)  # à chaque nouveau silence
    assert set(temps.pauses) == {0.2}


def test_fige_une_seule_remise_puis_de_nouveau_surveille(m, tmp_path):
    def scenario(t):
        if 60 < t < 61:  # il revient, puis se fige de nouveau
            sv.ecrire_signal(tmp_path)
        return t > 120

    m.surveiller(scenario)
    assert [round(t) for t, _ in m.remises] == [10, 71] and all("figé" in motif for _, motif in m.remises)
    assert m.resultat == "logiciel figé ; logiciel figé ; fin normale"
    assert alerte(tmp_path) == "aucun signal de vie depuis 10 s : logiciel figé (réglages d'origine remis)"


def test_remise_ratee_retentee_tant_qu_il_est_fige(m, tmp_path):
    """Pilote planté en même temps que le logiciel : le réglage d'essai ne doit pas rester sur la carte."""
    textes = []

    def scenario(t):
        textes.append(alerte(tmp_path))
        return t > 60

    m.reponses = [False, False, True]
    m.surveiller(scenario)
    assert [round(t) for t, _ in m.remises] == [10, 20, 30]  # un nouveau silence entier entre deux essais
    assert any("ÉCHEC" in t for t in textes) and "réglages d'origine remis" in alerte(tmp_path)


@pytest.mark.parametrize("tour,fige_apres", [(3600.0, 3), (4.0, 3)])
def test_un_seul_tour_tres_long_ne_suffit_pas(m, tmp_path, temps, tour, fige_apres):
    """PC réveillé d'une veille : l'horloge a sauté d'une heure en un tour, le logiciel n'est pas figé pour autant."""
    tours = []

    def scenario(t):
        tours.append(t)
        temps.t += tour
        return len(tours) > 8

    m.surveiller(scenario)
    assert len(m.remises) == 1
    # Un tour compte au plus pour la moitié du délai : après le premier (signal vu), il en faut trois sans signal.
    assert len([t for t in tours if t <= m.remises[0][0]]) == 1 + fige_apres


def test_signal_efface_ou_illisible(m, tmp_path):
    def scenario(t):
        if t < 5:
            (tmp_path / sv.FICHIER_SIGNAL).unlink(missing_ok=True)  # effacé : rien de nouveau, le silence continue
        elif t < 6:
            (tmp_path / sv.FICHIER_SIGNAL).write_bytes(b"\xff\xfe\xff")  # pas du texte
        return t > 12

    m.surveiller(scenario)
    assert [round(t) for t, _ in m.remises] == [10]


# ---------------------------------------------------------------- logiciel disparu
@pytest.mark.parametrize("reponses,essais", [([True], 1), ([None], 1), ([False, False, True], 3), ([False] * 50, 12)])
def test_logiciel_disparu_on_insiste(m, reponses, essais):
    """Plus personne d'autre ne remettra l'origine : un pilote qui redémarre lentement est attendu une minute."""
    m.reponses = list(reponses)
    m.surveiller(lambda t: "mort" if t > 3 else None)
    assert len(m.remises) == essais and {motif for _, motif in m.remises} == {"le logiciel principal a disparu"}
    assert m.resultat == "processus disparu"


# ---------------------------------------------------------------- température
LIMITE = config.Temperatures().gpu + config.SURVEILLANT_MARGE_TEMP


@pytest.mark.parametrize("temp,alertes", [(LIMITE, 0), (LIMITE + 0.1, 1), (None, 0)])
def test_limite_de_temperature(m, tmp_path, temp, alertes):
    def scenario(t):
        sv.ecrire_signal(tmp_path)
        m.temp = temp if t < 4 else 60.0
        return t > 12

    m.surveiller(scenario)
    assert len(m.remises) == alertes
    if alertes:
        assert m.remises[0][0] < 3.5 and "température" in alerte(tmp_path) and "origine remis" in alerte(tmp_path)
        assert m.resultat == "température trop haute ; fin normale" and f"{LIMITE:.0f}" in m.remises[0][1]


@pytest.mark.parametrize("secondes,alertes", [(2.8, 0), (3.2, 2)])
@pytest.mark.parametrize("creux", [60.0, None])
def test_trois_secondes_de_suite_trop_chaud(m, tmp_path, secondes, alertes, creux):
    """Trop chaud `secondes`, un creux d'une seconde, puis de nouveau `secondes` : les durées ne s'additionnent pas."""
    def scenario(t):
        sv.ecrire_signal(tmp_path)
        m.temp = LIMITE + 5 if t <= secondes or secondes + 1 < t <= 2 * secondes + 1 else creux
        return t > 12

    m.surveiller(scenario)
    assert len(m.remises) == alertes


# ---------------------------------------------------------------- quelle carte est surveillée
@pytest.mark.parametrize("cartes,index,ouverte", [
    (1, 0, 0), (1, 3, 0), (1, None, 0), (1, "abîmé", 0), (2, 0, 0), (2, 1, 1), (2, None, None), (2, "1", None),
    (2, 1.0, None), (2, True, None)])
def test_bonne_carte_surveillee(tmp_path, monkeypatch, cartes, index, ouverte):
    """Deux cartes NVIDIA et un fichier abîmé : mieux vaut ne rien faire que d'écrire sur la mauvaise."""
    n = NvmlSimule([creer_carte("nvidia", i) for i in range(cartes)])
    for i in range(cartes):
        n._cartes[i].nom = f"NVIDIA GeForce RTX numéro {i}"
    compter = n.nvmlDeviceGetCount

    def compte():
        assert n._ouvertures  # sans cela, la vraie bibliothèque répond « Uninitialized »
        return compter()
    n.nvmlDeviceGetCount = compte
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: n)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    (tmp_path / sv.FICHIER_MATERIEL).write_text(json.dumps({"marque": "nvidia", "index": index}), encoding="utf-8")
    if ouverte is None:
        with pytest.raises(ValueError, match="carte inconnue"):
            sv.ouvrir_pilote(tmp_path)
        assert sv._pilote_reel is None and sv.lire_temperature(tmp_path) is None
    else:
        p = sv.ouvrir_pilote(tmp_path)
        assert p.identifier().nom.endswith(f"numéro {ouverte}") and sv.ouvrir_pilote(tmp_path) is p
    assert n._ouvertures == (ouverte is not None)  # une de trop, et NVML ne serait jamais vraiment rouvert


class NvmlRedemarre(NvmlSimule):
    """Le pilote vient de redémarrer : l'ancienne connexion ne sert plus, tant qu'elle n'est pas fermée pour de bon."""

    perimee = True

    def _c(self, h):
        if self.perimee:
            raise NVMLError(1)
        return super()._c(h)

    def nvmlShutdown(self):
        super().nvmlShutdown()
        self.perimee = self.perimee and self._ouvertures > 0


def test_connexion_vraiment_rouverte_apres_un_redemarrage_du_pilote(tmp_path, temps, monkeypatch):
    carte = creer_carte("nvidia", 1)
    n = NvmlRedemarre([carte])
    n.perimee = False
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: n)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    (tmp_path / "origine.json").write_text(json.dumps(dict(carte.origine)), encoding="utf-8")
    sv.ecrire_materiel(tmp_path, "nvidia", 0)
    assert sv.lire_temperature(tmp_path) is not None
    carte.reglage["decalage_gpu_mhz"] = 90
    n.perimee = True
    assert sv.restaurer(tmp_path, "test") is True and carte.reglage == carte.origine
    assert temps.pauses == [1.0]  # une tentative ratée, une seule


def test_la_fenetre_rouvre_vraiment_la_carte(tmp_path):
    from gpu_tuner.interface import materiel as reel
    from gpu_tuner.interface.cartes import CarteReelle

    n = NvmlRedemarre([creer_carte("nvidia", i) for i in range(3)])
    n.perimee = False
    c = CarteReelle(tmp_path, materiel=reel.Materiel(nvml=n, tension=lambda _: None, systeme=object()))
    with pytest.raises(ChoixImpossible):  # trois cartes : à choisir
        c.pilote()
    assert n._ouvertures == 0
    del n._cartes[1:]
    p = c.pilote()
    for _ in range(3):
        n.perimee = True
        assert c.avec_pilote(lambda x: x.identifier()).nom == p.identifier().nom and n._ouvertures == 1


# ---------------------------------------------------------------- remise de l'origine
@pytest.mark.parametrize("reponses,essais,resultat", [
    ([True], 1, True), ([None], 1, None), ([False, True], 2, True), ([False] * 4 + [True], 5, True),
    ([False] * 6, 5, False), ([False, None], 2, None)])
def test_remise_retentee_cinq_fois(tmp_path, temps, monkeypatch, reponses, essais, resultat):
    motifs, connexions, fermees = [], [], []

    class Connexion:
        def fermer(self):
            fermees.append(self)

    def une_fois(dossier, motif):
        motifs.append(motif)
        connexions.append(sv._pilote_reel)
        sv._pilote_reel = Connexion()
        return reponses[len(motifs) - 1]

    ancienne = Connexion()
    monkeypatch.setattr(sv, "_restaurer_une_fois", une_fois)
    monkeypatch.setattr(sv, "_pilote_reel", ancienne)
    assert sv.restaurer(tmp_path, "motif") is resultat
    assert motifs == ["motif"] + ["motif (nouvelle tentative)"] * (essais - 1)
    assert temps.pauses == [1.0] * (essais - 1)  # le pilote a le temps de redémarrer
    assert connexions == [ancienne] + [None] * (essais - 1)  # et la connexion est rouverte
    assert len(fermees) == essais - (resultat is not False)


@pytest.mark.parametrize("ok,texte", [(True, "réglages d'origine remis"), (None, "rien à remettre"), (False, "ÉCHEC")])
def test_texte_de_l_alerte(tmp_path, ok, texte):
    sv._alerter(tmp_path, "motif", ok)
    assert alerte(tmp_path).startswith("motif (") and texte in alerte(tmp_path)


def test_temperature_illisible_le_surveillant_continue(tmp_path, monkeypatch):
    def panne(dossier):
        raise RuntimeError("capteurs muets")

    monkeypatch.setattr(sv, "ouvrir_pilote", panne)
    assert sv.lire_temperature(tmp_path) is None and sv._restaurer_une_fois(tmp_path, "x") is None
    (tmp_path / "origine.json").write_text("{}", encoding="utf-8")
    assert sv._restaurer_une_fois(tmp_path, "x") is False
    monkeypatch.setattr(sv, "ouvrir_pilote", lambda dossier: None)
    assert sv.lire_temperature(tmp_path) is None and sv._restaurer_une_fois(tmp_path, "x") is None


# ---------------------------------------------------------------- processus vivant ?
def test_processus_vivant(monkeypatch):
    mort = subprocess.Popen([sys.executable, "-c", ""])
    mort.wait()
    if os.name != "nt":
        assert sv.processus_vivant(os.getpid()) and not sv.processus_vivant(mort.pid)
        for erreur, vivant in ((ProcessLookupError, False), (PermissionError, True), (OSError, True)):
            def tuer(pid, signal, erreur=erreur):
                assert signal == 0
                raise erreur
            monkeypatch.setattr(sv.os, "kill", tuer)
            assert sv.processus_vivant(1) is vivant


@pytest.mark.parametrize("poignee,erreur,code,vivant", [
    (0, 87, 0, False), (0, 5, 0, True), (7, 0, 259, True), (7, 0, 0, False), (7, 0, None, True)])
def test_processus_vivant_sous_windows(poignee, erreur, code, vivant):
    fermees, ouvertes = [], []

    class Kernel32:
        def OpenProcess(self, droits, herite, pid):  # noqa: N802
            ouvertes.append((droits, herite, pid))
            return poignee

        def GetExitCodeProcess(self, h, ref):  # noqa: N802
            if code is not None:
                ref._obj.value = code
            return code is not None

        def CloseHandle(self, h):  # noqa: N802
            fermees.append(h)

    assert sv._vivant_windows(55, Kernel32(), lambda: erreur) is vivant
    assert ouvertes == [(0x1000, False, 55)] and fermees == ([poignee] if poignee else [])
    if poignee:
        assert sv.processus_vivant(55, "nt", Kernel32()) is vivant


# ---------------------------------------------------------------- côté logiciel principal
class Processus:
    pid = 77

    def __init__(self, fin=None) -> None:
        self.fin, self.attentes, self.tue = fin, [], False

    def poll(self):
        return self.fin

    def wait(self, timeout=None):
        self.attentes.append(timeout)
        if self.fin is None and not self.tue:
            raise subprocess.TimeoutExpired("x", timeout)
        return 0

    def kill(self):
        self.tue = True


def lien(tmp_path, processus, au_lancement=lambda: None, **kw):
    def lanceur(commande, **k):
        au_lancement()
        lien.commande = commande
        return processus

    return sv.LienSurveillant(tmp_path, lanceur=lanceur, **kw)


def test_demarrage_du_surveillant(tmp_path, temps):
    for f in (sv.FICHIER_PRET, sv.FICHIER_ALERTE, sv.FICHIER_FIN):
        (tmp_path / f).write_text("77", encoding="utf-8")  # restes de la recherche d'avant

    def au_lancement():
        assert not any((tmp_path / f).exists() for f in (sv.FICHIER_PRET, sv.FICHIER_ALERTE, sv.FICHIER_FIN))
        assert (tmp_path / sv.FICHIER_SIGNAL).exists()  # sinon le silence serait compté depuis toujours
        (tmp_path / sv.FICHIER_PRET).write_text(" 77\n", encoding="utf-8")

    p = Processus()
    lien(tmp_path, p, au_lancement, temp_max=80.0, delai=7.0).demarrer()
    c = lien.commande
    assert not p.tue and temps.pauses == []
    assert [c[c.index(o) + 1] for o in ("--dossier", "--pid", "--delai", "--temp-max")] == [
        str(tmp_path), str(os.getpid()), "7.0", str(80.0 + config.SURVEILLANT_MARGE_TEMP)]


@pytest.mark.parametrize("fin,pret,attente", [(None, None, 15.0), (None, "78", 15.0), (1, None, 0.0)])
def test_surveillant_qui_ne_demarre_pas(tmp_path, temps, fin, pret, attente):
    """Pas prêt en 15 s, un autre que lui a répondu, ou déjà mort : aucune recherche, et il n'est pas laissé derrière."""
    p = Processus(fin)

    def au_lancement():
        if pret:
            (tmp_path / sv.FICHIER_PRET).write_text(pret, encoding="utf-8")

    with pytest.raises(sv.SurveillantAbsent, match="n'a pas démarré"):
        lien(tmp_path, p, au_lancement).demarrer()
    assert temps.t - 1000.0 == pytest.approx(attente, abs=0.05) and p.tue == (fin is None)


def test_surveillant_impossible_a_lancer(tmp_path, temps):
    def au_lancement():
        raise FileNotFoundError("gpu-tuner-surveillant.exe")

    with pytest.raises(sv.SurveillantAbsent, match="n'a pas pu être lancé"):
        lien(tmp_path, None, au_lancement).demarrer()


def test_battement(tmp_path, temps):
    avant, p = [], Processus()
    x = lien(tmp_path, p, avant_signal=lambda: avant.append(temps.t))
    x.processus = p
    x.battement()
    premier = (tmp_path / sv.FICHIER_SIGNAL).read_text()
    temps.t += 0.4
    x.battement()  # trop tôt : le disque n'est pas écrit à chaque tic
    assert (tmp_path / sv.FICHIER_SIGNAL).read_text() == premier and len(avant) == 1
    temps.t += 0.1
    x.battement()
    assert (tmp_path / sv.FICHIER_SIGNAL).read_text() != premier and len(avant) == 2
    (tmp_path / sv.FICHIER_ALERTE).write_text("trop chaud\n", encoding="utf-8")
    temps.t += 0.4
    x.battement()
    temps.t += 0.1
    with pytest.raises(ArretSecurite, match="par le surveillant : trop chaud") as e:
        x.battement()
    assert e.value.reprenable
    (tmp_path / sv.FICHIER_ALERTE).unlink()
    p.fin = 1
    temps.t += 1
    with pytest.raises(ArretSecurite, match="surveillance s'est arrêté") as e:
        x.battement()
    assert e.value.reprenable and len(avant) == 2


@pytest.mark.parametrize("fin,tue", [(0, False), (None, True)])
def test_fin_de_la_recherche(tmp_path, fin, tue):
    p = Processus(fin)
    x = lien(tmp_path, p)
    x.processus = p
    x.terminer(False)  # origine pas relue : le surveillant reste là
    assert not (tmp_path / sv.FICHIER_FIN).exists() and not p.attentes
    x.terminer(True)
    assert (tmp_path / sv.FICHIER_FIN).exists() and p.tue == tue and p.attentes[0] == 10
    lien(tmp_path, None).terminer(True)  # jamais lancé : rien à arrêter
