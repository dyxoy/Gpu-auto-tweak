"""Tests qui trouvent les préréglages de ventilation de CETTE carte (SPEC.md §12 bis).

La carte est limitée à 80 % de sa limite de puissance, à peu près ce que consomme un jeu lourd (demande de
l'utilisateur, 30/12/2026) ; à 100 %, les vitesses trouvées étaient celles d'un cas presque jamais atteint. Le reste du
réglage (origine ou overclocking appliqué) ne change pas, et la limite est remise à la fin. Trois étapes :
1. référence : ventilateurs laissés à la carte ; score, fréquence et température en charge lourde ;
2. paliers : des vitesses fixes, de la plus lente à la plus rapide, chacune jusqu'à température stable. Un palier est
   bon si la carte ne dépasse pas la limite, reste stable, et ne perd rien : ni score, ni fréquence (moins de 1 %,
   la précision de la mesure). Trop chaud : le palier s'arrête aussitôt ;
3. vérification : la courbe la plus silencieuse, suivie pour de vrai pendant toutes les charges. Si elle ne tient
   pas ses promesses, elle recule d'un palier et recommence. Puis la même courbe avec la vraie limite de puissance :
   la carte ne doit pas surchauffer. La perte de performances n'est mesurée qu'à 80 %.

AMD : le pilote suit une courbe. Un palier est donc une courbe plate (qui remonte à 100 % au plus chaud), et la
vérification lui confie la vraie courbe. S'il fait tourner les ventilateurs plus vite que prévu parce qu'il regarde le
point le plus chaud de la puce, l'écart est mesuré et la courbe décalée d'autant (`ventilation.points_pour`).

Avant chaque étape, la carte est refroidie ventilateurs à fond (demande de l'utilisateur, 01/01/2027) : toutes partent de
la même température. Pas entre la charge lourde et les scores : c'est la perte d'une carte chaude qu'ils cherchent.

À la moindre anomalie, les ventilateurs sont rendus à la carte et rien n'est gardé. Le gardien
(`securite/ventilateurs.py`) fait de même si ce programme disparaît.
"""

from __future__ import annotations

import contextlib
import statistics
from collections.abc import Callable
from datetime import datetime
from typing import Any

from . import config
from .analyse.criteres import ResultatCharge, juger, passages_compares
from .langue import a_traduire, phrases, suite, tr
from .modeles import Echantillon, TypeCharge, Ventilateurs, Verdict
from .moteur import CONSEIL_ENVIRONNEMENT, DEBRANCHE, ArretRecherche, CapteursPerdus, Session
from .securite.garde import VITESSE_MIN, GardePuissance, GardeVentilateurs
from .ventilation import (
    CIBLES_C,
    DECALAGE_MAX_C,
    FRAIS,
    SILENCIEUX,
    Courbe,
    Mesures,
    Palier,
    Prereglage,
    Regulateur,
    prereglages,
)

PUISSANCE_PCT = 80  # % de la limite de puissance de la carte pendant les tests
LOURDE_S = 420.0  # assez pour que la carte ne chauffe plus, en partant de froid
PASSAGES = 3  # de score, à chaque palier
PAS, PAS_FIN = 10, 5  # % entre deux paliers
VITESSE_HAUTE = 80  # % : au-delà, beaucoup de bruit pour presque rien
LIMITE_PALIER_C = CIBLES_C[SILENCIEUX] + 1  # plus chaud : palier abandonné
PERTE_MAX = 0.01  # score et fréquence : la précision de la mesure
VERIFICATIONS_MAX = 3
ECART_VITESSE = 4  # % : AMD, ventilateurs plus rapides que demandé
FIN_CHARGE = 0.25  # la température retenue est celle du dernier quart de la charge

ARRETES = a_traduire("Tests des ventilateurs arrêtés : la carte s'en occupe de nouveau elle-même.")
PUISSANCE_PAS_REMISE = a_traduire("La limite de puissance de la carte n'a pas pu être remise : redémarrez le PC, puis "
                                  "rouvrez Gpu-auto-tweak.")
RENDUS = a_traduire("La carte s'occupe de nouveau elle-même de ses ventilateurs.")


class GardienIntervenu(Exception):
    """Relayée par `battement` : le gardien a repris la main, ou a disparu."""


class TestsVentilateurs(Session):
    """Les charges et leurs protections (surchauffe, capteurs muets, arrêt demandé) sont celles du moteur."""

    __test__ = False  # pas une classe de tests pour pytest

    def __init__(self, *arguments: Any, **options: Any) -> None:
        super().__init__(*arguments, **options)
        self._battement_externe = self.battement
        self.battement = self._battre
        self.garde_ventilateurs = GardeVentilateurs(self.pilote)
        self.garde_puissance = GardePuissance(self.pilote, self.dossier)
        self.puissance: int | None = None  # % obtenu ; None : la carte ne laisse pas baisser sa limite
        self.regulateur: Regulateur | None = None  # vérification : la courbe suivie pendant les charges
        self._imposee: int | None = None
        self._vitesse_max = 100
        self._regler: Callable[[], None] = self._rendre  # les ventilateurs pendant l'étape en cours
        self.decalage = 0  # AMD : ce que lit le pilote en plus de la température de la carte
        self.score: float | None = None  # référence, ventilateurs gérés par la carte
        self.frequence: float | None = None
        self.vus: Ventilateurs | None = None  # lus à la fin de la dernière charge lourde

    # ------------------------------------------------------------------ déroulement
    def optimiser(self) -> Mesures:
        """Lève `ArretRecherche` (motif pour l'utilisateur) ; les ventilateurs sont toujours rendus."""
        try:
            return self._optimiser()
        except CapteursPerdus as e:
            raise ArretRecherche(suite(tr("La carte n'a plus répondu pendant les tests des ventilateurs."),
                                       tr(RENDUS))) from e
        except ArretRecherche:
            if self.arret_urgence or self.pause_demandee:
                raise ArretRecherche(tr(ARRETES)) from None
            if self.systeme.sur_batterie():
                raise ArretRecherche(suite(tr(DEBRANCHE), tr(RENDUS))) from None
            raise
        finally:
            self._rendre()
            remise = self._remettre_puissance()
            self.systeme.empecher_veille(False)
            if not remise:
                raise ArretRecherche(tr(PUISSANCE_PAS_REMISE))

    def _optimiser(self) -> Mesures:
        d = self.verifier()
        self.info, self.capacites = d.info, d.capacites
        if not d.possible:
            raise ArretRecherche(suite(*d.bloquants))
        v = self.pilote.ventilateurs()
        if v is None:
            raise ArretRecherche(tr("Cette carte ne laisse pas régler ses ventilateurs : elle s'en occupe elle-même."))
        self.systeme.empecher_veille(True)
        reglage = self._reglage()
        mini, maxi = max(v.mini, VITESSE_MIN), min(VITESSE_HAUTE, v.maxi)
        self._vitesse_max = v.maxi

        self.observateur("etape", tr("Mesure de référence : ventilateurs gérés par la carte"))
        self._rendre()
        self.puissance = self.garde_puissance.baisser(PUISSANCE_PCT)
        reference = self._mesurer(config.Temperatures().gpu)
        if reference is None:
            raise ArretRecherche(tr("La carte dépasse {temp} °C avec ses propres ventilateurs : vérifiez son "
                                    "refroidissement (poussière, ventilateurs, pâte thermique).",
                                    temp=f"{config.Temperatures().gpu:.0f}"))
        self.score, self.frequence = _score(reference), _frequence(reference)
        if self.score is None:
            raise ArretRecherche(tr("Aucun score n'a pu être mesuré."))
        temperature, usine = _temperature(reference), self.vus

        paliers = self._paliers(mini, maxi)
        trouves = self._verifier_courbe(paliers, mini)
        if not self._remettre_puissance():
            raise ArretRecherche(tr(PUISSANCE_PAS_REMISE))
        if self._reglage() != reglage:
            raise ArretRecherche(suite(tr("Le réglage de la carte a changé pendant les tests des ventilateurs."),
                                       tr(RENDUS)))
        if not trouves:
            raise ArretRecherche(suite(tr("Aucune vitesse plus silencieuse n'évite une perte de performances sur cette "
                                          "carte."), tr(RENDUS)))
        return Mesures(self.info.carte(), reglage, datetime.now().isoformat(timespec="minutes"), trouves,
                       temperature, usine.demandee or usine.vitesse if usine else None, usine.tours if usine else None,
                       self.decalage, self.puissance)

    def _reglage(self) -> dict[str, int]:
        """Le réglage de la carte, sans ce qu'elle ne sait pas relire (plafond de fréquence de NVIDIA)."""
        assert self.capacites is not None
        lu = self.pilote.lire_reglage().en_dict()
        return {k: x for k, x in lu.items() if k != "plafond_gpu_mhz" or self.capacites.plafond_relisible}

    def _paliers(self, mini: int, maxi: int) -> list[Palier]:
        paliers: list[Palier] = []
        vitesse = mini
        while True:
            paliers.append(self._palier(vitesse))
            if paliers[-1].bon and paliers[-1].temperature <= CIBLES_C[FRAIS] or vitesse >= maxi:
                break
            vitesse = min(vitesse + PAS, maxi)
        premier = next((i for i, p in enumerate(paliers) if p.bon), None)
        if premier and paliers[premier].vitesse - paliers[premier - 1].vitesse > PAS_FIN:
            paliers.insert(premier, self._palier(paliers[premier].vitesse - PAS_FIN))  # un peu plus silencieux ?
        return paliers

    def _palier(self, vitesse: int) -> Palier:
        self.observateur("etape", tr("Ventilateurs à {vitesse} % : la carte chauffe jusqu'à température stable",
                                     vitesse=vitesse))
        self._regler = lambda: self._imposer(vitesse)
        charges = self._mesurer(LIMITE_PALIER_C)
        if charges is None:
            p = Palier(vitesse, LIMITE_PALIER_C, False, self.vus.tours if self.vus else None)
        else:
            t = _temperature(charges)
            p = Palier(vitesse, t, t <= LIMITE_PALIER_C and self._sans_perte(charges) and not self._trop_vite(vitesse),
                       self.vus.tours if self.vus else None)
        self.observateur("palier", p)
        return p

    def _verifier_courbe(self, paliers: list[Palier], mini: int) -> dict[str, Prereglage]:
        """Vide : aucune courbe ne convient."""
        for _ in range(VERIFICATIONS_MAX):
            trouves = prereglages(paliers, mini)
            if not trouves:
                break
            self.observateur("etape", tr("Vérification de la courbe la plus silencieuse avec toutes les charges"))
            try:
                charges = self._suivre_et_mesurer(trouves[SILENCIEUX].courbe, mini)
                if charges is not None and self._sans_perte(charges) and self._tient_a_pleine_puissance():
                    return trouves
            finally:
                self.regulateur = None
            min((p for p in paliers if p.bon), key=lambda p: p.vitesse).bon = False
        return {}

    def _suivre_et_mesurer(self, courbe: Courbe, mini: int) -> list[ResultatCharge] | None:
        if not self.pilote.suit_une_courbe:
            self.regulateur = Regulateur(courbe, mini)
            self._regler = self._rendre  # puis le régulateur, à chaque signe de vie
            return self._mesurer(config.Temperatures().gpu, complete=True)
        self._regler = lambda: self._confier(courbe)
        charges = self._mesurer(config.Temperatures().gpu, complete=True)
        if charges is None or self.decalage or not self._trop_vite(courbe.vitesse(_temperature(charges))):
            return charges
        chaud = _fin_de_charge(charges, lambda e: e.temp_point_chaud)
        if chaud is None or chaud <= _temperature(charges):
            return charges
        self.decalage = min(DECALAGE_MAX_C, round(chaud - _temperature(charges)))
        return self._mesurer(config.Temperatures().gpu, complete=True)

    def _tient_a_pleine_puissance(self) -> bool:
        """La courbe encore suivie, avec la vraie limite de puissance : pas de surchauffe. La limite est baissée de
        nouveau si elle ne tient pas (une autre courbe va être essayée)."""
        if self.puissance is None:
            return True  # tout a déjà été mesuré à pleine puissance
        self.observateur("etape", tr("Vérification de la même courbe à pleine puissance"))
        if not self._remettre_puissance():
            raise ArretRecherche(tr(PUISSANCE_PAS_REMISE))
        if self._mesurer(config.Temperatures().gpu, scores=False) is not None:
            return True
        self.garde_puissance.baisser(PUISSANCE_PCT)
        return False

    def _trop_vite(self, prevue: int) -> bool:
        """AMD : le pilote fait tourner les ventilateurs plus vite que prévu."""
        return (self.pilote.suit_une_courbe and self.vus is not None and self.vus.vitesse is not None
                and self.vus.vitesse > prevue + ECART_VITESSE)

    # ------------------------------------------------------------------ mesures
    def _mesurer(self, limite: float, complete: bool = False, scores: bool = True) -> list[ResultatCharge] | None:
        """Charge lourde puis scores (``complete`` : aussi les charges légère, en créneaux et de jeu). None : trop chaud."""
        self.options.temperatures.gpu = limite
        plan = [(TypeCharge.LOURDE, LOURDE_S)] + [(TypeCharge.SCORE, 0.0)] * (PASSAGES if scores else 0)
        if complete:
            plan += [(TypeCharge.LEGERE, 120.0), (TypeCharge.CRENEAUX, 120.0), (TypeCharge.JEU, 0.0)]
        jugement = None
        for _ in range(1 + config.ESSAIS_NON_CONCLUANTS_MAX):
            self._controles_avant_essai()
            self._refroidir()
            charges: list[ResultatCharge] = []
            for charge, duree in plan:
                c = self.executer_charge(charge, duree)
                if c is None:
                    continue
                charges.append(c)
                if charge == TypeCharge.LOURDE:
                    self.vus = self._insister(self.pilote.ventilateurs, "ventilateurs")
                if c.surchauffe:
                    return None
            jugement = juger(self.marque, charges, score_attendu=None, t=config.T_MIN, frequence_visee=None,
                             serie_courte=False)
            if jugement.verdict == Verdict.INSTABLE:
                raise ArretRecherche(suite(
                    tr("La carte n'est pas restée stable pendant les tests des ventilateurs ({raisons}).",
                       raisons=phrases(jugement.motifs)),
                    tr("Si un réglage est appliqué, revalidez-le dans « Mes résultats »."), tr(RENDUS)))
            if jugement.verdict == Verdict.STABLE:
                return charges
        assert jugement is not None
        raise ArretRecherche(suite(tr("Les tests des ventilateurs n'ont rien pu prouver 3 fois de suite ({raisons}).",
                                      raisons=phrases(jugement.causes or jugement.motifs)), tr(CONSEIL_ENVIRONNEMENT)))

    def _sans_perte(self, charges: list[ResultatCharge]) -> bool:
        score, frequence = _score(charges), _frequence(charges)
        if score is None or self.score is None or score < self.score * (1 - PERTE_MAX):
            return False
        return frequence is None or self.frequence is None or frequence >= self.frequence * (1 - PERTE_MAX)

    # ------------------------------------------------------------------ ventilateurs
    def _refroidir(self) -> None:
        """À fond jusqu'à ce que la carte soit froide, puis comme l'étape en cours le demande."""
        if not self._assez_froide():
            regulateur, self.regulateur = self.regulateur, None
            self.observateur("refroidissement", True)
            try:
                self._imposer(self._vitesse_max)
                self._attendre_froide()
            finally:
                self.regulateur = regulateur
                self.observateur("refroidissement", False)
        self._regler()

    def _imposer(self, vitesse: int) -> None:
        if vitesse != self._imposee:
            try:
                self.garde_ventilateurs.regler(vitesse)
            except Exception as e:
                raise ArretRecherche(suite(tr("La carte a refusé la vitesse demandée pour ses ventilateurs ({erreur}).",
                                              erreur=e), tr(RENDUS))) from e
            self._imposee = vitesse

    def _confier(self, courbe: Courbe) -> None:
        self._imposee = None
        try:
            self.garde_ventilateurs.suivre(courbe, self.decalage)
        except Exception as e:
            raise ArretRecherche(suite(tr("La carte n'a pas accepté cette courbe ({erreur}) : elle s'occupe elle-même de "
                                          "ses ventilateurs.", erreur=e))) from e

    def _rendre(self) -> None:
        self._imposee = None
        for n in range(config.RESTAURATION_DERNIERS):  # court : appelé aussi pendant une charge, qu'il faut continuer à surveiller
            if n:
                self._laisser_repondre()
            if self.garde_ventilateurs.automatique():
                return

    def _laisser_repondre(self) -> None:
        """Entre deux tentatives. Jamais `_patienter` : son signal de vie (`_battre`) imposerait de nouveau une vitesse."""
        self.horloge.avancer(config.RESTAURATION_PAUSE_S)
        with contextlib.suppress(Exception):  # le gardien a pu intervenir : c'est vu au relevé suivant
            self._battement_externe()
        self._rouvrir()

    def _remettre_puissance(self) -> bool:
        for n in range(config.RESTAURATION_ESSAIS):
            if n:
                self._laisser_repondre()
            if self.garde_puissance.remettre():
                return True
        return False

    def _battre(self) -> None:
        try:
            self._battement_externe()
        except GardienIntervenu as e:
            raise ArretRecherche(suite(tr("Le programme qui veille sur les ventilateurs s'est arrêté ou est intervenu : "
                                          "tests arrêtés par prudence."), tr(RENDUS))) from e
        if self.regulateur is None:
            return
        try:
            t = self.pilote.capteurs(0.0).temp_gpu
        except Exception:  # noqa: BLE001 - carte muette : le moteur le voit au relevé suivant
            return
        if t is None:
            return
        voulue = self.regulateur.consigne(t, self.horloge.maintenant())
        if voulue is None:
            if self._imposee is not None:
                self._rendre()
        else:
            self._imposer(voulue)


def _fin_de_charge(charges: list[ResultatCharge], mesure: Callable[[Echantillon], float | None]) -> float | None:
    for c in charges:
        if c.charge == TypeCharge.LOURDE:
            fin = c.echantillons[-max(1, round(len(c.echantillons) * FIN_CHARGE)):]
            valeurs = [x for e in fin if (x := mesure(e)) is not None]
            return statistics.median(valeurs) if valeurs else None
    return None


def _temperature(charges: list[ResultatCharge]) -> float:
    t = _fin_de_charge(charges, lambda e: e.temp_gpu)
    return config.Temperatures().gpu if t is None else t  # jamais vu : sans température, le moteur s'arrête


def _frequence(charges: list[ResultatCharge]) -> float | None:
    return _fin_de_charge(charges, lambda e: e.freq_gpu)


def _score(charges: list[ResultatCharge]) -> float | None:
    scores = [c.score for c in passages_compares(charges) if c.score is not None]
    return statistics.fmean(scores) if scores else None
