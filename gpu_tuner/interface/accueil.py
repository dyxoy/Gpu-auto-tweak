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
from PySide6.QtGui import QDesktopServices, QFont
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

Choisir = Callable[[str, str, list[str]], int | None]
Informer = Callable[[str, str], None]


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
        central = QWidget()
        v = QVBoxLayout(central)
        if not EDITION_PUBLIEE:
            bandeau = QLabel("Démonstration : carte graphique simulée, votre vraie carte n'est pas touchée.")
            bandeau.setStyleSheet("background:#fff3cd;padding:6px;border-radius:4px;")
            v.addWidget(bandeau)
        self.nom_carte = QLabel("")
        self.nom_carte.setFont(QFont(self.nom_carte.font().family(), 15, QFont.Weight.Bold))
        self.nom_carte.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.nom_carte)

        self.pages = QStackedWidget()
        self.page_accueil = self._page_accueil()
        self.page_recherche = self._page_recherche()
        self.page_resultats = QWidget()
        self.page_resultats.setLayout(QVBoxLayout())
        for p in (self.page_accueil, self.page_recherche, self.page_resultats):
            self.pages.addWidget(p)
        v.addWidget(self.pages, 1)

        bas = QHBoxLayout()
        self.b_origine = QPushButton("Revenir aux réglages d'origine")
        self.b_origine.clicked.connect(self.revenir_origine)
        self.b_details = QPushButton("Détails")
        self.b_details.setFlat(True)
        self.b_details.clicked.connect(self.ouvrir_details)
        bas.addWidget(self.b_origine)
        bas.addStretch(1)
        bas.addWidget(self.b_details)
        v.addLayout(bas)
        self.setCentralWidget(central)
        self.resize(640, 720)

    def _page_accueil(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.addWidget(QLabel("Que voulez-vous obtenir ?"))
        self.boutons_mode: dict[Mode, QPushButton] = {}
        self.durees: dict[Mode, QLabel] = {}
        for m in (Mode.OC, Mode.OC_UV, Mode.UV):
            cadre = QFrame()
            cadre.setFrameShape(QFrame.Shape.StyledPanel)
            c = QVBoxLayout(cadre)
            b = QPushButton(resultats.TITRES[m])
            b.setMinimumHeight(56)
            b.setFont(QFont(b.font().family(), 13, QFont.Weight.Bold))
            b.clicked.connect(lambda _=False, mode=m: self.lancer(mode))
            explication = QLabel(resultats.EXPLICATIONS[m])
            explication.setWordWrap(True)
            duree = QLabel("")
            duree.setStyleSheet("color:#555;")
            c.addWidget(b)
            c.addWidget(explication)
            c.addWidget(duree)
            self.boutons_mode[m] = b
            self.durees[m] = duree
            v.addWidget(cadre)
        rappel = QLabel(RAPPEL)
        rappel.setWordWrap(True)
        rappel.setStyleSheet("color:#555;")
        v.addWidget(rappel)
        v.addStretch(1)
        self.b_resultats = QPushButton("Mes résultats")
        self.b_resultats.setMinimumHeight(40)
        self.b_resultats.clicked.connect(self.afficher_resultats)
        v.addWidget(self.b_resultats)
        return page

    def _page_recherche(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        self.titre_recherche = QLabel("")
        self.titre_recherche.setFont(QFont(self.titre_recherche.font().family(), 13, QFont.Weight.Bold))
        self.etape = QLabel("")
        self.etape.setWordWrap(True)
        self.progression = QProgressBar()
        self.progression.setRange(0, 0)
        self.fin = QLabel("")
        self.fin.setWordWrap(True)
        h = QHBoxLayout()
        self.b_pause = QPushButton("Mettre en pause (reprendre plus tard)")
        self.b_arreter = QPushButton("ARRÊTER")
        self.b_arreter.setStyleSheet("background:#c62828;color:white;font-weight:bold;padding:8px;")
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
            w = lay.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        connus = resultats.lire(self.dossier)
        actif = resultats.actif(self.dossier)
        info = self._identifier()
        self.cartes_resultat: dict[Mode, dict[str, QWidget]] = {}
        titre = QLabel("Mes résultats")
        titre.setFont(QFont(titre.font().family(), 14, QFont.Weight.Bold))
        lay.addWidget(titre)
        if not connus:
            lay.addWidget(QLabel("Aucun résultat pour l'instant : lancez une recherche depuis l'accueil."))
        for m in (Mode.OC, Mode.OC_UV, Mode.UV):
            if m in connus:
                lay.addWidget(self._cadre_resultat(connus[m], m == actif, info))
        lay.addStretch(1)
        retour = QPushButton("Retour à l'accueil")
        retour.clicked.connect(self.afficher_accueil)
        lay.addWidget(retour)
        self.pages.setCurrentWidget(self.page_resultats)

    def _identifier(self) -> Any:
        res: list[Any] = []
        self._avec_pilote(lambda p: (res.append(p.identifier()), (True, ""))[1])
        return res[0]

    def _cadre_resultat(self, r: resultats.ResultatMode, est_actif: bool, info: Any) -> QWidget:
        cadre = QFrame()
        cadre.setFrameShape(QFrame.Shape.StyledPanel)
        v = QVBoxLayout(cadre)
        nom = QLabel(resultats.TITRES[r.mode] + ("  — appliqué" if est_actif else ""))
        nom.setFont(QFont(nom.font().family(), 12, QFont.Weight.Bold))
        gains = QLabel(r.gains())
        quand = QLabel(f"Testé le {r.date_lisible()}, pilote {r.pilote}")
        quand.setStyleSheet("color:#555;")
        e = resultats.etat(r, info)
        etat = QLabel({resultats.A_JOUR: "",
                       resultats.PILOTE_CHANGE: "Le pilote a été mis à jour depuis ce test.",
                       resultats.AUTRE_CARTE: "Trouvé sur une autre carte graphique : non applicable."}[e])
        etat.setWordWrap(True)
        etat.setStyleSheet("color:#b26a00;")
        etat.setVisible(bool(etat.text()))
        h = QHBoxLayout()
        b_appliquer = QPushButton("Réappliquer" if est_actif else "Appliquer")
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
