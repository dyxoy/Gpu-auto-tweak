# TESTS_PC.md, partie 2 (tests 6 et 7) en une seule fois : installation des outils de test.
# AUCUN reglage de la carte n'est modifie. Les commandes sont celles de TESTS_PC.md, rien d'autre.
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : NON TESTE sur Windows (ecrit sur un serveur sans GPU ; seule la syntaxe est verifiee par la CI
# Windows). A tester sur le PC.
#
# Usage : double-clic sur LANCER_PARTIE2.bat, ou dans PowerShell depuis le dossier du projet :
#     powershell -ExecutionPolicy Bypass -File outils_pc\partie2_installation.ps1
# Le script se relance tout seul en administrateur (Windows demande la permission).
# Resultat : C:\gpu-tuner-tests\resultats_partie2.txt (chemins, empreintes SHA-256, signatures).
# Trois etapes restent a la main, le script dit quand : telecharger memtest_vulkan (page GitHub),
# accepter la licence de Cinebench au premier lancement, et accepter les licences de FurMark et PresentMon
# (en lancant le script, tu acceptes les conditions de ces deux outils, installes par winget).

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

Write-Host ""
Write-Host "Partie 2 : installation de FurMark 2, PresentMon, memtest_vulkan, Cinebench 2026 et Blender Benchmark." -ForegroundColor Yellow
Write-Host "Aucun reglage de la carte n'est modifie. FurMark et PresentMon sont installes par winget :" -ForegroundColor Yellow
Write-Host "en continuant, tu acceptes leurs conditions d'utilisation." -ForegroundColor Yellow
Read-Host "Appuie sur Entree pour continuer (ou ferme la fenetre pour arreter)"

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

# ---------- Test 6 : memtest_vulkan (telechargement a la main) ----------
$dossierMemtest = Join-Path $dossierOutils "memtest_vulkan"
New-Item -ItemType Directory -Force -Path $dossierMemtest | Out-Null
if (-not (Get-ChildItem $dossierMemtest -Recurse -Filter "*.exe" -ErrorAction SilentlyContinue)) {
    Write-Host ""
    Write-Host "memtest_vulkan : la page des versions va s'ouvrir dans ton navigateur." -ForegroundColor Yellow
    Write-Host "Telecharge le fichier Windows de la v0.5.0, puis decompresse-le dans :" -ForegroundColor Yellow
    Write-Host "    $dossierMemtest" -ForegroundColor Yellow
    Start-Process "https://github.com/GpuZelenograd/memtest_vulkan/releases"
    Read-Host "Quand c'est fait, appuie sur Entree (ou directement Entree pour sauter memtest_vulkan)"
}

Noter "Test 6c : empreinte et signature de memtest_vulkan" {
    $exes = @(Get-ChildItem $dossierMemtest -Recurse -Filter "*.exe" -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty FullName)
    if (-not $exes.Count) { "aucun .exe dans $dossierMemtest (etape sautee)"; return }
    Empreinte_et_signature $exes
}

# ---------- Test 7 : Cinebench 2026 et Blender Benchmark ----------
$zipCinebench = Join-Path $dossierOutils "Cinebench2026.zip"
$zipBlender = Join-Path $dossierOutils "blender-cli.zip"

Noter "Test 7a : telechargement de Cinebench 2026 et de Blender Benchmark (ligne de commande)" {
    $ProgressPreference = "SilentlyContinue"   # sinon Invoke-WebRequest est tres lent sous PowerShell 5.1
    if (-not (Test-Path $zipCinebench)) {
        Invoke-WebRequest "https://mx-app-blob-prod.maxon.net/mx-package-production/website/windows/maxon/cinebench/Cinebench2026_win_x86_64.zip" -OutFile $zipCinebench
    } else { "deja telecharge : $zipCinebench" }
    if (-not (Test-Path $zipBlender)) {
        Invoke-WebRequest "https://download.blender.org/release/BlenderBenchmark2.0/launcher/benchmark-launcher-cli-3.1.0-windows.zip" -OutFile $zipBlender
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

if (Test-Path $cinebench) {
    Write-Host ""
    Write-Host "Cinebench va s'ouvrir une fois : LIS et ACCEPTE la licence, puis ferme Cinebench." -ForegroundColor Yellow
    Write-Host "(Le script attend que tu le fermes.)" -ForegroundColor Yellow
    Read-Host "Appuie sur Entree pour ouvrir Cinebench"
    Start-Process $cinebench -Wait
    Add-Content -Path $fichier -Value "`r`nCinebench ouvert une fois a la main pour la licence." -Encoding UTF8
}

Write-Host ""
Write-Host "Termine. Aucun reglage de la carte n'a ete modifie." -ForegroundColor Green
Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
Write-Host "    $fichier" -ForegroundColor Green
notepad $fichier
Read-Host "Appuie sur Entree pour fermer cette fenetre"
