"""Adaptateur NVIDIA par NVML.

Écrit pour une API au format de `nvidia-ml-py` (`import pynvml`). Testé avec l'imitation
`simulation.nvml_simule`. Lecture branchée sur la vraie bibliothèque en partie B (B1) ; les écritures restent
« à tester sur le PC ».

Points de SPEC.md §2.2 appliqués ici :
- interrogation des fonctions disponibles au démarrage (aucun essai à l'aveugle) ;
- décalages de fréquence : fonctions R555+ `nvmlDeviceGetClockOffsets` / `nvmlDeviceSetClockOffsets` d'abord,
  anciennes fonctions `…VfOffset` en secours. Sur une RTX 5070 (pilote 621.47, 19 décembre 2026), les anciennes
  répondent « Not Supported » et les R555+ donnent −1000/+1000 MHz (GPU) et −2000/+6000 (VRAM) ;
- la liaison Python de ces fonctions R555+ passe la structure sans `byref` et ignore le code de retour : elles
  sont appelées par leur pointeur, avec `byref` et `_nvmlCheckReturn` (lecture vérifiée sur la RTX 5070) ;
- NVML ne relit pas le plafond de fréquence : il est déclaré « non relisible » ;
- NVML ne donne pas la tension. Elle vient d'une lecture NVAPI facultative (`tension`, voir nvapi_tension.py),
  utilisée seulement si elle répond au démarrage ; sinon `tension_mv` reste None (jamais estimée ici).
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from typing import Any

from ..modeles import Capacite, Capacites, Echantillon, InfoGPU, Marque, Plage, Reglage, hacher_identifiant
from ..securite.garde import verifier_jeton
from .base import CapteursMuets, ErreurPilote, PiloteGPU

# Architectures (constantes NVML_DEVICE_ARCH_* de nvidia-ml-py 13.620.70).
ARCHITECTURES = {2: "Kepler", 3: "Maxwell", 4: "Pascal", 5: "Volta", 6: "Turing", 7: "Ampere",
                 8: "Ada Lovelace", 9: "Hopper", 10: "Blackwell"}
ARCH_MIN_PRISE_EN_CHARGE = 6  # Turing (SPEC.md §4)
PAS_GPU_MHZ = 15  # pas des horloges NVIDIA

# Anciennes fonctions de décalage (secours) : lecture, écriture, plage.
ANCIENNES = {
    "decalage_gpu_mhz": ("nvmlDeviceGetGpcClkVfOffset", "nvmlDeviceSetGpcClkVfOffset",
                         "nvmlDeviceGetGpcClkMinMaxVfOffset"),
    "decalage_vram_mhz": ("nvmlDeviceGetMemClkVfOffset", "nvmlDeviceSetMemClkVfOffset",
                          "nvmlDeviceGetMemClkMinMaxVfOffset"),
}
FONCTIONS_REQUISES = {
    "plafond_gpu_mhz": ("nvmlDeviceSetGpuLockedClocks", "nvmlDeviceResetGpuLockedClocks"),
    "limite_puissance_w": ("nvmlDeviceGetPowerManagementLimit", "nvmlDeviceSetPowerManagementLimit",
                           "nvmlDeviceGetPowerManagementLimitConstraints",
                           "nvmlDeviceGetPowerManagementDefaultLimit"),
}
R555 = "R555+ (ClockOffsets)"
ANCIENNE = "ancienne (VfOffset)"


class PiloteNvml(PiloteGPU):
    marque = Marque.NVIDIA

    def __init__(self, nvml: Any, index: int = 0, portable: bool = False,
                 tension: Callable[[], float] | None = None) -> None:
        self.n = nvml
        self._tension = tension  # lecture NVAPI (mV), facultative
        self.n.nvmlInit()
        self.h = self.n.nvmlDeviceGetHandleByIndex(index)
        self.portable = portable
        self._plafond = 0  # dernier plafond écrit (NVML ne sait pas le relire)
        self._capacites: Capacites | None = None
        self.voies: dict[str, str] = {}  # paramètre de décalage -> R555 ou ANCIENNE

    # ------------------------------------------------------------------ identification
    def _a(self, nom: str) -> bool:
        try:
            getattr(self.n, nom)
            return True
        except AttributeError:
            return False

    def _texte(self, nom: str) -> str:
        """Lecture facultative d'une information d'identité (absente des vieilles versions : chaîne vide)."""
        if not self._a(nom):
            return ""
        try:
            v = getattr(self.n, nom)(self.h)
        except self.n.NVMLError:
            return ""
        return v.decode() if isinstance(v, bytes) else str(v)

    def identifier(self) -> InfoGPU:
        n, h = self.n, self.h
        arch = n.nvmlDeviceGetArchitecture(h) if self._a("nvmlDeviceGetArchitecture") else -1
        pci = n.nvmlDeviceGetPciInfo(h)
        # nvmlPciInfo_t : identifiant de l'appareil dans les 16 bits hauts, du fabricant dans les 16 bits bas
        # (vérifié sur la RTX 5070 : 0x2f0410de). Même disposition supposée pour le sous-système.
        sous = int(getattr(pci, "pciSubSystemId", 0) or 0)
        nom = n.nvmlDeviceGetName(h)
        info = InfoGPU(
            marque=Marque.NVIDIA, nom=nom.decode() if isinstance(nom, bytes) else str(nom),
            pci_id=f"10de:{(pci.pciDeviceId >> 16) & 0xFFFF:04x}",
            generation=ARCHITECTURES.get(arch, "inconnue"), pilote_version=self.version_pilote(),
            vram_mo=n.nvmlDeviceGetMemoryInfo(h).total // 2**20, portable=self.portable,
            sous_systeme=f"{sous & 0xFFFF:04x}:{(sous >> 16) & 0xFFFF:04x}" if sous else "",
            bios=self._texte("nvmlDeviceGetVbiosVersion"),
            identifiant_unique=hacher_identifiant(self._texte("nvmlDeviceGetUUID")),
        )
        if arch < ARCH_MIN_PRISE_EN_CHARGE:
            info.prise_en_charge = False
            info.raison = (f"Génération {info.generation} non prise en charge : Gpu-auto-tweak gère les GeForce "
                           "GTX 16 / RTX 20 (Turing) et plus récentes, encore suivies par les pilotes actuels.")
        elif not self.capacites().disponible("decalage_gpu_mhz"):
            info.prise_en_charge = False
            info.raison = ("Le pilote n'autorise aucun réglage de fréquence sur cette carte "
                           "(souvent un GPU de portable verrouillé par le fabricant). Rien ne sera modifié.")
        return info

    def version_pilote(self) -> str:
        v = self.n.nvmlSystemGetDriverVersion()
        return v.decode() if isinstance(v, bytes) else str(v)

    # ------------------------------------------------------------------ décalages : deux familles de fonctions
    def _type_horloge(self, param: str) -> int:
        return self.n.NVML_CLOCK_GRAPHICS if param == "decalage_gpu_mhz" else self.n.NVML_CLOCK_MEM

    def _structure_r555(self, param: str, valeur: int = 0) -> Any:
        n = self.n
        info = n.c_nvmlClockOffset_t()
        info.version = n.nvmlClockOffset_v1
        info.type = self._type_horloge(param)
        info.pstate = n.NVML_PSTATE_0  # état de performance maximal, celui des charges lourdes
        info.clockOffsetMHz = valeur
        return info

    def _lire_r555(self, param: str) -> tuple[int, int, int]:
        """(décalage, min, max) par `nvmlDeviceGetClockOffsets`."""
        n = self.n
        info = self._structure_r555(param)
        fn = n._nvmlGetFunctionPointer("nvmlDeviceGetClockOffsets")
        n._nvmlCheckReturn(fn(self.h, ctypes.byref(info)))
        return int(info.clockOffsetMHz), int(info.minClockOffsetMHz), int(info.maxClockOffsetMHz)

    def _ecrire_r555(self, param: str, valeur: int) -> None:
        n = self.n
        info = self._structure_r555(param, valeur)
        fn = n._nvmlGetFunctionPointer("nvmlDeviceSetClockOffsets")
        n._nvmlCheckReturn(fn(self.h, ctypes.byref(info)))

    def _lire_decalage(self, param: str) -> tuple[int, int, int]:
        if self.voies.get(param) == R555:
            return self._lire_r555(param)
        lire, _, plage = ANCIENNES[param]
        mn, mx = getattr(self.n, plage)(self.h)
        return int(getattr(self.n, lire)(self.h)), int(mn), int(mx)

    def _ecrire_decalage(self, param: str, valeur: int) -> None:
        if self.voies.get(param) == R555:
            self._ecrire_r555(param, valeur)
        elif param == "decalage_gpu_mhz":
            self.n.nvmlDeviceSetGpcClkVfOffset(self.h, valeur)
        else:
            self.n.nvmlDeviceSetMemClkVfOffset(self.h, valeur)

    def _capacite_decalage(self, param: str) -> Capacite:
        """Choisit la famille de fonctions qui répond vraiment (lecture seule), R555+ d'abord."""
        motifs = []
        try:
            _, _, mx = self._lire_r555(param)
            self.voies[param] = R555
        except (self.n.NVMLError, AttributeError) as e:
            motifs.append(f"R555+ : {e}")
            absentes = [f for f in ANCIENNES[param] if not self._a(f)]
            if absentes:
                return Capacite(False, "fonctions de décalage absentes du pilote ou de la bibliothèque "
                                       f"({'; '.join(motifs)} ; ancienne : {', '.join(absentes)}) : option désactivée")
            self.voies[param] = ANCIENNE
            try:
                _, _, mx = self._lire_decalage(param)
            except self.n.NVMLError as e2:
                self.voies.pop(param, None)
                return Capacite(False, f"le pilote refuse de donner la plage ({'; '.join(motifs)} ; "
                                       f"ancienne : {e2})")
        if mx <= 0:
            return Capacite(False, "plage autorisée nulle (réglage verrouillé)")
        return Capacite(True)

    def capacites(self) -> Capacites:
        if self._capacites is not None:
            return self._capacites
        cap = Capacites(tension_lisible=False, plafond_relisible=False, temp_memoire_lisible=False,
                        temp_point_chaud_lisible=False)
        if self._tension is not None:
            try:
                v = float(self._tension())
                if not 300.0 <= v <= 1500.0:
                    raise ValueError(f"valeur impossible : {v} mV")
                cap.tension_lisible = True
                cap.parametres["tension"] = Capacite(True, "lue par NVAPI (lecture seule, non documentée)")
            except Exception as e:  # noqa: BLE001 - la tension est accessoire : jamais bloquante
                self._tension = None
                cap.parametres["tension"] = Capacite(False, f"NVAPI ne donne pas la tension ({e}) : « tension "
                                                            "non disponible » dans le rapport")
        for param in ANCIENNES:
            cap.parametres[param] = self._capacite_decalage(param)
        for param, fonctions in FONCTIONS_REQUISES.items():
            absentes = [f for f in fonctions if not self._a(f)]
            if absentes:
                cap.parametres[param] = Capacite(False, "fonction absente du pilote ou de la bibliothèque "
                                                        f"({', '.join(absentes)}) : option désactivée")
                continue
            cap.parametres[param] = Capacite(True)
        cap.parametres.setdefault("tension", Capacite(False, "NVML ne donne pas la tension : "
                                                             "« tension non disponible » dans le rapport"))
        self._capacites = cap
        return cap

    # ------------------------------------------------------------------ plages
    def plages(self) -> dict[str, Plage]:
        n, h = self.n, self.h
        cap = self.capacites()
        p: dict[str, Plage] = {}
        for param, pas in (("decalage_gpu_mhz", PAS_GPU_MHZ), ("decalage_vram_mhz", 1)):
            if cap.disponible(param):
                _, mn, mx = self._lire_decalage(param)
                p[param] = Plage(mn, mx, pas, 0)
            else:
                p[param] = Plage(0, 0, pas, 0)
        f_max = n.nvmlDeviceGetMaxClockInfo(h, n.NVML_CLOCK_GRAPHICS)
        p["plafond_gpu_mhz"] = Plage(300, f_max + max(0, p["decalage_gpu_mhz"].max), PAS_GPU_MHZ, 0)
        if cap.disponible("limite_puissance_w"):
            mn, mx = n.nvmlDeviceGetPowerManagementLimitConstraints(h)
            d = n.nvmlDeviceGetPowerManagementDefaultLimit(h)
            p["limite_puissance_w"] = Plage(mn // 1000, mx // 1000, 1, d // 1000)
        else:
            cur = n.nvmlDeviceGetPowerManagementLimit(h) // 1000
            p["limite_puissance_w"] = Plage(cur, cur, 1, cur)
        return p

    # ------------------------------------------------------------------ lecture
    def lire_reglage(self) -> Reglage:
        n, h = self.n, self.h
        cap = self.capacites()

        def decalage(param: str) -> int:
            return self._lire_decalage(param)[0] if cap.disponible(param) else 0

        return Reglage(
            decalage_gpu_mhz=decalage("decalage_gpu_mhz"),
            decalage_vram_mhz=decalage("decalage_vram_mhz"),
            plafond_gpu_mhz=self._plafond,  # non relisible : valeur écrite (vérifiée par la fréquence mesurée)
            limite_puissance_w=n.nvmlDeviceGetPowerManagementLimit(h) // 1000,
        )

    def capteurs(self, t: float) -> Echantillon:
        n, h = self.n, self.h
        try:
            raisons = n.nvmlDeviceGetCurrentClocksEventReasons(h)
            return Echantillon(
                t=t,
                temp_gpu=float(n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU)),
                puissance_w=n.nvmlDeviceGetPowerUsage(h) / 1000.0,
                freq_gpu=float(n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_GRAPHICS)),
                freq_vram=float(n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_MEM)),
                tension_mv=self._lire_tension(),  # NVAPI si disponible, sinon None (jamais estimée)
                charge_pct=float(n.nvmlDeviceGetUtilizationRates(h).gpu),
                bride_puissance=bool(raisons & 0x4),  # nvmlClocksEventReasonSwPowerCap
                bride_thermique=bool(raisons & (0x8 | 0x20)),  # HwSlowdown | SwThermalSlowdown
            )
        except self.n.NVMLError as e:
            raise CapteursMuets(str(e)) from e

    def _lire_tension(self) -> float | None:
        if self._tension is None:
            return None
        try:
            return float(self._tension())
        except Exception:  # noqa: BLE001 - une lecture ratée ne rend pas les autres capteurs muets
            return None

    # ------------------------------------------------------------------ écriture (réservée à la garde)
    def ecrire_reglage(self, jeton: object, reglage: Reglage) -> None:
        verifier_jeton(jeton)
        n, h = self.n, self.h
        actuel = self.lire_reglage()
        ordre = ("limite_puissance_w", "decalage_vram_mhz", "plafond_gpu_mhz", "decalage_gpu_mhz")
        for cle in ordre:
            v = reglage[cle]
            if v == actuel[cle]:
                continue
            try:
                if cle in ANCIENNES:
                    self._ecrire_decalage(cle, v)
                elif cle == "limite_puissance_w":
                    n.nvmlDeviceSetPowerManagementLimit(h, v * 1000)
                elif cle == "plafond_gpu_mhz":
                    if v == 0:
                        n.nvmlDeviceResetGpuLockedClocks(h)
                    else:
                        n.nvmlDeviceSetGpuLockedClocks(h, 0, v)
                    self._plafond = v
            except n.NVMLError as e:
                raise ErreurPilote(cle, f"NVML a refusé la valeur {v} (code {getattr(e, 'value', '?')})") from e
            except AttributeError as e:
                raise ErreurPilote(cle, f"fonction absente ({e})") from e

    def restaurer_origine(self, jeton: object, origine: Reglage) -> None:
        verifier_jeton(jeton)
        n, h = self.n, self.h
        erreurs = []
        # Chaque valeur est remise même si une autre échoue.
        for cle, appel in (
            ("plafond_gpu_mhz", lambda: n.nvmlDeviceResetGpuLockedClocks(h)),
            ("decalage_gpu_mhz", lambda: self._ecrire_decalage("decalage_gpu_mhz", origine["decalage_gpu_mhz"])),
            ("decalage_vram_mhz", lambda: self._ecrire_decalage("decalage_vram_mhz",
                                                                origine["decalage_vram_mhz"])),
            ("limite_puissance_w", lambda: n.nvmlDeviceSetPowerManagementLimit(
                h, origine["limite_puissance_w"] * 1000)),
        ):
            if cle != "plafond_gpu_mhz" and not self.capacites().disponible(cle):
                continue
            try:
                appel()
                if cle == "plafond_gpu_mhz":
                    self._plafond = 0
            except Exception as e:  # noqa: BLE001
                erreurs.append(f"{cle} : {e}")
        if erreurs:
            raise ErreurPilote("restauration", "; ".join(erreurs))
