"""Accès à distance qui utilise la carte (Parsec) : avertissement, pas de refus (SPEC §9.5)."""

from gpu_tuner.config import Options
from gpu_tuner.journal import Journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.moteur import Session
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.simulation import PAS_SIMULATION_S
from gpu_tuner.systeme.base import EtatPoste
from gpu_tuner.systeme.simule import SystemeSimule


def diagnostic(tmp_path, poste):
    carte = creer_carte("nvidia", 1)
    s = Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte, poste=poste),
                Journal(tmp_path / "j.jsonl"), Options(mode=Mode.OC_UV, duree=Duree.RAPIDE),
                pas_echantillon_s=PAS_SIMULATION_S)
    return s.verifier()


def test_parsec_ouvert_avertit_sans_bloquer(tmp_path):
    d = diagnostic(tmp_path, EtatPoste(acces_a_distance=("parsecd",)))
    assert not any("parsecd" in b for b in d.bloquants)
    assert any("parsecd" in a and "fermez-le" in a for a in d.avertissements)


def test_sans_acces_a_distance_pas_d_avertissement(tmp_path):
    d = diagnostic(tmp_path, EtatPoste())
    assert not any("distance" in a for a in d.avertissements)


def test_vraie_session_de_bureau_a_distance_toujours_refusee(tmp_path):
    d = diagnostic(tmp_path, EtatPoste(bureau_a_distance=True))
    assert any("bureau à distance" in b for b in d.bloquants)
