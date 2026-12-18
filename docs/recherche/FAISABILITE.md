# Étude de faisabilité — gpu-tuner

> **Mise à jour (même jour), à la demande du propriétaire du projet :** Afterburner n'est plus utilisé. NVIDIA est réglé par **NVML**, l'interface officielle de NVIDIA fournie avec le pilote, et AMD par **ADLX**. Raisons : SPEC.md §2.1. La comparaison ci-dessous est conservée comme trace de la décision.

Date : 18 décembre 2026. Réalisée sur un serveur Linux sans Windows, sans carte graphique et sans accès aux sites des éditeurs.

## Méthode et limites

- **Lu directement** : le code source des projets cités (clonés depuis GitHub, jamais exécutés), le dépôt officiel AMD ADLX (en-têtes C++ et liaison Python), les manifestes winget officiels de Microsoft (`microsoft/winget-pkgs`), PyPI.
- **Non joignables depuis ce serveur** (refusés par le réseau de la session) : msi.com, guru3d.com, geeks3d.com, maxon.net, blender.org, gpuopen.com, steampowered.com, finalfantasyxiv.com, ocbase.com, ul.com, unigine.com, signpath.org. Les informations qui en viennent proviennent de **résultats de recherche web** (résumés, non lus en entier) ou du code de projets tiers qui pilotent ces outils. Elles sont marquées « source secondaire ».
- Rien n'a été exécuté sur Windows ni sur une carte. Tout ce qui en dépend est **« à tester sur le PC »** et figure dans `TESTS_PC.md`.

Légende : ✅ confirmé (source primaire lue) · 🟡 confirmé par source secondaire · ❌ infirmé · 🧪 à tester sur le PC

## 1. Point bloquant : contrôle de la courbe NVIDIA

### Trois voies possibles

| Voie | Ce qu'elle permet | Statut | Risques |
|---|---|---|---|
| **A. Édition des profils `.cfg` d'Afterburner** (champ `VFCurve`) puis `MSIAfterburner.exe -ProfileN` | Courbe point par point, profil visible dans Afterburner | 🟡 Format décodé par 2 projets indépendants : `farevoir/gputune` (Afterburner 4.6.6, RTX 5070 Ti, avec un fichier d'exemple) et `hekmon/aiup` (RTX 50, 127 points, version de format `0x00020000`). | Format **non documenté**, propre à une version d'Afterburner. Afterburner **réécrit le fichier en quittant** : il faut le fermer, écrire, puis le relancer à chaque essai (environ 5 s). Sur RTX 50, les points aplatis utilisent une « fausse base » (~4 830 MHz) avec un grand décalage négatif. Des bugs de verrouillage de points sur RTX 50 sont signalés sur le forum Guru3D. |
| **B. Mémoire partagée de contrôle d'Afterburner** (MACM, SDK fourni avec Afterburner) | Décalages de fréquence GPU et VRAM, limite de puissance, limite de température, ventilateurs | 🟡 L'interface existe (bibliothèque MSIAfterburner.NET, projets qui l'utilisent). | **Aucun champ de courbe tension/fréquence n'a été trouvé** dans les descriptions disponibles. Elle ne permet donc pas l'undervolting point par point. En-tête à lire sur le PC dans `Afterburner\SDK`. 🧪 |
| **C. Interfaces du pilote NVIDIA** : NVML (officielle et documentée) + NVAPI (lecture) | NVML : décalages GPU/VRAM avec leurs **plages autorisées lues dans le pilote**, verrouillage de la fréquence max (`SetGpuLockedClocks`, le mécanisme de `nvidia-smi -lgc`), limite de puissance avec ses bornes. NVAPI : lecture de la courbe et de la tension réelle. | 🟡 Utilisée en production par `minewefu/afterglow` (MIT, vérifiée sur RTX 5090) et `hekmon/aiup` pour la lecture de courbe. NVML est documentée par NVIDIA ; `nvidia-ml-py` (BSD) est la liaison Python officielle. | Undervolting par **« décalage + plafond de fréquence »** et non par courbe dessinée : le résultat sur la carte est équivalent à une courbe aplatie. La tension n'est pas lisible par NVML : il faut un appel NVAPI non documenté en lecture seule (`ClientVoltRailsGetStatus`), ou les capteurs d'Afterburner. |

### Niveau de confiance (sans PC)

- Voie A (Afterburner `.cfg`) : **environ 60 %** que l'écriture et l'application d'une courbe fonctionnent de façon fiable et répétable sur RTX 30/40 avec Afterburner 4.6.6, **environ 50 %** sur RTX 50. Point faible : la dépendance à un format non documenté et le redémarrage d'Afterburner à chaque essai.
- Voie C (NVML) : **environ 85 %** pour les décalages, le verrouillage de fréquence et la limite de puissance sur GeForce sous Windows (droits administrateur). L'API est officielle et la valeur appliquée se relit directement. **Environ 65 %** pour la lecture de la tension via NVAPI.

### Test qui tranche (détail dans TESTS_PC.md)

1. Lecture seule : lister les profils `.cfg`, lire la courbe (`VFCurve`), lire les plages NVML.
2. Écriture minime et réversible : +15 MHz par NVML, relecture, retour à 0. Puis, sur une copie de sauvegarde, une courbe aplatie dans un emplacement de profil libre, appliquée avec `-Profile5`. Vérifier la fréquence et la tension réelles sous charge, puis revenir au profil d'origine.

### Recommandation

**Voie C pendant la recherche, Afterburner (voie A) seulement pour enregistrer le résultat final**, avec sauvegarde et accord. Raisons :
- **Fiabilité** : API documentée, relecture exacte de la valeur appliquée, plages lues dans le pilote, aucun redémarrage d'Afterburner par essai.
- **Sécurité** : le processus de surveillance peut tout remettre à l'origine en un appel, sans dépendre d'Afterburner. Les réglages NVML ne survivent pas à un redémarrage (🧪 à confirmer), ce qui va dans le sens de « le PC démarre aux réglages d'origine ».
- **Afterburner reste utile** : profil final visible et modifiable par l'utilisateur, application au démarrage.

C'est une décision à valider avec toi (question n° 1), car tu avais demandé Afterburner.

## 2. AMD : Afterburner ou ADLX

| Critère | Afterburner | ADLX (interface officielle d'AMD) |
|---|---|---|
| Prise en charge RX 9000 | 🟡 « non officielle » depuis 4.6.6 (MSI ne fabrique pas de Radeon RX 9000) | ✅ Documentée : « Start from Navi4+, the maximum frequency is an offset… the GPU voltage is an offset » (`IGPUManualGFXTuning.h`) |
| Tension | 🟡 Limitée (ajoutée pour la RX 7800 XT dans 4.6.6) | ✅ `GetGPUVoltageRange`, `SetGPUVoltage`, `GetGPUVoltageDefault` |
| Plages autorisées | Non exposées | ✅ `Get…Range` pour la fréquence min/max, la tension, la VRAM, la puissance et le TDC |
| Retour à l'origine | Profil | ✅ `ResetToFactory`, `IsAtFactory` |
| Capteurs | Mémoire partagée | ✅ Fréquence GPU et VRAM, températures (GPU, point chaud, mémoire), puissance carte, tension, ventilateur (`IPerformanceMonitoring*.h`) |
| Python | — | ✅ Paquet officiel `amd-adlx` 1.0.4 sur PyPI (Windows, Python 3.10 à 3.14, licence MIT), avec une liaison des réglages manuels GFX/VRAM/puissance (`ADLXPybind/…/PyManualGraphicsTuning2.cpp`) |

**Choix : ADLX**, nettement plus fiable. 🧪 À tester : persistance après redémarrage (Adrenalin réapplique ses réglages au démarrage), comportement avec le pilote installé sans le logiciel Adrenalin, droits nécessaires.

## 3. Points de faisabilité demandés

| # | Point | Statut | Source / détail |
|---|---|---|---|
| 1 | `MSIAfterburner.exe -Profile1` à `-Profile5` | 🟡 | Utilisé par `gputune/src/gputune/apply.py` (`-Profile{n}`) ; forum Guru3D cité par Afterglow (« limited command-line switches exist (e.g. `-Profile1..5`) »). 🧪 |
| 2 | Profils `.cfg` dans `Profiles`, `VFCurve` non documenté, pas de relecture à chaud | 🟡 | `gputune/docs/afterburner-cfg.md` : fichier par GPU `VEN_10DE&DEV_…cfg`, sections `[Startup]`, `[Profile1..5]`, en-tête 12 octets puis N × (mV, MHz de base, décalage MHz) en float32. « Afterburner rewrites the file when it exits ». 🧪 |
| 3 | SDK d'Afterburner : mémoire partagée | 🟡 | Surveillance (MAHM) et contrôle (MACM) existent ; pas de courbe trouvée dans MACM. Voir §1. 🧪 lire `SDK\Include\MACMSharedMemory.h` sur le PC |
| 4a | FurMark 2 en ligne de commande | 🟡 | Page officielle « Command Line - FurMark 2 » (geeks3d.com/furmark/command-line, non lue) d'après la recherche : `--demo furmark-gl` / `furmark-vk`, `--max-time`, `--benchmark`, `--width/--height`, `--log-gpu-data` (CSV dans `exports/`). Sélection du GPU, détecteur d'artefacts et emplacement du score : 🧪 `FurMark --help` |
| 4b | Cinebench 2026 en ligne de commande | 🟡 | Code de LTT Labs (`markbench-tests/non_games/cinebench_2026`) : `Cinebench.exe g_CinebenchGpuTest=true g_CinebenchMinimumTestDuration=1`, sortie console, score lu avec la regex `^CB (\d+\.\d+) \(.+\)$`. L'EULA doit être acceptée une fois à la main. Choix du GPU : 🧪 |
| 4c | Blender Benchmark en ligne de commande | 🟡 | LTT Labs : `benchmark-launcher-cli blender download <version>`, `devices -b <version>`, `benchmark monster junkshop classroom -b <version> --device-type OPTIX|CUDA|HIP --json` ; score `stats.samples_per_minute`. L'envoi en ligne demande `--submit`, qu'on n'utilisera jamais. Téléchargement des scènes à l'avance : 🧪 |
| 5 | Cinebench et Blender sur les générations retenues | 🟡 | Cinebench 2026 GPU : NVIDIA compute capability ≥ 5.0, AMD Navi/Vega ou plus récent avec HIP, **8 Go de VRAM minimum** (TechSpot). Blender : OptiX (RTX), HIP (Radeon récentes). → Cartes de moins de 8 Go : Cinebench est remplacé par Blender et les benchmarks de jeu. 🧪 |
| 6 | memtest_vulkan : durée, sans clavier, erreurs | ✅ | Code lu (`src/main.rs`, `src/close.rs`, v0.6.90-alpha ; dernière version stable v0.5.0). **Aucune option de durée.** Passer l'index de la carte en 1er argument (`memtest_vulkan.exe 1`) rend le programme **non interactif** : pas de choix de carte, pas de « press any key ». Journal `memtest_vulkan.log` ; lignes « Error found… » et « Standard 5-minute test PASSed » ; code de sortie = bits d'état (`0x02` = erreurs détectées, `0x04` = arrêt anormal). Arrêt : signal Ctrl+Break envoyé à son groupe de processus, sinon fin forcée après un délai de grâce. 🧪 |
| 7 | PresentMon sans export du benchmark | ✅ | `README-ConsoleApplication.md` : `--process_name`, `--output_file`, `--timed`, `--terminate_after_timed`, `--stop_existing_session`, `--no_console_stats`, `--v2_metrics`. Licence MIT. |
| 8 | Identifiants winget | voir §4 | |
| 9 | ADLX depuis Python | ✅ | Paquet officiel `amd-adlx` sur PyPI, sans compilation. |
| 10 | Liaison Python NVML | ✅ | `nvidia-ml-py` 13.620.70 lu : `nvmlDeviceGet/SetGpcClkVfOffset`, `…MemClk…`, `…MinMaxVfOffset`, `nvmlDeviceSetGpuLockedClocks`, `nvmlDeviceResetGpuLockedClocks`, limites de puissance. **Défaut trouvé** : `nvmlDeviceGetClockOffsets` / `SetClockOffsets` (API R555+) ne passent pas la structure par référence et ignorent le code de retour → gpu-tuner les appellera directement par ctypes. |

## 4. Identifiants winget et sources officielles

Vérifiés dans `microsoft/winget-pkgs` (dernière version de chaque manifeste) :

| Outil | Identifiant | URL de téléchargement du manifeste | Conforme à « uniquement chez l'éditeur » ? |
|---|---|---|---|
| MSI Afterburner | `Guru3D.Afterburner` 4.6.6 | `https://ftp.nluug.nl/pub/games/PC/guru3d/...` | ❌ **Non : c'est un miroir.** Il faut télécharger depuis le lien officiel de la page MSI (🧪 relever l'URL exacte et l'empreinte). |
| FurMark 2 | `Geeks3D.FurMark.2` 2.10.2.0 | `geeks3d.com` (installateur Inno Setup) et `gpumagick.com` (zip, domaine de Geeks3D) | ✅ Oui. Licence « Proprietary ». |
| PresentMon | `Intel.PresentMon.Console` 2.6.1.0 | `github.com/GameTechDev/PresentMon/releases/...` (portable) | ✅ Oui. MIT. |
| Steam | `Valve.Steam` | `cdn.akamai.steamstatic.com` | ✅ (CDN de Valve) |
| OCCT | `OCBase.OCCT.Personal` 18.0.2 | `ocbase.com` | ✅ (facultatif, jamais installé par nous) |
| Superposition | `Unigine.SuperpositionBenchmark` 1.1 | `assets.unigine.com` | ✅ (facultatif) |
| Cinebench 2026 | **aucun paquet** (seul `Maxon.CinebenchR23` existe) | Officiel (LTT) : `mx-app-blob-prod.maxon.net/.../Cinebench2026_win_x86_64.zip` | téléchargement direct |
| Blender Benchmark CLI | **aucun paquet** | `download.blender.org/release/BlenderBenchmark2.0/launcher/benchmark-launcher-cli-3.1.0-windows.zip` | téléchargement direct |
| memtest_vulkan | **aucun paquet** | GitHub Releases de GpuZelenograd | téléchargement direct |

## 5. Benchmarks de jeu

- **Black Myth: Wukong Benchmark Tool** (Steam 3132990) : lancement par `steam://rungameid/3132990`, qualité réglée dans `b1\Saved\Config\Windows\GameUserSettings.ini` (`sg.*Quality`, `ResolutionSizeX/Y`), processus `b1-Win64-Shipping.exe`. **Aucune façon de lancer le test sans passer par le menu** : LTT Labs utilise une manette virtuelle et de l'OCR, les deux projets Wukong cliquent dans le menu. → Cas de « dernier recours » prévu dans ta demande : navigation dans le menu, puis vérification que le test a démarré (images par seconde mesurées par PresentMon sur le bon processus, charge GPU). Score : moyenne et 1 % bas mesurés par PresentMon, sans OCR. Conditions d'utilisation : 🧪 à lire sur Steam.
- **Final Fantasy XIV** : ✅ **pas besoin de clics**. Le lanceur open source `doitsujin/ffxiv-benchmark-launcher` (repris par `rankynbass/XIVBench`) exécute directement `game\ffxiv_dx11.exe SYS.Language=1 SYS.ScreenMode=… SYS.ScreenWidth=…` et lit le score dans `ffxivbenchmarklauncher.ini`, section `[SCORE]`, clés `SCORE` et `SCORE_FPSAVERAGE`. 🟡 **Nouveau** : Square Enix a publié le **7 décembre 2026** le benchmark **Evercold** (`ffxiv-evercold-bench.zip`, environ 5,3 Go, annoncé pour Windows 11 64 bits uniquement), qui remplace Dawntrail sur le site officiel. XIVBench le prend déjà en charge.
- Hardware Busters : leur suite exige une carte d'acquisition vidéo Elgato et automatise les entrées, ce qui est **inadapté** à un logiciel grand public. Seules les idées de contrôle (démarrage réel, sortie de route) sont retenues.

## 6. Licences des projets étudiés (pour réutilisation)

| Projet | Licence | Réutilisation |
|---|---|---|
| farevoir/gputune, hekmon/aiup, minewefu/afterglow, whatafunc/wukong_win_benchmark, ADLX | MIT | Code réutilisable avec mention du copyright |
| jleeh/glint, LTTLabsOSS/markbench-tests | GPL-3.0 | Réutilisable seulement si gpu-tuner est en GPL-3.0 |
| Hardware-Busters suite | Apache-2.0 | Compatible GPL-3.0, pas GPL-2.0 |
| memtest_vulkan | zlib | Outil externe, non inclus |
| PresentMon | MIT | Outil externe, non inclus |
| Anarrikot/Benchmark | **aucune licence** | Lecture seule ; **aucune réutilisation** |
| doitsujin/ffxiv-benchmark-launcher, rankynbass/XIVBench | **pas de fichier de licence** | Lecture seule ; on ne réutilise que des faits (noms de paramètres du jeu) |

## 7. Signature de code gratuite

🟡 **SignPath Foundation** signe gratuitement les projets open source : licence OSI, aucun composant propriétaire, compilation automatisée (GitHub Actions), double authentification pour l'équipe, politique de signature publiée, approbation manuelle de chaque version. Le certificat est au nom de « SignPath Foundation ». Admission sur dossier, non garantie. Alternative payante : Certum Open Source (environ 25 à 49 € par an, source secondaire). Pas de prix fiable trouvé pour Azure Trusted Signing.

## Sources web (résultats de recherche, non lus en entier)

- FurMark 2, ligne de commande : https://geeks3d.com/furmark/command-line/ — 2.10.2 : https://geeks3d.com/20251016/furmark-2-10-gpu-stress-test-and-graphics-benchmark/
- Cinebench 2026 : https://www.techspot.com/downloads/7820-cinebench-r26.html
- Blender CLI : https://devtalk.blender.org/n/blender-benchmark-launcher-cli-and-documentation/11225
- Afterburner 4.6.6 et RDNA 4 : https://www.club386.com/msi-afterburner-gets-unofficial-support-for-radeon-rx-9000-series-gpus/ , https://videocardz.com/newz/msi-afterburner-4-6-6-released-first-stable-update-in-over-two-years
- FFXIV Evercold : https://www.rpgsite.net/news/21864-final-fantasy-xiv-evercold-benchmark-download-size-ff14-expansion-pc-steam , https://na.finalfantasyxiv.com/benchmark/index.html
- SignPath : https://signpath.org/terms.html
- EULA 3DMark (automatisation interdite en édition gratuite) : https://benchmarks.ul.com/eula
