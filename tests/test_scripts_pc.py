"""Scripts à lancer sur le PC (Windows) : contrôles faisables sans Windows.

Leur exécution réelle reste à tester sur le PC ; la CI Windows vérifie la syntaxe des .ps1.
"""

import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
LANCEUR = RACINE / "LANCER_TESTS.bat"


def test_lanceur_ascii_et_crlf():
    octets = LANCEUR.read_bytes()
    assert octets.isascii(), "cmd.exe lit le .bat dans la page de code OEM : pas d'accents"
    assert b"\n" in octets
    assert octets.count(b"\n") == octets.count(b"\r\n"), "fins de ligne Windows (CRLF) partout"


def test_lanceur_appelle_un_script_existant():
    texte = LANCEUR.read_text(encoding="ascii")
    scripts = re.findall(r"-File \"%~dp0([^\"]+)\"", texte)
    assert scripts, "le .bat doit lancer un script PowerShell avec un chemin relatif au .bat"
    for script in scripts:
        assert (RACINE / script.replace("\\", "/")).is_file(), script


def test_lanceur_etiquettes_definies():
    texte = LANCEUR.read_text(encoding="ascii")
    cibles = set(re.findall(r"(?im)^\s*(?:if .*?)?goto (\w+)", texte))
    etiquettes = set(re.findall(r"(?m)^:(\w+)", texte))
    assert cibles and cibles <= etiquettes


def test_bat_sans_conversion_de_fins_de_ligne():
    attributs = (RACINE / ".gitattributes").read_text(encoding="utf-8")
    assert re.search(r"(?m)^\*\.bat\s+-text\s*$", attributs)
