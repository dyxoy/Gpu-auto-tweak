"""Partie 4 de TESTS_PC.md en un clic (tests 14 à 16), sur une RTX 50 SIMULÉE.

Le vrai pilote NVIDIA du logiciel (PiloteNvml) tourne ici sur l'imitation de NVML : seule la carte est simulée.
Le passage sur la vraie carte reste à tester sur le PC.
"""

import json
import re
from contextlib import contextmanager
from pathlib import Path

import pytest

from gpu_tuner.interface import cli
from gpu_tuner.materiel import essai_reglages as er
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule

RACINE = Path(__file__).resolve().parent.parent


def rtx50(graine=1):
    carte = creer_scenario("nvidia-rtx50", graine)
    return carte, PiloteNvml(NvmlSimule([carte]), 0)


def charge_simulee(carte, lancements):
    @contextmanager
    def lancer():
        lancements.append("debut")
        carte.charge = "lourde"
        try:
            yield
        finally:
            carte.charge = "repos"
            lancements.append("fin")

    return lancer


def resultats(dossier):
    return (dossier / er.FICHIER_RESULTATS).read_text(encoding="utf-8")


def test_etape1_complete(tmp_path):
    carte, pilote = rtx50()
    lancements = []
    assert er.etape1(pilote, tmp_path, charge_simulee(carte, lancements), attendre=lambda s: None,
                     afficher=lambda ligne: None)
    texte = resultats(tmp_path)
    assert lancements == ["debut", "fin"]
    assert "Plafond respecté : oui" in texte
    frequences = re.search(r"fréquence (\d+)–(\d+) MHz", texte)
    assert int(frequences.group(2)) <= er.PLAFOND_ESSAI_MHZ + er.MARGE_PLAFOND_MHZ
    assert "Écrit +15 MHz par" in texte and "relu 15 MHz" in texte and "Retour à l'origine : relu 0 MHz" in texte
    assert "Résumé : test 14 réussi, test 15 réussi" in texte
    # Test 16 : +15 MHz laissé en place, plafond retiré, essai en attente du redémarrage.
    assert pilote.lire_reglage()["decalage_gpu_mhz"] == 15
    assert pilote.lire_reglage()["plafond_gpu_mhz"] == 0
    attente = json.loads((tmp_path / er.FICHIER_ATTENTE).read_text(encoding="utf-8"))
    assert attente["laisse"] == 15 and attente["origine"]["decalage_gpu_mhz"] == 0
    # Seules valeurs jamais écrites : 2000 MHz de plafond et +15 MHz ; le reste, ce sont les valeurs d'origine
    # que la garde remet (plafond retiré, décalages à 0, puissance d'origine).
    origine_w = attente["origine"]["limite_puissance_w"]
    valeurs = {(f, v) for f, v in carte.appels_ecriture}
    assert valeurs <= {("nvmlDeviceSetGpuLockedClocks", 2000), ("nvmlDeviceSetClockOffsets:gpu", 15),
                       ("nvmlDeviceResetGpuLockedClocks", 0), ("nvmlDeviceSetClockOffsets:gpu", 0),
                       ("nvmlDeviceSetClockOffsets:vram", 0),
                       ("nvmlDeviceSetPowerManagementLimit", origine_w * 1000)}, valeurs
    # Chaque écriture est passée par la garde : notée dans le journal avant d'être appliquée.
    journal = (tmp_path / er.FICHIER_JOURNAL).read_text(encoding="utf-8")
    assert journal.count('"etape": "avant"') == 3  # plafond, +15 (test 15), +15 (test 16)


def test_etape2_apres_redemarrage(tmp_path):
    carte, pilote = rtx50()
    assert er.etape1(pilote, tmp_path, charge_simulee(carte, []), attendre=lambda s: None, afficher=lambda x: None)
    carte.redemarrer()  # NVML efface ses réglages
    _, apres = carte, PiloteNvml(NvmlSimule([carte]), 0)  # nouveau processus après le redémarrage
    assert er.etape2(apres, tmp_path, afficher=lambda x: None)
    texte = resultats(tmp_path)
    assert "Test 14" in texte  # l'étape 2 complète le fichier de l'étape 1
    assert "Décalage GPU relu après redémarrage : 0 MHz" in texte
    assert "Le réglage a disparu au redémarrage : oui" in texte
    assert not (tmp_path / er.FICHIER_ATTENTE).exists()


def test_etape2_reglage_qui_survit_est_signale_et_remis(tmp_path):
    carte, pilote = rtx50()
    assert er.etape1(pilote, tmp_path, charge_simulee(carte, []), attendre=lambda s: None, afficher=lambda x: None)
    # Pas de redémarrage (ou pilote qui garderait le réglage) : +15 MHz toujours là.
    assert not er.etape2(PiloteNvml(NvmlSimule([carte]), 0), tmp_path, afficher=lambda x: None)
    assert "SURVÉCU" in resultats(tmp_path)
    assert PiloteNvml(NvmlSimule([carte]), 0).lire_reglage()["decalage_gpu_mhz"] == 0  # origine remise


def test_interruption_remet_l_origine(tmp_path):
    carte, pilote = rtx50()

    def attendre(secondes):
        if secondes == er.ATTENTE_DECALAGE_S:  # pendant le test 15, +15 MHz appliqué
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        er.etape1(pilote, tmp_path, charge_simulee(carte, []), attendre=attendre, afficher=lambda x: None)
    assert pilote.lire_reglage()["decalage_gpu_mhz"] == 0
    assert not (tmp_path / er.FICHIER_ATTENTE).exists()


def test_decalage_deja_en_place_rien_n_est_ecrit(tmp_path):
    carte, _ = rtx50()
    carte.reglage["decalage_gpu_mhz"] = 100  # laissé par un autre logiciel
    pilote = PiloteNvml(NvmlSimule([carte]), 0)
    assert not er.etape1(pilote, tmp_path, None, attendre=lambda s: None, afficher=lambda x: None)
    assert carte.appels_ecriture == []
    assert "essais annulés par prudence" in resultats(tmp_path)


def test_sans_furmark_plafond_non_verifie_en_charge(tmp_path):
    _, pilote = rtx50()
    assert er.etape1(pilote, tmp_path, None, attendre=lambda s: None, afficher=lambda x: None)
    assert "non vérifié en charge" in resultats(tmp_path)


def test_radeon_pas_encore_automatique(tmp_path):
    carte = creer_carte("amd")
    assert not er.etape1(pilote_pour(carte), tmp_path, None, attendre=lambda s: None, afficher=lambda x: None)
    assert carte.appels_ecriture == []
    assert "NVIDIA seulement" in resultats(tmp_path)


def test_options_de_furmark_dans_la_vraie_aide():
    aide = (RACINE / "tests" / "fixtures" / "pc_rtx5070" / "furmark_aide.txt").read_text(encoding="utf-8")
    source = (RACINE / "gpu_tuner" / "materiel" / "essai_reglages.py").read_text(encoding="utf-8")
    options = set(re.findall(r'"(--[a-z][\w-]*)"', source))
    assert options == {"--demo", "--width", "--height", "--max-time"}
    assert all(re.search(rf"(?m)^{re.escape(o)}\b", aide) for o in options)


def test_commande_sans_confirme_ne_touche_a_rien(capsys):
    class NvmlInterdite:
        def __getattr__(self, nom):
            raise AssertionError(f"NVML appelée sans --confirme : {nom}")

    a = cli.analyser(["essai-reglages"])
    assert cli.cmd_essai_reglages(a, nvml=NvmlInterdite()) == 2
    assert "Rien n'a été fait" in capsys.readouterr().out
