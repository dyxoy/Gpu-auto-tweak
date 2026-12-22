"""Résultats de la communauté, sans serveur (SPEC.md §15 bis) : chaque partage est un ticket public du dépôt GitHub.

- Partager : le navigateur s'ouvre sur un ticket déjà rempli (modèle de la carte, mode, gains mesurés, version du
  logiciel) ; c'est l'utilisateur qui le valide, avec son compte GitHub. Le logiciel n'envoie rien lui-même.
- Voir : les tickets portant `ETIQUETTE` sont lus sans compte, une fois par ouverture de la fenêtre, quand « Mes
  résultats » s'affiche. L'étiquette est posée par le modèle `.github/ISSUE_TEMPLATE/resultat_communaute.yml`.
- Faux résultats : un seul partage par compte, carte et mode (le plus récent), valeurs impossibles écartées,
  médiane plutôt que moyenne. Pour écarter un ticket : lui retirer l'étiquette ou le supprimer.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from statistics import median
from typing import Any
from urllib.parse import urlencode

from ..modeles import Mode
from .mise_a_jour import DELAI_S, DEPOT, TAILLE_MAX

ETIQUETTE = "resultat-communaute"
MODELE = "resultat_communaute.yml"
ADRESSE = f"https://api.github.com/repos/{DEPOT}/issues?labels={ETIQUETTE}&state=all&per_page=100&page="
NOUVEAU = f"https://github.com/{DEPOT}/issues/new?"
PAGES_MAX = 5
MODES = {Mode.OC: "1", Mode.OC_UV: "2", Mode.UV: "3"}
# Au-delà, ce n'est pas un résultat de ce logiciel : le partage est ignoré.
LIMITES = {"performances": (-15.0, 30.0), "temperature": (-40.0, 40.0), "consommation": (-300.0, 200.0)}
CHAMPS = {"Carte": "carte", "Mode": "mode", "Performances (%)": "performances", "Température (°C)": "temperature",
          "Consommation (W)": "consommation"}


@dataclass(frozen=True)
class Partage:
    compte: str
    carte: str
    mode: Mode
    performances: float
    temperature: float | None
    consommation: float | None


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
                    consommation: float | None, version: str) -> str:
    return NOUVEAU + urlencode({
        "template": MODELE, "title": f"[Résultat] {carte} · mode {MODES[mode]} · {_texte(performances)} %",
        "carte": carte, "mode": MODES[mode], "performances": _texte(performances),
        "temperature": _texte(temperature), "consommation": _texte(consommation), "version": version})


def _nombre(champ: str, texte: str) -> float | None:
    """None : non renseigné. ValueError : illisible ou impossible."""
    if texte in ("", "_No response_"):
        return None
    x = float(texte.replace(",", ".").replace("−", "-"))
    bas, haut = LIMITES[champ]
    if not bas <= x <= haut:  # écarte aussi « nan »
        raise ValueError(texte)
    return x


def lire_ticket(ticket: Any) -> Partage | None:
    """Un ticket du modèle (« ### Champ », puis sa valeur) ; None s'il est incomplet ou impossible."""
    try:
        morceaux = re.split(r"^### (.+?)\s*$", str(ticket["body"]), flags=re.MULTILINE)
        lu = {CHAMPS[t]: v.strip() for t, v in zip(morceaux[1::2], morceaux[2::2], strict=True) if t in CHAMPS}
        perf = _nombre("performances", lu["performances"])
        mode = {n: m for m, n in MODES.items()}[lu["mode"]]
        if perf is None or not lu["carte"]:
            return None
        return Partage(str(ticket["user"]["login"]), nom_carte(lu["carte"]), mode, perf,
                       _nombre("temperature", lu.get("temperature", "")),
                       _nombre("consommation", lu.get("consommation", "")))
    except (KeyError, TypeError, ValueError):
        return None


def lire_page(page: int) -> Any:
    from ..installation.reseau import _ouvrir

    with _ouvrir(f"{ADRESSE}{page}", "application/vnd.github+json", delai_s=DELAI_S) as reponse:
        return json.loads(reponse.read(TAILLE_MAX).decode("utf-8"))


def lire(page: Callable[[int], Any] = lire_page) -> tuple[bool, list[Partage]]:
    """(GitHub a répondu, partages du plus récent au plus ancien). Ne lève jamais."""
    partages: list[Partage] = []
    try:
        for n in range(1, PAGES_MAX + 1):
            tickets = page(n)
            if not isinstance(tickets, list):
                return False, []
            partages += [p for t in tickets if (p := lire_ticket(t)) is not None]
            if len(tickets) < 100:
                break
    except Exception:  # noqa: BLE001 - hors ligne, limite de GitHub…
        return False, []
    return True, partages


def resumer(partages: list[Partage], carte: str, mode: Mode) -> Resume | None:
    par_compte: dict[str, Partage] = {}
    for p in partages:
        if p.carte == nom_carte(carte) and p.mode == mode:
            par_compte.setdefault(p.compte, p)  # le plus récent d'abord
    if not par_compte:
        return None
    gardes = list(par_compte.values())

    def milieu(valeurs: list[float | None]) -> float | None:
        connues = [v for v in valeurs if v is not None]
        return median(connues) if connues else None

    return Resume(len(gardes), median(p.performances for p in gardes), milieu([p.temperature for p in gardes]),
                  milieu([p.consommation for p in gardes]))
