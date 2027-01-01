"""Carte refroidie, ventilateurs à fond, avant les tests de performance de la fin (avant tous si la case de l'accueil est
cochée), et avant chaque étape des tests des ventilateurs (demandes de l'utilisateur, 01/01/2027). Sur la vraie carte : à
tester sur le PC."""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from gpu_tuner import config, resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import materiel as reel
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Mode, TypeCharge
from gpu_tuner.moteur import Session
from gpu_tuner.optimiser_ventilateurs import TestsVentilateurs
from gpu_tuner.rapport.rapport import construire, ecrire, en_html, exporter_anonyme
from gpu_tuner.securite import ventilateurs as sven
from gpu_tuner.securite import ventilateurs_amd as amd
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_accueil import app  # noqa: F401
from tests.test_optimiser_ventilateurs import IMPOSER, essais_pour
from tests.test_recherche_reelle import arguments, lancer, preparer
from tests.test_ventilateurs import programme  # noqa: F401
from tests.verifications_sim import avec_reglage, problemes

RENDRE = "nvmlDeviceSetDefaultFanSpeed_v2"
FROIDE_C = config.REFROIDIE_C + 1  # la carte donne une température arrondie
RAPIDE = Options(mode=Mode.OC, duree=Duree.RAPIDE, refroidir=True)


def a_fond(carte):
    return carte.ventilateur == 100 or bool(carte.courbe) and min(v for _, v in carte.courbe) == 100


def espionner(monkeypatch, classe, carte):
    """Au départ de chaque charge : laquelle, sa durée demandée, la température, la vitesse imposée, et si c'est à fond."""
    vus, avant = [], classe.executer_charge

    def executer(self, charge, duree, index_outil=0):
        vus.append(SimpleNamespace(charge=charge, duree=duree, t=carte.temperature, vitesse=carte.ventilateur,
                                   a_fond=a_fond(carte), phase=getattr(self, "phase_vue", "")))
        return avant(self, charge, duree, index_outil)
    monkeypatch.setattr(classe, "executer_charge", executer)
    return vus


# ---------------------------------------------------------------- recherche
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("mode", list(Mode))
def test_case_cochee_chaque_score_part_d_une_carte_froide(tmp_path, monkeypatch, marque, mode):
    carte, signes, etats = creer_carte(marque, 2, proba_redemarrage=0.0), [], []
    vus = espionner(monkeypatch, Session, carte)
    res, _ = rechercher_en_simulation(
        carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE, refroidir=True),
        battement=lambda: signes.append(a_fond(carte)),
        observateur=lambda evt, d: etats.append(d) if evt == "refroidissement" else None)
    assert res.statut == "valide" and not a_fond(carte) and carte.reglage == carte.origine
    scores = [x.t for x in vus if x.charge == TypeCharge.SCORE and not x.duree]
    assert len(scores) > 10 and max(scores) < FROIDE_C
    assert not any(x.a_fond for x in vus)  # aucun test, d'aucune sorte, ne se fait ventilateurs à fond
    assert any(x.t > FROIDE_C for x in vus if x.charge == TypeCharge.SCORE and x.duree)  # validation : à chaud
    assert any(signes)  # le signal de vie continue pendant le refroidissement
    assert etats and etats == [True, False] * (len(etats) // 2)


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("mode", list(Mode))
def test_case_decochee_seulement_la_comparaison_de_la_fin(tmp_path, monkeypatch, marque, mode):
    """Réglage trouvé : l'origine puis ce réglage sont mesurés l'un après l'autre, carte refroidie. Rien au début."""
    carte, etapes = creer_carte(marque, 2, proba_redemarrage=0.0), []
    vus = espionner(monkeypatch, Session, carte)
    tentative, origine = Session._tentative, Session._charges_origine

    def noter_phase(self, reglage, phase, minimum):
        self.phase_vue = phase
        return tentative(self, reglage, phase, minimum)

    def noter_origine(self, chauffe, n, fin=False):
        avant, self.phase_vue = getattr(self, "phase_vue", ""), "origine, fin" if fin else "origine, début"
        try:
            return origine(self, chauffe, n, fin)
        finally:
            self.phase_vue = avant
    monkeypatch.setattr(Session, "_tentative", noter_phase)
    monkeypatch.setattr(Session, "_charges_origine", noter_origine)
    res, s = rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE),
                                      observateur=lambda evt, d: etapes.append(evt))
    assert res.statut == "valide" and not a_fond(carte) and not any(x.a_fond for x in vus)
    scores = [x for x in vus if x.charge == TypeCharge.SCORE]
    for phase in ("origine, fin", "mesure"):
        a_froid = [x.t for x in scores if x.phase == phase]
        assert len(a_froid) >= 3 and max(a_froid) < FROIDE_C
    assert scores[0].phase == "origine, début"
    assert min(x.t for x in scores if x.phase not in ("origine, fin", "mesure")) > FROIDE_C  # début, montée, validation
    assert "refroidissement" not in etapes[:etapes.index("essai")]  # aucun bruit au début
    for e in s.historique:  # un score à froid n'est comparé qu'à l'origine à froid ; les autres, jamais
        assert (e.origine_mesuree is not None) == (e.phase == "mesure")


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("case", [False, True])
def test_le_rapport_dit_ce_que_les_ventilateurs_ont_fait(tmp_path, marque, case):
    """L'utilisateur n'a rien à surveiller : tout est dans le rapport qu'il envoie (01/01/2027)."""
    carte = creer_carte(marque, 2, proba_redemarrage=0.0)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE, refroidir=case))
    vus = res.refroidissements
    assert {"origine", "mesure"} <= {r["phase"] for r in vus} and ("gros" in {r["phase"] for r in vus}) is case
    souffles = [r for r in vus if not r["raison"]]
    assert souffles and all(r["rendus"] and r["vitesse"] == 100 and r["a"] <= config.REFROIDIE_C < r["de"] and r["duree_s"] > 0
                            for r in souffles)
    assert {r["raison"] for r in vus} <= {"", "deja_froide"}
    _, page = ecrire(res, tmp_path)
    exporter_anonyme(tmp_path)
    for f in (page, tmp_path / "rapport_anonyme.html"):
        texte = f.read_text(encoding="utf-8")
        assert "Carte refroidie avant les tests de performances" in texte and texte.count("→") == len(vus)


@pytest.mark.parametrize(("cas", "raison"), [
    ("fixes", "pas réglables sur cette carte"), ("refus", "refusé par la carte"),
    ("autre logiciel", "réglés par un autre logiciel")])
def test_le_rapport_dit_pourquoi_ca_n_a_pas_souffle(tmp_path, cas, raison):
    carte = creer_carte("nvidia", 2, proba_redemarrage=0.0, proba_plantage_outil_seul=1.0)
    if cas == "fixes":
        carte.params["ventilateurs_fixes"] = True
    elif cas == "refus":
        carte.pannes.refus = {IMPOSER: 0}
    else:
        carte.ventilateur = 55
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    assert res.statut == "valide" and all(r["raison"] and r["vitesse"] is None for r in res.refroidissements)
    assert raison in en_html(construire(res))


def test_rapport_apres_une_pause_et_ligne_abimee(tmp_path):
    """Les refroidissements d'avant la pause sont gardés ; une ligne abîmée du journal est ignorée."""
    carte, sessions = creer_carte("nvidia", 2, proba_redemarrage=0.0), []

    def pause(evt, d):
        if evt == "verdict" and d.phase == "mesure":
            sessions[-1].pause_demandee = True
    o = Options(mode=Mode.OC, duree=Duree.RAPIDE)
    res, _ = rechercher_en_simulation(carte, tmp_path, o, sur_session=sessions.append, observateur=pause)
    avant = list(res.refroidissements)
    assert res.statut == "pause" and len(avant) >= 6
    with (tmp_path / "essais.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"n": 99999, "type": "info", "cle": "refroidissement", "valeur": {"phase": 3}}) + "\n")
    res, _ = rechercher_en_simulation(carte, tmp_path, o, reprise=True)
    assert res.statut == "valide" and res.refroidissements[:len(avant)] == avant


def test_piece_chaude(tmp_path):
    """La carte ne peut pas descendre à 40 °C : on n'attend pas pour rien."""
    carte, durees, debut = creer_carte("nvidia", 2, t_amb=40.0), [], [0.0]

    def observer(evt, donnee):
        if evt == "refroidissement" and donnee:
            debut[0] = carte.t
        elif evt == "refroidissement":
            durees.append(carte.t - debut[0])

    res, _ = rechercher_en_simulation(carte, tmp_path, RAPIDE, observateur=observer)
    assert res.statut == "valide" and durees and max(durees) < config.REFROIDIR_MAX_S


def test_pause_pendant_le_refroidissement(tmp_path):
    carte, sessions = creer_carte("nvidia", 2, proba_redemarrage=0.0), []

    def battement():
        if a_fond(carte) and carte.reglage != carte.origine:
            sessions[-1].pause_demandee = True

    res, s = rechercher_en_simulation(carte, tmp_path, RAPIDE, sur_session=sessions.append, battement=battement)
    assert res.statut == "pause" and res.origine_remise and carte.reglage == carte.origine and carte.ventilateur == -1
    assert s.historique[-1].environnement  # l'essai sera refait, le réglage n'est pas accusé
    assert rechercher_en_simulation(carte, tmp_path, RAPIDE, reprise=True)[0].statut == "valide"


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_carte_muette_pendant_le_refroidissement(tmp_path, marque):
    carte = creer_carte(marque, 2)

    def battement():
        if a_fond(carte):
            carte.pannes.capteurs_muets_apres_lectures = 1

    res, _ = rechercher_en_simulation(carte, tmp_path, RAPIDE, battement=battement)
    assert res.origine_remise and "ne répond plus" in res.motif and not a_fond(carte)


@pytest.mark.parametrize("cas", ["fixes", "refus", "autre logiciel"])
def test_ventilateurs_non_reglables_la_recherche_continue(tmp_path, cas):
    carte = creer_carte("nvidia", 2, proba_redemarrage=0.0, proba_plantage_outil_seul=1.0)
    if cas == "fixes":
        carte.params["ventilateurs_fixes"] = True
    elif cas == "refus":
        carte.pannes.refus = {IMPOSER: 0}
    else:
        carte.ventilateur = 55
    res, _ = rechercher_en_simulation(carte, tmp_path, RAPIDE)
    assert res.statut == "valide"
    assert carte.ventilateur == (55 if cas == "autre logiciel" else -1)  # celui d'un autre logiciel : jamais touché


def reprendre(tmp_path, avant, apres, changer=lambda ligne: None):
    """Recherche mise en pause après son premier essai avec la case `avant`, puis reprise avec la case `apres` : la montée
    qui suit est-elle refroidie ? La comparaison de la fin l'est toujours."""
    carte, sessions, froids, phase = creer_carte("nvidia", 2, proba_redemarrage=0.0), [], [], [""]

    def pause(evt, _):
        if evt == "verdict":
            sessions[-1].pause_demandee = True

    def noter(evt, d):
        if evt == "essai":
            phase[0] = d["phase"]
        elif evt == "refroidissement" and d:
            froids.append(phase[0])

    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE, refroidir=avant),
                                      sur_session=sessions.append, observateur=pause)
    assert res.statut == "pause"
    fichier = tmp_path / "essais.jsonl"
    lignes = [json.loads(x) for x in fichier.read_text(encoding="utf-8").splitlines()]
    for ligne in lignes:
        changer(ligne)
    fichier.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes), encoding="utf-8")
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE, refroidir=apres), reprise=True,
                                      observateur=noter)
    assert res.statut == "valide" and "mesure" in froids and res.mesure_finale.origine_mesuree
    partout = "fin" in froids
    assert lire_journal(fichier).du_type("debut_session")[-1]["refroidir"] is partout
    return partout


@pytest.mark.parametrize("avant", [True, False])
@pytest.mark.parametrize("apres", [True, False, None])
def test_reprise_c_est_la_case_d_aujourd_hui_qui_decide(tmp_path, avant, apres):
    """Cochée, pause, décochée, « LANCER » : la carte soufflait encore à chaque test (démo 29, vu par l'utilisateur). None :
    personne n'a choisi (reprise automatique après un plantage), la recherche continue comme elle était."""
    assert reprendre(tmp_path, avant, apres) is (avant if apres is None else apres)


@pytest.mark.parametrize("apres", [True, False, None])
def test_reprise_d_une_recherche_d_une_ancienne_version(tmp_path, apres):
    assert reprendre(tmp_path, False, apres, lambda x: x.pop("refroidir", None)) is bool(apres)  # démo 25 et avant


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_case_changee_les_essais_faits_sont_gardes(tmp_path, marque, mode):
    """Une carte froide va plus vite : chaque essai d'avant garde son écart avec sa propre référence. Deux changements de
    suite, et « Appliquer ce qui est déjà trouvé » juste à chaque pause."""
    carte, sessions, essais = creer_carte(marque, 3, proba_redemarrage=0.0), [], []

    def pause(evt, d):
        if evt == "essai":
            essais.append((d["reglage"].cle(), d["phase"]))
        elif evt == "verdict" and sum(e.verdict.value != "non concluant" for e in sessions[-1].historique) >= 2 * len(sessions):
            sessions[-1].pause_demandee = len(sessions) < 3

    for case in (True, False, True):
        res, s = rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE, refroidir=case),
                                          reprise=bool(sessions), sur_session=sessions.append, observateur=pause)
        assert res.statut == ("pause" if len(sessions) < 3 else "valide"), res.motif
        if len(sessions) < 3:
            p = resultats.recherche_en_pause(tmp_path)
            assert p.refroidir is case and p.essais == len(s.historique)
            for e in p.etapes:  # un gain calculé contre l'autre référence serait faux de 1 à 2 %
                vrai = avec_reglage(carte, e.mesure.en_dict(), carte.score_vrai) / avec_reglage(carte, carte.origine, carte.score_vrai)
                assert abs(e.perf_pct - 100 * (vrai - 1)) < 1.2
    courts = [x for x in essais if x[1] in ("gros", "fin", "vram_courte")]
    assert len(courts) == len(set(courts))  # aucun essai fait deux fois
    refs = [e["reference"]["score"] for e in lire_journal(tmp_path / "essais.jsonl").du_type("reference")]
    assert len(refs) == 2  # à froid, puis à chaud ; la troisième fois, la première ressert
    assert problemes(carte, mode, res.final.en_dict()) == []


def test_report_exact_sur_la_nouvelle_reference(tmp_path):
    carte, sessions = creer_carte("nvidia", 3, proba_redemarrage=0.0), []

    def pause(evt, _):
        if evt == "verdict":
            sessions[-1].pause_demandee = True
    _, s = rechercher_en_simulation(carte, tmp_path, RAPIDE, sur_session=sessions.append, observateur=pause)
    avant, ref = s.historique[0], s.reference
    _, s = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE, refroidir=False), reprise=True)
    e = s.cache[s._cle(avant.reglage, avant.phase)]
    assert e.score == pytest.approx(avant.score * s.reference.score / ref.score) and e.score != avant.score
    assert e.puissance_w == pytest.approx(avant.puissance_w * s.reference.puissance_w / ref.puissance_w)
    assert s.historique[0].score == avant.score  # le rapport montre ce qui a été mesuré


def test_case_de_l_accueil_apres_une_pause(app, tmp_path):  # noqa: F811
    """La fenêtre rouverte montre la case comme la recherche en pause l'avait."""
    from gpu_tuner.interface.accueil import FenetreAccueil

    for case in (True, False):
        sessions = []

        def pause(evt, _, sessions=sessions):
            if evt == "verdict":
                sessions[-1].pause_demandee = True
        dossier = tmp_path / str(case)
        rechercher_en_simulation(creer_carte("nvidia", 2, proba_redemarrage=0.0), dossier,
                                 Options(mode=Mode.OC, duree=Duree.RAPIDE, refroidir=case), sur_session=sessions.append,
                                 observateur=pause)
        f = FenetreAccueil(dossier, confirmer=lambda t: True, informer=lambda t, x: None)
        assert f.case_refroidir.isChecked() is case
        f.close()


@pytest.mark.parametrize("apres", [True, False, None])
def test_reprise_d_une_recherche_des_demos_26_a_28(tmp_path, apres):
    """« refroidir » y veut dire « au début et à la fin » : la montée était à chaud, comme sa référence."""
    def changer(ligne):
        if ligne["type"] == "debut_session":
            ligne["refroidir"] = True
        elif ligne["type"] == "reference":
            ligne["reference"]["froide"] = {"score": 9e9, "puissance_w": 250.0, "freq_score": 2800.0, "tension_mv": None}
    assert reprendre(tmp_path, False, apres, changer) is bool(apres)


# ---------------------------------------------------------------- soufflerie et gardien
class Lien:
    def __init__(self, perdu_apres=10**9):
        self.reste, self.fins = perdu_apres, []

    def battement(self):
        self.reste -= 1
        if self.reste < 0:
            raise sven.GardienPerdu("gardien disparu")

    def terminer(self, rendus):
        self.fins.append(rendus)


def test_gardien_pret_avant_l_ecriture_et_arrete_apres():
    carte, lien, vus = creer_carte("nvidia", 2), Lien(), []

    def veilleur():
        vus.append(carte.ventilateur)
        return lien

    s = sven.Soufflerie(pilote_pour(carte), veilleur)
    assert s.commencer() and vus == [-1] and carte.ventilateur == 100
    s.battement()
    s.finir()
    s.finir()  # sans effet
    assert carte.ventilateur == -1 and lien.fins == [True]


def test_gardien_absent_ou_disparu():
    carte = creer_carte("nvidia", 2)

    def absent():
        raise sven.GardienPerdu("gardien absent")

    assert not sven.Soufflerie(pilote_pour(carte), absent).commencer() and not carte.appels_ecriture
    lien = Lien(perdu_apres=1)
    s = sven.Soufflerie(pilote_pour(carte), lambda: lien)
    assert s.commencer()
    s.battement()
    assert carte.ventilateur == 100
    s.battement()  # disparu : rendus aussitôt, sans attendre la fin du refroidissement
    assert carte.ventilateur == -1 and lien.fins == [True]


def test_ventilateurs_pas_rendus_le_gardien_insiste():
    carte, lien = creer_carte("nvidia", 2), Lien()
    s = sven.Soufflerie(pilote_pour(carte), lambda: lien)
    assert s.commencer()
    carte.pannes.refus = {RENDRE: 0}
    s.finir()
    assert s.a_rendre and lien.fins == [False]
    assert not s.commencer()  # toujours pas rendus : on n'impose rien de plus
    carte.pannes.refus = {}
    assert s.commencer()
    s.finir()
    assert carte.ventilateur == -1 and not s.a_rendre


def test_vrai_gardien(programme):  # noqa: F811
    _, c, _, _ = programme
    pilote = pilote_pour(c.vue_par_le_logiciel())

    def veilleur():
        lien = sven.LienGardien(0, arret_s=3.0)
        lien.demarrer()
        return lien

    s = sven.Soufflerie(pilote, veilleur)
    assert s.commencer() and c.ventilateur == 100
    processus, debut = s.lien.processus, time.monotonic()
    s.finir()
    assert c.ventilateur == -1 and processus.returncode == 0 and time.monotonic() - debut < 2
    assert s.commencer() and c.ventilateur == 100
    processus = s.lien.processus
    processus.stdin.close()  # comme si notre programme disparaissait : Windows ferme le tuyau
    assert c.suit(-1) and processus.wait(15) == 0
    pilote.fermer()


def test_amd_coupe_net_pendant_un_refroidissement(tmp_path):
    """Le PC plante ventilateurs à fond : AMD garde la courbe. Elle est retirée avant la suite de la recherche."""
    carte = creer_carte("amd", 2)
    pilote = pilote_pour(carte)
    assert sven.Soufflerie(pilote, lambda: amd.EssaisEnCours(tmp_path)).commencer()
    assert a_fond(carte) and (tmp_path / amd.FICHIER_ESSAIS).exists()
    assert amd.retirer_essais(pilote, tmp_path)
    assert pilote.ventilateurs().manuel is False and not (tmp_path / amd.FICHIER_ESSAIS).exists()


def test_recherche_sur_la_carte_imitee(tmp_path):
    carte, outils, m = preparer(tmp_path)
    carte.temperature = 60.0
    assert lancer(tmp_path, m, arguments(outils, "--refroidir")) == 0
    imposees = [v for f, v in carte.appels_ecriture if f == IMPOSER]
    assert imposees and set(imposees) == {100} and carte.ventilateur == -1


def test_gardien_de_la_vraie_recherche(tmp_path, monkeypatch):
    lances = []
    monkeypatch.setattr(sven.LienGardien, "demarrer", lambda self: lances.append((self.index, self.arret_s)))
    nvidia, radeon = pilote_pour(creer_carte("nvidia", 2)), pilote_pour(creer_carte("amd", 2))
    a = SimpleNamespace(sans_surveillant=False)
    assert isinstance(reel._veilleur(a, tmp_path, nvidia, 1)(), sven.LienGardien) and lances == [(1, 3.0)]
    assert isinstance(reel._veilleur(a, tmp_path, radeon, 0)(), amd.EssaisEnCours)
    assert reel._veilleur(SimpleNamespace(sans_surveillant=True), tmp_path, nvidia, 0) is None


# ---------------------------------------------------------------- tests des ventilateurs
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_chaque_etape_des_ventilateurs_part_de_froid(tmp_path, monkeypatch, marque):
    carte = creer_carte(marque, 2)
    t, paliers = essais_pour(tmp_path, carte)
    vus = espionner(monkeypatch, TestsVentilateurs, carte)
    t.optimiser()
    lourdes = [x for x in vus if x.charge == TypeCharge.LOURDE]
    assert len(lourdes) >= len(paliers) + 3 and max(x.t for x in lourdes) < FROIDE_C
    assert not any(x.a_fond for x in vus)  # jamais à fond pendant une mesure
    # Entre la charge lourde et les scores, rien ne refroidit : c'est la perte d'une carte chaude qui est cherchée.
    assert max(x.t for x in vus if x.charge == TypeCharge.SCORE) > config.REFROIDIE_C + 10
    if marque == "nvidia":  # la vitesse de chaque palier est bien remise après le refroidissement
        assert {p.vitesse for p in paliers} <= {x.vitesse for x in lourdes}


# ---------------------------------------------------------------- fenêtre
def test_la_fenetre_dit_pourquoi_ca_souffle(app, tmp_path):  # noqa: F811
    from gpu_tuner.interface.accueil import FenetreAccueil

    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, informer=lambda t, x: None)
    f._evenement("etape", "Montée par paliers")
    avant = f.etape.text()
    f._evenement("refroidissement", True)
    assert "refroidit" in f.etape.text() and "bruit" in f.etape.text()
    f._evenement("refroidissement", False)
    assert f.etape.text() == avant
    f.close()


def test_case_de_l_accueil(app, tmp_path):  # noqa: F811
    from gpu_tuner.interface.accueil import FenetreAccueil

    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, informer=lambda t, x: None)
    vues = []

    def travailleur(options, reprise):
        vues.append(options.refroidir)
        raise RuntimeError("pas de recherche dans ce test")
    f.carte.travailleur = travailleur
    assert not f.case_refroidir.isChecked()
    for coche in (False, True):
        f.case_refroidir.setChecked(coche)
        f.changer_langue("de")  # la fenêtre est refaite : la case garde son état
        f.changer_langue("fr")
        assert f.case_refroidir.isChecked() is coche
        for mode in Mode:
            with pytest.raises(RuntimeError):
                f.lancer(mode)
    assert vues == [False] * 3 + [True] * 3
    f.close()
