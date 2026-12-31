"""Étape B7 : SuperTuxKart pour la charge de jeu. Faux processus et temps virtuel : aucun jeu n'est lancé.

Le rapport imité suit le format écrit par Profiler::writeToFile (src/utils/profiler.cpp de SuperTuxKart 1.5) :
il vient du code source, pas d'une sortie du PC (à relever sur le PC).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from gpu_tuner.modeles import TypeCharge
from gpu_tuner.outils.base import OutilInutilisable
from gpu_tuner.outils.reels import (
    STK_MUET,
    STK_OPTIONS,
    STK_PASSE_MAX_S,
    STK_RAPPORT,
    STK_VARIABLE_DOSSIER,
    CheminsOutils,
    JeuSuperTuxKart,
    banc_reel,
    images_par_seconde_stk,
)
from gpu_tuner.systeme.windows import PROCESSUS_ATTENDUS
from tests.test_outils_reels import CONTEXTE, RTX, FauxLanceur, Horloge, derouler, verifier_tics

T = TypeCharge
AIDE = (Path(__file__).parent / "fixtures" / "supertuxkart_1.5" / "aide.txt").read_text(encoding="utf-8")


def rapport(images: int, ms: int) -> str:
    return ("Total frame count, Total profiling time (ms),\n"
            f"{images}, {ms},\n\n"
            "Steady FPS, Mostly stable FPS, Typical FPS,\n"
            "120, 120, 120,\n\n"
            "Graphics parameters, Resolution width, Resolution height, Render resolution,\n"
            "Values, 1920, 1080, 1, 1, 1, 1, 2, 1, 1, 1, 1, 1, 16, 2048, 1, 0, 0, 0, 1, 1, 1,\n\n"
            "Target FPS, Slow frames count, Duration of slow frames (ratio), Excess duration of slow frames (ratio),\n"
            "1, 0, 0, 0,\n")


def fabrique_jeu(duree: float = 90.0, images: int = 21900, ms: int = 73000, code: int = 0, ecrit: bool = True,
                 fin: float | None = None):
    """Course de `duree` s : le rapport est écrit juste avant la sortie, dans le dossier donné par la variable."""
    vus: list[str | None] = []

    def fabrique(arguments, sortie, erreurs):
        dossier = os.environ.get(STK_VARIABLE_DOSSIER)
        vus.append(dossier)

        def ecrire() -> None:
            assert dossier is not None
            # Le jeu ajoute lui-même ce sous-dossier (src/io/file_manager.cpp, checkAndCreateConfigDir).
            (Path(dossier) / "config-0.10").mkdir(exist_ok=True)
            (Path(dossier) / "config-0.10" / STK_RAPPORT).write_text(rapport(images, ms), encoding="utf-8")

        actions = [(duree - 0.5, ecrire)] if ecrit else []
        return actions, fin if fin is not None else duree, code
    fabrique.vus = vus  # type: ignore[attr-defined]
    return fabrique


def jeu(tmp_path, fabrique):
    h = Horloge()
    exe = tmp_path / "stk-code" / "build-x86_64" / "bin" / "supertuxkart.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    lanceur = FauxLanceur(h, fabrique)
    return JeuSuperTuxKart(exe, tmp_path / "travail", lanceur=lanceur, temps=h.temps()), lanceur, h


def test_rapport_images_par_seconde():
    assert images_par_seconde_stk(rapport(21900, 73000)) == pytest.approx(300.0)
    assert images_par_seconde_stk("rien") is None
    assert images_par_seconde_stk("Total frame count, Total profiling time (ms),\n0, 0,\n") is None


def test_options_toutes_dans_la_vraie_aide():
    for option in STK_OPTIONS:
        assert f" {option.split('=')[0]}" in AIDE, option
    assert "--benchmark" in STK_OPTIONS and "save results and exit" in AIDE


def test_course_rejouee_jusqu_a_la_duree(tmp_path, monkeypatch):
    monkeypatch.setenv(STK_VARIABLE_DOSSIER, "C:/config-du-joueur")
    fabrique = fabrique_jeu()
    outil, lanceur, h = jeu(tmp_path, fabrique)
    assert outil.disponible() == (True, "") and outil.description.jeu
    tics, fin = derouler(outil.executer(T.JEU, 300, CONTEXTE))
    verifier_tics(tics)
    assert len(lanceur.lancements) == 3  # 3 × 90 s pour 300 s demandées (un 4e dépasserait trop)
    assert fin is not None and fin.code_sortie == 0 and fin.images_par_seconde == pytest.approx(300.0)
    assert fin.score is None  # la phase de jeu juge la stabilité, pas un score
    # Chaque passage est muet, sans que l'utilisateur ait à couper le son.
    assert STK_MUET == "--no-sound"
    assert all(x["arguments"] == [str(outil.exe), *STK_OPTIONS, STK_MUET] for x in lanceur.lancements)
    assert lanceur.lancements[0]["dossier"] == outil.exe.parent
    # Configuration à part de celle du joueur, puis variable remise comme avant.
    assert set(fabrique.vus) == {str(tmp_path / "travail" / "configuration")}
    assert os.environ[STK_VARIABLE_DOSSIER] == "C:/config-du-joueur"


def test_au_moins_une_course(tmp_path):
    outil, lanceur, _ = jeu(tmp_path, fabrique_jeu())
    _, fin = derouler(outil.executer(T.JEU, 10, CONTEXTE))
    assert len(lanceur.lancements) == 1 and fin is not None and fin.code_sortie == 0


def test_variable_absente_reste_absente(tmp_path, monkeypatch):
    monkeypatch.delenv(STK_VARIABLE_DOSSIER, raising=False)
    outil, _, _ = jeu(tmp_path, fabrique_jeu())
    derouler(outil.executer(T.JEU, 10, CONTEXTE))
    assert STK_VARIABLE_DOSSIER not in os.environ


def test_plantage_pendant_la_course(tmp_path):
    outil, lanceur, _ = jeu(tmp_path, fabrique_jeu(duree=40, code=3221225477, ecrit=False))
    _, fin = derouler(outil.executer(T.JEU, 300, CONTEXTE))
    assert fin is not None and fin.code_sortie == 3221225477 and "code 3221225477" in fin.message
    assert len(lanceur.lancements) == 1  # inutile de continuer


def test_ferme_sans_rapport_pas_de_fin(tmp_path):
    outil, _, _ = jeu(tmp_path, fabrique_jeu(duree=30, ecrit=False))
    _, fin = derouler(outil.executer(T.JEU, 300, CONTEXTE))
    assert fin is None  # « arrêté sans résultat » pour le moteur, comme un plantage silencieux


def test_course_finie_sans_rapport_lisible(tmp_path):
    """Il ne sert qu'aux images par seconde : son absence n'accuse pas le réglage si la course est allée au bout."""
    outil, lanceur, _ = jeu(tmp_path, fabrique_jeu(duree=90, ecrit=False))
    _, fin = derouler(outil.executer(T.JEU, 300, CONTEXTE))
    assert fin is not None and fin.code_sortie == 0 and fin.images_par_seconde is None
    assert len(lanceur.lancements) == 3


def test_ancien_rapport_jamais_relu(tmp_path):
    outil, _, _ = jeu(tmp_path, fabrique_jeu(duree=30, ecrit=False))
    configuration = tmp_path / "travail" / "configuration" / "config-0.10"
    configuration.mkdir(parents=True)
    (configuration / STK_RAPPORT).write_text(rapport(100, 1000), encoding="utf-8")
    _, fin = derouler(outil.executer(T.JEU, 10, CONTEXTE))
    assert fin is None and not (configuration / STK_RAPPORT).exists()


def test_course_figee_n_avance_plus(tmp_path):
    outil, lanceur, _ = jeu(tmp_path, fabrique_jeu(fin=10_000))  # ne se termine jamais
    gen = outil.executer(T.JEU, 300, CONTEXTE)
    progression = []
    for ev in gen:
        progression.append(ev.progression)
        if len(progression) > 2 * (STK_PASSE_MAX_S + 60):
            break
    gen.close()  # le moteur ferme l'outil quand il le voit bloqué
    assert progression[-1] == progression[-100] < 1  # figée : le moteur compte un blocage
    assert lanceur.processus[0].arrete


def test_autre_charge_refusee_et_absent(tmp_path):
    outil, _, _ = jeu(tmp_path, fabrique_jeu())
    with pytest.raises(OutilInutilisable):
        derouler(outil.executer(T.LOURDE, 60, CONTEXTE))
    absent = JeuSuperTuxKart(tmp_path / "absent.exe", tmp_path)
    ok, pourquoi = absent.disponible()
    assert not ok and "introuvable" in pourquoi


def test_banc_reel_avec_le_jeu(tmp_path):
    exe = tmp_path / "supertuxkart.exe"
    exe.write_bytes(b"")
    banc = banc_reel(CheminsOutils(jeu=exe), tmp_path, RTX)
    assert [o.description.id for o in banc.pour(T.JEU)] == ["supertuxkart"]
    assert banc_reel(CheminsOutils(), tmp_path, RTX).pour(T.JEU) == []  # facultatif


def test_le_jeu_n_est_pas_une_autre_application():
    assert "supertuxkart" in PROCESSUS_ATTENDUS
