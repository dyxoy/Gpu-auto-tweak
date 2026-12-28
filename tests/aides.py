"""Aides communes aux tests."""

from __future__ import annotations

from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Marque, Mode, Reglage
from gpu_tuner.resultats import ResultatMode, appliquer
from gpu_tuner.securite.bornes import calculer_bornes
from gpu_tuner.securite.garde import Garde

FONCTION_PARAM = {
    "nvmlDeviceSetGpcClkVfOffset": "decalage_gpu_mhz",
    "nvmlDeviceSetMemClkVfOffset": "decalage_vram_mhz",
    "nvmlDeviceSetClockOffsets:gpu": "decalage_gpu_mhz",  # fonction R555+ (une seule pour les deux horloges)
    "nvmlDeviceSetClockOffsets:vram": "decalage_vram_mhz",
    "nvmlDeviceSetGpuLockedClocks": "plafond_gpu_mhz",
    "nvmlDeviceSetPowerManagementLimit": "limite_puissance_w",
    "SetGPUMaxFrequency": "freq_max_gpu",
    "SetGPUVoltage": "tension_gpu",
    "SetMaxVRAMFrequency": "freq_max_vram",
    "SetPowerLimit": "limite_puissance_pct",
}


def environnement(marque: str = "nvidia", graine: int = 1, mode: Mode = Mode.OC_UV, journal=None, **surcharges):
    carte = creer_carte(marque, graine, **surcharges)
    pilote = pilote_pour(carte)
    origine = pilote.lire_reglage()
    bornes = calculer_bornes(Marque(marque), mode, pilote.plages(), origine)
    nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
    garde = Garde(pilote, bornes, journal, non_relisibles=nr)
    return carte, pilote, garde


def ecritures_hors_bornes(carte, bornes) -> list:
    """Liste des appels d'écriture arrivés au pilote avec une valeur hors bornes."""
    hors = []
    for fonction, valeur in carte.appels_ecriture:
        param = FONCTION_PARAM.get(fonction)
        if param is None:
            continue  # remise à zéro, ResetToFactory : sans valeur
        if param == "limite_puissance_w":
            valeur = valeur // 1000
        plage = bornes.plages[param]
        if valeur == bornes.origine[param]:
            continue
        if not plage.contient(valeur):
            hors.append((fonction, valeur))
    return hors


def reglage(**kw) -> Reglage:
    return Reglage(kw)


def resultat_teste(pilote, mode: Mode = Mode.OC, **reglage) -> ResultatMode:
    """Un résultat de recherche : ce réglage a passé le test de stabilité sur cette carte, avec ce pilote."""
    info, o = pilote.identifier(), pilote.lire_reglage()
    return ResultatMode(mode, "2026-12-23T10:00", info.nom, info.pilote_version, info.empreinte(), info.carte(), o,
                        o.avec(**(reglage or {"decalage_gpu_mhz": 60})), Duree.RAPIDE)


def appliquer_teste(pilote, dossier, valeurs: dict[str, int], mode: Mode = Mode.OC) -> tuple[bool, str]:
    return appliquer(pilote, dossier, resultat_teste(pilote, mode, **valeurs))
