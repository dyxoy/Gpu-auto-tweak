"""Adaptateur AMD par ADLX (interface officielle d'AMD).

Écrit pour la liaison Python officielle `amd-adlx` 1.0.4 (`from adlx import ADLX`). Testé avec l'imitation
`simulation.adlx_simule`, dont les noms et les formes de retour viennent du fichier de description des types livré
dans cette liaison (`adlx/ADLX.pyi`) et, pour les ventilateurs, de son code source public (GPUOpen, `ADLXPybind/
bind_tuning.cpp`) : interfaces des RX 6000 et plus récentes, plages en dictionnaire {"min_value", "max_value",
"step"}, lectures renvoyant None quand elles échouent, codes ADLX_RESULT en énumération.
Jamais essayé sur une vraie Radeon : à tester sur le PC.

Sur RDNA2/RDNA3, fréquence max et tension sont absolues ; « Start from Navi4+ », ce sont
des décalages (en-tête IGPUManualGFXTuning.h). Le mode est déduit des valeurs par défaut
et des plages déclarées, jamais d'un nom de modèle.

Ventilateurs : le pilote AMD suit lui-même une courbe (température, vitesse) de quelques points. Contrairement à
NVIDIA, il ne faut donc aucun programme en arrière-plan. La remise d'usine d'ADLX efface AUSSI cette courbe :
`_usine` la repose.
"""

from __future__ import annotations

import contextlib
import gc
import re
from collections.abc import Callable
from typing import Any
from weakref import WeakKeyDictionary

from ..langue import tr, trt
from ..modeles import (
    Capacite,
    Capacites,
    Echantillon,
    InfoGPU,
    Marque,
    Plage,
    PointsVentilateurs,
    Reglage,
    Ventilateurs,
    hacher_identifiant,
)
from ..securite.garde import verifier_jeton
from .base import CapteursMuets, ErreurPilote, PiloteGPU

# Radeon de portable : RX 7900M, RX 7600M XT, RX 6800S… `IsExternal` ne le dit pas (une carte de bureau, dans le
# boîtier, y est « interne » elle aussi).
PORTABLE = re.compile(r"\bRX\s?\d{4}[MS]\b", re.IGNORECASE)
A_FOND_C = 100  # vitesse fixe des tests : à partir de là, 100 % quand même (le pilote s'en charge, même sans nous)


class ErreurAdlx(Exception):
    """ADLX ne répond pas : pilote AMD absent, ou en train de redémarrer."""


def _ok(res: Any) -> bool:
    """Vrai seulement si ADLX répond explicitement ADLX_OK (énumération) ou 0 (code brut).

    Une réponse absente ou d'une autre forme est un échec : jamais « succès par défaut »."""
    nom = getattr(res, "name", None)
    if nom is not None:
        return nom == "ADLX_OK"
    return type(res) is int and res == 0


def _nom(res: Any) -> str:
    return str(getattr(res, "name", res))


def _lu(valeur: Any, quoi: str) -> Any:
    """La liaison renvoie None quand une lecture échoue."""
    if valeur is None:
        raise ErreurAdlx(f"{quoi} : pas de réponse")
    return valeur


def _plage(d: Any, quoi: str = "plage") -> tuple[int, int, int]:
    """La liaison ne dit pas toujours qu'une plage n'a pas pu être lue (ses valeurs sont alors quelconques) : une plage
    impossible n'est jamais utilisée."""
    _lu(d, quoi)
    if isinstance(d, dict):
        mn, mx, pas = int(d["min_value"]), int(d["max_value"]), int(d.get("step", 1) or 1)
    else:
        mn, mx, pas = int(d[0]), int(d[1]), int(d[2]) if len(d) > 2 else 1
    if mn > mx or pas < 1 or max(abs(mn), abs(mx)) > 100_000:
        raise ErreurAdlx(f"{quoi} : valeurs impossibles ({mn} à {mx}, pas {pas})")
    return mn, mx, pas


def _mesure(metriques: Any, nom: str) -> float | None:
    """Un capteur de IADLXGPUMetrics ; None s'il n'existe pas sur cette carte (méthode absente ou None)."""
    fn = getattr(metriques, nom, None)
    if fn is None:
        return None
    v = fn()
    return None if v is None else float(v)


class _Connexion:
    """Une seule ouverture d'ADLX par processus (la bibliothèque n'en compte pas plusieurs), partagée par tous les
    pilotes. Rendue avec le dernier : la rouvrir après un redémarrage du pilote redevient alors possible."""

    ouvertes: WeakKeyDictionary[Any, _Connexion] = WeakKeyDictionary()

    def __init__(self, adlx: Any) -> None:
        self.aide = adlx.ADLXHelper()
        res = self.aide.Initialize()
        if not _ok(res) and _nom(res) != "ADLX_ALREADY_INITIALIZED":  # déjà ouvert par le diagnostic
            raise ErreurAdlx(f"ADLX n'a pas pu s'initialiser ({_nom(res)})")
        self.systeme = _lu(self.aide.GetSystemServices(), "ADLX")
        self.nombre = 0

    @classmethod
    def prendre(cls, adlx: Any) -> _Connexion:
        c = cls.ouvertes.get(adlx)
        if c is None:
            c = cls.ouvertes[adlx] = cls(adlx)
        c.nombre += 1
        return c

    @classmethod
    def rendre(cls, adlx: Any) -> None:
        c = cls.ouvertes.get(adlx)
        if c is None:
            return
        c.nombre -= 1
        if c.nombre <= 0:
            del cls.ouvertes[adlx]
            c.systeme = None
            gc.collect()  # un objet d'ADLX encore vivant après `Terminate` ferait planter le programme (AMD, conftest.py)
            with contextlib.suppress(Exception):
                c.aide.Terminate()


class PiloteAdlx(PiloteGPU):
    marque = Marque.AMD
    suit_une_courbe = True

    def __init__(self, adlx: Any, index: int = 0) -> None:
        self.adlx = adlx
        self.index = index
        self.sys = _Connexion.prendre(adlx).systeme
        self.gpu: Any = None
        self.tuning: Any = None
        self.perf: Any = None
        self._ouvert = True
        self._capacites: Capacites | None = None
        try:
            self._connecter()
        except Exception:
            self.fermer()
            raise

    def _connecter(self) -> None:
        gpu = self.sys.GetGPUs()[self.index]
        tuning = _lu(self.sys.GetGPUTuningServices(), "réglages")
        perf = _lu(self.sys.GetPerformanceMonitoringServices(), "capteurs")
        self.gpu, self.tuning, self.perf = gpu, tuning, perf

    def rouvrir(self) -> None:
        """La carte et ses services sont redemandés, sans fermer ADLX : un seul de ses objets encore tenu par la fenêtre
        ferait planter tout le programme (voir `_Connexion.rendre`). À tester sur le PC."""
        if self._ouvert:
            self._connecter()

    def fermer(self) -> None:
        if self._ouvert:
            self._ouvert = False
            self.gpu = self.tuning = self.perf = self.sys = None
            _Connexion.rendre(self.adlx)

    # ------------------------------------------------------------------ identification
    def _gfx(self) -> Any:
        return _lu(self.tuning.GetManualGFXTuning2(self.gpu), "réglage du GPU")

    def _vram(self) -> Any:
        return _lu(self.tuning.GetManualVRAMTuning2(self.gpu), "réglage de la mémoire")

    def _puissance(self) -> Any:
        return _lu(self.tuning.GetManualPowerTuning(self.gpu), "réglage de la puissance")

    def _ventilation(self) -> Any:
        return _lu(self.tuning.GetManualFanTuning(self.gpu), "ventilateurs")

    def en_decalages(self) -> bool:
        """Vrai pour RDNA4 : la valeur par défaut de la fréquence max est un décalage nul."""
        g = self._gfx()
        mn, _, _ = _plage(g.GetGPUMaxFrequencyRange())
        return g.GetGPUMaxFrequencyDefault() == 0 and mn < 0

    def version_pilote(self) -> str:
        return str(_lu(self.gpu.DriverVersion(), "version du pilote"))

    def _facultatif(self, nom: str) -> Any:
        """Information d'identité facultative (méthode absente ou en erreur : None)."""
        try:
            return getattr(self.gpu, nom)()
        except Exception:  # noqa: BLE001
            return None

    def _est_portable(self) -> bool:
        return PORTABLE.search(str(self.gpu.Name())) is not None

    def _est_integre(self) -> bool:
        return "INTEGRATED" in str(self._facultatif("Type") or "").upper()

    def identifier(self) -> InfoGPU:
        if not self._ouvert:
            raise ErreurAdlx("connexion fermée")
        cap = self.capacites()
        bios = self._facultatif("BIOSInfo")
        if isinstance(bios, dict):
            bios = bios.get("version", "")
        elif isinstance(bios, tuple | list) and len(bios) > 1:
            bios = bios[1]  # (partNumber, version, date)
        vendeur, sous = self._facultatif("SubSystemVendorId"), self._facultatif("SubSystemId")
        info = InfoGPU(marque=Marque.AMD, nom=str(_lu(self.gpu.Name(), "nom")), pci_id=f"1002:{_lu(self.gpu.DeviceId(), 'numéro')}",
                       generation="?", pilote_version=self.version_pilote(),
                       vram_mo=int(_lu(self.gpu.TotalVRAM(), "mémoire")), portable=self._est_portable(),
                       integree=self._est_integre(),
                       sous_systeme=f"{vendeur}:{sous}" if vendeur or sous else "",
                       bios=str(bios or ""), identifiant_unique=hacher_identifiant(self._facultatif("UniqueId")))
        _lu(self.gpu.Name(), "nom")  # muette au milieu de cette lecture : identité incomplète, à ne pas croire
        if info.integree:
            info.prise_en_charge = False
            info.raison = "GPU intégré au processeur : Gpu-auto-tweak ne règle que les cartes graphiques dédiées."
            return info
        if not cap.disponible("freq_max_gpu"):
            info.prise_en_charge = False
            info.raison = ("Le pilote AMD n'autorise pas le réglage manuel de cette carte "
                           "(génération antérieure à RX 6000, ou GPU de portable verrouillé). Rien ne sera modifié.")
            return info
        if self._gfx().GetGPUMaxFrequencyDefault() is None:  # interface arrivée après les premières versions d'ADLX
            info.prise_en_charge = False
            info.raison = ("Le pilote AMD est trop ancien : il ne donne pas les réglages d'usine de la carte. "
                           "Mettez-le à jour. Rien ne sera modifié.")
            return info
        info.generation = "RDNA4 (réglages en décalage)" if self.en_decalages() else "RDNA2/RDNA3 (valeurs absolues)"
        return info

    def capacites(self) -> Capacites:
        if self._capacites is None:
            cap = self._lire_capacites()
            if cap.limite_temp_memoire is None or not all(c.disponible for c in cap.parametres.values()):
                self._confirmer(cap, self._lire_capacites)
            self._capacites = cap
        return self._capacites

    def _confirmer(self, lu: Any, relire: Callable[[], Any]) -> None:
        """« Non pris en charge » et « ne répond pas en ce moment » se lisent pareil (non, ou rien) : la carte doit
        répondre, puis redire la même chose."""
        if not self._est_integre():  # jamais réglée, et la plupart de ses capteurs n'existent pas
            _lu(_mesure(_lu(self.perf.GetCurrentGPUMetrics(self.gpu), "capteurs"), "GPUTemperature"), "température")
        if relire() != lu:
            raise ErreurAdlx("le pilote AMD vient de redémarrer")

    def _lire_capacites(self) -> Capacites:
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
        interface = t.GetManualGFXTuning2(g) if gfx else None
        gfx = interface is not None  # None : carte d'avant les RX 6000 (réglage par états)
        for p in ("freq_max_gpu", "tension_gpu"):
            cap.parametres.setdefault(p, Capacite(gfx, "" if gfx else "réglage manuel non pris en charge"))
        if gfx:
            for p, f in (("freq_max_gpu", "SetGPUMaxFrequency"), ("tension_gpu", "SetGPUVoltage")):
                try:
                    getattr(interface, f)
                except AttributeError:
                    cap.parametres[p] = Capacite(False, f"fonction {f} absente : option désactivée")
        v = essayer("freq_max_vram", lambda: t.IsSupportedManualVRAMTuning(g) and t.GetManualVRAMTuning2(g) is not None)
        cap.parametres.setdefault("freq_max_vram", Capacite(v, "" if v else "réglage VRAM non pris en charge"))
        pw = essayer("limite_puissance_pct",
                     lambda: t.IsSupportedManualPowerTuning(g) and t.GetManualPowerTuning(g) is not None)
        cap.parametres.setdefault("limite_puissance_pct",
                                  Capacite(pw, "" if pw else "réglage de puissance non pris en charge"))
        try:  # (min, max) dans la liste des capteurs pris en charge ; (0, 0) : pas de capteur
            limite = int(self.perf.GetSupportedGPUMetrics(g).GetGPUMemoryTemperatureRange()[1])
            cap.limite_temp_memoire = limite if limite > 0 else None
        except Exception:  # noqa: BLE001
            cap.limite_temp_memoire = None
        return cap

    # ------------------------------------------------------------------ plages et lecture
    def plages(self) -> dict[str, Plage]:
        cap = self.capacites()
        p: dict[str, Plage] = {}

        def lue(quoi: str, plage: Any, defaut: Any) -> Plage:
            mn, mx, pas = _plage(plage, quoi)
            return Plage(mn, mx, pas, int(_lu(defaut, f"{quoi} (valeur d'usine)")))

        if cap.disponible("freq_max_gpu"):
            g = self._gfx()
            p["freq_max_gpu"] = lue("fréquence", g.GetGPUMaxFrequencyRange(), g.GetGPUMaxFrequencyDefault())
            p["tension_gpu"] = lue("tension", g.GetGPUVoltageRange(), g.GetGPUVoltageDefault())
        else:
            p["freq_max_gpu"] = Plage(0, 0, 1, 0)
            p["tension_gpu"] = Plage(0, 0, 1, 0)
        if cap.disponible("freq_max_vram"):
            vr = self._vram()
            p["freq_max_vram"] = lue("mémoire", vr.GetMaxVRAMFrequencyRange(), vr.GetMaxVRAMFrequencyDefault())
        else:
            cur = self._vram_actuelle()
            p["freq_max_vram"] = Plage(cur, cur, 1, cur)
        if cap.disponible("limite_puissance_pct"):
            pw = self._puissance()
            p["limite_puissance_pct"] = lue("puissance", pw.GetPowerLimitRange(), pw.GetPowerLimitDefault())
        else:
            p["limite_puissance_pct"] = Plage(0, 0, 1, 0)
        return p

    def _vram_actuelle(self) -> int:
        """0 : cette carte ne laisse ni lire ni régler sa mémoire."""
        interface = self.tuning.GetManualVRAMTuning2(self.gpu)
        if interface is None:
            return 0
        lu = interface.GetMaxVRAMFrequency()
        if lu is None and not self.capacites().disponible("freq_max_vram"):
            return 0
        return int(_lu(lu, "fréquence de la mémoire"))

    def lire_reglage(self) -> Reglage:
        cap = self.capacites()
        if not cap.disponible("freq_max_gpu"):
            return Reglage(freq_max_gpu=0, tension_gpu=0, freq_max_vram=0, limite_puissance_pct=0)
        g = self._gfx()
        return Reglage(
            freq_max_gpu=int(_lu(g.GetGPUMaxFrequency(), "fréquence")),
            tension_gpu=int(_lu(g.GetGPUVoltage(), "tension")), freq_max_vram=self._vram_actuelle(),
            limite_puissance_pct=int(_lu(self._puissance().GetPowerLimit(), "puissance"))
            if cap.disponible("limite_puissance_pct") else 0,
        )

    def capteurs(self, t: float) -> Echantillon:
        try:
            m = _lu(self.perf.GetCurrentGPUMetrics(self.gpu), "capteurs")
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
        try:
            self._ecrire(reglage)
        except _ReglageAutomatique:
            # Un réglage automatique du logiciel d'AMD est actif : ADLX demande de repasser d'abord aux réglages d'usine.
            self._usine()
            self._ecrire(reglage)

    def _ecrire(self, reglage: Reglage) -> None:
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
            if _nom(res) == "ADLX_RESET_NEEDED":
                raise _ReglageAutomatique(cle, f"ADLX a refusé la valeur {v} ({_nom(res)})")
            if not _ok(res):
                raise ErreurPilote(cle, f"ADLX a refusé la valeur {v} ({_nom(res)})")

    def ecrire_puissance(self, jeton: object, valeur: int) -> None:
        """Refusée si un réglage automatique d'AMD est actif : la remise d'usine demandée effacerait tout le réglage."""
        verifier_jeton(jeton)
        res = self._puissance().SetPowerLimit(valeur)
        if not _ok(res):
            raise ErreurPilote("limite_puissance_pct", f"ADLX a refusé la valeur {valeur} ({_nom(res)})")

    def restaurer_origine(self, jeton: object, origine: Reglage) -> None:
        verifier_jeton(jeton)
        # Usine d'abord (couvre tout), puis les valeurs d'origine si elles différaient de l'usine.
        self._usine()
        if self.lire_reglage() != origine:
            self.ecrire_reglage(jeton, origine)

    def _usine(self) -> None:
        """La remise d'usine d'ADLX efface tout, courbe des ventilateurs comprise : elle est reposée aussitôt."""
        courbe = None
        with contextlib.suppress(Exception):  # illisible : la carte s'occupera elle-même de ses ventilateurs
            if (lue := self.points_ventilateurs()) is not None and lue != self._points_usine():
                courbe = lue
        res = self.tuning.ResetToFactory(self.gpu)
        if not _ok(res):
            raise ErreurPilote("restauration", f"ResetToFactory a échoué ({_nom(res)})")
        if courbe is not None:
            with contextlib.suppress(Exception):
                self._ecrire_points(courbe)

    # ------------------------------------------------------------------ ventilateurs (SPEC.md §12 bis)
    @staticmethod
    def _points(liste: Any) -> tuple[tuple[int, int], ...] | None:
        """Une liste d'états d'ADLX. Formes « Raw » : None quand la lecture échoue (les autres planteraient)."""
        if liste is None:
            return None
        points = []
        for i in range(liste.Begin(), liste.End()):
            etat = liste.At(i)
            t, v = (None, None) if etat is None else (etat.GetTemperature(), etat.GetFanSpeed())
            if t is None or v is None:
                return None
            points.append((int(t), int(v)))
        return tuple(points) or None

    def _ventilateurs_reglables(self) -> bool:
        """Portable : ventilateurs partagés avec le processeur, gérés par son fabricant."""
        try:
            return not self._est_portable() and bool(self.tuning.IsSupportedManualFanTuning(self.gpu))
        except AttributeError:
            return False

    def _arret_a_froid(self, f: Any, usine: bool = False) -> bool | None:
        """Le mode 0 tour/minute. None : cette carte ne l'a pas."""
        if not f.IsSupportedZeroRPM():
            return None
        lu = f.GetDefaultZeroRPMState() if usine else f.GetZeroRPMState()
        return None if lu is None else bool(lu)

    def points_ventilateurs(self) -> PointsVentilateurs | None:
        f = self._ventilation()
        points = self._points(f.GetFanTuningStatesRaw())
        return None if points is None else PointsVentilateurs(points, self._arret_a_froid(f))

    def _points_usine(self) -> PointsVentilateurs | None:
        if (f := self.tuning.GetManualFanTuning(self.gpu)) is None:
            return None
        points = self._points(f.GetDefaultFanTuningStatesRaw())
        return None if points is None else PointsVentilateurs(points, self._arret_a_froid(f, usine=True))

    def limites_ventilateurs(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """((vitesse min, max), (température min, max)) des points de la courbe."""
        d = _lu(self._ventilation().GetFanTuningRanges(), "ventilateurs")
        return _plage(d["speed_range"], "vitesses")[:2], _plage(d["temperature_range"], "températures")[:2]

    def _usine_connue(self) -> PointsVentilateurs | None:
        """None : ventilateurs non réglables, ou courbe d'usine inconnue. On ne saurait pas la remettre : on n'y touche
        pas."""
        usine = self._points_usine() if self._ventilateurs_reglables() else None
        return None if usine is None or len(usine.points) < 2 else usine

    def ventilateurs(self) -> Ventilateurs | None:
        """Lève `ErreurAdlx` si la carte ne répond pas en ce moment ; None : elle ne laisse pas régler les siens."""
        usine = self._usine_connue()
        if usine is None:
            self._confirmer(None, self._usine_connue)
            return None
        actuels = _lu(self.points_ventilateurs(), "courbe des ventilateurs")
        (mini, maxi), _ = self.limites_ventilateurs()
        m = _lu(self.perf.GetCurrentGPUMetrics(self.gpu), "capteurs")
        vitesse, tours = _mesure(m, "GPUFanDuty"), _mesure(m, "GPUFanSpeed")
        # 1 au moins : « 0 % » n'est jamais écrit, l'arrêt complet a son propre réglage (mode 0 tour/minute).
        return Ventilateurs(1, max(1, mini), min(maxi, 100), None if vitesse is None else round(vitesse),
                            None if tours is None else round(tours), None, actuels != usine)

    def ecrire_ventilateurs(self, jeton: object, vitesse: int) -> None:
        """Vitesse fixe des tests : une courbe plate, qui remonte tout de même à 100 % si la carte devient très
        chaude. Elle reste donc sans danger si Gpu-auto-tweak disparaît."""
        verifier_jeton(jeton)
        _, (mini, maxi) = self.limites_ventilateurs()
        n = len(_lu(self.points_ventilateurs(), "courbe des ventilateurs").points)
        haut = min(A_FOND_C, maxi)
        bas = max(mini, haut - 5 * (n - 1))
        temperatures = [bas + round(i * (haut - bas) / (n - 1)) for i in range(n)]
        self._ecrire_points(PointsVentilateurs(tuple((t, vitesse) for t in temperatures[:-1]) + ((haut, 100),), False))

    def ecrire_courbe(self, jeton: object, courbe: PointsVentilateurs) -> None:
        verifier_jeton(jeton)
        self._ecrire_points(courbe)

    def ventilateurs_automatiques(self, jeton: object) -> None:
        verifier_jeton(jeton)
        self._ecrire_points(_lu(self._points_usine(), "courbe d'usine des ventilateurs"))

    def _ecrire_points(self, courbe: PointsVentilateurs) -> None:
        quoi = trt("ventilateurs")
        f = self._ventilation()
        if courbe.arret is not None and self._arret_a_froid(f) != courbe.arret:
            self._accepte(f.SetZeroRPMState(int(courbe.arret)), quoi)
        if self._points(f.GetFanTuningStatesRaw()) == courbe.points:
            return
        liste = _lu(f.GetFanTuningStatesRaw(), quoi)
        etats = [_lu(liste.At(i), quoi) for i in range(liste.Begin(), liste.End())]  # leur nombre est fixé par la carte
        if len(etats) != len(courbe.points):
            raise ErreurPilote(quoi, f"{len(etats)} points attendus, {len(courbe.points)} donnés")
        for etat, (t, v) in zip(etats, courbe.points, strict=True):
            self._accepte(etat.SetTemperature(t), quoi)
            self._accepte(etat.SetFanSpeed(v), quoi)
        if (faux := f.IsValidFanTuningStates(etats)) != -1:
            raise ErreurPilote(quoi, f"courbe refusée par ADLX (point {faux})")
        self._accepte(f.SetFanTuningStates(etats), quoi)

    @staticmethod
    def _accepte(res: Any, quoi: str) -> None:
        if _nom(res) == "ADLX_RESET_NEEDED":  # une remise d'usine effacerait aussi l'overclocking : à l'utilisateur
            raise ErreurPilote(quoi, tr("un réglage automatique est actif dans le logiciel d'AMD : désactivez-le, puis "
                                        "recommencez"))
        if not _ok(res):
            raise ErreurPilote(quoi, f"ADLX a refusé ({_nom(res)})")


class _ReglageAutomatique(ErreurPilote):
    """ADLX_RESET_NEEDED : overclocking automatique ou préréglage choisi dans le logiciel d'AMD."""
