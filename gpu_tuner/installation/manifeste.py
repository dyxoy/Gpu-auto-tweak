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
    source: str  # winget:ID | url:https://… | github:Compte/Depot@tag | steam:APPID | page:https://…
    domaines_editeur: list[str]  # « editeur.com » ou, sur un hébergeur partagé, « github.com/Compte »
    url_editeur: str = ""
    sha256: str = ""
    signataire: str = ""
    taille_octets: int = 0
    options_silencieuses: list[str] = field(default_factory=list)
    # Case cochée d'office sur l'écran des outils. Faux seulement pour un outil facultatif qui demande une étape
    # à la main (licence affichée par l'outil lui-même) : par défaut, l'installation ne demande alors qu'un clic.
    coche_par_defaut: bool = True
    # Source « github: » : le fichier de la version publiée est choisi par ce motif (un seul doit correspondre).
    motif_fichier: str = ""
    # Empreinte du PROGRAMME lui-même (après décompression d'une archive), relevée sur le PC : suffit à
    # fixer la version testée quand l'empreinte du fichier téléchargé n'est pas connue.
    sha256_programme: str = ""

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
        if self.type_source == "github":
            compte, depot, tag = github(self.valeur_source)
            return f"https://github.com/{compte}/{depot}/releases/tag/{tag}"
        return self.url_editeur or self.url_licence


# Hébergeurs partagés : n'importe qui peut y publier. Le domaine seul ne prouve rien ; il faut le compte
# de l'éditeur (ex. « github.com/GameTechDev »).
HEBERGEURS_PARTAGES = {"github.com", "gitlab.com", "bitbucket.org", "sourceforge.net", "codeberg.org",
                       "raw.githubusercontent.com", "objects.githubusercontent.com",
                       "release-assets.githubusercontent.com"}


def github(valeur: str) -> tuple[str, str, str]:
    """« Compte/Depot@tag » → (compte, dépôt, tag)."""
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)@([\w.+-]+)", valeur)
    if m is None:
        raise ManifesteInvalide(f"source GitHub mal écrite : {valeur} (attendu Compte/Depot@tag)")
    return m.group(1), m.group(2), m.group(3)


def domaine_autorise(url: str, domaines: list[str]) -> bool:
    """Vrai si l'URL (HTTPS) est sur un domaine de l'éditeur. Une entrée « hôte/compte » exige aussi que le
    chemin commence par ce compte (insensible à la casse, comme GitHub)."""
    u = urlparse(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.port not in (None, 443):
        return False
    h = u.hostname.lower()
    for d in domaines:
        hote, _, compte = d.lower().partition("/")
        if not (h == hote or h.endswith("." + hote)):
            continue
        if not compte:
            return True
        if (u.path.lower() + "/").startswith("/" + compte.strip("/") + "/"):
            return True
    return False


def verifier(o: OutilExterne) -> None:
    if o.type_source not in ("winget", "url", "github", "steam", "page"):
        raise ManifesteInvalide(f"{o.id} : type de source inconnu ({o.source})")
    for d in o.domaines_editeur:
        if d.lower().strip("/") in HEBERGEURS_PARTAGES:
            raise ManifesteInvalide(f"{o.id} : {d} est un hébergeur partagé : indiquer le compte de l'éditeur "
                                    f"(ex. {d}/NomDuCompte)")
    for url in [o.valeur_source if o.type_source in ("url", "page") else "", o.url_editeur]:
        if url and not domaine_autorise(url, o.domaines_editeur):
            raise ManifesteInvalide(f"{o.id} : {url} n'est pas sur un domaine de l'éditeur "
                                    f"({', '.join(o.domaines_editeur)}) — jamais de site miroir")
    if o.type_source == "github":
        compte, _, _ = github(o.valeur_source)
        if f"github.com/{compte}".lower() not in [d.lower().strip("/") for d in o.domaines_editeur]:
            raise ManifesteInvalide(f"{o.id} : le compte GitHub {compte} n'est pas celui de l'éditeur "
                                    f"({', '.join(o.domaines_editeur)})")
        if not o.motif_fichier:
            raise ManifesteInvalide(f"{o.id} : source GitHub sans motif_fichier")
    if o.sha256_programme and not re.fullmatch(r"[0-9A-Fa-f]{64}", o.sha256_programme):
        raise ManifesteInvalide(f"{o.id} : empreinte SHA-256 du programme mal formée")
    if not o.facultatif and not o.coche_par_defaut:
        raise ManifesteInvalide(f"{o.id} : un outil nécessaire ne peut pas être décoché par défaut")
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
