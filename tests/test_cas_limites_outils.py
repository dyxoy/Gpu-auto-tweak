"""Vrais outils de test, aux valeurs exactes : bonne carte, dernière ligne d'un journal, durées à la seconde près.

Beaucoup de ces tests viennent d'erreurs volontaires dans le code qu'aucun autre test ne voyait. Faux processus et temps
virtuel (`tests/test_outils_reels.py`) : aucun vrai outil n'est lancé."""

from __future__ import annotations

import ctypes
from pathlib import Path

import pytest

from gpu_tuner.modeles import TypeCharge
from gpu_tuner.outils.base import OutilInutilisable
from gpu_tuner.outils.processus import INFORMATION_LIMITES, LIMITES, Groupe, lire_depuis, pause, taille
from gpu_tuner.outils.reels import analyser_presentmon, images_par_seconde_stk
from tests.test_jeu_supertuxkart import fabrique_jeu, jeu
from tests.test_outils_reels import (
    CONTEXTE,
    ENTETE_FURMARK,
    LIGNES_MEMTEST,
    RTX,
    FauxProgramme,
    Horloge,
    Noyau,
    ajouter,
    blender,
    derouler,
    fabrique_furmark,
    fabrique_memtest,
    furmark,
    ligne_furmark,
    lire,
    memtest,
    memtest_cartes,
)

T = TypeCharge
PUCE = "AMD Radeon(TM) Graphics"  # le petit GPU du processeur, listé par FurMark sur le PC (Ryzen 7 7700)


# ---------------------------------------------------------------- la bonne carte travaille
def furmark_a_deux(tmp_path, carte, puce, nom=RTX):
    """`carte(seconde)` et `puce(seconde)` : leur utilisation en %. None : pas dans le journal."""
    def fabrique(arguments, sortie, erreurs):
        journal = Path(arguments[arguments.index("--log-gpu-data-filename") + 1])
        duree = int(arguments[arguments.index("--max-time") + 1])
        lignes = [(0.5, ajouter(journal, ENTETE_FURMARK + "\n"))]
        for s in range(duree):
            for qui, usage in ((nom, carte(s)), (PUCE, puce(s))):
                if usage is not None:
                    lignes.append((1.0 + s, ajouter(journal, ligne_furmark(qui, float(s), 60, usage))))
        return lignes, duree + 1.5, 0
    return furmark(tmp_path, fabrique)[0]


@pytest.mark.parametrize("charge,carte,puce", [
    # Images limitées à celles de l'écran : la carte réglée n'est jamais remplie, le petit GPU peut l'être un instant.
    (T.LEGERE, lambda s: 25, lambda s: 100 if s == 12 else 3), (T.LEGERE, lambda s: 25, lambda s: 95),
    (T.LOURDE, lambda s: 99 if s else 0, lambda s: 100 if s in (3, 4, 20) else 0),
    # Écran branché sur la carte mère : le petit GPU recopie toutes les images de la carte réglée.
    (T.LOURDE, lambda s: 85, lambda s: 97), (T.CRENEAUX, lambda s: 85 if s > 2 else 0, lambda s: 97),
    (T.LOURDE, lambda s: 45, lambda s: 90), (T.LOURDE, lambda s: 0, lambda s: 89),
    (T.LOURDE, lambda s: None, lambda s: 99)])  # carte écrite sous un autre nom : on ne peut rien en dire
def test_petit_gpu_du_processeur_n_arrete_pas_la_recherche(tmp_path, charge, carte, puce):
    outil = furmark_a_deux(tmp_path, carte, puce)
    _, fin = derouler(outil.executer(charge, 30, CONTEXTE))
    assert fin is not None and fin.code_sortie == 0


@pytest.mark.parametrize("charge", [T.LOURDE, T.CRENEAUX])
@pytest.mark.parametrize("repos", [0, 44])
def test_charge_sur_le_petit_gpu_vue(tmp_path, charge, repos):
    """La carte réglée se repose : son réglage serait « validé » sans avoir été testé."""
    outil = furmark_a_deux(tmp_path, lambda s: 99 if s in (5, 6) else repos, lambda s: 90)
    with pytest.raises(OutilInutilisable, match=r"autre carte \(AMD Radeon\(TM\) Graphics\) que celle à régler"):
        derouler(outil.executer(charge, 30, CONTEXTE))


def test_sans_nom_de_carte_rien_a_verifier(tmp_path):
    outil = furmark_a_deux(tmp_path, lambda s: 0, lambda s: 99)
    outil.carte = None
    _, fin = derouler(outil.executer(T.LOURDE, 30, CONTEXTE))
    assert fin is not None and outil.journal_lignes == 60


# ---------------------------------------------------------------- journaux lus pendant que l'outil les écrit
def test_lignes_completes_seulement(tmp_path):
    f = tmp_path / "journal.csv"
    assert lire_depuis(f, 7) == ("", 7) and taille(f) == 0  # pas encore créé
    f.write_bytes(b"un, 250\ndeux, 2")
    assert lire_depuis(f, 0) == ("un, 250\n", 8)
    assert lire_depuis(f, 8) == ("", 8)
    f.write_bytes(b"un, 250\ndeux, 250\n\xe9\n")
    assert lire_depuis(f, 8) == ("deux, 250\n\ufffd\n", 20) and taille(f) == 20
    assert lire_depuis(f, 20) == ("", 20)
    f.write_bytes(b"neuf\n")  # recréé plus court : relu depuis le début
    assert lire_depuis(f, 20) == ("neuf\n", 5)


def test_derniere_ligne_de_furmark_entiere(tmp_path):
    """Écrite juste quand il se ferme : elle compte, et ses derniers chiffres ne sont pas coupés."""
    def fabrique(arguments, sortie, erreurs):
        journal = Path(arguments[arguments.index("--log-gpu-data-filename") + 1])
        lignes = ENTETE_FURMARK + "\n" + "".join(ligne_furmark(RTX, float(s), 400 + s) for s in range(31))
        return [(31.0, ajouter(journal, lignes))], 31.0, 0
    outil, lanceur, h = furmark(tmp_path, fabrique)
    h.t = 1000.0
    _, fin = derouler(outil.executer(T.LOURDE, 30, CONTEXTE))
    assert outil.journal_lignes == 31 and fin.images_par_seconde == 417.5  # médiane de 405 à 430 : après 5 s
    assert not lanceur.lancements[0]["console"]


@pytest.mark.parametrize("dernier", ["Error found. Mode NEXT_RE_READ\n", ""])
def test_erreur_de_memoire_ecrite_au_dernier_moment(tmp_path, dernier):
    """L'outil note l'erreur, puis s'arrête aussitôt sur un code : ce sont les erreurs de mémoire qu'il faut retenir."""
    def fabrique(arguments, sortie, erreurs):
        journal = Path(arguments[0]).parent / "memtest_vulkan.log"
        return [(5.0, ajouter(journal, LIGNES_MEMTEST[0])), (20.0, ajouter(journal, dernier))], 20.0, 7
    outil, _, _ = memtest(tmp_path, fabrique)
    _, fin = derouler(outil.executer(T.VRAM, 300, CONTEXTE))
    assert (fin.erreurs_memoire, fin.code_sortie) == ((1, 0) if dernier else (0, 7))


def test_journal_de_furmark_absent(tmp_path):
    outil, _, _ = furmark(tmp_path, lambda *a: ([], 31.0, 0))
    _, fin = derouler(outil.executer(T.LOURDE, 30, CONTEXTE))
    assert fin.code_sortie == 0 and fin.images_par_seconde is None
    assert outil.journal_vivant is False and outil.journal_lignes == 0


def test_blender_sans_fichier_de_sortie(tmp_path):
    """Effacé par un antivirus : rien n'est prouvé, l'essai sera refait."""
    outil, lanceur = blender(tmp_path, lambda arguments, sortie, erreurs: (
        [(5.0, sortie.unlink), (5.0, erreurs.unlink)], 20.0, 0))
    _, fin = derouler(outil.executer(T.SCORE, 0, CONTEXTE))
    assert fin.score is None and "aucun score" in fin.message and not lanceur.lancements[0]["console"]


def test_chaque_lancement_a_ses_fichiers(tmp_path):
    outil, _ = blender(tmp_path, lambda arguments, sortie, erreurs: ([(1.0, ajouter(sortie, "x"))], 2.0, 0))
    for _ in range(2):
        derouler(outil.executer(T.SCORE, 0, CONTEXTE))
    course, lanceur, _ = jeu(tmp_path, fabrique_jeu())
    derouler(course.executer(T.JEU, 300, CONTEXTE))
    assert sorted(f.name for f in (tmp_path / "travail").iterdir() if f.is_file()) == [
        "blender_1.json", "blender_1_progression.txt", "blender_2.json", "blender_2_progression.txt",
        *(f"supertuxkart_{n}{x}" for n in (1, 2, 3) for x in (".err.txt", ".txt"))]
    assert not any(x["console"] for x in lanceur.lancements)


# ---------------------------------------------------------------- durées à la seconde près
@pytest.mark.parametrize("fin,complet", [(23.5, False), (24.0, True)])
def test_furmark_ferme_avant_80_pour_cent(tmp_path, fin, complet):
    outil, _, h = furmark(tmp_path, fabrique_furmark(30, fin=fin))
    h.t = 5000.0  # le PC est allumé depuis un moment
    _, f = derouler(outil.executer(T.LOURDE, 30, CONTEXTE))
    assert (f is not None) == complet


@pytest.mark.parametrize("duree,lancements", [(10, 1), (25, 1), (25.5, 2), (50, 2), (50.5, 3), (300, 12)])
def test_nombre_de_creneaux(tmp_path, duree, lancements):
    """15 s de charge, 10 s de repos : un créneau de plus seulement s'il reste de la place après le repos."""
    outil, lanceur, h = furmark(tmp_path, lambda a, s, e: ([], 15.0, 0))
    tics, _ = derouler(outil.executer(T.CRENEAUX, duree, CONTEXTE))
    assert len(lanceur.lancements) == lancements
    assert h.t == sum(t.dt for t in tics) == 25.0 * lancements - 10.0


@pytest.mark.parametrize("duree,courses", [(10, 1), (140, 1), (140.5, 2), (230, 2), (230.5, 3)])
def test_nombre_de_courses(tmp_path, duree, courses):
    """Une course (90 s) de plus tant qu'il reste plus de 50 s."""
    outil, lanceur, _ = jeu(tmp_path, fabrique_jeu())
    derouler(outil.executer(T.JEU, duree, CONTEXTE))
    assert len(lanceur.lancements) == courses


def test_repos_sans_depasser_ni_reculer():
    h = Horloge()
    h.t = 200.0
    tics = list(pause(1.75, CONTEXTE, h.temps(), lambda e: e * 10 - 1))
    assert [t.dt for t in tics] == [0.5, 0.5, 0.5, 0.25] and h.t == 201.75
    assert [t.progression for t in tics] == [1.0] * 4
    assert next(pause(1.0, CONTEXTE, h.temps(), lambda e: -5.0)).progression == 0.0


def test_controle_de_memoire_arrete_a_la_seconde(tmp_path):
    outil, lanceur, h = memtest(tmp_path, fabrique_memtest(LIGNES_MEMTEST[:10]))
    h.t = 700.0
    _, fin = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    assert fin.erreurs_memoire == 0 and h.t == 790.0 and lanceur.processus[0].arrete
    assert outil.numeros_essayes == ["1"]
    assert outil.debut_journal.splitlines() == "".join(LIGNES_MEMTEST[:3]).splitlines()  # Windows : fins « \r\n »


@pytest.mark.parametrize("premiere,muet", [(45.0, False), (46.0, True)])
def test_controle_de_memoire_qui_n_ecrit_rien(tmp_path, premiere, muet):
    def fabrique(arguments, sortie, erreurs):
        return [(premiere, ajouter(Path(arguments[0]).parent / "memtest_vulkan.log", LIGNES_MEMTEST[0]))], None, 0
    outil, _, _ = memtest(tmp_path, fabrique)
    if muet:
        with pytest.raises(OutilInutilisable, match="n'écrit rien"):
            derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    else:
        assert derouler(outil.executer(T.VRAM, 90, CONTEXTE))[1].code_sortie == 0


@pytest.mark.parametrize("charge,numero", [(50.0, "1"), (49.9, "2"), (None, "1")])
def test_controle_de_memoire_bonne_carte_a_moitie_chargee(tmp_path, charge, numero):
    """Moins de 50 % d'utilisation après la première ligne : ce n'est pas elle qui travaille, numéro suivant."""
    outil, lanceur, _ = memtest_cartes(tmp_path, "2")
    outil.charge_carte = lambda: charge if len(lanceur.lancements) == 1 else 99.0
    _, fin = derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    assert fin.code_sortie == 0 and outil.appareil == numero == lanceur.lancements[-1]["arguments"][1]
    assert outil.numeros_essayes == ["1", "2"][:int(numero)]
    derouler(outil.executer(T.VRAM, 90, CONTEXTE))
    assert outil.numeros_essayes == [numero]  # connu : essayé directement


# ---------------------------------------------------------------- images par seconde
@pytest.mark.parametrize("texte,attendu", [
    ("Total frame count, x,\n21900, 73000,\n", 300.0), ("avant\n total FRAME count, x,\n10, 1000\n", 10.0),
    ("Total frame count, x,\n10, 0,\n", None), ("Total frame count, x,\n0, 10,\n", None),
    ("Total frame count, x,\n-10, 1000,\n", None), ("Total frame count, x,\n10, -1000,\n", None),
    ("Total frame count, x,\n10\n", None), ("Total frame count, x,\n,5\n", None), ("Total frame count, x,\n", None),
    ("Total frame count, x,\nabc, 10\n", None), ("", None)])
def test_rapport_de_course(texte, attendu):
    assert images_par_seconde_stk(texte) == attendu


def test_images_les_plus_lentes():
    """« 1 % low » : la 99e durée sur 100, quel que soit l'ordre ; les 5 premières secondes ne comptent pas."""
    lignes = [f"jeu.exe,{1000 + 10 * i},{2000 if i < 500 else (i - 499) / 10}" for i in range(600)]
    texte = "Application,TimeInMs,MsBetweenPresents\n" + "\n".join([lignes[0], *reversed(lignes[1:]), "autre.exe,9000,999"])
    r = analyser_presentmon(texte, "JEU.exe")
    assert r.images == 100 and r.moyenne == pytest.approx(1000 / 5.05) and r.un_pourcent_bas == pytest.approx(1000 / 9.9)
    assert analyser_presentmon(texte).images == 101
    une = "TimeInMs,MsBetweenPresents\n0,4\n"
    assert analyser_presentmon(une) is None and analyser_presentmon(une, ignorer_s=0).un_pourcent_bas == 250.0
    assert analyser_presentmon("TimeInMs,MsBetweenPresents\n0,0\n0,-4\n0,NA\n", ignorer_s=0) is None


# ---------------------------------------------------------------- groupe de programmes de Windows
def test_consignes_donnees_a_windows():
    """Tout fermer avec le groupe (0x2000), et laisser sortir un programme qui le demande (0x800)."""
    recu = []

    class Vrai(Noyau):
        def _fonction(self, nom, reponse):
            def f(*a):
                if nom == "SetInformationJobObject":
                    recu.append((a[1], a[2]._obj.base.LimitFlags, a[3]))
                return reponse
            return f
    Groupe(FauxProgramme(), Vrai())
    assert recu == [(9, 0x2800, ctypes.sizeof(LIMITES))] and INFORMATION_LIMITES == 9


def test_vraie_sortie_de_blender_toujours_lue(tmp_path):
    outil, _ = blender(tmp_path, lambda arguments, sortie, erreurs: (
        [(1.0, ajouter(sortie, lire("blender_benchmark.json")))], 1.0, 0))
    assert round(derouler(outil.executer(T.SCORE, 0, CONTEXTE))[1].score, 2) == 1833.09
