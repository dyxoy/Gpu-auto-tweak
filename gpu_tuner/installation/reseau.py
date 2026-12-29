"""Versions réelles des interfaces de `gestionnaire.py` (téléchargement, GitHub, exécution). À tester sur le PC.

- Téléchargement en HTTPS seulement, redirections comprises (bibliothèque standard, certificats du système),
  taille plafonnée ; un fichier coupé en route est refusé.
- GitHub : liste officielle des fichiers d'une version publiée (API publique, sans compte ni jeton).
- winget n'est pas utilisé : il demande d'accepter les conditions de ses sources ; les fichiers sont pris
  directement chez l'éditeur (`url_editeur`), vérifiés par leur empreinte comme avant.
- Exécution : une archive ZIP est décompressée (chemins contrôlés), un installateur est lancé avec ses
  options silencieuses (relevées dans le manifeste winget officiel), un programme seul est copié.
"""

from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any

from ..langue import trt
from ..systeme.commandes import complete, powershell
from .gestionnaire import ErreurTelechargement, HorsLigne

TAILLE_MAX = 2 * 1024 ** 3  # aucun outil ne pèse autant : au-delà, le téléchargement est refusé
REPONSE_MAX = 8 << 20  # une réponse de l'API GitHub (la plus grosse : 100 tickets)
DELAI_S = 60
ARRET = threading.Event()  # « Pause », « Arrêter » ou fenêtre fermée pendant un téléchargement (jusqu'à 1 Go)
AGENT = "gpu-tuner"  # nom générique, aucune information sur l'utilisateur


def _exiger_https(url: str) -> None:
    if not url.startswith("https://"):
        raise ErreurTelechargement(trt("adresse non sécurisée refusée : {adresse}", adresse=url))


class _Redirections(urllib.request.HTTPRedirectHandler):
    """Une redirection reste en HTTPS, et le jeton de la publication ne part jamais vers un autre site."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        _exiger_https(newurl)
        suite = super().redirect_request(req, fp, code, msg, headers, newurl)
        if suite is not None and suite.host != req.host:
            suite.remove_header("Authorization")
        return suite


def _ouvrir(url: str, accepte: str = "*/*", entetes: dict[str, str] | None = None,
            delai_s: float = DELAI_S) -> Any:
    _exiger_https(url)
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": accepte, **(entetes or {})})
    try:
        return urllib.request.build_opener(_Redirections).open(requete, timeout=delai_s)
    except urllib.error.HTTPError as e:
        raise ErreurTelechargement(trt("le serveur a répondu {code}", code=e.code)) from e
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise HorsLigne(str(e)) from e


def _lire(reponse: Any, taille: int) -> bytes:
    """Ce qui est déjà arrivé, sans attendre `taille` octets : un arrêt ou une durée maximale agit tout de suite."""
    try:
        return reponse.read1(taille)
    except (OSError, http.client.HTTPException) as e:
        raise HorsLigne(str(e)) from e


def lire_api(url: str, delai_s: float = DELAI_S, jeton: str = "") -> Any:
    """Réponse JSON de l'API GitHub. None : trop grosse ou trop lente (taille et durée bornées)."""
    fin, brut = time.monotonic() + 2 * delai_s, bytearray()
    with _ouvrir(url, "application/vnd.github+json", {"Authorization": f"Bearer {jeton}"} if jeton else None,
                 delai_s) as reponse:
        while bloc := _lire(reponse, 1 << 16):
            brut += bloc
            if len(brut) > REPONSE_MAX or time.monotonic() > fin:
                return None
    return json.loads(brut)


class TelechargeurHttps:
    def telecharger(self, url: str, destination: Path, progres: Callable[[int], bool] | None = None) -> None:
        """``progres`` : reçoit le nombre d'octets arrivés ; « faux » arrête. Sans lui, c'est `ARRET` qui arrête."""
        continuer = progres or (lambda n: not ARRET.is_set())
        if not continuer(0):
            raise ErreurTelechargement(trt("téléchargement arrêté à votre demande"))
        recu = 0
        with _ouvrir(url) as reponse, open(destination, "wb") as f:
            prevu = reponse.headers.get("Content-Length")
            while bloc := _lire(reponse, 1 << 18):
                recu += len(bloc)
                if not continuer(recu):
                    raise ErreurTelechargement(trt("téléchargement arrêté à votre demande"))
                if recu > TAILLE_MAX:
                    raise ErreurTelechargement(trt("fichier anormalement gros"))
                f.write(bloc)
        if prevu and prevu.isdigit() and recu != int(prevu):  # Python ne signale pas une connexion coupée
            raise HorsLigne("connexion coupée")


class GitHubApi:
    """Sans jeton : 60 appels par heure et par adresse. Seule la publication (machines partagées de GitHub Actions)
    en donne un, par `scripts/outils_inclus.py` ; il n'est envoyé qu'à api.github.com."""

    def __init__(self, jeton: str = "") -> None:
        self.jeton = jeton

    def fichiers_version(self, compte: str, depot: str, tag: str) -> list[tuple[str, str]]:
        version = lire_api(f"https://api.github.com/repos/{compte}/{depot}/releases/tags/{tag}", jeton=self.jeton) or {}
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
            p = self.lancer(complete(powershell(script)), capture_output=True, encoding="utf-8", errors="replace",
                            timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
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
            try:
                decompresser(fichier, cible)
            except Exception:
                shutil.rmtree(cible, ignore_errors=True)  # disque plein… : pas d'outil à moitié installé
                raise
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
    """Décompression sans jamais écrire hors de `cible` (noms absolus, « .. » et lecteurs refusés). Les programmes
    en dernier : c'est leur présence qui dit que l'outil est installé (`automatique.trouver`), même si le PC s'éteint
    au milieu."""
    cible.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for membre in sorted(z.infolist(), key=lambda m: m.filename.lower().endswith(".exe")):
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
