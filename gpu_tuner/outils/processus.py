"""Lancement et suivi des vrais outils de test (processus externes), commun à tous les adaptateurs.

Le moteur relève les capteurs à chaque `Tic` et refuse un écart de plus de `pas_echantillon_s` (1 s) entre
deux tics : on en émet un toutes les demi-périodes, en temps réel, tant que l'outil tourne. Le lanceur et
l'horloge sont injectables : les tests utilisent de faux processus et un temps virtuel (aucun vrai outil
n'est jamais lancé en développement).
"""

from __future__ import annotations

import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .base import Contexte, OutilInutilisable, Tic  # noqa: F401 (réexporté)

FRACTION_PERIODE = 0.5  # un tic toutes les pas_echantillon_s × 0,5 : marge pour le temps passé dans le moteur
ATTENTE_FERMETURE_S = 10.0


class Processus(Protocol):
    def poll(self) -> int | None: ...
    def terminate(self) -> None: ...
    def kill(self) -> None: ...
    def wait(self, timeout: float | None = None) -> int: ...


# lanceur(arguments, dossier de travail, fichier de sortie standard, fichier d'erreurs, nouvelle console)
Lanceur = Callable[[list[str], Path, Path | None, Path | None, bool], Processus]


def lancer_reel(arguments: list[str], dossier: Path, sortie: Path | None, erreurs: Path | None,
                nouvelle_console: bool) -> Processus:
    """Vrai lancement (Windows). Les fichiers de sortie sont ouverts pour l'outil puis refermés ici : le
    processus garde ses propres copies des descripteurs."""
    drapeaux = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if nouvelle_console and sys.platform == "win32" else 0
    fichiers = []
    try:
        out = err = None
        if sortie is not None:
            out = sortie.open("wb")
            fichiers.append(out)
        if erreurs is not None:
            err = erreurs.open("wb")
            fichiers.append(err)
        return subprocess.Popen(arguments, cwd=dossier, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                                creationflags=drapeaux)
    finally:
        for f in fichiers:
            f.close()


@dataclass
class Temps:
    """Horloge réelle par défaut ; les tests passent une horloge virtuelle."""

    maintenant: Callable[[], float] = time.monotonic
    dormir: Callable[[float], None] = time.sleep


def suivre(p: Processus, contexte: Contexte, temps: Temps, progression: Callable[[float], float],
           arreter_si: Callable[[float], bool] | None = None) -> Iterator[Tic]:
    """Tics réguliers tant que le processus tourne.

    `progression(ecoule)` donne l'avancement (0..1) ; `arreter_si(ecoule)` vrai = on a ce qu'il faut, le suivi
    s'arrête (l'appelant ferme alors l'outil). Le temps passé dans le moteur entre deux tics compte dans le
    `dt` suivant, comme il se doit.
    """
    periode = contexte.pas_echantillon_s * FRACTION_PERIODE
    t0 = dernier = temps.maintenant()
    while p.poll() is None:
        temps.dormir(periode)
        maintenant = temps.maintenant()
        ecoule = maintenant - t0
        yield Tic(maintenant - dernier, max(0.0, min(1.0, progression(ecoule))))
        dernier = maintenant
        if arreter_si is not None and arreter_si(ecoule):
            return


def pause(duree_s: float, contexte: Contexte, temps: Temps, progression: Callable[[float], float]) -> Iterator[Tic]:
    """Repos (sans outil) avec des tics : les capteurs restent relevés (charge en créneaux)."""
    periode = contexte.pas_echantillon_s * FRACTION_PERIODE
    t0 = dernier = temps.maintenant()
    while temps.maintenant() - t0 < duree_s:
        temps.dormir(min(periode, max(0.0, duree_s - (temps.maintenant() - t0))))
        maintenant = temps.maintenant()
        yield Tic(maintenant - dernier, max(0.0, min(1.0, progression(maintenant - t0))))
        dernier = maintenant


def fermer(p: Processus) -> int | None:
    """Ferme l'outil s'il tourne encore (terminate, puis kill après 10 s). Renvoie son code s'il en a un."""
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=ATTENTE_FERMETURE_S)
        except subprocess.TimeoutExpired:
            p.kill()
            try:
                p.wait(timeout=ATTENTE_FERMETURE_S)
            except subprocess.TimeoutExpired:
                return None
    return p.poll()


def lire_depuis(fichier: Path, position: int) -> tuple[str, int]:
    """Texte ajouté à un journal depuis `position` (octets). Si le fichier a été recréé plus court, on
    relit depuis le début. Fichier absent : rien."""
    try:
        taille = fichier.stat().st_size
    except OSError:
        return "", position
    if taille < position:
        position = 0
    if taille == position:
        return "", position
    try:
        with fichier.open("rb") as f:
            f.seek(position)
            donnees = f.read()
    except OSError:  # Windows : fichier momentanément verrouillé par l'outil
        return "", position
    # Ne garder que les lignes complètes : la dernière peut être en cours d'écriture.
    coupe = donnees.rfind(b"\n") + 1
    return donnees[:coupe].decode("utf-8", errors="replace"), position + coupe


def taille(fichier: Path) -> int:
    try:
        return fichier.stat().st_size
    except OSError:
        return 0
