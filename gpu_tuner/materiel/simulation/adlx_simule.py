"""Imitation d'ADLX, d'après la liaison Python officielle `amd-adlx` 1.0.4.

Noms des méthodes et formes de retour relevés le 21/12/2026 dans le fichier de description des types livré
avec cette liaison (`adlx/ADLX.pyi`, licence MIT) : lectures renvoyant la valeur (ou None si le capteur
manque), plages en dictionnaire {"min_value", "max_value", "step"}, plages de capteurs en (min, max),
`BIOSInfo` en (partNumber, version, date), `UniqueId` entier, `Type` en énumération ADLX_GPU_TYPE, écritures
renvoyant un ADLX_RESULT (mêmes valeurs numériques). Ventilateurs : noms et formes de retour lus dans le code source
public de la liaison (GPUOpen, `bind_tuning.cpp`). Le comportement réel sur une Radeon : à tester sur le PC.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from .carte import ECART_POINT_CHAUD_C, CarteSimulee, point_amd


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
                      "ResetToFactory", "SetFanTuningStates", "SetZeroRPMState")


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
            if c.appels_muets > 0 and not isinstance(self, ManualFanTuningState | ManualFanTuningStateList):
                c.appels_muets -= 1  # pilote qui redémarre : la liaison ne lève rien, elle répond « échec », non ou None
                rien = ADLX_RESULT.ADLX_FAIL if nom.startswith(("Set", "Reset")) else False if nom[:2] == "Is" else None
                return lambda *_: rien
        return object.__getattribute__(self, nom)

    def _ecrire(self, fonction: str, cle: str, valeur: int, mn: int, mx: int) -> ADLX_RESULT:
        c = self._c
        c.appels_ecriture.append([fonction, valeur])
        if not isinstance(valeur, int) or not (mn <= valeur <= mx):
            return ADLX_RESULT.ADLX_INVALID_ARGS
        seuil = c.pannes.refus.get(fonction)
        if seuil is not None and abs(valeur) >= seuil:
            return ADLX_RESULT.ADLX_NOT_SUPPORTED
        if c.reglage_auto:
            return ADLX_RESULT.ADLX_RESET_NEEDED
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

    def IsExternal(self) -> bool:  # noqa: N802 - boîtier externe : jamais, même sur un PC de bureau
        return False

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


class ManualFanTuningState(_Base):
    """Un point de la courbe : une copie, que `SetFanTuningStates` donne ensuite au pilote."""

    def __init__(self, carte: CarteSimulee, temperature: int, vitesse: int) -> None:
        super().__init__(carte)
        self._point = [temperature, vitesse]

    def GetTemperature(self) -> int:  # noqa: N802
        return self._point[0]

    def GetFanSpeed(self) -> int:  # noqa: N802
        return self._point[1]

    def SetTemperature(self, v: int) -> ADLX_RESULT:  # noqa: N802
        self._point[0] = v
        return ADLX_RESULT.ADLX_OK

    def SetFanSpeed(self, v: int) -> ADLX_RESULT:  # noqa: N802
        self._point[1] = v
        return ADLX_RESULT.ADLX_OK


class ManualFanTuningStateList(_Base):
    def __init__(self, carte: CarteSimulee, etats: list[ManualFanTuningState]) -> None:
        super().__init__(carte)
        self._etats = etats

    def Begin(self) -> int:  # noqa: N802
        return 0

    def End(self) -> int:  # noqa: N802
        return len(self._etats)

    def At(self, i: int) -> ManualFanTuningState:  # noqa: N802
        return self._etats[i]


class ManualFanTuning(_Base):
    def _etats(self, points: list[list[int]]) -> list[ManualFanTuningState]:
        return [ManualFanTuningState(self._c, t, v) for t, v in points]

    def GetFanTuningRanges(self) -> dict[str, dict[str, int]]:  # noqa: N802
        p = self._c.params
        return {"speed_range": _plage(*p["plage_ventilateurs"]), "temperature_range": _plage(*p["plage_temperatures"])}

    def GetFanTuningStatesRaw(self) -> ManualFanTuningStateList:  # noqa: N802
        return ManualFanTuningStateList(self._c, self._etats(self._c.courbe or self._c.params["courbe_usine"]))

    def GetDefaultFanTuningStatesRaw(self) -> ManualFanTuningStateList | None:  # noqa: N802
        usine = self._c.params["courbe_usine"]
        return ManualFanTuningStateList(self._c, self._etats(usine)) if usine else None

    def IsValidFanTuningStates(self, etats: list[ManualFanTuningState]) -> int:  # noqa: N802 - -1 : valide
        points = [e._point for e in etats]
        (vmin, vmax), (tmin, tmax) = self._c.params["plage_ventilateurs"], self._c.params["plage_temperatures"]
        for i, (t, v) in enumerate(points):
            if not (vmin <= v <= vmax and tmin <= t <= tmax) or i and (t <= points[i - 1][0] or v < points[i - 1][1]):
                return i
        return -1

    def _ecrire_ventilateurs(self, fonction: str, valeur: Any) -> ADLX_RESULT:
        c = self._c
        c.appels_ecriture.append([fonction, valeur])
        if fonction in c.pannes.refus:
            return ADLX_RESULT.ADLX_FAIL
        return ADLX_RESULT.ADLX_RESET_NEEDED if c.reglage_auto else ADLX_RESULT.ADLX_OK

    def SetFanTuningStates(self, etats: list[ManualFanTuningState]) -> ADLX_RESULT:  # noqa: N802
        points = [list(e._point) for e in etats]
        if self.IsValidFanTuningStates(etats) != -1:
            return ADLX_RESULT.ADLX_INVALID_ARGS
        res = self._ecrire_ventilateurs("SetFanTuningStates", points)
        if res == ADLX_RESULT.ADLX_OK and "SetFanTuningStates" not in self._c.pannes.applique_autre:
            self._c.courbe = [] if points == self._c.params["courbe_usine"] else points
            self._c.sauvegarder()
        return res

    def IsSupportedZeroRPM(self) -> bool:  # noqa: N802
        return bool(self._c.params.get("arret_ventilateurs", True))

    def GetZeroRPMState(self) -> bool:  # noqa: N802
        return self._c.arret_a_froid

    def GetDefaultZeroRPMState(self) -> bool:  # noqa: N802
        return True

    def SetZeroRPMState(self, oui: int) -> ADLX_RESULT:  # noqa: N802
        res = self._ecrire_ventilateurs("SetZeroRPMState", oui)
        if res == ADLX_RESULT.ADLX_OK:
            self._c.arret_a_froid = bool(oui)
            self._c.sauvegarder()
        return res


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
        self._c.ventilateurs_usine()  # la remise d'usine efface tout, courbe des ventilateurs comprise
        self._c.reglage_auto = False
        self._c.sauvegarder()
        return ADLX_RESULT.ADLX_OK

    def IsSupportedManualFanTuning(self, gpu: GPU) -> bool:  # noqa: N802
        return not self._c.params.get("ventilateurs_fixes")

    def GetManualFanTuning(self, gpu: GPU) -> ManualFanTuning:  # noqa: N802
        return ManualFanTuning(self._c)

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
        return round(self._c.temperature + self._c.params.get("ecart_point_chaud", ECART_POINT_CHAUD_C), 1)

    def GPUMemoryTemperature(self) -> float:  # noqa: N802
        c = self._c
        return round(c.temperature + (18 if c.params["memoire_chaude"] else 4), 1)

    def GPUTotalBoardPower(self) -> float:  # noqa: N802
        self._lecture()
        return round(point_amd(self._c, self._c.charge)["p"], 1)

    def GPUVoltage(self) -> int:  # noqa: N802
        return int(point_amd(self._c, self._c.charge)["v"])

    def GPUFanDuty(self) -> int:  # noqa: N802 - %
        return self._c.vitesse_ventilateur()

    def GPUFanSpeed(self) -> int:  # noqa: N802 - tours par minute
        return self._c.vitesse_ventilateur() * 32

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
    def __init__(self, cartes: list[CarteSimulee], module: AdlxSimule) -> None:
        self._cartes, self._module = cartes, module
        self._init = False

    def Initialize(self) -> ADLX_RESULT:  # noqa: N802
        if self._module.ouvert:
            return ADLX_RESULT.ADLX_ALREADY_INITIALIZED
        self._module.ouvert = self._init = True
        self._module.ouvertures += 1
        return ADLX_RESULT.ADLX_OK

    def Terminate(self) -> ADLX_RESULT:  # noqa: N802
        self._module.ouvert = self._init = False
        return ADLX_RESULT.ADLX_OK

    def GetSystemServices(self) -> SystemServices:  # noqa: N802
        return SystemServices(self._cartes)


class AdlxSimule:
    """Objet « module » : s'utilise comme `from adlx import ADLX`."""

    ADLX_RESULT = ADLX_RESULT

    def __init__(self, cartes: list[CarteSimulee]) -> None:
        self._cartes = cartes
        self.ouvert = False  # une seule ouverture par processus, comme la vraie bibliothèque
        self.ouvertures = 0

    def ADLXHelper(self) -> ADLXHelper:  # noqa: N802
        return ADLXHelper(self._cartes, self)
