"""Choix de la carte à régler quand le PC en a plusieurs (SPEC.md §16 cas 1).

Les GPU intégrés ne sont jamais réglés. S'il y a plusieurs cartes dédiées, l'utilisateur doit en
choisir une : rien n'est choisi à sa place, et les autres ne sont jamais modifiées.
"""

from __future__ import annotations

from ..langue import trt
from ..modeles import InfoGPU


class ChoixImpossible(Exception):
    def __init__(self, message: str = "", plusieurs: bool = False) -> None:
        super().__init__(message)
        self.plusieurs = plusieurs  # plusieurs cartes dédiées ; sinon : aucune, ou pas celle demandée


def choisir_carte(infos: list[InfoGPU], index: int | None) -> int:
    """Index de la carte à régler. `index` : choix de l'utilisateur (None = pas de choix)."""
    dediees = [i for i, x in enumerate(infos) if not x.integree]
    liste = "; ".join(f"{i} : {infos[i].nom}" for i in dediees)
    if not dediees:
        raise ChoixImpossible(trt("Aucune carte graphique dédiée : Gpu-auto-tweak ne règle pas les GPU intégrés."))
    if index is None:
        if len(dediees) > 1:
            raise ChoixImpossible(trt("Plusieurs cartes dédiées ({cartes}) : choisissez celle à régler avec --carte "
                                      "N. Les autres ne seront jamais modifiées.", cartes=liste), plusieurs=True)
        return dediees[0]
    if index not in dediees:
        raise ChoixImpossible(trt("Carte {index} introuvable ou intégrée. Cartes dédiées : {cartes}.", index=index,
                                  cartes=liste))
    return index
