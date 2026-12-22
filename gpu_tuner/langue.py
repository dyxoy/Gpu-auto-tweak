"""Langue du logiciel : celle de Windows, ou celle choisie dans l'onglet « Options » (docs/TRADUCTIONS.md).

Les textes sont écrits en français dans le code. Ce texte français est la clé de sa traduction dans
``donnees/langues/<code>.json``. Texte absent d'une langue : anglais, puis français.

- ``tr(texte, **valeurs)`` : le texte dans la langue du logiciel, avec ses valeurs ;
- ``trn(un, plusieurs, n, **valeurs)`` : la bonne forme selon le nombre ``n`` ;
- ``trt(texte, **valeurs)`` : message technique (console, panne rare), traduit en anglais seulement : c'est
  l'anglais que voient les autres langues ;
- ``a_traduire(texte)`` : marque une constante de module, traduite au moment où elle est affichée.

Règles : des phrases entières (jamais de f-string ni de bouts collés : l'ordre des mots change d'une langue à
l'autre), et aucune décision prise sur un texte traduit. ``scripts/traductions.py`` contrôle le tout.

Lecture de la langue de Windows : testée avec une imitation. À tester sur le PC.
"""

from __future__ import annotations

import ctypes
import json
import locale
import os
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .fichiers import ecrire_json

DOSSIER = Path(__file__).resolve().parents[1] / "donnees" / "langues"
VARIABLE = "GPU_TUNER_LANGUE"  # transmise aux processus lancés par le logiciel (surveillant)
SOURCE, SECOURS = "fr", "en"
FICHIER_CHOIX, AUTO = "langue.json", "auto"  # choix fait dans l'onglet « Options », gardé dans le dossier des données
MUI_NOMS, MUI_REPLIS = 0x8, 0x30  # GetUserPreferredUILanguages : noms « fr-FR » ; + langues de repli de Windows
# Sens d'écriture (Unicode, UAX 9) : bout de texte à part, à part et de gauche à droite, fin ; marque « vers la gauche ».
ISOLE, ISOLE_LATIN, FIN_ISOLE, VERS_LA_GAUCHE = "\u2068", "\u2066", "\u2069", "\u200f"
MESURE = re.compile(r"(?:\{\w+\}|[+−]?\d[\d.,]*)(?:–(?:\{\w+\}|\d+))?[ \u00a0]?(?:%|°C|MHz\b|GB\b|W\b|\{unite\})"
                    r"|[+−]\d+")
OUI = ("o", "oui", "y", "yes")  # réponses acceptées dans la console, dans toutes les langues
MOIS_ANGLAIS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Langue:
    nom: str  # dans cette langue
    pluriel: str  # règle de `forme`
    decimale: str = ","
    date: str = "%d/%m/%Y"
    polices: tuple[str, ...] = ()  # police de Windows, quand celles du logiciel n'ont pas cette écriture
    separateurs: tuple[str, str] = (", ", "; ")  # d'une liste de mots, d'une liste de phrases
    droite_a_gauche: bool = False
    lettres_liees: bool = False  # lettres liées ou signes empilés : les espacer les casserait
    pourcent: str = "%"


LANGUES = {
    "fr": Langue("Français", "0-1", separateurs=(", ", " ; "), pourcent="\u00a0%"),
    "en": Langue("English", "1", ".", "%d {mois} %Y"),
    "de": Langue("Deutsch", "1", ",", "%d.%m.%Y", pourcent="\u00a0%"),
    "es": Langue("Español", "1", pourcent="\u00a0%"),
    "it": Langue("Italiano", "1"),
    "pt-BR": Langue("Português (Brasil)", "0-1"),
    "pt-PT": Langue("Português (Portugal)", "1"),
    "nl": Langue("Nederlands", "1", ",", "%d-%m-%Y"),
    "pl": Langue("Polski", "pl", ",", "%d.%m.%Y"),
    "cs": Langue("Čeština", "cs", ",", "%d. %m. %Y", pourcent="\u00a0%"),
    "hu": Langue("Magyar", "1", ",", "%Y. %m. %d."),
    "ro": Langue("Română", "ro", ",", "%d.%m.%Y"),
    "sv": Langue("Svenska", "1", ",", "%Y-%m-%d", pourcent="\u00a0%"),
    "tr": Langue("Türkçe", "1", ",", "%d.%m.%Y"),
    "id": Langue("Bahasa Indonesia", "aucun"),
    "vi": Langue("Tiếng Việt", "aucun", polices=("Segoe UI",)),
    "el": Langue("Ελληνικά", "1", polices=("Segoe UI",)),
    "ru": Langue("Русский", "ru", ",", "%d.%m.%Y", ("Segoe UI",), pourcent="\u00a0%"),
    "uk": Langue("Українська", "ru", ",", "%d.%m.%Y", ("Segoe UI",), pourcent="\u00a0%"),
    "zh-Hans": Langue("简体中文", "aucun", ".", "%Y/%m/%d", ("Microsoft YaHei UI",), ("、", "；")),
    "zh-Hant": Langue("繁體中文", "aucun", ".", "%Y/%m/%d", ("Microsoft JhengHei UI",), ("、", "；")),
    "ja": Langue("日本語", "aucun", ".", "%Y/%m/%d", ("Yu Gothic UI", "Meiryo UI"), ("、", "、")),
    "ko": Langue("한국어", "aucun", ".", "%Y. %m. %d.", ("Malgun Gothic",)),
    "th": Langue("ไทย", "aucun", ".", polices=("Leelawadee UI",), lettres_liees=True),
    "hi": Langue("हिन्दी", "0-1", ".", polices=("Nirmala UI",), lettres_liees=True),
    "bn": Langue("বাংলা", "0-1", ".", polices=("Nirmala UI",), lettres_liees=True),
    "ur": Langue("اردو", "1", ".", "%d/%m/%Y", ("Segoe UI",), ("، ", "؛ "), True, True),
    "ar": Langue("العربية", "ar", ".", "%d/%m/%Y", ("Segoe UI",), ("، ", "؛ "), True, True),
}

code_actif = SOURCE
_textes: dict[str, Any] = {}


# ---------------------------------------------------------------- choix de la langue
def code_pour(etiquette: str) -> str | None:
    """« fr-CA » → « fr » ; « zh-TW » → « zh-Hant » ; « pt-AO » → « pt-PT » ; None : langue non traduite."""
    base, *reste = etiquette.replace("_", "-").lower().split("-")
    if base == "zh":
        traditionnel = "hant" in reste or ("hans" not in reste and {"tw", "hk", "mo"} & set(reste))
        return "zh-Hant" if traditionnel else "zh-Hans"
    if base == "pt":
        return "pt-BR" if "br" in reste else "pt-PT"
    return base if base in LANGUES else None


def _liste_windows(fonction: Any, options: int) -> list[str]:
    nombre, taille = ctypes.c_ulong(0), ctypes.c_ulong(0)
    if not fonction(options, ctypes.byref(nombre), None, ctypes.byref(taille)) or not taille.value:
        return []
    texte = ctypes.create_unicode_buffer(taille.value)
    if not fonction(options, ctypes.byref(nombre), texte, ctypes.byref(taille)):
        return []
    return [x for x in texte[:taille.value].split("\0") if x]


def langues_windows(kernel32: Any = None) -> list[str]:
    """Les langues d'affichage de Windows (« fr-FR »…), dans l'ordre choisi par l'utilisateur, puis celles que
    Windows utilise à défaut."""
    try:
        k = kernel32 if kernel32 is not None else ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        langues = _liste_windows(k.GetUserPreferredUILanguages, MUI_NOMS)
        langues += _liste_windows(k.GetThreadPreferredUILanguages, MUI_NOMS | MUI_REPLIS)
        langues.append(locale.windows_locale.get(k.GetUserDefaultUILanguage() & 0xFFFF, ""))
        return [x for x in langues if x]
    except (OSError, AttributeError):
        return []


def langue_systeme(systeme: str = os.name) -> str:
    """La première langue de Windows qui soit traduite, sinon l'anglais. Hors de Windows (développement) : français."""
    choix = [*langues_windows(), SECOURS] if systeme == "nt" else [SOURCE]
    return next(c for x in choix if (c := code_pour(x)))


def choix_garde(base: Path) -> str | None:
    """Le code choisi dans « Options », ``AUTO`` (suivre Windows), ou None : rien n'a été choisi."""
    try:
        choix = json.loads((base / FICHIER_CHOIX).read_text(encoding="utf-8"))["langue"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return choix if isinstance(choix, str) and choix in (AUTO, *LANGUES) else None


def garder_choix(base: Path, choix: str) -> None:
    ecrire_json(base / FICHIER_CHOIX, {"langue": choix})


def activer(code: str | None = None, systeme: str = os.name, base: Path | None = None) -> str:
    """Met le logiciel dans la langue ``code``, sinon celle choisie dans « Options » (gardée dans ``base``), sinon
    celle du processus qui l'a lancé, sinon celle de Windows."""
    global code_actif, _textes
    garde = choix_garde(base) if base is not None else None
    choix = [code or "", garde or ""]
    if garde != AUTO:
        choix.append(os.environ.get(VARIABLE, ""))
    code_actif = next((c for x in choix if x and x != AUTO and (c := code_pour(x))), None) or langue_systeme(systeme)
    _textes = {} if code_actif == SOURCE else {**lire(SECOURS), **lire(code_actif)}
    os.environ[VARIABLE] = code_actif
    return code_actif


def lire(code: str) -> dict[str, Any]:
    try:
        textes = json.loads((DOSSIER / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return textes if isinstance(textes, dict) else {}


def active() -> Langue:
    return LANGUES[code_actif]


# ---------------------------------------------------------------- textes
def a_traduire(texte: str) -> str:
    return texte


def tr(texte: str, /, **valeurs: object) -> str:
    traduit = _textes.get(texte)
    return _remplir(traduit if isinstance(traduit, str) else texte, texte, valeurs)


trt = tr  # la différence ne compte que pour le contrôle des traductions


def tr_capitales(texte: str) -> str:
    """Le texte traduit, en capitales. Turc : i → İ ; grec : sans accent. Un nom anglais non traduit n'a pas ces
    règles."""
    traduit = tr(texte)
    if traduit != texte and code_actif == "tr":
        traduit = traduit.replace("i", "İ")
    elif code_actif == "el":
        traduit = unicodedata.normalize("NFC", unicodedata.normalize("NFD", traduit).replace("\u0301", ""))
    return traduit.upper()


def cle_pluriel(un: str, plusieurs: str) -> str:
    return f"{un} ¦ {plusieurs}"


def trn(un: str, plusieurs: str, n: int, /, **valeurs: object) -> str:
    """``n`` est aussi mis à la place de ``{n}``."""
    francais = (un, plusieurs)[forme("0-1", n)]
    formes = _textes.get(cle_pluriel(un, plusieurs))
    traduit = francais
    if isinstance(formes, list) and formes:
        # Langue active, sinon anglais (texte absent de cette langue) : le nombre de formes le dit.
        i = forme(active().pluriel, n)
        traduit = formes[i] if i < len(formes) else formes[-1]
    return _remplir(traduit, francais, {"n": n, **valeurs})


def _remplir(modele: str, francais: str, valeurs: dict[str, object]) -> str:
    modele = MESURE.sub(lambda m: m[0].replace(" ", "\u00a0"), modele)  # jamais « −15 » au bout d'une ligne, « W » après
    if active().droite_a_gauche:
        valeurs = {k: f"{ISOLE}{v}{FIN_ISOLE}" for k, v in valeurs.items()}
        modele = _de_droite_a_gauche(modele)
    if not valeurs:
        return _pourcent_turc(modele)
    try:
        return _pourcent_turc(modele.format(**valeurs))
    except (KeyError, IndexError, ValueError):  # traduction abîmée : jamais une raison d'arrêter le logiciel
        return francais.format(**valeurs)


def _pourcent_turc(texte: str) -> str:
    """Turc : le signe % va devant le nombre (« +%3 »), et la ligne n'est jamais coupée après le « + »."""
    if code_actif != "tr":
        return texte
    return re.sub(r"([+−])%", "\\1\u2060%", re.sub(r"([+−]?)(\d[\d.,]*)%", r"\1%\2", texte))


def _de_droite_a_gauche(modele: str) -> str:
    """Une phrase arabe ou ourdoue, prête à afficher : « +165 MHz » s'y lirait « MHz 165+ », donc un nombre et son
    unité vont ensemble ; et Qt déduit le sens de toute la phrase de sa première lettre, même si c'est celle d'un nom
    (« Gpu-auto-tweak »). Un message technique resté en anglais n'est pas touché."""
    sens = [s for c in re.sub(r"\{\w+\}", "", modele) if (s := unicodedata.bidirectional(c)) in ("L", "R", "AL")]
    if not {"R", "AL"} & set(sens):
        return modele
    modele = MESURE.sub(lambda m: f"{ISOLE_LATIN}{m[0]}{FIN_ISOLE}", modele)
    return VERS_LA_GAUCHE + modele if sens[0] == "L" else modele


def forme(regle: str, n: int) -> int:
    """Numéro de la forme du pluriel (règles du projet Unicode CLDR, nombres entiers)."""
    d, c = n % 10, n % 100
    if regle == "aucun":
        return 0
    if regle == "0-1":
        return 0 if n in (0, 1) else 1
    if regle == "pl":
        return 0 if n == 1 else 1 if 2 <= d <= 4 and not 12 <= c <= 14 else 2
    if regle == "ru":
        return 0 if d == 1 and c != 11 else 1 if 2 <= d <= 4 and not 12 <= c <= 14 else 2
    if regle == "cs":
        return 0 if n == 1 else 1 if 2 <= n <= 4 else 2
    if regle == "ro":
        return 0 if n == 1 else 1 if n == 0 or 1 <= c <= 19 else 2
    if regle == "ar":
        return n if n in (0, 1, 2) else 3 if 3 <= c <= 10 else 4 if c >= 11 else 5
    return 0 if n == 1 else 1


FORMES = {"aucun": 1, "0-1": 2, "1": 2, "pl": 3, "ru": 3, "cs": 3, "ro": 3, "ar": 6}


# ---------------------------------------------------------------- nombres, dates, listes
def nombre(x: float, decimales: int = 0) -> str:
    """« 10 432 » ou « 2,8 » : espace fine entre les milliers, virgule ou point selon la langue."""
    return f"{x:,.{decimales}f}".replace(",", "\u202f").replace(".", active().decimale)


def pourcent(valeur: str) -> str:
    return _pourcent_turc(valeur + active().pourcent)


def date(d: datetime) -> str:
    return d.strftime(active().date).replace("{mois}", MOIS_ANGLAIS[d.month - 1])


def joindre(morceaux: Iterable[str], separateur: str) -> str:
    """Des morceaux indépendants côte à côte (« +165 MHz · 2 700 MHz ») : chacun garde son sens d'écriture, et en
    arabe ou en ourdou le premier est à droite."""
    if not active().droite_a_gauche:
        return separateur.join(morceaux)
    return VERS_LA_GAUCHE + separateur.replace("→", "←").join(f"{ISOLE}{m}{FIN_ISOLE}" for m in morceaux)


def accoler(nom: str, valeur: str) -> str:
    """Un nom et sa valeur (« Core Clock +150 MHz ») : en arabe ou en ourdou, un nom anglais se lit de gauche à
    droite avec sa valeur, un nom traduit a la sienne à sa gauche."""
    return f"{nom} {ISOLE_LATIN}{valeur}{FIN_ISOLE}" if active().droite_a_gauche else f"{nom} {valeur}"


def suite(*morceaux: str) -> str:
    """Des phrases à la suite : une espace entre elles, sauf en chinois et en japonais."""
    return ("" if code_actif in ("zh-Hans", "zh-Hant", "ja") else " ").join(m for m in morceaux if m)


def liste(morceaux: Iterable[str]) -> str:
    """Des mots séparés par une virgule."""
    return joindre(morceaux, active().separateurs[0])


def phrases(morceaux: Iterable[str]) -> str:
    """Des bouts de phrase séparés par un point-virgule."""
    return joindre(morceaux, active().separateurs[1])
