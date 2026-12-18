"""Adaptateur NVIDIA par NVML.

Écrit pour une API au format de `nvidia-ml-py` (`import pynvml`). En partie A il est
testé avec l'imitation `simulation.nvml_simule`. Le branchement sur la vraie
bibliothèque est fait en partie B (« à tester sur le PC »).

Points de SPEC.md §2.2 appliqués ici :
- interrogation des fonctions disponibles au démarrage (aucun essai à l'aveugle) ;
- NVML ne relit pas le plafond de fréquence : il est déclaré « non relisible » ;
- NVML ne donne pas la tension : `tension_mv` reste None (jamais estimée ici).
"""

from __future__ import annotations

from typing import Any

from ..modeles import Capacite, Capacites, Echantillon, InfoGPU, Marque, Plage, Reglage, hacher_identifiant
from ..securite.garde import verifier_jeton
from .base import CapteursMuets, ErreurPilote, PiloteGPU

# Architectures (constantes NVML_DEVICE_ARCH_* de nvidia-ml-py 13.620.70).
ARCHITECTURES = {2: "Kepler", 3: "Maxwell", 4: "Pascal", 5: "Volta", 6: "Turing", 7: "Ampere",
                 8: "Ada Lovelace", 9: "Hopper", 10: "Blackwell"}
ARCH_MIN_PRISE_EN_CHARGE = 6  # Turing (SPEC.md §4)
PAS_GPU_MHZ = 15  # pas des horloges NVIDIA

FONCTIONS_REQUISES = {
    "decalage_gpu_mhz": ("nvmlDeviceGetGpcClkVfOffset", "nvmlDeviceSetGpcClkVfOffset",
                         "nvmlDeviceGetGpcClkMinMaxVfOffset"),
    "decalage_vram_mhz": ("nvmlDeviceGetMemClkVfOffset", "nvmlDeviceSetMemClkVfOffset",
                          "nvmlDeviceGetMemClkMinMaxVfOffset"),
    "plafond_gpu_mhz": ("nvmlDeviceSetGpuLockedClocks", "nvmlDeviceResetGpuLockedClocks"),
    "limite_puissance_w": ("nvmlDeviceGetPowerManagementLimit", "nvmlDeviceSetPowerManagementLimit",
                           "nvmlDeviceGetPowerManagementLimitConstraints",
                           "nvmlDeviceGetPowerManagementDefaultLimit"),
}


class PiloteNvml(PiloteGPU):
    marque = Marque.NVIDIA

    def __init__(self, nvml: Any, index: int = 0, portable: bool = False) -> None:
        self.n = nvml
        self.n.nvmlInit()
        self.h = self.n.nvmlDeviceGetHandleByIndex(index)
        self.portable = portable
        self._plafond = 0  # dernier plafond écrit (NVML ne sait pas le relire)
        self._capacites: Capacites | None = None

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
        # (même chose pour le sous-système). Format à revérifier sur le PC avec la vraie bibliothèque.
        sous = int(getattr(pci, "pciSubSystemId", 0) or 0)
        info = InfoGPU(
            marque=Marque.NVIDIA, nom=n.nvmlDeviceGetName(h),
            pci_id=f"10de:{(pci.pciDeviceId >> 16) & 0xFFFF:04x}",
            generation=ARCHITECTURES.get(arch, "inconnue"), pilote_version=self.version_pilote(),
            vram_mo=n.nvmlDeviceGetMemoryInfo(h).total // 2**20, portable=self.portable,
            sous_systeme=f"{sous & 0xFFFF:04x}:{(sous >> 16) & 0xFFFF:04x}" if sous else "",
            bios=self._texte("nvmlDeviceGetVbiosVersion"),
            identifiant_unique=hacher_identifiant(self._texte("nvmlDeviceGetUUID")),
        )
        if arch < ARCH_MIN_PRISE_EN_CHARGE:
            info.prise_en_charge = False
            info.raison = (f"Génération {info.generation} non prise en charge : gpu-tuner gère les GeForce "
                           "GTX 16 / RTX 20 (Turing) et plus récentes, encore suivies par les pilotes actuels.")
        elif not self.capacites().disponible("decalage_gpu_mhz"):
            info.prise_en_charge = False
            info.raison = ("Le pilote n'autorise aucun réglage de fréquence sur cette carte "
                           "(souvent un GPU de portable verrouillé par le fabricant). Rien ne sera modifié.")
        return info

    def version_pilote(self) -> str:
        return str(self.n.nvmlSystemGetDriverVersion())

    def capacites(self) -> Capacites:
        if self._capacites is not None:
            return self._capacites
        cap = Capacites(tension_lisible=False, plafond_relisible=False, temp_memoire_lisible=False,
                        temp_point_chaud_lisible=False)
        for param, fonctions in FONCTIONS_REQUISES.items():
            absentes = [f for f in fonctions if not self._a(f)]
            if absentes:
                cap.parametres[param] = Capacite(False, "fonction absente du pilote ou de la bibliothèque "
                                                        f"({', '.join(absentes)}) : option désactivée")
                continue
            cap.parametres[param] = Capacite(True)
        # Plages nulles = réglage verrouillé (portable).
        for param, fn in (("decalage_gpu_mhz", "nvmlDeviceGetGpcClkMinMaxVfOffset"),
                          ("decalage_vram_mhz", "nvmlDeviceGetMemClkMinMaxVfOffset")):
            if cap.disponible(param):
                try:
                    mn, mx = getattr(self.n, fn)(self.h)
                except self.n.NVMLError as e:
                    cap.parametres[param] = Capacite(False, f"le pilote refuse de donner la plage ({e})")
                    continue
                if mx <= 0:
                    cap.parametres[param] = Capacite(False, "plage autorisée nulle (réglage verrouillé)")
        cap.parametres.setdefault("tension", Capacite(False, "NVML ne donne pas la tension : "
                                                             "« tension non disponible » dans le rapport"))
        self._capacites = cap
        return cap

    # ------------------------------------------------------------------ plages
    def plages(self) -> dict[str, Plage]:
        n, h = self.n, self.h
        cap = self.capacites()
        p: dict[str, Plage] = {}
        if cap.disponible("decalage_gpu_mhz"):
            mn, mx = n.nvmlDeviceGetGpcClkMinMaxVfOffset(h)
            p["decalage_gpu_mhz"] = Plage(mn, mx, PAS_GPU_MHZ, 0)
        else:
            p["decalage_gpu_mhz"] = Plage(0, 0, PAS_GPU_MHZ, 0)
        if cap.disponible("decalage_vram_mhz"):
            mn, mx = n.nvmlDeviceGetMemClkMinMaxVfOffset(h)
            p["decalage_vram_mhz"] = Plage(mn, mx, 1, 0)
        else:
            p["decalage_vram_mhz"] = Plage(0, 0, 1, 0)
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
        return Reglage(
            decalage_gpu_mhz=n.nvmlDeviceGetGpcClkVfOffset(h) if cap.disponible("decalage_gpu_mhz") else 0,
            decalage_vram_mhz=n.nvmlDeviceGetMemClkVfOffset(h) if cap.disponible("decalage_vram_mhz") else 0,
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
                tension_mv=None,  # NVML ne la donne pas ; jamais estimée ici
                charge_pct=float(n.nvmlDeviceGetUtilizationRates(h).gpu),
                bride_puissance=bool(raisons & 0x4),  # nvmlClocksEventReasonSwPowerCap
                bride_thermique=bool(raisons & (0x8 | 0x20)),  # HwSlowdown | SwThermalSlowdown
            )
        except self.n.NVMLError as e:
            raise CapteursMuets(str(e)) from e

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
                if cle == "decalage_gpu_mhz":
                    n.nvmlDeviceSetGpcClkVfOffset(h, v)
                elif cle == "decalage_vram_mhz":
                    n.nvmlDeviceSetMemClkVfOffset(h, v)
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
            ("decalage_gpu_mhz", lambda: n.nvmlDeviceSetGpcClkVfOffset(h, origine["decalage_gpu_mhz"])),
            ("decalage_vram_mhz", lambda: n.nvmlDeviceSetMemClkVfOffset(h, origine["decalage_vram_mhz"])),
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
