"""Remarque sur la pâte thermique (demande de l'utilisateur, 01/01/2027) : le point le plus chaud de la puce dépasse de
plus de 30 °C la température de la carte, en charge. Elle reste à l'accueil jusqu'à « J'ai compris », ou jusqu'à une
recherche où l'écart est redevenu normal. Elle ne change rien aux tests."""

from __future__ import annotations

import statistics
from pathlib import Path

from .analyse.criteres import ResultatCharge
from .config import ECART_POINT_CHAUD_C
from .fichiers import ecrire_json, lire_json
from .langue import tr
from .modeles import TypeCharge

FICHIER = "point_chaud.json"


def mesurer(charges: list[ResultatCharge]) -> tuple[float | None, float | None]:
    """(point chaud, écart avec la température de la carte), à la fin de la charge lourde : la carte a fini de chauffer."""
    paires = [(e.temp_point_chaud, e.temp_point_chaud - e.temp_gpu)
              for c in charges if c.charge == TypeCharge.LOURDE for e in c.echantillons[-max(1, len(c.echantillons) // 3):]
              if e.temp_point_chaud is not None and e.temp_gpu is not None]
    if not paires:
        return None, None
    return tuple(round(statistics.median(x), 1) for x in zip(*paires, strict=True))  # type: ignore[return-value]


def remarque(chaud: float, ecart: float) -> str:
    """« » : rien à signaler."""
    if ecart <= ECART_POINT_CHAUD_C:
        return ""
    return tr("Le point le plus chaud de la puce graphique atteint {chaud} °C, soit {ecart} °C de plus que la température de "
              "la carte. Un écart de plus de 30 °C est élevé : la pâte thermique est peut-être usée ou mal étalée. Si la "
              "carte n'est plus sous garantie, cela vaut le coup de la faire changer. Encore sous garantie : contactez "
              "d'abord le vendeur, car ouvrir la carte peut l'annuler.", chaud=f"{chaud:.0f}", ecart=f"{ecart:.0f}")


def noter(dossier: Path, carte: str, chaud: float, ecart: float) -> None:
    """Garde la mesure pour l'accueil, ou efface l'ancienne si l'écart est normal."""
    if remarque(chaud, ecart):
        ecrire_json(dossier / FICHIER, {"carte": carte, "chaud": chaud, "ecart": ecart})
    else:
        oublier(dossier)


def oublier(dossier: Path) -> None:
    (dossier / FICHIER).unlink(missing_ok=True)


def notee(dossier: Path, carte: str) -> str:
    """La remarque à montrer pour cette carte (« » : aucune, ou c'était une autre carte)."""
    d = lire_json(dossier / FICHIER) or {}
    chaud, ecart = d.get("chaud"), d.get("ecart")
    if d.get("carte") != carte or type(chaud) not in (int, float) or type(ecart) not in (int, float):
        return ""
    return remarque(chaud, ecart)
