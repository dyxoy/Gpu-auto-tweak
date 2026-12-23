"""Ce qu'une ancienne version a laissé sur le PC s'ouvre avec celle-ci : recherche en pause ou coupée, résultat, réglage
appliqué. Dossiers écrits par les démos 9, 12 et 20 elles-mêmes, sur la carte imitée de leurs tests."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from gpu_tuner import resultats
from gpu_tuner.interface import cli
from gpu_tuner.interface.materiel import demarrage_dans
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.modeles import Mode
from tests.test_reprise_auto import Schtasks, redemarrer

ANCIENNES = Path(__file__).parent / "fixtures" / "anciennes_versions"


def ouvrir(tmp_path, version):
    dossier = tmp_path / "donnees" / "materiel"
    shutil.copytree(ANCIENNES / version, dossier)
    carte = creer_scenario("nvidia-rtx50", 1)
    return dossier, carte, *redemarrer(tmp_path, carte, Schtasks())


def verdicts(journal):
    return [(e["essai"], e["reglage"], e["verdict"]) for e in journal.du_type("verdict")]


@pytest.mark.parametrize(("version", "coupee"), [("demo9", False), ("demo20", True)])
def test_recherche_commencee_avec_une_ancienne_version(tmp_path, capsys, version, coupee):
    dossier, carte, outils, m = ouvrir(tmp_path, version)
    avant = lire_journal(dossier / "essais.jsonl")
    pause, coupe = resultats.recherche_en_pause(dossier), avant.essai_en_cours()
    assert pause is not None and pause.interrompue == coupee and pause.meilleur is not None
    a = cli.analyser(["--hardware", "reprendre", "--oui", "--sans-surveillant", "--furmark", str(outils.furmark),
                      "--blender", str(outils.blender), "--memtest", str(outils.memtest)])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: cli.PHRASE_CONFIRMATION, materiel=m) == 0
    apres = lire_journal(dossier / "essais.jsonl")
    faits = verdicts(avant)
    assert len(faits) > 10 and verdicts(apres)[:len(faits)] == faits and len(apres.du_type("reference")) == 1
    assert [(e["essai"], e["verdict"]) for e in apres.du_type("recuperation")] == (
        [(coupe["essai"], "instable")] if coupee else [])
    assert carte.reglage == carte.origine and Mode.OC in resultats.lire(dossier)


def test_resultat_et_reglage_applique_avec_la_demo_12(tmp_path):
    dossier, carte, _, m = ouvrir(tmp_path, "demo12")
    pilote, notes = PiloteNvml(m.nvml, 0), []
    r = resultats.lire(dossier)[Mode.OC]
    assert resultats.etat(r, pilote.identifier()) == resultats.A_JOUR and "W" in r.gains()
    assert demarrage_dans(dossier, pilote, False, lambda *x: notes.append(x)) == 0
    assert carte.reglage == r.reglage.en_dict() and notes == [] and resultats.actif(dossier) == Mode.OC
    assert resultats.appliquer(pilote, dossier, r)[0] and resultats.revenir_origine(pilote, dossier)[0]
    assert carte.reglage == carte.origine and not resultats.reglage_applique(dossier)
