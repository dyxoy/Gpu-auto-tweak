"""Tension du GPU NVIDIA par NVAPI : LECTURE SEULE, appel non documenté (SPEC.md §2.2, tableau NVAPI).

NVML ne donne pas la tension. NVAPI (nvapi64.dll, livrée avec le pilote) la donne par une fonction privée dont
l'identifiant et la structure viennent de projets open source (Afterglow, LibreHardwareMonitor). Aucune
fonction d'écriture NVAPI n'est utilisée ici.

Vérifié sur la RTX 5070 de l'utilisateur (pilote 621.47) : 970 mV puis 965 mV au repos (19 décembre 2026,
« Tester mon PC », test 5). Lecture répétée pendant une recherche : à tester sur le PC.
"""

from __future__ import annotations

import ctypes
from typing import Any

# Identifiants publiés par des projets open source (Afterglow, LibreHardwareMonitor).
NVAPI_INITIALIZE = 0x0150E828
NVAPI_ENUM_PHYSICAL_GPUS = 0xE5AC921F
NVAPI_VOLT_RAILS_GET_STATUS = 0x465F9BCF  # taille 0x4C, version 1, µV à l'offset 0x28


class LecteurTensionNvapi:
    """Charge NVAPI une seule fois, puis lit la tension de chaque GPU NVIDIA (en mV) à la demande."""

    def __init__(self, dll: Any = None) -> None:
        dll = dll if dll is not None else ctypes.WinDLL("nvapi64.dll")  # type: ignore[attr-defined]  # Windows
        query = dll.nvapi_QueryInterface
        query.restype = ctypes.c_void_p
        query.argtypes = [ctypes.c_uint]
        self._query = query
        statut = self._fonction(NVAPI_INITIALIZE)()
        if statut != 0:
            raise RuntimeError(f"NvAPI_Initialize = {statut}")
        self._poignees = (ctypes.c_void_p * 64)()
        nombre = ctypes.c_uint()
        statut = self._fonction(NVAPI_ENUM_PHYSICAL_GPUS, ctypes.c_void_p, ctypes.c_void_p)(
            ctypes.addressof(self._poignees), ctypes.addressof(nombre))
        if statut != 0:
            raise RuntimeError(f"NvAPI_EnumPhysicalGPUs = {statut}")
        self.nombre = nombre.value
        self._rails = self._fonction(NVAPI_VOLT_RAILS_GET_STATUS, ctypes.c_void_p, ctypes.c_void_p)

    def _fonction(self, identifiant: int, *types: Any) -> Any:
        adresse = self._query(identifiant)
        if not adresse:
            raise RuntimeError(f"fonction NVAPI 0x{identifiant:08X} absente")
        return ctypes.CFUNCTYPE(ctypes.c_int, *types)(adresse)

    def lire(self, index: int) -> float:
        """Tension du GPU n° `index` (ordre de NVAPI), en mV ; RuntimeError si NVAPI refuse."""
        if not 0 <= index < self.nombre:
            raise RuntimeError(f"GPU NVAPI n° {index} introuvable ({self.nombre} GPU)")
        tampon = (ctypes.c_ubyte * 0x4C)()
        ctypes.c_uint32.from_buffer(tampon, 0).value = 0x4C | (1 << 16)
        statut = self._rails(self._poignees[index], ctypes.addressof(tampon))
        if statut != 0:
            raise RuntimeError(f"NVAPI {statut}")
        return round(ctypes.c_uint32.from_buffer(tampon, 0x28).value / 1000, 1)

    def lire_tout(self) -> list:
        tensions: list = []
        for i in range(self.nombre):
            try:
                tensions.append(self.lire(i))
            except RuntimeError as e:
                tensions.append(f"ERREUR {e}")
        return tensions


def lecteur_pour_carte_unique(nb_cartes_nvml: int, fabrique: Any = LecteurTensionNvapi) -> Any:
    """Fonction de lecture de la tension, ou None avec la raison.

    NVML et NVAPI ne numérotent pas forcément les cartes dans le même ordre : la tension n'est utilisée que s'il
    y a exactement une carte NVIDIA des deux côtés (sinon elle pourrait être celle d'une autre carte).
    """
    try:
        lecteur = fabrique()
    except Exception as e:  # noqa: BLE001 - NVAPI absente, autre système, pilote muet
        return None, f"NVAPI indisponible ({type(e).__name__}: {e})"
    if nb_cartes_nvml != 1 or lecteur.nombre != 1:
        return None, (f"plusieurs cartes NVIDIA (NVML : {nb_cartes_nvml}, NVAPI : {lecteur.nombre}) : la tension "
                      "lue pourrait être celle d'une autre carte, elle n'est pas utilisée")
    return (lambda: lecteur.lire(0)), ""
