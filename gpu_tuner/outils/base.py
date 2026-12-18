"""Interface commune des outils de test (adaptateurs).

Ajouter un outil = écrire une classe qui implémente `OutilDeTest` et l'ajouter au banc :
le moteur n'a pas à changer.

Pendant `executer`, l'outil émet des `Tic` (le moteur relève alors les capteurs et
vérifie la progression), puis un `Fin`. Un outil bloqué cesse de faire avancer la
progression ; le moteur l'arrête (fermeture du générateur).

Partie A : seule la version simulée existe (`outils/simules.py`). Les adaptateurs des
vrais outils (FurMark 2, Cinebench 2026, Blender Benchmark, memtest_vulkan, PresentMon,
benchmarks de jeu) sont écrits en partie B, d'après de vrais fichiers de sortie.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field

from ..modeles import TypeCharge


@dataclass
class Tic:
    dt: float  # secondes écoulées depuis le tic précédent
    progression: float  # 0..1


@dataclass
class Fin:
    code_sortie: int = 0
    plantage: bool = False
    score: float | None = None
    images_par_seconde: float | None = None
    artefacts: int = 0
    erreurs_memoire: int = 0
    message: str = ""


@dataclass
class Contexte:
    pas_echantillon_s: float = 1.0


@dataclass
class DescriptionOutil:
    id: str
    nom: str
    charges: tuple[TypeCharge, ...]
    jeu: bool = False
    infos: dict[str, str] = field(default_factory=dict)


class OutilDeTest(ABC):
    description: DescriptionOutil

    @abstractmethod
    def disponible(self) -> tuple[bool, str]:
        """(disponible, explication si non disponible)."""

    @abstractmethod
    def executer(self, charge: TypeCharge, duree_s: float, contexte: Contexte) -> Iterator[Tic | Fin]:
        """Lance l'outil pour la charge demandée."""


class Banc:
    """Ensemble des outils utilisables, choisis par type de charge."""

    def __init__(self, outils: list[OutilDeTest]) -> None:
        self.outils = outils

    def disponibles(self) -> list[OutilDeTest]:
        return [o for o in self.outils if o.disponible()[0]]

    def pour(self, charge: TypeCharge) -> list[OutilDeTest]:
        return [o for o in self.disponibles() if charge in o.description.charges]

    def manquants(self) -> list[tuple[OutilDeTest, str]]:
        return [(o, o.disponible()[1]) for o in self.outils if not o.disponible()[0]]

    def charges_impossibles(self) -> list[TypeCharge]:
        return [c for c in TypeCharge if not self.pour(c)]
