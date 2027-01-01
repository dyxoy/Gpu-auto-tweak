"""Reprise automatique après un plantage du PC (tâche planifiée Windows), avec une imitation de schtasks.

La mort du processus est imitée par `RedemarrageSimule` (BaseException) : la tâche et l'accord restent alors
en place, comme après un vrai plantage. Sur le PC : à tester sur le PC (partie 6 de TESTS_PC.md).
"""

from __future__ import annotations

import json

import pytest

from gpu_tuner.interface import cli
from gpu_tuner.interface import materiel as reel
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation.carte import RedemarrageSimule
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.systeme import reprise_auto as ra
from tests.test_essai_outils import Outils
from tests.test_recherche_reelle import HorlogeOutils, PiloteNom, Windows, arguments, lancer, preparer


class Schtasks:
    """Imitation de schtasks : garde la tâche créée (ou non)."""

    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.appels: list[list[str]] = []
        self.tache: str | None = None

    def __call__(self, arguments: list[str]) -> int:
        self.appels.append(arguments)
        if self.code == 0:
            if arguments[1] == "/Create":
                self.tache = arguments[arguments.index("/TR") + 1]
            elif arguments[1] == "/Delete":
                self.tache = None
        return self.code


def redemarrer(tmp_path, carte, taches):
    """Après le redémarrage : réglages NVIDIA effacés, nouveaux processus, nouvelle horloge ; même carte."""
    carte.reglage.update(carte.origine)
    carte.charge = "legere"
    outils = Outils(tmp_path / "outils", PiloteNom(carte).nom, carte=carte)
    m = reel.Materiel(nvml=NvmlSimule([carte]), systeme=Windows(), lanceur=outils.lanceur,
                      temps=outils.horloge.temps(), commande=outils.commande, horloge=HorlogeOutils(outils),
                      tension=lambda n: None, taches=taches, ouvrir_fichier=lambda chemin: None)
    return outils, m


class WindowsQuiPlante(Windows):
    """Le PC « meurt » au n-ième relevé d'activité (pendant une charge, essai ouvert)."""

    def __init__(self, apres: int) -> None:
        super().__init__()
        self.apres = apres
        self.appels = 0

    def activite_utilisateur_depuis(self, t):
        self.appels += 1
        if self.appels == self.apres:
            raise RedemarrageSimule()
        return False


def test_commande_de_la_tache(tmp_path):
    s = Schtasks()
    assert ra.creer_tache(tmp_path / "donnees", s) == ""
    args = s.appels[0]
    assert args[:2] == ["schtasks", "/Create"] and args[args.index("/TN") + 1] == ra.NOM_TACHE
    assert args[args.index("/SC") + 1] == "ONLOGON" and args[args.index("/RL") + 1] == "HIGHEST"
    assert args[args.index("/DELAY") + 1] == "0001:00" and args[-1] == "/F"
    tr = args[args.index("/TR") + 1]
    assert tr.endswith("--hardware reprendre --automatique") and str(tmp_path / "donnees") in tr
    ra.supprimer_tache(s)
    assert s.appels[-1] == ["schtasks", "/Delete", "/TN", ra.NOM_TACHE, "/F"]


def test_commande_trop_longue_refusee(tmp_path):
    s = Schtasks()
    raison = ra.creer_tache(tmp_path / ("x" * 300), s)
    assert "trop longue" in raison and s.appels == []


def test_recherche_normale_cree_puis_retire_la_tache(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.taches = s = Schtasks()
    assert lancer(tmp_path, m, arguments(outils)) == 0
    assert [x[1] for x in s.appels] == ["/Create", "/Delete"] and s.tache is None
    assert not (tmp_path / "donnees" / "materiel" / ra.FICHIER).exists()
    assert "reprendra seul" in capsys.readouterr().out


def test_tache_impossible_la_recherche_continue(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.taches = Schtasks(code=1)
    assert lancer(tmp_path, m, arguments(outils)) == 0
    assert "Reprise automatique après un plantage indisponible" in capsys.readouterr().out


def test_plantage_puis_reprise_automatique_sans_phrase(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.systeme = WindowsQuiPlante(apres=12)
    m.taches = s = Schtasks()
    copie = tmp_path / "resultats" / "resultats_partie6.txt"
    with pytest.raises(RedemarrageSimule):
        lancer(tmp_path, m, arguments(outils, "--copie", str(copie)))
    dossier = tmp_path / "donnees" / "materiel"
    assert s.tache is not None  # le processus est mort : la tâche reste
    accord = json.loads((dossier / ra.FICHIER).read_text(encoding="utf-8"))
    assert accord["reprises"] == 0 and accord["copie"] == str(copie)
    assert accord["chemins"]["furmark"] == str(outils.furmark)
    assert lire_journal(dossier / "essais.jsonl").etat_derniere_session() == "interrompue"

    # Redémarrage : les réglages NVIDIA reviennent à l'origine ; la tâche lance la commande, sans phrase ni outils.
    outils, m = redemarrer(tmp_path, carte, s)
    ouverts = []
    m.ouvrir_fichier = ouverts.append
    a = cli.analyser(["--hardware", "reprendre", "--automatique", "--sans-surveillant"])

    def pas_de_phrase(_):
        raise AssertionError("aucune phrase ne doit être demandée")

    capsys.readouterr()
    code = cli.mode_materiel(a, tmp_path / "donnees", entree=pas_de_phrase, materiel=m)
    sortie = capsys.readouterr().out
    assert code == 0, sortie
    assert "Reprise automatique n° 1" in sortie and "Résultat : valide" in sortie
    assert carte.reglage == carte.origine
    assert not lire_journal(dossier / "essais.jsonl").recherche_en_cours()
    assert s.tache is None and not (dossier / ra.FICHIER).exists()  # fini : plus de relance
    assert ouverts == [copie] and "Résultat : valide" in copie.read_text(encoding="utf-8")
    assert "essai   1" in copie.read_text(encoding="utf-8")  # toute la recherche, avant et après le plantage


def test_sans_accord_rien_n_est_fait(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.taches = s = Schtasks()
    a = cli.analyser(["--hardware", "reprendre", "--automatique"])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "", materiel=m) == 1
    assert "rien n'est fait" in capsys.readouterr().out
    assert carte.appels_ecriture == [] and s.appels[-1][1] == "/Delete"


def _journal(dossier, *types):
    dossier.mkdir(parents=True, exist_ok=True)
    lignes = [json.dumps({"n": i + 1, "horodatage": "2026-12-20T00:00:00", "type": t}) for i, t in enumerate(types)]
    (dossier / "essais.jsonl").write_text("\n".join(lignes) + "\n", encoding="utf-8")


def test_une_pause_n_est_jamais_reprise_automatiquement(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.taches = Schtasks()
    dossier = tmp_path / "donnees" / "materiel"
    _journal(dossier, "debut_session", "pause")
    ra.noter_accord(dossier, {}, None)
    a = cli.analyser(["--hardware", "reprendre", "--automatique"])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "", materiel=m) == 1
    assert "pause" in capsys.readouterr().out
    assert carte.appels_ecriture == [] and not (dossier / ra.FICHIER).exists()


def test_au_dela_de_cinq_plantages_on_arrete(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.taches = s = Schtasks()
    dossier = tmp_path / "donnees" / "materiel"
    _journal(dossier, "debut_session", "essai_prevu")
    ra.noter_accord(dossier, {}, None)
    accord = ra.lire_accord(dossier)
    accord["reprises"] = ra.REPRISES_MAX
    (dossier / ra.FICHIER).write_text(json.dumps(accord), encoding="utf-8")
    a = cli.analyser(["--hardware", "reprendre", "--automatique"])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "", materiel=m) == 4
    assert "plus de reprise automatique" in capsys.readouterr().out
    assert carte.appels_ecriture == [] and s.appels[-1][1] == "/Delete"
    assert not (dossier / ra.FICHIER).exists()


def test_reprise_manuelle_avec_phrase_remet_le_compteur(tmp_path):
    carte, outils, m = preparer(tmp_path)
    m.systeme = WindowsQuiPlante(apres=12)
    m.taches = Schtasks()
    with pytest.raises(RedemarrageSimule):
        lancer(tmp_path, m, arguments(outils))
    dossier = tmp_path / "donnees" / "materiel"
    accord = ra.lire_accord(dossier)
    ra.compter_reprise(dossier, accord)
    assert ra.lire_accord(dossier)["reprises"] == 1
    outils, m = redemarrer(tmp_path, carte, Schtasks())
    m.systeme = WindowsQuiPlante(apres=3)  # replante pendant la reprise manuelle
    with pytest.raises(RedemarrageSimule):
        lancer(tmp_path, m, ["--hardware", "reprendre", "--oui", "--sans-surveillant", "--furmark",
                             str(outils.furmark), "--blender", str(outils.blender), "--memtest", str(outils.memtest)])
    assert ra.lire_accord(dossier)["reprises"] == 0  # la phrase retapée vaut un nouvel accord
