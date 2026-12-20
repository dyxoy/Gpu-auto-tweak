# TESTS_PC.md, partie 6 en un clic : la premiere VRAIE recherche automatique (etape B6), mode overclocking.
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : NON TESTE sur Windows (ecrit sur un serveur sans GPU ; la partie Python est testee avec une carte
# simulee derriere l'imitation de NVML, de faux outils et un faux Windows, tests/test_recherche_reelle.py).
# A tester sur le PC.
#
# Ce script MODIFIE les reglages de la carte, par la garde de gpu-tuner (bornes, journal ecrit avant chaque
# essai, relecture, origine remise et relue apres chaque essai). Il lance :
#   gpu-tuner-cli.exe --hardware rechercher --mode <mode> --duree rapide --furmark ... --blender ... --memtest ...
# gpu-tuner demande alors de taper la phrase de confirmation (J'AI COMPRIS) : rien n'est modifie sans elle.
# Un surveillant separe remet l'origine si gpu-tuner se fige ou disparait. Les reglages NVIDIA s'effacent au
# redemarrage. Reprise automatique : pendant la recherche, une tache planifiee Windows relance gpu-tuner une
# minute apres l'ouverture de la session (sans phrase, au plus 5 fois, seulement pour CETTE recherche) ; elle
# est supprimee a la fin. L'essai coupe compte comme instable. Le resultat est copie dans le fichier ci-dessous
# par gpu-tuner lui-meme (--copie), puis ouvert dans le Bloc-notes, meme apres une reprise automatique.
# Duree : 2 a 3 heures en mode rapide. Ne pas utiliser le PC pendant la recherche.
#
# Usage : raccourci "Tests partie 6 - premiere recherche automatique" du menu Demarrer (gpu-tuner installe).
# Resultat : C:\gpu-tuner-tests\resultats_partie6.txt (copie de tout ce qui est affiche)

param([string]$Mode = "oc")

$ErrorActionPreference = "Continue"

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Relance en administrateur (Windows va demander la permission)..."
    $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Mode $Mode"
    Start-Process powershell -Verb RunAs -Wait -ArgumentList $arguments
    exit
}
$dossierResultats = "C:\gpu-tuner-tests"
$dossierOutils = "C:\Outils"
$fichier = Join-Path $dossierResultats "resultats_partie6.txt"
$sortie = Join-Path $env:LOCALAPPDATA "gpu-tuner\materiel\sortie_recherche.txt"
New-Item -ItemType Directory -Force -Path $dossierResultats | Out-Null

# gpu-tuner installe : le script est dans {app}\outils_pc, l'executable dans {app}.
$cli = Join-Path (Split-Path $PSScriptRoot -Parent) "gpu-tuner-cli.exe"
if (-not (Test-Path $cli)) {
    Write-Host "gpu-tuner-cli.exe introuvable a cote de ce script ($cli)." -ForegroundColor Red
    Write-Host "Installe gpu-tuner, puis lance le raccourci 'Tests partie 6' du menu Demarrer." -ForegroundColor Red
    Read-Host "Appuie sur Entree pour fermer"
    exit 1
}

Write-Host ""
Write-Host "Partie 6 : premiere recherche AUTOMATIQUE sur ta vraie carte (mode $Mode, duree rapide : 2 a 3 heures)." -ForegroundColor Yellow
Write-Host "gpu-tuner va MODIFIER les reglages de la carte, essai par essai, et remettre l'origine apres chacun." -ForegroundColor Yellow
Write-Host "Enregistre ton travail et ferme tout (jeux, navigateur, Parsec...). N'utilise pas le PC pendant la recherche :" -ForegroundColor Yellow
Write-Host "ouvrir une autre application rend un test non concluant (il est refait) ; bouger la souris, non." -ForegroundColor Yellow
Write-Host "Un plantage du pilote, voire un redemarrage, est possible : c'est ainsi que la limite est trouvee." -ForegroundColor Yellow
Write-Host "Apres un plantage ou un redemarrage, gpu-tuner reprend TOUT SEUL une minute apres l'ouverture de la" -ForegroundColor Yellow
Write-Host "session Windows (ne relance pas ce raccourci). Si Windows demande un mot de passe ou un code PIN au" -ForegroundColor Yellow
Write-Host "demarrage, la reprise attend que tu ouvres la session." -ForegroundColor Yellow
Write-Host "Si une recherche du meme mode s'est mise en pause, gpu-tuner propose de la reprendre : reponds o." -ForegroundColor Yellow

$reglage = @(Get-Process MSIAfterburner, PrecisionX*, GPUTweak* -ErrorAction SilentlyContinue)
$distance = @(Get-Process parsec* -ErrorAction SilentlyContinue)
if ($reglage.Count) {
    Write-Host ""
    Write-Host "ATTENTION : un logiciel de reglage est ouvert : $(($reglage | Select-Object -ExpandProperty Name) -join ', ')" -ForegroundColor Red
    Write-Host "gpu-tuner refusera de commencer : remets-le a zero (Reset) et ferme-le." -ForegroundColor Red
}
if ($distance.Count) {
    Write-Host ""
    Write-Host "ATTENTION : Parsec est ouvert : quitte-le completement (tes plantages du pilote ont eu lieu pendant Parsec)." -ForegroundColor Red
}
if ($reglage.Count -or $distance.Count) {
    Read-Host "Appuie sur Entree une fois ferme(s) (ou ferme cette fenetre pour arreter)"
}

# Outils installes par la partie 2 (memes recherches que les parties 3 et 5).
$furmark = @(Get-ChildItem "C:\Program Files*" -Recurse -Filter "FurMark*.exe" -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ieq "FurMark.exe" } | Select-Object -ExpandProperty FullName) | Select-Object -First 1
$blender = Join-Path $dossierOutils "blender-cli\benchmark-launcher-cli.exe"
$memtest = @(Get-ChildItem (Join-Path $dossierOutils "memtest_vulkan") -Recurse -Filter "memtest_vulkan*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName) | Select-Object -First 1

$argumentsCli = @("--hardware", "rechercher", "--mode", $Mode, "--duree", "rapide", "--copie", $fichier)
if ($furmark) { $argumentsCli += @("--furmark", $furmark) } else { Write-Host "FurMark introuvable : charges lourde, legere et creneaux impossibles." -ForegroundColor Red }
if (Test-Path $blender) { $argumentsCli += @("--blender", $blender) } else { Write-Host "Blender Benchmark introuvable : aucun score, la recherche sera refusee." -ForegroundColor Red }
if ($memtest) { $argumentsCli += @("--memtest", $memtest) } else { Write-Host "memtest_vulkan introuvable : VRAM non controlee." -ForegroundColor Yellow }

Write-Host ""
& $cli @argumentsCli
$code = $LASTEXITCODE

Write-Host ""
if (Test-Path $sortie) { Copy-Item $sortie $fichier -Force }
if ($code -eq 0) {
    Write-Host "Termine. Les reglages d'origine sont remis (le reglage trouve est dans le rapport, il n'est pas applique)." -ForegroundColor Green
} elseif ($code -eq 1) {
    Write-Host "Rien n'a ete modifie (phrase non tapee, ou rien a reprendre)." -ForegroundColor Yellow
} else {
    Write-Host "Termine avec le code $code : voir le fichier. Les reglages d'origine sont remis sauf message contraire." -ForegroundColor Yellow
}
Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
Write-Host "    $fichier" -ForegroundColor Green
if (Test-Path $fichier) { notepad $fichier }
Read-Host "Appuie sur Entree pour fermer cette fenetre"
