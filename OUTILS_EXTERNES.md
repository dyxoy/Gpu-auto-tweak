# Outils externes

Gpu-auto-tweak pilote des outils de test reconnus, lancés comme programmes séparés. Rien n'est à accepter ni à télécharger soi-même : pendant l'installation (ou à la première recherche, si Internet manquait), ce qui manque est téléchargé **chez l'éditeur**, vérifié par son empreinte SHA-256, puis installé dans `…\gpu-tuner\outils_externes`. Chaque outil reste soumis à sa propre licence (voir `donnees/LICENCES_OUTILS.txt`). La désinstallation de Gpu-auto-tweak efface aussi ce dossier.

Les versions exactes, les adresses et les empreintes sont dans `donnees/outils.toml`. Une version plus récente d'un outil n'est utilisée qu'après mise à jour de ce fichier dans une nouvelle version de Gpu-auto-tweak.

| Outil | Éditeur | Rôle dans Gpu-auto-tweak | Source | Licence | Comment il arrive |
|---|---|---|---|---|---|
| NVIDIA NVML (bibliothèque) | NVIDIA | Réglages et capteurs NVIDIA | Fournie avec le pilote NVIDIA ; liaison Python officielle `nvidia-ml-py` | Pilote : licence NVIDIA ; liaison : BSD | Rien à installer |
| AMD ADLX (bibliothèque) | AMD | Lecture des cartes AMD (pas encore de réglage dans la version publiée) | Fournie avec le pilote AMD ; liaison Python `amd-adlx` | MIT | Rien à installer |
| FurMark 2 | Geeks3D | Charge lourde et constante, chaleur, puissance | geeks3d.com | Propriétaire, gratuit | Téléchargé pendant l'installation |
| Blender Benchmark (ligne de commande) | Blender Foundation | Score GPU principal, ray tracing | download.blender.org | GPL (Blender) | Téléchargé pendant l'installation |
| memtest_vulkan | GpuZelenograd | Erreurs de mémoire vidéo | Version officielle v0.5.0 (compte GitHub de l'éditeur) | zlib | **Inclus dans l'installateur** (redistribution permise) |
| SuperTuxKart 1.5 | SuperTuxKart Team | Charge de jeu : course de référence rejouée | Version officielle 1.5 (compte GitHub de l'éditeur), environ 1 Go | GPL v3 ; données GPL, CC-BY, CC-BY-SA, domaine public | Téléchargé pendant l'installation ; **facultatif** : s'il manque, la recherche se fait sans la phase de jeu |
| MSI Afterburner et autres logiciels de réglage | divers | **Non utilisés.** Ils doivent être fermés pendant la recherche | — | — | Jamais |
| 3DMark, OCCT, Unigine Superposition | UL, OCBase, UNIGINE | Validation finale que vous pouvez lancer vous-même | — | Propriétaires ; automatisation réservée aux éditions payantes | Jamais installés par Gpu-auto-tweak |

Outils écartés :
- **Cinebench 2026** (Maxon), retiré le 20/12/2026 : il faisait presque doublon avec Blender, et sa licence devait être acceptée à la main dans le logiciel.
- **Final Fantasy XIV Evercold / Dawntrail Benchmark** (Square Enix), écarté le 21/12/2026 : sa licence limite l'usage au test du jeu Final Fantasy XIV et doit être acceptée sur le site.
- **Black Myth: Wukong Benchmark Tool** : non utilisé, il demande un compte Steam.
- **PresentMon** (Intel) : Gpu-auto-tweak sait lire ses fichiers, mais SuperTuxKart mesure lui-même ses images par seconde ; il n'est donc pas installé.

Vérifications de licence : voir SPEC.md §11.1. Le téléchargement et l'installation réels sont à tester sur le PC.
