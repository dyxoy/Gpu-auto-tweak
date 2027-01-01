"""Recherche sur la « vraie » carte (B6) : tout le chemin réel, avec des imitations.

Le vrai pilote du logiciel (`PiloteNvml`) tourne sur l'imitation de NVML d'une carte simulée ; les vrais
adaptateurs d'outils lancent de faux processus (sorties réelles du PC) ; Windows est imité. Aucune vraie carte
n'est touchée. Sur le PC : à tester sur le PC (partie 6 de TESTS_PC.md).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gpu_tuner.horloge import Horloge
from gpu_tuner.interface import cli
from gpu_tuner.interface import materiel as reel
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.systeme import navigateurs, options
from gpu_tuner.systeme.base import EtatPoste, Systeme
from tests.test_essai_outils import Outils


class Windows(Systeme):
    def __init__(self, poste: EtatPoste | None = None) -> None:
        self.poste = poste or EtatPoste()
        self.veille: list[bool] = []

    def etat(self):
        return self.poste

    def evenements_depuis(self, t):
        return []

    def activite_utilisateur_depuis(self, t):
        return False

    def autre_processus_gpu_depuis(self, t):
        return False

    def empecher_veille(self, actif):
        self.veille.append(actif)


class HorlogeOutils(Horloge):
    """Le temps des faux outils (virtuel) ; le moteur ne l'avance pas lui-même : comme le temps réel."""

    def __init__(self, outils: Outils) -> None:
        self.outils = outils

    def maintenant(self) -> float:
        return self.outils.horloge.t

    def avancer(self, secondes: float) -> None:
        pass


def preparer(tmp_path, cartes=1, poste=None):
    liste = [creer_scenario("nvidia-rtx50", 1 + i) for i in range(cartes)]
    carte = liste[0]
    carte.charge = "legere"  # les faux outils font travailler la carte (pleine fréquence, non bridée)
    outils = Outils(tmp_path / "outils", PiloteNom(carte).nom, carte=carte)
    m = reel.Materiel(nvml=NvmlSimule(liste), systeme=Windows(poste), lanceur=outils.lanceur,
                      temps=outils.horloge.temps(), commande=outils.commande, horloge=HorlogeOutils(outils),
                      tension=lambda n: None, taches=lambda arguments: 0, ouvrir_fichier=lambda chemin: None)
    return carte, outils, m


class PiloteNom:
    def __init__(self, carte):
        from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
        self.nom = PiloteNvml(NvmlSimule([carte]), 0).identifier().nom


def arguments(outils: Outils, *extra: str) -> list[str]:
    return ["--hardware", "rechercher", "--mode", "oc", "--duree", "rapide", "--sans-surveillant",
            "--furmark", str(outils.furmark), "--blender", str(outils.blender), "--memtest", str(outils.memtest),
            *extra]


def lancer(tmp_path, m, argv, phrase=cli.PHRASE_CONFIRMATION):
    a = cli.analyser(argv)
    return cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: phrase, materiel=m)


def test_recherche_complete_sur_la_carte_imitee(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    code = lancer(tmp_path, m, arguments(outils))
    sortie = capsys.readouterr().out
    assert code == 0, sortie
    dossier = tmp_path / "donnees" / "materiel"  # jamais mélangé avec une simulation
    assert json.loads((dossier / sv.FICHIER_MATERIEL).read_text(encoding="utf-8")) == {"marque": "nvidia",
                                                                                         "index": 0}
    assert carte.appels_ecriture  # la carte a vraiment été réglée, par la garde
    assert carte.reglage == carte.origine  # et remise à l'origine à la fin
    assert (dossier / "rapport.html").exists() and (dossier / "essais.jsonl").exists()
    assert not lire_journal(dossier / "essais.jsonl").recherche_en_cours()
    assert m.systeme.veille == [True, False]  # veille empêchée puis rendue
    assert m.nvml._ouvertures == 0  # la bibliothèque les compte : chacune est rendue
    assert "VRAIE carte" in sortie and "Préparation de Blender" in sortie
    copie = (dossier / reel.FICHIER_SORTIE).read_text(encoding="utf-8")  # à renvoyer (partie 6)
    assert "essai   1" in copie and "Résultat : valide" in copie
    assert "Avant / après" in copie and "Score (moyenne)" in copie  # les gains, dans le texte à renvoyer
    executables = {Path(x["arguments"][0]).name for x in outils.lanceur.lancements}
    assert executables == {"furmark.exe", "benchmark-launcher-cli.exe", "memtest_vulkan-v0.5.0.exe"}


@pytest.mark.parametrize("coche", [True, False])
def test_navigateur_permis_relu_avant_la_recherche(tmp_path, coche):
    _, outils, m = preparer(tmp_path)
    options.garder(tmp_path / "donnees" / "materiel", **{navigateurs.CLE: coche})
    m.systeme.navigateurs_permis = not coche
    lancer(tmp_path, m, arguments(outils))
    assert m.systeme.navigateurs_permis is coche


def test_sans_la_phrase_rien_n_est_fait(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    assert lancer(tmp_path, m, arguments(outils), phrase="oui") == 1
    assert carte.appels_ecriture == [] and outils.lanceur.lancements == []
    assert not (tmp_path / "donnees" / "materiel").exists()


def test_plusieurs_cartes_sans_choix_refuse(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path, cartes=2)
    assert lancer(tmp_path, m, arguments(outils)) == 3
    assert "Plusieurs cartes" in capsys.readouterr().out and carte.appels_ecriture == []
    assert m.nvml._ouvertures == 0


def test_poste_non_admin_refuse_sans_ecrire(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path, poste=EtatPoste(administrateur=False))
    lancer(tmp_path, m, arguments(outils))
    assert "administrateur" in capsys.readouterr().out
    assert carte.appels_ecriture == []


def test_restaurer_sans_phrase(tmp_path, monkeypatch, capsys):
    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    (dossier / "origine.json").write_text(json.dumps(dict(carte.origine)), encoding="utf-8")
    sv.ecrire_materiel(dossier, "nvidia", 0)
    carte.reglage.update(decalage_gpu_mhz=60)
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule([carte]))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    a = cli.analyser(["--hardware", "restaurer"])
    assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "") == 0
    assert carte.reglage["decalage_gpu_mhz"] == 0


def test_commande_non_prevue_sur_la_vraie_carte(tmp_path, capsys):
    a = cli.analyser(["--hardware", "rapport"])
    assert cli.mode_materiel(a, tmp_path, entree=lambda _: cli.PHRASE_CONFIRMATION) == 2
