"""Diagnostic en LECTURE SEULE pour TESTS_PC.md (tests 8 et 9).

Ce script ne modifie aucun réglage. Il lit :
- par NVML (interface officielle NVIDIA) : carte, pilote, fréquences, températures,
  puissance et ses bornes, décalages de fréquence et leurs plages ;
- par NVAPI (appel non documenté, lecture seule) : tension actuelle du GPU ;
- les profils MSI Afterburner (présence d'une courbe VFCurve).

Statut : NON TESTÉ sur Windows (écrit sur un serveur sans GPU). À tester sur le PC.
Usage (PowerShell) :  py outils_pc\\lecture_seule.py
Résultat : affiché à l'écran et écrit dans resultats_lecture.json (sans numéro de série).
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import sys
from pathlib import Path

resultats: dict = {"python": sys.version.split()[0], "windows": platform.platform()}


def essayer(nom: str, fonction):
    """Exécute une lecture et range le résultat ou l'erreur sous `nom`."""
    try:
        resultats[nom] = fonction()
    except Exception as erreur:  # noqa: BLE001 - on veut tout noter
        resultats[nom] = f"ERREUR: {type(erreur).__name__}: {erreur}"


# ---------------------------------------------------------------- NVML
def lire_nvml() -> dict:
    import pynvml as n  # paquet nvidia-ml-py

    n.nvmlInit()
    sortie: dict = {"pilote": n.nvmlSystemGetDriverVersion()}
    cartes = []
    for i in range(n.nvmlDeviceGetCount()):
        h = n.nvmlDeviceGetHandleByIndex(i)
        carte: dict = {"index": i}

        def lire(cle, f):
            try:
                carte[cle] = f()
            except Exception as e:  # noqa: BLE001
                carte[cle] = f"ERREUR: {e}"

        lire("nom", lambda: n.nvmlDeviceGetName(h))
        lire("pci_device_id", lambda: hex(n.nvmlDeviceGetPciInfo(h).pciDeviceId))
        lire("vram_mo", lambda: n.nvmlDeviceGetMemoryInfo(h).total // 2**20)
        lire("freq_gpu_mhz", lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_GRAPHICS))
        lire("freq_vram_mhz", lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_MEM))
        lire("freq_gpu_max_mhz", lambda: n.nvmlDeviceGetMaxClockInfo(h, n.NVML_CLOCK_GRAPHICS))
        lire("temp_gpu_c", lambda: n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU))
        lire("marge_temp_c", lambda: n.nvmlDeviceGetMarginTemperature(h))
        lire("puissance_w", lambda: n.nvmlDeviceGetPowerUsage(h) / 1000)
        lire("limite_puissance_w", lambda: n.nvmlDeviceGetPowerManagementLimit(h) / 1000)
        lire("limite_puissance_defaut_w",
             lambda: n.nvmlDeviceGetPowerManagementDefaultLimit(h) / 1000)
        lire("bornes_puissance_w",
             lambda: [x / 1000 for x in n.nvmlDeviceGetPowerManagementLimitConstraints(h)])
        lire("raisons_bridage", lambda: hex(n.nvmlDeviceGetCurrentClocksEventReasons(h)))
        # Ancienne API (dépréciée mais répandue)
        lire("decalage_gpu_mhz", lambda: n.nvmlDeviceGetGpcClkVfOffset(h))
        lire("plage_decalage_gpu_mhz", lambda: n.nvmlDeviceGetGpcClkMinMaxVfOffset(h))
        lire("decalage_vram_mhz", lambda: n.nvmlDeviceGetMemClkVfOffset(h))
        lire("plage_decalage_vram_mhz", lambda: n.nvmlDeviceGetMemClkMinMaxVfOffset(h))
        # Nouvelle API (pilotes R555+). Appel direct : la fonction Python fournie
        # n'utilise pas byref et ne vérifie pas le code de retour.
        for nom_type, type_horloge in (("gpu", n.NVML_CLOCK_GRAPHICS), ("vram", n.NVML_CLOCK_MEM)):
            def nouvelle_api(t=type_horloge):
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
    n.nvmlShutdown()
    return sortie


# ---------------------------------------------------------------- NVAPI (lecture seule)
# Identifiants publiés par des projets open source (Afterglow, LibreHardwareMonitor).
NVAPI_INITIALIZE = 0x0150E828
NVAPI_ENUM_PHYSICAL_GPUS = 0xE5AC921F
NVAPI_VOLT_RAILS_GET_STATUS = 0x465F9BCF  # taille 0x4C, version 1, µV à l'offset 0x28


def lire_tension_nvapi() -> list:
    dll = ctypes.WinDLL("nvapi64.dll")
    query = dll.nvapi_QueryInterface
    query.restype = ctypes.c_void_p
    query.argtypes = [ctypes.c_uint]

    def fonction(identifiant, *types):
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
    tensions = []
    for i in range(nombre.value):
        tampon = (ctypes.c_ubyte * 0x4C)()
        ctypes.c_uint32.from_buffer(tampon, 0).value = 0x4C | (1 << 16)
        statut = lire_rails(poignees[i], ctypes.addressof(tampon))
        if statut != 0:
            tensions.append(f"ERREUR NVAPI {statut}")
        else:
            tensions.append(round(ctypes.c_uint32.from_buffer(tampon, 0x28).value / 1000, 1))
    return tensions  # en mV


# ---------------------------------------------------------------- Afterburner
def lire_afterburner() -> dict:
    racine = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "MSI Afterburner"
    profils = racine / "Profiles"
    if not profils.exists():
        return {"present": False}
    fichiers = {}
    for cfg in sorted(profils.glob("*.cfg")):
        texte = cfg.read_text(encoding="ascii", errors="replace")
        section, courbes = None, {}
        for ligne in texte.splitlines():
            if ligne.startswith("["):
                section = ligne.strip("[]")
            elif ligne.startswith("VFCurve="):
                courbes[section] = len(ligne) - len("VFCurve=")
        # Le nom du fichier contient l'identifiant PCI, pas de numéro de série.
        fichiers[cfg.name[:40]] = {"longueur_VFCurve_par_section": courbes}
    return {"present": True, "profils": fichiers}


essayer("nvml", lire_nvml)
essayer("tension_nvapi_mV", lire_tension_nvapi)
essayer("afterburner", lire_afterburner)

texte = json.dumps(resultats, indent=2, ensure_ascii=False)
print(texte)
Path("resultats_lecture.json").write_text(texte, encoding="utf-8")
print("\nRésultat enregistré dans resultats_lecture.json")
