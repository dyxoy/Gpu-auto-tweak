"""Écran d'accueil pour débutants (SPEC.md §15 bis).

À gauche, les trois objectifs ; à droite, le détail de celui qui est choisi (ce qui change, durée estimée,
bouton de lancement). « Mes résultats » : un tableau, une ligne par mode (appliquer, réappliquer après une
mise à jour du pilote, rapport). « Revenir aux réglages d'origine » et « Détails » (la fenêtre technique)
restent visibles. Pas de jargon ici : « décalage », « plafond », « NVML » restent dans « Détails » et le rapport.

Style : fond sombre, une carte et une couleur par mode : rouge (1), orange (2), violet (3) ; polices
embarquées Chakra Petch (titres) et Titillium Web (texte). Sur le vrai matériel : à tester sur le PC (étape B8 bis).
"""

from __future__ import annotations

import contextlib
import functools
import math
import os
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFocusEvent, QFontDatabase, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__, langue, resultats
from ..config import Options
from ..langue import a_traduire, accoler, active, joindre, liste, pourcent, suite, tr, tr_capitales, trn
from ..modeles import Duree, Mode, Reglage
from ..moteur import DISQUE_PLEIN
from ..securite.garde import FICHIER_PUISSANCE, GardePuissance
from ..systeme import communaute, extinction, mise_a_jour, puces_integrees, tache_demarrage, verrou
from ..systeme.ecrans import Ecran
from ..systeme.navigateurs import Navigateurs
from ..systeme.reprise_auto import Executer
from ..ventilation import AUTOMATIQUE, Courbe, Mesures, lire_choix
from .cartes import MUETTE, CarteDemo, CarteMuette
from .cli import dossier_defaut
from .ecrans import PanneauEcrans
from .gui import AVANT_DE_COMMENCER, FenetrePrincipale, _Fil, appliquer_sens, montrer
from .point_chaud import PanneauPointChaud, RemarquePate
from .ventilateurs import TITRE_TESTS, PageVentilateurs
from .versions import A_ROUVRIR, MISE_A_JOUR_RATEE, Fin, PanneauBetas, mettre_a_jour

RAPPEL = a_traduire("Pendant la recherche, n'utilisez pas le PC. Il peut redémarrer tout seul si un réglage est trop "
                    "poussé : c'est prévu, la recherche reprend seule et les réglages d'origine sont remis.")
ETAPES_SIMPLES = {  # les étapes du moteur, dites simplement
    "Recherche à gros pas puis à pas fins": a_traduire("Recherche du meilleur réglage…"),
    "Marges de sécurité, validation longue et mesure finale": a_traduire(
        "Vérification longue : tous les tests tournent en boucle avec le réglage trouvé, pendant environ {n} min…"),
}
REGLAGE_EFFACE = a_traduire("Réglage effacé (redémarrage du PC ?)")
SANS_REPONSE = a_traduire("La carte ne répond pas en ce moment")
REVALIDER, FORCER = 0, 1
TOUR_SIGNE_MS, TOURS_FIGE = 5_000, 9  # 45 s sans signe de vie du moteur : la recherche est figée
FERMETURE_MS = 2_000  # croix de la fenêtre : au-delà, elle reste affichée et se ferme dès que l'origine est remise
FIN_DE_WINDOWS_MS = 4_000  # Windows ferme de force un programme qui ne répond pas en 5 s
WINDOWS_ENCORE_LA_MS = 60_000  # toujours là une minute après : l'arrêt de Windows a été annulé
MODES = (Mode.OC, Mode.OC_UV, Mode.UV)
NUMEROS = {Mode.OC: "1", Mode.OC_UV: "2", Mode.UV: "3"}
COULEURS = {Mode.OC: ("#ff2e4d", "#ff6a3d"), Mode.OC_UV: ("#ff8a1f", "#ffb347"), Mode.UV: ("#8f45ff", "#c07bff")}
SOUS_TITRES = {Mode.OC: a_traduire("MODE 1 · OVERCLOCKING"), Mode.OC_UV: a_traduire("MODE 2 · OC + UNDERVOLTING"),
               Mode.UV: a_traduire("MODE 3 · UNDERVOLTING")}
# Menu « Options » du mode 1 (demande de l'utilisateur, 31/12/2026) : ce que la recherche règle, une case par partie
COEUR, MEMOIRE, UNDERVOLT = a_traduire("Cœur (GPU)"), a_traduire("Mémoire (VRAM)"), a_traduire("Undervolting")
AIDE_COEUR = (
    a_traduire("Augmente la fréquence du cœur de la carte, et sa limite de puissance si la carte le permet."),
    a_traduire("Décoché : le cœur ne dépasse pas sa fréquence d'origine, et la limite de puissance ne change pas."),
)
AIDE_MEMOIRE = (
    a_traduire("Augmente la fréquence de la mémoire de la carte."),
    a_traduire("Décoché : la mémoire reste à sa fréquence d'origine, et la recherche est plus courte."),
)
AUCUNE_CASE = a_traduire("Cochez au moins une case.")
AIDE_UNDERVOLT = (  # le petit « i » à côté de la case, sous le mode 1 (demande de l'utilisateur, 30/12/2026)
    a_traduire("Utile surtout si votre carte est freinée par sa limite de puissance. Baisser la tension libère alors des "
               "watts, et la carte s'en sert pour monter en fréquence."),
    a_traduire("Inconvénient : dans un jeu léger, la carte peut aller moins vite, surtout si elle est très freinée (environ "
               "un quart de fréquence en moins sur les cartes simulées). La recherche est aussi un peu plus longue."),
)
ORIGINE_INSISTE = a_traduire("La carte ne répond pas : son pilote redémarre sans doute. Gpu-auto-tweak réessaie de remettre "
                             "les réglages d'origine, pendant deux minutes au plus.")
REFROIDIT = a_traduire("La carte refroidit avant le prochain test : ses ventilateurs peuvent faire du bruit…")
LIGNES_EFFETS = (a_traduire("Performances"), a_traduire("Chaleur"), a_traduire("Bruit"), a_traduire("Consommation"))
POLICES = Path(__file__).resolve().parents[2] / "donnees" / "polices"
ICONES = POLICES.parent / "icones"  # flèches des cases à chiffres (le thème sombre remplace celles du système)
POLICE_TEXTE, POLICE_TITRES = "Titillium Web", "Chakra Petch"
# Tailles de mémoire vidéo vendues (Go) : le pilote annonce un peu moins (mémoire réservée), on affiche la
# donnée du fabricant, comme sur la boîte (une RTX 5070 : « 12 Go », pas 11,9).
TAILLES_VRAM_GO = (1, 2, 3, 4, 5, 6, 8, 10, 11, 12, 16, 20, 24, 32, 48, 64, 96, 128)


def vram_fabricant(mo: int) -> str:
    """La mémoire vidéo du fabricant : la plus petite taille vendue qui contient celle lue dans le pilote."""
    go = next((t for t in TAILLES_VRAM_GO if mo <= t * 1024), None)
    return tr("{n} Go", n=go or round(mo / 1024))


Choisir = Callable[[str, str, list[str]], int | None]
Informer = Callable[[str, str], None]
# (bornes permises, valeurs proposées) → valeurs saisies, ou None si l'utilisateur annule
Saisir = Callable[[dict[str, Any], dict[str, int]], dict[str, int] | None]

# Réglage personnalisé (« Mes résultats ») : les valeurs de l'utilisateur, sans recherche ni test.
# Présentation à la manière des logiciels d'overclocking connus (curseur + case par réglage, noms anglais
# habituels) ; l'undervolting est une partie à ouvrir, comme un éditeur de courbe.
# Par bloc : clé -> (nom, unité, phrase d'aide). Une clé absente de la carte (ou non réglable) n'est pas montrée.
CASES_PERSONNALISE: dict[str, dict[str, tuple[str, str, str]]] = {
    "oc": {
        "decalage_gpu_mhz": ("Core Clock", "MHz", a_traduire("Fréquence du GPU. Plus haut = plus rapide, mais plus de "
                                                             "chaleur.")),
        "freq_max_gpu": ("Core Clock", "MHz", a_traduire("Fréquence max du GPU. Plus haut = plus rapide, mais plus de "
                                                         "chaleur.")),
        "decalage_vram_mhz": ("Memory Clock", "MHz", a_traduire("Fréquence de la mémoire. Valeur de Gpu-auto-tweak : "
                                                                "elle peut ne pas\nêtre la même que dans Afterburner "
                                                                "(pas encore vérifié).")),
        "freq_max_vram": ("Memory Clock", "MHz", a_traduire("Fréquence de la mémoire. Plus haut = plus rapide.")),
        "limite_puissance_w": ("Power Limit", "W", a_traduire("Plus haut = la carte peut consommer et chauffer plus.")),
        "limite_puissance_pct": ("Power Limit", "%", a_traduire("Plus haut = la carte peut consommer et chauffer "
                                                                "plus.")),
    },
    "uv": {
        "plafond_gpu_mhz": (a_traduire("Fréquence maximale"), "MHz", a_traduire("La carte ne dépassera jamais cette "
                                                                                "fréquence.")),
        "tension_gpu": (a_traduire("Tension maximale"), "mV", a_traduire("Plus bas = moins de chaleur. Jamais "
                                                                         "au-dessus de l'origine.")),
    },
}
EXPLICATION_UV_NVIDIA = a_traduire("Undervolting : montez Core Clock (au-dessus) et fixez une fréquence maximale.\n"
                                   "Exemple pour comprendre (pas à copier) : Core Clock +150 MHz et fréquence "
                                   "maximale 2600 MHz.\nLa carte s'arrête à 2600 MHz et y arrive avec moins de "
                                   "tension, donc elle chauffe moins.")
EXPLICATION_UV_AMD = a_traduire("Undervolting : baissez la tension maximale. La carte chauffe moins.")
CONSEIL_UV = a_traduire("Vous ne connaissez pas vos valeurs ? Le mode 3 les trouve et les teste tout seul.")


def choix_propose(plages: dict[str, Any], proposees: dict[str, int]) -> str:
    """« uv » si les valeurs proposées sont un undervolting (fréquence maximale posée, ou tension sous l'origine)."""
    if proposees.get("plafond_gpu_mhz", 0) > 0:
        return "uv"
    t = plages.get("tension_gpu")
    if t is not None and t.max > t.min and proposees.get("tension_gpu", t.defaut) < t.defaut:
        return "uv"
    return "oc"


def valeurs_choisies(uv: bool, plages: dict[str, Any], lues: dict[str, dict[str, int]]) -> dict[str, int]:
    """Toutes les valeurs à appliquer : l'overclocking, et l'undervolting seulement s'il est ouvert (sinon pas de
    fréquence maximale, tension d'origine)."""
    valeurs = {cle: p.defaut for cle, p in plages.items()}
    valeurs.update(lues.get("oc", {}))
    if uv:
        valeurs.update(lues.get("uv", {}))
    p = plages.get("plafond_gpu_mhz")
    if p is not None and 0 < valeurs["plafond_gpu_mhz"] < p.min:
        valeurs["plafond_gpu_mhz"] = p.min  # sous le minimum du pilote : le plus bas permis
    return valeurs


class CaseReglage(QSpinBox):
    """Case à chiffres qui écrit « +150 » pour un ajout de fréquence, comme les logiciels d'overclocking."""

    def __init__(self, signe: bool) -> None:
        super().__init__()
        self._signe = signe

    def textFromValue(self, valeur: int) -> str:  # noqa: N802 - nom imposé par Qt
        return f"+{valeur}" if self._signe and valeur > 0 else str(valeur)


ATTENTION_TROUVE = a_traduire("Ce réglage a tenu les essais courts de la recherche, mais pas encore le test long (la "
                              "validation), qui attrape les plantages rares.\n\nIl peut donc faire planter un jeu, de "
                              "temps en temps. Les sécurités restent actives : tension jamais au-dessus de l'origine, "
                              "limites du fabricant, valeurs relues après l'écriture.\n\nPour un réglage validé : « "
                              "Reprendre la recherche » jusqu'au bout. En cas de souci : « Revenir aux réglages "
                              "d'origine », ou redémarrez le PC.")


ATTENTION_NON_VALIDE = a_traduire("Ce réglage a tenu les essais courts, mais la recherche s'est arrêtée sans réglage "
                                  "validé par le test long.\n\nIl peut donc faire planter un jeu, de temps en temps. Les "
                                  "sécurités restent actives : tension jamais au-dessus de l'origine, limites du "
                                  "fabricant, valeurs relues après l'écriture.\n\nEn cas de souci : « Revenir aux "
                                  "réglages d'origine », ou redémarrez le PC.")
FIGEE = a_traduire("La recherche ne répond plus. Attendez un peu, ou fermez cette fenêtre : votre avancée est "
                   "sauvegardée. Rouvrez ensuite Gpu-auto-tweak, puis « Mes résultats ».")


def resume_reglage(r: Reglage) -> str:
    """Le réglage en mots courts, avec les noms de la fenêtre de réglage (« Core Clock +150 MHz »…)."""
    noms = {**CASES_PERSONNALISE["oc"], **CASES_PERSONNALISE["uv"]}
    morceaux = []
    for cle, v in r.en_dict().items():
        if cle not in noms or (v == 0 and (cle == "plafond_gpu_mhz" or cle.startswith("decalage"))):
            continue
        nom, unite, _ = noms[cle]
        valeur = f"{'+' if cle.startswith('decalage') and v > 0 else ''}{v}\u00a0{unite}"
        morceaux.append(accoler(tr(nom), valeur))
    return joindre(morceaux, " · ")


def etapes_courtes(etapes: list[Any], mode: Mode) -> list[str]:
    """Chaque étape réussie en quelques mots : ce qui a changé depuis l'étape d'avant, et son gain mesuré
    (« Memory Clock +500 MHz (+3 %) ») ; en mode 3, la consommation et la température (« −15 W, −2 °C »)."""
    textes: list[str] = []
    precedent: dict[str, int] = {}
    for e in etapes:
        valeurs = e.mesure.en_dict()
        change = {k: x for k, x in valeurs.items() if precedent.get(k) != x}
        precedent = valeurs
        nom = resume_reglage(Reglage(change)) or resume_reglage(e.mesure)
        if mode == Mode.UV:
            ecarts = (5 * math.ceil((e.watts or 0) / 5), "W"), (math.ceil(e.degres or 0), "°C")
            mesure = liste(f"{resultats._signe(x)}\u00a0{unite}" for x, unite in ecarts if x)
        else:
            mesure = pourcent(resultats._signe(math.floor(e.perf_pct))) if e.perf_pct and e.perf_pct >= 1 else ""
        textes.append(accoler(nom, f"({mesure})") if mesure else nom)
    return textes


STABLES_MONTRES = 6  # les derniers réglages stables listés sur l'écran de recherche


def texte_stables(avancee: Any) -> str:
    """Les réglages stables de la recherche, un par ligne, avec les chiffres exacts mesurés (score, watts,
    degrés, nombre d'essais) ; le dernier est le plus poussé qui a tenu."""
    essais = trn("{n} essai fait", "{n} essais faits", avancee.essais)
    if not avancee.etapes:
        return tr("Aucun pour l'instant ({essais}).", essais=essais)
    lignes = []
    cache = len(avancee.etapes) - STABLES_MONTRES
    if cache > 0:
        lignes.append(trn("… {n} réglage stable plus tôt", "… {n} réglages stables plus tôt", cache))
    for i, e in enumerate(avancee.etapes[-STABLES_MONTRES:]):
        dernier = i == min(STABLES_MONTRES, len(avancee.etapes)) - 1
        note = (tr("(test long réussi : le réglage retenu)") if dernier and e.test_long
                else tr("(test long réussi)") if e.test_long else tr("(le dernier trouvé, le plus poussé)") if dernier
                else "")
        marque = "✔" if not dernier else "⬅" if active().droite_a_gauche else "➜"
        lignes.append(f"{marque} " + joindre([resume_reglage(e.mesure) or tr("réglage d'origine"), e.precis()], " — ")
                      + (f"   {note}" if note else ""))
    lignes.append(tr("({stables}, {essais}.)", essais=essais, stables=trn(
        "{n} réglage stable", "{n} réglages stables", len(avancee.etapes))))
    return "\n".join(lignes)


TEXTE_CASE_DEMARRAGE = a_traduire("Garder mon réglage après un redémarrage du PC")
AIDE_CASE_DEMARRAGE = a_traduire("Cochée : le réglage appliqué est remis tout seul à chaque démarrage de Windows "
                                 "(sauf après un plantage ou une mise à jour du pilote). Décochée : il disparaît au "
                                 "redémarrage.")

TEXTE_CASE_PILOTE = a_traduire("Même après une mise à jour du pilote")
AIDE_CASE_PILOTE = a_traduire("Cochée : après une mise à jour du pilote de la carte, le réglage est remis quand même (même "
                              "carte seulement). Décochée : il est retiré par sécurité, et une notification vous le "
                              "dit.")
ATTENTION_PILOTE = a_traduire("Un nouveau pilote peut changer la façon dont la carte réagit : un réglage stable avec "
                              "l'ancien pilote peut ne plus l'être tout à fait.\n\nPar défaut, Gpu-auto-tweak retire "
                              "donc le réglage après une mise à jour et vous propose de le revalider. Si vous cochez "
                              "cette case, il le remettra quand même (toujours avec les sécurités : limites du "
                              "nouveau pilote, valeurs relues, rien après un plantage), et une notification vous le "
                              "dira.\n\nEn cas de souci dans un jeu : « Revenir aux réglages d'origine », ou relancez "
                              "un test.")

TEXTE_PERSONNALISE = a_traduire("Vous connaissez déjà vos valeurs d'overclocking ou d'undervolting (une ancienne "
                                "recherche, un réglage fait ailleurs) ? Entrez-les vous-même : elles sont appliquées "
                                "sans test.")
ATTENTION_PERSONNALISE = a_traduire("Ce réglage n'a pas été testé par Gpu-auto-tweak sur votre carte.\n\nTrop poussé, "
                                    "il peut faire planter un jeu, afficher un écran noir quelques secondes ou "
                                    "redémarrer le pilote graphique. Les sécurités restent actives : tension jamais "
                                    "au-dessus de l'origine, limites du fabricant, valeurs relues après "
                                    "l'écriture.\n\nEn cas de souci : « Revenir aux réglages d'origine », ou "
                                    "redémarrez le PC.")
APPLIQUER_QUAND_MEME = 0
MODIFIER_AVANT = 1


@functools.cache
def _polices_embarquees() -> tuple[str, ...]:
    """Une seule fois : chaque ajout fait recalculer toutes les fenêtres. Par leur contenu : ouvert par Windows, le
    fichier ne pourrait plus être remplacé par une mise à jour."""
    ajoutees = [QFontDatabase.addApplicationFontFromData(f.read_bytes()) for f in sorted(POLICES.glob("*.ttf"))]
    return tuple(nom for i in ajoutees if i >= 0 for nom in QFontDatabase.applicationFontFamilies(i))


def charger_polices() -> tuple[str, str]:
    """(texte, titres), en listes de polices pour le thème : Titillium Web et Chakra Petch (licence OFL,
    donnees/polices), ou la police de Windows de la langue quand elles n'ont pas son écriture."""
    familles = _polices_embarquees()
    systeme = active().polices
    texte = [*systeme, *([POLICE_TEXTE] if POLICE_TEXTE in familles else []), "Segoe UI"]
    titres = [*([POLICE_TITRES] if POLICE_TITRES in familles else []), *texte]
    return tuple(", ".join(f'"{f}"' for f in dict.fromkeys(x)) for x in (texte, titres))  # type: ignore[return-value]


def theme(polices: tuple[str, str]) -> str:
    police, titres = polices
    espace = 0 if active().lettres_liees else 1
    t = f"""
    QMainWindow, QWidget#fond {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #0d0816, stop:0.55 #160c26, stop:1 #200b1c); }}
    QWidget {{ color: #ece6ff; font-family: {police}; font-size: 15px; }}
    QStackedWidget, QTabWidget > QWidget, QWidget#page {{ background: transparent; }}
    QLabel#carte_gpu, QLabel#question, QLabel#titre, QLabel#sous_titre, QLabel#titre_mode, QLabel#gains,
    QPushButton#lancer, QTabBar::tab {{ font-family: {titres}; }}
    QLabel#carte_gpu {{ font-size: 26px; font-weight: 700; color: #ffffff; }}
    QLabel#info {{ color: #9a8fb8; }}
    QLabel#question, QLabel#titre {{ font-size: 21px; font-weight: 700; color: #c07bff; }}
    QLabel#discret {{ color: #9a8fb8; }}
    QLabel#communaute {{ color: #7fd8ff; font-weight: 600; }}
    QLabel#alerte {{ color: #ffb347; }}
    QLabel#effet_nom {{ color: #9a8fb8; }}
    QLabel#effet {{ color: #ffffff; font-weight: 600; }}
    QLabel#gains {{ color: #ffffff; font-size: 19px; font-weight: 700; }}
    QFrame#carte, QFrame#panneau {{ background: rgba(255, 255, 255, 0.04); border: 2px solid #2c2140;
        border-radius: 16px; }}
    QFrame#barre_bas {{ background: rgba(0, 0, 0, 0.25); border-top: 1px solid #2c2140; }}
    QPushButton#nouvelle_version {{ border: none; color: white; background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #ff2e4d, stop:1 #ff8a1f); }}
    QTabWidget::pane {{ border: none; }}
    QTabBar {{ background: transparent; }}
    QTabBar::tab {{ background: transparent; color: #9a8fb8; padding: 8px 18px; margin-right: 6px; border: none;
        border-bottom: 2px solid transparent; font-size: 16px; font-weight: 600; }}
    QTabBar::tab:selected {{ color: #ffffff; border-bottom: 2px solid #ff8a1f; }}
    QTabBar::tab:hover {{ color: #ece6ff; }}
    QPushButton {{ background: #1f1630; border: 1px solid #3a2c55; border-radius: 10px; padding: 8px 16px;
        color: #ece6ff; font-weight: 600; }}
    QPushButton:hover {{ border-color: #c07bff; background: #2a1d42; }}
    QPushButton:disabled {{ color: #5e5478; border-color: #2a2238; background: #16101f; }}
    QPushButton#arret {{ background: #ff2e4d; border: none; font-weight: 700; color: white; }}
    QPushButton#arret:disabled {{ background: #2a1420; color: #6e5262; }}
    QScrollArea#defil, QWidget#page {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle {{ background: #3a2c55; border-radius: 3px; min-height: 30px; min-width: 30px; }}
    QScrollBar::handle:hover {{ background: #6b5a8f; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; height: 0px; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QPushButton#lien {{ background: transparent; border: none; color: #c07bff; text-decoration: underline; }}
    QPushButton#info {{ background: transparent; color: #c07bff; border: 2px solid #6b5a8f; border-radius: 11px;
        min-width: 18px; max-width: 18px; min-height: 18px; max-height: 18px; padding: 0; font-weight: 700; }}
    QPushButton#info:hover {{ border-color: #c07bff; color: #ffffff; }}
    QCheckBox#case_demarrage {{ color: #ece6ff; font-weight: 600; spacing: 10px; }}
    QCheckBox#case_demarrage:disabled {{ color: #5e5478; }}
    QCheckBox#case_demarrage::indicator {{ width: 20px; height: 20px; border-radius: 5px; border: 2px solid #6b5a8f;
        background: #1f1630; }}
    QCheckBox#case_demarrage::indicator:hover {{ border-color: #c07bff; }}
    QCheckBox#case_demarrage::indicator:checked {{ border-color: #ff8a1f; image: url("{ICONES.as_posix()}/coche.png");
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff2e4d, stop:1 #ff8a1f); }}
    QCheckBox#case_demarrage::indicator:disabled {{ border-color: #2a2238; background: #16101f; }}
    QCheckBox#case_demarrage::indicator:checked:disabled {{ background: #3a2c55; border-color: #3a2c55; }}
    QRadioButton#niveau {{ color: #ffffff; font-size: 17px; font-weight: 700; spacing: 10px; padding-top: 6px; }}
    QRadioButton#niveau:disabled {{ color: #5e5478; }}
    QRadioButton#niveau::indicator {{ width: 16px; height: 16px; border-radius: 10px; border: 2px solid #6b5a8f;
        background: #1f1630; }}
    QRadioButton#niveau::indicator:hover {{ border-color: #c07bff; }}
    QRadioButton#niveau::indicator:checked {{ border-color: #ff8a1f; background: qradialgradient(cx:0.5, cy:0.5,
        radius:0.5, fx:0.5, fy:0.5, stop:0 #ff8a1f, stop:0.55 #ff8a1f, stop:0.6 #1f1630, stop:1 #1f1630); }}
    QRadioButton#niveau::indicator:disabled {{ border-color: #2a2238; background: #16101f; }}
    QProgressBar {{ background: #1f1630; border: none; border-radius: 6px; max-height: 12px; }}
    QProgressBar::chunk {{ border-radius: 6px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8f45ff, stop:0.5 #ff2e4d, stop:1 #ff8a1f); }}
    QLabel#bulle {{ background: #1f1630; color: #ece6ff; border: 1px solid #8f45ff; border-radius: 10px;
        padding: 12px 14px; font-weight: 400; }}
    QLabel#repere {{ background: #1f1630; color: #ffffff; border: 3px solid #ff8a1f; border-radius: 16px;
        padding: 12px; font-size: 22px; font-weight: 700; }}
    QToolTip {{ background: #1f1630; color: #ece6ff; border: 1px solid #8f45ff; }}
    QLabel#nom_reglage {{ color: #c9bfe6; font-size: 13px; font-weight: 700; letter-spacing: {espace}px; }}
    QSlider::groove:horizontal {{ height: 6px; background: #2a2238; border-radius: 3px; }}
    QSlider::sub-page:horizontal {{ border-radius: 3px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8f45ff, stop:1 #ff8a1f); }}
    QSlider::handle:horizontal {{ background: #ece6ff; width: 16px; margin: -6px 0; border-radius: 8px; }}
    QDialog, QMessageBox {{ background: #160c26; }}
    QSpinBox {{ background: #1f1630; color: #ece6ff; border: 1px solid #3a2c55; border-radius: 6px;
        padding: 4px 8px; }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 20px; border: none; }}
    QSpinBox::up-arrow {{ image: url("{ICONES.as_posix()}/fleche_haut.png"); width: 10px; height: 6px; }}
    QSpinBox::down-arrow {{ image: url("{ICONES.as_posix()}/fleche_bas.png"); width: 10px; height: 6px; }}
    QComboBox {{ background: #1f1630; color: #ece6ff; border: 1px solid #3a2c55; border-radius: 8px;
        padding: 8px 14px; font-weight: 600; combobox-popup: 0; }}
    QComboBox:hover {{ border-color: #c07bff; }}
    QComboBox::drop-down {{ width: 30px; border: none; }}
    QComboBox::down-arrow {{ image: url("{ICONES.as_posix()}/fleche_bas.png"); width: 10px; height: 6px; }}
    QComboBox QAbstractItemView {{ background: #1f1630; color: #ece6ff; border: 1px solid #3a2c55; outline: none;
        padding: 4px; selection-background-color: #8f45ff; selection-color: white; }}
    """
    for m, (c1, c2) in COULEURS.items():
        t += f"""
    QFrame#carte[mode="{m.value}"] {{ border-color: {c1}; }}
    QLabel#sous_titre[mode="{m.value}"] {{ color: {c2}; font-size: 13px; font-weight: 700;
        letter-spacing: {2 * espace}px; }}
    QLabel#titre_mode[mode="{m.value}"], QLabel#titre[mode="{m.value}"] {{ color: {c1}; font-size: 22px;
        font-weight: 700; }}
    QPushButton#lancer[mode="{m.value}"] {{ border: none; color: white; font-size: 17px; font-weight: 700;
        padding: 12px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c1}, stop:1 {c2}); }}
    QPushButton#lancer[mode="{m.value}"]:hover {{ background: {c2}; }}
    QPushButton#lancer[mode="{m.value}"]:disabled {{ background: #2a2238; color: #5e5478; }}
    """
    return t


LARGEUR_CONFORT = 1030  # aucune page n'est plus large que cela, dans aucune langue


def taille_initiale() -> tuple[int, int]:
    """La fenêtre s'ouvre assez grande pour tout montrer sans défiler, sans dépasser l'écran (agrandissement de
    Windows à 125 ou 150 % compris)."""
    from PySide6.QtGui import QGuiApplication

    ecran = QGuiApplication.primaryScreen()
    if ecran is None:
        return 1280, 860
    zone = ecran.availableGeometry()
    return min(1320, int(zone.width() * 0.95)), min(900, int(zone.height() * 0.95))


def _carte_mode(mode: Mode) -> tuple[QFrame, QVBoxLayout]:
    cadre = QFrame()
    cadre.setObjectName("carte")
    cadre.setProperty("mode", mode.value)
    v = QVBoxLayout(cadre)
    v.setContentsMargins(20, 18, 20, 18)
    v.setSpacing(10)
    v.addWidget(_label(tr(SOUS_TITRES[mode]), "sous_titre", mode))
    v.addWidget(_label(tr(resultats.TITRES[mode]), "titre_mode", mode))
    return cadre, v


def _label(texte: str, nom: str = "", mode: Mode | None = None, retour: bool = True) -> QLabel:
    lab = QLabel(texte)
    lab.setTextFormat(Qt.TextFormat.PlainText)  # nom de carte, raison d'un arrêt : affichés tels quels
    if nom:
        lab.setObjectName(nom)
    if mode is not None:
        lab.setProperty("mode", mode.value)
    lab.setWordWrap(retour)
    if active().droite_a_gauche:  # même un texte sans lettre arabe (« GeForce RTX 5070 »)
        lab.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
    return lab


def _bouton(texte: str, nom: str = "", mode: Mode | None = None) -> QPushButton:
    b = QPushButton(texte)
    if nom:
        b.setObjectName(nom)
    if mode is not None:
        b.setProperty("mode", mode.value)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class PetitI(QPushButton):
    """Petit « i » : l'explication s'affiche dans une bulle au-dessus, tant que la souris reste dessus (demande de
    l'utilisateur, 31/12/2026). Avec le clavier ou un écran tactile : en y arrivant avec Tab, ou en appuyant dessus."""

    LARGEUR, ECART = 360, 8

    def __init__(self, nom: str, texte: str) -> None:
        super().__init__("i")
        self.setObjectName("info")
        self.setAccessibleName(nom)
        self.setAccessibleDescription(texte)
        # La fenêtre est transparente (coins arrondis) : Qt n'y dessine aucun fond, c'est le texte dedans qui a le sien.
        self.bulle = QWidget(self, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.bulle.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.bulle.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.explication = _label(texte, "bulle")
        v = QVBoxLayout(self.bulle)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.explication)
        self.clicked.connect(self.montrer)

    def montrer(self) -> None:
        self.explication.ensurePolished()
        self.bulle.setFixedSize(self.LARGEUR, self.explication.heightForWidth(self.LARGEUR))
        ecran, coin = self.screen().availableGeometry(), self.mapToGlobal(QPoint(0, 0))
        x = coin.x() + (self.width() - self.bulle.width()) // 2
        y = coin.y() - self.bulle.height() - self.ECART
        if y < ecran.top():  # pas la place au-dessus
            y = coin.y() + self.height() + self.ECART
        self.bulle.move(max(ecran.left(), min(x, ecran.right() + 1 - self.bulle.width())), y)
        self.bulle.show()

    def event(self, e: QEvent) -> bool:
        if e.type() == QEvent.Type.Enter:
            self.montrer()
        elif e.type() in (QEvent.Type.Leave, QEvent.Type.Hide, QEvent.Type.FocusOut, QEvent.Type.WindowDeactivate):
            self.bulle.hide()
        return super().event(e)

    def focusInEvent(self, e: QFocusEvent) -> None:
        super().focusInEvent(e)
        if e.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self.montrer()


class BarreBas(QFrame):
    """Barre du bas, sur une ligne. Fenêtre trop étroite pour la langue (grec, russe, petit écran agrandi à 125 ou
    150 %) : les cases passent l'une sous l'autre, au lieu d'empêcher la fenêtre de tenir dans l'écran."""

    ECART = 18

    def __init__(self, avant: QWidget, cases: list[QCheckBox], apres: QWidget) -> None:
        super().__init__()
        self.setObjectName("barre_bas")
        self._bouts, self._cases = (avant, apres), cases
        h = QHBoxLayout(self)
        h.setContentsMargins(24, 10, 24, 10)
        h.setSpacing(0)
        self._rang = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        for c in cases:
            self._rang.addWidget(c)
        h.addWidget(avant)
        h.addSpacing(self.ECART)
        h.addLayout(self._rang)
        h.addSpacing(self.ECART)
        h.addStretch(1)
        h.addWidget(apres)
        self._ranger(True)

    def _largeur(self, une_ligne: bool) -> int:
        cases = [c.sizeHint().width() for c in self._cases]
        milieu = sum(cases) + self.ECART * (len(cases) - 1) if une_ligne else max(cases)
        return 48 + sum(w.sizeHint().width() for w in self._bouts) + 2 * self.ECART + milieu

    def _ranger(self, une_ligne: bool) -> None:
        sens = QBoxLayout.Direction.LeftToRight if une_ligne else QBoxLayout.Direction.TopToBottom
        self._rang.setSpacing(self.ECART if une_ligne else 8)
        if self._rang.direction() != sens:
            self._rang.setDirection(sens)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 — nom imposé par Qt
        return QSize(self._largeur(False), super().minimumSizeHint().height())

    def resizeEvent(self, e: QResizeEvent) -> None:  # noqa: N802 — nom imposé par Qt
        super().resizeEvent(e)
        self._ranger(self.width() >= self._largeur(True))


class ListeLangues(QComboBox):
    """La molette fait défiler la page, elle ne change pas la langue par surprise."""

    def showPopup(self) -> None:  # noqa: N802 — nom imposé par Qt
        super().showPopup()  # Qt y cache la barre de défilement : rien ne dirait qu'il y a d'autres langues plus bas
        self.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)

    def wheelEvent(self, e: QWheelEvent) -> None:  # noqa: N802 — nom imposé par Qt
        e.ignore()


def _vider(lay: Any) -> None:
    while lay.count():
        item = lay.takeAt(0)
        if item.widget() is not None:
            item.widget().deleteLater()
        elif item.layout() is not None:
            _vider(item.layout())


ROUVRIR_NAVIGATEUR = a_traduire("Fermez complètement votre navigateur, puis rouvrez-le maintenant : sinon, il reste sur la "
                                "carte graphique et les essais sont refaits.")
TEXTE_PARTAGE = a_traduire("La page GitHub s'ouvre dans votre navigateur, déjà remplie. Connectez-vous à GitHub "
                           "(compte gratuit), puis validez avec le bouton vert en bas de la page.\n\nSeuls la carte, "
                           "le mode, ces chiffres et la version du logiciel sont partagés. Ils seront publics, avec "
                           "votre pseudo GitHub.")


def _chiffres(r: communaute.Resume) -> str:
    t = [tr("{gain}\u00a0% de performances", gain=resultats.signe_precis(r.performances))]
    if r.temperature is not None:
        t.append(f"{resultats.signe_precis(r.temperature)}\u00a0°C")
    if r.consommation is not None:
        t.append(f"{resultats.signe_precis(r.consommation, 0)}\u00a0W")
    return liste(t)


def texte_communaute(r: communaute.Resume | None) -> str:
    if r is None:
        return tr("Communauté : aucun partage pour cette carte.")
    return trn("Communauté ({n} partage, même carte) : {chiffres}",
               "Communauté ({n} partages, même carte) : {chiffres}", r.nombre, chiffres=_chiffres(r))


class _Verification(QObject):
    """La question à GitHub, dans un fil « daemon » : fermer la fenêtre n'attend jamais le réseau."""

    fini = Signal(bool, object)

    def lancer(self, verifier: Callable[[], tuple[bool, Any]]) -> None:
        def travail() -> None:
            reponse = verifier()
            try:
                self.fini.emit(*reponse)
            except RuntimeError:  # fenêtre fermée entre-temps
                pass

        threading.Thread(target=travail, daemon=True).start()


class FenetreAccueil(QMainWindow):
    def __init__(self, dossier: Path | None = None, confirmer: Callable[[str], bool] | None = None,
                 choisir: Choisir | None = None, informer: Informer | None = None,
                 carte: Any = None, taches: Executer | None = None, saisir: Saisir | None = None,
                 lire_communaute: Callable[[], tuple[bool, Any]] | None = None,
                 eteindre: extinction.Eteindre | None = None,
                 quitter: Callable[[], None] = lambda: os._exit(1), installateur: Any = None,
                 navigateurs: Navigateurs | None = None,
                 ecrans: Callable[[], list[Ecran]] | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Gpu-auto-tweak")
        self.dossier = dossier or dossier_defaut() / "demonstration"
        self.confirmer = confirmer or self._confirmer_dialogue
        self.choisir = choisir or self._choisir_dialogue
        self.informer = informer or self._informer_dialogue
        self.saisir = saisir or self._saisir_dialogue
        self.carte = carte or CarteDemo(self.dossier)  # la vraie carte : CarteReelle (édition publiée)
        # schtasks : seulement sur la vraie carte ; en simulation, l'accord est noté sans tâche Windows.
        self.taches = taches
        self.fil: QThread | None = None
        self.travailleur: Any = None
        self.resultat: Any = None
        self.mode_en_cours: Mode | None = None
        # Résultats partagés sur GitHub : seulement sur la vraie carte (jamais un résultat simulé).
        self.lire_communaute = lire_communaute
        self.partages: list[communaute.Partage] | None = None
        self.communaute_demandee = False
        self.labels_communaute: dict[Mode, QLabel] = {}
        # « Éteindre le PC quand c'est fini » : seulement sur la vraie carte (None : pas de case).
        self.eteindre = eteindre
        self.boite_extinction: QMessageBox | None = None
        # Moteur figé (pilote de la carte qui ne rend plus la main) : ni « Pause » ni « Arrêter » ne peuvent agir.
        self.quitter = quitter
        # Navigateurs sur la puce du processeur : seulement sur la vraie carte (None : pas de case).
        self.navigateurs = navigateurs
        # Écrans branchés, pour choisir celui des tests : seulement sur la vraie carte (None : pas de menu).
        self.ecrans = ecrans
        self.ecrans_ouverts = False  # menu déplié, gardé si la langue change
        self.nom_carte_ecrans = ""  # la carte à régler, retenue pour le menu des écrans pendant une recherche
        self.figee = False
        self.dernier_signe: int | None = None
        self.tours_sans_signe = 0
        self.etape_avant = ""
        self.minuteur_signe = QTimer(self)
        self.minuteur_signe.timeout.connect(self._surveiller_signe)
        self.avant_muette = ""  # l'étape affichée avant « La carte ne répond pas… »
        self.avant_froid = ""  # et avant « La carte refroidit… »
        self.arret_voulu = False  # « Pause », « Arrêter » ou fenêtre fermée pendant cette recherche
        self.windows_ferme = False  # Windows s'éteint ou redémarre : la recherche reprendra à la prochaine session
        # Mise à jour directe : seulement dans le logiciel installé (None : le navigateur télécharge l'installateur).
        self.installateur = installateur
        self.version_installee = __version__
        self.versions: list[mise_a_jour.Version] | None = None  # plus récentes que la nôtre ; None : pas de réponse
        self.verifier_versions: Callable[[], tuple[bool, Any]] = lambda: mise_a_jour.verifier(self.version_installee)
        self.versions_demandees = False
        self.github_a_repondu = False
        self.betas = mise_a_jour.betas_voulues(self.dossier, __version__)  # case de l'onglet « Options »
        self.beta: mise_a_jour.Version | None = None  # à installer dans l'onglet « Options »
        self.nouvelle: mise_a_jour.Version | None = None  # vraie version, à installer en haut à droite
        self.revalidation = False
        self.verdicts_vus = False
        self.rapide = False  # cases en haut de l'accueil, gardées si la langue change
        pause = resultats.recherche_en_pause(self.dossier)  # la case montre ce que fera la recherche à reprendre
        self.refroidir = pause is not None and pause.refroidir
        # Menu « Options » du mode 1, gardé si la langue change
        self.coeur, self.memoire, self.undervolting, self.options_ouvertes = True, True, False, False
        self.minutes_validation = 0  # durée de la vérification longue, pour la recherche en cours
        self.en_place = True  # le réglage appliqué est encore sur la carte (relu par `_maj_barre`)
        self.courbe_manuelle: Courbe | None = None  # en cours de dessin, gardée si la langue change
        self.ventilateurs_lances = -math.inf  # quand leur programme a été lancé
        self.tests_ventilateurs = False  # le fil fait les tests des ventilateurs, pas une recherche
        self.details: FenetrePrincipale | None = None
        self.cartes_resultat: dict[Mode, dict[str, QWidget]] = {}
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.setStyleSheet(theme(charger_polices()))
        self.resize(*taille_initiale())
        self._construire()
        self.choisir_mode(Mode.OC)
        self.afficher_accueil()

    # ------------------------------------------------------------------ la carte (simulée ou vraie)
    def _avec_pilote(self, action: Callable[[Any], tuple[bool, str]]) -> tuple[bool, str]:
        """Une carte qui ne répond pas (son pilote redémarre), un disque plein : (Faux, la raison), comme un refus."""
        try:
            return self.carte.avec_pilote(action)
        except CarteMuette as e:
            return False, tr(MUETTE, erreur=e)
        except OSError as e:
            return False, tr(DISQUE_PLEIN, erreur=e)

    def _en_cours(self) -> bool:
        return self.fil is not None and self.fil.isRunning() and self.resultat is None

    def _ecrire(self, action: Callable[[Any], tuple[bool, str]]) -> tuple[bool, str]:
        """Une action qui écrit un réglage : jamais pendant une recherche, ici ou dans une autre fenêtre (reprise
        automatique)."""
        if self._en_cours():
            return False, tr("Une recherche est en cours : mettez-la en pause ou attendez la fin. Rien n'a été "
                             "modifié.")
        cle = verrou.Verrou(self.dossier)
        if not cle.prendre():
            return False, tr(verrou.OCCUPE)
        try:
            return self._avec_pilote(lambda p: (GardePuissance(p, self.dossier).remettre(), action(p))[1])
        finally:
            cle.rendre()

    def _identifier(self) -> Any:
        return self.carte.identifier()

    # ------------------------------------------------------------------ à l'ouverture (une seule fois)
    def ouverture(self, verifier: Callable[[], tuple[bool, Any]] | None = None) -> None:
        """Appelée une fois, fenêtre affichée : cherche une nouvelle version, puis retrouve les paramètres."""
        self.verifier_versions = verifier or self.verifier_versions
        self.chercher_versions()
        if resultats.essai_reste(self.dossier):  # refusé si une autre fenêtre, ou la reprise, s'en occupe déjà
            self._ecrire(lambda p: resultats.remettre_interrompue(p, self.dossier))
        self.retrouver_parametres()
        if lire_choix(self.dossier).actif:
            self.ventilateurs_lances = time.monotonic()
        with contextlib.suppress(OSError):
            self.carte.relancer_ventilateurs()
        if (self.dossier / FICHIER_PUISSANCE).exists():  # tests des ventilateurs coupés net (PC planté)
            self._ecrire(lambda p: (True, ""))
        texte = extinction.reprendre_fin(self.dossier)
        if texte:
            self.informer(tr("Recherche finie, puis PC éteint"), texte)

    def chercher_versions(self) -> None:
        """À l'ouverture, puis seulement si l'utilisateur le demande dans l'onglet « Options »."""
        if self.versions_demandees:
            return
        self.versions_demandees = True
        self._verification = _Verification()
        self._verification.fini.connect(self._versions_lues)
        self._verification.lancer(self.verifier_versions)
        self.panneau_betas.afficher()

    def _versions_lues(self, repondu: bool, versions: Any) -> None:
        self.versions_demandees = False
        if repondu:
            self.versions = versions
        self.github_a_repondu = repondu
        self.nouvelle = mise_a_jour.a_proposer(self.versions or [])
        self._maj_betas()

    def choisir_betas(self, oui: bool) -> None:
        self.betas = oui
        with contextlib.suppress(OSError):  # disque plein : gardé jusqu'à la fermeture
            mise_a_jour.garder_betas(self.dossier, oui)
        self._maj_betas()

    def _maj_betas(self) -> None:
        self.beta = mise_a_jour.beta_a_proposer(self.versions or []) if self.betas else None
        self._maj_version()
        self.panneau_betas.afficher()

    def _maj_version(self) -> None:
        self.version.setVisible(self.nouvelle is None)
        self.b_version.setVisible(self.nouvelle is not None)
        if self.nouvelle is not None:
            self.b_version.setText(tr("Nouvelle version {version} : installer", version=self.nouvelle.nom))
        else:
            self.version.setText(tr("Version {version} · à jour", version=__version__)
                                 if self.github_a_repondu and self.beta is None
                                 else tr("Version {version}", version=__version__))

    def installer_version(self, v: mise_a_jour.Version) -> None:
        """Un clic : téléchargée, vérifiée et installée pendant que la fenêtre reste ouverte, puis la nouvelle version
        prend sa place. Impossible (logiciel non installé, empreinte absente) : l'installateur s'ouvre dans le
        navigateur."""
        if self.fil is not None and self.fil.isRunning():
            self.informer(tr("Nouvelle version"), tr("Une recherche est en cours : mettez-la en pause ou attendez la "
                                                     "fin avant d'installer la nouvelle version."))
            return
        if self.installateur is None or not v.empreinte:
            self._telecharger_au_navigateur(v)
            return
        cle = verrou.Verrou(self.dossier)  # aucune recherche ne démarre pendant la mise à jour
        if not cle.prendre():
            self.informer(tr("Nouvelle version"), tr(verrou.OCCUPE))
            return
        try:
            fin = mettre_a_jour(self, v, self.installateur)
        finally:
            cle.rendre()
        if fin is Fin.OUVERTE:
            if self.details is not None:
                self.details.close()
            self.close()
            return
        if fin is not Fin.ANNULEE:  # l'installateur a arrêté le programme qui suit la courbe
            with contextlib.suppress(OSError):
                self.carte.relancer_ventilateurs()
        if fin is Fin.A_ROUVRIR:
            self.informer(tr("Mise à jour"), tr(A_ROUVRIR))
        elif fin is Fin.RATEE and self.choisir(tr("Mise à jour non installée"), tr(MISE_A_JOUR_RATEE),
                                               [tr("Télécharger avec le navigateur")]) == 0:
            self._telecharger_au_navigateur(v)

    def _telecharger_au_navigateur(self, v: mise_a_jour.Version) -> None:
        self._ouvrir_adresse(v.installateur)
        self.informer(tr("Nouvelle version"), tr("Le téléchargement s'ouvre dans votre navigateur. Fermez "
                                                 "Gpu-auto-tweak, puis lancez le fichier téléchargé : il remplace "
                                                 "l'ancienne version, sans rien désinstaller. Vos résultats, votre "
                                                 "réglage et vos cases cochées sont gardés."))

    # ------------------------------------------------------------------ résultats de la communauté
    def _demander_communaute(self) -> None:
        """Une seule fois par ouverture de la fenêtre, jamais pendant une recherche."""
        if (self.lire_communaute is None or self.communaute_demandee
                or self.fil is not None and self.fil.isRunning()):
            return
        self.communaute_demandee = True
        self._lecture_communaute = _Verification()
        self._lecture_communaute.fini.connect(self._communaute_lue)
        self._lecture_communaute.lancer(self.lire_communaute)

    def _communaute_lue(self, repondu: bool, partages: Any) -> None:
        if not repondu:
            self.communaute_demandee = False  # hors ligne : nouvel essai à la prochaine visite de l'onglet
            return
        self.partages = partages
        self._maj_communaute()

    def _maj_communaute(self) -> None:
        if self.partages is None:
            return
        carte = self._identifier().nom
        for m, lab in self.labels_communaute.items():
            lab.setText(texte_communaute(communaute.resumer(self.partages, carte, m)))
            lab.show()

    def _label_communaute(self, m: Mode) -> QLabel:
        self.labels_communaute[m] = _label("", "communaute")
        self.labels_communaute[m].hide()
        return self.labels_communaute[m]

    def partager(self, r: resultats.ResultatMode) -> None:
        perf, degres, watts = r.chiffres()
        if perf is None:
            return
        chiffres = communaute.Resume(1, perf, degres, watts)
        if self.choisir(tr("Partager mon résultat"), tr(
                "{carte}, mode {numero} : {chiffres}.", carte=r.carte, numero=NUMEROS[r.mode],
                chiffres=_chiffres(chiffres)) + "\n" + resume_reglage(r.reglage) + "\n\n" + tr(TEXTE_PARTAGE), [tr("Ouvrir GitHub")]) != 0:
            return
        self._ouvrir_adresse(communaute.adresse_partage(r.carte, r.mode, perf, degres, watts, __version__,
                                                        r.reglage.en_dict()))

    def _ouvrir_adresse(self, adresse: str) -> None:
        QDesktopServices.openUrl(QUrl(adresse))

    def retrouver_parametres(self) -> None:
        """Mise à jour : la tâche de démarrage est refaite pour la version installée. Réinstallation après une
        désinstallation : le réglage d'avant est proposé (la carte est revenue à l'origine entre-temps)."""
        if resultats.au_demarrage(self.dossier):
            if self.taches is not None:
                tache_demarrage.creer_tache(self.dossier.parent, self.taches)
            return
        try:
            t = resultats.retrouver_avant(self.dossier, self._identifier())
        except OSError:
            return
        if t is None:
            return
        if t.applique:
            textes = [tr("Avant la désinstallation, ce réglage était appliqué :\n{reglage}",
                         reglage=resume_reglage(t.reglage))]
            if t.demarrage:
                textes.append(tr("Il était remis à chaque démarrage de Windows : ce sera de nouveau le cas."))
            if not t.meme_pilote:
                textes.append(tr("Attention : le pilote de la carte a changé depuis. Le réglage peut être devenu "
                                 "instable (jeu qui plante, écran noir)."))
            textes.append(tr("Le remettre ?"))
            if self.choisir(tr("Votre réglage a été retrouvé"), "\n\n".join(textes), [tr("Remettre mon réglage")]) != 0:
                return
            ok, motif = self._ecrire(lambda p: resultats.remettre(p, self.dossier, t))
            if not ok:
                self.informer(tr("Non appliqué"), motif)
                return
        if t.demarrage:
            message = self._activer_demarrage()
            if resultats.preference_demarrage(self.dossier):
                resultats.noter_maj_pilote(self.dossier, t.maj_pilote)
            elif t.applique:
                self.informer(tr("Garder après un redémarrage"), message)
        self._maj_barre()

    # ------------------------------------------------------------------ construction
    def _construire(self) -> None:
        self.cartes_resultat, self.labels_communaute = {}, {}  # ceux d'une fenêtre refaite n'existent plus
        central = QWidget()
        central.setObjectName("fond")
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        barre = QFrame()
        barre.setObjectName("barre")
        h = QHBoxLayout(barre)
        h.setContentsMargins(24, 14, 24, 14)
        self.nom_carte = _label("", "carte_gpu", retour=False)
        self.info = _label("", "info", retour=False)
        h.addWidget(self.nom_carte)
        h.addSpacing(18)
        h.addWidget(self.info)
        h.addStretch(1)
        self.version = _label("", "info", retour=False)
        self.b_version = _bouton("", "nouvelle_version")
        self.b_version.clicked.connect(lambda: self.nouvelle and self.installer_version(self.nouvelle))
        h.addWidget(self.version)
        h.addWidget(self.b_version)
        v.addWidget(barre)

        self.onglets = QTabWidget()
        self.onglets.setDocumentMode(True)
        self.onglets.tabBar().setDrawBase(False)
        self.pages = QStackedWidget()
        self.page_accueil = self._page_accueil()
        self.page_recherche = self._page_recherche()
        # Chaque page défile si la fenêtre est trop petite (écran en 125 ou 150 %) : sans cela, Qt écrase les
        # textes sur plusieurs lignes et ils se chevauchent (vu sur le PC, 21/12/2026).
        self._defil: dict[QWidget, QScrollArea] = {}
        for p in (self.page_accueil, self.page_recherche):
            self.pages.addWidget(self._defilant(p))
        self.page_resultats = QWidget()
        lr = QVBoxLayout(self.page_resultats)
        lr.setContentsMargins(24, 20, 24, 20)
        self.page_carte = QWidget()
        lc = QVBoxLayout(self.page_carte)
        lc.setContentsMargins(24, 20, 24, 20)
        panneau = QFrame()
        panneau.setObjectName("panneau")
        self.grille_carte = QGridLayout(panneau)
        self.grille_carte.setContentsMargins(24, 20, 24, 20)
        self.grille_carte.setHorizontalSpacing(30)
        self.grille_carte.setVerticalSpacing(10)
        lc.addWidget(panneau)
        lc.addStretch(1)
        self.onglets.addTab(self.pages, tr("Réglage automatique"))
        self.onglets.addTab(self._defilant(self.page_resultats), tr("Mes résultats"))
        self.onglets.addTab(self._defilant(self.page_carte), tr("Ma carte"))
        self.page_ventilateurs = PageVentilateurs(self)
        self.onglets.addTab(self._defilant(self.page_ventilateurs), tr("Ventilateurs"))
        self.page_options = self._page_options()
        self.onglets.addTab(self._defilant(self.page_options), tr("Options"))
        self.onglets.currentChanged.connect(self._onglet)
        v.addWidget(self.onglets, 1)

        self.b_origine = _bouton(tr("Revenir aux réglages d'origine"))
        self.b_origine.clicked.connect(self.revenir_origine)
        self.case_demarrage = QCheckBox(tr(TEXTE_CASE_DEMARRAGE))
        self.case_demarrage.setObjectName("case_demarrage")
        self.case_demarrage.clicked.connect(self.garder_au_demarrage)
        self.case_pilote = QCheckBox(tr(TEXTE_CASE_PILOTE))
        self.case_pilote.setObjectName("case_demarrage")
        self.case_pilote.setToolTip(tr(AIDE_CASE_PILOTE))
        self.case_pilote.clicked.connect(self.garder_maj_pilote)
        self.b_details = _bouton(tr("Détails techniques"), "lien")
        self.b_details.clicked.connect(self.ouvrir_details)
        v.addWidget(BarreBas(self.b_origine, [self.case_demarrage, self.case_pilote], self.b_details))
        self.setCentralWidget(central)
        self._maj_version()
        if self.width() >= LARGEUR_CONFORT:  # écran plus étroit : les pages défilent aussi de côté
            v.addStrut(LARGEUR_CONFORT)

    def _defilant(self, page: QWidget) -> QScrollArea:
        """La page dans une zone qui défile : les textes gardent toujours leur hauteur, et rien n'est coupé à droite
        sur un écran très étroit."""
        zone = QScrollArea()
        zone.setObjectName("defil")
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        page.setObjectName(page.objectName() or "page")
        zone.setWidget(page)
        self._defil[page] = zone
        return zone

    def _page_accueil(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(24, 16, 24, 16)
        v.setSpacing(14)
        haut = QHBoxLayout()
        haut.addWidget(_label(tr("Que voulez-vous obtenir ?"), "question"), 1)
        self.case_rapide = QCheckBox(tr("Recherche rapide : bien plus courte, mais vérifiée moins longtemps"))
        self.case_rapide.setObjectName("case_demarrage")
        self.case_rapide.setChecked(self.rapide)
        self.case_rapide.toggled.connect(self._choisir_rapide)
        self.case_refroidir = QCheckBox(tr("Refroidir la carte avant chaque test : plus long et plus bruyant"))
        self.case_refroidir.setObjectName("case_demarrage")
        self.case_refroidir.setChecked(self.refroidir)
        self.case_refroidir.toggled.connect(self._choisir_refroidir)
        cases = QVBoxLayout()
        cases.setSpacing(8)
        cases.addWidget(self.case_rapide)
        cases.addWidget(self.case_refroidir)
        haut.addLayout(cases)
        v.addLayout(haut)
        self.remarque_pate = RemarquePate(self)
        v.addWidget(self.remarque_pate)
        rangee = QHBoxLayout()
        rangee.setSpacing(18)
        self.boutons_mode: dict[Mode, QPushButton] = {}
        self.durees: dict[Mode, QLabel] = {}
        for m in MODES:
            cadre, c = _carte_mode(m)
            c.addWidget(_label(tr(resultats.EXPLICATIONS[m])))
            grille = QGridLayout()
            grille.setHorizontalSpacing(14)
            grille.setVerticalSpacing(4)
            for i, (nom, valeur) in enumerate(zip(LIGNES_EFFETS, resultats.EFFETS[m], strict=True)):
                grille.addWidget(_label(tr(nom), "effet_nom", retour=False), i, 0, Qt.AlignmentFlag.AlignTop)
                grille.addWidget(_label(tr(valeur), "effet"), i, 1)
            grille.setColumnStretch(1, 1)
            c.addSpacing(4)
            c.addLayout(grille)
            c.addStretch(1)
            if m == Mode.OC:
                self._menu_options(c)
            duree = _label("", "discret")
            b = _bouton(tr("LANCER"), "lancer", m)
            b.clicked.connect(lambda _=False, mode=m: self.lancer(mode))
            c.addWidget(duree)
            c.addWidget(b)
            self.boutons_mode[m] = b
            self.durees[m] = duree
            rangee.addWidget(cadre, 1)
        self._maj_options()
        v.addLayout(rangee, 1)
        v.addWidget(_label(tr(RAPPEL), "discret"))
        return page

    def _menu_options(self, c: QVBoxLayout) -> None:
        """Sous le mode 1, au-dessus de « LANCER » : un menu qui se déplie sur place, avec une case par partie de la recherche.
        Fermé, il dit ce qui est coché, si ce n'est pas le choix de départ (cœur et mémoire)."""
        self.b_options = _bouton("", "options_mode")
        self.b_options.setCheckable(True)
        self.b_options.setChecked(self.options_ouvertes)
        self.b_options.toggled.connect(self._ouvrir_options)
        self.resume_options = _label("", "discret")
        c.addWidget(self.b_options)
        c.addWidget(self.resume_options)
        self.zone_options = QFrame()
        self.zone_options.setObjectName("panneau")
        v = QVBoxLayout(self.zone_options)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(8)
        self.case_coeur, self.b_aide_coeur = self._option(v, "coeur", self.coeur, COEUR, AIDE_COEUR)
        self.case_memoire, self.b_aide_memoire = self._option(v, "memoire", self.memoire, MEMOIRE, AIDE_MEMOIRE)
        self.case_undervolt, self.b_aide_undervolt = self._option(
            v, "undervolting", self.undervolting, UNDERVOLT, AIDE_UNDERVOLT)
        c.addWidget(self.zone_options)

    def _option(self, v: QVBoxLayout, attribut: str, coche: bool, nom: str,
                aide: tuple[str, ...]) -> tuple[QCheckBox, PetitI]:
        def choisir(oui: bool) -> None:
            setattr(self, attribut, oui)
            self._maj_options()

        case, i = QCheckBox(tr(nom)), PetitI(tr(nom), "\n\n".join(tr(t) for t in aide))
        case.setObjectName("case_demarrage")
        case.setChecked(coche)
        case.toggled.connect(choisir)
        rangee = QHBoxLayout()
        rangee.setSpacing(8)
        rangee.addWidget(case)
        rangee.addWidget(i)
        rangee.addStretch(1)
        v.addLayout(rangee)
        return case, i

    def _ouvrir_options(self, ouvert: bool) -> None:
        self.options_ouvertes = ouvert
        self._maj_options()
        if ouvert:  # petite fenêtre : « LANCER » reste visible sous les cases
            zone, bouton = self._defil[self.page_accueil], self.boutons_mode[Mode.OC]
            QTimer.singleShot(0, bouton, lambda: zone.ensureWidgetVisible(bouton, 0, 20))

    def _maj_options(self) -> None:
        """Le menu ouvert ou fermé, son résumé, et « LANCER » seulement s'il y a quelque chose à chercher."""
        fleche = "▾" if self.options_ouvertes else "◂" if active().droite_a_gauche else "▸"
        self.b_options.setText(f"{tr('Options')}  {fleche}")
        self.zone_options.setVisible(self.options_ouvertes)
        coches = [tr(nom) for nom, oui in ((COEUR, self.coeur), (MEMOIRE, self.memoire), (UNDERVOLT, self.undervolting)) if oui]
        self.resume_options.setText(liste(coches) if coches else tr(AUCUNE_CASE))
        change = (self.coeur, self.memoire, self.undervolting) != (True, True, False)
        self.resume_options.setVisible(change and not self.options_ouvertes or not coches)
        self.boutons_mode[Mode.OC].setEnabled(bool(coches))

    def _page_recherche(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(24, 24, 24, 20)
        v.setSpacing(12)
        self.titre_recherche = _label("", "titre")
        self.etape = _label("")
        self.progression = QProgressBar()
        self.progression.setRange(0, 0)
        self.progression.setTextVisible(False)
        self.fin = _label("")
        self.cadre_stables = QFrame()
        self.cadre_stables.setObjectName("panneau")
        cs = QVBoxLayout(self.cadre_stables)
        cs.setContentsMargins(18, 12, 18, 12)
        self.titre_stables = _label(tr("RÉGLAGES STABLES TROUVÉS"), "effet_nom")
        self.stables = _label("", "effet")
        cs.addWidget(self.titre_stables)
        cs.addWidget(self.stables)
        self.cadre_stables.setVisible(False)
        self.case_eteindre = QCheckBox(tr("Éteindre le PC quand c'est fini"))
        self.case_eteindre.setObjectName("case_demarrage")
        self.case_eteindre.setVisible(False)
        self.case_eteindre.toggled.connect(lambda oui: extinction.noter(self.dossier, oui))
        h = QHBoxLayout()
        self.b_pause = _bouton(tr("Pause (sauvegarder et reprendre plus tard)"))
        self.b_arreter = _bouton(tr("Arrêter"), "arret")
        self.b_pause.clicked.connect(self.pause)
        self.b_arreter.clicked.connect(self.arreter)
        h.addWidget(self.b_pause)
        h.addWidget(self.b_arreter)
        h.addStretch(1)
        self.b_retour = _bouton(tr("Retour"))
        self.b_retour.clicked.connect(self.afficher_accueil)
        self.b_voir = _bouton(tr("Mes résultats"))
        self.b_voir.clicked.connect(self.afficher_resultats)
        h.addWidget(self.b_voir)
        h.addWidget(self.b_retour)
        for w in (self.titre_recherche, self.etape, self.progression, self.fin, self.cadre_stables):
            v.addWidget(w)
        v.addStretch(1)
        self.panneau_ecrans_recherche = PanneauEcrans(self, recherche=True)
        v.addWidget(self.panneau_ecrans_recherche)
        v.addWidget(self.case_eteindre)
        v.addLayout(h)
        return page

    def _page_options(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(24, 20, 24, 20)
        panneau = QFrame()
        panneau.setObjectName("panneau")
        c = QVBoxLayout(panneau)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(10)
        titre = tr("Langue du logiciel")
        # « Language » aussi : pour s'y retrouver après avoir choisi par erreur une langue qu'on ne lit pas.
        c.addWidget(_label(titre if langue.code_actif == langue.SECOURS else f"{titre}  ·  Language", "effet"))
        self.choix_langue = ListeLangues()
        systeme = langue.LANGUES[langue.langue_systeme()].nom
        self.choix_langue.addItem(tr("Automatique, comme Windows ({langue})", langue=systeme), langue.AUTO)
        for code, x in sorted(langue.LANGUES.items(), key=lambda paire: paire[1].nom.casefold()):
            self.choix_langue.addItem(x.nom, code)
        self.choix_langue.setMaxVisibleItems(16)
        choix = langue.choix_garde(self.dossier.parent) or langue.AUTO
        self.choix_langue.setCurrentIndex(self.choix_langue.findData(choix))
        self.choix_langue.activated.connect(lambda i: self.changer_langue(self.choix_langue.itemData(i)))
        c.addWidget(self.choix_langue, 0, Qt.AlignmentFlag.AlignLeft)
        c.addWidget(_label(tr("Le changement est immédiat. Votre choix est gardé, même après une mise à jour du "
                              "logiciel."), "discret"))
        v.addWidget(panneau)
        self.panneau_ecrans = PanneauEcrans(self)
        v.addWidget(self.panneau_ecrans)
        v.addWidget(self._panneau_puce())
        self.panneau_point_chaud = PanneauPointChaud(self)
        v.addWidget(self.panneau_point_chaud)
        self.panneau_betas = PanneauBetas(self)
        v.addWidget(self.panneau_betas)
        v.addStretch(1)
        return page

    def _panneau_puce(self) -> QWidget:
        panneau = QFrame()
        panneau.setObjectName("panneau")
        c = QVBoxLayout(panneau)
        c.setContentsMargins(24, 20, 24, 20)
        c.setSpacing(10)
        c.addWidget(_label(tr("Puce graphique du processeur"), "effet"))
        self.case_navigateurs = QCheckBox(tr("Je veux utiliser mon navigateur pendant une recherche"))
        self.case_navigateurs.setObjectName("case_demarrage")
        self.case_navigateurs.clicked.connect(self.choisir_navigateurs)
        note = _label(tr("Tant que Gpu-auto-tweak est ouvert, Windows fait tourner vos navigateurs sur la puce graphique du "
                         "processeur. À la fermeture, tout est remis comme avant."), "discret")
        self.etat_navigateurs = _label("", "discret")
        for w in (self.case_navigateurs, note, self.etat_navigateurs):
            c.addWidget(w)
            if self.navigateurs is None:
                w.hide()
        self._maj_navigateurs()
        self.case_puce = QCheckBox(tr("Compter aussi ce qui tourne sur la puce graphique du processeur"))
        self.case_puce.setObjectName("case_demarrage")
        self.case_puce.setChecked(puces_integrees.compter(self.dossier))
        self.case_puce.clicked.connect(self.compter_puce)
        c.addWidget(self.case_puce)
        c.addWidget(_label(tr("Décoché : une vidéo lue par cette puce ne fait plus refaire les essais. Gpu-auto-tweak ne règle "
                              "jamais cette puce. Votre choix compte dès la prochaine recherche."), "discret"))
        return panneau

    def compter_puce(self, oui: bool) -> None:
        try:
            puces_integrees.garder(self.dossier, oui)
        except OSError:  # disque plein : la case montre ce qui sera vraiment fait
            self.case_puce.setChecked(puces_integrees.compter(self.dossier))
            return
        if oui and self.navigateurs is not None and self.navigateurs.voulu():  # les deux ensemble se contredisent
            self.navigateurs.choisir(False)
            self._maj_navigateurs()

    def choisir_navigateurs(self, oui: bool) -> None:
        assert self.navigateurs is not None
        fait = self.navigateurs.choisir(oui)
        self._maj_navigateurs()
        titre = tr("Puce graphique du processeur")
        if not fait:
            self.informer(titre, self.navigateurs.raison)
        elif oui:
            if self.case_puce.isChecked():
                self.case_puce.setChecked(False)
                self.compter_puce(False)
            self.informer(titre, suite(self.navigateurs.etat(), tr(ROUVRIR_NAVIGATEUR)))

    def _maj_navigateurs(self) -> None:
        if self.navigateurs is not None:
            self.case_navigateurs.setChecked(self.navigateurs.voulu())
            self.etat_navigateurs.setText(self.navigateurs.etat())
            self.etat_navigateurs.setVisible(bool(self.navigateurs.etat()))

    def ouvrir_navigateurs(self) -> None:
        if self.navigateurs is not None:
            self.navigateurs.ouverture()
            self._maj_navigateurs()

    def rendre_navigateurs(self) -> None:
        """Le logiciel se ferme. Windows qui redémarre pendant une recherche : elle reprendra toute seule, et les navigateurs
        seront rendus à sa fin."""
        if self.navigateurs is not None and not self.windows_ferme:
            self.navigateurs.fermeture()

    def changer_langue(self, choix: str) -> None:
        """La fenêtre est refaite dans la langue choisie ; la carte n'est pas touchée."""
        if self._en_cours():
            return
        try:
            langue.garder_choix(self.dossier.parent, choix)
        except OSError as e:  # la fenêtre refaite montre la langue d'avant, toujours choisie
            self.informer(tr("Options"), tr(DISQUE_PLEIN, erreur=e))
        langue.activer(base=self.dossier.parent)
        appliquer_sens()
        self.setStyleSheet(theme(charger_polices()))
        self._construire()
        self.afficher_accueil()
        self.onglets.setCurrentWidget(self._defil[self.page_options])

    # ------------------------------------------------------------------ pages
    def choisir_mode(self, m: Mode) -> None:
        """La couleur de la barre de progression suit le mode lancé."""
        c1, c2 = COULEURS[m]
        self.progression.setStyleSheet("QProgressBar::chunk { border-radius: 6px; background: qlineargradient("
                                       f"x1:0, y1:0, x2:1, y2:0, stop:0 {c1}, stop:1 {c2}); }}")

    def _onglet(self, i: int) -> None:
        w = self.onglets.widget(i)
        if self._en_cours() and w is not self.pages:  # Ctrl+Tab passe même quand les onglets sont grisés
            self.onglets.setCurrentWidget(self.pages)
            return
        self.page_ventilateurs.minuteur.stop()
        if w is self._defil[self.page_resultats]:
            self.afficher_resultats()
        elif w is self._defil[self.page_ventilateurs]:
            self.page_ventilateurs.afficher()
        elif w is self._defil[self.page_carte]:
            self.afficher_carte()
        elif w is self._defil[self.page_options]:
            self.panneau_point_chaud.afficher()

    def afficher_carte(self) -> None:
        _vider(self.grille_carte)
        info = self._identifier()
        actif = resultats.actif(self.dossier)
        en_cours = (tr("{technique} (mode {numero})", technique=tr(resultats.NOMS_TECHNIQUES[actif]),
                       numero=NUMEROS[actif]) if actif
                    else tr("Réglage personnalisé") if resultats.personnalise_actif(self.dossier)
                    else tr("Réglages d'origine"))
        en_place = self._toujours_en_place()
        if not en_place:
            en_cours = tr(SANS_REPONSE if en_place is None else REGLAGE_EFFACE)
        lignes = [(tr("Carte graphique"), info.nom.replace(" (simulée)", "")),
                  (tr("Fabricant de la puce"), str(info.marque).upper()), (tr("Génération"), info.generation),
                  (tr("Mémoire vidéo (fabricant)"), vram_fabricant(info.vram_mo)),
                  (tr("Pilote"), info.pilote_version), (tr("Réglage en cours"), en_cours)]
        for i, (nom, valeur) in enumerate(lignes):
            self.grille_carte.addWidget(_label(nom, "effet_nom", retour=False), i, 0)
            self.grille_carte.addWidget(_label(valeur, "effet", retour=False), i, 1)
        self.grille_carte.setColumnStretch(2, 1)

    def _maj_case_demarrage(self) -> None:
        """La case suit l'accord noté ; elle ne sert que quand un réglage est appliqué et rien ne tourne."""
        libre = not (self.fil is not None and self.fil.isRunning())
        applique = resultats.reglage_applique(self.dossier)
        self.case_demarrage.blockSignals(True)
        self.case_demarrage.setChecked(resultats.preference_demarrage(self.dossier))
        self.case_demarrage.blockSignals(False)
        self.case_demarrage.setEnabled(libre and (applique or self.case_demarrage.isChecked()))
        self.case_demarrage.setToolTip(tr(AIDE_CASE_DEMARRAGE) if applique or self.case_demarrage.isChecked()
                                       else tr("Appliquez d'abord un réglage (« Mes résultats »)."))
        self.case_pilote.blockSignals(True)
        self.case_pilote.setChecked(resultats.garder_maj_pilote(self.dossier))
        self.case_pilote.blockSignals(False)
        self.case_pilote.setEnabled(libre and self.case_demarrage.isChecked())

    def _maj_barre(self) -> None:
        self._maj_case_demarrage()
        try:
            info = self._identifier()
        except SystemExit:
            return
        self.nom_carte.setText(info.nom.replace(" (simulée)", ""))
        self.remarque_pate.afficher(info.carte())
        en_place = self._toujours_en_place()
        self.en_place = self.en_place if en_place is None else en_place
        actif = resultats.actif(self.dossier)
        etat = (tr(SANS_REPONSE) if en_place is None else tr(REGLAGE_EFFACE) if not en_place
                else tr("mode {numero} appliqué", numero=NUMEROS[actif]) if actif
                else tr("réglage personnalisé appliqué") if resultats.personnalise_actif(self.dossier)
                else tr("réglages d'origine"))
        self.info.setText(joindre([tr("Pilote {pilote}", pilote=info.pilote_version), etat], "   ·   "))

    def _toujours_en_place(self) -> bool | None:
        """Faux si le réglage appliqué n'est plus sur la carte (redémarrage du PC, plantage du pilote). None : la
        carte ne répond pas. Lecture seule : la tâche de démarrage de Windows va peut-être le remettre."""
        lu: list[bool] = []
        self._avec_pilote(lambda p: (lu.append(resultats.toujours_en_place(p, self.dossier)), (True, ""))[1])
        return lu[0] if lu else None

    def _choisir_rapide(self, oui: bool) -> None:
        self.rapide = oui
        self._maj_durees()

    def _choisir_refroidir(self, oui: bool) -> None:
        self.refroidir = oui

    def _duree(self) -> Duree:
        return Duree.RAPIDE if self.rapide else resultats.DUREE_ACCUEIL

    def _maj_durees(self) -> None:
        for m, lab in self.durees.items():
            lab.setText(tr("Durée estimée : {duree}", duree=resultats.duree_estimee(m, self.dossier, self._duree())))

    def afficher_accueil(self) -> None:
        self._maj_barre()
        self._maj_durees()
        self.pages.setCurrentWidget(self._defil[self.page_accueil])
        self.onglets.setCurrentWidget(self.pages)

    def afficher_resultats(self) -> None:
        lay = self.page_resultats.layout()
        _vider(lay)
        self._maj_barre()
        connus = resultats.lire(self.dossier)
        actif = resultats.actif(self.dossier)
        info = self._identifier()
        self.cartes_resultat = {}
        self.labels_communaute = {}
        if not connus:
            lay.addWidget(_label(tr("Aucun résultat pour l'instant : lancez un mode depuis « Réglage automatique »."),
                                 "discret"))
        rangee = QHBoxLayout()
        rangee.setSpacing(18)
        for m in MODES:
            if m in connus:
                rangee.addWidget(self._cadre_resultat(connus[m], m == actif, info), 1)
            else:
                cadre, c = _carte_mode(m)
                c.addWidget(_label(tr("Pas encore cherché."), "discret"))
                c.addWidget(self._label_communaute(m))
                c.addStretch(1)
                rangee.addWidget(cadre, 1)
        pause = resultats.recherche_a_montrer(self.dossier, info)
        self.panneau_pause: QWidget | None = None
        if verrou.occupe(self.dossier):
            lay.addWidget(_label(tr(verrou.OCCUPE), "alerte"))
        elif pause is not None:
            self.panneau_pause = self._panneau_pause(pause)
            lay.addWidget(self.panneau_pause)
            lay.addSpacing(14)
        lay.addLayout(rangee, 1)
        lay.addSpacing(14)
        lay.addWidget(self._panneau_personnalise(info))
        self._maj_communaute()
        self._demander_communaute()
        self.onglets.setCurrentWidget(self._defil[self.page_resultats])

    def _panneau_personnalise(self, info: Any) -> QWidget:
        panneau = QFrame()
        panneau.setObjectName("panneau")
        h = QHBoxLayout(panneau)
        h.setContentsMargins(20, 14, 20, 14)
        v = QVBoxLayout()
        v.addWidget(_label(tr("RÉGLAGE PERSONNALISÉ"), "effet_nom"))
        self.etat_personnalise = _label(self._texte_applique() if resultats.personnalise_actif(self.dossier) else "",
                                        "alerte")
        self.etat_personnalise.setVisible(bool(self.etat_personnalise.text()))
        v.addWidget(self.etat_personnalise)
        v.addWidget(_label(tr(TEXTE_PERSONNALISE), "discret"))
        h.addLayout(v, 1)
        self.b_personnalise = _bouton(tr("Entrer mes valeurs…"))
        self.b_personnalise.setEnabled(bool(info.prise_en_charge))
        self.b_personnalise.clicked.connect(self.reglage_personnalise)
        h.addWidget(self.b_personnalise)
        return panneau

    def _texte_applique(self) -> str:
        return tr("✔ Appliqué") if self.en_place else tr("Réglage effacé (redémarrage du PC ?) : à réappliquer")

    def _panneau_pause(self, pause: resultats.RechercheEnPause) -> QWidget:
        """Recherche arrêtée par « Pause » : le dernier réglage stable et ses gains mesurés, les étapes réussies
        avant lui ; appliquer ce qui est déjà trouvé, ou reprendre là où elle en était."""
        panneau = QFrame()
        panneau.setObjectName("panneau")
        h = QHBoxLayout(panneau)
        h.setContentsMargins(20, 14, 20, 14)
        v = QVBoxLayout()
        v.addWidget(_label(tr("RECHERCHE TERMINÉE SANS RÉGLAGE VALIDÉ") if not pause.reprenable
                           else tr("RECHERCHE INTERROMPUE") if pause.interrompue else tr("RECHERCHE EN PAUSE"),
                           "effet_nom"))
        if pause.raison:
            v.addWidget(_label(tr("Pourquoi elle s'est arrêtée : {raison}", raison=pause.raison), "discret"))
        if pause.interrompue:
            v.addWidget(_label(tr("Le PC a redémarré ou le logiciel a été fermé pendant la recherche."), "discret"))
        v.addWidget(_label(trn("{mode} ({technique}) : {n} essai déjà fait, avancée sauvegardée.",
                               "{mode} ({technique}) : {n} essais déjà faits, avancée sauvegardée.", pause.essais,
                               mode=tr(resultats.TITRES[pause.mode]),
                               technique=tr(resultats.NOMS_TECHNIQUES[pause.mode])), "effet"))
        trouve = pause.trouve
        if trouve is None:
            v.addWidget(_label(tr("Pas encore de réglage stable meilleur que l'origine : reprenez la recherche."),
                               "discret"))
        else:
            v.addWidget(_label(tr("Dernier réglage stable : "
                                  "{reglage}", reglage=resume_reglage(trouve.mesure)), "effet"))
            self.gains_pause = _label(trn("Mesuré pendant {n} essai : {gains}.", "Mesuré pendant {n} essais : {gains}.",
                                          trouve.essais, gains=trouve.gains()), "gains")
            v.addWidget(self.gains_pause)
            v.addWidget(_label(tr("Chiffres mesurés : {chiffres}.", chiffres=trouve.precis()), "discret"))
            marge = "" if trouve.reglage == trouve.mesure else tr(
                "Appliqué avec une petite marge de sécurité : {reglage}.", reglage=resume_reglage(trouve.reglage))
            v.addWidget(_label(suite(marge, tr(
                "Pas encore passé le test long (la validation) : « Reprendre la recherche » pour aller plus loin et "
                "le valider.") if pause.reprenable else tr(
                "Aucun test long (la validation) réussi : pour un réglage validé, relancez une recherche.")), "discret"))
            courtes = etapes_courtes(pause.etapes, pause.mode)[-4:-1]
            if courtes:
                v.addWidget(_label(tr("Étapes réussies avant : {etapes}.", etapes=joindre(courtes, " → ")), "discret"))
        h.addLayout(v, 1)
        self.b_appliquer_trouve = _bouton(tr("Appliquer ce qui est déjà trouvé"))
        self.b_appliquer_trouve.setEnabled(trouve is not None)
        self.b_appliquer_trouve.clicked.connect(lambda _=False, p=pause: self.appliquer_trouve(p))
        self.b_reprendre = _bouton(tr("REPRENDRE LA RECHERCHE"), "lancer", pause.mode)
        self.b_reprendre.clicked.connect(lambda _=False, p=pause: self.reprendre(p))
        colonne = QVBoxLayout()
        if pause.reprenable:
            colonne.addWidget(self.b_reprendre)
        else:
            self.b_reprendre.deleteLater()
        colonne.addWidget(self.b_appliquer_trouve)
        colonne.addStretch(1)
        h.addLayout(colonne)
        return panneau

    def reprendre(self, pause: resultats.RechercheEnPause) -> None:
        """Repart du point sauvegardé : les essais déjà faits ne sont pas refaits."""
        self.lancer(pause.mode, reprise=True, duree=pause.duree)

    def appliquer_trouve(self, pause: resultats.RechercheEnPause) -> None:
        """Le dernier réglage stable de la recherche en pause (jamais un réglage vu instable), appliqué
        directement par la garde après un avertissement qui le montre avec ses gains mesurés ; « Modifier les
        valeurs avant… » ouvre la fenêtre de réglage préremplie."""
        trouve = pause.trouve
        if self.fil is not None and self.fil.isRunning() or trouve is None:
            return
        texte = (tr("Réglage : {reglage}", reglage=resume_reglage(trouve.reglage)) + "\n"
                 + tr("Mesuré pendant les essais : {gains}.", gains=trouve.gains()) + "\n\n"
                 + tr(ATTENTION_TROUVE if pause.reprenable else ATTENTION_NON_VALIDE))
        choix = self.choisir(tr("Attention : test long pas encore fait"), texte,
                             [tr("Appliquer ce réglage"), tr("Modifier les valeurs avant…")])
        if choix == MODIFIER_AVANT:
            lu: list[Any] = []
            ok, motif = self._avec_pilote(
                lambda p: (lu.append(resultats.plages_personnalisees(p, self.dossier)), (True, ""))[1])
            if not lu:
                self.informer(tr("Appliquer ce qui est déjà trouvé"),
                              motif or tr("Carte introuvable : rien n'a été modifié."))
                return
            plages, proposees = lu[0]
            r = trouve.reglage.en_dict()
            proposees = {k: min(max(r.get(k, v), plages[k].min), plages[k].max)
                         if not (k == "plafond_gpu_mhz" and r.get(k, v) == 0) else 0 for k, v in proposees.items()}
            valeurs = self.saisir(plages, proposees)
            if valeurs is None:
                return
        elif choix == APPLIQUER_QUAND_MEME:
            valeurs = trouve.reglage.en_dict()
        else:
            return
        ok, motif = self._ecrire(lambda p: resultats.appliquer_personnalise(p, self.dossier, valeurs))
        if ok:
            motif = tr("Réglage déjà trouvé appliqué et vérifié. « Reprendre la recherche » remet d'abord les "
                       "réglages d'origine, puis repart de là où elle s'était arrêtée.") if pause.reprenable else tr(
                "Réglage déjà trouvé appliqué et vérifié.")
        self.informer(tr("Appliquer ce qui est déjà trouvé") if ok else tr("Non appliqué"),
                      self._apres_application(ok, motif, tr("Appliquer ce qui est déjà trouvé")))
        self.afficher_resultats()

    def _cadre_resultat(self, r: resultats.ResultatMode, est_actif: bool, info: Any) -> QWidget:
        cadre, v = _carte_mode(r.mode)
        applique = _label(self._texte_applique(), "alerte")
        applique.setVisible(est_actif)
        gains = _label(r.gains(), "gains")
        quand = _label(tr("Testé le {date}, pilote {pilote}", date=r.date_lisible(), pilote=r.pilote), "discret")
        e = resultats.etat(r, info)
        etat = _label({resultats.A_JOUR: "",
                       resultats.PILOTE_CHANGE: tr("Le pilote a été mis à jour depuis ce test."),
                       resultats.AUTRE_CARTE: tr("Trouvé sur une autre carte graphique : non applicable.")}[e],
                      "alerte")
        etat.setVisible(bool(etat.text()))
        b_appliquer = _bouton(tr("RÉAPPLIQUER") if est_actif else tr("APPLIQUER"), "lancer", r.mode)
        b_appliquer.setEnabled(e != resultats.AUTRE_CARTE)
        b_appliquer.clicked.connect(lambda _=False, res=r: self.appliquer(res))
        b_ab = _bouton(tr("Valeurs pour MSI Afterburner"))
        b_ab.setEnabled(False)  # unités à vérifier sur le PC avant de les afficher (SPEC.md §15 bis)
        b_ab.setToolTip(tr("Bientôt : les valeurs doivent d'abord être vérifiées sur un vrai PC."))
        b_rapport = _bouton(tr("Rapport complet"))
        chemin = resultats.rapport(self.dossier, r.mode)
        b_rapport.setEnabled(chemin is not None)
        b_rapport.clicked.connect(lambda _=False, c=chemin: QDesktopServices.openUrl(QUrl.fromLocalFile(str(c))))
        for w in (applique, gains, self._label_communaute(r.mode), quand, etat):
            v.addWidget(w)
        v.addStretch(1)
        b_partager = _bouton(tr("Partager mon résultat"))
        b_partager.setVisible(self.lire_communaute is not None and r.chiffres()[0] is not None)
        b_partager.clicked.connect(lambda _=False, res=r: self.partager(res))
        for b in (b_appliquer, b_partager, b_ab, b_rapport):
            v.addWidget(b)
        self.cartes_resultat[r.mode] = {"appliquer": b_appliquer, "afterburner": b_ab, "gains": gains,
                                        "partager": b_partager,
                                        "etat": etat}
        return cadre

    # ------------------------------------------------------------------ actions
    def lancer(self, mode: Mode, reprise: bool = False, revalider: resultats.ResultatMode | None = None,
               duree: Duree | None = None) -> None:
        if self.fil is not None and self.fil.isRunning():
            return
        info = self._identifier()
        if not info.prise_en_charge:  # avant la question et le gigaoctet d'outils à télécharger
            self.informer(tr("Carte non prise en charge"), suite(
                tr("{nom} : {texte}", nom=info.nom, texte=info.raison or tr("carte trop ancienne.")),
                tr("Rien n'a été modifié.")))
            return
        if verrou.occupe(self.dossier):
            self.informer(tr("Recherche déjà en cours"), tr(verrou.OCCUPE))
            return
        manque = self.carte.outils_manquants()
        if manque:
            self.informer(tr("Outils de test"), manque)
            return
        estimee = (resultats.duree_revalidation(revalider) if revalider is not None
                   else resultats.duree_estimee(mode, self.dossier, duree or self._duree()))
        if reprise:
            estimee = tr("{duree} au plus (les essais déjà faits ne sont pas refaits)", duree=estimee)
        avant = tr(AVANT_DE_COMMENCER, duree=estimee)
        if self.navigateurs is not None and self.navigateurs.regles:
            avant += "\n\n" + tr(ROUVRIR_NAVIGATEUR)
        if not self.confirmer(avant):
            return
        if resultats.reglage_applique(self.dossier):  # la recherche part des réglages d'origine
            ok, motif = self._ecrire(lambda p: resultats.revenir_origine(p, self.dossier, garder_demarrage=True))
            if not ok:
                self.informer(tr("Impossible de commencer"), motif)
                return
        self.mode_en_cours, self.resultat, self.tests_ventilateurs = mode, None, False
        self.revalidation = revalider is not None
        titre = tr(resultats.TITRES[mode])
        self._ouvrir_page_recherche(mode, tr("Revalidation : {mode}", mode=titre) if revalider is not None
                                    else tr("Reprise : {mode}", mode=titre) if reprise else titre)
        self.case_eteindre.blockSignals(False)
        self.case_eteindre.setChecked(False)  # jamais gardée d'une recherche à l'autre
        extinction.noter(self.dossier, False)
        self.case_eteindre.setVisible(self.eteindre is not None)
        self.verdicts_vus = False
        deja = resultats.recherche_en_pause(self.dossier) if reprise and revalider is None else None
        self._montrer_stables(deja if deja is not None and deja.mode == mode else None,
                              tr("RÉGLAGES STABLES DÉJÀ TROUVÉS AVANT L'INTERRUPTION")
                              if deja is not None and deja.interrompue
                              else tr("RÉGLAGES STABLES DÉJÀ TROUVÉS AVANT LA PAUSE"))
        options = (Options(mode=mode, duree=revalider.duree, revalider=revalider.reglage.en_dict())
                   if revalider is not None else Options(mode=mode, duree=duree or self._duree()))
        if mode == Mode.OC and revalider is None:
            options.coeur, options.vram, options.undervolting = self.coeur, self.memoire, self.undervolting
        options.refroidir = self.refroidir  # à la reprise aussi, c'est elle qui décide
        self.travailleur = self.carte.travailleur(options, reprise)
        self.travailleur.evenement.connect(self._evenement)
        self.travailleur.termine.connect(self._termine)
        self.fil = _Fil(self.travailleur)
        self.fil.start()

    def _ouvrir_page_recherche(self, mode: Mode, titre: str) -> None:
        """La page « en cours », tout le reste de la fenêtre grisé."""
        self.avant_muette = ""
        self.titre_recherche.setText(titre)
        self.titre_recherche.setProperty("mode", mode.value)
        self.titre_recherche.style().unpolish(self.titre_recherche)
        self.titre_recherche.style().polish(self.titre_recherche)
        self.choisir_mode(mode)
        self.etape.setText(tr("Préparation…"))
        self.fin.setText("")
        self.progression.setVisible(True)
        self.arret_voulu = self.windows_ferme = False
        self.panneau_ecrans_recherche.permettre(True)
        self.b_pause.setVisible(True)
        for b in (self.b_pause, self.b_arreter):
            b.setEnabled(True)
        self.onglets.tabBar().setEnabled(False)
        for b in (self.b_retour, self.b_voir, self.b_origine, self.b_details, self.case_demarrage,
                  self.case_pilote):
            b.setEnabled(False)
        self.figee, self.dernier_signe, self.tours_sans_signe = False, None, 0
        self.minuteur_signe.start(TOUR_SIGNE_MS)
        self.pages.setCurrentWidget(self._defil[self.page_recherche])
        self.onglets.setCurrentWidget(self.pages)  # lancé depuis un autre onglet : on montre la recherche

    def _surveiller_signe(self) -> None:
        """Toutes les 5 s pendant une recherche : le moteur donne-t-il encore signe de vie ? Compté en tours, pas en
        heures : une mise en veille du PC ne trompe pas."""
        signe = getattr(self.travailleur, "signe", lambda: None)()
        self.tours_sans_signe = self.tours_sans_signe + 1 if signe is not None and signe == self.dernier_signe else 0
        self.dernier_signe = signe
        if (self.tours_sans_signe >= TOURS_FIGE) == self.figee:
            return
        self.figee = not self.figee
        if self.figee:
            self.etape_avant = self.etape.text()
            self.etape.setText(tr(FIGEE))
        elif self.etape.text() == tr(FIGEE):
            self.etape.setText(self.etape_avant)

    def _fermer_page_recherche(self) -> None:
        self.minuteur_signe.stop()
        self.figee = False
        self.progression.setVisible(False)
        self.panneau_ecrans_recherche.permettre(False)
        for b in (self.b_pause, self.b_arreter):
            b.setEnabled(False)
        self.onglets.tabBar().setEnabled(True)
        for b in (self.b_retour, self.b_origine, self.b_details):
            b.setEnabled(True)
        self.etape.setText("")

    # ------------------------------------------------------------------ tests des ventilateurs (onglet « Ventilateurs »)
    def lancer_ventilateurs(self) -> None:
        if self.fil is not None and self.fil.isRunning():
            return
        info = self._identifier()
        if not info.prise_en_charge:
            self.informer(tr("Carte non prise en charge"), suite(
                tr("{nom} : {texte}", nom=info.nom, texte=info.raison or tr("carte trop ancienne.")),
                tr("Rien n'a été modifié.")))
            return
        if verrou.occupe(self.dossier):
            self.informer(tr("Recherche déjà en cours"), tr(verrou.OCCUPE))
            return
        self.resultat, self.tests_ventilateurs, self.verdicts_vus = None, True, False
        self._ouvrir_page_recherche(Mode.OC_UV, tr(TITRE_TESTS))
        self.case_eteindre.setVisible(False)
        self.b_pause.setVisible(False)
        self._montrer_stables(None, "")
        self.travailleur = self.carte.travailleur_ventilateurs()
        self.travailleur.evenement.connect(self._evenement)
        self.travailleur.termine.connect(self._ventilateurs_testes)
        self.fil = _Fil(self.travailleur)
        self.fil.start()

    def _ventilateurs_testes(self, res: Any) -> None:
        self.resultat = res
        self._fermer_page_recherche()
        self._maj_barre()
        self.onglets.setCurrentWidget(self._defil[self.page_ventilateurs])
        self.page_ventilateurs.afficher(self.page_ventilateurs.resultat(res))
        if isinstance(res, Mesures):
            QApplication.alert(self)  # l'icône de la barre des tâches clignote : une heure est passée

    def _evenement(self, type_: str, donnee: Any) -> None:
        if type_ == "etape":
            simple = ETAPES_SIMPLES.get(str(donnee))
            self.etape.setText(tr(simple, n=self.minutes_validation) if simple else tr(str(donnee)))
        elif type_ == "refroidissement":
            if donnee:
                self.avant_froid = self.etape.text()
                self.etape.setText(tr(REFROIDIT))
            elif self.etape.text() == tr(REFROIDIT):
                self.etape.setText(self.avant_froid)
        elif type_ == "carte_muette":  # pendant les nouvelles tentatives : sans ce texte, la recherche paraîtrait figée
            if donnee:
                self.avant_muette = self.avant_muette or self.etape.text()
                self.etape.setText(tr(ORIGINE_INSISTE))
            elif self.avant_muette:
                self.etape.setText(self.avant_muette)
                self.avant_muette = ""
        elif type_ == "duree_validation":
            self.minutes_validation = round(donnee / 60)
        elif type_ == "depart":
            self.fin.setText(donnee)
        elif type_ == "verdict" and not self.revalidation:
            self.verdicts_vus = True
            self._maj_stables(tr("RÉGLAGES STABLES TROUVÉS (EN DIRECT)"))

    def _maj_stables(self, titre: str) -> None:
        """Relit le journal : les réglages stables de la recherche en cours, avec leurs chiffres exacts."""
        try:
            a = resultats.avancee_recherche(self.dossier, coupee=self.resultat is not None)
        except OSError:
            return
        self._montrer_stables(a if a is not None and a.mode == self.mode_en_cours else None, titre)

    def _montrer_stables(self, avancee: Any, titre: str) -> None:
        self.cadre_stables.setVisible(avancee is not None)
        if avancee is not None:
            self.titre_stables.setText(titre)
            self.stables.setText(texte_stables(avancee))

    def _termine(self, res: Any) -> None:
        self.resultat = res
        self._fermer_page_recherche()
        self.b_voir.setEnabled(res.statut in ("valide", "pause") or not self.revalidation
                               and (resultats.recherche_en_pause(self.dossier)
                                    or resultats.recherche_sans_validation(self.dossier)) is not None)
        texte = resultats.texte_fin(self.dossier, res, self.revalidation)
        self.fin.setText(texte)
        if self.verdicts_vus and not self.revalidation:
            self._maj_stables(tr("RÉGLAGES STABLES TROUVÉS PENDANT CETTE RECHERCHE"))
        # Pause venue toute seule (autre application, outil en panne) : personne n'est là, sauf si le clavier ou la
        # souris viennent de servir.
        eteindre = (self.case_eteindre.isChecked() and not res.demande
                    and not (res.statut == "pause" and self.carte.quelqu_un()))
        self.case_eteindre.setChecked(False)
        self.case_eteindre.setVisible(False)
        if eteindre:
            self._compter_avant_extinction(texte)
        self._maj_barre()  # en dernier : seule cette ligne interroge la carte

    # ------------------------------------------------------------------ « Éteindre le PC quand c'est fini »
    def _compter_avant_extinction(self, texte: str) -> None:
        boite = QMessageBox(QMessageBox.Icon.Information, tr("Extinction du PC"), "", parent=self)
        annuler = boite.addButton(tr("Annuler l'extinction"), QMessageBox.ButtonRole.RejectRole)
        boite.setEscapeButton(annuler)
        boite.setDefaultButton(annuler)  # Entrée ou Espace par mégarde : le PC reste allumé
        tout_de_suite = boite.addButton(tr("Éteindre maintenant"), QMessageBox.ButtonRole.AcceptRole)
        reste = [extinction.DELAI_S]
        minuteur = QTimer(boite)

        def afficher() -> None:
            boite.setText(tr("La recherche est finie. Le PC s'éteint dans {n} s.\n\nVous retrouverez le résultat à la "
                             "prochaine ouverture de Gpu-auto-tweak.", n=reste[0]))

        def seconde() -> None:
            reste[0] -= 1
            afficher()
            if reste[0] <= 0:
                tout_de_suite.click()

        def fini() -> None:
            minuteur.stop()
            self.boite_extinction = None
            if boite.clickedButton() is tout_de_suite:
                self._eteindre(texte)
            boite.deleteLater()

        afficher()
        minuteur.timeout.connect(seconde)
        boite.finished.connect(fini)
        self.boite_extinction = boite
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()
        boite.open()
        minuteur.start(1000)

    def _eteindre(self, texte: str) -> None:
        if self.eteindre is None:
            return
        extinction.noter_fin(self.dossier, texte)
        raison = self.eteindre()
        if raison:
            extinction.reprendre_fin(self.dossier)
            self.informer(tr("Extinction du PC"), tr("Windows n'a pas voulu éteindre le PC ({raison}).", raison=raison))

    def pause(self) -> None:
        self.arret_voulu = True
        self.case_eteindre.setChecked(False)  # l'utilisateur est là
        if self.travailleur is not None:
            self.travailleur.pause()
            self.etape.setText(self._arret_ventilateurs()
                               or tr("Pause : sauvegarde de l'avancée et remise des réglages d'origine…"))

    def arreter(self) -> None:
        self.arret_voulu = True
        self.case_eteindre.setChecked(False)
        if self.travailleur is not None:
            self.travailleur.urgence()
            self.etape.setText(self._arret_ventilateurs() or tr("Arrêt : remise des réglages d'origine…"))

    def _arret_ventilateurs(self) -> str:
        return tr("Arrêt : la carte reprend ses ventilateurs…") if self.tests_ventilateurs else ""

    def appliquer(self, r: resultats.ResultatMode) -> None:
        info = self._identifier()
        forcer = False
        if resultats.etat(r, info) == resultats.PILOTE_CHANGE:
            choix = self.choisir(
                tr("Le pilote a été mis à jour"),
                tr("Ce réglage a été testé avec le pilote {avant} ; vous avez maintenant le pilote {apres}. Un "
                   "nouveau pilote peut rendre le réglage instable (jeu qui plante, écran noir).",
                   avant=r.pilote, apres=info.pilote_version),
                [tr("Revalider avec ce pilote (conseillé, {duree})", duree=resultats.duree_revalidation(r)),
                 tr("Réappliquer quand même")])
            if choix == REVALIDER:
                self.lancer(r.mode, revalider=r)
                return
            if choix != FORCER:
                return
            forcer = True
        ok, motif = self._ecrire(lambda p: resultats.appliquer(p, self.dossier, r, forcer=forcer))
        self.informer(tr("Appliquer") if ok else tr("Non appliqué"), self._apres_application(ok, motif))
        self.afficher_resultats()

    def reglage_personnalise(self) -> None:
        """Valeurs saisies par l'utilisateur, appliquées par la garde après un avertissement."""
        if self.fil is not None and self.fil.isRunning():
            return
        lu: list[Any] = []
        ok, motif = self._avec_pilote(
            lambda p: (lu.append(resultats.plages_personnalisees(p, self.dossier)), (True, ""))[1])
        if not lu:
            self.informer(tr("Réglage personnalisé"), motif or tr("Carte introuvable : rien n'a été modifié."))
            return
        plages, proposees = lu[0]
        valeurs = self.saisir(plages, proposees)
        if valeurs is None:
            return
        if self.choisir(tr("Attention : réglage non testé"), tr(ATTENTION_PERSONNALISE),
                        [tr("Appliquer ce réglage")]) != APPLIQUER_QUAND_MEME:
            return
        ok, motif = self._ecrire(lambda p: resultats.appliquer_personnalise(p, self.dossier, valeurs))
        self.informer(tr("Réglage personnalisé") if ok else tr("Non appliqué"),
                      self._apres_application(ok, motif, tr("Entrer mes valeurs…")))
        self.afficher_resultats()

    def _apres_application(self, ok: bool, motif: str, bouton: str = "") -> str:
        """Après un réglage appliqué : proposer de le remettre à chaque démarrage de Windows. ``bouton`` : celui
        qui le remet, si l'utilisateur ne veut pas."""
        if ok and not resultats.au_demarrage(self.dossier):
            choix = self.choisir(
                tr("Au démarrage de Windows"),
                tr("Les réglages de la carte s'effacent quand le PC redémarre. Gpu-auto-tweak peut remettre ce "
                   "réglage à chaque démarrage de Windows (sauf après un plantage ou une mise à jour du pilote : il "
                   "vous demandera alors de le revalider)."),
                [tr("Oui, à chaque démarrage"), tr("Non, seulement maintenant")])
            if choix == 0:
                motif = suite(motif, self._activer_demarrage())
            else:
                motif = suite(motif, tr(
                    "Il disparaîtra au prochain redémarrage du PC : revenez alors ici et cliquez sur « {bouton} », "
                    "ou cochez « {case} » en bas de la fenêtre.", bouton=bouton or tr("RÉAPPLIQUER"),
                    case=tr(TEXTE_CASE_DEMARRAGE)))
        elif ok:
            motif = suite(motif, tr("Il est remis à chaque démarrage de Windows (case « {case} » cochée en bas de "
                                    "la fenêtre).", case=tr(TEXTE_CASE_DEMARRAGE)))
        self._maj_case_demarrage()
        return motif

    def garder_maj_pilote(self, oui: bool) -> None:
        """La seconde case : remettre le réglage au démarrage même après une mise à jour du pilote (même carte).
        Cochée seulement après un avertissement accepté."""
        if self.fil is not None and self.fil.isRunning() or not resultats.preference_demarrage(self.dossier):
            self._maj_case_demarrage()
            return
        if oui and self.choisir(tr("Même après une mise à jour du pilote"), tr(ATTENTION_PILOTE),
                                [tr("Le garder aussi après une mise à jour")]) != 0:
            self._maj_case_demarrage()
            return
        try:
            resultats.noter_maj_pilote(self.dossier, oui)
        except OSError as e:
            self._non_note(tr("Même après une mise à jour du pilote"), e)
            return
        self._maj_case_demarrage()
        self.informer(tr("Même après une mise à jour du pilote"), (
            tr("C'est noté : après une mise à jour du pilote, votre réglage sera remis quand même, et une "
               "notification en bas à droite vous le dira.") if oui else
            tr("C'est noté : après une mise à jour du pilote, votre réglage ne sera plus remis. Une notification en "
               "bas à droite vous le dira ; pour le remettre, revenez dans « Mes résultats ».")))

    def _non_note(self, titre: str, erreur: OSError) -> None:
        """Disque plein : la case revient à ce qui est vraiment noté."""
        self._maj_case_demarrage()
        self.informer(titre, tr(DISQUE_PLEIN, erreur=erreur))

    def garder_au_demarrage(self, oui: bool) -> None:
        """La case en bas de la fenêtre : l'accord explicite pour remettre le réglage appliqué à chaque
        démarrage de Windows (tâche planifiée), ou son retrait."""
        if self.fil is not None and self.fil.isRunning():
            self._maj_case_demarrage()
            return
        if oui and not resultats.reglage_applique(self.dossier):
            self._maj_case_demarrage()
            self.informer(tr("Garder après un redémarrage"), tr("Aucun réglage n'est appliqué : appliquez d'abord un "
                                                                "résultat ou un réglage (« Mes résultats »)."))
            return
        if oui:
            texte = self._activer_demarrage()
            if resultats.au_demarrage(self.dossier):
                texte = tr("C'est noté : votre réglage sera remis tout seul à chaque démarrage de Windows. Sauf après "
                           "un plantage ou une mise à jour du pilote : il sera alors laissé d'origine, et « Mes "
                           "résultats » vous proposera de le revalider. Pour arrêter : décochez la case.")
        else:
            try:
                resultats.noter_demarrage(self.dossier, False)
            except OSError as e:
                self._non_note(tr("Garder après un redémarrage"), e)
                return
            if self.taches is not None:
                tache_demarrage.supprimer_tache(self.taches)
            texte = tr("C'est noté : le réglage ne sera plus remis au démarrage. Il reste appliqué jusqu'au prochain "
                       "redémarrage du PC.")
        self._maj_case_demarrage()
        self.informer(tr("Garder après un redémarrage"), texte)

    def _activer_demarrage(self) -> str:
        if self.taches is not None:
            raison = tache_demarrage.creer_tache(self.dossier.parent, self.taches)
            if raison:
                return tr("La remise au démarrage n'a pas pu être programmée ({raison}).", raison=raison)
        try:
            resultats.noter_demarrage(self.dossier, True)
        except OSError as e:
            return tr("La remise au démarrage n'a pas pu être programmée ({raison}).", raison=e)
        return tr("Il sera remis à chaque démarrage de Windows.")

    def revenir_origine(self) -> None:
        if verrou.occupe(self.dossier):  # avant de toucher à la tâche de démarrage
            self.informer(tr("Réglages d'origine"), tr(verrou.OCCUPE))
            return
        with contextlib.suppress(OSError):  # disque plein : ce bouton doit marcher quand même
            resultats.noter_demarrage(self.dossier, False)  # d'abord : même si la carte ne répond pas
        ok, motif = self._ecrire(lambda p: resultats.revenir_origine(p, self.dossier))
        if self.taches is not None:
            tache_demarrage.supprimer_tache(self.taches)  # plus rien n'est remis au démarrage
        choix = lire_choix(self.dossier)
        if choix.actif:  # les ventilateurs aussi reviennent à la carte ; la courbe dessinée est gardée
            choix.choix, choix.courbe = AUTOMATIQUE, None
            try:
                raison = self.carte.choisir_ventilateurs(choix)
            except OSError as e:
                raison = tr(DISQUE_PLEIN, erreur=e)
            motif = suite(motif, raison or tr("La carte s'occupe de nouveau elle-même de ses ventilateurs."))
        self.informer(tr("Réglages d'origine") if ok else tr("Attention"), motif)
        if self.onglets.currentWidget() is self._defil[self.page_resultats]:
            self.afficher_resultats()
        else:
            self._maj_barre()
        if self.onglets.currentWidget() is self._defil[self.page_ventilateurs]:
            self.page_ventilateurs.afficher()

    def ouvrir_details(self) -> None:
        if self.carte.reelle:  # la fenêtre technique est celle de la simulation : sur la vraie carte, le rapport
            rapport = self.dossier / "rapport.html"
            if rapport.exists():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(rapport)))
            else:
                self.informer(tr("Détails"), tr("Aucun rapport pour l'instant : il est écrit à la fin d'une "
                                                "recherche."))
            return
        self.details = FenetrePrincipale(self.dossier)
        self.details.show()

    # ------------------------------------------------------------------ boîtes de dialogue
    def _confirmer_dialogue(self, texte: str) -> bool:
        boite = QMessageBox(QMessageBox.Icon.Question, tr("Avant de commencer"), texte, parent=self)
        boite.setTextFormat(Qt.TextFormat.PlainText)
        oui = boite.addButton(tr("Oui"), QMessageBox.ButtonRole.YesRole)
        boite.addButton(tr("Non"), QMessageBox.ButtonRole.NoRole)
        boite.exec()
        return boite.clickedButton() is oui

    def _choisir_dialogue(self, titre: str, texte: str, options: list[str]) -> int | None:
        boite = QMessageBox(self)
        boite.setTextFormat(Qt.TextFormat.PlainText)
        boite.setWindowTitle(titre)
        boite.setText(texte)
        boutons = [boite.addButton(o, QMessageBox.ButtonRole.ActionRole) for o in options]
        boite.addButton(tr("Annuler"), QMessageBox.ButtonRole.RejectRole)
        boite.exec()
        return next((i for i, b in enumerate(boutons) if boite.clickedButton() is b), None)

    def _informer_dialogue(self, titre: str, texte: str) -> None:
        montrer(self, QMessageBox.Icon.Information, titre, texte)

    def _saisir_dialogue(self, plages: dict[str, Any], proposees: dict[str, int]) -> dict[str, int] | None:
        """Overclocking : un curseur et une case par réglage (Core Clock, Memory Clock, Power Limit), limités aux
        bornes permises par les sécurités. Undervolting : une partie à ouvrir (fréquence maximale ou tension)."""
        boite = QDialog(self)
        boite.setWindowTitle(tr("Réglage personnalisé"))
        boite.setMinimumWidth(720)
        v = QVBoxLayout(boite)
        v.addWidget(_label(tr("OVERCLOCKING"), "titre"))
        cases: dict[str, dict[str, QSpinBox]] = {"oc": {}, "uv": {}}
        for ligne in self._lignes_reglage("oc", plages, proposees, cases):
            v.addWidget(ligne)
        bouton_uv = QPushButton()
        bouton_uv.setObjectName("bouton_uv")
        bouton_uv.setCheckable(True)
        haut = QHBoxLayout()
        haut.addWidget(bouton_uv)
        haut.addStretch(1)
        v.addLayout(haut)
        zone_uv = QFrame()
        zone_uv.setObjectName("panneau")
        lz = QVBoxLayout(zone_uv)
        lz.setContentsMargins(16, 12, 16, 12)
        lz.addWidget(_label(tr(EXPLICATION_UV_NVIDIA) if "plafond_gpu_mhz" in plages else tr(EXPLICATION_UV_AMD),
                            "discret", retour=False))
        for ligne in self._lignes_reglage("uv", plages, proposees, cases):
            lz.addWidget(ligne)
        lz.addWidget(_label(tr(CONSEIL_UV), "alerte", retour=False))
        v.addWidget(zone_uv)

        def ouvrir(ouvert: bool) -> None:
            zone_uv.setVisible(ouvert)
            bouton_uv.setText(tr("Undervolting  ▾") if ouvert else tr("Undervolting  ▸"))
            boite.adjustSize()

        bouton_uv.toggled.connect(ouvrir)
        ouvert = bool(cases["uv"]) and choix_propose(plages, proposees) == "uv"
        bouton_uv.setChecked(ouvert)
        ouvrir(ouvert)
        bouton_uv.setVisible(bool(cases["uv"]))  # rien à baisser sur cette carte : pas de partie undervolting
        boutons = QDialogButtonBox()
        boutons.addButton(tr("Appliquer…"), QDialogButtonBox.ButtonRole.AcceptRole)
        boutons.addButton(tr("Annuler"), QDialogButtonBox.ButtonRole.RejectRole)
        boutons.accepted.connect(boite.accept)
        boutons.rejected.connect(boite.reject)
        v.addWidget(boutons)
        if boite.exec() != QDialog.DialogCode.Accepted:
            return None
        lues = {bloc: {cle: c.value() for cle, c in cs.items()} for bloc, cs in cases.items()}
        return valeurs_choisies(bouton_uv.isChecked(), plages, lues)

    @staticmethod
    def _lignes_reglage(bloc: str, plages: dict[str, Any], proposees: dict[str, int],
                        cases: dict[str, dict[str, QSpinBox]]) -> list[QWidget]:
        """Une ligne par réglage : nom en capitales, curseur et case liés, puis une phrase simple et les limites."""
        lignes: list[QWidget] = []
        for cle, (nom, unite, aide) in CASES_PERSONNALISE[bloc].items():
            p = plages.get(cle)
            if p is None or p.min == p.max:
                continue  # absent de cette carte, ou non réglable
            valeur = proposees.get(cle, p.defaut)
            if cle == "plafond_gpu_mhz" and valeur <= 0:
                d = plages.get("decalage_gpu_mhz")
                valeur = p.max - max(0, d.max if d is not None else 0)  # fréquence d'usine : pas encore de baisse
            ligne = QWidget()
            lv = QVBoxLayout(ligne)
            lv.setContentsMargins(0, 6, 0, 6)
            lv.setSpacing(4)
            lv.addWidget(_label(accoler(tr_capitales(nom), f"({unite})"), "nom_reglage", retour=False))
            h = QHBoxLayout()
            curseur = QSlider(Qt.Orientation.Horizontal)
            curseur.setLayoutDirection(Qt.LayoutDirection.LeftToRight)  # le plus haut à droite, comme Afterburner
            curseur.setObjectName(f"curseur:{bloc}:{cle}")
            case = CaseReglage(signe=cle.startswith("decalage"))
            case.setObjectName(f"{bloc}:{cle}")
            case.setSuffix(f" {unite}")
            case.setFixedWidth(140)
            for w in (curseur, case):
                w.setRange(p.min, p.max)
                w.setSingleStep(max(1, p.pas))
            curseur.setPageStep(max(1, p.pas) * 10)
            curseur.valueChanged.connect(case.setValue)
            case.valueChanged.connect(curseur.setValue)
            h.addWidget(curseur, 1)
            h.addWidget(case)
            lv.addLayout(h)
            origine = tr("aucune limite") if cle == "plafond_gpu_mhz" and p.defaut == 0 else f"{p.defaut} {unite}"
            base = tr(aide) + "\n" + tr("Entre {mini} et {maxi} {unite} · origine : {origine}", mini=p.min, maxi=p.max,
                                        unite=unite, origine=origine)
            # Lignes courtes, sans retour automatique : un texte replié est mal mesuré dans la mise en page.
            info = _label(base, "discret", retour=False)
            if cle == "limite_puissance_w" and p.defaut > 0:
                def pourcent(w: int, info: QLabel = info, base: str = base, d: int = p.defaut) -> None:
                    info.setText(f"{base} · " + tr("{part} % de l'origine", part=round(w * 100 / d)))
                case.valueChanged.connect(pourcent)
                pourcent(valeur)
            lv.addWidget(info)
            case.setValue(valeur)
            curseur.setValue(case.value())
            cases[bloc][cle] = case
            lignes.append(ligne)
        return lignes

    def closeEvent(self, ev: Any) -> None:  # noqa: N802 - nom imposé par Qt
        """Fermer la fenêtre pendant une recherche la met en pause : l'avancée est gardée, l'origine remise."""
        if self.fil is not None and self.fil.isRunning():
            if self.figee:  # attendre ne servirait à rien : la fenêtre ne se fermerait jamais
                with contextlib.suppress(Exception):
                    self.carte.windows_ferme(False)  # fermée exprès : rien ne reprend tout seul
                self.rendre_navigateurs()
                self.quitter()  # le surveillant remet l'origine ; la recherche pourra être reprise
                super().closeEvent(ev)
                return
            self.pause()
            if not self.fil.wait(FERMETURE_MS):  # fermer maintenant couperait le fil en plein travail
                self.etape.setText(tr("Fermeture dès que l'étape en cours est finie…"))
                self.fil.finished.connect(self.close, Qt.ConnectionType.UniqueConnection)
                ev.ignore()
                return
        super().closeEvent(ev)

    # ------------------------------------------------------------------ Windows s'éteint ou redémarre
    def fin_de_windows(self, *_: Any) -> None:
        """Mise à jour de la nuit, « Arrêter » du menu Démarrer… : Qt n'appelle pas `closeEvent`, il prévient par
        `commitDataRequest` puis `aboutToQuit`, et Windows laisse à chaque fois 5 secondes. Pause tout de suite : sans
        elle, l'essai coupé en deux serait compté instable. La recherche reprendra toute seule, comme après un
        plantage (`reprise_auto`)."""
        if self.fil is None or not self.fil.isRunning() or self.travailleur is None:
            return
        if not self.arret_voulu and not self.windows_ferme:  # sinon la remise de l'origine est déjà en route
            self.windows_ferme = True
            self.case_eteindre.blockSignals(True)  # « Éteindre le PC » reste noté pour la suite de la recherche
            with contextlib.suppress(OSError):  # disque plein : pause ordinaire
                self.carte.windows_ferme(True)
            self.travailleur.pause()
            QTimer.singleShot(WINDOWS_ENCORE_LA_MS, self._windows_est_reste)
        self.fil.wait(FIN_DE_WINDOWS_MS)

    def _windows_est_reste(self) -> None:
        """L'arrêt de Windows a été annulé : c'est une pause ordinaire, rien ne reprendra tout seul."""
        if not self.windows_ferme:  # une autre recherche a été lancée entre-temps
            return
        if self.fil is not None and self.fil.isRunning():
            QTimer.singleShot(WINDOWS_ENCORE_LA_MS, self._windows_est_reste)
            return
        self.windows_ferme = False
        self.case_eteindre.blockSignals(False)
        extinction.noter(self.dossier, False)
        self.carte.windows_ferme(False)


if __name__ == "__main__":  # pragma: no cover - lancement manuel
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    f = FenetreAccueil()
    f.show()
    sys.exit(app.exec())
