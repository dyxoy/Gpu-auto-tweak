"""Processus de surveillance SÉPARÉ (SPEC.md §12.5).

Le logiciel principal écrit un « signal de vie » (fichier) au moins une fois par seconde.
Si ce signal n'est plus mis à jour pendant `delai` secondes, ou si le processus principal
a disparu, le surveillant remet les réglages d'origine par la bibliothèque du pilote, l'écrit
dans le journal, puis s'arrête.

En partie A il pilote le GPU simulé dont l'état est enregistré dans un fichier (comme un vrai
pilote). Le branchement sur le vrai pilote est fait en partie B.

Utilisation : python -m gpu_tuner.securite.surveillant --dossier DOSSIER --pid PID [--delai 10]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from .. import config
from ..journal import Journal
from ..modeles import Reglage

FICHIER_SIGNAL = "signal_de_vie"


def ecrire_signal(dossier: Path) -> None:
    (dossier / FICHIER_SIGNAL).write_text(str(time.time()), encoding="utf-8")


def processus_vivant(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def restaurer(dossier: Path, motif: str) -> bool:
    from ..materiel.simulation import charger_pilote
    from ..modeles import Mode
    from .bornes import calculer_bornes
    from .garde import Garde

    etat = dossier / "etat_carte.json"
    origine_f = dossier / "origine.json"
    if not etat.exists() or not origine_f.exists():
        return False
    carte, pilote = charger_pilote(etat)
    origine = Reglage(json.loads(origine_f.read_text(encoding="utf-8")))
    bornes = calculer_bornes(pilote.marque, Mode.OC_UV, pilote.plages(), origine)
    nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
    journal = Journal(dossier / "essais.jsonl")
    return Garde(pilote, bornes, journal, non_relisibles=nr).restaurer("surveillant : " + motif)


def surveiller(dossier: Path, pid: int, delai: float = config.SURVEILLANT_DELAI_S, intervalle: float = 0.2) -> str:
    signal = dossier / FICHIER_SIGNAL
    while True:
        if (dossier / "fin_normale").exists():
            return "fin normale"
        if not processus_vivant(pid):
            restaurer(dossier, "le logiciel principal a disparu")
            return "processus disparu"
        try:
            age = time.time() - float(signal.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            age = 0.0
        if age > delai:
            restaurer(dossier, f"aucun signal de vie depuis {age:.0f} s (logiciel figé)")
            return "logiciel figé"
        time.sleep(intervalle)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Surveillant gpu-tuner")
    p.add_argument("--dossier", required=True)
    p.add_argument("--pid", type=int, required=True)
    p.add_argument("--delai", type=float, default=config.SURVEILLANT_DELAI_S)
    a = p.parse_args(argv)
    print(surveiller(Path(a.dossier), a.pid, a.delai))
    return 0


if __name__ == "__main__":
    sys.exit(main())
