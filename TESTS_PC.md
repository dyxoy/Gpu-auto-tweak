# TESTS_PC — à faire plus tard sur ton PC Windows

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

> **Raccourci pour la partie 2 (tests 6 et 7)** : double-clique sur **`LANCER_PARTIE2.bat`** (dossier du ZIP), ou, si tu as installé gpu-tuner, sur le raccourci **« Tests partie 2 - installer les outils de test »** du menu Démarrer. Ne le lance **pas** en administrateur : winget refuse alors d'installer PresentMon (vu sur le PC le 19/12/2026) ; l'installateur de FurMark demande lui-même l'autorisation (réponds Oui). Le script fait les commandes ci-dessous (avec, en plus, les empreintes et signatures de FurMark et PresentMon), télécharge memtest_vulkan tout seul depuis la liste officielle des fichiers de la v0.5.0 (sinon il ouvre la page et attend), et ne s'arrête qu'une fois : Cinebench s'ouvre pour que tu acceptes sa licence, puis tu le fermes. Lancer le script vaut acceptation des conditions de FurMark et de PresentMon (options `--accept-…` de winget). Un seul fichier à renvoyer : `C:\gpu-tuner-tests\resultats_partie2.txt`. Pas encore essayé sur un vrai PC : à tester sur le PC.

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

### 7. Cinebench 2026 et Blender Benchmark (ligne de commande)
```powershell
mkdir C:\Outils -Force
Invoke-WebRequest "https://mx-app-blob-prod.maxon.net/mx-package-production/website/windows/maxon/cinebench/Cinebench2026_win_x86_64.zip" -OutFile C:\Outils\Cinebench2026.zip
Invoke-WebRequest "https://download.blender.org/release/BlenderBenchmark2.0/launcher/benchmark-launcher-cli-3.3.0-windows.zip" -OutFile C:\Outils\blender-cli.zip
Get-FileHash C:\Outils\Cinebench2026.zip, C:\Outils\blender-cli.zip
Expand-Archive C:\Outils\Cinebench2026.zip C:\Outils\Cinebench2026
Expand-Archive C:\Outils\blender-cli.zip C:\Outils\blender-cli
Get-AuthenticodeSignature C:\Outils\Cinebench2026\Cinebench.exe | Format-List Status, SignerCertificate
```
Puis **lance Cinebench une fois à la main** (`C:\Outils\Cinebench2026\Cinebench.exe`), lis et accepte la licence, et ferme-le.
Résultat attendu : deux empreintes ; Cinebench signé par Maxon ; la licence s'affiche au premier lancement.
Résultat obtenu (et si l'un des liens ne marche plus, note-le) : ____________________

## Partie 3 — Les outils aux réglages d'origine (charge, mais aucun réglage modifié)

Ferme tes autres programmes pendant ces tests.

> **Raccourci pour la partie 3 (tests 8 à 11)** : après la partie 2, double-clique sur **`LANCER_PARTIE3.bat`**, ou sur le raccourci **« Tests partie 3 - outils aux réglages d'origine (30 min) »** du menu Démarrer. Réponds Oui à la demande administrateur, puis n'utilise pas le PC pendant environ 30 minutes. Le script vérifie d'abord qu'aucun logiciel de réglage (Afterburner…) n'est ouvert, puis enchaîne les commandes ci-dessous : FurMark 60 s avec PresentMon, Cinebench 3 fois, Blender (il te propose la version la plus récente : appuie sur Entrée ; il prend OPTIX s'il le voit, sinon CUDA), memtest_vulkan 400 s. S'il trouve plusieurs fichiers FurMark ou PresentMon, il te demande lequel utiliser. Résultat : `C:\gpu-tuner-tests\resultats_partie3.txt` (avec les fichiers bruts `13_*`, `14_*`, `15_*` à côté : envoie-les aussi). Les tests 12 et 13 (jeux) restent à la main. Pas encore essayé sur un vrai PC : à tester sur le PC.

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

### 9. Cinebench 2026 en ligne de commande (test GPU)
```powershell
cd C:\Outils\Cinebench2026
.\Cinebench.exe g_CinebenchGpuTest=true g_CinebenchMinimumTestDuration=1 | Tee-Object C:\gpu-tuner-tests\14_cinebench.txt
```
Résultat attendu : le test GPU démarre, se ferme seul, et la console affiche une ligne du type `CB 12345.67 (0.00)`. Recommence 2 fois et note les 3 scores (ils servent à mesurer la variation normale).
Résultat obtenu (3 scores) : ____________________

### 10. Blender Benchmark en ligne de commande
```powershell
cd C:\Outils\blender-cli
.\benchmark-launcher-cli.exe blender list
.\benchmark-launcher-cli.exe --help > C:\gpu-tuner-tests\15_blender_help.txt
```
Choisis la version la plus récente affichée (par exemple `4.5.0`) et remplace `VERSION` :
```powershell
.\benchmark-launcher-cli.exe blender download VERSION
.\benchmark-launcher-cli.exe scenes download --blender-version VERSION monster junkshop classroom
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
Ces tests demandent **Python** (python.org, voir le README) et le dossier du projet (ZIP de GitHub) : remplace `C:\gpu-tuner\gpu-tuner` par `C:\gpu-tuner\Gpu-auto-tweak-main`. `essai_nvml.py` lit et écrit d'abord par les fonctions R555+ (les anciennes répondent « Not Supported » sur la RTX 5070, SPEC §9.5) ; il n'écrit jamais autre chose que 0 ou +15 MHz.
**Retour à l'origine dans tous les cas :** `nvidia-smi -rgc` puis `py outils_pc\essai_nvml.py --zero`, puis redémarrer le PC. 

### 14. Premier réglage : plafond de fréquence légèrement plus BAS (le plus sûr possible)
Prends « Max Clocks Graphics » noté au test 2 et retire 105 (par exemple 2850 → 2745). Remplace `PLAFOND` :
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

## Ce qu'il faut me renvoyer

Le dossier `C:\gpu-tuner-tests` (compressé) et ce fichier rempli. **Avant de l'envoyer**, ouvre `05_lecture.json` et vérifie qu'il ne contient rien de personnel (il ne devrait pas).

### Vrais fichiers de sortie nécessaires (analyseurs de la partie B)

Les analyseurs de résultats ne sont écrits que sur de **vrais** fichiers : aucun format n'a été inventé. Copie dans `C:\gpu-tuner-tests` :

| Fichier | Produit au test | Sert à |
|---|---|---|
| `13_furmark_help.txt` + le CSV du dossier `exports` de FurMark | 8 | options de FurMark 2, mesures, détecteur d'artefacts |
| `13_presentmon.csv` | 8 | images par seconde et régularité |
| `14_cinebench.txt` (3 passages) | 9 | lecture du score de Cinebench 2026 |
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

## Annexe — seulement si tu as accès à une Radeon (RX 6000/7000/9000)

A1. Lecture seule par ADLX :
```powershell
py -m pip install amd-adlx==1.0.4
py -c "from adlx import ADLX; h=ADLX.ADLXHelper(); print(h.Initialize()); s=h.GetSystemServices(); t=s.GetGPUTuningServices(); g=s.GetGPUs(); [print(x.Name(), t.IsSupportedManualGFXTuning(x), t.IsSupportedManualVRAMTuning(x), t.IsSupportedManualPowerTuning(x), t.IsAtFactory(x)) for x in g]"
```
Résultat attendu : le nom de la carte et des `True` ; `IsAtFactory = True` si rien n'a été modifié dans Adrenalin. (Les noms exacts de la liaison Python ne sont pas vérifiés : note toute erreur.)
Résultat obtenu : ____________________
