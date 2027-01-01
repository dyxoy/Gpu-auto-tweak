# TESTS_PC — à faire plus tard sur ton PC Windows

> **Raccourcis retirés (21/12/2026)** : les raccourcis « Tests partie … » ne sont plus dans le menu Démarrer (l'installateur efface les anciens). Pour refaire une partie : `LANCER_PARTIE2.bat` / `LANCER_PARTIE3.bat` du ZIP, ou clic droit → « Exécuter avec PowerShell » sur le script `partieN_….ps1` du dossier `outils_pc` de l'installation (`C:\Program Files\gpu-tuner\outils_pc`). Seul « Tester mon PC (lecture seule) » reste, dans « Tests avancés ».

> **La partie A de SPEC.md est terminée (18 décembre 2026) : tu peux commencer par la partie 1.** Le logiciel a été entièrement construit et vérifié sur des cartes graphiques simulées, et sa suite de tests passe aussi sous Windows. Personne ne te demandera d'essayer sur ton PC quelque chose qui n'est pas prêt.
>
> Et même alors, les tests 1 à 13 **ne modifient aucun réglage** de ta carte. Les 3 derniers font le plus petit changement possible (un seul pas de 15 MHz, ou une fréquence plus *basse*), puis reviennent à l'origine. Dans les limites du pilote, ce genre de réglage n'abîme pas une carte : au pire, un jeu ou le pilote plante, et un redémarrage remet tout à l'origine.

Ces tests confirment ce qui ne peut pas être vérifié sans Windows ni carte graphique. Ils sont écrits pour un débutant.

**Règles**
- Fais-les **dans l'ordre**.
- Après chaque test, note ce que tu obtiens dans « Résultat obtenu », ou colle la sortie dans un fichier texte.
- Si un résultat diffère de « Résultat attendu », ce n'est pas grave : c'est justement ce qu'on cherche à savoir. Continue, sauf si le test dit « arrête-toi ».

## Préparation (une seule fois)

P1. Sur la page GitHub du projet : bouton vert **Code** → **Download ZIP**, puis décompresse-le dans `C:\gpu-tuner`. Tu obtiens `C:\gpu-tuner\Gpu-auto-tweak-main` : dans les commandes ci-dessous, remplace `C:\gpu-tuner\gpu-tuner` par ce dossier.

> **Raccourci pour la partie 1 (tests 1 à 5, lecture seule)** : dans le dossier décompressé, **double-clique sur `LANCER_TESTS.bat`**. Il fait tout et crée un seul fichier à renvoyer, `C:\gpu-tuner-tests\resultats_partie1.txt`, qu'il ouvre dans le Bloc-notes. Pas besoin d'administrateur ; il installe `nvidia-ml-py` si Python est là mais pas la bibliothèque. Si Windows affiche « Windows a protégé votre ordinateur », clique sur **Informations complémentaires** puis **Exécuter quand même** (le fichier vient d'Internet, c'est l'avertissement normal). Pas encore essayé sur un vrai PC : à tester sur le PC.
>
> Sans double-clic, la même chose dans PowerShell :
> ```powershell
> cd C:\gpu-tuner\Gpu-auto-tweak-main
> powershell -ExecutionPolicy Bypass -File outils_pc\partie1_lecture.ps1
> ```
> Si Python manque, le script le dit (test 5) : installe-le (P2), puis relance-le.

P2. Ouvre PowerShell **en tant qu'administrateur** (clic droit sur Démarrer → « Terminal (administrateur) »), puis :
```powershell
cd C:\gpu-tuner\gpu-tuner
mkdir C:\gpu-tuner-tests
winget install -e --id Python.Python.3.12
```
Ferme puis rouvre le terminal en administrateur, retourne dans le dossier (`cd C:\gpu-tuner\gpu-tuner`), puis :
```powershell
py -m pip install nvidia-ml-py==13.620.70
```
Résultat attendu : `Successfully installed nvidia-ml-py-13.620.70`
Résultat obtenu : ____________________

---

## Partie 1 — Lecture seule (rien n'est modifié)

### 1. Carte, pilote, Windows
```powershell
Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion
(Get-CimInstance Win32_OperatingSystem).Caption
Get-Process MSIAfterburner, PrecisionX*, GPUTweak* -ErrorAction SilentlyContinue | Select-Object Name
```
Résultat attendu : le nom de ta carte NVIDIA, une version de pilote, « Windows 10 » ou « Windows 11 ». La dernière commande liste les logiciels de réglage ouverts (Afterburner, etc.) ; rien n'est affiché s'il n'y en a pas.
Résultat obtenu : ____________________

### 2. Informations NVIDIA (outil fourni avec le pilote)
```powershell
nvidia-smi -q -d CLOCK,POWER,TEMPERATURE,PERFORMANCE > C:\gpu-tuner-tests\02_nvidia_smi.txt
notepad C:\gpu-tuner-tests\02_nvidia_smi.txt
```
Résultat attendu : un fichier avec « Max Clocks », « Power Limit », « Default Power Limit », des températures.
Résultat obtenu (Max Clocks Graphics = ____ MHz, Default Power Limit = ____ W) : ____________________

### 3. winget est-il disponible ?
```powershell
winget --version
```
Résultat attendu : `v1.x.x`
Résultat obtenu : ____________________

### 4. Journal d'événements : plantages passés du pilote (lecture)
```powershell
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Display','nvlddmkm','Microsoft-Windows-WHEA-Logger'; StartTime=(Get-Date).AddDays(-30)} -ErrorAction SilentlyContinue | Select-Object -First 20 TimeCreated, ProviderName, Id, LevelDisplayName | Format-Table -AutoSize
```
Résultat attendu : aucun événement, ou quelques-uns (4101, 13, 14, 153…) si le pilote a déjà planté ce mois-ci.
Résultat obtenu : ____________________

### 5. Diagnostic NVML et tension (script en lecture seule)
Lance un jeu ou laisse le bureau, peu importe. Dans le terminal administrateur :
```powershell
cd C:\gpu-tuner\gpu-tuner
py outils_pc\lecture_seule.py
copy resultats_lecture.json C:\gpu-tuner-tests\05_lecture.json
```
Résultat attendu :
- Carte et réglages : `nom`, `pilote`, `limite_puissance_defaut_w`, `bornes_puissance_w`, et surtout `plage_decalage_gpu_mhz` (par exemple `[-1000, 1000]`) **sans « ERREUR »**. Sur un portable, une plage `[0, 0]` veut dire « verrouillé ».
- Tension : `tension_nvapi_mV` contient un nombre plausible (environ 650 à 1100) et non « ERREUR ».
Résultat obtenu : ____________________

---

## Partie 2 — Installation des outils (aucun réglage de la carte modifié)

Pour chaque fichier téléchargé, on relève son **empreinte SHA-256** et sa **signature**. Ce sont ces valeurs qui iront dans `donnees/outils.toml`.

> **Raccourci pour la partie 2 (tests 6 et 7)** : double-clique sur **`LANCER_PARTIE2.bat`** (dossier du ZIP), ou, si tu as installé Gpu-auto-tweak, sur le raccourci **« Tests partie 2 - installer les outils de test »** du menu Démarrer. Ne le lance **pas** en administrateur : winget refuse alors d'installer PresentMon (vu sur le PC le 19/12/2026) ; l'installateur de FurMark demande lui-même l'autorisation (réponds Oui). Le script fait les commandes ci-dessous (avec, en plus, les empreintes et signatures de FurMark et PresentMon), télécharge memtest_vulkan tout seul depuis la liste officielle des fichiers de la v0.5.0 (sinon il ouvre la page et attend), puis Blender Benchmark ; rien d'autre à faire. Lancer le script vaut acceptation des conditions de FurMark et de PresentMon (options `--accept-…` de winget). Un seul fichier à renvoyer : `C:\gpu-tuner-tests\resultats_partie2.txt`. Passé sur le PC le 19/12/2026 ; depuis le 20/12/2026, Cinebench n'est plus installé (sa licence devait être acceptée à la main) : à tester sur le PC.

### 6. FurMark 2, PresentMon, memtest_vulkan
```powershell
winget install -e --id Geeks3D.FurMark.2 --accept-source-agreements --accept-package-agreements
winget install -e --id Intel.PresentMon.Console --accept-source-agreements --accept-package-agreements
Get-ChildItem "C:\Program Files*" -Recurse -Filter "FurMark*.exe" -ErrorAction SilentlyContinue | Select-Object FullName
Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet" -Recurse -Filter "PresentMon*.exe" -ErrorAction SilentlyContinue | Select-Object FullName
```
memtest_vulkan : ouvre https://github.com/GpuZelenograd/memtest_vulkan/releases, télécharge le fichier Windows de la **v0.5.0**, décompresse-le dans `C:\Outils\memtest_vulkan`, puis :
```powershell
Get-FileHash C:\Outils\memtest_vulkan\*.exe
Get-AuthenticodeSignature C:\Outils\memtest_vulkan\*.exe | Format-List Status, SignerCertificate
```
Résultat attendu : FurMark et PresentMon s'installent sans question ; tu obtiens les chemins de `FurMark…exe` et `PresentMon…exe` ; une empreinte pour memtest_vulkan (signature probablement « NotSigned »).
Résultat obtenu : ____________________

### 7. Blender Benchmark (ligne de commande)
```powershell
mkdir C:\Outils -Force
Invoke-WebRequest "https://download.blender.org/release/BlenderBenchmark2.0/launcher/benchmark-launcher-cli-3.3.0-windows.zip" -OutFile C:\Outils\blender-cli.zip
Get-FileHash C:\Outils\blender-cli.zip
Expand-Archive C:\Outils\blender-cli.zip C:\Outils\blender-cli
```
Résultat attendu : une empreinte (celle de `donnees/outils.toml`). (Cinebench 2026 était aussi téléchargé ici jusqu'au 20/12/2026 ; retiré, car sa licence devait être acceptée à la main.)
Résultat obtenu (et si le lien ne marche plus, note-le) : ____________________

## Partie 3 — Les outils aux réglages d'origine (charge, mais aucun réglage modifié)

Ferme tes autres programmes pendant ces tests.

> **Raccourci pour la partie 3 (tests 8 à 11)** : après la partie 2, double-clique sur **`LANCER_PARTIE3.bat`**, ou sur le raccourci **« Tests partie 3 - outils aux réglages d'origine (20 min) »** du menu Démarrer. Réponds Oui à la demande administrateur, puis n'utilise pas le PC pendant environ 20 minutes. Le script vérifie d'abord qu'aucun logiciel de réglage (Afterburner…) ni Parsec n'est ouvert, puis enchaîne les commandes ci-dessous : FurMark 60 s avec PresentMon, Blender (version la plus récente, choisie tout seul ; OPTIX s'il le voit, sinon CUDA), memtest_vulkan 400 s. S'il trouve plusieurs fichiers FurMark ou PresentMon, il te demande lequel utiliser. Résultat : `C:\gpu-tuner-tests\resultats_partie3.txt` (avec les fichiers bruts `13_*` et `15_*` à côté). Les tests 12 et 13 (jeux) restent à la main. Passé en entier sur le PC le 19/12/2026 ; depuis, le test 9 est retiré et Blender ne télécharge plus que la scène classroom : à tester sur le PC.

### 8. FurMark 2 : options, durée, journal, et PresentMon
Remplace `CHEMIN_FURMARK` par le chemin trouvé au test 6.
```powershell
& "CHEMIN_FURMARK" --help > C:\gpu-tuner-tests\13_furmark_help.txt
notepad C:\gpu-tuner-tests\13_furmark_help.txt
```
Puis, dans un **deuxième** terminal administrateur, lance PresentMon (chemin du test 6) :
```powershell
& "CHEMIN_PRESENTMON" --process_name FurMark.exe --output_file C:\gpu-tuner-tests\13_presentmon.csv --timed 30 --terminate_after_timed --stop_existing_session
```
Et dans le premier :
```powershell
& "CHEMIN_FURMARK" --demo furmark-vk --width 1280 --height 720 --max-time 60 --log-gpu-data --log-gpu-data-filename C:\gpu-tuner-tests\13_furmark_gpu.csv
```
(Lanceur Blender : la 3.1.0 répond « no longer supported » depuis décembre 2026, d'où la 3.3.0 au test 7. `--log-gpu-data-filename` figure dans l'aide de FurMark 2.10.2 relevée sur le PC ; sans elle, le journal va dans le dossier de FurMark sous Program Files.)
Résultat attendu : l'aide liste les options (cherche : choix du GPU, `--benchmark`, détecteur d'artefacts, fichier de score) ; FurMark tourne 60 s et se ferme seul ; un CSV apparaît dans un dossier `exports` de FurMark ; `13_presentmon.csv` contient des lignes. Si le CSV de PresentMon est vide, regarde dans le Gestionnaire des tâches le vrai nom du processus FurMark et note-le.
Résultat obtenu : ____________________

### 9. (Retiré le 20/12/2026)
Ce test lançait Cinebench 2026, retiré de Gpu-auto-tweak : sa licence devait être acceptée à la main. Il a été fait le 19/12/2026 (3 scores à 0,44 % les uns des autres, voir SPEC.md §9.5). La numérotation des tests suivants ne change pas.

### 10. Blender Benchmark en ligne de commande
```powershell
cd C:\Outils\blender-cli
.\benchmark-launcher-cli.exe blender list
.\benchmark-launcher-cli.exe --help > C:\gpu-tuner-tests\15_blender_help.txt
```
Choisis la version la plus récente affichée (par exemple `4.5.0`) et remplace `VERSION` :
```powershell
.\benchmark-launcher-cli.exe blender download VERSION
.\benchmark-launcher-cli.exe scenes download --blender-version VERSION classroom
.\benchmark-launcher-cli.exe devices -b VERSION
.\benchmark-launcher-cli.exe benchmark classroom -b VERSION --device-type OPTIX --json > C:\gpu-tuner-tests\15_blender.json
```
Résultat attendu : `devices` affiche OPTIX (RTX) ou CUDA (GTX 16) ; le JSON contient `samples_per_minute`. Aucun envoi en ligne n'est fait (on n'utilise jamais `--submit`). Si la commande `scenes download` est refusée, note le message et regarde l'aide.
Résultat obtenu : ____________________

### 11. memtest_vulkan sans clavier
```powershell
cd C:\Outils\memtest_vulkan
$p = Start-Process .\memtest_vulkan.exe -ArgumentList '1' -PassThru
Start-Sleep -Seconds 400
Stop-Process -Id $p.Id
Get-Content .\memtest_vulkan.log -Tail 15
```
Résultat attendu : le test démarre sans demander de choisir la carte ; après environ 6 min, le journal contient « Standard 5-minute test PASSed » ; aucune ligne « Error found ».
Résultat obtenu : ____________________

### 12. Final Fantasy XIV (Evercold sous Windows 11, Dawntrail sous Windows 10)
Ouvre la page officielle https://na.finalfantasyxiv.com/benchmark/ (ou la page Evercold du site officiel), accepte la licence, télécharge, puis décompresse dans `C:\Outils\ffxiv-bench`.
```powershell
Get-FileHash "$env:USERPROFILE\Downloads\ffxiv-*-bench*.zip"
cd C:\Outils\ffxiv-bench
Get-ChildItem -Recurse -Filter ffxiv_dx11.exe | Select-Object FullName
```
Puis lance le benchmark **directement**, sans son lanceur (adapte le chemin trouvé) :
```powershell
cd C:\Outils\ffxiv-bench   # le dossier qui contient "game"
.\game\ffxiv_dx11.exe SYS.Language=1 SYS.Fps=0 SYS.ScreenMode=0 SYS.ScreenWidth=1920 SYS.ScreenHeight=1080
Get-Content .\ffxivbenchmarklauncher.ini | Select-String -Pattern 'SCORE' -Context 0,3
```
Résultat attendu : le benchmark démarre seul, sans clic, et se termine ; le fichier `.ini` contient une section `[SCORE]` avec `SCORE=` et `SCORE_FPSAVERAGE=`.
Résultat obtenu : ____________________

### 13. Black Myth: Wukong Benchmark Tool (Steam)
```powershell
winget install -e --id Valve.Steam
Start-Process "steam://install/3132990"
```
Une fois installé :
1. Sur la page Steam de l'outil, lis le contrat de licence (EULA) et cherche s'il interdit l'automatisation ou les programmes qui contrôlent le jeu. Note la phrase exacte.
2. Lance-le une fois à la main, fais un benchmark, ferme.
```powershell
Get-ChildItem "C:\Program Files (x86)\Steam\steamapps\common" -Recurse -Filter GameUserSettings.ini -ErrorAction SilentlyContinue | Select-Object FullName
```
Résultat attendu : un fichier `…\b1\Saved\Config\Windows\GameUserSettings.ini` ; le processus visible dans le Gestionnaire des tâches s'appelle `b1-Win64-Shipping.exe`.
Résultat obtenu (et phrase de l'EULA) : ____________________

---

## Partie 4 — Premiers réglages (minimes, réversibles)

Avant chaque test : autres programmes fermés, Afterburner et autres logiciels de réglage fermés.

> **Raccourci pour la partie 4 (tests 14 à 16)** : après la partie 3, clique sur **« Tests partie 4 - 1 premiers réglages (3 min + redémarrage) »** dans le menu Démarrer et réponds Oui à la demande administrateur. Rien à installer : c'est Gpu-auto-tweak lui-même (`gpu-tuner-cli.exe essai-reglages`) qui écrit, toujours par sa garde de sécurité, qui relit chaque valeur et remet l'origine même en cas d'erreur ou de Ctrl+C. Le script vérifie d'abord qu'aucun logiciel de réglage ni Parsec n'est ouvert, puis :
> - **test 14** : plafond de fréquence à **2000 MHz** pendant 30 s de FurMark (la carte tourne vers 2430–2490 MHz sous FurMark au test 8 : un plafond « max − 105 » ne se verrait pas, 2000 se voit tout de suite et reste plus BAS que l'origine, donc sans risque) ; il relève la fréquence chaque seconde et arrête tout au-dessus de 85 °C ;
> - **test 15** : +15 MHz, relu, attente 10 s, retour à 0, relu ;
> - **test 16** : remet +15 MHz, programme la suite au prochain démarrage (clé RunOnce de Windows, effacée par Windows dès qu'elle a servi) et te demande d'appuyer sur Entrée pour redémarrer (N pour plus tard). Après le redémarrage et ta connexion, la suite se lance seule (Oui à la demande administrateur) : elle vérifie que les +15 MHz ont disparu et remet l'origine dans tous les cas.
>
> Si la suite ne se lance pas toute seule, clique sur **« Tests partie 4 - 2 après le redémarrage »**. Résultat : `C:\gpu-tuner-tests\resultats_partie4.txt`, ouvert dans le Bloc-notes à la fin. NVIDIA seulement pour l'instant. **Passé en entier sur le PC le 20/12/2026** (RTX 5070 : plafond respecté, 1972–1980 MHz ; +15 MHz relu puis remis à 0 ; disparu au redémarrage) ; depuis, les raccourcis sont numérotés 1 et 2 pour s'afficher dans l'ordre : à tester sur le PC.

Les commandes manuelles ci-dessous restent en secours. Ces tests demandent **Python** (python.org, voir le README) et le dossier du projet (ZIP de GitHub) : remplace `C:\gpu-tuner\gpu-tuner` par `C:\gpu-tuner\Gpu-auto-tweak-main`. `essai_nvml.py` lit et écrit d'abord par les fonctions R555+ (les anciennes répondent « Not Supported » sur la RTX 5070, SPEC §9.5) ; il n'écrit jamais autre chose que 0 ou +15 MHz.
**Retour à l'origine dans tous les cas :** `nvidia-smi -rgc` puis `py outils_pc\essai_nvml.py --zero`, puis redémarrer le PC. 

### 14. Premier réglage : plafond de fréquence légèrement plus BAS (le plus sûr possible)
Remplace `PLAFOND` par **2000** (sous FurMark, la carte tourne vers 2430–2490 MHz au test 8 : un plafond « Max Clocks Graphics − 105 » ne se verrait pas, 2000 se voit tout de suite) :
```powershell
nvidia-smi -lgc 0,PLAFOND
& "CHEMIN_FURMARK" --demo furmark-vk --width 1280 --height 720 --max-time 30
nvidia-smi -q -d CLOCK | Select-String "Graphics"
nvidia-smi -rgc
```
Pendant les 30 s de FurMark, regarde la fréquence dans le Gestionnaire des tâches (onglet Performance → GPU).
Résultat attendu : `GPU clocks set to "(gpuClkMin 0, gpuClkMax PLAFOND)"` ; la fréquence ne dépasse pas PLAFOND ; `-rgc` répond `All done`. Si la commande est refusée (« not supported »), note le message exact.
Résultat obtenu : ____________________

### 15. Décalage de +15 MHz par NVML, retour automatique
```powershell
py outils_pc\essai_nvml.py
```
Résultat attendu : « Écrit +15 MHz via nvmlDeviceSetClockOffsets → relu : 15 MHz », puis « Retour à l'origine → relu : 0 MHz ». Note quelle API a été utilisée.
Résultat obtenu : ____________________

### 16. Le décalage disparaît-il au redémarrage ?
```powershell
py outils_pc\essai_nvml.py --garder
```
Redémarre le PC, rouvre le terminal en administrateur, puis :
```powershell
cd C:\gpu-tuner\gpu-tuner
py outils_pc\essai_nvml.py --lire
py outils_pc\essai_nvml.py --zero
```
Résultat attendu : après redémarrage, « Décalage GPU actuel : 0 MHz » (les réglages NVML ne survivent pas au redémarrage, ce qui est bon pour la sécurité).
Résultat obtenu : ____________________

---

## Partie 5 — Les outils lancés par Gpu-auto-tweak lui-même (aucun réglage modifié)

Aux parties 2 et 3, c'est un script qui lançait les outils. Ici, ce sont les **adaptateurs de gpu-tuner** (étape B3 de SPEC.md), ceux que la recherche automatique utilisera : ils lancent l'outil, relèvent les capteurs de la carte au moins chaque seconde, suivent son avancement, le ferment et lisent son résultat. La carte est seulement **lue** : tout tourne aux réglages d'origine, comme à la partie 3.

> **Raccourci** : menu Démarrer → Gpu-auto-tweak → **« Tests partie 5 - outils pilotés par Gpu-auto-tweak (10 min) »**, puis Oui à la demande administrateur. Il vérifie qu'aucun logiciel de réglage ni Parsec n'est ouvert, retrouve les outils de la partie 2, puis enchaîne : FurMark en charge lourde (60 s), en petite fenêtre 640×360 (30 s) et en créneaux (15 s de charge, 10 s de repos, pendant 60 s) ; Blender (préparé comme à la partie 3, puis 2 scores classroom) ; memtest_vulkan (90 s). Arrêt si la carte dépasse 85 °C. Résultat : `C:\gpu-tuner-tests\resultats_partie5.txt`, ouvert dans le Bloc-notes à la fin. **Passé le 20/12/2026 : 6 essais sur 6 normaux.** Seule la charge légère restait bridée à 250 W ; elle utilise maintenant la synchronisation verticale (`--vsync 1`) : à tester sur le PC en relançant la partie 5 (ligne « Bridée par la puissance ou la chaleur » : proche de 0 % attendu pour la charge légère). Depuis le 20/12/2026, memtest_vulkan vérifie qu'il fait bien travailler la carte réglée (sinon il essaie le numéro de carte suivant) ; le rapport donne le numéro retenu (« 1 » attendu sur ce PC) et recopie le début du journal de l'outil : à tester sur le PC.

### 17. Outils pilotés par Gpu-auto-tweak
Résultat attendu, pour chaque essai : « fin normale » ; « écart maximal » des relevés au plus 1 s ; avancement final proche de 100 % pour FurMark ; images par seconde de FurMark proches de la partie 3 (environ 420 à 1280×720) ; score Blender proche de 1833 ; « 0 erreur(s) de VRAM ». Pour FurMark, la ligne « Journal de FurMark écrit pendant le test » dit si Gpu-auto-tweak peut voir un FurMark figé par son journal (oui) ou seulement par le temps écoulé (NON). À la fin : « Réglages de la carte à la fin : inchangés ».
Résultat obtenu : ____________________

## Partie 6 — Première recherche automatique (B6 : réglages MODIFIÉS, 2 à 3 heures)

C'est le logiciel complet sur ta vraie carte : il cherche tout seul le meilleur réglage stable, essai par essai, avec les outils de la partie 5. Chaque essai est écrit dans le journal **avant** d'être appliqué ; l'origine est remise et relue **après** chaque essai ; un surveillant séparé la remet si Gpu-auto-tweak se fige ou disparaît. Le réglage trouvé est enregistré dans le rapport, **pas appliqué** : à la fin, la carte est aux réglages d'origine. On commence par le mode 1 (overclocking seul), comme prévu dans SPEC.md.

> **Raccourci** : menu Démarrer → Gpu-auto-tweak → **« Tests partie 6 - première recherche automatique (2 à 3 h) »**, puis Oui à la demande administrateur. Ferme tout (jeux, navigateur, Parsec) et enregistre ton travail. Gpu-auto-tweak demande de taper **J'AI COMPRIS** : sans cette phrase, rien n'est modifié. Ensuite, **ne touche plus au PC** (ouvrir une autre application rend le test en cours non concluant ; il est refait, et au bout de 3 fois la recherche se met en pause ; un mouvement de souris ne compte plus depuis le 20/12/2026). Un plantage du pilote ou un redémarrage est possible : c'est ainsi que la limite est trouvée. **Après un plantage ou un redémarrage, Gpu-auto-tweak reprend tout seul** : pendant la recherche, une tâche planifiée Windows le relance une minute après l'ouverture de ta session, sans phrase, au plus 5 fois et seulement pour cette recherche (l'essai coupé compte comme instable) ; elle est supprimée à la fin. Ne relance pas le raccourci entre-temps. Si Windows demande un mot de passe ou un code PIN au démarrage, la reprise attend que tu ouvres ta session. Un PC complètement figé, sans redémarrage, attend qu'on l'éteigne (les réglages NVIDIA s'effacent au redémarrage, donc pas de boucle). Résultat : `C:\gpu-tuner-tests\resultats_partie6.txt` (tout ce qui a été affiché, reprises comprises), ouvert dans le Bloc-notes à la fin, même après une reprise automatique. Pour remettre l'origine à la main à tout moment : `gpu-tuner-cli.exe --hardware restaurer` (sans phrase). Modes 2 et 3 : raccourcis « Tests partie 6 - mode 2 overclocking + undervolting » et « … mode 3 undervolting » (même script, `-Mode oc-uv` / `-Mode uv`) : à tester sur le PC.
>
> **Mode 1 (overclocking) passé sur le PC le 20/12/2026** (RTX 5070, pilote 621.47) : résultat « valide » en 15 essais, sans plantage du PC ni redémarrage. Cœur : +300 MHz stable, +345 et +375 MHz instables (erreurs du pilote `nvlddmkm` vues dans le journal Windows, origine remise à chaque fois), +330 MHz stable → +300 MHz retenu (marge). Mémoire : +700 MHz stable, +800 et +1000 MHz instables (sous FurMark lourde ; memtest_vulkan n'a rien trouvé) → +500 MHz retenu. Limite de puissance 250 W. Réglage validé : +300 MHz cœur, +500 MHz mémoire, origine remise à la fin. Un test refait pour activité clavier/souris (essai 10). Le tableau avant/après (score, watts, températures) n'était que dans `rapport.html` : il est maintenant aussi affiché à la fin, donc dans le fichier à renvoyer. Tâche de reprise automatique créée (message affiché) ; reprise après un vrai redémarrage pas encore vue. **Marges réduites ensuite** (− 15 MHz sur le cœur, − 50 MHz mesurés sur la mémoire, SPEC §8.3) : relancer le mode 1 doit donner +315 MHz / +600 MHz, à valider par la validation longue : à tester sur le PC.
>
> **Mode 3 (undervolting) lancé sur le PC le 20/12/2026** : mis en pause à la toute fin. Plafond 2835 MHz (origine ≈ 2880 MHz sous Blender), décalage monté jusqu'à +480 MHz stable ; +495 non concluant (Blender à 2812 MHz pour 2835 visés : rien de prouvé) ; marge → +465 MHz, validation longue et mesure stables, puis plafond remonté à 2850 MHz (perte de score au-delà de 2 %) ; cette dernière validation a été interrompue 3 fois de suite par de l'activité clavier/souris → pause (l'utilisateur avait rallumé l'écran : micro-mouvements ; depuis, la souris ne compte plus, seule l'ouverture d'une autre application). Avant ce correctif, relancer le raccourci recommençait tout : maintenant, une recherche du même mode en pause est proposée à la reprise (répondre « o »), les essais déjà faits sont réutilisés : à tester sur le PC.
>
> **Mode 3 repris le 20/12/2026** : la reprise a marché (réponse « o », pas de nouvelle recherche). Mais résultat « aucun » : à +450 MHz, la mesure finale perdait plus de 2 % de score, même avec le plafond remonté à 2850, 2865 puis 2880 MHz (celui d'origine). Cause : le décalage montait (+480 stable) en regardant seulement les plantages, pas le score ; trop sous-alimentée, la carte reste stable mais ralentit à fréquence affichée égale (probablement le « clock stretching »). Corrigé : en mode 3, le décalage s'arrête dès que le score baisse par rapport au même plafond sans décalage. Autre défaut corrigé : à la reprise, les validations empêchées par la souris comptaient comme des échecs (+465 → +450) ; elles sont maintenant refaites. Relancer le mode 3 depuis le début : à tester sur le PC.

### 18. Première recherche, mode overclocking, durée rapide
Résultat attendu : « Mesure de référence », puis des essais « stable » / « instable » ; « Résultat : valide » avec un « Meilleur réglage validé », ou « aucun » avec une explication. Si Gpu-auto-tweak s'arrête tout de suite avec « refroidissement insuffisant » : la carte atteint déjà 81 °C sous la charge lourde aux réglages d'origine (82 °C vu à la partie 5), seuil standard 83 °C : c'est le comportement prévu, dis-le-moi.
Résultat obtenu : ____________________

## Partie 7 — Ventilateurs (onglet « Ventilateurs », vitesse des ventilateurs MODIFIÉE)

Ferme d'abord les autres logiciels qui règlent les ventilateurs. À tout moment, « Automatique » puis « Appliquer » rend les ventilateurs à la carte ; redémarrer le PC aussi.

### 19. Ma courbe
Choisis « Ma courbe », puis « Appliquer ». Lance un jeu, puis ferme-le.
Résultat attendu : la ligne « En ce moment » suit la température ; au repos sous 60 °C, les ventilateurs s'arrêtent si ta carte sait le faire (note la température où ils s'arrêtent) ; ils repartent dans le jeu ; pas d'à-coups.
Résultat obtenu : ____________________

### 20. Fenêtre fermée, puis redémarrage
Ferme la fenêtre pendant un jeu : la courbe est toujours suivie. Coche « Remettre cette courbe à chaque démarrage de Windows », applique, redémarre, attends une minute, ouvre Gpu-auto-tweak.
Résultat attendu : l'onglet montre « Ma courbe », et les ventilateurs la suivent. Dans le Gestionnaire des tâches (onglet « Détails »), note la mémoire de `gpu-tuner-ventilateurs.exe` (une ou deux lignes) : quelques Mo au plus, 0 % de processeur.
Résultat obtenu : ____________________

### 21. Trouver les meilleurs préréglages (environ 1 h 30)
Applique d'abord ton réglage habituel, ferme tes jeux, puis « Trouver les meilleurs préréglages ».
Résultat attendu : pendant les tests, environ 200 W sur une RTX 5070 (80 % de sa limite), sauf la dernière vérification (250 W) ; à la fin, la limite de puissance est revenue à 250 W ; trois niveaux avec leur température et leur vitesse ; la carte plus silencieuse avec « Silencieux ». Envoie-moi une photo de l'onglet, ou le message affiché si les tests s'arrêtent.
Résultat obtenu : ____________________

---

## Partie 8 — Point chaud de la puce (lecture seule)

### 22. Point chaud de la RTX 5070
Le logiciel pose PawnIO au début d'une recherche et le retire à la fin ou à la pause. Ferme d'abord HWiNFO, HWMonitor et Fan Control.
1. Avant : dans Windows, « Applications installées », cherche « PawnIO ». S'il y est déjà (installé par toi ou par un autre logiciel), note-le : il doit rester à la fin.
2. Lance une recherche, attends la fin de la mesure de référence, puis regarde de nouveau « Applications installées » : PawnIO y est.
3. Clique sur « Pause », attends quelques secondes : PawnIO n'y est plus. Reprends la recherche : il revient. À la fin : il n'y est plus.
4. Ouvre le rapport : la ligne « Point le plus chaud de la puce : … °C » est en haut.
Résultat attendu : tout cela sans aucune question ni redémarrage. Sinon, envoie-moi `sortie_recherche.txt` (les lignes qui commencent par « PawnIO »).
Résultat obtenu : ____________________

---

## Ce qu'il faut me renvoyer

Le dossier `C:\gpu-tuner-tests` (compressé) et ce fichier rempli. **Avant de l'envoyer**, ouvre `05_lecture.json` et vérifie qu'il ne contient rien de personnel (il ne devrait pas).

### Vrais fichiers de sortie nécessaires (analyseurs de la partie B)

Les analyseurs de résultats ne sont écrits que sur de **vrais** fichiers : aucun format n'a été inventé. Copie dans `C:\gpu-tuner-tests` :

| Fichier | Produit au test | Sert à |
|---|---|---|
| `13_furmark_help.txt` + le CSV du dossier `exports` de FurMark | 8 | options de FurMark 2, mesures, détecteur d'artefacts |
| `13_presentmon.csv` | 8 | images par seconde et régularité |
| `15_blender_help.txt` + `15_blender.json` | 10 | commandes et score de Blender Benchmark |
| `memtest_vulkan.log` (dossier `C:\Outils\memtest_vulkan`) | 11 | réussite / erreurs de VRAM |
| `ffxivbenchmarklauncher.ini` (dossier du benchmark) | 12 | score de Final Fantasy XIV |
| `GameUserSettings.ini` de Wukong | 13 | réglage de la qualité |

Et, en lecture seule, les derniers événements du journal Système au format brut (pour l'analyseur des réinitialisations du pilote) :
```powershell
wevtutil qe System /q:"*[System[(EventID=4101 or EventID=41 or EventID=17 or EventID=18 or EventID=19 or EventID=47)]]" /f:xml /c:20 /rd:true > C:\gpu-tuner-tests\evenements.xml
```
(S'il n'y a aucun événement, le fichier est vide : c'est normal.)

---

## Annexe — carte AMD : une Radeon (RX 6000/7000/9000) ou le GPU intégré d'un Ryzen 7000

A0. Lecture seule par Gpu-auto-tweak lui-même (recommandé ; le GPU intégré Radeon d'un Ryzen 7000 suffit, il ne sera jamais réglé) :
1. Prérequis pour un GPU intégré : activé dans le BIOS (souvent « Integrated Graphics : Enabled » ou « Forces »), et le pilote AMD Adrenalin installé (sinon ADLX ne s'ouvre pas).
2. Menu Démarrer → Gpu-auto-tweak → **Tester mon PC (lecture seule)** : le **test 7** du fichier `resultats_partie1.txt` liste les cartes AMD vues par ADLX. Ou, dans une fenêtre PowerShell, depuis le dossier de Gpu-auto-tweak :
```powershell
.\gpu-tuner-cli.exe --hardware diagnostic --amd --json
```
Résultat attendu, pour le GPU intégré : son nom (« AMD Radeon(TM) Graphics »), `type` = `GPUTYPE_INTEGRATED`, `reglage_manuel_gpu` probablement `false`, « Réglable par Gpu-auto-tweak : non — GPU intégré ». Toute ligne `ERREUR:` est précieuse : copie-la (elle dit quel nom ou quelle forme de la liaison diffère). Rien n'est modifié.
Résultat obtenu : ____________________

A1. (Ancienne méthode, avec Python installé) Lecture seule par ADLX :
```powershell
py -m pip install amd-adlx==1.0.4
py -c "from adlx import ADLX; h=ADLX.ADLXHelper(); print(h.Initialize()); s=h.GetSystemServices(); t=s.GetGPUTuningServices(); g=s.GetGPUs(); [print(x.Name(), t.IsSupportedManualGFXTuning(x), t.IsSupportedManualVRAMTuning(x), t.IsSupportedManualPowerTuning(x), t.IsAtFactory(x)) for x in g]"
```
Résultat attendu : le nom de la carte et des `True` ; `IsAtFactory = True` si rien n'a été modifié dans Adrenalin. (Les noms exacts de la liaison Python ne sont pas vérifiés : note toute erreur.)
Résultat obtenu : ____________________

A2. Recherche et ventilateurs sur une vraie Radeon (jamais essayé par personne ; A0 d'abord, sans aucune ligne `ERREUR:`) :
1. Dans le logiciel d'AMD : réglages par défaut (aucun overclocking automatique, aucune courbe de ventilateurs), puis le fermer. Noter la version du pilote.
2. Ouvrir Gpu-auto-tweak : la barre du haut montre le nom de la Radeon. Lancer le mode 1, puis **Arrêter** après 5 minutes. Vérifier dans le logiciel d'AMD que les réglages sont revenus par défaut.
3. Relancer le mode 1 jusqu'au bout, puis « Appliquer ». Redémarrer le PC : le réglage est toujours là (« Mes résultats »). « Revenir aux réglages d'origine » : il a disparu.
4. Onglet « Ventilateurs » : « Ma courbe », « Appliquer ». La même courbe apparaît dans le logiciel d'AMD. Noter le nombre de points, et si les ventilateurs suivent la température affichée ou le point le plus chaud (« hotspot »).
5. « Trouver les meilleurs préréglages » (environ 1 h 30), puis « Appliquer » un niveau, puis « Automatique » : le logiciel d'AMD montre de nouveau la courbe d'usine.

En cas de problème : « Revenir aux réglages d'origine », ou « Réinitialiser » dans le logiciel d'AMD. À envoyer : `essais.jsonl` et `rapport.html` (dossier `%LOCALAPPDATA%\gpu-tuner\materiel`).
Résultat obtenu : ____________________
