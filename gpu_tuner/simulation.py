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
from .securite.ventilateurs import Soufflerie
from .systeme.simule import SystemeSimule

# Temps virtuel : un relevé des capteurs toutes les 15 s simulées suffit au modèle et garde les tests rapides.
# Avec un vrai outil, le moteur exige un relevé par seconde (config.PAS_ECHANTILLON_S).
PAS_SIMULATION_S = 15.0


def rechercher_en_simulation(carte: CarteSimulee, dossier: Path, options: Options, *,
                             conseiller: Any = None, synchroniser: bool = False,
                             observateur: Callable[[str, Any], None] | None = None,
                             configurer_systeme: Callable[[SystemeSimule], None] | None = None,
                             battement: Callable[[], None] | None = None,
                             sur_session: Callable[[Session], None] | None = None,
                             max_redemarrages: int = 20,
                             **options_session: Any) -> tuple[ResultatRecherche, Session]:
    dossier.mkdir(parents=True, exist_ok=True)
    session = None
    for _ in range(max_redemarrages + 1):
        systeme = SystemeSimule(carte)
        if configurer_systeme:
            configurer_systeme(systeme)
        pilote = pilote_pour(carte)
        session = Session(pilote, banc_simule(carte), systeme,
                          Journal(dossier / "essais.jsonl", synchroniser=synchroniser), options,
                          conseiller=conseiller, observateur=observateur, battement=battement, dossier=dossier,
                          pas_echantillon_s=PAS_SIMULATION_S,
                          **{"soufflerie": Soufflerie(pilote), **options_session})
        if sur_session:
            sur_session(session)
        try:
            return session.rechercher(), session
        except RedemarrageSimule:
            continue  # le PC a redémarré : relance du programme, reprise depuis le journal
    raise RuntimeError("trop de redémarrages simulés")
