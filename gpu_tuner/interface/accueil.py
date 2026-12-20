"""Écran d'accueil pour débutants (SPEC.md §15 bis).

Trois grands boutons (un par mode) avec une phrase et une durée estimée, « Mes résultats » (appliquer,
réappliquer après une mise à jour du pilote, revenir à l'origine) et un lien « Détails » vers la fenêtre
technique. Pas de jargon ici : « décalage », « plafond », « NVML » restent dans « Détails » et le rapport.

Version de démonstration : carte simulée. Sur le vrai matériel : à tester sur le PC (étape B8 bis).
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QThread, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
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

from .. import EDITION_PUBLIEE, resultats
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

# Thème sombre « gamer » : rouge (mode 1), orange (mode 2), violet (mode 3).
COULEURS = {Mode.OC: ("#ff2e4d", "#ff6a3d"), Mode.OC_UV: ("#ff8a1f", "#ffb347"), Mode.UV: ("#8f45ff", "#c07bff")}
SOUS_TITRES = {Mode.OC: "MODE 1 · OVERCLOCKING", Mode.OC_UV: "MODE 2 · OC + UNDERVOLTING",
               Mode.UV: "MODE 3 · UNDERVOLTING"}


def theme() -> str:
    t = """
    QMainWindow, QWidget#fond { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #0d0816, stop:0.55 #160c26, stop:1 #200b1c); }
    QWidget { color: #ece6ff; font-size: 13px; }
    QLabel#bandeau { background: rgba(255, 138, 31, 0.12); color: #ffb347; border: 1px solid #ff8a1f;
        border-radius: 8px; padding: 6px 10px; }
    QLabel#carte_gpu { font-size: 22px; font-weight: 800; color: #ffffff; letter-spacing: 1px; }
    QLabel#question, QLabel#titre_page { font-size: 18px; font-weight: 700; color: #c07bff; }
    QLabel#discret { color: #9a8fb8; }
    QLabel#alerte { color: #ffb347; }
    QFrame#carte { background: rgba(255, 255, 255, 0.04); border: 2px solid #2c2140; border-radius: 16px; }
    QFrame#barre_bas { background: rgba(0, 0, 0, 0.25); border-top: 1px solid #2c2140; }
    QPushButton { background: #1f1630; border: 1px solid #3a2c55; border-radius: 10px; padding: 8px 16px;
        color: #ece6ff; font-weight: 600; }
    QPushButton:hover { border-color: #c07bff; background: #2a1d42; }
    QPushButton:disabled { color: #5e5478; border-color: #2a2238; background: #16101f; }
    QPushButton#principal { font-size: 15px; font-weight: 800; padding: 12px; border: none;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8f45ff, stop:0.5 #ff2e4d, stop:1 #ff8a1f); }
    QPushButton#principal:disabled { background: #2a2238; color: #5e5478; }
    QPushButton#arret { background: #ff2e4d; border: none; font-weight: 800; color: white; }
    QPushButton#lien { background: transparent; border: none; color: #c07bff; text-decoration: underline; }
    QProgressBar { background: #1f1630; border: none; border-radius: 6px; height: 12px; }
    QProgressBar::chunk { border-radius: 6px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8f45ff, stop:0.5 #ff2e4d, stop:1 #ff8a1f); }
    QToolTip { background: #1f1630; color: #ece6ff; border: 1px solid #8f45ff; }
    """
    for m, (c1, c2) in COULEURS.items():
        t += f"""
    QFrame#carte[mode="{m.value}"] {{ border-color: {c1}; }}
    QLabel#sous_titre[mode="{m.value}"] {{ color: {c2}; font-size: 11px; font-weight: 800; letter-spacing: 2px; }}
    QLabel#titre_mode[mode="{m.value}"] {{ color: {c1}; font-size: 19px; font-weight: 800; }}
    QPushButton#lancer[mode="{m.value}"] {{ border: none; color: white; font-size: 15px; font-weight: 800;
        padding: 12px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c1}, stop:1 {c2}); }}
    QPushButton#lancer[mode="{m.value}"]:hover {{ background: {c2}; }}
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


def _carte_mode(mode: Mode) -> tuple[QFrame, QVBoxLayout]:
    cadre = QFrame()
    cadre.setObjectName("carte")
    cadre.setProperty("mode", mode.value)
    v = QVBoxLayout(cadre)
    v.setContentsMargins(20, 18, 20, 18)
    v.setSpacing(10)
    v.addWidget(_label(SOUS_TITRES[mode], "sous_titre", mode))
    v.addWidget(_label(resultats.TITRES[mode], "titre_mode", mode))
    return cadre, v

Choisir = Callable[[str, str, list[str]], int | None]
Informer = Callable[[str, str], None]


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
        self.dossier.mkdir(parents=True, exist_ok=True)
        self._construire()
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

    # ------------------------------------------------------------------ construction
    def _construire(self) -> None:
        self.setStyleSheet(theme())
        central = QWidget()
        central.setObjectName("fond")
        v = QVBoxLayout(central)
        v.setContentsMargins(28, 18, 28, 0)
        v.setSpacing(14)
        haut = QHBoxLayout()
        self.nom_carte = _label("", "carte_gpu", retour=False)
        haut.addWidget(self.nom_carte)
        haut.addStretch(1)
        if not EDITION_PUBLIEE:
            haut.addWidget(_label("DÉMO · carte simulée, votre vraie carte n'est pas touchée", "bandeau",
                                  retour=False))
        v.addLayout(haut)

        self.pages = QStackedWidget()
        self.page_accueil = self._page_accueil()
        self.page_recherche = self._page_recherche()
        self.page_resultats = QWidget()
        self.page_resultats.setLayout(QVBoxLayout())
        self.page_resultats.layout().setContentsMargins(0, 0, 0, 0)
        for p in (self.page_accueil, self.page_recherche, self.page_resultats):
            self.pages.addWidget(p)
        v.addWidget(self.pages, 1)

        barre = QFrame()
        barre.setObjectName("barre_bas")
        bas = QHBoxLayout(barre)
        bas.setContentsMargins(0, 10, 0, 12)
        self.b_origine = QPushButton("Revenir aux réglages d'origine")
        self.b_origine.clicked.connect(self.revenir_origine)
        self.b_details = QPushButton("Détails")
        self.b_details.setObjectName("lien")
        self.b_details.clicked.connect(self.ouvrir_details)
        bas.addWidget(self.b_origine)
        bas.addStretch(1)
        bas.addWidget(self.b_details)
        v.addWidget(barre)
        self.setCentralWidget(central)
        self.resize(1180, 600)

    def _page_accueil(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        v.addWidget(_label("Que voulez-vous obtenir ?", "question"))
        rangee = QHBoxLayout()
        rangee.setSpacing(18)
        self.boutons_mode: dict[Mode, QPushButton] = {}
        self.durees: dict[Mode, QLabel] = {}
        for m in (Mode.OC, Mode.OC_UV, Mode.UV):
            cadre, c = _carte_mode(m)
            c.addWidget(_label(resultats.EXPLICATIONS[m]))
            c.addStretch(1)
            duree = _label("", "discret")
            b = QPushButton("LANCER")
            b.setObjectName("lancer")
            b.setProperty("mode", m.value)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, mode=m: self.lancer(mode))
            c.addWidget(duree)
            c.addWidget(b)
            self.boutons_mode[m] = b
            self.durees[m] = duree
            rangee.addWidget(cadre, 1)
        v.addLayout(rangee, 1)
        ligne = QHBoxLayout()
        ligne.addWidget(_label(RAPPEL, "discret"), 1)
        self.b_resultats = QPushButton("MES RÉSULTATS")
        self.b_resultats.setObjectName("principal")
        self.b_resultats.setMinimumWidth(260)
        self.b_resultats.clicked.connect(self.afficher_resultats)
        ligne.addSpacing(20)
        ligne.addWidget(self.b_resultats)
        v.addLayout(ligne)
        return page

    def _page_recherche(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        self.titre_recherche = _label("", "titre_page")
        self.etape = QLabel("")
        self.etape.setWordWrap(True)
        self.progression = QProgressBar()
        self.progression.setRange(0, 0)
        self.fin = QLabel("")
        self.fin.setWordWrap(True)
        h = QHBoxLayout()
        self.b_pause = QPushButton("Mettre en pause (reprendre plus tard)")
        self.b_arreter = QPushButton("ARRÊTER")
        self.b_arreter.setObjectName("arret")
        self.b_pause.clicked.connect(self.pause)
        self.b_arreter.clicked.connect(self.arreter)
        h.addWidget(self.b_pause)
        h.addWidget(self.b_arreter)
        self.b_retour = QPushButton("Retour à l'accueil")
        self.b_retour.clicked.connect(self.afficher_accueil)
        self.b_voir = QPushButton("Mes résultats")
        self.b_voir.clicked.connect(self.afficher_resultats)
        for w in (self.titre_recherche, self.etape, self.progression, self.fin):
            v.addWidget(w)
        v.addLayout(h)
        v.addStretch(1)
        v.addWidget(self.b_voir)
        v.addWidget(self.b_retour)
        return page

    # ------------------------------------------------------------------ pages
    def afficher_accueil(self) -> None:
        try:
            carte = self._carte()
            self.nom_carte.setText(carte.nom)
        except SystemExit:
            self.nom_carte.setText("")
        for m, lab in self.durees.items():
            lab.setText("Durée estimée : " + resultats.duree_estimee(m, self.dossier))
        self.b_resultats.setEnabled(bool(resultats.lire(self.dossier)))
        self.pages.setCurrentWidget(self.page_accueil)

    def afficher_resultats(self) -> None:
        lay = self.page_resultats.layout()
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                _vider(item.layout())
        connus = resultats.lire(self.dossier)
        actif = resultats.actif(self.dossier)
        info = self._identifier()
        self.cartes_resultat: dict[Mode, dict[str, QWidget]] = {}
        lay.addWidget(_label("Mes résultats", "titre_page"))
        if not connus:
            lay.addWidget(_label("Aucun résultat pour l'instant : lancez une recherche depuis l'accueil."))
        rangee = QHBoxLayout()
        rangee.setSpacing(18)
        for m in (Mode.OC, Mode.OC_UV, Mode.UV):
            if m in connus:
                rangee.addWidget(self._cadre_resultat(connus[m], m == actif, info), 1)
            else:
                cadre, c = _carte_mode(m)
                c.addWidget(_label("Pas encore cherché.", "discret"))
                c.addStretch(1)
                rangee.addWidget(cadre, 1)
        lay.addLayout(rangee, 1)
        retour = QPushButton("Retour à l'accueil")
        retour.clicked.connect(self.afficher_accueil)
        lay.addWidget(retour)
        self.pages.setCurrentWidget(self.page_resultats)

    def _identifier(self) -> Any:
        res: list[Any] = []
        self._avec_pilote(lambda p: (res.append(p.identifier()), (True, ""))[1])
        return res[0]

    def _cadre_resultat(self, r: resultats.ResultatMode, est_actif: bool, info: Any) -> QWidget:
        cadre, v = _carte_mode(r.mode)
        nom = _label("✔ APPLIQUÉ" if est_actif else "", "alerte")
        nom.setVisible(est_actif)
        gains = _label(r.gains())
        gains.setStyleSheet("font-size: 16px; font-weight: 700; color: #ffffff;")
        quand = _label(f"Testé le {r.date_lisible()}, pilote {r.pilote}", "discret")
        e = resultats.etat(r, info)
        etat = QLabel({resultats.A_JOUR: "",
                       resultats.PILOTE_CHANGE: "Le pilote a été mis à jour depuis ce test.",
                       resultats.AUTRE_CARTE: "Trouvé sur une autre carte graphique : non applicable."}[e])
        etat.setWordWrap(True)
        etat.setObjectName("alerte")
        etat.setVisible(bool(etat.text()))
        h = QVBoxLayout()
        b_appliquer = QPushButton("RÉAPPLIQUER" if est_actif else "APPLIQUER")
        b_appliquer.setObjectName("lancer")
        b_appliquer.setProperty("mode", r.mode.value)
        b_appliquer.setEnabled(e != resultats.AUTRE_CARTE)
        b_appliquer.clicked.connect(lambda _=False, res=r: self.appliquer(res))
        b_ab = QPushButton("Valeurs pour MSI Afterburner")
        b_ab.setEnabled(False)  # unités à vérifier sur le PC avant de les afficher (SPEC.md §15 bis)
        b_ab.setToolTip("Bientôt : les valeurs doivent d'abord être vérifiées sur un vrai PC.")
        b_rapport = QPushButton("Rapport complet")
        chemin = resultats.rapport(self.dossier, r.mode)
        b_rapport.setEnabled(chemin is not None)
        b_rapport.clicked.connect(lambda _=False, c=chemin: QDesktopServices.openUrl(QUrl.fromLocalFile(str(c))))
        for b in (b_appliquer, b_ab, b_rapport):
            h.addWidget(b)
        for w in (nom, gains, quand, etat):
            v.addWidget(w)
        v.addStretch(1)
        v.addLayout(h)
        self.cartes_resultat[r.mode] = {"appliquer": b_appliquer, "afterburner": b_ab, "gains": gains,
                                        "etat": etat}
        return cadre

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
        self.etape.setText("Préparation…")
        self.fin.setText("")
        self.progression.setVisible(True)
        for b in (self.b_pause, self.b_arreter):
            b.setEnabled(True)
        for b in (self.b_retour, self.b_voir, self.b_origine, self.b_details):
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
        self.b_voir.setEnabled(res.statut == "valide")
        if res.statut == "valide":
            r = resultats.lire(self.dossier).get(Mode(res.mode))
            texte = "Terminé ! " + (r.gains() if r else "") + (
                ".\n\nRéglages d'origine remis. Pour utiliser ce résultat : « Mes résultats », puis « Appliquer ».")
        elif res.statut == "pause":
            texte = "Recherche en pause. Relancez le même bouton pour la reprendre."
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
