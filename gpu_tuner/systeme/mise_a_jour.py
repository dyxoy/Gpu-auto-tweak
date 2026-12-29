"""Le logiciel est-il à jour ? (SPEC.md §15 bis) Comparaison avec les versions publiées sur GitHub, sans serveur.

Une question à GitHub par ouverture de la fenêtre, hors du fil de l'interface, puis seulement si l'utilisateur clique
« Rechercher les mises à jour » dans l'onglet « Options ». Jamais par la tâche de démarrage de Windows (`gpu-tuner.exe
--demarrage`), ni par la ligne de commande, ni pendant une recherche. Aucune information sur le PC n'est envoyée. Sans
Internet : rien ne s'affiche.

Rien n'est installé sans un clic. L'installateur est alors téléchargé dans le dossier du logiciel (Program Files) :
seul un administrateur peut y écrire, donc aucun autre programme ne peut remplacer le fichier entre sa vérification
(taille et empreinte SHA-256 données par GitHub) et son lancement. Il travaille sans rien montrer, pendant que la
fenêtre reste ouverte : Windows interdit d'écraser un programme ouvert, mais permet de le renommer, donc les anciens
fichiers sont mis de côté (installateur/gpu-tuner.iss, `Ecarter`), et remis en place si l'installation échoue. Ensuite,
la nouvelle version s'ouvre, puis l'ancienne fenêtre se ferme. Le parcours complet : à tester sur le PC.
"""

from __future__ import annotations

import contextlib
import math
import os
import re
import shutil
import subprocess
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..fichiers import ecrire_json, lire_json

DEPOT = "dyxoy/Gpu-auto-tweak"
ADRESSE = f"https://api.github.com/repos/{DEPOT}/releases?per_page=100"
FICHIERS = f"https://github.com/{DEPOT}/releases/download/"  # seule origine acceptée pour l'installateur
DELAI_S = 8
FICHIER_CHOIX = "mises_a_jour.json"  # {"betas": case « Je veux les versions bêta » de l'onglet « Options »}
FICHIER_OUVERTE = "fenetre_ouverte.json"  # {"pid": le logiciel dont la fenêtre vient de s'afficher}
DOSSIER = "mise_a_jour"  # dans le dossier du logiciel ; retiré à l'ouverture suivante et par le désinstalleur
NOM_INSTALLATEUR = "Gpu-auto-tweak-setup.exe"
# /MISEAJOUR est lu par installateur/gpu-tuner.iss. 2 : le logiciel reste ouvert et ouvre lui-même la nouvelle version
# (1 : la démo 3, qui se fermait et que l'installateur rouvre).
OPTIONS = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS", "/MISEAJOUR=2")
INSTALLATION_MAX_S = 15 * 60

Numero = tuple[int, int, int, float]
Progres = Callable[[int], bool]  # octets reçus → faux : arrêter


@dataclass(frozen=True)
class Version:
    nom: str  # « 0.1.0-demo20 »
    installateur: str  # adresse du fichier .exe
    empreinte: str = ""  # SHA-256 donnée par GitHub ; vide : pas d'installation directe
    taille: int = 0
    date: str = ""  # « 2026-12-29 »

    @property
    def beta(self) -> bool:
        n = numero(self.nom)
        return n is not None and n[3] != math.inf


class ErreurInstallation(Exception):
    pass


def numero(version: str) -> Numero | None:
    """« v0.1.0-demo20 » → (0, 1, 0, 20) ; la vraie version « v0.1.0 » passe après toutes ses démonstrations.
    None : version de développement ou étiquette inconnue."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-demo(\d+))?", version.strip())
    if m is None:
        return None
    return int(m[1]), int(m[2]), int(m[3]), float(m[4]) if m[4] else math.inf


def lire_versions() -> Any:
    from ..installation.reseau import lire_api

    return lire_api(ADRESSE, DELAI_S)


# ------------------------------------------------------------------ quelles versions
def plus_recentes(actuelle: str, versions: Any) -> list[Version]:
    """Les versions publiées plus récentes que ``actuelle``, la plus récente d'abord, bêtas comprises. Une version sans
    installateur, ou dont l'installateur viendrait d'ailleurs, est ignorée."""
    ici = numero(actuelle)
    if ici is None:
        return []
    trouvees: dict[Numero, Version] = {}
    for v in versions:
        n = numero(str(v.get("tag_name", "")))
        if n is None or n <= ici or v.get("draft"):
            continue
        for a in v.get("assets", []):
            adresse = str(a.get("browser_download_url", ""))
            if re.fullmatch(r"[\w.-]+\.exe", adresse.removeprefix(f"{FICHIERS}{v['tag_name']}/")):
                trouvees[n] = Version(str(v["tag_name"]).lstrip("v"), adresse, *_controle(a), _date(v))
                break
    return [trouvees[n] for n in sorted(trouvees, reverse=True)]


def _controle(fichier: dict[str, Any]) -> tuple[str, int]:
    """(empreinte SHA-256, taille) données par GitHub, ou ("", 0) si l'une des deux manque."""
    m = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", str(fichier.get("digest")))
    taille = fichier.get("size")
    return (m[1].upper(), taille) if m and type(taille) is int and taille > 0 else ("", 0)


def _date(version: dict[str, Any]) -> str:
    m = re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?=T)", str(version.get("published_at")))
    return m[0] if m else ""


def verifier(actuelle: str, lire: Callable[[], Any] = lire_versions) -> tuple[bool, list[Version]]:
    """(GitHub a répondu, versions plus récentes). Ne lève jamais : une vérification ratée ne gêne personne."""
    if numero(actuelle) is None:
        return False, []
    try:
        return True, plus_recentes(actuelle, lire())
    except Exception:  # noqa: BLE001 - hors ligne, limite de GitHub, réponse inattendue…
        return False, []


def a_proposer(versions: list[Version]) -> Version | None:
    """Celle du bouton en haut à droite : jamais une bêta, même pour ceux qui en utilisent une (demande de
    l'utilisateur, 29/12/2026). Les bêtas s'installent dans l'onglet « Options »."""
    return next((v for v in versions if not v.beta), None)


def beta_a_proposer(versions: list[Version]) -> Version | None:
    """Celle de l'onglet « Options » : la plus récente, sauf si une vraie version est plus récente encore."""
    return versions[0] if versions and versions[0].beta else None


# ------------------------------------------------------------------ choix gardé
def betas_voulues(dossier: Path, actuelle: str) -> bool:
    """La case de l'onglet « Options ». Jamais touchée : oui pour ceux qui utilisent déjà une bêta."""
    choix = (lire_json(dossier / FICHIER_CHOIX) or {}).get("betas")
    return choix if isinstance(choix, bool) else Version(actuelle, "").beta


def garder_betas(dossier: Path, oui: bool) -> None:
    ecrire_json(dossier / FICHIER_CHOIX, {"betas": oui})


# ------------------------------------------------------------------ téléchargement, vérification, lancement
def dossier_installe() -> Path | None:
    """Où ranger l'installateur : le dossier du logiciel installé, protégé comme le logiciel lui-même (qui pourrait y
    écrire pourrait déjà remplacer gpu-tuner.exe). None : logiciel non installé (développement)."""
    from ..installation.automatique import dossier_programme

    programme = dossier_programme()
    if not getattr(sys, "frozen", False) or not (programme / "unins000.exe").is_file():
        return None
    return programme / DOSSIER


def nettoyer(dossier: Path | None) -> None:
    """L'installateur et les anciens fichiers de la mise à jour d'avant ; ce qui sert encore attend la fois suivante."""
    if dossier is not None:
        shutil.rmtree(dossier, ignore_errors=True)


def telecharger(v: Version, dossier: Path, progres: Progres, telechargeur: Any = None) -> Path:
    """L'installateur, complet et conforme à ce que GitHub annonce ; sinon une erreur, et aucun fichier ne reste."""
    from ..installation.gestionnaire import sha256
    from ..installation.reseau import TelechargeurHttps

    if not v.empreinte or not v.installateur.startswith(FICHIERS):
        raise ErreurInstallation("empreinte absente ou adresse étrangère")
    # Un dossier par essai : un téléchargement annulé, encore bloqué sur le réseau, n'efface que le sien. Pas de
    # `tempfile` : sous Windows, son dossier est ouvert au compte de l'utilisateur, donc à ses autres programmes.
    dossier /= uuid.uuid4().hex
    fichier = dossier / NOM_INSTALLATEUR
    try:
        dossier.mkdir(parents=True)
        (telechargeur or TelechargeurHttps()).telecharger(v.installateur, fichier,
                                                          lambda n: n <= v.taille and progres(n))
        if fichier.stat().st_size != v.taille or sha256(fichier) != v.empreinte:
            raise ErreurInstallation("fichier différent de celui publié")
    except BaseException:
        nettoyer(dossier)
        raise
    return fichier


def _environnement() -> dict[str, str]:
    """PyInstaller : la variable dit au logiciel lancé (par nous, ou par l'installateur) qu'il n'est pas un morceau de
    celui-ci (documentation, « independent subprocess »)."""
    return {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def installer(fichier: Path, lancer: Callable[..., Any] = subprocess.run) -> None:
    """Attend la fin de l'installation, faite logiciel ouvert. Ensuite, ne plus rien importer : les modules sont lus
    dans gpu-tuner.exe, qui n'est plus le même."""
    r = lancer([str(fichier), *OPTIONS], cwd=str(fichier.parent), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
               stderr=subprocess.DEVNULL, env=_environnement(), timeout=INSTALLATION_MAX_S)
    if r.returncode != 0:
        raise ErreurInstallation(f"l'installateur a répondu {r.returncode}")


def ouvrir_nouvelle(dossier: Path, programme: str = sys.executable, lancer: Callable[..., Any] = subprocess.Popen) -> Any:
    """Le logiciel mis à jour, dans un nouveau processus. ``dossier`` : celui des données."""
    (dossier / FICHIER_OUVERTE).unlink(missing_ok=True)
    detache = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return lancer([programme], cwd=str(Path(programme).parent), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                  stderr=subprocess.DEVNULL, creationflags=detache, close_fds=True, env=_environnement())


def signaler_fenetre(dossier: Path) -> None:
    """Notre fenêtre est affichée : celle de l'ancienne version peut se fermer."""
    with contextlib.suppress(OSError):
        ecrire_json(dossier / FICHIER_OUVERTE, {"pid": os.getpid()})


def fenetre_affichee(dossier: Path, pid: int) -> bool:
    return (lire_json(dossier / FICHIER_OUVERTE) or {}).get("pid") == pid
