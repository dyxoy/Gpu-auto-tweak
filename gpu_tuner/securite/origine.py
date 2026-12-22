"""Les réglages d'origine de la carte : notés avant toute écriture, relus avec méfiance.

`origine.json` est ce que remettent le surveillant (logiciel figé ou disparu) et la désinstallation. Le fichier peut
être abîmé (le PC plante exprès pendant les recherches), et l'utilisateur peut avoir changé de carte graphique : ce
qui ne convient pas à la carte présente est remplacé par ses valeurs d'usine, données par le pilote.
"""

from __future__ import annotations

from pathlib import Path

from ..fichiers import ecrire_json, lire_json
from ..materiel.base import PiloteGPU
from ..modeles import InfoGPU, Plage, Reglage

FICHIER = "origine.json"


def noter_origine(dossier: Path, origine: Reglage, info: InfoGPU) -> None:
    ecrire_json(dossier / FICHIER, {**origine.en_dict(), "carte": info.carte()})


def origine_notee(dossier: Path, pilote: PiloteGPU) -> Reglage:
    """Celle du fichier si elle est à cette carte (anciennes versions : la carte n'était pas notée)."""
    notee = lire_json(dossier / FICHIER) or {}
    carte = notee.pop("carte", None)
    return origine_sure(pilote.plages(), notee if carte in (None, pilote.identifier().carte()) else None)


def origine_relue(valeurs: object, plages: dict[str, Plage]) -> Reglage | None:
    """L'origine notée dans un fichier, si elle convient à cette carte : mêmes paramètres, valeurs que le pilote
    permet. Elle est écrite telle quelle sur la carte et sert de limite (tension) : jamais prise sans contrôle. None :
    fichier abîmé ou modifié."""
    try:
        r = Reglage.lu(valeurs)
    except ValueError:
        return None
    if set(r) != set(plages):
        return None
    for cle, v in r.items():
        p = plages[cle]
        # Non réglable (jamais écrit), aucun plafond, ou un watt d'écart (le pilote compte en milliwatts).
        if not (p.min == p.max or cle == "plafond_gpu_mhz" and v == 0
                or p.contient(v) or cle == "limite_puissance_w" and p.min - 1 <= v <= p.max + 1):
            return None
    return r


def origine_sure(plages: dict[str, Plage], *candidats: object) -> Reglage:
    """La première origine relue qui convient à cette carte, sinon les valeurs d'usine données par le pilote."""
    for c in candidats:
        r = origine_relue(c, plages)
        if r is not None:
            return r
    return Reglage({k: p.defaut for k, p in plages.items()})
