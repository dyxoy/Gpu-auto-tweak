"""Textes à traduire : liste et contrôle (docs/TRADUCTIONS.md).

    python scripts/traductions.py                   contrôle toutes les langues (les tests le font aussi)
    python scripts/traductions.py --liste           les textes français, numérotés
    python scripts/traductions.py --manquants de    ce qui reste à traduire dans une langue

Les textes sont lus dans le code (`tr`, `trn`, `trt`, `a_traduire`, voir gpu_tuner/langue.py) : rien à tenir à jour
à la main quand on en ajoute un, le contrôle dit seulement ce qui manque dans `donnees/langues/<code>.json`.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from gpu_tuner import langue  # noqa: E402

CODE = RACINE / "gpu_tuner"
# Fenêtre d'abord : l'ordre de `--liste` suit ce que voit l'utilisateur.
ORDRE = ("interface/accueil.py", "interface/gui.py", "interface/cartes.py", "resultats.py", "modeles.py",
         "rapport/rapport.py", "interface/materiel.py", "moteur.py", "analyse/criteres.py")
FONCTIONS = {"tr": True, "a_traduire": True, "trn": True, "trt": False}  # vrai : toutes les langues
# Noms gardés partout : si le français les contient, la traduction aussi.
NOMS = ("Gpu-auto-tweak", "GitHub", "Windows", "NVIDIA", "AMD", "GeForce", "Radeon", "Intel", "FurMark", "Blender",
        "memtest_vulkan", "SuperTuxKart", "Afterburner", "Steam", "Core Clock", "Memory Clock", "Power Limit", "MHz",
        "Turing", "NVML", "NVAPI", "WHEA", "Kernel-Power", "Display", "nvlddmkm", "CUDA", "OPTIX", "HIP")
# Mots anglais qu'une langue peut garder tels quels, même quand elle ne s'écrit pas en alphabet latin.
UNIVERSELS = {"undervolting", "overclocking", "undervolt", "overclock", "oc", "uv", "vram", "gpu", "ok", "pc", "gb",
              "driver", "power", "limit", "offset"}
# Écriture attendue : un texte d'une de ces langues sans un seul de ses caractères a été oublié.
ECRITURES = {"el": "GREEK", "ru": "CYRILLIC", "uk": "CYRILLIC", "zh-Hans": "CJK", "zh-Hant": "CJK", "ja": "JAPONAIS",
             "ko": "HANGUL", "th": "THAI", "hi": "DEVANAGARI", "bn": "BENGALI", "ur": "ARABIC", "ar": "ARABIC"}
COUPURE = "\u200b"  # espace invisible entre les mots du thaï : sous Windows, Qt ne sait pas y couper les lignes
SANS_ESPACES = 60  # thaï : plus longue suite de lettres sans une espace, même invisible
MOTS_IDENTIQUES = 3  # au-delà de ce nombre de mots, un texte identique au français a été oublié
LONG = 40  # à partir de cette longueur, une traduction bien plus courte ou plus longue est louche
RAPPORT, RAPPORT_CJK = (0.4, 1.8), (0.12, 1.0)  # chinois, japonais et coréen : bien moins de caractères
NOTIFICATION_MAX, TITRE_MAX = 255, 63  # limites de Windows


@dataclass
class Texte:
    cle: str
    partout: bool  # faux : anglais seulement (message technique)
    pluriel: bool
    ou: list[str] = field(default_factory=list)


def _fichiers() -> list[Path]:
    premiers = [CODE / f for f in ORDRE]
    return premiers + sorted(f for f in CODE.rglob("*.py") if f not in premiers)


def _nom(noeud: ast.Call) -> str:
    f = noeud.func
    return f.id if isinstance(f, ast.Name) else ""


def _constante(noeud: ast.expr) -> str | None:
    return noeud.value if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str) else None


def variables(texte: str) -> list[str]:
    return sorted(re.findall(r"\{(\w+)\}", texte))


def lire_code(fichiers: list[Path] | None = None) -> tuple[dict[str, Texte], list[str]]:
    """Les textes à traduire, et les erreurs d'écriture (texte construit, valeur oubliée)."""
    textes: dict[str, Texte] = {}
    erreurs: list[str] = []
    for f in fichiers or _fichiers():
        if f.name == "langue.py":
            continue
        relatif = f.relative_to(RACINE).as_posix() if f.is_relative_to(RACINE) else f.name
        appels = [n for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
                  if isinstance(n, ast.Call) and _nom(n) in FONCTIONS and n.args]
        for n in sorted(appels, key=lambda n: (n.lineno, n.col_offset)):
            nom, ou = _nom(n), f"{relatif}:{n.lineno}"
            pluriel = nom == "trn"
            bouts = [b for a in n.args[:2 if pluriel else 1] if (b := _constante(a)) is not None]
            if len(bouts) < (2 if pluriel else 1):
                if pluriel or isinstance(n.args[0], ast.JoinedStr | ast.BinOp):
                    erreurs.append(f"{ou} : le texte de {nom}() doit être écrit en entier (ni f-string, ni « + »)")
                continue
            cle = langue.cle_pluriel(*bouts) if pluriel else bouts[0]
            if nom != "a_traduire" and all(k.arg for k in n.keywords):
                donnees = {str(k.arg) for k in n.keywords} | ({"n"} if pluriel else set())
                for b in bouts:
                    if set(variables(b)) != donnees and set(variables(b)) | {"n"} != donnees:
                        erreurs.append(f"{ou} : valeurs données {sorted(donnees)}, texte « {b} »")
            t = textes.setdefault(cle, Texte(cle, FONCTIONS[nom], pluriel))
            t.partout = t.partout or FONCTIONS[nom]
            t.ou.append(ou)
    return textes, erreurs


def attendus(textes: dict[str, Texte], code: str) -> list[Texte]:
    return [t for t in textes.values() if t.partout or code == langue.SECOURS]


# ---------------------------------------------------------------- contrôle d'une langue
def simplifier(texte: str) -> str:
    """Pour comparer un nom de bouton à sa citation : sans casse (i turc compris), ni accents du grec, ni coupures
    de mots du thaï."""
    t = unicodedata.normalize("NFD", texte.replace("İ", "i").replace("ı", "i").replace(COUPURE, "").casefold())
    return unicodedata.normalize("NFC", t.replace("\u0301", "").replace("ς", "σ"))


def _ecriture(c: str) -> str:
    nom = unicodedata.name(c, "")
    return f"JAPONAIS {nom}" if nom.startswith(("HIRAGANA", "KATAKANA", "CJK UNIFIED")) else nom


def controler(code: str, textes: dict[str, Texte], traductions: dict[str, Any] | None = None) -> list[str]:
    d = langue.lire(code) if traductions is None else traductions
    voulus = attendus(textes, code)
    connus = {t.cle for t in voulus}
    erreurs = [f"{code} : manque « {t.cle[:90]} »" for t in voulus if t.cle not in d]
    erreurs += [f"{code} : en trop « {cle[:90]} »" for cle in d if cle not in connus]
    boutons = {simplifier(t.cle): t.cle for t in voulus if not t.pluriel}
    nombre_formes = langue.FORMES[langue.LANGUES[code].pluriel]
    for t in voulus:
        if t.cle not in d:
            continue
        valeur, ou = d[t.cle], f"{code} : « {t.cle[:60]} »"
        if t.pluriel != isinstance(valeur, list) or t.pluriel and len(valeur) != nombre_formes:
            erreurs.append(f"{ou} : {nombre_formes} forme(s) du pluriel attendue(s)")
            continue
        francais = t.cle.split(" ¦ ")[-1] if t.pluriel else t.cle
        for texte in valeur if t.pluriel else [valeur]:
            erreurs += [f"{ou} : {e}" for e in _controler_texte(code, francais, texte, t.pluriel)]
            for cite in re.findall(r"« (.+?) »", francais):  # le nom d'un bouton ou d'un onglet : le même partout
                bouton = d.get(boutons.get(simplifier(cite), ""))
                if isinstance(bouton, str) and simplifier(bouton) not in simplifier(texte):
                    erreurs.append(f"{ou} : le bouton « {cite} » s'appelle « {bouton} » dans cette langue")
    return erreurs


def _controler_texte(code: str, francais: str, texte: str, pluriel: bool) -> list[str]:
    erreurs = []
    if not texte.strip() or texte != texte.strip():
        erreurs.append("vide, ou espaces au bord")
    vues, voulues = Counter(variables(texte)), Counter(variables(francais))
    if pluriel:  # « un essai » peut s'écrire sans le nombre (arabe : « محاولة واحدة »)
        vues["n"] = voulues["n"] = 1
    if vues != voulues or re.search(r"[{}]", re.sub(r"\{\w+\}", "", texte)):
        erreurs.append(f"valeurs {sorted(vues)} au lieu de {sorted(voulues)}")
    if texte.count("\n") != francais.count("\n"):
        erreurs.append("nombre de lignes différent")
    if not pluriel and sorted(re.findall(r"\d+", texte)) != sorted(re.findall(r"\d+", francais)):
        erreurs.append(f"chiffres différents : {texte[:80]}")
    erreurs += [f"« {n} » a disparu" for n in NOMS if n in francais and n not in texte]
    mini, maxi = RAPPORT_CJK if code[:2] in ("zh", "ja", "ko") else RAPPORT
    if len(francais) >= LONG and not mini <= len(texte) / len(francais) <= maxi:
        erreurs.append(f"longueur étrange ({len(texte)} caractères pour {len(francais)} en français) : {texte[:60]}")
    mots = re.findall(r"[^\W\d_]{2,}", re.sub(r"\{\w+\}", "", francais))
    if texte == francais and len(mots) > MOTS_IDENTIQUES:
        erreurs.append("pas traduit")
    if code in ECRITURES and not any(ECRITURES[code] in _ecriture(c) for c in texte):
        restants = re.findall(r"[^\W\d_]{2,}", re.sub(r"\{\w+\}", "", texte))
        if [m for m in restants if m.lower() not in UNIVERSELS and not any(m in n for n in NOMS)]:
            erreurs.append(f"pas écrit dans son alphabet : {texte[:60]}")
    if "« " in texte or " »" in texte or "’" in texte and code == "en":
        erreurs.append("guillemets ou apostrophe du français")
    if langue.LANGUES[code].droite_a_gauche and re.search("[→▸]", texte):
        erreurs.append("flèche vers la droite dans une langue écrite de droite à gauche")
    if code == "th" and re.search(rf"[\u0e00-\u0e7f]{{{SANS_ESPACES}}}", texte):
        erreurs.append("mots collés : mettre des espaces invisibles (U+200B) entre les mots")
    return erreurs


def controler_notifications(code: str) -> list[str]:
    """Windows coupe ce qui dépasse."""
    from gpu_tuner.interface import materiel as m

    d = {} if code == langue.SOURCE else langue.lire(code)

    def t(cle: str) -> str:
        return str(d.get(cle, cle))

    textes = {f"{t(n)} {t(m.OUVRIR)}": NOTIFICATION_MAX for n in m.NOTIFICATIONS.values()}
    textes |= {t(m.NOTIFICATION_REMIS): NOTIFICATION_MAX, t(m.TITRE_RETIRE): TITRE_MAX, t(m.TITRE_REMIS): TITRE_MAX}
    return [f"{code} : notification de {len(x)} caractères (au plus {maxi}) : {x[:60]}…"
            for x, maxi in textes.items() if len(x) > maxi]


def tout_controler() -> list[str]:
    textes, erreurs = lire_code()
    for code in langue.LANGUES:
        if code != langue.SOURCE:
            erreurs += controler(code, textes)
        erreurs += controler_notifications(code)
    en_trop = {f.stem for f in langue.DOSSIER.glob("*.json")} - set(langue.LANGUES)
    return erreurs + [f"fichier de langue inconnu : {x}.json" for x in sorted(en_trop)]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Textes à traduire : liste et contrôle.")
    p.add_argument("--liste", action="store_true")
    p.add_argument("--manquants", metavar="CODE")
    a = p.parse_args(argv)
    textes, _ = lire_code()
    if a.liste or a.manquants:
        faits = langue.lire(a.manquants) if a.manquants else {}
        voulus = attendus(textes, a.manquants or langue.SECOURS)
        for i, t in enumerate(textes.values(), 1):
            if t in voulus and t.cle not in faits:
                print(f"{i}{'' if t.partout else ' (anglais seulement)'}|{t.cle}".replace("\n", "\\n"))
        return 0
    erreurs = tout_controler()
    print("\n".join(erreurs) or f"{len(langue.LANGUES)} langues, {len(textes)} textes : tout est traduit.")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
