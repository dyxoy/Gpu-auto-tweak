"""Interface en ligne de commande : explications, mode matériel protégé, rapport, arrêt brutal réel."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from gpu_tuner.interface.cli import main
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation.carte import CarteSimulee

RACINE = Path(__file__).resolve().parents[1]


def test_carte_non_prise_en_charge_expliquee(tmp_path, capsys):
    code = main(["--dossier", str(tmp_path), "diagnostic", "--simulation", "nvidia-ancienne"])
    sortie = capsys.readouterr().out
    assert code == 3 and "non prise en charge" in sortie and "Rien n'a été modifié" in sortie


def test_portable_verrouille_explique(tmp_path, capsys):
    code = main(["--dossier", str(tmp_path), "diagnostic", "--simulation", "nvidia-portable-verrouille"])
    sortie = capsys.readouterr().out
    assert code == 3 and "verrouillé" in sortie


def test_amd_ancienne_expliquee(tmp_path, capsys):
    code = main(["--dossier", str(tmp_path), "diagnostic", "--simulation", "amd-ancienne"])
    assert code == 3 and "RX 6000" in capsys.readouterr().out


def test_outil_manquant_explique(tmp_path, capsys):
    code = main(["--dossier", str(tmp_path), "diagnostic", "--simulation", "amd", "--absents", "jeu,memoire"])
    sortie = capsys.readouterr().out
    assert code == 0 and "Outil manquant" in sortie and "Tests impossibles" in sortie and "vram" in sortie


def test_sans_outil_de_score_la_recherche_est_refusee(tmp_path, capsys):
    code = main(["--dossier", str(tmp_path), "diagnostic", "--simulation", "nvidia", "--absents", "score_rendu,jeu"])
    assert code == 3 and "Aucun outil de score" in capsys.readouterr().out


@pytest.mark.parametrize("reponse", ["", "oui", "j'ai compris", "non"])
def test_materiel_reel_exige_la_phrase_exacte(tmp_path, capsys, reponse):
    code = main(["--dossier", str(tmp_path), "--hardware", "rechercher", "--mode", "oc"], entree=lambda _: reponse)
    assert code == 1 and "rien n'a été modifié" in capsys.readouterr().out
    assert not (tmp_path / "materiel").exists()  # rien d'ouvert, rien d'écrit


def test_materiel_reel_restaurer_sans_phrase_ni_recherche(tmp_path, capsys):
    """Remettre l'origine est un retour arrière : pas de phrase. Sans recherche réelle : rien à faire."""
    def jamais(_):
        raise AssertionError("aucune phrase ne doit être demandée")
    code = main(["--dossier", str(tmp_path), "--hardware", "restaurer"], entree=jamais)
    assert code == 1 and "Rien à restaurer" in capsys.readouterr().out


def test_diagnostic_reel_lecture_seule_sans_phrase(tmp_path, capsys, monkeypatch):
    """B1 : le diagnostic de la vraie carte ne fait que lire, il ne demande donc pas la phrase de confirmation.
    Ici l'adaptateur réel est branché sur l'imitation d'une carte comme la RTX 5070."""
    from gpu_tuner.materiel import lecture_pc
    from gpu_tuner.materiel.simulation import creer_scenario
    from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
    carte = creer_scenario("nvidia-rtx50", 2)
    vrai = lecture_pc.diagnostic_gpu_tuner
    monkeypatch.setattr(lecture_pc, "diagnostic_gpu_tuner", lambda: vrai(NvmlSimule([carte])))
    monkeypatch.setattr(lecture_pc, "lire_tension_nvapi", lambda: [970.0])

    def jamais(_):
        raise AssertionError("confirmation demandée pour une lecture")
    code = main(["--dossier", str(tmp_path), "--hardware", "diagnostic", "--json"], entree=jamais)
    d = json.loads(capsys.readouterr().out)
    assert code == 0 and d["tension_nvapi_mV"] == [970.0]
    assert set(d["fonctions_decalage"].values()) == {"R555+ (ClockOffsets)"}
    assert carte.appels_ecriture == []


def test_diagnostic_reel_sans_carte_explique(tmp_path, capsys, monkeypatch):
    from gpu_tuner.materiel import lecture_pc

    def absente():
        raise ModuleNotFoundError("No module named 'pynvml'")
    monkeypatch.setattr(lecture_pc, "diagnostic_gpu_tuner", absente)
    code = main(["--dossier", str(tmp_path), "--hardware", "diagnostic"])
    texte = capsys.readouterr().out
    assert code == 3 and "impossible" in texte and "Rien n'a été modifié" in texte


def test_recherche_et_rapport_anonyme(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("COMPUTERNAME", "PC-DE-TEST-123")
    code = main(["--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia", "--graine", "4",
                 "--mode", "uv", "--duree", "rapide", "--sans-surveillant"])
    assert code == 0
    rapport = json.loads((tmp_path / "rapport.json").read_text(encoding="utf-8"))
    assert rapport["statut"] == "valide" and rapport["meilleur_reglage_valide"]
    assert "Tension non disponible" in rapport["tension"]  # NVML : jamais de tension estimée affichée
    assert main(["--dossier", str(tmp_path), "rapport", "--anonyme"]) == 0
    anonyme = (tmp_path / "rapport_anonyme.json").read_text(encoding="utf-8")
    assert "PC-DE-TEST-123" not in anonyme and '"ordinateur": "(retiré)"' in anonyme
    assert json.loads(anonyme)["identifiant_modele"] == rapport["identifiant_modele"]  # le modèle reste


def test_rien_de_personnel_dans_ce_qui_est_publie():
    from gpu_tuner.rapport.rapport import anonymiser

    noms = ["Jean Dupont", "PC-JEAN"]
    for texte in (r"C:\Users\Jean Dupont\AppData\Local", "C:/Users/Jean Dupont/x", r"\\PC-JEAN\partage",
                  str(FileNotFoundError(2, "absent", r"C:\Users\Jean Dupont\x")),  # Python double les « \ »
                  r"C:\Users\JeanD\AppData et C:\Users\Jean Dupont", "session de jean dupont"):
        propre = anonymiser([texte], noms)[0]
        assert not re.search("jean|dupont", propre, re.IGNORECASE), propre
        assert propre.count("(utilisateur)") + propre.count("(retiré)") >= 1
    assert anonymiser(r"C:\Users\Zoé Martin\AppData", noms) == r"C:\Users\(utilisateur)\AppData"  # un autre compte
    # Un prénom court n'abîme pas les autres mots (« max » dans « maximum ») : le rapport devenait illisible.
    assert anonymiser({"motif": "stable, maximum atteint", "a": "Max"}, ["max", "tab"]) == {
        "motif": "stable, maximum atteint", "a": "(retiré)"}


def test_kill_9_pendant_la_recherche(tmp_path):
    """Vrai arrêt brutal du processus : le surveillant remet l'origine, la reprise marque l'essai instable."""
    cmd = [sys.executable, "-m", "gpu_tuner", "--dossier", str(tmp_path), "rechercher", "--simulation", "amd",
           "--graine", "5", "--mode", "oc-uv", "--duree", "normale", "--ralentir-ms", "3"]
    sortie = tmp_path / "sortie_recherche.txt"
    with open(sortie, "w", encoding="utf-8") as f:
        p = subprocess.Popen(cmd, cwd=RACINE, stdout=f, stderr=subprocess.STDOUT, start_new_session=False)
        t0 = time.time()
        atteint = False
        while time.time() - t0 < 60 and p.poll() is None:
            c = lire_journal(tmp_path / "essais.jsonl")
            if c.essai_en_cours() is not None and len(c.du_type("verdict")) >= 3:
                atteint = True
                break
            time.sleep(0.05)
        code_avant = p.poll()
        p.kill()  # arrêt brutal : SIGKILL sous Linux, TerminateProcess sous Windows
        p.wait()
    avant = lire_journal(tmp_path / "essais.jsonl")
    assert atteint, ("la recherche n'a pas atteint un essai en cours après 3 verdicts avant l'arrêt brutal "
                     f"(code de sortie : {code_avant}, {time.time() - t0:.0f} s) ; journal : "
                     f"{[e['type'] for e in avant.entrees][-12:]} ; sortie :\n"
                     + sortie.read_text(encoding="utf-8", errors="replace")[-3000:])
    assert avant.lignes_illisibles == 0
    en_cours = avant.essai_en_cours()
    # Le surveillant (processus séparé) voit disparaître le logiciel et remet l'origine.
    origine = json.loads((tmp_path / "origine.json").read_text(encoding="utf-8"))
    assert origine.pop("carte").startswith("amd|")  # à qui sont ces valeurs
    t0 = time.time()
    while time.time() - t0 < 10:
        if CarteSimulee.charger(tmp_path / "etat_carte.json").reglage == origine:
            break
        time.sleep(0.1)
    assert CarteSimulee.charger(tmp_path / "etat_carte.json").reglage == origine
    # Reprise sans terminal : la confirmation est donnée explicitement par --oui.
    r = subprocess.run([sys.executable, "-m", "gpu_tuner", "--dossier", str(tmp_path), "reprendre", "--oui"], cwd=RACINE,
                       capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout + r.stderr
    apres = lire_journal(tmp_path / "essais.jsonl")
    if en_cours is not None:
        assert any(x["essai"] == en_cours["essai"] and x["verdict"] == "instable" for x in apres.du_type("recuperation"))
    assert CarteSimulee.charger(tmp_path / "etat_carte.json").reglage == origine


def test_sortie_redirigee_en_cp1252(tmp_path):
    """Windows : une sortie redirigée est en cp1252 ; un « → » arrêtait la recherche (UnicodeEncodeError)."""
    env = dict(os.environ, PYTHONIOENCODING="cp1252")
    r = subprocess.run([sys.executable, "-m", "gpu_tuner", "--dossier", str(tmp_path), "rechercher", "--simulation",
                        "nvidia", "--mode", "oc", "--duree", "rapide", "--sans-surveillant"], cwd=RACINE, env=env,
                       capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    texte = r.stdout.decode("utf-8", errors="replace")
    assert r.returncode == 0 and "UnicodeEncodeError" not in texte, texte[-2000:]
    assert "→" in texte  # le détail des essais est bien affiché
