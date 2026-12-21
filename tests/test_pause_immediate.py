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
    # Même résultat qu'une recherche jamais interrompue.
    seul, _ = rechercher_en_simulation(creer_carte("nvidia", 3), tmp_path / "seul", opts)
    assert suite.final == seul.final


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


def test_meilleur_trouve_selon_le_mode():
    """Mode 1 : meilleur score ; mode 2 : même consommation ; mode 3 : la plus basse consommation sans perte ;
    puis les marges de fin de recherche."""
    ref = {"score": 100.0, "t": 0.01, "puissance_w": 200.0}
    o = Reglage(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=0, limite_puissance_w=250)

    def v(n, score, watts, **r):
        return {"type": "verdict", "essai": n, "verdict": "stable", "phase": "gros", "score": score,
                "puissance_w": watts, "reglage": o.avec(**r).en_dict()}

    verdicts = [v(1, 103, 230, decalage_gpu_mhz=150), v(2, 105, 240, decalage_gpu_mhz=300),
                v(3, 102, 201, decalage_gpu_mhz=150, plafond_gpu_mhz=2700),
                v(4, 99.0, 170, decalage_gpu_mhz=150, plafond_gpu_mhz=2400),
                v(5, 90.0, 150, decalage_gpu_mhz=150, plafond_gpu_mhz=2100),
                {**v(6, 110, 250, decalage_gpu_mhz=450), "verdict": "instable"}]
    oc = resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, ref, o, verdicts)
    assert oc == o.avec(decalage_gpu_mhz=285)  # +300 stable, moins la marge de 15 MHz
    assert resultats.meilleur_trouve(Mode.OC_UV, Marque.NVIDIA, ref, o, verdicts) == o.avec(
        decalage_gpu_mhz=135, plafond_gpu_mhz=2700)
    assert resultats.meilleur_trouve(Mode.UV, Marque.NVIDIA, ref, o, verdicts) == o.avec(
        decalage_gpu_mhz=135, plafond_gpu_mhz=2400)  # 2100 MHz perd 10 % : trop
    assert resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, ref, o, verdicts[5:]) is None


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
    """« Mes résultats » : panneau « Recherche en pause » ; « Appliquer ce qui est déjà trouvé » (fenêtre
    préremplie, avertissement) ; « Reprendre la recherche » remet l'origine et repart du point sauvegardé."""
    from gpu_tuner.interface.accueil import ATTENTION_TROUVE, FenetreAccueil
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

    def saisir(plages, proposees):
        saisies.append(proposees)
        return proposees

    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: vus.append((t, x)) or 0,
                       informer=lambda t, x: vus.append((t, x)), saisir=saisir, carte=CarteDemo(dossier))
    f.afficher_resultats()
    assert f.panneau_pause is not None and f.b_appliquer_trouve.isEnabled() and f.b_reprendre.isEnabled()

    f.appliquer_trouve(pause)
    assert {k: v for k, v in saisies[0].items()} == pause.meilleur.en_dict()  # fenêtre préremplie
    assert ("Attention : test long pas encore fait", ATTENTION_TROUVE) in vus
    assert dict(carte_pour(dossier, None, None).reglage) == pause.meilleur.en_dict()
    assert any("jusqu'au prochain redémarrage" in x for _, x in vus)

    avant = max(e["essai"] for e in lire_journal(dossier / "essais.jsonl").entrees if e["type"] == "verdict")
    f.reprendre(pause)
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
    f.afficher_resultats()
    assert f.panneau_pause is None
