"""Puces graphiques intégrées au processeur, reconnues par Windows (SPEC.md §9.3).

Une application qui ne se sert que de cette puce (vidéo sur un écran branché sur la carte mère) ne gêne pas la carte
réglée : ses essais ne sont pas refaits, sauf si l'utilisateur le demande dans l'onglet « Options ».

Lecture : DXCore (dxcore.dll, Windows 10 version 2004 et suivantes). Identifiants, ordre des fonctions et propriétés :
fichier public de Microsoft `dxcore_interface.h` (dépôt microsoft/DirectX-Headers). La propriété `IsIntegrated` est la
réponse de Windows : rien n'est deviné d'après le nom ou la mémoire. L'identifiant (« LUID ») est celui qu'écrivent les
compteurs « GPU Engine » dans le nom de leurs instances.

Dans le doute (vieux Windows, erreur), aucune puce n'est reconnue : tout compte, comme avant.
Essayé sur les machines Windows de GitHub, qui n'ont pas de vraie carte. Avec un vrai processeur : à tester sur le PC.
"""

from __future__ import annotations

import ctypes
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..fichiers import ecrire_json, lire_json

FICHIER_OPTIONS = "options.json"  # {"compter_puce_integree": oui ou non}, dans le dossier des recherches
CLE = "compter_puce_integree"

FABRIQUE = "78ee5945-c36e-4b13-a669-005dd11c0f06"  # IID_IDXCoreAdapterFactory
LISTE = "526c7776-40e9-459b-b711-f32ad76dfc28"  # IID_IDXCoreAdapterList
ADAPTATEUR = "f0db4c7f-fe5a-42a2-bd62-f2a6cf6fc83e"  # IID_IDXCoreAdapter
GRAPHIQUE_D3D11 = "8c47866b-7583-450d-f0f0-6bada895af4b"  # DXCORE_ADAPTER_ATTRIBUTE_D3D11_GRAPHICS
# Rang de chaque fonction dans son interface : les trois premières sont celles d'IUnknown (Release : 2).
RELEASE, CREER_LISTE, LISTE_ADAPTATEUR, LISTE_NOMBRE, LIRE_PROPRIETE = 2, 3, 3, 4, 6
LUID, EST_MATERIEL, EST_INTEGRE = 0, 11, 12  # DXCoreAdapterProperty

Luid = tuple[int, int]  # (partie haute, partie basse), dans l'ordre des compteurs de Windows
_FONCTION: Any = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)  # CFUNCTYPE : imitations des tests, hors de Windows


@dataclass(frozen=True)
class Puce:
    luid: Luid
    materielle: bool  # faux : le rendu de secours de Windows, fait par le processeur
    integree: bool


def compter(dossier: Path) -> bool:
    """La case de l'onglet « Options ». Jamais touchée : non, la puce du processeur est ignorée."""
    return (lire_json(dossier / FICHIER_OPTIONS) or {}).get(CLE) is True


def garder(dossier: Path, oui: bool) -> None:
    ecrire_json(dossier / FICHIER_OPTIONS, {CLE: oui})


def _guid(texte: str) -> Any:
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(texte).bytes_le)


def _appeler(objet: ctypes.c_void_p, rang: int, retour: Any, types: list[Any], *arguments: Any) -> Any:
    table = ctypes.cast(objet, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return _FONCTION(retour, ctypes.c_void_p, *types)(table[rang])(objet, *arguments)


def _verifier(code: int, fonction: str) -> None:
    if code < 0:
        raise OSError(f"{fonction} : code 0x{code & 0xFFFFFFFF:08X}")


@contextmanager
def _objet(fonction: str, creer: Any) -> Iterator[ctypes.c_void_p]:
    """Un objet de Windows, rendu à la fin."""
    objet = ctypes.c_void_p()
    _verifier(creer(ctypes.byref(objet)), fonction)
    if not objet:
        raise OSError(f"{fonction} : rien")
    try:
        yield objet
    finally:
        _appeler(objet, RELEASE, ctypes.c_uint32, [])


def _propriete(adaptateur: ctypes.c_void_p, numero: int, valeur: Any) -> Any:
    _verifier(_appeler(adaptateur, LIRE_PROPRIETE, ctypes.c_int32, [ctypes.c_uint32, ctypes.c_size_t, ctypes.c_void_p],
                       numero, ctypes.sizeof(valeur), ctypes.byref(valeur)), "IDXCoreAdapter::GetProperty")
    return valeur


def lire(dxcore: Any = None) -> list[Puce]:
    """Toutes les puces graphiques que Windows connaît. Lève `OSError` ou `AttributeError` : DXCore absent ou muet."""
    d = dxcore if dxcore is not None else ctypes.WinDLL("dxcore")  # type: ignore[attr-defined]
    p = ctypes.c_void_p
    creer = d.DXCoreCreateAdapterFactory
    creer.restype, creer.argtypes = ctypes.c_int32, [p, p]
    puces = []
    with _objet("DXCoreCreateAdapterFactory", lambda o: creer(ctypes.byref(_guid(FABRIQUE)), o)) as fabrique, \
            _objet("CreateAdapterList", lambda o: _appeler(
                fabrique, CREER_LISTE, ctypes.c_int32, [ctypes.c_uint32, p, p, p], 1,
                ctypes.byref(_guid(GRAPHIQUE_D3D11)), ctypes.byref(_guid(LISTE)), o)) as liste:
        for i in range(_appeler(liste, LISTE_NOMBRE, ctypes.c_uint32, [])):
            with _objet("GetAdapter", lambda o, i=i: _appeler(
                    liste, LISTE_ADAPTATEUR, ctypes.c_int32, [ctypes.c_uint32, p, p], i,
                    ctypes.byref(_guid(ADAPTATEUR)), o)) as adaptateur:
                bas, haut = _propriete(adaptateur, LUID, (ctypes.c_uint32 * 2)())
                puces.append(Puce((haut, bas), _propriete(adaptateur, EST_MATERIEL, ctypes.c_ubyte()).value != 0,
                                  _propriete(adaptateur, EST_INTEGRE, ctypes.c_ubyte()).value != 0))
    return puces


def integrees(dxcore: Any = None) -> frozenset[Luid]:
    """Les puces du processeur. Aucune si Windows ne voit pas aussi une carte dédiée : c'est elle qui est réglée, une
    réponse sans elle n'est pas fiable."""
    try:
        puces = [x for x in lire(dxcore) if x.materielle]
    except (OSError, AttributeError):
        return frozenset()
    if all(x.integree for x in puces):
        return frozenset()
    return frozenset(x.luid for x in puces if x.integree)
