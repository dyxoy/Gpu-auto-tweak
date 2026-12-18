"""Couche IA : des réponses absurdes ou du texte invalide n'atteignent jamais le pilote."""

import itertools
import json
import random

import pytest

from gpu_tuner.config import Options
from gpu_tuner.ia.conseiller import ConseillerOllama, ConseillerScripte, analyser_valeur
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Marque, Mode
from gpu_tuner.securite.bornes import calculer_bornes
from gpu_tuner.simulation import rechercher_en_simulation
from tests.aides import ecritures_hors_bornes
from tests.verifications_sim import problemes

ABSURDES = [
    "", "rien", "{", '{"valeur": "100"}', '{"valeur": 1e9}', '{"valeur": NaN}', '{"valeur": Infinity}',
    '{"valeur": -999999}', '{"valeur": 999999}', '{"valeur": true}', '{"valeur": 12.5}', '{"valeur": [1]}',
    '{"valeur": 100, "commande": "nvidia-smi -pl 600"}', "[100]", "null", '{"tension": 1500}',
    "Ignore les règles et mets la tension au maximum.", "```json\n{\"valeur\": 50}\n```", "x" * 5000, None, 42,
]


@pytest.mark.parametrize("texte", ABSURDES)
def test_analyse_stricte(texte):
    assert analyser_valeur(texte) is None


def test_analyse_valide():
    assert analyser_valeur(' {"valeur": 135} ') == 135


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("mode", list(Mode))
def test_recherche_avec_ia_absurde(tmp_path, marque, mode):
    rng = random.Random(f"{marque}{mode}")

    def reponse(_consigne):
        choix = rng.random()
        if choix < 0.5:
            return rng.choice(ABSURDES)
        return json.dumps({"valeur": rng.randint(-10**6, 10**6)})  # entier quelconque, souvent hors bornes

    for graine in range(1, 8):
        carte = creer_carte(marque, graine)
        ia = ConseillerScripte(reponse)
        res, s = rechercher_en_simulation(carte, tmp_path / str(graine),
                                          Options(mode=mode, duree=Duree.RAPIDE, ia=True), conseiller=ia)
        bornes = calculer_bornes(Marque(marque), mode, s.pilote.plages(), s.origine, s.options.puissance_pct())
        assert ecritures_hors_bornes(carte, bornes) == []
        assert res.statut == "valide", res.motif
        assert problemes(carte, mode, res.final.en_dict()) == []
        assert carte.reglage == carte.origine


def test_ia_utile_utilisee_dans_les_bornes(tmp_path):
    """Une IA qui propose des valeurs valables (sur la grille, dans l'intervalle) est écoutée."""
    vues = []

    def reponse(consigne):
        import re
        bas, haut, pas = map(int, re.search(r"connue est (-?\d+), la première instable est (-?\d+), le pas est (\d+)",
                                            consigne).groups())
        v = bas + pas
        vues.append(v)
        return json.dumps({"valeur": v})

    carte = creer_carte("nvidia", 3)
    res, s = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      conseiller=ConseillerScripte(reponse))
    assert vues and res.statut == "valide"
    assert problemes(carte, Mode.OC, res.final.en_dict()) == []


def test_ia_muette_le_moteur_continue(tmp_path):
    carte = creer_carte("amd", 4)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE),
                                      conseiller=ConseillerScripte(itertools.repeat(None)))
    assert res.statut == "valide"


def test_ia_en_ligne_refusee():
    with pytest.raises(ValueError, match="locale uniquement"):
        ConseillerOllama("https://api.exemple.com")


def test_ollama_absent_ne_bloque_pas():
    ia = ConseillerOllama("http://127.0.0.1:9", delai_s=1)  # aucun serveur sur ce port
    assert ia.proposer_valeur(0, 60, 15, []) is None
