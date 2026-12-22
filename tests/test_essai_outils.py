"""Partie 5 de TESTS_PC.md en un clic : les vrais outils pilotés par gpu-tuner, sur une RTX 50 SIMULÉE.

Le vrai pilote NVIDIA du logiciel tourne sur l'imitation de NVML (lecture seule) ; les outils sont de faux
processus en temps virtuel (tests/test_outils_reels.py). Le passage sur le vrai PC reste à tester sur le PC.
"""

from __future__ import annotations

from pathlib import Path

from gpu_tuner.interface import cli
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.outils import essai_outils as eo
from gpu_tuner.outils.reels import CheminsOutils
from tests.test_outils_reels import (
    LIGNES_MEMTEST,
    FauxLanceur,
    Horloge,
    fabrique_blender,
    fabrique_furmark,
    fabrique_memtest,
    lire,
)


def rtx50():
    carte = creer_scenario("nvidia-rtx50", 1)
    return carte, PiloteNvml(NvmlSimule([carte]), 0)


def exe(tmp_path: Path, chemin: str) -> Path:
    f = tmp_path / chemin
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b"")
    return f


class Outils:
    """Faux PC : un faux processus par outil, choisi d'après l'exécutable lancé."""

    def __init__(self, tmp_path: Path, nom_carte: str, blender_json: str | None = None, carte=None,
                 bon_numero: str = "1") -> None:
        self.horloge = Horloge()
        self.furmark = exe(tmp_path, "FurMark2_x64/furmark.exe")
        self.blender = exe(tmp_path, "blender-cli/benchmark-launcher-cli.exe")
        self.memtest = exe(tmp_path, "memtest_vulkan/memtest_vulkan-v0.5.0.exe")
        fabriques = {
            self.furmark: fabrique_furmark(60, carte=nom_carte),
            self.blender: fabrique_blender(lire("blender_benchmark.json").replace("NVIDIA GeForce RTX 5070", nom_carte)
                                           if blender_json is None else blender_json),
            self.memtest: self._vram(LIGNES_MEMTEST[:10], carte, bon_numero),
        }
        self.nom_carte = nom_carte
        self.lanceur = FauxLanceur(self.horloge, lambda a, s, e: fabriques[Path(a[0])](a, s, e))
        self.commandes: list[list[str]] = []

    @staticmethod
    def _vram(lignes, carte, bon_numero):
        """Le contrôle de VRAM ne fait travailler la carte simulée qu'avec le bon numéro de carte."""
        base = fabrique_memtest(lignes)

        def fabrique(arguments, sortie, erreurs):
            actions, fin, code = base(arguments, sortie, erreurs)
            if carte is not None and arguments[1] == bon_numero:
                actions = [(1.0, lambda: setattr(carte, "charge", "vram")), *actions]
            return actions, fin, code
        return fabrique

    def commande(self, arguments, dossier, delai):
        self.commandes.append(arguments[1:])
        if arguments[1:3] == ["blender", "list"]:
            return 0, lire("blender_liste.txt")
        if arguments[1] == "devices":
            return 0, f"CUDA {self.nom_carte}\nOPTIX {self.nom_carte}\n"
        return 0, ""

    def chemins(self) -> CheminsOutils:
        return CheminsOutils(furmark=self.furmark, blender=self.blender, memtest=self.memtest)


def lancer(tmp_path, outils: Outils, pilote) -> tuple[bool, str]:
    ok = eo.essai(pilote, outils.chemins(), tmp_path / "resultats", lanceur=outils.lanceur,
                  temps=outils.horloge.temps(), commande=outils.commande, afficher=lambda ligne: None)
    return ok, (tmp_path / "resultats" / eo.FICHIER_RESULTATS).read_text(encoding="utf-8")


def test_partie5_complete_sans_rien_ecrire(tmp_path):
    carte, pilote = rtx50()
    outils = Outils(tmp_path, pilote.identifier().nom, carte=carte)
    ok, texte = lancer(tmp_path, outils, pilote)
    assert ok, texte
    assert "Numéro de carte : 1 (essayés : 1 ;" in texte
    assert carte.appels_ecriture == []  # la carte est seulement lue
    assert "Réglages de la carte à la fin : inchangés" in texte
    # Blender préparé comme à la partie 3 : version la plus récente, téléchargements, appareil.
    assert outils.commandes == [["blender", "list"], ["blender", "download", "5.3.0"],
                                ["scenes", "download", "--blender-version", "5.3.0", "classroom"],
                                ["devices", "-b", "5.3.0"]]
    assert "Type d'appareil choisi : OPTIX" in texte
    # 3 charges FurMark (lourde, légère, créneaux de 3 lancements), 2 scores Blender, 1 memtest.
    executables = [Path(lancement["arguments"][0]).name for lancement in outils.lanceur.lancements]
    assert executables.count("furmark.exe") == 5 and executables.count("benchmark-launcher-cli.exe") == 2
    assert executables.count("memtest_vulkan-v0.5.0.exe") == 1
    assert all(p.code is not None for p in outils.lanceur.processus)  # tous fermés
    assert texte.count("Résultat : fin normale") == 6
    assert "score 1833.09" in texte and "424 images/s" in texte and "0 erreur(s) de VRAM" in texte
    assert texte.count("Journal de FurMark écrit pendant le test : oui") == 3
    assert "écart maximal 0.50 s (au plus 1 s)" in texte
    assert "Résumé : 6 essai(s), tous normaux" in texte


def test_partie5_outils_absents(tmp_path):
    _, pilote = rtx50()
    chemins = CheminsOutils(furmark=tmp_path / "absent.exe")
    ok = eo.essai(pilote, chemins, tmp_path, afficher=lambda ligne: None)
    texte = (tmp_path / eo.FICHIER_RESULTATS).read_text(encoding="utf-8")
    assert not ok and "Absent : FurMark 2" in texte and "Résumé : 0 essai(s)" in texte


def test_partie5_outil_inutilisable_signale_et_suite(tmp_path):
    carte, pilote = rtx50()
    outils = Outils(tmp_path, pilote.identifier().nom, carte=carte, blender_json=lire("blender_benchmark.json").replace(
        "NVIDIA GeForce RTX 5070", "AMD Radeon(TM) Graphics"))
    ok, texte = lancer(tmp_path, outils, pilote)
    assert not ok
    assert texte.count("outil inutilisable : Blender a fait travailler une autre carte (AMD Radeon(TM) Graphics)") == 2
    assert "0 erreur(s) de VRAM" in texte  # la suite a continué
    assert carte.appels_ecriture == []


def test_partie5_carte_reglee_au_numero_2(tmp_path):
    """PC où le numéro 1 de l'outil de VRAM est une autre carte : il trouve le 2 tout seul."""
    carte, pilote = rtx50()
    outils = Outils(tmp_path, pilote.identifier().nom, carte=carte, bon_numero="2")
    ok, texte = lancer(tmp_path, outils, pilote)
    assert ok, texte
    assert "Numéro de carte : 2 (essayés : 1, 2 ;" in texte and "0 erreur(s) de VRAM" in texte
    assert "  | " in texte  # début du journal recopié dans le rapport


def test_partie5_arret_au_dela_de_85_degres(tmp_path):
    _, pilote = rtx50()
    outils = Outils(tmp_path, pilote.identifier().nom)
    capteurs = pilote.capteurs

    def chaud(t):
        e = capteurs(t)
        e.temp_gpu = 90.0
        return e
    pilote.capteurs = chaud
    ok, texte = lancer(tmp_path, outils, pilote)
    assert not ok and texte.count("arrêté par sécurité : 90 °C > 85 °C") == 6
    assert all(p.code is not None for p in outils.lanceur.processus)  # outils fermés


def test_commande_sans_confirme_ne_lance_rien(tmp_path, capsys):
    a = cli.analyser(["essai-outils", "--sortie", str(tmp_path)])
    assert cli.cmd_essai_outils(a, nvml=object()) == 2  # NVML jamais ouvert
    assert "Rien n'a été lancé" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
