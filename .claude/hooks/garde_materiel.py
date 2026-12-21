#!/usr/bin/env python3
"""Hook PreToolUse de développement : empêche Claude de toucher au matériel.

Bloque toute commande Bash qui lancerait un outil de stress ou de réglage,
écrirait un réglage par NVML / NVAPI / ADLX, lancerait gpu-tuner avec
--hardware, installerait un outil externe, ou exécuterait les scripts de
test destinés au PC. Le développement se fait uniquement en mode simulé.

Entrée : JSON du hook sur stdin. Sortie : décision « deny » en JSON.
"""

from __future__ import annotations

import json
import re
import sys

REGLES: list[tuple[str, str]] = [
    (r"\bnvidia-smi\b", "nvidia-smi (outil de réglage NVIDIA)"),
    (r"msi\s*afterburner|msiafterburner|afterburner\.exe|rtcore", "MSI Afterburner"),
    (r"precisionx|gputweak|adrenalin|radeonsoftware", "logiciel de réglage constructeur"),
    (r"furmark|kombustor|cinebench|memtest_vulkan|presentmon|\bocct\b|3dmark|superposition"
     r"|benchmark-launcher-cli|ffxiv|b1-win64-shipping|steam://|\bsupertuxkart(\.exe)?\b",
     "outil de stress ou de benchmark réel"),
    (r"\bnvml\w*(set|reset)\w*|\bnvmlDevice(Set|Reset)", "écriture de réglage NVML"),
    (r"nvapi64|libnvidia-api|\bnvapi_\w*|SetClockBoostTable|SetPstates20", "appel NVAPI"),
    (r"amdadlx|import\s+adlx|from\s+adlx|\badlx\b[^\n]*\b(Set[A-Z]\w*|ResetToFactory)\b",
     "appel ADLX réel"),
    (r"--hardware\b|--materiel-reel\b", "mode matériel réel de gpu-tuner"),
    (r"\bwinget\b|\bchoco(latey)?\b|\bscoop\s+install|\bmsiexec\b", "installation d'outil externe"),
    (r"\boutils\s+installer\b", "installation réelle des outils par gpu-tuner"),
    (r"outils_pc[/\\]", "script de test réservé au PC de l'utilisateur"),
]


def decision(commande: str) -> str | None:
    for motif, nom in REGLES:
        if re.search(motif, commande, flags=re.IGNORECASE):
            return nom
    return None


def main() -> int:
    try:
        donnees = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if donnees.get("tool_name") != "Bash":
        return 0
    commande = str(donnees.get("tool_input", {}).get("command", ""))
    motif = decision(commande)
    if motif is None:
        return 0
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": (
                f"Bloqué par la garde de développement gpu-tuner : {motif}. "
                "En développement, seul le mode simulé est permis ; le vrai matériel "
                "est réservé à l'utilisateur (option --hardware lancée par lui)."
            ),
        }
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
