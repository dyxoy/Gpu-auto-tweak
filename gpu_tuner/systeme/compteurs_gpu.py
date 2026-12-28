"""Autres applications qui utilisent la carte pendant un test (SPEC.md §9.3) : compteurs « GPU Engine ».

Règle : un processus (hors outils de test, Gpu-auto-tweak et composants de Windows qui affichent l'écran) qui utilise
un moteur de la carte à plus de 5 % pendant plus de 5 s d'affilée rend le test non concluant (il est refait).

Lecture : interface PDH de Windows (pdh.dll), compteur `\\GPU Engine(*)\\Utilization Percentage` ajouté par
`PdhAddEnglishCounterW` (nom anglais : marche aussi sur un Windows en français, où les noms affichés sont
traduits). Chaque instance s'appelle « pid_<numéro>_luid_…_phys_…_eng_…_engtype_<type> » (format de Windows,
le même que celui du Gestionnaire des tâches) : seul le numéro de processus est lu. Pour un processus, on
garde son moteur le plus chargé (comme la colonne « GPU » du Gestionnaire des tâches).

Un relevé par seconde, dans un fil à part, pendant toute la recherche. Le nom du processus vient de
`QueryFullProcessImageNameW`.

Limites connues : sur un PC à plusieurs cartes (iGPU activé), une application qui n'utilise que l'autre carte
compte aussi (le lien entre « luid » et la carte réglée n'est pas fait). À tester sur le PC : format réel des
instances, apparition des processus lancés après le début du relevé, valeurs pendant FurMark.
"""

from __future__ import annotations

import ctypes
import fnmatch
import os
import re
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import PureWindowsPath

SEUIL_PCT = 5.0
DUREE_MIN_S = 5.0
PERIODE_S = 1.0
GARDE_S = 3600.0  # relevés gardés une heure (une phase dure au plus quelques minutes)
COMPTEUR = r"\GPU Engine(*)\Utilization Percentage"
INSTANCE = re.compile(r"^pid_(\d+)_", re.IGNORECASE)
# Composants de Windows qui dessinent l'écran ou le pilote : toujours un peu de charge, jamais « une autre
# application ». Motifs de nom de processus sans « .exe », sans la casse.
COMPOSANTS_WINDOWS = ("dwm", "csrss", "system", "idle", "registry", "memory compression")


def par_processus(valeurs: Iterable[tuple[str, float]]) -> dict[int, float]:
    """(instance, %) → {numéro de processus : % du moteur le plus chargé}. Instances illisibles ignorées."""
    res: dict[int, float] = {}
    for nom, pct in valeurs:
        m = INSTANCE.match(nom)
        if m is None or pct != pct:  # NaN
            continue
        pid = int(m.group(1))
        res[pid] = max(res.get(pid, 0.0), float(pct))
    return res


@dataclass
class Releve:
    t: float
    usages: dict[int, float]


@dataclass
class SuiviGpu:
    """Relevés réguliers et règle des 5 % pendant 5 s. `lire` et `nom_processus` sont injectables (tests)."""

    lire: Callable[[], dict[int, float]]
    nom_processus: Callable[[int], str | None]
    maintenant: Callable[[], float] = time.monotonic
    exclus: tuple[str, ...] = ()
    releves: list[Releve] = field(default_factory=list)
    erreur: str = ""

    def relever(self) -> None:
        try:
            usages = self.lire()
        except Exception as e:  # noqa: BLE001 - un compteur muet ne doit jamais arrêter la recherche
            self.erreur = f"{type(e).__name__}: {e}"
            return
        t = self.maintenant()
        self.releves.append(Releve(t, usages))
        while self.releves and self.releves[0].t < t - GARDE_S:
            self.releves.pop(0)

    def _exclu(self, nom: str) -> bool:
        base = PureWindowsPath(nom).name.lower()
        if base.endswith(".exe"):
            base = base[:-4]
        return any(fnmatch.fnmatch(base, m) for m in (*COMPOSANTS_WINDOWS, *self.exclus))

    def consommateurs_depuis(self, t: float) -> list[str]:
        """Noms des processus qui ont utilisé la carte à plus de SEUIL_PCT pendant plus de DUREE_MIN_S d'affilée
        depuis `t` (hors exclus)."""
        releves = [r for r in self.releves if r.t >= t]
        debut: dict[int, float] = {}  # depuis quand chaque processus est au-dessus du seuil
        coupables: set[int] = set()
        for r in releves:
            for pid in list(debut):
                if r.usages.get(pid, 0.0) <= SEUIL_PCT:
                    del debut[pid]
            for pid, pct in r.usages.items():
                if pct > SEUIL_PCT:
                    debut.setdefault(pid, r.t)
                    if r.t - debut[pid] >= DUREE_MIN_S:
                        coupables.add(pid)
        noms: list[str] = []
        for pid in sorted(coupables):
            nom = self.nom_processus(pid)
            if nom is None or self._exclu(nom):
                continue  # processus disparu (nom illisible) ou attendu
            base = PureWindowsPath(nom).name
            if base not in noms:
                noms.append(base)
        return noms


class FilSuivi:
    """Fait tourner `SuiviGpu.relever` toutes les PERIODE_S secondes dans un fil à part."""

    def __init__(self, suivi: SuiviGpu, periode_s: float = PERIODE_S) -> None:
        self.suivi = suivi
        self.periode_s = periode_s
        self._arret = threading.Event()
        self._fil: threading.Thread | None = None

    def demarrer(self) -> None:
        if self._fil is not None and self._fil.is_alive():
            return
        self._arret.clear()
        self._fil = threading.Thread(target=self._boucle, name="gpu-tuner-compteurs-gpu", daemon=True)
        self._fil.start()

    def arreter(self) -> None:
        self._arret.set()
        if self._fil is not None:
            self._fil.join(timeout=5)
        self._fil = None

    def _boucle(self) -> None:
        while not self._arret.is_set():
            self.suivi.relever()
            self._arret.wait(self.periode_s)


# ---------------------------------------------------------------------------------------------- Windows (PDH)
PDH_FMT_DOUBLE = 0x00000200
PDH_MORE_DATA = 0x800007D2
PDH_CSTATUS_VALID_DATA = 0x0
PDH_CSTATUS_NEW_DATA = 0x1
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class _Valeur(ctypes.Union):
    _fields_ = [("longValue", ctypes.c_long), ("doubleValue", ctypes.c_double),
                ("largeValue", ctypes.c_longlong), ("AnsiStringValue", ctypes.c_char_p),
                ("WideStringValue", ctypes.c_wchar_p)]


class PDH_FMT_COUNTERVALUE(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    _fields_ = [("CStatus", ctypes.c_ulong), ("u", _Valeur)]


class PDH_FMT_COUNTERVALUE_ITEM_W(ctypes.Structure):  # noqa: N801
    _fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", PDH_FMT_COUNTERVALUE)]


class LecteurPdh:
    """Compteur `GPU Engine` par PDH. Le premier relevé sert de base (un pourcentage se calcule entre deux)."""

    def __init__(self, pdh: object = None) -> None:
        self.pdh = pdh if pdh is not None else ctypes.WinDLL("pdh")  # type: ignore[attr-defined]
        self.requete = ctypes.c_void_p()
        self.compteur = ctypes.c_void_p()
        self._verifier(self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.requete)), "PdhOpenQueryW")
        self._verifier(self.pdh.PdhAddEnglishCounterW(self.requete, COMPTEUR, None, ctypes.byref(self.compteur)),
                       "PdhAddEnglishCounterW")
        self.pdh.PdhCollectQueryData(self.requete)

    @staticmethod
    def _verifier(code: int, fonction: str) -> None:
        if code != 0:
            raise OSError(f"{fonction} : code 0x{code & 0xFFFFFFFF:08X}")

    def lire(self) -> dict[int, float]:
        self._verifier(self.pdh.PdhCollectQueryData(self.requete), "PdhCollectQueryData")
        taille, nombre = ctypes.c_ulong(0), ctypes.c_ulong(0)
        code = self.pdh.PdhGetFormattedCounterArrayW(self.compteur, PDH_FMT_DOUBLE, ctypes.byref(taille),
                                                     ctypes.byref(nombre), None)
        if code & 0xFFFFFFFF != PDH_MORE_DATA:
            return {}  # aucune instance (aucun processus sur la carte)
        tampon = ctypes.create_string_buffer(taille.value)
        self._verifier(self.pdh.PdhGetFormattedCounterArrayW(self.compteur, PDH_FMT_DOUBLE, ctypes.byref(taille),
                                                             ctypes.byref(nombre), tampon),
                       "PdhGetFormattedCounterArrayW")
        elements = ctypes.cast(tampon, ctypes.POINTER(PDH_FMT_COUNTERVALUE_ITEM_W))
        valeurs = []
        for i in range(nombre.value):
            e = elements[i]
            if e.FmtValue.CStatus in (PDH_CSTATUS_VALID_DATA, PDH_CSTATUS_NEW_DATA) and e.szName:
                valeurs.append((e.szName, e.FmtValue.u.doubleValue))
        return par_processus(valeurs)


def nom_processus_windows(pid: int, kernel32: object = None) -> str | None:
    """Chemin de l'exécutable d'un processus (None s'il a disparu ou est protégé)."""
    k = kernel32 if kernel32 is not None else ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    poignee = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not poignee:
        return None
    try:
        tampon = ctypes.create_unicode_buffer(1024)
        taille = ctypes.c_ulong(len(tampon))
        if not k.QueryFullProcessImageNameW(poignee, 0, tampon, ctypes.byref(taille)):
            return None
        return tampon.value or None
    finally:
        k.CloseHandle(poignee)


def nom_autre_processus(pid: int, kernel32: object = None) -> str | None:
    """Comme `nom_processus_windows`, sauf pour le programme qui fait la recherche : son nom peut être celui d'un autre
    logiciel qui contient Gpu-auto-tweak (opti.exe)."""
    return None if pid == os.getpid() else nom_processus_windows(pid, kernel32)
