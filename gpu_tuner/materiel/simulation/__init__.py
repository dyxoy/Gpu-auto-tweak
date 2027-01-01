"""GPU simulés : une carte (modèle physique) + l'imitation de la bibliothèque de sa marque."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..amd_adlx import PiloteAdlx
from ..base import PiloteGPU
from ..nvidia_nvml import PiloteNvml
from .adlx_simule import AdlxSimule
from .carte import CarteSimulee, creer_amd, creer_nvidia, point_nvidia
from .nvml_simule import NvmlSimule

# Scénarios pour la démonstration et les tests « le logiciel explique la situation ».
SCENARIOS = {
    "nvidia": {"marque": "nvidia"},
    "amd": {"marque": "amd"},
    "nvidia-ancienne": {"marque": "nvidia", "architecture": 4},  # Pascal : non prise en charge
    "nvidia-portable-verrouille": {"marque": "nvidia", "portable": True, "plage_gpu": [0, 0], "plage_vram": [0, 0]},
    # Portable réglable, mais dont la limite de puissance est gérée par le fabricant (« Not Supported »).
    "nvidia-portable": {"marque": "nvidia", "portable": True, "architecture": 8, "api_decalages": "r555",
                        "puissance_verrouillee": True},
    "amd-ancienne": {"marque": "amd", "generation": "RDNA1", "prise_en_charge": False},
    "amd-rdna4": {"marque": "amd", "generation": "RDNA4"},
    "nvidia-surchauffe": {"marque": "nvidia", "surchauffe": True},
    # Comme la RTX 5070 mesurée le 19 décembre 2026 (TESTS_PC.md, partie 1) : seules les fonctions de décalage
    # R555+ répondent, plages −1000/+1000 (GPU) et −2000/+6000 (VRAM), limite de puissance déjà au maximum.
    "nvidia-rtx50": {"marque": "nvidia", "architecture": 10, "api_decalages": "r555", "plage_gpu": [-1000, 1000],
                     "plage_vram": [-2000, 6000], "puissance_deja_max": True, "tension_nvapi": True,
                     "ecart_point_chaud": 14},
}


def creer_carte(marque: str, graine: int = 1, **surcharges: Any) -> CarteSimulee:
    pannes = {k: surcharges.pop(k) for k in list(surcharges) if k in (
        "fonctions_absentes", "refus", "applique_autre", "version_change_apres_ecritures",
        "capteurs_muets_apres_lectures", "outil_bloque", "surchauffe", "proba_redemarrage",
        "proba_plantage_outil_seul", "temperature_muette_apres_lectures", "verrou_sans_effet",
        "plantage_silencieux", "muet_apres_plantage", "connexion_perdue_apres_plantage")}
    carte = creer_nvidia(graine, **surcharges) if marque == "nvidia" else creer_amd(graine, **surcharges)
    for k, v in pannes.items():
        setattr(carte.pannes, k, v)
    return carte


def creer_scenario(nom: str, graine: int = 1) -> CarteSimulee:
    s = dict(SCENARIOS[nom])
    marque = s.pop("marque")
    return creer_carte(marque, graine, **s)


class _PointChaudSimule:
    """Imite `materiel/point_chaud.PointChaud`."""

    def __init__(self, carte: CarteSimulee) -> None:
        self.carte = carte

    def pour(self, *_: int) -> tuple[Any, str]:
        c = self.carte
        return (lambda: c.temperature + c.params["ecart_point_chaud"] * (0.3 if c.charge == "repos" else 1)), ""


def pilote_pour(carte: CarteSimulee) -> PiloteGPU:
    if carte.marque == "nvidia":
        # Tension « NVAPI » simulée : celle du point de fonctionnement actuel de la carte.
        tension = (lambda: point_nvidia(carte, carte.charge)["v"]) if carte.params.get("tension_nvapi") else None
        return PiloteNvml(NvmlSimule([carte]), 0, portable=carte.portable, tension=tension,
                          points_chauds=_PointChaudSimule(carte) if carte.params.get("ecart_point_chaud") else None)
    return PiloteAdlx(AdlxSimule([carte]), 0)


def charger_pilote(chemin_etat: str | Path) -> tuple[CarteSimulee, PiloteGPU]:
    carte = CarteSimulee.charger(chemin_etat)
    return carte, pilote_pour(carte)
