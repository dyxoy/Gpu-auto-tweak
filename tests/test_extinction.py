"""« Éteindre le PC quand c'est fini » (SPEC.md §15 bis). Aucun test n'éteint quoi que ce soit : la commande est imitée.
L'extinction réelle est à tester sur le PC."""

from __future__ import annotations

import os
import time

import pytest

from gpu_tuner.interface import cli
from gpu_tuner.materiel.simulation.carte import RedemarrageSimule
from gpu_tuner.modeles import Mode
from gpu_tuner.systeme import extinction
from tests.test_recherche_reelle import Windows, arguments, lancer, preparer
from tests.test_reprise_auto import Schtasks, WindowsQuiPlante, redemarrer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


def test_commande(monkeypatch):
    monkeypatch.setenv("SystemRoot", "W")
    appels: list[list[str]] = []
    assert extinction.eteindre(lambda a: appels.append(a) or 0, "nt") == ""
    # Délai 0 : au-delà, Windows forcerait la fermeture des documents non enregistrés (/f implicite).
    assert appels == [[os.path.join("W", "System32", "shutdown.exe"), "/s", "/t", "0"]]
    assert "5" in extinction.eteindre(lambda a: 5, "nt")
    assert extinction.eteindre(lambda a: appels.append(a) or 0, "posix") and len(appels) == 1


# ---------------------------------------------------------------- la fenêtre
@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def ouvrir(app, tmp_path):
    ouvertes = []

    def faire(**options):
        from gpu_tuner.interface.accueil import FenetreAccueil

        f = FenetreAccueil(tmp_path / "d", confirmer=lambda t: True, choisir=lambda t, x, o: None,
                           informer=lambda t, x: f.messages.append((t, x)), **options)
        f.messages = []
        ouvertes.append(f)
        f.show()
        return f

    yield faire
    for f in ouvertes:
        f.close()


def finir(app, f):
    t0 = time.time()
    while f.resultat is None and time.time() - t0 < 60:
        app.processEvents()
        time.sleep(0.005)
    assert f.resultat is not None
    f.fil.wait(5000)


def bouton(f, texte):
    return next(b for b in f.boite_extinction.buttons() if b.text() == texte)


def test_case_absente_en_simulation(app, ouvrir):
    f = ouvrir()
    f.lancer(Mode.OC)
    assert f.case_eteindre.isHidden()
    finir(app, f)
    assert f.boite_extinction is None


def test_cochee_compte_a_rebours_puis_extinction(app, ouvrir, monkeypatch):
    monkeypatch.setattr(extinction, "DELAI_S", 1)
    appels: list[str] = []
    f = ouvrir(eteindre=lambda: appels.append("off") or "")
    f.lancer(Mode.OC)
    assert f.case_eteindre.isVisible() and not f.case_eteindre.isChecked()
    f.case_eteindre.click()
    assert extinction.demandee(f.dossier)
    finir(app, f)
    assert f.resultat.statut == "valide"
    assert not extinction.demandee(f.dossier) and f.case_eteindre.isHidden()
    assert "1 s" in f.boite_extinction.text() and not appels
    t0 = time.time()
    while f.boite_extinction is not None and time.time() - t0 < 10:
        app.processEvents()
        time.sleep(0.01)
    assert appels == ["off"]

    f = ouvrir(eteindre=lambda: "")  # le PC rallumé : la fin est montrée une seule fois
    f.ouverture(lambda: (True, None))
    assert len(f.messages) == 1 and "Terminé !" in f.messages[0][1] and "Appliquer" in f.messages[0][1]
    f.ouverture(lambda: (True, None))
    assert len(f.messages) == 1


def test_annulee_ou_refusee(app, ouvrir):
    appels: list[str] = []
    f = ouvrir(eteindre=lambda: appels.append("off") or "code 5")
    for i, choix in enumerate(("Annuler l'extinction", "Éteindre maintenant")):
        f.lancer(Mode.OC)
        assert not f.case_eteindre.isChecked()  # à recocher à chaque recherche
        f.case_eteindre.click()
        finir(app, f)
        assert f.boite_extinction.defaultButton() is bouton(f, "Annuler l'extinction")
        bouton(f, choix).click()
        assert f.boite_extinction is None and len(appels) == i
        assert extinction.reprendre_fin(f.dossier) == ""  # le PC est resté allumé : rien à redire plus tard
    assert "code 5" in f.messages[-1][1]


@pytest.mark.parametrize("action", ["pause", "arreter", "rien"])
def test_pause_arret_ou_case_decochee_n_eteignent_pas(app, ouvrir, action):
    f = ouvrir(eteindre=lambda: pytest.fail("le PC ne doit pas s'éteindre"))
    f.lancer(Mode.OC)
    f.case_eteindre.click()
    if action == "rien":
        f.case_eteindre.click()
    else:
        getattr(f, action)()
    assert not f.case_eteindre.isChecked() and not extinction.demandee(f.dossier)
    finir(app, f)
    assert f.boite_extinction is None


# ---------------------------------------------------------------- reprise automatique après un plantage du PC
class WindowsAvecQuelquun(Windows):
    def entree_clavier_souris_depuis(self, t):
        return True


@pytest.mark.parametrize("cas", ["cochee", "quelqu'un est là", "non cochee"])
def test_reprise_automatique(tmp_path, capsys, cas):
    carte, outils, m = preparer(tmp_path)
    m.systeme = WindowsQuiPlante(apres=12)
    m.taches = s = Schtasks()
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    extinction.noter(dossier, cas != "non cochee")  # case cochée pendant la recherche
    with pytest.raises(RedemarrageSimule):
        lancer(tmp_path, m, arguments(outils))
    assert extinction.demandee(dossier) == (cas != "non cochee")  # le PC a planté : l'accord reste

    outils, m = redemarrer(tmp_path, carte, s)
    if cas == "quelqu'un est là":
        m.systeme = WindowsAvecQuelquun()
    eteints: list[object] = []
    m.eteindre = lambda: eteints.append(s.tache) or ""
    a = cli.analyser(["--hardware", "reprendre", "--automatique", "--sans-surveillant"])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "", materiel=m) == 0
    sortie = capsys.readouterr().out
    assert carte.reglage == carte.origine and not extinction.demandee(dossier)
    if cas == "cochee":
        assert eteints == [None]  # la tâche de reprise était déjà supprimée
        assert "Terminé !" in extinction.reprendre_fin(dossier)
    else:
        assert not eteints and extinction.reprendre_fin(dossier) == ""
        assert ("reste allumé" in sortie) == (cas == "quelqu'un est là")
