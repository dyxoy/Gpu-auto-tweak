"""Surveillant pendant une recherche sur la vraie carte (partie B) : sa propre connexion NVML, ouverte une
fois, et la remise de l'origine par la garde. NVML est imité (carte simulée) ; sur le PC : à tester sur le PC."""

from __future__ import annotations

import json

import pytest

from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.securite import surveillant as sv


@pytest.fixture
def carte(monkeypatch, tmp_path):
    c = creer_scenario("nvidia-rtx50", 1)
    ouvertures = []

    def ouvrir():
        ouvertures.append(1)
        return NvmlSimule([c])
    monkeypatch.setattr(sv, "ouvrir_nvml", ouvrir)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)
    c.ouvertures = ouvertures  # type: ignore[attr-defined]
    return c


def preparer(tmp_path, carte, marque="nvidia"):
    origine = dict(carte.origine)
    (tmp_path / "origine.json").write_text(json.dumps(origine), encoding="utf-8")
    sv.ecrire_materiel(tmp_path, marque, 0)
    carte.reglage.update(decalage_gpu_mhz=90, plafond_gpu_mhz=2400)  # essai resté actif (logiciel figé)
    return origine


def test_restaure_la_vraie_carte_par_la_garde(tmp_path, carte):
    origine = preparer(tmp_path, carte)
    assert sv.restaurer(tmp_path, "test") is True
    assert carte.reglage["decalage_gpu_mhz"] == origine["decalage_gpu_mhz"] == 0
    assert carte.reglage["plafond_gpu_mhz"] == 0
    journal = (tmp_path / "essais.jsonl").read_text(encoding="utf-8")
    assert "surveillant : test" in journal  # écrit dans le journal, comme toute restauration


def test_connexion_ouverte_une_seule_fois(tmp_path, carte):
    preparer(tmp_path, carte)
    for _ in range(5):
        assert sv.lire_temperature(tmp_path) is not None
    sv.restaurer(tmp_path, "test")
    assert len(carte.ouvertures) == 1


def test_pilote_plante_connexion_rouverte_et_origine_remise(tmp_path, carte):
    """Le pilote plante, le logiciel disparaît : le surveillant est le dernier à pouvoir remettre l'origine."""
    preparer(tmp_path, carte)
    assert sv.lire_temperature(tmp_path) is not None  # connexion ouverte avant le plantage
    carte.appels_muets = 3
    assert sv.restaurer(tmp_path, "test") is True
    assert carte.reglage == carte.origine and len(carte.ouvertures) >= 2


def test_sans_fichier_materiel_reste_en_simulation(tmp_path, carte):
    (tmp_path / "origine.json").write_text(json.dumps(dict(carte.origine)), encoding="utf-8")
    assert sv.restaurer(tmp_path, "test") is None  # ni carte simulée ni vraie carte : rien à restaurer
    assert sv.lire_temperature(tmp_path) is None and carte.ouvertures == []


def test_marque_non_prise_en_charge_echec_signale(tmp_path, carte):
    preparer(tmp_path, carte, marque="amd")
    assert sv.restaurer(tmp_path, "test") is False  # ÉCHEC dit, jamais une restauration supposée
    assert sv.lire_temperature(tmp_path) is None


def test_nvml_absent_echec_signale(tmp_path, monkeypatch, carte):
    preparer(tmp_path, carte)

    def absent():
        raise ImportError("pynvml")
    monkeypatch.setattr(sv, "ouvrir_nvml", absent)
    assert sv.restaurer(tmp_path, "test") is False
