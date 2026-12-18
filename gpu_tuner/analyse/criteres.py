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
    sans_fin: bool = False  # l'outil s'est arrêté sans donner de résultat (ni fin normale, ni erreur)

    def fraction_bridee(self) -> float:
        """Part des mesures bridées par la puissance ou la température (SPEC.md §10.3)."""
        if not self.echantillons:
            return 0.0
        n = sum(1 for e in self.echantillons if e.bride_puissance or e.bride_thermique)
        return n / len(self.echantillons)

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
    # Causes du « non concluant », pour décider de la suite (SPEC.md §10.3) :
    environnement: bool = False  # activité, autre application, capteurs, température : pause si ça dure
    revenu: bool = False  # réglages revenus à l'origine sans événement : instable si ça se répète
    plafond_depasse: bool = False  # fréquence au-dessus du plafond demandé : le plafond n'est pas appliqué


def juger(marque: Marque, charges: list[ResultatCharge], *, score_attendu: float | None, t: float,
          frequence_visee: float | None, score_minimum: float | None = None,
          plafond: float | None = None) -> Jugement:
    """Applique les critères de §10.2 (instable) puis §10.3 (non concluant).

    `plafond` : plafond de fréquence demandé (NVIDIA). NVML ne sait pas le relire : il est vérifié ici
    par la fréquence mesurée (SPEC.md §2.2).
    """
    instable: list[str] = []
    non_concluant: list[str] = []
    thermique = False
    environnement = False
    revenu = False
    for c in charges:
        nom = f"{c.outil} ({c.charge.value})"
        if c.surchauffe:
            instable.append(f"{nom} : {c.surchauffe}")
            thermique = True
        if c.plantage:
            instable.append(f"{nom} : plantage de l'outil (code {c.code_sortie})")
        elif c.code_sortie != 0 and not c.erreurs_memoire:
            # §10.2 : un code de sortie anormal compte comme un plantage, même sans message d'erreur.
            instable.append(f"{nom} : l'outil s'est terminé anormalement (code {c.code_sortie})")
        if c.sans_fin:
            instable.append(f"{nom} : l'outil s'est arrêté sans résultat")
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
                revenu = True
        if c.activite:
            non_concluant.append(f"{nom} : activité au clavier ou à la souris pendant le test")
            environnement = True
        if c.autre_processus:
            non_concluant.append(f"{nom} : une autre application utilisait le GPU")
            environnement = True
        total = len(c.echantillons) + c.lectures_muettes
        if total and c.lectures_muettes / total > config.FRACTION_MUETTE_MAX:
            non_concluant.append(f"{nom} : {c.lectures_muettes} mesures de capteurs manquantes")
            environnement = True
        if c.charge == TypeCharge.SCORE and not c.plantage and not c.sans_fin and c.code_sortie == 0 \
                and not c.surchauffe and not c.bloque and c.score is None:
            non_concluant.append(f"{nom} : aucun score n'a pu être lu")
            environnement = True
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
        # Pas une cause « environnement » : refaire ne change rien si la carte chauffe pendant la série.
        # Après 3 essais, le réglage reste « non concluant » et n'est pas retenu (prudence).
        non_concluant.append(f"température instable pendant la série de mesures ({min(temp):.0f}–{max(temp):.0f} °C)")

    legeres = [c for c in charges if c.charge == TypeCharge.LEGERE and c.echantillons]
    # Plafond (NVIDIA) : en charge légère la carte monte au plus haut ; au-dessus du plafond demandé, il
    # n'est pas appliqué (fonction sans effet) et l'undervolt n'existe pas.
    plafond_ko = False
    if plafond:
        for c in legeres:
            freqs = [e.freq_gpu for e in c.echantillons if e.freq_gpu is not None]
            if freqs and statistics.median(freqs) > plafond + config.TOLERANCE_POINT_MHZ:
                plafond_ko = True
                non_concluant.append(
                    f"{nom_charge(c)} : {statistics.median(freqs):.0f} MHz mesurés pour un plafond de "
                    f"{plafond:.0f} MHz : le plafond n'est pas appliqué par le pilote")

    # Point visé (charge légère, non bridée par la puissance)
    point_ko = False
    if frequence_visee:
        for c in legeres:
            if c.fraction_bridee() > config.FRACTION_BRIDEE_MAX:
                # §10.3 : plus de 25 % des mesures bridées → la charge ne prouve rien pour ce point.
                point_ko = True
                non_concluant.append(
                    f"{nom_charge(c)} : {100 * c.fraction_bridee():.0f} % des mesures bridées par la puissance "
                    "ou la température : fréquence visée non atteinte, le test ne prouve rien pour ce point")
                continue
            freqs = [e.freq_gpu for e in c.echantillons
                     if e.freq_gpu is not None and not (e.bride_puissance or e.bride_thermique)]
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
        return Jugement(Verdict.NON_CONCLUANT, non_concluant, point_non_atteint=point_ko,
                        environnement=environnement, revenu=revenu, plafond_depasse=plafond_ko)
    return Jugement(Verdict.STABLE)


def nom_charge(c: ResultatCharge) -> str:
    return f"{c.outil} ({c.charge.value})"
