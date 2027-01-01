"""Point le plus chaud de la puce (« hot spot ») des cartes NVIDIA : LECTURE SEULE (SPEC.md §10.4).

- RTX 20, 30 et 40 : fonction privée de NVAPI, comme LibreHardwareMonitor (identifiant et structure de son code).
- RTX 50 : NVIDIA ne le donne plus. Il reste lisible dans la puce elle-même, ce qui demande un pilote Windows : PawnIO,
  posé pendant la recherche seulement (`systeme/pawnio.py`). Le module `donnees/pawnio/Nvidia.bin`, signé par l'auteur de
  PawnIO, ne sait que lire des températures : 6 sondes, la plus chaude est le point chaud (comme LibreHardwareMonitor).
- AMD : donné par ADLX (`amd_adlx.py`), rien à faire ici.

NVIDIA ne publie ni cette mesure ni sa limite : elle sert à prévenir, jamais à arrêter un test
(`Capacites.point_chaud_indicatif`). Aucune écriture. Jamais essayé sur une vraie carte : à tester sur le PC.
"""

from __future__ import annotations

import ctypes
import os
import struct
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

MODULE = Path(__file__).resolve().parents[2] / "donnees" / "pawnio" / "Nvidia.bin"
TURING, ADA, BLACKWELL = 6, 8, 10  # architectures données par NVML

# Ce qui empêche la lecture (`Capacites.point_chaud_empeche`) ; « » : lu.
PAWNIO_ABSENT = "pawnio_absent"
ILLISIBLE = "illisible"

APPAREIL = r"\\?\GLOBALROOT\Device\PawnIO"
CHARGER, EXECUTER = 41394 << 16 | 0x821 << 2, 41394 << 16 | 0x841 << 2
LIRE_TEMPERATURES = b"ioctl_read_thermal_registers"
SONDES = 6
VALIDE = 1 << 30
MUTEX_PCI = "Global\\Access_PCI"  # partagé par les logiciels de surveillance : un seul à la fois
ATTENTE_MS = 20

CAPTEURS = 0x65FE3AAD  # structure de 168 octets, version 2 ; températures en 1/256 °C à partir de l'octet 40
TAILLE_CAPTEURS = 168


class PawnioAbsent(RuntimeError):
    pass


def plausible(t: float) -> bool:
    return 0 < t <= 150


def _windows() -> Any:
    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    u32, ptr = ctypes.c_uint32, ctypes.c_void_p
    for nom, retour, types in (
            ("CreateFileW", ptr, (ctypes.c_wchar_p, u32, u32, ptr, u32, u32, ptr)),
            ("DeviceIoControl", ctypes.c_int, (ptr, u32, ptr, u32, ptr, u32, ptr, ptr)),
            ("OpenMutexW", ptr, (u32, ctypes.c_int, ctypes.c_wchar_p)),
            ("CreateMutexW", ptr, (ptr, ctypes.c_int, ctypes.c_wchar_p)),
            ("WaitForSingleObject", u32, (ptr, u32)), ("ReleaseMutex", ctypes.c_int, (ptr,)),
            ("CloseHandle", ctypes.c_int, (ptr,))):
        f = getattr(k, nom)
        f.restype, f.argtypes = retour, types
    return k


class LecteurPawnio:
    """Ouvre PawnIO et y charge le module. Lève `PawnioAbsent` s'il n'est pas installé, RuntimeError s'il refuse."""

    def __init__(self, k: Any = None, module: bytes | None = None) -> None:
        self.k = k if k is not None else _windows()
        invalide = ctypes.c_void_p(-1).value
        # Lecture et écriture : c'est l'échange avec le pilote PawnIO ; rien n'est écrit dans la carte.
        h = self.k.CreateFileW(APPAREIL, 0xC0000000, 0x3, None, 3, 0x80, None)
        if h in (None, 0, invalide):
            raise PawnioAbsent
        self.h = h
        binaire = module if module is not None else MODULE.read_bytes()
        entree = ctypes.create_string_buffer(binaire, len(binaire))
        recu = ctypes.c_uint32()
        if not self.k.DeviceIoControl(self.h, CHARGER, entree, len(binaire), None, 0, ctypes.byref(recu), None):
            self.fermer()
            raise RuntimeError("module refusé")

    def fermer(self) -> None:
        h, self.h = self.h, None
        if h is not None:
            self.k.CloseHandle(h)

    def sondes(self, bus: int, appareil: int) -> list[float]:
        """Les températures valables des 6 sondes. RuntimeError : la carte n'a pas répondu (ou un autre logiciel lit)."""
        mutex = self.k.OpenMutexW(0x00100001, 0, MUTEX_PCI) or self.k.CreateMutexW(None, 0, MUTEX_PCI)
        if not mutex:
            raise RuntimeError("accès partagé impossible")
        try:
            if self.k.WaitForSingleObject(mutex, ATTENTE_MS) not in (0, 0x80):  # 0x80 : laissé par un programme mort
                raise RuntimeError("occupé par un autre logiciel")
            try:
                brut = struct.pack("<32s3q", LIRE_TEMPERATURES, bus, appareil, 0)
                entree = ctypes.create_string_buffer(brut, len(brut))
                sortie = (ctypes.c_uint64 * SONDES)()
                recu = ctypes.c_uint32()
                ok = self.k.DeviceIoControl(self.h, EXECUTER, entree, len(brut), sortie, ctypes.sizeof(sortie),
                                            ctypes.byref(recu), None)
            finally:
                self.k.ReleaseMutex(mutex)
        finally:
            self.k.CloseHandle(mutex)
        if not ok or recu.value != ctypes.sizeof(sortie):
            raise RuntimeError("lecture refusée")
        return [t for v in sortie if v & VALIDE and plausible(t := (v & 0xFFFF) / 256)]

    def lire(self, bus: int, appareil: int) -> float:
        sondes = self.sondes(bus, appareil)
        if not sondes:
            raise RuntimeError("aucune sonde valable")
        return max(sondes)


class LecteurNvapi:
    """RTX 20, 30 et 40. ``base`` : `LecteurTensionNvapi`, qui a déjà ouvert NVAPI."""

    def __init__(self, base: Any) -> None:
        self.base = base
        self.fonction = base._fonction(CAPTEURS, ctypes.c_void_p, ctypes.c_void_p)
        self.masque = 0
        for bit in range(32):  # le pilote refuse un masque plus grand que ce que la carte a de sondes
            if self._capteurs(1 << bit) is None:
                break
            self.masque = (1 << bit + 1) - 1
        if not self.masque:
            raise RuntimeError("aucune sonde")

    def _capteurs(self, masque: int) -> list[float] | None:
        tampon = (ctypes.c_ubyte * TAILLE_CAPTEURS)()
        struct.pack_into("<II", tampon, 0, TAILLE_CAPTEURS | 2 << 16, masque)
        if self.fonction(self.base._poignees[0], ctypes.addressof(tampon)) != 0:
            return None
        return [v / 256 for v in struct.unpack_from("<32i", tampon, 40)]

    def lire(self) -> float:
        t = self._capteurs(self.masque)
        if t is None or not plausible(t[1]):
            raise RuntimeError("point chaud illisible")
        return t[1]


class PointChaud:
    """Un seul lecteur pour tout le programme (fenêtre et recherche), ouvert à la première demande."""

    def __init__(self, pawnio: Callable[[], Any] = LecteurPawnio, nvapi: Callable[[], Any] | None = None) -> None:
        self._ouvrir_pawnio, self._ouvrir_nvapi = pawnio, nvapi or _nvapi
        self._pawnio: Any = None
        self._nvapi: Any = None
        self._verrou = threading.Lock()
        self.reserve: Callable[[], bool] = lambda: False  # PawnIO est à une recherche : ne pas l'ouvrir

    def pour(self, architecture: int, bus: int, appareil: int, nb_cartes: int) -> tuple[Callable[[], float] | None, str]:
        """(lecture, « ») ou (None, ce qui l'empêche) pour cette carte."""
        if architecture == BLACKWELL:
            lire = self._lecture_pawnio(bus, appareil)
        elif TURING <= architecture <= ADA and nb_cartes == 1:  # NVAPI ne numérote pas les cartes comme NVML
            lire = self._lecture_nvapi
        else:
            return None, ILLISIBLE
        try:
            lire()
        except PawnioAbsent:
            return None, PAWNIO_ABSENT
        except Exception:  # noqa: BLE001 - mesure accessoire : jamais bloquante
            return None, ILLISIBLE
        return lire, ""

    def _lecture_pawnio(self, bus: int, appareil: int) -> Callable[[], float]:
        def lire() -> float:
            with self._verrou:
                if self._pawnio is None:
                    if self.reserve():
                        raise PawnioAbsent
                    self._pawnio = self._ouvrir_pawnio()
                return float(self._pawnio.lire(bus, appareil))
        return lire

    def fermer(self) -> None:
        """Rend PawnIO : Windows ne retire pas un pilote dont un programme se sert."""
        with self._verrou:
            if self._pawnio is not None:
                self._pawnio.fermer()
                self._pawnio = None

    def _lecture_nvapi(self) -> float:
        with self._verrou:
            if self._nvapi is None:
                self._nvapi = self._ouvrir_nvapi()
            return float(self._nvapi.lire())


def _nvapi() -> LecteurNvapi:
    from .nvapi_tension import LecteurTensionNvapi

    base = LecteurTensionNvapi()
    if base.nombre != 1:
        raise RuntimeError("plusieurs cartes")
    return LecteurNvapi(base)


def lecteur_du_pc() -> PointChaud | None:
    return PointChaud() if os.name == "nt" else None
