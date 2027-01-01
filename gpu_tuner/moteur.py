"""Moteur de recherche déterministe (SPEC.md §8–§10).

Il orchestre : vérifications, sauvegarde de l'origine, mesure de référence, essais
(proposer → bornes → journal → appliquer → relire → tester → remettre l'origine → juger), marges,
validation longue, mesure finale, enregistrement. Il fonctionne sans IA et sans Internet.

Invariant de sécurité : un réglage autre que l'origine n'est actif QUE pendant un essai ouvert
dans le journal (ESSAI_PREVU écrit, VERDICT pas encore écrit). Après chaque essai, stable ou non,
l'origine est remise et relue AVANT d'écrire le verdict. Ainsi, après un arrêt brutal, la reprise
et la tâche de démarrage savent toujours quel réglage était peut-être actif.
"""

from __future__ import annotations

import contextlib
import errno
import json
import math
import statistics
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import config, pate_thermique
from .analyse.criteres import (
    CHARGES_HAUTES,
    FENETRE_FERMEE,
    Jugement,
    ResultatCharge,
    juger,
    manque_un_passage,
    passages_compares,
    variation_normale,
)
from .config import Options
from .fichiers import ecrire_json, lire_json
from .horloge import Horloge, HorlogeReelle, HorlogeVirtuelle
from .journal import (
    ARRET_SECURITE,
    DEBUT_SESSION,
    ESSAI_PREVU,
    FIN_SESSION,
    INFO,
    ORIGINE,
    PAUSE,
    PILOTE_CHANGE,
    RECUPERATION,
    REFERENCE,
    REFROIDISSEMENT,
    RESULTAT,
    SAUVEGARDE,
    VALIDATION_ENTAMEE,
    VERDICT,
    ContenuJournal,
    Journal,
    lire_journal,
    references,
)
from .langue import a_traduire, liste, phrases, suite, tr, trt
from .materiel.base import CapteursMuets, PiloteGPU
from .modeles import Capacites, InfoGPU, Marque, Mode, Reglage, TypeCharge, Verdict
from .outils.base import Banc, Contexte, Fin, OutilInutilisable, Tic
from .securite.bornes import Bornes, calculer_bornes
from .securite.garde import PUISSANCES, Garde
from .securite.origine import noter_origine, origine_notee, origine_relue
from .systeme.base import Systeme, motif_evenement

# Phases dont le résultat ne se réutilise jamais pour une autre phase : la validation longue et la
# mesure finale doivent être faites pour de vrai, même si le réglage a déjà passé un essai court.
PHASES_SEPAREES = ("validation", "mesure")
DEJA_FROIDE = "deja_froide"  # `_refroidir` : rien à faire
ETAPE_REFERENCE = a_traduire("Mesure de référence aux réglages d'origine")
ETAPE_FIN = "Marges de sécurité, validation longue et mesure finale"
ETAPE_REVALIDATION = a_traduire("Revalidation du réglage enregistré")
ORIGINE_MESUREE = ("score", "puissance_w", "freq_score", "tension_mv")
BENCHMARKS = (TypeCharge.SCORE, TypeCharge.JEU)  # finissent d'eux-mêmes, quelle que soit la durée demandée
PHASE_CALIBRATION = "calibration_vram"
VERIFICATION_JEU_S = 120.0  # une course (elle finit d'elle-même), délai avant de déclarer le jeu bloqué compris


# ====================================================================== exceptions d'arrêt
class ArretRecherche(Exception):
    """``reprenable`` : ni demandé, ni définitif (carte muette, alerte du surveillant, outil bloqué par un antivirus…).
    La recherche se met alors en pause : des heures d'essais ne sont pas perdues."""

    def __init__(self, motif: str, reprenable: bool = False) -> None:
        super().__init__(motif)
        self.motif, self.reprenable = motif, reprenable


class ArretSecurite(ArretRecherche):
    """Surchauffe, capteurs muets, carte instable à l'origine… : origine remise, recherche arrêtée."""


class CapteursPerdus(ArretSecurite):
    """La carte ne répond plus pendant une charge : panne des capteurs, ou pilote qui vient de planter."""

    def __init__(self, motif: str) -> None:
        super().__init__(motif, reprenable=True)


class PuissanceLimitee(Exception):
    """La carte n'accepte pas la limite de puissance demandée, que son BIOS refuse : la recherche continue avec celle qu'elle
    permet (`Session._respecter_puissance`)."""


class OutilEnPanne(ArretRecherche):
    """Un outil de test ne peut plus servir : rien à reprocher au réglage, son essai sera refait à la reprise."""

    def __init__(self, motif: str) -> None:
        super().__init__(motif, reprenable=True)


class JeuAilleurs(OutilEnPanne):
    """Le jeu de test n'a pas fait travailler la carte réglée : son essai ne prouve rien."""


class PauseDemandee(ArretRecherche):
    pass


class PiloteChange(ArretRecherche):
    pass


PAUSE_IMMEDIATE = a_traduire("Pause : avancée sauvegardée, réglages d'origine remis. L'essai interrompu sera refait à "
                             "la reprise.")
DEBRANCHE = a_traduire("Le PC n'est plus branché au secteur : rebranchez-le, puis reprenez la recherche.")
MOTIF_PAUSE = a_traduire("interrompu par la pause : refait à la reprise")
MOTIF_COUPE = a_traduire("interrompu par un arrêt brutal ou un redémarrage : marqué instable")
ARRET_DEMANDE = a_traduire("Arrêt d'urgence demandé : réglages d'origine remis.")
DISQUE_PLEIN = a_traduire("Un fichier n'a pas pu être enregistré ({erreur}). Vérifiez qu'il reste de la place sur le "
                          "disque, puis réessayez.")
PILOTE_A_CHANGE = a_traduire("Le pilote a changé pendant la recherche ({avant} → {apres}). Les mesures ne sont plus "
                             "comparables : une nouvelle recherche est nécessaire.")
JEU_AILLEURS = a_traduire("Le jeu de test s'ouvre sur la puce graphique du processeur, pas sur la carte à régler : il ne "
                          "prouve rien. Branchez l'écran principal sur la carte graphique.")
CONSEIL_ENVIRONNEMENT = a_traduire("Fermez les autres applications, ne touchez pas au clavier ni à la souris pendant "
                                   "les tests, vérifiez le refroidissement, puis reprenez la recherche.")


def conseil_restauration(marque: Marque) -> str:
    """Que faire quand Gpu-auto-tweak n'a pas pu remettre l'origine (affiché tel quel)."""
    if marque == Marque.NVIDIA:
        return tr("Redémarrez le PC : le pilote NVIDIA efface ces réglages au redémarrage. N'utilisez pas la carte "
                  "pour jouer avant.")
    return tr("Remettez les réglages par défaut du GPU dans le logiciel AMD, puis redémarrez le PC : le redémarrage "
              "seul ne suffit pas. N'utilisez pas la carte pour jouer avant.")


# ====================================================================== résultats
@dataclass
class ResultatEssai:
    numero: int
    reglage: Reglage
    verdict: Verdict
    motifs: list[str] = field(default_factory=list)
    score: float | None = None
    puissance_w: float | None = None
    temp_max: float | None = None
    freq_score: float | None = None
    freq_legere: float | None = None
    tension_mv: float | None = None
    thermique: bool = False
    point_non_atteint: bool = False
    phase: str = ""
    applique: Reglage | None = None
    environnement: bool = False  # non concluant à cause du PC (activité, autre application, capteurs…)
    revenu: bool = False  # non concluant : réglages revenus à l'origine sans événement
    relecture: bool = False  # non concluant : le pilote a refusé ou appliqué une autre valeur
    memoire: bool = False  # instable : erreurs vues par le test de mémoire
    # Mode 3, mesure finale et validation : la carte aux réglages d'origine, mesurée juste avant (clés d'`ORIGINE_MESUREE`).
    origine_mesuree: dict[str, float | None] | None = None
    puissance_max: int | None = None  # réglage refusé par la carte pour sa seule limite de puissance : celle qu'elle permet

    @property
    def stable(self) -> bool:
        return self.verdict == Verdict.STABLE

    def noter(self, motif: str) -> None:
        """Raison ajoutée pour le rapport : réglage stable, mais écarté par la stratégie."""
        if motif not in self.motifs:
            self.motifs.append(motif)

    def en_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["reglage"] = self.reglage.en_dict()
        d["applique"] = self.applique.en_dict() if self.applique else None
        d["verdict"] = self.verdict.value
        return d

    @staticmethod
    def depuis_journal(e: dict[str, Any]) -> ResultatEssai:
        noms = {f.name for f in fields(ResultatEssai)}
        d = {k: v for k, v in e.items() if k in noms}
        d["numero"] = e["essai"]
        d["reglage"] = Reglage(e["reglage"])
        d["verdict"] = Verdict(e["verdict"])
        d["applique"] = Reglage(e["applique"]) if e.get("applique") else None
        d.setdefault("motifs", [])
        return ResultatEssai(**d)


@dataclass
class Reference:
    scores: list[float]
    score: float
    t: float
    puissance_w: float | None
    f_score: float
    f_legere: float
    freq_vram_legere: float | None
    temp_max_gpu: float | None
    temp_max_memoire: float | None
    temp_max_point_chaud: float | None
    tension_mv: float | None
    # Fréquence médiane NON BRIDÉE par type de charge haute fréquence (clé : valeur de TypeCharge), seulement
    # pour les charges bridées moins de 25 % du temps. Absente des anciens journaux.
    f_hautes: dict[str, float] = field(default_factory=dict)
    # Charge lourde, fin : point le plus chaud de la puce, et de combien il dépasse la température de la carte.
    point_chaud: float | None = None
    ecart_point_chaud: float | None = None

    @staticmethod
    def depuis_journal(d: dict[str, Any]) -> Reference | None:
        """None : ligne incomplète (journal abîmé, autre version) ; la référence est alors mesurée de nouveau."""
        try:
            ref = Reference(**{k: v for k, v in d.items() if k != "froide"})  # « froide » : démos 26 à 28
            ref.frequences_hautes()
        except (TypeError, ValueError, AttributeError):
            return None
        necessaires = (ref.score, ref.t, ref.f_score, ref.f_legere)
        return ref if ref.scores and ref.score and all(x is not None for x in necessaires) else None

    def frequences_hautes(self) -> dict[TypeCharge, float]:
        if self.f_hautes:
            return {TypeCharge(k): v for k, v in self.f_hautes.items()}
        return {TypeCharge.LEGERE: self.f_legere} if self.f_legere else {}

    @property
    def f_haute(self) -> float:
        """Fréquence la plus haute atteinte à l'origine sans bridage (haut de la courbe utilisé)."""
        return max([self.f_legere, *self.f_hautes.values()])


@dataclass
class Diagnostic:
    info: InfoGPU
    capacites: Capacites
    bloquants: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    charges_impossibles: list[str] = field(default_factory=list)
    outils_manquants: list[str] = field(default_factory=list)

    @property
    def possible(self) -> bool:
        return not self.bloquants


@dataclass
class ResultatRecherche:
    # "valide", "aucun", "arret", "pause", "pilote_change", "restauration_echouee"
    statut: str
    motif: str = ""
    origine: Reglage | None = None
    final: Reglage | None = None
    reference: Reference | None = None
    mesure_finale: ResultatEssai | None = None
    historique: list[ResultatEssai] = field(default_factory=list)
    charge_de_jeu: bool = False
    info: InfoGPU | None = None
    mode: Mode | None = None
    avertissements: list[str] = field(default_factory=list)
    origine_remise: bool = True  # la relecture a confirmé le retour à l'origine à la fin
    demande: bool = False  # pause ou arrêt voulus par l'utilisateur (bouton, fenêtre fermée, Windows qui s'éteint)
    duree_s: float | None = None  # durée de cette exécution (temps virtuel en simulation)
    # Pour vérifier sur le rapport ce que la carte et Windows ont vraiment fait (demande de l'utilisateur, 01/01/2027).
    refroidissements: list[dict[str, Any]] = field(default_factory=list)  # un par test, voir `Session._refroidir`
    pawnio: list[tuple[str, bool, int | None]] = field(default_factory=list)  # `Pawnio.bilan`


# ====================================================================== session
class Session:
    def __init__(self, pilote: PiloteGPU, banc: Banc, systeme: Systeme, journal: Journal,
                 options: Options, horloge: Horloge | None = None, conseiller: Any = None,
                 battement: Callable[[], None] | None = None,
                 pas_echantillon_s: float = config.PAS_ECHANTILLON_S,
                 confirmer_reprise: Callable[[], bool] = lambda: True,
                 dossier: Path | None = None, observateur: Callable[[str, Any], None] | None = None,
                 reprise: bool = False,
                 proposer_usine: Callable[[Reglage, Reglage], bool] | None = None,
                 soufflerie: Any = None) -> None:
        self.pilote = pilote
        self.soufflerie = soufflerie  # ventilateurs à fond avant les tests de performance (`securite/ventilateurs.py`)
        # Avant chaque score ; faux : seulement ceux de la fin. À la reprise, voir `demarrer`.
        self.refroidir = soufflerie is not None and bool(options.refroidir)
        self.banc = banc
        self.systeme = systeme
        self.journal = journal
        self.options = options
        self.depart_gpu = options.depart_gpu  # à la reprise : celui du journal, pour refaire le même chemin
        self.horloge = horloge or HorlogeVirtuelle()
        self.conseiller = conseiller
        self.battement = battement or (lambda: None)
        self.contexte = Contexte(pas_echantillon_s)
        self.confirmer_reprise = confirmer_reprise
        # `reprise` : l'utilisateur a demandé de reprendre une recherche en pause (commande « reprendre »).
        # Une recherche interrompue (plantage, redémarrage) est toujours proposée à la reprise.
        self.reprise = reprise
        # Réglages de départ différents de ceux d'usine : proposer de partir de l'usine (SPEC.md §16 cas 14).
        self.proposer_usine = proposer_usine or (lambda actuel, usine: False)
        self.dossier = dossier or journal.chemin.parent
        self.observateur = observateur or (lambda evt, donnees: None)
        self.marque = pilote.marque
        self.info: InfoGPU | None = None
        self.capacites: Capacites | None = None
        self.bornes: Bornes | None = None
        self.garde: Garde | None = None
        self.origine: Reglage | None = None
        self.reference: Reference | None = None
        self.historique: list[ResultatEssai] = []
        self.cache: dict[str, ResultatEssai] = {}
        self._a_convertir: dict[str, Reference] = {}  # essais du cache faits avec l'autre choix de la case « Refroidir »
        self.instables_reprise: dict[str, ResultatEssai] = {}
        self.validations_entamees: dict[str, list[str]] = {}  # tests longs interrompus par une pause : ce qui est déjà passé
        self._avancee: tuple[int, list[ResultatCharge]] = (0, [])  # tests finis du plan en cours, et leurs mesures
        self._essais_repris: int | None = None  # nombre d'essais relus dans le journal ; None : pas une reprise
        self._numero = 0
        self._session_ouverte = False
        self.pause_demandee = False
        self.arret_urgence = False
        self.seuil_memoire = config.Temperatures().memoire_min
        self.facteur_vram: float | None = None
        self.refroidissements: list[dict[str, Any]] = []
        self._phase = ""
        self._origine: dict[str, float | None] | None = None  # voir `_origine_fraiche`
        self._origine_t = -math.inf  # relue du journal : trop ancienne pour le mode 3
        self._puissances_refusees: set[str] = set()  # voir `_respecter_puissance`
        self.avertissements: list[str] = []
        self._origine_perdue = False  # l'origine n'a pas pu être remise, malgré toutes les tentatives

    # ------------------------------------------------------------------ vérifications (§9 étape 1)
    def verifier(self) -> Diagnostic:
        info = self.pilote.identifier()
        cap = self.pilote.capacites()
        d = Diagnostic(info, cap)
        if not info.prise_en_charge:
            d.bloquants.append(info.raison)
        poste = self._pendant(self.systeme.etat)
        if not poste.administrateur:
            d.bloquants.append(trt("Droits administrateur nécessaires pour modifier les réglages de la carte."))
        if poste.portable and not poste.sur_secteur:
            d.bloquants.append(tr("Portable sur batterie : branchez-le au secteur avant de commencer."))
        if poste.bureau_a_distance:
            d.bloquants.append(tr("Session de bureau à distance : la carte de rendu n'est pas la bonne. Lancez "
                                  "Gpu-auto-tweak directement sur le PC."))
        if poste.logiciels_en_conflit:
            d.bloquants.append(tr("Fermez d'abord ces logiciels de réglage (Gpu-auto-tweak ne modifie jamais leurs "
                                  "profils) : {noms}.", noms=liste(poste.logiciels_en_conflit)))
        if poste.acces_a_distance:
            d.avertissements.append(tr(
                "Logiciel d'accès à distance ouvert ({noms}) : fermez-le pendant la recherche. Il utilise aussi la "
                "carte (encodage vidéo, écran virtuel) ; un plantage du pilote pendant la recherche serait compté "
                "contre le réglage en cours.", noms=liste(poste.acces_a_distance)))
        if poste.redemarrage_en_attente:
            d.avertissements.append(tr("Un redémarrage de Windows est en attente : faites-le avant la recherche."))
        for _o, raison in self.banc.manquants():
            d.outils_manquants.append(raison)
        d.charges_impossibles = [c.value for c in self.banc.charges_impossibles()]
        if not self.banc.pour(TypeCharge.SCORE) and not self.banc.pour(TypeCharge.JEU):
            d.bloquants.append(trt("Aucun outil de score installé : impossible de mesurer les performances."))
        if not (self.banc.pour(TypeCharge.LEGERE) or self.banc.pour(TypeCharge.CRENEAUX)):
            d.bloquants.append(trt("Aucun outil de charge légère ou en créneaux : un undervolt ne peut pas être "
                                   "validé sans ces charges."))
        if not self.banc.pour(TypeCharge.JEU):
            d.avertissements.append(tr("Aucun benchmark de jeu : le rapport indiquera « non testé en charge de jeu »."))
        if self.marque == Marque.NVIDIA and self.options.mode != Mode.OC and not cap.disponible("plafond_gpu_mhz"):
            d.bloquants.append(tr("Le pilote ne permet pas de plafonner la fréquence : l'undervolting (modes 2 et 3) "
                                  "est impossible sur cette carte. Le mode 1 reste possible."))
        if self.marque == Marque.AMD and self.options.mode != Mode.OC and not cap.disponible("tension_gpu"):
            d.bloquants.append(trt("Le pilote ne permet pas de régler la tension : modes 2 et 3 impossibles."))
        for e in cap.explications():
            d.avertissements.append(e)
        return d

    # ------------------------------------------------------------------ préparation
    def demarrer(self) -> Diagnostic:
        d = self.verifier()
        self.info, self.capacites = d.info, d.capacites
        if not d.possible:
            raise ArretRecherche(suite(*d.bloquants))
        self.avertissements.extend(d.avertissements)
        precedent = lire_journal(self.journal.chemin)
        etat = precedent.etat_derniere_session()
        chaine = precedent.chaine_de_reprise() if etat in ("interrompue", "pause") else []
        # Reprise : l'origine est celle du journal, PAS l'état actuel de la carte (après un redémarrage,
        # AMD/Adrenalin réapplique le dernier réglage essayé).
        origine_journal = self._origine_de_la_chaine(chaine)
        # Recherche en pause relancée par une nouvelle recherche (ex. le raccourci de la partie 6) : même carte,
        # même mode et même durée → on propose de la reprendre au lieu de tout recommencer ; refus → nouvelle.
        pause_reprenable = (etat == "pause" and not self.reprise and origine_journal is not None
                            and chaine[-1][0].get("mode") == self.options.mode.value
                            and chaine[-1][0].get("duree") == self.options.duree.value
                            and bool(chaine[-1][0].get("revalidation")) == (self.options.revalider is not None)
                            and self._avec_les_cases(chaine[-1][0]) == self.options)
        reprendre = origine_journal is not None and (etat == "interrompue" or self.reprise or pause_reprenable)
        if etat == "interrompue" and chaine and origine_journal is None:
            self.avertissements.append(trt("Une recherche interrompue concernait une autre carte ou un autre pilote : "
                                           "elle n'est pas reprise."))
        if self.reprise and not reprendre:
            raise ArretRecherche(trt("Aucune recherche en pause ou interrompue à reprendre pour cette carte et ce "
                                     "pilote : lancez une nouvelle recherche."))
        accord = self.confirmer_reprise() if reprendre else False
        if reprendre and not accord and etat != "interrompue":
            if self.reprise:
                raise ArretRecherche(trt("Reprise annulée : la recherche reste en pause."))
            reprendre = False  # pause non reprise : nouvelle recherche, depuis l'état actuel (l'origine)

        actuel = usine = None
        a_remettre = False
        if reprendre:
            assert origine_journal is not None
            self.origine = origine_journal
        else:
            actuel = self.pilote.lire_reglage()
            usine = self.pilote.reglage_usine()
            if actuel != usine and precedent.recherche_en_cours() and not precedent.pause_propre():
                # Recherche coupée net, impossible à reprendre (ex. pilote changé depuis) : la carte garde peut-être un
                # réglage d'essai. Il ne doit pas devenir l'origine : celle notée avant tout essai la remplace.
                actuel = origine_notee(self.dossier, self.pilote)
                a_remettre = True
            self.origine = actuel
        if reprendre:
            self.depart_gpu = chaine[-1][0].get("depart_gpu")
            # C'est la case d'aujourd'hui qui décide (demande de l'utilisateur, 01/01/2027) : décochée avant de reprendre,
            # la carte soufflait encore à chaque test. Les essais déjà faits sont gardés, voir `_convertir`.
            if self.options.refroidir is None:
                self.refroidir = self.soufflerie is not None and references(chaine)[-1][0]
            # La recherche commencée continue, quelles que soient les cases au moment de la reprise.
            self.options = self._avec_les_cases(chaine[-1][0])
        self._preparer_garde()
        self.journal.ecrire(DEBUT_SESSION, marque=self.marque.value, mode=self.options.mode.value,
                            duree=self.options.duree.value, empreinte=self.info.empreinte(),
                            carte=self.info.nom, pilote=self.info.pilote_version, reprise=bool(reprendre and accord),
                            revalidation=self.options.revalider is not None, depart_gpu=self.depart_gpu,
                            undervolting=self.options.undervolting, coeur=self.options.coeur,
                            vram_active=self.options.vram_active(), refroidir=self.refroidir)
        self._session_ouverte = True
        if actuel is not None and usine is not None:
            self._verifier_depart_usine(actuel, usine)
        assert self.origine is not None and self.bornes is not None
        self.journal.ecrire(ORIGINE, reglage=self.origine.en_dict(),
                            bornes={k: [p.min, p.max] for k, p in self.bornes.plages.items()})
        if reprendre:
            self._reprendre(precedent, chaine, accord)
        elif self.garde is not None and (a_remettre or self.garde.non_relisibles):
            # NVML ne sait pas dire si un plafond de fréquence est posé (ancienne session, autre logiciel) : il est
            # enlevé avant la mesure de référence, sinon toute la recherche se ferait avec une carte bridée.
            self._restaurer_ou_arreter("début de la recherche : réglages d'origine remis" if a_remettre else
                                       "début de la recherche : ancien plafond de fréquence enlevé")
        assert self.capacites is not None
        nouveaux = [e for e in self.capacites.explications() if e not in self.avertissements]
        if nouveaux:  # limite de puissance refusée par la carte à la première écriture : elle n'est plus demandée
            self.avertissements.extend(nouveaux)
            self._preparer_garde()
        self.systeme.empecher_veille(True)
        return d

    def _avec_les_cases(self, debut: dict[str, Any]) -> Options:
        """Les options, avec les cases de cette recherche du journal (cœur, mémoire, undervolting). Une version d'avant
        ces cases n'a rien noté : le cœur est réglé, la mémoire suit le mode."""
        vram = debut.get("vram_active", self.options.vram_active())
        return replace(self.options, undervolting=bool(debut.get("undervolting")), coeur=debut.get("coeur", True),
                       vram=self.options.vram if vram == self.options.vram_active() else vram)

    def _preparer_garde(self) -> None:
        assert self.origine is not None and self.capacites is not None
        desactives = {p for p, c in self.capacites.parametres.items() if not c.disponible}
        if not self.options.vram_active():
            desactives |= {"decalage_vram_mhz", "freq_max_vram"}
        self.bornes = calculer_bornes(self.marque, self.options.mode, self.pilote.plages(), self.origine,
                                      self.options.puissance_pct(), self.options.bornes_utilisateur,
                                      desactives & set(PARAM(self.marque)), self.options.undervolting_permis(),
                                      self.options.coeur_actif())
        nr = () if self.capacites.plafond_relisible else ("plafond_gpu_mhz",)
        self.garde = Garde(self.pilote, self.bornes, self.journal, non_relisibles=nr)
        # Le surveillant (autre processus) et la commande « restaurer » remettent cette origine-là.
        assert self.info is not None
        noter_origine(self.dossier, self.origine, self.info)

    def _verifier_depart_usine(self, actuel: Reglage, usine: Reglage) -> None:
        """§9 étape 2 et §16 cas 14 : sauvegarde de l'état de départ ; s'il n'est pas celui d'usine, on le dit
        et on propose de partir de l'usine (sinon l'état actuel sert d'origine)."""
        assert self.garde is not None
        nr = self.garde.non_relisibles
        ecarts = [k for k in actuel if k not in nr and k in usine and actuel[k] != usine[k]]
        dossier = self.dossier / "sauvegardes"
        dossier.mkdir(parents=True, exist_ok=True)
        horodatage = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        fichier = dossier / f"depart-{horodatage}.json"
        fichier.write_text(json.dumps({"actuel": actuel.en_dict(), "usine": usine.en_dict(),
                                       "non_relisibles": list(nr)}, ensure_ascii=False, indent=2),
                           encoding="utf-8")
        self.journal.ecrire(SAUVEGARDE, actuel=actuel.en_dict(), usine=usine.en_dict(), fichier=str(fichier),
                            ecarts=ecarts)
        if not ecarts:
            return
        details = liste(tr("{nom} = {valeur} (usine {usine})", nom=k, valeur=actuel[k], usine=usine[k]) for k in ecarts)
        if self.proposer_usine(actuel, usine):
            self.origine = usine
            self._preparer_garde()
            self._restaurer_ou_arreter("remise aux réglages d'usine demandée avant la recherche")
            self.avertissements.append(trt(
                "Réglages de départ différents de ceux d'usine ({details}) : remis à l'usine à votre demande. "
                "Sauvegarde : {fichier}.", details=details, fichier=fichier))
        else:
            self.avertissements.append(tr(
                "Réglages de départ différents de ceux d'usine ({details}) : ils servent d'origine et seront remis "
                "à la fin. Sauvegarde : {fichier}.", details=details, fichier=fichier))

    def _origine_de_la_chaine(self, chaine: list[list[dict[str, Any]]]) -> Reglage | None:
        """Origine de la recherche à reprendre, si elle concerne la même carte et le même pilote."""
        if not chaine:
            return None
        assert self.info is not None
        if chaine[-1][0].get("empreinte") != self.info.empreinte():
            return None
        for session in chaine:  # la première origine de la chaîne : celle d'avant tout essai
            for e in session:
                if e.get("type") == ORIGINE:
                    return origine_relue(e["reglage"], self.pilote.plages())
        return None

    def _reprendre(self, precedent: ContenuJournal, chaine: list[list[dict[str, Any]]], accord: bool) -> None:
        """Reprise : l'essai en cours est marqué instable, les verdicts connus sont réutilisés, l'origine du
        journal est remise. Refus de reprendre : l'origine est remise quand même et la recherche s'arrête."""
        assert self.garde is not None and self.info is not None
        self._numero = max([e["essai"] for e in precedent.entrees if isinstance(e.get("essai"), int)], default=0)
        ouverts = ContenuJournal.essais_ouverts(chaine)
        for en_cours in ouverts:
            r = Reglage(en_cours["reglage"])
            self.journal.ecrire(RECUPERATION, essai=en_cours["essai"], reglage=r.en_dict(),
                                verdict=Verdict.INSTABLE.value, phase=en_cours.get("phase", ""),
                                motif=tr(MOTIF_COUPE))
        self._restaurer_ou_arreter("reprise : réglages d'origine du journal remis")
        if not accord:
            raise ArretRecherche(trt("Reprise refusée : réglages d'origine remis. La prochaine recherche recommencera "
                                     "depuis le début."))
        for en_cours in ouverts:
            r = Reglage(en_cours["reglage"])
            ancien = ResultatEssai(en_cours["essai"], r, Verdict.INSTABLE, [tr(MOTIF_COUPE)], phase="reprise")
            self.instables_reprise[r.cle()] = ancien
        empreinte = self.info.empreinte()
        siennes = [s for s in chaine if s[0].get("empreinte") == empreinte and s[0].get("mode") == self.options.mode.value
                   and s[0].get("duree") == self.options.duree.value]
        for session, (froid, ref) in zip(siennes, references(siennes, Reference.depuis_journal), strict=True):
            if froid == self.refroidir:
                self.reference = self.reference or ref
            for e in session[1:]:
                t = e.get("type")
                if t == VERDICT:
                    ancien = ResultatEssai.depuis_journal(e)
                    self.historique.append(ancien)  # le rapport montre tout l'historique, reprises comprises
                    if ancien.phase == PHASE_CALIBRATION:
                        if ancien.verdict == Verdict.INSTABLE:
                            self.instables_reprise[ancien.reglage.cle()] = ancien
                        continue
                    cle = self._cle(ancien.reglage, ancien.phase)
                    if ancien.verdict == Verdict.NON_CONCLUANT and ancien.environnement:
                        continue  # empêché par le PC (activité, autre application…) : refait, jamais un échec
                    if ancien.verdict != Verdict.NON_CONCLUANT or cle not in self.cache:
                        self.cache[cle] = ancien
                        self._a_convertir.pop(cle, None)
                        if froid != self.refroidir and ref is not None and ancien.origine_mesuree is None:
                            self._a_convertir[cle] = ref
                elif t == RECUPERATION:
                    r = Reglage(e["reglage"])
                    ancien = ResultatEssai(e["essai"], r, Verdict.INSTABLE, [e.get("motif", "")], phase="reprise")
                    self.historique.append(ancien)
                    self.instables_reprise[r.cle()] = ancien
                elif t == INFO and e.get("cle") == "facteur_vram":
                    self.facteur_vram = e.get("valeur")
                elif t == INFO and e.get("cle") == REFROIDISSEMENT:
                    self.refroidissements.append(e["valeur"])
                elif t == INFO and e.get("cle") == VALIDATION_ENTAMEE:
                    self.validations_entamees[Reglage(e["reglage"]).cle()] = e["valeur"]
        for r in self.instables_reprise.values():
            if r not in self.historique:
                self.historique.append(r)
        self._essais_repris = len(self.historique)
        self._convertir()

    def _convertir(self) -> None:
        """Case « Refroidir la carte » changée avant la reprise : une carte froide va plus vite, donc les scores d'avant ne se
        comparent pas à ceux d'après. Chaque essai déjà fait garde son écart avec sa propre référence, reporté sur la
        nouvelle : rien n'est refait. Le réglage final, lui, est toujours mesuré de nouveau contre l'origine."""
        neuve = self.reference
        if neuve is None:  # mesurée juste après, par `mesurer_reference`
            return

        def reporter(x: float | None, avant: float | None, apres: float | None) -> float | None:
            return x * apres / avant if x and avant and apres else x

        for cle, ref in self._a_convertir.items():
            e = self.cache[cle]
            self.cache[cle] = replace(
                e, score=reporter(e.score, ref.score, neuve.score),
                puissance_w=reporter(e.puissance_w, ref.puissance_w, neuve.puissance_w),
                freq_score=reporter(e.freq_score, ref.f_score, neuve.f_score),
                tension_mv=reporter(e.tension_mv, ref.tension_mv, neuve.tension_mv))
        self._a_convertir.clear()

    # ------------------------------------------------------------------ restauration
    def _restaurer_ou_arreter(self, motif: str) -> None:
        """Remet l'origine ; si la relecture ne le confirme pas (malgré plusieurs tentatives : un pilote qui
        redémarre refuse tout pendant quelques secondes), la recherche s'arrête."""
        if not self._restaurer(motif):
            self._origine_perdue = True
            raise ArretSecurite(tr("ÉCHEC de la remise des réglages d'origine : recherche arrêtée."), reprenable=True)

    def _restaurer(self, motif: str) -> bool:
        """Remet l'origine, et insiste : un pilote qui vient de planter refuse tout pendant qu'il redémarre, et l'ancienne
        connexion peut ne plus jamais répondre. Elle est donc refaite avant chaque nouvelle tentative."""
        assert self.garde is not None
        for n in range(config.RESTAURATION_DERNIERS if self._origine_perdue else config.RESTAURATION_ESSAIS):
            if n:
                self.observateur("carte_muette", True)
                self._patienter(config.RESTAURATION_PAUSE_S)
                self._rouvrir()
            if self.garde.restaurer(motif + (" (nouvelle tentative)" if n else "")):
                if n:
                    self.observateur("carte_muette", False)
                return True
        return False

    def _rouvrir(self) -> None:
        with contextlib.suppress(Exception):  # la carte ne répond pas encore : refait à la tentative suivante
            self.pilote.rouvrir()

    # ------------------------------------------------------------------ attendre sans paraître figé
    def _patienter(self, secondes: float) -> None:
        """Attend en gardant le signal de vie (le surveillant croirait sinon le logiciel figé)."""
        reste = secondes
        while reste > 0:
            self.horloge.avancer(min(0.5, reste))
            reste -= 0.5
            try:
                self.battement()
            except (ArretRecherche, OSError):
                pass  # alerte du surveillant : relue au prochain battement d'une charge ; disque plein : il prend la suite

    def _pendant(self, action: Callable[[], Any]) -> Any:
        """Une action de Windows qui peut durer (lire le journal d'événements, fermer un outil bloqué) : faite
        dans un fil à part, pendant que le signal de vie continue. En temps virtuel : appel direct."""
        if not isinstance(self.horloge, HorlogeReelle):
            return action()
        resultat: list[Any] = []
        erreurs: list[BaseException] = []

        def travail() -> None:
            try:
                resultat.append(action())
            except BaseException as e:  # noqa: BLE001 - relancée dans le fil du moteur
                erreurs.append(e)

        fil = threading.Thread(target=travail, name="gpu-tuner-windows", daemon=True)
        fil.start()
        while fil.is_alive():
            fil.join(0.5)
            self.battement()
        if erreurs:
            raise erreurs[0]
        return resultat[0]

    def _insister(self, lecture: Callable[[], Any], quoi: str) -> Any:
        """Une lecture de la carte, refaite pendant quelques secondes si le pilote ne répond pas (il redémarre
        après un plantage)."""
        derniere: Exception | None = None
        for _ in range(config.CARTE_ESSAIS):
            try:
                return lecture()
            except Exception as e:  # noqa: BLE001 - erreur propre à la bibliothèque du fabricant
                derniere = e
            self._patienter(config.CARTE_PAUSE_S)
            self._rouvrir()
        raise CapteursPerdus(tr("La carte ne répond plus ({erreur}) : arrêt de sécurité, réglages d'origine remis.",
                                erreur=f"{quoi} : {derniere}")) from derniere

    def _carte_repond(self) -> bool:
        """La carte redonne une température plausible (à l'origine, sans charge)."""
        def lire() -> None:
            t = self.pilote.capteurs(0.0).temp_gpu
            if t is None or t < config.TEMP_PLAUSIBLE_MIN:
                raise CapteursMuets(trt("température illisible"))
        try:
            self._insister(lire, trt("température"))
        except CapteursPerdus:
            return False
        return True

    # ------------------------------------------------------------------ carte froide : scores de la fin, ou tous (case)
    def _refroidir(self, fin: bool, phase: str) -> None:
        """Ventilateurs à fond jusqu'à ce que la carte soit froide, puis rendus : le test se fait avec ceux de la carte.
        `fin` : score de la comparaison finale, toujours à froid ; les autres, seulement si la case est cochée.
        `phase` : le test qui suit, pour le rapport."""
        if self.soufflerie is None or not (fin or self.refroidir) or (de := self._temperature()) is None:
            return
        a, debut, v = de, self._maintenant(), None
        if de > config.REFROIDIE_C:
            self.observateur("refroidissement", True)
            try:
                if self.soufflerie.commencer(self._pendant):
                    a = self._attendre_froide(self.soufflerie.battement) or a
                    with contextlib.suppress(Exception):  # seulement pour le rapport
                        v = self.pilote.ventilateurs()
                else:
                    a = self._attendre_froide() or a
            finally:
                self.soufflerie.finir()
                self.observateur("refroidissement", False)
        r = {"phase": phase, "de": de, "a": a, "duree_s": round(self._maintenant() - debut), "vitesse": v and v.vitesse,
             "tours": v and v.tours, "rendus": not self.soufflerie.a_rendre,
             "raison": self.soufflerie.raison if de > config.REFROIDIE_C else DEJA_FROIDE}
        self.refroidissements.append(r)
        self.journal.ecrire(INFO, cle=REFROIDISSEMENT, valeur=r)

    def _passage_score(self, fin: bool) -> ResultatCharge | None:
        self._refroidir(fin, ORIGINE)
        return self.executer_charge(TypeCharge.SCORE, 0)

    def _temperature(self) -> float | None:
        t: float | None = self._insister(lambda: self.pilote.capteurs(0.0).temp_gpu, trt("température"))
        return t if t is not None and t >= config.TEMP_PLAUSIBLE_MIN else None

    def _assez_froide(self) -> bool:
        t = self._temperature()
        return t is None or t <= config.REFROIDIE_C

    def _attendre_froide(self, signe: Callable[[], None] = lambda: None) -> float | None:
        """La dernière température lue."""
        t = None
        ecoule = depuis = 0.0
        mini = float("inf")
        while ecoule < config.REFROIDIR_MAX_S:
            t = self._temperature()
            if t is None or t <= config.REFROIDIE_C:
                return t
            if t <= mini - 1.0:
                mini, depuis = t, ecoule
            elif ecoule - depuis >= config.REFROIDIR_PALIER_S:
                return t  # elle ne descendra pas plus bas (pièce chaude)
            self.horloge.avancer(1.0)
            self.systeme.au_repos(1.0)
            ecoule += 1.0
            self.battement()
            signe()
            if self.arret_urgence:
                raise ArretSecurite(tr(ARRET_DEMANDE))
            if self.pause_demandee:
                raise PauseDemandee(tr(PAUSE_IMMEDIATE))
            self._verifier_secteur()
        return t

    # ------------------------------------------------------------------ exécution d'une charge
    def _seuils(self) -> tuple[float, float, float]:
        t = self.options.temperatures
        indicatif = self.capacites is not None and self.capacites.point_chaud_indicatif
        return t.gpu, math.inf if indicatif else t.point_chaud, self.seuil_memoire

    def executer_charge(self, charge: TypeCharge, duree_s: float, index_outil: int = 0) -> ResultatCharge | None:
        outils = self.banc.pour(charge)
        if not outils:
            return None
        outil = outils[index_outil % len(outils)]
        res = ResultatCharge(charge, outil.description.nom, duree_s)
        t0 = self._maintenant()
        gpu_max, chaud_max, mem_max = self._seuils()
        pas_max = self.contexte.pas_echantillon_s
        ecoule = 0.0
        derniere_progression = 0.0
        t_progression = 0.0
        muet = 0.0
        depasse = 0.0
        fin_recue = False
        gen = outil.executer(charge, duree_s, self.contexte)
        try:
            for ev in gen:
                if isinstance(ev, Fin):
                    fin_recue = True
                    res.termine = not ev.plantage and ev.code_sortie == 0
                    res.plantage = ev.plantage
                    res.code_sortie = ev.code_sortie
                    res.score = ev.score
                    res.artefacts = ev.artefacts
                    res.erreurs_memoire = ev.erreurs_memoire
                    break
                assert isinstance(ev, Tic)
                # Les capteurs ne sont relevés qu'à chaque tic : le temps passé sans relevé compte comme muet. Un
                # à-coup isolé du PC est toléré, pas des relevés trop rares ni un long silence.
                en_retard = ev.dt > pas_max * 1.001
                if isinstance(self.horloge, HorlogeVirtuelle):
                    self.horloge.avancer(ev.dt)
                ecoule += ev.dt
                self.battement()
                try:
                    e = self.pilote.capteurs(ecoule)
                except CapteursMuets:
                    e = None
                if e is not None and (e.temp_gpu is None or e.temp_gpu < config.TEMP_PLAUSIBLE_MIN):
                    e = None  # sans température plausible, la mesure ne protège plus la carte : capteur muet
                if e is None or en_retard:
                    muet += ev.dt
                    if muet >= config.CAPTEURS_MUETS_S:
                        raise CapteursPerdus(tr(
                            "Les capteurs de la carte (température comprise) ne répondent plus : arrêt de sécurité, "
                            "réglages d'origine remis.") if e is None else tr(
                            "Les capteurs de la carte (température comprise) n'ont pas pu être relevés pendant "
                            "{duree} s ({outil}) : arrêt de sécurité, réglages d'origine remis.",
                            duree=f"{muet:.0f}", outil=outil.description.nom))
                else:
                    muet = 0.0
                if e is None:
                    res.lectures_muettes += 1
                    continue
                res.echantillons.append(e)
                trop = []
                if e.temp_gpu is not None and e.temp_gpu > gpu_max:
                    trop.append(f"GPU {e.temp_gpu:.0f} °C > {gpu_max:.0f} °C")
                if e.temp_point_chaud is not None and e.temp_point_chaud > chaud_max:
                    trop.append(tr("point chaud {temp} °C > {seuil} °C", temp=f"{e.temp_point_chaud:.0f}",
                                   seuil=f"{chaud_max:.0f}"))
                if e.temp_memoire is not None and e.temp_memoire > mem_max:
                    trop.append(tr("mémoire {temp} °C > {seuil} °C", temp=f"{e.temp_memoire:.0f}",
                                   seuil=f"{mem_max:.0f}"))
                depasse = depasse + ev.dt if trop else 0.0
                if depasse >= config.DEPASSEMENT_TEMP_S:
                    res.surchauffe = tr("température trop haute ({details})", details=liste(trop))
                    break
                if ev.progression > derniere_progression:
                    derniere_progression, t_progression = ev.progression, ecoule
                if (ecoule - t_progression >= config.BLOCAGE_S
                        or ecoule > 1.5 * max(duree_s, 60.0) + config.BLOCAGE_S):
                    res.bloque = True
                    break
                if self.arret_urgence:
                    raise ArretSecurite(tr(ARRET_DEMANDE))
                if self.pause_demandee:  # sans attendre la fin de l'essai (une validation dure jusqu'à 1 h)
                    raise PauseDemandee(tr(PAUSE_IMMEDIATE))
                self._verifier_secteur()
        except OutilInutilisable as e:
            # Problème de l'outil (fichier absent, lanceur périmé, autre carte chargée…), pas du réglage :
            # jamais compté comme instable.
            raise OutilEnPanne(tr("{outil} inutilisable : {erreur} Réglages d'origine remis ; rien n'est compté "
                                  "contre le réglage en cours.", outil=outil.description.nom, erreur=e)) from e
        finally:
            self._pendant(gen.close)  # un outil bloqué par un plantage peut mettre 20 s à se fermer
        if not fin_recue and not res.bloque and not res.surchauffe:
            res.sans_fin = True  # l'outil s'est arrêté sans fin normale ni code d'erreur
        if self.pause_demandee and (res.plantage or res.sans_fin or res.code_sortie):
            raise PauseDemandee(tr(PAUSE_IMMEDIATE))  # Windows qui s'éteint ferme aussi l'outil : pas un plantage
        # La fenêtre d'un test est là, sous les yeux de l'utilisateur : la fermer n'accuse pas le réglage (ni la carte,
        # pendant la mesure de référence). Une fenêtre noire le dit par son code ; une fenêtre de jeu s'arrête sans rien
        # dire, comme un plantage silencieux : seul le clavier ou la souris fait la différence.
        res.fenetre_fermee = (res.code_sortie & 0xFFFFFFFF == FENETRE_FERMEE
                              or res.sans_fin and self.systeme.entree_clavier_souris_depuis(t0))
        res.activite = self.systeme.activite_utilisateur_depuis(t0)
        res.autre_processus = self._pendant(lambda: self.systeme.autre_processus_gpu_depuis(t0))
        if res.autre_processus:
            res.autres_applications = tuple(getattr(self.systeme, "applications_ouvertes", ()))
        res.evenements.extend(self._evenements(t0))
        # Un plantage noté par Windows accuse d'abord le réglage, où que soit le jeu.
        if charge == TypeCharge.JEU and not res.evenements and self.systeme.jeu_sur_puce_integree_depuis(t0):
            raise JeuAilleurs(tr(JEU_AILLEURS))
        return res

    def _evenements(self, t0: float) -> list[str]:
        """Plantages du pilote ou erreurs matérielles notés par Windows depuis `t0`."""
        lus = self._pendant(lambda: self.systeme.evenements_depuis(t0))
        return [m for m in (motif_evenement(source, id_) for source, id_ in lus) if m]

    def _maintenant(self) -> float:
        carte = getattr(self.systeme, "carte", None)
        return carte.t if carte is not None else self.horloge.maintenant()

    # ------------------------------------------------------------------ plans de charges
    def plan(self, phase: str) -> list[tuple[TypeCharge, float]]:
        """Charges d'un essai, selon la phase et le MODE (SPEC.md §9.2).

        Un undervolt (modes 2 et 3) échoue quand la carte tourne au plus haut de sa courbe avec moins de
        tension : charge légère, score, transitions. La charge lourde la bride (puissance) loin de ce point :
        elle ne sert qu'à chauffer la carte avant les scores et à voir chaleur et watts, en court. Le mode
        overclocking seul garde la charge lourde entière (puissance relevée : c'est là qu'il chauffe).
        """
        d = config.DUREES[self.options.duree]
        n = d["repetitions" if phase == "gros" else "repetitions_fin"]
        uv = self.options.mode != Mode.OC or self.options.undervolting_seul()
        if phase in ("gros", "fin"):
            u = d[phase] / 3
            if not uv:
                return ([(TypeCharge.LOURDE, u)] + [(TypeCharge.SCORE, 0)] * n
                        + [(TypeCharge.LEGERE, u), (TypeCharge.CRENEAUX, u)])
            lourde = min(u, config.LOURDE_UV_S)
            reste = (u - lourde) / 2  # le temps gagné sur la charge lourde va aux charges haute fréquence
            return ([(TypeCharge.LOURDE, lourde)] + [(TypeCharge.SCORE, 0)] * n
                    + [(TypeCharge.LEGERE, u + reste), (TypeCharge.CRENEAUX, u + reste)])
        if phase in ("vram", config.PHASE_VRAM_COURTE):
            u = d["fin" if phase == "vram" else "gros"] / 2
            return [(TypeCharge.VRAM, u), (TypeCharge.LOURDE, u / 2)] + [(TypeCharge.SCORE, 0)] * n
        if phase == "mesure":
            if self.options.sans_perte():  # une petite perte ne se voit que sur une moyenne de plusieurs passages
                n = max(n, config.PASSAGES_UV)
            return [(TypeCharge.LOURDE, 120)] + [(TypeCharge.SCORE, 0)] * n + [(TypeCharge.LEGERE, 60)]
        if phase == "validation":
            if uv:
                # Contrôle de VRAM compris même sans réglage de la VRAM : à pleine fréquence et jamais bridé
                # (partie 5), il éprouve aussi le point du GPU. Charge lourde : un passage court par cycle.
                cycle = [TypeCharge.LEGERE, TypeCharge.SCORE, TypeCharge.CRENEAUX, TypeCharge.JEU,
                         TypeCharge.VRAM, TypeCharge.LOURDE]
                cycle = [c for c in cycle if self.banc.pour(c)]  # un outil absent ne compte pas dans la durée
                plan_uv: list[tuple[TypeCharge, float]] = []
                total_uv = 0.0
                while total_uv < d["validation"]:
                    for c in cycle:
                        duree = config.LOURDE_UV_S if c == TypeCharge.LOURDE else 300.0
                        plan_uv.append((c, duree))
                        total_uv += duree
                return plan_uv
            cycle = [TypeCharge.LOURDE, TypeCharge.LEGERE, TypeCharge.CRENEAUX, TypeCharge.JEU, TypeCharge.SCORE]
            if self.options.vram_active():
                cycle.append(TypeCharge.VRAM)
            cycle = [c for c in cycle if self.banc.pour(c)]
            plan: list[tuple[TypeCharge, float]] = []
            total = 0.0
            while total < d["validation"]:
                for c in cycle:
                    plan.append((c, 300.0))
                    total += 300.0
            return plan
        raise ValueError(phase)

    # ------------------------------------------------------------------ référence (§9 étape 4)
    def _charges_origine(self, chauffe_s: float, n: int, fin: bool = False) -> list[ResultatCharge]:
        """Chauffe, puis `n` passages du score et la charge légère, aux réglages d'origine déjà en place. `fin` : pour la
        comparaison finale, carte refroidie avant chaque passage, et pas de charge légère."""
        charges: list[ResultatCharge] = []
        for tentative in range(1 + config.ESSAIS_NON_CONCLUANTS_MAX):
            self._controles_avant_essai()
            try:
                brutes = [self.executer_charge(TypeCharge.LOURDE, chauffe_s)]
                brutes += [self._passage_score(fin) for _ in range(n)]
                scores = [c.score for c in brutes if c and c.score is not None]
                if len(scores) >= 2 and statistics.stdev(scores) / statistics.mean(scores) > 0.015:
                    brutes += [self._passage_score(fin) for _ in range(max(5, n + 2) - n)]
                for _ in range(config.PASSAGES_EN_PLUS):
                    if manque_un_passage([c for c in brutes if c]):
                        brutes.append(self._passage_score(fin))
                if not fin:
                    brutes.append(self.executer_charge(TypeCharge.LEGERE, 60))
            except CapteursPerdus:  # à-coup du PC aux réglages d'origine : la mesure est refaite
                if tentative == config.ESSAIS_NON_CONCLUANTS_MAX or not self._carte_repond():
                    raise
                continue
            charges = [c for c in brutes if c]
            jug = juger(self.marque, charges, score_attendu=None, t=config.T_MIN, frequence_visee=None)
            if jug.verdict == Verdict.INSTABLE:
                raise ArretSecurite(suite(tr("La carte n'est pas stable à ses réglages d'origine ({raisons}). Aucun "
                                             "réglage ne sera recherché.", raisons=phrases(jug.motifs)),
                                          self._remarquer_pate(*pate_thermique.mesurer(charges))))
            if jug.verdict == Verdict.NON_CONCLUANT and jug.environnement:
                if tentative == config.ESSAIS_NON_CONCLUANTS_MAX:
                    raise PauseDemandee(suite(
                        tr("La mesure de référence n'a rien pu prouver 3 fois de suite ({raisons}).",
                           raisons=phrases(jug.causes)), tr(CONSEIL_ENVIRONNEMENT)))
                continue
            break
        return charges

    def _passages_reference(self) -> int:
        return max(config.PASSAGES_UV if self.options.sans_perte() else 3, config.DUREES[self.options.duree]["repetitions"])

    def _origine_fraiche(self, mesurer: bool) -> dict[str, float | None] | None:
        """Les scores d'origine auxquels comparer la mesure finale, mesurés juste avant elle, carte refroidie avant chaque
        passage comme pour elle (demande de l'utilisateur, 01/01/2027) : un score à froid ne se compare qu'à un score à
        froid. Pas pour la validation (`mesurer` faux), faite à chaud. Sans refroidissement : mode 3 seulement.

        Mode 3 : la carte aux réglages d'origine, mesurée il y a moins de `FRAICHEUR_ORIGINE_S` (`mesurer` : sinon elle est
        remesurée). Le score d'une carte change tout seul d'une heure à l'autre (1777 puis 1803 sur la RTX 5070, sans aucun
        réglage) : comparée à une mesure trop ancienne, la perte cherchée, trois fois plus petite, ne se voit pas."""
        sans_perte = self.options.sans_perte()
        if not (sans_perte if self.soufflerie is None else mesurer):
            return None
        age = self._maintenant() - self._origine_t
        if mesurer and (self._origine is None or sans_perte and not 0 <= age < config.FRAICHEUR_ORIGINE_S):
            self.observateur("etape", ETAPE_REFERENCE)
            sc = passages_compares(self._charges_origine(120, self._passages_reference(), fin=True))
            self._noter_origine_mesuree(sc)
            self.observateur("etape", ETAPE_REVALIDATION if self.options.revalider is not None else ETAPE_FIN)
        return self._origine

    def _noter_origine_mesuree(self, sc: list[ResultatCharge]) -> None:
        scores = [c.score for c in sc if c.score is not None]
        self._origine_t = self._maintenant()
        self._origine = dict(zip(ORIGINE_MESUREE, (
            statistics.fmean(scores), _moy([c.moyenne("puissance_w") for c in sc]), _moy([c.median("freq_gpu") for c in sc]),
            _moy([c.median("tension_mv") for c in sc])), strict=True)) if scores else None

    def mesurer_reference(self) -> Reference:
        if self.reference is not None:
            return self.reference
        self.observateur("etape", ETAPE_REFERENCE)
        n = self._passages_reference()
        charges = self._charges_origine(180, n)
        sc = passages_compares(charges)
        scores = [c.score for c in sc if c.score is not None]
        if not scores:
            raise ArretRecherche(tr("Aucun score n'a pu être mesuré."))
        lg = [c for c in charges if c.charge == TypeCharge.LEGERE]
        tout = list(charges)
        f_hautes: dict[str, float] = {}
        for type_ in CHARGES_HAUTES:
            libres = [c.median_non_bridee("freq_gpu") for c in charges
                      if c.charge == type_ and c.fraction_bridee() <= config.FRACTION_BRIDEE_MAX]
            f = _moy(libres)
            if f:
                f_hautes[type_.value] = f
        chaud, ecart = pate_thermique.mesurer(charges)
        ref = Reference(
            scores=scores, score=statistics.fmean(scores), t=variation_normale(scores),
            puissance_w=_moy([c.moyenne("puissance_w") for c in sc]),
            f_score=_moy([c.median("freq_gpu") for c in sc]) or 0.0,
            f_legere=_moy([c.median("freq_gpu") for c in lg]) or 0.0,
            freq_vram_legere=_moy([c.median("freq_vram") for c in lg]),
            temp_max_gpu=_max([c.maximum("temp_gpu") for c in tout]),
            temp_max_memoire=_max([c.maximum("temp_memoire") for c in tout]),
            temp_max_point_chaud=_max([c.maximum("temp_point_chaud") for c in tout]),
            tension_mv=_moy([c.median("tension_mv") for c in sc]),
            f_hautes=f_hautes, point_chaud=chaud, ecart_point_chaud=ecart,
        )
        self.reference = ref
        self._convertir()
        if self.refroidir or self.soufflerie is None:  # sinon mesurée à chaud : refaite à froid avant la mesure finale
            self._noter_origine_mesuree(sc)
        self.journal.ecrire(REFERENCE, reference=asdict(ref))
        return ref

    def preparer_seuils(self) -> None:
        ref = self.reference
        assert ref is not None and self.capacites is not None
        self.seuil_memoire = config.seuil_memoire(self.options.temperatures, ref.temp_max_memoire,
                                                  self.capacites.limite_temp_memoire)
        t = self.options.temperatures
        if ref.temp_max_gpu is not None and ref.temp_max_gpu > t.gpu - 2 and self.options.mode != Mode.UV:
            raise ArretSecurite(tr(
                "La carte atteint déjà {temp} °C aux réglages d'origine (seuil {seuil} °C) : refroidissement "
                "insuffisant. Seul le mode 3 (undervolting) est permis.",
                temp=f"{ref.temp_max_gpu:.0f}", seuil=f"{t.gpu:.0f}"))

    # ------------------------------------------------------------------ un essai (§8 boucle)
    @staticmethod
    def _cle(reglage: Reglage, phase: str) -> str:
        return reglage.cle() + (f"|{phase}" if phase in (*PHASES_SEPAREES, config.PHASE_VRAM_COURTE) else "")

    def essai(self, reglage: Reglage, phase: str = "gros", score_minimum: float | None = None) -> ResultatEssai:
        # Un réglage interrompu par un arrêt brutal est instable pour toutes les phases.
        if reglage.cle() in self.instables_reprise:
            return self.instables_reprise[reglage.cle()]
        cle = self._cle(reglage, phase)
        if phase == config.PHASE_VRAM_COURTE and cle not in self.cache and reglage.cle() in self.cache:
            cle = reglage.cle()  # déjà passé par un essai long (jamais l'inverse)
        if cle in self.cache:
            self._respecter_puissance(reglage, self.cache[cle].puissance_max)  # refus relu dans le journal
            return self.cache[cle]
        assert self.garde is not None and self.reference is not None
        tentatives: list[ResultatEssai] = []
        r: ResultatEssai | None = None
        for _tentative in range(1 + config.ESSAIS_NON_CONCLUANTS_MAX):
            r, jug = self._tentative(reglage, phase, score_minimum)
            tentatives.append(r)
            derniere = len(tentatives) == 1 + config.ESSAIS_NON_CONCLUANTS_MAX
            if derniere and r.verdict == Verdict.NON_CONCLUANT and all(t.revenu for t in tentatives):
                # §10.2 : réglages revenus à l'origine sans événement, encore et encore → instable.
                r.verdict = Verdict.INSTABLE
                r.motifs.append(tr("la même chose 3 fois de suite : ce réglage est compté instable"))
            self._noter_verdict(r)
            # Un plafond déjà respecté pendant cette recherche, puis dépassé une fois (pilote qui vient de redémarrer) :
            # l'essai ne prouve rien et il est refait, la recherche n'est pas perdue.
            if jug is not None and jug.plafond_depasse and not any(
                    e.stable and e.reglage.get("plafond_gpu_mhz") for e in self.historique):
                raise ArretSecurite(tr(
                    "Le pilote n'applique pas le plafond de fréquence demandé ({raisons}) : l'undervolting est "
                    "impossible sur cette carte avec ce pilote. Réglages d'origine remis.",
                    raisons=phrases(jug.motifs)))
            # (Dérangé : ce test-là a déjà été refait plusieurs fois de suite par `_executer_plan`.)
            if r.verdict != Verdict.NON_CONCLUANT or r.point_non_atteint or jug is not None and jug.derange:
                break
        assert r is not None
        if all(t.puissance_max is not None for t in tentatives):  # refusée à chaque fois : pas un à-coup du pilote
            self._respecter_puissance(reglage, r.puissance_max)
        if r.verdict == Verdict.NON_CONCLUANT and r.environnement:
            # §10.3 : la recherche se met en pause avec une explication.
            # (Point non atteint, relecture refusée, température qui dérive : refaire ne changerait rien ; le
            # réglage reste « non concluant » et n'est jamais retenu.)
            raise self._pause_environnement(jug.causes if jug is not None else r.motifs)
        self.cache[cle] = r
        return r

    def _respecter_puissance(self, reglage: Reglage, permise: int | None) -> None:
        """La limite de puissance de ce réglage dépasse celle que la carte permet : elle n'est plus jamais demandée, et la
        recherche reprend avec celle-là. Elle ne s'arrête pas : à la même consommation, la carte peut encore monter plus
        haut en fréquence (demande de l'utilisateur, 30/12/2026)."""
        assert self.bornes is not None
        cle = next((c for c in PUISSANCES if c in reglage), None)
        if permise is None or cle is None or reglage[cle] <= permise:
            return
        plage = self.bornes.plages[cle]
        self.bornes.plages[cle] = replace(plage, max=min(plage.max, permise))
        self._puissances_refusees.add(cle)
        self._dire_puissance_fixe()
        raise PuissanceLimitee

    def _dire_puissance_fixe(self) -> None:
        """Mode 1, limite de puissance que la carte ne laisse pas monter : le rapport le dit."""
        assert self.bornes is not None and self.origine is not None and self.capacites is not None
        if (self.options.mode != Mode.OC or self.options.autoriser_puissance_pct is not None
                or not self.options.coeur_actif()):  # laissée à l'origine exprès
            return
        cle = next((c for c in PUISSANCES if self.capacites.disponible(c)), None)
        texte = tr("La limite de puissance de cette carte ne peut pas être relevée : Gpu-auto-tweak la respecte, et cherche "
                   "des fréquences plus hautes avec la même consommation.")
        if cle and self.bornes.plages[cle].max <= self.origine[cle] and texte not in self.avertissements:
            self.avertissements.append(texte)

    def _dire_point_chaud(self) -> None:
        """Remarque sur la pâte thermique, dans le rapport et dans la fenêtre ; effacée si l'écart est redevenu normal."""
        assert self.reference is not None
        if texte := self._remarquer_pate(self.reference.point_chaud, self.reference.ecart_point_chaud):
            self.avertissements.append(texte)

    def _remarquer_pate(self, chaud: float | None, ecart: float | None) -> str:
        if chaud is None or ecart is None:
            return ""
        assert self.info is not None
        with contextlib.suppress(OSError):  # disque plein : une remarque n'arrête rien
            pate_thermique.noter(self.dossier, self.info.carte(), chaud, ecart)
        return pate_thermique.remarque(chaud, ecart)

    @staticmethod
    def _pause_environnement(causes: list[str]) -> PauseDemandee:
        return PauseDemandee(suite(tr("Les tests ont été dérangés trop de fois de suite ({raisons}).", raisons=phrases(causes)),
                                   tr(CONSEIL_ENVIRONNEMENT)))

    def _tentative(self, reglage: Reglage, phase: str,
                   score_minimum: float | None) -> tuple[ResultatEssai, Jugement | None]:
        """Une application du réglage : journal, écriture, charges, remise de l'origine. Pas de verdict écrit."""
        assert self.garde is not None
        origine_mesuree = self._origine_fraiche(phase == "mesure") if phase in PHASES_SEPAREES else None
        self._controles_avant_essai()
        self._numero += 1
        n = self._numero
        self.garde.valider(reglage, n)  # un refus est journalisé et arrête la recherche (erreur de stratégie)
        self.journal.ecrire(ESSAI_PREVU, essai=n, reglage=reglage.en_dict(), phase=phase)
        self.observateur("essai", {"numero": n, "reglage": reglage, "phase": phase})
        ecr = self.garde.appliquer(reglage, essai=n)
        self.observateur("ecriture", ecr)
        if not ecr.conforme:
            if not self.garde.derniere_restauration_ok:
                self._restaurer_ou_arreter("refus du pilote")
            return ResultatEssai(n, reglage, Verdict.NON_CONCLUANT, [ecr.motif], phase=phase, relecture=True,
                                 puissance_max=ecr.puissance_max), None
        t0 = self._maintenant()
        try:
            plan = self.plan(phase)
            self._phase = phase
            charges = self._executer_plan(plan, ecr.applique, self._deja_passes(plan, reglage) if phase == "validation" else 0,
                                          fin=phase == "mesure")
        except (PauseDemandee, OutilEnPanne):
            self._abandonner(n, reglage, phase, ecr.applique)
            if phase == "validation":
                self._garder_les_passes(plan, reglage)
            raise
        except CapteursPerdus as e:
            return self._carte_perdue(n, reglage, phase, ecr.applique, t0, e), None
        # L'origine est remise et relue AVANT le verdict, même pour un essai stable.
        self._restaurer_ou_arreter(f"fin de l'essai {n}")
        courte = phase != "validation"
        jug = self._juger(reglage, charges, score_minimum, serie_courte=courte,
                          attendu=(origine_mesuree or {}).get("score"))
        sc = passages_compares(charges) if courte else [c for c in charges if c.charge == TypeCharge.SCORE]
        lg = [c for c in charges if c.charge == TypeCharge.LEGERE]
        scores = [c.score for c in sc if c.score is not None]
        r = ResultatEssai(
            n, reglage, jug.verdict, jug.motifs,
            score=statistics.fmean(scores) if scores else None,
            puissance_w=_moy([c.moyenne("puissance_w") for c in sc]),
            temp_max=_max([c.maximum("temp_gpu") for c in charges]),
            freq_score=_moy([c.median("freq_gpu") for c in sc]),
            freq_legere=_moy([c.median("freq_gpu") for c in lg]),
            tension_mv=_moy([c.median("tension_mv") for c in sc]),
            thermique=jug.thermique, point_non_atteint=jug.point_non_atteint, phase=phase,
            applique=ecr.applique, environnement=jug.environnement, revenu=jug.revenu, memoire=jug.memoire,
            origine_mesuree=origine_mesuree)
        return r, jug

    def _carte_perdue(self, n: int, reglage: Reglage, phase: str, applique: Reglage | None, t0: float,
                      cause: CapteursPerdus) -> ResultatEssai:
        """La carte n'a plus répondu pendant un essai. Origine remise d'abord ; si elle répond de nouveau, c'était
        le plus souvent un plantage du pilote : instable si Windows l'a noté, sinon refait (3 fois au plus, puis
        instable). Si elle reste muette, la recherche s'arrête."""
        self._restaurer_ou_arreter(f"carte muette pendant l'essai {n}")
        if not self._carte_repond():
            raise cause
        evenements = self._evenements(t0)
        if evenements:
            return ResultatEssai(n, reglage, Verdict.INSTABLE,
                                 [tr("la carte n'a plus répondu : {raisons}", raisons=liste(evenements))],
                                 phase=phase, applique=applique)
        return ResultatEssai(n, reglage, Verdict.NON_CONCLUANT, [tr("la carte n'a plus répondu pendant le test")],
                             phase=phase, applique=applique, revenu=True)

    def _abandonner(self, n: int, reglage: Reglage, phase: str, applique: Reglage | None) -> None:
        """Pause ou outil en panne pendant un essai : origine remise et relue, puis l'essai est clos « non concluant,
        empêché » (comme une activité au clavier) : la reprise le refait au lieu de le compter instable."""
        self._restaurer_ou_arreter(f"pause pendant l'essai {n}")
        self._noter_verdict(ResultatEssai(n, reglage, Verdict.NON_CONCLUANT, [tr(MOTIF_PAUSE)], phase=phase,
                                          applique=applique, environnement=True))

    def _garder_les_passes(self, plan: list[tuple[TypeCharge, float]], reglage: Reglage) -> None:
        """Test long interrompu par une pause : ceux de ses tests qui sont finis et stables ne seront pas refaits (un plantage,
        lui, ne laisse rien)."""
        faits, charges = self._avancee
        if (faits > self._deja_passes(plan, reglage)
                and self._juger(reglage, charges, None, serie_courte=False).verdict == Verdict.STABLE):
            passes = [c.value for c, _ in plan[:faits]]
            self.validations_entamees[reglage.cle()] = passes
            self.journal.ecrire(INFO, cle=VALIDATION_ENTAMEE, reglage=reglage.en_dict(), valeur=passes)

    def _deja_passes(self, plan: list[tuple[TypeCharge, float]], reglage: Reglage) -> int:
        passes = self.validations_entamees.get(reglage.cle(), [])
        # Plan changé depuis (jeu écarté…) : tout est refait. Il reste toujours au moins un test.
        return min(len(passes), len(plan) - 1) if passes == [c.value for c, _ in plan[:len(passes)]] else 0

    def _noter_verdict(self, r: ResultatEssai) -> None:
        d = r.en_dict()
        d.pop("numero")
        self.journal.ecrire(VERDICT, essai=r.numero, **d)
        self.historique.append(r)
        self.observateur("verdict", r)

    def _controles_avant_essai(self) -> None:
        assert self.info is not None
        if self.arret_urgence:
            raise ArretSecurite(tr(ARRET_DEMANDE))
        if self.pause_demandee:
            raise PauseDemandee(tr("Pause demandée : réglages d'origine remis. Reprise possible plus tard."))
        self._verifier_secteur()
        v = self._insister(self.pilote.version_pilote, trt("version du pilote"))
        if v != self.info.pilote_version:
            raise PiloteChange(tr(PILOTE_A_CHANGE, avant=self.info.pilote_version, apres=v))

    def _verifier_secteur(self) -> None:
        """Portable débranché : la carte ralentit, et son score qui baisse accuserait le réglage à tort."""
        if self.systeme.sur_batterie():
            raise PauseDemandee(suite(tr(DEBRANCHE), tr(PAUSE_IMMEDIATE)))

    def _executer_plan(self, plan: list[tuple[TypeCharge, float]], applique: Reglage | None,
                       deja: int = 0, fin: bool = False) -> list[ResultatCharge]:
        """`deja` : combien de tests du plan étaient finis avant une pause. `fin` : mesure finale, voir `_refroidir`."""
        charges: list[ResultatCharge] = []
        self._avancee = (deja, charges)
        nr = self.garde.non_relisibles if self.garde else ()
        a_faire = [(i, type_, duree, duree) for i, (type_, duree) in enumerate(plan)][deja:]
        if deja:  # carte froide : chauffée d'abord ; et la fréquence visée ne se vérifie qu'en charge légère
            if a_faire[0][1] != TypeCharge.LOURDE:
                a_faire.insert(0, (deja, TypeCharge.LOURDE, *(config.CHAUFFE_REPRISE_S,) * 2))
            if not any(a[1] == TypeCharge.LEGERE for a in a_faire):
                a_faire.append((len(plan), TypeCharge.LEGERE, *(config.LEGERE_REPRISE_S,) * 2))
        en_plus = config.PASSAGES_EN_PLUS
        refaits = 0
        while a_faire:
            i, type_, duree, reste = a_faire.pop(0)
            self._avancee = (min(i, len(plan)), charges)
            if type_ == TypeCharge.SCORE and not duree:  # pas dans la validation : elle cherche des plantages, carte chaude
                self._refroidir(fin, self._phase)
            t0 = self._maintenant()
            res = self.executer_charge(type_, duree, index_outil=i)
            if res is None:
                continue
            passage = self._maintenant() - t0
            if applique is not None:
                relu = self._insister(self.pilote.lire_reglage, trt("réglages"))
                res.reglage_revenu = any(relu[k] != applique[k] for k in applique if k not in nr)
            if res.derangee and not res.reglage_revenu and not self._accuse(res):
                # Seul ce test est refait, pas tout l'essai : une application ouverte au milieu de la validation faisait
                # recommencer une demi-heure de tests.
                if refaits < config.REFAIRE_CHARGE_MAX:
                    refaits += 1
                    self.journal.ecrire(INFO, cle="test_refait", valeur=type_.value)
                    self._controles_avant_essai()
                    a_faire.insert(0, (i, type_, duree, reste))
                    continue
                charges.append(res)
                break
            refaits = 0
            # Un benchmark s'arrête tout seul (Blender : 34 s de rendu sur la RTX 5070) : il tourne en boucle jusqu'à la
            # durée prévue. Un passage de plus seulement s'il y tient à peu près. `duree` reste entière : elle sert
            # aussi de délai avant de déclarer l'outil bloqué.
            if (type_ in BENCHMARKS and passage >= config.PASSAGE_MIN_S and reste - passage >= passage / 2
                    and (type_ != TypeCharge.SCORE or res.score is not None)):
                a_faire.insert(0, (i, type_, duree, reste - passage))
            charges.append(res)
            if res.plantage or res.bloque or res.surchauffe or res.erreurs_memoire or res.evenements \
                    or res.reglage_revenu or res.sans_fin or res.code_sortie:
                break  # inutile de continuer : l'essai est déjà instable ou à refaire
            # Fin d'une série de scores (durée 0 ; pas la validation) : trop peu de passages valables pour une moyenne sûre.
            if (type_ == TypeCharge.SCORE and not duree and res.score is not None and en_plus
                    and not (a_faire and a_faire[0][1] == TypeCharge.SCORE) and manque_un_passage(charges)):
                en_plus -= 1
                a_faire.insert(0, (i, type_, 0.0, 0.0))
            if not a_faire and applique is not None and self.options.mode == Mode.OC:
                # Limite de puissance si basse que même la charge légère est freinée : seul le contrôle de la mémoire, qui
                # consomme le moins, laisse encore la carte monter tout en haut de sa courbe.
                # (AMD ne dit pas quand la carte est freinée : toujours, dès que la tension est baissée.)
                legeres = [c for c in charges if c.charge == TypeCharge.LEGERE]
                assert self.origine is not None
                baissee = applique.get("tension_gpu", 0) < self.origine.get("tension_gpu", 0)
                if (legeres and (baissee or all(c.fraction_bridee() > config.FRACTION_BRIDEE_MAX for c in legeres))
                        and not any(c.charge == TypeCharge.VRAM for c in charges)):
                    d = legeres[0].duree_prevue
                    a_faire.append((len(plan), TypeCharge.VRAM, d, d))
                    plan = [*plan, (TypeCharge.VRAM, d)]
        return charges

    def _accuse(self, c: ResultatCharge) -> bool:
        """Ce test à lui seul montre que le réglage est instable (plantage, erreurs de mémoire…)."""
        return juger(self.marque, [c], score_attendu=None, t=config.T_MIN, frequence_visee=None).verdict == Verdict.INSTABLE

    def _juger(self, reglage: Reglage, charges: list[ResultatCharge], score_minimum: float | None,
               serie_courte: bool = True, attendu: float | None = None) -> Jugement:
        ref = self.reference
        assert ref is not None
        plafond = None
        if self.marque == Marque.NVIDIA and reglage.get("plafond_gpu_mhz"):
            plafond = float(reglage["plafond_gpu_mhz"])
        return juger(self.marque, charges, score_attendu=attendu or ref.score, t=ref.t,
                     frequence_visee=self.frequence_visee(reglage), score_minimum=score_minimum, plafond=plafond,
                     serie_courte=serie_courte, puissance_respectee=self.options.mode == Mode.OC)

    def frequence_visee(self, r: Reglage) -> dict[TypeCharge, float] | None:
        """Fréquence que chaque charge haute fréquence doit atteindre avec ce réglage : sa fréquence non
        bridée à l'origine, décalée du réglage (et plafonnée). Il suffit qu'une charge non bridée l'atteigne."""
        ref = self.reference
        assert ref is not None and self.origine is not None
        bases = ref.frequences_hautes()
        if self.marque == Marque.NVIDIA:
            d = r["decalage_gpu_mhz"]
            if r["plafond_gpu_mhz"]:
                return {c: float(min(r["plafond_gpu_mhz"], f + d)) for c, f in bases.items()}
            return {c: f + d for c, f in bases.items()}
        o = self.origine
        if r["freq_max_gpu"] == o["freq_max_gpu"]:
            return None  # fréquence d'origine : rien de particulier à atteindre
        # Même calcul en valeur absolue (RDNA2/3) ou en décalage (RDNA4) : écart à l'origine.
        return {c: f + (r["freq_max_gpu"] - o["freq_max_gpu"]) for c, f in bases.items()}

    # ------------------------------------------------------------------ calibration de l'unité VRAM (§2.2)
    def calibrer_vram(self, parametre: str) -> float | None:
        """Mesure l'unité du réglage VRAM. C'est un essai comme un autre : journalisé avant l'écriture, jugé,
        origine remise avant le verdict (un plantage ici est vu par la reprise et la tâche de démarrage), refait s'il n'a
        rien pu prouver (une application ouverte pendant ces 30 s ferait sinon perdre tout le gain de la mémoire)."""
        if self.facteur_vram is not None:
            return self.facteur_vram
        assert self.garde and self.reference and self.origine and self.bornes
        ref = self.reference
        p = self.bornes.plages[parametre]
        petit = min(100, p.max - self.origine[parametre])
        if petit <= 0 or ref.freq_vram_legere is None:
            return None
        r = self.origine.avec(**{parametre: self.origine[parametre] + petit})
        facteur = None
        if r.cle() in self.instables_reprise:
            self.avertissements.append(trt("La mesure de l'unité VRAM a été interrompue par un arrêt brutal : réglage "
                                           "de la VRAM désactivé par prudence."))
            self.journal.ecrire(INFO, cle="facteur_vram", valeur=None)
            return None
        for _tentative in range(1 + config.ESSAIS_NON_CONCLUANTS_MAX):
            res, causes, mesure = self._essai_unite_vram(r, ref)
            self._noter_verdict(res)
            if res.verdict != Verdict.NON_CONCLUANT:
                break
        if res.environnement:
            raise self._pause_environnement(causes)
        if res.stable and mesure is not None:
            brut = (mesure - ref.freq_vram_legere) / petit
            for candidat in (0.5, 1.0, 2.0):
                if abs(brut - candidat) <= 0.1 * candidat:
                    facteur = candidat
        self.journal.ecrire(INFO, cle="facteur_vram", valeur=facteur)
        if facteur is None:
            self.avertissements.append(tr("L'unité du réglage de la VRAM n'a pas pu être confirmée : réglage de la "
                                          "VRAM désactivé par prudence."))
        self.facteur_vram = facteur
        return facteur

    def _essai_unite_vram(self, r: Reglage, ref: Reference) -> tuple[ResultatEssai, list[str], float | None]:
        """Une application du petit réglage de VRAM → verdict (pas encore écrit), causes, fréquence mesurée."""
        assert self.garde is not None
        self._controles_avant_essai()
        self._numero += 1
        n = self._numero
        self.garde.valider(r, n)
        self.journal.ecrire(ESSAI_PREVU, essai=n, reglage=r.en_dict(), phase=PHASE_CALIBRATION)
        self.observateur("essai", {"numero": n, "reglage": r, "phase": PHASE_CALIBRATION})
        ecr = self.garde.appliquer(r, essai=n)
        if not ecr.conforme:
            if not self.garde.derniere_restauration_ok:
                self._restaurer_ou_arreter("mesure de l'unité VRAM")
            return (ResultatEssai(n, r, Verdict.NON_CONCLUANT, [ecr.motif], phase=PHASE_CALIBRATION, relecture=True),
                    [], None)
        t0 = self._maintenant()
        try:
            c = self.executer_charge(TypeCharge.LEGERE, 30)
        except (PauseDemandee, OutilEnPanne):
            self._abandonner(n, r, PHASE_CALIBRATION, ecr.applique)
            raise
        except CapteursPerdus as e:
            return self._carte_perdue(n, r, PHASE_CALIBRATION, ecr.applique, t0, e), [], None
        self._restaurer_ou_arreter("fin de la mesure de l'unité VRAM")
        jug = juger(self.marque, [c] if c else [], score_attendu=None, t=ref.t, frequence_visee=None)
        return (ResultatEssai(n, r, jug.verdict, jug.motifs, phase=PHASE_CALIBRATION, applique=ecr.applique,
                              environnement=jug.environnement), jug.causes, c.median("freq_vram") if c else None)

    # ------------------------------------------------------------------ marges et validation (§8.3)
    def valider_final(self, strat: Any, dernier: Reglage,
                      marges: bool = True) -> tuple[Reglage | None, ResultatEssai | None]:
        """Marges, mesure finale puis validation longue. La mesure (quelques minutes) passe d'abord : un réglage qui manque
        le but du mode (trop de watts, trop lent) est corrigé avant la validation, qui dure des heures. Un échec fait
        reculer d'un pas fin vers l'origine, 3 fois, puis de 2, 4, 8… pas (`_reculer`). Sans marges : revalidation d'un réglage déjà validé (ses
        marges sont déjà prises)."""
        final = strat.marges(dernier) if marges else dernier
        jeu_verifie = False
        reculs = 0
        reculs_puissance = 0
        # Mémoire écartée après 3 échecs, alors que rien ne l'accusait forcément (RTX 5070, 31/12/2026 : stable à +3000,
        # perdue à cause du cœur). Le cœur échoue aussi sans elle : elle est innocente et revient. Il réussit sans
        # elle : elle est essayée une dernière fois avec lui.
        ecartee: Reglage | None = None
        for _tour in range(4 * (config.RECULS_VALIDATION_MAX + config.RECULS_PUISSANCE_MAX + 1)):
            if final is None or final == self.origine:
                return None, None
            mesure = echec = self.essai(final, "mesure")
            if mesure.stable:
                ajuste = strat.verifier_final(final, mesure)  # ex. perte de performance du mode 3
                if ajuste is None:
                    return None, None
                if ajuste != final:
                    final = ajuste
                    continue
                if not jeu_verifie:
                    self._verifier_jeu()
                    jeu_verifie = True
                echec = self.essai(final, "validation")
                if echec.stable:
                    return self._rendre_la_memoire(strat, final, mesure, ecartee)
            # Trop chaud avec une limite de puissance relevée (mode 1) : c'est la puissance qu'il faut baisser,
            # pas la fréquence (une carte bridée par la puissance chaufferait autant).
            if echec.thermique and reculs_puissance < config.RECULS_PUISSANCE_MAX:
                moins_chaud = strat.reculer_puissance(final)
                if moins_chaud is not None:
                    reculs_puissance += 1
                    final = moins_chaud
                    continue
            reculs += 1
            final, essaye = self._reculer(strat, final, echec.memoire, reculs), final
            if final is not None:
                cle = strat.cle_memoire
                if ecartee is not None and essaye[cle] == self.origine[cle]:
                    final, ecartee = final.avec(**{cle: ecartee[cle]}), None
                elif essaye[cle] != self.origine[cle] == final[cle]:
                    ecartee = strat.reculer(essaye, echec.memoire)
            if final is None:
                strat.explication = suite(
                    tr("Le test long échoue même sans baisser la tension : le problème ne vient sans doute pas du "
                       "réglage.") if self.options.sans_perte() and strat.tension_d_origine(essaye)
                    else strat.explication or tr("Le test long a échoué même avec le réglage le plus doux : aucun "
                                                 "réglage n'est assez sûr sur cette carte."),
                    dernier_echec(echec.motifs))
        return None, None

    def _rendre_la_memoire(self, strat: Any, final: Reglage, mesure: ResultatEssai,
                           ecartee: Reglage | None) -> tuple[Reglage, ResultatEssai]:
        """Mode 1 : le cœur vient de réussir le test long sans la mémoire. Avec elle, si la carte va plus vite et passe aussi le
        test long, elle est gardée ; sinon, le réglage déjà validé reste."""
        cle = strat.cle_memoire
        if (ecartee is None or self.options.mode != Mode.OC or mesure.score is None or self.reference is None
                or not final[cle] == self.origine[cle] != ecartee[cle]):  # type: ignore[index]
            return final, mesure
        avec = final.avec(**{cle: ecartee[cle]})
        e = self.essai(avec, "mesure")
        if (e.stable and e.score is not None and e.score > mesure.score * (1 + self.reference.t / 2)
                and strat.verifier_final(avec, e) == avec and self.essai(avec, "validation").stable):
            return avec, e
        return final, mesure

    def _verifier_jeu(self) -> None:
        """Le jeu ne sert qu'au test long : une course d'abord aux réglages d'origine. S'il ne marche pas même là, c'est lui
        qui est écarté (il est facultatif) ; sinon chaque réglage serait accusé à sa place (jusqu'à la v0.1.1-demo5)."""
        if not self.banc.pour(TypeCharge.JEU):
            return
        self._controles_avant_essai()
        raison = tr("Le jeu de test ne marche pas sur ce PC, même aux réglages d'origine : le test long s'est fait sans lui.")
        try:
            c = self.executer_charge(TypeCharge.JEU, VERIFICATION_JEU_S)
        except JeuAilleurs as e:
            rate, raison = True, suite(str(e), tr("Le test long s'est fait sans lui."))
        except OutilEnPanne:
            rate = True
        else:
            rate = c is not None and not c.fenetre_fermee and bool(
                c.plantage or c.bloque or c.sans_fin or c.code_sortie)
        if rate:
            self.banc.outils = [o for o in self.banc.outils if TypeCharge.JEU not in o.description.charges]
            self.avertissements.append(raison)
        self.journal.ecrire(INFO, cle="jeu_verifie", valeur=not rate)

    def _reculer(self, strat: Any, r: Reglage, memoire: bool, reculs: int) -> Reglage | None:
        """Réglage suivant après `reculs` échecs de suite. Les premiers ne coûtent qu'un pas fin. Ensuite, la carte est bien
        plus fragile en continu que pendant les essais courts (RTX 5070, 29/12/2026 : 4 échecs, toute la recherche perdue) :
        des reculs qui doublent trouvent en peu de tests longs un réglage qui tient. Jamais l'origine elle-même."""
        abandonne, suivant = strat.undervolt_abandonne, r
        reculs -= strat.reculs_oublies
        for _ in range(2 ** max(0, reculs - config.RECULS_VALIDATION_MAX)):
            essai = strat.reculer(suivant, memoire, dernier=reculs >= config.RECULS_VALIDATION_MAX)
            if essai is None or essai == self.origine:
                break
            suivant = essai
        if strat.undervolt_abandonne and not abandonne:
            strat.reculs_oublies += reculs
        return None if suivant == r else suivant

    # ------------------------------------------------------------------ déroulé complet
    def _chercher_et_valider(self, strat: Any) -> tuple[Reglage | None, ResultatEssai | None]:
        assert self.bornes is not None
        if self.options.revalider is not None:
            self.observateur("etape", ETAPE_REVALIDATION)
            r = Reglage(self.options.revalider)
            for cle in self._puissances_refusees:
                r = r.avec(**{cle: min(r[cle], self.bornes.plages[cle].max)})
            return self.valider_final(strat, r, marges=False)
        self.observateur("etape", "Recherche à gros pas puis à pas fins")
        dernier = strat.rechercher()
        if dernier is None or dernier == self.origine:
            return None, None
        self.observateur("duree_validation", sum(d for _, d in self.plan("validation")))
        self.observateur("etape", ETAPE_FIN)
        return self.valider_final(strat, dernier)

    def rechercher(self) -> ResultatRecherche:
        from .strategies import strategie_pour

        res = ResultatRecherche(statut="aucun", mode=self.options.mode, refroidissements=self.refroidissements)
        type_fin = FIN_SESSION
        t_debut = self._maintenant()
        try:
            self.demarrer()
            res.info, res.origine = self.info, self.origine
            res.reference = self.mesurer_reference()
            self.preparer_seuils()
            self._dire_point_chaud()
            self._dire_puissance_fixe()
            while True:
                strat = strategie_pour(self)
                try:
                    final, mesure = self._chercher_et_valider(strat)
                    break
                except PuissanceLimitee:  # la limite permise baisse à chaque fois : 2 ou 3 tours au plus
                    continue
            if final is None:
                res.statut = "aucun"
                res.motif = strat.explication or (
                    tr("Le réglage enregistré ne tient plus la validation longue avec ce pilote, même un peu moins "
                       "poussé : relancez une recherche complète.") if self.options.revalider is not None
                    else tr("Aucun réglage meilleur que l'origine n'a pu être validé."))
            else:
                res.final = final
                res.statut = "valide"
                res.mesure_finale = mesure
                res.charge_de_jeu = bool(self.banc.pour(TypeCharge.JEU))
            self.journal.ecrire(RESULTAT, statut=res.statut, final=final.en_dict() if final else None,
                                motif=res.motif)
            motif_fin = ("fin de recherche : réglages d'origine remis (le meilleur réglage validé est enregistré "
                         "dans le profil)")
        except PauseDemandee as e:
            res.statut, res.motif, motif_fin, type_fin = "pause", e.motif, e.motif, PAUSE
        except PiloteChange as e:
            res.statut, res.motif, motif_fin, type_fin = "pilote_change", e.motif, e.motif, PILOTE_CHANGE
        except ArretRecherche as e:
            res.statut, type_fin = self._fin_imprevue(e.reprenable)
            res.motif = motif_fin = e.motif
        except KeyboardInterrupt:  # Ctrl+C = arrêt d'urgence (SPEC.md §12.4) : l'origine est remise
            res.statut, type_fin = "arret", ARRET_SECURITE
            res.motif = motif_fin = trt("Arrêt d'urgence (Ctrl+C) : réglages d'origine remis.")
        except Exception as e:  # noqa: BLE001 - erreur imprévue : l'origine est remise quoi qu'il arrive
            plein = isinstance(e, OSError) and e.errno == errno.ENOSPC
            # La même erreur dès la reprise, sans un essai de plus : reprendre ne sert à rien.
            avance = self._essais_repris is None or len(self.historique) > self._essais_repris
            res.statut, type_fin = self._fin_imprevue(plein or avance)
            res.motif = motif_fin = tr(DISQUE_PLEIN, erreur=e) if plein else tr(
                "Erreur interne imprévue ({erreur}) : réglages d'origine remis.", erreur=f"{type(e).__name__} : {e}")
        # Les autres BaseException (mort simulée du processus) ne sont pas interceptées : comme un vrai
        # arrêt brutal, elles laissent le journal ouvert pour la reprise et le surveillant.
        res.demande = self.pause_demandee or self.arret_urgence
        res.origine_remise = self._terminer(motif_fin, type_fin)
        if not res.origine_remise:  # rien n'est enregistré tant que la carte n'est pas revenue à l'origine
            res.statut = "restauration_echouee"
            res.motif = suite(
                tr("ÉCHEC de la remise des réglages d'origine : la carte garde peut-être un réglage d'essai."),
                conseil_restauration(self.marque),
                # Le motif répéterait « ÉCHEC de la remise… » : ce que la carte a répondu aide bien plus à comprendre.
                f"({(self._origine_perdue and self.garde is not None and self.garde.derniere_erreur) or res.motif})")
        if res.statut != "valide":  # arrêt juste après la validation, ou origine pas remise : aucun réglage à garder
            res.final = None
        res.historique = list(self.historique)
        res.avertissements = list(self.avertissements)
        res.duree_s = self._maintenant() - t_debut
        if res.origine_remise and res.statut == "valide" and res.final is not None:
            from . import resultats  # un résultat par mode, pour « Mes résultats » (SPEC.md §15 bis)
            try:
                self._enregistrer_profil(res.final)
                resultats.enregistrer(self.dossier, res, self.options.duree, complete=self.options.mode != Mode.OC
                                      or self.options.coeur_actif() and self.options.vram_active())
            except OSError as e:  # disque plein
                res.final, res.statut = None, "arret"
                res.motif = tr("La recherche a réussi, mais son résultat n'a pas pu être enregistré ({erreur}) : libérez "
                               "de la place sur le disque, puis relancez-la.", erreur=e)
        return res

    def _fin_imprevue(self, reprenable: bool) -> tuple[str, str]:
        """(statut, ligne du journal) : une pause si l'avancée peut encore servir. Un essai resté ouvert sera compté
        instable, comme après un plantage. Avant la mesure de référence, il n'y a rien à garder."""
        if reprenable and self.reference is not None:
            return "pause", PAUSE
        return "arret", ARRET_SECURITE

    def _terminer(self, motif: str, type_: str) -> bool:
        """Remet l'origine et ferme la session. Renvoie True si la relecture confirme l'origine."""
        ok = True
        if self.garde is not None:
            ok = self._restaurer(motif)
        if self._session_ouverte:  # rien d'écrit avant l'ouverture : une session interrompue le reste
            with contextlib.suppress(OSError):  # disque plein : la recherche paraîtra coupée net, et pourra être reprise
                self.journal.ecrire(type_, motif=motif, origine_remise=ok,
                                    raison_visible=not (self.pause_demandee or self.arret_urgence))
        self.systeme.empecher_veille(False)
        self.observateur("fin", motif)
        return ok

    def _enregistrer_profil(self, final: Reglage) -> None:
        assert self.info is not None
        profil = {"empreinte": self.info.empreinte(), "carte": self.info.nom, "pilote": self.info.pilote_version,
                  "mode": self.options.mode.value, "reglage": final.en_dict(),
                  "origine": self.origine.en_dict() if self.origine else None, "valide": True}
        ancien = lire_json(self.dossier / "profil.json") or {}
        if ancien.get("au_demarrage"):  # la case « Garder mon réglage après un redémarrage » reste cochée
            profil["au_demarrage"] = True
            profil["garder_maj_pilote"] = bool(ancien.get("garder_maj_pilote"))
        ecrire_json(self.dossier / "profil.json", profil)


def dernier_echec(motifs: list[str]) -> str:
    """Ce que l'utilisateur peut comprendre et nous transmettre : l'outil, et ce qui s'est passé. Les
    deux premières raisons suffisent (les autres en découlent) ; le rapport les a toutes."""
    return tr("Ce qui a fait échouer le dernier essai : {raisons}.", raisons=phrases(motifs[:2])) if motifs else ""


def PARAM(marque: Marque) -> tuple[str, ...]:  # noqa: N802
    from .modeles import PARAMETRES
    return PARAMETRES[marque]


def _moy(v: list[float | None]) -> float | None:
    x = [a for a in v if a is not None]
    return statistics.fmean(x) if x else None


def _max(v: list[float | None]) -> float | None:
    x = [a for a in v if a is not None]
    return max(x) if x else None
