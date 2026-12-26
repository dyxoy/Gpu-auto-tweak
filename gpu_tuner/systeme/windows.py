"""Système Windows réel (étape B4 de SPEC.md) : poste, journal d'événements, activité, veille.

Tout est en LECTURE, sauf la demande à Windows de ne pas se mettre en veille pendant la recherche
(`SetThreadExecutionState`, rétablie à la fin). Aucune écriture de réglage de la carte ici.

Les temps `t` reçus du moteur viennent de son horloge réelle (`time.monotonic`, `HorlogeReelle`) : l'âge
d'un instant est donc `time.monotonic() - t`.

Sources :
- droits : `IsUserAnAdmin` (shell32) ;
- secteur et batterie : `GetSystemPowerStatus` (ACLineStatus 0 = batterie ; BatteryFlag 128 = pas de
  batterie, 255 = inconnu) ;
- bureau à distance : `GetSystemMetrics(SM_REMOTESESSION)` ;
- redémarrage en attente : clés `…\\Component Based Servicing\\RebootPending` et
  `…\\WindowsUpdate\\Auto Update\\RebootRequired` (leur seule présence compte) ;
- logiciels ouverts : `tasklist /fo csv /nh` (nom de l'image en première colonne) ; mêmes noms que les
  scripts des parties 4 et 5, vérifiés sur le PC ;
- journal Système : `Get-WinEvent` (même filtre que le test 4, qui a marché sur le PC), sortie JSON ;
- autre application ouverte pendant un test : `Get-Process` (fenêtre, heure de démarrage), sortie JSON ;
- clavier ou souris (information seulement) : `GetLastInputInfo` comparé à `GetTickCount` (32 bits, ms).

- autres applications qui utilisent la carte : compteurs « GPU Engine » par processus (PDH, en fond pendant
  la recherche, `compteurs_gpu.py`) : plus de 5 % pendant plus de 5 s → test non concluant.

Statut : écrit et testé avec des imitations sur Linux. À tester sur le PC.
"""

from __future__ import annotations

import csv
import ctypes
import fnmatch
import json
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import PureWindowsPath
from typing import Any

from .base import EtatPoste, Systeme
from .commandes import complete, powershell
from .compteurs_gpu import FilSuivi, LecteurPdh, SuiviGpu, nom_processus_windows

# Logiciels qui modifient eux aussi les réglages de la carte (motifs de nom d'image, sans la casse).
LOGICIELS_REGLAGE = ("msiafterburner.exe", "precisionx*.exe", "gputweak*.exe")
# Accès à distance qui passe par la carte elle-même (encodage vidéo, écran virtuel) : avertissement.
ACCES_DISTANCE = ("parsec*.exe",)

SOURCES_SURVEILLEES = ("Display", "nvlddmkm", "amdkmdag", "amdwddmg", "Microsoft-Windows-WHEA-Logger",
                       "Microsoft-Windows-Kernel-Power")
CLES_REDEMARRAGE = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending",
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired",
)
SM_REMOTESESSION = 0x1000
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
NORMAL_PRIORITY_CLASS = 0x20
PREMIER = 0x3FF  # le plus haut niveau permis à une application (0x280 d'office)
OUVERT = r"Global\Gpu-auto-tweak-ouvert"  # même nom dans installateur/gpu-tuner.iss (AppMutex)
MARGE_EVENEMENTS_S = 2.0  # l'horodatage du journal et notre horloge ne sont pas exactement alignés
# Processus à fenêtre qui ne sont PAS « une autre application » : les outils de test et leurs consoles,
# Gpu-auto-tweak, et ce que Windows démarre seul (écran de verrouillage en rallumant l'écran, menu, recherche…).
# Motifs de nom de processus (sans « .exe »), sans la casse.
PROCESSUS_ATTENDUS = (
    "furmark*", "benchmark-launcher-cli", "blender*", "memtest_vulkan*", "presentmon*", "supertuxkart",
    "gpu-tuner*",
    "powershell", "pwsh", "conhost", "openconsole", "windowsterminal", "lockapp", "logonui",
    "applicationframehost", "textinputhost", "shellexperiencehost", "startmenuexperiencehost",
    "searchhost", "searchapp", "searchui", "systemsettings", "securityhealthsystray",
)

Executer = Callable[[list[str]], str]


class SYSTEM_POWER_STATUS(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", ctypes.c_uint32), ("BatteryFullLifeTime", ctypes.c_uint32)]


class LASTINPUTINFO(ctypes.Structure):  # noqa: N801 - nom de la structure Windows
    _fields_ = [("cbSize", ctypes.c_uint32), ("dwTime", ctypes.c_uint32)]  # DWORD : 32 bits


def alimentation(kernel32: Any) -> tuple[bool, bool]:
    """(sur secteur, avec batterie)."""
    alim = SYSTEM_POWER_STATUS()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(alim)):
        return True, False
    return alim.ACLineStatus != 0, alim.BatteryFlag not in (128, 255)  # 1 = secteur, 255 = inconnu : pas de refus


def batterie(kernel32: Any = None) -> bool:
    try:
        return alimentation(kernel32 or ctypes.WinDLL("kernel32"))[1]  # type: ignore[attr-defined]
    except (AttributeError, OSError):  # pas Windows
        return False


def priorite_normale(kernel32: Any = None) -> bool:
    """Une tâche planifiée tourne en priorité basse, et les outils de test qu'elle lance aussi : leurs scores ne
    seraient plus comparables à ceux d'avant le plantage."""
    try:
        k = kernel32 or ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        k.GetCurrentProcess.restype = ctypes.c_void_p
        return bool(k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), NORMAL_PRIORITY_CLASS))
    except (AttributeError, OSError):  # pas Windows
        return False


def prevenu_en_premier(kernel32: Any = None) -> bool:
    """Quand Windows s'éteint, il prévient les programmes l'un après l'autre : celui-ci avant les outils de test, que
    Windows ferme sinon en plein essai."""
    try:
        k = kernel32 or ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        return bool(k.SetProcessShutdownParameters(PREMIER, 0))
    except (AttributeError, OSError):  # pas Windows
        return False


def signaler_ouvert(kernel32: Any = None) -> bool:
    """Tant que ce processus vit, l'installateur et le désinstalleur savent que Gpu-auto-tweak est ouvert et demandent
    de le fermer : une désinstallation remettrait l'origine pendant qu'une recherche règle la carte."""
    try:
        k = kernel32 or ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        k.CreateMutexW.restype = ctypes.c_void_p
        return bool(k.CreateMutexW(None, False, OUVERT))  # jamais rendu : Windows le retire avec le processus
    except (AttributeError, OSError):  # pas Windows
        return False


WM_DESTROY, WM_CLOSE, WM_QUERYENDSESSION, WM_ENDSESSION = 0x0002, 0x0010, 0x0011, 0x0016


class FinDeSession:
    """Prévient un programme SANS fenêtre que Windows ferme la session ou s'éteint. Windows ne le dit qu'aux fenêtres :
    une fenêtre invisible l'attend dans un fil à part. ``fin`` est levé, puis Windows patiente (4 s au plus) jusqu'à
    `pret_a_finir`. Hors de Windows : ne fait rien."""

    ATTENTE_S = 4.0  # Windows coupe un programme qui ne répond pas après 5 s

    def __init__(self, fin: threading.Event) -> None:
        self.fin = fin
        self.fenetre: int | None = None
        self._fini, self._prete = threading.Event(), threading.Event()
        self._user32: Any = None

    def __enter__(self) -> FinDeSession:
        if sys.platform == "win32":
            threading.Thread(target=self._attendre, name="gpu-tuner-fin-de-session", daemon=True).start()
            self._prete.wait(5.0)
        return self

    def pret_a_finir(self) -> None:
        self._fini.set()

    def __exit__(self, *_: object) -> None:
        self._fini.set()
        if self.fenetre:
            self._user32.PostMessageW(self.fenetre, WM_CLOSE, 0, 0)

    def recevoir(self, message: int, vrai: int) -> int | None:
        """Réponse à un message de Windows. None : rien de particulier, réponse habituelle."""
        if message == WM_QUERYENDSESSION:
            return 1  # d'accord : rien ne retient l'arrêt de Windows
        if message == WM_ENDSESSION:
            if vrai:  # faux : arrêt annulé par quelqu'un d'autre
                self.fin.set()
                self._fini.wait(self.ATTENTE_S)
            return 0
        return None

    def _attendre(self) -> None:
        try:
            self._ouvrir_fenetre()
        except (OSError, AttributeError):
            pass
        finally:
            self._prete.set()

    def _ouvrir_fenetre(self) -> None:
        from ctypes import wintypes as w

        u = self._user32 = ctypes.WinDLL("user32")  # type: ignore[attr-defined]
        procedure = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)  # type: ignore[attr-defined]

        class WNDCLASSW(ctypes.Structure):  # nom de la structure Windows
            _fields_ = [("style", w.UINT), ("lpfnWndProc", procedure), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HANDLE),
                        ("hCursor", w.HANDLE), ("hbrBackground", w.HANDLE), ("lpszMenuName", w.LPCWSTR),
                        ("lpszClassName", w.LPCWSTR)]

        u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.DefWindowProcW.restype = ctypes.c_ssize_t
        u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        u.CreateWindowExW.restype = w.HWND
        u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]

        def recevoir(fenetre: Any, message: int, wparam: int, lparam: int) -> int:
            if message == WM_DESTROY:
                u.PostQuitMessage(0)
                return 0
            reponse = self.recevoir(message, wparam)
            return u.DefWindowProcW(fenetre, message, wparam, lparam) if reponse is None else reponse

        classe = WNDCLASSW()
        self._procedure = classe.lpfnWndProc = procedure(recevoir)  # gardée : Windows l'appelle plus tard
        classe.lpszClassName = nom = f"gpu-tuner-fin-{id(self)}"
        if not u.RegisterClassW(ctypes.byref(classe)):
            return
        self.fenetre = u.CreateWindowExW(0, nom, nom, 0, 0, 0, 0, 0, None, None, None, None)
        self._prete.set()
        message = w.MSG()
        while self.fenetre and u.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            u.DispatchMessageW(ctypes.byref(message))
        self.fenetre = None


def executer_reel(arguments: list[str]) -> str:
    try:
        r = subprocess.run(complete(arguments), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout or ""


def _cle_existe(chemin: str) -> bool:
    import winreg  # type: ignore[import-not-found]

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chemin):  # type: ignore[attr-defined]
            return True
    except OSError:
        return False


def processus_ouverts(sortie_tasklist: str) -> list[str]:
    """Noms d'image de `tasklist /fo csv /nh` (première colonne)."""
    return [ligne[0] for ligne in csv.reader(sortie_tasklist.splitlines()) if ligne and ligne[0].strip()]


def correspondants(noms: list[str], motifs: tuple[str, ...]) -> tuple[str, ...]:
    vus: list[str] = []
    for nom in noms:
        if any(fnmatch.fnmatch(nom.lower(), m) for m in motifs) and nom not in vus:
            vus.append(nom)
    return tuple(vus)


def script_evenements(secondes: float) -> str:
    """Tout le journal Système de la période, trié ensuite par source. Le filtre par source de `Get-WinEvent`
    signale une erreur pour toute source absente du PC (`amdkmdag` sans carte AMD) : on n'en dépend pas."""
    sources = ", ".join(f"'{s}'" for s in SOURCES_SURVEILLEES)
    return (f"$s = @({sources}); "
            f"$f = @{{ LogName = 'System'; StartTime = (Get-Date).AddSeconds(-{secondes:.0f}) }}; "
            "$e = @(Get-WinEvent -FilterHashtable $f -ErrorAction SilentlyContinue | "
            "Where-Object { $s -contains $_.ProviderName } | Select-Object ProviderName, Id); "
            "ConvertTo-Json -InputObject $e -Compress")


def script_applications(secondes: float) -> str:
    """Noms des processus à fenêtre démarrés depuis `secondes` (l'heure de démarrage de certains processus
    protégés est illisible : ignorés)."""
    return (f"$d = (Get-Date).AddSeconds(-{secondes:.0f}); "
            "$p = @(Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and "
            "$(try { $_.StartTime -gt $d } catch { $false }) } | Select-Object -ExpandProperty ProcessName); "
            "ConvertTo-Json -InputObject $p -Compress")


def analyser_applications(sortie: str) -> list[str]:
    try:
        donnees = json.loads(sortie.strip() or "[]")
    except json.JSONDecodeError:
        return []
    if isinstance(donnees, str):
        donnees = [donnees]
    return [n for n in donnees if isinstance(n, str)] if isinstance(donnees, list) else []


def analyser_evenements(sortie: str) -> list[tuple[str, int]]:
    try:
        donnees = json.loads(sortie.strip() or "[]")
    except json.JSONDecodeError:
        return []
    if isinstance(donnees, dict):
        donnees = [donnees]
    res: list[tuple[str, int]] = []
    for e in donnees if isinstance(donnees, list) else []:
        if isinstance(e, dict) and isinstance(e.get("ProviderName"), str) and isinstance(e.get("Id"), int):
            res.append((e["ProviderName"], e["Id"]))
    return res


class SystemeWindows(Systeme):
    def __init__(self, *, kernel32: Any = None, user32: Any = None, shell32: Any = None,
                 executer: Executer = executer_reel, cle_existe: Callable[[str], bool] | None = None,
                 maintenant: Callable[[], float] = time.monotonic,
                 fabrique_suivi: Callable[[], SuiviGpu] | None | bool = True) -> None:
        if kernel32 is None:
            kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        if user32 is None:
            user32 = ctypes.WinDLL("user32")  # type: ignore[attr-defined]
        if shell32 is None:
            shell32 = ctypes.WinDLL("shell32")  # type: ignore[attr-defined]
        self.k, self.u, self.s = kernel32, user32, shell32
        self.executer = executer
        self.cle_existe = cle_existe or _cle_existe
        self.maintenant = maintenant
        self.veille_bloquee = False
        # Autres applications : celles OUVERTES pendant le test (processus à fenêtre démarré depuis), et celles
        # qui UTILISENT la carte (compteurs « GPU Engine », `systeme/compteurs_gpu.py`), relevées en fond.
        self.applications_ouvertes: tuple[str, ...] = ()  # les dernières vues, pour le message
        if fabrique_suivi is True:
            k = self.k

            def fabrique() -> SuiviGpu:
                return SuiviGpu(LecteurPdh().lire, lambda pid: nom_processus_windows(pid, k), maintenant,
                                exclus=PROCESSUS_ATTENDUS)
            self._fabrique_suivi: Callable[[], SuiviGpu] | None = fabrique
        else:
            self._fabrique_suivi = fabrique_suivi or None
        self.suivi_gpu: SuiviGpu | None = None
        self._fil_suivi: FilSuivi | None = None
        self.erreur_compteurs = ""

    # ------------------------------------------------------------------ poste
    def etat(self) -> EtatPoste:
        sur_secteur, portable = alimentation(self.k)
        noms = processus_ouverts(self.executer(["tasklist", "/fo", "csv", "/nh"]))
        return EtatPoste(
            administrateur=bool(self.s.IsUserAnAdmin()),
            sur_secteur=sur_secteur,
            portable=portable,
            bureau_a_distance=bool(self.u.GetSystemMetrics(SM_REMOTESESSION)),
            redemarrage_en_attente=any(self.cle_existe(c) for c in CLES_REDEMARRAGE),
            logiciels_en_conflit=correspondants(noms, LOGICIELS_REGLAGE),
            acces_a_distance=correspondants(noms, ACCES_DISTANCE),
        )

    def arret_anormal_avant_demarrage(self, age_max_s: float | None = None) -> bool | None:
        """Le dernier arrêt du PC était-il anormal ? Windows note « Kernel-Power 41 » au démarrage qui suit un
        arrêt brutal : on le cherche depuis le démarrage (GetTickCount64). Pour la tâche de démarrage.
        None : le journal de Windows ne répond pas, on ne sait pas.

        ``age_max_s`` : depuis quand le réglage est appliqué. Avec le « démarrage rapide » de Windows, éteindre le
        PC ne remet pas ce compteur à zéro : un arrêt anormal d'AVANT serait retrouvé à chaque ouverture, et le
        réglage réappliqué depuis serait refusé tous les jours."""
        self.k.GetTickCount64.restype = ctypes.c_ulonglong
        depuis_demarrage_s = self.k.GetTickCount64() / 1000.0
        periode = depuis_demarrage_s + 60
        if age_max_s is not None:
            periode = min(periode, age_max_s)
        evenements = self._lire_evenements(self.maintenant() - periode)
        return None if evenements is None else ("Microsoft-Windows-Kernel-Power", 41) in evenements

    # ------------------------------------------------------------------ pendant les tests
    def evenements_depuis(self, t: float) -> list[tuple[str, int]]:
        return self._lire_evenements(t) or []

    def _lire_evenements(self, t: float) -> list[tuple[str, int]] | None:
        age = max(0.0, self.maintenant() - t) + MARGE_EVENEMENTS_S
        commande = powershell(script_evenements(age))
        # PowerShell répond toujours au moins « [] » : vide = échec ou délai dépassé.
        sortie = self.executer(commande).strip() or self.executer(commande).strip()
        return analyser_evenements(sortie) if sortie else None

    def activite_utilisateur_depuis(self, t: float) -> bool:
        """Le clavier et la souris ne rendent plus un test non concluant (demande de l'utilisateur, partie 6 :
        un petit mouvement en rallumant l'écran annulait 20 minutes de validation). C'est l'ouverture d'une
        autre application qui compte (`autre_processus_gpu_depuis`)."""
        return False

    def entree_clavier_souris_depuis(self, t: float) -> bool:
        """Une entrée clavier ou souris depuis `t` (ne suffit jamais à annuler un essai)."""
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not self.u.GetLastInputInfo(ctypes.byref(info)):
            return False
        depuis_entree_s = ((self.k.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0
        return depuis_entree_s < self.maintenant() - t

    def autre_processus_gpu_depuis(self, t: float) -> bool:
        """Une autre application ouverte depuis `t` : processus avec une fenêtre, démarré pendant le test,
        hors outils de test et processus de Windows attendus (`PROCESSUS_ATTENDUS`)."""
        age = max(0.0, self.maintenant() - t) + MARGE_EVENEMENTS_S
        noms = analyser_applications(self.executer(powershell(script_applications(age))))
        ouvertes = [n for n in dict.fromkeys(noms)
                    if not any(fnmatch.fnmatch(n.lower(), m) for m in PROCESSUS_ATTENDUS)]
        # Applications déjà ouvertes qui utilisent la carte (compteurs « GPU Engine », relevés en fond).
        sur_la_carte = self.suivi_gpu.consommateurs_depuis(t) if self.suivi_gpu is not None else []
        self.applications_ouvertes = tuple(dict.fromkeys(
            [*ouvertes, *(n[:-4] if n.lower().endswith(".exe") else n for n in sur_la_carte)]))
        return bool(self.applications_ouvertes)

    def sur_batterie(self) -> bool:
        sur_secteur, portable = alimentation(self.k)
        return portable and not sur_secteur

    def empecher_veille(self, actif: bool) -> None:
        """Début et fin de la recherche (appelée par le moteur) : veille bloquée, relevé des compteurs de la
        carte démarré puis arrêté."""
        etat = ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if actif else ES_CONTINUOUS
        self.k.SetThreadExecutionState(ctypes.c_uint(etat))  # > 2^31 : jamais en entier signé par défaut
        self.veille_bloquee = actif
        if actif:
            self._demarrer_suivi()
        elif self._fil_suivi is not None:
            self._fil_suivi.arreter()
            self._fil_suivi = None

    def _demarrer_suivi(self) -> None:
        if self.suivi_gpu is None:
            if self._fabrique_suivi is None:
                return
            try:
                self.suivi_gpu = self._fabrique_suivi()
            except Exception as e:  # noqa: BLE001 - compteurs absents : la recherche continue sans eux
                self.erreur_compteurs = f"{type(e).__name__}: {e}"
                return
        self._fil_suivi = FilSuivi(self.suivi_gpu)
        self._fil_suivi.demarrer()


def diagnostic_systeme(systeme: SystemeWindows | None = None) -> dict[str, Any]:
    """Ce que Gpu-auto-tweak voit de Windows (lecture seule), affiché par le diagnostic réel. À tester sur le PC."""
    from dataclasses import asdict

    s = systeme or SystemeWindows()
    d: dict[str, Any] = asdict(s.etat())
    d.pop("dernier_arret_anormal", None)  # lu par la tâche de démarrage, pas ici
    d["evenements_24h"] = [f"{source} {id_}" for source, id_ in s.evenements_depuis(s.maintenant() - 86400)]
    try:
        lues = LecteurPdh()
        time.sleep(1.0)  # un pourcentage se calcule entre deux relevés
        usages = lues.lire()
        d["applications_sur_la_carte"] = sorted(
            {f"{PureWindowsPath(nom_processus_windows(pid, s.k) or f'PID {pid}').name} ({pct:.0f} %)"
             for pid, pct in usages.items() if pct > 0.5})
    except Exception as e:  # noqa: BLE001 - diagnostic : on dit ce qui ne marche pas
        d["applications_sur_la_carte"] = f"compteurs « GPU Engine » illisibles ({type(e).__name__}: {e})"
    return d
