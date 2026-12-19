"""Tests du PC en LECTURE SEULE (TESTS_PC.md, partie 1, tests 1 à 5), intégrés au logiciel.

Commande : `gpu-tuner-cli tests-pc` (raccourci « Tester mon PC » de l'installateur). Python est inclus dans
le .exe : rien à installer. Aucun réglage n'est modifié : seules des lectures sont faites.
- tests 1 et 4 : PowerShell (carte, pilote, Windows ; journal d'événements) ;
- test 2 : nvidia-smi, s'il est là (fourni avec le pilote NVIDIA) ;
- test 3 : version de winget, s'il est là (rien n'est installé) ;
- test 5 : NVML (fonctions Get seulement) et NVAPI (lecture de la tension, appel non documenté) ;
- test 6 : l'adaptateur NVIDIA du logiciel (B1) : ce que gpu-tuner voit et les bornes de chaque mode.

Même contenu que outils_pc/partie1_lecture.ps1 + outils_pc/lecture_seule.py, qui restent pour lancer les
tests depuis les sources. Résultat : un seul fichier texte à renvoyer, sans numéro de série ni nom d'ordinateur.

Statut : NON TESTÉ sur Windows (écrit sur un serveur sans GPU ; les tests automatiques remplacent PowerShell,
NVML et NVAPI par des imitations). À tester sur le PC.
"""

from __future__ import annotations

import codecs
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

Executer = Callable[[list[str]], str]

# --------------------------------------------------------------------------- tests 1 à 4 (commandes)
_UTF8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
TEST1_POWERSHELL = (
    "Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion | Format-Table -AutoSize; "
    "(Get-CimInstance Win32_OperatingSystem).Caption; "
    "'Logiciels de reglage ou d acces a distance ouverts :'; "
    "Get-Process MSIAfterburner, PrecisionX*, GPUTweak*, parsec* -ErrorAction SilentlyContinue | Select-Object Name"
)
TEST4_POWERSHELL = (
    "$f = @{ LogName = 'System'; ProviderName = 'Display', 'nvlddmkm', 'Microsoft-Windows-WHEA-Logger'; "
    "StartTime = (Get-Date).AddDays(-30) }; "
    "$e = Get-WinEvent -FilterHashtable $f -ErrorAction SilentlyContinue | "
    "Select-Object -First 20 TimeCreated, ProviderName, Id, LevelDisplayName; "
    "if ($e) { $e | Format-Table -AutoSize | Out-String -Width 200 } else { 'aucun evenement' }"
)


def powershell(script: str) -> list[str]:
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command", _UTF8 + script]


def _codage_console() -> str:
    """nvidia-smi et winget écrivent dans la page de code de la console (« oem », Windows seulement)."""
    try:
        return codecs.lookup("oem").name
    except LookupError:
        return "utf-8"


def executer_systeme(commande: list[str]) -> str:
    """Lance une commande en LECTURE et rend sa sortie (erreurs comprises)."""
    codage = "utf-8" if commande[0] == "powershell" else _codage_console()
    try:
        r = subprocess.run(commande, capture_output=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"ERREUR : {type(e).__name__}: {e}"
    texte = (r.stdout + r.stderr).decode(codage, errors="replace").strip()
    return texte or f"(rien, code de sortie {r.returncode})"


# --------------------------------------------------------------------------- test 5 : NVML
def lire_nvml(n: Any = None) -> dict:
    """Lectures NVML (fonctions Get uniquement). `n` : module pynvml (paquet nvidia-ml-py), injectable."""
    if n is None:
        import pynvml as n  # paquet nvidia-ml-py, inclus dans le .exe

    n.nvmlInit()
    try:
        sortie: dict = {"pilote": n.nvmlSystemGetDriverVersion()}
        cartes = []
        for i in range(n.nvmlDeviceGetCount()):
            h = n.nvmlDeviceGetHandleByIndex(i)
            carte: dict = {"index": i}

            def lire(cle: str, f: Callable[[], Any], carte: dict = carte) -> None:
                try:
                    carte[cle] = f()
                except Exception as e:  # noqa: BLE001 - on veut tout noter
                    carte[cle] = f"ERREUR: {e}"

            lire("nom", lambda h=h: n.nvmlDeviceGetName(h))
            lire("pci_device_id", lambda h=h: hex(n.nvmlDeviceGetPciInfo(h).pciDeviceId))
            lire("vram_mo", lambda h=h: n.nvmlDeviceGetMemoryInfo(h).total // 2**20)
            lire("freq_gpu_mhz", lambda h=h: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_GRAPHICS))
            lire("freq_vram_mhz", lambda h=h: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_MEM))
            lire("freq_gpu_max_mhz", lambda h=h: n.nvmlDeviceGetMaxClockInfo(h, n.NVML_CLOCK_GRAPHICS))
            lire("temp_gpu_c", lambda h=h: n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU))
            lire("marge_temp_c", lambda h=h: n.nvmlDeviceGetMarginTemperature(h))
            lire("puissance_w", lambda h=h: n.nvmlDeviceGetPowerUsage(h) / 1000)
            lire("limite_puissance_w", lambda h=h: n.nvmlDeviceGetPowerManagementLimit(h) / 1000)
            lire("limite_puissance_defaut_w", lambda h=h: n.nvmlDeviceGetPowerManagementDefaultLimit(h) / 1000)
            lire("bornes_puissance_w",
                 lambda h=h: [x / 1000 for x in n.nvmlDeviceGetPowerManagementLimitConstraints(h)])
            lire("raisons_bridage", lambda h=h: hex(n.nvmlDeviceGetCurrentClocksEventReasons(h)))
            # Ancienne API (dépréciée mais répandue)
            lire("decalage_gpu_mhz", lambda h=h: n.nvmlDeviceGetGpcClkVfOffset(h))
            lire("plage_decalage_gpu_mhz", lambda h=h: n.nvmlDeviceGetGpcClkMinMaxVfOffset(h))
            lire("decalage_vram_mhz", lambda h=h: n.nvmlDeviceGetMemClkVfOffset(h))
            lire("plage_decalage_vram_mhz", lambda h=h: n.nvmlDeviceGetMemClkMinMaxVfOffset(h))
            # Nouvelle API (pilotes R555+). Appel direct : la fonction Python fournie
            # n'utilise pas byref et ne vérifie pas le code de retour.
            for nom_type, type_horloge in (("gpu", n.NVML_CLOCK_GRAPHICS), ("vram", n.NVML_CLOCK_MEM)):
                def nouvelle_api(h: Any = h, t: Any = type_horloge) -> dict:
                    info = n.c_nvmlClockOffset_t()
                    info.version = n.nvmlClockOffset_v1
                    info.type = t
                    info.pstate = n.NVML_PSTATE_0
                    fn = n._nvmlGetFunctionPointer("nvmlDeviceGetClockOffsets")
                    n._nvmlCheckReturn(fn(h, ctypes.byref(info)))
                    return {"decalage": info.clockOffsetMHz,
                            "min": info.minClockOffsetMHz, "max": info.maxClockOffsetMHz}
                lire(f"decalage_{nom_type}_api_r555", nouvelle_api)
            cartes.append(carte)
        sortie["cartes"] = cartes
        return sortie
    finally:
        n.nvmlShutdown()


# --------------------------------------------------------------------------- test 5 : NVAPI (lecture seule)
# Identifiants publiés par des projets open source (Afterglow, LibreHardwareMonitor).
NVAPI_INITIALIZE = 0x0150E828
NVAPI_ENUM_PHYSICAL_GPUS = 0xE5AC921F
NVAPI_VOLT_RAILS_GET_STATUS = 0x465F9BCF  # taille 0x4C, version 1, µV à l'offset 0x28


def lire_tension_nvapi() -> list:
    dll = ctypes.WinDLL("nvapi64.dll")  # type: ignore[attr-defined]  # Windows seulement
    query = dll.nvapi_QueryInterface
    query.restype = ctypes.c_void_p
    query.argtypes = [ctypes.c_uint]

    def fonction(identifiant: int, *types: Any) -> Any:
        adresse = query(identifiant)
        if not adresse:
            raise RuntimeError(f"fonction 0x{identifiant:08X} absente")
        return ctypes.CFUNCTYPE(ctypes.c_int, *types)(adresse)

    statut = fonction(NVAPI_INITIALIZE)()
    if statut != 0:
        raise RuntimeError(f"NvAPI_Initialize = {statut}")
    poignees = (ctypes.c_void_p * 64)()
    nombre = ctypes.c_uint()
    statut = fonction(NVAPI_ENUM_PHYSICAL_GPUS, ctypes.c_void_p, ctypes.c_void_p)(
        ctypes.addressof(poignees), ctypes.addressof(nombre))
    if statut != 0:
        raise RuntimeError(f"NvAPI_EnumPhysicalGPUs = {statut}")
    lire_rails = fonction(NVAPI_VOLT_RAILS_GET_STATUS, ctypes.c_void_p, ctypes.c_void_p)
    tensions: list = []
    for i in range(nombre.value):
        tampon = (ctypes.c_ubyte * 0x4C)()
        ctypes.c_uint32.from_buffer(tampon, 0).value = 0x4C | (1 << 16)
        statut = lire_rails(poignees[i], ctypes.addressof(tampon))
        if statut != 0:
            tensions.append(f"ERREUR NVAPI {statut}")
        else:
            tensions.append(round(ctypes.c_uint32.from_buffer(tampon, 0x28).value / 1000, 1))
    return tensions  # en mV


def diagnostic_gpu_tuner(n: Any = None) -> dict:
    """Test 6 : ce que l'adaptateur NVIDIA du logiciel voit de la carte (B1, lecture seule).

    Même code que celui qui réglera la carte en partie B : identification, famille de fonctions de décalage
    retenue, capacités, plages du pilote, réglage actuel, un relevé des capteurs, et les bornes de recherche de
    chaque mode. Aucune fonction d'écriture n'est appelée (ni garde, ni jeton : écrire est impossible ici).
    """
    from ..config import Options
    from ..modeles import Mode
    from ..securite.bornes import calculer_bornes
    from .nvidia_nvml import PiloteNvml

    if n is None:
        import pynvml as n  # paquet nvidia-ml-py, inclus dans le .exe

    pilote = PiloteNvml(n, 0)
    try:
        info = pilote.identifier()
        cap = pilote.capacites()
        plages = pilote.plages()
        origine = pilote.lire_reglage()
        e = pilote.capteurs(0.0)

        def plage(p: Any) -> list:
            return [p.min, p.max, p.pas, p.defaut]

        bornes = {}
        for mode in Mode:
            b = calculer_bornes(info.marque, mode, plages, origine,
                                autoriser_puissance_pct=Options(mode=mode).puissance_pct())
            bornes[mode.value] = {k: plage(v) for k, v in b.plages.items()}
        return {
            "carte": {"nom": info.nom, "pci_id": info.pci_id, "generation": info.generation,
                      "pilote": info.pilote_version, "vram_mo": info.vram_mo, "sous_systeme": info.sous_systeme,
                      "bios": info.bios},
            "prise_en_charge": info.prise_en_charge, "raison": info.raison,
            "fonctions_decalage": dict(pilote.voies),
            "capacites": {k: ("oui" if c.disponible else f"non : {c.explication}") for k, c in cap.parametres.items()},
            "plages_pilote [min, max, pas, defaut]": {k: plage(v) for k, v in plages.items()},
            "reglage_actuel": origine.en_dict(),
            "capteurs": {"temp_gpu_c": e.temp_gpu, "puissance_w": e.puissance_w, "freq_gpu_mhz": e.freq_gpu,
                         "freq_vram_mhz": e.freq_vram, "charge_pct": e.charge_pct,
                         "bride_puissance": e.bride_puissance, "bride_thermique": e.bride_thermique},
            "bornes_de_recherche [min, max, pas, defaut]": bornes,
        }
    finally:
        try:
            n.nvmlShutdown()
        except Exception:  # noqa: BLE001 - la lecture est faite, la fermeture est accessoire
            pass


def lecture_seule(nvml: Callable[[], dict] = lire_nvml, nvapi: Callable[[], list] = lire_tension_nvapi) -> dict:
    """Test 5 : NVML + tension NVAPI ; chaque erreur est notée au lieu d'arrêter."""
    resultats: dict = {"python": sys.version.split()[0], "windows": platform.platform(),
                       "gpu_tuner_exe": bool(getattr(sys, "frozen", False))}
    for nom, f in (("nvml", nvml), ("tension_nvapi_mV", nvapi)):
        try:
            resultats[nom] = f()
        except Exception as e:  # noqa: BLE001 - on veut tout noter
            resultats[nom] = f"ERREUR: {type(e).__name__}: {e}"
    return resultats


# --------------------------------------------------------------------------- le rapport
def dossier_resultats_defaut() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("SystemDrive", "C:") + "\\") / "gpu-tuner-tests"
    return Path.home() / "gpu-tuner-tests"


def tests_pc(dossier: Path, executer: Executer = executer_systeme, trouver: Callable[[str], Any] = shutil.which,
             lecture: Callable[[], dict] = lecture_seule, afficher: Callable[[str], None] = print,
             diagnostic: Callable[[], dict] = diagnostic_gpu_tuner) -> Path:
    """Fait les tests 1 à 6 et écrit `resultats_partie1.txt` (+ `05_lecture.json`). Ne modifie rien."""
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "resultats_partie1.txt"
    morceaux = ["gpu-tuner : TESTS_PC.md, partie 1 (lecture seule, tests intégrés au logiciel)"]

    def noter(titre: str, faire: Callable[[], str]) -> None:
        afficher(f"\n== {titre}")
        try:
            texte = faire().strip() or "(rien)"
        except Exception as e:  # noqa: BLE001 - un test raté ne doit pas empêcher les suivants
            texte = f"ERREUR : {type(e).__name__}: {e}"
        afficher(texte)
        morceaux.append(f"\n===== {titre} =====\n{texte}")
        fichier.write_text("\n".join(morceaux) + "\n", encoding="utf-8")  # écrit au fur et à mesure

    def test2() -> str:
        if not trouver("nvidia-smi"):
            return "nvidia-smi introuvable (pilote NVIDIA absent ou pas dans le PATH)"
        return executer(["nvidia-smi", "-q", "-d", "CLOCK,POWER,TEMPERATURE,PERFORMANCE"])

    def test3() -> str:
        return executer(["winget", "--version"]) if trouver("winget") else "winget introuvable"

    def test5() -> str:
        texte = json.dumps(lecture(), indent=2, ensure_ascii=False)
        (dossier / "05_lecture.json").write_text(texte, encoding="utf-8")
        return texte

    noter("Test 1 : carte, pilote, Windows", lambda: executer(powershell(TEST1_POWERSHELL)))
    noter("Test 2 : informations NVIDIA (nvidia-smi, lecture)", test2)
    noter("Test 3 : winget disponible ?", test3)
    noter("Test 4 : plantages du pilote sur 30 jours (journal d'evenements, lecture)",
          lambda: executer(powershell(TEST4_POWERSHELL)))
    noter("Test 5 : diagnostic NVML et tension (lecture seule)", test5)
    noter("Test 6 : ce que gpu-tuner voit de la carte (adaptateur du logiciel, lecture seule)",
          lambda: json.dumps(diagnostic(), indent=2, ensure_ascii=False))
    return fichier
