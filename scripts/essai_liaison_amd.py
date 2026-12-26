"""Sur les machines Windows de GitHub (sans carte graphique) : la vraie bibliothèque d'AMD a-t-elle tout ce que le
logiciel emploie, et un PC sans carte réglable est-il annoncé proprement ? Lecture seule : aucun réglage n'est écrit."""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
NOMS = RACINE / "tests/fixtures/amd_adlx_1.0.4/methodes.txt"


def absents(module: object) -> list[str]:
    """Les noms relevés (`Classe.Methode`) que ce module n'a pas."""
    lignes = NOMS.read_text(encoding="utf-8").splitlines()
    noms = [x.split(".", 1) for x in lignes if x and not x.startswith("#")]
    return [f"{c}.{m}" for c, m in noms if not hasattr(getattr(module, c, None), m)]


def main() -> int:
    from gpu_tuner.materiel import ouverture

    erreurs = []
    nvml, adlx = ouverture.importer()
    if nvml is None or adlx is None:
        erreurs.append(f"bibliothèque absente : NVIDIA {nvml}, AMD {adlx}")
    if adlx is not None:
        manque = absents(adlx)
        if manque:
            erreurs.append(f"{len(manque)} noms absents de la vraie bibliothèque AMD : {', '.join(manque)}")
    for _ in range(2):  # deux fois : une première ouverture ratée ne doit rien bloquer
        try:
            carte = ouverture.choisir(nvml, adlx)
        except Exception as e:  # noqa: BLE001 - toute erreur reconnue par la fenêtre convient
            print(f"Sans carte : {type(e).__name__}: {e}")
            if not ouverture.muette(e, nvml):
                erreurs.append(f"erreur que la fenêtre ne reconnaît pas : {type(e).__name__}: {e}")
        else:
            erreurs.append(f"une carte réglable sur cette machine ? {carte}")
    for e in erreurs:
        print(f"::error title=Bibliothèque AMD::{e}")  # lisible depuis l'API, au contraire du journal
    return 1 if erreurs else 0


if __name__ == "__main__":
    raise SystemExit(main())
