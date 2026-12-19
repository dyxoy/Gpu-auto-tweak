# Vraies sorties des outils, relevées sur le PC de l'utilisateur

- **Carte :** RTX 5070, pilote 621.47, Windows 11 Pro.
- **Date :** 19/12/2026, partie 3 de TESTS_PC.md, aux réglages d'origine.
- **Source :** extraits collés par l'utilisateur depuis `resultats_partie3.txt`. Ce sont des **extraits** : le
  script n'affichait que le début ou la fin des fichiers. Ils servent à écrire et tester les adaptateurs réels
  (étape B3 de SPEC.md). Les fichiers complets restent à récupérer.

| Fichier | Outil | Contenu | Retouche |
|---|---|---|---|
| `furmark_aide.txt` | FurMark 2.10.2.0, `--help` | aide complète | tabulations remplacées par des espaces |
| `furmark_stats.txt` | FurMark, `--demo furmark-vk --width 1280 --height 720 --max-time 60 --log-gpu-data` | sortie console | « ░ » tel quel (le « ° » mal décodé par la console) |
| `furmark_scores_maxtime.csv` | FurMark, `_scores_maxtime.csv` (écrit dans le dossier de FurMark) | en-tête + 1 ligne | aucune |
| `furmark_gpu_debut.csv` | FurMark, `exports\_gpu_<date>.csv` | en-tête + 3 premières lignes (une par carte) | aucune |
| `cinebench_gpu.txt` | Cinebench 2026, `g_CinebenchGpuTest=true g_CinebenchMinimumTestDuration=1` | fin de la sortie console | espaces parasites retirés (UTF-16 lu comme UTF-8 par le script, corrigé depuis) |
| `blender_lanceur_perime.txt` | Blender Benchmark CLI 3.1.0, `blender list` | message d'erreur | lignes d'erreur PowerShell retirées |
| `memtest_vulkan_fin.txt` | memtest_vulkan 0.5.0, argument `1`, arrêté après 400 s | 15 dernières lignes de `memtest_vulkan.log` | aucune |

**À retenir :**
- **FurMark :** il voit la température de la VRAM (46 °C au repos), que NVML ne donne pas sur cette carte. Sa
  fréquence VRAM vaut le double de celle de NVML (28003 contre 14001). Le CSV mélange les lignes de toutes
  les cartes : il faut filtrer sur `gpu_name`.
- **Cinebench :** le score est sur la ligne `CB <score> (<écart>)`.
