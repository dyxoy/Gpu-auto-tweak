"""Navigateurs sur la puce graphique du processeur tant que Gpu-auto-tweak est ouvert (SPEC.md §9.3).

Demande de l'utilisateur (29/12/2026) : regarder des vidéos pendant une recherche sans gêner la carte. Windows garde, pour
chaque programme, la puce préférée (Paramètres → Système → Écran → Graphiques) dans
`HKEY_CURRENT_USER\\Software\\Microsoft\\DirectX\\UserGpuPreferences` : une valeur par programme, son chemin complet pour
nom, « GpuPreference=1; » pour l'économie d'énergie (la puce du processeur). D'autres réglages (« AutoHDREnable=… ») peuvent
partager le même texte : ils sont gardés. Un programme ne lit ce choix qu'en s'ouvrant.

Règles :
- l'ancienne valeur est notée dans `navigateurs.json` AVANT toute écriture, et remise à la fermeture ; après un plantage, à
  l'ouverture suivante, à la fin d'une reprise automatique ou à la désinstallation ;
- une valeur que l'utilisateur a changée entre-temps n'est jamais écrasée ;
- pendant une mise à jour, la nouvelle fenêtre s'ouvre avant que l'ancienne ne se ferme : seule la dernière qui a réglé les
  navigateurs remet tout (`proprietaire`).

Navigateurs installés : `Software\\Clients\\StartMenuInternet` (documentation de Microsoft, « Registering Programs with
Client Types »). Rien n'est lancé d'après ces clés, que n'importe quel programme peut écrire.

Écriture et remise essayées pour de vrai sur les machines Windows de GitHub. Effet sur un navigateur avec un vrai
processeur : à tester sur le PC.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any

from ..fichiers import ecrire_json, lire_json
from ..langue import a_traduire, liste, tr
from . import options, puces_integrees

PREFERENCES = r"Software\Microsoft\DirectX\UserGpuPreferences"
CLIENTS = r"Software\Clients\StartMenuInternet"
UTILISATEUR, MACHINE = "HKEY_CURRENT_USER", "HKEY_LOCAL_MACHINE"
FICHIER = "navigateurs.json"
CLE = "navigateurs_sur_la_puce"
NOMS = {"chrome": "Google Chrome", "msedge": "Microsoft Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera",
        "vivaldi": "Vivaldi"}
IGNORES = ("iexplore.exe", "launcher.exe")  # Internet Explorer n'existe plus ; lanceur d'Opera : voir `_programmes`
MAX = 20
REFUS = a_traduire("Le changement n'a pas pu être fait : vos navigateurs restent comme avant.")


def _racine(w: Any, nom: str) -> Any:
    return w.HKEY_CURRENT_USER if nom == UTILISATEUR else w.HKEY_LOCAL_MACHINE


class Registre:
    """Le registre de Windows. Écriture : seulement les préférences graphiques de l'utilisateur."""

    def sous_cles(self, racine: str, cle: str) -> list[str]:
        import winreg as w  # Windows seulement

        noms: list[str] = []
        try:
            with w.OpenKey(_racine(w, racine), cle) as k:  # type: ignore[attr-defined]
                while len(noms) < MAX:
                    noms.append(w.EnumKey(k, len(noms)))  # type: ignore[attr-defined]
        except OSError:  # clé absente, ou plus de sous-clé
            pass
        return noms

    def lire(self, racine: str, cle: str, nom: str) -> Any:
        """La valeur, ou None si elle n'existe pas."""
        import winreg as w

        try:
            with w.OpenKey(_racine(w, racine), cle) as k:  # type: ignore[attr-defined]
                valeur, genre = w.QueryValueEx(k, nom)  # type: ignore[attr-defined]
        except FileNotFoundError:
            return None
        return w.ExpandEnvironmentStrings(valeur) if genre == w.REG_EXPAND_SZ else valeur  # type: ignore[attr-defined]

    def ecrire(self, programme: str, texte: str) -> None:
        import winreg as w

        with w.CreateKey(w.HKEY_CURRENT_USER, PREFERENCES) as k:  # type: ignore[attr-defined]
            w.SetValueEx(k, programme, 0, w.REG_SZ, texte)  # type: ignore[attr-defined]

    def effacer(self, programme: str) -> None:
        import winreg as w

        with w.OpenKey(w.HKEY_CURRENT_USER, PREFERENCES, 0, w.KEY_SET_VALUE) as k:  # type: ignore[attr-defined]
            w.DeleteValue(k, programme)  # type: ignore[attr-defined]


def _programmes(commande: Any) -> list[str]:
    """« "C:\\…\\chrome.exe" --options » → le programme. Sur un disque de ce PC seulement, jamais un partage réseau."""
    m = re.match(r'\s*(?:"([^"]+)"|(.+?\.exe)(?:\s|$))', commande, re.IGNORECASE) if isinstance(commande, str) else None
    if m is None:
        return []
    p = PureWindowsPath(m[1] or m[2])
    if not re.fullmatch(r"[A-Za-z]:", p.drive) or not p.is_absolute() or p.suffix.lower() != ".exe":
        return []
    if p.name.lower() == "launcher.exe":  # Opera : le lanceur ouvre opera.exe, dans le même dossier
        return [str(p.with_name("opera.exe"))]
    return [] if p.name.lower() in IGNORES else [str(p)]


def trouver(registre: Any, existe: Callable[[str], bool] = os.path.isfile) -> list[str]:
    """Les navigateurs installés, pour tous les comptes ou pour celui-ci."""
    vus: dict[str, str] = {}
    for racine in (MACHINE, UTILISATEUR):
        for client in registre.sous_cles(racine, CLIENTS):
            for programme in _programmes(registre.lire(racine, rf"{CLIENTS}\{client}\shell\open\command", "")):
                if existe(programme):
                    vus.setdefault(programme.casefold(), programme)
    return list(vus.values())[:MAX]


def nom_affiche(programme: str) -> str:
    base = PureWindowsPath(programme).stem
    return NOMS.get(base.lower(), base)


def avec_puce(ancien: str | None) -> str:
    """Le même texte, avec la puce du processeur pour préférence."""
    autres = [x.strip() for x in (ancien or "").split(";")
              if x.strip() and not x.strip().lower().startswith("gpupreference=")]
    return ";".join([*autres, "GpuPreference=1"]) + ";"


def _lire_note(dossier: Path) -> tuple[str, dict[str, str | None]]:
    d = lire_json(dossier / FICHIER) or {}
    avant = d.get("avant")
    propre = {p: a for p, a in avant.items() if a is None or isinstance(a, str)} if isinstance(avant, dict) else {}
    return str(d.get("proprietaire", "")), propre


def remettre(dossier: Path, registre: Any = None, proprietaire: str | None = None) -> bool:
    """Tout comme avant. ``proprietaire`` : seulement si c'est encore cette fenêtre qui a réglé les navigateurs. Faux : une
    valeur n'a pas pu être remise, elle reste notée pour la prochaine fois."""
    fichier = dossier / FICHIER
    if not fichier.exists():
        return True
    a_qui, avant = _lire_note(dossier)
    if proprietaire is not None and a_qui != proprietaire:
        return True
    r = registre if registre is not None else Registre()
    rates: dict[str, str | None] = {}
    for programme, ancien in avant.items():
        try:
            if r.lire(UTILISATEUR, PREFERENCES, programme) != avec_puce(ancien):
                continue  # changée depuis par l'utilisateur, ou jamais écrite
            if ancien is None:
                r.effacer(programme)
            else:
                r.ecrire(programme, ancien)
        except OSError:
            rates[programme] = ancien
        except ValueError:  # fichier abîmé : ce nom n'a jamais pu être écrit
            continue
    try:
        if rates:
            ecrire_json(fichier, {"proprietaire": a_qui, "avant": rates})
        else:
            fichier.unlink(missing_ok=True)
    except OSError:  # relue la prochaine fois : une valeur déjà remise n'est plus touchée
        pass
    return not rates


@dataclass
class Navigateurs:
    """La case « Je veux utiliser mon navigateur pendant une recherche », sur la vraie carte."""

    dossier: Path
    registre: Any = field(default_factory=Registre)
    puces: Callable[[], object] = puces_integrees.integrees  # vide : aucune puce dans le processeur
    existe: Callable[[str], bool] = os.path.isfile
    proprietaire: str = field(default_factory=lambda: f"{os.getpid()}-{os.urandom(4).hex()}")
    regles: list[str] = field(default_factory=list)  # noms des navigateurs réglés
    raison: str = ""  # pourquoi rien n'a pu être réglé

    def voulu(self) -> bool:
        return options.lire(self.dossier, CLE)

    def ouverture(self) -> None:
        """Fenêtre ouverte : la case est peut-être cochée, ou la dernière fermeture était un plantage."""
        if self.voulu():
            self.appliquer()
        else:
            remettre(self.dossier, self.registre)

    def appliquer(self) -> bool:
        self.regles, self.raison = [], ""
        if not self.puces():
            self.raison = tr("Windows ne voit pas de puce graphique dans le processeur. Activez-la dans le BIOS de votre carte "
                             "mère, puis cochez de nouveau cette case.")
            remettre(self.dossier, self.registre)
            return False
        try:
            programmes = trouver(self.registre, self.existe)
            if not programmes:
                self.raison = tr("Aucun navigateur trouvé sur ce PC.")
                return False
            avant = _lire_note(self.dossier)[1]
            a_ecrire: dict[str, str] = {}
            for p in programmes:
                actuel = self.registre.lire(UTILISATEUR, PREFERENCES, p)
                if actuel is not None and not isinstance(actuel, str):
                    continue  # forme inconnue : pas touchée
                if p in avant and actuel == avec_puce(avant[p]):
                    continue  # déjà réglé par nous : l'ancienne valeur est notée
                avant.pop(p, None)
                if actuel != avec_puce(actuel):  # sinon : choix de l'utilisateur, rien à faire ni à remettre
                    avant[p], a_ecrire[p] = actuel, avec_puce(actuel)
            ecrire_json(self.dossier / FICHIER, {"proprietaire": self.proprietaire, "avant": avant})
            for p, texte in a_ecrire.items():
                self.registre.ecrire(p, texte)
        except OSError:
            self.fermeture()
            self.raison = tr(REFUS)
            return False
        self.regles = [nom_affiche(p) for p in programmes]
        return True

    def choisir(self, oui: bool) -> bool:
        """La case vient d'être touchée. Faux : elle doit rester décochée (`raison`)."""
        if oui and not self.appliquer():
            return False
        try:
            options.garder(self.dossier, **{CLE: oui})
        except OSError:  # disque plein : la case resterait décochée, et les navigateurs réglés
            if oui:
                self.fermeture()
                self.regles, self.raison = [], tr(REFUS)
                return False
        if not oui:
            self.regles, self.raison = [], ""
            remettre(self.dossier, self.registre)
        return True

    def fermeture(self) -> None:
        remettre(self.dossier, self.registre, self.proprietaire)

    def etat(self) -> str:
        return tr("Navigateurs réglés : {navigateurs}.", navigateurs=liste(self.regles)) if self.regles else self.raison
