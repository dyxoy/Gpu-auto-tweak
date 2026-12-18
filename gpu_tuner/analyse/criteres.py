"""Critères stable / instable / non concluant (SPEC.md §10), avec seuils chiffrés."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .. import config
from ..modeles import Echantillon, Marque, TypeCharge, Verdict


def variation_normale(scores: list[float]) -> float:
    """§10.1 : T = max(1 %, 2 × coefficient de variation)."""
    if len(scores) < 2:
        return config.T_MIN
    cv = statistics.stdev(scores) / statistics.mean(scores)
    return max(config.T_MIN, 2 * cv)


@dataclass
class ResultatCharge:
    charge: TypeCharge
    outil: str
    duree_prevue: float
    termine: bool = False
    plantage: bool = False
    bloque: bool = False
    code_sortie: int = 0
    artefacts: int = 0
    erreurs_memoire: int = 0
    score: float | None = None
    echantillons: list[Echantillon] = field(default_factory=list)
    lectures_muettes: int = 0
    evenements: list[str] = field(default_factory=list)
    surchauffe: str | None = None
    reglage_revenu: bool = False
    activite: bool = False
    autre_processus: bool = False

    def median(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons if getattr(e, attr) is not None]
        return statistics.median(v) if v else None

    def moyenne(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons if getattr(e, attr) is not None]
        return statistics.fmean(v) if v else None

    def maximum(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons if getattr(e, attr) is not None]
        return max(v) if v else None


@dataclass
class Jugement:
    verdict: Verdict
    motifs: list[str] = field(default_factory=list)
    thermique: bool = False
    point_non_atteint: bool = False


def juger(marque: Marque, charges: list[ResultatCharge], *, score_attendu: float | None, t: float,
          frequence_visee: float | None, score_minimum: float | None = None) -> Jugement:
    """Applique les critères de §10.2 (instable) puis §10.3 (non concluant)."""
    instable: list[str] = []
    non_concluant: list[str] = []
    thermique = False
    for c in charges:
        nom = f"{c.outil} ({c.charge.value})"
        if c.surchauffe:
            instable.append(f"{nom} : {c.surchauffe}")
            thermique = True
        if c.plantage:
            instable.append(f"{nom} : plantage de l'outil (code {c.code_sortie})")
        if c.bloque:
            instable.append(f"{nom} : test bloqué (aucune progression)")
        if c.artefacts:
            instable.append(f"{nom} : {c.artefacts} artefact(s) détecté(s)")
        if c.erreurs_memoire:
            instable.append(f"{nom} : {c.erreurs_memoire} erreur(s) de VRAM")
        for e in c.evenements:
            instable.append(f"{nom} : {e}")
        if c.reglage_revenu:
            if c.evenements:
                instable.append(f"{nom} : réglages revenus à l'origine après une réinitialisation du pilote")
            else:
                non_concluant.append(f"{nom} : réglages revenus à l'origine sans événement")
        if c.activite:
            non_concluant.append(f"{nom} : activité au clavier ou à la souris pendant le test")
        if c.autre_processus:
            non_concluant.append(f"{nom} : une autre application utilisait le GPU")
        total = len(c.echantillons) + c.lectures_muettes
        if total and c.lectures_muettes / total > config.FRACTION_MUETTE_MAX:
            non_concluant.append(f"{nom} : {c.lectures_muettes} mesures de capteurs manquantes")
    if instable:
        return Jugement(Verdict.INSTABLE, instable, thermique)

    # Scores
    scores = [c.score for c in charges if c.charge == TypeCharge.SCORE and c.score is not None]
    if scores and score_attendu:
        moyenne = statistics.fmean(scores)
        seuil = score_attendu * (1 - max(config.BAISSE_ANORMALE_MIN, 3 * t))
        if moyenne < seuil:
            return Jugement(Verdict.INSTABLE, [f"score anormalement bas ({moyenne:.0f} < {seuil:.0f})"])
    if scores and score_minimum is not None:
        moyenne = statistics.fmean(scores)
        if moyenne < score_minimum:
            return Jugement(Verdict.INSTABLE, [
                f"le score baisse ({moyenne:.0f} < {score_minimum:.0f}) : la VRAM corrige probablement des "
                "erreurs sans planter"])
    temp = [c.median("temp_gpu") for c in charges if c.charge == TypeCharge.SCORE]
    temp = [x for x in temp if x is not None]
    if len(temp) >= 2 and max(temp) - min(temp) > config.DERIVE_TEMP_MAX:
        non_concluant.append(f"température instable pendant la série de mesures ({min(temp):.0f}–{max(temp):.0f} °C)")

    # Point visé (charge légère, non bridée par la puissance)
    point_ko = False
    if frequence_visee:
        legeres = [c for c in charges if c.charge == TypeCharge.LEGERE and c.echantillons]
        for c in legeres:
            freqs = [e.freq_gpu for e in c.echantillons if e.freq_gpu is not None]
            if not freqs:
                continue
            if marque == Marque.NVIDIA:
                ok = statistics.median(freqs) >= frequence_visee - config.TOLERANCE_POINT_MHZ
            else:
                atteint = sum(f >= config.AMD_FRACTION_FREQ * frequence_visee for f in freqs) / len(freqs)
                ok = atteint >= config.AMD_FRACTION_TEMPS
            if not ok:
                point_ko = True
                non_concluant.append(
                    f"fréquence visée non atteinte ({statistics.median(freqs):.0f} MHz mesurés pour "
                    f"{frequence_visee:.0f} MHz visés) : le test ne prouve rien pour ce point")
    if non_concluant:
        return Jugement(Verdict.NON_CONCLUANT, non_concluant, point_non_atteint=point_ko)
    return Jugement(Verdict.STABLE)
