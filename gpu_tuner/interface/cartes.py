"""La carte derrière l'écran pour débutants (SPEC.md §15 bis) : simulée (développement) ou vraie (édition publiée).

Les deux offrent la même chose à `accueil.FenetreAccueil` :
- `avec_pilote(action)` : lecture de la carte, application et retour à l'origine (toujours par la garde) ;
- `travailleur(options, reprise)` : la recherche, hors du fil de l'interface (signaux `evenement`, `termine`) ;
- `outils_manquants()` : « » si une recherche peut partir, sinon la raison.

Vraie carte : NVIDIA seulement (AMD en B8). La recherche est celle de la commande `rechercher` sur le vrai
matériel (`interface/materiel.py`) : même moteur, même surveillant, même reprise après un plantage. Les outils
de test sont trouvés ou installés tout seuls au lancement (`installation/automatique.py`, étape B5), dans le fil
de la recherche : rien à chercher dans le menu Démarrer. À tester sur le PC.
"""

from __future__ import annotations

import argparse
import contextlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from ..config import Options
from ..langue import a_traduire, tr
from ..materiel.choix import ChoixImpossible
from ..materiel.simulation import pilote_pour
from ..systeme import extinction, reprise_auto
from .cli import carte_pour
from .gui import Travailleur

SCENARIO_DEMO, GRAINE_DEMO = "nvidia-rtx50", 1
MUETTE = a_traduire("La carte graphique ne répond pas en ce moment ({erreur}). Attendez une minute, puis réessayez. "
                    "Si cela continue, redémarrez le PC.")


class CarteMuette(Exception):
    """La carte ne répond pas : son pilote redémarre (plantage, mise à jour), ou elle est perdue."""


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

    def identifier(self) -> Any:
        return self.avec_pilote(lambda p: p.identifier())

    def outils_manquants(self) -> str:
        return ""

    def quelqu_un(self) -> bool:
        return False

    def windows_ferme(self, oui: bool) -> None:
        pass  # la démonstration ne reprend pas toute seule

    def travailleur(self, options: Options, reprise: bool = False) -> Any:
        return Travailleur(self.scenario, self.graine, options, self.dossier, accord_reprise=True, reprise=reprise)


class CarteReelle:
    """La vraie carte NVIDIA, dans le dossier `…\\gpu-tuner\\materiel` (celui des recherches réelles)."""

    reelle = True

    def __init__(self, dossier: Path, materiel: Any = None, sans_surveillant: bool = False,
                 outils: Callable[[Path, Callable[[str], None]], dict[str, Path]] | None = None) -> None:
        from ..installation.automatique import preparer
        from .materiel import Materiel

        self.dossier = dossier
        self.materiel = materiel or Materiel()
        self.sans_surveillant = sans_surveillant  # tests seulement
        self.outils = outils or preparer  # trouve ou installe les outils de test (lève OutilsIndisponibles)
        self._pilote: Any = None
        self._info: Any = None

    def muette(self, e: Exception) -> bool:
        return isinstance(e, (getattr(self.materiel.nvml, "NVMLError", ChoixImpossible), ChoixImpossible))

    def identifier(self) -> Any:
        """La carte ; si elle ne répond pas en ce moment, ce qu'on savait d'elle : la fenêtre reste utilisable."""
        try:
            self._info = self.avec_pilote(lambda p: p.identifier())
        except CarteMuette:
            if self._info is None:
                raise
        return self._info

    def pilote(self) -> Any:
        if self._pilote is None:
            from ..materiel.nvidia_nvml import PiloteNvml
            from ..securite.surveillant import ecrire_materiel
            from .materiel import choisir_index

            m = self.materiel
            m.ouvrir()
            m.nvml.nvmlInit()
            try:
                index = choisir_index(m.nvml, None)
                ecrire_materiel(self.dossier, "nvidia", index)  # la tâche de démarrage rouvre cette carte-là
                self._pilote = PiloteNvml(m.nvml, index, tension=m.tension(m.nvml.nvmlDeviceGetCount()))
            finally:  # `PiloteNvml` garde sa propre ouverture (voir `PiloteNvml.fermer`)
                with contextlib.suppress(Exception):
                    m.nvml.nvmlShutdown()
        return self._pilote

    def avec_pilote(self, action: Callable[[Any], Any]) -> Any:
        if self._pilote is not None:
            try:
                self._pilote.identifier()
            except Exception:  # noqa: BLE001 - pilote mis à jour ou redémarré, fenêtre ouverte : NVML est à rouvrir
                self._pilote.fermer()
                self._pilote = None
        try:
            return action(self.pilote())
        except Exception as e:
            if self.muette(e):  # la garde ne laisse rien passer après une écriture : ici, rien n'a été appliqué
                raise CarteMuette(str(e)) from e
            raise

    def outils_manquants(self) -> str:
        return ""  # installés tout seuls au lancement de la recherche (TravailleurReel.executer)

    def quelqu_un(self) -> bool:
        """Clavier ou souris utilisés il y a peu : quelqu'un est devant le PC."""
        m = self.materiel
        return m.systeme is not None and m.systeme.entree_clavier_souris_depuis(
            m.temps.maintenant() - extinction.PRESENCE_S)

    def windows_ferme(self, oui: bool) -> None:
        """Windows s'éteint pendant une recherche : la tâche qui la reprend reste ; retirée si l'arrêt est annulé."""
        from .materiel import desarmer_reprise

        if oui:
            reprise_auto.noter_redemarrage(self.dossier)
        else:
            desarmer_reprise(self.dossier, self.materiel)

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
        self._pause = self._arret = False  # demandés avant que la session existe : gardés pour elle

    def executer(self) -> None:
        from ..installation import reseau
        from ..moteur import ResultatRecherche
        from . import materiel as reel

        m = self.carte.materiel
        m.observateur = lambda e, d: self.evenement.emit(e, d)
        m.sur_session = self._noter
        m.resultat, m.motif = None, ""
        arrete = ResultatRecherche(statut="arret", motif=tr(reel.ARRETE_AVANT))
        reseau.ARRET.clear()
        if self._arret or self._pause:  # demandé juste avant que ce fil démarre
            self.termine.emit(arrete)
            return
        try:
            chemins = self.carte.outils(self.carte.dossier, lambda texte: self.evenement.emit("etape", texte))
        except Exception as e:  # noqa: BLE001 - OutilsIndisponibles, disque plein… : rien n'a été modifié
            self.termine.emit(arrete if self._arret or self._pause
                              else ResultatRecherche(statut="arret", motif=str(e)))
            return
        if self._arret or self._pause:  # demandé pendant l'installation des outils : la carte n'a pas été touchée
            self.termine.emit(arrete)
            return
        a = argparse.Namespace(oui=True, usine=False, carte=None, copie=None, automatique=False,
                               sans_surveillant=self.carte.sans_surveillant, **chemins)
        try:
            code = reel.rechercher(a, self.carte.dossier.parent, self.options, self.reprise, m)
            res = m.resultat or ResultatRecherche(statut="arret", motif=m.motif or (
                tr("La recherche n'a pas pu démarrer (code {code}) : rien n'a été modifié.", code=code)))
        except Exception as e:  # noqa: BLE001 - l'interface ne doit jamais rester bloquée
            avant = self.session is None  # rien n'a encore été écrit : pas de « redémarrez le PC »
            # Recherche déjà finie (ex. disque plein en écrivant le rapport) : c'est son résultat qui compte.
            res = m.resultat or ResultatRecherche(statut="arret", origine_remise=avant, motif=(
                tr(MUETTE, erreur=e) if avant and self.carte.muette(e) else tr("Erreur interne : {erreur}", erreur=e)))
        finally:
            self.carte._pilote = None  # la recherche ferme NVML à la fin : la carte sera rouverte
        self.termine.emit(res)

    def _noter(self, session: Any) -> None:
        self.session = session
        if self._pause:
            session.pause_demandee = True
        if self._arret:
            session.arret_urgence = True

    def pause(self) -> None:
        self._pause = True
        self._transmettre("pause_demandee")

    def urgence(self) -> None:
        self._arret = True
        self._transmettre("arret_urgence")

    def _transmettre(self, demande: str) -> None:
        from ..installation import reseau

        if self.session is not None:
            setattr(self.session, demande, True)
        else:
            reseau.ARRET.set()  # encore en train de télécharger les outils
