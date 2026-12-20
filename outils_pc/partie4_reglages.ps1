# TESTS_PC.md, partie 4 (tests 14 a 16) en un clic : les premiers VRAIS reglages, minimes et remis a l'origine.
# (Fichier volontairement sans accents : Windows PowerShell 5.1 lit mal l'UTF-8 sans BOM.)
#
# Statut : passe en entier sur le PC le 20/12/2026 (RTX 5070, SPEC.md 9.5). Depuis : raccourcis numerotes
# (1, 2) et etape 2 lancee sans essai en attente renvoyee vers le raccourci 1 : a tester sur le PC.
#
# Ce que fait gpu-tuner (commande "gpu-tuner-cli.exe essai-reglages", toujours par sa garde de securite) :
#   - test 14 : plafond de frequence ABAISSE a 2000 MHz pendant 30 s de FurMark (la carte tourne alors moins
#     vite qu'a l'origine), puis retour a l'origine ;
#   - test 15 : +15 MHz, relu, 10 s, puis retour a l'origine ;
#   - test 16 : +15 MHz laisse en place, puis redemarrage ; apres le redemarrage, ce script se relance seul
#     (cle RunOnce de Windows, effacee par Windows des qu'elle a servi), verifie que le reglage a disparu,
#     et remet l'origine dans tous les cas. La cle est ecrite dans le registre du compte qui a accepte la
#     demande administrateur : si c'est un autre compte, lance a la main "Tests partie 4 - 2 apres le redemarrage".
# Jamais d'autre valeur ; ni tension, ni puissance, ni VRAM. En cas de doute : redemarrer le PC.
#
# Usage : raccourci "Tests partie 4 - 1 premiers reglages" du menu Demarrer (gpu-tuner installe).
#     powershell -ExecutionPolicy Bypass -File outils_pc\partie4_reglages.ps1 [-Etape 2]
# Resultat : C:\gpu-tuner-tests\resultats_partie4.txt (+ partie4_journal.jsonl, journal de la garde).

param([int]$Etape = 1)

$ErrorActionPreference = "Continue"
$nomRunOnce = "gpu-tuner-partie4"
$cleRunOnce = "HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce"

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Relance en administrateur (Windows va demander la permission)..."
    $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Etape $Etape"
    Start-Process powershell -Verb RunAs -Wait -ArgumentList $arguments
    exit
}

$dossierResultats = "C:\gpu-tuner-tests"
$fichier = Join-Path $dossierResultats "resultats_partie4.txt"
New-Item -ItemType Directory -Force -Path $dossierResultats | Out-Null

# gpu-tuner installe : le script est dans {app}\outils_pc, l'executable dans {app}.
$cli = Join-Path (Split-Path $PSScriptRoot -Parent) "gpu-tuner-cli.exe"
if (-not (Test-Path $cli)) {
    Write-Host "gpu-tuner-cli.exe introuvable a cote de ce script ($cli)." -ForegroundColor Red
    Write-Host "Installe gpu-tuner (fichier gpu-tuner-setup-...exe de la page Releases), puis lance le raccourci" -ForegroundColor Red
    Write-Host "'Tests partie 4 - 1 premiers reglages' du menu Demarrer." -ForegroundColor Red
    Read-Host "Appuie sur Entree pour fermer"
    exit 1
}

function Fin {
    Write-Host ""
    Write-Host "Ouvre ce fichier et colle tout son contenu dans la conversation :" -ForegroundColor Green
    Write-Host "    $fichier" -ForegroundColor Green
    if (Test-Path $fichier) { notepad $fichier }
    Read-Host "Appuie sur Entree pour fermer cette fenetre"
}

# ---------- Etape 2 : apres le redemarrage ----------
if ($Etape -eq 2) {
    Write-Host ""
    Write-Host "Partie 4, apres le redemarrage : le reglage de +15 MHz a-t-il disparu ?" -ForegroundColor Yellow
    Remove-ItemProperty -Path $cleRunOnce -Name $nomRunOnce -ErrorAction SilentlyContinue
    if (-not (Test-Path (Join-Path $dossierResultats "partie4_attente_redemarrage.json"))) {
        Write-Host ""
        Write-Host "Rien a verifier : la premiere partie n'a pas encore ete lancee." -ForegroundColor Red
        Write-Host "Lance d'abord le raccourci 'Tests partie 4 - 1 premiers reglages' du menu Demarrer." -ForegroundColor Red
        Read-Host "Appuie sur Entree pour fermer cette fenetre"
        exit 1
    }
    & $cli essai-reglages --etape 2 --confirme --sortie $dossierResultats
    Write-Host ""
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Termine : la carte est revenue a ses reglages d'origine." -ForegroundColor Green
    } else {
        Write-Host "Termine avec une remarque (voir le fichier). En cas de doute, redemarre le PC." -ForegroundColor Yellow
    }
    Fin
    exit
}

# ---------- Etape 1 : tests 14, 15 et debut du 16 ----------
Write-Host ""
Write-Host "Partie 4 : premiers VRAIS reglages de la carte, minimes, puis retour a l'origine (environ 3 minutes)." -ForegroundColor Yellow
Write-Host "  - test 14 : frequence plafonnee PLUS BAS (2000 MHz) pendant 30 s de FurMark ;" -ForegroundColor Yellow
Write-Host "  - test 15 : +15 MHz pendant 10 s ;" -ForegroundColor Yellow
Write-Host "  - test 16 : +15 MHz laisse en place, puis le PC redemarre (la suite se lance toute seule)." -ForegroundColor Yellow
Write-Host "Ferme tes autres programmes (jeux, navigateur...) et n'utilise pas le PC pendant les tests." -ForegroundColor Yellow

$reglage = @(Get-Process MSIAfterburner, PrecisionX*, GPUTweak* -ErrorAction SilentlyContinue)
$distance = @(Get-Process parsec* -ErrorAction SilentlyContinue)
if ($reglage.Count) {
    Write-Host ""
    Write-Host "ATTENTION : un logiciel de reglage est ouvert : $(($reglage | Select-Object -ExpandProperty Name) -join ', ')" -ForegroundColor Red
    Write-Host "Remets-le a zero (Reset) et ferme-le : deux logiciels qui reglent la carte en meme temps se genent." -ForegroundColor Red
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

# FurMark (installe par la partie 2) : la charge du test 14. Sans lui, le plafond est ecrit puis retire,
# sans verification en charge.
$furmarks = @(Get-ChildItem "C:\Program Files*" -Recurse -Filter "FurMark*.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName)
$furmark = @($furmarks | Where-Object { (Split-Path $_ -Leaf) -ieq "FurMark.exe" }) | Select-Object -First 1
$argumentsCli = @("essai-reglages", "--etape", "1", "--confirme", "--sortie", $dossierResultats)
if ($furmark) { $argumentsCli += @("--furmark", $furmark) } else { Write-Host "FurMark introuvable : test 14 sans charge." -ForegroundColor Yellow }

& $cli @argumentsCli
$codeEtape1 = $LASTEXITCODE

$attente = Join-Path $dossierResultats "partie4_attente_redemarrage.json"
if (($codeEtape1 -eq 0) -and (Test-Path $attente)) {
    # La suite (etape 2) se lancera toute seule a la prochaine ouverture de session.
    $commande = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Etape 2"
    New-ItemProperty -Path $cleRunOnce -Name $nomRunOnce -Value $commande -PropertyType String -Force | Out-Null
    Add-Content -Path $fichier -Value "`r`nSuite programmee apres le redemarrage (cle RunOnce : $nomRunOnce)." -Encoding UTF8
    Write-Host ""
    Write-Host "Le reglage de +15 MHz est en place (sans danger). Le PC doit redemarrer pour le test 16." -ForegroundColor Yellow
    Write-Host "Apres le redemarrage, la suite se lance toute seule (reponds Oui a Windows)." -ForegroundColor Yellow
    $reponse = Read-Host "Appuie sur Entree pour redemarrer MAINTENANT (ou tape N puis Entree pour redemarrer plus tard)"
    if ($reponse -notmatch "^[nN]") {
        # Sans -Force : Windows laisse les programmes ouverts proposer d'enregistrer.
        Restart-Computer
        exit
    }
    Write-Host "D'accord : redemarre quand tu veux, la suite se lancera a ce moment-la." -ForegroundColor Yellow
    Read-Host "Appuie sur Entree pour fermer cette fenetre"
    exit
}

Write-Host ""
Write-Host "Les tests se sont arretes avant le redemarrage (voir le fichier). La carte est a ses reglages d'origine" -ForegroundColor Yellow
Write-Host "(sinon, redemarre le PC)." -ForegroundColor Yellow
Fin
