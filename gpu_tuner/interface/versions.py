"""Mises à jour dans la fenêtre (SPEC.md §15 bis) : l'onglet « Bêtas » et le téléchargement de l'installateur.

Les bêtas sont les démonstrations publiées sur GitHub (« 0.1.1-demo3 »). Tout le reste (quelle version proposer,
vérification du fichier, lancement) est dans `systeme/mise_a_jour.py`. Sur un vrai Windows : à tester sur le PC.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QFrame, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from .. import langue
from ..langue import a_traduire, tr
from ..systeme import mise_a_jour
from ..systeme.windows import ne_plus_signaler_ouvert, signaler_ouvert

BETA = a_traduire("C'est une bêta, une version d'essai : elle a les dernières nouveautés, mais elle a été moins testée "
                  "et peut avoir des défauts.")
MISE_A_JOUR_DIRECTE = a_traduire(
    "Gpu-auto-tweak la télécharge, se ferme, l'installe, puis se rouvre tout seul, en quelques minutes. Vos résultats, "
    "votre réglage et vos cases cochées sont gardés.")
MISE_A_JOUR_RATEE = a_traduire(
    "La mise à jour n'a pas pu être téléchargée ou lancée : votre version n'a pas changé. Vérifiez votre connexion à "
    "Internet et réessayez, ou téléchargez l'installateur avec votre navigateur.")
EXPLICATION = a_traduire(
    "Une bêta est une version d'essai : elle sort avant les autres, avec les dernières nouveautés, mais elle a été moins "
    "testée et peut avoir des défauts. Quand une version normale plus récente sort, elle vous est proposée aussi.")
SANS_REPONSE = a_traduire("GitHub n'a pas répondu. Vérifiez votre connexion à Internet, puis cherchez de nouveau.")
MONTREES = 5  # les plus récentes suffisent

Telecharger = Callable[[mise_a_jour.Version, mise_a_jour.Progres], Path]


class Installateur:
    """Le vrai : télécharge dans un dossier protégé et lance l'installateur."""

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier

    def telecharger(self, v: mise_a_jour.Version, progres: mise_a_jour.Progres) -> Path:
        return mise_a_jour.telecharger(v, self.dossier, progres)

    def lancer(self, fichier: Path) -> None:
        ne_plus_signaler_ouvert()
        try:
            mise_a_jour.lancer(fichier)
        except BaseException:
            signaler_ouvert()
            raise


def installateur() -> Installateur | None:
    """Au lancement du logiciel installé ; l'installateur de la mise à jour précédente est retiré."""
    dossier = mise_a_jour.dossier_protege()
    mise_a_jour.nettoyer(dossier)
    return Installateur(dossier) if dossier is not None else None


class PageBetas(QWidget):
    """``f`` : la fenêtre d'accueil (versions lues sur GitHub, installation)."""

    def __init__(self, f: Any) -> None:
        from .accueil import _bouton, _label

        super().__init__()
        self.f = f
        self.repondu = True
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 20)
        v.setSpacing(12)
        v.addWidget(_label(tr("Versions bêta"), "question"))
        v.addWidget(_label(tr(EXPLICATION)))
        self.case = QCheckBox(tr("Me prévenir aussi quand une nouvelle bêta sort"))
        self.case.setObjectName("case_demarrage")
        self.case.setChecked(f.betas)
        self.case.toggled.connect(f.choisir_betas)
        v.addWidget(self.case)
        panneau = QFrame()
        panneau.setObjectName("panneau")
        c = QVBoxLayout(panneau)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(12)
        self.etat = _label("", "effet")
        c.addWidget(self.etat)
        self.liste = QVBoxLayout()
        self.liste.setSpacing(10)
        c.addLayout(self.liste)
        self.b_chercher = _bouton(tr("Chercher de nouveau"))
        self.b_chercher.clicked.connect(f.chercher_versions)
        c.addWidget(self.b_chercher, 0, Qt.AlignmentFlag.AlignLeft)
        v.addWidget(panneau)
        v.addWidget(_label(tr("Version installée : {version}", version=f.version_installee), "discret"))
        v.addStretch(1)
        self.boutons: list[Any] = []
        self.afficher()

    def afficher(self, repondu: bool | None = None) -> None:
        """``repondu`` : la réponse de GitHub vient d'arriver (ou non)."""
        if repondu is not None:
            self.repondu = repondu
        while (ancien := self.liste.takeAt(0)) is not None:
            ancien.widget().hide()
            ancien.widget().deleteLater()
        self.boutons = []
        betas = [v for v in self.f.versions or [] if v.beta][:MONTREES]
        self.b_chercher.setEnabled(not self.f.versions_demandees)
        if self.f.versions_demandees:
            self.etat.setText(tr("Recherche des bêtas sur GitHub…"))
        elif not self.repondu or self.f.versions is None:
            self.etat.setText(tr(SANS_REPONSE))
        else:
            self.etat.setText(tr("Bêtas plus récentes que votre version :") if betas
                              else tr("Aucune bêta plus récente que votre version pour le moment."))
        for v in betas:
            self.liste.addWidget(self._ligne(v))

    def _ligne(self, v: mise_a_jour.Version) -> QWidget:
        from .accueil import _bouton, _label

        ligne = QWidget()
        h = QHBoxLayout(ligne)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(18)
        h.addWidget(_label(v.nom, "carte_gpu", retour=False))
        if v.date:
            h.addWidget(_label(langue.date(datetime.fromisoformat(v.date)), "info", retour=False))
        h.addStretch(1)
        b = _bouton(tr("Installer"), "nouvelle_version")
        b.clicked.connect(lambda: self.f.installer_version(v))
        self.boutons.append(b)
        h.addWidget(b)
        return ligne


class _Fil(QObject):
    """Le téléchargement, dans un fil « daemon » : fermer la fenêtre n'attend jamais le réseau."""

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

    def lancer(self, v: mise_a_jour.Version, telecharger: Telecharger) -> None:
        def travail() -> None:
            resultat: Path | Exception
            try:
                resultat = telecharger(v, lambda recu: self.progres(recu, v.taille))
            except Exception as e:  # noqa: BLE001 - dit dans la fenêtre
                resultat = e
            try:
                self.fini.emit(resultat)
            except RuntimeError:  # fenêtre fermée entre-temps
                pass

        threading.Thread(target=travail, daemon=True).start()


class FenetreTelechargement(QDialog):
    def __init__(self, parent: QWidget, v: mise_a_jour.Version) -> None:
        from .accueil import _bouton, _label

        super().__init__(parent)
        self.setWindowTitle(tr("Mise à jour"))
        self.setMinimumWidth(480)
        self.resultat: Path | Exception | None = None
        c = QVBoxLayout(self)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(14)
        c.addWidget(_label(tr("Téléchargement de la version {version}…", version=v.nom)))
        self.barre = QProgressBar()
        self.barre.setRange(0, 100)
        self.barre.setValue(0)
        self.barre.setTextVisible(False)
        c.addWidget(self.barre)
        self.b_annuler = _bouton(tr("Annuler"))
        self.b_annuler.clicked.connect(self.reject)
        c.addWidget(self.b_annuler, 0, Qt.AlignmentFlag.AlignRight)
        self.fil = _Fil()
        self.fil.avance.connect(self.barre.setValue)
        self.fil.fini.connect(self._fini)

    def _fini(self, resultat: Any) -> None:
        if not self.fil.annule:
            self.resultat = resultat
            self.accept()

    def reject(self) -> None:  # « Annuler », Échap ou la croix
        self.fil.annule = True
        super().reject()


def telecharger_version(parent: QWidget, v: mise_a_jour.Version, telecharger: Telecharger) -> Path | None:
    """L'installateur vérifié, ou None si l'utilisateur a annulé. Lève l'erreur du téléchargement."""
    boite = FenetreTelechargement(parent, v)
    boite.fil.lancer(v, telecharger)
    boite.exec()
    boite.deleteLater()
    if isinstance(boite.resultat, Exception):
        raise boite.resultat
    return boite.resultat
