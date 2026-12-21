"""Adaptateur AMD par ADLX (interface officielle d'AMD).

Écrit pour la liaison Python officielle `amd-adlx` 1.0.4 (`from adlx import ADLX`). Testé avec l'imitation
`simulation.adlx_simule`, dont les noms et les formes de retour viennent, depuis le 21/12/2026, du fichier de
description des types livré dans cette liaison (`adlx/ADLX.pyi`) : `GetManualGFXTuning2` et
`GetManualVRAMTuning2` (interfaces des RX 6000 et plus récentes), plages en dictionnaire
{"min_value", "max_value", "step"}, capteurs pouvant renvoyer None, codes ADLX_RESULT en énumération.
Jamais essayé sur une vraie Radeon : à tester sur le PC.

Sur RDNA2/RDNA3, fréquence max et tension sont absolues ; « Start from Navi4+ », ce sont
des décalages (en-tête IGPUManualGFXTuning.h). Le mode est déduit des valeurs par défaut
et des plages déclarées, jamais d'un nom de modèle.
"""

from __future__ import annotations

from typing import Any

from ..modeles import Capacite, Capacites, Echantillon, InfoGPU, Marque, Plage, Reglage, hacher_identifiant
from ..securite.garde import verifier_jeton
from .base import CapteursMuets, ErreurPilote, PiloteGPU


def _ok(res: Any) -> bool:
    """Vrai seulement si ADLX répond explicitement ADLX_OK (énumération) ou 0 (code brut).

    Une réponse absente ou d'une autre forme est un échec : jamais « succès par défaut ». La forme exacte
    renvoyée par la liaison Python officielle reste à confirmer sur le PC."""
    nom = getattr(res, "name", None)
    if nom is not None:
        return nom == "ADLX_OK"
    return type(res) is int and res == 0


def _plage(d: Any) -> tuple[int, int, int]:
    if isinstance(d, dict):
        return int(d["min_value"]), int(d["max_value"]), int(d.get("step", 1) or 1)
    return int(d[0]), int(d[1]), int(d[2]) if len(d) > 2 else 1


def _mesure(metriques: Any, nom: str) -> float | None:
    """Un capteur de IADLXGPUMetrics ; None s'il n'existe pas sur cette carte (méthode absente ou None)."""
    fn = getattr(metriques, nom, None)
    if fn is None:
        return None
    v = fn()
    return None if v is None else float(v)


class PiloteAdlx(PiloteGPU):
    marque = Marque.AMD

    def __init__(self, adlx: Any, index: int = 0) -> None:
        self.adlx = adlx
        self.aide = adlx.ADLXHelper()
        res = self.aide.Initialize()
        # ADLX_ALREADY_INITIALIZED : ADLX déjà ouvert dans ce processus (diagnostic de plusieurs cartes).
        if not _ok(res) and getattr(res, "name", None) != "ADLX_ALREADY_INITIALIZED":
            raise RuntimeError(f"ADLX n'a pas pu s'initialiser ({res})")
        self.sys = self.aide.GetSystemServices()
        self.gpu = self.sys.GetGPUs()[index]
        self.tuning = self.sys.GetGPUTuningServices()
        self.perf = self.sys.GetPerformanceMonitoringServices()
        self._capacites: Capacites | None = None

    # ------------------------------------------------------------------ identification
    def _gfx(self) -> Any:
        return self.tuning.GetManualGFXTuning2(self.gpu)

    def _vram(self) -> Any:
        return self.tuning.GetManualVRAMTuning2(self.gpu)

    def _puissance(self) -> Any:
        return self.tuning.GetManualPowerTuning(self.gpu)

    def en_decalages(self) -> bool:
        """Vrai pour RDNA4 : la valeur par défaut de la fréquence max est un décalage nul."""
        g = self._gfx()
        mn, _, _ = _plage(g.GetGPUMaxFrequencyRange())
        return g.GetGPUMaxFrequencyDefault() == 0 and mn < 0

    def version_pilote(self) -> str:
        return str(self.gpu.DriverVersion())

    def _facultatif(self, nom: str) -> Any:
        """Information d'identité facultative (méthode absente ou en erreur : None)."""
        try:
            return getattr(self.gpu, nom)()
        except Exception:  # noqa: BLE001
            return None

    def identifier(self) -> InfoGPU:
        cap = self.capacites()
        bios = self._facultatif("BIOSInfo")
        if isinstance(bios, dict):
            bios = bios.get("version", "")
        elif isinstance(bios, tuple | list) and len(bios) > 1:
            bios = bios[1]  # (partNumber, version, date) : forme à confirmer sur le PC
        vendeur, sous = self._facultatif("SubSystemVendorId"), self._facultatif("SubSystemId")
        info = InfoGPU(marque=Marque.AMD, nom=self.gpu.Name(), pci_id=f"1002:{self.gpu.DeviceId()}",
                       generation="?", pilote_version=self.version_pilote(), vram_mo=int(self.gpu.TotalVRAM()),
                       portable=not self.gpu.IsExternal(),
                       integree="INTEGRATED" in str(self._facultatif("Type") or "").upper(),
                       sous_systeme=f"{vendeur}:{sous}" if vendeur or sous else "",
                       bios=str(bios or ""), identifiant_unique=hacher_identifiant(self._facultatif("UniqueId")))
        if info.integree:
            info.prise_en_charge = False
            info.raison = "GPU intégré au processeur : Gpu-auto-tweak ne règle que les cartes graphiques dédiées."
            return info
        if not cap.disponible("freq_max_gpu"):
            info.prise_en_charge = False
            info.raison = ("Le pilote AMD n'autorise pas le réglage manuel de cette carte "
                           "(génération antérieure à RX 6000, ou GPU de portable verrouillé). Rien ne sera modifié.")
            return info
        info.generation = "RDNA4 (réglages en décalage)" if self.en_decalages() else "RDNA2/RDNA3 (valeurs absolues)"
        return info

    def capacites(self) -> Capacites:
        if self._capacites is not None:
            return self._capacites
        t, g = self.tuning, self.gpu
        cap = Capacites(tension_lisible=True, plafond_relisible=True, temp_memoire_lisible=True,
                        temp_point_chaud_lisible=True)

        def essayer(nom: str, fn: Any) -> bool:
            try:
                return bool(fn())
            except AttributeError:
                cap.parametres[nom] = Capacite(False, "fonction absente du pilote : option désactivée")
                return False

        gfx = essayer("freq_max_gpu", lambda: t.IsSupportedManualGFXTuning(g))
        for p in ("freq_max_gpu", "tension_gpu"):
            cap.parametres.setdefault(p, Capacite(gfx, "" if gfx else "réglage manuel non pris en charge"))
        if gfx:
            for p, f in (("freq_max_gpu", "SetGPUMaxFrequency"), ("tension_gpu", "SetGPUVoltage")):
                try:
                    getattr(self._gfx(), f)
                except AttributeError:
                    cap.parametres[p] = Capacite(False, f"fonction {f} absente : option désactivée")
        v = essayer("freq_max_vram", lambda: t.IsSupportedManualVRAMTuning(g))
        cap.parametres.setdefault("freq_max_vram", Capacite(v, "" if v else "réglage VRAM non pris en charge"))
        pw = essayer("limite_puissance_pct", lambda: t.IsSupportedManualPowerTuning(g))
        cap.parametres.setdefault("limite_puissance_pct",
                                  Capacite(pw, "" if pw else "réglage de puissance non pris en charge"))
        try:  # (min, max) dans la liste des capteurs pris en charge
            cap.limite_temp_memoire = int(self.perf.GetSupportedGPUMetrics(g).GetGPUMemoryTemperatureRange()[1])
        except Exception:  # noqa: BLE001
            cap.limite_temp_memoire = None
        self._capacites = cap
        return cap

    # ------------------------------------------------------------------ plages et lecture
    def plages(self) -> dict[str, Plage]:
        cap = self.capacites()
        p: dict[str, Plage] = {}
        g = self._gfx()
        if cap.disponible("freq_max_gpu"):
            mn, mx, pas = _plage(g.GetGPUMaxFrequencyRange())
            p["freq_max_gpu"] = Plage(mn, mx, pas, g.GetGPUMaxFrequencyDefault())
            mn, mx, pas = _plage(g.GetGPUVoltageRange())
            p["tension_gpu"] = Plage(mn, mx, pas, g.GetGPUVoltageDefault())
        else:
            p["freq_max_gpu"] = Plage(0, 0, 1, 0)
            p["tension_gpu"] = Plage(0, 0, 1, 0)
        if cap.disponible("freq_max_vram"):
            vr = self._vram()
            mn, mx, pas = _plage(vr.GetMaxVRAMFrequencyRange())
            p["freq_max_vram"] = Plage(mn, mx, pas, vr.GetMaxVRAMFrequencyDefault())
        else:
            cur = self._vram().GetMaxVRAMFrequency() if cap.disponible("freq_max_gpu") else 0
            p["freq_max_vram"] = Plage(cur, cur, 1, cur)
        if cap.disponible("limite_puissance_pct"):
            pw = self._puissance()
            mn, mx, pas = _plage(pw.GetPowerLimitRange())
            p["limite_puissance_pct"] = Plage(mn, mx, pas, pw.GetPowerLimitDefault())
        else:
            p["limite_puissance_pct"] = Plage(0, 0, 1, 0)
        return p

    def lire_reglage(self) -> Reglage:
        cap = self.capacites()
        if not cap.disponible("freq_max_gpu"):
            return Reglage(freq_max_gpu=0, tension_gpu=0, freq_max_vram=0, limite_puissance_pct=0)
        g = self._gfx()
        return Reglage(
            freq_max_gpu=int(g.GetGPUMaxFrequency()), tension_gpu=int(g.GetGPUVoltage()),
            freq_max_vram=int(self._vram().GetMaxVRAMFrequency()),
            limite_puissance_pct=int(self._puissance().GetPowerLimit()) if cap.disponible("limite_puissance_pct") else 0,
        )

    def capteurs(self, t: float) -> Echantillon:
        try:
            m = self.perf.GetCurrentGPUMetrics(self.gpu)
            # La liaison renvoie None pour un capteur absent (« int | None ») : None ici aussi, jamais 0.
            puissance = _mesure(m, "GPUTotalBoardPower")
            if puissance is None:
                puissance = _mesure(m, "GPUPower")  # puce seule, quand la carte entière n'est pas mesurée
            return Echantillon(
                t=t, temp_gpu=_mesure(m, "GPUTemperature"), puissance_w=puissance,
                freq_gpu=_mesure(m, "GPUClockSpeed"), freq_vram=_mesure(m, "GPUVRAMClockSpeed"),
                tension_mv=_mesure(m, "GPUVoltage"), temp_point_chaud=_mesure(m, "GPUHotspotTemperature"),
                temp_memoire=_mesure(m, "GPUMemoryTemperature"), charge_pct=_mesure(m, "GPUUsage"),
            )
        except Exception as e:  # noqa: BLE001
            raise CapteursMuets(str(e)) from e

    # ------------------------------------------------------------------ écriture (réservée à la garde)
    def ecrire_reglage(self, jeton: object, reglage: Reglage) -> None:
        verifier_jeton(jeton)
        actuel = self.lire_reglage()
        appels = (
            ("limite_puissance_pct", lambda v: self._puissance().SetPowerLimit(v)),
            ("freq_max_vram", lambda v: self._vram().SetMaxVRAMFrequency(v)),
            ("tension_gpu", lambda v: self._gfx().SetGPUVoltage(v)),
            ("freq_max_gpu", lambda v: self._gfx().SetGPUMaxFrequency(v)),
        )
        for cle, appel in appels:
            v = reglage[cle]
            if v == actuel[cle]:
                continue
            try:
                res = appel(v)
            except AttributeError as e:
                raise ErreurPilote(cle, f"fonction absente ({e})") from e
            if not _ok(res):
                raise ErreurPilote(cle, f"ADLX a refusé la valeur {v} ({getattr(res, 'name', res)})")

    def restaurer_origine(self, jeton: object, origine: Reglage) -> None:
        verifier_jeton(jeton)
        # Usine d'abord (couvre tout), puis les valeurs d'origine si elles différaient de l'usine.
        res = self.tuning.ResetToFactory(self.gpu)
        if not _ok(res):
            raise ErreurPilote("restauration", f"ResetToFactory a échoué ({res})")
        if self.lire_reglage() != origine:
            self.ecrire_reglage(jeton, origine)
