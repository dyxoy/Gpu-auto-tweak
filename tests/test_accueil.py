"""Interface pour débutants (SPEC.md §15 bis) : résultats par mode, appliquer, pilote mis à jour, accueil."""

import json
import os
import time

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface.cli import carte_pour
from gpu_tuner.materiel.simulation import pilote_pour
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SCENARIO, GRAINE = "nvidia-rtx50", 1


def chercher(dossier, mode):
    carte = carte_pour(dossier, SCENARIO, GRAINE)
    res, _ = rechercher_en_simulation(carte, dossier, Options(mode=mode, duree=Duree.RAPIDE))
    carte.sauvegarder()
    assert res.statut == "valide", res.motif
    return res


def test_un_resultat_par_mode_garde_les_autres(tmp_path):
    chercher(tmp_path, Mode.OC)
    chercher(tmp_path, Mode.UV)
    connus = resultats.lire(tmp_path)
    assert set(connus) == {Mode.OC, Mode.UV}
    assert resultats.rapport(tmp_path, Mode.UV) is not None
    oc = connus[Mode.OC]
    assert "de performances" in oc.gains() or "mêmes performances" in oc.gains()
    assert oc.duree_s and oc.duree_s > 0  # temps virtuel de la simulation


def test_gains_en_mots_simples():
    r = resultats.ResultatMode(Mode.UV, "2026-12-20T10:00", "carte", "621.47", "e", "c", {}, {},  # type: ignore[arg-type]
                               Duree.RAPIDE, mesures=[
                                   {"mesure": "Score (moyenne)", "avant": 100, "apres": 99.6, "ecart_pct": -0.4},
                                   {"mesure": "Puissance en charge de score", "avant": 250, "apres": 215},
                                   {"mesure": "Température GPU max", "avant": 72, "apres": 66}])
    assert r.gains() == "mêmes performances, −35\u00a0W, −6\u00a0°C"
    r.mesures[0]["ecart_pct"] = 6.2
    assert r.gains().startswith("+6,2\u00a0% de performances")
    assert r.date_lisible() == "20/12/2026"
    for mot in ("décalage", "plafond", "NVML"):
        assert mot not in r.gains() and all(mot not in t for t in resultats.TITRES.values())
        assert all(mot not in t for t in resultats.EXPLICATIONS.values())


def test_duree_estimee_corrigee_par_la_mesure(tmp_path):
    assert resultats.duree_estimee(Mode.OC, tmp_path) == "environ 3 à 5 h"
    assert resultats.duree_estimee(Mode.OC, tmp_path, Duree.RAPIDE) == "environ 1 h 30 à 2 h 30"
    chercher(tmp_path, Mode.OC)
    assert "mesuré sur ce PC" in resultats.duree_estimee(Mode.OC, tmp_path, Duree.RAPIDE)
    assert resultats.duree_estimee(Mode.OC, tmp_path) == "environ 3 à 5 h"  # autre durée : pas de mesure


def test_appliquer_puis_revenir_a_l_origine(tmp_path):
    chercher(tmp_path, Mode.OC)
    r = resultats.lire(tmp_path)[Mode.OC]
    carte = carte_pour(tmp_path, None, None)
    p = pilote_pour(carte)
    ok, motif = resultats.appliquer(p, tmp_path, r)
    assert ok, motif
    assert all(p.lire_reglage()[k] == v for k, v in r.reglage.items() if k != "plafond_gpu_mhz")
    assert resultats.actif(tmp_path) == Mode.OC
    ok, _ = resultats.revenir_origine(p, tmp_path)
    assert ok and resultats.actif(tmp_path) is None
    assert all(p.lire_reglage()[k] == v for k, v in r.origine.items() if k != "plafond_gpu_mhz")


def test_pilote_mis_a_jour_demande_confirmation(tmp_path):
    chercher(tmp_path, Mode.UV)
    chemin = tmp_path / resultats.DOSSIER / "uv.json"
    d = json.loads(chemin.read_text(encoding="utf-8"))
    d["empreinte"] = d["empreinte"].replace(d["pilote"], "600.00")  # testé avec un ancien pilote
    d["pilote"] = "600.00"
    chemin.write_text(json.dumps(d), encoding="utf-8")
    r = resultats.lire(tmp_path)[Mode.UV]
    p = pilote_pour(carte_pour(tmp_path, None, None))
    assert resultats.etat(r, p.identifier()) == resultats.PILOTE_CHANGE
    ok, _ = resultats.appliquer(p, tmp_path, r)
    assert not ok and resultats.actif(tmp_path) is None
    ok, motif = resultats.appliquer(p, tmp_path, r, forcer=True)
    assert ok, motif
    profil = json.loads((tmp_path / "profil.json").read_text(encoding="utf-8"))
    assert profil["force"] and profil["empreinte"] == p.identifier().empreinte()  # remis au démarrage ensuite


def test_autre_carte_jamais_appliquee(tmp_path):
    chercher(tmp_path, Mode.OC)
    chemin = tmp_path / resultats.DOSSIER / "oc.json"
    d = json.loads(chemin.read_text(encoding="utf-8"))
    d["carte_id"] = "autre"
    chemin.write_text(json.dumps(d), encoding="utf-8")
    r = resultats.lire(tmp_path)[Mode.OC]
    p = pilote_pour(carte_pour(tmp_path, None, None))
    ok, motif = resultats.appliquer(p, tmp_path, r, forcer=True)
    assert not ok and "autre carte" in motif


def test_pas_d_application_pendant_une_recherche_interrompue(tmp_path):
    chercher(tmp_path, Mode.OC)
    r = resultats.lire(tmp_path)[Mode.OC]
    with (tmp_path / "essais.jsonl").open("a", encoding="utf-8") as f:  # une session ouverte, jamais fermée
        f.write(json.dumps({"type": "debut_session", "mode": "oc", "duree": "rapide"}) + "\n")
    p = pilote_pour(carte_pour(tmp_path, None, None))
    assert resultats.lire_journal(tmp_path / "essais.jsonl").recherche_en_cours()
    ok, motif = resultats.appliquer(p, tmp_path, r)
    assert not ok and "interrompue" in motif


# ---------------------------------------------------------------- fenêtre
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def fenetre(tmp_path, choix=None):
    from gpu_tuner.interface.accueil import FenetreAccueil

    messages: list[tuple[str, str]] = []
    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, choisir=lambda t, x, o: choix,
                       informer=lambda t, x: messages.append((t, x)))
    return f, messages


def attendre(app, f, delai=60):
    t0 = time.time()
    while f.resultat is None and time.time() - t0 < delai:
        app.processEvents()
        time.sleep(0.01)
    f.fil.wait(5000)
    app.processEvents()


def textes(widget):
    return " ".join(w.text() for t in (QtWidgets.QLabel, QtWidgets.QPushButton) for w in widget.findChildren(t))


def test_accueil_trois_boutons_duree_et_sans_jargon(app, tmp_path):
    f, _ = fenetre(tmp_path)
    assert list(f.boutons_mode) == [Mode.OC, Mode.OC_UV, Mode.UV]  # côte à côte, de gauche à droite
    assert all(resultats.NOMS_TECHNIQUES[m] in textes(f.page_accueil) for m in Mode)  # un seul panneau
    assert "démonstration" not in textes(f).lower() and "simulée" not in textes(f)
    f.choisir_mode(Mode.UV)
    assert f.details_modes.currentIndex() == 2 and f.boutons_mode[Mode.UV].isChecked()
    assert f.mode_choisi() == Mode.UV and "undervolting" in f.b_lancer.text()
    assert "le plus de performances" in resultats.EXPLICATIONS[Mode.OC]  # le mode 1 va le plus loin
    assert all(lab.text().startswith("Durée estimée : environ") for lab in f.durees.values())
    assert "RTX 5070" in f.nom_carte.text()
    assert f.onglets.count() == 3 and f.onglets.tabText(1) == "Mes résultats"
    f.onglets.setCurrentIndex(2)
    assert "Réglages d'origine" in textes(f.page_carte)
    f.onglets.setCurrentIndex(1)
    assert "Aucun résultat" in textes(f.page_resultats)
    t = textes(f.page_accueil)
    for mot in ("décalage", "plafond", "NVML", "Décalage", "Plafond"):
        assert mot not in t
    assert "Revenir aux réglages d'origine" in f.b_origine.text()


def test_recherche_puis_appliquer_depuis_mes_resultats(app, tmp_path):
    f, messages = fenetre(tmp_path)
    f.lancer(Mode.UV)
    attendre(app, f)
    assert f.resultat.statut == "valide", f.resultat.motif
    assert "Terminé" in f.fin.text()
    f.afficher_resultats()
    widgets = f.cartes_resultat[Mode.UV]
    assert not widgets["afterburner"].isEnabled()  # unités à vérifier sur le PC
    widgets["appliquer"].click()
    assert messages[-1][0] == "Appliquer", messages
    assert resultats.actif(tmp_path) == Mode.UV
    assert f.cartes_resultat[Mode.UV]["appliquer"].text() == "Réappliquer"
    f.revenir_origine()
    assert resultats.actif(tmp_path) is None


def test_pilote_change_annuler_ne_touche_a_rien(app, tmp_path):
    chercher(tmp_path, Mode.OC)
    chemin = tmp_path / resultats.DOSSIER / "oc.json"
    d = json.loads(chemin.read_text(encoding="utf-8"))
    d["empreinte"] = d["empreinte"].replace(d["pilote"], "600.00")
    d["pilote"] = "600.00"
    chemin.write_text(json.dumps(d), encoding="utf-8")
    f, messages = fenetre(tmp_path, choix=None)
    f.afficher_resultats()
    assert "pilote a été mis à jour" in f.cartes_resultat[Mode.OC]["etat"].text()
    f.appliquer(resultats.lire(tmp_path)[Mode.OC])
    assert resultats.actif(tmp_path) is None and not messages
    f2, messages2 = fenetre(tmp_path, choix=1)  # « Réappliquer quand même »
    f2.appliquer(resultats.lire(tmp_path)[Mode.OC])
    assert resultats.actif(tmp_path) == Mode.OC, messages2
