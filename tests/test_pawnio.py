"""PawnIO posé au début d'une recherche, retiré à la fin ou à la pause (demande de l'utilisateur, 01/01/2027).

L'installateur, Windows et la carte sont imités : rien n'est installé. La vraie pose : à tester sur le PC."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from types import SimpleNamespace

import pytest

from gpu_tuner.interface import cli
from gpu_tuner.interface import materiel as reel
from gpu_tuner.interface.cartes import CarteReelle
from gpu_tuner.materiel.point_chaud import PAWNIO_ABSENT, PawnioAbsent, PointChaud
from gpu_tuner.materiel.simulation.carte import RedemarrageSimule
from gpu_tuner.systeme import pawnio as module
from gpu_tuner.systeme import reprise_auto, verrou
from gpu_tuner.systeme.pawnio import EMPREINTE, FICHIER, PROGRAMME, Pawnio
from tests.test_recherche_reelle import arguments, lancer, preparer
from tests.test_reprise_auto import WindowsQuiPlante, redemarrer


class Installateur:
    """Windows et l'installateur de PawnIO : il refuse de retirer un pilote dont un programme se sert."""

    def __init__(self, present=False, refuse=()) -> None:
        self.present, self.refuse, self.ouverts, self.appels = present, refuse, 0, []

    def executer(self, option):
        self.appels.append(option)
        if option in self.refuse:
            return 1
        if option == "-uninstall":
            assert self.ouverts == 0, "PawnIO retiré alors que le logiciel s'en sert encore"
        self.present = option == "-install"
        return 0

    def pose(self, dossier):
        return Pawnio(dossier, lambda: self.present, self.executer)

    def lecteur(self, carte):
        if not self.present:
            raise PawnioAbsent
        self.ouverts += 1

        def fermer():
            self.ouverts -= 1
        return SimpleNamespace(lire=lambda bus, appareil: carte.temperature + 36, fermer=fermer)

    def brancher(self, m, carte):
        m.points_chauds, m.pawnio = PointChaud(pawnio=lambda: self.lecteur(carte)), self.pose
        return m


def marque(tmp_path):
    return tmp_path / "donnees" / "materiel" / FICHIER


# ---------------------------------------------------------------- l'installateur fourni
def test_installateur_officiel_non_modifie():
    brut = PROGRAMME.read_bytes()
    assert hashlib.sha256(brut).hexdigest() == EMPREINTE  # importée avant que `conftest` ne l'efface
    for texte in ("This installer can be redistributed unmodified.", "-install ", "-uninstall ", "-silent "):
        assert texte.encode("utf-16-le") in brut


def test_lance_sans_fenetre_et_seulement_s_il_est_intact(tmp_path, monkeypatch):
    lances = []

    class Processus:
        def __init__(self, arguments, **k):
            lances.append(arguments)

        def wait(self, secondes):
            if "-uninstall" in lances[-1]:
                raise subprocess.TimeoutExpired("x", secondes)
            return 0
    monkeypatch.setattr(subprocess, "Popen", Processus)
    monkeypatch.setattr(module, "EMPREINTE", hashlib.sha256(b"bon").hexdigest())
    f = tmp_path / "PawnIO_setup.exe"
    assert module.executer("-install", f) == -1  # fichier absent
    f.write_bytes(b"mauvais")
    assert module.executer("-install", f) == -1 and lances == []
    f.write_bytes(b"bon")
    assert module.executer("-install", f) == 0 and lances == [[str(f), "-install", "-silent"]]
    assert module.executer("-uninstall", f) == -1  # trop long : jamais tué au milieu


def test_aucun_test_ne_l_installe():
    assert module.EMPREINTE == "" and module.executer("-install") == -1  # tests/conftest.py


# ---------------------------------------------------------------- pose et retrait
def test_pose_puis_retire(tmp_path):
    w = Installateur()
    p = w.pose(tmp_path)
    p.commencer()
    assert p.poser() and p.marque.exists() and not p.reserve()
    assert p.poser() and w.appels == ["-install"]  # recherche reprise : déjà là
    p.nettoyer()  # le ménage de la fenêtre ne le retire pas pendant la recherche
    assert w.present
    p.finir()
    assert w.appels == ["-install", "-uninstall"] and not w.present and not p.marque.exists()
    p.finir()
    assert len(w.appels) == 2


def test_celui_de_l_utilisateur_n_est_jamais_retire(tmp_path):
    w = Installateur(present=True)
    p = w.pose(tmp_path)
    p.commencer()
    assert p.poser() and not p.marque.exists() and not p.reserve()
    p.finir()
    p.nettoyer()
    assert w.appels == [] and w.present


def test_pose_refusee_ou_disque_plein(tmp_path, monkeypatch):
    w = Installateur(refuse=("-install",))
    p = w.pose(tmp_path)
    assert not p.poser() and not p.marque.exists()
    p.finir()
    assert w.appels == ["-install"]

    def plein(*a):
        raise OSError("disque plein")
    monkeypatch.setattr(module, "ecrire_json", plein)
    assert not p.poser() and w.appels == ["-install"]  # sans trace, rien n'est posé


def test_retrait_refuse_refait_plus_tard(tmp_path):
    w = Installateur(refuse=("-uninstall",))
    p = w.pose(tmp_path)
    p.commencer()
    p.poser()
    p.finir()
    assert w.present and p.marque.exists() and p.reserve()
    w.refuse = ()
    p.nettoyer()
    assert not w.present and not p.marque.exists()


# ---------------------------------------------------------------- recherche
def test_recherche_complete(tmp_path):
    carte, outils, m = preparer(tmp_path)
    w = Installateur()
    assert lancer(tmp_path, w.brancher(m, carte), arguments(outils)) == 0
    assert w.appels == ["-install", "-uninstall"] and not w.present and not marque(tmp_path).exists()
    ref = m.resultat.reference
    assert ref.point_chaud is not None and round(ref.ecart_point_chaud) == 36
    page = (marque(tmp_path).parent / "rapport.html").read_text(encoding="utf-8")
    assert "Point le plus chaud de la puce" in page and "pâte thermique" in page
    assert m.resultat.pawnio == [("pose", True, 0), ("retrait", True, 0)]
    for ligne in ("PawnIO installé — <bdi>Oui (0)", "PawnIO retiré — <bdi>Oui (0)", "de la puce lu — <bdi>Oui"):
        assert ligne in page


def test_sans_pawnio_la_recherche_marche(tmp_path):
    carte, outils, m = preparer(tmp_path)
    w = Installateur(refuse=("-install",))
    assert lancer(tmp_path, w.brancher(m, carte), arguments(outils)) == 0
    assert m.resultat.statut == "valide" and m.resultat.reference.point_chaud is None and w.appels == ["-install"]
    page = (marque(tmp_path).parent / "rapport.html").read_text(encoding="utf-8")
    assert "PawnIO installé — <bdi>Non (1)" in page and "de la puce lu — <bdi>Non" in page and "PawnIO retiré" not in page


def test_retire_a_la_pause_remis_a_la_reprise(tmp_path):
    carte, outils, m = preparer(tmp_path)
    w, sessions = Installateur(), []
    w.brancher(m, carte)
    m.sur_session = sessions.append

    def pause(evenement, _):
        if evenement == "verdict":
            sessions[-1].pause_demandee = True
    m.observateur = pause
    lancer(tmp_path, m, arguments(outils))
    assert m.resultat.statut == "pause" and w.appels == ["-install", "-uninstall"] and not w.present
    m.observateur = None
    assert cli.mode_materiel(cli.analyser([*arguments(outils), "--oui"]), tmp_path / "donnees",
                             entree=lambda _: cli.PHRASE_CONFIRMATION, materiel=m) == 0
    assert w.appels == ["-install", "-uninstall"] * 2 and not w.present


def test_erreur_imprevue(tmp_path, monkeypatch):
    carte, outils, m = preparer(tmp_path)
    w = Installateur()
    w.brancher(m, carte)

    def casse(*a, **k):
        raise RuntimeError("panne")
    monkeypatch.setattr(reel, "_banc", casse)
    with pytest.raises(RuntimeError):
        lancer(tmp_path, m, arguments(outils))
    assert w.appels == ["-install", "-uninstall"]


def test_plantage_du_pc_puis_reprise(tmp_path):
    carte, outils, m = preparer(tmp_path)
    w = Installateur()
    w.brancher(m, carte)
    m.systeme = WindowsQuiPlante(12)
    with pytest.raises(RedemarrageSimule):
        lancer(tmp_path, m, arguments(outils))
    assert w.present and marque(tmp_path).exists() and w.appels == ["-install"]
    w.ouverts, Pawnio._en_recherche = 0, False  # le processus est mort avec le PC
    outils, m = redemarrer(tmp_path, carte, lambda a: 0)
    reel.reprendre_automatique(argparse.Namespace(sans_surveillant=True), tmp_path / "donnees", w.brancher(m, carte))
    assert m.resultat is not None and m.resultat.statut == "valide"
    assert w.appels == ["-install", "-uninstall"] and not marque(tmp_path).exists()


def test_reprise_automatique_refusee(tmp_path):
    w = Installateur(present=True)
    marque(tmp_path).parent.mkdir(parents=True)
    marque(tmp_path).write_text("{}", encoding="utf-8")
    m = reel.Materiel(taches=lambda a: 0, pawnio=w.pose, points_chauds=PointChaud())
    assert reel.reprendre_automatique(argparse.Namespace(), tmp_path / "donnees", m) == 1
    assert w.appels == ["-uninstall"]


def test_windows_qui_s_eteint_n_attend_pas(tmp_path, monkeypatch):
    carte, outils, m = preparer(tmp_path)
    w = Installateur()
    w.brancher(m, carte)
    monkeypatch.setattr(reprise_auto, "redemarrage_note", lambda dossier: True)
    lancer(tmp_path, m, arguments(outils))
    assert w.appels == ["-install"] and marque(tmp_path).exists()  # la reprise, ou la fenêtre, le retirera


# ---------------------------------------------------------------- fenêtre et désinstallation
def test_la_fenetre_ne_s_en_sert_pas_et_fait_le_menage(tmp_path):
    carte, _, m = preparer(tmp_path)
    w = Installateur(present=True)
    (tmp_path / FICHIER).write_text("{}", encoding="utf-8")  # laissé par un plantage
    c = CarteReelle(tmp_path, materiel=w.brancher(m, carte))
    assert c.avec_pilote(lambda p: p.capacites()).point_chaud_empeche == PAWNIO_ABSENT and w.ouverts == 0
    cle = verrou.Verrou(tmp_path)
    assert cle.prendre()
    c.nettoyer()
    assert w.present  # une recherche tourne dans un autre programme
    cle.rendre()
    c.nettoyer()
    assert not w.present and not (tmp_path / FICHIER).exists()


def test_la_fenetre_lit_celui_de_l_utilisateur(tmp_path):
    carte, _, m = preparer(tmp_path)
    w = Installateur(present=True)
    c = CarteReelle(tmp_path, materiel=w.brancher(m, carte))
    assert c.avec_pilote(lambda p: p.capteurs(0.0)).temp_point_chaud is not None
    m.points_chauds.fermer()
    m.points_chauds.fermer()
    assert w.ouverts == 0


def test_desinstallation(tmp_path, monkeypatch):
    w = Installateur(present=True)
    (tmp_path / "materiel").mkdir()
    (tmp_path / "materiel" / FICHIER).write_text(json.dumps({"version": "2.2.0"}), encoding="utf-8")
    monkeypatch.setattr(module, "Pawnio", w.pose)
    monkeypatch.setattr(reprise_auto, "supprimer_tache", lambda *a: None)
    monkeypatch.setattr("gpu_tuner.systeme.tache_demarrage.supprimer_tache", lambda *a: None)
    cli.cmd_desinstallation(argparse.Namespace(), tmp_path)
    assert w.appels == ["-uninstall"]
