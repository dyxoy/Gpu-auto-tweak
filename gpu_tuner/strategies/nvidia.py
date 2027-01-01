"""Stratégie NVIDIA : décalage Δ + plafond F par NVML (SPEC.md §8.1).

Avec un plafond F et un décalage Δ > 0, la carte atteint F à un point plus bas de sa courbe,
donc avec moins de tension. La courbe n'a pas besoin d'être lue.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from .. import config
from ..langue import tr
from ..modeles import Marque, Mode, Reglage, Verdict
from .base import ETAPE_MEMOIRE, ETAPE_UNDERVOLT, SANS_PLAFOND, SANS_UNDERVOLT, Strategie, arrondir_bas

if TYPE_CHECKING:
    from ..moteur import ResultatEssai

PAS = 15
GROS_PAS_UV = 60
GROS_PAS_VRAM = 5  # 5 pas fins de 50 MHz mesurés
# Mode 1 avec undervolting : la courbe est coupée à cette distance de la fréquence de la carte en charge lourde
MARGE_PLAFOND_OC = 60
TOURS_MODE_2 = 4  # le décalage puis le plafond montent l'un après l'autre, au plus tant de fois


class StrategieNvidia(Strategie):
    _sans_plafond: int | None = None  # mode 1 avec undervolting : décalage maximal trouvé sans couper la courbe
    _pas_compares = False  # mode 2 : un pas de décalage de moins a déjà été comparé (_pas_plus_lent)

    def _r(self, d: int = 0, f: int = 0, m: int | None = None) -> Reglage:
        return self.base.avec(decalage_gpu_mhz=d, plafond_gpu_mhz=f,
                           decalage_vram_mhz=self.o["decalage_vram_mhz"] if m is None else m)

    def rechercher(self) -> Reglage | None:
        mode = self.s.options.mode
        if mode == Mode.OC and not self.s.options.coeur_actif():
            return self._vram(self.sans_coeur())
        if mode == Mode.OC:
            d = self.chercher_max(lambda x: self._r(x), 0, 75, PAS, self.pl["decalage_gpu_mhz"].max,
                                  depart=self.s.depart_gpu)
            r = self._r(d or 0)
            if self.s.options.undervolting:
                r = self._ajouter_undervolt(r)
            return self._vram(r)
        if mode == Mode.OC_UV:
            r = self._oc_uv()
            return self._vram(r) if r is not None else None
        return self._uv()

    # ------------------------------------------------------------------ mode 1 : « Undervolting »
    def _ajouter_undervolt(self, r: Reglage) -> Reglage:
        """C'est le haut de la courbe qui plante le premier. Freinée par sa limite de puissance, la carte n'y monte presque
        jamais en charge lourde : ce haut est coupé (plafond un peu au-dessus de sa fréquence en charge lourde), et le
        décalage monte plus loin. Chaque fréquence demande alors moins de tension, donc moins de watts, que la carte
        rend en fréquence."""
        d, pl_f = r["decalage_gpu_mhz"], self.pl["plafond_gpu_mhz"]
        freq = self.ref.f_score if r == self.o else self.s.essai(r).freq_score or self.ref.f_score
        f = max(math.ceil((freq + MARGE_PLAFOND_OC) / PAS) * PAS, pl_f.min)
        if f > pl_f.max or f >= self.ref.f_haute + d:  # rien à couper : la carte monte déjà tout en haut
            self.dire_undervolt(False)
            return r
        self.s.observateur("etape", ETAPE_UNDERVOLT)
        plus = self.chercher_max(lambda x: self._r(x, f), d, 2 * PAS, PAS, self.pl["decalage_gpu_mhz"].max)
        if not plus or plus <= d or not self.plus_rapide(r, self._r(plus, f)):
            self.dire_undervolt(False)
            return r
        self._sans_plafond = d
        return self._r(plus, f)

    # ------------------------------------------------------------------ mode 2
    def _oc_uv(self) -> Reglage | None:
        """Même chaleur, plus de performances (SPEC.md §7, mode 2).

        Plafond F = fréquence la plus haute atteinte à l'origine (charge légère), décalage Δ > 0 : chaque
        fréquence est atteinte à une tension plus basse. En charge légère, même fréquence qu'à l'origine avec
        moins de tension ; en charge lourde (bridée par la limite de puissance, restée à l'origine), la carte
        monte plus haut pour les mêmes watts. Si la consommation mesurée dépasse quand même celle d'origine,
        le plafond redescend jusqu'à la retrouver : on garde le plus haut qui tient.

        Carte loin de sa limite de puissance : elle tourne déjà à son plafond, qui doit donc monter, voir `_monter_plafond`.
        """
        dmax = self.pl["decalage_gpu_mhz"].max
        pl_f = self.pl["plafond_gpu_mhz"]
        f_haut = min(max(arrondir_bas(self.ref.f_haute, PAS), pl_f.min), pl_f.max)
        d = self.chercher_max(lambda x: self._r(x, f_haut), 0, 60, PAS, dmax,
                              depart=self.s.depart_gpu) or 0
        # Après la marge, il doit rester au moins 2 pas de décalage : de quoi reculer d'un pas sans perdre l'OC.
        if d < config.MARGES[Marque.NVIDIA]["gpu_mhz"] + 2 * PAS:
            self.explication = tr(
                "Cette carte a trop peu de marge (décalage stable maximal {decalage} MHz) pour baisser la tension en "
                "gagnant des performances à chaleur égale. Essayez le mode 3 (undervolting), qui garde les "
                "performances avec moins de chaleur.", decalage=d)
            return None
        r = self._r(d, f_haut)
        e = self.s.essai(r)
        if e.stable and not self.meme_chaleur(e.puissance_w):
            # Trop de watts : plafond le plus haut qui garde la consommation d'origine.
            def tient(f: int, phase: str) -> bool:
                ef = self.s.essai(self._r(d, f), phase)
                return ef.stable and self.meme_chaleur(ef.puissance_w)

            depart = min(max(arrondir_bas(self.ref.f_score, PAS), pl_f.min), f_haut)
            if not tient(depart, "gros"):
                self.explication = tr("Même avec la fréquence d'origine, la consommation dépasse celle d'origine : "
                                      "aucun gain possible à chaleur égale sur cette carte.")
                return None
            f = self.chercher_max(lambda x: self._r(d, x), depart, 60, PAS, f_haut, test=tient)
            r = self._r(d, f if f is not None else depart)
            e = self.s.essai(r)
        elif e.stable:
            r = self._monter_plafond(r)
            e = self.s.essai(r)
        if not e.stable or (e.score is not None and e.score < self.ref.score * (1 - self.ref.t)):
            self.explication = tr("Aucun réglage plus performant à chaleur égale n'a tenu les essais.")
            return None
        return r

    def _monter_plafond(self, r: Reglage) -> Reglage:
        """Une carte que sa limite de puissance ne freine pas tourne à son plafond : laissé à la fréquence d'origine, il lui
        interdisait tout gain (RTX 5070, 01/01/2027 : 117 W au lieu de 133, et 0,9 % de moins). Les watts économisés par la
        tension plus basse sont rendus en fréquence : le plafond monte tant que la carte est stable, sans consommer plus
        qu'à l'origine."""
        d, f = r["decalage_gpu_mhz"], r["plafond_gpu_mhz"]
        e = self.s.essai(r)
        if (e.freq_score or 0.0) < f - 2 * PAS:  # freinée par ses watts : un plafond plus haut ne change rien
            return r
        haut = self._plafond_le_plus_haut(d, f, e.score or 0.0)
        if haut == f and d - 2 * PAS >= config.MARGES[Marque.NVIDIA]["gpu_mhz"] + 2 * PAS:
            # Décalage à sa limite : avec un peu plus de tension, elle va parfois plus haut, encore sous les watts d'origine.
            d -= 2 * PAS
            haut = self._plafond_le_plus_haut(d, f, e.score or 0.0)
        if haut == f:
            return r
        for _ in range(TOURS_MODE_2):
            # Plus haut sur sa courbe, elle supporte parfois un plus grand décalage, qui libère encore des watts.
            plus, f = self._decalage_le_plus_grand(d, haut), haut
            if plus == d:
                break
            d = plus
            haut = self._plafond_le_plus_haut(d, f, self.s.essai(self._r(d, f)).score or 0.0)
            if haut == f:
                break
        return self._r(d, haut)

    def _decalage_le_plus_grand(self, d: int, f: int) -> int:
        return self.chercher_max(lambda x: self._r(x, f), d, 2 * PAS, PAS, self.pl["decalage_gpu_mhz"].max) or d

    def _plafond_le_plus_haut(self, d: int, f: int, score: float) -> int:
        """À ce décalage, le plafond le plus haut (f compris) qui tient sans consommer plus qu'à l'origine ni ralentir."""
        scores = {f: score}

        def tient(x: int, phase: str) -> bool:
            minimum = max(v for k, v in scores.items() if k < x) * (1 - self.ref.t)
            e = self.s.essai(self._r(d, x), phase, score_minimum=minimum)
            if not e.stable or not self.meme_chaleur(e.puissance_w):
                return False
            scores[x] = e.score or 0.0
            return True

        # Au-dessus, même après la marge, la tension ne serait plus sous celle d'origine.
        borne = min(arrondir_bas(self.ref.f_haute, PAS) + d - 2 * PAS, self.pl["plafond_gpu_mhz"].max)
        return self.chercher_max(lambda x: self._r(d, x), f, 60, PAS, borne, test=tient) or f

    # ------------------------------------------------------------------ mode 3
    def _uv(self) -> Reglage | None:
        """Même fréquence, moins de tension : plafond à la fréquence la plus haute atteinte à l'origine, puis le plus grand
        décalage que CETTE carte supporte. Aucune charge ne tourne donc moins vite qu'à l'origine."""
        if self.s.options.perte_max and self.s.options.mode == Mode.UV:
            return self._uv_avec_perte()
        f = self._plafond_origine()
        if self.s.options.mode == Mode.OC and f < self.ref.f_haute - PAS:  # mode 1 sans le cœur : plafond de fréquence non réglable sur cette carte
            self.explication = tr(SANS_PLAFOND)
            return None
        premier = min(self.s.depart_gpu or GROS_PAS_UV, self.pl["decalage_gpu_mhz"].max) // PAS * PAS
        if premier >= 2 * PAS:  # le premier essai de la montée (gardé en mémoire : il n'est pas refait)
            e = self.s.essai(self._r(premier, f))  # sans score minimum : une perte peut venir du plafond lui-même
            if e.stable:
                f = self._plafond_corrige(self._r(premier, f), e)["plafond_gpu_mhz"]
        d = self._decalage_sans_perte(f, self.ref.score)
        if d < config.MARGES[Marque.NVIDIA]["gpu_mhz"] + PAS + self._releve(f):  # plus rien après la marge
            self.explication = tr(SANS_UNDERVOLT)
            return None
        return self._r(d, f)

    def _releve(self, f: int) -> int:
        """De combien ce plafond dépasse celui d'origine. Autant de décalage ne sert alors qu'à l'atteindre, sans baisser
        la tension."""
        return PAS if f > self._plafond_origine() else 0  # `_plafond_corrige` ne le monte que d'un pas

    def _plafond_corrige(self, r: Reglage, e: ResultatEssai) -> Reglage:
        """Certaines cartes tournent un peu SOUS le plafond demandé (RTX 5070, 30/12/2026 : 2872 MHz pour un plafond de 2880,
        fréquence d'origine 2880) : le plafond monte alors d'un pas, une seule fois, pour garder la fréquence d'origine."""
        f = r["plafond_gpu_mhz"]
        origine = self.origine_mesuree(e, "freq_score", self.ref.f_score)
        if (e.freq_score is None or e.freq_score >= origine - PAS / 3 or self._releve(f)
                or f + PAS > self.pl["plafond_gpu_mhz"].max or r["decalage_gpu_mhz"] < 2 * PAS):
            return r
        e.noter(tr("fréquence un peu plus basse qu'à l'origine ({freq} MHz au lieu de {origine} MHz) : la limite de fréquence "
                   "monte d'un cran", freq=f"{e.freq_score:.0f}", origine=f"{origine:.0f}"))
        return r.avec(plafond_gpu_mhz=f + PAS)

    def _plafond_origine(self) -> int:
        """Arrondi au pas du dessus : jamais sous la fréquence d'origine."""
        p = self.pl["plafond_gpu_mhz"]
        return min(max(math.ceil(self.ref.f_haute / PAS) * PAS, p.min), p.max)

    def _uv_avec_perte(self) -> Reglage | None:
        """Perte permise par l'utilisateur (--perte-max) : la fréquence baisse d'abord, puis la tension."""
        perte = self.s.options.perte_max
        seuil = self.ref.score * (1 - perte + min(self.ref.t, perte) / 2)  # demi-marge contre le bruit
        f = arrondir_bas(self.ref.f_score, PAS)
        f_haut = arrondir_bas(self.ref.f_haute, PAS)
        # Plafond : le plus bas qui garde les performances (marge T pour le bruit de mesure).
        e = self.s.essai(self._r(0, f))
        while (not e.stable or (e.score or 0) < seuil) and f + PAS <= f_haut:
            f += PAS
            e = self.s.essai(self._r(0, f))
        if not e.stable or (e.score or 0) < seuil:
            return None
        while f - PAS >= max(self.pl["plafond_gpu_mhz"].min, self.ref.f_score * config.PLAFOND_UV_MIN):
            e2 = self.s.essai(self._r(0, f - PAS))
            if not e2.stable or (e2.score or 0) < seuil:
                break
            f -= PAS
        # Déjà mesuré (cache) : le plafond retenu, sans décalage.
        return self._r(self._decalage_sans_perte(f, self.s.essai(self._r(0, f)).score or self.ref.score), f)

    def _decalage_sans_perte(self, f: int, score_sans_decalage: float) -> int:
        """Le plus grand décalage stable à ce plafond, donc la tension la plus basse, sans perte de performances."""
        # Le décalage monte tant que la carte est stable ET garde ses performances : trop sous-alimentée, une
        # carte peut rester stable mais ralentir à fréquence affichée égale (vu sur la RTX 5070, partie 6).
        # Comparaison au meilleur score déjà mesuré plus bas à ce plafond, à la variation normale près (comme
        # pour la VRAM) : le bruit de mesure n'arrête pas la montée, une vraie baisse si.
        scores: dict[int, float] = {0: score_sans_decalage}

        def tient(x: int, phase: str) -> bool:
            minimum = max(v for k, v in scores.items() if k < x) * (1 - self.ref.t)
            ex = self.s.essai(self._r(x, f), phase, score_minimum=minimum)
            if ex.stable and ex.score is not None:
                if ex.score < minimum:  # premier essai, fait sans score minimum (`_uv`)
                    self.noter_plus_lent(ex, minimum)
                    return False
                scores[x] = ex.score
            return ex.stable

        return self.chercher_max(lambda x: self._r(x, f), 0, GROS_PAS_UV, PAS, self.pl["decalage_gpu_mhz"].max, test=tient,
                                 depart=self.s.depart_gpu) or 0

    # ------------------------------------------------------------------ VRAM (après le GPU, puis ensemble)
    def _vram(self, r: Reglage) -> Reglage:
        """Mémoire cherchée avec le cœur à l'origine. Avec le cœur poussé à sa limite, c'est lui qui plantait au bout de
        quelques minutes, et la mémoire était accusée : une carte simulée sur deux perdait presque tout son gain."""
        if not self.s.options.vram_active() or self.pl["decalage_vram_mhz"].max <= self.o["decalage_vram_mhz"]:
            return r
        if self.s.calibrer_vram("decalage_vram_mhz") is None:
            return r
        self.s.observateur("etape", ETAPE_MEMOIRE)
        seule = self._r()
        # Pas exprimés en MHz effectifs (50 et 250 MHz), convertis dans l'unité du pilote mesurée.
        pas_fin = self._pas_vram()
        return r.avec(decalage_vram_mhz=self.chercher_memoire(seule, "decalage_vram_mhz", GROS_PAS_VRAM * pas_fin, pas_fin))

    # ------------------------------------------------------------------ marges et recul (§8.3)
    def marges(self, r: Reglage) -> Reglage | None:
        marge = config.MARGES[Marque.NVIDIA]
        d = max(0, r["decalage_gpu_mhz"] - marge["gpu_mhz"])
        m = r["decalage_vram_mhz"]
        if m:
            facteur = self.s.facteur_vram or 1.0
            m = max(0, m - math.ceil(marge["vram_mhz_mesures"] / facteur))
        return r.avec(decalage_gpu_mhz=d, decalage_vram_mhz=m)

    def _pas_vram(self) -> int:
        facteur = self.s.facteur_vram or 1.0
        return max(1, round(50 / facteur))

    def reculer(self, r: Reglage, memoire: bool = False, dernier: bool = False) -> Reglage | None:
        d, m = r["decalage_gpu_mhz"], r["decalage_vram_mhz"]
        moins = m if dernier else self._pas_vram() * (GROS_PAS_VRAM if memoire else 1)
        if d < PAS and m <= 0:
            return None
        if self.s.options.mode == Mode.OC_UV and d < 2 * PAS:
            # Mode 2 sans décalage = un simple plafond : moins de performances, pas le but du mode.
            self.explication = tr(
                "La validation longue a échoué jusqu'au dernier pas de décalage : cette carte n'a pas assez de "
                "marge pour gagner des performances à chaleur égale. Essayez le mode 3 (undervolting).")
            return None
        if self._uv_strict() and d < 2 * PAS + self._releve(r["plafond_gpu_mhz"]):  # sans décalage, il ne resterait que les réglages d'origine
            return None
        if self._sans_plafond is not None and r["plafond_gpu_mhz"]:
            normal = self._sans_plafond - config.MARGES[Marque.NVIDIA]["gpu_mhz"]
            if dernier or d - PAS <= normal:
                # Mode 1 : à ce décalage, la carte tenait aussi sans couper la courbe. Trop d'échecs ramènent là d'un coup,
                # et le réglage normal repart avec tous ses essais (sinon il paierait pour ceux de l'undervolting).
                self.undervolt_abandonne = True
                self.dire_undervolt(False)
                return r.avec(plafond_gpu_mhz=0, decalage_gpu_mhz=max(0, min(d - PAS, normal)),
                              decalage_vram_mhz=max(min(m, 0), m - self._pas_vram() * (GROS_PAS_VRAM if memoire else 1)))
        if (self.s.options.undervolting_seul() and r["plafond_gpu_mhz"]
                and d < 2 * PAS + self._releve(r["plafond_gpu_mhz"])):  # la tension ne baisse plus : reste la mémoire
            return r.avec(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=max(min(m, 0), m - moins))
        # Baisser Δ à plafond égal : la consommation ne peut que baisser (mode 2 : chaleur toujours ≤ origine).
        return r.avec(decalage_gpu_mhz=d - PAS if d >= PAS else d,
                      decalage_vram_mhz=max(min(m, 0), m - moins))

    def _uv_strict(self) -> bool:
        o = self.s.options
        return o.mode == Mode.UV and not o.perte_max and o.revalider is None

    def _pas_plus_lent(self, r: Reglage, mesure: ResultatEssai) -> Reglage | None:
        """Mode 2 : réglage final mesuré plus lent qu'à l'origine → un pas de décalage de moins est
        mesuré aussi, une seule fois, et le plus rapide des deux est gardé. La marge peut faire tomber la carte juste sous
        un cran de tension : bridée par la puissance, elle perd alors de la fréquence ; un pas plus bas, elle garde le cran
        du dessus et gagne. None : même le plus rapide est nettement plus lent qu'à l'origine, ce n'est pas le but du mode."""
        score = mesure.score
        if score is None:
            return r
        origine = self.origine_mesuree(mesure, "score", self.ref.score)
        if (score < origine and r["decalage_gpu_mhz"] >= 2 * PAS
                and not self._pas_compares):
            self._pas_compares = True
            plus_bas = r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - PAS)
            e = self.s.essai(plus_bas, "mesure")
            if e.verdict == Verdict.INSTABLE:
                return plus_bas  # moins poussé et pourtant instable : le moteur recule à partir de lui
            if e.stable and self.meme_chaleur(e.puissance_w, e) and (e.score or 0) > score:
                r, score = plus_bas, e.score or 0
        if score < origine * (1 - self.ref.t) and self.s.options.revalider is None:
            self.explication = tr("Aucun réglage plus performant à chaleur égale n'a tenu les essais.")
            return None
        return r

    def verifier_final(self, r: Reglage, mesure: ResultatEssai) -> Reglage | None:
        if self.s.options.mode == Mode.OC_UV:
            if self.meme_chaleur(mesure.puissance_w, mesure):
                return self._pas_plus_lent(r, mesure)
            f = r["plafond_gpu_mhz"] - PAS  # trop de watts : plafond plus bas, donc moins de tension
            if mesure.freq_score is not None:  # au-dessus de la fréquence mesurée, un plafond ne change rien
                f = min(f, arrondir_bas(mesure.freq_score, PAS))
            origine = self.origine_mesuree(mesure, "freq_score", self.ref.f_score)
            if f < max(arrondir_bas(origine, PAS), self.pl["plafond_gpu_mhz"].min):
                return None
            return r.avec(plafond_gpu_mhz=f)
        seul = self.s.options.undervolting_seul() and r["plafond_gpu_mhz"] > 0
        strict = self._uv_strict() or seul
        if strict and (corrige := self._plafond_corrige(r, mesure)) != r:
            return corrige
        if not (self.s.options.mode == Mode.UV or seul) or self.memes_performances(mesure):
            return r
        if strict:  # trop sous-alimentée, la carte ralentit sans planter : un peu plus de tension
            moins = self.reculer(r)
            self.explication = "" if moins is not None else tr(SANS_UNDERVOLT)
            return moins
        f = r["plafond_gpu_mhz"] + PAS
        if f > arrondir_bas(self.ref.f_haute, PAS):
            return None
        return r.avec(plafond_gpu_mhz=f)
