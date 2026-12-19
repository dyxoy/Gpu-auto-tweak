"""Diagnostic en LECTURE SEULE pour TESTS_PC.md (test 5), depuis les sources.

Ce script ne modifie aucun réglage. Il lit, par gpu_tuner/materiel/lecture_pc.py (le même code que la
commande `gpu-tuner-cli tests-pc` de l'installateur) :
- par NVML (interface officielle NVIDIA) : carte, pilote, fréquences, températures,
  puissance et ses bornes, décalages de fréquence et leurs plages ;
- par NVAPI (appel non documenté, lecture seule) : tension actuelle du GPU.

Statut : NON TESTÉ sur Windows (écrit sur un serveur sans GPU). À tester sur le PC.
Usage (PowerShell) :  py outils_pc\\lecture_seule.py
Résultat : affiché à l'écran et écrit dans resultats_lecture.json (sans numéro de série).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lancé depuis les sources, sans installation

from gpu_tuner.materiel.lecture_pc import lecture_seule  # noqa: E402

texte = json.dumps(lecture_seule(), indent=2, ensure_ascii=False)
print(texte)
Path("resultats_lecture.json").write_text(texte, encoding="utf-8")
print("\nRésultat enregistré dans resultats_lecture.json")
