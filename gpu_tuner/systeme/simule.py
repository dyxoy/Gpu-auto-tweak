"""Système Windows simulé (journal d'événements de la carte simulée, activité injectable)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from ..materiel.simulation.carte import CarteSimulee
from .base import EtatPoste, Systeme


@dataclass
class SystemeSimule(Systeme):
    carte: CarteSimulee
    poste: EtatPoste = field(default_factory=EtatPoste)
    # Nombre de prochains tests perturbés (activité clavier/souris, autre application sur le GPU).
    tests_avec_activite: int = 0
    tests_avec_autre_processus: int = 0
    veille_bloquee: bool = False
    debranche: tuple[float, float] = (float("inf"), float("inf"))  # portable sur batterie entre ces deux instants

    def etat(self) -> EtatPoste:
        return replace(self.poste, portable=True, sur_secteur=False) if self.sur_batterie() else self.poste

    def sur_batterie(self) -> bool:
        return self.debranche[0] <= self.carte.t < self.debranche[1]

    def evenements_depuis(self, t: float) -> list[tuple[str, int]]:
        # Strictement après le début du test : un événement survenu à la fin du test précédent
        # ne doit pas être attribué au suivant.
        return [(e["source"], e["id"]) for e in self.carte.evenements if e["t"] > t]

    def activite_utilisateur_depuis(self, t: float) -> bool:
        if self.tests_avec_activite > 0:
            self.tests_avec_activite -= 1
            return True
        return False

    def autre_processus_gpu_depuis(self, t: float) -> bool:
        if self.tests_avec_autre_processus > 0:
            self.tests_avec_autre_processus -= 1
            return True
        return False

    def au_repos(self, secondes: float) -> None:
        self.carte.t += secondes
        self.carte.thermique(self.carte.point("repos")["p"], secondes)

    def empecher_veille(self, actif: bool) -> None:
        self.veille_bloquee = actif
