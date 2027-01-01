"""Imitation de NVML (même noms de fonctions et de constantes que `nvidia-ml-py`).

Sert à développer et tester l'adaptateur `materiel/nvidia_nvml.py` sans carte.
Les noms viennent de `pynvml.py` (nvidia-ml-py 13.620.70) ; les comportements
non documentés (ex. relecture du plafond impossible) suivent SPEC.md §2.2.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from typing import Any

from .carte import CarteSimulee, point_nvidia

NVML_SUCCESS = 0
NVML_ERROR_UNINITIALIZED = 1
NVML_ERROR_INVALID_ARGUMENT = 2
NVML_ERROR_NOT_SUPPORTED = 3
NVML_ERROR_NO_PERMISSION = 4
NVML_ERROR_FUNCTION_NOT_FOUND = 13
NVML_ERROR_GPU_IS_LOST = 15
NVML_ERROR_ARGUMENT_VERSION_MISMATCH = 25
NVML_ERROR_UNKNOWN = 999

NVML_CLOCK_GRAPHICS = 0
NVML_CLOCK_MEM = 2
NVML_TEMPERATURE_GPU = 0
NVML_DEVICE_ARCH_PASCAL = 4
NVML_DEVICE_ARCH_TURING = 6
NVML_DEVICE_ARCH_AMPERE = 7
NVML_DEVICE_ARCH_ADA = 8
NVML_DEVICE_ARCH_BLACKWELL = 10
NVML_PSTATE_0 = 0

# Fonctions de décalage R555+ (nvidia-ml-py 13.620.70) : même structure et même version que la bibliothèque.
nvmlClockOffset_v1 = 0x1000018


class c_nvmlClockOffset_t(ctypes.Structure):  # noqa: N801 - nom de la bibliothèque
    _fields_ = [("version", ctypes.c_uint), ("type", ctypes.c_uint), ("pstate", ctypes.c_uint),
                ("clockOffsetMHz", ctypes.c_int), ("minClockOffsetMHz", ctypes.c_int),
                ("maxClockOffsetMHz", ctypes.c_int)]


# Nom noté dans `appels_ecriture` pour chaque type d'horloge écrit par la fonction R555+.
ECRITURE_R555 = {NVML_CLOCK_GRAPHICS: "nvmlDeviceSetClockOffsets:gpu", NVML_CLOCK_MEM: "nvmlDeviceSetClockOffsets:vram"}

NVML_FAN_POLICY_TEMPERATURE_CONTINOUS_SW = 0
NVML_FAN_POLICY_MANUAL = 1
NOMBRE_VENTILATEURS, TOURS_MAX = 2, 3400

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
    bus: int = 1
    device: int = 0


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
    "nvmlDeviceResetGpuLockedClocks", "nvmlDeviceSetPowerManagementLimit", *ECRITURE_R555.values(),
)


class NvmlSimule:
    """Objet « module » : s'utilise comme `import pynvml`."""

    NVMLError = NVMLError
    c_nvmlClockOffset_t = c_nvmlClockOffset_t
    nvmlClockOffset_v1 = nvmlClockOffset_v1

    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes
        self._ouvertures = 0  # comme la vraie bibliothèque : fermée quand chaque ouverture a été rendue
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
        self._ouverte()
        c = self._cartes[h]
        if c.appels_muets > 0:  # le pilote vient de planter : Windows le redémarre
            c.appels_muets -= 1
            raise NVMLError(NVML_ERROR_GPU_IS_LOST)
        if c.connexion_perdue:
            raise NVMLError(NVML_ERROR_GPU_IS_LOST)
        return c

    def _lecture(self, c: CarteSimulee) -> None:
        c.lectures += 1
        n = c.pannes.capteurs_muets_apres_lectures
        if n and c.lectures > n:
            raise NVMLError(NVML_ERROR_UNKNOWN)

    def _ouverte(self) -> None:
        if self._ouvertures <= 0:
            raise NVMLError(NVML_ERROR_UNINITIALIZED)

    def nvmlInit(self) -> None:
        self._ouvertures += 1

    def nvmlShutdown(self) -> None:
        self._ouverte()
        self._ouvertures -= 1
        if not self._ouvertures:  # vraiment fermée : la prochaine ouverture sera neuve
            for c in self._cartes:
                c.connexion_perdue = False

    def nvmlSystemGetDriverVersion(self) -> str:
        self._ouverte()
        return self._cartes[0].pilote_version if self._cartes else ""

    def nvmlDeviceGetCount(self) -> int:
        self._ouverte()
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
            return int(point_nvidia(c, c.charge)["f"] * (1.0 - c.perte_chaleur()))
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
    def _puissance(self, h: int) -> CarteSimulee:
        """« Not Supported » sur une carte de portable dont la puissance est gérée par le fabricant."""
        c = self._c(h)
        if c.params.get("puissance_verrouillee"):
            raise NVMLError(NVML_ERROR_NOT_SUPPORTED)
        return c

    def nvmlDeviceGetPowerManagementLimit(self, h: int) -> int:
        return int(self._puissance(h).reglage["limite_puissance_w"] * 1000)

    def nvmlDeviceGetPowerManagementDefaultLimit(self, h: int) -> int:
        return int(self._puissance(h).params["puissance_defaut_w"] * 1000)

    def nvmlDeviceGetPowerManagementLimitConstraints(self, h: int) -> tuple[int, int]:
        p = self._puissance(h).params
        return int(p["puissance_min_w"] * 1000), int(p["puissance_max_w"] * 1000)

    def nvmlDeviceSetPowerManagementLimit(self, h: int, limite_mw: int) -> None:
        c = self._c(h)
        mn, mx = self.nvmlDeviceGetPowerManagementLimitConstraints(h)
        self._ecrire(c, "nvmlDeviceSetPowerManagementLimit", limite_mw, mn, mx)
        bios = c.params["puissance_bios_w"]
        if bios is not None and limite_mw > bios * 1000:
            if c.params["puissance_bios_refuse"]:
                raise NVMLError(NVML_ERROR_NOT_SUPPORTED)
            limite_mw = int(bios * 1000)
        c.reglage["limite_puissance_w"] = int(self._valeur_appliquee(c, "nvmlDeviceSetPowerManagementLimit",
                                                                       limite_mw) // 1000)
        self._apres_ecriture(c)

    # ------------------------------------------------------------------ décalages
    def _ancienne(self, h: int) -> CarteSimulee:
        """Fonctions VfOffset : « Not Supported » sur une carte qui n'a que les fonctions R555+ (RTX 5070)."""
        c = self._c(h)
        if c.params.get("api_decalages", "ancienne") == "r555":
            raise NVMLError(NVML_ERROR_NOT_SUPPORTED)
        return c

    def nvmlDeviceGetGpcClkVfOffset(self, h: int) -> int:
        return self._ancienne(h).reglage["decalage_gpu_mhz"]

    def nvmlDeviceGetGpcClkMinMaxVfOffset(self, h: int) -> tuple[int, int]:
        mn, mx = self._ancienne(h).params["plage_gpu"]
        return mn, mx

    def nvmlDeviceSetGpcClkVfOffset(self, h: int, decalage: int) -> None:
        c = self._ancienne(h)
        mn, mx = self.nvmlDeviceGetGpcClkMinMaxVfOffset(h)
        self._ecrire(c, "nvmlDeviceSetGpcClkVfOffset", decalage, mn, mx)
        c.reglage["decalage_gpu_mhz"] = self._valeur_appliquee(c, "nvmlDeviceSetGpcClkVfOffset", decalage)
        self._apres_ecriture(c)

    def nvmlDeviceGetMemClkVfOffset(self, h: int) -> int:
        return self._ancienne(h).reglage["decalage_vram_mhz"]

    def nvmlDeviceGetMemClkMinMaxVfOffset(self, h: int) -> tuple[int, int]:
        mn, mx = self._ancienne(h).params["plage_vram"]
        return mn, mx

    def nvmlDeviceSetMemClkVfOffset(self, h: int, decalage: int) -> None:
        c = self._ancienne(h)
        mn, mx = self.nvmlDeviceGetMemClkMinMaxVfOffset(h)
        self._ecrire(c, "nvmlDeviceSetMemClkVfOffset", decalage, mn, mx)
        c.reglage["decalage_vram_mhz"] = self._valeur_appliquee(c, "nvmlDeviceSetMemClkVfOffset", decalage)
        self._apres_ecriture(c)

    # ------------------------------------------------------------------ décalages R555+ (par pointeur de fonction)
    # Comme la bibliothèque : la fonction C reçoit un pointeur vers la structure et RENVOIE un code (elle ne
    # lève pas d'exception) ; `_nvmlCheckReturn` transforme un code d'erreur en NVMLError.
    def _nvmlGetFunctionPointer(self, nom: str) -> Any:
        fonctions = {"nvmlDeviceGetClockOffsets": self._get_clock_offsets,
                     "nvmlDeviceSetClockOffsets": self._set_clock_offsets}
        cartes = object.__getattribute__(self, "_cartes")
        if (nom not in fonctions or any(nom in c.pannes.fonctions_absentes for c in cartes)
                or any(c.params.get("api_decalages", "ancienne") == "ancienne" for c in cartes)):
            raise NVMLError(NVML_ERROR_FUNCTION_NOT_FOUND)
        return fonctions[nom]

    @staticmethod
    def _nvmlCheckReturn(code: int) -> int:
        if code != NVML_SUCCESS:
            raise NVMLError(code)
        return code

    @staticmethod
    def _champs(type_: int) -> tuple[str, str] | None:
        return {NVML_CLOCK_GRAPHICS: ("decalage_gpu_mhz", "plage_gpu"),
                NVML_CLOCK_MEM: ("decalage_vram_mhz", "plage_vram")}.get(type_)

    def _structure(self, ref: Any) -> tuple[c_nvmlClockOffset_t | None, int]:
        info = getattr(ref, "_obj", None)  # ctypes.byref(structure)
        if not isinstance(info, c_nvmlClockOffset_t):
            return None, NVML_ERROR_INVALID_ARGUMENT
        if info.version != nvmlClockOffset_v1:
            return None, NVML_ERROR_ARGUMENT_VERSION_MISMATCH
        if info.pstate != NVML_PSTATE_0 or self._champs(info.type) is None:
            return None, NVML_ERROR_INVALID_ARGUMENT
        return info, NVML_SUCCESS

    def _get_clock_offsets(self, h: int, ref: Any) -> int:
        info, code = self._structure(ref)
        if info is None:
            return code
        c = self._c(h)
        cle, plage = self._champs(info.type)  # type: ignore[misc]
        info.clockOffsetMHz = int(c.reglage[cle])
        info.minClockOffsetMHz, info.maxClockOffsetMHz = (int(x) for x in c.params[plage])
        return NVML_SUCCESS

    def _set_clock_offsets(self, h: int, ref: Any) -> int:
        info, code = self._structure(ref)
        if info is None:
            return code
        c = self._c(h)
        cle, plage = self._champs(info.type)  # type: ignore[misc]
        nom = ECRITURE_R555[info.type]
        mn, mx = c.params[plage]
        try:
            self._ecrire(c, nom, info.clockOffsetMHz, mn, mx)
        except NVMLError as e:
            return e.value
        c.reglage[cle] = self._valeur_appliquee(c, nom, info.clockOffsetMHz)
        self._apres_ecriture(c)
        return NVML_SUCCESS

    # ------------------------------------------------------------------ ventilateurs
    def _ventilee(self, h: int, i: int = 0) -> CarteSimulee:
        c = self._c(h)
        if c.portable or c.params.get("ventilateurs_fixes"):
            raise NVMLError(NVML_ERROR_NOT_SUPPORTED)
        if not 0 <= i < NOMBRE_VENTILATEURS:
            raise NVMLError(NVML_ERROR_INVALID_ARGUMENT)
        return c

    def nvmlDeviceGetNumFans(self, h: int) -> int:
        self._ventilee(h)
        return NOMBRE_VENTILATEURS

    def nvmlDeviceGetMinMaxFanSpeed(self, h: int) -> list[int]:
        return [int(self._ventilee(h).params.get("ventilateur_min", 30)), 100]

    def nvmlDeviceGetFanSpeed_v2(self, h: int, i: int) -> int:
        return self._ventilee(h, i).vitesse_ventilateur()

    def nvmlDeviceGetTargetFanSpeed(self, h: int, i: int) -> int:
        return self._ventilee(h, i).vitesse_ventilateur()

    def nvmlDeviceGetFanSpeedRPM(self, h: int) -> int:
        return round(self._ventilee(h).vitesse_ventilateur() / 100 * TOURS_MAX)

    def nvmlDeviceGetFanControlPolicy_v2(self, h: int, i: int) -> int:
        manuel = self._ventilee(h, i).ventilateur >= 0
        return NVML_FAN_POLICY_MANUAL if manuel else NVML_FAN_POLICY_TEMPERATURE_CONTINOUS_SW

    def nvmlDeviceSetFanSpeed_v2(self, h: int, i: int, vitesse: int) -> None:
        c = self._ventilee(h, i)
        mini, maxi = self.nvmlDeviceGetMinMaxFanSpeed(h)
        self._ecrire(c, "nvmlDeviceSetFanSpeed_v2", vitesse, mini, maxi)
        c.ventilateur = vitesse
        c.sauvegarder()

    def nvmlDeviceSetDefaultFanSpeed_v2(self, h: int, i: int) -> None:
        c = self._ventilee(h, i)
        self._ecrire(c, "nvmlDeviceSetDefaultFanSpeed_v2", 0, 0, 0)
        c.ventilateur = -1
        c.sauvegarder()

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
