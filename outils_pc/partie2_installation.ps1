# TESTS_PC.md, partie 2 (tests 6 et 7) en une seule fois : installation des outils de test.
# AUCUN reglage de la carte n'est modifie. Les commandes sont celles de TESTS_PC.md, rien d'autre.
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : premiere version lancee sur le PC le 19/12/2026 (FurMark, memtest_vulkan, Cinebench et Blender OK ;
# PresentMon refuse en administrateur). Cette version corrigee : a tester sur le PC.
#
# Usage : double-clic sur LANCER_PARTIE2.bat, ou dans PowerShell depuis le dossier du projet :
#     powershell -ExecutionPolicy Bypass -File outils_pc\partie2_installation.ps1
# PAS en administrateur : winget refuse d'installer PresentMon (paquet par utilisateur) depuis une fenetre
# administrateur ("not permitted from an administrator context", vu sur le PC). L'installateur de FurMark
# demande lui-meme l'autorisation administrateur (fenetre de Windows : Oui).
# Resultat : C:\gpu-tuner-tests\resultats_partie2.txt (chemins, empreintes SHA-256, signatures).
# Une seule etape a la main : la licence de Cinebench, que Cinebench affiche lui-meme au premier lancement.
# En lancant ce script, tu acceptes les conditions de FurMark et de PresentMon (installes par winget).

$ErrorActionPreference = "Continue"

$dossierResultats = "C:\gpu-tuner-tests"
$dossierOutils = "C:\Outils"
New-Item -ItemType Directory -Force -Path $dossierResultats | Out-Null
New-Item -ItemType Directory -Force -Path $dossierOutils | Out-Null
$fichier = Join-Path $dossierResultats "resultats_partie2.txt"
Set-Content -Path $fichier -Value "gpu-tuner : TESTS_PC.md, partie 2 (installation des outils, aucun reglage modifie)" -Encoding UTF8

function Noter([string]$titre, [scriptblock]$action) {
    Write-Host ""
    Write-Host "== $titre" -ForegroundColor Cyan
    Add-Content -Path $fichier -Value "`r`n===== $titre =====" -Encoding UTF8
    try {
        $texte = (& $action 2>&1 | Out-String -Width 250).Trim()
    } catch {
        $texte = "ERREUR : $($_.Exception.Message)"
    }
    if (-not $texte) { $texte = "(rien)" }
    Write-Host $texte
    Add-Content -Path $fichier -Value $texte -Encoding UTF8
}

function Existe([string]$commande) {
    return [bool](Get-Command $commande -ErrorAction SilentlyContinue)
}

function Empreinte_et_signature([string[]]$chemins) {
    foreach ($chemin in $chemins) {
        if (-not (Test-Path $chemin)) { "introuvable : $chemin"; continue }
        Get-FileHash $chemin | Format-List Path, Algorithm, Hash
        Get-AuthenticodeSignature $chemin | Format-List Status, SignerCertificate
    }
}

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
$enAdmin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

Write-Host ""
Write-Host "Partie 2 : installation de FurMark 2, PresentMon, memtest_vulkan, Cinebench 2026 et Blender Benchmark." -ForegroundColor Yellow
Write-Host "Aucun reglage de la carte n'est modifie. Rien a faire, sauf repondre Oui a Windows pour FurMark" -ForegroundColor Yellow
Write-Host "et accepter la licence de Cinebench a la fin." -ForegroundColor Yellow
Add-Content -Path $fichier -Value "Fenetre administrateur : $(if ($enAdmin) { 'oui (PresentMon risque d etre refuse)' } else { 'non' })" -Encoding UTF8

# ---------- Test 6 : FurMark 2 et PresentMon (winget) ----------
Noter "Test 6a : installation de FurMark 2 et PresentMon (winget)" {
    if (-not (Existe "winget")) {
        "winget introuvable : installe FurMark 2 et PresentMon a la main (TESTS_PC.md, test 6), puis relance ce script."
        return
    }
    winget --version
    winget install -e --id Geeks3D.FurMark.2 --accept-source-agreements --accept-package-agreements
    winget install -e --id Intel.PresentMon.Console --accept-source-agreements --accept-package-agreements
}

$furmark = @(Get-ChildItem "C:\Program Files*" -Recurse -Filter "FurMark*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName)
$presentmon = @(Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet" -Recurse -Filter "PresentMon*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName)

Noter "Test 6b : chemins, empreintes et signatures de FurMark et PresentMon" {
    "FurMark trouve :"
    if ($furmark.Count) { $furmark } else { "(aucun)" }
    "PresentMon trouve :"
    if ($presentmon.Count) { $presentmon } else { "(aucun)" }
    Empreinte_et_signature ($furmark + $presentmon)
}

# ---------- Test 6 : memtest_vulkan ----------
# Recherche du fichier Windows de la v0.5.0 dans la liste officielle des fichiers de la version (API GitHub,
# lue au moment du lancement : aucun nom de fichier n'est suppose). S'il n'y a pas exactement UN fichier
# Windows, on retombe sur le telechargement a la main.
$dossierMemtest = Join-Path $dossierOutils "memtest_vulkan"
New-Item -ItemType Directory -Force -Path $dossierMemtest | Out-Null
if (-not (Get-ChildItem $dossierMemtest -Recurse -Filter "*.exe" -ErrorAction SilentlyContinue)) {
    Noter "Test 6c : telechargement de memtest_vulkan v0.5.0 (liste officielle GitHub)" {
        $ProgressPreference = "SilentlyContinue"
        $version = Invoke-RestMethod "https://api.github.com/repos/GpuZelenograd/memtest_vulkan/releases/tags/v0.5.0"
        $fichiers = @($version.assets | Where-Object { $_.name -match "win" -and $_.name -match "\.(zip|exe)$" })
        "Fichiers de la version : $(($version.assets | Select-Object -ExpandProperty name) -join ', ')"
        if ($fichiers.Count -ne 1) { "Pas exactement un fichier Windows : telechargement a la main."; return }
        $cible = Join-Path $dossierOutils $fichiers[0].name
        Invoke-WebRequest $fichiers[0].browser_download_url -OutFile $cible
        Get-FileHash $cible | Format-List Path, Algorithm, Hash
        if ($cible -match "\.zip$") { Expand-Archive $cible $dossierMemtest -Force } else { Copy-Item $cible $dossierMemtest -Force }
    }
}
if (-not (Get-ChildItem $dossierMemtest -Recurse -Filter "*.exe" -ErrorAction SilentlyContinue)) {
    Write-Host ""
    Write-Host "memtest_vulkan : la page des versions va s'ouvrir dans ton navigateur." -ForegroundColor Yellow
    Write-Host "Telecharge le fichier Windows de la v0.5.0, puis decompresse-le dans :" -ForegroundColor Yellow
    Write-Host "    $dossierMemtest" -ForegroundColor Yellow
    Start-Process "https://github.com/GpuZelenograd/memtest_vulkan/releases"
    Read-Host "Quand c'est fait, appuie sur Entree (ou directement Entree pour sauter memtest_vulkan)"
}

Noter "Test 6d : empreinte et signature de memtest_vulkan" {
    $exes = @(Get-ChildItem $dossierMemtest -Recurse -Filter "*.exe" -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty FullName)
    if (-not $exes.Count) { "aucun .exe dans $dossierMemtest (etape sautee)"; return }
    Empreinte_et_signature $exes
}

# ---------- Test 7 : Cinebench 2026 et Blender Benchmark ----------
$zipCinebench = Join-Path $dossierOutils "Cinebench2026.zip"
$script:cinebenchNouveau = $false
# 3.3.0 : le lanceur 3.1.0 repond "no longer supported" et donne cette adresse (vu sur le PC le 19/12/2026).
# Nom de fichier avec la version, pour ne pas reprendre l'ancien ZIP deja telecharge.
$zipBlender = Join-Path $dossierOutils "blender-cli-3.3.0.zip"

Noter "Test 7a : telechargement de Cinebench 2026 et de Blender Benchmark (ligne de commande)" {
    $ProgressPreference = "SilentlyContinue"   # sinon Invoke-WebRequest est tres lent sous PowerShell 5.1
    if (-not (Test-Path $zipCinebench)) {
        $script:cinebenchNouveau = $true
        Invoke-WebRequest "https://mx-app-blob-prod.maxon.net/mx-package-production/website/windows/maxon/cinebench/Cinebench2026_win_x86_64.zip" -OutFile $zipCinebench
    } else { "deja telecharge : $zipCinebench" }
    if (-not (Test-Path $zipBlender)) {
        Invoke-WebRequest "https://download.blender.org/release/BlenderBenchmark2.0/launcher/benchmark-launcher-cli-3.3.0-windows.zip" -OutFile $zipBlender
    } else { "deja telecharge : $zipBlender" }
    Get-FileHash $zipCinebench, $zipBlender -ErrorAction SilentlyContinue | Format-List Path, Algorithm, Hash
}

$cinebench = Join-Path $dossierOutils "Cinebench2026\Cinebench.exe"
Noter "Test 7b : decompression et signature de Cinebench" {
    if (Test-Path $zipCinebench) { Expand-Archive $zipCinebench (Join-Path $dossierOutils "Cinebench2026") -Force }
    if (Test-Path $zipBlender) { Expand-Archive $zipBlender (Join-Path $dossierOutils "blender-cli") -Force }
    if (Test-Path $cinebench) {
        Get-AuthenticodeSignature $cinebench | Format-List Status, SignerCertificate
    } else {
        "Cinebench.exe introuvable a l'endroit attendu ($cinebench). Contenu du dossier :"
        Get-ChildItem (Join-Path $dossierOutils "Cinebench2026") -Recurse -Filter "*.exe" -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty FullName
    }
}

# Seulement au premier telechargement : en relancant la partie 2, la licence est deja acceptee.
if ($script:cinebenchNouveau -and (Test-Path $cinebench)) {
    Write-Host ""
    Write-Host "Cinebench s'ouvre une fois : si sa licence s'affiche, LIS-la et ACCEPTE-la, puis ferme Cinebench." -ForegroundColor Yellow
    Write-Host "(Deja acceptee lors d'un lancement precedent : ferme-le simplement. Le script attend.)" -ForegroundColor Yellow
    Start-Process $cinebench -Wait
    Add-Content -Path $fichier -Value "`r`nCinebench ouvert une fois a la main pour la licence." -Encoding UTF8
}

Write-Host ""
Write-Host "Termine. Aucun reglage de la carte n'a ete modifie." -ForegroundColor Green
Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
Write-Host "    $fichier" -ForegroundColor Green
notepad $fichier
