"""Calcul des bornes : la plus stricte entre les plages du pilote, nos règles et l'utilisateur.

Règles de sécurité (SPEC.md §12) :
- jamais de tension au-dessus de l'origine ;
- limite de puissance d'origine, sauf option explicite, et toujours dans la plage du constructeur ;
- règles propres à chaque mode.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..langue import trt
from ..modeles import Marque, Mode, Plage, Reglage

PERSONNALISE = "personnalise"  # profil d'un réglage saisi par l'utilisateur (pas un mode de recherche)


@dataclass(frozen=True)
class Bornes:
    marque: Marque
    mode: Mode
    plages: dict[str, Plage]  # plages effectives (déjà intersectées)
    origine: Reglage
    libre: bool = False  # réglage personnalisé : les règles de sécurité seules, pas celles d'un mode
    undervolting: bool = False  # mode 1 : plafond de fréquence (NVIDIA) ou tension plus basse (AMD) permis
    coeur: bool = True  # mode 1 : False = le cœur ne dépasse pas sa fréquence d'origine

    def verifier(self, reglage: Reglage) -> str | None:
        """Renvoie le motif du refus, ou None si le réglage est acceptable."""
        attendus = set(self.plages)
        if set(reglage) != attendus:
            return trt("paramètres inattendus : {cles}", cles=sorted(set(reglage) ^ attendus))
        for cle, v in reglage.items():
            if type(v) is not int:  # refuse bool, float, texte, None
                return trt("{cle} : valeur non entière ({valeur})", cle=cle, valeur=repr(v))
            p = self.plages[cle]
            if cle == "plafond_gpu_mhz" and v == 0:
                continue  # 0 = aucun plafond
            if not p.contient(v):
                return trt("{cle} = {valeur} hors bornes [{mini}, {maxi}]", cle=cle, valeur=v, mini=p.min, maxi=p.max)
        return None if self.libre else self._regles_mode(reglage)

    def _regles_mode(self, r: Reglage) -> str | None:
        o = self.origine
        if self.marque == Marque.NVIDIA:
            if self.mode == Mode.OC and not self.undervolting and r["plafond_gpu_mhz"] != 0:
                return trt("mode overclocking seul : pas de plafond de fréquence")
            if self.mode == Mode.UV and r["decalage_vram_mhz"] != o["decalage_vram_mhz"]:
                return trt("mode undervolting seul : VRAM d'origine")
            if ((self.mode in (Mode.OC_UV, Mode.UV) or not self.coeur) and r["plafond_gpu_mhz"] == 0
                    and r["decalage_gpu_mhz"] > o["decalage_gpu_mhz"]):
                # Sans plafond, un décalage n'est qu'un overclocking : jamais dans les modes d'undervolting.
                return trt("modes d'undervolting : un décalage de fréquence exige un plafond")
        else:
            if self.mode == Mode.OC and not self.undervolting and r["tension_gpu"] != o["tension_gpu"]:
                return trt("mode overclocking seul : tension d'origine")
            if self.mode == Mode.UV and r["freq_max_vram"] != o["freq_max_vram"]:
                return trt("mode undervolting seul : VRAM d'origine")
            if self.mode == Mode.UV and r["freq_max_gpu"] > o["freq_max_gpu"]:
                return trt("mode undervolting seul : fréquence max au plus celle d'origine")
        return None


# Nos propres bornes de décalage (SPEC.md §12, correction du 19 décembre 2026) : la RTX 5070 déclare −1000/+1000 MHz
# (GPU) et −2000/+6000 (VRAM), bien au-delà de ce qu'une carte tient. La recherche monte par petits pas, mais ces
# bornes limitent aussi tout réglage proposé (IA comprise). Elles restent dans la plage du pilote.
BORNES_PROPRES_MAX = {"decalage_gpu_mhz": 500, "decalage_vram_mhz": 3000}


def _figes_par_le_mode(marque: Marque, mode: Mode, undervolting: bool = False, coeur: bool = True) -> set[str]:
    """Paramètres que le mode interdit de changer (les mêmes règles sont revérifiées par `_regles_mode`)."""
    if not coeur:  # sur NVIDIA, l'undervolting passe par un décalage : permis, mais avec un plafond
        return _figes_par_le_mode(marque, mode, undervolting) | (
            {"freq_max_gpu"} if marque == Marque.AMD else set() if undervolting else {"decalage_gpu_mhz"})
    if mode == Mode.OC and undervolting:
        return set()
    if marque == Marque.NVIDIA:
        return {"plafond_gpu_mhz"} if mode == Mode.OC else {"decalage_vram_mhz"} if mode == Mode.UV else set()
    return {"tension_gpu"} if mode == Mode.OC else {"freq_max_vram"} if mode == Mode.UV else set()


def calculer_bornes(marque: Marque, mode: Mode, plages_pilote: dict[str, Plage], origine: Reglage,
                    autoriser_puissance_pct: int = 0,
                    utilisateur: dict[str, tuple[int, int]] | None = None,
                    desactives: set[str] | None = None, undervolting: bool = False,
                    coeur: bool = True) -> Bornes:
    utilisateur = utilisateur or {}
    desactives = desactives or set()
    figes = _figes_par_le_mode(marque, mode, undervolting, coeur)
    eff: dict[str, Plage] = {}
    for cle, p in plages_pilote.items():
        o = origine[cle]
        mn, mx = p.min, p.max
        if cle in desactives or cle in figes:
            mn = mx = o  # option non disponible, ou interdite par le mode : figée à l'origine
        elif cle in ("tension_gpu",):
            mx = min(mx, o)  # jamais au-dessus de l'origine
        elif cle in ("limite_puissance_w",):
            # Jamais sous l'origine (aucun mode ne la baisse) ; au-dessus seulement en mode 1.
            mn, mx = max(mn, o), min(mx, int(o * (1 + autoriser_puissance_pct / 100)))
        elif cle in ("limite_puissance_pct",):
            mn, mx = max(mn, o), min(mx, o + autoriser_puissance_pct)
        elif cle in ("decalage_gpu_mhz", "decalage_vram_mhz"):
            mn = max(mn, 0)  # pas de décalage négatif : inutile pour nos modes
            mx = min(mx, BORNES_PROPRES_MAX[cle])  # nos bornes, plus prudentes que celles du pilote
        elif cle in ("freq_max_vram",):
            mn = max(mn, o)
        elif cle == "freq_max_gpu" and mode == Mode.UV:
            mx = min(mx, o)  # undervolting seul : fréquence max au plus celle d'origine
        elif cle == "plafond_gpu_mhz" and "decalage_gpu_mhz" in plages_pilote:
            # Le plafond au-delà de la fréquence max + notre borne de décalage ne peut pas être atteint.
            mx = min(mx, mx - max(0, plages_pilote["decalage_gpu_mhz"].max - BORNES_PROPRES_MAX["decalage_gpu_mhz"]))
        if cle in utilisateur:
            umn, umx = utilisateur[cle]
            mn, mx = max(mn, umn), min(mx, umx)
        if mn > mx:  # bornes contradictoires : on fige à l'origine si elle est dedans, sinon rien n'est permis
            mn = mx = o
        eff[cle] = Plage(mn, mx, p.pas, o)
    return Bornes(marque, mode, eff, origine, undervolting=undervolting, coeur=coeur)


def bornes_personnalisees(marque: Marque, plages_pilote: dict[str, Plage], origine: Reglage) -> Bornes:
    """Réglage saisi par l'utilisateur (« Mes résultats », bouton « Réglage personnalisé ») : aucune règle de
    mode, seulement les règles de sécurité (SPEC.md §12) :
    - tension jamais au-dessus de l'origine ;
    - décalages dans nos bornes (±500 MHz cœur, ±3000 MHz mémoire), plus prudentes que celles du pilote ;
    - le reste dans la plage du pilote, dont la limite de puissance (maximum du fabricant ; la baisser est permis).
    """
    eff: dict[str, Plage] = {}
    for cle, p in plages_pilote.items():
        o = origine[cle]
        mn, mx = p.min, p.max
        if cle == "tension_gpu":
            mx = min(mx, o)
        elif cle in BORNES_PROPRES_MAX:
            mn, mx = max(mn, -BORNES_PROPRES_MAX[cle]), min(mx, BORNES_PROPRES_MAX[cle])
        elif cle == "plafond_gpu_mhz" and "decalage_gpu_mhz" in plages_pilote:
            mx = min(mx, mx - max(0, plages_pilote["decalage_gpu_mhz"].max - BORNES_PROPRES_MAX["decalage_gpu_mhz"]))
        if mn > mx:
            mn = mx = o
        eff[cle] = Plage(mn, mx, p.pas, o)
    return Bornes(marque, Mode.OC_UV, eff, origine, libre=True)


def bornes_application(marque: Marque, mode: str, plages_pilote: dict[str, Plage], origine: Reglage) -> Bornes:
    """Bornes pour appliquer un réglage déjà choisi : le résultat d'un mode (« Mes résultats », tâche de
    démarrage) ou un réglage personnalisé. Mode 1 : limite de puissance jusqu'au maximum du fabricant, comme
    pendant sa recherche (sans cela, un résultat du mode 1 à puissance relevée était refusé), et undervolting permis (la
    case « Undervolting »)."""
    from ..config import PUISSANCE_MAX_FABRICANT

    if mode == PERSONNALISE:
        return bornes_personnalisees(marque, plages_pilote, origine)
    m = Mode(mode)
    return calculer_bornes(marque, m, plages_pilote, origine,
                           autoriser_puissance_pct=PUISSANCE_MAX_FABRICANT if m == Mode.OC else 0,
                           undervolting=m == Mode.OC)
