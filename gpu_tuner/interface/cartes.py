"""La carte derrière l'écran pour débutants (SPEC.md §15 bis) : simulée (développement) ou vraie (édition publiée).

Les deux offrent la même chose à `accueil.FenetreAccueil` :
- `avec_pilote(action)` : lecture de la carte, application et retour à l'origine (toujours par la garde) ;
- `travailleur(options, reprise)` : la recherche, hors du fil de l'interface (signaux `evenement`, `termine`) ;
- `outils_manquants()` : « » si une recherche peut partir, sinon la raison.

Vraie carte : NVIDIA ou AMD (`materiel/ouverture.py`). La recherche est celle de la commande `rechercher` sur le vrai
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
from ..materiel.ouverture import muette
from ..materiel.simulation import pilote_pour
from ..modeles import Marque, Mode
from ..securite import ventilateurs, ventilateurs_amd
from ..systeme import extinction, reprise_auto, verrou
from ..ventilation import Choix, lire_choix, noter_choix, noter_mesures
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

    # ventilateurs : la courbe est retenue ; sans vrai programme derrière, la carte simulée garde les siens
    def choisir_ventilateurs(self, choix: Choix) -> str:
        noter_choix(self.dossier, choix)
        return ""

    def ventilateurs_arretes(self) -> str:
        return ""

    def relancer_ventilateurs(self) -> None:
        pass

    def logiciels_en_conflit(self) -> tuple[str, ...]:
        return ()

    def travailleur_ventilateurs(self) -> Any:
        return TravailleurVentilateurs(self)

    def tester_ventilateurs(self, chemins: dict[str, Path], observateur: Any, sur_session: Any) -> Any:
        from ..journal import Journal
        from ..optimiser_ventilateurs import TestsVentilateurs
        from ..outils.simules import banc_simule
        from ..simulation import PAS_SIMULATION_S
        from ..systeme.simule import SystemeSimule

        carte = carte_pour(self.dossier, self.scenario, self.graine)
        tests = TestsVentilateurs(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte),
                                  Journal(self.dossier / "essais.jsonl"), Options(mode=Mode.OC), dossier=self.dossier,
                                  observateur=observateur, pas_echantillon_s=PAS_SIMULATION_S)
        sur_session(tests)
        try:
            return tests.optimiser()
        finally:
            carte.sauvegarder()

    def travailleur(self, options: Options, reprise: bool = False) -> Any:
        return Travailleur(self.scenario, self.graine, options, self.dossier, accord_reprise=True, reprise=reprise)


class CarteReelle:
    """La vraie carte, dans le dossier `…\\gpu-tuner\\materiel` (celui des recherches réelles)."""

    reelle = True

    def __init__(self, dossier: Path, materiel: Any = None, sans_surveillant: bool = False,
                 outils: Callable[[Path, Callable[[str], None]], dict[str, Path]] | None = None) -> None:
        from ..installation.automatique import preparer
        from .materiel import Materiel

        self.dossier = dossier
        self.materiel = materiel or Materiel()
        self.sans_surveillant = sans_surveillant  # tests seulement
        self.outils = outils or preparer  # trouve ou installe les outils de test (lève OutilsIndisponibles)
        self.lancer_programme = ventilateurs.lancer_detache  # remplacé dans les tests
        self._pilote: Any = None
        self._info: Any = None
        self._a_noter: tuple[str, int] | None = None  # carte pas encore notée dans le dossier

    def muette(self, e: Exception) -> bool:
        return muette(e, self.materiel.nvml)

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
            self.materiel.ouvrir()
            self.materiel.pose_pawnio(self.dossier)  # la fenêtre ne se sert jamais de celui d'une recherche
            marque, index = self.materiel.choisir()
            self._a_noter = (marque, index)
            self._pilote = self.materiel.pilote(marque, index)
        if self._a_noter is not None:
            from ..securite.surveillant import ecrire_materiel

            with contextlib.suppress(OSError):  # disque plein : la carte marche quand même ; noté à la prochaine lecture
                ecrire_materiel(self.dossier, *self._a_noter)  # la tâche de démarrage rouvre cette carte-là
                self._a_noter = None
        return self._pilote

    def avec_pilote(self, action: Callable[[Any], Any]) -> Any:
        if self._pilote is not None:
            try:
                self._pilote.identifier()
            except Exception:  # noqa: BLE001 - pilote mis à jour ou redémarré, fenêtre ouverte : à rouvrir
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

    def nettoyer(self) -> None:
        """Retire ce qu'une recherche coupée net par un plantage a laissé dans Windows (PawnIO)."""
        pose = self.materiel.pose_pawnio(self.dossier)
        if pose is not None and not verrou.occupe(self.dossier):
            pose.nettoyer()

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

    # ------------------------------------------------------------------ ventilateurs (SPEC.md §12 bis)
    def choisir_ventilateurs(self, choix: Choix) -> str:
        """« » si c'est fait, sinon ce qui n'a pas marché."""
        if ventilateurs_amd.concerne(self.dossier):
            cle = verrou.Verrou(self.dossier)
            if not cle.prendre():
                return tr(verrou.OCCUPE)
            try:
                return self.avec_pilote(lambda p: ventilateurs_amd.choisir(p, self.dossier, choix, self.materiel.taches))
            except CarteMuette as e:
                return tr(MUETTE, erreur=e)
            finally:
                cle.rendre()
        return ventilateurs.choisir(self.dossier, choix, self.materiel.taches, self.lancer_programme)

    def ventilateurs_arretes(self) -> str:
        """Pourquoi la courbe choisie n'est plus suivie ; « » si tout va bien."""
        if ventilateurs_amd.concerne(self.dossier):
            try:
                return self.avec_pilote(lambda p: ventilateurs_amd.arretes(p, self.dossier))
            except CarteMuette:  # l'onglet le dit déjà
                return ""
        if not lire_choix(self.dossier).actif or ventilateurs.en_marche(self.dossier):
            return ""
        return ventilateurs.texte_motif(ventilateurs.motif_arret(self.dossier))

    def relancer_ventilateurs(self) -> None:
        """À l'ouverture de la fenêtre : après une mise à jour du logiciel, le programme ne tourne plus. S'il s'était
        arrêté de lui-même, c'est à l'utilisateur de le relancer. AMD : la courbe est remise si elle a été effacée."""
        if ventilateurs_amd.concerne(self.dossier):
            with contextlib.suppress(CarteMuette):
                self.avec_pilote(lambda p: ventilateurs_amd.remettre_si_libre(p, self.dossier))
            return
        if ventilateurs.motif_arret(self.dossier) is None:
            ventilateurs.lancer(self.dossier, self.lancer_programme)

    def logiciels_en_conflit(self) -> tuple[str, ...]:
        m = self.materiel
        return tuple(m.systeme.etat().logiciels_en_conflit) if m.systeme is not None else ()

    def travailleur_ventilateurs(self) -> Any:
        return TravailleurVentilateurs(self)

    def tester_ventilateurs(self, chemins: dict[str, Path], observateur: Any, sur_session: Any) -> Any:
        from .materiel import tester_ventilateurs

        m = self.materiel
        m.observateur, m.sur_session = observateur, sur_session
        try:
            return tester_ventilateurs(argparse.Namespace(sans_surveillant=self.sans_surveillant, **chemins),
                                       self.dossier, m)
        finally:
            self.rendre()

    def rendre(self) -> None:
        """Connexion de la fenêtre à refaire à la prochaine lecture : le pilote a pu redémarrer entre-temps. NVML compte
        ses ouvertures : celle-ci doit être rendue, sinon plus aucune réouverture n'en serait une vraie."""
        pilote, self._pilote = self._pilote, None
        if pilote is not None and pilote.marque == Marque.NVIDIA:  # AMD : ADLX reste ouvert tant que la fenêtre vit
            pilote.fermer()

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
        m.resultat, m.motif, m.signe = None, "", None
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
            self.carte.rendre()
        self.termine.emit(res)

    def _noter(self, session: Any) -> None:
        self.session = session
        if self._pause:
            session.pause_demandee = True
        if self._arret:
            session.arret_urgence = True

    def signe(self) -> int | None:
        """Change tant que le moteur avance ; None quand il n'y a rien à surveiller (outils en cours d'installation)."""
        return self.carte.materiel.signe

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


class TravailleurVentilateurs(QObject):
    """Les tests qui trouvent les préréglages de ventilation, hors du fil de l'interface. ``termine`` : les mesures, ou
    un texte (pourquoi il n'y en a pas)."""

    evenement = Signal(str, object)
    termine = Signal(object)

    def __init__(self, carte: Any) -> None:
        super().__init__()
        self.carte = carte
        self.session: Any = None
        self._arret = False

    def executer(self) -> None:
        self.termine.emit(self._travailler())

    def _travailler(self) -> Any:
        from ..installation import reseau
        from ..moteur import ArretRecherche
        from ..optimiser_ventilateurs import ARRETES

        reseau.ARRET.clear()
        if self._arret:  # demandé avant que ce fil démarre
            return tr(ARRETES)
        try:
            chemins = {}
            if self.carte.reelle:
                chemins = self.carte.outils(self.carte.dossier, lambda texte: self.evenement.emit("etape", texte))
            if self._arret:
                return tr(ARRETES)
            mesures = self.carte.tester_ventilateurs(chemins, lambda e, d: self.evenement.emit(e, d), self._noter)
            noter_mesures(self.carte.dossier, mesures)
            return mesures
        except ArretRecherche as e:
            return e.motif
        except Exception as e:  # noqa: BLE001 - l'interface ne doit jamais rester bloquée
            if self._arret:
                return tr(ARRETES)
            if self.carte.reelle and self.carte.muette(e):
                return tr(MUETTE, erreur=e)
            return tr("Erreur interne : {erreur}", erreur=e)

    def _noter(self, session: Any) -> None:
        self.session = session
        session.arret_urgence = self._arret

    def pause(self) -> None:  # fenêtre fermée ou Windows qui s'éteint : rien à reprendre
        self.urgence()

    def urgence(self) -> None:
        from ..installation import reseau

        self._arret = True
        if self.session is not None:
            self.session.arret_urgence = True
        else:
            reseau.ARRET.set()  # encore en train de préparer les outils
