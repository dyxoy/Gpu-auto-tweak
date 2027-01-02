"""Courbe des ventilateurs : ce qu'elle demande à chaque température (SPEC.md §12 bis).

Deux règles tiennent toujours, quelle que soit la courbe : sous 60 °C, les ventilateurs sont coupés (carte qui a un mode
0 tour/minute) ; à partir de 90 °C, ils sont à fond. Entre les deux, la courbe ne descend jamais quand la température
monte.

Ici, aucun accès à la carte : la vitesse voulue seulement. `securite/ventilateurs.py` l'applique, par la garde.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any

from .fichiers import ecrire_json, lire_json

ARRET_C = 60  # en dessous : ventilateurs coupés
PLEIN_C = 90  # à partir de là : 100 %
HYSTERESIS_C = 3  # la vitesse ne redescend, et les ventilateurs ne se coupent, que 3 °C plus bas : pas d'à-coups
ARRET_APRES_S = 20.0  # et seulement après 20 s : un écran de chargement ne les coupe pas pour les relancer aussitôt
TEMPERATURES = (60, 65, 70, 75, 80, 85)  # points réglables de la courbe manuelle (90 °C : toujours 100 %)
DEPART_MANUEL = (30, 35, 42, 52, 66, 83)
PLATEAU_C = 3  # préréglages : la vitesse trouvée tient encore quelques degrés plus haut (pièce plus chaude)

AUTOMATIQUE, MANUELLE = "automatique", "manuelle"
SILENCIEUX, EQUILIBRE, FRAIS = "silencieux", "equilibre", "frais"
NIVEAUX = (SILENCIEUX, EQUILIBRE, FRAIS)
CHOIX = (AUTOMATIQUE, *NIVEAUX, MANUELLE)
# Température à ne pas dépasser en charge lourde, pour chaque niveau de silence. 80 °C au plus : une carte
# d'aujourd'hui commence à ralentir toute seule un peu plus haut, et la recherche de réglages s'arrête à 90 °C.
CIBLES_C = {SILENCIEUX: 80.0, EQUILIBRE: 73.0, FRAIS: 66.0}

# AMD : le pilote suit la courbe lui-même, et peut regarder le point le plus chaud de la puce, plus chaud que « la »
# température de la carte. L'écart est mesuré par les tests ; 15 °C au plus : 100 % à 105 °C au plus tard.
DECALAGE_MAX_C = 15

FICHIER = "ventilation.json"  # le choix de l'utilisateur
FICHIER_MESURES = "ventilation_mesures.json"  # les préréglages trouvés sur cette carte


@dataclass(frozen=True)
class Courbe:
    """Points (température °C, vitesse %) ; entre deux points, une droite."""

    points: tuple[tuple[int, int], ...]

    def vitesse(self, t: float) -> int:
        if t >= PLEIN_C:
            return 100
        avant = self.points[0]
        if t <= avant[0]:
            return avant[1]
        for p in self.points[1:]:
            if t <= p[0]:
                part = (t - avant[0]) / (p[0] - avant[0])
                return round(avant[1] + part * (p[1] - avant[1]))
            avant = p
        return 100

    @staticmethod
    def lue(valeur: object) -> Courbe:
        """Relue dans un fichier, ou saisie (ValueError sinon) : de 60 à 90 °C, sans jamais redescendre, 100 % au bout."""
        if not isinstance(valeur, list | tuple) or not 2 <= len(valeur) <= 20:
            raise ValueError("courbe illisible")
        points = []
        for p in valeur:
            if not isinstance(p, list | tuple) or len(p) != 2 or any(type(x) is not int for x in p):
                raise ValueError("courbe illisible")
            points.append((p[0], p[1]))
        temps, vitesses = [p[0] for p in points], [p[1] for p in points]
        if (points[0][0] != ARRET_C or points[-1] != (PLEIN_C, 100) or not 0 <= vitesses[0]
                or any(b <= a for a, b in zip(temps, temps[1:], strict=False))
                or any(b < a for a, b in zip(vitesses, vitesses[1:], strict=False))):
            raise ValueError("courbe impossible")
        return Courbe(tuple(points))

    def en_liste(self) -> list[list[int]]:
        return [list(p) for p in self.points]


def courbe_manuelle(vitesses: Any = DEPART_MANUEL) -> Courbe:
    """Celle de l'éditeur : une vitesse par température de `TEMPERATURES`."""
    return Courbe.lue([*zip(TEMPERATURES, vitesses, strict=True), (PLEIN_C, 100)])


def courbe_pour(temperature: float, vitesse: int, mini: int) -> Courbe:
    """Courbe d'un préréglage : la carte s'arrête d'elle-même de chauffer à (``temperature``, ``vitesse``), le point
    mesuré en charge lourde. En dessous, plus lent ; un plateau de quelques degrés au-dessus, puis 100 % à 90 °C."""
    t = min(max(int(temperature), ARRET_C), PLEIN_C - PLATEAU_C - 1)  # vers le bas : jamais plus lent que mesuré (79,5 °C)
    points = [(ARRET_C, vitesse if t == ARRET_C else mini)]
    if t > ARRET_C:
        points.append((t, vitesse))
    return Courbe.lue([*points, (t + PLATEAU_C, vitesse), (PLEIN_C, 100)])


def points_pour(courbe: Courbe, nombre: int, vitesses: tuple[int, int], temperatures: tuple[int, int],
                decalage: int = 0) -> tuple[tuple[int, int], ...]:
    """La courbe en ``nombre`` points, pour une carte dont le pilote la suit lui-même (AMD). ``decalage`` : ce que lit ce
    pilote en plus de la température de la carte. ValueError : ses limites ne le permettent pas."""
    mini, maxi = temperatures[0] - decalage, min(PLEIN_C, temperatures[1] - decalage)
    debut = max(ARRET_C, mini)
    if nombre < 2 or maxi - debut < nombre - 1:
        raise ValueError("courbe impossible sur cette carte")
    # Ses coudes d'abord ; s'il y a moins de coudes que de points, on coupe les plus longs morceaux en deux.
    milieu = sorted({t for t, _ in courbe.points if debut < t < maxi})
    while len(milieu) < nombre - 2:
        bords = [debut, *milieu, maxi]
        a, b = max(zip(bords, bords[1:], strict=False), key=lambda m: m[1] - m[0])
        milieu = sorted([*milieu, (a + b) // 2])

    def ecart(choisis: tuple[int, ...]) -> float:
        """Entre la courbe voulue et celle passant par ces seuls points."""
        essai = Courbe(tuple((t, courbe.vitesse(t)) for t in (debut, *choisis, maxi)))
        return sum(abs(essai.vitesse(t) - courbe.vitesse(t)) for t in range(debut, maxi))

    choisis = min(combinations(milieu, nombre - 2), key=ecart)
    points = [(t, max(vitesses[0], min(vitesses[1], courbe.vitesse(t)))) for t in (debut, *choisis)]
    return tuple((t + decalage, v) for t, v in [*points, (maxi, vitesses[1])])


@dataclass
class Regulateur:
    """De la température lue à la vitesse voulue. None : laisser la carte faire (ventilateurs coupés si elle sait)."""

    courbe: Courbe
    mini: int = 0  # plus basse vitesse acceptée par la carte
    marche: bool = False
    voulue: int = 0
    _froid_depuis: float | None = field(default=None, repr=False)

    def consigne(self, t: float, maintenant: float) -> int | None:
        if t >= ARRET_C:
            self._froid_depuis = None
            if not self.marche:
                self.marche, self.voulue = True, 0
        elif self.marche:
            if t > ARRET_C - HYSTERESIS_C:
                self._froid_depuis = None
            elif self._froid_depuis is None:
                self._froid_depuis = maintenant
            elif maintenant - self._froid_depuis >= ARRET_APRES_S:
                self.marche, self._froid_depuis = False, None
        if not self.marche:
            return None
        v = max(self.courbe.vitesse(t), min(self.voulue, self.courbe.vitesse(t + HYSTERESIS_C)))
        self.voulue = min(100, max(self.mini, v))
        return self.voulue


# ---------------------------------------------------------------- le choix de l'utilisateur
@dataclass
class Choix:
    """Ce que fait la ventilation en ce moment. ``courbe`` : celle qui est suivie (None en automatique)."""

    choix: str = AUTOMATIQUE
    courbe: Courbe | None = None
    manuelle: Courbe | None = None  # la courbe de l'utilisateur, gardée même quand il choisit autre chose
    au_demarrage: bool = True
    carte: str = ""
    decalage: int = 0  # AMD, voir `points_pour`

    @property
    def actif(self) -> bool:
        return self.choix != AUTOMATIQUE and self.courbe is not None


def lire_choix(dossier: Path) -> Choix:
    """Fichier absent ou abîmé : automatique, la carte s'en occupe."""
    d = lire_json(dossier / FICHIER) or {}

    def courbe(cle: str) -> Courbe | None:
        try:
            return Courbe.lue(d.get(cle))
        except ValueError:
            return None

    c = Choix(manuelle=courbe("manuelle"), au_demarrage=d.get("au_demarrage") is not False,
              carte=str(d.get("carte") or ""), decalage=_decalage(d.get("decalage")))
    suivie = courbe("courbe")
    if d.get("choix") in CHOIX and d["choix"] != AUTOMATIQUE and suivie is not None:
        c.choix, c.courbe = d["choix"], suivie
    return c


def noter_choix(dossier: Path, c: Choix) -> None:
    ecrire_json(dossier / FICHIER, {
        "choix": c.choix, "courbe": c.courbe.en_liste() if c.courbe else None,
        "manuelle": c.manuelle.en_liste() if c.manuelle else None, "au_demarrage": c.au_demarrage, "carte": c.carte,
        **({"decalage": c.decalage} if c.decalage else {})})


def _decalage(x: object) -> int:
    return x if type(x) is int and 0 <= x <= DECALAGE_MAX_C else 0


# ---------------------------------------------------------------- les préréglages mesurés
@dataclass
class Palier:
    """Une vitesse essayée jusqu'à température stable. ``bon`` : stable, pas trop chaud, sans perte de performances."""

    vitesse: int
    temperature: float
    bon: bool
    tours: int | None = None


@dataclass
class Prereglage:
    vitesse: int
    temperature: float
    courbe: Courbe
    tours: int | None = None


def _entre(a: Palier, b: Palier, temperature: float) -> tuple[int, int | None]:
    """Entre deux paliers mesurés : (vitesse arrondie vers le haut, tours) pour tenir cette température."""
    part = (a.temperature - temperature) / (a.temperature - b.temperature)
    vitesse = -int(-(a.vitesse + part * (b.vitesse - a.vitesse)) // 1)
    if a.tours is None or b.tours is None:
        return vitesse, None
    return vitesse, round(a.tours + (vitesse - a.vitesse) / (b.vitesse - a.vitesse) * (b.tours - a.tours))


def prereglages(paliers: list[Palier], mini: int) -> dict[str, Prereglage]:
    """Pour chaque niveau, la vitesse la plus basse qui tient sa température, entre deux vitesses essayées sans perte.
    Aucune n'y arrive : la plus rapide de celles qui ont été essayées."""
    bons = sorted((p for p in paliers if p.bon), key=lambda p: p.vitesse)
    trouves: dict[str, Prereglage] = {}
    for niveau, cible in CIBLES_C.items():
        if not bons:
            break
        vitesse, temperature, tours = bons[-1].vitesse, bons[-1].temperature, bons[-1].tours
        for i, p in enumerate(bons):
            if p.temperature <= cible:
                vitesse, temperature, tours = p.vitesse, p.temperature, p.tours
                if i and bons[i - 1].temperature > cible:
                    vitesse, tours = _entre(bons[i - 1], p, cible)
                    temperature = cible
                break
        trouves[niveau] = Prereglage(vitesse, temperature, courbe_pour(temperature, vitesse, mini), tours)
    return trouves


@dataclass
class Mesures:
    """Résultat des tests, gardé pour changer de niveau sans les refaire."""

    carte: str
    reglage: dict[str, int]  # réglage de la carte pendant les tests
    date: str
    prereglages: dict[str, Prereglage]
    temperature_usine: float | None = None
    vitesse_usine: int | None = None
    tours_usine: int | None = None
    decalage: int = 0  # AMD, voir `points_pour`
    puissance: int | None = None  # % de la limite de puissance pendant les tests ; None : pleine puissance


def noter_mesures(dossier: Path, m: Mesures) -> None:
    ecrire_json(dossier / FICHIER_MESURES, {
        "carte": m.carte, "reglage": m.reglage, "date": m.date,
        "usine": {"temperature": m.temperature_usine, "vitesse": m.vitesse_usine, "tours": m.tours_usine},
        "prereglages": {n: {"vitesse": p.vitesse, "temperature": p.temperature, "tours": p.tours,
                            "courbe": p.courbe.en_liste()} for n, p in m.prereglages.items()},
        **({"decalage": m.decalage} if m.decalage else {}),
        **({"puissance": m.puissance} if m.puissance else {})})


def _nombre(x: object) -> float | None:
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) and 0 <= x < 100_000 else None


def _entier(x: object) -> int | None:
    n = _nombre(x)
    return None if n is None else round(n)


def lire_mesures(dossier: Path, carte: str) -> Mesures | None:
    """Les préréglages de CETTE carte (None : jamais testée, fichier abîmé, ou carte remplacée depuis)."""
    d = lire_json(dossier / FICHIER_MESURES) or {}
    if not carte or d.get("carte") != carte or not isinstance(d.get("prereglages"), dict):
        return None
    trouves = {}
    for n in NIVEAUX:
        p = d["prereglages"].get(n)
        if not isinstance(p, dict):
            continue
        v, t = _entier(p.get("vitesse")), _nombre(p.get("temperature"))
        try:
            courbe = Courbe.lue(p.get("courbe"))
        except ValueError:
            continue
        if v is not None and t is not None:
            trouves[n] = Prereglage(v, t, courbe, _entier(p.get("tours")))
    if not trouves:
        return None
    usine = d.get("usine") if isinstance(d.get("usine"), dict) else {}
    reglage = d.get("reglage") if isinstance(d.get("reglage"), dict) else {}
    return Mesures(carte, reglage, str(d.get("date") or ""), trouves, _nombre(usine.get("temperature")),
                   _entier(usine.get("vitesse")), _entier(usine.get("tours")), _decalage(d.get("decalage")),
                   _entier(d.get("puissance")) or None)
