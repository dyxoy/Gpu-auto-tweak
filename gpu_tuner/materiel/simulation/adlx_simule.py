"""Imitation d'ADLX, d'après la liaison Python officielle `amd-adlx` 1.0.4.

Noms des méthodes et formes de retour relevés le 21/12/2026 dans le fichier de description des types livré
avec cette liaison (`adlx/ADLX.pyi`, licence MIT) : lectures renvoyant la valeur (ou None si le capteur
manque), plages en dictionnaire {"min_value", "max_value", "step"}, plages de capteurs en (min, max),
`BIOSInfo` en (partNumber, version, date), `UniqueId` entier, `Type` en énumération ADLX_GPU_TYPE, écritures
renvoyant un ADLX_RESULT (mêmes valeurs numériques). Le comportement réel sur une Radeon : à tester sur le PC.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from .carte import CarteSimulee, point_amd


class ADLX_RESULT(Enum):  # noqa: N801 - même nom (et mêmes valeurs) que dans ADLX
    ADLX_OK = 0
    ADLX_ALREADY_ENABLED = 1
    ADLX_ALREADY_INITIALIZED = 2
    ADLX_FAIL = 3
    ADLX_INVALID_ARGS = 4
    ADLX_NOT_SUPPORTED = 12
    ADLX_RESET_NEEDED = 18


class ADLX_GPU_TYPE(Enum):  # noqa: N801 - noms relevés ; valeurs numériques non publiées dans le fichier
    GPUTYPE_UNDEFINED = 0
    GPUTYPE_INTEGRATED = 1
    GPUTYPE_DISCRETE = 2


FONCTIONS_ECRITURE = ("SetGPUMaxFrequency", "SetGPUVoltage", "SetMaxVRAMFrequency", "SetPowerLimit",
                      "ResetToFactory")


def _plage(mn: int, mx: int, pas: int = 1) -> dict[str, int]:
    return {"min_value": mn, "max_value": mx, "step": pas}


class _Base:
    def __init__(self, carte: CarteSimulee) -> None:
        self._c = carte

    def __getattribute__(self, nom: str) -> Any:
        if nom[:1].isupper():
            c = object.__getattribute__(self, "_c")
            if nom in c.pannes.fonctions_absentes:
                raise AttributeError(nom)
        return object.__getattribute__(self, nom)

    def _ecrire(self, fonction: str, cle: str, valeur: int, mn: int, mx: int) -> ADLX_RESULT:
        c = self._c
        c.appels_ecriture.append([fonction, valeur])
        if not isinstance(valeur, int) or not (mn <= valeur <= mx):
            return ADLX_RESULT.ADLX_INVALID_ARGS
        seuil = c.pannes.refus.get(fonction)
        if seuil is not None and abs(valeur) >= seuil:
            return ADLX_RESULT.ADLX_NOT_SUPPORTED
        c.reglage[cle] = valeur + c.pannes.applique_autre.get(fonction, 0)
        c.ecritures += 1
        n = c.pannes.version_change_apres_ecritures
        if n and c.ecritures == n:
            c.pilote_version = c.pilote_version + "-maj"
        c.sauvegarder()
        return ADLX_RESULT.ADLX_OK


class GPU(_Base):
    def Name(self) -> str:  # noqa: N802
        return self._c.nom

    def DeviceId(self) -> str:  # noqa: N802
        return self._c.pci_id.split(":")[1]

    def VendorId(self) -> str:  # noqa: N802
        return "1002"

    def DriverVersion(self) -> str:  # noqa: N802
        return self._c.pilote_version

    def AMDSoftwareVersion(self) -> str:  # noqa: N802
        return "simulé"

    def TotalVRAM(self) -> int:  # noqa: N802
        return self._c.vram_mo

    def IsExternal(self) -> bool:  # noqa: N802
        return not self._c.portable

    def UniqueId(self) -> int:  # noqa: N802
        return int(self._c.uuid.removeprefix("GPU-")[:16], 16)  # entier, comme la liaison officielle

    def SubSystemId(self) -> str:  # noqa: N802
        return self._c.sous_systeme.split(":")[1] if self._c.sous_systeme else ""

    def SubSystemVendorId(self) -> str:  # noqa: N802
        return self._c.sous_systeme.split(":")[0] if self._c.sous_systeme else ""

    def BIOSInfo(self) -> tuple[str, str, str]:  # noqa: N802 - (partNumber, version, date)
        return ("", self._c.bios, "")

    def Type(self) -> ADLX_GPU_TYPE:  # noqa: N802
        return ADLX_GPU_TYPE.GPUTYPE_INTEGRATED if self._c.integree else ADLX_GPU_TYPE.GPUTYPE_DISCRETE


class ManualGraphicsTuning2(_Base):
    def GetGPUMaxFrequencyRange(self) -> dict[str, int]:  # noqa: N802
        mn, mx = self._c.params["plage_freq"]
        return _plage(mn, mx, 1)

    def GetGPUMaxFrequency(self) -> int:  # noqa: N802
        return self._c.reglage["freq_max_gpu"]

    def GetGPUMaxFrequencyDefault(self) -> int:  # noqa: N802
        return self._c.origine["freq_max_gpu"]

    def SetGPUMaxFrequency(self, v: int) -> ADLX_RESULT:  # noqa: N802
        mn, mx = self._c.params["plage_freq"]
        return self._ecrire("SetGPUMaxFrequency", "freq_max_gpu", v, mn, mx)

    def GetGPUVoltageRange(self) -> dict[str, int]:  # noqa: N802
        mn, mx = self._c.params["plage_tension"]
        return _plage(mn, mx, 1)

    def GetGPUVoltage(self) -> int:  # noqa: N802
        return self._c.reglage["tension_gpu"]

    def GetGPUVoltageDefault(self) -> int:  # noqa: N802
        return self._c.origine["tension_gpu"]

    def SetGPUVoltage(self, v: int) -> ADLX_RESULT:  # noqa: N802
        mn, mx = self._c.params["plage_tension"]
        return self._ecrire("SetGPUVoltage", "tension_gpu", v, mn, mx)


class ManualVRAMTuning2(_Base):
    def GetMaxVRAMFrequencyRange(self) -> dict[str, int]:  # noqa: N802
        mn, mx = self._c.params["plage_vram"]
        return _plage(mn, mx, 1)

    def GetMaxVRAMFrequency(self) -> int:  # noqa: N802
        return self._c.reglage["freq_max_vram"]

    def GetMaxVRAMFrequencyDefault(self) -> int:  # noqa: N802
        return self._c.origine["freq_max_vram"]

    def SetMaxVRAMFrequency(self, v: int) -> ADLX_RESULT:  # noqa: N802
        mn, mx = self._c.params["plage_vram"]
        return self._ecrire("SetMaxVRAMFrequency", "freq_max_vram", v, mn, mx)


class ManualPowerTuning(_Base):
    def GetPowerLimitRange(self) -> dict[str, int]:  # noqa: N802
        mn, mx = self._c.params["plage_puissance"]
        return _plage(mn, mx, 1)

    def GetPowerLimit(self) -> int:  # noqa: N802
        return self._c.reglage["limite_puissance_pct"]

    def GetPowerLimitDefault(self) -> int:  # noqa: N802
        return 0

    def SetPowerLimit(self, v: int) -> ADLX_RESULT:  # noqa: N802
        mn, mx = self._c.params["plage_puissance"]
        return self._ecrire("SetPowerLimit", "limite_puissance_pct", v, mn, mx)


class GPUTuningServices(_Base):
    def _ok(self) -> bool:
        return self._c.prise_en_charge and not self._c.portable

    def IsSupportedManualGFXTuning(self, gpu: GPU) -> bool:  # noqa: N802
        return self._ok()

    def IsSupportedManualVRAMTuning(self, gpu: GPU) -> bool:  # noqa: N802
        return self._ok() and "SetMaxVRAMFrequency" not in self._c.pannes.fonctions_absentes

    def IsSupportedManualPowerTuning(self, gpu: GPU) -> bool:  # noqa: N802
        return self._ok()

    def IsAtFactory(self, gpu: GPU) -> bool:  # noqa: N802
        return self._c.reglage == self._c.origine

    def ResetToFactory(self, gpu: GPU) -> ADLX_RESULT:  # noqa: N802
        self._c.appels_ecriture.append(["ResetToFactory", 0])
        self._c.remettre_origine()
        self._c.sauvegarder()
        return ADLX_RESULT.ADLX_OK

    def GetManualGFXTuning2(self, gpu: GPU) -> ManualGraphicsTuning2:  # noqa: N802
        return ManualGraphicsTuning2(self._c)

    def GetManualVRAMTuning2(self, gpu: GPU) -> ManualVRAMTuning2:  # noqa: N802
        return ManualVRAMTuning2(self._c)

    def GetManualPowerTuning(self, gpu: GPU) -> ManualPowerTuning:  # noqa: N802
        return ManualPowerTuning(self._c)


class Metriques(_Base):
    def _lecture(self) -> None:
        c = self._c
        c.lectures += 1
        n = c.pannes.capteurs_muets_apres_lectures
        if n and c.lectures > n:
            raise RuntimeError("ADLX_FAIL : métriques indisponibles")

    def GPUClockSpeed(self) -> int:  # noqa: N802
        self._lecture()
        return int(point_amd(self._c, self._c.charge)["f"])

    def GPUVRAMClockSpeed(self) -> int:  # noqa: N802
        c = self._c
        return int(c.reglage["freq_max_vram"] if c.charge != "repos" else 96)

    def GPUTemperature(self) -> float:  # noqa: N802
        self._lecture()
        n = self._c.pannes.temperature_muette_apres_lectures
        if n and self._c.lectures > n:
            return 0.0  # capteur muet : ADLX renvoie une valeur nulle
        return round(self._c.temperature, 1)

    def GPUHotspotTemperature(self) -> float:  # noqa: N802
        return round(self._c.temperature + 12, 1)

    def GPUMemoryTemperature(self) -> float:  # noqa: N802
        c = self._c
        return round(c.temperature + (18 if c.params["memoire_chaude"] else 4), 1)

    def GPUTotalBoardPower(self) -> float:  # noqa: N802
        self._lecture()
        return round(point_amd(self._c, self._c.charge)["p"], 1)

    def GPUVoltage(self) -> int:  # noqa: N802
        return int(point_amd(self._c, self._c.charge)["v"])

    def GPUUsage(self) -> float:  # noqa: N802
        return 0.0 if self._c.charge == "repos" else 99.0


class PerformanceMonitoringServices(_Base):
    def GetCurrentGPUMetrics(self, gpu: GPU) -> Metriques:  # noqa: N802
        return Metriques(self._c)

    def GetSupportedGPUMetrics(self, gpu: GPU) -> MetriquesPrisesEnCharge:  # noqa: N802
        return MetriquesPrisesEnCharge(self._c)


class MetriquesPrisesEnCharge(_Base):
    """IADLXGPUMetricsSupport : les plages de capteurs y sont des couples (min, max)."""

    def GetGPUMemoryTemperatureRange(self) -> tuple[int, int]:  # noqa: N802
        return (0, int(self._c.params["limite_temp_memoire"]))


class SystemServices:
    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes

    def GetGPUs(self) -> list[GPU]:  # noqa: N802
        return [GPU(c) for c in self._cartes]

    def GetGPUTuningServices(self) -> _ServicesMulti:  # noqa: N802
        return _ServicesMulti(self._cartes)

    def GetPerformanceMonitoringServices(self) -> _MonitoringMulti:  # noqa: N802
        return _MonitoringMulti(self._cartes)


class _ServicesMulti:
    """Aiguille chaque appel vers la carte du GPU passé en argument."""

    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes

    def __getattr__(self, nom: str) -> Any:
        def appel(gpu: GPU, *a: Any) -> Any:
            return getattr(GPUTuningServices(gpu._c), nom)(gpu, *a)
        return appel


class _MonitoringMulti:
    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes

    def __getattr__(self, nom: str) -> Any:
        def appel(gpu: GPU, *a: Any) -> Any:
            return getattr(PerformanceMonitoringServices(gpu._c), nom)(gpu, *a)
        return appel


class ADLXHelper:
    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes
        self._init = False

    def Initialize(self) -> ADLX_RESULT:  # noqa: N802
        self._init = True
        return ADLX_RESULT.ADLX_OK

    def Terminate(self) -> ADLX_RESULT:  # noqa: N802
        self._init = False
        return ADLX_RESULT.ADLX_OK

    def GetSystemServices(self) -> SystemServices:  # noqa: N802
        return SystemServices(self._cartes)


class AdlxSimule:
    """Objet « module » : s'utilise comme `from adlx import ADLX`."""

    ADLX_RESULT = ADLX_RESULT

    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes

    def ADLXHelper(self) -> ADLXHelper:  # noqa: N802
        return ADLXHelper(self._cartes)
