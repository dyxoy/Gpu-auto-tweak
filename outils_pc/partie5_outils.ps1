# TESTS_PC.md, partie 5 en un clic : les vrais outils de test lances et lus par gpu-tuner lui-meme.
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : NON TESTE sur Windows (ecrit sur un serveur sans GPU ; la partie Python est testee avec de faux
# outils et une carte simulee, tests/test_essai_outils.py). A tester sur le PC.
#
# Aucun reglage de la carte n'est modifie : comme a la partie 3, les outils tournent aux reglages d'ORIGINE
# et la carte n'est que LUE. La difference : ce sont les adaptateurs de gpu-tuner (commande
# "gpu-tuner-cli.exe essai-outils") qui lancent, suivent, arretent et lisent FurMark (charge lourde, legere,
# creneaux), Blender Benchmark (2 scores) et memtest_vulkan (90 s). Arret si la carte depasse 85 degres.
# Duree : environ 10 minutes (plus le telechargement de Blender s'il manque).
# Administrateur, comme aux parties 3 et 4 (memes conditions que celles ou FurMark a ete vu ; FurMark ecrit
# son fichier de score dans son dossier de Program Files, et la recherche reelle tournera aussi ainsi).
#
# Usage : raccourci "Tests partie 5 - outils pilotes par gpu-tuner" du menu Demarrer (gpu-tuner installe).
# Resultat : C:\gpu-tuner-tests\resultats_partie5.txt

$ErrorActionPreference = "Continue"

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Relance en administrateur (Windows va demander la permission)..."
    $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    Start-Process powershell -Verb RunAs -Wait -ArgumentList $arguments
    exit
}
$dossierResultats = "C:\gpu-tuner-tests"
$dossierOutils = "C:\Outils"
$fichier = Join-Path $dossierResultats "resultats_partie5.txt"
New-Item -ItemType Directory -Force -Path $dossierResultats | Out-Null

# gpu-tuner installe : le script est dans {app}\outils_pc, l'executable dans {app}.
$cli = Join-Path (Split-Path $PSScriptRoot -Parent) "gpu-tuner-cli.exe"
if (-not (Test-Path $cli)) {
    Write-Host "gpu-tuner-cli.exe introuvable a cote de ce script ($cli)." -ForegroundColor Red
    Write-Host "Installe gpu-tuner, puis lance le raccourci 'Tests partie 5' du menu Demarrer." -ForegroundColor Red
    Read-Host "Appuie sur Entree pour fermer"
    exit 1
}

Write-Host ""
Write-Host "Partie 5 : FurMark, Blender et memtest_vulkan lances par gpu-tuner (environ 10 minutes)." -ForegroundColor Yellow
Write-Host "Aucun reglage de la carte n'est modifie (reglages d'origine)." -ForegroundColor Yellow
Write-Host "Ferme tes autres programmes (jeux, navigateur...) et n'utilise pas le PC pendant les tests." -ForegroundColor Yellow

$reglage = @(Get-Process MSIAfterburner, PrecisionX*, GPUTweak* -ErrorAction SilentlyContinue)
$distance = @(Get-Process parsec* -ErrorAction SilentlyContinue)
if ($reglage.Count) {
    Write-Host ""
    Write-Host "ATTENTION : un logiciel de reglage est ouvert : $(($reglage | Select-Object -ExpandProperty Name) -join ', ')" -ForegroundColor Red
    Write-Host "Ces tests doivent tourner aux reglages d'ORIGINE : remets-le a zero (Reset) et ferme-le." -ForegroundColor Red
}
if ($distance.Count) {
    Write-Host ""
    Write-Host "ATTENTION : Parsec est ouvert : quitte-le completement (tes plantages du pilote ont eu lieu pendant Parsec)." -ForegroundColor Red
}
if ($reglage.Count -or $distance.Count) {
    Read-Host "Appuie sur Entree une fois ferme(s) (ou ferme cette fenetre pour arreter)"
} else {
    Write-Host "Debut dans 10 secondes (ferme cette fenetre pour arreter)..." -ForegroundColor Yellow
    Start-Sleep -Seconds 10
}

# Outils installes par la partie 2 (memes recherches que la partie 3).
$furmark = @(Get-ChildItem "C:\Program Files*" -Recurse -Filter "FurMark*.exe" -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ieq "FurMark.exe" } | Select-Object -ExpandProperty FullName) | Select-Object -First 1
$blender = Join-Path $dossierOutils "blender-cli\benchmark-launcher-cli.exe"
$memtest = @(Get-ChildItem (Join-Path $dossierOutils "memtest_vulkan") -Recurse -Filter "memtest_vulkan*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName) | Select-Object -First 1

$argumentsCli = @("essai-outils", "--confirme", "--sortie", $dossierResultats)
if ($furmark) { $argumentsCli += @("--furmark", $furmark) } else { Write-Host "FurMark introuvable : saute." -ForegroundColor Yellow }
if (Test-Path $blender) { $argumentsCli += @("--blender", $blender) } else { Write-Host "Blender Benchmark introuvable : saute." -ForegroundColor Yellow }
if ($memtest) { $argumentsCli += @("--memtest", $memtest) } else { Write-Host "memtest_vulkan introuvable : saute." -ForegroundColor Yellow }

& $cli @argumentsCli
$code = $LASTEXITCODE

Write-Host ""
if ($code -eq 0) {
    Write-Host "Termine : tous les essais sont normaux. Aucun reglage de la carte n'a ete modifie." -ForegroundColor Green
} else {
    Write-Host "Termine avec des points a regarder (voir le fichier). Aucun reglage de la carte n'a ete modifie." -ForegroundColor Yellow
}
Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
Write-Host "    $fichier" -ForegroundColor Green
if (Test-Path $fichier) { notepad $fichier }
Read-Host "Appuie sur Entree pour fermer cette fenetre"
