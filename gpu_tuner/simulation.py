"""Lancement d'une recherche complète sur un GPU simulé (démonstration et tests).

Un redémarrage simulé du PC « tue » le programme : on le relance comme le ferait
l'utilisateur, et la session reprend depuis le journal (l'essai en cours est marqué instable).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .config import Options
from .journal import Journal
from .materiel.simulation import pilote_pour
from .materiel.simulation.carte import CarteSimulee, RedemarrageSimule
from .moteur import ResultatRecherche, Session
from .outils.simules import banc_simule
from .systeme.simule import SystemeSimule


def rechercher_en_simulation(carte: CarteSimulee, dossier: Path, options: Options, *,
                             conseiller: Any = None, synchroniser: bool = False,
                             observateur: Callable[[str, Any], None] | None = None,
                             configurer_systeme: Callable[[SystemeSimule], None] | None = None,
                             battement: Callable[[], None] | None = None,
                             sur_session: Callable[[Session], None] | None = None,
                             max_redemarrages: int = 20) -> tuple[ResultatRecherche, Session]:
    dossier.mkdir(parents=True, exist_ok=True)
    session = None
    for _ in range(max_redemarrages + 1):
        systeme = SystemeSimule(carte)
        if configurer_systeme:
            configurer_systeme(systeme)
        session = Session(pilote_pour(carte), banc_simule(carte), systeme,
                          Journal(dossier / "essais.jsonl", synchroniser=synchroniser), options,
                          conseiller=conseiller, observateur=observateur, battement=battement, dossier=dossier)
        if sur_session:
            sur_session(session)
        try:
            return session.rechercher(), session
        except RedemarrageSimule:
            continue  # le PC a redémarré : relance du programme, reprise depuis le journal
    raise RuntimeError("trop de redémarrages simulés")
