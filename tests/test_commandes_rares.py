"""Ligne de commande : les réponses tapées au clavier, les refus, et ce que les autres tests n'exécutaient jamais."""

from __future__ import annotations

import builtins
import json
import sys

import pytest

from gpu_tuner.interface import cli
from gpu_tuner.interface.cli import carte_pour, main
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.moteur import Options
from gpu_tuner.securite import surveillant
from gpu_tuner.simulation import rechercher_en_simulation

OC = Options(mode=Mode.OC, duree=Duree.RAPIDE)


@pytest.fixture
def clavier(monkeypatch):
    """Quelqu'un devant un terminal : `clavier("o", "n")` donne ses réponses, dans l'ordre."""
    questions: list[str] = []

    def repondre(*reponses):
        suite = list(reponses)
        monkeypatch.setattr(sys, "stdin", type("Terminal", (), {"isatty": lambda self: True})())
        monkeypatch.setattr(builtins, "input", lambda q="": questions.append(q) or suite.pop(0))
        return questions
    return repondre


def en_pause(dossier, graine=3):
    """Une recherche mise en pause à son cinquième essai, sur la carte simulée gardée dans `dossier`."""
    def piege(s):
        noter = s._noter_verdict

        def avec_pause(r):
            noter(r)
            s.pause_demandee = r.numero >= 5
        s._noter_verdict = avec_pause

    carte = carte_pour(dossier, "nvidia", graine)
    res, _ = rechercher_en_simulation(carte, dossier, OC, sur_session=piege)
    assert res.statut == "pause"
    carte.sauvegarder()


# ---------------------------------------------------------------- questions tapées au clavier
@pytest.mark.parametrize("reponse,reprise", [("o", True), (" OUI ", True), ("n", False), ("", False)])
def test_reprise_demandee_au_clavier(tmp_path, clavier, capsys, reponse, reprise):
    en_pause(tmp_path)
    questions = clavier(reponse)
    code = main(["--dossier", str(tmp_path), "reprendre", "--sans-surveillant"])
    assert len(questions) == 1 and "[o/N]" in questions[0]
    assert code == (0 if reprise else 4)
    etat = lire_journal(tmp_path / "essais.jsonl").etat_derniere_session()
    assert etat == ("terminee" if reprise else "pause")  # refusée : elle attend toujours


def test_rien_a_reprendre(tmp_path, capsys):
    assert main(["--dossier", str(tmp_path), "reprendre"]) == 1 and "à reprendre" in capsys.readouterr().out


@pytest.mark.parametrize("reponse,remis", [("o", True), ("n", False)])
def test_partir_des_reglages_d_usine(tmp_path, clavier, reponse, remis):
    """La carte était déjà réglée (Afterburner…) : la question est posée, et le « non » garde ses réglages."""
    carte = carte_pour(tmp_path, "nvidia", 3)
    carte.reglage["decalage_gpu_mhz"] = carte.origine["decalage_gpu_mhz"] = 45
    carte.sauvegarder()
    questions = clavier(reponse)
    code = main(["--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia", "--graine", "3", "--mode", "oc",
                 "--duree", "rapide", "--sans-surveillant"])
    assert code == 0 and "decalage_gpu_mhz = 45 ≠ 0" in questions[0]
    (origine, *_) = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e["type"] == "origine"]
    assert origine["reglage"]["decalage_gpu_mhz"] == (0 if remis else 45)


def test_phrase_impossible_a_taper(tmp_path, capsys):
    """Lancée sans clavier (tâche planifiée, tube fermé) : rien n'est modifié."""
    def ferme(_):
        raise EOFError
    assert main(["--dossier", str(tmp_path), "--hardware", "rechercher", "--mode", "oc"], entree=ferme) == 1
    assert "rien n'a été modifié" in capsys.readouterr().out and not (tmp_path / "materiel").exists()


# ---------------------------------------------------------------- refus expliqués
def test_deux_cartes_refusees_partout(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "verifier_choix_carte", lambda a, c: "choisissez une carte")
    for commande in ("diagnostic", "rechercher"):
        suite = ["--mode", "oc"] if commande == "rechercher" else []
        assert main(["--dossier", str(tmp_path), commande, "--simulation", "nvidia", *suite]) == 3
        assert "choisissez une carte" in capsys.readouterr().out
    assert not (tmp_path / "essais.jsonl").exists()


def test_pas_de_surveillant_pas_de_recherche(tmp_path, monkeypatch, capsys):
    def absent(self):
        raise surveillant.SurveillantAbsent("le surveillant ne démarre pas")
    monkeypatch.setattr(surveillant.LienSurveillant, "demarrer", absent)
    assert main(["--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia", "--mode", "oc"]) == 6
    assert "ne démarre pas" in capsys.readouterr().out and not (tmp_path / "essais.jsonl").exists()


@pytest.mark.parametrize("resultat,code,phrase", [(True, 0, "relecture confirmée"), (False, 5, "ÉCHEC"),
                                                  (None, 1, "Rien à restaurer")])
def test_restaurer(tmp_path, monkeypatch, capsys, resultat, code, phrase):
    monkeypatch.setattr(surveillant, "restaurer", lambda d, motif: resultat)
    assert main(["--dossier", str(tmp_path), "restaurer"]) == code and phrase in capsys.readouterr().out


def test_restaurer_pour_de_bon(tmp_path, capsys):
    en_pause(tmp_path)
    carte = carte_pour(tmp_path, None, None)
    carte.reglage["decalage_gpu_mhz"] = 60  # un réglage resté là
    carte.sauvegarder()
    assert main(["--dossier", str(tmp_path), "restaurer"]) == 0
    assert carte_pour(tmp_path, None, None).reglage == carte.origine


def test_tache_de_demarrage_simulee(tmp_path):
    """Rien d'appliqué : rien n'est remis."""
    en_pause(tmp_path)
    main(["--dossier", str(tmp_path), "demarrage"])
    carte = carte_pour(tmp_path, None, None)
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- vraie carte (imitée), lecture seule
def test_diagnostic_de_la_carte_en_texte(tmp_path, capsys, monkeypatch):
    from gpu_tuner.materiel import lecture_pc
    from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
    from gpu_tuner.systeme import windows

    carte = creer_scenario("nvidia-rtx50", 2)
    vrai = lecture_pc.diagnostic_gpu_tuner
    monkeypatch.setattr(lecture_pc, "diagnostic_gpu_tuner", lambda: vrai(NvmlSimule([carte])))

    def sans_nvapi():
        raise OSError("pas de NVAPI")
    monkeypatch.setattr(lecture_pc, "lire_tension_nvapi", sans_nvapi)
    monkeypatch.setattr(windows, "diagnostic_systeme", lambda: {"administrateur": True, "secteur": "oui"})
    assert main(["--dossier", str(tmp_path), "--hardware", "diagnostic"]) == 0
    sortie = capsys.readouterr().out.replace("\u00a0", " ")
    for morceau in ("RÉELLE, lecture seule", "RTX 50", "R555+ (ClockOffsets)", "decalage_vram_mhz: oui",
                    "OSError: pas de NVAPI", "administrateur = True ; secteur = oui", "Rien n'a été modifié"):
        assert morceau in sortie, morceau
    assert not carte.appels_ecriture


# ---------------------------------------------------------------- désinstallation
@pytest.mark.parametrize("resultat,phrase", [(True, "Réglages d'origine remis"), (False, "ÉCHEC"), (None, "")])
def test_desinstallation_dit_ce_qui_s_est_passe(tmp_path, monkeypatch, capsys, resultat, phrase):
    from gpu_tuner.systeme import reprise_auto, tache_demarrage

    taches = []
    for module in (reprise_auto, tache_demarrage):
        monkeypatch.setattr(module, "supprimer_tache", lambda *a, m=module: taches.append(m.__name__))
    monkeypatch.setattr(surveillant, "restaurer", lambda d, motif: resultat)
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "installes.json").write_text(json.dumps(["furmark"]), encoding="utf-8")
    for n, abime in enumerate(("[", "3", "[" * 100_000)):
        (tmp_path / str(n)).mkdir()
        (tmp_path / str(n) / "installes.json").write_text(abime, encoding="utf-8")
    assert main(["--dossier", str(tmp_path), "desinstallation"]) == (5 if resultat is False else 0)
    sortie = capsys.readouterr().out
    assert phrase in sortie and "furmark" in sortie and len(taches) == 2


@pytest.mark.parametrize("vraie,simulee,code,phrase", [
    (False, None, 5, "ÉCHEC"), (False, True, 5, "ÉCHEC"), (True, None, 0, "remis."), (None, True, 0, "remis."),
    (None, None, 0, "")])
def test_desinstallation_la_vraie_carte_compte(tmp_path, monkeypatch, capsys, vraie, simulee, code, phrase):
    from gpu_tuner.systeme import reprise_auto, tache_demarrage

    for module in (reprise_auto, tache_demarrage):
        monkeypatch.setattr(module, "supprimer_tache", lambda *a: None)
    monkeypatch.setattr(surveillant, "restaurer", lambda d, motif: vraie if d.name == "materiel" else simulee)
    (tmp_path / "materiel").mkdir()
    (tmp_path / "materiel" / "profil.json").write_text("{}", encoding="utf-8")
    assert main(["--dossier", str(tmp_path), "desinstallation"]) == code
    sortie = capsys.readouterr().out
    assert (phrase in sortie) and ("remis." in sortie or "ÉCHEC" in sortie) == bool(phrase)
    assert not (tmp_path / "materiel" / "profil.json").exists()


@pytest.mark.parametrize("fini", [True, False])
def test_restaurer_ne_change_pas_l_etat_de_la_recherche(tmp_path, monkeypatch, capsys, fini):
    """Avant : une recherche finie (ou en pause) devenait « interrompue » dans la fenêtre, et le réglage appliqué
    n'était plus remis au démarrage de Windows."""
    from gpu_tuner import resultats

    if fini:
        carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
        assert rechercher_en_simulation(carte, tmp_path, OC)[0].statut == "valide"
        carte.sauvegarder()
    else:
        en_pause(tmp_path)
    avant = lire_journal(tmp_path / "essais.jsonl")
    assert main(["--dossier", str(tmp_path), "restaurer"]) == 0 and "confirmée" in capsys.readouterr().out
    apres = lire_journal(tmp_path / "essais.jsonl")
    assert len(apres.entrees) == len(avant.entrees) + 1
    assert apres.etat_derniere_session() == avant.etat_derniere_session() == ("terminee" if fini else "pause")
    p = resultats.recherche_en_pause(tmp_path)
    assert p is None if fini else not p.interrompue
