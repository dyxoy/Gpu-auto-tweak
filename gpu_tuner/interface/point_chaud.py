"""Point le plus chaud de la puce graphique : panneau de l'onglet « Options » et remarque de l'accueil sur la pâte thermique.
Lecture : `materiel/point_chaud.py`. À tester sur le PC."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from .. import pate_thermique
from ..langue import a_traduire, tr
from ..materiel.point_chaud import ILLISIBLE, PAWNIO_ABSENT

SANS_PAWNIO = a_traduire(
    "NVIDIA ne donne plus cette température sur les RTX 50. Gpu-auto-tweak la mesure quand même pendant chaque recherche : il "
    "installe pour cela PawnIO, un petit pilote gratuit qui lit la température, puis le retire tout seul à la fin ou à la "
    "pause. Vous n'avez rien à faire.")
PAS_LUE = a_traduire("La carte n'a pas donné cette température. Le reste du logiciel marche normalement.")


class PanneauPointChaud(QFrame):
    """``f`` : la fenêtre d'accueil. Caché si la carte n'est pas concernée ou ne répond pas."""

    def __init__(self, f: Any) -> None:
        from .accueil import _label

        super().__init__()
        self.f = f
        self.setObjectName("panneau")
        c = QVBoxLayout(self)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(10)
        c.addWidget(_label(tr("Point le plus chaud de la carte"), "effet"))
        self.etat = _label("", "discret")
        c.addWidget(self.etat)
        self.hide()

    def afficher(self) -> None:
        lu: list[Any] = []
        self.f._avec_pilote(lambda p: (lu.append((p.capacites(), p.capteurs(0.0))), (True, ""))[1])
        cap, e = lu[0] if lu else (None, None)
        if cap is None:
            self.hide()
        else:
            self.montrer(cap.point_chaud_empeche or (ILLISIBLE if cap.temp_point_chaud_lisible else ""), e.temp_point_chaud)

    def montrer(self, empeche: str, temp: float | None) -> None:
        texte = ""
        if temp is None and empeche == PAWNIO_ABSENT:
            texte = tr(SANS_PAWNIO)
        elif temp is not None:
            texte = tr("En ce moment : {temp} °C. Une remarque s'affiche s'il dépasse de plus de 30 °C la température de la "
                       "carte.", temp=round(temp))
        elif empeche == ILLISIBLE:
            texte = tr(PAS_LUE)
        self.etat.setText(texte)
        self.setVisible(bool(texte))


class RemarquePate(QFrame):
    """En haut de l'accueil, jusqu'à « J'ai compris »."""

    def __init__(self, f: Any) -> None:
        from .accueil import _bouton, _label

        super().__init__()
        self.f = f
        self.setObjectName("panneau")
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 10, 16, 10)
        h.setSpacing(16)
        self.texte = _label("", "alerte")
        h.addWidget(self.texte, 1)
        self.b_compris = _bouton(tr("J'ai compris"))
        self.b_compris.clicked.connect(self.compris)
        h.addWidget(self.b_compris)
        self.hide()

    def afficher(self, carte: str) -> None:
        texte = pate_thermique.notee(self.f.dossier, carte)
        self.texte.setText(texte)
        self.setVisible(bool(texte))

    def compris(self) -> None:
        pate_thermique.oublier(self.f.dossier)
        self.hide()
