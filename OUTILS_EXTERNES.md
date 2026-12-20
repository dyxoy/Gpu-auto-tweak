# Outils externes

gpu-tuner **ne copie ni ne redistribue** aucun de ces outils. Ils sont téléchargés chez leur éditeur, après votre accord, vérifiés (empreinte SHA-256, et signature de l'éditeur quand elle existe), puis lancés comme programmes séparés. Chacun reste soumis à sa propre licence, que vous acceptez auprès de son éditeur.

Les versions exactes, les adresses et les empreintes testées sont dans `donnees/outils.toml` (rempli à l'étape B5 de SPEC.md, d'après TESTS_PC.md).

| Outil | Éditeur | Rôle dans gpu-tuner | Source | Licence | Installé par défaut |
|---|---|---|---|---|---|
| NVIDIA NVML (bibliothèque) | NVIDIA | Réglages et capteurs NVIDIA | Fournie avec le pilote NVIDIA ; liaison Python officielle `nvidia-ml-py` (PyPI) | Pilote : licence NVIDIA ; liaison : BSD | Rien à installer |
| FurMark 2 | Geeks3D | Charge lourde, chaleur, puissance, artefacts | winget `Geeks3D.FurMark.2` (geeks3d.com) | Propriétaire, gratuit | Oui |
| Blender Benchmark (CLI) | Blender Foundation | Score GPU principal, ray tracing | download.blender.org | GPL (Blender) ; scènes : à confirmer | Oui |
| memtest_vulkan | GpuZelenograd | Erreurs de mémoire vidéo | Version officielle v0.5.0 sur GitHub (compte GpuZelenograd), téléchargée automatiquement ; programme vérifié par son empreinte | zlib | Oui |
| PresentMon (console) | Intel | Images par seconde et régularité | winget `Intel.PresentMon.Console` (GitHub Intel) | MIT | Oui |
| AMD ADLX (bibliothèque) | AMD | Réglages et capteurs AMD | Fourni avec le pilote AMD ; liaison Python `amd-adlx` (PyPI) | MIT | Rien à installer |
| Black Myth: Wukong Benchmark Tool | Game Science | Charge de jeu avec ray tracing | Steam (app 3132990), compte Steam requis | Accord Steam + EULA | Proposé, décochable |
| Final Fantasy XIV Evercold / Dawntrail Benchmark | Square Enix | Charge de jeu modérée | Site officiel Final Fantasy XIV uniquement | Accord de licence Square Enix | Proposé, décochable |
| MSI Afterburner et autres logiciels de réglage | divers | **Non utilisés.** S'ils sont installés, ils doivent être fermés pendant la recherche | — | — | Non |
| 3DMark, OCCT, Unigine Superposition | UL, OCBase, UNIGINE | Validation finale guidée (lancés par vous) | Jamais installés par gpu-tuner | Propriétaires ; automatisation réservée aux éditions payantes | Non (détectés s'ils sont présents) |

Cinebench 2026 (Maxon) a été retiré le 20/12/2026 : il faisait presque doublon avec Blender et sa licence devait être acceptée à la main dans le logiciel lui-même, ce qui empêchait une installation entièrement automatique.

Vérifications de licence (installation automatisée et usage personnel) : voir SPEC.md §11.1. Les points marqués « à tester » y sont vérifiés sur un vrai PC avant la première version.
