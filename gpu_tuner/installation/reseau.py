"""Versions réelles des interfaces de `gestionnaire.py` (téléchargement, GitHub, exécution). À tester sur le PC.

- Téléchargement en HTTPS (bibliothèque standard, certificats du système), taille plafonnée.
- GitHub : liste officielle des fichiers d'une version publiée (API publique, sans compte ni jeton).
- winget n'est pas utilisé : il demande d'accepter les conditions de ses sources ; les fichiers sont pris
  directement chez l'éditeur (`url_editeur`), vérifiés par leur empreinte comme avant.
- Exécution : une archive ZIP est décompressée (chemins contrôlés), un installateur est lancé avec ses
  options silencieuses (relevées dans le manifeste winget officiel), un programme seul est copié.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
import webbrowser
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any

from ..langue import trt
from .gestionnaire import ErreurTelechargement, HorsLigne

TAILLE_MAX = 2 * 1024 ** 3  # aucun outil ne pèse autant : au-delà, le téléchargement est refusé
DELAI_S = 60
ARRET = threading.Event()  # « Pause », « Arrêter » ou fenêtre fermée pendant un téléchargement (jusqu'à 1 Go)
AGENT = "gpu-tuner"  # nom générique, aucune information sur l'utilisateur


def _ouvrir(url: str, accepte: str = "*/*", entetes: dict[str, str] | None = None,
            delai_s: float = DELAI_S) -> Any:
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": accepte, **(entetes or {})})
    try:
        return urllib.request.urlopen(requete, timeout=delai_s)  # noqa: S310 - adresses du manifeste, en https
    except urllib.error.HTTPError as e:
        raise ErreurTelechargement(trt("le serveur a répondu {code}", code=e.code)) from e
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise HorsLigne(str(e)) from e


class TelechargeurHttps:
    def telecharger(self, url: str, destination: Path) -> None:
        if not url.startswith("https://"):
            raise ErreurTelechargement(trt("adresse non sécurisée refusée : {adresse}", adresse=url))
        if ARRET.is_set():
            raise ErreurTelechargement(trt("téléchargement arrêté à votre demande"))
        recu = 0
        with _ouvrir(url) as reponse, open(destination, "wb") as f:
            while bloc := reponse.read(1 << 20):
                recu += len(bloc)
                if ARRET.is_set():
                    raise ErreurTelechargement(trt("téléchargement arrêté à votre demande"))
                if recu > TAILLE_MAX:
                    raise ErreurTelechargement(trt("fichier anormalement gros"))
                f.write(bloc)


class GitHubApi:
    """Sans jeton : 60 appels par heure et par adresse. À la publication (machines partagées de GitHub Actions),
    le jeton de la publication est passé dans GITHUB_TOKEN ; il n'est envoyé qu'à api.github.com."""

    def __init__(self, jeton: str | None = None) -> None:
        self.jeton = jeton if jeton is not None else os.environ.get("GITHUB_TOKEN", "")

    def fichiers_version(self, compte: str, depot: str, tag: str) -> list[tuple[str, str]]:
        url = f"https://api.github.com/repos/{compte}/{depot}/releases/tags/{tag}"
        entetes = {"Authorization": f"Bearer {self.jeton}"} if self.jeton else {}
        with _ouvrir(url, "application/vnd.github+json", entetes) as reponse:
            version = json.loads(reponse.read().decode("utf-8"))
        return [(a["name"], a["browser_download_url"]) for a in version.get("assets", [])]


class SansWinget:
    """winget n'est jamais utilisé par l'installation automatique (conditions à accepter, sources tierces)."""

    def disponible(self) -> bool:
        return False

    def url_installateur(self, identifiant: str, version: str) -> str | None:
        return None

    def telecharger(self, identifiant: str, version: str, dossier: Path) -> Path:
        raise ErreurTelechargement("winget n'est pas utilisé")


class SignaturesWindows:
    """Signature Authenticode lue par Windows (Get-AuthenticodeSignature). Sans Windows : aucune."""

    def __init__(self, lancer: Callable[..., Any] = subprocess.run) -> None:
        self.lancer = lancer

    def signataire(self, fichier: Path) -> str | None:
        script = (f"$s = Get-AuthenticodeSignature -LiteralPath '{str(fichier).replace(chr(39), chr(39) * 2)}'; "
                  "@{ statut = [string]$s.Status; sujet = [string]$s.SignerCertificate.Subject } | ConvertTo-Json")
        try:
            p = self.lancer(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                            capture_output=True, text=True, timeout=60)
            r = json.loads(p.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        return r.get("sujet") or None if r.get("statut") == "Valid" else None


class ExecuteurOutils:
    """Installe dans `dossier` : ZIP décompressé dans `dossier/<nom du zip>`, programme seul copié dans
    `dossier/<nom du programme>/`, installateur lancé avec ses options silencieuses (attendu jusqu'au bout)."""

    def __init__(self, dossier: Path, lancer: Callable[..., Any] = subprocess.run) -> None:
        self.dossier = dossier
        self.lancer = lancer

    def installer(self, fichier: Path, options: list[str]) -> int:
        if zipfile.is_zipfile(fichier):
            cible = self.dossier / fichier.stem
            shutil.rmtree(cible, ignore_errors=True)
            decompresser(fichier, cible)
            return 0
        if options:
            try:
                return int(self.lancer([str(fichier), *options], timeout=30 * 60).returncode)
            except (OSError, subprocess.SubprocessError):
                return 1
        cible = self.dossier / fichier.stem
        cible.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fichier, cible / fichier.name)
        return 0

    def ouvrir(self, adresse: str) -> None:
        webbrowser.open(adresse)

    def desinstaller(self, outil_id: str) -> int:
        return 1  # pas de désinstallation automatique des outils de tiers (ils ont leur propre désinstalleur)


def decompresser(archive: Path, cible: Path) -> None:
    """Décompression sans jamais écrire hors de `cible` (noms absolus, « .. » et lecteurs refusés)."""
    cible.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for membre in z.infolist():
            brut = membre.filename.replace("\\", "/")
            nom = PurePosixPath(brut)
            if brut.startswith("/") or ":" in brut or ".." in nom.parts:
                continue
            chemin = cible.joinpath(*nom.parts)
            if membre.is_dir():
                chemin.mkdir(parents=True, exist_ok=True)
                continue
            chemin.parent.mkdir(parents=True, exist_ok=True)
            with z.open(membre) as source, open(chemin, "wb") as destination:
                shutil.copyfileobj(source, destination)
