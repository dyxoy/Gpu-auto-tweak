"""Les fenêtres des tests sur l'écran choisi par l'utilisateur (SPEC.md §15 bis).

Aucun des outils n'a d'option pour choisir l'écran d'une fenêtre (aide de FurMark 2.10 relevée sur le PC, aide de
SuperTuxKart 1.5) : la fenêtre est donc déplacée dès qu'elle s'ouvre, comme on le ferait à la souris. Sa taille ne change
pas. Seules les fenêtres de l'outil lancé sont touchées, et seulement pendant leurs premières secondes : ensuite, on peut
les mettre où l'on veut. Écran changé pendant un test : elles y vont aussitôt (demande de l'utilisateur, 01/01/2027). Une
erreur ici n'empêche jamais un test.

Essayé sur les machines Windows de GitHub, qui n'ont qu'un écran. Avec les vrais outils et deux écrans : à tester sur le PC.
"""

from __future__ import annotations

import contextlib
import ctypes
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..systeme.ecrans import FONCTION, RECT, Ecran, Zone, vrais_pixels
from .processus import Lanceur, Processus

TERMINAL = "CASCADIA_HOSTING_WINDOW_CLASS"  # Terminal de Windows 11 : la console d'un outil y est une fenêtre du Terminal
SUIVI_S = 3.0  # un outil peut replacer sa fenêtre juste après l'avoir ouverte
PAS_S, PAS_LENT_S, OUVERTURE_S = 0.1, 1.0, 60.0  # au-delà d'une minute, on regarde moins souvent
RELIRE_S = 1.0  # l'écran voulu a-t-il changé ?
DEPLACER = 0x0001 | 0x0004 | 0x0010 | 0x4000  # même taille, même plan, sans prendre le clavier, sans attendre l'outil


class Fenetres:
    """Les fenêtres ouvertes sur le bureau de Windows."""

    def __init__(self, user32: Any = None) -> None:
        u: Any = user32 if user32 is not None else ctypes.WinDLL("user32")  # type: ignore[attr-defined]
        p, entier, texte = ctypes.c_void_p, ctypes.c_int32, ctypes.c_wchar_p
        self.u, self.rappel = u, FONCTION(entier, p, p)
        u.EnumWindows.argtypes = [self.rappel, p]
        u.IsWindowVisible.argtypes = u.IsIconic.argtypes = [p]
        u.GetWindowThreadProcessId.argtypes = u.GetWindowRect.argtypes = [p, p]
        u.GetClassNameW.argtypes = u.GetWindowTextW.argtypes = [p, texte, entier]
        u.SetWindowPos.argtypes = [p, p, entier, entier, entier, entier, ctypes.c_uint32]

    def ouvertes(self) -> list[int]:
        vues: list[int] = []

        def noter(fenetre: int, _donnee: Any) -> int:
            if self.u.IsWindowVisible(fenetre) and not self.u.IsIconic(fenetre):
                vues.append(fenetre)
            return 1

        self.u.EnumWindows(self.rappel(noter), None)
        return vues

    def programme(self, fenetre: int) -> int:
        """Numéro du programme. Une console classique répond celui de l'outil qui s'y affiche."""
        pid = ctypes.c_uint32()
        self.u.GetWindowThreadProcessId(fenetre, ctypes.byref(pid))
        return pid.value

    def terminal(self, fenetre: int) -> str:
        """Le titre, si c'est une fenêtre du Terminal de Windows ; sinon rien."""
        texte = ctypes.create_unicode_buffer(512)
        self.u.GetClassNameW(fenetre, texte, 512)
        if texte.value != TERMINAL:
            return ""
        self.u.GetWindowTextW(fenetre, texte, 512)
        return texte.value

    def zone(self, fenetre: int) -> Zone | None:
        r = RECT()
        return r.zone() if self.u.GetWindowRect(fenetre, ctypes.byref(r)) else None

    def deplacer(self, fenetre: int, x: int, y: int) -> None:
        self.u.SetWindowPos(fenetre, None, x, y, 0, 0, DEPLACER)


def position(zone: Zone, ecran: Ecran) -> tuple[int, int] | None:
    """Coin en haut à gauche pour centrer la fenêtre sur l'écran. None : son milieu y est déjà. Une fenêtre plus grande que
    l'écran garde sa barre de titre visible."""
    gauche, haut, droite, bas = zone
    g, h, d, b = ecran.zone
    if g <= (gauche + droite) // 2 < d and h <= (haut + bas) // 2 < b:
        return None
    g, h, d, b = ecran.utile
    return g + max(0, (d - g - (droite - gauche)) // 2), h + max(0, (b - h - (bas - haut)) // 2)


class Placeur:
    """Créé AVANT de lancer l'outil : les fenêtres déjà ouvertes ne sont jamais touchées."""

    def __init__(self, ecran: Ecran | None, outil: str, fenetres: Any) -> None:
        self.ecran, self.outil, self.fenetres = ecran, Path(outil).stem.casefold(), fenetres
        self.avant = frozenset(fenetres.ouvertes())
        self.vues: dict[int, float] = {}

    def changer(self, ecran: Ecran | None) -> None:
        """Un autre écran, pendant le test : les fenêtres de l'outil y vont, comme si elles venaient de s'ouvrir. None :
        elles restent où elles sont."""
        self.ecran = ecran
        self.vues.clear()

    def passer(self, t: float, a_l_outil: Callable[[int], bool]) -> None:
        if self.ecran is None:
            return
        for f in self.fenetres.ouvertes():
            if f in self.avant or not (a_l_outil(self.fenetres.programme(f))
                                       or self.outil in self.fenetres.terminal(f).casefold()):
                continue
            if t - self.vues.setdefault(f, t) > SUIVI_S:
                continue
            zone = self.fenetres.zone(f)
            coin = position(zone, self.ecran) if zone is not None else None
            if coin is not None:
                self.fenetres.deplacer(f, *coin)


def _suivre(p: Processus, placeur: Placeur, change: Callable[[], bool], choisi: Callable[[], Ecran | None]) -> None:
    groupe = getattr(p, "groupe", None)

    def a_l_outil(pid: int) -> bool:
        return pid == getattr(p, "pid", None) or groupe is not None and groupe.contient(pid)

    debut = lu = time.monotonic()
    with vrais_pixels(getattr(placeur.fenetres, "u", None)):
        while p.poll() is None:
            t = time.monotonic()
            with contextlib.suppress(Exception):  # fenêtre fermée entre-temps
                if t - lu >= RELIRE_S:
                    lu = t
                    if change():
                        placeur.changer(choisi())
                        debut = t
                placeur.passer(t, a_l_outil)
            time.sleep(PAS_S if placeur.ecran is not None and t - debut < OUVERTURE_S else PAS_LENT_S)


def sur_ecran(lanceur: Lanceur, choisi: Callable[[], Ecran | None], fenetres: Callable[[], Any] = Fenetres,
              voulu: Callable[[], str] | None = None) -> Lanceur:
    """Le même lanceur, dont les fenêtres s'ouvrent sur l'écran `choisi()`, relu à chaque lancement (il a pu être
    débranché). None : Windows choisit. `voulu` : le choix de l'utilisateur, relu chaque seconde pendant le test ; les
    écrans eux-mêmes ne sont lus que s'il change (Windows peut y mettre du temps, pendant que la carte travaille)."""
    def lancer(arguments: list[str], dossier: Path, sortie: Path | None, erreurs: Path | None,
               nouvelle_console: bool) -> Processus:
        placeur, dernier = None, ""

        def change() -> bool:
            nonlocal dernier
            avant, dernier = dernier, voulu() if voulu is not None else ""
            return dernier != avant

        with contextlib.suppress(Exception):
            change()
            ecran = choisi()
            if ecran is not None or voulu is not None:
                placeur = Placeur(ecran, arguments[0], fenetres())
        p = lanceur(arguments, dossier, sortie, erreurs, nouvelle_console)
        if placeur is not None:
            threading.Thread(target=_suivre, args=(p, placeur, change, choisi), name="ecran-des-tests",
                             daemon=True).start()
        return p
    return lancer
