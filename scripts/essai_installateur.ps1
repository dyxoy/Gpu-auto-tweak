# Installe pour de vrai l'installateur d'essai (compilé avec /DSansOutils : aucun outil de test n'est téléchargé), ouvre
# la fenêtre du programme installé, puis désinstalle. Machines Windows de GitHub seulement (compilation.yml) : sur le PC
# de quelqu'un, la fin retirerait son installation.
param([Parameter(Mandatory)][string]$Installateur)
$ErrorActionPreference = "Stop"
if ($env:GITHUB_ACTIONS -ne "true") { throw "Réservé aux machines de GitHub." }

$silence = "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
$dossier = "$env:ProgramFiles\gpu-tuner"
$desinstalleur = "$dossier\unins000.exe"
$menu = "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Gpu-auto-tweak"

function Echec($texte) { Write-Host "::error title=Installateur::$texte"; exit 1 }
function Lancer($programme, $arguments) {
  $p = Start-Process $programme -ArgumentList $arguments -PassThru
  $null = $p.Handle  # sans cela, le code de sortie n'est pas gardé
  if (-not $p.WaitForExit(180000)) { $p.Kill(); Echec "$(Split-Path $programme -Leaf) : pas fini après 3 minutes" }
  $p.ExitCode
}

$code = Lancer $Installateur $silence
if ($code -ne 0) { Echec "installation : code $code" }
foreach ($f in "gpu-tuner.exe", "gpu-tuner-cli.exe", "gpu-tuner-surveillant.exe", "gpu-tuner-ventilateurs.exe", "LICENSE.txt", "NOTICE.txt", "licences") {
  if (-not (Test-Path "$dossier\$f")) { Echec "$f absent après l'installation" }
}
$raccourcis = @(Get-ChildItem $menu -Recurse -Filter *.lnk).Count
if ($raccourcis -ne 3) { Echec "$raccourcis raccourcis dans le menu Démarrer au lieu de 3" }

# Variables laissées par un autre logiciel, ou posées exprès : sans environnement.py, Qt ne trouve plus rien à afficher.
$env:QT_QPA_PLATFORM = "introuvable"; $env:QT_QPA_PLATFORM_PLUGIN_PATH = "C:\introuvable"
$fenetre = Start-Process "$dossier\gpu-tuner.exe" -PassThru
Remove-Item Env:QT_QPA_PLATFORM, Env:QT_QPA_PLATFORM_PLUGIN_PATH
$null = $fenetre.Handle
$debut = Get-Date
while ($fenetre.MainWindowHandle -eq 0 -and -not $fenetre.HasExited -and ((Get-Date) - $debut).TotalSeconds -lt 60) {
  Start-Sleep -Milliseconds 250; $fenetre.Refresh()
}
if ($fenetre.HasExited) { Echec "la fenêtre du programme installé se ferme toute seule (code $($fenetre.ExitCode))" }
Start-Sleep 2; $fenetre.Refresh()
$titre = $fenetre.MainWindowTitle
if ($titre -notmatch "^Gpu-auto-tweak") { $fenetre.Kill(); Echec "la fenêtre du programme installé ne s'ouvre pas (titre : « $titre »)" }

# Ouvert : ni l'installateur ni le désinstalleur ne touchent à ses fichiers.
foreach ($p in $Installateur, $desinstalleur) {
  $code = Lancer $p $silence
  if ($code -eq 0) { Echec "$(Split-Path $p -Leaf) ne voit pas que le logiciel est ouvert" }
}
if (-not (Test-Path "$dossier\gpu-tuner.exe")) { Echec "fichiers retirés alors que le logiciel est ouvert" }
$null = $fenetre.CloseMainWindow()
if (-not $fenetre.WaitForExit(30000)) { $fenetre.Kill(); Echec "la fenêtre ne se ferme pas" }
if ($fenetre.ExitCode -ne 0) { Echec "fenêtre fermée avec le code $($fenetre.ExitCode)" }

# Mise à jour faite par le logiciel resté ouvert (gpu_tuner/systeme/mise_a_jour.py) : ses fichiers sont mis de côté.
function Ouvrir {
  $p = Start-Process "$dossier\gpu-tuner.exe" -PassThru; $null = $p.Handle; $debut = Get-Date
  while ($p.MainWindowHandle -eq 0 -and -not $p.HasExited -and ((Get-Date) - $debut).TotalSeconds -lt 60) {
    Start-Sleep -Milliseconds 250; $p.Refresh()
  }
  if ($p.HasExited -or $p.MainWindowHandle -eq 0) { Echec "le logiciel ne s'ouvre plus après une mise à jour" }
  Start-Sleep 2; $p.Refresh(); $p
}
function Fermer($p) {
  $null = $p.CloseMainWindow()
  if (-not $p.WaitForExit(30000)) { $p.Kill(); Echec "la fenêtre ne se ferme pas après une mise à jour" }
  if ($p.ExitCode -ne 0) { Echec "fenêtre fermée avec le code $($p.ExitCode) après une mise à jour" }
}
function Empreintes {
  (Get-ChildItem $dossier -Recurse -File | Where-Object { $_.FullName -notlike "*\mise_a_jour\*" -and $_.Name -notlike "unins*" } |
    Sort-Object FullName | ForEach-Object { "$($_.FullName) $((Get-FileHash $_.FullName).Hash)" }) -join "`n"
}
$ouvert = "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS", "/MISEAJOUR=2"
$avant = Empreintes
$ancienne = Ouvrir
# Un fichier bloqué au milieu : l'installation échoue, et tout revient comme avant.
$bloque = [IO.File]::Open("$dossier\NOTICE.txt", "Open", "Read", "None")
$code = Lancer $Installateur $ouvert
$bloque.Close()
if ($code -eq 0) { Echec "mise à jour réussie malgré un fichier bloqué" }
if ((Empreintes) -ne $avant) { Echec "mise à jour ratée : le logiciel d'avant n'est pas revenu en entier" }
$code = Lancer $Installateur $ouvert
if ($code -ne 0) { Echec "mise à jour, logiciel ouvert : code $code" }
if ((Empreintes) -ne $avant) { Echec "mise à jour, logiciel ouvert : fichiers manquants ou différents" }
if (-not (Get-ChildItem "$dossier\mise_a_jour\anciens" -ErrorAction SilentlyContinue)) { Echec "anciens fichiers non mis de côté" }
if ($ancienne.HasExited) { Echec "le logiciel s'est fermé pendant sa mise à jour" }
$nouvelle = Ouvrir  # les deux ensemble, comme pendant le passage de l'une à l'autre
Fermer $ancienne
if ((Lancer $desinstalleur $silence) -eq 0) { Echec "après une mise à jour, le désinstalleur ne voit plus que le logiciel est ouvert" }
Fermer $nouvelle

# Mise à jour depuis la démo 3 : elle s'est fermée, l'installateur rouvre le logiciel.
$code = Lancer $Installateur @("/SILENT", "/NORESTART", "/MISEAJOUR=1")
if ($code -ne 0) { Echec "mise à jour depuis la démo 3 : code $code" }
$rouvert = $null; $debut = Get-Date
while (-not ($rouvert -and $rouvert.MainWindowHandle -ne 0) -and ((Get-Date) - $debut).TotalSeconds -lt 60) {
  Start-Sleep -Milliseconds 500; $rouvert = Get-Process gpu-tuner -ErrorAction SilentlyContinue | Select-Object -First 1
}
if (-not $rouvert -or $rouvert.MainWindowHandle -eq 0) { Echec "le logiciel ne se rouvre pas après une mise à jour depuis la démo 3" }
$null = $rouvert.Handle; Start-Sleep 2; $rouvert.Refresh()
Fermer $rouvert

# Une courbe de ventilateurs est suivie : son programme tourne fenêtre fermée, et tient les fichiers du logiciel. Ici, sans
# carte graphique, il attend qu'une carte réponde.
$carte = "$env:LOCALAPPDATA\gpu-tuner\materiel"
$null = New-Item -ItemType Directory -Force $carte
$courbe = '{"choix": "manuelle", "courbe": [[60, 30], [90, 100]], "au_demarrage": true}'
[IO.File]::WriteAllText("$carte\ventilation.json", $courbe)
[IO.File]::WriteAllText("$carte\materiel.json", '{"marque": "nvidia", "index": 0}')
function Suivre-Courbe($programme, $arguments) {
  $code = Lancer "$dossier\$programme" ($arguments + "--dossier" + $carte)
  if ($code -ne 0) { Echec "ventilateurs : code $code" }
  Start-Sleep 5
  $p = @(Get-Process gpu-tuner-ventilateurs -ErrorAction SilentlyContinue)
  if ($p.Count -ne 1) { Echec "$($p.Count) programme des ventilateurs au lieu d'un" }
  $script:memoire = [math]::Round($p[0].PrivateMemorySize64 / 1MB, 1)
  if ($memoire -gt 5) { Echec "le programme des ventilateurs prend $memoire Mo" }  # sans la bibliothèque du pilote NVIDIA
}

# La démo 23 a noté cette commande-là dans Windows : elle doit lancer le programme d'aujourd'hui, et le noter à sa place.
Suivre-Courbe "gpu-tuner-surveillant.exe" @("--ventilateurs", "lancer")
$tache = (Get-ScheduledTask -TaskName "gpu-tuner - ventilateurs").Actions[0].Execute
if ($tache -notmatch "gpu-tuner-ventilateurs") { Echec "la tâche de démarrage lance encore « $tache »" }
$code = Lancer $Installateur $silence  # mise à jour par-dessus
if ($code -ne 0) { Echec "mise à jour : code $code" }
if (Get-Process gpu-tuner-ventilateurs -ErrorAction SilentlyContinue) { Echec "mise à jour faite sans arrêter le programme des ventilateurs" }
Suivre-Courbe "gpu-tuner-ventilateurs.exe" @("lancer")
$code = Lancer $desinstalleur $silence
if ($code -ne 0) { Echec "désinstallation : code $code" }
if (Get-ScheduledTask -TaskName "gpu-tuner - ventilateurs" -ErrorAction SilentlyContinue) { Echec "tâche des ventilateurs encore là" }
foreach ($i in 1..40) { if (Test-Path $dossier) { Start-Sleep -Milliseconds 500 } }  # le désinstalleur s'efface en dernier
if (Test-Path $dossier) { Echec "restes après la désinstallation : $((Get-ChildItem $dossier -Recurse -Name) -join ', ')" }
if (Test-Path $menu) { Echec "raccourcis encore là après la désinstallation" }
Write-Host "::notice title=Installateur::installé, ouvert (« $titre »), mis à jour et désinstallé ; ventilateurs : $memoire Mo"
