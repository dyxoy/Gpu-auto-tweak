"""Stratégie AMD : fréquence max et tension globale par ADLX (SPEC.md §8.2).

Valable en valeurs absolues (RDNA2/3) comme en décalages (RDNA4) : la stratégie ne
travaille qu'en écarts par rapport à l'origine.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .. import config
from ..langue import tr
from ..modeles import Marque, Mode, Reglage
from .base import ETAPE_MEMOIRE, ETAPE_UNDERVOLT, SANS_UNDERVOLT, Strategie, arrondir_bas

if TYPE_CHECKING:
    from ..moteur import ResultatEssai

F, V, M = "freq_max_gpu", "tension_gpu", "freq_max_vram"


class StrategieAmd(Strategie):
    def _r(self, f: int | None = None, v: int | None = None, m: int | None = None) -> Reglage:
        o = self.o
        return self.base.avec(**{F: o[F] if f is None else f, V: o[V] if v is None else v,
                                 M: o[M] if m is None else m})

    def _p(self, cle: str, pas: int) -> int:
        """Pas de la stratégie arrondi au multiple supérieur du pas déclaré par le pilote."""
        pilote = max(1, self.pl[cle].pas)
        return -(-pas // pilote) * pilote

    def rechercher(self) -> Reglage | None:
        mode = self.s.options.mode
        if mode == Mode.OC and not self.s.options.coeur_actif():
            return self._vram(self.sans_coeur())
        if mode == Mode.OC:
            r = self._r(f=self._monter_frequence(None))
            if self.s.options.undervolting:
                self.s.observateur("etape", ETAPE_UNDERVOLT)
                autre = self._tension_puis_frequence()
                if autre is not None and self.plus_rapide(r, self._r(f=autre[0], v=autre[1])):
                    r = self._r(f=autre[0], v=autre[1])
                else:
                    self.dire_undervolt(False)
            return self._vram(r)
        if mode == Mode.OC_UV:
            return self._oc_uv()
        return self._uv()

    # ------------------------------------------------------------------ mode 1 : fréquence max
    def _monter_frequence(self, v: int | None) -> int:
        o = self.o
        montee: list[float] = [self.ref.score]

        def test(f: int, phase: str) -> bool:
            e = self.s.essai(self._r(f=f, v=v), phase)
            if not e.stable:
                return False
            # §8.2 : une hausse qui n'apporte pas au moins T en 2 pas n'est pas poursuivie. (Jamais pas par pas : 25 MHz
            # de plus ne donnent qu'1 % au mieux, moins que T, et la montée s'arrêtait toujours au deuxième.)
            if phase == "gros" and e.score is not None:
                montee.append(e.score)
                return len(montee) < 3 or e.score >= montee[-3] * (1 + self.ref.t)
            return True

        pas_gros = self._p(F, 50 if v is None else 25)
        f = self.chercher_max(lambda x: self._r(f=x, v=v), o[F], pas_gros, self._p(F, 10), self.pl[F].max,
                              test=test)
        return f if f is not None else o[F]

    def _tension_puis_frequence(self) -> tuple[int, int] | None:
        """(Fréquence max, tension) : la tension la plus basse, puis la fréquence max la plus haute qui tient avec elle."""
        o = self.o
        v = self.chercher_min(lambda x: self._r(v=x), o[V], self._p(V, 25), self._p(V, 5), self.pl[V].min)
        if v is None or v >= o[V] - 15:
            return None  # pas d'undervolt possible : le mode 2 n'a rien à proposer
        f = o[F]
        for _ in range(3):  # au plus 3 alternances
            f_nouveau = self._monter_frequence(v)
            # Revalidation de la tension avec la nouvelle fréquence (charges légères comprises).
            v_nouveau = v
            while not self.stable(self._r(f=f_nouveau, v=v_nouveau), "fin") and v_nouveau < o[V] - 15:
                v_nouveau += self._p(V, 5)
            if not self.stable(self._r(f=f_nouveau, v=v_nouveau), "fin"):
                f_nouveau, v_nouveau = f, v
            v_bas = self.chercher_min(lambda x, f=f_nouveau: self._r(f=f, v=x), v_nouveau, self._p(V, 25),
                                     self._p(V, 5), self.pl[V].min)
            v_bas = v_nouveau if v_bas is None else v_bas
            if (f_nouveau, v_bas) == (f, v):
                break
            f, v = f_nouveau, v_bas
        return f, v

    # ------------------------------------------------------------------ mode 2
    def _oc_uv(self) -> Reglage | None:
        """Même chaleur, plus de performances (SPEC.md §7, mode 2) : tension la plus basse, puis fréquence max
        la plus haute qui tient à cette tension. La limite de puissance reste celle d'origine ; si la
        consommation mesurée dépasse celle d'origine, la fréquence max redescend jusqu'à la retrouver."""
        o = self.o
        trouve = self._tension_puis_frequence()
        if trouve is None:
            return None
        f, v = trouve
        e = self.s.essai(self._r(f=f, v=v))
        while e.stable and not self.meme_chaleur(e.puissance_w) and f - self._p(F, 10) >= o[F]:
            f -= self._p(F, 10)  # plus de watts qu'à l'origine : fréquence max redescendue
            e = self.s.essai(self._r(f=f, v=v))
        if not self.meme_chaleur(e.puissance_w):
            self.explication = tr("Même avec la fréquence d'origine, la consommation dépasse celle d'origine : aucun "
                                  "gain possible à chaleur égale sur cette carte.")
            return None
        if e.score is not None and e.score < self.ref.score * (1 - self.ref.t):
            f = o[F]  # performances insuffisantes avec la fréquence relevée : on garde la fréquence d'origine
        r = self._r(f=f, v=v)
        return self._vram(r) if self.s.options.vram_active() else r

    # ------------------------------------------------------------------ mode 3
    def _uv(self) -> Reglage | None:
        """Même fréquence max, tension la plus basse que CETTE carte supporte (voir strategies/nvidia.py)."""
        if self.s.options.perte_max and self.s.options.mode == Mode.UV:
            return self._uv_avec_perte()
        o = self.o
        v = self.chercher_min(lambda x: self._r(v=x), o[V], self._p(V, 25), self._p(V, 5), self.pl[V].min)
        if v is None or v + config.MARGES[Marque.AMD]["tension_mv"] >= o[V]:  # plus rien après la marge
            self.explication = tr(SANS_UNDERVOLT)
            return None
        return self._r(v=v)

    def _uv_avec_perte(self) -> Reglage | None:
        """Perte permise par l'utilisateur (--perte-max) : la fréquence max baisse aussi."""
        o = self.o
        # Plafond près de la fréquence effective d'origine (sinon l'undervolt se transforme en hausse de
        # fréquence et de consommation). Exprimé en écart à l'origine : valable en absolu et en décalage.
        plafond = o[F] - max(0, arrondir_bas(self.ref.f_haute - self.ref.f_score - 10, 10))
        plafond = max(plafond, self.pl[F].min)
        perte = self.s.options.perte_max
        seuil = self.ref.score * (1 - perte + min(self.ref.t, perte) / 2)  # demi-marge contre le bruit
        e = self.s.essai(self._r(f=plafond))
        while (not e.stable or (e.score or 0) < seuil) and plafond + 10 <= o[F]:
            plafond += 10
            e = self.s.essai(self._r(f=plafond))
        self.plafond_uv = plafond
        v = self.chercher_min(lambda x: self._r(f=plafond, v=x), o[V], self._p(V, 25), self._p(V, 5),
                              self.pl[V].min)
        if v is None:
            return None
        return self._r(f=plafond, v=v)

    # ------------------------------------------------------------------ VRAM
    def _vram(self, r: Reglage) -> Reglage:
        o = self.o
        if not self.s.options.vram_active() or self.pl[M].max <= o[M]:
            return r
        if self.s.calibrer_vram(M) is None:
            return r
        self.s.observateur("etape", ETAPE_MEMOIRE)
        seule = self._r()  # cœur à l'origine : ce qui plante, c'est la mémoire (voir strategies/nvidia.py)
        scores: dict[int, float] = {o[M]: self.score_memoire_seule(seule)}

        def test(m: int, phase: str) -> bool:
            # Comparaison au meilleur score stable déjà mesuré plus bas (robuste au bruit de mesure).
            minimum = max(v for k, v in scores.items() if k < m) * (1 - self.ref.t)
            e = self.s.essai(seule.avec(**{M: m}), "vram", score_minimum=minimum)
            if e.stable and e.score is not None:
                scores[m] = e.score
            return e.stable

        m = self.chercher_max(lambda x: seule.avec(**{M: x}), o[M], self._p(M, 40), self._p(M, 10), self.pl[M].max,
                              test=test)
        return r if m is None else r.avec(**{M: m})

    # ------------------------------------------------------------------ marges et recul (§8.3)
    def marges(self, r: Reglage) -> Reglage | None:
        o = self.o
        mg = config.MARGES[Marque.AMD]
        f, v, m = r[F], r[V], r[M]
        if f > o[F]:
            f = max(o[F], f - mg["gpu_mhz"])
        if v < o[V]:
            v = min(o[V], v + mg["tension_mv"])
        if m > o[M]:
            m = max(o[M], m - mg["vram_mhz"])
        return self._r(f=f, v=v, m=m)

    def reculer(self, r: Reglage, memoire: bool = False, dernier: bool = False) -> Reglage | None:
        o = self.o
        f, v, m = r[F], r[V], r[M]
        if m > o[M]:
            m = o[M] if dernier else max(o[M], m - self._p(M, 40 if memoire else 10))
        if f > o[F]:
            f = max(o[F], f - self._p(F, 10))
        if v < o[V]:
            v = min(o[V], v + self._p(V, 5))
        nouveau = self._r(f=f, v=v, m=m)
        return None if nouveau == r or nouveau == o else nouveau

    def verifier_final(self, r: Reglage, mesure: ResultatEssai) -> Reglage | None:
        if self.s.options.mode == Mode.OC_UV:
            if self.meme_chaleur(mesure.puissance_w):
                return r
            if r[F] - self._p(F, 10) < self.o[F]:
                return None
            return r.avec(**{F: r[F] - self._p(F, 10)})  # fréquence max un pas plus bas : moins de watts
        seul = self.s.options.undervolting_seul() and r[V] < self.o[V]
        if not (self.s.options.mode == Mode.UV or seul) or self.memes_performances(mesure):
            return r
        if seul or r[F] == self.o[F] and not self.s.options.perte_max and self.s.options.revalider is None:
            moins = self.reculer(r)  # fréquence déjà à l'origine : un peu plus de tension
            self.explication = "" if moins is not None else tr(SANS_UNDERVOLT)
            return moins
        if r[F] + 10 > self.o[F]:
            return None
        return r.avec(**{F: r[F] + 10})
