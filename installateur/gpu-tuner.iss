; Installateur unique de Gpu-auto-tweak (Inno Setup 6). À TESTER SUR LE PC.
; 100 % automatique (étape B5) : memtest_vulkan (licence zlib) est inclus dans {app}\outils (placé par
; scripts/outils_inclus.py à la publication) ; FurMark 2 et Blender Benchmark, qu'on ne peut pas redistribuer
; ou qui doivent rester à jour, sont téléchargés chez leur éditeur et vérifiés (SHA-256) pendant l'installation,
; sans question. Hors ligne, l'interface réessaie au premier lancement. Les raccourcis de test sont rangés dans
; « Tests avancés » : l'utilisateur n'a besoin que de « Gpu-auto-tweak ».
; Nom affiché : Gpu-auto-tweak (21/12/2026, ancien nom gpu-tuner). AppId garde l'ancien nom : la nouvelle
; version remplace l'ancienne au lieu de s'installer à côté ; les exécutables, le dossier des résultats et les
; tâches planifiées gardent leurs noms techniques (gpu-tuner*.exe), pour retrouver résultats et réglages.

#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId=gpu-tuner
AppName=Gpu-auto-tweak
AppVersion={#Version}
AppPublisher=Contributeurs de Gpu-auto-tweak
AppPublisherURL=https://github.com/dyxoy/Gpu-auto-tweak
DefaultDirName={autopf}\gpu-tuner
DefaultGroupName=Gpu-auto-tweak
; Le menu Démarrer prend le nouveau nom, même en mettant à jour une ancienne installation.
UsePreviousGroup=no
LicenseFile=..\LICENSE
OutputDir=..\sortie
OutputBaseFilename=Gpu-auto-tweak-setup-{#Version}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "..\dist\gpu-tuner\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
; Parties 2 et 3 de TESTS_PC.md (installer les outils de test, puis les lancer aux réglages d'origine).
Source: "..\outils_pc\partie2_installation.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie3_outils.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
; Partie 4 : premiers VRAIS réglages, minimes (plafond 2000 MHz, +15 MHz), par la garde de Gpu-auto-tweak.
Source: "..\outils_pc\partie4_reglages.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie5_outils.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie6_recherche.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\donnees\LICENCES_OUTILS.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Gpu-auto-tweak"; Filename: "{app}\gpu-tuner.exe"
; Tests 1 à 5 de TESTS_PC.md, en lecture seule (aucun réglage modifié) : résultat dans C:\gpu-tuner-tests.
Name: "{group}\Tests avancés\Tester mon PC (lecture seule)"; Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "tests-pc"
; Aucun réglage modifié ; les scripts se relancent en administrateur et écrivent dans C:\gpu-tuner-tests.
Name: "{group}\Tests avancés\Tests partie 2 - installer les outils de test"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie2_installation.ps1"""
Name: "{group}\Tests avancés\Tests partie 3 - outils aux réglages d'origine (20 min)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie3_outils.ps1"""
; Partie 4 : modifie la carte (minime, remis à l'origine) et redémarre le PC ; la suite se relance seule.
Name: "{group}\Tests avancés\Tests partie 4 - 1 premiers réglages (3 min + redémarrage)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie4_reglages.ps1"""
Name: "{group}\Tests avancés\Tests partie 4 - 2 après le redémarrage"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie4_reglages.ps1"" -Etape 2"
Name: "{group}\Tests avancés\Tests partie 5 - outils pilotés par Gpu-auto-tweak (10 min)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie5_outils.ps1"""
Name: "{group}\Tests avancés\Tests partie 6 - première recherche automatique (2 à 3 h)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie6_recherche.ps1"""
Name: "{group}\Tests avancés\Tests partie 6 - mode 2 overclocking + undervolting"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie6_recherche.ps1"" -Mode oc-uv"
Name: "{group}\Tests avancés\Tests partie 6 - mode 3 undervolting"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie6_recherche.ps1"" -Mode uv"
Name: "{group}\Désinstaller Gpu-auto-tweak"; Filename: "{uninstallexe}"

[InstallDelete]
; Ancien dossier du menu Démarrer (nom gpu-tuner, versions d'avant le 21/12/2026).
Type: filesandordirs; Name: "{commonprograms}\gpu-tuner"

[Run]
; Outils de test téléchargés chez leur éditeur et vérifiés, sans question (la carte n'est pas touchée).
; Code de retour ignoré : hors ligne, l'interface réessaie au premier lancement.
Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "installer-outils"; StatusMsg: "Installation des outils de test (FurMark 2, Blender Benchmark, SuperTuxKart : environ 1 Go, quelques minutes)…"; Flags: runhidden waituntilterminated
; Une fois tout téléchargé, Gpu-auto-tweak s'ouvre tout seul (pas de case à cocher à la dernière page). Pas de
; « Tester mon PC » ici : il ouvrait un terminal et le Bloc-notes (il reste dans « Tests avancés » du menu Démarrer).
Filename: "{app}\gpu-tuner.exe"; StatusMsg: "Ouverture de Gpu-auto-tweak…"; Flags: nowait skipifsilent

[UninstallRun]
; Remet les réglages d'origine et demande quels outils garder (seuls ceux installés par Gpu-auto-tweak sont proposés).
Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "desinstallation"; RunOnceId: "RestaurerOrigine"; Flags: waituntilterminated
