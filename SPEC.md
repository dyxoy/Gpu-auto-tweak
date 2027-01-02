# SPEC — Gpu-auto-tweak (anciennement gpu-tuner)

> **Nom** (21/12/2026, demande de l'utilisateur) : le logiciel s'affiche « Gpu-auto-tweak » (fenêtres, notifications, installateur, menu Démarrer, rapport). Les noms techniques restent `gpu-tuner` : paquet `gpu_tuner`, exécutables `gpu-tuner*.exe`, commande `gpu-tuner`, dossier des résultats, tâches planifiées et `AppId` de l'installateur (une mise à jour remplace l'ancienne installation et retrouve résultats et réglages). Le reste de ce document garde l'ancien nom.

Version de la spécification : 1.0 (18 décembre 2026)
Statut : spécification validée par questions/réponses. Aucune ligne de l'application n'est encore écrite.

Légende utilisée partout : ✅ confirmé · 🟡 source secondaire · ❌ infirmé · 🧪 **à tester sur le PC** (voir `TESTS_PC.md`)

---

## 1. Résumé

gpu-tuner est un **chef d'orchestre** open source pour Windows 10 et 11. Il trouve le **meilleur réglage validé** d'une carte graphique NVIDIA GeForce ou AMD Radeon dédiée. Il ne réimplémente ni l'overclocking ni les benchmarks : il pilote des interfaces et des outils externes, lit leurs résultats, décide si c'est stable, ajuste et recommence.

Le résultat s'appelle toujours **« meilleur réglage validé »**, jamais « réglage parfait » : aucun test ne garantit la stabilité dans tous les jeux.

## 2. Résultats de faisabilité

Le détail, les sources et les extraits de code sont dans `docs/recherche/FAISABILITE.md`. Synthèse :

| Point | Statut | Conclusion |
|---|---|---|
| Courbe NVIDIA via profils `.cfg` d'Afterburner | ❌ écarté | Format non documenté, décodé seulement par 2 petits projets ; Afterburner réécrit le fichier en quittant et doit être redémarré à chaque essai. Confiance ~60 %, jugée insuffisante. |
| Courbe NVIDIA via NVML (+ NVAPI en lecture) | 🟡 confiance ~85 % | API officielle, plages lues dans le pilote, relecture exacte. Undervolting par « décalage + plafond de fréquence ». Tension lue par NVAPI (non documenté, lecture seule, ~65 %). |
| **Décision NVIDIA** | — | **NVML, l'interface officielle de NVIDIA, installée avec chaque pilote.** Afterburner n'est plus utilisé (voir §2.1). |
| AMD : ADLX contre Afterburner | ✅ | **ADLX retenu** (interface officielle d'AMD, celle qu'utilise le logiciel Adrenalin) : interface officielle, plages, `ResetToFactory`, capteurs, paquet Python officiel `amd-adlx` (MIT). Afterburner ne prend en charge les RX 9000 que de façon « non officielle ». |
| Afterburner : `-Profile1..5`, mémoire partagée (MACM) | 🟡 | Existent, mais sans réglage de courbe trouvé dans MACM. Sans objet depuis l'abandon d'Afterburner. |
| FurMark 2 en ligne de commande | 🟡 | `--demo furmark-gl|furmark-vk`, `--max-time`, `--benchmark`, `--log-gpu-data` ; sélection du GPU et détecteur d'artefacts 🧪 |
| Cinebench 2026 en ligne de commande | — | **Retiré le 20/12/2026** (choix de l'utilisateur) : son EULA s'accepte à la main dans l'outil, ce qui empêche une installation entièrement automatique, et il fait presque doublon avec Blender. Il marchait (§9.5). |
| Blender Benchmark CLI | 🟡 | `benchmark … --device-type OPTIX|CUDA|HIP --json` ; envoi en ligne seulement avec `--submit`, jamais utilisé. |
| memtest_vulkan | ✅ (code lu) | Pas d'option de durée ; `memtest_vulkan.exe <index>` = non interactif ; journal `memtest_vulkan.log` ; bits d'erreur dans le code de sortie. Arrêt par Ctrl+Break, sinon fin forcée. |
| PresentMon console | ✅ (README lu) | `--process_name`, `--output_file`, `--timed`, `--terminate_after_timed`, `--stop_existing_session`. |
| Identifiants winget | ✅ / ❌ | FurMark 2, PresentMon, Steam : conformes. Afterburner : le paquet winget pointe vers un miroir (ftp.nluug.nl) — sans objet, Afterburner n'est plus installé. Pas de paquet pour Blender Benchmark CLI ni memtest_vulkan → téléchargement direct chez l'éditeur. |
| ADLX depuis Python | ✅ | `pip install amd-adlx` (wheels Windows, Python 3.10 à 3.14). |
| FFXIV sans clic | ✅ (code lu) | Lancement direct de `game\ffxiv_dx11.exe SYS.…=…`, score dans `ffxivbenchmarklauncher.ini` `[SCORE]`. **Evercold** (7 déc. 2026, Windows 11) et **Dawntrail** pris en charge. |
| Wukong sans clic | ❌ | Impossible : démarrage par le menu → navigation automatisée en dernier recours, si les conditions d'utilisation ne l'interdisent pas (🧪). |
| Signature de code gratuite | 🟡 | SignPath Foundation existe (sur dossier). **Décision : pas de signature** ; empreintes SHA-256 publiées. |

### 2.1 Pourquoi plus d'Afterburner

Afterburner est le logiciel le plus connu, mais pour un programme qui doit régler la carte automatiquement, des centaines de fois, il est moins fiable que **les interfaces des fabricants eux-mêmes** :

- **NVIDIA → NVML**, la bibliothèque officielle et documentée de NVIDIA, installée avec chaque pilote (c'est elle qu'utilise l'outil `nvidia-smi` de NVIDIA). Elle donne les plages autorisées par le pilote, applique les décalages, le plafond de fréquence et la limite de puissance, et relit exactement ce qui est appliqué. Le pilote refuse lui-même toute valeur hors de ses limites.
- **AMD → ADLX**, l'interface officielle d'AMD, celle du logiciel Adrenalin.

Avantages concrets : rien de plus à installer, pas de format de fichier deviné, pas de redémarrage d'un logiciel tiers à chaque essai, et un retour à l'origine en un seul appel, ce qui rend le processus de surveillance plus sûr. Les autres logiciels connus ont été écartés : EVGA Precision X1 n'est plus suivi depuis qu'EVGA a quitté le marché des cartes graphiques (2022), ASUS GPU Tweak III et les outils des autres fabricants n'ont pas de ligne de commande, l'application NVIDIA ne propose que son propre réglage automatique, et NVIDIA Profile Inspector n'est plus guère maintenu.

Les petits projets étudiés (Afterglow, aiup) utilisent déjà NVML et NVAPI ; Afterglow l'a vérifié sur une RTX 5090. Cela reste une source secondaire, d'où le §9.4.

### 2.2 Règles de contrôle du matériel (décision du 18 décembre 2026)

**NVIDIA, deux niveaux derrière la même interface `PiloteGPU` :**

1. **NVML (par défaut)**, documentée par NVIDIA : décalage de fréquence GPU et VRAM, plafond de fréquence (`nvmlDeviceSetGpuLockedClocks`), limite de puissance, capteurs. L'undervolting s'obtient en combinant **un décalage positif et un plafond** : la carte atteint la même fréquence à un point plus bas de sa courbe, donc avec moins de tension. Les 3 modes fonctionnent ainsi (§8.1).
   **Fonctions de décalage (correction du 19 décembre 2026, d'après le test de la RTX 5070, §9.5)** : d'abord les fonctions récentes `nvmlDeviceGetClockOffsets` / `nvmlDeviceSetClockOffsets` (pilotes R555 et plus récents, structure `nvmlClockOffset_t` version 1, état de performance P0), ensuite seulement les anciennes `nvmlDevice…ClkVfOffset` en secours. Sur la RTX 5070 (pilote 621.47), les anciennes répondent « Not Supported » et les récentes donnent −1000/+1000 MHz (GPU) et −2000/+6000 (VRAM). La liaison Python officielle passe la structure sans `byref` et ignore le code de retour : ces deux fonctions sont donc appelées par leur pointeur, avec `byref`, et leur code de retour est vérifié. La famille retenue est affichée par le diagnostic.
2. **Courbe point par point par les fonctions privées de NVAPI** : facultative, marquée « expérimental », **désactivée par défaut**, activée seulement si la carte et le pilote répondent correctement à une lecture préalable. **Partie B uniquement.** Aucune structure ni aucun identifiant n'est inventé ; ceux qui seront utilisés viennent des sources ci-dessous et seront revérifiés sur le PC :

| Fonction NVAPI | Identifiant | Source |
|---|---|---|
| `NvAPI_GPU_GetClockBoostMask` | `0x507B4B59` | Afterglow, `docs/research/driver-apis.md` (MIT), d'après Demion/nvapioc |
| `NvAPI_GPU_GetVFPCurve` | `0x21537AD4` | idem |
| `NvAPI_GPU_GetClockBoostTable` / `SetClockBoostTable` | `0x23F1B133` / `0x0733E009` | idem (lecture et écriture vérifiées par Afterglow sur RTX 5090, pilote 616.56) |
| `NvAPI_GPU_ClientVoltRailsGetStatus` (tension, lecture seule) | `0x465F9BCF` | idem, et LibreHardwareMonitor (MPL-2.0) |

**Règles communes (NVIDIA et AMD) :**
- **Aucun pilote noyau**, ni fourni ni installé : seulement les bibliothèques livrées avec le pilote de la carte (NVML, NVAPI, ADLX). Une seule exception, en lecture : PawnIO, pour le point chaud des RTX 50, posé au début d'une recherche et retiré à la fin ou à la pause (§10.4 bis). Il n'écrit rien dans la carte, et une recherche marche aussi sans lui.
- **Au démarrage, le logiciel interroge ce que la carte et le pilote permettent.** Une fonction absente ou refusée désactive l'option correspondante avec une explication, **sans essai à l'aveugle**.
- **Bornes** : la plus stricte entre les plages déclarées par la carte et nos propres bornes (§12).
- **Unités** : les décalages de fréquence n'ont pas forcément la même unité selon l'outil ou le système (par exemple la VRAM, souvent comptée en fréquence « effective » doublée sous Linux, et le delta de la table NVAPI en kHz ou kHz × 2 selon la génération, d'après Afterglow). Le logiciel **mesure** l'unité de la VRAM avant d'en régler la fréquence : petit décalage, relevé de la fréquence mémoire sous charge, rapport calculé ; s'il est incohérent, le réglage de la VRAM est désactivé avec une explication.
- **Relecture** : chaque valeur est relue après l'écriture. Si elle diffère de la demande, les réglages d'origine sont remis et l'essai est classé **non concluant**. Exception connue : NVML ne permet pas de relire le plafond de fréquence (Afterglow le signale aussi) ; il est vérifié par la fréquence mesurée en charge légère, et l'interface l'indique.
- **Ne jamais mélanger** le décalage global NVML et la courbe point par point NVAPI dans un même essai : ils partagent la même table dans le pilote (observation d'Afterglow).
- **Tension** : NVML ne la donne pas. Si elle est indisponible, le rapport le dit et le gain est jugé par les **watts et les performances**. **Une tension estimée n'est jamais affichée comme une mesure.**
- **Démarrage de Windows** : les réglages NVML disparaissent au redémarrage (sécurité). Une fois le réglage validé, et **seulement si l'utilisateur l'accepte**, une tâche de démarrage le réapplique. Elle **ne le fait pas** après un arrêt anormal ni après une mise à jour du pilote ou un changement de carte : elle demande alors une nouvelle validation. Sur AMD, la même tâche vérifie au démarrage que les réglages ADLX correspondent au profil validé, et remet l'usine dans les mêmes cas.
- **Afterburner n'est ni nécessaire ni installé.** S'il tourne, ou tout autre outil de réglage, le logiciel demande de le fermer avant de commencer et **ne modifie jamais ses profils**.
- **Transparence** : l'interface montre en clair les valeurs **d'origine**, **demandées** et **réellement appliquées**, et garde un **journal de chaque écriture**.

**Mode développement et mode publié :**
- Pendant le développement, le **mode simulé est le mode par défaut**. Le vrai matériel exige l'option `--hardware` **et** une confirmation tapée au clavier. Ce mode est lancé par l'utilisateur, jamais par l'assistant de développement ni par les tests automatiques.
- Dans la version publiée, l'interface utilise le vrai matériel. L'écran de confirmation à l'ouverture a été retiré le 21/12/2026 (demande de l'utilisateur : celui qui installe sait ce que fait le logiciel) ; « Avant de commencer » (durée, ne pas utiliser le PC) reste avant chaque recherche, et l'avertissement avant un réglage non testé aussi. Depuis le 20/12/2026 (demande de l'utilisateur : « une app full »), toutes les versions compilées par la publication, pré-versions `-demoN` comprises, sont des éditions publiées ; la carte simulée ne reste que dans la version de développement (tests, démo en ligne de commande).

## 3. Périmètre

### Dans le périmètre (v1)

- Windows 10 22H2 et Windows 11, 64 bits.
- Une carte dédiée NVIDIA ou AMD prise en charge (§4). S'il y en a plusieurs de la même marque, l'utilisateur choisit (ligne de commande) ; une NVIDIA passe avant une AMD ; les GPU intégrés sont ignorés.
- Les 3 modes (§7), une recherche automatique déterministe, une validation finale automatique, une validation guidée facultative.
- Un installateur unique qui installe aussi les outils externes manquants (§11).
- Une interface en ligne de commande, puis une interface graphique, dans la langue de Windows (28 langues, §15 ter).
- Rapport avant/après, export anonymisé.
- Deux GPU simulés (NVIDIA, AMD) pour développer et tester sans matériel.
- Une couche IA facultative, **locale uniquement**, désactivée par défaut (§14).

### Hors périmètre

- Augmentation de tension, déverrouillage de surtension, flash de BIOS, modification des protections.
- Overclocking du processeur ou de la RAM système.
- GPU Intel Arc, GPU intégrés, cartes NVIDIA antérieures à Turing, cartes AMD antérieures à RDNA2.
- Linux et macOS.
- Toute donnée envoyée en ligne. Pas de mise à jour sans accord : le logiciel montre qu'une nouvelle version existe, et ne l'installe qu'après un clic (§15 bis).
- Contournement des limites des éditions gratuites (3DMark, OCCT, Superposition), y compris par simulation de clics.
- Mesures par OCR ou capture vidéo.

## 4. Générations prises en charge

| Marque | Prises en charge | Raisons | Refusées (explication affichée, rien n'est modifié) |
|---|---|---|---|
| NVIDIA | **Turing et plus récent** : GTX 16, RTX 20, RTX 30, RTX 40, RTX 50 | Toujours couvertes par les pilotes actuels ; décalages et verrouillage de fréquence par NVML ; OptiX dans Blender (RTX) ou CUDA (GTX 16). | Pascal et plus ancien (pilotes plus mis à jour, pas de courbe moderne), GPU de portable dont les plages de décalage lues valent 0, cartes professionnelles. |
| AMD | **RDNA2 et plus récent** : RX 6000, RX 7000, RX 9000 | Réglage par `IADLXManualGraphicsTuning2` (fréquence min/max et tension ; décalages sur RDNA4), HIP dans Blender. | RDNA1, Vega et plus ancien (ancienne interface par états, peu de tests possibles), portables si `IsSupportedManualGFXTuning` renvoie faux. |

La détection se fait **toujours par ce que le pilote déclare** (identifiant PCI, interfaces et plages disponibles). Aucun modèle de carte n'est codé en dur. Le tableau des générations sert seulement au message affiché.

**Statut « expérimental »** : toute génération qui n'apparaît pas dans `donnees/validations.toml` (générations validées sur du vrai matériel, alimenté par les rapports de la communauté) porte le bandeau « expérimental » dans l'interface et dans le rapport. Au départ, ce fichier est vide. Le premier essai réel est prévu sur NVIDIA.

## 5. Un logiciel ou deux

**Choix : option A, un seul logiciel.**

| Critère | A. Un logiciel, un module par marque | B. Deux logiciels + bibliothèque commune |
|---|---|---|
| Fiabilité | Moteur, critères et tests communs, testés une seule fois sur les deux GPU simulés. | Même code commun, mais deux chaînes de publication à garder synchronisées. |
| Sécurité | Le module de sécurité existe une fois et sert aux deux marques. | Possible aussi, mais deux exécutables à auditer, avec un risque de décalage de versions. |
| Installation | Un installateur ; seules les dépendances de la marque détectée sont chargées (NVML ou ADLX). | L'utilisateur doit choisir le bon logiciel ; un PC qui change de carte doit en réinstaller un autre. |
| Taille | `amd-adlx` + `nvidia-ml-py` < 10 Mo au total | Gain négligeable |

Aucun avantage concret de B n'a été trouvé. Chaque marque a son **module matériel** et sa **stratégie de recherche** propres (§8), qui ne se traduisent pas l'une dans l'autre.

## 6. Licence du projet et distribution

- **Licence : GPL-3.0-only** (ton choix). En clair : tout le monde peut utiliser, étudier, modifier et redistribuer gpu-tuner gratuitement, mais une version modifiée distribuée doit rester sous GPL-3.0 avec son code source. MIT aurait permis d'en faire un logiciel fermé.
- **Compatibilité des bibliothèques** (versions PyPI vérifiées le 18 déc. 2026) :

| Bibliothèque | Licence | Compatible GPL-3.0 |
|---|---|---|
| nvidia-ml-py 13.620.70 | BSD | ✅ |
| amd-adlx 1.0.4 | MIT | ✅ |
| PySide6 6.12 (interface graphique) | LGPL-3.0 / GPL | ✅ |
| psutil 7.2 | BSD-3-Clause | ✅ |
| pywin32 312 | PSF | ✅ |
| pydantic 2.14 | MIT | ✅ |
| tomli-w | MIT | ✅ |
| PyInstaller 6.22 (outil de compilation, non inclus) | GPL-2.0+ avec exception pour les programmes produits | ✅ |
| Inno Setup (installateur, outil) | licence Inno Setup, usage gratuit | ✅ |
| pytest, hypothesis, ruff (développement) | MIT / MPL-2.0 / MIT | ✅ |

- Code repris de projets MIT (gputune, aiup, afterglow) : permis, avec mention du copyright d'origine dans `NOTICE`. Code des suites GPL-3.0 (markbench-tests) : permis grâce au choix GPL-3.0. Projets sans licence (Anarrikot/Benchmark, ffxiv-benchmark-launcher, XIVBench) : **aucune réutilisation de code**, seulement des faits techniques.
- **Outils externes** : jamais copiés dans le dépôt ni dans l'installateur ; téléchargés chez l'éditeur et lancés comme programmes séparés ; chacun garde sa licence (`OUTILS_EXTERNES.md`).
- **Publication** : GitHub Actions (`windows-latest`) compile sur un tag `v*` : tests, PyInstaller (mode dossier), Inno Setup, puis publie `Gpu-auto-tweak-setup-X.Y.Z.exe` et `SHA256SUMS.txt`. **Pas de signature de code** : le README explique l'avertissement SmartScreen et comment vérifier l'empreinte (`Get-FileHash`).
- **Aucune donnée envoyée sans clic** (partage volontaire des gains : §15 bis, « Résultats de la communauté ») : le logiciel ne contacte Internet que pour télécharger les outils listés et pour demander à GitHub, une fois par ouverture de la fenêtre, la liste des versions publiées et les résultats partagés, relus au début d'une recherche (aucune information sur le PC n'est envoyée). Rapport exportable anonymisé (§13).
- Fichiers du dépôt : `README.md`, `LICENSE`, `NOTICE`, `OUTILS_EXTERNES.md`, `CONTRIBUTING.md`, `.github/ISSUE_TEMPLATE/rapport_bug.yml`, `.github/ISSUE_TEMPLATE/carte_validee.yml`.

## 7. Définition des 3 modes

Notations : **origine** = état du pilote au début, après sauvegarde, ramené aux valeurs d'usine si l'utilisateur l'accepte (§16, cas 14) ; **référence** = mesures à l'origine (§9.1) ; **T** = variation normale du score (§10.1).

En une phrase (choix de l'utilisateur, 18 décembre 2026) :
- **mode 1, OC** : plus de performances, plus de chaleur ;
- **mode 2, OC + UV** : même chaleur, plus de performances ;
- **mode 3, UV** : mêmes performances, moins de chaleur.

Réglages communs à tous les modes (modifiables) : température max (§10.4), limite de puissance (mode 1 : **relevée au maximum autorisé par le fabricant** par défaut, `--autoriser-puissance N` pour la limiter à +N %, 0 pour la garder ; modes 2 et 3 : toujours celle d'origine), bornes de recherche (intersection avec les plages du pilote), outils de test, durée (rapide / normale / approfondie).

### Mode 1 — Overclocking seul

Objectif : **plus de performances, plus de chaleur**. Performances maximales, limite de puissance relevée au maximum du fabricant, sans abaisser la tension et sans dépasser la plage de tension d'origine. Si la validation longue dépasse la température max, c'est la limite de puissance qui redescend (de moitié vers l'origine, 3 fois au plus), pas la fréquence : une carte bridée par la puissance chaufferait autant.

| | NVIDIA | AMD |
|---|---|---|
| Réglé | Décalage de fréquence GPU (toute la courbe), décalage VRAM | Fréquence max GPU (absolue sur RDNA2/3, décalage sur RDNA4), fréquence max VRAM, option « timings rapides » si le pilote l'expose |
| Interdit | Tout décalage de tension (`CoreVoltageBoost` = origine), verrouillage de fréquence (sauf case « Undervolting », ci-dessous) | Toute tension supérieure à l'origine ; la tension reste à l'origine (sauf même case) |
| Retenu | Réglage stable au meilleur score moyen ; une hausse de fréquence qui n'apporte pas au moins T de score en 2 pas (gain compté sur les deux ensemble, 23/12/2026) n'est pas poursuivie | Idem. Sur AMD, la fréquence max ne sert que si la carte l'atteint (§10.3) |

**Limite de puissance fixée par le BIOS de la carte** (demande de l'utilisateur, 30/12/2026) : elle est respectée, et n'annule jamais la recherche.

- Maximum du fabricant déjà atteint à l'origine (RTX 5070 de l'utilisateur : 250 W) ou limite non réglable : la recherche se fait avec la limite d'origine.
- Limite relevée refusée, ou baissée sans rien dire (le pilote annonce plus que ce que le BIOS permet) : après 3 essais identiques, la limite permise devient le maximum (`Session._respecter_puissance`) et la recherche reprend avec elle. Le refus est dans le journal (`puissance_max`) : il n'est pas redemandé à la reprise.
- À la même consommation, le décalage relève toute la courbe : la carte tourne plus vite pour autant de watts. Une carte que cette limite empêche d'atteindre la fréquence visée est jugée sur sa stabilité et son score (§10.3).
- Limite si basse que même la charge légère est freinée : l'essai se termine par le contrôle de la mémoire, la charge qui consomme le moins, pour vérifier aussi le haut de la courbe.

En simulation, 24 cartes par cas : BIOS qui refuse ou qui baisse la limite, 0 recherche réussie avant, 24 après, +4,7 % de score en moyenne à consommation égale ; carte très bridée au maximum du fabricant, 0 avant, 24 après, +5,4 %. À tester sur le PC.

**Menu « Options » du mode 1** (demande de l'utilisateur, 31/12/2026) : au-dessus de « LANCER », il se déplie sur place, sans nouvelle fenêtre. Une case par partie de la recherche, chacune avec un petit « i » dont la bulle s'affiche au survol. Au départ : cœur et mémoire cochés, undervolting décoché. Aucune case cochée : « LANCER » est grisé.

- **Cœur (GPU)** décoché (`--coeur non`) : le cœur ne dépasse pas sa fréquence d'origine, et la limite de puissance reste celle d'origine. Les bornes l'interdisent aussi (`calculer_bornes(coeur=False)`).
- **Mémoire (VRAM)** décochée (`--vram non`) : elle reste à l'origine et n'est pas cherchée.
- **Undervolting sans le cœur** (`Options.undervolting_seul`) : tension la plus basse à la fréquence d'origine, comme dans le mode 3, avec les mêmes mesures plus précises (`Options.sans_perte`). Gardé dès qu'il ne perd pas de performances ; s'il n'y a rien à baisser, la recherche continue avec la mémoire.
- **Reprise** : les trois choix viennent du journal (`coeur`, `vram_active`, `undervolting`), pas des cases. Une nouvelle recherche avec d'autres cases ne reprend pas celle en pause.
- **Durée** : une recherche sans le cœur ou sans la mémoire ne sert pas à estimer la suivante. **Communauté** : sans le cœur, pas de départ depuis les partages, et un partage à 0 MHz ne sert pas de départ.

En simulation, 24 cartes pour chacune des 7 combinaisons, NVIDIA et AMD, peu ou très freinées (672 recherches) : aucun réglage final instable, et rien de ce qui est décoché n'est modifié. À tester sur le PC.

**Case « Undervolting »** (demande de l'utilisateur, 30/12/2026 ; décochée par défaut, `--undervolting`), avec le cœur coché :

- **Quand** : après la recherche normale du cœur, avant la mémoire. Seul ce mode lève alors ses deux interdits : le plafond de fréquence (NVIDIA) et la tension plus basse que l'origine (AMD ; jamais plus haute).
- **NVIDIA** : la courbe est coupée 60 MHz au-dessus de la fréquence de la carte en charge lourde (`MARGE_PLAFOND_OC`) et le décalage monte plus loin : c'est le haut de la courbe qui plantait le premier. **AMD** : tension la plus basse, puis fréquence max la plus haute (comme le mode 2, sans sa limite de watts) ; la mémoire est vérifiée à chaque essai à tension baissée, car AMD ne dit pas que la carte est freinée.
- **Gardé seulement s'il va plus vite** : les deux réglages sont mesurés marges prises, et le gain doit dépasser T/2. Le rapport dit s'il est gardé ou écarté. « Appliquer ce qui est déjà trouvé » suit la même règle.
- **Échecs de la validation** : au 3ᵉ, ou dès que le décalage revient à celui du réglage normal, la courbe n'est plus coupée et le réglage normal repart avec tous ses essais (`reculs_oublies`).
- **Reprise** : le choix vient du journal (`undervolting`), pas de la case.
- **Partages de la communauté** : le décalage d'un partage du mode 1 qui a un plafond ne sert pas de départ.

En simulation, 48 cartes par cas, performances sans → avec : NVIDIA peu freinée +5,1 → +5,2 % (gardé 10 fois sur 48) ; très freinée +5,7 → +6,7 % (29) ; extrêmement freinée +5,7 → +7,5 % (30), aux mêmes watts à 1 % près ; AMD +8,1 → +8,7 % (13) ; AMD très freinée +8,9 → +18,1 % (46). Aucun réglage retenu instable ; 1 carte NVIDIA sur 144 finit un peu plus lente (−0,9 %). **Inconvénient** : en charge légère, une carte NVIDIA où il est gardé perd de la fréquence, 6 % en moyenne si elle est peu freinée, 26 % si elle l'est beaucoup. À tester sur le PC.

### Mode 2 — Overclocking + undervolting

Objectif : **même chaleur, plus de performances**. Tension plus basse pour chaque fréquence, puis fréquence relevée tant que la **consommation moyenne en charge de score** reste au plus celle d'origine + 3 % (mesurée en watts : ne dépend pas de la pièce). Limite de puissance d'origine. VRAM : option (désactivée par défaut).

| | NVIDIA | AMD |
|---|---|---|
| Réglé | Décalage Δ > 0 avec un plafond F = fréquence la plus haute atteinte à l'origine (charge légère) : en charge légère, même fréquence avec moins de tension ; en charge lourde, bridée par la limite de puissance, plus de fréquence pour les mêmes watts | Tension GPU abaissée (valeur absolue sur RDNA2/3, décalage négatif sur RDNA4), puis fréquence max relevée à cette tension |
| Retenu | Le Δ stable le plus grand ; si la consommation dépasse l'origine + 3 %, le plafond le plus haut qui la respecte. Revérifié après les marges (moins de Δ = plus de tension au plafond), **avant** la validation longue (23/12/2026, §8.3) : plafond ramené sous la fréquence mesurée si besoin. Carte loin de sa limite de puissance (01/01/2027) : voir ci-dessous. Si le réglage final est plus lent que l'origine, un Δ un pas plus bas est mesuré aussi, une seule fois, et le plus rapide des deux est gardé ; s'il reste plus lent que l'origine au-delà de T, rien n'est retenu (22/12/2026) | Fréquence max la plus haute stable ; redescendue si la consommation dépasse l'origine + 3 %, revérifiée après les marges |

### Mode 3 — Undervolting seul

Objectif : **mêmes performances, moins de chaleur**. **Fréquence d'origine gardée**, tension la plus basse que cet exemplaire de la carte supporte (demande de l'utilisateur, 29/12/2026). Limite de puissance et VRAM d'origine.

Jusqu'à la démo 9, une perte de 2 % était permise et la fréquence baissait d'abord : sur la RTX 5070 de l'utilisateur, −3 % de fréquence, −1,8 % de score, −17 % de watts. Ce comportement reste possible sur demande (`--perte-max 2`, 0 par défaut). « Mêmes performances » se juge à T/2 près (0,5 % sur une carte régulière), sur des moyennes d'au moins 5 passages, à l'origine comme à la mesure finale. Limite connue : une carte déjà bridée par sa limite de puissance garde les mêmes watts et va un peu plus vite. La revalidation d'un réglage trouvé avant ce changement accepte encore 2 % de moins.

**Comparaison juste (30/12/2026)** : sur la RTX 5070 de l'utilisateur, le décalage est retombé de +105 à +30 MHz pour 0,4 à 1 % de score, sans plantage. Deux causes possibles, corrigées :
- **Le score change tout seul** : 1777 puis 1803 aux réglages d'origine, d'un jour à l'autre, soit 1,5 % ; c'est trois fois la perte cherchée. La carte est donc remesurée à l'origine (chauffe de 2 min, 5 passages) avant la mesure finale, si la dernière mesure date de plus de 15 min (`FRAICHEUR_ORIGINE_S`). Le score est comparé à celle-là, et la colonne « Avant » du rapport la montre (score, puissance, fréquence et tension en charge de score).
- **La carte tourne un peu sous le plafond demandé** : 2872 MHz pour un plafond de 2880, égal à la fréquence d'origine. Si la fréquence mesurée est plus basse qu'à l'origine de plus de 5 MHz, au premier essai ou à la mesure finale, le plafond monte d'un pas (15 MHz), une seule fois. Autant de décalage ne fait alors qu'atteindre ce plafond : il n'est pas compté comme un undervolting.

Le rapport dit pourquoi un réglage stable a été écarté. En simulation, 60 cartes loin de leur limite de puissance, avec un score qui baisse tout seul de 1 % par heure : 38 recherches réussies avant, 60 après ; avec en plus 8 MHz sous le plafond : 8 avant, 60 après. À tester sur le PC.

| | NVIDIA | AMD |
|---|---|---|
| Réglé | Plafond F = fréquence la plus haute atteinte à l'origine (arrondie au pas du dessus ; un pas de plus si la carte tourne en dessous), puis décalage Δ le plus grand qui tient : même fréquence, moins de tension | Fréquence max d'origine, puis tension la plus basse qui tient |
| Retenu | Δ stable le plus grand, marge déduite, avec score ≥ origine mesurée juste avant − T/2 ; sinon Δ un pas plus bas (la carte, trop sous-alimentée, ralentit). Rien n'est retenu si même un pas ne tient pas | Tension la plus basse stable, marge déduite, même contrôle du score (+ 5 mV sinon) |
| Avec une perte permise (`--perte-max`) | Fréquence plafond F* (la plus basse qui garde le score ≥ référence × (1 − perte), jamais sous les trois quarts de la fréquence d'origine : garde-fou du 23/12/2026 si le score ne dépendait pas de la carte), puis tension la plus basse qui tient F* | Fréquence max plafonnée près de la fréquence effective d'origine (sinon la carte transforme l'undervolting en hausse de fréquence et de consommation), puis tension abaissée |

## 8. Algorithmes de recherche par marque

Principes communs :
- Recherche **à gros pas, puis à pas fins** (dichotomie entre le dernier pas réussi et le premier échec).
- **GPU puis VRAM, séparément** (chacun avec l'autre à l'origine, 23/12/2026), puis mesure et validation ensemble.
- Chaque essai suit la boucle : proposer → contrôle des bornes par le module de sécurité → écriture du journal sur disque → application → relecture → préchauffage → tests → analyse → décision.
- Un essai « non concluant » est refait au plus 2 fois ; au-delà, la recherche se met en pause avec une explication.
- Les pas sont lus dans le pilote quand il les déclare (pas de fréquence NVIDIA : 15 MHz ; pas ADLX `step`) ; sinon, valeurs par défaut ci-dessous.

### 8.1 NVIDIA — décalage + plafond par NVML

Notations : **Δ** = décalage de fréquence GPU (toute la courbe monte de Δ) ; **F** = plafond de fréquence ; **M** = décalage VRAM ; **Fref** = fréquence effective médiane sous la charge de score de référence (mesurée). Avec un plafond F et un décalage Δ > 0, la carte atteint F au point de courbe où C0(V) = F − Δ, donc à une tension plus basse que sans décalage. La courbe C0 n'a pas besoin d'être lue : la recherche se fait sur Δ et F, et la stabilité est jugée par les tests.

**Mode 1 (overclocking seul)** : pas de plafond, tension d'origine.
1. Δ de 0 (ou du départ de la communauté, §15 bis) vers la borne max : pas de **+75 MHz**, puis dichotomie à **15 MHz**.
2. VRAM (après mesure de l'unité, §2.2), **cœur à l'origine** : pas de **+250 MHz**, puis dichotomie à **50 MHz**, avec contrôle de régression du score (§10.2). **Depuis le 31/12/2026** (recherche « rapide » de 6 h en mode 1 sur la RTX 5070, reprise comprise) : la montée se fait en essais courts (`vram_courte` : 90 s de charge en rapide au lieu de 270, plus 3 passages du score) et son pas double une fois (250 puis 500 MHz) ; autour de la limite, essais longs, et la valeur retenue en a toujours passé un (`Strategie.chercher_memoire`, même chose sur AMD). Cartes simulées dont la mémoire monte de 2900 MHz : 7 essais courts et 3 longs au lieu de 15 longs, 2 h 25 au lieu de 3 h 25 avec l'undervolting, même réglage trouvé. Durée réelle : à mesurer sur le PC.
3. Marges, mesure des deux ensemble, validation longue.

**Pourquoi le cœur à l'origine (23/12/2026)** : jusqu'à la démo 20, la mémoire était essayée avec le cœur à sa limite. Au bout de quelques minutes, c'était souvent le cœur qui plantait, et la mémoire était accusée : sur les cartes simulées, une sur deux perdait presque tout son gain de mémoire (98 sur 200 à plus de 150 MHz de leur vraie limite ; 1 sur 200 maintenant ; gain moyen du mode 1 : de +6,9 % à +8,2 %). Sur la RTX 5070 du PC de test, la mémoire trouvée (+700 stable, +800 instable) l'a été ainsi : une nouvelle recherche en mode 1 peut trouver plus, à tester sur le PC.

**Mode 2 (overclocking + undervolting)** :
1. Décalage maximal **Δmax** stable avec un plafond à Fref (montée par 60, dichotomie à 15). Décalages candidats : Δmax, Δmax − 30, Δmax − 60, en gardant ceux d'au moins 45 MHz (il reste un décalage positif après la marge). Le contrôle de performance (score ≥ référence − T) décide si un plafond un peu sous Fref est acceptable.
2. Pour chaque Δ : plafond F le plus haut stable, au plus **Fref + Δ − 90 MHz**. Cette borne garantit qu'après la marge (30 MHz à l'origine, 15 MHz depuis le 20/12/2026 : la garantie n'en est que plus forte) la fréquence demandée reste au moins un point de courbe (≤ 60 MHz) sous Fref sur la courbe d'origine, donc à une tension plus basse : NVML ne donnant ni la courbe ni la tension, c'est la seule garantie par construction (correction du 18 décembre, trouvée par les tests sur GPU simulés : l'ancienne borne Fref + Δ − 45 laissait parfois la tension inchangée). Départ à min(Fref, borne), montée par **+60 MHz**, dichotomie à **15 MHz** ; si le départ est instable, descente par **−60 MHz**.
3. Candidat retenu : score ≥ référence − T et **puissance moyenne la plus basse** ; à égalité (± 3 %), le meilleur score. VRAM facultative.

**Mode 3 (undervolting seul)** : plafond F à la fréquence la plus haute de l'origine, Δ par pas de **+60 MHz** puis dichotomie à **15 MHz**. Mesure finale : si le score a baissé, Δ recule d'un pas, la fréquence ne bouge jamais.

Avec une perte permise (`--perte-max`) :
1. Plafond F* : départ à Fref, descente par **15 MHz** tant que le score reste ≥ référence × (1 − perte) + T.
2. À plafond F* fixe, Δ de 0 vers le haut : pas de **+60 MHz**, puis dichotomie à **15 MHz** ; chaque pas abaisse la tension au plafond.
3. Arrêt au premier échec, retour au dernier stable. Contrôle final de la perte de performance ; si elle dépasse la limite, F* remonte d'un pas et le réglage est revalidé.

**Mode 2, carte loin de sa limite de puissance (01/01/2027).** Une telle carte tourne déjà à son plafond : laissé à la fréquence d'origine, il interdisait tout gain. Sur la RTX 5070 (133 W pour une limite de 250 W), la recherche s'est terminée sans réglage validé : 117 W et un score de −0,9 %. Désormais (`StrategieNvidia._monter_plafond`), quand la carte atteint son plafond et reste sous les watts d'origine :
1. le plafond monte (+60 MHz, puis 15 MHz) tant que la carte est stable, ne ralentit pas et consomme au plus l'origine + 3 % ; il ne dépasse jamais Fref + Δ − 30 MHz, pour que la tension reste sous celle d'origine après la marge ;
2. s'il ne monte pas du tout, un second essai est fait avec un décalage plus bas de 30 MHz (un peu plus de tension) ;
3. plus haut sur la courbe, le décalage est essayé plus grand, puis le plafond de nouveau, 4 tours au plus.

Sur 100 cartes simulées loin de leur limite : gain moyen de 0 % avant, +2,6 % après, sans dépasser l'origine + 3 % de watts ; +2,4 % si elles tournent 8 MHz sous leur plafond, comme la RTX 5070 (150 cartes, dont 4 sous +0,3 %). Une carte freinée par sa limite de puissance garde l'ancienne recherche. À tester sur le PC.

### 8.2 AMD — fréquence max et tension globale (ADLX)

Données lues : `GetGPUMaxFrequencyRange`, `GetGPUVoltageRange`, `GetMaxVRAMFrequencyRange`, `GetPowerLimitRange`, valeurs `…Default` et `IsSupportedMemoryTiming`. Sur RDNA2/3, fréquence et tension sont absolues ; sur RDNA4, ce sont des décalages (« Start from Navi4+ … offset », d'après l'en-tête ADLX).

**Mode 1.** Fréquence max par pas de **+50 MHz**, puis **10 MHz** ; arrêt dès que la carte n'atteint plus la fréquence demandée (point non atteint) ou que le gain reste inférieur à T sur 2 pas. VRAM par pas de **+40 MHz**, puis **10 MHz**, puis essai « timings rapides » s'il est proposé.

**Mode 2.** Alternance :
1. Tension par pas de **−25 mV**, puis **−5 mV**, fréquence d'origine.
2. Au dernier stable, fréquence max par pas de **+25 MHz**, puis **+10 MHz**.
3. Revalidation de la tension avec la nouvelle fréquence, **en particulier en charge légère** (le point faible typique des Radeon sous-voltées).
4. Au plus 3 alternances ; on garde le meilleur couple selon le §7.

**Mode 3.** Fréquence max d'origine, tension par pas de **−25 mV** et **−5 mV** ; score en baisse à la mesure finale : +5 mV. Avec une perte permise (`--perte-max`) : fréquence max plafonnée à la fréquence effective d'origine sous charge (+1 pas), puis tension par pas de **−25 mV** et **−5 mV** ; vérification de la perte de score.

### 8.3 Marges de sécurité et validation longue

| Paramètre | NVIDIA | AMD |
|---|---|---|
| Fréquence GPU (mode 1) | décalage Δ − 15 MHz (1 pas) | − 20 MHz |
| VRAM | − 50 MHz mesurés (− 100 en décalage NVML sur la RTX 5070, qui compte 2 pour 1) | − 20 MHz |
| Tension (modes 2 et 3) | décalage Δ − 15 MHz au même plafond (la carte reprend un peu de tension) | + 10 mV (vers l'origine) |

**Mode 3, montée du décalage (20/12/2026, partie 6)** : le décalage ne monte que tant que la carte reste stable **et** garde son score (comparé au meilleur score déjà mesuré au même plafond, à la variation normale près). Sur la RTX 5070, +480 MHz étaient stables mais trop lents (score < −2 % même au plafond d'origine) : la carte, trop sous-alimentée, ralentit sans planter. La simulation peut imiter ce ralentissement (`etirement_mv`, absent par défaut).

Marges NVIDIA **réduites le 20/12/2026** à la demande de l'utilisateur (avant : − 30 MHz et − 100 MHz mesurés) : sur la RTX 5070, le mode 1 aurait donné +315 MHz / +600 MHz au lieu de +300 / +500 (cœur stable à +330, instable à +345 ; mémoire stable à +700, instable à +800). La validation longue reste le filet : si le réglage avec marge échoue, recul d'un pas et nouvelle validation (ci-dessous).

Durée de la validation longue : rapide **20 min**, normale **60 min**, approfondie **180 min**, répartis entre toutes les charges disponibles (§9.2).

**Fin de recherche (23/12/2026)** : marges → **mesure** de quelques minutes (score, watts, stabilité) → le but du mode est-il atteint ? sinon, réglage corrigé et mesuré de nouveau → **validation longue**, une seule fois. Avant, la mesure venait après : une carte qui consommait 1 W de trop en mode 2 refaisait une validation d'une heure par pas de plafond, jusqu'à 13 fois de suite (18 h).

**En cas d'échec** (mesure ou validation) : on ne sait pas toujours lequel des deux a planté, donc le cœur **et** la mémoire reculent d'un pas fin, 3 fois. La mémoire recule d'un gros pas si son test a vu des erreurs, et revient à l'origine au 3e recul : une mémoire fragile, qui ne fait des erreurs qu'au bout de quelques minutes, faisait perdre toute la recherche. Échec par la température en mode 1 : la limite de puissance d'abord (§7). Ensuite : aucun réglage retenu, origine, avec explication.

**Mémoire rendue (01/01/2027)** : sur la RTX 5070 de l'utilisateur, la mémoire tenait jusqu'à notre borne (+3000), mais le cœur plantait dans les essais longs ; au 3ᵉ recul elle a été remise à l'origine et n'est jamais revenue. Maintenant, si le cœur échoue aussi sans elle, elle est innocente et revient avec lui ; s'il réussit sans elle, elle est essayée une dernière fois avec lui (mode 1 : mesure, puis validation longue seulement si le score monte). Si ce dernier essai échoue, le réglage déjà validé sans elle est gardé. Cartes simulées de ce genre : mémoire gardée 80 fois sur 80 (avant : 13), gain moyen 11,3 % au lieu de 5,1 %, 20 min de plus.

**Au-delà de 3 reculs (29/12/2026)** : sur la RTX 5070 de l'utilisateur, le mode 3 a raté 4 tests longs de suite et toute la recherche a été perdue, sans que l'écran dise pourquoi. Les reculs continuent maintenant en doublant (2, 4, 8… pas fins) jusqu'au réglage le plus doux avant l'origine ; en mode 3, c'est la fréquence maximale seule, à la tension d'origine. Si même lui échoue, l'écran dit que le problème ne vient sans doute pas du réglage. La cause du dernier échec (outil et événement) est toujours affichée, y compris pour une recherche faite avec une version plus ancienne. Cartes simulées très fragiles en continu (zone tardive de 150 MHz) : 60 sur 60 trouvent un réglage validé en mode 3, contre 11 avant. La cause sur la RTX 5070 : le jeu de test, pas la carte (§9.2, « Défaut corrigé »).

**En boucle pour de vrai** (demande de l'utilisateur, 22/12/2026) : un benchmark s'arrête de lui-même (Blender : 34 s de rendu sur la RTX 5070, pour 5 min prévues) ; il est maintenant relancé jusqu'à la fin de ses 5 min, sauf au premier signe d'instabilité. Un outil absent (ex. pas de benchmark de jeu) ne compte plus dans la durée : son temps va aux autres charges. Le dernier tour est toujours fini : une validation rapide dure de 25 à 30 min, une normale (durée par défaut) de 1 h à 1 h 20. L'écran de recherche annonce cette étape et sa durée. La revalidation après une mise à jour du pilote fait exactement la même validation. À tester sur le PC : durée réelle.

### 8.4 Durées par essai et durée estimée

| Durée | Charge par essai (gros pas) | Pas fins | Répétitions du score | Durée totale typique* |
|---|---|---|---|---|
| Rapide | 2 min | 6 min (3 min avant le 22/12/2026) | 3 (2 pendant la montée avant le 30/12/2026) | 1 h 30 à 3 h 30 (2 h 30 avant le 23/12/2026) |
| Normale | 4 min | 6 min | 3 | 3 à 5 h |
| Approfondie | 8 min | 12 min | 5 | 7 à 12 h |

\* Calculée avant le départ d'après le mode, les outils installés et le nombre de pas prévus dans les plages du pilote ; affichée et mise à jour en direct. Le mode 1 est le plus long (il cherche aussi la mémoire) : en simulation, 2 h 20 en rapide et 2 h 55 en normale (médianes), contre 1 h à 2 h 25 pour les modes 2 et 3, sans compter le lancement des vrais outils. Vraies durées : à tester sur le PC.

## 9. Déroulement

1. **Vérifications** : GPU et génération, pilote, droits administrateur, Windows et redémarrage en attente, secteur (portable), espace disque, outils présents et versions (`donnees/outils.toml`), aucun autre logiciel d'overclocking actif (liste de processus dans `donnees/conflits.toml` : réglage automatique de NVIDIA App, Adrenalin en mode overclocking automatique, Precision X1, GPU Tweak, etc.), aucun bureau à distance. Un accès à distance qui passe par la carte elle-même (Parsec) n'est pas refusé mais donne un avertissement : le fermer pendant la recherche (§9.5).
2. **Sauvegarde** : état du pilote (valeurs NVML ou ADLX), réglages des benchmarks de jeu modifiés (`GameUserSettings.ini`). Sauvegarde horodatée dans `%LOCALAPPDATA%\gpu-tuner\sauvegardes`.
3. **Avant de commencer** : message expliquant pourquoi ne pas utiliser le PC, demande d'enregistrer les fichiers et de fermer les applications, durée estimée, bouton « Commencer ». Mise en veille bloquée (`SetThreadExecutionState`), rétablie à la fin. Application des réglages au démarrage de Windows désactivée (§12).
4. **Référence** : préchauffage, puis au moins 3 passages de chaque benchmark de score (2 de plus si la variation dépasse 1,5 %) ; au moins 5 en mode 3.
5. **Boucle de recherche** (§8).
6. **Marges + validation longue** (§8.3).
7. **Enregistrement** : profil gpu-tuner (fichier lisible, exportable). Les réglages NVML s'effacent au redémarrage : s'il l'accepte, une petite tâche « à l'ouverture de session » les réapplique (après vérification que le pilote et la carte n'ont pas changé ; sinon elle s'abstient et prévient). Sur AMD, le réglage est enregistré par ADLX comme dans Adrenalin ; rapport avant/après.
8. **Validation guidée facultative** : le logiciel indique quoi lancer (OCCT gratuit, 3DMark gratuit, Wukong si la navigation automatique est interdite, ou un jeu de l'utilisateur), surveille la carte, les plantages et les réinitialisations du pilote, puis demande le résultat.

### 9.1 Référence et température

- Préchauffage : charge lourde jusqu'à ce que la température GPU varie de moins de 1 °C en 60 s (5 min max), avant la référence et avant chaque série de mesures de score.
- **Correction du 18 décembre** : l'ancienne règle « comparer seulement à ± 3 °C de la référence » est impossible en undervolting, puisque le but est justement de chauffer moins. Règle retenue : une série de mesures n'est valable que si la température **reste stable pendant la série** (écart ≤ 3 °C entre le début et la fin) ; sinon, préchauffage et série refaite (non concluant). Pendant un test, les ventilateurs restent gérés par la carte (§12 bis).
- **Correction du 23 décembre 2026** : les premiers passages de la série servent de fin de préchauffage tant que l'écart dépasse 3 °C (carte encore froide, ou qui refroidit après la charge lourde) ; au moins deux passages sont gardés, sinon tous, et la règle s'applique (trois depuis le 30/12/2026, ci-dessous). Avant, un tiers des recherches simulées en mode 2 perdait des essais entiers, refaits trois fois pour rien.
- **Toujours une moyenne de 3 passages** (demande de l'utilisateur, 30/12/2026) : un gain ou une perte ne se juge que sur la moyenne d'au moins 3 passages du même benchmark, au même réglage et à température stable, à toutes les étapes et pour toutes les durées (`PASSAGES_MIN`). Passage écarté parce que la carte était encore froide : il est remplacé (2 de plus au maximum, `PASSAGES_EN_PLUS`). La mesure à l'origine et la mesure finale du mode 3 en font 5. Avant : 2 pendant la montée en recherche rapide, et parfois 2 au lieu de 3 ailleurs.
- **Carte refroidie pour la comparaison finale** (demandes de l'utilisateur, 01/01/2027 : « mettre tous les ventilateurs à fond pour faire retourner la carte graphique à une température basse avant de démarrer », « quand on pense avoir trouvé notre dernier réglage stable et qu'on fait les tests de performance »). Quand le réglage est trouvé, l'origine est remesurée puis le réglage est mesuré, l'un après l'autre. Avant chacun de ces passages, ventilateurs à 100 % jusqu'à 40 °C (`REFROIDIE_C`), ou jusqu'à ce que la carte ne perde plus 1 °C en 10 s (pièce chaude), 2 minutes au plus. Ils sont ensuite rendus à la carte, et le test démarre : il se fait avec ses ventilateurs à elle.
  - Rien au début (« on va pas le démarrer après une grosse session de jeu, donc on peut l'enlever ») : la première mesure sert à la montée, faite à chaud comme elle.
  - **Case « Refroidir la carte avant chaque test »** (accueil, sous « Recherche rapide », décochée au départ ; « une option en dessous, qui serait appliquée à tous les tests ») : la même chose avant **chaque** test de performance, du premier au dernier, dans les trois modes.
  - Une carte froide va plus vite : un score à froid ne se compare jamais à un score à chaud. D'où l'origine remesurée à la fin (`Session._origine_fraiche`, `origine_mesuree`).
  - Pas la validation longue, qui cherche des plantages, carte chaude ; ni les charges qui servent à chauffer la carte.
  - Écriture par `GardeVentilateurs` (`Soufflerie`, `securite/ventilateurs.py`), gardien lancé avant chaque refroidissement (AMD : fichier `ventilateurs_essais`). Ventilateurs non réglables, réglés par un autre logiciel, ou gardien absent : on n'y touche pas, la carte refroidit toute seule, et la recherche continue.
  - Recherche reprise : c'est la case **au moment de la reprise** qui décide (corrigé le 01/01/2027 : décochée après une pause, la carte soufflait encore à chaque test). La référence est alors mesurée dans les nouvelles conditions, et les essais déjà faits sont gardés : chacun garde son écart avec sa propre référence (`Session._convertir`, `journal.references`). Reprise automatique après un plantage : comme avant. La fenêtre rouverte montre la case telle que la recherche en pause l'avait. Démos 26 à 28 : montée mesurée à chaud, donc comme une case décochée.
  - **Vérifications** (demande de l'utilisateur, 01/01/2027 : « tu récupères ton information toi-même dans le rapport ») : à la fin du rapport, une ligne par refroidissement (test qui suit, température avant et après, durée, vitesse et tours par minute juste avant de rendre les ventilateurs, rendus ou non, et pourquoi ils n'ont pas soufflé), puis PawnIO installé et retiré, avec le code de son installateur, et point chaud lu ou non. Les refroidissements sont dans le journal (`info`, clé `refroidissement`), donc gardés après une pause.
  - À tester sur le PC : bruit, temps réel, ventilateurs bien rendus.
- **Correction du 22 décembre 2026** : cette règle ne s'applique pas à la **validation longue**, où la carte chauffe et refroidit d'une charge à l'autre. La validation cherche des plantages ; le score retenu vient de la mesure finale, qui garde la règle.

### 9.2 Charges utilisées

| Type de charge | Outils | Rôle |
|---|---|---|
| Score de performance | Blender Benchmark (OptiX/CUDA/HIP), benchmarks de jeu installés | Gain, régression, score anormalement bas |
| Lourde et constante | FurMark 2 OpenGL et Vulkan (avec PresentMon) | Chaleur, puissance, artefacts |
| Proche d'un jeu | Wukong (ray tracing), FFXIV Evercold ou Dawntrail | Stabilité en charge de jeu, images par seconde |
| Légère, fréquence haute | FFXIV ; FurMark dans une petite fenêtre (640 × 360) | Point faible des undervolts |
| **Transitions repos/charge** | **Manquant dans les outils.** Solution : « charge en créneaux » : 10 cycles de FurMark (`--max-time 15`) séparés de 10 s de repos, puis Blender (scène classroom, avec ses phases CPU naturelles) | Changements de fréquence brusques |
| VRAM | memtest_vulkan, puis contrôle du score | Erreurs mémoire, correction d'erreurs silencieuse |

**Charges selon le mode (20 décembre 2026, après la partie 5).** Sur le PC de test, la charge lourde (FurMark) est bridée par la puissance 94 % du temps et reste 250 à 450 MHz sous la fréquence maximale ; Blender (2 à 4 % bridé, 2872–2887 MHz) et memtest_vulkan (0 %, 2752–2887 MHz) tournent au plus haut de la courbe. Or un undervolt échoue justement là, avec moins de tension. D'où :

| Mode | Essai (gros pas, pas fins) | Validation longue |
|---|---|---|
| 1. Overclocking seul | Inchangé : charge lourde (1/3 du temps), scores, légère (1/3), créneaux (1/3) : la puissance est relevée, c'est en charge lourde qu'il chauffe | Cycles de 5 min : lourde, légère, créneaux, jeu, score (+ VRAM si réglée) |
| 2 et 3. Avec undervolt | Charge lourde **60 s** seulement (préchauffage avant les scores, chaleur, watts), puis scores, puis légère et créneaux, qui récupèrent le temps gagné. Même durée totale | Cycles : légère, score, créneaux, jeu, **contrôle de VRAM même sans réglage de la VRAM** (pleine fréquence, jamais bridé) de 5 min chacun, et charge lourde 60 s |

Fréquence de référence **par charge** : à l'origine, on garde la fréquence médiane non bridée de la charge légère et du score (charges bridées plus de 25 % du temps exclues). Le haut de la courbe utilisé par les stratégies (plafond du mode 2, limite du mode 3) est la plus haute des deux : la charge légère synchronisée peut tourner sous la fréquence maximale. À relever sur le PC : fréquence de la charge légère (rapport de la partie 5) et premier essai réel (B6).

**Bonne carte pour memtest_vulkan** : l'outil prend un numéro de carte en argument, et ce numéro dépend du PC (carte intégrée, plusieurs cartes, portable). Le format de sa liste de cartes n'étant pas connu, on ne la lit pas : après la première ligne « Passed », gpu-tuner vérifie que l'utilisation de la **carte réglée** (lue par son pilote) dépasse 50 % pendant 5 s (elle est à 90 % ou plus sur le PC de test). Sinon, il ferme l'outil et essaie le numéro suivant (1 à 4). Le numéro trouvé est gardé. Si aucun ne convient, l'outil est déclaré inutilisable : un réglage n'est jamais validé sur la VRAM d'une autre carte. Une erreur vue avant cette vérification, sur une autre carte, ne compte pas. Le rapport de la partie 5 recopie le début du journal de l'outil, pour relever le format de sa liste de cartes. Plusieurs cartes : à tester sur un PC qui en a.

Si un outil manque, le logiciel affiche les tests impossibles. Sans benchmark de jeu, le rapport indique **« non testé en charge de jeu »**. Le score repose sur Blender et les jeux. Sans aucun outil de score, la recherche est refusée.

**Charge de jeu : SuperTuxKart 1.5** (B7, 21/12/2026). Choisi après vérification des licences : FFXIV, GravityMark,
3DMark, Superposition, OCCT et Quake II RTX sont écartés (contrat à accepter, usage limité, version payante ou données
non redistribuables). SuperTuxKart : programme GPL v3, données GPL / CC-BY / CC-BY-SA / domaine public, aucun
contrat. Tout vient de son code source (tag 1.5), pas encore d'un essai :
- `supertuxkart.exe --benchmark` rejoue la course de référence (`benchmark_black_forest.replay`, 1 tour, ≈ 73 s),
  sans limite d'images par seconde, écrit son rapport et quitte seul ; options d'effets les plus lourds, fenêtre
  1920×1080 (`STK_OPTIONS`, toutes présentes dans l'aide de la 1.5) ;
- **jeu muet** (demande de l'utilisateur, 31/12/2026) : `--no-sound` (`STK_MUET`), option absente de l'aide mais lue par
  `src/main.cpp` ; le jeu n'ouvre alors aucune sortie audio, le son des autres logiciels n'est pas touché. À tester sur le PC ;
- `SUPERTUXKART_SAVEDIR` pointe vers le dossier de gpu-tuner : configuration et rapport à part de ceux d'un joueur ;
  le jeu y ajoute son propre sous-dossier (`config-0.10` en 1.5). **Défaut corrigé le 29/12/2026** : le rapport était cherché
  un dossier trop haut, donc jamais trouvé ; chaque test long échouait (« arrêté sans résultat »), dans tous les modes, dès que
  le jeu était installé, ainsi que les tests des ventilateurs. Vu sur la RTX 5070 de l'utilisateur ;
- le jeu est d'abord essayé **aux réglages d'origine**, juste avant le premier test long : s'il n'y marche pas, il est écarté
  (avertissement au rapport, « non testé en charge de jeu ») et aucun réglage n'est accusé à sa place ;
- la phase de jeu (5 min) rejoue la course autant de fois qu'elle tient dans la durée ; plantage ou code d'erreur →
  instable ; sortie avant la fin de la course (73 s) sans rapport → « arrêté sans résultat » ; course qui ne finit pas → avancement figé, blocage ;
- aucun score comparé : la phase juge la stabilité dans une charge qui varie sans cesse (virages, effets) ; les
  images par seconde vont au rapport ;
- **facultatif** : téléchargé (922 Mo) à la première recherche depuis la version officielle GitHub de ses auteurs,
  vérifié par son empreinte ; s'il manque, la recherche se fait sans lui et ce n'est pas retenté à chaque fois.

À tester sur le PC : durée réelle d'un passage, charge de la RTX 5070 (jeu OpenGL plutôt léger), absence de fenêtre
de première ouverture, carte utilisée sur un PC à plusieurs cartes.

### 9.3 Utilisateur et PC pendant la recherche

- Autre application ouverte pendant un test (processus à fenêtre démarré depuis le début du test, hors outils de test, processus de Windows attendus et, depuis le 01/01/2027, « NVIDIA Overlay », qui s'ouvre tout seul) → test non concluant, refait. **Depuis le 20/12/2026** (partie 6, demande de l'utilisateur), un simple mouvement de souris ou une touche ne compte plus : en rallumant l'écran, des micro-mouvements avaient annulé trois validations de suite. La simulation garde l'ancienne règle (activité imitée).
- Autre processus utilisant le GPU à plus de 5 % pendant plus de 5 s (compteurs Windows « GPU Engine » par processus) → non concluant. **Écrit le 21/12/2026, à tester sur le PC** (`systeme/compteurs_gpu.py`) : compteur lu par PDH sous son nom anglais (marche sur un Windows en français), un relevé par seconde dans un fil à part pendant toute la recherche, moteur le plus chargé de chaque processus ; outils de test, gpu-tuner et composants d'affichage de Windows (`dwm`, `csrss`) exclus ; le message nomme l'application. Limite : avec deux cartes dédiées, une application qui n'utilise que l'autre compte aussi.
  **Puce graphique du processeur ignorée** (demande de l'utilisateur, 29/12/2026 : vidéo sur un écran branché sur la carte mère pendant une recherche) : reconnue par DXCore (`IsIntegrated`, `systeme/puces_integrees.py`), dont l'identifiant (LUID) est celui des compteurs. La case « Compter aussi ce qui tourne sur la puce graphique du processeur » (onglet « Options », décochée au départ, `options.json`) remet l'ancienne règle. Vieux Windows ou erreur : tout compte. Cette puce n'est toujours jamais réglée (§3). L'ouverture d'une nouvelle fenêtre pendant un essai compte toujours. À tester sur le PC.
- **« Je veux utiliser mon navigateur pendant une recherche »** (demande de l'utilisateur, 29/12/2026, onglet « Options », décochée au départ, vraie carte seulement ; `systeme/navigateurs.py`) : tant que le logiciel est ouvert, la préférence graphique de Windows de chaque navigateur installé passe à « Économie d'énergie » (`UserGpuPreferences`, compte de l'utilisateur). L'ancienne valeur est notée avant l'écriture (`navigateurs.json`) et remise à la fermeture ; après un plantage, à l'ouverture suivante, à la fin d'une reprise automatique ou à la désinstallation. Une valeur changée entre-temps par l'utilisateur n'est pas touchée. Aucun navigateur n'est fermé par le logiciel : il demande de le rouvrir (Windows n'applique le choix qu'à l'ouverture). Refusé si Windows ne voit aucune puce dans le processeur. Contradictoire avec la case précédente : cocher l'une décoche l'autre. Case cochée, ouvrir un navigateur ne dérange plus un test (01/01/2027), sauf s'il utilise vraiment la carte d'après les compteurs de Windows, ou si ces compteurs ne répondent pas. Limites : logiciel ouvert avec un autre compte administrateur (les préférences sont celles de ce compte), navigateurs du Microsoft Store non trouvés. À tester sur le PC.
- **Écran des tests** (demande de l'utilisateur, 31/12/2026 ; onglet « Options », vraie carte seulement) : un menu qui se déplie sur place, avec une case par écran branché et « Automatique (Windows choisit) », cochée au départ. Chaque écran porte son nom dans Windows, et rien d'autre (demande de l'utilisateur, 01/01/2027 ; avant : numéro, nom lu par Qt, taille, écran principal). Deux écrans du même nom : « (1) », « (2) » ; aucun nom : « Écran 1 ». Choisir un écran y montre « Les tests s'afficheront ici » pendant deux secondes. Vaut pour les recherches, la reprise automatique et les tests des ventilateurs.
  - Aucun outil n'a d'option pour cela : ses fenêtres et sa console sont **déplacées dès qu'elles s'ouvrent** (`outils/fenetres.py`, `SetWindowPos`), même taille, sans prendre le clavier. Suivies 3 secondes (de nouveau après un changement d'écran), puis laissées où l'utilisateur les met. Les fenêtres déjà ouvertes et celles des autres programmes ne sont jamais touchées. Une erreur n'empêche jamais un test.
  - **Changer d'écran pendant les tests** (demande de l'utilisateur, 01/01/2027) : le même menu, replié, est sur l'écran de recherche (les onglets y sont grisés), aussi pendant les tests des ventilateurs. Le choix est relu chaque seconde : la fenêtre du test en cours va aussitôt sur le nouvel écran, sans relancer le test. « Automatique » : elle reste où elle est. Le score ne change pas : il vient de Blender, qui n'affiche qu'une console. À tester sur le PC.
  - Écrans lus par `systeme/ecrans.py`, leur nom par `QueryDisplayConfig` (celui des Paramètres de Windows) ; sans nom à lui (souvent l'écran d'un portable), le nom général donné par Windows. Choix dans `options.json` (`ecran_tests`, identifiant donné par Windows), relu à chaque lancement : écran débranché, Windows choisit de nouveau, et le menu le dit.
  - Écran branché sur une autre puce (carte mère) : permis, mais le menu prévient que la carte à régler peut moins travailler.
  - Fonctions de Windows essayées sur les machines de GitHub (un seul écran). Deux écrans et vrais outils : à tester sur le PC.
- **Jeu de test ouvert sur la puce du processeur** (écran principal branché sur la carte mère) : il n'éprouve pas la carte réglée. Vu par les mêmes compteurs (le jeu y travaille plus que sur la carte) : écarté à la vérification d'avant le premier test long, avec un avertissement ; pendant le test long, l'essai est abandonné et la recherche mise en pause (rien n'est compté contre le réglage, sauf plantage noté par Windows).
- **Bouton pause** (« Pause (sauvegarder et reprendre plus tard) ») : arrête **tout de suite**, même au milieu d'un essai ou de la validation longue (21/12/2026 : avant, il attendait la fin de l'essai, jusqu'à 1 h) : l'outil de test est fermé, l'origine est remise et relue, puis l'essai interrompu est clos « non concluant, empêché » (comme une activité au clavier) : la reprise le refait, il ne compte jamais comme instable. Les essais déjà jugés sont gardés ; **Validation longue (01/01/2027)** : ses tests déjà finis et stables ne sont pas refaits (`validation_entamee` dans le journal) ; la reprise chauffe la carte 2 min, fait ceux qui restent, et vérifie la fréquence en charge légère. Après un arrêt brutal, rien n'est gardé : le réglage est instable. `gpu-tuner reprendre` (ou « Reprendre la recherche ») repart de là (référence conservée si le pilote, la carte et la version des outils sont identiques).
- **Tout arrêt involontaire devient une pause (23/12/2026)** : fenêtre fermée, Windows qui s'éteint ou redémarre (la fenêtre est prévenue avant les outils de test, `systeme/windows.prevenu_en_premier`), **portable débranché**, carte muette, surveillant arrêté, outil bloqué, erreur imprévue. L'essai coupé est refait à la reprise, il ne compte jamais contre le réglage ; la raison est montrée dans « Mes résultats ». Après un redémarrage demandé par Windows, la recherche reprend à l'ouverture de session. Avant, tout était perdu, ou le réglage en cours était accusé.
- **Pendant la pause, « Mes résultats »** montre un panneau « Recherche en pause » (mode, essais déjà faits, meilleur réglage déjà trouvé) avec deux boutons :
  - **« Reprendre la recherche »** : remet d'abord l'origine si un réglage est appliqué, puis repart du point sauvegardé avec la même durée (`resultats.recherche_en_pause`) ;
  - **« Appliquer ce qui est déjà trouvé »** : le **dernier réglage stable** de la recherche (demande de l'utilisateur, 21/12/2026 ; la recherche monte pas à pas, c'est le plus poussé qui a tenu). Un réglage jugé instable au moins une fois (ou interrompu par un plantage) n'est jamais retenu, même s'il a tenu une autre fois ; ni, marge comprise, un réglage **au moins aussi poussé** qu'un réglage vu instable (22/12/2026 : +105 MHz tenait les essais courts, +90 venait de faire planter le PC pendant le test long, et c'est +90 qui était proposé ; après un échec du test long, il faut moins de cœur **et** moins de mémoire, 23/12/2026) ; ni ceux qui manquent le but du mode (mode 2 : consommation au-delà de l'origine + 3 % ou performances en baisse ; mode 3 : perte au-delà de la perte tolérée). Marges de fin de recherche prises, sauf pour un réglage qui a déjà tenu la validation (`resultats.etapes_trouvees`). Le panneau montre ce réglage, ses **gains mesurés** (moyenne de ses essais stables, mots prudents comme les résultats), la valeur appliquée avec la marge et les étapes réussies avant. Le clic ouvre l'avertissement (« pas encore le test long »), qui montre le réglage et ses gains : « Appliquer ce réglage » l'applique directement par la garde (comme un réglage personnalisé) ; « Modifier les valeurs avant… » ouvre la fenêtre de réglage préremplie. Ensuite, la même question que pour « Appliquer » : le remettre à chaque démarrage de Windows ou non (§12.7 : une pause propre ne l'empêche plus, 21/12/2026). **Modes 2 et 3 (01/01/2027)** : un réglage qui manque le but de son mode n'est jamais proposé (mode 2 : score moyen sous l'origine, ou plus de 3 % de watts en plus ; mode 3 : performances perdues), ni un simple plafond de fréquence sans décalage. Vu sur le PC de l'utilisateur : « aucun réglage plus performant », et un réglage à −0,9 % proposé juste en dessous.
- **Recherche finie sans réglage validé (28/12/2026)** : vu sur le PC de l'utilisateur avec la v0.1.0, recherche rapide arrêtée au milieu, boutons gris, rien dans « Mes résultats » (cause exacte pas encore connue). Quelle que soit la fin (arrêt de sécurité, « Arrêter », pilote changé, test long raté trois fois), « Mes résultats » montre maintenant « Recherche terminée sans réglage validé », la raison de l'arrêt et « Appliquer ce qui est déjà trouvé », avec les mêmes règles que pendant une pause (`resultats.recherche_sans_validation`, `recherche_a_montrer`). Pilote mis à jour pendant une pause : plus de reprise, mais les réglages trouvés restent applicables. La raison d'une pause venue toute seule est aussi montrée. Les journaux déjà écrits par la v0.1.0 sont lus.
- **Recherche figée (28/12/2026)** : si le moteur ne donne plus signe de vie pendant 45 s (pilote de la carte qui ne rend pas la main), l'écran le dit. Fermer la fenêtre ferme alors vraiment le logiciel : le surveillant remet l'origine et la recherche peut être reprise. Avant, « Pause », « Arrêter » et la croix restaient sans effet. À tester sur le PC.
- **Plafond de fréquence perdu en route (28/12/2026)** : dépassé alors qu'il était respecté plus tôt dans la même recherche (pilote redémarré), l'essai est non concluant et refait ; la recherche n'est plus arrêtée. Jamais respecté : arrêt, comme avant.
- **Case « Garder mon réglage après un redémarrage du PC »** (barre du bas, toujours visible ; demande de l'utilisateur, 21/12/2026 : l'overclocking gardé après un redémarrage seulement après un clic explicite dans la fenêtre). Cochée : la tâche de démarrage est créée et l'accord noté (`profil.json` → `au_demarrage`) ; décochée : accord retiré et tâche supprimée, le réglage reste jusqu'au prochain redémarrage. Grisée sans réglage appliqué et pendant une recherche. Jamais cochée sans clic : la question « Au démarrage de Windows » après « Appliquer » la coche seulement si l'utilisateur répond « Oui ». La remise d'origine avant une recherche et le profil écrit en fin de recherche la laissent cochée (rien n'est remis tant qu'aucun réglage n'est appliqué ; le prochain appliqué sera gardé) ; « Revenir aux réglages d'origine » la décoche. Toujours rien de remis après un plantage, une mise à jour du pilote ou une recherche interrompue par un plantage.
- **Résultats de la communauté** (demande de l'utilisateur, 22/12/2026), sans serveur : `systeme/communaute.py`.
  - « Partager mon résultat », sous chaque résultat : après un avertissement (public, avec le pseudo), le navigateur ouvre un ticket GitHub déjà rempli (carte, mode, gains mesurés, réglage trouvé, version) que l'utilisateur valide avec son compte. Le logiciel ne contient aucun mot de passe et n'envoie rien lui-même. Jamais pour une carte simulée.
  - Sous chaque mode : médiane des partages de la **même carte** et leur nombre, lus sans compte une fois par ouverture de la fenêtre, à l'affichage de « Mes résultats », jamais pendant une recherche ni au démarrage de Windows.
  - **Départ de la recherche** (demande de l'utilisateur, 22/12/2026) : au début d'une recherche neuve sur la vraie carte, les partages sont relus ; à partir de 2 comptes (même carte, même mode), le premier décalage GPU essayé est prudent : celui du quart le plus bas des partages (le plus bas jusqu'à 4 comptes), **+300 MHz au plus** ; la limite est ensuite cherchée autour, par pas de 30 MHz qui doublent (jamais plus que le gros pas du mode). Essais, marges et validation longue ne changent pas. Tout le monde peut partager : avec deux faux partages à +500 MHz, 4,1 essais instables par recherche simulée (4,8 sans départ ; 6,9 avec la valeur du milieu, utilisée jusqu'au contrôle de sécurité du 22/12/2026). Hors ligne ou trop peu de partages : départ de zéro. À la reprise : le départ du journal (`depart_gpu`). En simulation (60 cartes par mode, modes 1 à 3) : cartes à limite vers +330 MHz comme la RTX 5070 du PC de test, 22 à 37 % d'essais et 14 à 19 % de temps en moins ; cartes à petite marge, 7 à 11 % d'essais et 6 à 11 % de temps en moins ; réglage final équivalent, même avec un faux départ à +500 MHz. La mémoire part toujours de l'origine : partir d'un partage n'y gagnait rien. Durée réelle : à tester sur le PC.
  - Un partage par compte, carte et mode ; valeurs impossibles écartées. Pour écarter un faux : retirer l'étiquette `resultat-communaute` du ticket. Page GitHub préremplie : à tester sur le PC.
- **Case « Éteindre le PC quand c'est fini »** (demande de l'utilisateur, 22/12/2026 ; `systeme/extinction.py`), sur l'écran de la recherche, vraie carte seulement, décochée à chaque lancement. À la fin (trouvé, rien trouvé, arrêt de sécurité) : 60 s pour annuler, puis `shutdown /s /t 0` (sans forcer la fermeture d'un document non enregistré). Jamais après « Pause », « Arrêter » ou la fermeture de la fenêtre. La fin est notée et montrée une fois à la prochaine ouverture. Après un plantage du PC, la reprise automatique garde ce choix, sauf si le clavier ou la souris ont servi depuis moins de 5 min. Le réglage trouvé n'est pas appliqué tout seul. À tester sur le PC.
- **Nouvelle version et paramètres gardés** (demande de l'utilisateur, 22/12/2026) :
  - `systeme/mise_a_jour.py` compare la version installée aux versions publiées sur GitHub, sans serveur, **une fois par ouverture de la fenêtre** et hors du fil de l'interface. Jamais avec `--demarrage` ni en ligne de commande. En haut à droite : « Version … · à jour », ou un bouton « Nouvelle version … : installer » ; sans Internet, le numéro seul.
  - **Mise à jour dans la fenêtre, sans la fermer** (demande de l'utilisateur, 29/12/2026) : ni message d'annonce, ni question, ni installateur à l'écran. Un clic sur « Nouvelle version … : installer » télécharge l'installateur (barre de progression, « Annuler »), le vérifie, puis le lance sans qu'il ne montre rien ; la fenêtre reste ouverte. La nouvelle version s'ouvre, et l'ancienne fenêtre se ferme dès qu'elle est affichée. Windows interdit d'écraser un programme ouvert, mais permet de le renommer : l'installateur (`/MISEAJOUR=2`) met les anciens fichiers de côté dans `{app}\mise_a_jour`, effacé ensuite par la nouvelle version. S'il échoue, il les remet en place : l'ancienne version continue de marcher. Vérification : taille et empreinte SHA-256 données par GitHub ; le fichier est rangé dans le dossier du logiciel, où un autre programme ne peut pas le remplacer avant son lancement. Pas de mise à jour pendant une recherche. Le navigateur ne sert plus que si l'installation échoue. L'installation logiciel ouvert, et le retour en arrière, sont essayés sur les machines Windows de GitHub ; le parcours complet : à tester sur le PC.
  - **Bêtas, dans l'onglet « Options »** (demande de l'utilisateur, 29/12/2026 ; avant, un onglet « Bêtas ») : les bêtas sont les démonstrations (`vX.Y.Z-demoN`). Case « Je veux les versions bêta » (`mises_a_jour.json`), cochée d'avance pour ceux qui utilisent déjà une bêta. Cochée, un seul bouton apparaît à sa droite : « Mettre à jour » si une bêta plus récente existe (la plus récente), « Rechercher les mises à jour » sinon, qui repose la question à GitHub. Une bêta ne s'installe que là : le bouton en haut à droite ne propose que les vraies versions. Case cochée et bêta plus récente : « à jour » n'est pas affiché.
  - **Installation par-dessus** (même `AppId`) : le dossier des données n'est pas touché ; à l'ouverture, la tâche de démarrage est refaite pour la version installée si la case est cochée.
  - **Désinstallation puis réinstallation** : la désinstallation remet l'origine et garde résultats, journal et profil (`profil.desactive.json`). À l'ouverture suivante, sur la même carte, la fenêtre propose une fois « Remettre mon réglage » (par la garde) avec les cases d'avant. Refus : rien n'est appliqué, les résultats restent. À tester sur le PC.
- **§12.7 bis — Mise à jour du pilote et notification** (demande de l'utilisateur, 21/12/2026) :
  - quand la tâche de démarrage ne remet pas le réglage (pilote mis à jour, arrêt anormal, carte changée, recherche interrompue, réapplication refusée), une **notification Windows en bas à droite** le dit et renvoie vers gpu-tuner (« Mes résultats ») ; un clic l'ouvre (`systeme/notification.py`, `QSystemTrayIcon.showMessage`, l'icône disparaît après 20 s) ;
  - seconde case **« Même après une mise à jour du pilote »** (barre du bas, active seulement si la première est cochée ; cochée après un avertissement accepté ; `profil.json` → `garder_maj_pilote`) : après une mise à jour du pilote, sur la **même carte** (`demarrage.sans_pilote`), le réglage est remis quand même, par la garde, avec les limites du nouveau pilote, et une notification le dit une fois (la nouvelle empreinte est notée dans le profil). Jamais après un plantage ni sur une autre carte. Décocher la première case décoche aussi celle-ci ;
  - la tâche lance maintenant `gpu-tuner.exe --dossier … --demarrage` (l'interface, sans fenêtre de terminal ; elle passe avant tout écran). Avant, créée depuis l'interface, elle lançait par erreur l'interface avec les arguments de la ligne de commande (la fenêtre s'ouvrait et rien n'était remis). La tâche de reprise après un plantage vise toujours `gpu-tuner-cli.exe`. À tester sur le PC.
- **Reprise depuis « Mes résultats »** (demande de l'utilisateur, 21/12/2026 : rien ne montrait que le test était relancé, et pas de bouton pour l'arrêter) : l'onglet « Réglage automatique » s'affiche avec l'écran de recherche, titre « Reprise : … », boutons « Pause » et « Arrêter » actifs. Même chose pour une revalidation lancée par « Appliquer ».
- **Réglages stables trouvés, chiffres exacts** (même demande) : l'écran de recherche liste les réglages stables de la recherche (les 6 derniers, avec le nombre total), chacun avec son score moyen, le score d'origine et l'écart en %, la consommation et la température maximale moyennes avec leur écart, et le nombre d'essais (`EtapeTrouvee.precis`, `resultats.avancee_recherche`). La liste est montrée dès le début d'une reprise (« déjà trouvés avant la pause »), mise à jour à chaque verdict, et reste affichée à la fin, quelle que soit la fin (terminé, aucun, arrêt, pause) ; le réglage qui a tenu le test long est marqué « le réglage retenu ». Rien pour une revalidation. Le panneau « Recherche en pause » montre aussi ces chiffres.

### 9.4 Ce qui reste à confirmer sur un vrai PC (NVIDIA)

NVML est officielle et documentée, mais ces comportements doivent être vus sur une vraie carte avant la première version (ils ne changent pas l'architecture) :

| Point | Si oui | Si non |
|---|---|---|
| Décalage appliqué puis relu, plafond appliqué (vérifié par la fréquence) | Fonctionnement normal | Option désactivée sur cette carte, explication, rien n'est modifié |
| Réglages effacés au redémarrage | La récupération après plantage n'a rien à faire de plus | La tâche de récupération remet explicitement l'origine au démarrage (déjà prévu, §12.6) |
| Unité du décalage VRAM | Calibration automatique confirmée | Réglage VRAM désactivé avec explication |
| Tension lisible (NVAPI, lecture seule, partie B) | Tension mesurée dans le rapport | « Tension non disponible » dans le rapport ; gain jugé par les watts et les performances |

### 9.5 Résultats du PC — partie 1 de TESTS_PC.md (19 décembre 2026, RTX 5070)

Tests 1 à 5 en lecture seule, lancés par l'utilisateur avec l'installateur `v0.1.0-demo2` (Python inclus).

| Point | Résultat | Conséquence |
|---|---|---|
| Carte, pilote | RTX 5070 (Blackwell, `10de:2f04`), pilote 621.47, Windows 11 Pro, 12 Go | Disposition de l'identifiant PCI confirmée (appareil dans les 16 bits hauts) |
| Décalages, anciennes fonctions `…VfOffset` | « Not Supported » | **Correction du §2.2** : fonctions R555+ d'abord, anciennes en secours |
| Décalages, fonctions R555+ | GPU −1000/+1000 MHz, VRAM −2000/+6000, valeur 0 | Plages très larges : la recherche monte par pas (§8.1), jamais d'un coup ; unité VRAM toujours mesurée (§2.2) |
| Limite de puissance | 250 W = défaut = maximum (minimum 175 W) | Mode 1 : rien à relever sur cette carte ; le gain vient des décalages seuls |
| Tension (NVAPI, lecture) | 970 mV, puis 965 mV | **Tension lisible** : lue par l'adaptateur à chaque relevé (module `nvapi_tension`, seulement s'il y a une seule carte NVIDIA : NVML et NVAPI ne numérotent pas forcément les cartes pareil) ; mesurée dans le rapport (§9.4) |
| Températures | GPU 56 °C, marge avant bridage 29 °C ; point chaud et mémoire non lisibles | Comme prévu (§10.4) |
| Autres cartes | GPU AMD intégré (ignoré, §3) et écran virtuel de **Parsec** (accès à distance) | La vérification d'avant recherche (§9) devra signaler Parsec comme un bureau à distance (B4) |
| Test 6, adaptateur du logiciel (`v0.1.0-demo3`) | Prise en charge, fonctions R555+ pour GPU et VRAM, réglage d'origine lu (0 / 0 / 250 W / pas de plafond), capteurs corrects, sous-système `10b0:f327`, BIOS `98.05.36.00.4f` | **B1 confirmé sur le PC** (lecture). Disposition du sous-système confirmée (fabricant dans les 16 bits bas) |
| Bornes affichées par le test 6 | ±1000 MHz et +6000 repris tels quels, mêmes plages dans les 3 modes | **Nos propres bornes** ajoutées (§12.2) et règles de chaque mode reportées dans les plages |
| Test 6, `v0.1.0-demo4` | Tension `oui`, `tension_mv` 960 (NVAPI seul : 960 mV) ; bornes par mode exactement celles du §12.2 (OC : GPU 0–500, VRAM 0–3000, pas de plafond ; OC+UV : plafond 300–3590 ; UV : VRAM figée), puissance 250 W partout | **Tension dans l'adaptateur confirmée sur le PC** ; nos bornes appliquées sur la vraie carte |
| Partie 2 (19/12/2026) | FurMark 2.10.2.0 installé par winget (empreinte de l'installateur vérifiée), `furmark.exe` + `FurMark_GUI.exe` **non signés** ; PresentMon **refusé** (paquet par utilisateur, fenêtre administrateur) ; memtest_vulkan `memtest_vulkan-v0.5.0.exe` non signé ; ZIP Cinebench et Blender téléchargés, `Cinebench.exe` signé « Maxon Computer GmbH » | Empreintes des ZIP Cinebench et Blender dans `donnees/outils.toml`. Signataire de Cinebench retiré : le fichier téléchargé est un ZIP, sans signature, que l'empreinte suffit à fixer. PresentMon à installer **sans** droits administrateur (B3) |
| Partie 3 (19/12/2026), FurMark | `--demo furmark-vk` 1280×720, 60 s : 426 i/s en moyenne, 73 °C au plus, 2438–2662 MHz, se ferme seul (code 0). Aide complète relevée. Fichiers écrits **dans son dossier de Program Files** (`_scores_maxtime.csv`, `exports\_gpu_*.csv`). Le journal mélange toutes les cartes, lit la **température VRAM** (46 °C) et donne une fréquence VRAM double de NVML | Sorties réelles dans `tests/fixtures/pc_rtx5070` (B3). `--log-gpu-data-filename` vers notre dossier ; filtre sur `gpu_name` ; température VRAM possible par FurMark pendant ses charges |
| Partie 3, Cinebench GPU | `CB 77803.40 (0.00)` puis `Rendering (GPU) : 77803.40 pts` ; ligne de score mal lue par le script (encodage), corrigé | Regex `^CB (\d+\.\d+) \(.+\)$` confirmée. Outil facultatif (§11.3) |
| Partie 3, Blender CLI | Le lanceur 3.1.0 répond « no longer supported » et renvoie vers la 3.3.0 | `outils.toml` passe à la 3.3.0 (empreinte à relever). **Un lanceur peut être périmé par le serveur** : l'adaptateur (B3) reconnaît ce message et demande une mise à jour de gpu-tuner, sans compter d'échec de stabilité |
| Partie 3, memtest_vulkan | Argument `1`, sans clavier : « Standard 5-minute test PASSed », aucune erreur, ~581 Go/s en lecture ; journal `memtest_vulkan.log` même si l'exécutable s'appelle `memtest_vulkan-v0.5.0.exe` | Format du journal fixé (fixture) ; arrêt après le test standard |
| Partie 3, PresentMon | Introuvable (installation par winget à refaire sans droits administrateur) | Script : recherche élargie (PATH, raccourcis winget, Program Files d'Intel). Résolu : voir partie 2 et partie 3 relancées |
| Partie 2 relancée sans droits administrateur (`v0.1.0-demo5`) | **PresentMon 2.6.1 installé** (`%LOCALAPPDATA%\Microsoft\WinGet\Packages\Intel.PresentMon.Console_…\presentmon.exe`, alias `presentmon`) ; empreinte = celle de `outils.toml`, signature valide « Intel Corporation » ; lanceur Blender 3.3.0 téléchargé ; licence de Cinebench pas redemandée | Correction confirmée. Signataire de PresentMon et empreinte de Blender 3.3.0 dans `outils.toml` : les 4 outils nécessaires (FurMark, PresentMon, Blender, memtest_vulkan sauf son archive) ont maintenant une empreinte relevée sur le PC |
| Partie 3 relancée (`v0.1.0-demo5`) : FurMark | 423 i/s, 74 °C (425 i/s, 73 °C au premier passage : 0,5 % d'écart). `--log-gpu-data-filename` **fonctionne** (journal dans notre dossier). En charge : **250 W en permanence = la limite** de la carte, 2430–2490 MHz, VRAM 54 → 60 °C, point chaud `-1` (illisible, même par FurMark). `_scores_maxtime.csv` **s'allonge d'une ligne à chaque passage** | Sous FurMark, la RTX 5070 est bridée par la puissance : en mode OC, le gain y vient des décalages à puissance égale. L'adaptateur (B3) lit la **dernière** ligne du fichier de score, ou mieux le journal écrit dans notre dossier |
| Partie 3 relancée : PresentMon | Trouvé et lancé tout seul ; `13_presentmon.csv` : 11371 lignes en 30 s (~380 images/s, chargement compris), `Application` = `furmark.exe`, colonnes `TimeInMs`, `MsBetweenPresents`…, valeurs manquantes écrites `NA` | Format du CSV fixé (fixture). Les premières secondes (chargement) sont à écarter du calcul |
| Partie 3 relancée : Cinebench | 3 scores lus : 77110,60 / 77634,04 / 77000,27 (coefficient de variation 0,44 % ; 77803,40 un autre jour, à 0,7 % de leur moyenne) | **Le plancher de 1 % du §10.1 est réaliste** sur cette carte : T = max(1 %, 0,88 %) = 1 % |
| Partie 3 relancée : Blender | Lanceur 3.3.0 : `blender list` donne « version, tabulation, taille » (de 3.6.0 à 5.3.0) ; Blender 5.3.0 et les scènes téléchargés (~1,3 Go, une scène bloquée plusieurs minutes) ; `devices` : OPTIX pour la RTX ; classroom : **1833,09 échantillons/min**, 34 s ; JSON = liste d'un objet, score dans `stats.samples_per_minute` | Format fixé (fixture). Script : **seule la scène classroom** est téléchargée (les deux autres ne servaient pas) et les barres de progression vont dans un fichier à part (PowerShell les affichait comme des erreurs). À revoir au prochain passage |
| Partie 3 relancée : memtest_vulkan | « Standard 5-minute test PASSed », aucune erreur, ~586 Go/s en lecture | Identique au premier passage |
| Retrait de Cinebench (20/12/2026) | Choix de l'utilisateur : tout doit être automatique, or la licence de Cinebench s'accepte à la main dans l'outil lui-même | Retiré de `outils.toml`, des scripts des parties 2 et 3 (test 9 retiré, numérotation conservée) et de la documentation. Le score repose sur Blender et les jeux. La variation normale mesurée avec lui reste valable (FurMark : 0,5 % entre deux passages) |
| Partie 4 (20/12/2026, `v0.1.0-demo6`) : premières écritures réelles, par la garde (`essai-reglages`) | Origine lue : 0 / 0 / 250 W / pas de plafond. **Test 14** : plafond 2000 MHz accepté ; sous FurMark (30 relevés) 1972–1980 MHz, 72 °C au plus (contre 2430–2490 MHz et 73–74 °C sans plafond). **Test 15** : +15 MHz écrit par R555+ (`ClockOffsets`), relu 15, remis à 0, relu 0. **Test 16** : +15 MHz laissé, redémarrage, suite lancée seule par RunOnce : relu 0 MHz, **le réglage disparaît au redémarrage**. Origine remise et relue à chaque fois | **B2 confirmé sur le PC** : écriture, relecture et retour à l'origine par la garde ; plafond respecté en charge (la fréquence se place juste sous le plafond, pas de dépassement) ; un réglage NVIDIA ne survit pas au redémarrage (§12 : le redémarrage est un retour sûr à l'origine). Premier passage raté : l'utilisateur a cliqué sur le raccourci « après le redémarrage », classé avant l'autre par ordre alphabétique → raccourcis numérotés 1 et 2, et l'étape 2 sans essai en attente renvoie vers le 1 |
| Partie 5 (20/12/2026) : outils lancés par les adaptateurs de gpu-tuner (B3), réglages d'origine | **6 essais sur 6 normaux**, réglages inchangés. Relevés des capteurs toutes les 0,52 s au plus. Journal de FurMark **écrit pendant le test** (un FurMark figé est donc détecté par son journal). FurMark lourde : 426 i/s, 2437–2542 MHz, 74 °C, 250 W. Créneaux : 3 cycles, 75 °C. Blender : préparation automatique (5.3.0, OPTIX choisi ; `devices` liste aussi le processeur et le GPU AMD intégré en HIP), scores **1835,72 et 1837,19** (0,08 % d'écart ; 1833,09 à la partie 3), 2872–2887 MHz à 159 W. memtest_vulkan 90 s : 0 erreur, 2865–2880 MHz, 219 W. **Légère (640×360) : 615 i/s mais 250 W, 2640–2677 MHz** | **B3 confirmé sur le PC.** Mais la charge « légère » de FurMark est encore bridée par la puissance sur cette carte : elle ne montre pas la fréquence haute (≈ 2880 MHz sous Blender) et le moteur la jugerait « non concluante » (> 25 % de mesures bridées, §10.3). Correction : `--vsync 1` pour la charge légère (images limitées au rafraîchissement de l'écran), à revoir par la partie 5 relancée, qui affiche maintenant la part de relevés bridés |
| Partie 5 relancée (20/12/2026), avec la part de relevés bridés | 6 essais sur 6 normaux, réglages inchangés. **Bridés : FurMark lourde 94 %** (250 W, 2407–2632 MHz, 82 °C), **créneaux 53 %**, **Blender 2 et 4 %** (2872–2887 MHz, 159 W ; scores 1829,99 et 1836,90), **memtest_vulkan 0 %** (2752–2887 MHz, 219 W). Légère avec `--vsync 1` : **0 % bridée**, 280 i/s, 49–63 °C, mais jamais à 90 % d'utilisation : fréquence et puissance non affichées par le rapport | **Le stress test ne teste pas les fréquences hautes** : sous FurMark la carte est bridée presque tout le temps et reste 250 à 450 MHz sous sa fréquence maximale, là où un undervolt échoue. Blender et memtest_vulkan tournent, eux, à la fréquence maximale sans bridage : ce sont les vraies charges de stabilité d'un undervolt (remarque de l'utilisateur, confirmée). La synchronisation verticale supprime bien le bridage ; la fréquence atteinte en charge partielle reste à relever (rapport corrigé : relevés « actifs » dès 10 % d'utilisation) |
| Raisons de bridage au bureau | NVML `0x400`, que `nvidia-smi` affiche « Reliability : Active » (seule raison active) | Bit non documenté dans notre liaison : **pas compté comme bridage** de puissance ou de chaleur (l'adaptateur ne lit que `0x4`, `0x8`, `0x20`) ; c'est la limite normale de tension/fiabilité du boost |
| Journal d'événements | 3 erreurs `nvlddmkm` 153 en 30 jours (7, 11, 15 décembre), **toutes pendant une utilisation de Parsec** (réponse de l'utilisateur) | Cause probable : Parsec (encodage vidéo + écran virtuel), pas un réglage ; pas certain. `EtatPoste.acces_a_distance` : Parsec ouvert → **avertissement** « fermez-le pendant la recherche » (pas de refus : ce n'est pas une session de bureau à distance Windows, la carte de rendu est la bonne). Le script de la partie 3 le signale aussi. B4 : détecter Parsec par ses processus. La référence (§9.1) doit rester stable, sinon la recherche s'arrête |

## 10. Critères stable / instable / non concluant

### 10.1 Variation normale

T = max(**1,0 %**, 2 × coefficient de variation des passages de référence), calculé par benchmark.

### 10.2 Instable (un seul signe suffit)

| Signe | Seuil |
|---|---|
| Plantage ou blocage de l'outil | Code de sortie anormal ou arrêt sans résultat (sauf fenêtre fermée par quelqu'un, §10.3) ; aucune progression (sortie console, images, journal) pendant 60 s ; durée > 1,5 × la durée prévue + 60 s |
| Artefacts | Détecteur de FurMark > 0 (si disponible 🧪) |
| Réinitialisation du pilote | Journal Système pendant la fenêtre du test : `Display` 4101 ; `nvlddmkm` 13, 14, 153 ou tout niveau Erreur ; `amdkmdag` ou `amdwddmg` niveau Erreur |
| Erreur matérielle | `WHEA-Logger` 17, 18, 19, 47 (marquée « peut venir d'autre chose que le GPU » dans le rapport) |
| Redémarrage inattendu | Essai en cours dans le journal au démarrage, `Kernel-Power` 41 |
| Réglages revenus à l'origine | Relecture ≠ réglage demandé ET un des événements ci-dessus (sinon : non concluant, réapplication, puis instable si ça se répète) |
| Relecture juste après l'écriture ≠ demande | Pas instable : **non concluant**, origine remise immédiatement (§2.2) |
| VRAM | memtest_vulkan : une ligne « Error found » ou le bit `0x02` dans le code de sortie |
| VRAM, correction silencieuse | Score moyen < score du dernier pas VRAM stable − T |
| Score anormalement bas | Score < score attendu − max(5 %, 3 × T) |
| Température | Dépassement du seuil pendant 3 s → arrêt et retour à l'origine ; essai instable « thermique » (pas de nouvel essai plus haut) |

### 10.3 Non concluant (essai refait, au plus 2 fois)

**Test dérangé (31/12/2026)** : autre application ouverte, fenêtre d'un test fermée. Seul ce test est refait, tout de suite, et les autres tests de l'essai restent acquis ; après 9 fois de suite (`REFAIRE_CHARGE_MAX`), la recherche se met en pause. Avant, tout l'essai recommençait, jusqu'à 3 fois, validation longue comprise. Un plantage pendant un test dérangé reste un plantage. Chaque test refait est noté dans le journal (`test_refait`). Les autres cas ci-dessous gardent la règle des 2 essais de plus.

| Cas | Seuil |
|---|---|
| Point visé non atteint (NVIDIA) | Aucune charge haute fréquence (charge légère, score) non bridée n'atteint sa fréquence visée : fréquence médiane des mesures non bridées < fréquence visée − 15 MHz. Fréquence visée **par charge** = sa fréquence non bridée à l'origine + Δ, au plus le plafond F. Il suffit qu'une charge l'atteigne |
| Point visé non atteint (AMD) | Même règle par charge : fréquence effective ≥ 95 % de la fréquence visée pendant moins de 20 % du temps, pour toutes les charges haute fréquence non bridées |
| Limite de puissance ou de température | Plus de 25 % des mesures bridées : la charge ne prouve rien pour le point (ni pour, ni contre). Si **toutes** les charges haute fréquence sont dans ce cas → non concluant. La charge lourde n'entre jamais dans cette preuve : elle sert à la chaleur, à la puissance et aux artefacts. Exception, mode 1 : si la limite de puissance seule en est la cause, le réglage est jugé normalement (stabilité, erreurs, score) |
| Température instable | Plus de 3 °C d'écart entre les passages du score gardés (§9.1) |
| Capteurs | Plus de 10 % de mesures manquantes ; aucune mesure pendant 5 s = arrêt de sécurité |
| Activité ou autre application | §9.3 |
| Fenêtre du test fermée (23/12/2026) | Code `0xC000013A` (fenêtre noire fermée), ou arrêt sans résultat alors que le clavier ou la souris ont servi pendant cette charge. Avant, le réglage était compté instable, et pendant la mesure de référence la recherche s'arrêtait sur « la carte n'est pas stable à ses réglages d'origine ». Codes à confirmer sur le PC |
| Outil absent ou version différente de la référence | Mesure refaite ou référence recalculée |

### 10.4 Températures maximales par défaut (profil « standard », ton choix)

- GPU : **90 °C** (demande de l'utilisateur, 29/12/2026 ; 83 °C avant : sa RTX 5070 atteignait 82 °C aux réglages d'origine et la recherche s'arrêtait). Modes 1 et 2 refusés si l'origine dépasse déjà 88 °C. Surveillant : 95 °C. La carte garde sa propre protection, plus basse sur certains modèles : elle ralentit alors toute seule, et l'essai ne prouve rien pour la fréquence visée (§10.3). Point chaud : **100 °C** quand la carte le donne officiellement (AMD) ; sur NVIDIA, il ne fait que prévenir (§10.4 bis).
- Mémoire : **non fixe.** Seuil = valeur la plus haute entre **100 °C** et **(maximum mesuré à l'origine sous FurMark + 5 °C)**, sans jamais dépasser **limite du constructeur − 5 °C** quand le pilote la déclare (ADLX `GetGPUMemoryTemperatureRange`, champs de seuil NVML). Raison : les mémoires GDDR6 de certains fabricants (par exemple SK hynix sur certaines RX 9070 XT) fonctionnent normalement autour de 90 °C et sont prévues pour plus de 110 °C, alors que d'autres (Samsung) chauffent moins. Aucun modèle n'est codé en dur.
- Si le pilote déclare une limite plus basse que ces valeurs, c'est la limite du pilote qui compte.
- Si la carte dépasse déjà un seuil aux réglages d'origine : avertissement (refroidissement insuffisant), et la recherche n'est permise qu'en mode 3.

### 10.4 bis Point chaud et pâte thermique (demande de l'utilisateur, 01/01/2027)

**Remarque.** À la fin de la charge lourde de la mesure de référence (dernier tiers des relevés, médiane), si le point chaud dépasse de **plus de 30 °C** la température de la carte, une remarque le dit : la pâte thermique est peut-être usée ou mal étalée ; hors garantie, cela vaut le coup de la faire changer ; sous garantie, contacter d'abord le vendeur. Elle s'affiche à la fin de la recherche, dans le rapport, et à l'accueil jusqu'à « J'ai compris » ou jusqu'à une recherche où l'écart est normal. L'onglet « Ventilateurs » montre le point chaud en direct (remarque après 5 relevés de suite). Elle ne change rien aux tests.

**Lecture** (`materiel/point_chaud.py`, aucune écriture) :

| Cartes | Comment | Source |
|---|---|---|
| AMD | ADLX, officiel | SDK ADLX |
| RTX 20, 30, 40 | Fonction privée de NVAPI `0x65FE3AAD` (structure de 168 octets, version 2, 2e température) ; une seule carte NVIDIA dans le PC, comme la tension | LibreHardwareMonitor (MPL-2.0), commit 422a150 |
| RTX 50 (Blackwell) | NVIDIA ne le donne plus. Lu dans la puce par PawnIO (https://pawnio.eu) et son module signé `Nvidia.bin`, fonction `ioctl_read_thermal_registers` : 6 sondes, bit 30 = valable, 16 bits bas = 1/256 °C, la plus chaude est gardée | LibreHardwareMonitor, même commit ; PawnIO.Modules (LGPL-2.1 ou plus récente), commit b232c3a |

- **PawnIO est posé et retiré tout seul** (demande de l'utilisateur, 01/01/2027 ; `systeme/pawnio.py`), seulement pour une RTX 50 : posé au début d'une recherche, avant toute mesure ; retiré à la fin, à la pause, à l'arrêt ou après une erreur ; posé de nouveau à la reprise. Il n'est donc plus là pendant un jeu : FACEIT a déjà refusé ce pilote.
  - Installateur officiel 2.2.0, non modifié, fourni avec le logiciel (sa licence le permet) et lancé seulement si son empreinte est la bonne, avec `-install -silent` puis `-uninstall -silent`.
  - PawnIO déjà présent (autre logiciel de surveillance) : utilisé, jamais retiré. Ce qui est à nous est noté avant la pose (`pawnio_pose.json`).
  - PC planté pendant la recherche : il reste jusqu'à la fin de la recherche reprise ; sinon, il est retiré à la prochaine ouverture du logiciel, ou par sa désinstallation. Windows qui s'éteint pendant une recherche : pareil.
  - Hors recherche, la fenêtre lit le point chaud d'une RTX 50 seulement si PawnIO est à l'utilisateur. Le rapport montre la valeur mesurée.
  - Pose ou retrait impossible : la recherche continue, sans cette température ; le retrait est refait à la prochaine ouverture.
- Le module fourni ne sait que lire ; PawnIO refuse tout module modifié (signature).
- L'accès est partagé avec les autres logiciels de surveillance (`Global\Access_PCI`, 20 ms d'attente au plus). Une lecture ratée est une valeur absente, jamais une carte muette.
- NVIDIA ne documente ni ces sondes ni leur limite : la valeur est **indicative** (`Capacites.point_chaud_indicatif`). Elle n'arrête aucun test et ne refuse aucun réglage. Sur AMD, la limite de 100 °C reste (§10.4) ; si la recherche s'arrête dès l'origine, la remarque est ajoutée à l'explication.
- Jamais essayé sur une vraie carte : **à tester sur le PC**.

### 10.5 Stable

Toutes les charges prévues pour l'essai sont passées, sans signe d'instabilité ni résultat non concluant. Un réglage « validé » a en plus passé les marges et la validation longue (§8.3).

## 11. Outils externes et installateur

### 11.1 Outils retenus

| Outil | Rôle | Source (éditeur uniquement) | Licence | Installation automatisée / usage personnel |
|---|---|---|---|---|
| NVML (NVIDIA) et ADLX (AMD) | Lecture et écriture des réglages, capteurs | **Fournis avec le pilote** de la carte ; liaisons Python officielles `nvidia-ml-py` (BSD) et `amd-adlx` (MIT), incluses dans gpu-tuner | Éditeurs de la carte | Rien à installer en plus ✅ |
| FurMark 2 (2.10.2) | Charge lourde, chaleur, puissance, artefacts, CSV | winget `Geeks3D.FurMark.2` (geeks3d.com / gpumagick.com) | Propriétaire, gratuit (Geeks3D) | Inno Setup silencieux ✅ (winget) ; EULA 🧪 |
| Blender Benchmark CLI 3.3.0 | Score principal, ray tracing (OptiX/CUDA/HIP) | `download.blender.org/.../benchmark-launcher-cli-3.3.0-windows.zip` (la 3.1.0 est refusée par le serveur depuis décembre 2026, §9.5) | Blender : GPL ; scènes 🧪 | Décompression ; Blender et scènes téléchargés à l'installation ; jamais `--submit` |
| memtest_vulkan (v0.5.0 stable) | Erreurs de VRAM | GitHub Releases GpuZelenograd | zlib ✅ | Exécutable seul ✅ |
| PresentMon Console 2.6.1 | Images par seconde, régularité | winget `Intel.PresentMon.Console` (GitHub Intel) | MIT ✅ | Portable ✅ |
| Black Myth: Wukong Benchmark Tool | Charge de jeu avec ray tracing | Steam : `steam://install/3132990` (Steam télécharge et vérifie) | Accord Steam + EULA du jeu 🧪 | Pas d'identifiants demandés ; navigation du menu seulement si autorisée 🧪 |
| FFXIV Evercold (Windows 11) / Dawntrail | Charge de jeu modérée, fréquences hautes | Page officielle Square Enix, ouverte dans le navigateur (l'utilisateur accepte l'accord de licence sur le site) ; le logiciel reprend ensuite le fichier téléchargé et vérifie son empreinte | Accord de licence Square Enix 🧪 | Décompression |
| Facultatifs détectés : 3DMark, OCCT, Superposition, benchmarks intégrés aux jeux | Validation guidée | Jamais installés par gpu-tuner | Propriétaires ; automatisation réservée aux éditions payantes (EULA 3DMark 🟡) | Pilotés seulement si une édition qui le permet est déjà installée |

### 11.2 Fichier unique des versions testées : `donnees/outils.toml`

Pour chaque outil : `id`, `nom`, `role`, `editeur`, `licence`, `url_licence`, `facultatif`, `requis_pour` (types de charge), `version`, `source` (`winget:<id>` ou `url:<https…>` ou `github:<Compte/Depot@tag>` ou `steam:<appid>` ou `page:<url>`), `sha256`, pour `github:` `motif_fichier` (le seul fichier de la version publiée à prendre, lu dans la liste officielle de GitHub) et `sha256_programme` (empreinte du programme lui-même, après décompression d'une archive : relevée sur le PC, elle fixe la version testée sans connaître l'empreinte de l'archive ; ajouté le 20/12/2026 pour installer memtest_vulkan sans étape à la main), `signataire` (sujet Authenticode attendu, ou vide), `taille_octets`, `options_silencieuses`, `chemin_detection`. Une version plus récente n'est proposée qu'après mise à jour de ce fichier dans une nouvelle version de gpu-tuner.

### 11.3 Installateur

**Depuis le 20/12/2026 (étape B5, demande de l'utilisateur : 100 % automatique, rien à accepter, rien à
télécharger soi-même)** — remplace l'écran des outils ci-dessous pour les trois outils de la recherche
(`gpu_tuner/installation/automatique.py`, `installation/reseau.py`) :

- un outil est **inclus** dans l'installateur quand sa licence le permet : **memtest_vulkan** (zlib), placé dans
  `{app}\outils` par `scripts/outils_inclus.py` à la publication (fichier pris dans la version officielle du
  compte GitHub de l'éditeur, programme gardé seulement si son empreinte est celle de la version testée) ;
- sinon il est **téléchargé chez l'éditeur sans question** et vérifié par son empreinte : **FurMark 2**
  (propriétaire, aucun droit de redistribution connu ; installateur lancé avec les options silencieuses du
  manifeste winget officiel) et **Blender Benchmark** (GPL ; le serveur de Blender refuse les lanceurs
  anciens : décompressé dans `…\gpu-tuner\outils_externes`) ; winget n'est plus utilisé (conditions de ses
  sources à accepter) ;
- quand : pendant l'installation (commande `installer-outils`, cachée, code de retour ignoré), et sinon au
  lancement d'une recherche depuis l'interface (étape « Installation des outils de test… ») ; hors ligne :
  message clair, rien n'est modifié sur la carte ;
- ordre de recherche : chemins retenus (`outils_chemins.json`), outil inclus, outils installés par gpu-tuner,
  puis `Program Files\Geeks3D`. Ils sont lancés avec les droits administrateur : la version publiée n'en prend
  nulle part ailleurs (`emplacement_permis`), surtout pas dans `C:\Outils` (tests sur PC), où tout compte du PC
  peut écrire ;
- les licences sont résumées dans `LICENCES_OUTILS.txt` (installé avec gpu-tuner) ; aucune case à cocher ;
- `gpu-tuner.exe` demande les droits administrateur à l'ouverture (`uac_admin`) : l'interface règle la carte ;
- menu Démarrer : « Gpu-auto-tweak » et « Désinstaller Gpu-auto-tweak » ; les raccourcis de test sont rangés dans « Tests avancés ».

Téléchargements et installations réels : à tester sur le PC.

- **Un seul fichier** `Gpu-auto-tweak-setup-X.Y.Z.exe` (Inno Setup) : installe gpu-tuner, puis ouvre l'écran des outils.
- **Écran des outils** : pour chaque outil, rôle, éditeur, source, taille, licence (lien), case cochée par défaut (outils facultatifs décochables), taille totale affichée ; **un bouton « Tout accepter et installer »**. Par défaut, rien ne demande d'étape à la main : un outil facultatif dont la licence s'accepte dans l'outil lui-même est **décoché** (`coche_par_defaut = false` dans `outils.toml`). Aujourd'hui, aucun outil n'est dans ce cas : Cinebench 2026, le seul, a été retiré le 20/12/2026, car l'utilisateur veut une installation entièrement automatique. Un outil nécessaire ne peut pas être décoché par défaut (manifeste refusé).
- **Téléchargement** : winget seulement si l'URL du manifeste est chez l'éditeur (`winget download` vers un dossier temporaire, puis vérification par gpu-tuner, puis installation silencieuse du fichier vérifié) ; sinon, téléchargement HTTPS direct depuis l'URL officielle de `outils.toml`.
- **Vérification avant exécution** : SHA-256 identique à `outils.toml` ET signature Authenticode valide au nom de l'éditeur quand `signataire` est renseigné. En cas d'écart : fichier supprimé, installation de cet outil arrêtée, message clair (« L'empreinte du fichier ne correspond pas à la version testée. Rien n'a été installé. »).
- **Steam** : ouverture de `steam://install/3132990` ; aucun identifiant demandé.
- **Outil déjà présent** : réutilisé ; une version différente de la version testée est signalée, jamais remplacée sans accord.
- **Logiciels supplémentaires** des installateurs tiers : refusés (options silencieuses), sauf s'ils sont nécessaires.
- **Sans Internet, sans winget ou si un téléchargement échoue** : lien officiel affiché, bouton « Choisir un fichier déjà téléchargé » (vérifié de la même façon), reprise de l'installation ; liste des tests impossibles.
- **Désinstallation** : remet l'origine (pilote, tâche de démarrage), puis demande quels outils garder. Elle ne propose de retirer que ceux installés par gpu-tuner (liste dans `%LOCALAPPDATA%\gpu-tuner\installes.json`).

## 12. Règles de sécurité

Toutes appliquées dans **un seul module**, `gpu_tuner/securite/garde.py`, par lequel passe chaque écriture de réglage (exception : la vitesse des ventilateurs, écrite aussi par le programme en Rust, §12 bis). Les modules matériels n'exposent leurs fonctions d'écriture qu'avec un jeton créé par la garde ; un test automatique (`scripts/verifier_ecritures.py`) refuse tout appel d'écriture ailleurs.

1. Jamais de déverrouillage de surtension, de tension au-dessus de l'origine (NVIDIA : aucune tension n'est jamais écrite, la tension ne peut que baisser par le plafond de fréquence ; AMD : tension ≤ valeur par défaut, décalage ≤ 0), de flash de BIOS, ni de désactivation d'une protection.
2. Bornes = intersection de : plages déclarées par le pilote, tension d'origine, **nos propres bornes** (décalage GPU ≤ +500 MHz, décalage VRAM ≤ +3000, jamais négatifs ; plafond ≤ fréquence max + 500 MHz ; ajoutées le 19 décembre 2026 car la RTX 5070 déclare ±1000 et +6000), règles du mode (NVIDIA : pas de plafond en mode 1, VRAM d'origine en mode 3 ; AMD : tension d'origine en mode 1, VRAM d'origine et fréquence max ≤ origine en mode 3) et bornes de l'utilisateur (qui ne peuvent que resserrer). Un réglage hors bornes est refusé et journalisé, qu'il vienne du moteur ou de l'IA.
3. Limite de puissance : jamais sous l'origine ; au-dessus seulement en mode 1 (§7), dans la plage du constructeur.
4. Arrêt et retour à l'origine : température au-dessus du seuil pendant 3 s, capteurs muets pendant 5 s, bouton d'arrêt d'urgence (interface graphique, Ctrl+C dans la console).
5. **Processus de surveillance séparé** (`gpu-tuner-surveillant.exe`) : signal de vie toutes les secondes ; sans signal pendant 10 s, ou si le processus principal disparaît, il remet l'origine par l'API du pilote (NVML : décalages à 0, `ResetGpuLockedClocks`, puissance par défaut ; ADLX : `ResetToFactory`, puis valeurs sauvegardées). Il surveille aussi la température de façon indépendante. Le silence est compté avec sa propre horloge, tour par tour, d'après le **contenu** du signal (23/12/2026) : ni un changement d'heure ni une mise en veille ne le trompent. Si la remise échoue (pilote planté en même temps que le logiciel), il insiste : une minute quand le logiciel a disparu, tant qu'il est figé sinon.
6. **Journal écrit avant application** (`essais.jsonl`, écriture puis `fsync`). Au démarrage suivant, un essai « en cours » est marqué **instable** et l'origine est rétablie par une tâche planifiée « à l'ouverture de session » (droits élevés), créée au début de la recherche et supprimée à la fin.
7. Pendant la recherche : tâche de démarrage de gpu-tuner désactivée (rien n'est remis tant que la recherche n'est pas finie ; exception : une recherche en **pause** propre, origine remise et relue, n'empêche pas de remettre un réglage que l'utilisateur a appliqué ensuite et demandé de garder, `ContenuJournal.pause_propre`) ; un autre logiciel de réglage qui s'applique au démarrage (Afterburner, Precision X1, GPU Tweak…) doit être désactivé par l'utilisateur, guidé pas à pas, car gpu-tuner ne modifie jamais les fichiers d'un autre logiciel ; réglages Adrenalin remis à l'usine par la tâche de récupération. **La reprise après redémarrage demande une confirmation.**
8. Les profils existants ne sont jamais écrasés sans sauvegarde et accord.
9. Outils externes : seulement depuis les sources de `outils.toml`, après accord et vérification.
10. Toute décision de sécurité est écrite dans le journal et visible dans le rapport.

**Chasse aux bugs avant la v0.1.0 (22/12/2026)**, tout vérifié sur des cartes simulées et des imitations ; sur une vraie carte : à tester sur le PC.
- **AMD** : réglée elle aussi depuis le 26/12/2026 (demande de l'utilisateur), sans avoir jamais été essayée sur une vraie carte (B8). Le README le dit.
- **Pilote qui plante** : il ne répond plus pendant quelques secondes. L'origine est remise, avec 40 tentatives en 2 minutes au plus ; la connexion avec la carte est refaite avant chacune, car celle d'avant le plantage peut ne plus jamais répondre (RTX 5070 de l'utilisateur, 30/12/2026 : 5 tentatives en 8 s sur l'ancienne connexion, recherche arrêtée ; cause probable, à confirmer sur le PC). NVML compte ses ouvertures : celle que la fenêtre gardait pendant la recherche empêchait toute vraie réouverture, elle est donc fermée aussi. La fenêtre dit que le logiciel réessaie, et un échec complet montre la réponse de la carte. Ensuite, la carte est réinterrogée (10 s) ; si elle répond, l'essai est instable (événement Windows) ou refait, et la recherche continue. Si elle reste muette : arrêt de sécurité (point 4). Un à-coup isolé des relevés est toléré ; des relevés trop rares, ou 5 s sans relevé, ne le sont pas.
- **Ancien plafond de fréquence** : NVML ne sait pas dire s'il y en a un. Il est enlevé avant la mesure de référence, et toute première écriture l'écrit. Ordre des écritures : le décalage monte après la baisse du plafond, et descend avant sa hausse.
- **Une seule recherche ou écriture à la fois**, tous processus confondus : verrou du système sur le fichier `verrou` (`systeme/verrou.py`), rendu même si le processus est tué.
- **Tâche de démarrage** : la carte à rouvrir (`materiel.json`) et l'origine (`origine.json`) sont notées dès qu'un réglage est appliqué, même sans recherche. Un arrêt anormal plus ancien que l'application du réglage (`applique_le`) est ignoré : avec le « démarrage rapide » de Windows, il était retrouvé à chaque ouverture. Si le pilote n'est pas prêt, elle réessaie pendant 30 s.
- **Recherche coupée net** : montrée dans « Mes résultats » (« Recherche interrompue »). Appliquer un réglage la transforme d'abord en pause propre (origine remise, essai ouvert marqué instable). Une revalidation coupée reprend comme revalidation.
- **Signal de vie** gardé pendant les lectures lentes de Windows (journal d'événements) et la fermeture d'un outil bloqué.

**Deuxième passage (23/12/2026, demande de l'utilisateur)**, sous d'autres angles : horloge du PC, Windows qui s'éteint, arrêts involontaires, logiciel lancé en administrateur, installateur, erreurs mises exprès dans le code pour voir si un test les attrape, essais sur les vraies machines Windows de GitHub (`tests/test_vrai_windows.py`, `scripts/essai_installateur.ps1`). Sur une vraie carte : à tester sur le PC.
- **Variables d'environnement** (`systeme/environnement.assainir`, `installateur/avant_tout.py`) : un programme du même compte peut en poser sans droits ; celles qui font charger un fichier par un logiciel lancé en administrateur (Qt, OpenSSL, .NET, PowerShell, pilote NVIDIA) sont retirées avant tout le reste. PowerShell n'est appelé que par `commandes.powershell`.
- **Dossier d'installation** : toujours `Program Files` ; un dossier choisi ailleurs pouvait être modifié par un autre compte. L'installateur et le désinstalleur demandent de fermer le logiciel (`AppMutex`) : une désinstallation remettait l'origine en pleine recherche.
- **Outils de test** : tout ce qu'un outil a ouvert est fermé avec lui, même si Gpu-auto-tweak est tué (`outils/processus.Groupe`, groupe de processus de Windows).
- **Erreur imprévue de la bibliothèque du fabricant pendant une écriture** : origine remise tout de suite par la garde.
- **Fenêtre d'un test fermée par quelqu'un** (`ResultatCharge.fenetre_fermee`, §10.3) : elle n'accuse plus le réglage en cours, ni la carte pendant la mesure de référence. L'essai est refait ; la recherche se met en pause après trois fois.
- **Mesure de l'unité de la mémoire vidéo** (30 s, §8.1) : refaite si une autre application l'a gênée ; avant, tout le gain de la mémoire était perdu.
- **PC à deux cartes** (petit GPU du processeur activé) : une seule seconde de travail de ce petit GPU pendant la charge légère arrêtait la recherche (« FurMark a fait travailler une autre carte »). L'utilisation médiane de chaque carte est maintenant comparée, et seulement pendant les charges qui remplissent la carte réglée.
- **Tâche de démarrage** : si le journal de Windows ne répond pas, on ne sait pas comment le PC s'est arrêté ; le réglage n'est pas remis et la notification le dit. Si le pilote redémarre pile pendant la remise de l'origine, elle insiste une minute (avant, un seul essai : une partie du réglage pouvait rester, et la notification disait quand même « réglages d'origine »). Toujours rien : la notification dit de redémarrer le PC.
- **Origine remise après la fin** (commande « restaurer », surveillant qui voit le logiciel se fermer) : une recherche finie ou en pause n'apparaît plus « interrompue » (`ContenuJournal._derniere_ligne`).
- **Connexion avec la carte** : NVML compte ses ouvertures ; elles n'étaient pas toutes rendues, et la « rouvrir » après un redémarrage du pilote gardait l'ancienne (`PiloteNvml.fermer`).
- **« Tester mon PC »** écrit ses résultats dans le dossier de données du logiciel (`…\gpu-tuner\tests`), plus dans `C:\gpu-tuner-tests` : à la racine du disque, un autre compte du PC pouvait préparer ce dossier pour faire écrire le logiciel, lancé en administrateur, dans un fichier de Windows.
- **Vie privée** : le rapport « anonymisé » et `erreurs.txt` ne contiennent plus le nom de la personne, même avec un espace.
- **Certificats des outils** : nom de l'éditeur lu en respectant les guillemets (une virgule dans le nom n'en fait plus un autre).
- **Automatisations GitHub** : actions figées sur une version exacte, droits réduits, une seule publication à la fois.
- **Limites connues** : reprise en console coupée par l'extinction de Windows, l'essai en cours compte comme instable ; outil toujours en panne à la reprise, nouvelle pause ; PC éteint pendant une recherche, elle reprend à l'ouverture de session suivante.

**Contrôle de sécurité et débogage poussé (22/12/2026, demande de l'utilisateur)** : milliers de recherches et de clics au hasard, avec des pannes, des fichiers abîmés et de fausses réponses d'Internet. Tout est imité ; sur une vraie carte : à tester sur le PC.
- **Ce qui vient d'Internet** (`installation/reseau.py`) : HTTPS seulement, redirections comprises ; réponse de GitHub limitée en taille et en durée ; téléchargement coupé en route refusé ; outils vérifiés par leur empreinte SHA-256. D'un partage de la communauté, le logiciel ne garde que des nombres dans des limites sûres : aucun texte n'est affiché ni exécuté. Une mise à jour ne vient que de ce dépôt, et n'est lancée qu'après vérification de son empreinte (§15 bis). Le logiciel n'envoie que des demandes de lecture, sans aucun identifiant.
- **Droits administrateur** : programmes de Windows lancés par leur chemin complet (`systeme/commandes.py`), outils de test pris seulement aux endroits du §11.3.
- **Fichiers abîmés ou modifiés** (un PC qui plante en abîme) : relus avec méfiance (`fichiers.lire_json`, `Reglage.lu`, formes du journal), jamais une erreur à l'ouverture ni un réglage hors limites. Profil illisible au démarrage de Windows : rien n'est remis, une notification le dit.
- **Origine** (`securite/origine.py`) : notée avec sa carte avant toute écriture. Carte remplacée ou fichier abîmé : valeurs d'usine données par le pilote. Recherche coupée net qui ne peut pas être reprise (pilote mis à jour) : l'origine notée, jamais le réglage d'essai resté sur la carte (AMD). **Carte AMD, PC planté (01/01/2027)** : elle garde le réglage d'essai au redémarrage. Si la reprise automatique ne peut pas repartir (outil disparu, disque plein…), elle remet l'origine ; l'ouverture de la fenêtre aussi (`resultats.remettre_interrompue`), sans rien changer à la recherche, qui reste à reprendre.
- **Carte qui ne répond pas pendant un clic** (son pilote redémarre) : la fenêtre le dit et garde ce qu'elle sait ; « réglages d'origine remis » n'est affiché que si c'est relu ; « Éteindre le PC quand c'est fini » a lieu quand même.
- **Disque plein** : l'origine est remise, un message le dit, la recherche reprend quand la place est revenue. Un réglage impossible à noter n'est pas laissé sur la carte. **Corrigé le 01/01/2027** (clics au hasard dans la fenêtre, disque plein) : le surveillant ne pouvait pas remettre l'origine si le journal s'arrêtait au milieu d'une ligne ; « Revenir aux réglages d'origine », changer de langue et « Éteindre le PC quand c'est fini » échouaient ; un surveillant resté ouvert après la recherche aurait enlevé le réglage appliqué ensuite.
- **Portables** : limite de puissance lisible, mais gérée par le fabricant (« Laptop GPU », « Max-Q », ou écriture refusée par le pilote) : jamais changée, et ses variations ne comptent pas.
- **Fabrication de l'installateur** : programmes figés à une version et une empreinte (`installateur/dependances.txt`), droits minimaux pour les automatisations GitHub.
- **Limites connues** : FurMark et Blender sont rangés dans le dossier de l'utilisateur et lancés en administrateur : un virus déjà présent sur sa session pourrait les remplacer. Un portable non reconnu, dont la limite de puissance se règle mais bouge toute seule, arrête la recherche avec un message. Disque plein pendant le tout premier essai : cet essai compte comme coupé, donc instable.

## 12 bis. Ventilateurs (demande de l'utilisateur, 26/12/2026)

> « Un système pour faire une courbe de ventilation manuelle et des préréglages optimisés selon nos températures et à quel
> point on veut que la carte est silencieuse : couper les ventilateurs (si la carte a un mode 0 rpm) en dessous de 60 °C,
> 100 % à partir de 90, puis pour le mode optimisé faire des tests pour avoir les compromis température / vitesse sans
> jamais perdre de performances. »

**Choix, onglet « Ventilateurs »** : « Automatique » (la carte décide, comme à l'origine), « Silencieux », « Équilibré », « Frais » (trouvés par des tests sur cette carte ; grisés avant), « Ma courbe » (six points, de 60 à 85 °C, à la souris ou au clavier). Rien ne change sans « Appliquer ». Case « Remettre cette courbe à chaque démarrage de Windows ».

**Deux règles, quelle que soit la courbe** (`ventilation.py`) : sous 60 °C, ventilateurs coupés si la carte sait le faire ; à partir de 90 °C, 100 %. Entre les deux, la vitesse ne descend jamais quand la température monte. Pas d'à-coups : elle ne redescend que 3 °C plus bas, et la coupure attend 20 s.

**Arrêt complet** : NVML n'accepte qu'une vitesse dans la plage de la carte (souvent 30 à 100 %) ; l'arrêt n'existe alors que dans le mode automatique de la carte. Sous 60 °C, les ventilateurs lui sont donc rendus : elle les coupe à son propre seuil. Une carte dont la plage commence à 0 les reçoit à 0 %. À tester sur le PC.

**Programme permanent** (`gpu-tuner-ventilateurs.exe`, en Rust, dossier `ventilateurs/`) : NVIDIA n'a pas de courbe, un logiciel doit donc lire la température et écrire la vitesse en continu, fenêtre ouverte ou non. Côté logiciel, `securite/ventilateurs.py` le lance et l'arrête.

- Le **conducteur** (un seul, verrou) lit la température et écrit la vitesse seulement quand elle change. Température illisible, carte muette, autre carte, vitesse non prise en compte : il rend les ventilateurs à la carte.
- Le **gardien**, un second programme lancé avant la première écriture, les rend si le conducteur disparaît ou se fige, ou s'ils restent trop lents sur une carte très chaude. Les deux se parlent par des tuyaux, un octet à la fois. Il s'arrête quand la carte s'occupe elle-même de ses ventilateurs depuis deux minutes, et revient avant la prochaine vitesse imposée.
- Un **autre logiciel** règle aussi les ventilateurs : on lui laisse la place, et l'onglet le dit.
- Pendant une **recherche** ou les tests des ventilateurs, le conducteur s'efface (`Effacement`), puis reprend tout seul. La recherche les met à fond avant les tests de performance de la fin, ou avant tous si la case est cochée (§9.1), et les rend avant chaque test.
- **Mise à jour et désinstallation** : arrêt demandé d'abord (`gpu-tuner-cli.exe arreter-ventilateurs`), ventilateurs rendus. Un redémarrage du PC efface aussi la vitesse imposée. Tâche planifiée à part : « gpu-tuner - ventilateurs ».
- « Revenir aux réglages d'origine » remet aussi « Automatique ».
- Toute écriture passe par `GardeVentilateurs` (`securite/garde.py`) ou, dans le programme en Rust, par son équivalent `ventilateurs/src/garde.rs` (mêmes règles) : jamais plus lent que 20 % (ni que le minimum de la carte), sauf l'arrêt complet.

**Le moins de ressources possible** (demande de l'utilisateur, 26/12/2026 : « Écris le programme en arrière-plan en Rust et optimise un max les ressources utilisées ») :

- aucune dépendance, un seul fichier de moins d'un demi-Mo, un seul fil pour le conducteur ;
- une lecture toutes les secondes quand la température bouge ou dépasse 80 °C, toutes les 2 s quand elle est stable, toutes les 4 s quand la carte est froide. Le gardien lit la carte au même moment, sans réveil de plus ;
- aucune écriture sur le disque en marche. Windows réveille le programme quand le choix change, et `user32` n'est chargée que par le conducteur, pour savoir que Windows s'éteint ;
- pendant une recherche, la bibliothèque NVIDIA est fermée. Carte absente ou muette : cherchée de moins en moins souvent, une fois par minute au plus ;
- « mode efficacité » de Windows demandé pour les deux programmes, en priorité normale.

Mesuré sous Windows (machine de GitHub, carte simulée à 70 °C, 26/12/2026), conducteur et gardien ensemble :

| | Démo 23 (Python) | Rust |
|---|---|---|
| Mémoire réservée | 30,1 Mo | 1,8 Mo |
| Mémoire du Gestionnaire des tâches | 26,3 Mo | 0,4 Mo |
| Processeur | 187 ms par minute | trop peu pour être compté (moins de 16 ms) |

S'y ajoute, avant comme après, ce que prend la bibliothèque du pilote NVIDIA : à mesurer sur le PC.

La courbe est calculée en Rust par ce programme et en Python par les tests des préréglages : `tests/fixtures/regulateur.csv` est vérifié des deux côtés. La bibliothèque NVIDIA est prise seulement dans le dossier de Windows ; le raccourci des essais, qui en charge une imitation (`ventilateurs/faux_nvml`), n'est pas dans la version livrée (`scripts/compiler_ventilateurs.py` le vérifie).

**Tests des préréglages** (`optimiser_ventilateurs.py`, environ 1 h 30), avec le réglage de la carte appliqué à ce moment-là, et **la limite de puissance baissée à 80 %** (demande de l'utilisateur, 30/12/2026 : « plus réaliste d'un jeu lourd, qui va consommer à peu près 80 % du power limit ») :

1. référence, ventilateurs laissés à la carte : score, fréquence, température en charge lourde ;
2. paliers : des vitesses fixes, chacune 7 minutes en charge lourde puis 3 scores. Un palier est gardé seulement si la carte reste stable, ne dépasse pas 81 °C, et perd moins de 1 % de score **et** de fréquence ;
3. vérification de la courbe la plus silencieuse, suivie pour de vrai pendant toutes les charges. Si elle ne tient pas, elle recule d'un palier et recommence ;
4. la même courbe avec la vraie limite de puissance, 7 minutes en charge lourde : la carte ne doit pas surchauffer. Sinon, un palier de moins aussi. La perte de performances n'est pas mesurée à cette étape : au-delà de 80 %, la carte est plus chaude que la température visée, et ses ventilateurs accélèrent (100 % à 90 °C).

Avant chaque étape, la carte est refroidie ventilateurs à fond, comme pour la comparaison finale d'une recherche (§9.1). Pas entre la charge lourde et ses 3 scores : ils mesurent ce que perd une carte chaude. La charge lourde part donc de froid : 7 minutes au lieu de 5, pour que la température soit stable à la fin.

La limite de puissance est baissée par `GardePuissance` (`securite/garde.py`), seule (`ecrire_puissance` : le plafond de fréquence d'un undervolting n'est pas relisible, il ne faut pas y toucher), jamais au-dessus de la valeur trouvée. Carte qui ne descend pas jusque-là : son minimum (souvent −10 % sur AMD). Carte qui refuse : tests à pleine puissance. La valeur d'avant est notée dans `puissance_essais.json` avant l'écriture et remise à la fin ; après un arrêt brutal, elle l'est à l'ouverture de la fenêtre, avant toute écriture, avant une recherche (elle deviendrait l'origine) et au démarrage de Windows. RTX 5070 : 200 W sur 250 W. À tester sur le PC.

Chaque niveau prend la vitesse la plus lente qui garde la carte sous sa température visée : 80 °C (Silencieux), 73 °C (Équilibré), 66 °C (Frais). « Sans perte » veut dire : **sans perte mesurable (moins de 1 %)**, la précision de la mesure. Si le réglage de la carte change ensuite, l'onglet demande de refaire les tests.

**AMD** (26/12/2026, `securite/ventilateurs_amd.py`). Le pilote AMD suit lui-même une courbe de quelques points (leur nombre est fixé par la carte) : elle lui est confiée une fois, par `GardeVentilateurs.suivre`, et aucun programme ne tourne.

- La courbe est ramenée au nombre de points de la carte (`ventilation.points_pour`, écart le plus petit possible), finit à 100 % à 90 °C, puis elle est relue. Refusée ou mal relue : courbe d'usine remise. L'arrêt à froid est celui du pilote (« zero RPM ») : c'est lui qui choisit la température, pas nos 60 °C.
- Tests des préréglages : une « vitesse fixe » est une courbe plate qui remonte à 100 % à 100 °C. Elle reste donc sans danger si le logiciel disparaît : pas de gardien, juste un fichier `ventilateurs_essais`, et la courbe d'usine est remise à l'ouverture suivante.
- La documentation d'AMD ne dit pas quelle température le pilote regarde. Si, pendant la vérification, les ventilateurs tournent plus vite que prévu, l'écart entre le point le plus chaud et la température de la carte est mesuré et la courbe décalée d'autant (15 °C au plus), puis vérifiée de nouveau.
- La remise d'usine d'ADLX efface aussi la courbe : `PiloteAdlx` la repose aussitôt. La courbe est retirée pendant une recherche, puis reposée. Effacée par un plantage ou une mise à jour du pilote : reposée à l'ouverture de la fenêtre et au démarrage de Windows. Une courbe choisie ailleurs (logiciel d'AMD) n'est jamais écrasée.
- Un réglage automatique actif dans le logiciel d'AMD fait refuser l'écriture (`ADLX_RESET_NEEDED`). Pour l'overclocking : remise d'usine, puis nos réglages. Pour les ventilateurs seuls : refus expliqué, car cette remise effacerait aussi l'overclocking.

**Limites** : cartes de bureau seulement. Portables : ventilateurs gérés par le fabricant. Sur la vraie carte : **à tester sur le PC** (partie 7 de TESTS_PC.md ; AMD : annexe A2, jamais essayé).

## 13. Architecture

- **Langage : Python 3.12** (wheels officiels `amd-adlx` et `nvidia-ml-py`, développement rapide, tests faciles). Aucun autre langage n'est nettement meilleur pour ADLX (le binding Python est officiel) ni pour l'installation (PyInstaller + Inno Setup). Seule exception (26/12/2026) : le programme des ventilateurs, qui tourne en permanence, est en Rust (§12 bis).
- **Interface** : CLI d'abord (`argparse`), puis interface graphique PySide6, dans la langue de Windows (§15 ter) : choix du mode, réglages, progression en direct, graphique température/fréquence, **bouton d'arrêt d'urgence** toujours visible.

```
gpu_tuner/
  noyau/          moteur, état de la recherche, journal d'essais, estimation de durée
  strategies/     nvidia.py, amd.py (algorithmes du §8)
  securite/       garde.py (seul point d'écriture), bornes.py, surveillant.py, recuperation.py
  materiel/       interface PiloteGPU ; nvidia_nvml.py et amd_adlx.py (adaptateurs écrits pour une API au format du
                  fabricant : la vraie bibliothèque en partie B, une imitation en partie A) ; simulation/ (cartes
                  simulées, imitations de NVML et ADLX avec les mêmes noms de fonctions)
  outils/         interface OutilDeTest ; furmark.py, blender.py, memtest_vulkan.py,
                  presentmon.py, wukong.py, ffxiv.py, creneaux.py, guide.py, simules.py
  analyse/        criteres.py (§10), statistiques.py, lecteurs de sorties (console, JSON, CSV, journal)
  systeme/        journal d'événements Windows, activité, veille, secteur, processus en conflit
  installation/   outils.toml, téléchargement, SHA-256, Authenticode, winget, Steam
  rapport/        HTML + JSON, anonymisation
  ia/             (facultatif) client Ollama local, propositions → garde
  interface/      cli.py, gui/
ventilateurs/     programme permanent des ventilateurs, en Rust (§12 bis) ; faux_nvml/ : imitation de NVML pour ses essais
donnees/          outils.toml, conflits.toml, validations.toml
tests/            unitaires, propriétés (hypothesis), bout en bout sur GPU simulés, fixtures de sorties réelles
```

- **Adaptateur par outil** : `OutilDeTest` déclare `types_de_charge`, `est_disponible()`, `preparer()`, `lancer(duree, options) → Execution`, `analyser(execution) → Mesure`. Ajouter un outil = un fichier + une entrée dans `outils.toml`, sans toucher au moteur.
- **Interface matérielle** `PiloteGPU` : `identifier()`, `lire_plages()`, `lire_etat()`, `capteurs()`, `appliquer(jeton, reglage)`, `relire()`, `restaurer_origine(jeton)`.
- **Moteur déterministe** : même historique et mêmes mesures → mêmes décisions ; fonctionne sans IA et sans Internet.
- **GPU simulés** NVIDIA et AMD : courbe, plages, limite de puissance, bridage thermique, seuil de stabilité caché par point, instabilité en charge légère, correction d'erreurs VRAM (score qui baisse), réinitialisation du pilote qui remet l'origine, redémarrage simulé. Bruit de mesure paramétrable et graine fixe.
- **Rapport** : HTML et JSON ; avant/après (scores, images par seconde moyennes et 1 % bas, watts, températures, fréquences, tension), historique de tous les essais, mention « validé automatiquement » / « validé aussi en charge de jeu » / « validation guidée réussie », bandeau « expérimental » si besoin. **Export anonymisé** : sans nom d'utilisateur, nom du PC, numéros de série, chemins personnels ni identifiants matériels uniques (identifiant PCI du modèle conservé).

## 14. Couche IA facultative

- Désactivée par défaut ; **locale uniquement** (ton choix) : un modèle installé par l'utilisateur (par exemple avec Ollama), joint seulement sur `localhost`. Aucune donnée ne sort du PC.
- Elle lit l'historique (JSON), **propose** le prochain essai et **explique** les résultats en français.
- Ses propositions passent par la même garde que le moteur ; si elle se tait, se trompe ou est indisponible, le moteur déterministe continue seul.
- Aucun accès au pilote, aux fichiers ni au terminal.

## 15. Commandes prévues

```
gpu-tuner diagnostic [--json]
gpu-tuner outils {liste,installer,verifier}
gpu-tuner rechercher --mode {oc,oc-uv,uv} [--duree {rapide,normale,approfondie}]
                     [--temp-max-gpu 90] [--perte-max 0] [--autoriser-puissance N] [--undervolting]
                     [--outils ...] [--vram] [--simulation {nvidia,amd,...}]
                     (le vrai matériel exige --hardware et une confirmation tapée ; mode simulé par défaut)
gpu-tuner pause | reprendre | restaurer
gpu-tuner validation-guidee
gpu-tuner rapport [--anonyme] [--sortie fichier.html]
```

## 15 bis. Interface pour débutants (première version publique)

Demande de l'utilisateur, 20/12/2026 : à l'ouverture de la version publique, une fenêtre **très simple**, faite
pour quelqu'un qui n'a jamais réglé une carte graphique. L'interface technique actuelle (tableau origine /
demandé / appliqué, journal des écritures) reste accessible par un lien « Détails » mais n'est plus l'écran
d'accueil. Pas de mode « agressif » : la sévérité des tests reste la même pour tout le monde.

**Écran d'accueil**

- Le nom de la carte, en une ligne (« NVIDIA GeForce RTX 5070 »).
- **Trois grands boutons**, chacun avec une phrase d'explication et une **durée estimée** dessous :
  - « Plus de performances » (mode 1) : la carte va plus vite, chauffe et consomme un peu plus.
  - « Un peu plus de performances, sans chauffer plus » (mode 2).
  - « Un peu moins de chaleur et de bruit » (mode 3).
  - Sous chaque bouton, ce qui change (performances, chaleur, bruit, consommation) : **volontairement prudent
    et approximatif** (demande de l'utilisateur, 20/12/2026), par exemple « Un peu plus, souvent +3 à +6 %
    environ » ; mieux vaut une bonne surprise qu'une promesse.
  - Durée estimée : calculée avant le départ (§8.4), puis corrigée d'après les vraies durées mesurées sur le
    PC de l'utilisateur ; affichée « environ 2 h ». Rappel sous les boutons : ne pas utiliser le PC pendant la
    recherche, il peut redémarrer, la recherche reprend seule.
- En bas, un bouton **« Mes résultats »**.

- Case **« Recherche rapide »** (demande de l'utilisateur, 22/12/2026), décochée à chaque ouverture : durée « rapide » du §8.4 au
  lieu de « normale » (montée plus courte, validation longue de 25 à 30 min au lieu de 1 h à 1 h 20 ; dès que la limite est touchée, essais
  aussi longs qu'en normale : la validation échoue environ 2 fois moins, pour une durée totale plus longue de 0 à 20 % en simulation) ; les durées sous les
  boutons changent aussitôt. Une reprise et une revalidation gardent la durée de la recherche d'origine. L'idée de
  départ, monter de 30 MHz en 30 MHz puis finir à 15, a été mesurée sur cartes simulées et écartée : elle **rallonge** la
  montée du décalage, qui se fait déjà par 60 ou 75 MHz avant de finir à 15 ; pour le plafond du mode 3, seul à descendre de
  15 en 15, elle ne gagne que 1 % de temps et peut coûter une validation longue de plus. Mesuré (80 cartes simulées par cas) : environ 2 fois moins de temps en modes 2 et 3,
  un quart à un tiers de moins en mode 1, aucun réglage retenu instable. Vraie durée et stabilité en jeu : à tester sur le PC.

**Écran « Mes résultats »**

- Un résultat par mode déjà cherché, en mots simples et **pessimistes** : performances arrondies vers le bas,
  consommation (par 5 W) et température vers le haut, bruit (non mesuré) déduit de la consommation :
  « environ +6 % de performances, environ +15 W, environ +3 °C, ventilateurs sans doute plus audibles », avec
  la date et la version du pilote du test ; les valeurs exactes dans le rapport complet, en lien.
- « Ma carte » : les données du fabricant, pas celles du pilote : la mémoire vidéo est la taille vendue (une
  RTX 5070 : 12 Go, alors que le pilote annonce environ 11,9 Gio, une partie étant réservée).
- Pour chaque résultat, trois actions :
  - **« Appliquer »** : applique le réglage validé, par la garde (bornes, relecture), et propose de le remettre
    à chaque démarrage de Windows (tâche de démarrage, §12). Un seul réglage actif à la fois.
  - **« Réappliquer »**, si le réglage a disparu (redémarrage sans la tâche, mise à jour du pilote) :
    - pilote inchangé → réappliqué directement ;
    - pilote changé → **choix proposé, à confirmer par l'utilisateur** : « Revalider (conseillé) » :
      validation longue et mesure seules, §8.3, pas de nouvelle recherche ni de nouvelle marge ; durée = la
      validation longue du test d'origine + environ 25 min (rapide : environ 45 min, normale : environ
      1 h 25, approfondie : environ 3 h 25 ; corrigé le 22/12/2026) ou « Réappliquer
      quand même » (avec l'avertissement qu'un nouveau pilote peut rendre le réglage instable).
  - **« Voir les valeurs pour MSI Afterburner »** : pour qui préfère régler avec Afterburner plutôt que de
    laisser gpu-tuner le faire. Pas à pas, avec des captures : Core Clock, Memory Clock, Power Limit ; en
    modes 2 et 3, la courbe (plafond) expliquée simplement. **Les unités d'Afterburner ne sont pas encore
    vérifiées** (en particulier la mémoire : la RTX 5070 compte 2 MHz de décalage NVML pour 1 MHz mesuré) :
    à vérifier sur le PC avant de les afficher (§2.2 : ne rien inventer). Si Afterburner applique le
    réglage, la tâche de démarrage de gpu-tuner est désactivée, pour ne pas régler la carte deux fois.
- Un bouton **« Revenir aux réglages d'origine »** toujours visible.
- Un panneau **« Réglage personnalisé »**, pour qui connaît déjà ses valeurs (par exemple un résultat trouvé
  avec une version qui ne gardait pas encore « Mes résultats ») :
  - bouton **« Entrer mes valeurs… »**, actif seulement si la carte est prise en charge. Présentation à la
    manière des logiciels d'overclocking connus (demande de l'utilisateur), aux couleurs de gpu-tuner :
    partie **« OVERCLOCKING »** avec, pour chaque réglage, un nom en capitales (« CORE CLOCK (MHz) »,
    « MEMORY CLOCK (MHz) », « POWER LIMIT (W) » ou « (%) » sur AMD), un curseur et une case liés (« +150 »
    pour un ajout), une phrase simple, les limites et l'origine ; la puissance en W indique aussi le
    pourcentage de l'origine. Pas de tension au-dessus de l'origine, ni limite de température (non pilotée
    par gpu-tuner) ; les ventilateurs ont leur onglet (§12 bis). Les dernières valeurs entrées pour cette carte sont proposées ;
  - Memory Clock : c'est la valeur de gpu-tuner (décalage NVML) ; son lien avec la valeur d'Afterburner
    n'est pas vérifié (voir « Voir les valeurs pour MSI Afterburner ») : la fenêtre le dit ;
  - bouton **« Undervolting ▸ »**, qui ouvre une partie à part, comme un éditeur de courbe. NVIDIA (pas de
    case « tension », NVML ne la règle pas) : « FRÉQUENCE MAXIMALE (MHz) » (plafond) ; avec Core Clock
    au-dessus, la carte atteint cette fréquence avec moins de tension ; un exemple « pour comprendre, pas
    à copier ». AMD : « TENSION MAXIMALE (mV) ». Fermée : pas de fréquence maximale, tension d'origine.
    Ouverte d'office si les valeurs proposées sont un undervolting. Rappel : le mode 3 trouve et teste
    les valeurs ;
  - avant d'écrire, un **avertissement** à confirmer (« Attention : réglage non testé ») : non testé par
    gpu-tuner, peut faire planter un jeu ou redémarrer le pilote ; sécurités actives ; en cas de souci,
    « Revenir aux réglages d'origine » ou redémarrer le PC ;
  - limites (`bornes_personnalisees`) : la plage du pilote, mais les règles de sécurité restent : jamais une
    tension au-dessus de l'origine, décalages bornés par nos maxima (§12) ; la puissance peut aller jusqu'au
    maximum du fabricant ;
  - écriture par la garde (relecture), profil `mode = "personnalise"`, valeurs gardées dans
    `resultats/personnalise.json` ; la tâche de démarrage le réapplique comme un résultat validé (pas après
    un plantage). Un seul réglage actif à la fois.

**Mots** : pas de « décalage », « plafond », « NVML » sur l'écran d'accueil ni dans « Mes résultats » (ils
restent dans « Détails » et le rapport). Tout en mots simples, sans jargon, dans chaque langue (§15 ter).

**Avancement** :
- Phase 1 (démonstration) : `gpu_tuner/interface/accueil.py` (accueil à 3 cartes, onglets « Réglage
  automatique », « Mes résultats », « Ma carte ») et `gpu_tuner/resultats.py` (un résultat par mode dans
  `resultats/<mode>.json` et son rapport, gains en mots simples, durée estimée corrigée par la durée mesurée,
  appliquer et revenir à l'origine par la garde).
- Phase 2 :
  - revalidation seule (`Options.revalider`, `Session.valider_final(…, marges=False)`) : le résultat porte
    ensuite le nouveau pilote ; échec → « relancez une recherche complète » ;
  - remise au démarrage (`systeme/tache_demarrage.py`, commande `demarrage`) : demandée après « Appliquer »,
    tâche planifiée à l'ouverture de session, rien n'est remis après un arrêt anormal (Kernel-Power 41 depuis
    le démarrage) ou inconnu (journal de Windows illisible), une recherche interrompue ou un pilote changé (le résultat n'est alors plus « appliqué ») ;
    supprimée par « Revenir aux réglages d'origine » et la désinstallation ;
  - vraie carte (`interface/cartes.py`) : édition publiée, NVIDIA ; la recherche est celle de la commande
    `rechercher` réelle (surveillant, reprise après un plantage en console) ; « Détails » ouvre le rapport.
- Outils de test installés tout seuls (B5, §11.3) : plus besoin des raccourcis de test du menu Démarrer.
- Reste : valeurs pour Afterburner (bouton grisé tant que les unités ne sont pas vérifiées). Tout ce qui
  touche la vraie carte et Windows : à tester sur le PC.

## 15 ter. Langues

Demande de l'utilisateur, 22/12/2026 : le logiciel parle toutes les grandes langues d'Europe et du monde, garde
les mots universellement anglais (« undervolting »…) sauf là où la communauté du pays en dit un autre, et suit
la langue de Windows au lancement. Définition d'une grande langue, chiffres, mots choisis et sources :
docs/TRADUCTIONS.md.

- **28 langues** : français (écrit dans le code), anglais, allemand, espagnol, italien, portugais (Brésil et
  Portugal), néerlandais, polonais, russe, ukrainien, tchèque, hongrois, roumain, grec, suédois, turc, arabe,
  ourdou, hindi, bengali, chinois simplifié et traditionnel, japonais, coréen, thaï, vietnamien, indonésien.
- **Choix** (`gpu_tuner/langue.py`) : celle de l'onglet « Options » (liste des 28 langues, chacune dans la sienne ;
  demandé le 22/12/2026), gardée dans `langue.json` et appliquée aussitôt, sans relancer ; par défaut « Automatique » :
  la première langue d'affichage de Windows qui soit traduite, sinon l'anglais. Option cachée `--langue`, variable
  `GPU_TUNER_LANGUE` (transmise au surveillant et aux fenêtres de console ouvertes par le logiciel).
- **Fenêtre et rapport** : 28 langues. **Console et pannes rares** : français et anglais. **Journal** : les raisons
  y sont écrites dans la langue du moment ; types de ligne, verdicts et modes ne sont jamais traduits, et aucune
  décision ne dépend d'un texte traduit.
- **Mise en page** : boutons et textes ne sont jamais coupés, dans chaque langue et sur un petit écran ; arabe et
  ourdou de droite à gauche ; polices de Windows pour les écritures que les polices du logiciel n'ont pas
  (`tests/test_langues.py`, images par `tests/galerie.py`).
- **Installateur** : mêmes 28 langues, choisies par Inno Setup d'après la langue d'affichage de Windows, sans
  question.
- Les traductions ont été écrites par une IA et n'ont pas été relues par des personnes dont c'est la langue.
- À tester sur le PC : l'aspect réel des fenêtres et de l'installateur dans un Windows en français, puis dans une
  autre langue (surtout chinois, japonais, arabe), et la notification de Windows.

## 16. Cas limites

1. Plusieurs cartes dédiées : choix demandé ; les autres ne sont jamais modifiées.
2. Portable : secteur exigé, débranché pendant la recherche → pause (sur batterie, la carte est bridée et le réglage en cours serait accusé) ; GPU verrouillé (plages nulles, interface non prise en charge) → explication, rien n'est modifié ; limite de puissance gérée par le fabricant → laissée telle quelle (§12) ; carte en mode hybride (Optimus) : les tests de jeu doivent tourner sur la carte dédiée (vérifié par PresentMon et la charge GPU).
3. Carte non prise en charge ou pilote trop ancien → explication et lien vers le pilote officiel.
4. Mise à jour du pilote ou changement de carte entre deux sessions → référence invalide, nouvelle référence (empreinte : identifiant PCI, sous-système, version du pilote et du BIOS vidéo).
5. Version d'un outil différente de la référence → nouvelle référence pour cet outil.
6. Carte déjà bridée thermiquement à l'origine → avertissement ; seul le mode 3 est permis.
7. Carte toujours limitée par la puissance → la hausse de fréquence n'apporte rien : arrêt rapide du mode 1 avec explication, mode 2 conseillé.
8. (Sans objet depuis le 20/12/2026 : concernait Cinebench, retiré. Numérotation conservée.)
9. Windows 10 → FFXIV Dawntrail à la place d'Evercold.
10. Images par seconde plafonnées (synchronisation verticale, limiteur du pilote) → détection d'un plateau, avertissement, tests de jeu non concluants.
11. Autre logiciel d'overclocking actif ou réglage automatique du constructeur actif → refus de démarrer tant qu'il n'est pas fermé ou désactivé.
12. Redémarrage Windows en attente ou mises à jour en cours → avertissement avant de démarrer.
13. Afterburner ou un autre logiciel de réglage installé → toléré s'il est fermé et ne s'applique pas au démarrage ; sinon gpu-tuner explique comment le désactiver et attend. Son réglage serait sinon appliqué par-dessus le nôtre.
14. Réglages déjà modifiés au départ (décalages ≠ 0, ADLX `IsAtFactory` faux) → sauvegarde, puis proposition de revenir à l'usine pour la référence ; si l'utilisateur refuse, l'état actuel devient « origine ».
15. Panne de courant ou écran noir → journal + tâche de récupération (§12).
16. Session de bureau à distance → refus (le GPU de rendu n'est pas le bon).
17. Espace disque insuffisant pour les outils (Wukong et FFXIV : environ 15 Go) → taille affichée avant accord ; outils de jeu facultatifs.
18. Température ambiante qui change pendant une longue recherche → comparaisons limitées à ± 3 °C (§9.1).
19. Wukong : conditions d'utilisation qui interdisent l'automatisation, ou menu changé par une mise à jour → Wukong passe en validation guidée.
20. Plantage qui fige le PC sans événement → détecté au démarrage suivant par le journal (§12.6).
21. Antivirus qui bloque un outil → message avec le nom de l'outil et le test devenu impossible.

## 17. Étapes de développement

Chaque étape se termine par un commit et, pour les étapes importantes, par l'envoi de `gpu-tuner.zip`. La **commande de preuve** doit réussir pour considérer l'étape terminée.

### Partie A — faisable sans PC (serveur Linux, GPU simulés)

GPU simulés, module de sécurité, journal des essais, moteur de recherche, interface, rapport, installateur testé avec de faux téléchargements, couche IA testée avec un faux modèle. Pour les outils réels : seulement l'interface commune et une version simulée, **sans inventer ni format de fichier ni option de ligne de commande**.

**Statut : partie A terminée le 18 décembre 2026** (tableau mis à jour avec les fichiers réels ; toutes les commandes se lancent depuis la racine du dépôt, après `pip install -e ".[dev]"`).

| # | Étape | Fait | Commande qui prouve qu'elle est terminée |
|---|---|---|---|
| A0 | Squelette, lint, CI Linux, fichiers du dépôt, protections de développement (hook + règles deny) | ✅ | `ruff check . && python scripts/verifier_depot.py --ci && python -m pytest -q tests/test_depot.py` |
| A1 | Journal d'essais écrit avant application, ligne tronquée tolérée | ✅ | `python -m pytest -q tests/test_journal.py` |
| A2 | Module de sécurité : bornes, garde, jeton, relecture, tests de propriétés (valeurs absurdes) | ✅ | `python -m pytest -q tests/test_garde.py && python scripts/verifier_ecritures.py` |
| A3 | GPU simulés NVIDIA et AMD (limite cachée, bruit, température, puissance, VRAM à corrections d'erreurs, plantages, redémarrage) et imitations NVML/ADLX | ✅ | `python -m pytest -q tests/test_garde.py tests/test_robustesse.py` |
| A4 | Interface commune des outils + outils simulés (dont charge en créneaux) | ✅ | `python -m pytest -q tests/test_robustesse.py -k "bloque or urgence"` |
| A5 | Critères du §10 (stable / instable / non concluant) | ✅ | `python -m pytest -q tests/test_robustesse.py -k "vram or visee or juger"` |
| A6 | Moteur + stratégies NVIDIA et AMD : 100 GPU simulés par marque, 3 modes, sous la limite cachée avec la marge | ✅ | `python -m pytest -q tests/test_recherche_masse.py` |
| A7 | Reprise après arrêt brutal à chaque étape, redémarrage simulé | ✅ | `python -m pytest -q tests/test_reprise.py tests/test_cli.py -k "arret or kill"` |
| A8 | Surveillant séparé (logiciel figé ou disparu) et tâche de démarrage | ✅ | `python -m pytest -q tests/test_surveillant_demarrage.py` |
| A9 | Rapport HTML/JSON et export anonymisé | ✅ | `python -m pytest -q tests/test_cli.py -k rapport` |
| A10 | Interface en ligne de commande (simulé par défaut, `--hardware` + phrase tapée) | ✅ | `python -m gpu_tuner --help && python -m pytest -q tests/test_cli.py` |
| A11 | Gestionnaire d'outils : fichier des versions, empreintes, signatures, hors ligne, sans gestionnaire de paquets, Steam, désinstallation | ✅ | `python -m pytest -q tests/test_installation.py` |
| A12 | Interface graphique PySide6 (tests sans écran) | ✅ | `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_gui.py` |
| A13 | Couche IA locale (faux modèle ; réponses absurdes sans effet) | ✅ | `python -m pytest -q tests/test_ia.py` |
| A14 | Workflows GitHub Actions, PyInstaller, Inno Setup **écrits mais jamais exécutés** (à tester sur le PC / sur GitHub) | ✅ écrit | `python scripts/verifier_depot.py --ci` |

| A15 | Corrections de la revue indépendante (22 points : sécurité et bon fonctionnement), un test par point | ✅ | `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_corrections_revue.py && python scripts/verifier_ecritures.py` |
| A16 | Modes redéfinis (§7) : OC = + perfs + chaleur (puissance au maximum du fabricant), OC+UV = même chaleur + perfs, UV = mêmes perfs − chaleur | ✅ | `python -m pytest -q tests/test_modes.py tests/test_recherche_masse.py` |

**Règles précisées par la revue (A15)** :
- Un réglage autre que l'origine n'est actif **que pendant un essai ouvert dans le journal** (ESSAI_PREVU écrit, VERDICT pas encore) ; l'origine est remise et relue **avant** d'écrire le verdict, même stable. La mesure de l'unité VRAM (AMD) est un essai journalisé comme les autres (phase `calibration_vram`).
- Ctrl+C, fermeture de la fenêtre, restauration ratée : l'origine est remise (deux tentatives) ; si elle ne peut pas être relue, statut `restauration_echouee`, aucun profil, le surveillant reste actif et la marche à suivre est affichée.
- Le surveillant doit être **prêt avant la première écriture** (sinon aucune recherche) ; il continue après une alerte, surveille aussi la température (max + 5 °C), et ne s'arrête sur « fin normale » que si l'origine a été remise. Sous Windows, le processus principal est testé par OpenProcess / GetExitCodeProcess (à tester sur le PC).
- §10.2 : code de sortie anormal sans message de plantage, ou outil qui ne finit pas → **instable**. §10.3 : la règle des 25 % de mesures bridées s'applique à la vérification du point visé, par charge haute fréquence (charge légère et score depuis le 20/12/2026 : une seule charge non bridée qui atteint sa fréquence visée suffit) ; une fréquence au-dessus du plafond demandé (NVML ne le relit pas) → non concluant puis arrêt de sécurité. Une dérive de température n'est pas un problème d'environnement et ne provoque pas de pause ; trois non concluants dus à l'environnement → pause.
- Reprise : toujours confirmée (sans terminal : refusée sauf `--oui`) ; un refus clôt l'essai coupé comme instable et remet l'origine. L'origine d'une reprise vient du journal.
- Empreinte de carte : marque, identifiant PCI, sous-système, BIOS, pilote et identifiant unique haché : un profil n'est jamais réappliqué sur une autre carte du même modèle.
- Réglages déjà modifiés au départ : sauvegarde dans `sauvegardes/`, avertissement, et proposition de partir des valeurs d'usine.
- Installateur : sur un hébergeur partagé (github.com…), le domaine de l'éditeur doit inclure son compte ; winget n'est utilisé que si l'installateur qu'il télécharge est chez l'éditeur ; le signataire est comparé **exactement** (nom commun du certificat, à relever sur le PC).
- IA locale : ni mandataire (variables HTTP_PROXY ignorées) ni redirection.
- `scripts/verifier_ecritures.py` voit aussi les appels par nom (`getattr`, concaténations de textes) et analyse `outils_pc/`, avec des exceptions motivées.
- **Préalable à la partie B (NVAPI)** : les fonctions privées restent désactivées sans accord explicite de l'utilisateur, et toute écriture NVAPI passera par la garde avec relecture.

**Volontairement absent de la partie A** (sinon il aurait fallu inventer des formats) : les adaptateurs des vrais outils (FurMark 2, Blender Benchmark, memtest_vulkan, PresentMon, benchmarks de jeu) et leurs analyseurs de résultats, le branchement sur les vraies bibliothèques NVML/ADLX, la lecture du journal d'événements Windows, la tâche planifiée Windows et l'exécution réelle des installateurs. Les vrais fichiers de sortie nécessaires sont listés à la fin de TESTS_PC.md.

### Partie B — nécessite les résultats de TESTS_PC.md (NVIDIA d'abord)

La partie B ne commence qu'une fois **toute la partie A terminée et vérifiée** sur les GPU simulés. Elle comprend : adaptateurs réels (NVML, puis NVAPI en option, ADLX, outils de test), analyseurs de résultats testés sur de vrais fichiers de sortie, installateur réel et branchement de la couche IA sur un vrai modèle local. **Si un résultat de TESTS_PC.md contredit SPEC.md, le travail s'arrête et une correction est proposée avant de coder.** À la fin : README (anglais et français) et TEST_MATERIEL.md (procédure progressive du premier essai réel, NVIDIA et AMD). Les tests sur le PC se font alors dans l'ordre de TESTS_PC.md : lecture seule d'abord, puis un seul pas minime et réversible.

| # | Étape | Prérequis | Commande de preuve (sur le PC) |
|---|---|---|---|
| B1 | Lecture NVIDIA réelle (NVML + NVAPI) — **✅ confirmée sur la RTX 5070 (test 6, §9.5) : NVML, et tension NVAPI dans l'adaptateur (`v0.1.0-demo4`)** | Tests 1–5 ✅ (§9.5) | `gpu-tuner-cli --hardware diagnostic --json` (lecture seule, sans phrase de confirmation), ou test 6 de « Tester mon PC » : carte, pilote, fonctions de décalage, plages, capteurs, tension corrects |
| B2 | Écriture NVIDIA par NVML, points du §9.4 — **✅ confirmée sur la RTX 5070 (tests 14–16, 20/12/2026, §9.5)** : commande `gpu-tuner-cli essai-reglages --etape 1/2 --confirme` (module `materiel/essai_reglages.py`, toujours par la garde), lancée par le raccourci « Tests partie 4 » : plafond 2000 MHz sous FurMark 30 s, +15 MHz relu puis remis à 0, +15 MHz laissé, redémarrage, suite automatique (clé RunOnce) qui vérifie la disparition et remet l'origine | Tests 14–16 ✅ | Raccourci « Tests partie 4 » → `resultats_partie4.txt` ; puis `gpu-tuner restaurer --verifier` |
| B3 | Adaptateurs réels FurMark, Blender, memtest_vulkan, PresentMon, avec les vraies sorties en fixtures — **✅ confirmés sur la RTX 5070 (partie 5, 20/12/2026, §9.5) ; charge légère corrigée (`--vsync 1`), à revoir** : `outils/reels.py` (lancement par `outils/processus.py` : un relevé des capteurs toutes les 0,5 s, outil toujours fermé, avancement par le journal de l'outil quand il s'écrit pendant le test), testés sur les vraies sorties du PC avec de faux processus (`tests/test_outils_reels.py`). Un problème de l'outil (absent, lanceur périmé, autre carte chargée, journal muet) lève `OutilInutilisable` : arrêt, origine remise, **jamais compté comme instable**. Un outil fermé trop tôt sans code d'erreur = « arrêté sans résultat » (§10.2). PresentMon : analyse du CSV seulement (servira aux jeux, B7). Artefacts de FurMark (`--artifact-scanner`) : format de sortie pas encore relevé, non utilisé | Tests 6–11 ✅, test 17 ✅ | Raccourci « Tests partie 5 » → `resultats_partie5.txt` (commande `gpu-tuner-cli essai-outils --confirme`) |
| B4 | Journal d'événements, activité, veille, tâche de récupération — **écrit (20/12/2026), à tester sur le PC** : `systeme/windows.py` (droits `IsUserAnAdmin`, secteur `GetSystemPowerStatus`, bureau à distance `GetSystemMetrics`, redémarrage en attente par le registre, logiciels de réglage et Parsec par `tasklist`, journal Système par `Get-WinEvent` en JSON, activité `GetLastInputInfo`, veille `SetThreadExecutionState`), affiché par le diagnostic réel. Autres applications sur la carte (compteurs « GPU Engine ») : écrit le 21/12/2026 (§9.3). **Pas encore** : tâche de récupération (inutile sur NVIDIA : les réglages s'effacent au redémarrage, B2) | Tests 4, 16 | `gpu-tuner-cli --hardware diagnostic` (ligne « Windows ») |
| B5 | `outils.toml` rempli (URL, empreintes, signataires relevés) ; installateur Inno réel ; publication par GitHub Actions — **20/12/2026 : outils de la recherche inclus (memtest_vulkan) ou téléchargés chez l'éditeur sans question (FurMark 2, Blender Benchmark), §11.3 ; à tester sur le PC** | Tests 6–7 | `gpu-tuner outils verifier` puis installation d'essai sur un PC propre |
| B6 | Première recherche réelle NVIDIA, mode 1, durée rapide ; puis modes 2 et 3 — **mode 1 ✅ sur la RTX 5070 (partie 6, 20/12/2026 : « valide » en 15 essais, +300 MHz cœur, +500 MHz mémoire, 250 W, erreurs `nvlddmkm` détectées et origine remise sans redémarrage) ; mode 3 lancé, mis en pause à la dernière validation par de l'activité clavier/souris ; une nouvelle recherche du même mode propose maintenant de reprendre une recherche en pause ; modes 2 et 3 à tester sur le PC** : `interface/materiel.py` (NVML par la garde, outils réels de B3, Windows de B4, temps réel, relevés chaque seconde, surveillant sur la vraie carte par `materiel.json`, dossier `…\gpu-tuner\materiel` séparé des simulations, sortie copiée dans `sortie_recherche.txt`) ; raccourci « Tests partie 6 » (`outils_pc/partie6_recherche.ps1`). Reprise automatique après un plantage (`systeme/reprise_auto.py`) : tâche planifiée « à l'ouverture de session » (`schtasks /SC ONLOGON /DELAY 0001:00 /RL HIGHEST`) créée au début, supprimée à toute fin normale ; `reprendre --automatique` sans phrase seulement si `reprise_auto.json` (accord de la phrase tapée pour cette recherche) existe et que la dernière session est interrompue (jamais une pause), au plus 5 fois (`tests/test_reprise_auto.py`). Chemin complet testé avec une carte simulée derrière l'imitation de NVML (`tests/test_recherche_reelle.py`) | B1–B5 | `gpu-tuner rechercher --mode oc --duree rapide` → rapport « validé automatiquement » |
| B7 | Benchmark de jeu : **SuperTuxKart 1.5** (§9.2 ; FFXIV écarté, licence) — **code fait (21/12/2026), à tester sur le PC** : `JeuSuperTuxKart` (`outils/reels.py`), installation automatique facultative (`installation/automatique.py`), `--jeu` pour la commande `rechercher` | Tests 12–13 | Première recherche : SuperTuxKart téléchargé seul, phase de jeu jouée, rapport « validé aussi en charge de jeu » |
| B8 | AMD ADLX réel (reste « expérimental » sans testeur). 21/12/2026 : noms de la liaison `amd-adlx` 1.0.4 relevés dans son fichier de types (`adlx/ADLX.pyi`) ; l'adaptateur appelait `GetManualGFXTuning`/`GetManualVRAMTuning`, absents (corrigé en `…2`), et la plage de température mémoire est lue dans `GetSupportedGPUMetrics`. Imitation alignée, contrôlée par `tests/test_liaison_adlx.py`. Diagnostic en lecture seule écrit : `gpu-tuner-cli --hardware diagnostic --amd` et test 7 de « Tester mon PC » ; essai possible sur le GPU intégré d'un Ryzen 7000. **26/12/2026 (demande de l'utilisateur) : branché dans tout le logiciel** (`materiel/ouverture.py` : une carte NVIDIA réglable d'abord, sinon la Radeon dédiée ; recherche, application, démarrage, surveillant, ventilateurs), testé seulement sur l'imitation (`tests/test_amd_reel.py`). À tester sur le PC | Tests AMD (annexe de TESTS_PC.md, A0 et A2) | Diagnostic AMD sans `ERREUR:`, puis une recherche complète sur une Radeon |
| B8 bis | Interface pour débutants (§15 bis) : 3 boutons, durée estimée, « Mes résultats » (appliquer, réappliquer après une mise à jour du pilote, valeurs pour Afterburner) ; application du réglage validé et tâche de démarrage réelles. 21/12/2026 : « Réglage personnalisé » (valeurs entrées à la main, avertissement, mêmes sécurités) ; corrigé : un résultat du mode 1 avec la puissance relevée était refusé par « Appliquer » et la tâche de démarrage. Pause immédiate, « Appliquer ce qui est déjà trouvé » et « Reprendre la recherche » (§ bouton pause) ; corrigé : « Revenir aux réglages d'origine » sans réglage appliqué avant plantait. À tester sur le PC | B6 (les 3 modes sur le PC) | Sur le PC : un résultat appliqué, remis au démarrage, réappliqué après une mise à jour du pilote |
| B9 | Version publique v0.1.0 | B1–B7, B8 bis | Release GitHub avec `SHA256SUMS.txt` vérifié par `Get-FileHash` |
