"""Outils de test prêts tout seuls (étape B5) : l'écran pour débutants n'envoie plus vers le menu Démarrer.

Demande de l'utilisateur (20/12/2026) : 100 % automatique, rien à accepter ni à télécharger soi-même ; un outil
est inclus dans l'installateur quand son éditeur le permet, sinon il est téléchargé chez l'éditeur sans question.

- memtest_vulkan (licence zlib : redistribution permise) est INCLUS : la publication le télécharge chez l'éditeur
  (compte GitHub GpuZelenograd), vérifie l'empreinte du programme et le place dans `{app}\\outils`.
- FurMark 2 (gratuit mais propriétaire, aucun droit de redistribution connu) : téléchargé chez Geeks3D, vérifié
  par son empreinte, installé avec ses options silencieuses (celles du manifeste winget officiel).
- Blender Benchmark (GPL ; le serveur de Blender refuse les lanceurs trop anciens) : téléchargé chez
  blender.org, vérifié par son empreinte, décompressé.
- SuperTuxKart (GPL v3, données GPL / CC-BY / CC-BY-SA / domaine public ; 922 Mo, trop lourd pour l'installateur) :
  FACULTATIF, téléchargé depuis la version officielle du compte GitHub supertuxkart, vérifié par son empreinte,
  décompressé. S'il manque, la recherche se fait quand même, sans la phase de jeu.

Ordre de recherche : les chemins retenus, l'outil inclus, ceux déjà installés par Gpu-auto-tweak et dans
`Program Files`. Ce qui manque est installé, puis cherché de nouveau. Les outils sont lancés avec les droits
administrateur : la version publiée n'en prend nulle part ailleurs (`emplacement_permis`), surtout pas dans
`C:\\Outils` (tests sur PC, développement seulement), où tout compte du PC peut écrire.
Le téléchargement et l'installation réels : à tester sur le PC.
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

from .. import EDITION_PUBLIEE
from ..langue import liste, tr
from .gestionnaire import Etat, GestionnaireOutils
from .manifeste import OutilExterne, charger
from .reseau import ARRET

IDS = {"furmark": "furmark2", "blender": "blender_benchmark", "memtest": "memtest_vulkan", "jeu": "supertuxkart"}
NOMS = {"furmark": "FurMark 2", "blender": "Blender Benchmark", "memtest": "memtest_vulkan", "jeu": "SuperTuxKart"}
NECESSAIRES = ("furmark", "blender", "memtest")
FACULTATIFS = ("jeu",)  # sans lui, la phase de jeu est sautée (le rapport le dit) ; jamais bloquant
DOSSIER = "outils_externes"  # voir `dossier_telecharges`
DOSSIER_INCLUS = "outils"  # dans le dossier du programme installé ({app}\outils)
ANCIEN_DOSSIER = Path("C:/Outils")  # tests sur PC, parties 2 à 6


class OutilsIndisponibles(Exception):
    pass


def dossier_programme() -> Path:
    """Le dossier de gpu-tuner.exe une fois installé ; en développement, la racine du projet."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def programmes_windows() -> list[Path]:
    vus: list[Path] = []
    for v in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        p = os.environ.get(v)
        if p and Path(p) not in vus:
            vus.append(Path(p))
    return vus or [Path("C:/Program Files")]


def dossier_telecharges(dossier: Path) -> Path:
    """Où vont les outils téléchargés. Version installée : dans le dossier du programme (Program Files), où seul un
    administrateur peut écrire, car ils sont lancés avec ses droits. En développement : à côté des recherches."""
    return (dossier_programme() if EDITION_PUBLIEE else dossier.parent) / DOSSIER


def emplacement_permis(outil: Path) -> bool:
    if not EDITION_PUBLIEE:
        return True
    permis = [dossier_programme(), *programmes_windows()]
    return any(outil.resolve().is_relative_to(d.resolve()) for d in permis)


def _premier(motifs: list[tuple[Path, str]]) -> Path | None:
    for base, motif in motifs:
        if base.is_dir():
            for f in sorted(base.glob(motif)):
                if f.is_file():
                    return f
    return None


def trouver(dossier_outils: Path, programme: Path | None = None, programmes: list[Path] | None = None,
            ancien: Path = ANCIEN_DOSSIER) -> dict[str, Path | None]:
    """Où sont les outils (None : introuvable). Noms de fichiers relevés sur le PC (TESTS_PC.md)."""
    inclus = (programme or dossier_programme()) / DOSSIER_INCLUS
    trouves = {
        # Installé par son installateur dans Program Files\Geeks3D\FurMark2_x64 (vu sur le PC, 19/12/2026).
        "furmark": _premier([(p, "Geeks3D/*/furmark.exe") for p in (programmes or programmes_windows())]),
        "blender": _premier([(dossier_outils, "*/benchmark-launcher-cli.exe"),
                             (ancien, "blender-cli/benchmark-launcher-cli.exe")]),
        "memtest": _premier([(inclus, "**/memtest_vulkan*.exe"), (dossier_outils, "**/memtest_vulkan*.exe"),
                             (ancien, "memtest_vulkan/**/memtest_vulkan*.exe")]),
        # Archive officielle : SuperTuxKart-1.5-win/stk-code/build-x86_64/bin/supertuxkart.exe (relevé dans le
        # fichier de la version 1.5, 21/12/2026) ; décompressée dans outils_externes/SuperTuxKart-1.5-win.
        "jeu": _premier([(dossier_outils, "*/*/stk-code/build-x86_64/bin/supertuxkart.exe")]),
    }
    return {k: c if c is None or emplacement_permis(c) else None for k, c in trouves.items()}


def gestionnaire_reel(outils: list[OutilExterne], dossier_outils: Path, jeton: str = "") -> GestionnaireOutils:
    from .gestionnaire import Detecteur
    from .reseau import ExecuteurOutils, GitHubApi, SansWinget, SignaturesWindows, TelechargeurHttps

    class Absent(Detecteur):  # seuls les outils introuvables sont confiés au gestionnaire
        def version_installee(self, outil: OutilExterne) -> str | None:
            return None

    return GestionnaireOutils(outils, TelechargeurHttps(), SansWinget(), SignaturesWindows(),
                              ExecuteurOutils(dossier_outils), Absent(), dossier_outils, github=GitHubApi(jeton))


Fabrique = Callable[[list[OutilExterne], Path], GestionnaireOutils]


def preparer(dossier: Path, afficher: Callable[[str], None] = print, fabrique: Fabrique = gestionnaire_reel,
             programme: Path | None = None, programmes: list[Path] | None = None,
             ancien: Path = ANCIEN_DOSSIER) -> dict[str, Path]:
    """Les chemins des outils, installés d'abord s'il le faut. `dossier` : celui des recherches réelles
    (…\\gpu-tuner\\materiel). Lève `OutilsIndisponibles` (message simple) si un outil NÉCESSAIRE reste
    introuvable. SuperTuxKart (« jeu ») est facultatif : essayé une fois ; s'il manque, il est simplement absent
    du résultat (la phase de jeu est sautée)."""
    from ..interface.materiel import jeu_deja_essaye, lire_chemins_outils, noter_chemins_outils

    connus = lire_chemins_outils(dossier)
    if connus is not None and ("jeu" in connus or jeu_deja_essaye(dossier)):
        return connus
    dossier_outils = dossier_telecharges(dossier)
    chemins = trouver(dossier_outils, programme, programmes, ancien)
    if connus is not None:
        chemins.update(connus)  # chemins déjà retenus (script de la partie 6) : gardés
    manquants = [k for k, c in chemins.items() if c is None]
    messages: list[str] = []
    if manquants:
        afficher(tr("Installation des outils de test : {outils} (une seule fois, quelques minutes)…",
                    outils=liste(NOMS[k] for k in manquants)))
        par_id = {o.id: o for o in charger()}
        dossier_outils.mkdir(parents=True, exist_ok=True)
        g = fabrique([par_id[IDS[k]] for k in manquants], dossier_outils)
        rapport = g.installer({IDS[k] for k in manquants}, accord=True)
        messages = [ligne.message for ligne in rapport.lignes if ligne.etat not in (Etat.INSTALLE, Etat.REUTILISE)]
        for temporaire in dossier_outils.glob("tmp*"):  # installateurs et archives téléchargés
            shutil.rmtree(temporaire, ignore_errors=True)
        trouves_apres = trouver(dossier_outils, programme, programmes, ancien)
        chemins = {k: chemins[k] or trouves_apres[k] for k in chemins}
        if ARRET.is_set():  # ne pas noter « essayé » un outil dont le téléchargement a été coupé
            raise OutilsIndisponibles(tr("Installation des outils arrêtée à votre demande : elle reprendra au "
                                         "prochain lancement. Rien n'a été modifié sur la carte."))
    absents = [k for k in NECESSAIRES if chemins.get(k) is None]
    if absents:
        raise OutilsIndisponibles("\n".join([
            tr("Les outils de test n'ont pas pu être installés ({outils}). Vérifiez la connexion à Internet, puis "
               "relancez : rien n'a été modifié sur la carte.", outils=liste(NOMS[k] for k in absents)), *messages]))
    if chemins.get("jeu") is None:
        afficher(tr("SuperTuxKart n'a pas pu être installé : la recherche se fait sans la charge de jeu (le rapport "
                    "l'indique)."))
    ancien_dossier = dossier.parent / DOSSIER  # avant : dans le dossier de l'utilisateur ; n'y sert plus à rien
    if ancien_dossier != dossier_outils:
        shutil.rmtree(ancien_dossier, ignore_errors=True)
    trouves = {k: c for k, c in chemins.items() if c is not None}
    noter_chemins_outils(dossier, {k: str(c) for k, c in trouves.items()}, jeu_essaye=True)
    return trouves


def inclure(destination: Path, fabrique: Fabrique = gestionnaire_reel) -> Path:
    """Publication : place memtest_vulkan (vérifié par l'empreinte du programme) dans `destination`
    ({app}\\outils une fois installé). Lève `OutilsIndisponibles` en cas d'échec : pas de version sans lui."""
    o = next(x for x in charger() if x.id == IDS["memtest"])
    destination.mkdir(parents=True, exist_ok=True)
    rapport = fabrique([o], destination).installer({o.id}, accord=True)
    for temporaire in destination.glob("tmp*"):
        shutil.rmtree(temporaire, ignore_errors=True)
    (destination / "installes.json").unlink(missing_ok=True)
    ligne = rapport.par_id(o.id)
    trouve = _premier([(destination, "**/memtest_vulkan*.exe")])
    if ligne.etat != Etat.INSTALLE or trouve is None:
        raise OutilsIndisponibles(f"memtest_vulkan non inclus : {ligne.etat.value}. {ligne.message}")
    return trouve
