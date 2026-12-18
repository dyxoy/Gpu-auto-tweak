"""Outils communs aux stratégies : recherche à gros pas puis dichotomie à pas fins."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ..modeles import Reglage

if TYPE_CHECKING:
    from ..moteur import Session


class Strategie:
    def __init__(self, session: Session) -> None:
        self.s = session
        assert session.origine is not None and session.bornes is not None and session.reference is not None
        self.o: Reglage = session.origine
        self.pl = session.bornes.plages
        self.ref = session.reference
        self.explication = ""  # pourquoi aucun réglage n'a été trouvé, en clair

    # ------------------------------------------------------------------ à spécialiser
    def rechercher(self) -> Reglage | None:
        raise NotImplementedError

    def marges(self, r: Reglage) -> Reglage | None:
        raise NotImplementedError

    def reculer(self, r: Reglage) -> Reglage | None:
        raise NotImplementedError

    def verifier_final(self, r: Reglage) -> Reglage | None:
        return r

    # ------------------------------------------------------------------ recherche 1D
    def stable(self, r: Reglage, phase: str = "gros", **kw: object) -> bool:
        return self.s.essai(r, phase, **kw).stable  # type: ignore[arg-type]

    def chercher_max(self, construire: Callable[[int], Reglage], debut: int, pas_gros: int, pas_fin: int,
                     borne: int, debut_stable: bool = True,
                     test: Callable[[int, str], bool] | None = None) -> int | None:
        """Plus grande valeur stable de la grille debut + k·pas_fin dans [debut, borne].

        Montée par pas_gros jusqu'au premier échec, puis dichotomie à pas_fin.
        Renvoie None si `debut` lui-même n'est pas stable.
        """
        if test is None:
            def test(v: int, phase: str) -> bool:
                return self.stable(construire(v), phase)
        borne = debut + ((borne - debut) // pas_fin) * pas_fin
        if borne < debut:
            return debut if debut_stable or test(debut, "gros") else None
        if not debut_stable and not test(debut, "gros"):
            return None
        bas, haut = debut, None
        v = debut
        while v < borne:
            v = min(v + pas_gros, borne)
            if test(v, "gros"):
                bas = v
            else:
                haut = v
                break
        if haut is None:
            return bas
        while haut - bas > pas_fin:
            milieu = bas + max(1, (haut - bas) // (2 * pas_fin)) * pas_fin
            milieu = self.conseil(construire, bas, haut, pas_fin, milieu)
            if test(milieu, "fin"):
                bas = milieu
            else:
                haut = milieu
        return bas

    def chercher_min(self, construire: Callable[[int], Reglage], debut: int, pas_gros: int, pas_fin: int,
                     borne: int, debut_stable: bool = True) -> int | None:
        """Plus petite valeur stable dans [borne, debut] (ex. tension la plus basse)."""
        r = self.chercher_max(lambda x: construire(-x), -debut, pas_gros, pas_fin, -borne, debut_stable)
        return None if r is None else -r

    # ------------------------------------------------------------------ couche IA facultative
    def conseil(self, construire: Callable[[int], Reglage], bas: int, haut: int, pas: int, defaut: int) -> int:
        """Point de dichotomie proposé par l'IA s'il est valable, sinon le milieu (déterministe)."""
        conseiller = self.s.conseiller
        if conseiller is None:
            return defaut
        try:
            v = conseiller.proposer_valeur(bas=bas, haut=haut, pas=pas,
                                           historique=[e.en_dict() for e in self.s.historique[-20:]])
        except Exception:  # noqa: BLE001 - l'IA ne doit jamais bloquer le moteur
            return defaut
        if type(v) is not int or not (bas < v < haut) or (v - bas) % pas:
            return defaut
        try:
            assert self.s.garde is not None
            self.s.garde.valider(construire(v))
        except Exception:  # noqa: BLE001
            return defaut
        return v


def arrondir_bas(v: float, pas: int) -> int:
    return int(v // pas) * pas
