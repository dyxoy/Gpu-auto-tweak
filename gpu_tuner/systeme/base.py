"""Interface avec Windows : journal d'événements, activité, veille, secteur, conflits.

Partie A : version simulée seulement. La version Windows (partie B) lira le journal
Système (`Display` 4101, `nvlddmkm`, `amdkmdag`/`amdwddmg`, `WHEA-Logger` 17/18/19/47,
`Kernel-Power` 41), `GetLastInputInfo`, les compteurs « GPU Engine », etc.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

# Sources et identifiants qui signalent une instabilité (SPEC.md §10.2).
EVENEMENTS_INSTABLES = {
    ("Display", 4101): "réinitialisation du pilote graphique (Display 4101)",
    ("nvlddmkm", None): "erreur du pilote NVIDIA (nvlddmkm)",
    ("amdkmdag", None): "erreur du pilote AMD (amdkmdag)",
    ("amdwddmg", None): "erreur du pilote AMD (amdwddmg)",
    ("Microsoft-Windows-WHEA-Logger", 17): "erreur matérielle WHEA 17 (peut venir d'autre chose que le GPU)",
    ("Microsoft-Windows-WHEA-Logger", 18): "erreur matérielle WHEA 18 (peut venir d'autre chose que le GPU)",
    ("Microsoft-Windows-WHEA-Logger", 19): "erreur matérielle WHEA 19 (peut venir d'autre chose que le GPU)",
    ("Microsoft-Windows-WHEA-Logger", 47): "erreur matérielle WHEA 47 (peut venir d'autre chose que le GPU)",
    ("Microsoft-Windows-Kernel-Power", 41): "redémarrage inattendu (Kernel-Power 41)",
}


def motif_evenement(source: str, id_: int) -> str | None:
    return EVENEMENTS_INSTABLES.get((source, id_)) or EVENEMENTS_INSTABLES.get((source, None))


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
    @abstractmethod
    def etat(self) -> EtatPoste: ...

    @abstractmethod
    def evenements_depuis(self, t: float) -> list[tuple[str, int]]: ...

    @abstractmethod
    def activite_utilisateur_depuis(self, t: float) -> bool: ...

    @abstractmethod
    def autre_processus_gpu_depuis(self, t: float) -> bool: ...

    @abstractmethod
    def empecher_veille(self, actif: bool) -> None: ...
