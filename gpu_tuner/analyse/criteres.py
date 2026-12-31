"""Critères stable / instable / non concluant (SPEC.md §10), avec seuils chiffrés."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .. import config
from ..langue import liste, phrases, tr, trn
from ..modeles import Echantillon, Marque, TypeCharge, Verdict

# Charges où la carte monte au plus haut de sa courbe quand rien ne la bride : elles éprouvent le point visé.
CHARGES_HAUTES = (TypeCharge.LEGERE, TypeCharge.SCORE)
# Code donné par Windows à un programme dont on ferme la fenêtre noire (« STATUS_CONTROL_C_EXIT »).
FENETRE_FERMEE = 0xC000013A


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
    autres_applications: tuple[str, ...] = ()  # leurs noms, quand le système les connaît (Windows)
    sans_fin: bool = False  # l'outil s'est arrêté sans donner de résultat (ni fin normale, ni erreur)
    fenetre_fermee: bool = False  # par quelqu'un qui était devant le PC

    @property
    def derangee(self) -> bool:
        """Par quelqu'un ou par une autre application : ce test est refait seul (`Session._executer_plan`)."""
        return self.activite or self.autre_processus or self.fenetre_fermee

    def fraction_bridee(self) -> float:
        """Part des mesures bridées par la puissance ou la température (SPEC.md §10.3)."""
        if not self.echantillons:
            return 0.0
        n = sum(1 for e in self.echantillons if e.bride_puissance or e.bride_thermique)
        return n / len(self.echantillons)

    def median(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons if getattr(e, attr) is not None]
        return statistics.median(v) if v else None

    def median_non_bridee(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons
             if getattr(e, attr) is not None and not (e.bride_puissance or e.bride_thermique)]
        return statistics.median(v) if v else None

    def moyenne(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons if getattr(e, attr) is not None]
        return statistics.fmean(v) if v else None

    def maximum(self, attr: str) -> float | None:
        v = [getattr(e, attr) for e in self.echantillons if getattr(e, attr) is not None]
        return max(v) if v else None


def passages_compares(charges: list[ResultatCharge]) -> list[ResultatCharge]:
    """§9.1 : passages du test de score pris à température stable (3 °C d'écart au plus). Les premiers servent de fin de
    préchauffage si la carte n'a pas encore sa température (elle chauffe encore, ou refroidit après la charge lourde). Il en
    faut au moins deux : sinon, tous, et `juger` dit la température instable."""
    tous = [c for c in charges if c.charge == TypeCharge.SCORE]
    for debut in range(len(tous) - 1):
        temp = [t for c in tous[debut:] if (t := c.median("temp_gpu")) is not None]
        if not temp or max(temp) - min(temp) <= config.DERIVE_TEMP_MAX:
            return tous[debut:]
    return tous


def manque_un_passage(charges: list[ResultatCharge]) -> bool:
    """La moyenne du score ne porte pas encore sur `PASSAGES_MIN` passages à température stable."""
    gardes = passages_compares(charges)
    temp = [t for c in gardes if (t := c.median("temp_gpu")) is not None]
    return len(gardes) < config.PASSAGES_MIN or bool(temp) and max(temp) - min(temp) > config.DERIVE_TEMP_MAX


@dataclass
class Jugement:
    verdict: Verdict
    motifs: list[str] = field(default_factory=list)
    thermique: bool = False
    point_non_atteint: bool = False
    # Causes du « non concluant », pour décider de la suite (SPEC.md §10.3) :
    environnement: bool = False  # activité, autre application, capteurs : pause si ça dure
    revenu: bool = False  # réglages revenus à l'origine sans événement : instable si ça se répète
    plafond_depasse: bool = False  # fréquence au-dessus du plafond demandé : le plafond n'est pas appliqué
    derange: bool = False  # par quelqu'un ou par une autre application
    causes: list[str] = field(default_factory=list)  # celles d'`environnement`, dites une seule fois chacune
    memoire: bool = False  # le test de mémoire a vu des erreurs : c'est elle qui doit reculer le plus


def juger(marque: Marque, charges: list[ResultatCharge], *, score_attendu: float | None, t: float,
          frequence_visee: float | dict[TypeCharge, float] | None, score_minimum: float | None = None,
          plafond: float | None = None, serie_courte: bool = True,
          puissance_respectee: bool = False) -> Jugement:
    """Applique les critères de §10.2 (instable) puis §10.3 (non concluant).

    `frequence_visee` : par type de charge (chaque charge a sa fréquence de référence), ou un seul nombre
    pour la charge légère.
    `puissance_respectee` (mode 1) : une carte que sa limite de puissance empêche d'atteindre la fréquence visée, dans toutes
    les charges, n'a rien raté. Elle va aussi vite que cette limite le permet, et c'est ce qui est jugé.
    `plafond` : plafond de fréquence demandé (NVIDIA). NVML ne sait pas le relire : il est vérifié ici
    par la fréquence mesurée (SPEC.md §2.2).
    `serie_courte` : scores pris à la suite pour être comparés. Faux pour la validation longue, où la carte chauffe et
    refroidit d'une charge à l'autre : elle cherche des plantages, le score est mesuré ensuite (phase « mesure »).
    """
    instable: list[str] = []
    non_concluant: list[str] = []
    thermique = False
    causes: list[str] = []
    revenu = False

    def empeche(c: ResultatCharge, texte: str) -> None:
        non_concluant.append(_motif(c, texte))
        if texte not in causes:
            causes.append(texte)

    for c in charges:
        if c.surchauffe:
            instable.append(_motif(c, c.surchauffe))
            thermique = True
        if c.plantage:
            instable.append(_motif(c, tr("plantage de l'outil (code {code})", code=c.code_sortie)))
        elif c.fenetre_fermee:  # par quelqu'un : ce n'est pas un plantage, et rien n'est prouvé
            empeche(c, tr("la fenêtre du test a été fermée"))
        elif c.code_sortie != 0 and not c.erreurs_memoire:
            # §10.2 : un code de sortie anormal compte comme un plantage, même sans message d'erreur.
            instable.append(_motif(c, tr("l'outil s'est terminé anormalement (code {code})", code=c.code_sortie)))
        if c.sans_fin and not c.fenetre_fermee:
            instable.append(_motif(c, tr("l'outil s'est arrêté sans résultat")))
        if c.bloque:
            instable.append(_motif(c, tr("test bloqué (aucune progression)")))
        if c.artefacts:
            instable.append(_motif(c, trn("{n} artefact détecté", "{n} artefacts détectés", c.artefacts)))
        if c.erreurs_memoire:
            instable.append(_motif(c, trn("{n} erreur de VRAM", "{n} erreurs de VRAM", c.erreurs_memoire)))
        for e in c.evenements:
            instable.append(_motif(c, e))
        if c.reglage_revenu:
            if c.evenements:
                instable.append(_motif(c, tr("réglages revenus à l'origine après une réinitialisation du pilote")))
            else:
                non_concluant.append(_motif(c, tr("réglages revenus à l'origine sans événement")))
                revenu = True
        if c.activite:
            empeche(c, tr("activité au clavier ou à la souris pendant le test"))
        if c.autre_processus:
            texte = tr("une autre application a été ouverte ou a utilisé la carte pendant le test")
            if c.autres_applications:
                texte = tr("une autre application a été ouverte ou a utilisé la carte pendant le test ({noms})",
                           noms=liste(c.autres_applications))
            empeche(c, texte)
        total = len(c.echantillons) + c.lectures_muettes
        if total and c.lectures_muettes / total > config.FRACTION_MUETTE_MAX:
            empeche(c, trn("{n} mesure de capteurs manquante", "{n} mesures de capteurs manquantes",
                           c.lectures_muettes))
        if c.charge == TypeCharge.SCORE and not c.plantage and not c.sans_fin and c.code_sortie == 0 \
                and not c.surchauffe and not c.bloque and c.score is None:
            empeche(c, tr("aucun score n'a pu être lu"))
    if instable:
        return Jugement(Verdict.INSTABLE, instable, thermique, memoire=any(c.erreurs_memoire for c in charges))

    # Scores
    passages = passages_compares(charges) if serie_courte else [c for c in charges if c.charge == TypeCharge.SCORE]
    scores = [c.score for c in passages if c.score is not None]
    if scores and score_attendu:
        moyenne = statistics.fmean(scores)
        seuil = score_attendu * (1 - max(config.BAISSE_ANORMALE_MIN, 3 * t))
        if moyenne < seuil:
            return Jugement(Verdict.INSTABLE, [tr("score anormalement bas ({score} < {minimum})",
                                                  score=f"{moyenne:.0f}", minimum=f"{seuil:.0f}")])
    if scores and score_minimum is not None:
        moyenne = statistics.fmean(scores)
        if moyenne < score_minimum:
            return Jugement(Verdict.INSTABLE, [tr(
                "le score baisse ({score} < {minimum}) : performances perdues sans plantage (VRAM qui corrige des "
                "erreurs, ou carte trop sous-alimentée qui ralentit)",
                score=f"{moyenne:.0f}", minimum=f"{score_minimum:.0f}")])
    temp = [t for c in passages if (t := c.median("temp_gpu")) is not None]
    if serie_courte and temp and max(temp) - min(temp) > config.DERIVE_TEMP_MAX:
        # Pas une cause « environnement » : refaire ne change rien si la carte chauffe pendant la série.
        # Après 3 essais, le réglage reste « non concluant » et n'est pas retenu (prudence).
        non_concluant.append(tr("température instable pendant la série de mesures ({mini}–{maxi} °C)",
                                mini=f"{min(temp):.0f}", maxi=f"{max(temp):.0f}"))

    # Charges « haute fréquence » : celles où la carte monte au plus haut de sa courbe si rien ne la bride
    # (charge légère, score). Ce sont elles qui éprouvent le point visé d'un undervolt (SPEC.md §9.2).
    hautes = [c for c in charges if c.charge in CHARGES_HAUTES and c.echantillons]
    # Plafond (NVIDIA) : au-dessus du plafond demandé, il n'est pas appliqué (fonction sans effet) et
    # l'undervolt n'existe pas.
    plafond_ko = False
    if plafond:
        for c in hautes:
            freqs = [e.freq_gpu for e in c.echantillons if e.freq_gpu is not None]
            if freqs and statistics.median(freqs) > plafond + config.TOLERANCE_POINT_MHZ:
                plafond_ko = True
                non_concluant.append(_motif(c, tr(
                    "{mesure} MHz mesurés pour un plafond de {plafond} MHz : le plafond n'est pas appliqué par le "
                    "pilote", mesure=f"{statistics.median(freqs):.0f}", plafond=f"{plafond:.0f}")))

    # Point visé : prouvé si AU MOINS UNE charge haute fréquence, non bridée, l'a atteint. Une charge bridée
    # par la puissance ou la chaleur (plus de 25 % des mesures, §10.3) ne prouve rien pour ce point : sous
    # FurMark, la carte reste bridée et loin de sa fréquence maximale, là où un undervolt échoue (partie 5).
    point_ko = False
    visees = _visees(frequence_visee)
    candidates = [c for c in hautes if c.charge in visees]
    if candidates:
        raisons: list[str] = []
        prouve = False
        autre_cause = False  # autre chose que la limite de puissance
        for c in candidates:
            visee = visees[c.charge]
            if c.fraction_bridee() > config.FRACTION_BRIDEE_MAX:
                raisons.append(_motif(c, tr("{part} % des mesures bridées par la puissance ou la température",
                                            part=f"{100 * c.fraction_bridee():.0f}")))
                chaude = sum(1 for e in c.echantillons if e.bride_thermique) / len(c.echantillons)
                autre_cause = autre_cause or chaude > config.FRACTION_BRIDEE_MAX
                continue
            freqs = [e.freq_gpu for e in c.echantillons
                     if e.freq_gpu is not None and not (e.bride_puissance or e.bride_thermique)]
            if not freqs:
                continue
            if marque == Marque.NVIDIA:
                ok = statistics.median(freqs) >= visee - config.TOLERANCE_POINT_MHZ
            else:
                atteint = sum(f >= config.AMD_FRACTION_FREQ * visee for f in freqs) / len(freqs)
                ok = atteint >= config.AMD_FRACTION_TEMPS
            if ok:
                prouve = True
            else:
                autre_cause = True
                raisons.append(_motif(c, tr("{mesure} MHz mesurés pour {visee} MHz visés",
                                            mesure=f"{statistics.median(freqs):.0f}", visee=f"{visee:.0f}")))
        if not prouve and raisons and (autre_cause or not puissance_respectee):
            point_ko = True
            non_concluant.append(tr("fréquence visée non atteinte par une charge non bridée ({raisons}) : le test "
                                    "ne prouve rien pour ce point", raisons=phrases(raisons)))
    if non_concluant:
        return Jugement(Verdict.NON_CONCLUANT, non_concluant, point_non_atteint=point_ko,
                        environnement=bool(causes), revenu=revenu, plafond_depasse=plafond_ko, causes=causes,
                        derange=any(c.derangee for c in charges))
    return Jugement(Verdict.STABLE)


def _visees(frequence_visee: float | dict[TypeCharge, float] | None) -> dict[TypeCharge, float]:
    """Fréquence visée par charge. Un seul nombre : la charge légère seulement (usage historique)."""
    if not frequence_visee:
        return {}
    if isinstance(frequence_visee, dict):
        return {c: f for c, f in frequence_visee.items() if f}
    return {TypeCharge.LEGERE: float(frequence_visee)}


def _motif(c: ResultatCharge, texte: str) -> str:
    return tr("{nom} : {texte}", nom=f"{c.outil} ({c.charge.libelle})", texte=texte)
