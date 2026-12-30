"""Interface commune des pilotes de carte graphique.

Les méthodes d'écriture exigent un jeton délivré par `securite.garde` :
aucun autre module ne peut modifier un réglage.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..modeles import (
    Capacites,
    Echantillon,
    InfoGPU,
    Marque,
    Plage,
    PointsVentilateurs,
    Reglage,
    Ventilateurs,
)


class ErreurPilote(Exception):
    """Le pilote a refusé ou n'a pas pu appliquer une valeur."""

    def __init__(self, parametre: str, message: str) -> None:
        super().__init__(f"{parametre} : {message}")
        self.parametre = parametre


class CapteursMuets(Exception):
    """Les capteurs ne répondent plus."""


class PiloteGPU(ABC):
    marque: Marque

    @abstractmethod
    def identifier(self) -> InfoGPU: ...

    @abstractmethod
    def capacites(self) -> Capacites: ...

    @abstractmethod
    def plages(self) -> dict[str, Plage]: ...

    @abstractmethod
    def lire_reglage(self) -> Reglage:
        """Valeurs relues dans le pilote (celles qu'il ne sait pas relire sont signalées dans capacites())."""

    @abstractmethod
    def capteurs(self, t: float) -> Echantillon: ...

    @abstractmethod
    def version_pilote(self) -> str: ...

    @abstractmethod
    def ecrire_reglage(self, jeton: object, reglage: Reglage) -> None:
        """Applique le réglage. Lève ErreurPilote si le pilote refuse. Réservé à la garde."""

    @abstractmethod
    def restaurer_origine(self, jeton: object, origine: Reglage) -> None:
        """Remet les valeurs d'origine. Réservé à la garde."""

    def ecrire_puissance(self, jeton: object, valeur: int) -> None:
        """La limite de puissance seule, sans toucher au reste du réglage : un plafond de fréquence posé par un autre
        programme n'est pas relisible (NVIDIA). Lève ErreurPilote si le pilote refuse. Réservé à la garde."""
        raise ErreurPilote("limite de puissance", "non réglable sur cette carte")

    # Ventilateurs : facultatif (SPEC.md §12 bis). Une carte qui ne les laisse pas régler les garde pour elle.
    suit_une_courbe = False  # vrai : son pilote suit lui-même une courbe (AMD), aucun programme à laisser tourner

    def ventilateurs(self) -> Ventilateurs | None:
        """Leur état. None : cette carte ne les laisse pas régler."""
        return None

    def ecrire_ventilateurs(self, jeton: object, vitesse: int) -> None:
        """Impose une vitesse à tous les ventilateurs. Réservé à la garde."""
        raise ErreurPilote("ventilateurs", "non réglables sur cette carte")

    def points_ventilateurs(self) -> PointsVentilateurs | None:
        """La courbe suivie en ce moment par le pilote (`suit_une_courbe`)."""
        return None

    def limites_ventilateurs(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """((vitesse min, max), (température min, max)) des points de cette courbe."""
        raise ErreurPilote("ventilateurs", "non réglables sur cette carte")

    def ecrire_courbe(self, jeton: object, courbe: PointsVentilateurs) -> None:
        """Confie une courbe au pilote. Réservé à la garde."""
        raise ErreurPilote("ventilateurs", "non réglables sur cette carte")

    def ventilateurs_automatiques(self, jeton: object) -> None:  # noqa: B027 - facultatif
        """Rend les ventilateurs à la carte. Réservé à la garde."""

    def fermer(self) -> None:  # noqa: B027 - facultatif
        """Rend la connexion avec la carte (rien à rendre par défaut)."""

    def rouvrir(self) -> None:  # noqa: B027 - facultatif
        """Refait la connexion : celle d'avant un plantage du pilote peut ne plus jamais répondre. Lève l'erreur de la
        bibliothèque si la carte ne répond pas encore ; à refaire alors plus tard."""

    def reglage_usine(self) -> Reglage:
        """Réglages d'usine, d'après les valeurs par défaut déclarées par le pilote (SPEC.md §16 cas 14)."""
        return Reglage({k: p.defaut for k, p in self.plages().items()})
