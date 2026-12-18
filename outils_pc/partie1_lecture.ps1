# TESTS_PC.md, partie 1 (tests 1 a 5) en une seule fois : LECTURE SEULE, aucun reglage modifie.
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : NON TESTE sur Windows (ecrit sur un serveur sans GPU ; seule la syntaxe est verifiee par la CI
# Windows). A tester sur le PC.
#
# Usage, dans PowerShell (pas besoin d'administrateur), depuis le dossier du projet :
#     powershell -ExecutionPolicy Bypass -File outils_pc\partie1_lecture.ps1
# Resultat : C:\gpu-tuner-tests\resultats_partie1.txt (aucun numero de serie, aucun nom d'ordinateur).

$ErrorActionPreference = "Continue"
$dossierProjet = Split-Path -Parent $PSScriptRoot
$dossierResultats = "C:\gpu-tuner-tests"
New-Item -ItemType Directory -Force -Path $dossierResultats | Out-Null
$fichier = Join-Path $dossierResultats "resultats_partie1.txt"
Set-Content -Path $fichier -Value "gpu-tuner : TESTS_PC.md, partie 1 (lecture seule)" -Encoding UTF8

function Noter([string]$titre, [scriptblock]$action) {
    Write-Host ""
    Write-Host "== $titre" -ForegroundColor Cyan
    Add-Content -Path $fichier -Value "`r`n===== $titre =====" -Encoding UTF8
    try {
        $texte = (& $action 2>&1 | Out-String -Width 200).Trim()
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

Noter "Test 1 : carte, pilote, Windows" {
    Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion | Format-Table -AutoSize
    (Get-CimInstance Win32_OperatingSystem).Caption
    "Logiciels de reglage ouverts :"
    Get-Process MSIAfterburner, PrecisionX*, GPUTweak* -ErrorAction SilentlyContinue | Select-Object Name
}

Noter "Test 2 : informations NVIDIA (nvidia-smi, lecture)" {
    if (Existe "nvidia-smi") {
        nvidia-smi -q -d CLOCK,POWER,TEMPERATURE,PERFORMANCE
    } else {
        "nvidia-smi introuvable (pilote NVIDIA absent ou pas dans le PATH)"
    }
}

Noter "Test 3 : winget disponible ?" {
    if (Existe "winget") { winget --version } else { "winget introuvable" }
}

Noter "Test 4 : plantages du pilote sur 30 jours (journal d'evenements, lecture)" {
    $filtre = @{ LogName = "System"; ProviderName = "Display", "nvlddmkm", "Microsoft-Windows-WHEA-Logger";
                 StartTime = (Get-Date).AddDays(-30) }
    $evenements = Get-WinEvent -FilterHashtable $filtre -ErrorAction SilentlyContinue |
        Select-Object -First 20 TimeCreated, ProviderName, Id, LevelDisplayName
    if ($evenements) { $evenements | Format-Table -AutoSize } else { "aucun evenement" }
}

Noter "Test 5 : diagnostic NVML et tension (script en lecture seule)" {
    if (-not (Existe "py")) {
        "Python introuvable. Installe-le (winget install -e --id Python.Python.3.12), ferme et rouvre"
        "PowerShell, puis relance ce script."
        return
    }
    py -c "import pynvml" 2>$null
    if ($LASTEXITCODE -ne 0) {
        "Installation de la bibliotheque officielle NVIDIA pour Python (nvidia-ml-py 13.620.70)..."
        py -m pip install --disable-pip-version-check nvidia-ml-py==13.620.70
    }
    Push-Location $dossierProjet
    try {
        py outils_pc\lecture_seule.py
        if (Test-Path "resultats_lecture.json") {
            Copy-Item "resultats_lecture.json" (Join-Path $dossierResultats "05_lecture.json") -Force
        }
    } finally {
        Pop-Location
    }
}

Write-Host ""
Write-Host "Termine. Aucun reglage de la carte n'a ete modifie." -ForegroundColor Green
Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
Write-Host "    $fichier" -ForegroundColor Green
notepad $fichier
