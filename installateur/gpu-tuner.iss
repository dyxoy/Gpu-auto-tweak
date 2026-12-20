; Installateur unique de gpu-tuner (Inno Setup 6). À TESTER SUR LE PC : écrit en partie A, jamais compilé.
; Il installe gpu-tuner, puis ouvre l'écran des outils externes (rôle, éditeur, source, taille, licence,
; un bouton « Tout accepter »). Aucun outil externe n'est inclus ici : ils sont téléchargés chez leur éditeur
; et vérifiés (SHA-256 + signature) par gpu-tuner.

#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppName=gpu-tuner
AppVersion={#Version}
AppPublisher=Contributeurs de gpu-tuner
AppPublisherURL=https://github.com/dyxoy/Gpu-auto-tweak
DefaultDirName={autopf}\gpu-tuner
DefaultGroupName=gpu-tuner
LicenseFile=..\LICENSE
OutputDir=..\sortie
OutputBaseFilename=gpu-tuner-setup-{#Version}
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
; Partie 4 : premiers VRAIS réglages, minimes (plafond 2000 MHz, +15 MHz), par la garde de gpu-tuner.
Source: "..\outils_pc\partie4_reglages.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie5_outils.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie6_recherche.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion

[Icons]
Name: "{group}\gpu-tuner"; Filename: "{app}\gpu-tuner.exe"
; Tests 1 à 5 de TESTS_PC.md, en lecture seule (aucun réglage modifié) : résultat dans C:\gpu-tuner-tests.
Name: "{group}\Tester mon PC (lecture seule)"; Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "tests-pc"
; Aucun réglage modifié ; les scripts se relancent en administrateur et écrivent dans C:\gpu-tuner-tests.
Name: "{group}\Tests partie 2 - installer les outils de test"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie2_installation.ps1"""
Name: "{group}\Tests partie 3 - outils aux réglages d'origine (20 min)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie3_outils.ps1"""
; Partie 4 : modifie la carte (minime, remis à l'origine) et redémarre le PC ; la suite se relance seule.
Name: "{group}\Tests partie 4 - 1 premiers réglages (3 min + redémarrage)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie4_reglages.ps1"""
Name: "{group}\Tests partie 4 - 2 après le redémarrage"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie4_reglages.ps1"" -Etape 2"
Name: "{group}\Tests partie 5 - outils pilotés par gpu-tuner (10 min)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie5_outils.ps1"""
Name: "{group}\Tests partie 6 - première recherche automatique (2 à 3 h)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie6_recherche.ps1"""
Name: "{group}\Tests partie 6 - mode 2 overclocking + undervolting"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie6_recherche.ps1"" -Mode oc-uv"
Name: "{group}\Tests partie 6 - mode 3 undervolting"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\outils_pc\partie6_recherche.ps1"" -Mode uv"
Name: "{group}\Désinstaller gpu-tuner"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "tests-pc"; Description: "Tester mon PC maintenant (lecture seule, aucun réglage modifié)"; Flags: postinstall nowait runasoriginaluser
; Écran des outils externes (partie B : l'option --ecran-outils sera ajoutée à l'interface).
Filename: "{app}\gpu-tuner.exe"; Parameters: "--ecran-outils"; Description: "Installer les outils de test"; Flags: postinstall nowait unchecked

[UninstallRun]
; Remet les réglages d'origine et demande quels outils garder (seuls ceux installés par gpu-tuner sont proposés).
Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "desinstallation"; RunOnceId: "RestaurerOrigine"; Flags: waituntilterminated
