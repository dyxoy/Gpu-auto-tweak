"""Stratégie NVIDIA : décalage Δ + plafond F par NVML (SPEC.md §8.1).

Avec un plafond F et un décalage Δ > 0, la carte atteint F à un point plus bas de sa courbe,
donc avec moins de tension. La courbe n'a pas besoin d'être lue.
"""

from __future__ import annotations

import math

from .. import config
from ..modeles import Marque, Mode, Reglage
from .base import Strategie, arrondir_bas

PAS = 15


class StrategieNvidia(Strategie):
    def _r(self, d: int = 0, f: int = 0, m: int | None = None) -> Reglage:
        return self.o.avec(decalage_gpu_mhz=d, plafond_gpu_mhz=f,
                           decalage_vram_mhz=self.o["decalage_vram_mhz"] if m is None else m)

    def rechercher(self) -> Reglage | None:
        mode = self.s.options.mode
        if mode == Mode.OC:
            d = self.chercher_max(lambda x: self._r(x), 0, 75, PAS, self.pl["decalage_gpu_mhz"].max)
            r = self._r(d or 0)
            return self._vram(r)
        if mode == Mode.OC_UV:
            r = self._oc_uv()
            return self._vram(r) if r is not None else None
        return self._uv()

    # ------------------------------------------------------------------ mode 2
    def _oc_uv(self) -> Reglage | None:
        f_ref = arrondir_bas(self.ref.f_score, PAS)
        dmax = self.pl["decalage_gpu_mhz"].max
        candidats = []
        # Décalage le plus grand qui reste stable avec un plafond à Fref : il dépend de la carte.
        d_max = self.chercher_max(lambda x: self._r(x, f_ref), 0, 60, PAS, dmax) or 0
        for dc in sorted({d_max, d_max - 30, d_max - 60}, reverse=True):
            if dc < 45:  # il doit rester un décalage positif après la marge de 30 MHz
                continue
            # Borne : après la marge de 30 MHz, la fréquence demandée doit rester au moins un point de courbe
            # (≤ 60 MHz) sous Fref sur la courbe d'origine, pour que la tension soit vraiment plus basse.
            # NVML ne donnant ni la courbe ni la tension, c'est la seule garantie par construction.
            borne_f = min(arrondir_bas(f_ref + dc - 90, PAS), self.pl["plafond_gpu_mhz"].max)
            depart = min(f_ref, borne_f)

            def construire(f: int, dc: int = dc) -> Reglage:
                return self._r(dc, f)

            if self.stable(construire(depart)):
                f = self.chercher_max(construire, depart, 60, PAS, borne_f)
            else:
                f = None
                x = depart - 60
                while x >= max(f_ref - 300, self.pl["plafond_gpu_mhz"].min):
                    if self.stable(construire(x)):
                        f = self.chercher_max(construire, x, PAS, PAS, x + 45)
                        break
                    x -= 60
            if f is None:
                continue
            e = self.s.essai(construire(f))
            if e.stable and e.score is not None and e.score >= self.ref.score * (1 - self.ref.t):
                candidats.append((e.puissance_w or math.inf, -(e.score or 0), dc, f))
        if not candidats:
            self.explication = (
                f"Cette carte a trop peu de marge (décalage stable maximal {d_max} MHz) pour baisser la tension "
                "en gardant les performances d'origine. Essayez le mode « undervolting seul », qui accepte une "
                "petite perte de performances.")
            return None
        p_min = min(c[0] for c in candidats)
        proches = [c for c in candidats if c[0] <= p_min * 1.03]
        _, _, dc, f = min(proches, key=lambda c: (c[1], c[0]))
        return self._r(dc, f)

    # ------------------------------------------------------------------ mode 3
    def _uv(self) -> Reglage | None:
        perte = self.s.options.perte_max
        seuil = self.ref.score * (1 - perte + min(self.ref.t, perte) / 2)  # demi-marge contre le bruit
        f = arrondir_bas(self.ref.f_score, PAS)
        f_haut = arrondir_bas(self.ref.f_legere, PAS)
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
        d = self.chercher_max(lambda x: self._r(x, f), 0, 60, PAS, self.pl["decalage_gpu_mhz"].max)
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
            if self.s.options.mode == Mode.OC_UV and r["plafond_gpu_mhz"] - PAS >= self.pl["plafond_gpu_mhz"].min:
                # Mode 2 : décalage ET plafond baissent ensemble. La carte reste au même point de tension (plus
                # basse que l'origine) au lieu de remonter la courbe : le recul ne détruit pas l'undervolt.
                return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - PAS,
                              plafond_gpu_mhz=r["plafond_gpu_mhz"] - PAS)
            return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - PAS)
        return None

    def verifier_final(self, r: Reglage) -> Reglage | None:
        if self.s.options.mode != Mode.UV:
            return r
        e = self.s.essai(r, "mesure")
        if not e.stable:
            return r  # mesure instable : le moteur recule (la perte de performance ne veut rien dire ici)
        if e.score is not None and e.score >= self.ref.score * (1 - self.s.options.perte_max):
            return r
        f = r["plafond_gpu_mhz"] + PAS
        if f > arrondir_bas(self.ref.f_legere, PAS):
            return None
        return r.avec(plafond_gpu_mhz=f)
