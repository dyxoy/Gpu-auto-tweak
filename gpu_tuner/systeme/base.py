"""Interface avec Windows : journal d'événements, activité, veille, secteur, conflits.

Partie A : version simulée seulement. La version Windows (partie B) lira le journal
Système (`Display` 4101, `nvlddmkm`, `amdkmdag`/`amdwddmg`, `WHEA-Logger` 17/18/19/47,
`Kernel-Power` 41), `GetLastInputInfo`, les compteurs « GPU Engine », etc.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..langue import a_traduire, tr

# Sources et identifiants qui signalent une instabilité (SPEC.md §10.2).
EVENEMENTS_INSTABLES = {
    ("Display", 4101): a_traduire("réinitialisation du pilote graphique ({source})"),
    ("nvlddmkm", None): a_traduire("erreur du pilote de la carte ({source})"),
    ("amdkmdag", None): a_traduire("erreur du pilote de la carte ({source})"),
    ("amdwddmg", None): a_traduire("erreur du pilote de la carte ({source})"),
    **{("Microsoft-Windows-WHEA-Logger", n): a_traduire("erreur matérielle {source} (peut venir d'autre chose que le "
                                                        "GPU)")
       for n in (17, 18, 19, 47)},
    ("Microsoft-Windows-Kernel-Power", 41): a_traduire("redémarrage inattendu ({source})"),
}
NOMS_SOURCES = {"Microsoft-Windows-WHEA-Logger": "WHEA", "Microsoft-Windows-Kernel-Power": "Kernel-Power"}


def motif_evenement(source: str, id_: int) -> str | None:
    texte = EVENEMENTS_INSTABLES.get((source, id_)) or EVENEMENTS_INSTABLES.get((source, None))
    return tr(texte, source=f"{NOMS_SOURCES.get(source, source)} {id_}") if texte else None


@dataclass
class EtatPoste:
    administrateur: bool = True
    sur_secteur: bool = True
    portable: bool = False
    bureau_a_distance: bool = False
    redemarrage_en_attente: bool = False
    logiciels_en_conflit: tuple[str, ...] = ()
    # Accès à distance qui utilise la carte elle-même (Parsec : encodage vidéo + écran virtuel). Ce n'est pas
    # une session de bureau à distance Windows : la carte de rendu est la bonne, donc pas de refus. Mais sur le
    # PC de l'utilisateur, les 3 plantages du pilote (nvlddmkm 153) ont eu lieu pendant Parsec (SPEC §9.5).
    acces_a_distance: tuple[str, ...] = ()
    dernier_arret_anormal: bool = False


class Systeme(ABC):
    navigateurs_permis = False  # case « navigateur pendant une recherche » : en ouvrir un ne dérange pas un test
    compter_puce_integree = False  # case de l'onglet « Options » : ce qui tourne sur la puce du processeur gêne aussi

    @abstractmethod
    def etat(self) -> EtatPoste: ...

    @abstractmethod
    def evenements_depuis(self, t: float) -> list[tuple[str, int]]: ...

    @abstractmethod
    def activite_utilisateur_depuis(self, t: float) -> bool: ...

    def entree_clavier_souris_depuis(self, t: float) -> bool:
        """Quelqu'un est-il devant le PC ? Ne suffit jamais à annuler un essai : explique une fenêtre de test fermée."""
        return False

    @abstractmethod
    def autre_processus_gpu_depuis(self, t: float) -> bool: ...

    def jeu_sur_puce_integree_depuis(self, t: float) -> bool:
        """Le jeu de test a-t-il travaillé sur la puce graphique du processeur ? Il n'a alors pas éprouvé la carte."""
        return False

    def sur_batterie(self) -> bool:
        """Portable débranché (ou onduleur pendant une coupure). Appelée chaque seconde : doit répondre tout de suite."""
        return False

    def au_repos(self, secondes: float) -> None:  # noqa: B027 - facultatif
        """La carte vient de passer ce temps sans rien faire. Seule la simulation en a besoin, pour la faire refroidir."""

    @abstractmethod
    def empecher_veille(self, actif: bool) -> None: ...
