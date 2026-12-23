"""Outils de test simulés : ils font travailler la carte simulée et en tirent un résultat.

Ils imitent le rôle des vrais outils (SPEC.md §9.2), pas leur format de sortie.
"""

from __future__ import annotations

import math
from collections.abc import Iterator

from ..langue import trt
from ..materiel.simulation.carte import CarteSimulee
from ..modeles import TypeCharge
from .base import Banc, Contexte, DescriptionOutil, Fin, OutilDeTest, Tic

CHARGE_SIM = {TypeCharge.SCORE: "score", TypeCharge.LOURDE: "lourde", TypeCharge.LEGERE: "legere",
              TypeCharge.CRENEAUX: "creneaux", TypeCharge.JEU: "jeu", TypeCharge.VRAM: "vram"}


class OutilSimule(OutilDeTest):
    def __init__(self, carte: CarteSimulee, description: DescriptionOutil, present: bool = True,
                 duree_score_s: float = 60.0) -> None:
        self.carte = carte
        self.description = description
        self.present = present
        self.duree_score_s = duree_score_s

    def disponible(self) -> tuple[bool, str]:
        if self.present:
            return True, ""
        return False, f"{self.description.nom} n'est pas installé"

    def executer(self, charge: TypeCharge, duree_s: float, contexte: Contexte) -> Iterator[Tic | Fin]:
        c = self.carte
        rng = c.rng("outil", self.description.id, round(c.t, 3), charge.value, c.lectures)
        if charge in (TypeCharge.SCORE, TypeCharge.JEU):
            duree_s = self.duree_score_s
        nom_charge = CHARGE_SIM[charge]
        t_plantage = rng.uniform(3, 30) if c.instable(nom_charge) else math.inf
        if t_plantage == math.inf and c.instable_tardif(nom_charge):
            # Zone tardive : plantage après plusieurs minutes de charge continue (générateur à part, pour ne
            # pas changer le bruit des mesures).
            t_plantage = c.rng("tardive", round(c.t, 3), charge.value).uniform(70, 250)
        erreurs = c.erreurs_vram() if charge == TypeCharge.VRAM else 0
        if erreurs:  # memtest signale les erreurs dès les premières passes
            t_plantage = min(t_plantage, rng.uniform(5, 20))
        elif charge == TypeCharge.VRAM and t_plantage == math.inf:
            erreurs = c.erreurs_vram(c.params.get("vram_tardive", 0.0))
            if erreurs:
                t_plantage = c.rng("vram tardive", round(c.t, 3)).uniform(70, 250)
        pas = contexte.pas_echantillon_s
        t = 0.0
        try:
            while t < duree_s:
                dt = min(pas, duree_s - t)
                if charge == TypeCharge.CRENEAUX:
                    c.charge = "creneaux" if int(t // 15) % 2 == 0 else "repos"
                else:
                    c.charge = nom_charge
                c.t += dt
                t += dt
                c.thermique(c.point(c.charge)["p"], dt)
                c.tension_max_vue = max(c.tension_max_vue, c.point(c.charge)["v"])
                if t >= t_plantage:
                    if erreurs and charge == TypeCharge.VRAM:
                        c.charge = "repos"
                        yield Fin(code_sortie=2, erreurs_memoire=erreurs, message="Error found")
                        return
                    effet = c.plantage(rng)  # peut lever RedemarrageSimule
                    c.charge = "repos"
                    if c.pannes.plantage_silencieux:
                        yield Fin(code_sortie=3)  # sortie en erreur, sans message ni drapeau de plantage
                        return
                    yield Fin(code_sortie=-1, plantage=True, message=f"plantage ({effet})")
                    return
                progression = 0.0 if c.pannes.outil_bloque else min(1.0, t / duree_s)
                yield Tic(dt, progression)
                if c.pannes.outil_bloque and t >= duree_s - pas:
                    t = duree_s - 2 * pas  # ne se termine jamais : le moteur doit l'arrêter
            fin = Fin()
            if charge == TypeCharge.SCORE:
                fin.score = c.score_mesure(rng)
            elif charge == TypeCharge.JEU:
                fin.images_par_seconde = c.score_mesure(rng) / 100.0
                fin.score = fin.images_par_seconde
            c.charge = "repos"
            yield fin
        finally:
            c.charge = "repos"


def banc_simule(carte: CarteSimulee, absents: tuple[str, ...] = ()) -> Banc:
    """Banc complet d'outils simulés, avec des noms de rôle (pas de vrais formats)."""
    T = TypeCharge
    descriptions = [
        DescriptionOutil("score_rendu", trt("Benchmark de rendu (simulé)"), (T.SCORE,)),
        DescriptionOutil("stress", trt("Charge lourde (simulée)"), (T.LOURDE, T.LEGERE, T.CRENEAUX)),
        DescriptionOutil("memoire", trt("Test de VRAM (simulé)"), (T.VRAM,)),
        DescriptionOutil("jeu", trt("Benchmark de jeu (simulé)"), (T.JEU,), jeu=True),
    ]
    return Banc([OutilSimule(carte, d, present=d.id not in absents) for d in descriptions])
