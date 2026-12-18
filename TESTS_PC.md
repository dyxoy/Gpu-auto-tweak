# TESTS_PC — à faire sur ton PC Windows

Ces tests tranchent ce qui n'a pas pu être vérifié sans Windows ni carte graphique. Ils sont écrits pour un débutant.

**Règles**
- Fais-les **dans l'ordre**. Les tests 1 à 18 ne modifient **aucun réglage** de la carte (certains installent des logiciels ou la font travailler aux réglages d'origine).
- Après chaque test, note ce que tu obtiens dans « Résultat obtenu », ou colle la sortie dans un fichier texte.
- Si un résultat diffère de « Résultat attendu », ce n'est pas grave : c'est justement ce qu'on cherche à savoir. Continue sauf si le test dit « arrête-toi ».
- Les deux scripts de `outils_pc\` n'ont jamais été lancés sur Windows : un message d'erreur est possible, note-le.

## Préparation (une seule fois)

P1. Décompresse `gpu-tuner.zip` dans `C:\gpu-tuner`.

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
```
Résultat attendu : le nom de ta carte NVIDIA, une version de pilote, « Windows 10 » ou « Windows 11 ».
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

### 4. MSI Afterburner : présent ? version ? signature ?
```powershell
$ab = "${env:ProgramFiles(x86)}\MSI Afterburner\MSIAfterburner.exe"
(Get-Item $ab).VersionInfo.ProductVersion
Get-AuthenticodeSignature $ab | Format-List Status, SignerCertificate
```
Résultat attendu : `4.6.6` (ou une autre version), `Status : Valid`, un certificat au nom de MSI (« Micro-Star… »). S'il n'est pas installé : erreur « introuvable », c'est noté et tu peux continuer.
Résultat obtenu : ____________________

### 5. Sauvegarde et lecture des profils Afterburner (copie seulement)
```powershell
Copy-Item "${env:ProgramFiles(x86)}\MSI Afterburner\Profiles" C:\gpu-tuner-tests\sauvegarde_profiles_afterburner -Recurse
Get-ChildItem C:\gpu-tuner-tests\sauvegarde_profiles_afterburner
Select-String -Path C:\gpu-tuner-tests\sauvegarde_profiles_afterburner\VEN_*.cfg -Pattern '^\[|^VFCurve=.{0,40}|^CoreClkBoost|^MemClkBoost|^PowerLimit'
```
Résultat attendu : un fichier `VEN_10DE&DEV_….cfg`, des sections `[Startup]`, `[Profile1]`… et des lignes `VFCurve=000002007F…` (le début `00000200` est le format attendu, `7F` = 127 points).
Résultat obtenu : ____________________
**Garde ce dossier de sauvegarde : il sert à revenir en arrière aux tests 22 et 23.**

### 6. Journal d'événements : plantages passés du pilote (lecture)
```powershell
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Display','nvlddmkm','Microsoft-Windows-WHEA-Logger'; StartTime=(Get-Date).AddDays(-30)} -ErrorAction SilentlyContinue | Select-Object -First 20 TimeCreated, ProviderName, Id, LevelDisplayName | Format-Table -AutoSize
```
Résultat attendu : aucun événement, ou quelques-uns (4101, 13, 14, 153…) si le pilote a déjà planté ce mois-ci.
Résultat obtenu : ____________________

### 7. SDK d'Afterburner : l'interface de contrôle permet-elle la courbe ?
```powershell
Get-ChildItem "${env:ProgramFiles(x86)}\MSI Afterburner\SDK" -Recurse -Filter *.h | Select-Object FullName
Select-String -Path "${env:ProgramFiles(x86)}\MSI Afterburner\SDK\Include\MACMSharedMemory.h" -Pattern 'VF|Curve|curve|BOOST|POWER_LIMIT' | Select-Object -First 30
```
Résultat attendu : le fichier `MACMSharedMemory.h` existe ; probablement des lignes « BOOST » et « POWER_LIMIT » mais **aucune ligne « VF » ou « Curve »** (ce qui confirmerait que cette voie ne sait pas régler la courbe).
Résultat obtenu : ____________________

### 8 et 9. Diagnostic NVML et tension (script en lecture seule)
Lance un jeu ou laisse le bureau, peu importe. Dans le terminal administrateur :
```powershell
cd C:\gpu-tuner\gpu-tuner
py outils_pc\lecture_seule.py
copy resultats_lecture.json C:\gpu-tuner-tests\08_lecture.json
```
Résultat attendu :
- 8 : `nom`, `pilote`, `limite_puissance_defaut_w`, `bornes_puissance_w`, et surtout `plage_decalage_gpu_mhz` (par exemple `[-1000, 1000]`) **sans « ERREUR »**. Sur un portable, une plage `[0, 0]` veut dire « verrouillé ».
- 9 : `tension_nvapi_mV` contient un nombre plausible (environ 650 à 1100) et non « ERREUR ».
Résultat obtenu : ____________________

---

## Partie 2 — Installation des outils (aucun réglage de la carte modifié)

Pour chaque fichier téléchargé, on relève son **empreinte SHA-256** et sa **signature**. Ce sont ces valeurs qui iront dans `donnees/outils.toml`.

### 10. FurMark 2, PresentMon, memtest_vulkan
```powershell
winget install -e --id Geeks3D.FurMark.2
winget install -e --id Intel.PresentMon.Console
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

### 11. Cinebench 2026 et Blender Benchmark (ligne de commande)
```powershell
mkdir C:\Outils -Force
Invoke-WebRequest "https://mx-app-blob-prod.maxon.net/mx-package-production/website/windows/maxon/cinebench/Cinebench2026_win_x86_64.zip" -OutFile C:\Outils\Cinebench2026.zip
Invoke-WebRequest "https://download.blender.org/release/BlenderBenchmark2.0/launcher/benchmark-launcher-cli-3.1.0-windows.zip" -OutFile C:\Outils\blender-cli.zip
Get-FileHash C:\Outils\Cinebench2026.zip, C:\Outils\blender-cli.zip
Expand-Archive C:\Outils\Cinebench2026.zip C:\Outils\Cinebench2026
Expand-Archive C:\Outils\blender-cli.zip C:\Outils\blender-cli
Get-AuthenticodeSignature C:\Outils\Cinebench2026\Cinebench.exe | Format-List Status, SignerCertificate
```
Puis **lance Cinebench une fois à la main** (`C:\Outils\Cinebench2026\Cinebench.exe`), lis et accepte la licence, et ferme-le.
Résultat attendu : deux empreintes ; Cinebench signé par Maxon ; la licence s'affiche au premier lancement.
Résultat obtenu (et si l'un des liens ne marche plus, note-le) : ____________________

### 12. Afterburner : source officielle
Ouvre https://www.msi.com/Landing/afterburner/graphics-cards et clique sur le bouton de téléchargement. **Note l'adresse exacte du fichier** (clic droit → copier le lien). Puis :
```powershell
Get-FileHash "$env:USERPROFILE\Downloads\MSIAfterburnerSetup*.zip"
```
Si Afterburner **n'est pas** déjà installé : décompresse, puis teste l'installation silencieuse et regarde si RivaTuner Statistics Server s'installe aussi :
```powershell
Start-Process "$env:USERPROFILE\Downloads\MSIAfterburnerSetup\MSIAfterburnerSetup*.exe" -ArgumentList '/S' -Wait
Test-Path "${env:ProgramFiles(x86)}\RivaTuner Statistics Server"
```
Résultat attendu : un lien sur un domaine de MSI ; une empreinte ; installation sans fenêtre. `True` à la dernière ligne voudrait dire que RTSS est installé d'office (à éviter).
Résultat obtenu : ____________________

---

## Partie 3 — Les outils aux réglages d'origine (charge, mais aucun réglage modifié)

Ferme tes autres programmes pendant ces tests.

### 13. FurMark 2 : options, durée, journal, et PresentMon
Remplace `CHEMIN_FURMARK` par le chemin trouvé au test 10.
```powershell
& "CHEMIN_FURMARK" --help > C:\gpu-tuner-tests\13_furmark_help.txt
notepad C:\gpu-tuner-tests\13_furmark_help.txt
```
Puis, dans un **deuxième** terminal administrateur, lance PresentMon (chemin du test 10) :
```powershell
& "CHEMIN_PRESENTMON" --process_name FurMark.exe --output_file C:\gpu-tuner-tests\13_presentmon.csv --timed 30 --terminate_after_timed --stop_existing_session
```
Et dans le premier :
```powershell
& "CHEMIN_FURMARK" --demo furmark-vk --width 1280 --height 720 --max-time 60 --log-gpu-data
```
Résultat attendu : l'aide liste les options (cherche : choix du GPU, `--benchmark`, détecteur d'artefacts, fichier de score) ; FurMark tourne 60 s et se ferme seul ; un CSV apparaît dans un dossier `exports` de FurMark ; `13_presentmon.csv` contient des lignes. Si le CSV de PresentMon est vide, regarde dans le Gestionnaire des tâches le vrai nom du processus FurMark et note-le.
Résultat obtenu : ____________________

### 14. Cinebench 2026 en ligne de commande (test GPU)
```powershell
cd C:\Outils\Cinebench2026
.\Cinebench.exe g_CinebenchGpuTest=true g_CinebenchMinimumTestDuration=1 | Tee-Object C:\gpu-tuner-tests\14_cinebench.txt
```
Résultat attendu : le test GPU démarre, se ferme seul, et la console affiche une ligne du type `CB 12345.67 (0.00)`. Recommence 2 fois et note les 3 scores (ils servent à mesurer la variation normale).
Résultat obtenu (3 scores) : ____________________

### 15. Blender Benchmark en ligne de commande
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

### 16. memtest_vulkan sans clavier
```powershell
cd C:\Outils\memtest_vulkan
$p = Start-Process .\memtest_vulkan.exe -ArgumentList '1' -PassThru
Start-Sleep -Seconds 400
Stop-Process -Id $p.Id
Get-Content .\memtest_vulkan.log -Tail 15
```
Résultat attendu : le test démarre sans demander de choisir la carte ; après environ 6 min, le journal contient « Standard 5-minute test PASSed » ; aucune ligne « Error found ».
Résultat obtenu : ____________________

### 17. Final Fantasy XIV (Evercold sous Windows 11, Dawntrail sous Windows 10)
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

### 18. Black Myth: Wukong Benchmark Tool (Steam)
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

Avant chaque test : **sauvegarde faite au test 5**, autres programmes fermés.
**Retour à l'origine dans tous les cas :** `nvidia-smi -rgc` puis `py outils_pc\essai_nvml.py --zero`, puis redémarrer le PC. Pour Afterburner : bouton « Reset » (flèche circulaire), ou recopie du dossier de sauvegarde (test 23).

### 19. Premier réglage : plafond de fréquence légèrement plus BAS (le plus sûr possible)
Prends « Max Clocks Graphics » noté au test 2 et retire 105 (par exemple 2850 → 2745). Remplace `PLAFOND` :
```powershell
nvidia-smi -lgc 0,PLAFOND
& "CHEMIN_FURMARK" --demo furmark-vk --width 1280 --height 720 --max-time 30
nvidia-smi -q -d CLOCK | Select-String "Graphics"
nvidia-smi -rgc
```
Pendant les 30 s de FurMark, regarde la fréquence dans le Gestionnaire des tâches (onglet Performance → GPU) ou dans Afterburner.
Résultat attendu : `GPU clocks set to "(gpuClkMin 0, gpuClkMax PLAFOND)"` ; la fréquence ne dépasse pas PLAFOND ; `-rgc` répond `All done`. Si la commande est refusée (« not supported »), note le message exact.
Résultat obtenu : ____________________

### 20. Décalage de +15 MHz par NVML, retour automatique
```powershell
py outils_pc\essai_nvml.py
```
Résultat attendu : « Écrit +15 MHz via nvmlDeviceSetClockOffsets → relu : 15 MHz », puis « Retour à l'origine → relu : 0 MHz ». Note quelle API a été utilisée.
Résultat obtenu : ____________________

### 21. Le décalage disparaît-il au redémarrage ?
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

### 22. Afterburner applique-t-il un profil par la ligne de commande ?
1. Ouvre Afterburner, mets « Core Clock » à **+15**, clique sur la disquette puis sur **5** (profil 5).
2. Clique sur « Reset » (le curseur revient à 0). Ferme Afterburner (icône de la barre des tâches → quitter).
```powershell
& "${env:ProgramFiles(x86)}\MSI Afterburner\MSIAfterburner.exe" -Profile5
py outils_pc\essai_nvml.py --lire
```
Résultat attendu : Afterburner s'ouvre avec Core Clock à +15 ; le script lit **15 MHz** (ou une valeur proche).
Ensuite : clique sur « Reset » dans Afterburner.
Résultat obtenu : ____________________

### 23. Afterburner relit-il un profil modifié à l'extérieur ?
On baisse la limite de puissance (changement sans risque).
1. **Ferme complètement Afterburner.**
2. Ouvre le profil avec le Bloc-notes **en administrateur** :
```powershell
notepad "${env:ProgramFiles(x86)}\MSI Afterburner\Profiles\VEN_10DE*.cfg"
```
(Si le Bloc-notes n'accepte pas l'étoile, ouvre le fichier par Fichier → Ouvrir.) Dans la section `[Profile5]`, remplace `PowerLimit=100` par `PowerLimit=95` et enregistre.
3. Relance :
```powershell
& "${env:ProgramFiles(x86)}\MSI Afterburner\MSIAfterburner.exe" -Profile5
nvidia-smi -q -d POWER | Select-String "Current Power Limit|Default Power Limit"
```
Résultat attendu : le curseur « Power Limit » affiche 95 % ; la limite actuelle de `nvidia-smi` vaut environ 95 % de la limite par défaut.
**Retour à l'origine** : ferme Afterburner, puis :
```powershell
Copy-Item C:\gpu-tuner-tests\sauvegarde_profiles_afterburner\* "${env:ProgramFiles(x86)}\MSI Afterburner\Profiles\" -Force
```
Relance Afterburner et clique sur « Reset ».
Résultat obtenu : ____________________

---

## Ce qu'il faut me renvoyer

Le dossier `C:\gpu-tuner-tests` (compressé) et ce fichier rempli. **Avant de l'envoyer**, ouvre `08_lecture.json` et vérifie qu'il ne contient rien de personnel (il ne devrait pas).

---

## Annexe — seulement si tu as accès à une Radeon (RX 6000/7000/9000)

A1. Lecture seule par ADLX :
```powershell
py -m pip install amd-adlx==1.0.4
py -c "from adlx import ADLX; h=ADLX.ADLXHelper(); print(h.Initialize()); s=h.GetSystemServices(); t=s.GetGPUTuningServices(); g=s.GetGPUs(); [print(x.Name(), t.IsSupportedManualGFXTuning(x), t.IsSupportedManualVRAMTuning(x), t.IsSupportedManualPowerTuning(x), t.IsAtFactory(x)) for x in g]"
```
Résultat attendu : le nom de la carte et des `True` ; `IsAtFactory = True` si rien n'a été modifié dans Adrenalin. (Les noms exacts de la liaison Python ne sont pas vérifiés : note toute erreur.)
Résultat obtenu : ____________________
