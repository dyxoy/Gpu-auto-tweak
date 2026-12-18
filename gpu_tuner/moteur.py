"""Moteur de recherche déterministe (SPEC.md §8–§10).

Il orchestre : vérifications, sauvegarde de l'origine, mesure de référence, essais
(proposer → bornes → journal → appliquer → relire → tester → juger), marges,
validation longue, enregistrement. Il fonctionne sans IA et sans Internet.
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import config
from .analyse.criteres import Jugement, ResultatCharge, juger, variation_normale
from .config import Options
from .horloge import Horloge, HorlogeVirtuelle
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
    RESULTAT,
    VERDICT,
    Journal,
    lire_journal,
)
from .materiel.base import CapteursMuets, PiloteGPU
from .modeles import Capacites, InfoGPU, Marque, Mode, Reglage, TypeCharge, Verdict
from .outils.base import Banc, Contexte, Fin, Tic
from .securite.bornes import Bornes, calculer_bornes
from .securite.garde import Garde
from .systeme.base import Systeme, motif_evenement


# ====================================================================== exceptions d'arrêt
class ArretRecherche(Exception):
    def __init__(self, motif: str) -> None:
        super().__init__(motif)
        self.motif = motif


class ArretSecurite(ArretRecherche):
    """Surchauffe, capteurs muets, carte instable à l'origine… : origine remise, recherche arrêtée."""


class PauseDemandee(ArretRecherche):
    pass


class PiloteChange(ArretRecherche):
    pass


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

    @property
    def stable(self) -> bool:
        return self.verdict == Verdict.STABLE

    def en_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["reglage"] = self.reglage.en_dict()
        d["applique"] = self.applique.en_dict() if self.applique else None
        d["verdict"] = self.verdict.value
        return d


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
    statut: str  # "valide", "aucun", "arret", "pause", "pilote_change"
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


# ====================================================================== session
class Session:
    def __init__(self, pilote: PiloteGPU, banc: Banc, systeme: Systeme, journal: Journal,
                 options: Options, horloge: Horloge | None = None, conseiller: Any = None,
                 battement: Callable[[], None] | None = None, pas_echantillon_s: float = 15.0,
                 confirmer_reprise: Callable[[], bool] = lambda: True,
                 dossier: Path | None = None, observateur: Callable[[str, Any], None] | None = None) -> None:
        self.pilote = pilote
        self.banc = banc
        self.systeme = systeme
        self.journal = journal
        self.options = options
        self.horloge = horloge or HorlogeVirtuelle()
        self.conseiller = conseiller
        self.battement = battement or (lambda: None)
        self.contexte = Contexte(pas_echantillon_s)
        self.confirmer_reprise = confirmer_reprise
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
        self.instables_reprise: dict[str, ResultatEssai] = {}
        self._numero = 0
        self.pause_demandee = False
        self.arret_urgence = False
        self.seuil_memoire = config.Temperatures().memoire_min
        self.facteur_vram: float | None = None
        self.avertissements: list[str] = []

    # ------------------------------------------------------------------ vérifications (§9 étape 1)
    def verifier(self) -> Diagnostic:
        info = self.pilote.identifier()
        cap = self.pilote.capacites()
        d = Diagnostic(info, cap)
        if not info.prise_en_charge:
            d.bloquants.append(info.raison)
        poste = self.systeme.etat()
        if not poste.administrateur:
            d.bloquants.append("Droits administrateur nécessaires pour modifier les réglages de la carte.")
        if poste.portable and not poste.sur_secteur:
            d.bloquants.append("Portable sur batterie : branchez-le au secteur avant de commencer.")
        if poste.bureau_a_distance:
            d.bloquants.append("Session de bureau à distance : la carte de rendu n'est pas la bonne. Lancez "
                               "gpu-tuner directement sur le PC.")
        if poste.logiciels_en_conflit:
            d.bloquants.append("Fermez d'abord ces logiciels de réglage (gpu-tuner ne modifie jamais leurs "
                               f"profils) : {', '.join(poste.logiciels_en_conflit)}.")
        if poste.redemarrage_en_attente:
            d.avertissements.append("Un redémarrage de Windows est en attente : faites-le avant la recherche.")
        for _o, raison in self.banc.manquants():
            d.outils_manquants.append(raison)
        d.charges_impossibles = [c.value for c in self.banc.charges_impossibles()]
        if not self.banc.pour(TypeCharge.SCORE) and not self.banc.pour(TypeCharge.JEU):
            d.bloquants.append("Aucun outil de score installé : impossible de mesurer les performances.")
        if not (self.banc.pour(TypeCharge.LEGERE) or self.banc.pour(TypeCharge.CRENEAUX)):
            d.bloquants.append("Aucun outil de charge légère ou en créneaux : un undervolt ne peut pas être "
                               "validé sans ces charges.")
        if not self.banc.pour(TypeCharge.JEU):
            d.avertissements.append("Aucun benchmark de jeu : le rapport indiquera « non testé en charge de jeu ».")
        if self.marque == Marque.NVIDIA and self.options.mode != Mode.OC and not cap.disponible("plafond_gpu_mhz"):
            d.bloquants.append("Le pilote ne permet pas de plafonner la fréquence : l'undervolting (modes 2 et 3) "
                               "est impossible sur cette carte. Le mode 1 reste possible.")
        if self.marque == Marque.AMD and self.options.mode != Mode.OC and not cap.disponible("tension_gpu"):
            d.bloquants.append("Le pilote ne permet pas de régler la tension : modes 2 et 3 impossibles.")
        for e in cap.explications():
            d.avertissements.append(e)
        return d

    # ------------------------------------------------------------------ préparation
    def demarrer(self) -> Diagnostic:
        d = self.verifier()
        self.info, self.capacites = d.info, d.capacites
        if not d.possible:
            raise ArretRecherche(" ".join(d.bloquants))
        self.avertissements.extend(d.avertissements)
        precedent = lire_journal(self.journal.chemin)
        # Reprise d'une session interrompue : l'origine est celle du journal, PAS l'état actuel de la carte
        # (après un redémarrage, AMD/Adrenalin réapplique le dernier réglage essayé).
        self.origine = self._origine_du_journal(precedent) or self.pilote.lire_reglage()
        desactives = {p for p, c in self.capacites.parametres.items() if not c.disponible}
        if not self.options.vram_active():
            desactives |= {"decalage_vram_mhz", "freq_max_vram"}
        self.bornes = calculer_bornes(self.marque, self.options.mode, self.pilote.plages(), self.origine,
                                      self.options.autoriser_puissance_pct, self.options.bornes_utilisateur,
                                      desactives & set(PARAM(self.marque)))
        nr = () if self.capacites.plafond_relisible else ("plafond_gpu_mhz",)
        self.garde = Garde(self.pilote, self.bornes, self.journal, non_relisibles=nr)
        self.journal.ecrire(DEBUT_SESSION, marque=self.marque.value, mode=self.options.mode.value,
                            duree=self.options.duree.value, empreinte=self.info.empreinte(),
                            carte=self.info.nom, pilote=self.info.pilote_version)
        self.journal.ecrire(ORIGINE, reglage=self.origine.en_dict(),
                            bornes={k: [p.min, p.max] for k, p in self.bornes.plages.items()})
        self._reprendre(precedent)
        self.systeme.empecher_veille(True)
        return d

    def _origine_du_journal(self, precedent: Any) -> Reglage | None:
        if not precedent.entrees or precedent.session_terminee():
            return None
        session = precedent.derniere_session()
        debut = session[0] if session and session[0].get("type") == DEBUT_SESSION else None
        assert self.info is not None
        if debut is None or debut.get("empreinte") != self.info.empreinte():
            return None
        for e in session:
            if e.get("type") == ORIGINE:
                return Reglage(e["reglage"])
        return None

    def _reprendre(self, precedent: Any) -> None:
        """Reprise : l'essai en cours est marqué instable, les verdicts connus sont réutilisés."""
        en_cours = precedent.essai_en_cours()
        if en_cours is not None:
            if not self.confirmer_reprise():
                raise ArretRecherche("Reprise refusée : la recherche recommencera depuis le début.")
            r = Reglage(en_cours["reglage"])
            self.journal.ecrire(RECUPERATION, essai=en_cours["essai"], reglage=r.en_dict(),
                                verdict=Verdict.INSTABLE.value,
                                motif="essai interrompu par un arrêt brutal ou un redémarrage : marqué instable")
            self.garde.restaurer("reprise après arrêt brutal")
            self.cache[r.cle()] = ResultatEssai(en_cours["essai"], r, Verdict.INSTABLE,
                                                ["interrompu par un arrêt brutal : marqué instable"])
            self.instables_reprise[r.cle()] = self.cache[r.cle()]
        empreinte = self.info.empreinte()
        session_ok = False
        for e in precedent.entrees:
            t = e.get("type")
            if t == DEBUT_SESSION:
                session_ok = (e.get("empreinte") == empreinte and e.get("mode") == self.options.mode.value
                              and e.get("duree") == self.options.duree.value)
            elif not session_ok:
                continue
            elif t == REFERENCE and self.reference is None:
                self.reference = Reference(**e["reference"])
            elif t == VERDICT and e.get("phase") != "validation":
                r = Reglage(e["reglage"])
                v = Verdict(e["verdict"])
                ancien = ResultatEssai(
                    e["essai"], r, v, e.get("motifs", []), e.get("score"), e.get("puissance_w"),
                    e.get("temp_max"), e.get("freq_score"), e.get("freq_legere"), e.get("tension_mv"),
                    e.get("thermique", False), e.get("point_non_atteint", False), e.get("phase", ""))
                self.historique.append(ancien)  # le rapport montre tout l'historique, reprises comprises
                if v != Verdict.NON_CONCLUANT or r.cle() not in self.cache:
                    self.cache[r.cle()] = ancien
            elif t == RECUPERATION:
                r = Reglage(e["reglage"])
                ancien = ResultatEssai(e["essai"], r, Verdict.INSTABLE, [e.get("motif", "")], phase="reprise")
                self.historique.append(ancien)
                self.cache[r.cle()] = ancien
                self.instables_reprise[r.cle()] = ancien
            elif t == INFO and e.get("cle") == "facteur_vram":
                self.facteur_vram = e.get("valeur")
            if "essai" in e and isinstance(e["essai"], int):
                self._numero = max(self._numero, e["essai"])

    # ------------------------------------------------------------------ exécution d'une charge
    def _seuils(self) -> tuple[float, float, float]:
        t = self.options.temperatures
        return t.gpu, t.point_chaud, self.seuil_memoire

    def executer_charge(self, charge: TypeCharge, duree_s: float, index_outil: int = 0) -> ResultatCharge | None:
        outils = self.banc.pour(charge)
        if not outils:
            return None
        outil = outils[index_outil % len(outils)]
        res = ResultatCharge(charge, outil.description.nom, duree_s)
        t0 = self._maintenant()
        gpu_max, chaud_max, mem_max = self._seuils()
        ecoule = 0.0
        derniere_progression = 0.0
        t_progression = 0.0
        muet = 0.0
        depasse = 0.0
        gen = outil.executer(charge, duree_s, self.contexte)
        try:
            for ev in gen:
                if isinstance(ev, Fin):
                    res.termine = not ev.plantage and ev.code_sortie == 0
                    res.plantage = ev.plantage
                    res.code_sortie = ev.code_sortie
                    res.score = ev.score
                    res.artefacts = ev.artefacts
                    res.erreurs_memoire = ev.erreurs_memoire
                    break
                assert isinstance(ev, Tic)
                self.horloge.avancer(ev.dt) if isinstance(self.horloge, HorlogeVirtuelle) else None
                ecoule += ev.dt
                self.battement()
                try:
                    e = self.pilote.capteurs(ecoule)
                    res.echantillons.append(e)
                    muet = 0.0
                except CapteursMuets:
                    res.lectures_muettes += 1
                    muet += ev.dt
                    if muet >= config.CAPTEURS_MUETS_S:
                        raise ArretSecurite("Les capteurs de la carte ne répondent plus : arrêt de sécurité, "
                                            "réglages d'origine remis.") from None
                    continue
                trop = []
                if e.temp_gpu is not None and e.temp_gpu > gpu_max:
                    trop.append(f"GPU {e.temp_gpu:.0f} °C > {gpu_max:.0f} °C")
                if e.temp_point_chaud is not None and e.temp_point_chaud > chaud_max:
                    trop.append(f"point chaud {e.temp_point_chaud:.0f} °C > {chaud_max:.0f} °C")
                if e.temp_memoire is not None and e.temp_memoire > mem_max:
                    trop.append(f"mémoire {e.temp_memoire:.0f} °C > {mem_max:.0f} °C")
                depasse = depasse + ev.dt if trop else 0.0
                if depasse >= config.DEPASSEMENT_TEMP_S:
                    res.surchauffe = "température trop haute (" + ", ".join(trop) + ")"
                    break
                if ev.progression > derniere_progression:
                    derniere_progression, t_progression = ev.progression, ecoule
                if (ecoule - t_progression >= config.BLOCAGE_S
                        or ecoule > 1.5 * max(duree_s, 60.0) + config.BLOCAGE_S):
                    res.bloque = True
                    break
                if self.arret_urgence:
                    raise ArretSecurite("Arrêt d'urgence demandé : réglages d'origine remis.")
        finally:
            gen.close()
        res.activite = self.systeme.activite_utilisateur_depuis(t0)
        res.autre_processus = self.systeme.autre_processus_gpu_depuis(t0)
        for source, id_ in self.systeme.evenements_depuis(t0):
            m = motif_evenement(source, id_)
            if m:
                res.evenements.append(m)
        return res

    def _maintenant(self) -> float:
        carte = getattr(self.systeme, "carte", None)
        return carte.t if carte is not None else self.horloge.maintenant()

    # ------------------------------------------------------------------ plans de charges
    def plan(self, phase: str) -> list[tuple[TypeCharge, float]]:
        d = config.DUREES[self.options.duree]
        n = d["repetitions"]
        if phase in ("gros", "fin"):
            u = d[phase] / 3
            return ([(TypeCharge.LOURDE, u)] + [(TypeCharge.SCORE, 0)] * n
                    + [(TypeCharge.LEGERE, u), (TypeCharge.CRENEAUX, u)])
        if phase == "vram":
            u = d["fin"] / 2
            return [(TypeCharge.VRAM, u), (TypeCharge.LOURDE, u / 2)] + [(TypeCharge.SCORE, 0)] * n
        if phase == "mesure":
            return [(TypeCharge.LOURDE, 120)] + [(TypeCharge.SCORE, 0)] * n + [(TypeCharge.LEGERE, 60)]
        if phase == "validation":
            cycle = [TypeCharge.LOURDE, TypeCharge.LEGERE, TypeCharge.CRENEAUX, TypeCharge.JEU, TypeCharge.SCORE]
            if self.options.vram_active():
                cycle.append(TypeCharge.VRAM)
            plan: list[tuple[TypeCharge, float]] = []
            total = 0.0
            while total < d["validation"]:
                for c in cycle:
                    plan.append((c, 300.0))
                    total += 300.0
            return plan
        raise ValueError(phase)

    # ------------------------------------------------------------------ référence (§9 étape 4)
    def mesurer_reference(self) -> Reference:
        if self.reference is not None:
            return self.reference
        self.observateur("etape", "Mesure de référence aux réglages d'origine")
        n = max(3, config.DUREES[self.options.duree]["repetitions"])
        charges = [self.executer_charge(TypeCharge.LOURDE, 180)]
        charges += [self.executer_charge(TypeCharge.SCORE, 0) for _ in range(n)]
        scores = [c.score for c in charges if c and c.score is not None]
        if len(scores) >= 2 and statistics.stdev(scores) / statistics.mean(scores) > 0.015:
            charges += [self.executer_charge(TypeCharge.SCORE, 0) for _ in range(5 - n)]
        charges.append(self.executer_charge(TypeCharge.LEGERE, 60))
        charges = [c for c in charges if c]
        jug = juger(self.marque, charges, score_attendu=None, t=config.T_MIN, frequence_visee=None)
        if jug.verdict == Verdict.INSTABLE:
            raise ArretSecurite("La carte n'est pas stable à ses réglages d'origine ("
                                + "; ".join(jug.motifs) + "). Aucun réglage ne sera recherché.")
        scores = [c.score for c in charges if c.charge == TypeCharge.SCORE and c.score is not None]
        if not scores:
            raise ArretRecherche("Aucun score n'a pu être mesuré.")
        sc = [c for c in charges if c.charge == TypeCharge.SCORE]
        lg = [c for c in charges if c.charge == TypeCharge.LEGERE]
        tout = [c for c in charges]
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
        )
        self.reference = ref
        self.journal.ecrire(REFERENCE, reference=asdict(ref))
        return ref

    def preparer_seuils(self) -> None:
        ref = self.reference
        assert ref is not None and self.capacites is not None
        self.seuil_memoire = config.seuil_memoire(self.options.temperatures, ref.temp_max_memoire,
                                                  self.capacites.limite_temp_memoire)
        t = self.options.temperatures
        if ref.temp_max_gpu is not None and ref.temp_max_gpu > t.gpu - 2 and self.options.mode != Mode.UV:
            raise ArretSecurite(
                f"La carte atteint déjà {ref.temp_max_gpu:.0f} °C aux réglages d'origine (seuil {t.gpu:.0f} °C) : "
                "refroidissement insuffisant. Seul le mode « undervolting seul » est permis.")

    # ------------------------------------------------------------------ un essai (§8 boucle)
    def essai(self, reglage: Reglage, phase: str = "gros", score_minimum: float | None = None) -> ResultatEssai:
        # Un réglage interrompu par un arrêt brutal est instable pour toutes les phases.
        if reglage.cle() in self.instables_reprise:
            return self.instables_reprise[reglage.cle()]
        cle = reglage.cle() + ("|validation" if phase == "validation" else "")
        if cle in self.cache:
            return self.cache[cle]
        assert self.garde is not None and self.reference is not None
        r: ResultatEssai | None = None
        for _tentative in range(1 + config.ESSAIS_NON_CONCLUANTS_MAX):
            self._controles_avant_essai()
            self._numero += 1
            n = self._numero
            self.journal.ecrire(ESSAI_PREVU, essai=n, reglage=reglage.en_dict(), phase=phase)
            self.observateur("essai", {"numero": n, "reglage": reglage, "phase": phase})
            ecr = self.garde.appliquer(reglage, essai=n)
            self.observateur("ecriture", ecr)
            if not ecr.conforme:
                r = ResultatEssai(n, reglage, Verdict.NON_CONCLUANT, [ecr.motif], phase=phase)
            else:
                charges = self._executer_plan(self.plan(phase), ecr.applique)
                jug = self._juger(reglage, charges, score_minimum)
                sc = [c for c in charges if c.charge == TypeCharge.SCORE]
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
                    applique=ecr.applique)
                if jug.verdict != Verdict.STABLE:
                    self.garde.restaurer(f"essai {n} {jug.verdict.value}")
            d = r.en_dict()
            d.pop("numero")
            self.journal.ecrire(VERDICT, essai=n, **d)
            self.historique.append(r)
            self.observateur("verdict", r)
            if r.verdict != Verdict.NON_CONCLUANT or r.point_non_atteint:
                break
        assert r is not None
        self.cache[cle] = r
        return r

    def _controles_avant_essai(self) -> None:
        assert self.info is not None
        if self.arret_urgence:
            raise ArretSecurite("Arrêt d'urgence demandé : réglages d'origine remis.")
        if self.pause_demandee:
            raise PauseDemandee("Pause demandée : réglages d'origine remis. Reprise possible plus tard.")
        v = self.pilote.version_pilote()
        if v != self.info.pilote_version:
            raise PiloteChange(f"Le pilote a changé pendant la recherche ({self.info.pilote_version} → {v}). "
                               "Les mesures ne sont plus comparables : une nouvelle recherche est nécessaire.")

    def _executer_plan(self, plan: list[tuple[TypeCharge, float]], applique: Reglage | None) -> list[ResultatCharge]:
        charges: list[ResultatCharge] = []
        nr = self.garde.non_relisibles if self.garde else ()
        for i, (type_, duree) in enumerate(plan):
            res = self.executer_charge(type_, duree, index_outil=i)
            if res is None:
                continue
            if applique is not None:
                relu = self.pilote.lire_reglage()
                res.reglage_revenu = any(relu[k] != applique[k] for k in applique if k not in nr)
            charges.append(res)
            if res.plantage or res.bloque or res.surchauffe or res.erreurs_memoire or res.evenements \
                    or res.reglage_revenu:
                break  # inutile de continuer : l'essai est déjà instable ou à refaire
        return charges

    def _juger(self, reglage: Reglage, charges: list[ResultatCharge], score_minimum: float | None) -> Jugement:
        ref = self.reference
        assert ref is not None
        return juger(self.marque, charges, score_attendu=ref.score, t=ref.t,
                     frequence_visee=self.frequence_visee(reglage), score_minimum=score_minimum)

    def frequence_visee(self, r: Reglage) -> float | None:
        ref = self.reference
        assert ref is not None and self.origine is not None
        if self.marque == Marque.NVIDIA:
            if r["plafond_gpu_mhz"]:
                return float(min(r["plafond_gpu_mhz"], ref.f_legere + r["decalage_gpu_mhz"]))
            return ref.f_legere + r["decalage_gpu_mhz"]
        o = self.origine
        if r["freq_max_gpu"] == o["freq_max_gpu"]:
            return None  # fréquence d'origine : rien de particulier à atteindre
        # Même calcul en valeur absolue (RDNA2/3) ou en décalage (RDNA4) : écart à l'origine.
        return ref.f_legere + (r["freq_max_gpu"] - o["freq_max_gpu"])

    # ------------------------------------------------------------------ calibration de l'unité VRAM (§2.2)
    def calibrer_vram(self, parametre: str) -> float | None:
        if self.facteur_vram is not None:
            return self.facteur_vram
        assert self.garde and self.reference and self.origine
        ref = self.reference
        p = self.bornes.plages[parametre]
        petit = min(100, p.max - self.origine[parametre])
        if petit <= 0 or ref.freq_vram_legere is None:
            return None
        r = self.origine.avec(**{parametre: self.origine[parametre] + petit})
        ecr = self.garde.appliquer(r)
        facteur = None
        if ecr.conforme:
            c = self.executer_charge(TypeCharge.LEGERE, 30)
            mesure = c.median("freq_vram") if c else None
            if mesure is not None:
                brut = (mesure - ref.freq_vram_legere) / petit
                for candidat in (0.5, 1.0, 2.0):
                    if abs(brut - candidat) <= 0.1 * candidat:
                        facteur = candidat
        self.garde.restaurer("fin de la mesure de l'unité VRAM")
        self.journal.ecrire(INFO, cle="facteur_vram", valeur=facteur)
        if facteur is None:
            self.avertissements.append("L'unité du réglage de la VRAM n'a pas pu être confirmée : réglage de la "
                                       "VRAM désactivé par prudence.")
        self.facteur_vram = facteur
        return facteur

    # ------------------------------------------------------------------ déroulé complet
    def rechercher(self) -> ResultatRecherche:
        from .strategies import strategie_pour

        res = ResultatRecherche(statut="aucun", mode=self.options.mode)
        try:
            self.demarrer()
            res.info, res.origine = self.info, self.origine
            res.reference = self.mesurer_reference()
            self.preparer_seuils()
            strat = strategie_pour(self)
            self.observateur("etape", "Recherche à gros pas puis à pas fins")
            dernier = strat.rechercher()
            final = None
            if dernier is not None and dernier != self.origine:
                self.observateur("etape", "Marges de sécurité et validation longue")
                final = strat.marges(dernier)
                valide = False
                for _ in range(6):
                    if final is None or final == self.origine:
                        break
                    if not self.essai(final, "validation").stable:
                        final = strat.reculer(final)  # un pas fin de plus vers l'origine
                        continue
                    ajuste = strat.verifier_final(final)  # ex. perte de performance du mode 3
                    if ajuste == final:
                        valide = True
                        break
                    final = ajuste
                if not valide:
                    final = None
            if final is None:
                res.statut = "aucun"
                res.motif = strat.explication or "Aucun réglage meilleur que l'origine n'a pu être validé."
            else:
                res.final = final
                res.statut = "valide"
                res.mesure_finale = self.essai(final, "mesure")
                res.charge_de_jeu = bool(self.banc.pour(TypeCharge.JEU))
                self._enregistrer_profil(final)
            self.journal.ecrire(RESULTAT, statut=res.statut, final=final.en_dict() if final else None,
                                motif=res.motif)
            self._terminer("fin de recherche : réglages d'origine remis (le meilleur réglage validé est "
                           "enregistré dans le profil)", FIN_SESSION)
        except PauseDemandee as e:
            res.statut, res.motif = "pause", e.motif
            self._terminer(e.motif, PAUSE)
        except PiloteChange as e:
            res.statut, res.motif = "pilote_change", e.motif
            self._terminer(e.motif, PILOTE_CHANGE)
        except ArretRecherche as e:
            res.statut, res.motif = "arret", e.motif
            self._terminer(e.motif, ARRET_SECURITE)
        except Exception as e:  # noqa: BLE001 - erreur imprévue : l'origine est remise quoi qu'il arrive
            res.statut, res.motif = "arret", f"Erreur interne imprévue ({type(e).__name__} : {e}) : réglages d'origine remis."
            self._terminer(res.motif, ARRET_SECURITE)
        res.historique = list(self.historique)
        res.avertissements = list(self.avertissements)
        return res

    def _terminer(self, motif: str, type_: str) -> None:
        if self.garde is not None:
            self.garde.restaurer(motif)
        self.journal.ecrire(type_, motif=motif)
        self.systeme.empecher_veille(False)
        self.observateur("fin", motif)

    def _enregistrer_profil(self, final: Reglage) -> None:
        assert self.info is not None
        profil = {"empreinte": self.info.empreinte(), "carte": self.info.nom, "pilote": self.info.pilote_version,
                  "mode": self.options.mode.value, "reglage": final.en_dict(),
                  "origine": self.origine.en_dict() if self.origine else None, "valide": True}
        (self.dossier / "profil.json").write_text(json.dumps(profil, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")


def PARAM(marque: Marque) -> tuple[str, ...]:  # noqa: N802
    from .modeles import PARAMETRES
    return PARAMETRES[marque]


def _moy(v: list[float | None]) -> float | None:
    x = [a for a in v if a is not None]
    return statistics.fmean(x) if x else None


def _max(v: list[float | None]) -> float | None:
    x = [a for a in v if a is not None]
    return max(x) if x else None
