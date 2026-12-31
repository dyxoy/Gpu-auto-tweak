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
    assert len(resultats.EFFETS[Mode.OC]) == 4  # performances, chaleur, bruit, consommation
    assert oc.duree_s and oc.duree_s > 0  # temps virtuel de la simulation


def test_gains_en_mots_simples():
    r = resultats.ResultatMode(Mode.UV, "2026-12-20T10:00", "carte", "621.47", "e", "c", {}, {},  # type: ignore[arg-type]
                               Duree.RAPIDE, mesures=[
                                   {"mesure": "Score (moyenne)", "avant": 100, "apres": 99.6, "ecart_pct": -0.4},
                                   {"mesure": "Puissance en charge de score", "avant": 250, "apres": 215},
                                   {"mesure": "Température GPU max", "avant": 72, "apres": 66}])
    # Pessimiste : performances vers le bas, consommation (par 5 W) et température vers le haut.
    assert r.gains() == ("environ −1\u00a0% de performances, environ −35\u00a0W, environ −6\u00a0°C, "
                         "peut-être un peu plus silencieuse")
    r.mesures[0]["ecart_pct"] = 6.8
    r.mesures[1]["apres"] = 262
    r.mesures[2]["apres"] = 74.2
    assert r.gains() == ("environ +6\u00a0% de performances, environ +15\u00a0W, environ +3\u00a0°C, "
                         "ventilateurs sans doute plus audibles")
    r.mesures[0]["ecart_pct"] = 0.7
    r.mesures[1]["apres"] = 247
    assert r.gains().startswith("à peu près les mêmes performances, à peu près la même consommation")
    assert r.gains().endswith("bruit à peu près le même")
    assert r.date_lisible() == "20/12/2026"
    for mot in ("décalage", "plafond", "NVML"):
        assert mot not in r.gains() and all(mot not in t for t in resultats.TITRES.values())
        assert all(mot not in t for t in resultats.EXPLICATIONS.values())


def test_duree_estimee_corrigee_par_la_mesure(tmp_path):
    assert resultats.duree_estimee(Mode.OC, tmp_path) == "environ 3 à 5 h"
    assert resultats.duree_estimee(Mode.OC, tmp_path, Duree.RAPIDE) == "environ 1 h 30 à 3 h 30"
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


def test_appliquer_un_resultat_malgre_une_recherche_interrompue(tmp_path):
    """Une recherche coupée net n'empêche plus d'appliquer un ancien résultat : elle est d'abord close proprement."""
    chercher(tmp_path, Mode.OC)
    r = resultats.lire(tmp_path)[Mode.OC]
    with (tmp_path / "essais.jsonl").open("a", encoding="utf-8") as f:  # une session ouverte, jamais fermée
        f.write(json.dumps({"n": 9999, "type": "debut_session", "mode": "oc", "duree": "rapide"}) + "\n")
    p = pilote_pour(carte_pour(tmp_path, None, None))
    assert resultats.lire_journal(tmp_path / "essais.jsonl").recherche_en_cours()
    ok, motif = resultats.appliquer(p, tmp_path, r)
    assert ok, motif
    assert p.lire_reglage() == r.reglage
    assert not resultats.lire_journal(tmp_path / "essais.jsonl").recherche_en_cours()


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
    """Ce qui est écrit dans la fenêtre elle-même (la bulle d'un petit « i » est une fenêtre à part)."""
    return " ".join(w.text() for t in (QtWidgets.QLabel, QtWidgets.QPushButton) for w in widget.findChildren(t)
                    if w.window() is widget.window())


def test_accueil_trois_boutons_duree_et_sans_jargon(app, tmp_path):
    f, _ = fenetre(tmp_path)
    assert list(f.boutons_mode) == [Mode.OC, Mode.OC_UV, Mode.UV]  # côte à côte, de gauche à droite
    assert all(resultats.TITRES[m] in textes(f.page_accueil) for m in Mode)
    assert "démonstration" not in textes(f).lower() and "simulée" not in textes(f)
    assert all(b.text() == "LANCER" for b in f.boutons_mode.values())
    assert "le plus de performances" in resultats.EXPLICATIONS[Mode.OC]  # le mode 1 va le plus loin
    assert all(lab.text().startswith("Durée estimée : environ") for lab in f.durees.values())
    assert "RTX 5070" in f.nom_carte.text()
    assert f.onglets.count() == 5 and f.onglets.tabText(1) == "Mes résultats"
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
    assert f.cartes_resultat[Mode.UV]["appliquer"].text() == "RÉAPPLIQUER"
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


def test_revalidation_seule_apres_mise_a_jour_du_pilote(tmp_path):
    """Le réglage enregistré repasse la validation longue et la mesure, sans nouvelle recherche."""
    res = chercher(tmp_path, Mode.OC)
    carte = carte_pour(tmp_path, None, None)
    res2, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE,
                                                                revalider=res.final.en_dict()))
    carte.sauvegarder()
    assert res2.statut == "valide", res2.motif
    assert res2.final == res.final  # pas de nouvelle marge
    assert {e.phase for e in res2.historique} <= {"validation", "mesure"}  # aucun essai de recherche
    assert resultats.duree_revalidation(resultats.lire(tmp_path)[Mode.OC]) == "environ 45 min"


def test_revalider_depuis_mes_resultats(app, tmp_path):
    chercher(tmp_path, Mode.OC)
    chemin = tmp_path / resultats.DOSSIER / "oc.json"
    d = json.loads(chemin.read_text(encoding="utf-8"))
    d["empreinte"] = d["empreinte"].replace(d["pilote"], "600.00")
    d["pilote"] = "600.00"
    chemin.write_text(json.dumps(d), encoding="utf-8")
    f, _ = fenetre(tmp_path, choix=0)  # « Revalider avec ce pilote »
    f.appliquer(resultats.lire(tmp_path)[Mode.OC])
    attendre(app, f)
    assert f.resultat.statut == "valide", f.resultat.motif
    assert "Revalidé" in f.fin.text()
    r = resultats.lire(tmp_path)[Mode.OC]
    assert r.pilote != "600.00"  # le résultat porte maintenant le pilote actuel
    assert resultats.etat(r, pilote_pour(carte_pour(tmp_path, None, None)).identifier()) == resultats.A_JOUR


class Schtasks:
    def __init__(self):
        self.appels = []

    def __call__(self, arguments):
        self.appels.append(arguments)
        return 0


def test_remise_au_demarrage(app, tmp_path, capsys):
    """Appliquer → accord « à chaque démarrage » → tâche créée ; la commande de démarrage remet le réglage ;
    « Revenir aux réglages d'origine » supprime la tâche et l'accord."""
    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.interface.materiel import demarrage_dans
    from gpu_tuner.systeme import tache_demarrage

    dossier = tmp_path / "materiel"
    dossier.mkdir()
    chercher(dossier, Mode.OC)
    taches = Schtasks()
    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: 0, informer=lambda t, x: None,
                       taches=taches)
    r = resultats.lire(dossier)[Mode.OC]
    f.appliquer(r)
    assert resultats.au_demarrage(dossier)
    creation = taches.appels[-1]
    assert creation[:4] == ["schtasks", "/Create", "/TN", tache_demarrage.NOM_TACHE] and "ONLOGON" in creation
    assert creation[creation.index("/TR") + 1].endswith("demarrage") and str(tmp_path) in creation[5]

    carte = carte_pour(dossier, None, None)  # redémarrage : les réglages NVIDIA sont effacés
    p = pilote_pour(carte)
    resultats.revenir_origine(p, dossier)  # carte remise à l'origine…
    resultats.appliquer(p, dossier, r)  # …puis réappliquée, accord gardé
    resultats.noter_demarrage(dossier, True)
    resultats._garde(p, r.mode, r.origine).restaurer("redémarrage simulé")  # le redémarrage efface tout
    assert demarrage_dans(dossier, p, arret_anormal=False) == 0
    assert all(p.lire_reglage()[k] == v for k, v in r.reglage.items() if k != "plafond_gpu_mhz")

    resultats._garde(p, r.mode, r.origine).restaurer("redémarrage simulé")
    assert demarrage_dans(dossier, p, arret_anormal=True) == 3  # après un plantage : rien n'est remis
    assert resultats.actif(dossier) is None
    assert all(p.lire_reglage()[k] == v for k, v in r.origine.items() if k != "plafond_gpu_mhz")

    f.appliquer(r)  # de nouveau appliqué
    f.revenir_origine()
    assert taches.appels[-1][:2] == ["schtasks", "/Delete"]
    assert not resultats.au_demarrage(dossier)
    assert demarrage_dans(dossier, p, arret_anormal=False) == 0  # plus rien à remettre
    assert "Aucun réglage" in capsys.readouterr().out


def test_vraie_carte_imitee_recherche_appliquer_revenir(app, tmp_path):
    """Édition publiée : l'écran pour débutants sur la « vraie » carte (NVML imité, faux outils). Les outils
    sont préparés tout seuls au lancement (étape B5) : s'ils ne peuvent pas l'être, rien ne part et la raison est
    affichée ; sinon la recherche réelle tourne, puis Appliquer et Revenir."""
    from gpu_tuner.installation.automatique import OutilsIndisponibles
    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.interface.cartes import CarteReelle
    from tests.test_recherche_reelle import preparer

    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    messages: list[tuple[str, str]] = []
    taches = Schtasks()
    etapes: list[str] = []
    internet = [False]

    def outils_prets(d, afficher):
        assert d == dossier
        afficher("Installation des outils de test…")
        if not internet[0]:
            raise OutilsIndisponibles("Vérifiez la connexion à Internet, puis relancez.")
        return {"furmark": outils.furmark, "blender": outils.blender, "memtest": outils.memtest}

    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: 1,
                       informer=lambda t, x: messages.append((t, x)),
                       carte=CarteReelle(dossier, materiel=m, sans_surveillant=True, outils=outils_prets),
                       taches=taches)
    f.etape.setText = lambda texte: etapes.append(texte)  # type: ignore[method-assign]
    assert "RTX 5070" in f.nom_carte.text()
    f.lancer(Mode.OC)  # pas d'Internet : rien ne part, la raison est affichée
    attendre(app, f)
    assert f.resultat.statut == "arret" and "connexion à Internet" in f.fin.text()
    assert "Installation des outils de test…" in etapes and carte.reglage == carte.origine
    assert not any("partie 6" in x for _, x in messages)  # plus jamais renvoyé vers le menu Démarrer

    internet[0] = True
    f.resultat = None
    f.lancer(Mode.OC)
    attendre(app, f, delai=120)
    assert f.resultat.statut == "valide", f.resultat.motif
    assert carte.reglage == carte.origine  # origine remise à la fin de la recherche
    r = resultats.lire(dossier)[Mode.OC]
    f.appliquer(r)  # « Non, seulement maintenant » (choix 1) : pas de tâche de démarrage
    assert resultats.actif(dossier) == Mode.OC and not taches.appels
    assert carte.reglage != carte.origine
    f.revenir_origine()
    assert carte.reglage == carte.origine and resultats.actif(dossier) is None


def test_toutes_les_versions_compilees_reglent_la_vraie_carte():
    """Demande de l'utilisateur (« une app full ») : la publication active l'édition publiée, pré-versions
    `-demoN` comprises."""
    from pathlib import Path

    racine = Path(__file__).resolve().parents[1]
    flux = (racine / ".github" / "workflows" / "publication.yml").read_text(encoding="utf-8")
    etape = flux.split("- name: Édition publiée", 1)[1].split("- name:", 1)[0]
    assert "if:" not in etape and "EDITION_PUBLIEE = True" in etape


def test_edition_publiee_ouvre_la_vraie_carte_sans_avertissement(monkeypatch):
    """Demande de l'utilisateur (21/12/2026) : plus d'avertissement à l'ouverture, la fenêtre s'ouvre directement
    sur la vraie carte. « Avant de commencer » reste avant chaque recherche."""
    from gpu_tuner.interface import gui

    appels = []
    monkeypatch.setattr(gui, "EDITION_PUBLIEE", True)
    monkeypatch.setattr(gui, "_vraie_carte", lambda app: appels.append("reel") or 7)
    monkeypatch.setattr(gui.sys, "argv", ["gpu-tuner"])
    assert gui.main() == 7 and appels == ["reel"]
    assert not hasattr(gui, "ecran_materiel_reel")


def test_memoire_video_du_fabricant():
    """Le pilote d'une RTX 5070 annonce ~11,9 Gio : on affiche les 12 Go du fabricant."""
    from gpu_tuner.interface.accueil import vram_fabricant

    assert vram_fabricant(12227) == "12 Go" and vram_fabricant(12288) == "12 Go"
    assert vram_fabricant(8188) == "8 Go" and vram_fabricant(11264) == "11 Go" and vram_fabricant(16303) == "16 Go"


def test_polices_embarquees(app):
    from gpu_tuner.interface.accueil import charger_polices

    assert charger_polices() == ('"Titillium Web", "Segoe UI"', '"Chakra Petch", "Titillium Web", "Segoe UI"')


def test_case_garder_apres_redemarrage(app, tmp_path):
    """La case en bas de la fenêtre : grisée sans réglage appliqué ; cochée = tâche de démarrage créée et accord
    noté ; décochée = tâche supprimée ; « Revenir aux réglages d'origine » la décoche."""
    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.systeme import tache_demarrage

    dossier = tmp_path / "materiel"
    dossier.mkdir()
    chercher(dossier, Mode.OC)
    taches = Schtasks()
    vus: list[tuple[str, str]] = []
    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: 1,  # « Non, seulement maintenant »
                       informer=lambda t, x: vus.append((t, x)), taches=taches)
    f.afficher_accueil()
    assert not f.case_demarrage.isEnabled() and not f.case_demarrage.isChecked()

    f.appliquer(resultats.lire(dossier)[Mode.OC])
    assert "cochez « Garder mon réglage après un redémarrage du PC »" in vus[-1][1]
    assert f.case_demarrage.isEnabled() and not f.case_demarrage.isChecked() and not taches.appels

    f.case_demarrage.click()  # cochée : accord explicite
    assert f.case_demarrage.isChecked() and resultats.au_demarrage(dossier)
    assert taches.appels[-1][:4] == ["schtasks", "/Create", "/TN", tache_demarrage.NOM_TACHE]
    assert "remis tout seul à chaque démarrage" in vus[-1][1]

    f.case_demarrage.click()  # décochée
    assert not f.case_demarrage.isChecked() and not resultats.preference_demarrage(dossier)
    assert taches.appels[-1][:2] == ["schtasks", "/Delete"] and resultats.reglage_applique(dossier)
    assert "ne sera plus remis" in vus[-1][1]

    f.case_demarrage.click()
    f.revenir_origine()
    assert not f.case_demarrage.isChecked() and not f.case_demarrage.isEnabled()


def test_textes_jamais_ecrases_dans_une_petite_fenetre(app, tmp_path):
    """Fenêtre basse (écran en 125-150 %) : chaque texte sur plusieurs lignes garde toute sa hauteur, la page défile
    (avant : textes écrasés qui se chevauchaient, vu sur le PC le 21/12/2026)."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QLabel

    from gpu_tuner.interface.accueil import FenetreAccueil
    from gpu_tuner.interface.cartes import CarteDemo

    f = FenetreAccueil(tmp_path, carte=CarteDemo(tmp_path))
    f.resize(900, 520)
    f.show()
    for afficher, page in ((f.afficher_accueil, f.page_accueil), (f.afficher_resultats, f.page_resultats)):
        afficher()
        for _ in range(3):
            app.sendPostedEvents(None, QEvent.DeferredDelete)
            app.processEvents()
        ecrases = [lab.text()[:40] for lab in page.findChildren(QLabel)
                   if lab.isVisible() and lab.wordWrap() and lab.text()
                   and lab.height() < lab.heightForWidth(lab.width()) - 1]
        assert not ecrases, ecrases
    f.close()
