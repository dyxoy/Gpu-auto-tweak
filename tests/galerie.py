"""Toutes les fenêtres du logiciel, dans la langue active : contrôlées par test_langues.py. Pour les regarder :

    python -m tests.galerie dossier_des_images de ar
"""

from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

from gpu_tuner import langue, pate_thermique, resultats, ventilation  # noqa: E402
from gpu_tuner.config import Options  # noqa: E402
from gpu_tuner.interface import accueil, gui, versions  # noqa: E402
from gpu_tuner.interface import ventilateurs as page_ventilateurs  # noqa: E402
from gpu_tuner.interface.cartes import GRAINE_DEMO, SCENARIO_DEMO, CarteDemo  # noqa: E402
from gpu_tuner.interface.cli import carte_pour  # noqa: E402
from gpu_tuner.langue import tr  # noqa: E402
from gpu_tuner.materiel.point_chaud import PAWNIO_ABSENT  # noqa: E402
from gpu_tuner.modeles import Duree, Mode  # noqa: E402
from gpu_tuner.moteur import PILOTE_A_CHANGE  # noqa: E402
from gpu_tuner.securite import ventilateurs  # noqa: E402
from gpu_tuner.simulation import rechercher_en_simulation  # noqa: E402
from gpu_tuner.systeme import communaute, mise_a_jour, verrou  # noqa: E402
from gpu_tuner.systeme import ecrans as systeme_ecrans  # noqa: E402
from gpu_tuner.systeme.ecrans import Ecran
from gpu_tuner.systeme.navigateurs import Navigateurs

TAILLE = (1280, 820)
# Le second est celui de Qt sans écran (coin 0, 0) : le repère s'y affiche.
ECRANS = [Ecran("a", (-2560, 0, 0, 1440), (-2560, 0, 0, 1400), True, "NVIDIA GeForce RTX 5070", "LG ULTRAGEAR"),
          Ecran("b", (0, 0, 1920, 1080), (0, 0, 1920, 1080), False, "AMD Radeon(TM) Graphics", "DELL U2412M")]
# Fichiers des polices nommées dans gpu_tuner/langue.py.
POLICES_WINDOWS = ("segoeui*.ttf", "seguisb.ttf", "nirmala*", "leelawui*", "leelauib*", "malgun*", "msyh*", "msjh*",
                   "yugoth*", "meiryo*")


@cache
def charger_polices_windows() -> None:
    """Sans écran, Qt ne voit pas les polices de Windows : les textes seraient mal mesurés."""
    for motif in POLICES_WINDOWS if os.name == "nt" else ():
        for f in (Path(os.environ["WINDIR"]) / "Fonts").glob(motif):
            QtGui.QFontDatabase.addApplicationFont(str(f))


def application() -> Any:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    charger_polices_windows()
    sens = QtCore.Qt.LayoutDirection
    app.setLayoutDirection(sens.RightToLeft if langue.active().droite_a_gauche  # type: ignore[attr-defined]
                           else sens.LeftToRight)
    return app


def textes(widget: Any) -> list[str]:
    """Tout ce qui est écrit dans une fenêtre, aides au survol comprises."""
    lus = [widget.windowTitle()]
    for w in [widget, *widget.findChildren(QtWidgets.QWidget)]:
        if isinstance(w, QtWidgets.QLabel | QtWidgets.QAbstractButton):
            lus.append(w.text())
        if isinstance(w, QtWidgets.QComboBox):
            lus.append(w.itemText(0))  # les suivants sont les noms des langues, chacun dans la sienne
        if isinstance(w, QtWidgets.QTabWidget):
            lus += [w.tabText(i) for i in range(w.count())]
        lus.append(w.toolTip())
    return [t for t in lus if t]


def afficher(largeur: int = 0, fenetre: Any = None) -> None:
    """La mise en page finie, à cette largeur (une zone qui défile s'y prend en deux temps)."""
    if largeur:
        fenetre.resize(largeur, TAILLE[1])
    for _ in range(4):
        QtWidgets.QApplication.processEvents()


def coupes(fenetre: Any) -> list[str]:
    """Les textes que cette fenêtre ne montre pas en entier : coupés, écrasés, ou au-delà du bord."""
    trouves = []
    for w in fenetre.findChildren(QtWidgets.QWidget):
        if w.window() is not fenetre.window():  # la bulle d'un petit « i » : vue à part
            continue
        if not isinstance(w, QtWidgets.QLabel | QtWidgets.QAbstractButton) or not w.text() or not w.isVisible():
            continue
        plusieurs_lignes = isinstance(w, QtWidgets.QLabel) and w.wordWrap()
        large = w.minimumSizeHint().width()
        haut = w.heightForWidth(w.width()) if plusieurs_lignes else w.sizeHint().height()
        x = w.mapTo(fenetre, QtCore.QPoint(0, 0)).x()
        if w.width() < large or w.height() < haut or x < 0 or x + w.width() > fenetre.width():
            trouves.append(f"{w.text()[:50]!r} : {w.width()}×{w.height()} au lieu de {large}×{haut}, à {x} px")
    return trouves


def rechercher(dossier: Path, mode: Mode, pause_a: int = 0) -> Any:
    carte = carte_pour(dossier, SCENARIO_DEMO, GRAINE_DEMO)

    def sur_session(s: Any) -> None:
        if pause_a:
            vus: list[int] = []

            def observer(evt: str, _: Any) -> None:
                vus.append(evt == "verdict")
                s.pause_demandee = s.pause_demandee or sum(vus) >= pause_a
            s.observateur = observer

    res, _ = rechercher_en_simulation(carte, dossier, Options(mode=mode, duree=Duree.RAPIDE), sur_session=sur_session)
    carte.sauvegarder()
    return res


class _CarteVide(CarteDemo):
    """Fausse carte de la galerie : la recherche ne part pas, la fenêtre reste sur « Préparation… »."""

    def travailleur(self, options: Options, reprise: bool = False) -> Any:
        class Rien(QtCore.QObject):
            evenement = QtCore.Signal(str, object)
            termine = QtCore.Signal(object)

            def executer(self) -> None:
                pass

        return Rien()


def mesurer_ventilateurs(dossier: Path) -> None:
    carte = CarteDemo(dossier)
    ventilation.noter_mesures(dossier, carte.tester_ventilateurs({}, lambda e, d: None, lambda s: None))


def ouvrir_boite(faire: Any) -> Any:
    """La boîte de dialogue que `faire` ouvre, sans attendre un clic."""
    vues: list[Any] = []
    avant = QtWidgets.QDialog.exec, QtWidgets.QMessageBox.exec

    def montrer(boite: Any) -> int:
        vues.append(boite)
        return 0

    QtWidgets.QDialog.exec = QtWidgets.QMessageBox.exec = montrer
    try:
        faire()
    finally:
        QtWidgets.QDialog.exec, QtWidgets.QMessageBox.exec = avant
    return vues[-1]


def preparer(dossier: Path) -> Any:
    """Les recherches que montrent les fenêtres : modes 1 et 3 finis, mode 2 en pause. Rend celle du mode 1."""
    res = rechercher(dossier, Mode.OC)
    assert res.statut == "valide", res.motif
    rechercher(dossier, Mode.UV)
    assert rechercher(dossier, Mode.OC_UV, pause_a=5).statut == "pause"
    return res


def fenetres(dossier: Path, res: Any = None) -> Iterator[tuple[str, Any]]:
    """(nom, fenêtre affichée) : les cinq onglets, une recherche, et chaque boîte de dialogue. ``res`` : ce qu'a
    rendu `preparer`, si le dossier est déjà prêt."""
    app = application()
    res = res or preparer(dossier)
    r = resultats.lire(dossier)[Mode.OC]
    partages = [communaute.Partage(nom, communaute.nom_carte(r.carte), Mode.OC, 4.5, 2.0, 12.0) for nom in "ab"]
    messages: list[tuple[str, str]] = []
    f = accueil.FenetreAccueil(dossier, carte=_CarteVide(dossier), confirmer=lambda t: True,
                               choisir=lambda t, x, o: 1, informer=lambda t, x: messages.append((t, x)),
                               lire_communaute=lambda: (True, partages), eteindre=lambda: "",
                               navigateurs=Navigateurs(dossier, regles=["Google Chrome", "Microsoft Edge", "Firefox"]),
                               ecrans=lambda: ECRANS)
    f.resize(*TAILLE)
    f.show()
    yield "accueil", f
    pate_thermique.noter(dossier, f._identifier().carte(), 104.0, 38.0)
    f.afficher_accueil()
    yield "accueil_pate_thermique", f
    f.remarque_pate.b_compris.click()
    f.b_options.click()
    yield "options_mode1", f
    f.b_options.click()
    f.case_undervolt.click()
    yield "options_mode1_choisies", f
    f.case_undervolt.click()
    f.appliquer(r)
    f.partages = partages
    f.afficher_resultats()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)  # anciens cadres effacés
    yield "resultats", f
    montrer = resultats.recherche_a_montrer
    arretee = replace(montrer(dossier, f._identifier()), reprenable=False, raison=tr(PILOTE_A_CHANGE, avant="1", apres="2"))
    resultats.recherche_a_montrer = lambda *_: arretee
    try:
        f.afficher_resultats()
    finally:
        resultats.recherche_a_montrer = montrer
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    yield "resultats_arretee", f
    f.onglets.setCurrentIndex(2)
    yield "carte", f
    f.onglets.setCurrentWidget(f._defil[f.page_ventilateurs])
    yield "ventilateurs", f
    mesurer_ventilateurs(dossier)
    f.page_ventilateurs.afficher(f.page_ventilateurs.resultat(ventilation.lire_mesures(dossier, f._identifier().carte())))
    f.page_ventilateurs.boutons[ventilation.MANUELLE].setChecked(True)
    f.page_ventilateurs.alerte.setText(ventilateurs.texte_motif(ventilateurs.AUTRE_LOGICIEL))
    f.page_ventilateurs.alerte.setVisible(True)
    yield "ventilateurs_testes", f
    f.onglets.setCurrentWidget(f._defil[f.page_options])
    yield "options", f
    f.panneau_point_chaud.montrer(PAWNIO_ABSENT, None)
    yield "options_point_chaud", f
    f.panneau_ecrans.b_ouvrir.click()
    f.panneau_ecrans.cases[2].click()  # branché sur la carte mère
    yield "options_ecrans", f
    yield "repere_ecran", f.panneau_ecrans.repere
    f.panneau_ecrans.repere.hide()
    systeme_ecrans.garder(dossier, "débranché")
    f.panneau_ecrans.afficher()
    yield "options_ecran_debranche", f
    f.panneau_ecrans.cases[0].click()
    f.panneau_ecrans.b_ouvrir.click()
    f.choisir_betas(True)
    f._versions_lues(False, [])
    yield "betas_hors_ligne", f
    beta = mise_a_jour.Version("9.9.9-demo12", "", "AB", 1, "2026-12-29")
    f._versions_lues(True, [beta, replace(beta, nom="9.9.9-demo11")])
    yield "betas", f
    f.lancer(Mode.OC_UV, reprise=True)
    f._maj_stables(tr("RÉGLAGES STABLES TROUVÉS (EN DIRECT)"))
    f._evenement("duree_validation", 1800.0)
    f._evenement("etape", "Marges de sécurité, validation longue et mesure finale")
    f._evenement("depart", tr(communaute.TEXTE_DEPART))
    yield "recherche", f
    f.fil.wait(5000)
    f._termine(res)
    f._versions_lues(True, [mise_a_jour.Version("9.9.9", "")])
    yield "fin", f

    ok, plages = f._avec_pilote(lambda p: resultats.plages_personnalisees(p, dossier))
    for nom, i in (("coeur", f.b_aide_coeur), ("memoire", f.b_aide_memoire), ("undervolting", f.b_aide_undervolt)):
        i.montrer()
        yield f"aide_{nom}", i.bulle
        i.bulle.hide()
    boites = {
        "avant_de_commencer": lambda: f._confirmer_dialogue(
            tr(gui.AVANT_DE_COMMENCER, duree=resultats.duree_estimee(Mode.UV, dossier))),
        "non_teste": lambda: f._choisir_dialogue(tr("Attention : réglage non testé"),
                                                 tr(accueil.ATTENTION_PERSONNALISE), [tr("Appliquer ce réglage")]),
        "non_valide": lambda: f._choisir_dialogue(tr("Attention : test long pas encore fait"),
                                                  tr(accueil.ATTENTION_NON_VALIDE), [tr("Appliquer ce réglage")]),
        "demarrage": lambda: f._choisir_dialogue(
            tr("Au démarrage de Windows"), messages[0][1],
            [tr("Oui, à chaque démarrage"), tr("Non, seulement maintenant")]),
        "pilote": lambda: f._choisir_dialogue(tr("Même après une mise à jour du pilote"), tr(accueil.ATTENTION_PILOTE),
                                              [tr("Le garder aussi après une mise à jour")]),
        "tests_ventilateurs": lambda: f._confirmer_dialogue(tr(page_ventilateurs.AVANT_TESTS)),
        "a_rouvrir": lambda: f._informer_dialogue(tr("Mise à jour"), tr(versions.A_ROUVRIR)),
        "installation": lambda: _mise_a_jour(f, beta, installation=True),
        "mise_a_jour_ratee": lambda: f._choisir_dialogue(tr("Mise à jour non installée"), tr(versions.MISE_A_JOUR_RATEE),
                                                         [tr("Télécharger avec le navigateur")]),
        "telechargement": lambda: _mise_a_jour(f, beta),
        "occupe": lambda: f._informer_dialogue(tr("Recherche déjà en cours"), tr(verrou.OCCUPE)),
        "sans_carte": lambda: f._informer_dialogue(tr("Attention"), gui.texte_carte_inaccessible("NVML 9")),
        "personnalise": lambda: f._saisir_dialogue(ok, plages),
    }
    for nom, faire in boites.items():
        boite = ouvrir_boite(faire)
        boite.show()
        yield nom, boite
        boite.close()
    f._compter_avant_extinction("")
    yield "extinction", f.boite_extinction
    f.boite_extinction.reject()
    for i, (titre, texte) in enumerate(messages):
        yield f"message_{i}", QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Information, titre, texte)
    f.close()


def _mise_a_jour(f: Any, v: mise_a_jour.Version, installation: bool = False) -> None:
    boite = versions.FenetreMiseAJour(f, v, None)
    boite.barre.setValue(45)
    if installation:
        boite.installation.lancer = lambda action: None
        boite._telechargee(Path())
        boite.annulable = True  # sinon elle refuse de se fermer, et reste ouverte pour les tests suivants
    boite.exec()


def main(sortie: str, *codes: str) -> None:
    Path(sortie).mkdir(parents=True, exist_ok=True)
    for code in codes:
        langue.activer(code)
        application()
        with tempfile.TemporaryDirectory() as d:
            for nom, w in fenetres(Path(d)):
                afficher()
                w.grab().save(str(Path(sortie) / f"{code}_{nom}.png"))


if __name__ == "__main__":
    main(*sys.argv[1:])
