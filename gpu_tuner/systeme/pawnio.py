"""PawnIO, présent seulement pendant une recherche (demande de l'utilisateur, 01/01/2027 ; SPEC.md §10.4 bis).

Petit pilote Windows, le seul moyen de lire le point chaud des RTX 50 (`materiel/point_chaud.py`). Il est posé au début de
chaque recherche et retiré à la fin, à la pause ou à l'arrêt : il n'est donc plus là pendant un jeu, où un anti-triche
pourrait le refuser. Ce qui n'est pas à nous n'est jamais touché : si PawnIO est déjà là, il reste.

`PawnIO_setup.exe` est l'installateur officiel, non modifié (« This installer can be redistributed unmodified »), lancé
seulement si son empreinte est la bonne. Options lues dans son aide : -install, -uninstall, -silent.

Le PC peut planter pendant la recherche : ``pawnio_pose.json``, écrit AVANT la pose, dit que PawnIO est à nous. La
recherche reprise le garde puis le retire ; sinon, la prochaine ouverture du logiciel ou sa désinstallation le retire.
Rien ici n'arrête une recherche : sans PawnIO, il manque une température. Jamais lancé sur un vrai PC : à tester.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from ..fichiers import ecrire_json

PROGRAMME = Path(__file__).resolve().parents[2] / "donnees" / "pawnio" / "PawnIO_setup.exe"
VERSION = "2.2.0"
EMPREINTE = "1f519a22e47187f70a1379a48ca604981c4fcf694f4e65b734aaa74a9fba3032"
FICHIER = "pawnio_pose.json"
CLE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO"
ATTENTE_S = 180


def installe() -> bool:
    """PawnIO est-il dans les applications installées de Windows ?"""
    import winreg

    for vue in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):  # type: ignore[attr-defined]
        try:
            winreg.CloseKey(winreg.OpenKey(  # type: ignore[attr-defined]
                winreg.HKEY_LOCAL_MACHINE, CLE, 0, winreg.KEY_READ | vue))  # type: ignore[attr-defined]
            return True
        except OSError:
            continue
    return False


def executer(option: str, programme: Path = PROGRAMME) -> int:
    """Lance l'installateur officiel, sans fenêtre. -1 : pas lancé, ou pas fini à temps (jamais tué au milieu)."""
    try:
        if hashlib.sha256(programme.read_bytes()).hexdigest() != EMPREINTE:
            return -1
        p = subprocess.Popen([str(programme), option, "-silent"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return p.wait(ATTENTE_S)
    except (OSError, subprocess.TimeoutExpired):
        return -1


class Pawnio:
    """``dossier`` : celui de la vraie carte."""

    _verrou = threading.RLock()  # la fenêtre fait le ménage pendant qu'une recherche peut commencer
    _en_recherche = False

    def __init__(self, dossier: Path, installe: Callable[[], bool] = installe,
                 executer: Callable[[str], int] = executer) -> None:
        self.marque = dossier / FICHIER
        self.installe, self.executer = installe, executer
        # Pour le rapport : (« pose » ou « retrait », réussi, code de l'installateur ; None : pas lancé).
        self.bilan: list[tuple[str, bool, int | None]] = []

    def reserve(self) -> bool:
        """Posé pour une recherche, qui tourne ailleurs ou a été coupée net : la fenêtre ne l'ouvre pas, car un
        programme qui s'en sert empêcherait de le retirer."""
        return self.marque.exists() and not self._en_recherche

    def commencer(self) -> None:
        with self._verrou:
            type(self)._en_recherche = True

    def poser(self) -> bool:
        """Vrai si PawnIO est là (posé maintenant, ou déjà présent)."""
        with self._verrou:
            if self.installe():
                self.bilan.append(("pose", True, None))
                return True
            try:
                ecrire_json(self.marque, {"version": VERSION})
            except OSError:  # disque plein : sans trace, il ne serait jamais retiré
                self.bilan.append(("pose", False, None))
                return False
            code = self.executer("-install")
            self.bilan.append(("pose", pose := self.installe(), code))
            if pose:
                print(f"PawnIO {VERSION} : posé pour cette recherche (code {code}).")
                return True
            self._oublier()
            print(f"PawnIO {VERSION} : pas posé (code {code}). Le point chaud ne sera pas lu.")
            return False

    def finir(self, retirer: bool = True) -> None:
        with self._verrou:
            type(self)._en_recherche = False
            if retirer:
                self.nettoyer()

    def nettoyer(self) -> None:
        """Retire PawnIO s'il est à nous et qu'aucune recherche ne s'en sert."""
        with self._verrou:
            if not self.reserve():
                return
            if self.installe():
                code = self.executer("-uninstall")
                self.bilan.append(("retrait", not (reste := self.installe()), code))
                if reste:  # on réessaiera à la prochaine ouverture
                    print(f"PawnIO : pas encore retiré (code {code}).")
                    return
                print(f"PawnIO : retiré (code {code}).")
            self._oublier()

    def _oublier(self) -> None:
        with contextlib.suppress(OSError):
            self.marque.unlink(missing_ok=True)


def pawnio_du_pc() -> type[Pawnio] | None:
    return Pawnio if os.name == "nt" else None
