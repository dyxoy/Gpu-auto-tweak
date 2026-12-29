"""Mises à jour dans la fenêtre (SPEC.md §15 bis) : les bêtas, dans l'onglet « Options », et l'installation sans fermer la fenêtre.

Un clic suffit : ni message d'annonce, ni question, ni installateur à l'écran (demande de l'utilisateur, 29/12/2026).
Les bêtas sont les démonstrations publiées sur GitHub (« 0.1.1-demo3 »). Tout le reste (quelle version proposer,
vérification du fichier, lancement) est dans `systeme/mise_a_jour.py`. Sur un vrai Windows : à tester sur le PC.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QFrame, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from .. import langue
from ..langue import a_traduire, tr
from ..systeme import mise_a_jour

MISE_A_JOUR_RATEE = a_traduire(
    "La mise à jour n'a pas pu être téléchargée ou lancée : votre version n'a pas changé. Vérifiez votre connexion à "
    "Internet et réessayez, ou téléchargez l'installateur avec votre navigateur.")
A_ROUVRIR = a_traduire("La mise à jour est installée. Fermez Gpu-auto-tweak et rouvrez-le pour l'utiliser.")
EXPLICATION = a_traduire(
    "Une bêta est une version d'essai : elle sort avant les autres, avec les dernières nouveautés, mais elle a été moins "
    "testée et peut avoir des défauts. Quand une version normale plus récente sort, elle vous est proposée aussi.")
SANS_REPONSE = a_traduire("GitHub n'a pas répondu. Vérifiez votre connexion à Internet, puis cherchez de nouveau.")
OUVERTURE_MAX_S = 30.0  # la nouvelle version ne dit rien : l'ancienne fenêtre se ferme quand même
TOUR_MS = 200


class Installateur:
    """Le vrai : ``dossier`` reçoit l'installateur, ``donnees`` est celui des résultats."""

    def __init__(self, dossier: Path, donnees: Path) -> None:
        self.dossier, self.donnees = dossier, donnees
        self.occupe = False

    def telecharger(self, v: mise_a_jour.Version, progres: mise_a_jour.Progres) -> Path:
        self.occupe = True  # le ménage n'efface plus rien
        return mise_a_jour.telecharger(v, self.dossier, progres)

    def installer(self, fichier: Path) -> None:
        mise_a_jour.installer(fichier)

    def ouvrir(self) -> Any:
        return mise_a_jour.ouvrir_nouvelle(self.donnees)

    def affichee(self, pid: int) -> bool:
        return mise_a_jour.fenetre_affichee(self.donnees, pid)

    def nettoyer(self) -> None:
        if not self.occupe:
            mise_a_jour.nettoyer(self.dossier)


def installateur(donnees: Path) -> Installateur | None:
    dossier = mise_a_jour.dossier_installe()
    return Installateur(dossier, donnees) if dossier is not None else None


class PanneauBetas(QFrame):
    """Dans l'onglet « Options » (demande de l'utilisateur, 29/12/2026) : une case, et à sa droite, une fois cochée, un seul
    bouton, « Mettre à jour » ou « Rechercher les mises à jour ». ``f`` : la fenêtre d'accueil."""

    def __init__(self, f: Any) -> None:
        from .accueil import _bouton, _label

        super().__init__()
        self.f = f
        self.setObjectName("panneau")
        c = QVBoxLayout(self)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(10)
        c.addWidget(_label(tr("Versions bêta"), "effet"))
        ligne = QHBoxLayout()
        ligne.setSpacing(18)
        self.case = QCheckBox(tr("Je veux les versions bêta"))
        self.case.setObjectName("case_demarrage")
        self.case.clicked.connect(f.choisir_betas)
        ligne.addWidget(self.case)
        ligne.addStretch(1)
        self.b_installer = _bouton(tr("Mettre à jour"), "nouvelle_version")
        self.b_installer.clicked.connect(lambda: f.beta is not None and f.installer_version(f.beta))
        self.b_chercher = _bouton(tr("Rechercher les mises à jour"))
        self.b_chercher.clicked.connect(f.chercher_versions)
        ligne.addWidget(self.b_installer)
        ligne.addWidget(self.b_chercher)
        c.addLayout(ligne)
        self.etat = _label("", "info")
        c.addWidget(self.etat)
        c.addWidget(_label(tr(EXPLICATION), "discret"))
        self.afficher()

    def afficher(self) -> None:
        f, beta = self.f, self.f.beta
        self.case.setChecked(f.betas)
        self.b_installer.setVisible(f.betas and beta is not None)
        self.b_chercher.setVisible(f.betas and beta is None)
        self.b_chercher.setEnabled(not f.versions_demandees)
        self.etat.setVisible(f.betas)
        if beta is not None:
            quand = f"  ·  {langue.date(datetime.fromisoformat(beta.date))}" if beta.date else ""
            self.etat.setText(tr("Nouvelle bêta : {version}", version=beta.nom) + quand)
        elif f.versions_demandees:
            self.etat.setText(tr("Recherche des bêtas sur GitHub…"))
        elif not f.github_a_repondu:
            self.etat.setText(tr(SANS_REPONSE))
        else:
            self.etat.setText(tr("Aucune bêta plus récente que votre version pour le moment."))


class _Fil(QObject):
    """Une étape longue dans un fil « daemon » : fermer la fenêtre n'attend jamais le réseau."""

    avance = Signal(int)
    fini = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.annule = False
        self.pourcent = 0

    def progres(self, recu: int, taille: int) -> bool:
        p = min(100, 100 * recu // taille)
        if p > self.pourcent:
            self.pourcent = p
            self.avance.emit(p)
        return not self.annule

    def lancer(self, action: Callable[[], Any]) -> None:
        def travail() -> None:
            try:
                resultat = action()
            except Exception as e:  # noqa: BLE001 - dit dans la fenêtre
                resultat = e
            try:
                self.fini.emit(resultat)
            except RuntimeError:  # fenêtre fermée entre-temps
                pass

        threading.Thread(target=travail, daemon=True).start()


class Fin(Enum):
    ANNULEE = auto()
    RATEE = auto()  # l'ancienne version est toujours là
    OUVERTE = auto()  # la nouvelle version est affichée
    A_ROUVRIR = auto()  # installée, mais Windows n'a pas voulu l'ouvrir


class FenetreMiseAJour(QDialog):
    """Téléchargement (annulable), installation, ouverture de la nouvelle version ; la fenêtre du logiciel reste
    derrière."""

    def __init__(self, parent: QWidget, v: mise_a_jour.Version, installateur: Any) -> None:
        from .accueil import _bouton, _label

        super().__init__(parent)
        self.v, self.installateur = v, installateur
        self.fin = Fin.ANNULEE
        self.annulable = True
        self.setWindowTitle(tr("Mise à jour"))
        self.setMinimumWidth(480)
        c = QVBoxLayout(self)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(14)
        self.etape = _label(tr("Téléchargement de la version {version}…", version=v.nom))
        c.addWidget(self.etape)
        self.barre = QProgressBar()
        self.barre.setRange(0, 100)
        self.barre.setValue(0)
        self.barre.setTextVisible(False)
        c.addWidget(self.barre)
        self.b_annuler = _bouton(tr("Annuler"))
        self.b_annuler.clicked.connect(self.reject)
        c.addWidget(self.b_annuler, 0, Qt.AlignmentFlag.AlignRight)
        # Un fil par étape : la réponse d'un téléchargement annulé ne se mélange à rien.
        self.telechargement, self.installation = _Fil(), _Fil()
        self.telechargement.avance.connect(self.barre.setValue)
        self.telechargement.fini.connect(self._telechargee)
        self.installation.fini.connect(self._installee)
        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self._attendre_la_nouvelle)

    def commencer(self) -> None:
        fil = self.telechargement
        fil.lancer(lambda: self.installateur.telecharger(self.v, lambda recu: fil.progres(recu, self.v.taille)))

    def _terminer(self, fin: Fin) -> None:
        self.fin = fin
        self.annulable = True
        self.accept()

    def _telechargee(self, resultat: Any) -> None:
        if self.telechargement.annule:
            return
        if isinstance(resultat, Exception):
            self._terminer(Fin.RATEE)
            return
        self.annulable = False  # l'interrompre laisserait un logiciel à moitié installé
        self.b_annuler.hide()
        self.etape.setText(tr("Installation de la version {version}… Gpu-auto-tweak reste ouvert.", version=self.v.nom))
        self.barre.setRange(0, 0)  # durée inconnue
        self.installation.lancer(lambda: self.installateur.installer(resultat))

    def _installee(self, resultat: Any) -> None:
        if isinstance(resultat, Exception):
            self._terminer(Fin.RATEE)
            return
        self.etape.setText(tr("Ouverture de la nouvelle version…"))
        try:
            self.nouvelle = self.installateur.ouvrir()
        except OSError:
            self._terminer(Fin.A_ROUVRIR)
            return
        self.limite = time.monotonic() + OUVERTURE_MAX_S
        self.minuteur.start(TOUR_MS)

    def _attendre_la_nouvelle(self) -> None:
        if self.installateur.affichee(self.nouvelle.pid) or time.monotonic() > self.limite:
            fin = Fin.OUVERTE
        elif self.nouvelle.poll() is not None:  # fermée avant d'avoir montré sa fenêtre
            fin = Fin.A_ROUVRIR
        else:
            return
        self.minuteur.stop()
        self._terminer(fin)

    def reject(self) -> None:  # « Annuler », Échap ou la croix
        if self.annulable:
            self.telechargement.annule = True
            super().reject()


def mettre_a_jour(parent: QWidget, v: mise_a_jour.Version, installateur: Any) -> Fin:
    boite = FenetreMiseAJour(parent, v, installateur)
    boite.commencer()
    boite.exec()
    boite.deleteLater()
    return boite.fin
