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


def en_pause(tmp_path, carte, n=31):
    res, _ = rechercher_en_simulation(carte, tmp_path, UV, configurer_systeme=agiter_a_partir_de(n))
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
    carte = creer_carte("nvidia", 3, proba_redemarrage=0.0)  # un redémarrage simulé demanderait aussi la reprise
    en_pause(tmp_path, carte)
    demandes = []
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      confirmer_reprise=lambda: demandes.append(1) or True)
    assert demandes == [] and res.statut == "valide", (res.statut, res.motif)


def test_essais_empeches_par_le_pc_refaits_a_la_reprise(tmp_path):
    """Partie 6, mode 3 : la validation empêchée 3 fois par la souris comptait comme un échec à la reprise
    (recul de 15 MHz). Elle est maintenant refaite, au même réglage."""
    carte = creer_carte("nvidia", 3)
    avant = en_pause(tmp_path, carte, 46)
    empeches = [e for e in avant.historique if e.verdict.value == "non concluant" and e.environnement]
    assert empeches and empeches[-1].phase in ("mesure", "validation")
    dernier = max(e.numero for e in avant.historique)
    res, _ = rechercher_en_simulation(carte, tmp_path, UV, confirmer_reprise=lambda: True)
    refaits = {e.reglage.cle() for e in res.historique if e.numero > dernier}
    assert empeches[-1].reglage.cle() in refaits


def test_pause_pendant_la_nouvelle_mesure_a_l_origine(tmp_path):
    """Mode 3 : la carte est remesurée sans réglage avant la mesure finale. Empêchée 3 fois, cette mesure met la recherche
    en pause sans accuser aucun réglage, et la reprise la refait."""
    carte = creer_carte("nvidia", 3)
    vus = []

    def quand_l_origine_est_remesuree(s):
        s.activite_utilisateur_depuis = lambda t: vus.count("Mesure de référence aux réglages d'origine") >= 2

    avant, _ = rechercher_en_simulation(carte, tmp_path, UV, configurer_systeme=quand_l_origine_est_remesuree,
                                        observateur=lambda t, d: vus.append(d) if t == "etape" else None)
    assert avant.statut == "pause" and carte.reglage == carte.origine
    assert "mesure de référence" in avant.motif
    assert not [e for e in avant.historique if e.environnement or e.phase == "mesure"]
    res, _ = rechercher_en_simulation(carte, tmp_path, UV, confirmer_reprise=lambda: True)
    assert res.statut == "valide", (res.statut, res.motif)
    assert res.mesure_finale.origine_mesuree["score"] != res.reference.score
