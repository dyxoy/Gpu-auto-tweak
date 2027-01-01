"""La vraie carte du PC, NVIDIA ou AMD : la trouver et l'ouvrir (SPEC.md §16 cas 1).

NVIDIA d'abord, comme avant l'arrivée d'AMD. ADLX n'est même pas ouvert quand une carte NVIDIA réglable répond : le GPU
Radeon intégré à beaucoup de processeurs Ryzen ne change donc rien pour elle.

Statut : NVIDIA essayé sur une RTX 5070. AMD : jamais essayé sur une vraie carte, à tester sur le PC.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

from ..modeles import InfoGPU, Marque
from .base import CapteursMuets, PiloteGPU
from .choix import ChoixImpossible, choisir_carte

BIBLIOTHEQUE_ABSENTE = 12  # NVML_ERROR_LIBRARY_NOT_FOUND : pas de pilote NVIDIA sur ce PC


def importer() -> tuple[Any, Any]:
    """(module pynvml, module ADLX), inclus tous les deux dans les .exe. None : absent de ce poste."""
    nvml = adlx = None
    with contextlib.suppress(ImportError):
        import pynvml as nvml  # paquet nvidia-ml-py
    with contextlib.suppress(ImportError, OSError):  # OSError : bibliothèque de Windows manquante
        from .lecture_amd import ouvrir_adlx

        adlx = ouvrir_adlx()
    if nvml is None and adlx is None:
        raise ImportError("pynvml, adlx")
    return nvml, adlx


def _infos(ouvrir: Callable[[int], PiloteGPU], nombre: int) -> list[InfoGPU]:
    infos = []
    for i in range(nombre):
        pilote = ouvrir(i)
        try:
            infos.append(pilote.identifier())
        finally:
            pilote.fermer()
    return infos


def cartes_nvidia(nvml: Any) -> list[InfoGPU]:
    from .nvidia_nvml import PiloteNvml

    nvml.nvmlInit()
    try:
        return _infos(lambda i: PiloteNvml(nvml, i), nvml.nvmlDeviceGetCount())
    finally:
        with contextlib.suppress(Exception):
            nvml.nvmlShutdown()


def cartes_amd(adlx: Any) -> list[InfoGPU]:
    """Le GPU intégré à un processeur Ryzen en fait partie : `choisir_carte` ne le règle jamais."""
    from .amd_adlx import PiloteAdlx

    premier = PiloteAdlx(adlx, 0)  # garde ADLX ouvert pendant qu'on regarde les autres cartes
    try:
        return _infos(lambda i: PiloteAdlx(adlx, i), len(premier.sys.GetGPUs()))
    finally:
        premier.fermer()


def choisir(nvml: Any, adlx: Any, voulu: int | None = None) -> tuple[Marque, int]:
    """La carte à régler. Lève `ChoixImpossible`, ou l'erreur de la bibliothèque quand la carte ne répond pas."""
    nvidia: list[InfoGPU] = []
    amd: list[InfoGPU] = []
    erreur: Exception | None = None
    erreur_amd: Exception | None = None
    if nvml is not None:
        try:
            nvidia = cartes_nvidia(nvml)
        except Exception as e:  # noqa: BLE001 - pas de carte NVIDIA, ou pilote qui redémarre
            erreur = e
    if any(x.prise_en_charge for x in nvidia) or adlx is None and nvidia:
        return Marque.NVIDIA, choisir_carte(nvidia, voulu)
    if adlx is not None:
        try:
            amd = cartes_amd(adlx)
        except Exception as e:  # noqa: BLE001 - pas de pilote AMD, ou qui redémarre
            erreur_amd = e
    if any(not x.integree for x in amd):
        return Marque.AMD, choisir_carte(amd, voulu)
    if nvidia:  # trop ancienne : son explication est la bonne
        return Marque.NVIDIA, choisir_carte(nvidia, voulu)
    if erreur_amd is not None and (erreur is None or getattr(erreur, "value", None) == BIBLIOTHEQUE_ABSENTE):
        raise erreur_amd
    if erreur is not None:
        raise erreur
    return Marque.AMD, choisir_carte(amd, voulu)  # lève : aucune carte dédiée


def ouvrir(marque: str, index: int, nvml: Any, adlx: Any,
           tension: Callable[[int], Callable[[], float] | None] | None = None, points_chauds: Any = None) -> PiloteGPU:
    """Le pilote de cette carte, avec sa propre connexion (à rendre par `fermer`)."""
    if marque == Marque.AMD:
        from .amd_adlx import PiloteAdlx

        return PiloteAdlx(adlx, index)
    from .nvidia_nvml import PiloteNvml

    nvml.nvmlInit()
    try:
        return PiloteNvml(nvml, index, tension=tension(nvml.nvmlDeviceGetCount()) if tension is not None else None,
                          points_chauds=points_chauds)
    finally:  # `PiloteNvml` garde sa propre ouverture (voir `PiloteNvml.fermer`)
        with contextlib.suppress(Exception):
            nvml.nvmlShutdown()


def rouvrir(d: dict[str, Any], nvml: Any, adlx: Any) -> PiloteGPU:
    """La carte notée dans `materiel.json` (surveillant, démarrage de Windows). Fichier abîmé : la seule carte du PC."""
    marque, index = d.get("marque"), d.get("index")
    index = index if type(index) is int else None
    if marque not in (Marque.NVIDIA, Marque.AMD):
        marque, index = choisir(nvml, adlx, index)
    elif marque == Marque.AMD:
        dediees = [i for i, x in enumerate(cartes_amd(adlx)) if not x.integree]
        index = dediees[0] if len(dediees) == 1 else index if index in dediees else None
    else:
        nvml.nvmlInit()
        try:
            if nvml.nvmlDeviceGetCount() == 1:
                index = 0  # la seule carte NVIDIA du PC, même si le numéro est abîmé
        finally:
            with contextlib.suppress(Exception):
                nvml.nvmlShutdown()
    if index is None:
        raise ValueError("carte inconnue : fichier materiel.json abîmé")
    return ouvrir(marque, index, nvml, adlx)


def muette(e: Exception, nvml: Any) -> bool:
    """Vrai si cette erreur veut dire que la carte ne répond pas en ce moment, ou n'est plus là."""
    from .amd_adlx import ErreurAdlx

    return isinstance(e, (getattr(nvml, "NVMLError", ChoixImpossible), ChoixImpossible, ErreurAdlx, CapteursMuets))
