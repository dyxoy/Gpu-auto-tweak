"""Onglet « Options » : l'écran où s'affichent les tests (demande de l'utilisateur, 31/12/2026). Un menu qui se déplie sur
place, comme celui du mode 1, avec une case par écran branché."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QCheckBox, QFrame, QVBoxLayout, QWidget

from ..langue import FIN_ISOLE, ISOLE_LATIN, a_traduire, active, tr
from ..outils.reels import meme_carte
from ..systeme import ecrans
from ..systeme.ecrans import Ecran

AUTRE_PUCE = a_traduire(
    "Cet écran est branché sur « {puce} », pas sur la carte à régler : elle peut moins travailler pendant les tests. "
    "Choisissez de préférence un écran branché sur elle.")
REPERE_MS = 2500


def ecran_qt(e: Ecran) -> QScreen | None:
    """Le même écran, vu par Qt : il en connaît le nom (« LG ULTRAGEAR »). Même coin en haut à gauche."""
    return next((q for q in QGuiApplication.screens()
                 if (q.geometry().x(), q.geometry().y()) == (e.zone[0], e.zone[1])), None)


def nom_ecran(e: Ecran) -> str:
    q = ecran_qt(e)
    noms = (q.name(), q.model()) if q is not None else ()
    return next((n for n in noms if n and not n.startswith("\\\\")), "")  # « \\.\DISPLAY1 » ne dit rien à personne


def libelle(numero: int, e: Ecran) -> str:
    gauche, haut, droite, bas = e.zone
    # Isolé : en arabe, « 2560 × 1440 » serait écrit à l'envers.
    details = f"{ISOLE_LATIN}{droite - gauche} × {bas - haut}{FIN_ISOLE}"
    nom = nom_ecran(e)
    return "  ·  ".join([tr("Écran {numero}", numero=numero), *([f"{ISOLE_LATIN}{nom}{FIN_ISOLE}"] if nom else []), details,
                         *([tr("écran principal")] if e.principal else [])])


class PanneauEcrans(QFrame):
    """``f`` : la fenêtre d'accueil. `f.ecrans` lit les écrans branchés (None, ou aucun écran lu : pas de panneau)."""

    def __init__(self, f: Any) -> None:
        from .accueil import _bouton, _label

        super().__init__()
        self.f = f
        self.liste: list[Ecran] = []
        self.cases: list[QCheckBox] = []
        self.setObjectName("panneau")
        c = QVBoxLayout(self)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(10)
        c.addWidget(_label(tr("Écran des tests"), "effet"))
        self.b_ouvrir = _bouton("", "options_mode")
        self.b_ouvrir.setCheckable(True)
        self.b_ouvrir.setChecked(f.ecrans_ouverts)
        self.b_ouvrir.toggled.connect(self.ouvrir)
        c.addWidget(self.b_ouvrir, 0, Qt.AlignmentFlag.AlignLeft)
        self.zone = QFrame()
        self.zone.setObjectName("panneau")
        self.rangees = QVBoxLayout(self.zone)
        self.rangees.setContentsMargins(12, 10, 12, 10)
        self.rangees.setSpacing(8)
        c.addWidget(self.zone)
        self.etat = _label("", "info")
        c.addWidget(self.etat)
        c.addWidget(_label(tr("Les fenêtres des tests s'ouvrent sur l'écran choisi."), "discret"))
        # « Les tests s'afficheront ici », au milieu de l'écran choisi : deux écrans du même modèle ont le même nom.
        self.repere = QWidget(self, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.repere.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.repere.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.repere.setFixedSize(460, 150)
        self.texte_repere = _label("", "repere")
        self.texte_repere.setAlignment(Qt.AlignmentFlag.AlignCenter)
        r = QVBoxLayout(self.repere)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(self.texte_repere)
        self.minuteur = QTimer(self)
        self.minuteur.setSingleShot(True)
        self.minuteur.timeout.connect(self.repere.hide)
        app = QGuiApplication.instance()
        if f.ecrans is not None and isinstance(app, QGuiApplication):  # écran branché ou débranché, menu ouvert
            for signal in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged):
                signal.connect(self.afficher)
        self.afficher()

    def ouvrir(self, ouvert: bool) -> None:
        self.f.ecrans_ouverts = ouvert
        self.afficher()

    def afficher(self, *_: Any) -> None:
        self.liste = self.f.ecrans() if self.f.ecrans is not None else []
        if self.parent() is not None or not self.liste:  # pas encore dans la page : ce serait une fenêtre
            self.setVisible(bool(self.liste))
        if not self.liste:
            return
        voulu = ecrans.voulu(self.f.dossier)
        rang = next((i for i, e in enumerate(self.liste) if e.id == voulu), None)
        noms = [tr("Automatique (Windows choisit)"), *(libelle(i, e) for i, e in enumerate(self.liste, 1))]
        choisi = 0 if rang is None else rang + 1
        fleche = "▾" if self.f.ecrans_ouverts else "◂" if active().droite_a_gauche else "▸"
        self.b_ouvrir.setText(f"{noms[choisi]}  {fleche}")
        for case in self.cases:
            self.rangees.removeWidget(case)
            case.hide()
            case.deleteLater()
        self.cases = []
        for i, nom in enumerate(noms):
            case = QCheckBox(nom)
            case.setObjectName("case_demarrage")
            case.setChecked(i == choisi)
            case.clicked.connect(lambda _=False, i=i: self.choisir(i))
            self.rangees.addWidget(case)
            self.cases.append(case)
        self.zone.setVisible(self.f.ecrans_ouverts)
        self.etat.setText(self._remarque(voulu, None if rang is None else self.liste[rang]))
        self.etat.setVisible(bool(self.etat.text()))

    def _remarque(self, voulu: str, e: Ecran | None) -> str:
        if e is None:
            return tr("L'écran choisi n'est plus branché : pour le moment, Windows choisit.") if voulu else ""
        if e.puce and not meme_carte(e.puce, self.f._identifier().nom):
            return tr(AUTRE_PUCE, puce=e.puce)
        return ""

    def choisir(self, i: int) -> None:
        """Une seule case cochée à la fois ; l'écran choisi se montre."""
        e = self.liste[i - 1] if i else None
        try:
            ecrans.garder(self.f.dossier, e.id if e is not None else "")
        except OSError:  # disque plein : les cases montrent ce qui sera vraiment fait
            e = None
        self.afficher()
        self.cases[min(i, len(self.cases) - 1)].setFocus()  # au clavier : on reste sur la case choisie
        self.montrer(i, e)

    def montrer(self, numero: int, e: Ecran | None) -> None:
        """Le repère, pendant deux secondes."""
        q = ecran_qt(e) if e is not None else None
        if q is None:
            self.repere.hide()
            return
        self.texte_repere.setText(tr("Écran {numero}", numero=numero) + "\n" + tr("Les tests s'afficheront ici."))
        self.repere.move(q.geometry().center() - self.repere.rect().center())
        self.repere.show()
        self.minuteur.start(REPERE_MS)
