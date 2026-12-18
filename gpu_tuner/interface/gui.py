"""Interface graphique (PySide6) : 3 modes, progression en direct, arrêt d'urgence, transparence.

- Mode développement : GPU simulé (« mode démonstration »), le vrai matériel n'est pas proposé.
- Version publiée (EDITION_PUBLIEE) : écran de confirmation clair avant le vrai matériel ;
  la simulation reste disponible comme mode démonstration.
- Le tableau montre pour chaque réglage : valeur d'ORIGINE, valeur DEMANDÉE, valeur RÉELLEMENT APPLIQUÉE
  (relue dans le pilote). Chaque écriture est ajoutée au journal affiché.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import EDITION_PUBLIEE
from ..config import Options, Temperatures
from ..materiel.simulation import SCENARIOS, creer_scenario
from ..modeles import LIBELLES, Duree, Mode
from ..rapport.rapport import ecrire as ecrire_rapport
from ..simulation import rechercher_en_simulation

DESCRIPTIONS = {
    Mode.OC: "Performances maximales. Fréquences GPU et VRAM augmentées, tension jamais abaissée ni dépassée.",
    Mode.OC_UV: "Au moins les performances d'origine, avec moins de watts et de chaleur.",
    Mode.UV: "Mêmes performances (perte max réglable) avec la tension la plus basse possible.",
}
AVANT_DE_COMMENCER = (
    "Pendant la recherche, n'utilisez pas le PC : cela fausse les mesures, et un plantage pourrait vous faire "
    "perdre votre travail.\n\n• Enregistrez vos fichiers ouverts.\n• Fermez les autres applications.\n"
    "• La mise en veille est bloquée pendant la recherche.\n\nDurée estimée : {duree}.\n\nCommencer ?")
DUREES_ESTIMEES = {Duree.RAPIDE: "1 h 30 à 2 h 30", Duree.NORMALE: "3 à 5 h", Duree.APPROFONDIE: "7 à 12 h"}


class Travailleur(QObject):
    evenement = Signal(str, object)
    termine = Signal(object)

    def __init__(self, scenario: str, graine: int, options: Options, dossier: Path, ralentir_s: float = 0.0) -> None:
        super().__init__()
        self.scenario, self.graine, self.options, self.dossier = scenario, graine, options, dossier
        self.ralentir_s = ralentir_s
        self.session: Any = None
        self.carte: Any = None

    def executer(self) -> None:
        self.carte = creer_scenario(self.scenario, self.graine)

        def battement() -> None:
            if self.ralentir_s:
                time.sleep(self.ralentir_s)

        try:
            res, _ = rechercher_en_simulation(self.carte, self.dossier, self.options,
                                              observateur=lambda e, d: self.evenement.emit(e, d),
                                              battement=battement, sur_session=self._noter)
            ecrire_rapport(res, self.dossier)
        except Exception as e:  # noqa: BLE001 - l'interface ne doit jamais rester bloquée
            from ..moteur import ResultatRecherche
            res = ResultatRecherche(statut="arret", motif=f"Erreur interne : {e}")
        self.termine.emit(res)

    def _noter(self, session: Any) -> None:
        self.session = session

    def pause(self) -> None:
        if self.session is not None:
            self.session.pause_demandee = True

    def urgence(self) -> None:
        if self.session is not None:
            self.session.arret_urgence = True


class FenetrePrincipale(QMainWindow):
    def __init__(self, dossier: Path | None = None, confirmer: Any = None, ralentir_s: float = 0.0) -> None:
        super().__init__()
        self.setWindowTitle("gpu-tuner — meilleur réglage validé")
        self.dossier = dossier or Path(tempfile.mkdtemp(prefix="gpu-tuner-demo-"))
        self.confirmer = confirmer or self._confirmer_dialogue
        self.ralentir_s = ralentir_s
        self.fil: QThread | None = None
        self.travailleur: Travailleur | None = None
        self.resultat: Any = None
        self.origine: dict[str, int] = {}
        self._construire()

    # ------------------------------------------------------------------ construction
    def _construire(self) -> None:
        central = QWidget()
        v = QVBoxLayout(central)
        bandeau = QLabel("MODE DÉMONSTRATION — carte graphique simulée, aucun matériel n'est touché"
                         if not EDITION_PUBLIEE else "Carte graphique réelle")
        bandeau.setStyleSheet("background:#fff3cd;padding:6px;border-radius:4px;")
        v.addWidget(bandeau)

        g_mode = QGroupBox("1. Choisissez un mode")
        lm = QVBoxLayout(g_mode)
        self.groupe_modes = QButtonGroup(self)
        self.boutons_mode: dict[Mode, QRadioButton] = {}
        for m in Mode:
            b = QRadioButton(f"{m.libelle} — {DESCRIPTIONS[m]}")
            self.groupe_modes.addButton(b)
            self.boutons_mode[m] = b
            lm.addWidget(b)
        self.boutons_mode[Mode.OC_UV].setChecked(True)
        v.addWidget(g_mode)

        g_opt = QGroupBox("2. Réglages (facultatif)")
        f = QFormLayout(g_opt)
        self.duree = QComboBox()
        for d in Duree:
            self.duree.addItem(d.value.capitalize(), d)
        self.duree.setCurrentIndex(1)
        self.temp_max = QDoubleSpinBox()
        self.temp_max.setRange(60, 95)
        self.temp_max.setValue(Temperatures().gpu)
        self.temp_max.setSuffix(" °C")
        self.perte = QDoubleSpinBox()
        self.perte.setRange(0.5, 10)
        self.perte.setValue(2.0)
        self.perte.setSuffix(" %")
        self.puissance = QSpinBox()
        self.puissance.setRange(0, 30)
        self.puissance.setSuffix(" % (0 = limite d'origine)")
        self.vram = QCheckBox("Optimiser aussi la VRAM (mode 2)")
        self.scenario = QComboBox()
        for s in sorted(SCENARIOS):
            self.scenario.addItem(s)
        self.graine = QSpinBox()
        self.graine.setRange(1, 10_000)
        f.addRow("Durée", self.duree)
        f.addRow("Température GPU max", self.temp_max)
        f.addRow("Perte de performance max (mode 3)", self.perte)
        f.addRow("Augmenter la limite de puissance", self.puissance)
        f.addRow("", self.vram)
        f.addRow("Carte simulée", self.scenario)
        f.addRow("Numéro de la carte simulée", self.graine)
        v.addWidget(g_opt)

        h = QHBoxLayout()
        self.b_demarrer = QPushButton("Démarrer")
        self.b_pause = QPushButton("Pause (reprendre plus tard)")
        self.b_urgence = QPushButton("ARRÊT D'URGENCE")
        self.b_urgence.setStyleSheet("background:#c62828;color:white;font-weight:bold;padding:8px;")
        self.b_pause.setEnabled(False)
        self.b_urgence.setEnabled(False)
        self.b_demarrer.clicked.connect(self.demarrer)
        self.b_pause.clicked.connect(self.pause)
        self.b_urgence.clicked.connect(self.urgence)
        for b in (self.b_demarrer, self.b_pause, self.b_urgence):
            h.addWidget(b)
        v.addLayout(h)

        self.etape = QLabel("Prêt.")
        self.etape.setFont(QFont(self.etape.font().family(), weight=QFont.Weight.Bold))
        self.progression = QProgressBar()
        self.progression.setRange(0, 0)
        self.progression.setVisible(False)
        self.dernier = QLabel("")
        self.dernier.setWordWrap(True)
        v.addWidget(self.etape)
        v.addWidget(self.progression)
        v.addWidget(self.dernier)

        self.tableau = QTableWidget(0, 4)
        self.tableau.setHorizontalHeaderLabels(["Réglage", "Origine", "Demandé", "Réellement appliqué (relu)"])
        self.tableau.horizontalHeader().setStretchLastSection(True)
        v.addWidget(QLabel("Valeurs du pilote"))
        v.addWidget(self.tableau)
        self.journal = QListWidget()
        v.addWidget(QLabel("Journal de chaque écriture"))
        v.addWidget(self.journal)
        self.resultat_label = QLabel("")
        self.resultat_label.setWordWrap(True)
        v.addWidget(self.resultat_label)
        self.setCentralWidget(central)
        self.resize(900, 820)

    # ------------------------------------------------------------------ actions
    def mode(self) -> Mode:
        return next(m for m, b in self.boutons_mode.items() if b.isChecked())

    def options(self) -> Options:
        return Options(mode=self.mode(), duree=Duree(self.duree.currentData()),
                       temperatures=Temperatures(gpu=self.temp_max.value()), perte_max=self.perte.value() / 100,
                       autoriser_puissance_pct=self.puissance.value(),
                       vram=True if (self.vram.isChecked() and self.mode() == Mode.OC_UV) else None)

    def _confirmer_dialogue(self, texte: str) -> bool:
        r = QMessageBox.question(self, "Avant de commencer", texte)
        return r == QMessageBox.StandardButton.Yes

    def demarrer(self) -> None:
        opts = self.options()
        if not self.confirmer(AVANT_DE_COMMENCER.format(duree=DUREES_ESTIMEES[opts.duree])):
            return
        self.journal.clear()
        self.tableau.setRowCount(0)
        self.resultat = None
        self.resultat_label.setText("")
        self.travailleur = Travailleur(self.scenario.currentText(), self.graine.value(), opts,
                                       self.dossier / f"recherche-{int(time.time() * 1000)}", self.ralentir_s)
        self.fil = QThread()
        self.travailleur.moveToThread(self.fil)
        self.fil.started.connect(self.travailleur.executer)
        self.travailleur.evenement.connect(self.sur_evenement)
        self.travailleur.termine.connect(self.sur_fin)
        self.travailleur.termine.connect(self.fil.quit)
        self.b_demarrer.setEnabled(False)
        self.b_pause.setEnabled(True)
        self.b_urgence.setEnabled(True)
        self.progression.setVisible(True)
        self.etape.setText("Démarrage…")
        self.fil.start()

    def pause(self) -> None:
        if self.travailleur:
            self.travailleur.pause()
            self.etape.setText("Pause demandée : fin du test en cours, puis retour aux réglages d'origine…")

    def urgence(self) -> None:
        if self.travailleur:
            self.travailleur.urgence()
            self.etape.setText("ARRÊT D'URGENCE : retour immédiat aux réglages d'origine…")

    # ------------------------------------------------------------------ événements du moteur
    def sur_evenement(self, evt: str, d: Any) -> None:
        if evt == "etape":
            self.etape.setText(str(d))
        elif evt == "essai":
            self.dernier.setText(f"Essai n° {d['numero']} ({d['phase']}) en cours…")
        elif evt == "ecriture":
            self._afficher_ecriture(d)
        elif evt == "verdict":
            motif = f" — {d.motifs[0]}" if d.motifs else ""
            self.dernier.setText(f"Essai n° {d.numero} : {d.verdict.value}{motif}")

    def _afficher_ecriture(self, ecr: Any) -> None:
        demande = ecr.demande.en_dict()
        applique = ecr.applique.en_dict() if ecr.applique else {}
        origine = ecr.origine.en_dict()
        self.origine = origine
        self.tableau.setRowCount(len(demande))
        for i, (k, v) in enumerate(demande.items()):
            relu = applique.get(k, "refusé")
            if k in getattr(ecr, "non_relisibles", []):
                relu = f"{relu} (non relisible : vérifié par la fréquence mesurée)"
            for j, val in enumerate((LIBELLES.get(k, k), origine.get(k), v, relu)):
                self.tableau.setItem(i, j, QTableWidgetItem(str(val)))
        etat = "conforme" if ecr.conforme else f"NON CONFORME — origine remise ({ecr.motif})"
        self.journal.addItem(f"Écriture : {', '.join(f'{k}={v}' for k, v in demande.items())} → {etat}")
        self.journal.scrollToBottom()

    def sur_fin(self, res: Any) -> None:
        self.resultat = res
        self.progression.setVisible(False)
        self.b_demarrer.setEnabled(True)
        self.b_pause.setEnabled(False)
        self.b_urgence.setEnabled(False)
        texte = {"valide": "Meilleur réglage validé trouvé.", "aucun": "Aucun réglage meilleur que l'origine.",
                 "arret": "Recherche arrêtée.", "pause": "Recherche en pause (reprise possible).",
                 "pilote_change": "Pilote modifié : nouvelle recherche nécessaire."}.get(res.statut, res.statut)
        if res.final is not None:
            texte += "\nRéglage : " + ", ".join(f"{LIBELLES.get(k, k)} = {v}" for k, v in res.final.en_dict().items())
        if res.motif:
            texte += "\n" + res.motif
        texte += "\nRéglages d'origine remis. Rapport : rapport.html"
        self.etape.setText("Terminé.")
        self.resultat_label.setText(texte)


def ecran_materiel_reel(parent: QWidget | None = None) -> str:
    """Version publiée : écran de confirmation clair avant le vrai matériel. Renvoie 'reel', 'demo' ou 'quitter'."""
    boite = QMessageBox(parent)
    boite.setWindowTitle("gpu-tuner va régler votre carte graphique")
    boite.setText("gpu-tuner va modifier les réglages de votre carte graphique, dans les limites autorisées par "
                  "son pilote. Un réglage instable peut faire planter un jeu, le pilote ou le PC ; les réglages "
                  "d'origine sont alors rétablis. Enregistrez votre travail avant de commencer.")
    reel = boite.addButton("J'ai compris, utiliser ma carte", QMessageBox.ButtonRole.AcceptRole)
    demo = boite.addButton("Mode démonstration (carte simulée)", QMessageBox.ButtonRole.ActionRole)
    boite.addButton("Quitter", QMessageBox.ButtonRole.RejectRole)
    boite.exec()
    if boite.clickedButton() is reel:
        return "reel"
    if boite.clickedButton() is demo:
        return "demo"
    return "quitter"


def main() -> int:
    app = QApplication(sys.argv)
    if EDITION_PUBLIEE:
        choix = ecran_materiel_reel()
        if choix == "quitter":
            return 0
        if choix == "reel":
            QMessageBox.information(None, "gpu-tuner", "Les pilotes réels sont branchés en partie B.")
            return 0
    f = FenetrePrincipale()
    f.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
