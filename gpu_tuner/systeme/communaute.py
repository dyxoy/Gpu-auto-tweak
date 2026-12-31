"""Résultats de la communauté, sans serveur (SPEC.md §15 bis) : chaque partage est un ticket public du dépôt GitHub.

- Partager : le navigateur s'ouvre sur un ticket déjà rempli (modèle de la carte, mode, gains mesurés, version du
  logiciel) ; c'est l'utilisateur qui le valide, avec son compte GitHub. Le logiciel n'envoie rien lui-même.
- Voir : les tickets portant `ETIQUETTE` sont lus sans compte, une fois par ouverture de la fenêtre, quand « Mes
  résultats » s'affiche. L'étiquette est posée par le modèle `.github/ISSUE_TEMPLATE/resultat_communaute.yml`.
- Départ de la recherche : le décalage GPU stable de la même carte et du même mode (`depart`), à partir de
  `COMPTES_MIN` comptes différents. Ce n'est qu'un point de départ : chaque réglage est essayé et validé sur la carte.
  La mémoire, trop différente d'une carte à l'autre, n'y gagnait rien en simulation : elle part toujours de l'origine.
- Tout le monde peut écrire un ticket : aucun texte d'un partage n'est affiché, seulement des nombres.
- Faux résultats : un seul partage par compte, carte et mode (le plus récent), valeurs impossibles écartées,
  médiane plutôt que moyenne, départ de la recherche prudent et plafonné (`depart`). Pour écarter un ticket : lui
  retirer l'étiquette ou le supprimer.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from statistics import median
from typing import Any
from urllib.parse import urlencode

from ..langue import a_traduire
from ..modeles import Mode
from ..securite.bornes import BORNES_PROPRES_MAX
from .mise_a_jour import DELAI_S, DEPOT

ETIQUETTE = "resultat-communaute"
MODELE = "resultat_communaute.yml"
ADRESSE = f"https://api.github.com/repos/{DEPOT}/issues?labels={ETIQUETTE}&state=all&per_page=100&page="
NOUVEAU = f"https://github.com/{DEPOT}/issues/new?"
PAGES_MAX = 5
DUREE_MAX_S = 20.0  # au-delà, on se contente des partages déjà lus
TICKET_MAX = 8000  # caractères : un vrai partage en fait moins de 1 000
MODES = {Mode.OC: "1", Mode.OC_UV: "2", Mode.UV: "3"}
# Au-delà, ce n'est pas un résultat de ce logiciel : le partage est ignoré.
LIMITES = {"performances": (-15.0, 30.0), "temperature": (-40.0, 40.0), "consommation": (-300.0, 200.0),
           "decalage_gpu_mhz": (0.0, BORNES_PROPRES_MAX["decalage_gpu_mhz"])}
CHAMPS = {"Carte": "carte", "Mode": "mode", "Performances (%)": "performances", "Température (°C)": "temperature",
          "Consommation (W)": "consommation", "Décalage GPU (MHz)": "decalage_gpu_mhz",
          "Fréquence max GPU (MHz)": "plafond_gpu_mhz"}
# Écrits dans le ticket (absents des partages d'avant la démo 21) ; les deux derniers, pour les lecteurs seulement.
REGLAGES = ("decalage_gpu_mhz", "plafond_gpu_mhz", "decalage_vram_mhz")
# Départ de la recherche : à partir de 2 comptes, la valeur du quart le plus bas (la plus basse jusqu'à 4 comptes),
# jamais plus haut que +300 MHz. Mesuré en simulation, carte comme la RTX 5070, deux faux partages à +500 : 4,1 essais
# instables par recherche au lieu de 6,9 (4,8 sans départ), et à peine moins de temps gagné quand ils sont honnêtes.
COMPTES_MIN = 2
DEPART_MAX = 300
TEXTE_DEPART = a_traduire("La recherche part de réglages stables partagés par d'autres joueurs qui ont la même carte, "
                          "pour faire moins d'essais. Tout est quand même testé sur la vôtre.")


@dataclass(frozen=True)
class Partage:
    compte: str
    carte: str
    mode: Mode
    performances: float
    temperature: float | None
    consommation: float | None
    decalage_gpu: int | None = None


@dataclass(frozen=True)
class Resume:
    nombre: int
    performances: float
    temperature: float | None
    consommation: float | None


def nom_carte(nom: str) -> str:
    """Le même nom, qu'il commence par « NVIDIA » ou non."""
    return re.sub(r"^nvidia ", "", " ".join(nom.split()).casefold())


def _texte(x: float | None) -> str:
    return "" if x is None else f"{x:+.1f}"


def adresse_partage(carte: str, mode: Mode, performances: float, temperature: float | None,
                    consommation: float | None, version: str, reglages: Mapping[str, int] | None = None) -> str:
    valeurs = {c: str(v) if (v := (reglages or {}).get(c)) else "" for c in REGLAGES}  # 0 : pas de changement
    return NOUVEAU + urlencode({
        "template": MODELE, "title": f"[Résultat] {carte} · mode {MODES[mode]} · {_texte(performances)} %",
        "carte": carte, "mode": MODES[mode], "performances": _texte(performances),
        "temperature": _texte(temperature), "consommation": _texte(consommation), **valeurs, "version": version})


def _nombre(champ: str, texte: str) -> float | None:
    """None : non renseigné. ValueError : illisible ou impossible."""
    if texte in ("", "_No response_"):
        return None
    x = float(texte.replace(",", ".").replace("−", "-"))
    bas, haut = LIMITES[champ]
    if not bas <= x <= haut:  # écarte aussi « nan »
        raise ValueError(texte)
    return x


def _champs(corps: str) -> dict[str, str]:
    """« ### Libellé », puis sa valeur. Ligne par ligne : une expression régulière mettait des secondes sur un texte
    piégé (des milliers d'espaces)."""
    lu: dict[str, str] = {}
    champ = None
    for ligne in corps[:TICKET_MAX].split("\n"):
        if ligne.startswith("### "):
            champ = CHAMPS.get(ligne[4:].strip())
            if champ:
                lu[champ] = ""
        elif champ:
            lu[champ] += f"{ligne}\n"
    return {c: v.strip() for c, v in lu.items()}


def lire_ticket(ticket: Any) -> Partage | None:
    """Un ticket du modèle ; None s'il est incomplet ou impossible."""
    try:
        lu = _champs(str(ticket["body"]))
        perf = _nombre("performances", lu["performances"])
        mode = {n: m for m, n in MODES.items()}[lu["mode"]]
        if perf is None or not lu["carte"]:
            return None
        if mode == Mode.OC and lu.get("plafond_gpu_mhz", "") not in ("", "0", "_No response_"):
            lu["decalage_gpu_mhz"] = ""  # trouvé avec l'undervolting en plus : trop haut pour partir sans lui
        gpu = _nombre("decalage_gpu_mhz", lu.get("decalage_gpu_mhz", ""))
        if mode == Mode.OC and gpu == 0:  # sans doute la case « Cœur » décochée : ne dit rien du cœur
            gpu = None
        return Partage(str(ticket["user"]["login"]), nom_carte(lu["carte"]), mode, perf,
                       _nombre("temperature", lu.get("temperature", "")),
                       _nombre("consommation", lu.get("consommation", "")),
                       None if gpu is None else round(gpu))
    except (KeyError, TypeError, ValueError):
        return None


def lire_page(page: int) -> Any:
    from ..installation.reseau import lire_api

    return lire_api(f"{ADRESSE}{page}", DELAI_S)


def lire(page: Callable[[int], Any] = lire_page) -> tuple[bool, list[Partage]]:
    """(GitHub a répondu, partages du plus récent au plus ancien). Ne lève jamais : ce qui est déjà lu est gardé."""
    partages: list[Partage] = []
    repondu, fin = False, time.monotonic() + DUREE_MAX_S
    try:
        for n in range(1, PAGES_MAX + 1):
            tickets = page(n)
            if isinstance(tickets, list):
                repondu = True
                partages += [p for t in tickets if (p := lire_ticket(t)) is not None]
            if (tickets is not None and len(tickets) < 100) or time.monotonic() > fin:
                break  # None : page bourrée de faux tickets géants, les suivantes restent lisibles
    except Exception:  # noqa: BLE001 - hors ligne, limite de GitHub…
        pass
    return repondu, partages


def _un_par_compte(partages: list[Partage], carte: str, mode: Mode) -> list[Partage]:
    par_compte: dict[str, Partage] = {}
    for p in partages:
        if p.carte == nom_carte(carte) and p.mode == mode:
            par_compte.setdefault(p.compte, p)  # le plus récent d'abord
    return list(par_compte.values())


def depart(partages: list[Partage], carte: str, mode: Mode) -> tuple[int, int] | None:
    """(nombre de comptes, décalage GPU dont la recherche peut partir), ou None s'il n'y en a pas assez."""
    connus = sorted(p.decalage_gpu for p in _un_par_compte(partages, carte, mode) if p.decalage_gpu is not None)
    if len(connus) < COMPTES_MIN:
        return None
    return len(connus), min(connus[(len(connus) - 1) // 4], DEPART_MAX)


def resumer(partages: list[Partage], carte: str, mode: Mode) -> Resume | None:
    gardes = _un_par_compte(partages, carte, mode)
    if not gardes:
        return None

    def milieu(valeurs: list[float | None]) -> float | None:
        connues = [v for v in valeurs if v is not None]
        return median(connues) if connues else None

    return Resume(len(gardes), median(p.performances for p in gardes), milieu([p.temperature for p in gardes]),
                  milieu([p.consommation for p in gardes]))
