"""Onglet « Ventilateurs » : niveaux de silence, courbe dessinée à la souris ou au clavier, tests, messages.
Carte simulée, ou « vraie » carte imitée. À tester sur le PC."""

from __future__ import annotations

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from gpu_tuner import langue  # noqa: E402
from gpu_tuner import ventilation as v  # noqa: E402
from gpu_tuner.fichiers import ecrire_json  # noqa: E402
from gpu_tuner.interface.accueil import FenetreAccueil  # noqa: E402
from gpu_tuner.interface.cartes import CarteDemo, CarteReelle  # noqa: E402
from gpu_tuner.interface.materiel import ARRETE_AVANT  # noqa: E402
from gpu_tuner.langue import tr  # noqa: E402
from gpu_tuner.materiel.simulation import pilote_pour  # noqa: E402
from gpu_tuner.optimiser_ventilateurs import ARRETES  # noqa: E402
from gpu_tuner.securite import surveillant as sv  # noqa: E402
from gpu_tuner.securite import ventilateurs as sven  # noqa: E402
from gpu_tuner.securite.garde import FICHIER_PUISSANCE, GardePuissance  # noqa: E402
from gpu_tuner.systeme import tache_demarrage, verrou  # noqa: E402
from gpu_tuner.systeme.base import EtatPoste  # noqa: E402
from tests.test_recherche_reelle import preparer  # noqa: E402


@pytest.fixture
def ouvrir():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    ouvertes = []

    def faire(dossier, carte=None, **k):
        messages: list[tuple[str, str]] = []
        options = {"confirmer": lambda t: True, "choisir": lambda t, x, o: 1,
                   "informer": lambda t, x: messages.append((t, x)), **k}
        f = FenetreAccueil(dossier, carte=carte, **options)
        f.messages = messages
        f.resize(1280, 820)
        f.show()
        f.onglets.setCurrentWidget(f._defil[f.page_ventilateurs])
        QtWidgets.QApplication.processEvents()
        ouvertes.append(f)
        return f
    yield faire
    for f in ouvertes:
        f.close()
        f.deleteLater()


def attendre(condition, secondes=60.0):
    fin = time.monotonic() + secondes
    while not condition():
        assert time.monotonic() < fin, "trop long"
        QtWidgets.QApplication.processEvents()
        time.sleep(0.005)


def faire_les_tests(f):
    f.page_ventilateurs.b_tests.click()
    attendre(lambda: f.resultat is not None)


# ---------------------------------------------------------------- tests coupés net (PC planté)
def test_limite_de_puissance_remise_a_l_ouverture(tmp_path, ouvrir):
    simulee, _, m = preparer(tmp_path)
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    origine = dict(simulee.reglage)
    p = pilote_pour(simulee)
    assert GardePuissance(p, dossier).baisser(80) == 80
    p.fermer()
    f = ouvrir(dossier, CarteReelle(dossier, m, sans_surveillant=True))
    cle = verrou.Verrou(dossier)
    assert cle.prendre()  # les tests tournent encore, dans une autre fenêtre
    f.ouverture(lambda: (False, None))
    assert simulee.reglage != origine
    cle.rendre()
    f.ouverture(lambda: (False, None))
    assert simulee.reglage == origine and not (dossier / FICHIER_PUISSANCE).exists()


# ---------------------------------------------------------------- choisir
def test_sans_tests_ni_niveau_invente(tmp_path, ouvrir):
    p = ouvrir(tmp_path).page_ventilateurs
    assert p.choix() == v.AUTOMATIQUE and p.editeur.courbe is None and not p.case.isEnabled()
    assert [p.boutons[n].isEnabled() for n in v.NIVEAUX] == [False] * 3
    assert "Pas encore testé" in p.details[v.SILENCIEUX].text()
    assert p.etat.text().startswith("En ce moment : ") and p.alerte.isHidden()


def test_tests_puis_silencieux_applique(tmp_path, ouvrir):
    f = ouvrir(tmp_path)
    p = f.page_ventilateurs
    p.b_tests.click()
    assert f._en_cours() and not f.b_pause.isVisible() and f.b_arreter.isEnabled()  # rien à reprendre plus tard
    f.changer_langue("de")
    assert langue.code_actif == "fr"
    attendre(lambda: f.resultat is not None)
    assert f.onglets.currentWidget() is f._defil[p] and "sans perte de performances mesurable" in p.message.text()
    assert "la carte toute seule" in p.message.text() and f.onglets.tabBar().isEnabled() and f.b_origine.isEnabled()
    assert all(p.boutons[n].isEnabled() for n in v.NIVEAUX) and "°C au plus chaud" in p.details[v.FRAIS].text()
    p.boutons[v.SILENCIEUX].click()
    attendue = v.lire_mesures(tmp_path, f._identifier().carte()).prereglages[v.SILENCIEUX].courbe
    assert p.editeur.courbe == attendue and not p.editeur.modifiable
    p.case.setChecked(False)
    p.b_appliquer.click()
    c = v.lire_choix(tmp_path)
    assert (c.choix, c.courbe, c.au_demarrage) == (v.SILENCIEUX, attendue, False)
    assert c.carte == f._identifier().carte() and "« Silencieux »" in p.message.text()


def test_autre_reglage_applique_depuis_les_tests(tmp_path, ouvrir):
    f = ouvrir(tmp_path)
    faire_les_tests(f)
    p = f.page_ventilateurs
    p._relever()
    assert p.alerte.isHidden()
    p.mesures.reglage["decalage_gpu_mhz"] = 60
    p._relever()
    assert "refaites les tests" in p.alerte.text() and p.alerte.isVisible()


def test_courbe_a_la_souris_et_au_clavier(tmp_path, ouvrir):
    f = ouvrir(tmp_path)
    p, e = f.page_ventilateurs, f.page_ventilateurs.editeur
    p.boutons[v.MANUELLE].click()
    assert e.vitesses() == list(v.DEPART_MANUEL)

    def a(t, vitesse):
        q = e._ecran(t, vitesse)
        return QPoint(round(q.x()), round(q.y()))
    QTest.mousePress(e, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a(75, 52))
    QTest.mouseMove(e, a(75, 70))
    QTest.mouseRelease(e, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a(75, 70))
    ici = e.vitesses()[3]
    assert abs(ici - 70) <= 1 and e.vitesses() == [30, 35, 42, ici, ici, 83]  # 80 °C suit, jamais moins vite
    QTest.mouseMove(e, a(75, 20))  # bouton relâché : plus rien ne bouge
    assert e.vitesses()[3] == ici
    QTest.mouseClick(e, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a(65, 0))
    assert e.vitesses()[:3] == [30, 30, 42]  # pas moins que la carte n'accepte
    QTest.keyClick(e, Qt.Key.Key_Left)
    QTest.keyClick(e, Qt.Key.Key_Up)
    assert e.vitesses()[:2] == [31, 31]
    for _ in range(10):
        QTest.keyClick(e, Qt.Key.Key_Right)
    for _ in range(30):
        QTest.keyClick(e, Qt.Key.Key_Up)
    assert e.vitesses()[-1] == 100 and e.courbe.vitesse(90) == 100
    dessinee = e.courbe
    p.boutons[v.AUTOMATIQUE].click()
    p.boutons[v.MANUELLE].click()
    assert e.courbe == dessinee
    p.b_appliquer.click()
    assert v.lire_choix(tmp_path).courbe == dessinee == v.lire_choix(tmp_path).manuelle
    p.boutons[v.AUTOMATIQUE].click()
    p.b_appliquer.click()
    c = v.lire_choix(tmp_path)
    assert not c.actif and c.manuelle == dessinee and "elle-même" in p.message.text()  # sa courbe n'est pas perdue


def test_courbe_dessinee_gardee_si_la_langue_change(tmp_path, ouvrir, monkeypatch):
    f = ouvrir(tmp_path / "d")
    p = f.page_ventilateurs
    p.boutons[v.MANUELLE].click()
    p.editeur.deplacer(0, 55)
    dessinee = p.editeur.courbe
    f.changer_langue("fr")
    assert f.page_ventilateurs is not p
    f.onglets.setCurrentWidget(f._defil[f.page_ventilateurs])
    f.page_ventilateurs.boutons[v.MANUELLE].click()
    assert f.page_ventilateurs.editeur.courbe == dessinee


def test_graphique_pareil_en_arabe(tmp_path, ouvrir):
    """« 60 °C » s'affichait « C° 60 » sur l'axe quand la fenêtre se lit de droite à gauche."""
    editeur = ouvrir(tmp_path, CarteDemo(tmp_path)).page_ventilateurs.editeur
    editeur.montrer(v.courbe_manuelle(v.DEPART_MANUEL), True)
    application = QtWidgets.QApplication.instance()
    normale = editeur.grab().toImage()
    application.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    try:
        assert editeur.grab().toImage() == normale
    finally:
        application.setLayoutDirection(Qt.LayoutDirection.LeftToRight)


def test_dessin_ne_plante_pas(tmp_path, ouvrir):
    f = ouvrir(tmp_path)
    e = f.page_ventilateurs.editeur
    for courbe in (None, v.courbe_manuelle(), v.courbe_pour(60, 45, 30), v.courbe_pour(86, 100, 30)):
        for modifiable in (True, False):
            for actuel in (None, (20.0, 0), (105.0, 100)):
                e.montrer(courbe, modifiable and courbe is not None and courbe == v.courbe_manuelle())
                e.actuel = actuel
                assert not e.grab().isNull()


# ---------------------------------------------------------------- tests arrêtés
class CarteLente(CarteDemo):
    """Les tests attendent : la fenêtre a le temps de demander l'arrêt."""

    def tester_ventilateurs(self, chemins, observateur, sur_session):
        def session(s):
            sur_session(s)
            avant = s.observateur

            def observer(evt, donnee):
                avant(evt, donnee)
                fin = time.monotonic() + 20
                while evt == "palier" and not s.arret_urgence and time.monotonic() < fin:
                    time.sleep(0.005)
            s.observateur = observer
        return super().tester_ventilateurs(chemins, observateur, session)


def test_arreter_les_tests(tmp_path, ouvrir):
    f = ouvrir(tmp_path, CarteLente(tmp_path))
    f.page_ventilateurs.b_tests.click()
    attendre(lambda: "%" in f.etape.text())
    f.b_arreter.click()
    assert "reprend ses ventilateurs" in f.etape.text()
    attendre(lambda: f.resultat is not None)
    assert f.page_ventilateurs.message.text() == tr(ARRETES)
    assert v.lire_mesures(tmp_path, f._identifier().carte()) is None
    assert not f.boutons_mode or f.onglets.tabBar().isEnabled()


@pytest.mark.parametrize("fermer", ["close", "fin_de_windows"])
def test_fenetre_fermee_ou_windows_qui_s_eteint(tmp_path, ouvrir, fermer):
    f = ouvrir(tmp_path, CarteLente(tmp_path))
    f.page_ventilateurs.b_tests.click()
    attendre(lambda: "%" in f.etape.text())
    getattr(f, fermer)()
    assert not f.fil.isRunning() and f.travailleur.session._imposee is None


def test_tests_refuses(tmp_path, ouvrir):
    f = ouvrir(tmp_path, confirmer=lambda t: False)
    f.page_ventilateurs.b_tests.click()
    assert f.fil is None
    cle = verrou.Verrou(tmp_path)
    assert cle.prendre()
    f.lancer_ventilateurs()
    cle.rendre()
    assert f.fil is None and f.messages[-1][1] == tr(verrou.OCCUPE)


# ---------------------------------------------------------------- la « vraie » carte imitée
@pytest.fixture
def vraie(tmp_path, monkeypatch):
    carte, o, m = preparer(tmp_path)
    taches: list[list[str]] = []
    m.taches = lambda arguments: taches.append(arguments) or 0
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    chemins = {"furmark": o.furmark, "blender": o.blender, "memtest": o.memtest, "jeu": None}
    c = CarteReelle(dossier, materiel=m, sans_surveillant=True, outils=lambda d, a: chemins)
    c.lances = []
    c.lancer_programme = c.lances.append
    c.vues, c.carte = taches, carte
    monkeypatch.setattr(sven, "rendre", lambda d: True)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    return c


def test_vraie_carte_tests_et_programme_lance(vraie, ouvrir):
    f = ouvrir(vraie.dossier, vraie)
    faire_les_tests(f)
    assert isinstance(f.resultat, v.Mesures), f.resultat
    p = f.page_ventilateurs
    p.boutons[v.EQUILIBRE].click()
    p.b_appliquer.click()
    assert len(vraie.lances) == 1 and "conduire" in vraie.lances[0]
    assert (vraie.dossier / sv.FICHIER_MATERIEL).exists()  # le programme sait quelle carte régler
    assert any("/Create" in t and tache_demarrage.NOM_TACHE_VENTILATEURS in t for t in vraie.vues)
    assert p.alerte.isHidden()  # il met quelques secondes à démarrer : pas de fausse alerte
    f.ventilateurs_lances -= 60
    p._relever()
    assert "s'est arrêté" in p.alerte.text()
    cle = verrou.Verrou(vraie.dossier, sven.VERROU_CONDUITE)
    assert cle.prendre()  # il tourne
    p._relever()
    assert p.alerte.isHidden()
    cle.rendre()


def test_retour_a_l_origine_rend_aussi_les_ventilateurs(vraie, ouvrir):
    c = v.Choix(v.MANUELLE, v.courbe_manuelle(), v.courbe_manuelle())
    v.noter_choix(vraie.dossier, c)
    f = ouvrir(vraie.dossier, vraie)
    assert f.page_ventilateurs.choix() == v.MANUELLE
    f.b_origine.click()
    apres = v.lire_choix(vraie.dossier)
    assert not apres.actif and apres.manuelle == c.manuelle and "ses ventilateurs" in f.messages[-1][1]
    assert f.page_ventilateurs.choix() == v.AUTOMATIQUE


def test_autre_logiciel_ouvert(vraie, ouvrir):
    vraie.materiel.systeme.poste = EtatPoste(logiciels_en_conflit=("MSI Afterburner",))
    f = ouvrir(vraie.dossier, vraie)
    p = f.page_ventilateurs
    p.boutons[v.MANUELLE].click()
    p.b_appliquer.click()
    p.b_tests.click()
    assert [x for _, x in f.messages] == ["Fermez d'abord ces logiciels, qui règlent aussi les ventilateurs : MSI "
                                          "Afterburner."] * 2
    assert vraie.lances == [] and not v.lire_choix(vraie.dossier).actif and f.fil is None
    p.boutons[v.AUTOMATIQUE].click()
    p.b_appliquer.click()  # rendre les ventilateurs reste toujours possible
    assert len(f.messages) == 2 and "elle-même" in p.message.text()


def test_programme_relance_a_l_ouverture(vraie, ouvrir):
    f = ouvrir(vraie.dossier, vraie)
    f.ouverture(lambda: (False, None))
    assert vraie.lances == []
    v.noter_choix(vraie.dossier, v.Choix(v.MANUELLE, v.courbe_manuelle()))
    f = ouvrir(vraie.dossier, vraie)
    f.ouverture(lambda: (False, None))
    assert len(vraie.lances) == 1
    ecrire_json(vraie.dossier / sven.FICHIER_MOTIF, {"motif": sven.AUTRE_LOGICIEL})
    f = ouvrir(vraie.dossier, vraie)
    f.ouverture(lambda: (False, None))
    assert len(vraie.lances) == 1  # il a laissé la place : à l'utilisateur de décider
    f.ventilateurs_lances -= 60
    f.page_ventilateurs._relever()
    assert "Un autre logiciel" in f.page_ventilateurs.alerte.text()


def test_carte_non_reglable_puis_muette(vraie, ouvrir):
    vraie.carte.params["ventilateurs_fixes"] = True
    f = ouvrir(vraie.dossier, vraie)
    p = f.page_ventilateurs
    assert "ne laisse pas régler" in p.etat.text() and p.panneau.isHidden() and p.b_appliquer.isHidden()
    vraie.carte.params["ventilateurs_fixes"] = False
    p.afficher()
    assert not p.panneau.isHidden()
    vraie.carte.appels_muets = 10_000
    p._relever()
    assert p.editeur.actuel is None and "répond" in p.etat.text()
    vraie.carte.appels_muets = 0
    p._relever()
    assert p.etat.text().startswith("En ce moment")


def test_outils_introuvables_dit(vraie, ouvrir):
    def outils(d, a):
        raise OSError("disque plein")
    vraie.outils = outils
    f = ouvrir(vraie.dossier, vraie)
    faire_les_tests(f)
    assert "disque plein" in f.page_ventilateurs.message.text()
    assert not any("FanSpeed" in a[0] for a in vraie.carte.appels_ecriture)


def test_arret_avant_le_debut(vraie):
    t = vraie.travailleur_ventilateurs()
    recus = []
    t.termine.connect(recus.append)
    t.urgence()
    t.executer()
    assert recus == [tr(ARRETES)] and tr(ARRETE_AVANT) not in recus
