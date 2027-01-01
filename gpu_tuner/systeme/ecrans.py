"""Écrans branchés au PC, et celui où montrer les fenêtres des tests (SPEC.md §15 bis).

Lecture seule : fonctions publiques de Windows (user32 : EnumDisplayMonitors, GetMonitorInfo, EnumDisplayDevices, et
QueryDisplayConfig pour le nom de l'écran, celui des Paramètres de Windows). Les positions sont en
vrais pixels, comme dans `outils/fenetres.py`. Ailleurs que sous Windows, ou en cas d'erreur : aucun écran, et Windows
place les fenêtres comme avant. Avec plusieurs vrais écrans : à tester sur le PC.
"""

from __future__ import annotations

import contextlib
import ctypes
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import options

CLE = "ecran_tests"
Zone = tuple[int, int, int, int]  # gauche, haut, droite, bas
FONCTION: Any = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)  # CFUNCTYPE : hors de Windows
PRINCIPAL = 1  # MONITORINFOF_PRIMARY
IDENTIFIANT_STABLE = 1  # EDD_GET_DEVICE_INTERFACE_NAME
CHEMINS_ACTIFS = 2  # QDC_ONLY_ACTIVE_PATHS
NOM_DE_L_ECRAN = 2  # DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME
TROP_PETIT = 122  # ERROR_INSUFFICIENT_BUFFER : un écran vient d'être branché
VRAIS_PIXELS = -4  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2


class RECT(ctypes.Structure):
    _fields_ = [("gauche", ctypes.c_int32), ("haut", ctypes.c_int32), ("droite", ctypes.c_int32),
                ("bas", ctypes.c_int32)]

    def zone(self) -> Zone:
        return self.gauche, self.haut, self.droite, self.bas


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", ctypes.c_uint32),
                ("szDevice", ctypes.c_wchar * 32)]


class DISPLAY_DEVICEW(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    _fields_ = [("cb", ctypes.c_uint32), ("DeviceName", ctypes.c_wchar * 32), ("DeviceString", ctypes.c_wchar * 128),
                ("StateFlags", ctypes.c_uint32), ("DeviceID", ctypes.c_wchar * 128),
                ("DeviceKey", ctypes.c_wchar * 128)]


class LUID(ctypes.Structure):
    _fields_ = [("bas", ctypes.c_uint32), ("haut", ctypes.c_int32)]


class DISPLAYCONFIG_PATH_INFO(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    """Une carte graphique reliée à un écran. Seul l'écran (« target ») est lu."""

    _fields_ = [("source", ctypes.c_uint32 * 5), ("carte", LUID), ("ecran", ctypes.c_uint32),
                ("suite", ctypes.c_uint32 * 9), ("flags", ctypes.c_uint32)]


class DISPLAYCONFIG_MODE_INFO(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    _fields_ = [("contenu", ctypes.c_uint64 * 8)]  # demandé par Windows, jamais lu


class DISPLAYCONFIG_TARGET_DEVICE_NAME(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    _fields_ = [("type", ctypes.c_uint32), ("size", ctypes.c_uint32), ("carte", LUID), ("ecran", ctypes.c_uint32),
                ("flags", ctypes.c_uint32), ("prise", ctypes.c_uint32), ("fabricant", ctypes.c_uint16),
                ("produit", ctypes.c_uint16), ("numero_prise", ctypes.c_uint32), ("nom", ctypes.c_wchar * 64),
                ("chemin", ctypes.c_wchar * 128)]


@dataclass(frozen=True)
class Ecran:
    id: str  # le même après un redémarrage, tant que l'écran reste sur la même prise
    zone: Zone
    utile: Zone  # sans la barre des tâches
    principal: bool = False
    puce: str = ""  # la carte ou la puce graphique où il est branché, nommée par Windows
    nom: str = ""  # comme dans les Paramètres de Windows (« LG ULTRAGEAR ») ; deux écrans identiques ont le même


@contextlib.contextmanager
def vrais_pixels(user32: Any) -> Iterator[None]:
    """Sans cela, un programme sans fenêtre (reprise automatique) reçoit des positions réduites par l'agrandissement de
    l'écran. Vieux Windows : sans effet."""
    avant = None
    with contextlib.suppress(AttributeError, OSError):
        changer = user32.SetThreadDpiAwarenessContext
        changer.restype, changer.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        avant = changer(VRAIS_PIXELS)
    try:
        yield
    finally:
        if avant:
            user32.SetThreadDpiAwarenessContext(avant)


def _peripherique(user32: Any, nom: str | None, rang: int, drapeaux: int = 0) -> Any:
    d = DISPLAY_DEVICEW()
    d.cb = ctypes.sizeof(d)
    return d if user32.EnumDisplayDevicesW(nom, rang, ctypes.byref(d), drapeaux) else None


def _noms(u: Any) -> dict[str, str]:
    """Le nom de chaque écran allumé, par identifiant (en minuscules). Vide si Windows ne répond pas."""
    try:
        for _ in range(3):
            chemins_n, modes_n = ctypes.c_uint32(), ctypes.c_uint32()
            if u.GetDisplayConfigBufferSizes(CHEMINS_ACTIFS, ctypes.byref(chemins_n), ctypes.byref(modes_n)):
                return {}
            chemins = (DISPLAYCONFIG_PATH_INFO * chemins_n.value)()
            modes = (DISPLAYCONFIG_MODE_INFO * modes_n.value)()
            code = u.QueryDisplayConfig(CHEMINS_ACTIFS, ctypes.byref(chemins_n), chemins, ctypes.byref(modes_n), modes, None)
            if code != TROP_PETIT:
                break
        if code:
            return {}
        noms = {}
        for chemin in chemins[:chemins_n.value]:
            n = DISPLAYCONFIG_TARGET_DEVICE_NAME(NOM_DE_L_ECRAN, ctypes.sizeof(DISPLAYCONFIG_TARGET_DEVICE_NAME), chemin.carte,
                                                 chemin.ecran)
            if not u.DisplayConfigGetDeviceInfo(ctypes.byref(n)):
                noms[n.chemin.lower()] = n.nom.strip()
        return noms
    except (AttributeError, OSError):
        return {}


def lire(user32: Any = None) -> list[Ecran]:
    """Les écrans allumés, le principal d'abord, puis de gauche à droite."""
    try:
        u = user32 if user32 is not None else ctypes.WinDLL("user32")  # type: ignore[attr-defined]
        with vrais_pixels(u):
            return _lire(u)
    except (AttributeError, OSError):
        return []


def _lire(u: Any) -> list[Ecran]:
    p = ctypes.c_void_p
    trouves: list[int] = []

    def noter(ecran: int, _contexte: Any, _zone: Any, _donnee: Any) -> int:
        trouves.append(ecran)
        return 1

    rappel = FONCTION(ctypes.c_int32, p, p, p, p)
    u.EnumDisplayMonitors.argtypes = [p, p, rappel, p]
    u.GetMonitorInfoW.argtypes = [p, p]
    u.EnumDisplayDevicesW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, p, ctypes.c_uint32]
    u.EnumDisplayMonitors(None, None, rappel(noter), None)
    puces: dict[str, str] = {}
    while (d := _peripherique(u, None, len(puces))) is not None and d.DeviceName not in puces:
        puces[d.DeviceName] = d.DeviceString
    noms = _noms(u)
    ecrans = []
    for ecran in trouves:
        i = MONITORINFOEXW()
        i.cbSize = ctypes.sizeof(i)
        if not u.GetMonitorInfoW(ecran, ctypes.byref(i)):
            continue
        d = _peripherique(u, i.szDevice, 0, IDENTIFIANT_STABLE)
        identifiant, general = (d.DeviceID, d.DeviceString) if d is not None else ("", "")
        # Écran d'un portable, souvent sans nom à lui : le nom général de Windows (« Écran Plug-and-Play générique »).
        ecrans.append(Ecran(identifiant or i.szDevice, i.rcMonitor.zone(), i.rcWork.zone(), bool(i.dwFlags & PRINCIPAL),
                            puces.get(i.szDevice, ""), noms.get(identifiant.lower()) or general.strip()))
    return sorted(ecrans, key=lambda e: (not e.principal, e.zone))


def voulu(dossier: Path) -> str:
    """L'écran choisi dans l'onglet « Options ». Vide : Windows choisit, comme avant."""
    return options.lire_texte(dossier, CLE)


def garder(dossier: Path, identifiant: str) -> None:
    options.garder(dossier, **{CLE: identifiant})


def choisi(dossier: Path, lire: Callable[[], list[Ecran]] = lire) -> Ecran | None:
    """L'écran choisi, s'il est branché en ce moment. None : Windows place les fenêtres."""
    identifiant = voulu(dossier)
    return next((e for e in lire() if e.id == identifiant), None) if identifiant else None
