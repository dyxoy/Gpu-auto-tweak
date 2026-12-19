# TESTS_PC.md, partie 3 (tests 8 a 11) en une seule fois : les outils aux reglages d'origine.
# La carte travaille fort, mais AUCUN reglage n'est modifie. Les commandes sont celles de TESTS_PC.md.
# Les tests 12 (Final Fantasy XIV) et 13 (Black Myth: Wukong) restent a la main (licences, Steam).
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : passe en entier sur le PC de l'utilisateur le 19/12/2026 (RTX 5070, deuxieme passage). Depuis :
# Blender ne telecharge plus que la scene classroom et ses barres de progression vont dans un fichier a part
# : ces deux changements sont a tester sur le PC.
#
# A faire avant : la partie 2 (LANCER_PARTIE2.bat), qui installe les outils.
# Usage : double-clic sur LANCER_PARTIE3.bat, ou dans PowerShell depuis le dossier du projet :
#     powershell -ExecutionPolicy Bypass -File outils_pc\partie3_outils.ps1
# Le script se relance tout seul en administrateur (PresentMon en a besoin).
# Resultat : C:\gpu-tuner-tests\resultats_partie3.txt, plus les fichiers bruts 13_*, 14_*, 15_* a cote.
# Duree : environ 30 minutes, telechargements de Blender compris. Ne pas utiliser le PC pendant ce temps.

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
$fichier = Join-Path $dossierResultats "resultats_partie3.txt"
Set-Content -Path $fichier -Value "gpu-tuner : TESTS_PC.md, partie 3 (outils aux reglages d'origine, aucun reglage modifie)" -Encoding UTF8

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

function Choisir([string]$quoi, [string[]]$chemins, [string]$nomPrefere) {
    # Un seul chemin : on le prend. Sinon celui qui porte exactement le nom attendu. Sinon on demande.
    if ($chemins.Count -eq 0) { return $null }
    if ($chemins.Count -eq 1) { return $chemins[0] }
    $exact = @($chemins | Where-Object { (Split-Path $_ -Leaf) -ieq $nomPrefere })
    if ($exact.Count -eq 1) { return $exact[0] }
    Write-Host ""
    Write-Host "Plusieurs fichiers possibles pour $quoi :" -ForegroundColor Yellow
    for ($i = 0; $i -lt $chemins.Count; $i++) { Write-Host "  $($i + 1). $($chemins[$i])" }
    $reponse = Read-Host "Numero a utiliser"
    $numero = 0
    if ([int]::TryParse($reponse, [ref]$numero) -and $numero -ge 1 -and $numero -le $chemins.Count) {
        return $chemins[$numero - 1]
    }
    return $null
}

Write-Host ""
Write-Host "Partie 3 : FurMark 2 + PresentMon, Cinebench 2026 (3 fois), Blender Benchmark, memtest_vulkan." -ForegroundColor Yellow
Write-Host "La carte va travailler fort pendant environ 30 minutes, a ses reglages d'origine." -ForegroundColor Yellow
Write-Host "Ferme tes autres programmes (jeux, navigateur...) et n'utilise pas le PC pendant les tests." -ForegroundColor Yellow

$reglage = @(Get-Process MSIAfterburner, PrecisionX*, GPUTweak* -ErrorAction SilentlyContinue)
if ($reglage.Count) {
    Write-Host ""
    Write-Host "ATTENTION : un logiciel de reglage est ouvert : $(($reglage | Select-Object -ExpandProperty Name) -join ', ')" -ForegroundColor Red
    Write-Host "Ces tests doivent tourner aux reglages d'ORIGINE : remets-le a zero (Reset) et ferme-le." -ForegroundColor Red
}
$distance = @(Get-Process parsec* -ErrorAction SilentlyContinue)
if ($distance.Count) {
    Write-Host ""
    Write-Host "ATTENTION : Parsec est ouvert ($(($distance | Select-Object -ExpandProperty Name -Unique) -join ', '))." -ForegroundColor Red
    Write-Host "Tes 3 plantages du pilote ont eu lieu pendant Parsec : quitte-le completement si tu peux," -ForegroundColor Red
    Write-Host "et ne lance pas ces tests a distance, sinon un plantage ne dirait rien sur la carte." -ForegroundColor Red
}
if ($reglage.Count -or $distance.Count) {
    Read-Host "Appuie sur Entree une fois ferme(s) (ou ferme cette fenetre pour arreter)"
} else {
    Write-Host "Debut dans 10 secondes (ferme cette fenetre pour arreter)..." -ForegroundColor Yellow
    Start-Sleep -Seconds 10
}
Add-Content -Path $fichier -Value "Parsec ouvert au depart : $(if ($distance.Count) { 'oui' } else { 'non' })" -Encoding UTF8
Add-Content -Path $fichier -Value "`r`nLogiciels de reglage ouverts au depart : $(if ($reglage.Count) { ($reglage | Select-Object -ExpandProperty Name) -join ', ' } else { 'aucun' })" -Encoding UTF8

$furmark = Choisir "FurMark" @(Get-ChildItem "C:\Program Files*" -Recurse -Filter "FurMark*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName) "FurMark.exe"
# PresentMon : le 19/12/2026, la recherche dans le seul dossier WinGet ne l'a pas trouve. On cherche aussi
# les commandes connues de Windows (PATH, raccourcis de winget) et les dossiers Program Files d'Intel.
$candidatsPresentmon = @()
$candidatsPresentmon += @(Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet" -Recurse -Filter "PresentMon*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName)
$candidatsPresentmon += @(Get-Command "PresentMon*" -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty Source)
$candidatsPresentmon += @(Get-ChildItem "C:\Program Files*\Intel" -Recurse -Filter "PresentMon*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName)
$presentmon = Choisir "PresentMon" @($candidatsPresentmon | Where-Object { $_ } | Sort-Object -Unique) ""

# ---------- Test 8 : FurMark 2 et PresentMon ----------
Noter "Test 8a : aide de FurMark (--help)" {
    if (-not $furmark) { "FurMark introuvable : fais d'abord la partie 2."; return }
    "FurMark utilise : $furmark"
    $aide = Join-Path $dossierResultats "13_furmark_help.txt"
    & $furmark --help > $aide
    Get-Content $aide
}

Noter "Test 8b : FurMark 60 s (1280x720) avec PresentMon 30 s" {
    if (-not $furmark) { "FurMark introuvable : etape sautee."; return }
    $debut = Get-Date
    $csvPresentmon = Join-Path $dossierResultats "13_presentmon.csv"
    $pm = $null
    if ($presentmon) {
        "PresentMon utilise : $presentmon"
        $pm = Start-Process -FilePath $presentmon -PassThru -WindowStyle Minimized -ArgumentList @(
            "--process_name", (Split-Path $furmark -Leaf), "--output_file", $csvPresentmon,
            "--timed", "30", "--terminate_after_timed", "--stop_existing_session")
        Start-Sleep -Seconds 2
    } else {
        "PresentMon introuvable : FurMark tourne seul. Dis-le a Claude avec la sortie de : winget list PresentMon"
    }
    Write-Host "FurMark tourne 60 secondes et doit se fermer seul..." -ForegroundColor Yellow
    # Journal des capteurs ecrit directement dans le dossier des resultats (option vue dans --help le 19/12/2026 ;
    # sans elle, FurMark ecrit dans son dossier de Program Files, interdit sans droits administrateur).
    $csvGpu = Join-Path $dossierResultats "13_furmark_gpu.csv"
    & $furmark --demo furmark-vk --width 1280 --height 720 --max-time 60 --log-gpu-data --log-gpu-data-filename $csvGpu
    "Code de sortie de FurMark : $LASTEXITCODE"
    if (Test-Path $csvGpu) {
        $lignesGpu = @(Get-Content $csvGpu)
        "13_furmark_gpu.csv : $($lignesGpu.Count) lignes. En-tete et lignes de la carte NVIDIA/AMD dediee (debut et fin) :"
        $lignesGpu[0]
        $carte = @($lignesGpu | Where-Object { $_ -match "GeForce|Radeon RX" })
        $carte | Select-Object -First 3
        "..."
        $carte | Select-Object -Last 3
    } else {
        "13_furmark_gpu.csv absent : l'option --log-gpu-data-filename n'a pas ete prise en compte."
    }
    if ($pm) {
        $pm | Wait-Process -Timeout 60 -ErrorAction SilentlyContinue
        if (-not $pm.HasExited) { "PresentMon ne s'est pas arrete seul apres 30 s : arrete par le script."; Stop-Process -Id $pm.Id }
        if (Test-Path $csvPresentmon) {
            $lignes = @(Get-Content $csvPresentmon)
            "13_presentmon.csv : $($lignes.Count) lignes. Debut :"
            $lignes | Select-Object -First 4
        } else {
            "13_presentmon.csv absent. Regarde dans le Gestionnaire des taches le vrai nom du processus FurMark."
        }
    }
    $exports = @(Get-ChildItem (Split-Path $furmark -Parent) -Recurse -Filter "*.csv" -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -ge $debut })
    if ($exports.Count) {
        foreach ($csv in $exports) {
            "CSV de FurMark : $($csv.FullName)"
            Copy-Item $csv.FullName (Join-Path $dossierResultats ("13_furmark_" + $csv.Name)) -Force
            Get-Content $csv.FullName | Select-Object -First 4
        }
    } else {
        "Aucun CSV recent dans le dossier de FurMark : cherche un dossier exports de FurMark et note ou il est."
    }
}

# ---------- Test 9 : Cinebench 2026, test GPU, 3 fois ----------
Noter "Test 9 : Cinebench 2026 en ligne de commande (test GPU, 3 fois)" {
    $dossierCinebench = Join-Path $dossierOutils "Cinebench2026"
    if (-not (Test-Path (Join-Path $dossierCinebench "Cinebench.exe"))) { "Cinebench introuvable : fais d'abord la partie 2."; return }
    $sortie = Join-Path $dossierResultats "14_cinebench.txt"
    Set-Content -Path $sortie -Value "" -Encoding UTF8
    Push-Location $dossierCinebench
    try {
        for ($essai = 1; $essai -le 3; $essai++) {
            Write-Host "Cinebench, essai $essai sur 3..." -ForegroundColor Yellow
            Add-Content -Path $sortie -Value "----- essai $essai -----" -Encoding UTF8
            # Le 19/12/2026, Tee-Object -Append (UTF-16 sous PowerShell 5.1) dans un fichier UTF-8 a donne
            # "C B   7 7 8 0 3 . 4 0" : on garde la sortie en memoire, on retire les caracteres nuls, puis on
            # l'ajoute en UTF-8.
            $texte = (.\Cinebench.exe g_CinebenchGpuTest=true g_CinebenchMinimumTestDuration=1 2>&1 | Out-String) -replace "`0", ""
            Add-Content -Path $sortie -Value $texte -Encoding UTF8
        }
    } finally {
        Pop-Location
    }
    "Lignes de score (attendu : CB 12345.67 (0.00), une par essai) :"
    $scores = @(Select-String -Path $sortie -Pattern "^\s*CB\s+\d")
    if ($scores.Count) { $scores | ForEach-Object { $_.Line.Trim() } } else { "(aucune) Fin de la sortie :"; Get-Content $sortie -Tail 15 }
}

# ---------- Test 10 : Blender Benchmark ----------
Noter "Test 10 : Blender Benchmark en ligne de commande" {
    $dossierBlender = Join-Path $dossierOutils "blender-cli"
    $blender = Join-Path $dossierBlender "benchmark-launcher-cli.exe"
    if (-not (Test-Path $blender)) { "benchmark-launcher-cli.exe introuvable : fais d'abord la partie 2."; return }
    Push-Location $dossierBlender
    try {
        .\benchmark-launcher-cli.exe --help > (Join-Path $dossierResultats "15_blender_help.txt")
        "--- blender list ---"
        $liste = (.\benchmark-launcher-cli.exe blender list 2>&1 | Out-String)
        $liste
        # Vu le 19/12/2026 avec la 3.1.0 : "ERROR: The current launcher version is no longer supported."
        if ($liste -match "no longer supported") {
            "Lanceur Blender perime : relance la partie 2, qui telecharge la version indiquee ci-dessus."
            return
        }
        $versions = @([regex]::Matches($liste, "\b\d+\.\d+\.\d+\b") | ForEach-Object { $_.Value } | Sort-Object -Unique { [version]$_ })
        $proposee = if ($versions.Count) { $versions[-1] } else { "" }
        # La plus recente de la liste, sans rien demander ; on ne demande que si aucune n'est reconnue.
        $version = if ($proposee) { $proposee } else { (Read-Host "Version de Blender a utiliser (vue ci-dessus)").Trim() }
        if (-not $version) { "Aucune version choisie : etape sautee."; return }
        "Version choisie : $version"
        # Le 19/12/2026, les barres de progression (ecrites sur la sortie d'erreur) ont rempli le fichier des
        # resultats, avec des faux messages d'erreur de PowerShell : elles vont maintenant dans un fichier a part.
        $progression = Join-Path $dossierResultats "15_blender_progression.txt"
        Set-Content -Path $progression -Value "" -Encoding UTF8
        # Seule la scene classroom sert (benchmark ci-dessous et SPEC) : les deux autres faisaient 430 Mo de plus.
        Write-Host "Telechargement de Blender $version (environ 400 Mo) et de la scene classroom..." -ForegroundColor Yellow
        .\benchmark-launcher-cli.exe blender download $version 2>> $progression
        "Telechargement de Blender : code de sortie $LASTEXITCODE"
        .\benchmark-launcher-cli.exe scenes download --blender-version $version classroom 2>> $progression
        "Telechargement de la scene classroom : code de sortie $LASTEXITCODE"
        "--- devices ---"
        $appareils = (.\benchmark-launcher-cli.exe devices -b $version | Out-String)
        $appareils
        $type = if ($appareils -match "OPTIX") { "OPTIX" } elseif ($appareils -match "CUDA") { "CUDA" } else { "" }
        if (-not $type) { "Ni OPTIX ni CUDA dans la liste : benchmark saute."; return }
        Write-Host "Benchmark classroom avec $type..." -ForegroundColor Yellow
        $json = Join-Path $dossierResultats "15_blender.json"
        .\benchmark-launcher-cli.exe benchmark classroom -b $version --device-type $type --json > $json 2>> $progression
        "Benchmark : code de sortie $LASTEXITCODE"
        "15_blender.json contient samples_per_minute : $([bool](Select-String -Path $json -Pattern 'samples_per_minute' -Quiet))"
        Get-Content $json
    } finally {
        Pop-Location
    }
}

# ---------- Test 11 : memtest_vulkan sans clavier ----------
Noter "Test 11 : memtest_vulkan sans clavier (environ 7 minutes)" {
    $exe = Choisir "memtest_vulkan" @(Get-ChildItem (Join-Path $dossierOutils "memtest_vulkan") -Recurse -Filter "memtest_vulkan*.exe" -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty FullName) "memtest_vulkan.exe"
    if (-not $exe) { "memtest_vulkan introuvable dans C:\Outils\memtest_vulkan : fais d'abord la partie 2."; return }
    "memtest_vulkan utilise : $exe"
    Push-Location (Split-Path $exe -Parent)
    try {
        Write-Host "memtest_vulkan tourne 400 secondes..." -ForegroundColor Yellow
        $p = Start-Process $exe -ArgumentList '1' -PassThru
        Start-Sleep -Seconds 400
        Stop-Process -Id $p.Id -ErrorAction SilentlyContinue
        if (Test-Path ".\memtest_vulkan.log") {
            Get-Content .\memtest_vulkan.log -Tail 15
            "Contient 'PASSed' : $([bool](Select-String -Path .\memtest_vulkan.log -Pattern 'PASSed' -Quiet))"
            "Contient 'Error found' : $([bool](Select-String -Path .\memtest_vulkan.log -Pattern 'Error found' -Quiet))"
        } else {
            "memtest_vulkan.log absent. Fichiers .log du dossier :"
            Get-ChildItem -Filter "*.log" | Select-Object -ExpandProperty FullName
        }
    } finally {
        Pop-Location
    }
}

Add-Content -Path $fichier -Value "`r`nTests 12 (Final Fantasy XIV) et 13 (Black Myth: Wukong) : a faire a la main, voir TESTS_PC.md." -Encoding UTF8
Write-Host ""
Write-Host "Termine. Aucun reglage de la carte n'a ete modifie." -ForegroundColor Green
Write-Host "Tests 12 et 13 (jeux) : a faire a la main, voir TESTS_PC.md." -ForegroundColor Green
Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
Write-Host "    $fichier" -ForegroundColor Green
notepad $fichier
Read-Host "Appuie sur Entree pour fermer cette fenetre"
