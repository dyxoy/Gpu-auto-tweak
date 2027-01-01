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

import contextlib
import ctypes
import weakref
from collections.abc import Callable
from typing import Any

from ..langue import tr, trt
from ..modeles import (
    Capacite,
    Capacites,
    Echantillon,
    InfoGPU,
    Marque,
    Plage,
    Reglage,
    Ventilateurs,
    hacher_identifiant,
)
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
VENTILATEURS_REQUISES = ("nvmlDeviceGetNumFans", "nvmlDeviceGetMinMaxFanSpeed", "nvmlDeviceSetFanSpeed_v2",
                         "nvmlDeviceSetDefaultFanSpeed_v2")
# Codes NVML (nvidia-ml-py 13.620.70) d'une carte qui ne répond pas EN CE MOMENT (pilote qui redémarre après un
# plantage, mise à jour en cours) : non initialisé, pilote non chargé, délai dépassé, interruption, carte perdue,
# remise à zéro nécessaire, système, versions différentes, occupé, pas prêt, carte introuvable, état invalide.
CODES_PASSAGERS = {1, 9, 10, 11, 15, 16, 17, 18, 19, 27, 28, 29}
CODE_INCONNU = 999
CODES_PAS_REGLABLE = {3, 4}  # « Not Supported », « Insufficient Permissions »
# Dans le nom d'une carte de portable. Sa limite de puissance est gérée par le fabricant du portable et bouge toute
# seule (Dynamic Boost) : elle n'est ni changée, ni comparée.
PORTABLES = ("laptop", "max-q")
R555 = "R555+ (ClockOffsets)"
ANCIENNE = "ancienne (VfOffset)"


_PILOTES: weakref.WeakSet[PiloteNvml] = weakref.WeakSet()  # ceux de ce programme (voir `PiloteNvml.rouvrir`)


class PiloteNvml(PiloteGPU):
    marque = Marque.NVIDIA

    def __init__(self, nvml: Any, index: int = 0, portable: bool = False,
                 tension: Callable[[], float] | None = None, points_chauds: Any = None) -> None:
        self.n = nvml
        self.index = index
        self._tension = tension  # lecture NVAPI (mV), facultative
        self._points_chauds = points_chauds  # `point_chaud.PointChaud`, facultatif
        self._lecture_point_chaud: Callable[[], float] | None = None
        self._ouvert = False
        self._connecter()
        self.portable = portable
        # Dernier plafond écrit par cette instance (NVML ne sait pas le relire). None : inconnu, un autre
        # processus (tâche de démarrage, ancienne fenêtre) a pu en poser un : la première écriture l'écrit toujours.
        self._plafond: int | None = None
        self._capacites: Capacites | None = None
        self.voies: dict[str, str] = {}  # paramètre de décalage -> R555 ou ANCIENNE
        self._puissance_ecrite = False  # la carte a déjà accepté une limite de puissance
        self._puissance_figee = 0  # W : limite d'origine d'une carte qui se laisse lire, mais pas régler

    def fermer(self) -> None:
        """Rend cette ouverture de NVML. La bibliothèque les compte : tant qu'il en reste une, « rouvrir » garde
        l'ancienne connexion, qui peut ne plus servir quand le pilote a redémarré ou a été mis à jour."""
        if not self._ouvert:
            return
        self._ouvert = False
        with contextlib.suppress(Exception):  # déjà fermée
            self.n.nvmlShutdown()

    def _connecter(self) -> None:
        self.n.nvmlInit()
        self._ouvert = True
        _PILOTES.add(self)
        try:
            self.h = self.n.nvmlDeviceGetHandleByIndex(self.index)
        except Exception:
            self.fermer()
            raise

    def rouvrir(self) -> None:
        """Une vraie réouverture demande que plus personne ne tienne NVML : les autres pilotes de ce programme (celui de la
        fenêtre) sont fermés aussi. Le leur se rouvre tout seul à sa prochaine lecture (`CarteReelle.avec_pilote`)."""
        for p in list(_PILOTES):
            if p.n is self.n:
                p.fermer()
        self._connecter()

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

    def _nom(self) -> str:
        nom = self.n.nvmlDeviceGetName(self.h)
        return nom.decode() if isinstance(nom, bytes) else str(nom)

    def _est_portable(self) -> bool:
        return self.portable or any(m in self._nom().lower() for m in PORTABLES)

    def identifier(self) -> InfoGPU:
        n, h = self.n, self.h
        arch = n.nvmlDeviceGetArchitecture(h) if self._a("nvmlDeviceGetArchitecture") else -1
        pci = n.nvmlDeviceGetPciInfo(h)
        # nvmlPciInfo_t : identifiant de l'appareil dans les 16 bits hauts, du fabricant dans les 16 bits bas
        # (vérifié sur la RTX 5070 : 0x2f0410de). Même disposition supposée pour le sous-système.
        sous = int(getattr(pci, "pciSubSystemId", 0) or 0)
        info = InfoGPU(
            marque=Marque.NVIDIA, nom=self._nom(),
            pci_id=f"10de:{(pci.pciDeviceId >> 16) & 0xFFFF:04x}",
            generation=ARCHITECTURES.get(arch, "?"), pilote_version=self.version_pilote(),
            vram_mo=n.nvmlDeviceGetMemoryInfo(h).total // 2**20, portable=self._est_portable(),
            sous_systeme=f"{sous & 0xFFFF:04x}:{(sous >> 16) & 0xFFFF:04x}" if sous else "",
            bios=self._texte("nvmlDeviceGetVbiosVersion"),
            identifiant_unique=hacher_identifiant(self._texte("nvmlDeviceGetUUID")),
        )
        if arch < ARCH_MIN_PRISE_EN_CHARGE:
            info.prise_en_charge = False
            info.raison = tr("Génération {generation} non prise en charge : Gpu-auto-tweak gère les GeForce GTX 16 / "
                             "RTX 20 (Turing) et plus récentes, encore suivies par les pilotes actuels.",
                             generation=info.generation)
        elif not self.capacites().disponible("decalage_gpu_mhz"):
            info.prise_en_charge = False
            info.raison = tr("Le pilote n'autorise aucun réglage de fréquence sur cette carte (souvent un GPU de "
                             "portable verrouillé par le fabricant).")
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

    def _passagere(self, e: Exception) -> bool:
        """« Ne répond pas en ce moment », à ne jamais confondre avec « cette carte ne sait pas faire » : le réglage
        serait sinon déclaré absent, donc ni remis à l'origine, ni signalé."""
        code = getattr(e, "value", None)
        if code == CODE_INCONNU:  # ambigu : la carte répond-elle à une lecture que toutes savent faire ?
            try:
                self.n.nvmlDeviceGetTemperature(self.h, self.n.NVML_TEMPERATURE_GPU)
            except self.n.NVMLError:
                return True
            return False
        return code in CODES_PASSAGERS

    def _capacite_decalage(self, param: str) -> Capacite:
        """Choisit la famille de fonctions qui répond vraiment (lecture seule), R555+ d'abord."""
        motifs = []
        try:
            _, _, mx = self._lire_r555(param)
            self.voies[param] = R555
        except (self.n.NVMLError, AttributeError) as e:
            if self._passagere(e):
                raise
            motifs.append(f"R555+ : {e}")
            absentes = [f for f in ANCIENNES[param] if not self._a(f)]
            if absentes:
                return Capacite(False, trt("fonctions absentes du pilote ou de la bibliothèque ({fonctions}) : "
                                           "option désactivée", fonctions="; ".join([*motifs, *absentes])))
            self.voies[param] = ANCIENNE
            try:
                _, _, mx = self._lire_decalage(param)
            except self.n.NVMLError as e2:
                self.voies.pop(param, None)
                if self._passagere(e2):
                    raise
                return Capacite(False, trt("le pilote refuse de donner la plage ({erreurs})",
                                           erreurs="; ".join([*motifs, f"VfOffset : {e2}"])))
        if mx <= 0:
            return Capacite(False, trt("plage autorisée nulle (réglage verrouillé)"))
        return Capacite(True)

    def capacites(self) -> Capacites:
        """Ce que la carte sait faire. Lève l'erreur NVML si elle ne répond pas : rien n'est alors retenu."""
        if self._capacites is not None:
            return self._capacites
        cap = Capacites(tension_lisible=False, plafond_relisible=False, temp_memoire_lisible=False,
                        temp_point_chaud_lisible=False)
        for param in ANCIENNES:
            cap.parametres[param] = self._capacite_decalage(param)
        for param, fonctions in FONCTIONS_REQUISES.items():
            absentes = [f for f in fonctions if not self._a(f)]
            if absentes:
                cap.parametres[param] = Capacite(False, trt(
                    "fonctions absentes du pilote ou de la bibliothèque ({fonctions}) : option désactivée",
                    fonctions=", ".join(absentes)))
                continue
            cap.parametres[param] = Capacite(True)
        if cap.disponible("limite_puissance_w"):
            cap.parametres["limite_puissance_w"] = self._capacite_puissance()
        if self._tension is not None:
            try:
                v = float(self._tension())
                if not 300.0 <= v <= 1500.0:
                    raise ValueError(f"valeur impossible : {v} mV")
                cap.tension_lisible = True
                cap.parametres["tension"] = Capacite(True, trt("lue par NVAPI (lecture seule, non documentée)"))
            except Exception as e:  # noqa: BLE001 - la tension est accessoire : jamais bloquante
                self._tension = None
                cap.parametres["tension"] = Capacite(False, trt("NVAPI ne donne pas la tension ({erreur})", erreur=e))
        cap.parametres.setdefault("tension", Capacite(False, trt("NVML ne donne pas la tension")))
        if self._points_chauds is not None:
            self._brancher_point_chaud(cap)
        self._capacites = cap
        return cap

    def _brancher_point_chaud(self, cap: Capacites) -> None:
        n, h = self.n, self.h
        pci = n.nvmlDeviceGetPciInfo(h)
        arch = n.nvmlDeviceGetArchitecture(h) if self._a("nvmlDeviceGetArchitecture") else -1
        self._lecture_point_chaud, cap.point_chaud_empeche = self._points_chauds.pour(
            arch, int(pci.bus), int(pci.device), n.nvmlDeviceGetCount())
        cap.temp_point_chaud_lisible = cap.point_chaud_indicatif = self._lecture_point_chaud is not None

    # ------------------------------------------------------------------ limite de puissance (mW)
    def _capacite_puissance(self) -> Capacite:
        """Beaucoup de portables ont les fonctions de puissance, mais la carte répond « Not Supported », parfois
        seulement quand on veut l'écrire (`_puissance_pas_reglable`)."""
        n, h = self.n, self.h
        if self._est_portable():
            return Capacite(False, trt("la limite de puissance d'un portable est gérée par son fabricant : elle n'est "
                                       "pas changée"))
        try:
            mn, mx = n.nvmlDeviceGetPowerManagementLimitConstraints(h)
            n.nvmlDeviceGetPowerManagementDefaultLimit(h)
            n.nvmlDeviceGetPowerManagementLimit(h)
        except n.NVMLError as e:
            if self._passagere(e):
                raise
            return Capacite(False, trt("la carte ne laisse pas régler sa limite de puissance ({erreur}) : elle reste "
                                       "celle du fabricant", erreur=e))
        if mx <= 0 or mn > mx:
            return Capacite(False, trt("limite de puissance illisible : elle reste celle du fabricant"))
        return Capacite(True)

    def _plage_puissance(self) -> Plage:
        """En watts entiers, toujours DANS la plage de la carte (minimum arrondi vers le haut)."""
        n, h = self.n, self.h
        if self.capacites().disponible("limite_puissance_w"):
            mn, mx = n.nvmlDeviceGetPowerManagementLimitConstraints(h)
            d = n.nvmlDeviceGetPowerManagementDefaultLimit(h) // 1000
            haut = mx // 1000
            return Plage(min(-(-mn // 1000), haut), haut, 1, d)
        cur = self._lire_puissance()
        return Plage(cur, cur, 1, cur)

    def _lire_puissance(self) -> int:
        """Limite actuelle en watts. Une carte qui ne la laisse pas régler : toujours la même valeur (0 si elle ne la
        donne pas, ou sur un portable), jamais écrite."""
        if not self.capacites().disponible("limite_puissance_w"):
            return self._puissance_figee
        return int(self.n.nvmlDeviceGetPowerManagementLimit(self.h) // 1000)

    def _ecrire_puissance(self, watts: int) -> None:
        """La valeur par défaut est remise au milliwatt près (187 W lus pour une limite d'usine de 187,5 W)."""
        n, h = self.n, self.h
        defaut = n.nvmlDeviceGetPowerManagementDefaultLimit(h)
        n.nvmlDeviceSetPowerManagementLimit(h, defaut if defaut // 1000 == watts else watts * 1000)
        self._puissance_ecrite = True

    def _puissance_pas_reglable(self, e: Exception, origine_w: int) -> bool:
        """La carte refuse sa limite de puissance d'origine, et elle n'en a jamais accepté d'autre : il n'y a rien à
        remettre. Elle est désormais tenue pour non réglable (sinon : fausse alerte à chaque retour à l'origine)."""
        if self._puissance_ecrite or getattr(e, "value", None) not in CODES_PAS_REGLABLE:
            return False
        self._puissance_figee = origine_w
        self.capacites().parametres["limite_puissance_w"] = Capacite(False, trt(
            "la carte ne laisse pas régler sa limite de puissance ({erreur}) : elle reste celle du fabricant", erreur=e))
        return True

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
        p["limite_puissance_w"] = self._plage_puissance()
        return p

    # ------------------------------------------------------------------ lecture
    def lire_reglage(self) -> Reglage:
        cap = self.capacites()

        def decalage(param: str) -> int:
            return self._lire_decalage(param)[0] if cap.disponible(param) else 0

        return Reglage(
            decalage_gpu_mhz=decalage("decalage_gpu_mhz"),
            decalage_vram_mhz=decalage("decalage_vram_mhz"),
            plafond_gpu_mhz=self._plafond or 0,  # non relisible : valeur écrite (vérifiée par la fréquence mesurée)
            limite_puissance_w=self._lire_puissance(),
        )

    def capteurs(self, t: float) -> Echantillon:
        n, h = self.n, self.h
        try:  # la température protège la carte : sans elle, les capteurs sont déclarés muets
            temperature = float(n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU))
        except n.NVMLError as e:
            raise CapteursMuets(str(e)) from e

        def lire(lecture: Callable[[], Any]) -> float | None:
            """Une mesure que cette carte ne donne pas (les watts d'un portable) ne rend pas les autres muettes."""
            try:
                return float(lecture())
            except (n.NVMLError, AttributeError):
                return None

        raisons = int(lire(self._raisons_bridage) or 0)
        return Echantillon(
            t=t, temp_gpu=temperature,
            puissance_w=lire(lambda: n.nvmlDeviceGetPowerUsage(h) / 1000.0),
            freq_gpu=lire(lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_GRAPHICS)),
            freq_vram=lire(lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_MEM)),
            tension_mv=self._facultative(self._tension),  # NVAPI si disponible, sinon None (jamais estimée)
            temp_point_chaud=self._facultative(self._lire_point_chaud if self._points_chauds is not None else None),
            charge_pct=lire(lambda: n.nvmlDeviceGetUtilizationRates(h).gpu),
            bride_puissance=bool(raisons & 0x4),  # nvmlClocksEventReasonSwPowerCap
            bride_thermique=bool(raisons & (0x8 | 0x20)),  # HwSlowdown | SwThermalSlowdown
        )

    def _raisons_bridage(self) -> int:
        """Nom R535+ d'abord, sinon l'ancien nom (mêmes bits) sur un pilote plus vieux."""
        try:
            return int(self.n.nvmlDeviceGetCurrentClocksEventReasons(self.h))
        except (self.n.NVMLError, AttributeError):
            return int(self.n.nvmlDeviceGetCurrentClocksThrottleReasons(self.h))

    def _lire_point_chaud(self) -> float:
        self.capacites()  # la méthode qui marche avec cette carte y est choisie, une seule fois
        if self._lecture_point_chaud is None:
            raise RuntimeError("point chaud non lu")
        return self._lecture_point_chaud()

    @staticmethod
    def _facultative(lecture: Callable[[], float] | None) -> float | None:
        if lecture is None:
            return None
        try:
            return float(lecture())
        except Exception:  # noqa: BLE001 - une lecture ratée ne rend pas les autres capteurs muets
            return None

    # ------------------------------------------------------------------ écriture (réservée à la garde)
    def ecrire_reglage(self, jeton: object, reglage: Reglage) -> None:
        verifier_jeton(jeton)
        n, h = self.n, self.h
        try:
            actuel = self.lire_reglage()
        except n.NVMLError as e:
            raise ErreurPilote(trt("lecture"), trt("la carte ne répond pas ({erreur})", erreur=e)) from e
        # Un grand décalage n'est sûr qu'avec son plafond. S'il baisse, il baisse AVANT que le plafond bouge ; s'il
        # monte, le plafond est posé avant : jamais, même un instant, l'ancien grand décalage sans son plafond.
        ordre = ("decalage_gpu_mhz", "plafond_gpu_mhz")
        if reglage["decalage_gpu_mhz"] >= actuel["decalage_gpu_mhz"]:
            ordre = ("plafond_gpu_mhz", "decalage_gpu_mhz")
        for cle in ("limite_puissance_w", "decalage_vram_mhz", *ordre):
            v = reglage[cle]
            if v == actuel[cle] and not (cle == "plafond_gpu_mhz" and self._plafond is None):
                continue
            try:
                if cle in ANCIENNES:
                    self._ecrire_decalage(cle, v)
                elif cle == "limite_puissance_w":
                    self._ecrire_puissance(v)
                elif cle == "plafond_gpu_mhz":
                    if v == 0:
                        self._enlever_plafond()
                    else:
                        n.nvmlDeviceSetGpuLockedClocks(h, 0, v)
                        self._plafond = v
            except n.NVMLError as e:
                raise ErreurPilote(cle, trt("NVML a refusé la valeur {valeur} (code {code})", valeur=v,
                                            code=getattr(e, "value", "?"))) from e
            except AttributeError as e:
                raise ErreurPilote(cle, trt("fonction absente ({erreur})", erreur=e)) from e

    def ecrire_puissance(self, jeton: object, valeur: int) -> None:
        verifier_jeton(jeton)
        try:
            self._ecrire_puissance(valeur)
        except (self.n.NVMLError, AttributeError) as e:
            raise ErreurPilote("limite_puissance_w", trt("NVML a refusé la valeur {valeur} (code {code})", valeur=valeur,
                                                         code=getattr(e, "value", "?"))) from e

    def _enlever_plafond(self) -> None:
        """Une carte qui ne sait pas plafonner sa fréquence n'a pas de plafond à enlever : pas une erreur."""
        try:
            self.n.nvmlDeviceResetGpuLockedClocks(self.h)
        except (self.n.NVMLError, AttributeError) as e:
            sans_objet = isinstance(e, AttributeError) or getattr(e, "value", None) == self.n.NVML_ERROR_NOT_SUPPORTED
            if self._plafond or not sans_objet:
                raise
        self._plafond = 0

    def restaurer_origine(self, jeton: object, origine: Reglage) -> None:
        verifier_jeton(jeton)
        erreurs = []
        # Chaque valeur est remise même si une autre échoue. Le décalage d'abord : sans son plafond, le grand
        # décalage d'un undervolting ferait monter la carte à une fréquence qu'elle ne tient pas.
        for cle, appel in (
            ("decalage_gpu_mhz", lambda: self._ecrire_decalage("decalage_gpu_mhz", origine["decalage_gpu_mhz"])),
            ("plafond_gpu_mhz", self._enlever_plafond),
            ("decalage_vram_mhz", lambda: self._ecrire_decalage("decalage_vram_mhz",
                                                                origine["decalage_vram_mhz"])),
            ("limite_puissance_w", lambda: self._ecrire_puissance(origine["limite_puissance_w"])),
        ):
            if cle != "plafond_gpu_mhz" and not self.capacites().disponible(cle):
                continue
            try:
                appel()
            except Exception as e:  # noqa: BLE001
                # Les décalages, eux, viennent d'être acceptés : ce n'est pas un manque de droits administrateur.
                if cle == "limite_puissance_w" and not erreurs and self._puissance_pas_reglable(e, origine[cle]):
                    continue
                erreurs.append(f"{cle} : {e}")
        if erreurs:
            raise ErreurPilote(trt("restauration"), "; ".join(erreurs))

    # ------------------------------------------------------------------ ventilateurs (SPEC.md §12 bis)
    # NVML impose une vitesse fixe, dans la plage de la carte (souvent 30 à 100 %) : elle n'a pas de courbe, et
    # prévient que c'est alors au logiciel de surveiller la température. L'arrêt complet n'existe qu'en automatique.
    def ventilateurs(self) -> Ventilateurs | None:
        """Lève l'erreur NVML si la carte ne répond pas en ce moment ; None : elle ne laisse pas régler les siens."""
        n, h = self.n, self.h
        if self._est_portable() or not all(self._a(f) for f in VENTILATEURS_REQUISES):
            return None  # portable : ventilateurs partagés avec le processeur, gérés par son fabricant
        try:
            nombre = int(n.nvmlDeviceGetNumFans(h))
            mini, maxi = (int(x) for x in n.nvmlDeviceGetMinMaxFanSpeed(h))
        except n.NVMLError as e:
            if self._passagere(e):
                raise
            return None
        if nombre < 1 or not 0 <= mini < maxi:
            return None

        def lire(nom: str, *arguments: int) -> int | None:
            try:
                return int(getattr(n, nom)(h, *arguments))
            except (n.NVMLError, AttributeError):
                return None

        def tous(nom: str) -> list[int]:
            return [v for i in range(nombre) if (v := lire(nom, i)) is not None]

        vitesses, demandees = tous("nvmlDeviceGetFanSpeed_v2"), tous("nvmlDeviceGetTargetFanSpeed")
        politiques = tous("nvmlDeviceGetFanControlPolicy_v2")
        return Ventilateurs(
            nombre, mini, min(maxi, 100), max(vitesses, default=None), lire("nvmlDeviceGetFanSpeedRPM"),
            # La plus lente : un seul ventilateur resté en arrière doit se voir.
            min(demandees, default=None),
            any(p == n.NVML_FAN_POLICY_MANUAL for p in politiques) if politiques else None)

    def ecrire_ventilateurs(self, jeton: object, vitesse: int) -> None:
        verifier_jeton(jeton)
        self._chaque_ventilateur(lambda i: self.n.nvmlDeviceSetFanSpeed_v2(self.h, i, vitesse))

    def ventilateurs_automatiques(self, jeton: object) -> None:
        verifier_jeton(jeton)
        self._chaque_ventilateur(lambda i: self.n.nvmlDeviceSetDefaultFanSpeed_v2(self.h, i))

    def _chaque_ventilateur(self, ecrire: Callable[[int], Any]) -> None:
        """Tous, même si l'un d'eux refuse : les autres ne doivent pas rester à une ancienne vitesse."""
        try:
            nombre = int(self.n.nvmlDeviceGetNumFans(self.h))
        except (self.n.NVMLError, AttributeError) as e:
            raise ErreurPilote(trt("ventilateurs"), str(e)) from e
        erreurs = []
        for i in range(nombre):
            try:
                ecrire(i)
            except (self.n.NVMLError, AttributeError) as e:
                erreurs.append(str(e))
        if erreurs:
            raise ErreurPilote(trt("ventilateurs"), "; ".join(erreurs))
