"""La carte derrière l'écran pour débutants (SPEC.md §15 bis) : simulée (développement) ou vraie (édition publiée).

Les deux offrent la même chose à `accueil.FenetreAccueil` :
- `avec_pilote(action)` : lecture de la carte, application et retour à l'origine (toujours par la garde) ;
- `travailleur(options, reprise)` : la recherche, hors du fil de l'interface (signaux `evenement`, `termine`) ;
- `outils_manquants()` : « » si une recherche peut partir, sinon la raison.

Vraie carte : NVIDIA seulement (AMD en B8). La recherche est celle de la commande `rechercher` sur le vrai
matériel (`interface/materiel.py`) : même moteur, même surveillant, même reprise après un plantage. Les outils
de test ne sont pas encore installés par gpu-tuner (B5) : on reprend les chemins de la dernière recherche lancée
par la partie 6 (`outils_chemins.json`). À tester sur le PC.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from ..config import Options
from ..materiel.simulation import pilote_pour
from .cli import carte_pour
from .gui import Travailleur

SCENARIO_DEMO, GRAINE_DEMO = "nvidia-rtx50", 1


class CarteDemo:
    """Carte simulée : son état est gardé dans le dossier, comme celui d'un vrai pilote."""

    reelle = False

    def __init__(self, dossier: Path, scenario: str = SCENARIO_DEMO, graine: int = GRAINE_DEMO) -> None:
        self.dossier, self.scenario, self.graine = dossier, scenario, graine

    def avec_pilote(self, action: Callable[[Any], Any]) -> Any:
        carte = carte_pour(self.dossier, self.scenario, self.graine)
        try:
            return action(pilote_pour(carte))
        finally:
            carte.sauvegarder()

    def outils_manquants(self) -> str:
        return ""

    def travailleur(self, options: Options, reprise: bool = False) -> Any:
        return Travailleur(self.scenario, self.graine, options, self.dossier, accord_reprise=True, reprise=reprise)


class CarteReelle:
    """La vraie carte NVIDIA, dans le dossier `…\\gpu-tuner\\materiel` (celui des recherches réelles)."""

    reelle = True

    def __init__(self, dossier: Path, materiel: Any = None, sans_surveillant: bool = False) -> None:
        from .materiel import Materiel

        self.dossier = dossier
        self.materiel = materiel or Materiel()
        self.sans_surveillant = sans_surveillant  # tests seulement
        self._pilote: Any = None

    def pilote(self) -> Any:
        if self._pilote is None:
            from ..materiel.nvidia_nvml import PiloteNvml
            from .materiel import choisir_index

            m = self.materiel
            m.ouvrir()
            m.nvml.nvmlInit()
            index = choisir_index(m.nvml, None)
            self._pilote = PiloteNvml(m.nvml, index, tension=m.tension(m.nvml.nvmlDeviceGetCount()))
        return self._pilote

    def avec_pilote(self, action: Callable[[Any], Any]) -> Any:
        return action(self.pilote())

    def outils_manquants(self) -> str:
        from .materiel import lire_chemins_outils

        if lire_chemins_outils(self.dossier) is None:
            return ("Les outils de test (FurMark, Blender Benchmark, memtest_vulkan) ne sont pas encore installés "
                    "par gpu-tuner. En attendant, lancez une fois la recherche par le raccourci « Tests partie 6 » : "
                    "gpu-tuner retiendra où ils sont.")
        return ""

    def travailleur(self, options: Options, reprise: bool = False) -> Any:
        return TravailleurReel(self, options, reprise)


class TravailleurReel(QObject):
    """La recherche sur la vraie carte, hors du fil de l'interface (mêmes signaux que `gui.Travailleur`)."""

    evenement = Signal(str, object)
    termine = Signal(object)

    def __init__(self, carte: CarteReelle, options: Options, reprise: bool) -> None:
        super().__init__()
        self.carte, self.options, self.reprise = carte, options, reprise
        self.session: Any = None

    def executer(self) -> None:
        from ..moteur import ResultatRecherche
        from . import materiel as reel

        m = self.carte.materiel
        m.observateur = lambda e, d: self.evenement.emit(e, d)
        m.sur_session = self._noter
        m.resultat = None
        chemins = reel.lire_chemins_outils(self.carte.dossier) or {}
        a = argparse.Namespace(oui=True, usine=False, carte=None, copie=None, automatique=False,
                               sans_surveillant=self.carte.sans_surveillant, **chemins)
        try:
            code = reel.rechercher(a, self.carte.dossier.parent, self.options, self.reprise, m)
            res = m.resultat or ResultatRecherche(statut="arret", motif=f"La recherche n'a pas pu démarrer "
                                                                         f"(code {code}) : rien n'a été modifié.")
        except Exception as e:  # noqa: BLE001 - l'interface ne doit jamais rester bloquée
            res = ResultatRecherche(statut="arret", motif=f"Erreur interne : {e}", origine_remise=False)
        finally:
            self.carte._pilote = None  # la recherche ferme NVML à la fin : la carte sera rouverte
        self.termine.emit(res)

    def _noter(self, session: Any) -> None:
        self.session = session

    def pause(self) -> None:
        if self.session is not None:
            self.session.pause_demandee = True

    def urgence(self) -> None:
        if self.session is not None:
            self.session.arret_urgence = True
