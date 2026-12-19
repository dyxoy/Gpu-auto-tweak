"""Essai d'ÉCRITURE MINIME par NVML pour TESTS_PC.md (tests 15 et 16).

Ce script ne fait qu'une chose : un décalage de fréquence GPU de +15 MHz
(un seul pas, le plus petit possible), le relit, attend, puis remet la valeur
d'origine, même en cas d'erreur ou de Ctrl+C. Aucune tension n'est modifiée.

Statut : NON TESTÉ sur Windows (écrit sur un serveur sans GPU). À tester sur le PC.
À lancer dans PowerShell ouvert « en tant qu'administrateur » :
    py outils_pc\\essai_nvml.py            # essai +15 MHz puis retour automatique
    py outils_pc\\essai_nvml.py --lire     # lecture seule du décalage actuel
    py outils_pc\\essai_nvml.py --garder   # +15 MHz laissé en place (test 16 : redémarrage)
    py outils_pc\\essai_nvml.py --zero     # remettre le décalage à 0
"""

from __future__ import annotations

import ctypes
import sys
import time

import pynvml as n

DECALAGE_ESSAI_MHZ = 15  # valeur imposée : jamais plus


def lire(h) -> int:
    # Fonctions R555+ d'abord : sur la RTX 5070 (pilote 621.47), l'ancienne lecture répond « Not Supported »
    # (SPEC §9.5). Lecture vérifiée sur ce PC le 19 décembre 2026 par « Tester mon PC » (test 5).
    try:
        info = n.c_nvmlClockOffset_t()
        info.version = n.nvmlClockOffset_v1
        info.type = n.NVML_CLOCK_GRAPHICS
        info.pstate = n.NVML_PSTATE_0
        fn = n._nvmlGetFunctionPointer("nvmlDeviceGetClockOffsets")
        n._nvmlCheckReturn(fn(h, ctypes.byref(info)))
        return int(info.clockOffsetMHz)
    except n.NVMLError:
        return n.nvmlDeviceGetGpcClkVfOffset(h)  # ancienne API


def ecrire(h, mhz: int) -> str:
    if not 0 <= mhz <= DECALAGE_ESSAI_MHZ:
        raise ValueError("refusé : ce script n'écrit que 0 ou +15 MHz")
    try:  # nouvelle API (R555+)
        info = n.c_nvmlClockOffset_t()
        info.version = n.nvmlClockOffset_v1
        info.type = n.NVML_CLOCK_GRAPHICS
        info.pstate = n.NVML_PSTATE_0
        info.clockOffsetMHz = mhz
        fn = n._nvmlGetFunctionPointer("nvmlDeviceSetClockOffsets")
        n._nvmlCheckReturn(fn(h, ctypes.byref(info)))
        return "nvmlDeviceSetClockOffsets"
    except n.NVMLError:
        n.nvmlDeviceSetGpcClkVfOffset(h, mhz)  # ancienne API
        return "nvmlDeviceSetGpcClkVfOffset"


def main() -> int:
    n.nvmlInit()
    h = n.nvmlDeviceGetHandleByIndex(0)
    print("Carte :", n.nvmlDeviceGetName(h))
    origine = lire(h)
    print("Décalage GPU actuel :", origine, "MHz")
    if "--lire" in sys.argv:
        return 0
    if "--zero" in sys.argv:
        print("Remise à 0 via", ecrire(h, 0), "→ relu :", lire(h), "MHz")
        return 0
    if origine != 0:
        print("Le décalage n'est pas à 0 au départ : essai annulé par prudence.")
        return 1
    try:
        api = ecrire(h, DECALAGE_ESSAI_MHZ)
        print(f"Écrit +{DECALAGE_ESSAI_MHZ} MHz via {api} → relu :", lire(h), "MHz")
        if "--garder" in sys.argv:
            print("Valeur laissée en place. Redémarrez, puis : py outils_pc\\essai_nvml.py --lire")
            return 0
        print("Attente 10 s…")
        time.sleep(10)
    finally:
        if "--garder" not in sys.argv:
            ecrire(h, 0)
            print("Retour à l'origine → relu :", lire(h), "MHz")
        n.nvmlShutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
