# TEMPORAIRE (retiré avant la fusion) : mémoire et processeur du programme des ventilateurs, démo 23 (Python) contre Rust.
$ErrorActionPreference = "Stop"
$t = "$env:RUNNER_TEMP\mesure"
$courbe = '{"choix": "manuelle", "courbe": [[60, 30], [90, 100]], "au_demarrage": true}'
foreach ($d in "avant", "apres", "carte") { $null = New-Item -ItemType Directory -Force "$t\$d" }
foreach ($d in "avant", "apres") { [IO.File]::WriteAllText("$t\$d\ventilation.json", $courbe) }
# Avant : le programme compilé de la démo 23, avec sa carte simulée.
git fetch -q --depth 1 origin tag v0.1.0-demo23
git worktree add -q "$t\demo23" v0.1.0-demo23
$env:PYTHONPATH = "$t\demo23"
python -c "import gpu_tuner; print(gpu_tuner.__file__); from gpu_tuner.materiel.simulation import creer_scenario as c; x = c('nvidia-rtx50', 1); x.chemin = r'$t\avant\etat_carte.json'; x.temperature = 70; x.sauvegarder()"
Push-Location "$t\demo23"; pyinstaller installateur/gpu-tuner.spec --noconfirm *> "$t\journal.txt"; Pop-Location
Remove-Item Env:PYTHONPATH
Start-Process "$t\demo23\dist\gpu-tuner\gpu-tuner-surveillant.exe" -ArgumentList "--ventilateurs", "conduire", "--dossier", "$t\avant"
# Après : le programme en Rust, avec l'imitation de NVML.
Push-Location ventilateurs; cargo build --release --locked --workspace --features essai --target-dir "$t\cible"; Pop-Location
[IO.File]::WriteAllText("$t\carte\temperature", "70")
[IO.File]::WriteAllText("$t\apres\materiel.json", '{"marque": "nvidia", "index": 0}')
$env:FAUX_NVML = "$t\carte"; $env:GPU_TUNER_NVML_ESSAI = "$t\cible\release\faux_nvml.dll"
Start-Process "$t\cible\release\gpu-tuner-ventilateurs.exe" -ArgumentList "conduire", "--dossier", "$t\apres"
Start-Sleep 20
$noms = "gpu-tuner-surveillant", "gpu-tuner-ventilateurs"
$debut = @{}; foreach ($p in Get-Process $noms) { $debut[$p.Id] = $p.TotalProcessorTime.TotalMilliseconds }
Start-Sleep 60
$lignes = foreach ($p in Get-Process $noms | Sort-Object Name, Id) {
  $prive = (Get-CimInstance Win32_PerfFormattedData_PerfProc_Process -Filter "IDProcess=$($p.Id)").WorkingSetPrivate
  $cpu = $p.TotalProcessorTime.TotalMilliseconds - $debut[$p.Id]
  "{0} {1} : prive {2:N2} Mo, gestionnaire {3:N2} Mo, presente {4:N2} Mo, {5:N0} ms de processeur par minute, {6} fils" -f $p.Name, $p.Id,
    ($p.PrivateMemorySize64 / 1MB), ($prive / 1MB), ($p.WorkingSet64 / 1MB), $cpu, $p.Threads.Count
}
Get-Process $noms | Stop-Process -Force
$lignes | Write-Host
Write-Host "::notice title=Mesure::$($lignes -join '%0A')"
