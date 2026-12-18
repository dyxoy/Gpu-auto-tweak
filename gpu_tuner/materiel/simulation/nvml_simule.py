"""Imitation de NVML (même noms de fonctions et de constantes que `nvidia-ml-py`).

Sert à développer et tester l'adaptateur `materiel/nvidia_nvml.py` sans carte.
Les noms viennent de `pynvml.py` (nvidia-ml-py 13.620.70) ; les comportements
non documentés (ex. relecture du plafond impossible) suivent SPEC.md §2.2.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .carte import CarteSimulee, point_nvidia

NVML_SUCCESS = 0
NVML_ERROR_INVALID_ARGUMENT = 2
NVML_ERROR_NOT_SUPPORTED = 3
NVML_ERROR_NO_PERMISSION = 4
NVML_ERROR_FUNCTION_NOT_FOUND = 13
NVML_ERROR_UNKNOWN = 999

NVML_CLOCK_GRAPHICS = 0
NVML_CLOCK_MEM = 2
NVML_TEMPERATURE_GPU = 0
NVML_DEVICE_ARCH_PASCAL = 4
NVML_DEVICE_ARCH_TURING = 6
NVML_DEVICE_ARCH_AMPERE = 7
NVML_DEVICE_ARCH_ADA = 8
NVML_DEVICE_ARCH_BLACKWELL = 10

nvmlClocksEventReasonGpuIdle = 0x1
nvmlClocksEventReasonSwPowerCap = 0x4
nvmlClocksEventReasonHwSlowdown = 0x8
nvmlClocksEventReasonSwThermalSlowdown = 0x20


class NVMLError(Exception):
    def __init__(self, valeur: int) -> None:
        super().__init__(f"NVML erreur {valeur}")
        self.value = valeur


@dataclass
class _Pci:
    pciDeviceId: int
    pciSubSystemId: int = 0


@dataclass
class _Memoire:
    total: int


@dataclass
class _Utilisation:
    gpu: int
    memory: int


# Fonctions d'écriture (pour les tests qui vérifient qu'aucune valeur hors bornes n'arrive ici).
FONCTIONS_ECRITURE = (
    "nvmlDeviceSetGpcClkVfOffset", "nvmlDeviceSetMemClkVfOffset", "nvmlDeviceSetGpuLockedClocks",
    "nvmlDeviceResetGpuLockedClocks", "nvmlDeviceSetPowerManagementLimit",
)


class NvmlSimule:
    """Objet « module » : s'utilise comme `import pynvml`."""

    NVMLError = NVMLError

    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes
        self._init = False
        for nom, val in globals().items():
            if nom.startswith(("NVML_", "nvmlClocksEventReason")):
                setattr(self, nom, val)

    # Fonctions absentes : comme une ancienne version de la bibliothèque ou du pilote.
    def __getattribute__(self, nom: str) -> Any:
        if nom.startswith("nvml") and not nom.startswith("nvmlClocksEventReason"):
            cartes = object.__getattribute__(self, "_cartes")
            if any(nom in c.pannes.fonctions_absentes for c in cartes):
                raise AttributeError(nom)
        return object.__getattribute__(self, nom)

    # ------------------------------------------------------------------ base
    def _c(self, h: int) -> CarteSimulee:
        if not self._init:
            raise NVMLError(NVML_ERROR_UNKNOWN)
        return self._cartes[h]

    def _lecture(self, c: CarteSimulee) -> None:
        c.lectures += 1
        n = c.pannes.capteurs_muets_apres_lectures
        if n and c.lectures > n:
            raise NVMLError(NVML_ERROR_UNKNOWN)

    def nvmlInit(self) -> None:
        self._init = True

    def nvmlShutdown(self) -> None:
        self._init = False

    def nvmlSystemGetDriverVersion(self) -> str:
        return self._cartes[0].pilote_version if self._cartes else ""

    def nvmlDeviceGetCount(self) -> int:
        return len(self._cartes)

    def nvmlDeviceGetHandleByIndex(self, i: int) -> int:
        self._c(i)
        return i

    def nvmlDeviceGetName(self, h: int) -> str:
        return self._c(h).nom

    def nvmlDeviceGetPciInfo(self, h: int) -> _Pci:
        # Comme NVML : identifiant de l'appareil (16 bits hauts) et du fabricant (16 bits bas) réunis.
        c = self._c(h)
        sous = c.sous_systeme.split(":") if c.sous_systeme else ["0", "0"]
        return _Pci((int(c.pci_id.split(":")[1], 16) << 16) | 0x10DE, (int(sous[1], 16) << 16) | int(sous[0], 16))

    def nvmlDeviceGetVbiosVersion(self, h: int) -> str:
        return self._c(h).bios

    def nvmlDeviceGetUUID(self, h: int) -> str:
        return self._c(h).uuid

    def nvmlDeviceGetMemoryInfo(self, h: int) -> _Memoire:
        return _Memoire(self._c(h).vram_mo * 2**20)

    def nvmlDeviceGetArchitecture(self, h: int) -> int:
        return int(self._c(h).params["architecture"])

    # ------------------------------------------------------------------ capteurs
    def nvmlDeviceGetClockInfo(self, h: int, type_: int) -> int:
        c = self._c(h)
        self._lecture(c)
        if type_ == NVML_CLOCK_GRAPHICS:
            return int(point_nvidia(c, c.charge)["f"])
        base = c.params["vram_base_mhz"] if c.charge != "repos" else 405.0
        return int(base + (c.reglage["decalage_vram_mhz"] * c.params["facteur_unite_vram"]
                           if c.charge != "repos" else 0))

    def nvmlDeviceGetMaxClockInfo(self, h: int, type_: int) -> int:
        c = self._c(h)
        if type_ == NVML_CLOCK_GRAPHICS:
            return int(c.params["f_max_horloge"])
        return int(c.params["vram_base_mhz"])

    def nvmlDeviceGetTemperature(self, h: int, capteur: int) -> int:
        c = self._c(h)
        self._lecture(c)
        n = c.pannes.temperature_muette_apres_lectures
        if n and c.lectures > n:
            return 0  # capteur de température muet : valeur impossible
        return int(round(c.temperature))

    def nvmlDeviceGetPowerUsage(self, h: int) -> int:
        c = self._c(h)
        self._lecture(c)
        return int(point_nvidia(c, c.charge)["p"] * 1000)

    def nvmlDeviceGetUtilizationRates(self, h: int) -> _Utilisation:
        c = self._c(h)
        return _Utilisation(0 if c.charge == "repos" else 99, 40)

    def nvmlDeviceGetCurrentClocksEventReasons(self, h: int) -> int:
        c = self._c(h)
        m = 0
        if c.charge == "repos":
            m |= nvmlClocksEventReasonGpuIdle
        elif point_nvidia(c, c.charge)["bride"]:
            m |= nvmlClocksEventReasonSwPowerCap
        if c.temperature > 88:
            m |= nvmlClocksEventReasonSwThermalSlowdown
        return m

    # ------------------------------------------------------------------ puissance
    def nvmlDeviceGetPowerManagementLimit(self, h: int) -> int:
        return int(self._c(h).reglage["limite_puissance_w"] * 1000)

    def nvmlDeviceGetPowerManagementDefaultLimit(self, h: int) -> int:
        return int(self._c(h).params["puissance_defaut_w"] * 1000)

    def nvmlDeviceGetPowerManagementLimitConstraints(self, h: int) -> tuple[int, int]:
        p = self._c(h).params
        return int(p["puissance_min_w"] * 1000), int(p["puissance_max_w"] * 1000)

    def nvmlDeviceSetPowerManagementLimit(self, h: int, limite_mw: int) -> None:
        c = self._c(h)
        mn, mx = self.nvmlDeviceGetPowerManagementLimitConstraints(h)
        self._ecrire(c, "nvmlDeviceSetPowerManagementLimit", limite_mw, mn, mx)
        c.reglage["limite_puissance_w"] = int(self._valeur_appliquee(c, "nvmlDeviceSetPowerManagementLimit",
                                                                       limite_mw) // 1000)
        self._apres_ecriture(c)

    # ------------------------------------------------------------------ décalages
    def nvmlDeviceGetGpcClkVfOffset(self, h: int) -> int:
        return self._c(h).reglage["decalage_gpu_mhz"]

    def nvmlDeviceGetGpcClkMinMaxVfOffset(self, h: int) -> tuple[int, int]:
        mn, mx = self._c(h).params["plage_gpu"]
        return mn, mx

    def nvmlDeviceSetGpcClkVfOffset(self, h: int, decalage: int) -> None:
        c = self._c(h)
        mn, mx = self.nvmlDeviceGetGpcClkMinMaxVfOffset(h)
        self._ecrire(c, "nvmlDeviceSetGpcClkVfOffset", decalage, mn, mx)
        c.reglage["decalage_gpu_mhz"] = self._valeur_appliquee(c, "nvmlDeviceSetGpcClkVfOffset", decalage)
        self._apres_ecriture(c)

    def nvmlDeviceGetMemClkVfOffset(self, h: int) -> int:
        return self._c(h).reglage["decalage_vram_mhz"]

    def nvmlDeviceGetMemClkMinMaxVfOffset(self, h: int) -> tuple[int, int]:
        mn, mx = self._c(h).params["plage_vram"]
        return mn, mx

    def nvmlDeviceSetMemClkVfOffset(self, h: int, decalage: int) -> None:
        c = self._c(h)
        mn, mx = self.nvmlDeviceGetMemClkMinMaxVfOffset(h)
        self._ecrire(c, "nvmlDeviceSetMemClkVfOffset", decalage, mn, mx)
        c.reglage["decalage_vram_mhz"] = self._valeur_appliquee(c, "nvmlDeviceSetMemClkVfOffset", decalage)
        self._apres_ecriture(c)

    # ------------------------------------------------------------------ plafond (non relisible par NVML)
    def nvmlDeviceSetGpuLockedClocks(self, h: int, f_min: int, f_max: int) -> None:
        c = self._c(h)
        self._ecrire(c, "nvmlDeviceSetGpuLockedClocks", f_max, 0, 10_000)
        if f_min != 0:
            raise NVMLError(NVML_ERROR_INVALID_ARGUMENT)
        if c.pannes.verrou_sans_effet:
            return  # « succès », mais le plafond n'est pas appliqué (et NVML ne permet pas de le relire)
        c.reglage["plafond_gpu_mhz"] = self._valeur_appliquee(c, "nvmlDeviceSetGpuLockedClocks", f_max)
        self._apres_ecriture(c)

    def nvmlDeviceResetGpuLockedClocks(self, h: int) -> None:
        c = self._c(h)
        c.appels_ecriture.append(["nvmlDeviceResetGpuLockedClocks", 0])
        c.reglage["plafond_gpu_mhz"] = 0
        self._apres_ecriture(c)

    # ------------------------------------------------------------------ pannes
    def _ecrire(self, c: CarteSimulee, fonction: str, valeur: int, mn: int, mx: int) -> None:
        c.appels_ecriture.append([fonction, valeur])
        if not (mn <= valeur <= mx):
            raise NVMLError(NVML_ERROR_INVALID_ARGUMENT)
        seuil = c.pannes.refus.get(fonction)
        if seuil is not None and abs(valeur) >= seuil:
            raise NVMLError(NVML_ERROR_NO_PERMISSION if seuil == 0 else NVML_ERROR_NOT_SUPPORTED)

    def _valeur_appliquee(self, c: CarteSimulee, fonction: str, valeur: int) -> int:
        ecart = c.pannes.applique_autre.get(fonction, 0)
        return valeur + ecart if valeur not in (0,) else valeur

    def _apres_ecriture(self, c: CarteSimulee) -> None:
        c.ecritures += 1
        n = c.pannes.version_change_apres_ecritures
        if n and c.ecritures == n:
            c.pilote_version = c.pilote_version + "-maj"
        c.sauvegarder()
