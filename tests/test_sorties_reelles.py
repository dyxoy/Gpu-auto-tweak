"""Vraies sorties des outils relevées sur le PC (RTX 5070, 19/12/2026) : ce qu'on en sait déjà.

Ces contrôles fixent les formats réels avant l'écriture des adaptateurs (étape B3 de SPEC.md).
"""

import csv
import json
import re
import statistics
from pathlib import Path

from gpu_tuner.installation.manifeste import charger

RACINE = Path(__file__).resolve().parent.parent
SORTIES = RACINE / "tests" / "fixtures" / "pc_rtx5070"


def lire(nom: str) -> str:
    return (SORTIES / nom).read_text(encoding="utf-8")


def options_furmark_utilisees() -> set[str]:
    """Options passées à FurMark dans TESTS_PC.md et dans le script de la partie 3."""
    textes = [(RACINE / "TESTS_PC.md").read_text(encoding="utf-8"),
              (RACINE / "outils_pc" / "partie3_outils.ps1").read_text(encoding="ascii")]
    options = set()
    for texte in textes:
        for ligne in texte.splitlines():
            if re.search(r'CHEMIN_FURMARK"|& \$furmark\b', ligne):
                options |= set(re.findall(r"(?<![\w-])--[a-z][\w-]*", ligne))
    return options


def test_options_furmark_toutes_dans_la_vraie_aide():
    aide = set(re.findall(r"(?m)^(--[a-z][\w-]*)", lire("furmark_aide.txt")))
    utilisees = options_furmark_utilisees()
    assert {"--demo", "--max-time", "--log-gpu-data", "--log-gpu-data-filename"} <= utilisees
    assert utilisees <= aide, sorted(utilisees - aide)


def test_furmark_options_utiles_pour_b3_existent():
    aide = lire("furmark_aide.txt")
    for option in ["--benchmark", "--artifact-scanner", "--gpu-index", "--log-gpu-index", "--export-dir",
                   "--no-score-box", "--disable-traces", "--furmark-vram-test-gb"]:
        assert re.search(rf"(?m)^{re.escape(option)}\b", aide), option


def test_furmark_fichier_de_score_s_allonge_a_chaque_passage():
    # Une ligne de plus à chaque passage (partie 3, puis partie 3 relancée) : l'adaptateur lit la dernière.
    lignes = list(csv.DictReader(lire("furmark_scores_maxtime.csv").splitlines()))
    assert len(lignes) == 2
    assert all(ligne["demo"] == "furmark-vk" and ligne["renderer"] == "NVIDIA GeForce RTX 5070" for ligne in lignes)
    resume = [(int(ligne["avg_fps"]), int(ligne["max_gpu_temp"]), int(ligne["max_time"])) for ligne in lignes]
    assert resume == [(425, 73, 60), (423, 74, 60)]
    # Deux passages aux réglages d'origine : moins de 1 % d'écart (plancher de T, SPEC §10.1).
    assert abs(resume[0][0] - resume[1][0]) / resume[0][0] < 0.01


def test_furmark_journal_des_capteurs_melange_les_cartes():
    lecteur = csv.reader(lire("furmark_gpu_debut.csv").splitlines(), skipinitialspace=True)
    entete, *lignes = list(lecteur)
    assert entete[0] == "gpu_name" and "vram_temp" in entete and "gpu_power" in entete
    par_carte = {ligne[0]: dict(zip(entete, ligne, strict=True)) for ligne in lignes}
    assert set(par_carte) == {"NVIDIA GeForce RTX 5070", "AMD Radeon(TM) Graphics", "Parsec Virtual Display Adapter"}
    rtx = par_carte["NVIDIA GeForce RTX 5070"]
    assert rtx["vram_temp"] == "46"  # lisible par FurMark, pas par NVML sur cette carte
    assert rtx["vram_clock"] == "28003"  # le double des 14001 MHz de NVML
    assert rtx["gpu_hotspot"] == "-1"  # -1 = non lisible


def test_furmark_journal_dans_notre_dossier_en_charge():
    # Écrit par --log-gpu-data-filename (partie 3 relancée) ; le script n'a gardé que les lignes de la RTX.
    lecteur = csv.reader(lire("furmark_gpu_charge.csv").splitlines(), skipinitialspace=True)
    entete, *lignes = list(lecteur)
    releves = [dict(zip(entete, ligne, strict=True)) for ligne in lignes]
    assert {r["gpu_name"] for r in releves} == {"NVIDIA GeForce RTX 5070"}
    en_charge = [r for r in releves if r["gpu_usage"] == "99"]
    assert len(en_charge) == 5
    # Puissance collée à 250 W = la limite de la carte : sous FurMark, la RTX 5070 est bridée par la puissance.
    assert {int(r["gpu_power"]) for r in en_charge[1:]} == {250}
    assert max(int(r["vram_temp"]) for r in releves) == 60
    assert max(int(r["gpu_temp"]) for r in releves) == 74
    assert {r["gpu_hotspot"] for r in releves} == {"-1"}  # point chaud illisible, même pour FurMark
    assert float(releves[-1]["time"]) < 60


def test_furmark_resume_console():
    texte = lire("furmark_stats.txt")
    assert re.search(r"FPS \(min/avg/max\)\s*:\s*416 / 426 / 435", texte)
    assert re.search(r"\.max temperature: 73\D", texte)


def test_cinebench_score_lu_par_la_regex_prevue():
    # Regex de docs/recherche/FAISABILITE.md (code de LTT Labs), confirmée sur la vraie sortie.
    scores = re.findall(r"(?m)^CB (\d+\.\d+) \(.+\)$", lire("cinebench_gpu.txt"))
    assert scores == ["77803.40"]
    assert "Rendering (GPU)" in lire("cinebench_gpu.txt")


def test_cinebench_variation_normale_sur_3_essais():
    scores = [float(s) for s in re.findall(r"(?m)^CB (\d+\.\d+) \(.+\)$", lire("cinebench_3_essais.txt"))]
    assert scores == [77110.60, 77634.04, 77000.27]
    coefficient = statistics.stdev(scores) / statistics.mean(scores)
    assert 0.004 < coefficient < 0.005
    # T = max(1 %, 2 × coefficient de variation) (SPEC §10.1) : ici le plancher de 1 % s'applique.
    assert max(0.01, 2 * coefficient) == 0.01


def test_blender_liste_des_versions_et_choix_automatique():
    texte = lire("blender_liste.txt")
    lignes = [ligne.split("\t") for ligne in texte.splitlines()]
    assert all(len(ligne) == 2 and ligne[1].isdigit() for ligne in lignes)  # « version<tab>taille en octets »
    # Même choix que le script de la partie 3 : la plus récente des versions reconnues.
    versions = re.findall(r"\b\d+\.\d+\.\d+\b", texte)
    assert max(versions, key=lambda v: tuple(map(int, v.split(".")))) == "5.3.0"


def test_blender_resultat_json():
    (resultat,) = json.loads(lire("blender_benchmark.json"))
    assert resultat["scene"]["label"] == "classroom"
    assert resultat["blender_version"]["version"] == "5.3.0"
    assert resultat["benchmark_launcher"]["label"] == "3.3.0"  # le lanceur de outils.toml
    assert resultat["device_info"]["device_type"] == "OPTIX"
    assert [a["name"] for a in resultat["device_info"]["compute_devices"]] == ["NVIDIA GeForce RTX 5070"]
    stats = resultat["stats"]
    assert round(stats["samples_per_minute"], 2) == 1833.09  # le score
    assert stats["time_limit"] == 30 and stats["total_render_time"] < 40


def test_blender_lanceur_perime_reconnu_et_remplace():
    texte = lire("blender_lanceur_perime.txt")
    assert "no longer supported" in texte  # chaîne cherchée par le script de la partie 3
    adresse = re.search(r"https://\S+\.zip", texte).group(0)
    blender = next(o for o in charger() if o.id == "blender_benchmark")
    assert blender.source == f"url:{adresse}" and blender.version == "3.3.0"
    # Relevée sur le PC (partie 2 relancée) : l'ancienne empreinte, celle de la 3.1.0, ne doit pas rester.
    assert blender.sha256 == "3F00BB68915800F14DDAD6877083544AA25C56AAC252B77B161BF7962EE67DDE"


def test_presentmon_releve_sur_le_pc():
    presentmon = next(o for o in charger() if o.id == "presentmon")
    # Fichier installé identique au fichier téléchargé (même empreinte), signé par Intel (signature valide).
    assert presentmon.sha256 == "809C339627136CB618B1C702A330045614D90BED42A9A4C74F0D817D8142845A"
    assert presentmon.signataire == "Intel Corporation"


def test_presentmon_fichier_csv():
    # Partie 3 relancée : 11371 lignes en 30 s (en-tête compris), soit environ 380 images/s, chargement compris.
    lignes = list(csv.DictReader(lire("presentmon_debut.csv").splitlines()))
    assert len(lignes) == 3
    # Nom du processus = nom du fichier de FurMark trouvé par le script (--process_name).
    assert {ligne["Application"] for ligne in lignes} == {"furmark.exe"}
    temps = [float(ligne["TimeInMs"]) for ligne in lignes]
    assert temps == sorted(temps)
    ecarts = [float(ligne["MsBetweenPresents"]) for ligne in lignes]  # durée de chaque image, en ms
    assert all(0 < e < 50 for e in ecarts)
    assert "NA" in {ligne["MsBetweenDisplayChange"] for ligne in lignes}  # valeurs manquantes écrites « NA »


def test_memtest_vulkan_reussite_sans_erreur():
    texte = lire("memtest_vulkan_fin.txt")
    assert "Standard 5-minute test PASSed" in texte and "Error found" not in texte
    iterations = [int(n) for n in re.findall(r"(?m)^\s*(\d+) iteration\. Passed", texte)]
    assert iterations == sorted(iterations) and len(iterations) == 12
