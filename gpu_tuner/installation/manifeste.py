"""Lecture et contrôle du fichier unique des versions testées (`donnees/outils.toml`)."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

CHEMIN_DEFAUT = Path(__file__).resolve().parents[2] / "donnees" / "outils.toml"


class ManifesteInvalide(Exception):
    pass


@dataclass
class OutilExterne:
    id: str
    nom: str
    role: str
    editeur: str
    licence: str
    url_licence: str
    facultatif: bool
    requis_pour: list[str]
    version: str
    source: str  # winget:ID | url:https://… | steam:APPID | page:https://…
    domaines_editeur: list[str]
    url_editeur: str = ""
    sha256: str = ""
    signataire: str = ""
    taille_octets: int = 0
    options_silencieuses: list[str] = field(default_factory=list)

    @property
    def type_source(self) -> str:
        return self.source.split(":", 1)[0]

    @property
    def valeur_source(self) -> str:
        return self.source.split(":", 1)[1]

    @property
    def lien_officiel(self) -> str:
        if self.type_source in ("url", "page"):
            return self.valeur_source
        if self.type_source == "steam":
            return f"https://store.steampowered.com/app/{self.valeur_source}"
        return self.url_editeur or self.url_licence


def _domaine_autorise(url: str, domaines: list[str]) -> bool:
    u = urlparse(url)
    if u.scheme != "https" or not u.hostname:
        return False
    h = u.hostname.lower()
    return any(h == d or h.endswith("." + d) for d in domaines)


def verifier(o: OutilExterne) -> None:
    if o.type_source not in ("winget", "url", "steam", "page"):
        raise ManifesteInvalide(f"{o.id} : type de source inconnu ({o.source})")
    for url in [o.valeur_source if o.type_source in ("url", "page") else "", o.url_editeur]:
        if url and not _domaine_autorise(url, o.domaines_editeur):
            raise ManifesteInvalide(f"{o.id} : {url} n'est pas sur un domaine de l'éditeur "
                                    f"({', '.join(o.domaines_editeur)}) — jamais de site miroir")
    if o.sha256 and not re.fullmatch(r"[0-9A-Fa-f]{64}", o.sha256):
        raise ManifesteInvalide(f"{o.id} : empreinte SHA-256 mal formée")


def charger(chemin: Path | str = CHEMIN_DEFAUT) -> list[OutilExterne]:
    donnees = tomllib.loads(Path(chemin).read_text(encoding="utf-8"))
    outils = [OutilExterne(**d) for d in donnees.get("outil", [])]
    ids = [o.id for o in outils]
    if len(ids) != len(set(ids)):
        raise ManifesteInvalide("identifiant d'outil en double")
    for o in outils:
        verifier(o)
    return outils
