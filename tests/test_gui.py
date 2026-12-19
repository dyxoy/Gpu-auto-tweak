"""Interface graphique, sans écran (QT_QPA_PLATFORM=offscreen)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from gpu_tuner.interface.gui import FenetrePrincipale  # noqa: E402
from gpu_tuner.modeles import Mode  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def attendre_fin(app, fenetre, delai=60):
    import time
    t0 = time.time()
    while fenetre.resultat is None and time.time() - t0 < delai:
        app.processEvents()
        time.sleep(0.01)
    fenetre.fil.wait(5000)
    app.processEvents()


def test_trois_modes_et_bandeau_demo(app, tmp_path):
    f = FenetrePrincipale(tmp_path, confirmer=lambda t: True)
    assert set(f.boutons_mode) == set(Mode)
    assert "DÉMONSTRATION" in f.centralWidget().findChildren(QtWidgets.QLabel)[0].text()


def test_recherche_affiche_origine_demande_applique_et_journal(app, tmp_path):
    f = FenetrePrincipale(tmp_path, confirmer=lambda t: True)
    f.boutons_mode[Mode.UV].setChecked(True)
    f.duree.setCurrentIndex(0)
    f.scenario.setCurrentText("nvidia")
    f.demarrer()
    attendre_fin(app, f)
    assert f.resultat.statut == "valide", f"motif : {f.resultat.motif}"  # échec ponctuel vu sous Windows (CI) : fichier lu par l'autre processus, voir gpu_tuner/fichiers.py
    entetes = [f.tableau.horizontalHeaderItem(i).text() for i in range(4)]
    assert entetes[1:] == ["Origine", "Demandé", "Réellement appliqué (relu)"]
    assert f.tableau.rowCount() == 4 and f.journal.count() > 0
    assert "Meilleur réglage validé" in f.resultat_label.text()
    assert "non relisible" in " ".join(f.tableau.item(i, 3).text() for i in range(4))  # plafond NVML


def test_refus_avant_de_commencer(app, tmp_path):
    f = FenetrePrincipale(tmp_path, confirmer=lambda t: False)
    f.demarrer()
    assert f.travailleur is None


def test_arret_d_urgence(app, tmp_path):
    f = FenetrePrincipale(tmp_path, confirmer=lambda t: True, ralentir_s=0.002)
    f.scenario.setCurrentText("amd")
    f.demarrer()
    import time
    t0 = time.time()
    while (f.travailleur.session is None or not f.travailleur.session.historique) and time.time() - t0 < 30:
        app.processEvents()
        time.sleep(0.01)
    f.urgence()
    attendre_fin(app, f)
    assert f.resultat.statut == "arret" and "urgence" in f.resultat.motif
    carte = f.travailleur.carte
    assert carte.reglage == carte.origine
