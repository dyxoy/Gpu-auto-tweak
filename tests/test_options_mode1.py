"""Mode 1, menu « Options » (demande de l'utilisateur, 31/12/2026) : cœur, mémoire et undervolting, à cocher ou non."""

from __future__ import annotations

from dataclasses import replace
from itertools import product

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface.cli import analyser, options_depuis
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Marque, Mode, Reglage
from gpu_tuner.securite.bornes import calculer_bornes
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_accueil import app, attendre, fenetre  # noqa: F401
from tests.test_communaute import ticket
from tests.test_undervolting_mode1 import freinee, pause_apres, score
from tests.verifications_sim import stable_cache

BASE = Options(mode=Mode.OC, duree=Duree.RAPIDE)
MEMOIRE = {"nvidia": "decalage_vram_mhz", "amd": "freq_max_vram"}
PUISSANCE = {"nvidia": "limite_puissance_w", "amd": "limite_puissance_pct"}


def choix(coeur, vram, uv):
    return replace(BASE, coeur=coeur, vram=vram, undervolting=uv)


@pytest.mark.parametrize("marque", list(MEMOIRE))
@pytest.mark.parametrize("coeur,vram,uv", [c for c in product((True, False), repeat=3) if any(c)])
def test_seulement_ce_qui_est_coche(tmp_path, marque, coeur, vram, uv):
    for graine in (2, 5):
        c = creer_carte(marque, graine)
        o = c.origine
        res, _ = rechercher_en_simulation(c, tmp_path / str(graine), choix(coeur, vram, uv))
        assert res.statut == "valide" and c.reglage == o, res.motif
        assert stable_cache(c, res.final.en_dict()) and score(c, res.final.en_dict()) >= score(c, o) * 0.99
        for r in [res.final, *(e.reglage for e in res.historique)]:
            assert vram or r[MEMOIRE[marque]] == o[MEMOIRE[marque]]
            if marque == "nvidia":
                assert uv or r["plafond_gpu_mhz"] == 0
                assert coeur or r["decalage_gpu_mhz"] == 0 or 0 < r["plafond_gpu_mhz"] <= c.params["f_max_horloge"] + 15
            else:
                assert (uv or r["tension_gpu"] == o["tension_gpu"]) and (coeur or r["freq_max_gpu"] == o["freq_max_gpu"])
            assert coeur or r[PUISSANCE[marque]] == o[PUISSANCE[marque]]


@pytest.mark.parametrize("marque", list(MEMOIRE))
def test_undervolting_sans_coeur_accelere_une_carte_freinee(tmp_path, marque):
    c = freinee(3, marque)
    res, _ = rechercher_en_simulation(c, tmp_path, choix(False, False, True))
    assert score(c, res.final.en_dict()) > score(c, c.origine) * 1.01


def test_rien_a_baisser_la_memoire_est_cherchee_quand_meme(tmp_path):
    """Plafond de fréquence non réglable : l'undervolting est impossible, le rapport le dit."""
    c = creer_carte("nvidia", 3)
    o = replace(choix(False, True, True), bornes_utilisateur={"plafond_gpu_mhz": (0, 0)})
    res, _ = rechercher_en_simulation(c, tmp_path, o)
    assert res.statut == "valide" and res.final["decalage_vram_mhz"] > 0 == res.final["decalage_gpu_mhz"]
    assert any("limiter sa fréquence" in a for a in res.avertissements)
    res, _ = rechercher_en_simulation(c, tmp_path / "seul", replace(o, vram=False))
    assert res.statut == "aucun" and "limiter sa fréquence" in res.motif


@pytest.mark.parametrize("mode", [Mode.OC_UV, Mode.UV])
def test_la_case_coeur_ne_touche_que_le_mode_1(tmp_path, mode):
    a, b = (rechercher_en_simulation(creer_carte("nvidia", 3), tmp_path / str(coeur),
                                     Options(mode=mode, duree=Duree.RAPIDE, coeur=coeur))[0] for coeur in (True, False))
    assert a.final == b.final


@pytest.mark.parametrize("marque", list(Marque))
def test_bornes_sans_le_coeur(marque):
    c = creer_carte(marque.value, 3)
    o, plages = Reglage(c.origine), pilote_pour(c).plages()
    sans, avec_uv = (calculer_bornes(marque, Mode.OC, plages, o, undervolting=uv, coeur=False) for uv in (False, True))
    if marque == Marque.NVIDIA:
        plus_vite = o.avec(decalage_gpu_mhz=90)
        assert sans.verifier(plus_vite) and avec_uv.verifier(plus_vite)  # sans plafond : un overclocking
        assert avec_uv.verifier(plus_vite.avec(plafond_gpu_mhz=2400)) is None
    else:
        plus_vite = o.avec(freq_max_gpu=o["freq_max_gpu"] + 50)
        assert sans.verifier(plus_vite) and avec_uv.verifier(plus_vite)
        assert avec_uv.verifier(o.avec(tension_gpu=o["tension_gpu"] - 50)) is None


@pytest.mark.parametrize("cases", [(False, True, True), (True, False, False), (False, True, False)])
def test_reprise_garde_les_cases_de_la_recherche_commencee(tmp_path, cases):
    c = freinee(2)
    res, _ = rechercher_en_simulation(c, tmp_path, choix(*cases), sur_session=pause_apres(4))
    assert res.statut == "pause"
    res, s = rechercher_en_simulation(c, tmp_path, BASE, reprise=True, confirmer_reprise=lambda: True)
    assert res.statut == "valide" and (s.options.coeur, s.options.vram_active(), s.options.undervolting) == cases


def test_autres_cases_autre_recherche(tmp_path):
    c = freinee(2)
    rechercher_en_simulation(c, tmp_path, choix(False, True, False), sur_session=pause_apres(4))
    rechercher_en_simulation(c, tmp_path, BASE, confirmer_reprise=lambda: True)
    debuts = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e["type"] == "debut_session"]
    assert [(e["coeur"], e["vram_active"], e["reprise"]) for e in debuts] == [(False, True, False), (True, True, False)]


def test_pause_undervolting_sans_perte_propose():
    """Sans le cœur, un undervolting qui garde les performances suffit ; avec lui, il doit aller plus vite."""
    ref, o = {"score": 100.0, "t": 0.01}, Reglage(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=0,
                                                  limite_puissance_w=250)
    e = {"type": "verdict", "essai": 1, "phase": "gros", "verdict": "stable", "score": 99.8,
         "reglage": o.avec(decalage_gpu_mhz=120, plafond_gpu_mhz=2800).en_dict()}
    trouve = [bool(resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, ref, o, [e], coeur=x)) for x in (True, False)]
    assert trouve == [False, True]


def test_duree_mesuree_seulement_sur_une_recherche_entiere(tmp_path):
    for i, cases in enumerate([(True, True, False), (True, False, False), (False, True, False)]):
        rechercher_en_simulation(creer_carte("nvidia", 2), tmp_path / str(i), choix(*cases))
        assert bool(resultats.lire(tmp_path / str(i))[Mode.OC].duree_s) == (i == 0)


def test_partage_sans_le_coeur_ne_sert_pas_de_depart():
    from gpu_tuner.systeme import communaute

    lus = [communaute.lire_ticket(ticket("a", "+3.0", gpu=g)).decalage_gpu for g in ("0", "+0", "+150")]
    assert lus == [None, None, 150]


def test_ligne_de_commande():
    o = options_depuis(analyser(["rechercher", "--mode", "oc", "--coeur", "non", "--vram", "oui"]))
    assert not o.coeur_actif() and o.vram_active() and o.puissance_pct() == 0
    o = options_depuis(analyser(["rechercher", "--mode", "oc"]))
    assert o.coeur_actif() and o.vram_active() and o.puissance_pct() > 0


def test_menu_se_deplie_sur_place(app, tmp_path):  # noqa: F811
    f, messages = fenetre(tmp_path)
    f.show()
    lancer = f.boutons_mode[Mode.OC]
    assert f.b_options.text() == "Options  ▸" and f.zone_options.isHidden() and f.resume_options.isHidden()
    f.b_options.click()
    app.processEvents()
    assert f.b_options.text() == "Options  ▾" and f.case_coeur.isVisible() and not messages
    assert [c.isChecked() for c in (f.case_coeur, f.case_memoire, f.case_undervolt)] == [True, True, False]
    f.case_coeur.click()
    assert lancer.isEnabled() and f.resume_options.isHidden()
    f.case_memoire.click()
    assert not lancer.isEnabled() and "au moins une case" in f.resume_options.text() and not f.resume_options.isHidden()
    f.case_undervolt.click()
    f.changer_langue("en")
    try:  # les choix et le menu ouvert restent
        assert f.boutons_mode[Mode.OC].isEnabled() and not f.zone_options.isHidden()
        assert [c.isChecked() for c in (f.case_coeur, f.case_memoire, f.case_undervolt)] == [False, False, True]
    finally:
        f.changer_langue("fr")
    f.b_options.click()
    assert f.zone_options.isHidden() and f.resume_options.text() == "Undervolting" and not f.resume_options.isHidden()
    f.close()


def test_les_cases_partent_avec_la_recherche(app, tmp_path):  # noqa: F811
    for mode, attendu in ((Mode.OC, (False, True, False)), (Mode.UV, (True, None, False))):
        f, _ = fenetre(tmp_path / mode.value)
        f.rapide = True
        f.case_coeur.click()
        recu, vrai = [], f.carte.travailleur
        f.carte.travailleur = lambda o, reprise=False, r=recu, v=vrai: (r.append(o), v(o, reprise))[1]
        f.lancer(mode)
        attendre(app, f)
        assert [(o.coeur, o.vram, o.undervolting) for o in recu] == [attendu]
        f.close()
