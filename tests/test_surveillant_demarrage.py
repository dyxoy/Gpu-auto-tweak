"""Processus de surveillance séparé (logiciel figé ou disparu) et tâche de démarrage de Windows."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.materiel.simulation.carte import CarteSimulee
from gpu_tuner.modeles import Marque, Mode, Reglage
from gpu_tuner.securite.bornes import calculer_bornes
from gpu_tuner.securite.demarrage import decider, executer_tache
from gpu_tuner.securite.garde import Garde
from gpu_tuner.securite.surveillant import FICHIER_ALERTE, ecrire_signal

RACINE = Path(__file__).resolve().parents[1]


def carte_persistee(dossier: Path, marque: str) -> tuple[CarteSimulee, Garde]:
    carte = creer_carte(marque, 31)
    carte.chemin = str(dossier / "etat_carte.json")
    carte.sauvegarder()
    pilote = pilote_pour(carte)
    origine = pilote.lire_reglage()
    (dossier / "origine.json").write_text(json.dumps(origine.en_dict()), encoding="utf-8")
    bornes = calculer_bornes(Marque(marque), Mode.OC_UV, pilote.plages(), origine)
    nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
    return carte, Garde(pilote, bornes, Journal(dossier / "essais.jsonl"), non_relisibles=nr)


def reglage_actif(garde: Garde, marque: str) -> Reglage:
    o = garde.origine
    if marque == "nvidia":
        return o.avec(decalage_gpu_mhz=90, plafond_gpu_mhz=2400)
    return o.avec(tension_gpu=o["tension_gpu"] - 30)


def lancer_surveillant(dossier: Path, pid: int, delai: float) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", "gpu_tuner.securite.surveillant", "--dossier", str(dossier),
                             "--pid", str(pid), "--delai", str(delai)], cwd=RACINE,
                            stdout=subprocess.PIPE, encoding="utf-8")  # le surveillant écrit en UTF-8


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_logiciel_fige(tmp_path, marque):
    carte, garde = carte_persistee(tmp_path, marque)
    garde.appliquer(reglage_actif(garde, marque))
    assert CarteSimulee.charger(tmp_path / "etat_carte.json").reglage != carte.origine
    principal = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])  # « logiciel figé »
    try:
        ecrire_signal(tmp_path)  # un seul signal de vie, puis plus rien
        surveillant = lancer_surveillant(tmp_path, principal.pid, delai=1.0)
        t0 = time.time()
        while not (tmp_path / FICHIER_ALERTE).exists() and time.time() - t0 < 20:
            time.sleep(0.05)
        assert CarteSimulee.charger(tmp_path / "etat_carte.json").reglage == carte.origine
        types = [e["type"] for e in lire_journal(tmp_path / "essais.jsonl").entrees]
        assert types[-1] == "restauration"
        # Le logiciel principal est peut-être encore là : il lira l'alerte. Le surveillant reste actif.
        assert "figé" in (tmp_path / FICHIER_ALERTE).read_text(encoding="utf-8")
        assert surveillant.poll() is None
    finally:
        principal.kill()
        principal.wait()
    sortie, _ = surveillant.communicate(timeout=20)
    assert "figé" in sortie and "disparu" in sortie


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_logiciel_disparu(tmp_path, marque):
    carte, garde = carte_persistee(tmp_path, marque)
    garde.appliquer(reglage_actif(garde, marque))
    principal = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    ecrire_signal(tmp_path)
    surveillant = lancer_surveillant(tmp_path, principal.pid, delai=30.0)
    time.sleep(0.5)
    principal.kill()  # plantage du logiciel principal
    principal.wait()
    sortie, _ = surveillant.communicate(timeout=20)
    assert "disparu" in sortie
    assert CarteSimulee.charger(tmp_path / "etat_carte.json").reglage == carte.origine


# ---------------------------------------------------------------- tâche de démarrage
PROFIL = {"valide": True, "empreinte": "E", "reglage": {}, "mode": "uv"}


@pytest.mark.parametrize("arret_anormal,empreinte,interrompue,accord,attendu", [
    (False, "E", False, True, True),
    (True, "E", False, True, False),  # arrêt anormal
    (False, "AUTRE", False, True, False),  # pilote mis à jour / carte changée
    (False, "E", True, True, False),  # recherche interrompue
    (False, "E", False, False, False),  # pas d'accord de l'utilisateur
])
def test_decision_demarrage(arret_anormal, empreinte, interrompue, accord, attendu):
    d = decider(PROFIL, empreinte, arret_anormal, interrompue, accord)
    assert d.reappliquer == attendu
    if arret_anormal or empreinte != "E":
        assert d.nouvelle_validation


def preparer_profil(tmp_path, marque):
    carte = creer_carte(marque, 32)
    pilote = pilote_pour(carte)
    o = pilote.lire_reglage()
    reglage = o.avec(decalage_gpu_mhz=30, plafond_gpu_mhz=2300) if marque == "nvidia" else \
        o.avec(tension_gpu=o["tension_gpu"] - 20)
    profil = {"valide": True, "empreinte": pilote.identifier().empreinte(), "reglage": reglage.en_dict(),
              "origine": o.en_dict(), "mode": "uv"}
    (tmp_path / "profil.json").write_text(json.dumps(profil), encoding="utf-8")
    return carte, pilote, reglage


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_tache_reapplique_apres_arret_normal(tmp_path, marque):
    carte, pilote, reglage = preparer_profil(tmp_path, marque)
    d = executer_tache(pilote, tmp_path, arret_anormal=False, accord=True)
    assert d.reappliquer
    assert {k: carte.reglage[k] for k in reglage} == reglage.en_dict()


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_tache_ne_reapplique_rien_apres_arret_anormal(tmp_path, marque):
    carte, pilote, reglage = preparer_profil(tmp_path, marque)
    if marque == "amd":  # Adrenalin a réappliqué le dernier réglage au démarrage
        carte.reglage = dict(reglage.en_dict())
    d = executer_tache(pilote, tmp_path, arret_anormal=True, accord=True)
    assert not d.reappliquer and d.nouvelle_validation
    assert carte.reglage == carte.origine  # et l'origine est remise


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_tache_ne_reapplique_rien_apres_changement_de_pilote(tmp_path, marque):
    carte, pilote, reglage = preparer_profil(tmp_path, marque)
    carte.pilote_version = carte.pilote_version + "-nouveau"
    d = executer_tache(pilote, tmp_path, arret_anormal=False, accord=True)
    assert not d.reappliquer and "pilote" in d.motif
    assert carte.reglage == carte.origine
