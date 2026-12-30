"""Adaptateurs des vrais outils (étape B3) : faux processus et temps virtuel, vraies sorties du PC.

Aucun vrai outil n'est lancé : le lanceur est remplacé par de faux processus qui écrivent, au fil du temps
virtuel, les lignes relevées sur le PC (tests/fixtures/pc_rtx5070).
"""

from __future__ import annotations

import ctypes
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from gpu_tuner.config import Options
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode, TypeCharge, Verdict
from gpu_tuner.outils.base import Contexte, Fin, OutilInutilisable, Tic
from gpu_tuner.outils.processus import LIMITES, Groupe, Temps, fermer
from gpu_tuner.outils.reels import (
    ChargeFurmark,
    CheminsOutils,
    ControleVram,
    ScoreBlender,
    analyser_presentmon,
    arguments_presentmon,
    banc_reel,
    score_blender,
    type_appareil,
    version_la_plus_recente,
)
from gpu_tuner.resultats import texte_fin
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import a_un_cran_pres

RACINE = Path(__file__).resolve().parent.parent
SORTIES = RACINE / "tests" / "fixtures" / "pc_rtx5070"
CONTEXTE = Contexte(pas_echantillon_s=1.0)  # comme avec un vrai outil
T = TypeCharge
RTX = "NVIDIA GeForce RTX 5070"


def lire(nom: str) -> str:
    return (SORTIES / nom).read_text(encoding="utf-8")


# ---------------------------------------------------------------- faux processus, temps virtuel
class Horloge:
    def __init__(self) -> None:
        self.t = 0.0
        self.processus: list[FauxProcessus] = []

    def maintenant(self) -> float:
        return self.t

    def dormir(self, d: float) -> None:
        self.t += d
        for p in self.processus:
            p.avancer(self.t)

    def temps(self) -> Temps:
        return Temps(self.maintenant, self.dormir)


class FauxProcessus:
    """Exécute ses actions (écriture de fichiers…) aux instants voulus, puis se termine avec `code`."""

    def __init__(self, horloge: Horloge, actions: list[tuple[float, Callable[[], None]]], fin: float | None,
                 code: int = 0) -> None:
        self.t0 = horloge.t
        self.actions = sorted(actions, key=lambda a: a[0])
        self.fin = fin
        self.code_final = code
        self.code: int | None = None
        self.arrete = False
        horloge.processus.append(self)
        self.avancer(horloge.t)

    def avancer(self, t: float) -> None:
        if self.code is not None:
            return
        while self.actions and self.t0 + self.actions[0][0] <= t:
            self.actions.pop(0)[1]()
        if self.fin is not None and t >= self.t0 + self.fin:
            self.code = self.code_final

    def poll(self) -> int | None:
        return self.code

    def terminate(self) -> None:
        if self.code is None:
            self.arrete = True
            self.code = 1  # Windows : TerminateProcess donne le code 1

    def kill(self) -> None:
        self.terminate()

    def wait(self, timeout: float | None = None) -> int:
        if self.code is None:
            raise subprocess.TimeoutExpired("faux", timeout or 0)
        return self.code


class FauxLanceur:
    """Note les lancements ; `fabrique(arguments, sortie, erreurs)` renvoie (actions, fin, code)."""

    def __init__(self, horloge: Horloge, fabrique) -> None:
        self.horloge = horloge
        self.fabrique = fabrique
        self.lancements: list[dict] = []
        self.processus: list[FauxProcessus] = []

    def __call__(self, arguments, dossier, sortie, erreurs, nouvelle_console):
        self.lancements.append({"arguments": arguments, "dossier": dossier, "console": nouvelle_console})
        for f in (sortie, erreurs):  # comme `lancer_reel` (« wb ») : fichiers vidés à chaque lancement
            if f is not None:
                f.write_bytes(b"")
        actions, fin, code = self.fabrique(arguments, sortie, erreurs)
        p = FauxProcessus(self.horloge, actions, fin, code)
        self.processus.append(p)
        return p


def ajouter(fichier: Path, texte: str) -> Callable[[], None]:
    def action() -> None:
        with fichier.open("a", encoding="utf-8") as f:
            f.write(texte)
    return action


def derouler(gen) -> tuple[list[Tic], Fin | None]:
    tics, fin = [], None
    for ev in gen:
        if isinstance(ev, Fin):
            fin = ev
            break
        tics.append(ev)
    return tics, fin


def verifier_tics(tics: list[Tic]) -> None:
    assert tics
    assert all(0 < t.dt <= CONTEXTE.pas_echantillon_s for t in tics)  # capteurs relevés au moins chaque seconde
    progression = [t.progression for t in tics]
    assert progression == sorted(progression) and all(0 <= p <= 1 for p in progression)


# ---------------------------------------------------------------- FurMark 2
ENTETE_FURMARK = lire("furmark_gpu_charge.csv").splitlines()[0]


def ligne_furmark(carte: str, t: float, fps: int, usage: int = 99) -> str:
    return f"{carte}, {int(t * 420)}, {t:.3f}, 0.002400, {fps}, 70, -1, 56, {usage}, 2, 2450, 28003, 250\n"


def fabrique_furmark(duree_s: float, *, vivant: bool = True, code: int = 0, fin: float | None = None,
                     carte_chargee: str | None = None, autres=("AMD Radeon(TM) Graphics",), carte: str = RTX):
    carte_chargee = carte_chargee or carte

    def fabrique(arguments, sortie, erreurs):
        journal = Path(arguments[arguments.index("--log-gpu-data-filename") + 1])
        max_time = int(arguments[arguments.index("--max-time") + 1])
        lignes = [ENTETE_FURMARK + "\n"]
        for s in range(max_time):
            for nom in (carte, *autres):
                lignes.append(ligne_furmark(nom, float(s), 0 if s == 0 else 423 + s % 3,
                                            usage=99 if nom == carte_chargee else 0))
        if vivant:
            actions = [(0.5, ajouter(journal, lignes[0]))] + [
                (1.0 + s, ajouter(journal, "".join(lignes[1 + s * (1 + len(autres)):1 + (s + 1) * (1 + len(autres))])))
                for s in range(max_time)]
        else:
            actions = [(max_time + 1.0, ajouter(journal, "".join(lignes)))]
        return actions, fin if fin is not None else max_time + 1.5, code
    return fabrique


def furmark(tmp_path, fabrique, carte=RTX):
    h = Horloge()
    exe = tmp_path / "FurMark2_x64" / "furmark.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    lanceur = FauxLanceur(h, fabrique)
    return ChargeFurmark(exe, tmp_path / "travail", carte, lanceur=lanceur, temps=h.temps()), lanceur, h


def test_furmark_charge_lourde(tmp_path):
    outil, lanceur, h = furmark(tmp_path, fabrique_furmark(60))
    assert outil.disponible() == (True, "")
    tics, fin = derouler(outil.executer(T.LOURDE, 60, CONTEXTE))
    verifier_tics(tics)
    (lancement,) = lanceur.lancements
    journal = tmp_path / "travail" / "furmark_lourde_1.csv"
    assert lancement["arguments"] == [str(outil.exe), "--demo", "furmark-vk", "--width", "1280", "--height", "720",
                                      "--max-time", "60", "--log-gpu-data", "--log-gpu-data-filename", str(journal)]
    assert lancement["dossier"] == outil.exe.parent and not lancement["console"]
    assert fin is not None and fin.code_sortie == 0 and not fin.plantage
    assert fin.images_par_seconde == 424  # médiane des lignes de la RTX, après le démarrage
    assert tics[-1].progression >= 0.98


def test_furmark_options_toutes_dans_la_vraie_aide(tmp_path):
    aide = set(re.findall(r"(?m)^(--[a-z][\w-]*)", lire("furmark_aide.txt")))
    outil, _, _ = furmark(tmp_path, fabrique_furmark(30))
    for charge in (T.LOURDE, T.LEGERE, T.CRENEAUX):
        options = {a for a in outil.arguments(charge, 30, tmp_path / "j.csv") if a.startswith("--")}
        assert options <= aide, options - aide


def test_furmark_charge_legere_petite_fenetre(tmp_path):
    outil, lanceur, _ = furmark(tmp_path, fabrique_furmark(20))
    _, fin = derouler(outil.executer(T.LEGERE, 20, CONTEXTE))
    arguments = lanceur.lancements[0]["arguments"]
    assert arguments[arguments.index("--width") + 1:arguments.index("--height") + 2] == ["640", "--height", "360"]
    # Partie 5 : sans limite d'images, même en petite fenêtre, la RTX 5070 restait à 250 W (sa limite).
    assert arguments[-2:] == ["--vsync", "1"]
    assert fin is not None and fin.code_sortie == 0
    for charge in (T.LOURDE, T.CRENEAUX):  # les charges lourdes restent sans limite
        assert "--vsync" not in outil.arguments(charge, 20, tmp_path / "j.csv")


def test_furmark_journal_ecrit_seulement_a_la_fin(tmp_path):
    # Si FurMark n'écrit son journal qu'en fermant (à voir sur le PC), l'avancement suit le temps écoulé.
    outil, _, _ = furmark(tmp_path, fabrique_furmark(30, vivant=False))
    tics, fin = derouler(outil.executer(T.LOURDE, 30, CONTEXTE))
    verifier_tics(tics)
    assert tics[len(tics) // 2].progression > 0.3
    assert fin is not None and fin.images_par_seconde == 424


def test_furmark_fige_n_avance_plus(tmp_path):
    # Journal vivant puis plus rien, processus toujours là : l'avancement s'arrête (le moteur le déclare bloqué).
    def fabrique(arguments, sortie, erreurs):
        journal = Path(arguments[arguments.index("--log-gpu-data-filename") + 1])
        actions = [(0.5, ajouter(journal, ENTETE_FURMARK + "\n"))]
        actions += [(1.0 + s, ajouter(journal, ligne_furmark(RTX, float(s), 423))) for s in range(10)]
        return actions, None, 0
    outil, lanceur, _ = furmark(tmp_path, fabrique)
    gen = outil.executer(T.LOURDE, 60, CONTEXTE)
    tics = [next(gen) for _ in range(120)]  # 60 s
    assert tics[-1].progression == tics[30].progression < 0.2
    gen.close()  # le moteur arrête le test : FurMark est fermé
    assert lanceur.processus[0].arrete


def test_furmark_code_d_erreur(tmp_path):
    outil, _, _ = furmark(tmp_path, fabrique_furmark(60, code=-1073741819, fin=12.0))
    _, fin = derouler(outil.executer(T.LOURDE, 60, CONTEXTE))
    assert fin is not None and fin.code_sortie == -1073741819


def test_furmark_ferme_trop_tot_sans_erreur_pas_de_fin(tmp_path):
    outil, _, _ = furmark(tmp_path, fabrique_furmark(60, fin=20.0))
    tics, fin = derouler(outil.executer(T.LOURDE, 60, CONTEXTE))
    assert tics and fin is None  # le moteur le compte « arrêté sans résultat »


def test_furmark_sur_une_autre_carte_inutilisable(tmp_path):
    outil, _, _ = furmark(tmp_path, fabrique_furmark(30, carte_chargee="AMD Radeon(TM) Graphics"))
    with pytest.raises(OutilInutilisable, match="autre carte"):
        derouler(outil.executer(T.LOURDE, 30, CONTEXTE))


def test_furmark_creneaux(tmp_path):
    outil, lanceur, h = furmark(tmp_path, fabrique_furmark(15))
    tics, fin = derouler(outil.executer(T.CRENEAUX, 60, CONTEXTE))
    verifier_tics(tics)
    assert len(lanceur.lancements) == 3  # 15 s + 10 + 15 s + 10 + 15 s
    assert all(lancement["arguments"][lancement["arguments"].index("--max-time") + 1] == "15"
               for lancement in lanceur.lancements)
    assert fin is not None and fin.code_sortie == 0
    assert 55 <= h.t <= 70


def test_furmark_absent(tmp_path):
    outil = ChargeFurmark(tmp_path / "absent.exe", tmp_path)
    ok, pourquoi = outil.disponible()
    assert not ok and "introuvable" in pourquoi


# ---------------------------------------------------------------- Blender Benchmark
def fabrique_blender(json_texte: str = "", erreurs_texte: str = "Rendering 1/1\n", code: int = 0, duree: float = 40):
    def fabrique(arguments, sortie, erreurs):
        return [(1.0, ajouter(erreurs, erreurs_texte)), (duree - 0.5, ajouter(sortie, json_texte))], duree, code
    return fabrique


def blender(tmp_path, fabrique, carte=RTX):
    h = Horloge()
    exe = tmp_path / "blender-cli" / "benchmark-launcher-cli.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    lanceur = FauxLanceur(h, fabrique)
    return ScoreBlender(exe, "5.3.0", "OPTIX", tmp_path / "travail", carte, lanceur=lanceur, temps=h.temps()), lanceur


def test_blender_score(tmp_path):
    outil, lanceur = blender(tmp_path, fabrique_blender(lire("blender_benchmark.json")))
    tics, fin = derouler(outil.executer(T.SCORE, 0, CONTEXTE))
    verifier_tics(tics)
    assert lanceur.lancements[0]["arguments"] == [str(outil.exe), "benchmark", "classroom", "-b", "5.3.0",
                                                  "--device-type", "OPTIX", "--json"]
    assert "--submit" not in lanceur.lancements[0]["arguments"]
    assert fin is not None and round(fin.score, 2) == 1833.09 and fin.code_sortie == 0


def test_blender_lanceur_perime(tmp_path):
    outil, _ = blender(tmp_path, fabrique_blender("", lire("blender_lanceur_perime.txt"), code=1, duree=3))
    with pytest.raises(OutilInutilisable, match="mise à jour de Gpu-auto-tweak"):
        derouler(outil.executer(T.SCORE, 0, CONTEXTE))


def test_blender_plantage_pendant_le_rendu(tmp_path):
    outil, _ = blender(tmp_path, fabrique_blender("", "CUDA error: an illegal memory access\n", code=3221225477, duree=20))
    _, fin = derouler(outil.executer(T.SCORE, 0, CONTEXTE))
    assert fin is not None and fin.code_sortie == 3221225477 and "illegal memory" in fin.message


def test_blender_sans_score_lisible(tmp_path):
    outil, _ = blender(tmp_path, fabrique_blender("pas du json"))
    _, fin = derouler(outil.executer(T.SCORE, 0, CONTEXTE))
    assert fin is not None and fin.code_sortie == 0 and fin.score is None  # « non concluant » pour le moteur


def test_blender_sur_une_autre_carte_inutilisable(tmp_path):
    outil, _ = blender(tmp_path, fabrique_blender(lire("blender_benchmark.json")), carte="NVIDIA GeForce RTX 4090")
    with pytest.raises(OutilInutilisable, match="autre carte .* que celle à régler"):
        derouler(outil.executer(T.SCORE, 0, CONTEXTE))


def test_blender_choix_version_et_appareil():
    assert version_la_plus_recente(lire("blender_liste.txt")) == "5.3.0"
    assert version_la_plus_recente("") is None
    assert type_appareil("CUDA  NVIDIA GeForce RTX 5070\nOPTIX  NVIDIA GeForce RTX 5070") == "OPTIX"
    assert type_appareil("CUDA  NVIDIA GeForce GTX 1660") == "CUDA"
    assert type_appareil("CPU") is None
    score, cartes = score_blender(lire("blender_benchmark.json"))
    assert cartes == [RTX]


# ---------------------------------------------------------------- memtest_vulkan
LIGNES_MEMTEST = [ligne + "\n" for ligne in lire("memtest_vulkan_fin.txt").splitlines()]


def memtest(tmp_path, fabrique):
    h = Horloge()
    exe = tmp_path / "memtest_vulkan" / "memtest_vulkan-v0.5.0.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    lanceur = FauxLanceur(h, fabrique)
    return ControleVram(exe, lanceur=lanceur, temps=h.temps()), lanceur, h


def fabrique_memtest(lignes: list[str], fin: float | None = None, code: int = 0):
    def fabrique(arguments, sortie, erreurs):
        journal = Path(arguments[0]).parent / "memtest_vulkan.log"
        instants = [5.0 + 30.0 * i for i in range(len(lignes))]
        return [(t, ajouter(journal, ligne)) for t, ligne in zip(instants, lignes, strict=True)], fin, code
    return fabrique


def test_memtest_sans_erreur_arrete_a_la_duree(tmp_path):
    outil, lanceur, h = memtest(tmp_path, fabrique_memtest(LIGNES_MEMTEST[:10]))
    # Ancien journal d'un passage précédent : jamais relu (on ne lit que la suite).
    (outil.exe.parent / "memtest_vulkan.log").write_text("ancien passage : Error found\n", encoding="utf-8")
    tics, fin = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    verifier_tics(tics)
    assert lanceur.lancements[0]["arguments"] == [str(outil.exe), "1"]
    assert lanceur.lancements[0]["dossier"] == outil.exe.parent and lanceur.lancements[0]["console"]
    assert fin is not None and fin.erreurs_memoire == 0 and fin.code_sortie == 0
    assert lanceur.processus[0].arrete and 90 <= h.t < 92


def test_memtest_test_standard_reussi(tmp_path):
    outil, lanceur, h = memtest(tmp_path, fabrique_memtest(LIGNES_MEMTEST))
    _, fin = derouler(outil.executer(T.VRAM, 900, CONTEXTE))
    assert fin is not None and fin.erreurs_memoire == 0
    assert 305 <= h.t < 307  # arrêté dès « Standard 5-minute test PASSed » (11e ligne, à 305 s)


def test_memtest_erreur_trouvee(tmp_path):
    lignes = LIGNES_MEMTEST[:2] + ["Error found. Mode NEXT_RE_READ, total errors 0x2 out of 0x40000000\n"]
    outil, lanceur, h = memtest(tmp_path, fabrique_memtest(lignes))
    _, fin = derouler(outil.executer(T.VRAM, 300, CONTEXTE))
    assert fin is not None and fin.erreurs_memoire == 1
    assert h.t < 70 and lanceur.processus[0].arrete


def test_memtest_sans_journal_inutilisable(tmp_path):
    outil, lanceur, _ = memtest(tmp_path, fabrique_memtest([]))
    with pytest.raises(OutilInutilisable, match="n'écrit rien"):
        derouler(outil.executer(T.VRAM, 300, CONTEXTE))
    assert lanceur.processus[0].arrete


def test_memtest_arrete_tout_seul_avec_un_code(tmp_path):
    outil, _, _ = memtest(tmp_path, fabrique_memtest(LIGNES_MEMTEST[:2], fin=40.0, code=101))
    _, fin = derouler(outil.executer(T.VRAM, 300, CONTEXTE))
    assert fin is not None and fin.code_sortie == 101


def memtest_cartes(tmp_path, bon: str | None, existants: int = 4, ecrit: bool = True):
    """Outil de VRAM sur un PC à plusieurs cartes : seul le numéro `bon` fait travailler la carte réglée ;
    au-delà de `existants`, l'outil n'écrit rien (numéro sans carte)."""
    h = Horloge()
    exe = tmp_path / "memtest_vulkan" / "memtest_vulkan-v0.5.0.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    etat = {"charge": 0.0}

    def fabrique(arguments, sortie, erreurs):
        numero = arguments[1]
        lignes = LIGNES_MEMTEST[:10] if int(numero) <= existants and ecrit else []
        actions, fin, code = fabrique_memtest(lignes)(arguments, sortie, erreurs)
        charge = 99.0 if numero == bon else 0.0
        return [(0.5, lambda: etat.update(charge=charge)), *actions], fin, code
    lanceur = FauxLanceur(h, fabrique)
    outil = ControleVram(exe, lanceur=lanceur, temps=h.temps(), charge_carte=lambda: etat["charge"])
    return outil, lanceur, h


def test_memtest_bonne_carte_au_premier_numero(tmp_path):
    outil, lanceur, h = memtest_cartes(tmp_path, "1")
    tics, fin = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    verifier_tics(tics)
    assert [lancement["arguments"][1] for lancement in lanceur.lancements] == ["1"]
    assert fin is not None and fin.erreurs_memoire == 0 and outil.verifie and outil.appareil == "1"
    assert 90 <= h.t < 92


def test_memtest_cherche_la_carte_reglee(tmp_path):
    outil, lanceur, _ = memtest_cartes(tmp_path, "3")
    tics, fin = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    verifier_tics(tics)
    assert [lancement["arguments"][1] for lancement in lanceur.lancements] == ["1", "2", "3"]
    assert all(p.arrete for p in lanceur.processus)  # les mauvais numéros sont fermés
    assert fin is not None and fin.erreurs_memoire == 0 and outil.appareil == "3"
    # Numéro gardé : le passage suivant le lance directement.
    derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    assert lanceur.lancements[-1]["arguments"][1] == "3" and len(lanceur.lancements) == 4


def test_memtest_recherche_jamais_bloquee_pour_le_moteur(tmp_path):
    """Le moteur juge « bloqué » un outil sans progrès pendant 60 s : la recherche doit avancer."""
    outil, _, _ = memtest_cartes(tmp_path, "2", existants=2)
    tics, _ = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    ecoule, dernier_progres, progression, pire = 0.0, 0.0, 0.0, 0.0
    for t in tics:
        ecoule += t.dt
        if t.progression > progression:
            progression, dernier_progres = t.progression, ecoule
        pire = max(pire, ecoule - dernier_progres)
    assert pire < 60


def test_memtest_aucun_numero_ne_fait_travailler_la_carte(tmp_path):
    outil, lanceur, _ = memtest_cartes(tmp_path, None, existants=2)
    with pytest.raises(OutilInutilisable, match=r"aucun des numéros essayés \(1, 2, 3\)"):
        derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    assert all(p.code is not None for p in lanceur.processus) and not outil.verifie


def test_memtest_erreurs_d_une_autre_carte_ignorees(tmp_path):
    """Une erreur vue avant la vérification, sur une carte qui n'est pas la carte réglée, ne compte pas."""
    outil, lanceur, _ = memtest_cartes(tmp_path, "2")
    fabrique = lanceur.fabrique

    def avec_erreur(arguments, sortie, erreurs):
        actions, fin, code = fabrique(arguments, sortie, erreurs)
        if arguments[1] == "1":
            journal = Path(arguments[0]).parent / "memtest_vulkan.log"
            actions.append((6.0, ajouter(journal, "Error found. Mode NEXT_RE_READ\n")))
        return actions, fin, code
    lanceur.fabrique = avec_erreur
    _, fin = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    assert fin is not None and fin.erreurs_memoire == 0 and outil.appareil == "2"


def test_memtest_rien_ecrit_au_premier_numero_inutilisable(tmp_path):
    outil, _, _ = memtest_cartes(tmp_path, "1", ecrit=False)
    with pytest.raises(OutilInutilisable, match="n'écrit rien"):
        derouler(outil.executer(T.VRAM, 90, CONTEXTE))


# ---------------------------------------------------------------- PresentMon
def test_presentmon_images_par_seconde():
    stats = analyser_presentmon(lire("presentmon_debut.csv"), "FurMark.exe", ignorer_s=0)
    assert stats is not None and stats.images == 3
    assert round(stats.moyenne, 1) == round(1000 / ((1.0342 + 0.4926 + 0.9182) / 3), 1)
    assert round(stats.un_pourcent_bas) == round(1000 / 1.0342)
    assert analyser_presentmon(lire("presentmon_debut.csv"), ignorer_s=10) is None  # que du chargement
    assert analyser_presentmon("", None) is None


def test_presentmon_options_deja_validees_sur_le_pc():
    tests_pc = (RACINE / "TESTS_PC.md").read_text(encoding="utf-8")
    options = [a for a in arguments_presentmon(Path("pm.exe"), "furmark.exe", Path("x.csv"), 30) if a.startswith("--")]
    assert options and all(o in tests_pc for o in options)


# ---------------------------------------------------------------- banc et moteur
def test_banc_reel_liste_les_absents(tmp_path):
    banc = banc_reel(CheminsOutils(furmark=tmp_path / "f.exe", blender=tmp_path / "b.exe", blender_version="5.3.0",
                                   blender_appareil="OPTIX", memtest=tmp_path / "m.exe"), tmp_path, RTX)
    assert [o.description.id for o in banc.outils] == ["furmark2", "blender_benchmark", "memtest_vulkan"]
    assert banc.disponibles() == [] and len(banc.manquants()) == 3
    assert set(banc.charges_impossibles()) == set(TypeCharge)


class Noyau:
    """Les fonctions « job » de kernel32, imitées (le vrai essai est dans tests/test_vrai_windows.py)."""

    def __init__(self, refus: str = "") -> None:
        self.appels: list = []
        for nom, reponse in (("CreateJobObjectW", 0x1_0000_0001), ("SetInformationJobObject", 1),
                             ("AssignProcessToJobObject", 1), ("TerminateJobObject", 1), ("CloseHandle", 1)):
            setattr(self, nom, self._fonction(nom, 0 if nom == refus else reponse))

    def _fonction(self, nom, reponse):
        def f(*a):
            self.appels.append((nom, *[getattr(x, "value", x) for x in a]))
            return reponse
        return f


class FauxProgramme:
    _handle = 0x2_0000_0002

    def __init__(self) -> None:
        self.code: int | None = None

    def poll(self):
        return self.code

    def terminate(self):
        self.code = 1

    def wait(self, timeout=None):
        return self.code


def test_outil_ferme_avec_les_programmes_qu_il_a_ouverts():
    """Le lanceur de Blender ouvre blender.exe : ne fermer que le lanceur laissait la carte travailler."""
    assert ctypes.sizeof(LIMITES) == 144 or ctypes.sizeof(ctypes.c_void_p) != 8  # taille attendue par Windows 64 bits
    for deja_fini in (False, True):
        k, p = Noyau(), FauxProgramme()
        p.groupe = Groupe(p, k)
        assert [a[0] for a in k.appels] == ["CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject"]
        assert k.appels[2][1:] == (0x1_0000_0001, 0x2_0000_0002)  # poignées de 64 bits, jamais coupées
        if deja_fini:
            p.code = 0
        assert fermer(p) == (0 if deja_fini else 1)
        assert k.appels[3:] == [("TerminateJobObject", 0x1_0000_0001, 1), ("CloseHandle", 0x1_0000_0001)]
        fermer(p)
        assert len(k.appels) == 5  # une seule fois


@pytest.mark.parametrize("refus", ["CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject"])
def test_groupe_refuse_par_windows(refus):
    k, p = Noyau(refus), FauxProgramme()
    p.groupe = Groupe(p, k)
    assert (("CloseHandle", 0x1_0000_0001) in k.appels) == (refus != "CreateJobObjectW")
    assert fermer(p) == 1 and not any(a[0] == "TerminateJobObject" for a in k.appels)


def test_moteur_outil_inutilisable_en_pause_sans_compter_d_echec(tmp_path):
    carte = creer_carte("nvidia", 2)
    appels = {"n": 0}

    def piege(session):
        outil = session.banc.pour(T.SCORE)[0]
        executer = outil.executer

        def executer_piege(charge, duree_s, contexte):
            appels["n"] += 1
            if appels["n"] > 4:  # après la référence
                raise OutilInutilisable("lanceur périmé (essai).")
            yield from executer(charge, duree_s, contexte)
        outil.executer = executer_piege

    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE), sur_session=piege)
    assert res.statut == "pause" and "inutilisable" in res.motif and "lanceur périmé" in res.motif
    assert carte.reglage == carte.origine
    assert not any(any("périmé" in m for m in e.motifs) for e in res.historique)
    assert not any(e.verdict == Verdict.INSTABLE for e in res.historique)
    texte = texte_fin(tmp_path, res)  # la raison d'abord, puis comment continuer
    assert "lanceur périmé" in texte and texte.index("lanceur périmé") < texte.index("Reprendre la recherche")

    # L'outil remis en état : la recherche repart d'où elle en était, et finit comme si de rien n'était.
    suite, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE), reprise=True,
                                        confirmer_reprise=lambda: True)
    entiere, _ = rechercher_en_simulation(creer_carte("nvidia", 2), tmp_path / "entiere",
                                          Options(mode=Mode.OC, duree=Duree.RAPIDE))
    assert suite.statut == "valide" and a_un_cran_pres(suite.final, entiere.final)
