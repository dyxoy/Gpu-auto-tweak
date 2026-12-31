"""Mode 1, case « Ajouter de l'undervolting » (demande de l'utilisateur, 30/12/2026) : essayé en plus, gardé seulement si la
carte va plus vite. Jamais sans la case."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPoint

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import accueil
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Marque, Mode, Reglage
from gpu_tuner.securite.bornes import calculer_bornes
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.strategies.base import UNDERVOLT_ECARTE, UNDERVOLT_GARDE
from gpu_tuner.systeme import communaute
from tests.test_accueil import app, attendre, fenetre  # noqa: F401
from tests.test_communaute import ticket
from tests.verifications_sim import avec_reglage, problemes

F = "plafond_gpu_mhz"
SANS = Options(mode=Mode.OC, duree=Duree.RAPIDE)
AVEC = replace(SANS, undervolting=True)


def freinee(graine, marque="nvidia"):
    """Déjà au maximum du fabricant, et très freinée par cette limite."""
    c = creer_carte(marque, graine, **({"puissance_deja_max": True} if marque == "nvidia" else {}))
    c.params["c_puissance"] *= 2.5
    c.params["f_score_origine"] = c.point("score")["f"]
    return c


def score(c, r):
    return avec_reglage(c, r, c.score_vrai)


@pytest.mark.parametrize("graine", [2, 3, 4])
def test_carte_freinee_va_plus_vite_pour_autant_de_watts(tmp_path, graine):
    c = freinee(graine)
    sans, avec = (rechercher_en_simulation(c, tmp_path / n, o)[0] for n, o in (("sans", SANS), ("avec", AVEC)))
    assert sans.final[F] == 0 and avec.final[F] > 0
    assert avec.final["decalage_gpu_mhz"] > sans.final["decalage_gpu_mhz"]
    assert score(c, avec.final.en_dict()) > score(c, sans.final.en_dict()) * 1.005
    assert avec_reglage(c, avec.final.en_dict(), lambda: c.point("score")["p"]) <= avec.origine["limite_puissance_w"]
    assert problemes(c, Mode.OC, avec.final.en_dict()) == [] and c.reglage == c.origine
    assert UNDERVOLT_GARDE in avec.avertissements and UNDERVOLT_ECARTE not in avec.avertissements


def test_sans_la_case_rien_ne_change(tmp_path):
    res, _ = rechercher_en_simulation(freinee(1), tmp_path, SANS)
    assert {e.reglage[F] for e in res.historique} == {0}
    assert not {UNDERVOLT_GARDE, UNDERVOLT_ECARTE} & set(res.avertissements)


def test_carte_peu_freinee_garde_le_reglage_normal(tmp_path):
    """Essayé, pas plus rapide : le réglage du mode 1 reste entier, et le rapport le dit."""
    c = creer_carte("nvidia", 5)
    res, _ = rechercher_en_simulation(c, tmp_path, AVEC)
    assert res.statut == "valide" and res.final[F] == 0 and problemes(c, Mode.OC, res.final.en_dict()) == []
    assert UNDERVOLT_ECARTE in res.avertissements and UNDERVOLT_GARDE not in res.avertissements


@pytest.mark.parametrize("graine", [1, 11])
def test_amd_baisse_la_tension(tmp_path, graine):
    """AMD ne dit pas que la carte est freinée : le haut de la courbe est vérifié à chaque essai à tension baissée."""
    c = freinee(graine, "amd")
    sans, avec = (rechercher_en_simulation(c, tmp_path / n, o)[0] for n, o in (("sans", SANS), ("avec", AVEC)))
    assert sans.final["tension_gpu"] == sans.origine["tension_gpu"] > avec.final["tension_gpu"]
    assert score(c, avec.final.en_dict()) > score(c, sans.final.en_dict()) * 1.02
    assert problemes(c, Mode.OC, avec.final.en_dict()) == []


@pytest.mark.parametrize("mode", [Mode.OC_UV, Mode.UV])
def test_la_case_ne_touche_pas_les_autres_modes(tmp_path, mode):
    a, b = (rechercher_en_simulation(creer_carte("nvidia", 3), tmp_path / str(uv),
                                     Options(mode=mode, duree=Duree.RAPIDE, undervolting=uv))[0] for uv in (False, True))
    assert a.final == b.final and not {UNDERVOLT_GARDE, UNDERVOLT_ECARTE} & set(b.avertissements)


@pytest.mark.parametrize("marque", list(Marque))
def test_bornes(marque):
    c = creer_carte(marque.value, 3)
    o, plages = Reglage(c.origine), pilote_pour(c).plages()
    change = {F: 2400, "decalage_gpu_mhz": 90} if marque == Marque.NVIDIA else {"tension_gpu": o["tension_gpu"] - 50}
    sans, avec = (calculer_bornes(marque, Mode.OC, plages, o, undervolting=uv) for uv in (False, True))
    assert sans.verifier(o.avec(**change)) and avec.verifier(o.avec(**change)) is None and avec.verifier(o) is None
    if marque == Marque.AMD:  # jamais plus de tension qu'à l'origine, avec ou sans la case
        assert avec.verifier(o.avec(tension_gpu=o["tension_gpu"] + 5))


def pause_apres(n):
    def sur_session(s):
        def obs(t, d):
            if t == "essai" and d["numero"] == n:
                s.pause_demandee = True
        s.observateur = obs
    return sur_session


def test_reprise_garde_la_case_de_la_recherche_commencee(tmp_path):
    c = freinee(2)
    res, _ = rechercher_en_simulation(c, tmp_path, AVEC, sur_session=pause_apres(4))
    assert res.statut == "pause"
    res, s = rechercher_en_simulation(c, tmp_path, SANS, reprise=True, confirmer_reprise=lambda: True)
    assert s.options.undervolting and res.statut == "valide" and res.final[F] > 0
    assert SANS.undervolting is False  # l'option reçue n'est pas modifiée


def test_nouvelle_recherche_avec_une_autre_case_ne_reprend_pas_la_pause(tmp_path):
    c = freinee(2)
    rechercher_en_simulation(c, tmp_path, AVEC, sur_session=pause_apres(4))
    res, _ = rechercher_en_simulation(c, tmp_path, SANS, confirmer_reprise=lambda: True)
    assert res.statut == "valide" and {e.reglage[F] for e in res.historique} == {0}
    debuts = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e["type"] == "debut_session"]
    assert [d["undervolting"] for d in debuts] == [True, False] and not debuts[1]["reprise"]


def test_applique_puis_revalide(tmp_path):
    """Un résultat du mode 1 avec un plafond s'applique et se revalide comme les autres."""
    c = freinee(2)
    rechercher_en_simulation(c, tmp_path, AVEC)
    r = resultats.lire(tmp_path)[Mode.OC]
    assert r.reglage[F] > 0
    p = pilote_pour(c)
    ok, motif = resultats.appliquer(p, tmp_path, r)
    assert ok and c.reglage[F] == r.reglage[F], motif
    assert resultats.revenir_origine(p, tmp_path)[0] and c.reglage == c.origine
    res, _ = rechercher_en_simulation(c, tmp_path / "revalidation", replace(SANS, revalider=r.reglage.en_dict()))
    assert res.statut == "valide" and res.final == r.reglage


def test_apres_trop_de_reculs_la_courbe_n_est_plus_coupee():
    """Au décalage que la carte tenait sans plafond, le plafond ne sert plus qu'à la ralentir."""
    from gpu_tuner.strategies.nvidia import StrategieNvidia

    s = object.__new__(StrategieNvidia)
    s.s = SimpleNamespace(options=AVEC, avertissements=["autre", UNDERVOLT_GARDE], facteur_vram=None)
    s._sans_plafond = 90
    r = Reglage(decalage_gpu_mhz=120, decalage_vram_mhz=0, plafond_gpu_mhz=2400, limite_puissance_w=250)
    vus = []
    for _ in range(3):
        r = s.reculer(r)
        vus.append((r["decalage_gpu_mhz"], r[F]))
    assert vus == [(105, 2400), (90, 2400), (75, 0)] and s.undervolt_abandonne
    assert s.s.avertissements == ["autre", UNDERVOLT_ECARTE]


def test_trois_echecs_avec_undervolting_ne_coutent_rien_au_reglage_normal():
    """Avant : la mémoire revenait à l'origine et les reculs doublaient, à cause d'échecs du seul undervolting."""
    from gpu_tuner.moteur import Session
    from gpu_tuner.strategies.nvidia import StrategieNvidia

    x = object.__new__(StrategieNvidia)
    x.s = SimpleNamespace(options=AVEC, avertissements=[], facteur_vram=None)
    x._sans_plafond, x.undervolt_abandonne, x.reculs_oublies = 90, False, 0
    s = object.__new__(Session)
    s.origine = Reglage(decalage_gpu_mhz=0, decalage_vram_mhz=0, plafond_gpu_mhz=0, limite_puissance_w=250)
    r, vus = s.origine.avec(decalage_gpu_mhz=165, decalage_vram_mhz=1000, plafond_gpu_mhz=2400), []
    for n in range(1, 8):
        r = s._reculer(x, r, False, n)
        if r is None:
            break
        vus.append((r["decalage_gpu_mhz"], r[F], r["decalage_vram_mhz"]))
    # 3 échecs avec undervolting, puis le réglage normal a de nouveau 3 essais avant de perdre la mémoire.
    assert vus[:6] == [(150, 2400, 950), (135, 2400, 900), (75, 0, 850), (60, 0, 800), (45, 0, 750), (30, 0, 0)]


def test_deja_trouve_ne_propose_pas_un_undervolting_plus_lent():
    o = Reglage(decalage_gpu_mhz=0, decalage_vram_mhz=0, plafond_gpu_mhz=0, limite_puissance_w=250)

    def verdict(d, plafond, points):
        return {"type": "verdict", "verdict": "stable", "phase": "gros", "score": points,
                "reglage": o.avec(decalage_gpu_mhz=d, plafond_gpu_mhz=plafond).en_dict()}

    def trouve(points):
        return resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, {"score": 100.0, "t": 0.01}, o,
                                         [verdict(90, 0, 105.0), verdict(120, 2400, points)])
    assert (trouve(104.0)["decalage_gpu_mhz"], trouve(104.0)[F]) == (75, 0)
    assert (trouve(107.0)["decalage_gpu_mhz"], trouve(107.0)[F]) == (105, 2400)


@pytest.mark.parametrize("mode,plafond,depart", [("1", "2400", None), ("1", "", 200), ("2", "2400", 200)])
def test_partage_avec_undervolting_ne_sert_pas_de_depart_au_mode_1(mode, plafond, depart):
    t = ticket("a", "5", mode=mode, gpu="200")
    if plafond:
        t["body"] = t["body"].replace("### Fréquence max GPU (MHz)\n\n_No response_",
                                      f"### Fréquence max GPU (MHz)\n\n{plafond}")
        assert plafond in t["body"]
    assert communaute.lire_ticket(t).decalage_gpu == depart


# ---------------------------------------------------------------- fenêtre
def test_bulle_du_petit_i_au_survol(app, tmp_path):  # noqa: F811
    """La souris dessus suffit : aucune fenêtre à fermer (demande de l'utilisateur, 31/12/2026)."""
    f, messages = fenetre(tmp_path)
    f.resize(1100, 700)
    f.move(100, 100)
    f.show()
    app.processEvents()
    i, bulle = f.b_aide_undervolt, f.b_aide_undervolt.bulle
    envoyer = lambda t: app.sendEvent(i, QEvent(t))  # noqa: E731
    envoyer(QEvent.Type.Leave)
    assert not bulle.isVisible()
    for fin in (QEvent.Type.Leave, QEvent.Type.WindowDeactivate):
        envoyer(QEvent.Type.Enter)
        haut = i.mapToGlobal(QPoint(0, 0))
        ecran = i.screen().availableGeometry()
        assert bulle.isVisible() and ecran.contains(bulle.geometry())
        assert bulle.geometry().bottom() < haut.y() or bulle.y() > haut.y() + i.height()  # jamais sur le « i »
        envoyer(fin)
        assert not bulle.isVisible()
    i.montrer()
    app.processEvents()
    assert bulle.grab().toImage().pixelColor(bulle.width() // 2, 5).alpha() == 255  # fond plein, texte lisible
    i.click()  # écran tactile : pas de souris
    assert bulle.isVisible() and not messages
    f.hide()
    assert not bulle.isVisible()
    f.close()


def test_case_et_petit_i(app, tmp_path):  # noqa: F811
    f, messages = fenetre(tmp_path)
    assert f.case_undervolt.text() == "Ajouter de l'undervolting" and not f.case_undervolt.isChecked()
    assert f.b_aide_undervolt.text() == "i"
    texte = f.b_aide_undervolt.explication.text()
    assert texte.count("\n\n") == len(accueil.AIDE_UNDERVOLT) - 1
    for mot in ("limite de puissance", "jeu léger", "un quart de fréquence"):
        assert mot in texte
    f.case_undervolt.click()
    assert f.undervolting
    f.changer_langue("en")
    try:
        assert f.case_undervolt.isChecked() and f.case_undervolt.text() == "Add undervolting"
    finally:
        f.changer_langue("fr")
    f.close()


@pytest.mark.parametrize("mode,attendu", [(Mode.OC, True), (Mode.UV, False)])
def test_la_case_arrive_jusqu_a_la_recherche(app, tmp_path, monkeypatch, mode, attendu):  # noqa: F811
    f, _ = fenetre(tmp_path)
    recues, travailleur = [], f.carte.travailleur
    monkeypatch.setattr(f.carte, "travailleur", lambda o, reprise: recues.append(o) or travailleur(o, reprise))
    f.case_undervolt.click()
    f.lancer(mode, duree=Duree.RAPIDE)
    attendre(app, f)
    assert [o.undervolting for o in recues] == [attendu] and f.resultat is not None
    f.close()
