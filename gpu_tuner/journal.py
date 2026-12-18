"""Journal des essais : JSON Lines, écrit et synchronisé AVANT chaque application.

Chaque ligne est un objet {"n": numéro, "horodatage": ..., "type": ..., ...}.
Après un arrêt brutal, la dernière ligne peut être tronquée : `lire_journal`
la signale et l'ignore, le reste reste lisible.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Types d'événements
DEBUT_SESSION = "debut_session"
ORIGINE = "origine"
REFERENCE = "reference"
ESSAI_PREVU = "essai_prevu"  # écrit avant l'application : l'essai est « en cours »
ECRITURE = "ecriture"  # chaque écriture : demandé / appliqué / origine
VERDICT = "verdict"  # fin d'un essai
RESTAURATION = "restauration"
ARRET_SECURITE = "arret_securite"
PAUSE = "pause"
RECUPERATION = "recuperation"  # essai en cours marqué instable à la reprise
RESULTAT = "resultat"
FIN_SESSION = "fin_session"
PILOTE_CHANGE = "pilote_change"
INFO = "info"


class Journal:
    def __init__(self, chemin: Path | str, synchroniser: bool = True) -> None:
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self.synchroniser = synchroniser
        existants = lire_journal(self.chemin)
        self._n = existants.entrees[-1]["n"] if existants.entrees else 0
        if existants.ligne_tronquee:
            # On repart sur une ligne propre pour ne pas coller à la ligne tronquée.
            with open(self.chemin, "a", encoding="utf-8") as f:
                f.write("\n")

    def ecrire(self, type_: str, **donnees: Any) -> dict[str, Any]:
        self._n += 1
        entree = {"n": self._n, "horodatage": datetime.now(UTC).isoformat(timespec="milliseconds"),
                  "type": type_, **donnees}
        ligne = json.dumps(entree, ensure_ascii=False, sort_keys=False, default=_serialiser) + "\n"
        with open(self.chemin, "a", encoding="utf-8") as f:
            f.write(ligne)
            f.flush()
            if self.synchroniser:
                os.fsync(f.fileno())
        return entree


def _serialiser(o: Any) -> Any:
    if hasattr(o, "en_dict"):
        return o.en_dict()
    if isinstance(o, set | tuple):
        return list(o)
    return str(o)


@dataclass
class ContenuJournal:
    entrees: list[dict[str, Any]] = field(default_factory=list)
    ligne_tronquee: bool = False
    lignes_illisibles: int = 0

    def du_type(self, type_: str) -> list[dict[str, Any]]:
        return [e for e in self.entrees if e.get("type") == type_]

    def derniere_session(self) -> list[dict[str, Any]]:
        debut = 0
        for i, e in enumerate(self.entrees):
            if e.get("type") == DEBUT_SESSION:
                debut = i
        return self.entrees[debut:]

    def essai_en_cours(self) -> dict[str, Any] | None:
        """Dernier essai prévu sans verdict ni récupération, dans la dernière session."""
        ouverts: dict[int, dict[str, Any]] = {}
        for e in self.derniere_session():
            t = e.get("type")
            if t == ESSAI_PREVU:
                ouverts[e["essai"]] = e
            elif t in (VERDICT, RECUPERATION) and "essai" in e:
                ouverts.pop(e["essai"], None)
        if not ouverts:
            return None
        return ouverts[max(ouverts)]

    def session_terminee(self) -> bool:
        s = self.derniere_session()
        return bool(s) and s[-1].get("type") in (FIN_SESSION, PAUSE, ARRET_SECURITE, PILOTE_CHANGE)


def lire_journal(chemin: Path | str) -> ContenuJournal:
    chemin = Path(chemin)
    contenu = ContenuJournal()
    if not chemin.exists():
        return contenu
    brut = chemin.read_bytes()
    lignes = brut.split(b"\n")
    for i, ligne in enumerate(lignes):
        if not ligne.strip():
            continue
        try:
            contenu.entrees.append(json.loads(ligne.decode("utf-8")))
        except (json.JSONDecodeError, UnicodeDecodeError):
            if i == len(lignes) - 1:
                contenu.ligne_tronquee = True
            else:
                contenu.lignes_illisibles += 1
    return contenu
