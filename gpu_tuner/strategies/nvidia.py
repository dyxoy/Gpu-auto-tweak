"""Stratégie NVIDIA : décalage Δ + plafond F par NVML (SPEC.md §8.1).

Avec un plafond F et un décalage Δ > 0, la carte atteint F à un point plus bas de sa courbe,
donc avec moins de tension. La courbe n'a pas besoin d'être lue.
"""

from __future__ import annotations

import math

from .. import config
from ..langue import tr
from ..modeles import Marque, Mode, Reglage
from .base import Strategie, arrondir_bas

PAS = 15


class StrategieNvidia(Strategie):
    _plus_rapide: tuple[Reglage, float] | None = None  # mode 2 : premier réglage final validé, mais trop lent

    def _r(self, d: int = 0, f: int = 0, m: int | None = None) -> Reglage:
        return self.base.avec(decalage_gpu_mhz=d, plafond_gpu_mhz=f,
                           decalage_vram_mhz=self.o["decalage_vram_mhz"] if m is None else m)

    def rechercher(self) -> Reglage | None:
        mode = self.s.options.mode
        if mode == Mode.OC:
            d = self.chercher_max(lambda x: self._r(x), 0, 75, PAS, self.pl["decalage_gpu_mhz"].max,
                                  depart=self.s.depart_gpu)
            r = self._r(d or 0)
            return self._vram(r)
        if mode == Mode.OC_UV:
            r = self._oc_uv()
            return self._vram(r) if r is not None else None
        return self._uv()

    # ------------------------------------------------------------------ mode 2
    def _oc_uv(self) -> Reglage | None:
        """Même chaleur, plus de performances (SPEC.md §7, mode 2).

        Plafond F = fréquence la plus haute atteinte à l'origine (charge légère), décalage Δ > 0 : chaque
        fréquence est atteinte à une tension plus basse. En charge légère, même fréquence qu'à l'origine avec
        moins de tension ; en charge lourde (bridée par la limite de puissance, restée à l'origine), la carte
        monte plus haut pour les mêmes watts. Si la consommation mesurée dépasse quand même celle d'origine,
        le plafond redescend jusqu'à la retrouver : on garde le plus haut qui tient.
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
        if not e.stable or (e.score is not None and e.score < self.ref.score * (1 - self.ref.t)):
            self.explication = tr("Aucun réglage plus performant à chaleur égale n'a tenu les essais.")
            return None
        return r

    # ------------------------------------------------------------------ mode 3
    def _uv(self) -> Reglage | None:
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
        while f - PAS >= self.pl["plafond_gpu_mhz"].min:
            e2 = self.s.essai(self._r(0, f - PAS))
            if not e2.stable or (e2.score or 0) < seuil:
                break
            f -= PAS
        self.plafond_uv = f

        # Le décalage monte tant que la carte est stable ET garde ses performances : trop sous-alimentée, une
        # carte peut rester stable mais ralentir à fréquence affichée égale (vu sur la RTX 5070, partie 6).
        # Comparaison au meilleur score déjà mesuré plus bas à ce plafond, à la variation normale près (comme
        # pour la VRAM) : le bruit de mesure n'arrête pas la montée, une vraie baisse si.
        e0 = self.s.essai(self._r(0, f))  # déjà mesuré (cache) : le plafond retenu, sans décalage
        scores: dict[int, float] = {0: e0.score or self.ref.score}

        def tient(x: int, phase: str) -> bool:
            minimum = max(v for k, v in scores.items() if k < x) * (1 - self.ref.t)
            ex = self.s.essai(self._r(x, f), phase, score_minimum=minimum)
            if ex.stable and ex.score is not None:
                scores[x] = ex.score
            return ex.stable

        d = self.chercher_max(lambda x: self._r(x, f), 0, 60, PAS, self.pl["decalage_gpu_mhz"].max, test=tient,
                              depart=self.s.depart_gpu)
        return self._r(d or 0, f)

    # ------------------------------------------------------------------ VRAM (après le GPU, puis ensemble)
    def _vram(self, r: Reglage) -> Reglage:
        if not self.s.options.vram_active() or self.pl["decalage_vram_mhz"].max <= self.o["decalage_vram_mhz"]:
            return r
        facteur = self.s.calibrer_vram("decalage_vram_mhz")
        if facteur is None:
            return r
        base = self.s.essai(r)
        scores: dict[int, float] = {0: base.score or self.ref.score}

        def test(m: int, phase: str) -> bool:
            # Comparaison au meilleur score stable déjà mesuré plus bas (robuste au bruit de mesure).
            minimum = max(v for k, v in scores.items() if k < m) * (1 - self.ref.t)
            e = self.s.essai(r.avec(decalage_vram_mhz=m), "vram", score_minimum=minimum)
            if e.stable and e.score is not None:
                scores[m] = e.score
            return e.stable

        # Pas exprimés en MHz effectifs (50 et 250 MHz), convertis dans l'unité du pilote mesurée.
        pas_fin = self._pas_vram()
        m = self.chercher_max(lambda x: r.avec(decalage_vram_mhz=x), 0, 5 * pas_fin, pas_fin,
                              self.pl["decalage_vram_mhz"].max, test=test)
        self.facteur_vram = facteur
        return r.avec(decalage_vram_mhz=m or 0)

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

    def reculer(self, r: Reglage) -> Reglage | None:
        if r["decalage_vram_mhz"] > 0 and r["decalage_gpu_mhz"] == 0:
            return r.avec(decalage_vram_mhz=max(0, r["decalage_vram_mhz"] - self._pas_vram()))
        if r["decalage_gpu_mhz"] >= PAS:
            if self.s.options.mode == Mode.OC_UV and r["decalage_gpu_mhz"] - PAS < PAS:
                # Mode 2 sans décalage = un simple plafond : moins de performances, pas le but du mode.
                self.explication = tr(
                    "La validation longue a échoué jusqu'au dernier pas de décalage : cette carte n'a pas assez de "
                    "marge pour gagner des performances à chaleur égale. Essayez le mode 3 (undervolting).")
                return None
            # Baisser Δ à plafond égal : la consommation ne peut que baisser (mode 2 : chaleur toujours ≤ origine).
            return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - PAS)
        return None

    def _pas_plus_lent(self, r: Reglage) -> Reglage | None:
        """Mode 2 : réglage final plus lent qu'à l'origine (au-delà du bruit de mesure) → un pas de décalage de moins est
        validé aussi, une seule fois, et le plus rapide des deux est gardé. La marge peut faire tomber la carte juste sous
        un cran de tension : bridée par la puissance, elle perd alors de la fréquence ; un pas plus bas, elle garde le cran
        du dessus et gagne. Les deux réglages ont passé la validation longue. None : même le plus rapide est nettement
        plus lent qu'à l'origine, ce n'est pas le but du mode."""
        e = self.s.essai(r, "mesure")
        if not e.stable or e.score is None:
            return r
        score = e.score
        if self._plus_rapide is not None:
            avant, score_avant = self._plus_rapide
            # Un recul de plus d'un pas : le réglage juste sous `avant` a échoué, `avant` n'est donc plus sûr.
            un_seul_pas = avant["decalage_gpu_mhz"] - r["decalage_gpu_mhz"] == PAS
            if un_seul_pas and score < score_avant:
                r, score = avant, score_avant
        elif score < self.ref.score * (1 - self.ref.t / 2) and r["decalage_gpu_mhz"] >= 2 * PAS:
            self._plus_rapide = (r, score)
            return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - PAS)
        if score < self.ref.score * (1 - self.ref.t) and self.s.options.revalider is None:
            self.explication = tr("Aucun réglage plus performant à chaleur égale n'a tenu les essais.")
            return None
        return r

    def verifier_final(self, r: Reglage) -> Reglage | None:
        if self.s.options.mode == Mode.OC_UV:
            if not self.trop_de_watts_en_validation(r):
                return self._pas_plus_lent(r)
            f = r["plafond_gpu_mhz"] - PAS  # plafond un pas plus bas : moins de tension, moins de watts
            if f < max(arrondir_bas(self.ref.f_score, PAS), self.pl["plafond_gpu_mhz"].min):
                return None
            return r.avec(plafond_gpu_mhz=f)
        if self.s.options.mode != Mode.UV:
            return r
        e = self.s.essai(r, "mesure")
        if not e.stable:
            return r  # mesure instable : le moteur recule (la perte de performance ne veut rien dire ici)
        if e.score is not None and e.score >= self.ref.score * (1 - self.s.options.perte_max):
            return r
        f = r["plafond_gpu_mhz"] + PAS
        if f > arrondir_bas(self.ref.f_haute, PAS):
            return None
        return r.avec(plafond_gpu_mhz=f)
