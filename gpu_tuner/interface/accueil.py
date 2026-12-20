"""Écran d'accueil pour débutants (SPEC.md §15 bis).

À gauche, les trois objectifs ; à droite, le détail de celui qui est choisi (ce qui change, durée estimée,
bouton de lancement). « Mes résultats » : un tableau, une ligne par mode (appliquer, réappliquer après une
mise à jour du pilote, rapport). « Revenir aux réglages d'origine » et « Détails » (la fenêtre technique)
restent visibles. Pas de jargon ici : « décalage », « plafond », « NVML » restent dans « Détails » et le rapport.

Style : sobre, comme un utilitaire matériel (police Barlow embarquée, aplats, coins presque droits) ; une
couleur par mode : rouge (1), orange (2), violet (3). Sur le vrai matériel : à tester sur le PC (étape B8 bis).
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QThread, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import resultats
from ..config import Options
from ..materiel.simulation import pilote_pour
from ..modeles import Mode
from .cli import carte_pour, dossier_defaut
from .gui import AVANT_DE_COMMENCER, FenetrePrincipale, Travailleur, _Fil

SCENARIO_DEMO, GRAINE_DEMO = "nvidia-rtx50", 1
RAPPEL = ("Pendant la recherche, n'utilisez pas le PC. Il peut redémarrer tout seul si un réglage est trop "
          "poussé : c'est prévu, la recherche reprend seule et les réglages d'origine sont remis.")
ETAPES_SIMPLES = {  # les étapes du moteur, dites simplement
    "Recherche à gros pas puis à pas fins": "Recherche du meilleur réglage…",
    "Marges de sécurité, validation longue et mesure finale": "Vérification longue du réglage trouvé…",
}
REVALIDER, FORCER = 0, 1
MODES = (Mode.OC, Mode.OC_UV, Mode.UV)
NUMEROS = {Mode.OC: "1", Mode.OC_UV: "2", Mode.UV: "3"}
COULEURS = {Mode.OC: "#e03a3a", Mode.OC_UV: "#ee8a1d", Mode.UV: "#9a63db"}
LIGNES_EFFETS = ("Performances", "Chaleur et bruit", "Consommation")
POLICES = Path(__file__).resolve().parents[2] / "donnees" / "polices"
POLICE = "Barlow"

Choisir = Callable[[str, str, list[str]], int | None]
Informer = Callable[[str, str], None]


def charger_polices() -> str:
    """Barlow (licence OFL, donnees/polices) ; à défaut, la police du système."""
    familles: list[str] = []
    for f in sorted(POLICES.glob("*.ttf")):
        i = QFontDatabase.addApplicationFont(str(f))
        if i >= 0:
            familles += QFontDatabase.applicationFontFamilies(i)
    return POLICE if POLICE in familles else "Segoe UI"


def theme(police: str) -> str:
    t = f"""
    QMainWindow, QWidget#fond {{ background: #111113; }}
    QWidget {{ color: #e6e6e8; font-family: "{police}"; font-size: 15px; }}
    QFrame#barre {{ background: #17171a; border-bottom: 1px solid #26262b; }}
    QFrame#barre_bas {{ background: #17171a; border-top: 1px solid #26262b; }}
    QFrame#panneau {{ background: #17171a; border: 1px solid #26262b; border-radius: 3px; }}
    QLabel#carte_gpu {{ font-size: 22px; font-weight: 700; color: #ffffff; }}
    QLabel#info {{ color: #8d8d96; font-size: 14px; }}
    QLabel#section {{ color: #8d8d96; font-size: 13px; font-weight: 600; }}
    QLabel#titre {{ font-size: 28px; font-weight: 700; }}
    QLabel#technique {{ color: #8d8d96; font-size: 14px; }}
    QLabel#effet_nom {{ color: #8d8d96; }}
    QLabel#effet {{ font-weight: 600; color: #ffffff; }}
    QLabel#discret {{ color: #8d8d96; font-size: 14px; }}
    QLabel#alerte {{ color: #ee8a1d; font-size: 14px; }}
    QLabel#entete {{ color: #8d8d96; font-size: 13px; font-weight: 600; padding-bottom: 4px;
        border-bottom: 1px solid #26262b; }}
    QPushButton {{ background: #202024; border: 1px solid #303036; border-radius: 3px; padding: 8px 14px;
        color: #e6e6e8; font-weight: 600; }}
    QPushButton:hover {{ background: #2a2a30; }}
    QPushButton:disabled {{ color: #55555c; background: #18181b; border-color: #232327; }}
    QPushButton#choix {{ text-align: left; padding: 14px 16px; font-size: 17px; font-weight: 600;
        background: transparent; border: 1px solid transparent; color: #b9b9c0; }}
    QPushButton#choix:hover {{ background: #1c1c20; }}
    QPushButton#choix:checked {{ background: #222227; border-color: #303036; color: #ffffff; }}
    QPushButton#lien {{ background: transparent; border: none; color: #b9b9c0; text-decoration: underline; }}
    QPushButton#arret {{ background: #e03a3a; border: none; color: #ffffff; }}
    QProgressBar {{ background: #202024; border: none; border-radius: 2px; max-height: 6px; }}
    QProgressBar::chunk {{ background: #e03a3a; }}
    """
    for m, c in COULEURS.items():
        t += f"""
    QLabel#titre[mode="{m.value}"] {{ color: {c}; }}
    QLabel#numero[mode="{m.value}"] {{ color: {c}; font-size: 17px; font-weight: 700; }}
    QPushButton#lancer[mode="{m.value}"] {{ background: {c}; border: none; color: #ffffff; font-size: 16px;
        font-weight: 700; padding: 12px 28px; }}
    QPushButton#lancer[mode="{m.value}"]:hover {{ background: {c}; border: 1px solid #ffffff; }}
    """
    return t


def _label(texte: str, nom: str = "", mode: Mode | None = None, retour: bool = True) -> QLabel:
    lab = QLabel(texte)
    if nom:
        lab.setObjectName(nom)
    if mode is not None:
        lab.setProperty("mode", mode.value)
    lab.setWordWrap(retour)
    return lab


def _bouton(texte: str, nom: str = "", mode: Mode | None = None) -> QPushButton:
    b = QPushButton(texte)
    if nom:
        b.setObjectName(nom)
    if mode is not None:
        b.setProperty("mode", mode.value)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def _vider(lay: Any) -> None:
    while lay.count():
        item = lay.takeAt(0)
        if item.widget() is not None:
            item.widget().deleteLater()
        elif item.layout() is not None:
            _vider(item.layout())


class FenetreAccueil(QMainWindow):
    def __init__(self, dossier: Path | None = None, confirmer: Callable[[str], bool] | None = None,
                 choisir: Choisir | None = None, informer: Informer | None = None,
                 scenario: str = SCENARIO_DEMO, graine: int = GRAINE_DEMO) -> None:
        super().__init__()
        self.setWindowTitle("gpu-tuner")
        self.dossier = dossier or dossier_defaut() / "demonstration"
        self.confirmer = confirmer or self._confirmer_dialogue
        self.choisir = choisir or self._choisir_dialogue
        self.informer = informer or self._informer_dialogue
        self.scenario, self.graine = scenario, graine
        self.fil: QThread | None = None
        self.travailleur: Travailleur | None = None
        self.resultat: Any = None
        self.mode_en_cours: Mode | None = None
        self.details: FenetrePrincipale | None = None
        self.cartes_resultat: dict[Mode, dict[str, QWidget]] = {}
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.setStyleSheet(theme(charger_polices()))
        self._construire()
        self.choisir_mode(Mode.OC)
        self.afficher_accueil()

    # ------------------------------------------------------------------ matériel (simulé ici)
    def _carte(self) -> Any:
        return carte_pour(self.dossier, self.scenario, self.graine)

    def _avec_pilote(self, action: Callable[[Any], tuple[bool, str]]) -> tuple[bool, str]:
        carte = self._carte()
        try:
            return action(pilote_pour(carte))
        finally:
            carte.sauvegarder()

    def _identifier(self) -> Any:
        res: list[Any] = []
        self._avec_pilote(lambda p: (res.append(p.identifier()), (True, ""))[1])
        return res[0]

    # ------------------------------------------------------------------ construction
    def _construire(self) -> None:
        central = QWidget()
        central.setObjectName("fond")
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        barre = QFrame()
        barre.setObjectName("barre")
        h = QHBoxLayout(barre)
        h.setContentsMargins(24, 14, 24, 14)
        self.nom_carte = _label("", "carte_gpu", retour=False)
        self.info = _label("", "info", retour=False)
        h.addWidget(self.nom_carte)
        h.addSpacing(18)
        h.addWidget(self.info)
        h.addStretch(1)
        self.b_resultats = _bouton("Mes résultats")
        self.b_resultats.clicked.connect(self.afficher_resultats)
        h.addWidget(self.b_resultats)
        v.addWidget(barre)

        self.pages = QStackedWidget()
        self.page_accueil = self._page_accueil()
        self.page_recherche = self._page_recherche()
        self.page_resultats = QWidget()
        lr = QVBoxLayout(self.page_resultats)
        lr.setContentsMargins(24, 20, 24, 20)
        for p in (self.page_accueil, self.page_recherche, self.page_resultats):
            self.pages.addWidget(p)
        v.addWidget(self.pages, 1)

        bas_cadre = QFrame()
        bas_cadre.setObjectName("barre_bas")
        bas = QHBoxLayout(bas_cadre)
        bas.setContentsMargins(24, 10, 24, 10)
        self.b_origine = _bouton("Revenir aux réglages d'origine")
        self.b_origine.clicked.connect(self.revenir_origine)
        self.b_details = _bouton("Détails techniques", "lien")
        self.b_details.clicked.connect(self.ouvrir_details)
        bas.addWidget(self.b_origine)
        bas.addStretch(1)
        bas.addWidget(self.b_details)
        v.addWidget(bas_cadre)
        self.setCentralWidget(central)
        self.resize(1120, 600)

    def _page_accueil(self) -> QWidget:
        page = QWidget()
        h = QHBoxLayout(page)
        h.setContentsMargins(24, 20, 24, 20)
        h.setSpacing(20)

        gauche = QVBoxLayout()
        gauche.setSpacing(6)
        gauche.addWidget(_label("Objectif", "section"))
        self.groupe = QButtonGroup(self)
        self.groupe.setExclusive(True)
        self.boutons_mode: dict[Mode, QPushButton] = {}
        for m in MODES:
            b = _bouton(f"{NUMEROS[m]}   {resultats.TITRES[m]}", "choix")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, mode=m: self.choisir_mode(mode))
            self.groupe.addButton(b)
            self.boutons_mode[m] = b
            gauche.addWidget(b)
        gauche.addStretch(1)
        h.addLayout(gauche, 4)

        self.details_modes = QStackedWidget()
        self.durees: dict[Mode, QLabel] = {}
        self.boutons_lancer: dict[Mode, QPushButton] = {}
        for m in MODES:
            self.details_modes.addWidget(self._detail_mode(m))
        h.addWidget(self.details_modes, 7)
        return page

    def _detail_mode(self, m: Mode) -> QWidget:
        cadre = QFrame()
        cadre.setObjectName("panneau")
        v = QVBoxLayout(cadre)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(12)
        v.addWidget(_label(resultats.TITRES[m], "titre", m))
        v.addWidget(_label(f"Mode {NUMEROS[m]} · {resultats.NOMS_TECHNIQUES[m]}", "technique"))
        v.addWidget(_label(resultats.EXPLICATIONS[m]))
        grille = QGridLayout()
        grille.setHorizontalSpacing(24)
        grille.setVerticalSpacing(6)
        for i, (nom, valeur) in enumerate(zip(LIGNES_EFFETS, resultats.EFFETS[m], strict=True)):
            grille.addWidget(_label(nom, "effet_nom", retour=False), i, 0)
            grille.addWidget(_label(valeur, "effet", retour=False), i, 1)
        grille.setColumnStretch(2, 1)
        v.addSpacing(4)
        v.addLayout(grille)
        v.addStretch(1)
        v.addWidget(_label(RAPPEL, "discret"))
        ligne = QHBoxLayout()
        duree = _label("", "info", retour=False)
        lancer = _bouton("Lancer la recherche", "lancer", m)
        lancer.clicked.connect(lambda _=False, mode=m: self.lancer(mode))
        ligne.addWidget(duree)
        ligne.addStretch(1)
        ligne.addWidget(lancer)
        v.addLayout(ligne)
        self.durees[m] = duree
        self.boutons_lancer[m] = lancer
        return cadre

    def _page_recherche(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(24, 24, 24, 20)
        v.setSpacing(12)
        self.titre_recherche = _label("", "titre")
        self.etape = _label("")
        self.progression = QProgressBar()
        self.progression.setRange(0, 0)
        self.progression.setTextVisible(False)
        self.fin = _label("")
        h = QHBoxLayout()
        self.b_pause = _bouton("Mettre en pause (reprendre plus tard)")
        self.b_arreter = _bouton("Arrêter", "arret")
        self.b_pause.clicked.connect(self.pause)
        self.b_arreter.clicked.connect(self.arreter)
        h.addWidget(self.b_pause)
        h.addWidget(self.b_arreter)
        h.addStretch(1)
        self.b_retour = _bouton("Retour à l'accueil")
        self.b_retour.clicked.connect(self.afficher_accueil)
        self.b_voir = _bouton("Mes résultats")
        self.b_voir.clicked.connect(self.afficher_resultats)
        h.addWidget(self.b_voir)
        h.addWidget(self.b_retour)
        for w in (self.titre_recherche, self.etape, self.progression, self.fin):
            v.addWidget(w)
        v.addStretch(1)
        v.addLayout(h)
        return page

    # ------------------------------------------------------------------ pages
    def choisir_mode(self, m: Mode) -> None:
        self.boutons_mode[m].setChecked(True)
        self.details_modes.setCurrentIndex(MODES.index(m))
        self.progression.setStyleSheet(f"QProgressBar::chunk {{ background: {COULEURS[m]}; }}")

    def _maj_barre(self) -> None:
        try:
            info = self._identifier()
        except SystemExit:
            return
        self.nom_carte.setText(info.nom.replace(" (simulée)", ""))
        actif = resultats.actif(self.dossier)
        etat = f"mode {NUMEROS[actif]} appliqué" if actif else "réglages d'origine"
        self.info.setText(f"Pilote {info.pilote_version}   ·   {etat}")
        self.b_resultats.setEnabled(bool(resultats.lire(self.dossier)))

    def afficher_accueil(self) -> None:
        self._maj_barre()
        for m, lab in self.durees.items():
            lab.setText("Durée estimée : " + resultats.duree_estimee(m, self.dossier))
        self.pages.setCurrentWidget(self.page_accueil)

    def afficher_resultats(self) -> None:
        lay = self.page_resultats.layout()
        _vider(lay)
        self._maj_barre()
        connus = resultats.lire(self.dossier)
        actif = resultats.actif(self.dossier)
        info = self._identifier()
        self.cartes_resultat = {}
        lay.addWidget(_label("Mes résultats", "titre"))
        grille = QGridLayout()
        grille.setHorizontalSpacing(22)
        grille.setVerticalSpacing(14)
        for j, t in enumerate(("Objectif", "Résultat", "Testé le", "")):
            grille.addWidget(_label(t, "entete", retour=False), 0, j)
        for i, m in enumerate(MODES, start=1):
            nom = QHBoxLayout()
            nom.setSpacing(10)
            nom.addWidget(_label(NUMEROS[m], "numero", m, retour=False))
            nom.addWidget(_label(resultats.TITRES[m], retour=False))
            nom.addStretch(1)
            grille.addLayout(nom, i, 0)
            if m in connus:
                self._ligne_resultat(grille, i, connus[m], m == actif, info)
            else:
                grille.addWidget(_label("Pas encore cherché", "discret", retour=False), i, 1)
        grille.setColumnStretch(1, 1)
        lay.addLayout(grille)
        lay.addStretch(1)
        self.pages.setCurrentWidget(self.page_resultats)
        retour = _bouton("Retour à l'accueil")
        retour.clicked.connect(self.afficher_accueil)
        ligne = QHBoxLayout()
        ligne.addStretch(1)
        ligne.addWidget(retour)
        lay.addLayout(ligne)

    def _ligne_resultat(self, grille: QGridLayout, i: int, r: resultats.ResultatMode, est_actif: bool,
                        info: Any) -> None:
        col = QVBoxLayout()
        gains = _label(r.gains() + ("   (appliqué)" if est_actif else ""), "effet")
        e = resultats.etat(r, info)
        etat = _label({resultats.A_JOUR: "",
                       resultats.PILOTE_CHANGE: "Le pilote a été mis à jour depuis ce test.",
                       resultats.AUTRE_CARTE: "Trouvé sur une autre carte graphique : non applicable."}[e], "alerte")
        etat.setVisible(bool(etat.text()))
        col.addWidget(gains)
        col.addWidget(etat)
        grille.addLayout(col, i, 1)
        grille.addWidget(_label(f"{r.date_lisible()}\npilote {r.pilote}", "discret", retour=False), i, 2)
        h = QHBoxLayout()
        b_appliquer = _bouton("Réappliquer" if est_actif else "Appliquer", "lancer", r.mode)
        b_appliquer.setEnabled(e != resultats.AUTRE_CARTE)
        b_appliquer.clicked.connect(lambda _=False, res=r: self.appliquer(res))
        b_ab = _bouton("Valeurs Afterburner")
        b_ab.setEnabled(False)  # unités à vérifier sur le PC avant de les afficher (SPEC.md §15 bis)
        b_ab.setToolTip("Bientôt : les valeurs doivent d'abord être vérifiées sur un vrai PC.")
        b_rapport = _bouton("Rapport")
        chemin = resultats.rapport(self.dossier, r.mode)
        b_rapport.setEnabled(chemin is not None)
        b_rapport.clicked.connect(lambda _=False, c=chemin: QDesktopServices.openUrl(QUrl.fromLocalFile(str(c))))
        for b in (b_appliquer, b_ab, b_rapport):
            h.addWidget(b)
        grille.addLayout(h, i, 3)
        self.cartes_resultat[r.mode] = {"appliquer": b_appliquer, "afterburner": b_ab, "gains": gains,
                                        "etat": etat}

    # ------------------------------------------------------------------ actions
    def lancer(self, mode: Mode, reprise: bool = False) -> None:
        if self.fil is not None and self.fil.isRunning():
            return
        duree = resultats.duree_estimee(mode, self.dossier)
        if not self.confirmer(AVANT_DE_COMMENCER.format(duree=duree)):
            return
        if resultats.actif(self.dossier) is not None:  # la recherche part des réglages d'origine
            ok, motif = self._avec_pilote(lambda p: resultats.revenir_origine(p, self.dossier))
            if not ok:
                self.informer("Impossible de commencer", motif)
                return
        self.mode_en_cours, self.resultat = mode, None
        self.titre_recherche.setText(resultats.TITRES[mode])
        self.titre_recherche.setProperty("mode", mode.value)
        self.titre_recherche.style().unpolish(self.titre_recherche)
        self.titre_recherche.style().polish(self.titre_recherche)
        self.choisir_mode(mode)
        self.etape.setText("Préparation…")
        self.fin.setText("")
        self.progression.setVisible(True)
        for b in (self.b_pause, self.b_arreter):
            b.setEnabled(True)
        for b in (self.b_retour, self.b_voir, self.b_origine, self.b_details, self.b_resultats):
            b.setEnabled(False)
        self.pages.setCurrentWidget(self.page_recherche)
        self.travailleur = Travailleur(self.scenario, self.graine, Options(mode=mode), self.dossier,
                                       accord_reprise=True, reprise=reprise)
        self.travailleur.evenement.connect(self._evenement)
        self.travailleur.termine.connect(self._termine)
        self.fil = _Fil(self.travailleur)
        self.fil.start()

    def _evenement(self, type_: str, donnee: Any) -> None:
        if type_ == "etape":
            self.etape.setText(ETAPES_SIMPLES.get(str(donnee), str(donnee)))

    def _termine(self, res: Any) -> None:
        self.resultat = res
        self.progression.setVisible(False)
        for b in (self.b_pause, self.b_arreter):
            b.setEnabled(False)
        for b in (self.b_retour, self.b_origine, self.b_details):
            b.setEnabled(True)
        self._maj_barre()
        self.b_voir.setEnabled(res.statut == "valide")
        if res.statut == "valide":
            r = resultats.lire(self.dossier).get(Mode(res.mode))
            texte = "Terminé ! " + (r.gains() if r else "") + (
                ".\n\nRéglages d'origine remis. Pour utiliser ce résultat : « Mes résultats », puis « Appliquer ».")
        elif res.statut == "pause":
            texte = "Recherche en pause. Relancez le même mode pour la reprendre."
        elif res.statut == "aucun":
            texte = "Aucun réglage meilleur que celui d'origine n'a été trouvé. " + res.motif
        else:
            texte = "Recherche arrêtée. " + res.motif
        if not res.origine_remise:
            texte += "\n\nLes réglages d'origine n'ont PAS pu être vérifiés : redémarrez le PC."
        self.etape.setText("")
        self.fin.setText(texte)

    def pause(self) -> None:
        if self.travailleur is not None:
            self.travailleur.pause()
            self.etape.setText("Pause demandée : fin de l'essai en cours…")

    def arreter(self) -> None:
        if self.travailleur is not None:
            self.travailleur.urgence()
            self.etape.setText("Arrêt : remise des réglages d'origine…")

    def appliquer(self, r: resultats.ResultatMode) -> None:
        info = self._identifier()
        forcer = False
        if resultats.etat(r, info) == resultats.PILOTE_CHANGE:
            choix = self.choisir(
                "Le pilote a été mis à jour",
                f"Ce réglage a été testé avec le pilote {r.pilote} ; vous avez maintenant le pilote "
                f"{info.pilote_version}. Un nouveau pilote peut rendre le réglage instable (jeu qui plante, écran "
                "noir).",
                [f"Refaire la recherche (conseillé, {resultats.duree_estimee(r.mode, self.dossier)})",
                 "Réappliquer quand même"])
            if choix == REVALIDER:
                self.lancer(r.mode)
                return
            if choix != FORCER:
                return
            forcer = True
        ok, motif = self._avec_pilote(lambda p: resultats.appliquer(p, self.dossier, r, forcer=forcer))
        if ok:
            motif += (" Il disparaîtra au prochain redémarrage du PC : revenez alors ici et cliquez sur "
                      "« Réappliquer ».")
        self.informer("Appliquer" if ok else "Non appliqué", motif)
        self.afficher_resultats()

    def revenir_origine(self) -> None:
        ok, motif = self._avec_pilote(lambda p: resultats.revenir_origine(p, self.dossier))
        self.informer("Réglages d'origine" if ok else "Attention", motif)
        if self.pages.currentWidget() is self.page_resultats:
            self.afficher_resultats()
        else:
            self._maj_barre()

    def ouvrir_details(self) -> None:
        self.details = FenetrePrincipale(self.dossier)
        self.details.show()

    # ------------------------------------------------------------------ boîtes de dialogue
    def _confirmer_dialogue(self, texte: str) -> bool:
        return QMessageBox.question(self, "Avant de commencer", texte) == QMessageBox.StandardButton.Yes

    def _choisir_dialogue(self, titre: str, texte: str, options: list[str]) -> int | None:
        boite = QMessageBox(self)
        boite.setWindowTitle(titre)
        boite.setText(texte)
        boutons = [boite.addButton(o, QMessageBox.ButtonRole.ActionRole) for o in options]
        boite.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        boite.exec()
        return next((i for i, b in enumerate(boutons) if boite.clickedButton() is b), None)

    def _informer_dialogue(self, titre: str, texte: str) -> None:
        QMessageBox.information(self, titre, texte)

    def closeEvent(self, ev: Any) -> None:  # noqa: N802 - nom imposé par Qt
        if self.fil is not None and self.fil.isRunning():
            if self.travailleur is not None:
                self.travailleur.urgence()
            self.fil.wait(30_000)
        super().closeEvent(ev)


if __name__ == "__main__":  # pragma: no cover - lancement manuel
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    f = FenetreAccueil()
    f.show()
    sys.exit(app.exec())
