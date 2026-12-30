"""Bouton « Pause » : la recherche s'arrête tout de suite (sans attendre la fin de l'essai en cours), l'avancée
est sauvegardée, on peut appliquer ce qui est déjà trouvé, puis reprendre là où elle en était pour aller plus loin.
Cartes simulées seulement : sur le vrai PC, à tester."""

from __future__ import annotations

import os
import time

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.journal import ContenuJournal, lire_journal
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Marque, Mode, Reglage
from gpu_tuner.moteur import MOTIF_PAUSE
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import a_un_cran_pres

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def pause_apres(n: int, phase: str | None = None):
    """« Pause » cliqué pendant le n-ième essai (ou le premier essai de cette phase) : en pleine charge."""
    def sur_session(s):
        vus = {"n": 0}
        avant = s.observateur

        def obs(type_, donnee):
            avant(type_, donnee)
            if type_ == "essai":
                vus["n"] += 1
                if (phase is None and vus["n"] >= n) or (phase is not None and donnee["phase"] == phase):
                    s.pause_demandee = True
        s.observateur = obs
    return sur_session


def test_pause_pendant_un_essai_immediate_puis_reprise(tmp_path):
    carte = creer_carte("nvidia", 3)
    opts = Options(mode=Mode.OC, duree=Duree.RAPIDE)
    res, _ = rechercher_en_simulation(carte, tmp_path, opts, sur_session=pause_apres(5))
    assert res.statut == "pause", (res.statut, res.motif)
    assert carte.reglage == carte.origine and res.origine_remise
    j = lire_journal(tmp_path / "essais.jsonl")
    # L'essai en cours est clos tout de suite (non concluant, empêché) : aucun essai ouvert, rien d'instable.
    assert ContenuJournal.essais_ouverts(j.chaine_de_reprise()) == []
    dernier = [e for e in j.entrees if e["type"] == "verdict"][-1]
    assert dernier["essai"] == 5 and dernier["verdict"] == "non concluant" and dernier["environnement"]
    assert dernier["motifs"] == [MOTIF_PAUSE]
    assert j.etat_derniere_session() == "pause"

    suite, _ = rechercher_en_simulation(carte, tmp_path, opts, reprise=True, confirmer_reprise=lambda: True)
    assert suite.statut == "valide", (suite.statut, suite.motif)
    refaits = [e for e in suite.historique if e.numero > 5]
    assert refaits and refaits[0].reglage == Reglage(dernier["reglage"])  # l'essai interrompu est refait
    # Même résultat qu'une recherche jamais interrompue, au bruit de mesure près.
    seul, _ = rechercher_en_simulation(creer_carte("nvidia", 3), tmp_path / "seul", opts)
    assert a_un_cran_pres(suite.final, seul.final)


def test_pause_pendant_la_validation_longue(tmp_path):
    """Une validation dure jusqu'à 1 h : la pause ne l'attend plus."""
    carte = creer_carte("nvidia", 3)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      sur_session=pause_apres(0, phase="validation"))
    assert res.statut == "pause" and carte.reglage == carte.origine
    validations = [e for e in res.historique if e.phase == "validation"]
    assert len(validations) == 1 and validations[0].motifs == [MOTIF_PAUSE]
    p = resultats.recherche_en_pause(tmp_path)
    assert p is not None and p.mode == Mode.OC and p.duree == Duree.RAPIDE and p.meilleur is not None


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("mode", list(Mode))
def test_meilleur_deja_trouve_applicable(tmp_path, marque, mode):
    """Le meilleur réglage déjà trouvé respecte les sécurités : la garde l'applique et le relit."""
    from gpu_tuner.interface.cli import carte_pour
    from gpu_tuner.materiel.simulation import pilote_pour

    scenario = "nvidia-rtx50" if marque == "nvidia" else "amd"
    carte = carte_pour(tmp_path, scenario, 1)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE),
                                      sur_session=pause_apres(4))
    carte.sauvegarder()
    assert res.statut == "pause", (res.statut, res.motif)
    p = resultats.recherche_en_pause(tmp_path)
    assert p is not None and p.mode == mode and p.essais >= 3
    if p.meilleur is None:
        return  # rien de mieux que l'origine après 4 essais : possible (le bouton est alors grisé)
    assert p.meilleur != Reglage(carte.origine)
    pilote = pilote_pour(carte_pour(tmp_path, None, None))
    ok, motif = resultats.appliquer_personnalise(pilote, tmp_path, p.meilleur.en_dict())
    assert ok, motif
    assert dict(carte_pour(tmp_path, None, None).reglage) == p.meilleur.en_dict()
    ok, _ = resultats.revenir_origine(pilote_pour(carte_pour(tmp_path, None, None)), tmp_path)
    assert ok


REF = {"score": 100.0, "t": 0.01, "puissance_w": 200.0, "temp_max_gpu": 60.0}
ORIGINE = Reglage(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=0, limite_puissance_w=250)


def v(n, score, watts, verdict="stable", phase="gros", temp=None, **r):
    return {"type": "verdict", "essai": n, "verdict": verdict, "phase": phase, "score": score,
            "puissance_w": watts, "temp_max": temp, "reglage": ORIGINE.avec(**r).en_dict()}


def test_le_dernier_stable_est_applique_jamais_un_instable():
    """Demande de l'utilisateur : en arrêtant tôt, on applique le DERNIER réglage stable ; un réglage vu
    instable est écarté, même s'il a tenu une autre fois. Puis les marges de fin de recherche."""
    o = ORIGINE
    verdicts = [v(1, 103, 230, decalage_gpu_mhz=75), v(2, 105, 240, decalage_gpu_mhz=150),
                v(3, 106, 245, "instable", decalage_gpu_mhz=225),
                v(4, 104, 241, decalage_gpu_mhz=165),  # dernier stable, même si +150 a un meilleur score
                v(5, 107, 244, decalage_gpu_mhz=180), v(6, 101, 244, "instable", "fin", decalage_gpu_mhz=180)]
    assert resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, REF, o, verdicts) == o.avec(decalage_gpu_mhz=150)
    etapes = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, o, verdicts)
    assert [e.mesure["decalage_gpu_mhz"] for e in etapes] == [75, 150, 165]  # +180 écarté : vu instable
    # Un essai interrompu par un plantage (récupération) compte comme instable.
    recup = [*verdicts[:4], {"type": "recuperation", "essai": 7, "reglage": o.avec(decalage_gpu_mhz=165).en_dict(),
                             "verdict": "instable"}]
    assert resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, REF, o, recup) == o.avec(decalage_gpu_mhz=135)
    assert resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, REF, o, verdicts[2:3]) is None


def test_but_du_mode_et_validation():
    """Mode 2 : jamais au-delà de la consommation d'origine + 3 % ; mode 3 : jamais au-delà de la perte
    tolérée. Un réglage qui a tenu la validation a déjà ses marges : appliqué tel quel."""
    o = ORIGINE
    verdicts = [v(1, 102, 201, decalage_gpu_mhz=150, plafond_gpu_mhz=2700),
                v(2, 103, 230, decalage_gpu_mhz=180, plafond_gpu_mhz=2700),  # trop de watts pour le mode 2
                v(3, 99.0, 170, decalage_gpu_mhz=150, plafond_gpu_mhz=2400),
                v(4, 90.0, 150, decalage_gpu_mhz=150, plafond_gpu_mhz=2100)]  # perd 10 % : trop pour le mode 3
    assert resultats.meilleur_trouve(Mode.OC_UV, Marque.NVIDIA, REF, o, verdicts[:2]) == o.avec(
        decalage_gpu_mhz=135, plafond_gpu_mhz=2700)
    assert resultats.meilleur_trouve(Mode.UV, Marque.NVIDIA, REF, o, verdicts) == o.avec(
        decalage_gpu_mhz=135, plafond_gpu_mhz=2400)
    valide = [*verdicts[:1], v(5, 102, 200, phase="validation", decalage_gpu_mhz=135, plafond_gpu_mhz=2700)]
    assert resultats.meilleur_trouve(Mode.OC_UV, Marque.NVIDIA, REF, o, valide) == o.avec(
        decalage_gpu_mhz=135, plafond_gpu_mhz=2700)  # pas de seconde marge


def test_gains_mesures_sur_plusieurs_essais():
    """Les gains affichés sont la moyenne des essais stables de ce réglage, écrits en mots prudents."""
    o = ORIGINE
    verdicts = [v(1, 103.0, 230, temp=64, decalage_gpu_mhz=150),
                v(2, 105.0, 236, phase="fin", temp=66, decalage_gpu_mhz=150)]
    e = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, o, verdicts)[-1]
    assert e.essais == 2 and e.perf_pct == pytest.approx(4.0) and e.watts == pytest.approx(33.0)
    assert e.degres == pytest.approx(5.0)
    assert e.gains() == ("environ +4\u00a0% de performances, environ +35\u00a0W, environ +5\u00a0°C, "
                         "ventilateurs sans doute plus audibles")


def test_revenir_origine_sans_profil(tmp_path):
    """Corrigé : « Revenir aux réglages d'origine » sans aucun réglage appliqué avant plantait (else perdu)."""
    from gpu_tuner.interface.cli import carte_pour
    from gpu_tuner.materiel.simulation import pilote_pour

    carte_pour(tmp_path, "nvidia-rtx50", 1).sauvegarder()
    ok, motif = resultats.revenir_origine(pilote_pour(carte_pour(tmp_path, None, None)), tmp_path)
    assert ok, motif


@pytest.fixture
def app():
    from PySide6 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_mes_resultats_appliquer_puis_reprendre(app, tmp_path):
    """« Mes résultats » : panneau « Recherche en pause » avec les gains mesurés ; « Appliquer ce qui est déjà
    trouvé » (avertissement qui montre le réglage et ses gains, puis directement, ou fenêtre préremplie) ;
    « Reprendre la recherche » remet l'origine et repart du point sauvegardé."""
    from gpu_tuner.interface.accueil import ATTENTION_TROUVE, FenetreAccueil, resume_reglage
    from gpu_tuner.interface.cartes import GRAINE_DEMO, SCENARIO_DEMO, CarteDemo
    from gpu_tuner.interface.cli import carte_pour

    dossier = tmp_path / "d"
    dossier.mkdir()
    carte = carte_pour(dossier, SCENARIO_DEMO, GRAINE_DEMO)
    res, _ = rechercher_en_simulation(carte, dossier, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      sur_session=pause_apres(6))
    carte.sauvegarder()
    assert res.statut == "pause"
    pause = resultats.recherche_en_pause(dossier)
    assert pause is not None and pause.meilleur is not None

    vus: list[tuple[str, str]] = []
    saisies: list[dict] = []
    # annulé ; « Modifier les valeurs avant… » puis « Non, seulement maintenant » ; « Appliquer ce réglage »
    # puis « Oui, à chaque démarrage »
    reponses = iter([None, 1, 1, 0, 0])

    def choisir(titre, texte, options):
        vus.append((titre, texte))
        return next(reponses)

    def saisir(plages, proposees):
        saisies.append(proposees)
        return {**proposees, "decalage_gpu_mhz": 30}

    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=choisir,
                       informer=lambda t, x: vus.append((t, x)), saisir=saisir, carte=CarteDemo(dossier))
    f.afficher_resultats()
    assert f.panneau_pause is not None and f.b_appliquer_trouve.isEnabled() and f.b_reprendre.isEnabled()
    trouve = pause.trouve
    assert "Mesuré pendant" in f.gains_pause.text() and trouve.gains() in f.gains_pause.text()

    f.appliquer_trouve(pause)  # annulé : rien n'est écrit
    titre, texte = vus[0]
    assert titre == "Attention : test long pas encore fait" and ATTENTION_TROUVE in texte
    assert trouve.gains() in texte and resume_reglage(trouve.reglage) in texte
    assert not resultats.reglage_applique(dossier) and not saisies

    f.appliquer_trouve(pause)  # « Modifier les valeurs avant… » : fenêtre préremplie, valeur changée
    assert saisies[0] == pause.meilleur.en_dict()
    assert carte_pour(dossier, None, None).reglage["decalage_gpu_mhz"] == 30

    f.appliquer_trouve(pause)  # « Appliquer ce réglage » : directement, sans la fenêtre
    assert len(saisies) == 1
    assert dict(carte_pour(dossier, None, None).reglage) == pause.meilleur.en_dict()
    assert any("disparaîtra au prochain redémarrage" in x for _, x in vus)
    assert vus[-2][0] == "Au démarrage de Windows" and "remis à chaque démarrage" in vus[-1][1]
    assert resultats.au_demarrage(dossier) and f.case_demarrage.isChecked()

    avant = max(e["essai"] for e in lire_journal(dossier / "essais.jsonl").entrees if e["type"] == "verdict")
    f.b_reprendre.click()  # depuis « Mes résultats » : l'onglet de la recherche s'affiche, Pause et Arrêter actifs
    assert f.onglets.currentWidget() is f.pages and f.pages.currentWidget() is f._defil[f.page_recherche]
    assert f.b_arreter.isEnabled() and f.b_pause.isEnabled() and not f.onglets.tabBar().isEnabled()
    assert f.titre_recherche.text().startswith("Reprise : ")
    # Les réglages stables déjà trouvés, avec leurs chiffres exacts, dès le début de la reprise.
    assert not f.cadre_stables.isHidden() and "AVANT LA PAUSE" in f.titre_stables.text()
    assert resume_reglage(trouve.mesure) in f.stables.text() and trouve.precis() in f.stables.text()
    t0 = time.time()
    while f.resultat is None and time.time() - t0 < 60:
        app.processEvents()
        time.sleep(0.01)
    f.fil.wait(5000)
    app.processEvents()
    assert f.resultat.statut == "valide", (f.resultat.statut, f.resultat.motif)
    j = lire_journal(dossier / "essais.jsonl")
    debut = [e for e in j.entrees if e["type"] == "debut_session"][-1]
    assert debut["reprise"] is True and debut["duree"] == Duree.RAPIDE.value
    # Les essais d'avant la pause ne sont pas refaits : la numérotation continue.
    assert min(e.numero for e in f.resultat.historique if e.numero > avant) == avant + 1
    c = carte_pour(dossier, None, None)
    assert c.reglage == c.origine
    # La reprise a remis l'origine sans décocher « Garder mon réglage après un redémarrage ».
    assert resultats.preference_demarrage(dossier) and not resultats.reglage_applique(dossier)
    assert f.case_demarrage.isChecked()
    # À la fin aussi : la liste reste, avec le réglage retenu par le test long.
    fin = resultats.avancee_recherche(dossier)
    assert fin is not None and fin.etapes[-1].test_long
    assert "PENDANT CETTE RECHERCHE" in f.titre_stables.text() and fin.etapes[-1].precis() in f.stables.text()
    assert "test long réussi : le réglage retenu" in f.stables.text()
    f.afficher_resultats()
    assert f.panneau_pause is None


def test_liste_des_stables_en_direct(app, tmp_path):
    """Pendant la recherche, la liste des réglages stables se met à jour à chaque verdict (chiffres exacts) ;
    rien n'est montré pour une revalidation."""
    from gpu_tuner.interface.accueil import FenetreAccueil, texte_stables
    from gpu_tuner.interface.cartes import CarteDemo

    dossier = tmp_path / "d"
    dossier.mkdir()
    f = FenetreAccueil(dossier, confirmer=lambda t: True, carte=CarteDemo(dossier))
    textes: list[str] = []
    f.lancer(Mode.OC, duree=Duree.RAPIDE)
    assert f.cadre_stables.isHidden()  # rien d'une ancienne recherche au départ
    t0 = time.time()
    while f.resultat is None and time.time() - t0 < 60:
        app.processEvents()
        if f.stables.text() and (not textes or textes[-1] != f.stables.text()):
            textes.append(f.stables.text())
        time.sleep(0.005)
    f.fil.wait(5000)
    app.processEvents()
    assert f.resultat.statut == "valide"
    assert len(textes) >= 2 and "score" in f.stables.text()
    assert f.stables.text() == texte_stables(resultats.avancee_recherche(dossier))


def test_case_recherche_rapide(app, tmp_path):
    """Décochée au départ ; cochée, elle change la durée annoncée et celle de la recherche, et reste si la langue
    change. Une reprise garde la durée de la recherche en pause."""
    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.interface.cartes import CarteDemo

    dossier = tmp_path / "d"
    dossier.mkdir()
    demandes: list[str] = []
    options: list = []
    f = FenetreAccueil(dossier, confirmer=lambda t: bool(demandes.append(t)) or True, carte=CarteDemo(dossier))
    normale = f.durees[Mode.UV].text()
    assert not f.case_rapide.isChecked() and "3 à 5 h" in normale
    f.case_rapide.setChecked(True)
    assert "1 h 30 à 3 h 30" in f.durees[Mode.UV].text()
    f._construire()
    f.afficher_accueil()
    assert f.case_rapide.isChecked() and "1 h 30 à 3 h 30" in f.durees[Mode.UV].text()

    class Vu(Exception):
        pass

    def travailleur(opts, reprise=False):
        options.append(opts)
        raise Vu

    f.carte.travailleur = travailleur
    for duree, attendue in ((None, Duree.RAPIDE), (Duree.NORMALE, Duree.NORMALE)):
        with pytest.raises(Vu):
            f.lancer(Mode.UV, duree=duree)
        assert options[-1].duree == attendue
    assert "1 h 30 à 3 h 30" in demandes[0] and "3 à 5 h" in demandes[1]
    f.case_rapide.setChecked(False)
    assert f.durees[Mode.UV].text() == normale


def test_chiffres_precis_des_etapes():
    """Score moyen, score d'origine, watts et degrés exacts, avec l'écart ; ±0 quand rien ne change."""
    e = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, ORIGINE, [
        v(1, 103.0, 236, "stable", "gpu", 66, decalage_gpu_mhz=60),
        v(2, 101.0, 224, "stable", "gpu", 64, decalage_gpu_mhz=60)])[-1]
    assert e.essais == 2 and e.score == 102 and e.score_origine == REF["score"]
    assert e.precis() == ("score 102 (origine 100, +2,0\u00a0%) · 230\u00a0W (+30\u00a0W) · 65\u00a0°C (+5\u00a0°C) · "
                          "2 essais")
    assert resultats.signe_precis(0.04, 0) == "±0" and resultats.signe_precis(-2.26) == "−2,3"



def test_reglage_applique_pendant_la_pause_remis_au_demarrage(tmp_path):
    """Recherche en pause (origine remise et relue), réglage déjà trouvé appliqué et case « Garder après un
    redémarrage » cochée : la tâche de démarrage le remet. Pas après un plantage, ni si la recherche a été
    interrompue par un plantage (pas une pause)."""
    from gpu_tuner.interface.materiel import demarrage_dans
    from gpu_tuner.materiel.simulation import pilote_pour

    carte = creer_carte("nvidia", graine=3)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      sur_session=pause_apres(8))
    assert res.statut == "pause"
    trouve = resultats.recherche_en_pause(tmp_path).trouve
    assert trouve is not None
    p = pilote_pour(carte)
    ok, motif = resultats.appliquer_personnalise(p, tmp_path, trouve.reglage.en_dict())
    assert ok, motif
    resultats.noter_demarrage(tmp_path, True)
    assert lire_journal(tmp_path / "essais.jsonl").pause_propre()

    origine = Reglage(resultats._profil(tmp_path)["origine"])
    garde = resultats._garde(p, "personnalise", origine)
    garde.restaurer("redémarrage simulé")  # le redémarrage efface les réglages NVIDIA
    assert demarrage_dans(tmp_path, p, arret_anormal=False) == 0
    lu = p.lire_reglage()
    assert all(lu[k] == v for k, v in trouve.reglage.items() if k != "plafond_gpu_mhz")

    garde.restaurer("redémarrage simulé")
    assert demarrage_dans(tmp_path, p, arret_anormal=True) == 3  # après un plantage : rien n'est remis
    assert p.lire_reglage()["decalage_gpu_mhz"] == origine["decalage_gpu_mhz"]


def test_pause_propre_seulement_si_origine_remise():
    j = ContenuJournal()
    j.entrees = [{"type": "debut_session", "mode": "oc"}, {"type": "pause", "origine_remise": True}]
    assert j.pause_propre() and j.recherche_en_cours()
    j.entrees[-1]["origine_remise"] = False
    assert not j.pause_propre()
    j.entrees[-1] = {"type": "verdict", "essai": 3}  # plantage pendant la recherche : pas une pause
    assert not j.pause_propre()
