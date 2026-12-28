"""Ce que l'utilisateur a choisi au départ (température maximale, perte, puissance, mémoire) vaut encore à la reprise,
et une recherche en ligne de commande ne prend jamais un réglage appliqué pour l'origine."""

from __future__ import annotations

import math

import pytest

from gpu_tuner import config, resultats
from gpu_tuner.config import Options, Temperatures
from gpu_tuner.interface import cli
from gpu_tuner.journal import DEBUT_SESSION, Journal, lire_journal
from gpu_tuner.modeles import Mode
from gpu_tuner.moteur import Session
from tests.test_recherche_reelle import arguments, lancer, preparer
from tests.test_reprise_auto import RedemarrageSimule, Schtasks, WindowsQuiPlante, redemarrer

CHOIX = ("--temp-max-gpu", "75", "--perte-max", "1", "--autoriser-puissance", "5", "--vram", "non")
LIMITES = {"temp_gpu": 75.0, "perte_max": 0.01, "puissance_pct": 5, "vram": False}


def test_reprise_automatique_avec_les_limites_du_depart(tmp_path, monkeypatch):
    carte, outils, m = preparer(tmp_path)
    m.systeme, m.taches = WindowsQuiPlante(apres=12), (s := Schtasks())
    with pytest.raises(RedemarrageSimule):
        lancer(tmp_path, m, arguments(outils, *CHOIX))
    outils, m = redemarrer(tmp_path, carte, s)
    sessions: list[Session] = []
    m.sur_session = sessions.append
    temperatures = []
    seuil = config.seuil_gpu
    monkeypatch.setattr(config, "seuil_gpu", lambda t, limite: temperatures.append(seuil(t, limite)) or seuil(t, limite))
    a = cli.analyser(["--hardware", "reprendre", "--automatique", "--sans-surveillant"])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "", materiel=m) == 0
    assert sessions[0].options.limites() == LIMITES
    assert set(temperatures) == {75.0}  # le surveillant et le moteur
    debuts = lire_journal(tmp_path / "donnees" / "materiel" / "essais.jsonl").du_type(DEBUT_SESSION)
    assert [d["limites"] for d in debuts] == [LIMITES, LIMITES]  # une deuxième reprise les retrouve aussi


def test_reprise_en_simulation(tmp_path, monkeypatch):
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, mode="uv", duree="rapide", limites=LIMITES)
    vues = []
    monkeypatch.setattr(cli, "cmd_rechercher", lambda a, dossier, options, reprise: vues.append(options) or 0)
    assert cli.main(["--dossier", str(tmp_path), "reprendre", "--oui"]) == 0
    assert vues[0].limites() == LIMITES and vues[0].mode == Mode.UV


def test_un_choix_refait_aujourd_hui_l_emporte():
    o = Options(temperatures=Temperatures(gpu=70.0), vram=True)
    o.reprendre_limites(LIMITES)
    assert o.limites() == {**LIMITES, "temp_gpu": 70.0, "vram": True}


@pytest.mark.parametrize("notees", [None, [], "x", {}, {"temp_gpu": "75", "perte_max": 4, "puissance_pct": 1.5, "vram": 1},
                                    {"temp_gpu": math.nan, "perte_max": math.nan}, {"temp_gpu": math.inf},
                                    {"temp_gpu": True, "puissance_pct": True}, {"temp_gpu": -1, "perte_max": -1}])
def test_limites_absentes_ou_abimees(notees):
    o = Options()
    o.reprendre_limites(notees)
    assert o == Options()


def test_reglage_applique_retire_avant_une_recherche_en_ligne_de_commande(tmp_path):
    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    assert lancer(tmp_path, m, arguments(outils)) == 0
    from gpu_tuner.materiel.nvidia_nvml import PiloteNvml

    p = PiloteNvml(m.nvml, 0)
    r = resultats.lire(dossier)[Mode.OC]
    ok, motif = resultats.appliquer(p, dossier, r)
    p.fermer()
    assert ok, motif
    assert carte.reglage != carte.origine

    sessions: list[Session] = []
    m.sur_session = sessions.append
    assert lancer(tmp_path, m, arguments(outils)) == 0
    assert sessions[0].origine == carte.origine and carte.reglage == carte.origine
    assert not resultats.reglage_applique(dossier)


def test_origine_impossible_a_remettre_pas_de_recherche(tmp_path, monkeypatch, capsys):
    carte, outils, m = preparer(tmp_path)
    monkeypatch.setattr(resultats, "reglage_applique", lambda dossier: True)
    monkeypatch.setattr(resultats, "revenir_origine", lambda *_, **__: (False, "origine non vérifiée"))
    assert lancer(tmp_path, m, arguments(outils)) == 5
    assert "origine non vérifiée" in capsys.readouterr().out and carte.appels_ecriture == []
