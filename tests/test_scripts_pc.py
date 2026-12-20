"""Scripts à lancer sur le PC (Windows) : contrôles faisables sans Windows.

Leur exécution réelle reste à tester sur le PC ; la CI Windows vérifie la syntaxe des .ps1.
"""

import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
LANCEURS = sorted(RACINE.glob("LANCER_*.bat"))
SCRIPTS_PS1 = sorted((RACINE / "outils_pc").glob("*.ps1"))
PARTIES_2_3 = [RACINE / "outils_pc" / "partie2_installation.ps1", RACINE / "outils_pc" / "partie3_outils.ps1"]
TESTS_PC = (RACINE / "TESTS_PC.md").read_text(encoding="utf-8")


def test_les_lanceurs_attendus_existent():
    noms = {p.name for p in LANCEURS}
    assert {"LANCER_TESTS.bat", "LANCER_PARTIE2.bat", "LANCER_PARTIE3.bat"} <= noms


@pytest.mark.parametrize("lanceur", LANCEURS, ids=lambda p: p.name)
def test_lanceur_ascii_et_crlf(lanceur):
    octets = lanceur.read_bytes()
    assert octets.isascii(), "cmd.exe lit le .bat dans la page de code OEM : pas d'accents"
    assert b"\n" in octets
    assert octets.count(b"\n") == octets.count(b"\r\n"), "fins de ligne Windows (CRLF) partout"


@pytest.mark.parametrize("lanceur", LANCEURS, ids=lambda p: p.name)
def test_lanceur_appelle_un_script_existant(lanceur):
    texte = lanceur.read_text(encoding="ascii")
    scripts = re.findall(r"-File \"%~dp0([^\"]+)\"", texte)
    assert scripts, "le .bat doit lancer un script PowerShell avec un chemin relatif au .bat"
    for script in scripts:
        assert (RACINE / script.replace("\\", "/")).is_file(), script
        assert script.replace("\\", "/") in texte.replace("\\", "/").split("if exist", 1)[1], \
            "le .bat vérifie que ce script est là (ZIP décompressé)"


@pytest.mark.parametrize("lanceur", LANCEURS, ids=lambda p: p.name)
def test_lanceur_etiquettes_definies(lanceur):
    texte = lanceur.read_text(encoding="ascii")
    cibles = set(re.findall(r"(?im)^\s*(?:if .*?)?goto (\w+)", texte))
    etiquettes = set(re.findall(r"(?m)^:(\w+)", texte))
    assert cibles and cibles <= etiquettes


def test_bat_sans_conversion_de_fins_de_ligne():
    attributs = (RACINE / ".gitattributes").read_text(encoding="utf-8")
    assert re.search(r"(?m)^\*\.bat\s+-text\s*$", attributs)


@pytest.mark.parametrize("script", SCRIPTS_PS1, ids=lambda p: p.name)
def test_ps1_en_ascii(script):
    # Windows PowerShell 5.1 lit un .ps1 UTF-8 sans BOM comme de l'ANSI : les accents seraient abîmés.
    assert script.read_bytes().isascii()


@pytest.mark.parametrize("script", PARTIES_2_3, ids=lambda p: p.name)
def test_parties_2_3_options_toutes_dans_tests_pc(script):
    """Ne rien inventer : chaque option d'outil du script figure déjà dans TESTS_PC.md."""
    texte = script.read_text(encoding="ascii")
    code = "\n".join(ligne for ligne in texte.splitlines() if not ligne.lstrip().startswith("#"))
    options = set(re.findall(r"(?<![\w-])--[a-z][\w-]*", code))
    assert options
    absentes = sorted(o for o in options if o not in TESTS_PC)
    assert not absentes, f"options absentes de TESTS_PC.md : {absentes}"


@pytest.mark.parametrize("script", PARTIES_2_3, ids=lambda p: p.name)
def test_parties_2_3_ne_reglent_rien(script):
    texte = script.read_text(encoding="ascii").lower()
    code = "\n".join(ligne for ligne in texte.splitlines() if not ligne.lstrip().startswith("#"))
    # Aucun outil ou appel de réglage, aucun envoi de score en ligne.
    for interdit in ["nvidia-smi", "pynvml", "nvml", "nvapi", "adlx", "essai_nvml", "--submit", "set-itemproperty"]:
        assert interdit not in code, interdit
    # Les logiciels de réglage ne sont que détectés (Get-Process), jamais lancés.
    assert "start-process" not in "".join(ligne for ligne in code.splitlines() if "afterburner" in ligne)
    assert "aucun reglage" in texte
    assert "a tester sur le pc" in texte


def test_parties_2_3_dans_l_installateur():
    # Sous Windows, git extrait le .iss en CRLF : on ramène tout en LF avant les recherches ligne à ligne.
    texte = (RACINE / "installateur" / "gpu-tuner.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    for script in PARTIES_2_3:
        assert f'Source: "..\\outils_pc\\{script.name}"; DestDir: "{{app}}\\outils_pc"' in texte
        assert re.search(r'(?m)^Name: "\{group\}\\Tests avancés\\Tests partie \d[^"]*"; Filename: "powershell\.exe"; '
                         r'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""\{app\}\\outils_pc\\'
                         + re.escape(script.name) + '"""$', texte), script.name


PARTIE4 = RACINE / "outils_pc" / "partie4_reglages.ps1"


def test_partie4_ne_regle_que_par_gpu_tuner():
    texte = PARTIE4.read_text(encoding="ascii")
    code = "\n".join(ligne for ligne in texte.lower().splitlines() if not ligne.lstrip().startswith("#"))
    # Aucune écriture directe : tout passe par « gpu-tuner-cli.exe essai-reglages » et sa garde de sécurité.
    for interdit in ["nvidia-smi", "pynvml", "nvml", "nvapi", "adlx", "essai_nvml", "set-itemproperty"]:
        assert interdit not in code, interdit
    assert code.count("essai-reglages") == 2  # étapes 1 et 2
    assert '"--confirme"' in code and "--etape 2 --confirme" in code
    assert "a tester sur le pc" in texte.lower()
    # La suite après redémarrage : clé RunOnce écrite à l'étape 1, retirée au début de l'étape 2.
    assert "new-itemproperty -path $clerunonce" in code and "remove-itemproperty -path $clerunonce" in code
    # Pas de redémarrage forcé : les programmes ouverts peuvent encore enregistrer.
    assert "restart-computer" in code and "restart-computer -force" not in code


def test_partie4_dans_l_installateur():
    texte = (RACINE / "installateur" / "gpu-tuner.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    assert 'Source: "..\\outils_pc\\partie4_reglages.ps1"; DestDir: "{app}\\outils_pc"' in texte
    assert texte.count('-File ""{app}\\outils_pc\\partie4_reglages.ps1"""\n') == 1
    assert texte.count('-File ""{app}\\outils_pc\\partie4_reglages.ps1"" -Etape 2"\n') == 1
    # Le menu Démarrer trie par ordre alphabétique : l'étape 1 doit s'afficher avant l'étape 2
    # (premier passage sur le PC raté pour cette raison, 20/12/2026).
    noms = re.findall(r'(?m)^Name: "\{group\}\\Tests avancés\\(Tests partie 4[^"]*)";.*partie4_reglages\.ps1""( -Etape 2)?"$', texte)
    assert len(noms) == 2
    assert sorted(noms)[0][1] == "" and sorted(noms)[1][1] == " -Etape 2"


PARTIE5 = RACINE / "outils_pc" / "partie5_outils.ps1"


def test_partie5_ne_regle_rien_et_passe_par_gpu_tuner():
    texte = PARTIE5.read_text(encoding="ascii")
    code = "\n".join(ligne for ligne in texte.lower().splitlines() if not ligne.lstrip().startswith("#"))
    for interdit in ["nvidia-smi", "pynvml", "nvml", "nvapi", "adlx", "essai_nvml", "essai-reglages",
                     "set-itemproperty", "new-itemproperty", "restart-computer", "--submit"]:
        assert interdit not in code, interdit
    assert '"essai-outils", "--confirme"' in code
    # Les outils sont lancés par gpu-tuner (adaptateurs), jamais directement par le script.
    assert "start-process $" not in code and "& $furmark" not in code and "& $blender" not in code
    assert "aucun reglage" in texte.lower() and "a tester sur le pc" in texte.lower()


def test_partie5_dans_l_installateur():
    texte = (RACINE / "installateur" / "gpu-tuner.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    assert 'Source: "..\\outils_pc\\partie5_outils.ps1"; DestDir: "{app}\\outils_pc"' in texte
    assert re.search(r'(?m)^Name: "\{group\}\\Tests avancés\\Tests partie 5 [^"]*"; Filename: "powershell\.exe"; '
                     r'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""\{app\}\\outils_pc\\'
                     r'partie5_outils\.ps1"""$', texte)


PARTIE6 = RACINE / "outils_pc" / "partie6_recherche.ps1"


def test_partie6_passe_par_gpu_tuner_et_sa_phrase():
    texte = PARTIE6.read_text(encoding="ascii")  # PowerShell 5.1 : ASCII seulement
    code = "\n".join(ligne for ligne in texte.lower().splitlines() if not ligne.lstrip().startswith("#"))
    for interdit in ["nvidia-smi", "pynvml", "nvml", "nvapi", "adlx", "essai_nvml", "set-itemproperty",
                     "new-itemproperty", "restart-computer", "--submit", "--oui", "--usine", "j'ai compris",
                     "--automatique", "schtasks", "register-scheduledtask"]:
        assert interdit not in code, interdit  # la phrase est tapée par l'utilisateur, jamais par le script
    assert '"--hardware", "rechercher", "--mode", $mode, "--duree", "rapide"' in code
    assert 'param([string]$mode = "oc")' in code  # B6 : mode 1 d'abord
    assert '"--copie", $fichier' in code  # gpu-tuner copie le résultat lui-même, même après une reprise auto
    assert "start-process $" not in code and "& $furmark" not in code and "& $blender" not in code
    assert "a tester sur le pc" in texte.lower()
    assert "gpu-tuner\\materiel\\sortie_recherche.txt" in code


def test_partie6_dans_l_installateur():
    texte = (RACINE / "installateur" / "gpu-tuner.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    assert 'Source: "..\\outils_pc\\partie6_recherche.ps1"; DestDir: "{app}\\outils_pc"' in texte
    assert re.search(r'(?m)^Name: "\{group\}\\Tests avancés\\Tests partie 6 [^"]*"; Filename: "powershell\.exe"; '
                     r'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""\{app\}\\outils_pc\\'
                     r'partie6_recherche\.ps1"""$', texte)
    for n, mode in ((2, "oc-uv"), (3, "uv")):  # modes 2 et 3 : même script, -Mode transmis à l'élévation
        assert re.search(rf'(?m)^Name: "\{{group\}}\\Tests avancés\\Tests partie 6 - mode {n} [^"]*"; Filename: "powershell\.exe"; '
                         rf'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""\{{app\}}\\outils_pc\\'
                         rf'partie6_recherche\.ps1"" -Mode {mode}"$', texte), mode


def test_partie4_etape2_sans_essai_renvoie_vers_l_etape1():
    texte = PARTIE4.read_text(encoding="ascii")
    etape2 = texte[texte.index("if ($Etape -eq 2)"):texte.index("# ---------- Etape 1")]
    assert etape2.index("partie4_attente_redemarrage.json") < etape2.index("& $cli")
    assert "Tests partie 4 - 1 premiers reglages" in etape2
