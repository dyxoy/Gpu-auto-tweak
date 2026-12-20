"""Une recherche en pause, relancée par une nouvelle recherche (raccourci de la partie 6), est proposée à la
reprise au lieu de tout recommencer, si c'est la même carte, le même mode et la même durée."""

from __future__ import annotations

from gpu_tuner.config import Options
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation

UV = Options(mode=Mode.UV, duree=Duree.RAPIDE)


def agiter_a_partir_de(n: int):
    """Quelqu'un revient au PC après n relevés : la recherche finit en pause (3 essais non concluants)."""
    def configurer(s):
        compte = {"n": 0}

        def activite(t):
            compte["n"] += 1
            return compte["n"] > n
        s.activite_utilisateur_depuis = activite
    return configurer


def en_pause(tmp_path, carte):
    res, _ = rechercher_en_simulation(carte, tmp_path, UV, configurer_systeme=agiter_a_partir_de(25))
    assert res.statut == "pause", (res.statut, res.motif)
    assert carte.reglage == carte.origine
    return res


def test_pause_reprise_par_une_nouvelle_recherche(tmp_path):
    carte = creer_carte("nvidia", 3)
    avant = en_pause(tmp_path, carte)
    demandes = []
    res, session = rechercher_en_simulation(carte, tmp_path, UV,
                                            confirmer_reprise=lambda: demandes.append(1) or True)
    assert demandes == [1]
    assert res.statut == "valide", (res.statut, res.motif)
    debuts = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e["type"] == "debut_session"]
    assert debuts[-1]["reprise"] is True
    # Les verdicts d'avant la pause sont réutilisés : l'historique les contient, la numérotation continue.
    assert len(res.historique) > len(avant.historique)
    assert min(e.numero for e in res.historique) == 1
    assert carte.reglage == carte.origine


def test_pause_refusee_nouvelle_recherche(tmp_path):
    carte = creer_carte("nvidia", 3)
    en_pause(tmp_path, carte)
    res, _ = rechercher_en_simulation(carte, tmp_path, UV, confirmer_reprise=lambda: False)
    assert res.statut == "valide", (res.statut, res.motif)
    debuts = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e["type"] == "debut_session"]
    assert debuts[-1]["reprise"] is False


def test_pause_d_un_autre_mode_pas_proposee(tmp_path):
    carte = creer_carte("nvidia", 3)
    en_pause(tmp_path, carte)
    demandes = []
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      confirmer_reprise=lambda: demandes.append(1) or True)
    assert demandes == [] and res.statut == "valide", (res.statut, res.motif)
