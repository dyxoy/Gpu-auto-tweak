"""Chasse aux bugs du 01/01/2027 : des clics au hasard dans la fenêtre, disque plein, carte imitée. « Revenir aux réglages
d'origine » pouvait ne rien faire, changer de langue et éteindre le PC aussi, et le
surveillant ne remettait pas toujours l'origine."""

from __future__ import annotations

import argparse
import errno
import json
import os
import subprocess
import sys

import pytest

from gpu_tuner import fichiers, journal, langue, resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import materiel as reel
from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.rapport import rapport
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import extinction
from tests.test_amd_reel import preparer as preparer_amd
from tests.test_recherche_reelle import arguments, lancer, preparer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def disque(monkeypatch):
    """`disque(True)` : plus aucune place."""
    vrai, plein = os.replace, [False]

    def remplacer(a, b):
        if plein[0]:
            raise OSError(errno.ENOSPC, "No space left on device")
        return vrai(a, b)

    monkeypatch.setattr(fichiers.os, "replace", remplacer)
    return lambda oui: plein.__setitem__(0, oui)


@pytest.fixture
def fenetre(tmp_path):
    from PySide6 import QtWidgets

    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.interface.cartes import CarteReelle

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    carte, _, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    messages: list[tuple[str, str]] = []

    def ouvrir(**kw):
        f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: 1,
                           informer=lambda t, x: messages.append((t, x)), carte=CarteReelle(dossier, materiel=m),
                           taches=lambda arguments: 0, **kw)
        f.messages, f.la_carte = messages, carte
        return f

    yield ouvrir
    app.processEvents()
    langue.activer("fr")


def test_revenir_a_l_origine_disque_plein(fenetre, disque):
    """Logiciel ouvert alors que le disque est déjà plein : la fenêtre s'ouvre, et ce bouton marche."""
    f = fenetre()
    ok, _ = f._ecrire(lambda p: resultats.appliquer_personnalise(p, f.dossier, {
        "decalage_gpu_mhz": 45, "decalage_vram_mhz": 0, "plafond_gpu_mhz": 0, "limite_puissance_w": 450}))
    assert ok and f.la_carte.reglage != f.la_carte.origine
    f.carte.rendre()
    disque(True)
    f = fenetre()
    f.revenir_origine()
    assert f.la_carte.reglage == f.la_carte.origine
    assert f.messages[-1][1].startswith("Réglages d'origine remis et vérifiés.")


def test_carte_notee_des_que_le_disque_a_de_la_place(fenetre, disque):
    """La tâche de démarrage de Windows rouvre la carte notée dans ce fichier."""
    disque(True)
    f = fenetre()
    note = f.dossier / sv.FICHIER_MATERIEL
    assert not note.exists() and "RTX 5070" in f.nom_carte.text()
    disque(False)
    f._identifier()
    assert json.loads(note.read_text(encoding="utf-8")) == {"marque": "nvidia", "index": 0}


def test_changer_de_langue_disque_plein(fenetre, disque):
    f = fenetre()
    f.changer_langue("fr")
    disque(True)
    f.changer_langue("de")
    assert langue.code_actif == "fr" and "No space left" in f.messages[-1][1]
    disque(False)
    f.changer_langue("de")
    assert langue.code_actif == "de"


def test_eteindre_le_pc_disque_plein(fenetre, disque):
    eteint = []
    f = fenetre(eteindre=lambda: eteint.append(True) or "")
    disque(True)
    extinction.noter(f.dossier, True)  # case cochée : notée seulement pour une reprise après un plantage
    f._eteindre("Recherche finie")
    assert eteint == [True] and not extinction.demandee(f.dossier) and extinction.reprendre_fin(f.dossier) == ""


# ---------------------------------------------------------------- recherche et surveillant
@pytest.fixture
def journal_plein(monkeypatch):
    """`journal_plein.append(True)` : plus rien ne s'écrit dans le journal non plus."""
    plein: list[bool] = []

    def ouvrir(chemin, mode="r", **k):
        if plein and ("a" in mode or "w" in mode):
            raise OSError(errno.ENOSPC, "No space left on device")
        return open(chemin, mode, **k)

    monkeypatch.setattr(journal, "open", ouvrir, raising=False)
    return plein


def test_surveillant_remet_l_origine_journal_coupe_et_disque_plein(tmp_path, monkeypatch, disque, journal_plein):
    """Le disque se remplit au milieu d'une ligne du journal, et le logiciel disparaît : le surveillant est le dernier à
    pouvoir remettre l'origine. Il échouait en ouvrant le journal."""
    carte = creer_scenario("nvidia-rtx50", 1)
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule([carte]))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)
    (tmp_path / "origine.json").write_text(json.dumps(dict(carte.origine)), encoding="utf-8")
    sv.ecrire_materiel(tmp_path, "nvidia", 0)
    (tmp_path / "essais.jsonl").write_text('{"n": 1, "type": "debut_ses', encoding="utf-8")
    carte.reglage.update(decalage_gpu_mhz=90)
    disque(True)
    journal_plein.append(True)
    assert sv.restaurer(tmp_path, "test") is True and carte.reglage == carte.origine


def test_surveillant_continue_sans_pouvoir_ecrire_son_alerte(tmp_path, monkeypatch, disque):
    """Logiciel figé, disque plein : il s'arrêtait là, sans retenter la remise ratée de l'origine."""
    remises = []
    monkeypatch.setattr(sv, "restaurer", lambda d, motif: remises.append(motif) or len(remises) > 1)
    monkeypatch.setattr(sv, "lire_temperature", lambda d: 50.0)
    sv.ecrire_signal(tmp_path)
    tours = []

    def vivant(pid):
        disque(True)  # « prêt » est déjà écrit
        tours.append(pid)
        if len(tours) > 60:
            (tmp_path / sv.FICHIER_FIN).write_text("1")
        return True

    assert sv.surveiller(tmp_path, 1, delai=0.05, intervalle=0.01, vivant=vivant).endswith("logiciel figé ; fin normale")
    assert len(remises) == 2


def test_fin_de_recherche_disque_plein_surveillant_ferme(tmp_path, disque):
    """Resté ouvert, il aurait enlevé, à la fermeture de la fenêtre, le réglage appliqué entre-temps."""
    lien = sv.LienSurveillant(tmp_path)
    lien.processus = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    disque(True)
    lien.terminer(True)
    assert lien.processus.poll() is not None


def test_recherche_reussie_rapport_impossible(tmp_path, monkeypatch, capsys):
    """Le résultat est enregistré : un rapport qui ne s'écrit pas n'en fait pas une erreur."""
    def plein(res, dossier):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(reel, "ecrire_rapport", plein)
    _, outils, m = preparer(tmp_path)
    assert lancer(tmp_path, m, arguments(outils)) == 0
    assert "No space left on device" in capsys.readouterr().out
    assert resultats.lire(tmp_path / "donnees" / "materiel")


def test_rapport_jamais_a_moitie_ecrit(tmp_path, disque):
    """Le rapport d'avant reste lisible."""
    res, _ = rechercher_en_simulation(creer_scenario("nvidia-rtx50", 1), tmp_path,
                                      Options(mode=Mode.OC, duree=Duree.RAPIDE))
    fichiers_ecrits = rapport.ecrire(res, tmp_path)
    avant = [f.read_bytes() for f in fichiers_ecrits]
    disque(True)
    with pytest.raises(OSError):
        rapport.ecrire(res, tmp_path)
    assert [f.read_bytes() for f in fichiers_ecrits] == avant and json.loads(avant[0])


# ---------------------------------------------------------------- carte AMD : elle garde ses réglages au redémarrage
class Mort(BaseException):
    """Le PC plante."""


@pytest.fixture
def plantage_amd(tmp_path, monkeypatch):
    """Une recherche coupée net pendant un essai, PC redémarré : le réglage d'essai est toujours sur la carte."""
    carte, outils, m = preparer_amd(tmp_path)
    monkeypatch.setattr(sv, "ouvrir_adlx", lambda: m.adlx)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)

    def brancher(session):
        vraie = session.executer_charge

        def charge(*a, **k):
            if carte.reglage != carte.origine:
                raise Mort
            return vraie(*a, **k)
        session.executer_charge = charge

    m.sur_session = brancher
    with pytest.raises(Mort):
        lancer(tmp_path, m, arguments(outils))
    m.sur_session = None
    assert carte.reglage != carte.origine
    yield carte, m
    sv.fermer_pilote()


def _reprise(tmp_path, m):
    a = argparse.Namespace(oui=True, usine=False, carte=None, copie=None, automatique=True, sans_surveillant=True)
    return reel.reprendre_automatique(a, tmp_path / "donnees", m)


def test_reprise_impossible_origine_remise(tmp_path, monkeypatch, plantage_amd):
    """Un outil de test a disparu, par exemple : la recherche ne repart pas, et reste à reprendre."""
    carte, m = plantage_amd
    monkeypatch.setattr(reel, "_banc", lambda *a: None)
    assert _reprise(tmp_path, m) == 1
    dossier = tmp_path / "donnees" / "materiel"
    assert carte.reglage == carte.origine and not resultats.essai_reste(dossier)
    assert journal.lire_journal(dossier / "essais.jsonl").etat_derniere_session() == "interrompue"


def test_reprise_impossible_disque_plein_origine_remise(tmp_path, disque, journal_plein, plantage_amd):
    carte, m = plantage_amd
    disque(True)
    journal_plein.append(True)
    with pytest.raises(OSError):
        _reprise(tmp_path, m)
    assert carte.reglage == carte.origine


@pytest.mark.parametrize("remplacee", [False, True])
def test_fenetre_ouverte_apres_un_plantage_origine_remise(tmp_path, plantage_amd, remplacee):
    """Sans reprise automatique (tâche refusée par Windows), rien ne la remettait avant un clic. Une seule fois ; et rien
    n'est écrit sur une carte neuve, où l'utilisateur a peut-être son propre réglage."""
    from PySide6 import QtWidgets

    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.interface.cartes import CarteReelle

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    carte, m = plantage_amd
    dossier = tmp_path / "donnees" / "materiel"
    messages: list[str] = []
    if remplacee:
        carte.uuid = "GPU-" + "7" * 32  # un autre exemplaire
    f = FenetreAccueil(dossier, confirmer=lambda t: False, choisir=lambda t, x, o: None,
                       informer=lambda t, x: messages.append(x), carte=CarteReelle(dossier, materiel=m),
                       taches=lambda arguments: 0)
    avant = len(carte.appels_ecriture)
    f.ouverture(lambda: (False, []))
    app.processEvents()
    assert (carte.reglage == carte.origine) != remplacee and (len(carte.appels_ecriture) == avant) == remplacee
    assert not messages
    if not remplacee:
        assert resultats.recherche_a_montrer(dossier, f._identifier()).interrompue  # toujours à reprendre
        avant = len(carte.appels_ecriture)
        f.ouverture(lambda: (False, []))
        assert len(carte.appels_ecriture) == avant
    f.carte.rendre()
