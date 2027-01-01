"""Onglet « Ventilateurs » (SPEC.md §12 bis) : le niveau de silence, ou sa propre courbe à la souris.

Rien n'est appliqué sans « Appliquer ». Les trois niveaux viennent de tests faits sur CETTE carte
(`optimiser_ventilateurs`) : sans eux, ils ne sont pas proposés. Sur le vrai matériel : à tester sur le PC.
"""

from __future__ import annotations

import contextlib
import time
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from .. import pate_thermique
from ..langue import a_traduire, liste, pourcent, suite, tr
from ..securite.garde import VITESSE_MIN
from ..ventilation import (
    ARRET_C,
    AUTOMATIQUE,
    CHOIX,
    DEPART_MANUEL,
    EQUILIBRE,
    FRAIS,
    MANUELLE,
    NIVEAUX,
    PLEIN_C,
    SILENCIEUX,
    TEMPERATURES,
    Choix,
    Courbe,
    Mesures,
    courbe_manuelle,
    lire_choix,
    lire_mesures,
)

NOMS = {AUTOMATIQUE: a_traduire("Automatique"), SILENCIEUX: a_traduire("Silencieux"),
        EQUILIBRE: a_traduire("Équilibré"), FRAIS: a_traduire("Frais"), MANUELLE: a_traduire("Ma courbe")}
AIDES = {AUTOMATIQUE: a_traduire("La carte décide toute seule."),
         MANUELLE: a_traduire("Déplacez les points à la souris. Elle n'est pas testée : si la carte chauffe plus, elle "
                              "peut ralentir un peu.")}
REGLES = a_traduire("Sous 60 °C, les ventilateurs sont coupés, si la carte sait le faire. À partir de 90 °C, ils sont "
                    "toujours à 100 %.")
REGLES_AMD = a_traduire("À froid, les ventilateurs sont coupés, si la carte sait le faire. À 90 °C, ils sont toujours à "
                        "100 %. Le pilote AMD suit lui-même cette courbe, même après un redémarrage. Il peut accélérer "
                        "un peu plus tôt.")
SANS_COURBE = a_traduire("Choisissez « Ma courbe » pour dessiner la vôtre, ou lancez les tests pour avoir les trois "
                         "préréglages de votre carte.")
AVANT_TESTS = a_traduire(
    "Gpu-auto-tweak va essayer plusieurs vitesses de ventilateurs pendant que la carte travaille à 80 % de sa limite de "
    "puissance, comme dans un jeu lourd, pour trouver les plus silencieuses qui ne font rien perdre en performances."
    "\n\n• Durée : environ 1 h 30.\n• Fermez vos jeux et n'utilisez pas le PC pendant les tests.\n• Le réglage de la "
    "carte est remis à la fin : appliquez d'abord celui que vous utilisez.\n• Vous pouvez arrêter à tout moment.\n\nCommencer ?")
TITRE_TESTS = a_traduire("Préréglages des ventilateurs")
RELEVE_MS = 2_000
RELEVES_TROP_CHAUDS = 5
DEMARRAGE_S = 12.0  # le programme qui suit la courbe met quelques secondes à démarrer


class EditeurCourbe(QWidget):
    """La courbe : température en bas, vitesse à gauche. Points déplaçables à la souris ou au clavier."""

    modifiee = Signal()
    T_MIN, T_MAX = 50, 95

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(420, 270)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)  # un graphique se lit pareil dans toutes les langues
        self.courbe: Courbe | None = None
        self.modifiable = False
        self.mini = VITESSE_MIN
        self.coupe = True  # la carte sait couper ses ventilateurs (ou on ne le sait pas encore)
        self.actuel: tuple[float, int] | None = None  # (température, vitesse) lues sur la carte
        self.choisi = 0  # point pris à la souris ou au clavier
        self._prise = False

    def montrer(self, courbe: Courbe | None, modifiable: bool) -> None:
        self.courbe, self.modifiable = courbe, modifiable
        self._prise = False
        self.update()

    # ------------------------------------------------------------------ mesures
    def _zone(self) -> QRectF:
        return QRectF(58, 16, self.width() - 78, self.height() - 52)

    def _ecran(self, t: float, v: float) -> QPointF:
        z = self._zone()
        return QPointF(z.left() + (t - self.T_MIN) / (self.T_MAX - self.T_MIN) * z.width(),
                       z.bottom() - v / 100 * z.height())

    def _vitesse(self, y: float) -> int:
        z = self._zone()
        return round((z.bottom() - y) / z.height() * 100)

    def vitesses(self) -> list[int]:
        assert self.courbe is not None
        return [self.courbe.vitesse(t) for t in TEMPERATURES]

    def deplacer(self, i: int, vitesse: int) -> None:
        """Le point ``i`` ; les autres suivent, pour que la vitesse ne baisse jamais quand la température monte."""
        if not self.modifiable or self.courbe is None:
            return
        v = min(100, max(self.mini, vitesse))
        nouvelles = [min(x, v) if n < i else v if n == i else max(x, v) for n, x in enumerate(self.vitesses())]
        courbe = courbe_manuelle([max(self.mini, x) for x in nouvelles])
        if courbe != self.courbe:
            self.courbe = courbe
            self.modifiee.emit()
        self.update()

    # ------------------------------------------------------------------ souris et clavier
    def _proche(self, x: float) -> int:
        return min(range(len(TEMPERATURES)), key=lambda i: abs(self._ecran(TEMPERATURES[i], 0).x() - x))

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802 - nom imposé par Qt
        if self.modifiable and e.button() == Qt.MouseButton.LeftButton:
            self.choisi, self._prise = self._proche(e.position().x()), True
            self.deplacer(self.choisi, self._vitesse(e.position().y()))

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802 - nom imposé par Qt
        if self._prise:
            self.deplacer(self.choisi, self._vitesse(e.position().y()))
        self.setCursor(Qt.CursorShape.SizeVerCursor if self.modifiable else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:  # noqa: N802 - nom imposé par Qt
        self._prise = False

    def keyPressEvent(self, e: QKeyEvent) -> None:  # noqa: N802 - nom imposé par Qt
        touches = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}
        touche = Qt.Key(e.key()) if e.key() in list(touches) else None
        if touche is None or not self.modifiable or self.courbe is None:
            super().keyPressEvent(e)
            return
        cote, haut = touches[touche]
        self.choisi = min(len(TEMPERATURES) - 1, max(0, self.choisi + cote))
        if haut:
            self.deplacer(self.choisi, self.vitesses()[self.choisi] + haut)
        self.update()

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, _: QPaintEvent) -> None:  # noqa: N802 - nom imposé par Qt
        p = QPainter(self)
        p.setLayoutDirection(Qt.LayoutDirection.LeftToRight)  # sinon « C° 60 » en arabe
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        z = self._zone()
        discret, grille = QColor("#9a8fb8"), QColor("#2c2140")
        police = p.font()
        police.setPixelSize(12)
        p.setFont(police)
        for v in (0, 25, 50, 75, 100):
            y = self._ecran(0, v).y()
            p.setPen(QPen(grille, 1))
            p.drawLine(QPointF(z.left(), y), QPointF(z.right(), y))
            p.setPen(discret)
            p.drawText(QRectF(0, y - 9, z.left() - 8, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       pourcent(str(v)))
        for t in (50, *TEMPERATURES, PLEIN_C):
            x = self._ecran(t, 0).x()
            p.drawText(QRectF(x - 30, z.bottom() + 8, 60, 18), Qt.AlignmentFlag.AlignCenter, f"{t} °C")
        if self.courbe is not None:
            self._dessiner_courbe(p, z)
        if self.actuel is not None:
            self._dessiner_actuel(p)
        p.end()

    def _dessiner_courbe(self, p: QPainter, z: QRectF) -> None:
        assert self.courbe is not None
        points = [self._ecran(t, max(v, self.mini)) for t, v in self.courbe.points]
        ligne = QPainterPath(self._ecran(self.T_MIN, 0 if self.coupe else self.mini))
        ligne.lineTo(self._ecran(ARRET_C, 0 if self.coupe else self.mini))
        for q in points:
            ligne.lineTo(q)
        ligne.lineTo(self._ecran(self.T_MAX, 100))
        surface = QPainterPath(ligne)
        surface.lineTo(z.bottomRight())
        surface.lineTo(z.bottomLeft())
        fond = QLinearGradient(z.topLeft(), z.bottomLeft())
        fond.setColorAt(0, QColor(255, 138, 31, 60))
        fond.setColorAt(1, QColor(255, 138, 31, 0))
        p.fillPath(surface, fond)
        p.setPen(QPen(QColor("#ff8a1f"), 2))
        p.drawPath(ligne)
        if self.modifiable:
            montres = list(zip(TEMPERATURES, self.vitesses(), strict=True)) + [(PLEIN_C, 100)]
        else:
            montres = [(t, max(v, self.mini)) for t, v in self.courbe.points]
        for i, (t, v) in enumerate(montres):
            q = self._ecran(t, v)
            pris = self.modifiable and i == self.choisi and self.hasFocus()
            p.setPen(QPen(QColor("#160c26"), 2))  # anneau de la couleur du fond
            p.setBrush(QColor("#ffffff" if pris else "#ff8a1f"))
            p.drawEllipse(q, 7, 7)
            if self.modifiable and t < PLEIN_C:
                p.setPen(QColor("#ece6ff"))
                p.drawText(QRectF(q.x() - 30, q.y() - 27, 60, 18), Qt.AlignmentFlag.AlignCenter, pourcent(str(v)))

    def _dessiner_actuel(self, p: QPainter) -> None:
        assert self.actuel is not None
        t, v = self.actuel
        q = self._ecran(min(self.T_MAX, max(self.T_MIN, t)), min(100, v))
        p.setPen(QPen(QColor("#160c26"), 2))
        p.setBrush(QColor("#7fd8ff"))
        p.drawRect(QRectF(q.x() - 5, q.y() - 5, 10, 10))  # carré : pas seulement une autre couleur


class PageVentilateurs(QWidget):
    """``f`` : la fenêtre d'accueil (carte, boîtes de dialogue, lancement des tests)."""

    def __init__(self, f: Any) -> None:
        from .accueil import _bouton, _label

        super().__init__()
        self.f = f
        self.mesures: Mesures | None = None
        self.reglables = False
        self.suit_une_courbe = False  # AMD : le pilote de la carte la garde, même après un redémarrage
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 16, 24, 16)
        v.setSpacing(12)
        v.addWidget(_label(tr("Ventilateurs : quel niveau de silence voulez-vous ?"), "question"))
        self.etat = _label("", "communaute")
        v.addWidget(self.etat)
        self.point_chaud = _label("", "communaute")
        v.addWidget(self.point_chaud)
        self.pate = _label("", "alerte")
        v.addWidget(self.pate)
        self.trop_chaud = 0  # relevés de suite où l'écart est trop grand
        self.alerte = _label("", "alerte")
        v.addWidget(self.alerte)

        self.panneau = QFrame()
        self.panneau.setObjectName("panneau")
        h = QHBoxLayout(self.panneau)
        h.setContentsMargins(20, 16, 20, 16)
        h.setSpacing(24)
        grille = QGridLayout()
        grille.setVerticalSpacing(4)
        self.groupe = QButtonGroup(self)
        self.boutons: dict[str, QRadioButton] = {}
        self.details: dict[str, Any] = {}
        for i, c in enumerate(CHOIX):
            b = QRadioButton(tr(NOMS[c]))
            b.setObjectName("niveau")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.toggled.connect(lambda oui, choix=c: self._montrer(choix) if oui else None)
            self.groupe.addButton(b)
            self.boutons[c] = b
            self.details[c] = _label(tr(AIDES[c]) if c in AIDES else "", "discret")
            grille.addWidget(b, 2 * i, 0)
            grille.addWidget(self.details[c], 2 * i + 1, 0)
        grille.setRowStretch(2 * len(CHOIX), 1)
        h.addLayout(grille, 2)
        droite = QVBoxLayout()
        self.editeur = EditeurCourbe()
        self.editeur.modifiee.connect(self._courbe_modifiee)
        droite.addWidget(self.editeur, 1)
        self.regles = _label("", "discret")
        droite.addWidget(self.regles)
        h.addLayout(droite, 3)
        v.addWidget(self.panneau, 1)

        self.message = _label("", "effet")
        v.addWidget(self.message)
        self.case = QCheckBox(tr("Remettre cette courbe à chaque démarrage de Windows"))
        self.case.setObjectName("case_demarrage")
        v.addWidget(self.case)
        bas = QHBoxLayout()
        self.b_tests = _bouton(tr("Trouver les meilleurs préréglages"))
        self.b_tests.clicked.connect(self.tester)
        self.b_appliquer = _bouton(tr("Appliquer"), "lancer")
        self.b_appliquer.setProperty("mode", "oc-uv")  # couleur de l'accueil
        self.b_appliquer.clicked.connect(self.appliquer)
        bas.addWidget(self.b_tests)
        bas.addStretch(1)
        bas.addWidget(self.b_appliquer)
        v.addLayout(bas)

        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self._tic)

    # ------------------------------------------------------------------ affichage
    def choix(self) -> str:
        return next((c for c, b in self.boutons.items() if b.isChecked()), AUTOMATIQUE)

    def afficher(self, message: str = "") -> None:
        """À l'ouverture de l'onglet : ce qui est vraiment noté, et la carte en ce moment."""
        note = lire_choix(self.f.dossier)
        carte = self._carte()
        self.mesures = lire_mesures(self.f.dossier, carte)
        if self.f.courbe_manuelle is None:
            self.f.courbe_manuelle = note.manuelle or courbe_manuelle(DEPART_MANUEL)
        for n in NIVEAUX:
            p = self.mesures.prereglages.get(n) if self.mesures else None
            self.boutons[n].setEnabled(p is not None)
            self.details[n].setText(
                tr("Pas encore testé sur votre carte.") if p is None else
                tr("{temp} °C au plus chaud, ventilateurs à {vitesse}", temp=round(p.temperature),
                   vitesse=pourcent(str(p.vitesse))))
        self.case.setChecked(note.au_demarrage)
        self.message.setText(message)
        self.message.setVisible(bool(message))
        self.boutons[note.choix if self.boutons[note.choix].isEnabled() else AUTOMATIQUE].setChecked(True)
        self._montrer(self.choix())
        self._relever()
        self.minuteur.start(RELEVE_MS)

    def _carte(self) -> str:
        """L'identité de la carte, et si ses ventilateurs se règlent (« » : elle ne répond pas)."""
        lu: list[Any] = []
        self.f._avec_pilote(lambda p: (lu.append((
            p.identifier().carte(), p.ventilateurs(), p.points_ventilateurs() if p.suit_une_courbe else None)),
            (True, ""))[1])
        carte, ventilateurs, points = lu[0] if lu else ("", None, None)
        self.reglables = ventilateurs is not None
        if ventilateurs is not None:
            self.editeur.mini = max(ventilateurs.mini, VITESSE_MIN)
            self.suit_une_courbe = points is not None
            self.editeur.coupe = points is None or points.arret is not None
        for w in (self.panneau, self.b_tests, self.b_appliquer):
            w.setVisible(self.reglables)
        self.case.setVisible(self.reglables and not self.suit_une_courbe)
        return carte

    def _montrer(self, choix: str) -> None:
        if choix == MANUELLE:
            self.editeur.montrer(self.f.courbe_manuelle, True)
        elif self.mesures is not None and choix in self.mesures.prereglages:
            self.editeur.montrer(self.mesures.prereglages[choix].courbe, False)
        else:
            self.editeur.montrer(None, False)
        self.regles.setText(tr(SANS_COURBE if choix == AUTOMATIQUE else REGLES_AMD if self.suit_une_courbe else REGLES))
        self.case.setEnabled(choix != AUTOMATIQUE)

    def _courbe_modifiee(self) -> None:
        self.f.courbe_manuelle = self.editeur.courbe

    def _tic(self) -> None:
        if self.isVisible() and not self.f.isMinimized():
            self._relever()

    def _relever(self) -> None:
        lu: list[Any] = []
        ok, motif = self.f._avec_pilote(lambda p: (lu.append(
            (p.capteurs(0.0), p.ventilateurs(), p.lire_reglage().en_dict(), p.identifier().carte())), (True, ""))[1])
        self._dire_point_chaud(lu[0][0] if ok else None, lu[0][3] if ok else "")
        if not ok:
            self.editeur.actuel = None
            self.etat.setText(motif)
            return
        capteurs, v, reglage, _ = lu[0]
        t = capteurs.temp_gpu
        if v is None:
            self.etat.setText(tr("Cette carte ne laisse pas régler ses ventilateurs : elle s'en occupe elle-même."))
            self.alerte.setVisible(False)
            return
        if t is not None and v.vitesse is not None:
            self.editeur.actuel = (t, v.vitesse)
            self.etat.setText(
                tr("En ce moment : {temp} °C, ventilateurs arrêtés", temp=round(t)) if v.vitesse == 0 and not v.tours else
                tr("En ce moment : {temp} °C, ventilateurs à {vitesse}", temp=round(t), vitesse=pourcent(str(v.vitesse)))
                if v.tours is None else
                tr("En ce moment : {temp} °C, ventilateurs à {vitesse} ({tours} tours/min)", temp=round(t),
                   vitesse=pourcent(str(v.vitesse)), tours=v.tours))
        self.editeur.update()
        self._alerter(reglage)

    def _dire_point_chaud(self, e: Any, carte: str) -> None:
        """Le point le plus chaud de la puce, si la carte le donne. Écart trop grand plusieurs relevés de suite : remarque."""
        t, chaud = (e.temp_gpu, e.temp_point_chaud) if e is not None else (None, None)
        lu = t is not None and chaud is not None
        self.point_chaud.setVisible(lu)
        if lu:
            self.point_chaud.setText(tr("Point le plus chaud de la puce : {temp} °C", temp=round(chaud)))
            if not pate_thermique.remarque(chaud, chaud - t):
                self.trop_chaud = 0
            else:
                self.trop_chaud += 1
                if self.trop_chaud >= RELEVES_TROP_CHAUDS:
                    with contextlib.suppress(OSError):
                        pate_thermique.noter(self.f.dossier, carte, chaud, chaud - t)
        texte = pate_thermique.notee(self.f.dossier, carte)
        self.pate.setText(texte)
        self.pate.setVisible(bool(texte))

    def _alerter(self, reglage: dict[str, int]) -> None:
        texte = ""
        if time.monotonic() - self.f.ventilateurs_lances > DEMARRAGE_S:
            texte = self.f.carte.ventilateurs_arretes()
        if not texte and self.mesures and any(reglage.get(k) != x for k, x in self.mesures.reglage.items()):
            texte = tr("Ces préréglages ont été trouvés avec un autre réglage de la carte : refaites les tests.")
        self.alerte.setText(texte)
        self.alerte.setVisible(bool(texte))

    # ------------------------------------------------------------------ actions
    def appliquer(self) -> None:
        choix = self.choix()
        note = lire_choix(self.f.dossier)
        courbe = (self.f.courbe_manuelle if choix == MANUELLE else
                  self.mesures.prereglages[choix].courbe if self.mesures and choix in NIVEAUX else None)
        if choix != AUTOMATIQUE and (conflit := self._autres_logiciels()):
            self.f.informer(tr("Ventilateurs"), conflit)
            return
        nouveau = Choix(choix, courbe, self.f.courbe_manuelle if choix == MANUELLE else note.manuelle,
                        self.case.isChecked() or self.suit_une_courbe, self._carte(),
                        self.mesures.decalage if self.mesures else 0)
        try:
            raison = self.f.carte.choisir_ventilateurs(nouveau)
        except OSError as e:
            from ..moteur import DISQUE_PLEIN

            raison = tr(DISQUE_PLEIN, erreur=e)
        self.f.ventilateurs_lances = time.monotonic()
        self.afficher(raison or (
            tr("La carte s'occupe de nouveau elle-même de ses ventilateurs.") if choix == AUTOMATIQUE else
            tr("C'est fait : les ventilateurs suivent « {nom} », même quand cette fenêtre est fermée.",
               nom=tr(NOMS[choix]))))

    def _autres_logiciels(self) -> str:
        noms = self.f.carte.logiciels_en_conflit()
        return tr("Fermez d'abord ces logiciels, qui règlent aussi les ventilateurs : {noms}.",
                  noms=liste(noms)) if noms else ""

    def tester(self) -> None:
        if conflit := self._autres_logiciels():
            self.f.informer(tr("Ventilateurs"), conflit)
        elif self.f.confirmer(tr(AVANT_TESTS)):
            self.f.lancer_ventilateurs()

    def resultat(self, res: Any) -> str:
        """Fin des tests, dite simplement. ``res`` : les mesures, ou pourquoi il n'y en a pas."""
        if not isinstance(res, Mesures):
            return str(res)
        texte = tr("Préréglages trouvés, sans perte de performances mesurable (moins de 1 %). Choisissez votre niveau de "
                   "silence, puis « Appliquer ».")
        if res.puissance:
            texte = suite(texte, tr("Tests faits à {part} de la limite de puissance de la carte, comme dans un jeu lourd.",
                                    part=pourcent(str(res.puissance))))
        if res.temperature_usine is None or not res.vitesse_usine:
            return texte
        return suite(texte, tr("Pour comparer, la carte toute seule : {temp} °C, ventilateurs à {vitesse}.",
                               temp=round(res.temperature_usine), vitesse=pourcent(str(res.vitesse_usine))))

