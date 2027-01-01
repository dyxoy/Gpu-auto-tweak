"""Chasse aux bugs avant la v0.1.0 : reprise, démarrage de Windows, deux fenêtres, boutons pendant la préparation.

Tout est imité (NVML, Windows, outils) ; sur le PC : à tester sur le PC.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import cli
from gpu_tuner.interface import materiel as reel
from gpu_tuner.interface.cli import carte_pour
from gpu_tuner.interface.materiel import demarrage_dans
from gpu_tuner.journal import DEBUT_SESSION, VERDICT, Journal, lire_journal
from gpu_tuner.materiel.simulation import creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.carte import RedemarrageSimule
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Duree, Mode, Reglage, Verdict
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import verrou
from gpu_tuner.systeme.windows import script_evenements
from tests.test_recherche_reelle import arguments, lancer, preparer
from tests.test_reprise_auto import Schtasks, WindowsQuiPlante, redemarrer
from tests.test_systeme_windows import Kernel32, systeme

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


# ---------------------------------------------------------------- reprise
def test_revalidation_coupee_reprise_comme_revalidation(tmp_path):
    """Une revalidation (1 h) coupée par un plantage repartait en recherche complète (plusieurs heures)."""
    base = tmp_path / "donnees"
    carte, outils, m = preparer(tmp_path)
    assert lancer(tmp_path, m, arguments(outils)) == 0
    dossier = base / "materiel"
    r = resultats.lire(dossier)[Mode.OC]

    outils, m = redemarrer(tmp_path, carte, Schtasks())
    m.systeme = WindowsQuiPlante(apres=9)
    a = argparse.Namespace(furmark=outils.furmark, blender=outils.blender, memtest=outils.memtest, jeu=None, oui=True,
                           usine=False, carte=None, copie=None, automatique=False, sans_surveillant=True)
    with pytest.raises(RedemarrageSimule):
        reel.rechercher(a, base, Options(mode=Mode.OC, duree=r.duree, revalider=r.reglage.en_dict()), False, m)
    avant = len(lire_journal(dossier / "essais.jsonl").sessions())

    outils, m = redemarrer(tmp_path, carte, Schtasks())
    assert reel.reprendre(a, base, m) in (0, 2)
    sessions = lire_journal(dossier / "essais.jsonl").sessions()
    assert len(sessions) == avant + 1 and sessions[-1][0].get("revalidation") is True
    phases = {e.get("phase") for e in sessions[-1] if e["type"] == VERDICT}
    assert not any("grossi" in str(p) or "fine" in str(p) for p in phases), phases
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- journal d'événements de Windows
def test_evenements_sans_dependre_des_sources_absentes():
    """Sans carte AMD, la source « amdkmdag » n'existe pas : elle ne doit pas faire taire toutes les autres."""
    script = script_evenements(10)
    filtre = script[script.index("@{"):script.index("}")]
    assert "ProviderName" not in filtre and "LogName = 'System'" in filtre
    assert "Where-Object" in script and "'nvlddmkm'" in script


def test_evenements_relus_une_fois_si_powershell_ne_repond_pas():
    s, appels = systeme(sorties={"powershell": ""})
    assert s.evenements_depuis(900.0) == []
    assert len([a for a in appels if a[0] == "powershell"]) == 2
    s, appels = systeme(sorties={"powershell": "[]"})  # réponse normale, rien à signaler
    assert s.evenements_depuis(900.0) == [] and len(appels) == 1


def test_arret_anormal_plus_ancien_que_le_reglage_ignore():
    """« Démarrage rapide » : éteindre le PC ne remet pas l'horloge de Windows à zéro. Un plantage vieux de deux
    jours ne doit pas faire refuser chaque matin un réglage appliqué depuis."""
    deux_jours = 2 * 24 * 3600
    k = Kernel32()
    k.GetTickCount64 = lambda: deux_jours * 1000
    s, appels = systeme(kernel32=k, sorties={"powershell": "[]"}, maintenant=1e6)
    s.arret_anormal_avant_demarrage()
    assert f"AddSeconds(-{deux_jours + 62}" in appels[-1][-1]
    s.arret_anormal_avant_demarrage(age_max_s=3600)
    assert "AddSeconds(-3602" in appels[-1][-1]


def test_age_du_reglage():
    assert reel._age(None) is None and reel._age("x") is None  # profil d'une ancienne version
    assert reel._age(time.time() + 1000) is None  # horloge du PC reculée
    assert reel._age(time.time() - 50) == pytest.approx(50, abs=5)


# ---------------------------------------------------------------- une seule recherche à la fois
def test_verrou_entre_processus(tmp_path):
    code = ("import sys, time; from pathlib import Path; from gpu_tuner.systeme.verrou import Verrou; "
            "v = Verrou(Path(sys.argv[1])); print(v.prendre(), flush=True); time.sleep(60)")
    autre = subprocess.Popen([sys.executable, "-c", code, str(tmp_path)], stdout=subprocess.PIPE, text=True)
    try:
        assert autre.stdout.readline().strip() == "True"
        assert verrou.occupe(tmp_path) and not verrou.Verrou(tmp_path).prendre()
    finally:
        autre.kill()  # mort brutale : le système rend le verrou
        autre.wait()
        autre.stdout.close()
    assert not verrou.occupe(tmp_path)
    with verrou.Verrou(tmp_path) as ok:
        assert ok and verrou.occupe(tmp_path)
    assert not verrou.occupe(tmp_path)


def test_seconde_recherche_refusee_sans_rien_toucher(tmp_path, capsys):
    carte, outils, m = preparer(tmp_path)
    m.taches = s = Schtasks()
    dossier = tmp_path / "donnees" / "materiel"
    with verrou.Verrou(dossier) as ok:
        assert ok
        assert lancer(tmp_path, m, arguments(outils)) == 7
        a = cli.analyser(["--hardware", "reprendre", "--automatique"])
        assert cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: "", materiel=m) == 7
    assert "autre fenêtre" in m.motif and "autre fenêtre" in capsys.readouterr().out
    assert carte.appels_ecriture == [] and s.appels == [] and not (dossier / "essais.jsonl").exists()
    assert lancer(tmp_path, m, arguments(outils)) == 0  # libre : elle part


def test_demarrage_de_windows_pendant_une_recherche(tmp_path, capsys):
    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
    p = pilote_pour(carte)
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 60})[0]
    resultats.noter_demarrage(tmp_path, True)
    resultats._garde(p, "personnalise", Reglage(dict(carte.origine))).restaurer("redémarrage simulé")
    with verrou.Verrou(tmp_path):
        assert demarrage_dans(tmp_path, p, arret_anormal=False) == 0
    assert p.lire_reglage()["decalage_gpu_mhz"] == 0  # rien écrit par-dessus la recherche
    assert resultats.reglage_applique(tmp_path)  # et rien oublié


# ---------------------------------------------------------------- réglage personnalisé sans aucune recherche
def test_reglage_personnalise_sans_recherche_remis_au_demarrage_et_desinstalle(tmp_path, monkeypatch):
    """La tâche de démarrage ne savait pas quelle carte rouvrir tant qu'aucune recherche n'avait été faite."""
    from gpu_tuner.interface.cartes import CarteReelle

    carte = creer_scenario("nvidia-rtx50", 1)
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    vraie = CarteReelle(dossier, materiel=reel.Materiel(nvml=NvmlSimule([carte]), tension=lambda n: None,
                                                        systeme=object()))  # type: ignore[arg-type]
    ok, motif = vraie.avec_pilote(lambda p: resultats.appliquer_personnalise(p, dossier, {"decalage_gpu_mhz": 90}))
    assert ok, motif
    resultats.noter_demarrage(dossier, True)
    assert not (dossier / "essais.jsonl").exists()

    carte.reglage.update(carte.origine)  # le redémarrage efface tout
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule([carte]))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    assert demarrage_dans(dossier, None, arret_anormal=False) == 0
    assert carte.reglage["decalage_gpu_mhz"] == 90

    from gpu_tuner.systeme import reprise_auto, tache_demarrage
    monkeypatch.setattr(tache_demarrage, "supprimer_tache", lambda *a: None)
    supprimees = []
    monkeypatch.setattr(reprise_auto, "supprimer_tache", lambda *a: supprimees.append(1))
    monkeypatch.setattr(sv, "_pilote_reel", None)
    assert cli.cmd_desinstallation(argparse.Namespace(), tmp_path) == 0
    assert carte.reglage == carte.origine and supprimees
    # Remettre l'origine n'est pas une recherche interrompue : à la réinstallation, rien n'est bloqué.
    assert not lire_journal(dossier / "essais.jsonl").recherche_en_cours()


def test_pilote_pas_encore_pret_a_l_ouverture_de_session(tmp_path, monkeypatch):
    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
    p = pilote_pour(carte)
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 60})[0]
    resultats.noter_demarrage(tmp_path, True)
    resultats._garde(p, "personnalise", Reglage(dict(carte.origine))).restaurer("redémarrage simulé")
    monkeypatch.setattr(reel, "PAUSE_CARTE_S", 0.0)
    essais = []

    def ouvrir(_):
        essais.append(1)
        if len(essais) < 4:
            raise OSError("nvml.dll pas prête")
        return p

    monkeypatch.setattr(sv, "ouvrir_pilote", ouvrir)
    assert demarrage_dans(tmp_path, None, arret_anormal=False) == 0
    assert len(essais) == 4 and p.lire_reglage()["decalage_gpu_mhz"] == 60

    def absente(_):
        raise OSError("nvml.dll absente")

    vues = []
    monkeypatch.setattr(sv, "ouvrir_pilote", absente)  # jamais prête : dit par une notification, profil gardé
    assert demarrage_dans(tmp_path, None, arret_anormal=False, notifier=lambda t, x: vues.append(x)) == 1
    assert "n'a pas pu être remis" in vues[0] and resultats.reglage_applique(tmp_path)


# ---------------------------------------------------------------- fichiers
def test_fichiers_gardes_jamais_a_moitie_ecrits(tmp_path, monkeypatch):
    from gpu_tuner import fichiers

    chemin = tmp_path / "sous" / "profil.json"
    fichiers.ecrire_json(chemin, {"a": 1})

    def coupure(*_):
        raise OSError("disque plein")

    monkeypatch.setattr(fichiers.os, "fsync", coupure)
    with pytest.raises(OSError):
        fichiers.ecrire_json(chemin, {"a": 2})
    assert json.loads(chemin.read_text(encoding="utf-8")) == {"a": 1}


# ---------------------------------------------------------------- fenêtre
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def fenetre(dossier, **options):
    from gpu_tuner.interface.accueil import FenetreAccueil

    messages: list[tuple[str, str]] = []
    options.setdefault("choisir", lambda t, x, o: 0)
    options.setdefault("confirmer", lambda t: True)
    f = FenetreAccueil(dossier, informer=lambda t, x: messages.append((t, x)), **options)
    return f, messages


def attendre(app, condition, delai=60.0):
    t0 = time.time()
    while not condition() and time.time() - t0 < delai:
        app.processEvents()
        time.sleep(0.01)
    assert condition()


def textes(widget):
    return " ".join(w.text() for t in (QtWidgets.QLabel, QtWidgets.QPushButton) for w in widget.findChildren(t))


@pytest.mark.parametrize("bouton", ["pause", "arreter"])
def test_bouton_pendant_le_telechargement_des_outils(app, tmp_path, bouton):
    """« Pause » ou « Arrêter » pendant la préparation était oublié : la recherche partait quand même."""
    from gpu_tuner.installation import reseau
    from gpu_tuner.interface.cartes import CarteReelle

    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    commence = threading.Event()

    def telechargement(d, afficher):
        commence.set()
        assert reseau.ARRET.wait(20)  # la boucle de téléchargement lit ce drapeau
        raise RuntimeError("téléchargement arrêté")

    f, _ = fenetre(dossier, carte=CarteReelle(dossier, materiel=m, sans_surveillant=True, outils=telechargement))
    f.lancer(Mode.OC)
    assert commence.wait(20)
    getattr(f, bouton)()
    attendre(app, lambda: f.resultat is not None)
    f.fil.wait(5000)
    assert f.resultat.statut == "arret" and "Arrêté avant de commencer" in f.fin.text()
    assert carte.appels_ecriture == [] and outils.lanceur.lancements == []
    f.close()
    reseau.ARRET.clear()


def test_telechargement_coupe(tmp_path, monkeypatch):
    import io

    from gpu_tuner.installation import reseau

    class Reponse(io.BytesIO):
        headers: dict[str, str] = {}

        def read1(self, n=-1):
            reseau.ARRET.set()  # l'utilisateur clique pendant le premier bloc
            return super().read1(n)

    monkeypatch.setattr(reseau, "_ouvrir", lambda url: Reponse(b"x" * 10))
    try:
        with pytest.raises(reseau.ErreurTelechargement, match="à votre demande"):
            reseau.TelechargeurHttps().telecharger("https://exemple.invalid/f", tmp_path / "f")
    finally:
        reseau.ARRET.clear()


def test_textes_affiches_tels_quels(app, tmp_path, monkeypatch):
    """Un nom de carte ou le texte d'une erreur peut contenir « <…> » : jamais pris pour une mise en forme."""
    from PySide6.QtCore import Qt

    from gpu_tuner.interface import accueil, gui

    vus = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", lambda b: vus.append((b.textFormat(), b.text())))
    piege, brut = "<a href='https://exemple.invalid'>cliquez</a>", Qt.TextFormat.PlainText
    f, _ = fenetre(tmp_path)
    gui.montrer(None, QtWidgets.QMessageBox.Icon.Warning, "titre", piege)
    f._confirmer_dialogue(piege)
    f._choisir_dialogue("titre", piege, ["a"])
    assert vus == [(brut, piege)] * 3 and accueil._label(piege).textFormat() == brut
    f.close()


def test_rapport_sans_balise_venue_des_donnees(tmp_path):
    from gpu_tuner.rapport.rapport import construire, en_html

    res, _ = rechercher_en_simulation(creer_scenario("nvidia", 1), tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    d, piege = construire(res), "<script>x</script>"
    d.update(carte=piege, pilote=piege, motif=piege, avertissements=[piege], tension=piege, statut_libelle=piege)
    for cle in ("origine", "meilleur_reglage_valide"):
        d[cle] = dict.fromkeys([*d[cle], piege], piege)
    d["mesures"] = [dict.fromkeys(m, piege) for m in d["mesures"]]
    d["historique"] = [{**h, "essai": piege, "phase": piege, "motifs": [piege], "reglage": {piege: piege}}
                       for h in d["historique"]]
    d["pawnio"] = [{"action": piege, "reussi": True, "code": piege}]
    d["refroidissements"] = [dict.fromkeys(r, piege) for r in d["refroidissements"]]
    assert d["refroidissements"]
    texte = en_html(d)
    assert "<script" not in texte and texte.count("&lt;script&gt;") > 20


def test_pause_demandee_avant_la_session(app, tmp_path):
    f, _ = fenetre(tmp_path)
    travailleur = f.carte.travailleur
    f.carte.travailleur = lambda *a, **k: (t := travailleur(*a, **k), t.pause())[0]  # clic avant la session
    f.lancer(Mode.OC)
    attendre(app, lambda: f.resultat is not None)
    f.fil.wait(5000)
    assert f.resultat.statut == "pause" and f.resultat.origine_remise
    f.close()


class ProcessusTue(BaseException):
    """Mort du processus (la simulation, elle, reprend toute seule après un `RedemarrageSimule`)."""


def interrompre(dossier, mode=Mode.OC, apres=None, vram=None):
    """Une recherche coupée net (mort du processus) après `apres` verdicts, ou au début du test long ; réglages effacés par
    le redémarrage."""
    carte = carte_pour(dossier, "nvidia-rtx50", 1)
    vus = []

    def observateur(evt, d):
        if evt == ("verdict" if apres else "essai") and (apres or d["phase"] == "validation"):
            vus.append(d)
        if len(vus) >= (apres or 1) and evt == "ecriture":
            raise ProcessusTue()

    with pytest.raises(ProcessusTue):
        rechercher_en_simulation(carte, dossier, Options(mode=mode, duree=Duree.RAPIDE, vram=vram),
                                 observateur=observateur)
    carte.reglage.update(carte.origine)
    carte.sauvegarder()
    assert lire_journal(dossier / "essais.jsonl").etat_derniere_session() == "interrompue"


@pytest.mark.parametrize("vram", [True, False])
def test_reglage_qui_vient_de_planter_jamais_propose(app, tmp_path, vram):
    """Le test long d'un réglage fait planter le PC : à la réouverture, « Appliquer ce qui est déjà trouvé » proposait
    justement ce réglage (le dernier stable des essais courts, sa marge prise)."""
    interrompre(tmp_path, vram=vram)
    j = lire_journal(tmp_path / "essais.jsonl")
    coupe = j.essai_en_cours()
    assert coupe["phase"] == "validation"
    stables = [e["reglage"] for e in j.entrees if e["type"] == VERDICT and e["verdict"] == "stable"]
    assert max(r["decalage_gpu_mhz"] for r in stables) - 15 == coupe["reglage"]["decalage_gpu_mhz"]
    assert coupe["reglage"] in stables  # il venait de réussir la mesure finale
    f, _ = fenetre(tmp_path)
    f.afficher_resultats()
    assert "RECHERCHE INTERROMPUE" in textes(f.panneau_pause) and f.b_reprendre.isEnabled()
    trouve = resultats.recherche_en_pause(tmp_path).trouve
    assert f.b_appliquer_trouve.isEnabled() == (trouve is not None) == vram
    if vram:  # reste la mémoire, essayée toute seule et moins poussée que dans le réglage qui a planté
        assert trouve.mesure["decalage_gpu_mhz"] == 0
        assert 0 < trouve.reglage["decalage_vram_mhz"] < trouve.mesure["decalage_vram_mhz"]
        assert trouve.mesure["decalage_vram_mhz"] < coupe["reglage"]["decalage_vram_mhz"]
    else:
        assert "reprenez la recherche" in textes(f.panneau_pause)
    f.close()


def test_recherche_interrompue_montree_puis_appliquee_et_reprise(app, tmp_path):
    interrompre(tmp_path, apres=3)
    f, messages = fenetre(tmp_path)
    f.afficher_resultats()
    assert "RECHERCHE INTERROMPUE" in textes(f.panneau_pause)
    ouvert = lire_journal(tmp_path / "essais.jsonl").essai_en_cours()
    assert ouvert is not None
    f.b_appliquer_trouve.click()
    assert messages[-1][0] == "Appliquer ce qui est déjà trouvé", messages
    assert resultats.personnalise_actif(tmp_path)
    j = lire_journal(tmp_path / "essais.jsonl")
    assert j.etat_derniere_session() == "pause" and j.essai_en_cours() is None
    recuperes = [e for e in j.entrees if e["type"] == "recuperation"]
    assert recuperes[-1]["reglage"] == ouvert["reglage"] and recuperes[-1]["verdict"] == Verdict.INSTABLE.value
    f.b_reprendre.click()
    attendre(app, lambda: f.resultat is not None)
    f.fil.wait(5000)
    assert f.resultat.statut in ("valide", "aucun"), f.resultat.motif
    assert f.resultat.final is None or f.resultat.final.en_dict() != ouvert["reglage"]
    f.close()


def test_recherche_interrompue_avant_la_mesure_de_depart(app, tmp_path):
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, mode="oc", duree="rapide", empreinte="E")
    f, _ = fenetre(tmp_path)
    f.afficher_resultats()  # rien à montrer, pas d'erreur
    assert f.panneau_pause is None
    f.close()


def test_rien_n_est_applicable_pendant_une_recherche(app, tmp_path):
    """Ctrl+Tab ouvrait « Mes résultats » pendant une recherche, avec des boutons « Appliquer » actifs."""
    from PySide6.QtCore import QThread

    f, _ = fenetre(tmp_path)

    class EnCours(QThread):
        def isRunning(self):  # noqa: N802 - nom imposé par Qt
            return True

    f.fil, f.resultat = EnCours(), None
    f.onglets.setCurrentIndex(1)
    assert f.onglets.currentWidget() is f.pages
    ok, motif = f._ecrire(lambda p: (True, ""))
    assert not ok and "en cours" in motif
    f.fil = None
    f.onglets.setCurrentIndex(1)
    assert f.onglets.currentWidget() is not f.pages
    f.close()


def test_reglage_efface_par_un_redemarrage_est_dit(app, tmp_path):
    f, _ = fenetre(tmp_path, choisir=lambda t, x, o: 1)
    ok, motif = f._ecrire(lambda p: resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 60}))
    assert ok, motif
    f.afficher_resultats()
    assert "personnalisé appliqué" in f.info.text() and f.etat_personnalise.text() == "✔ Appliqué"
    carte = carte_pour(tmp_path, None, None)
    carte.reglage.update(carte.origine)
    carte.sauvegarder()
    f.afficher_resultats()
    assert "effacé" in f.info.text() and "à réappliquer" in f.etat_personnalise.text()
    f.afficher_carte()
    assert "effacé" in textes(f.page_carte)
    assert resultats.reglage_applique(tmp_path)  # le profil n'est pas touché : la tâche de démarrage le remettra
    f.close()


def test_carte_trop_ancienne_dite_avant_tout_telechargement(app, tmp_path):
    from gpu_tuner.interface.cartes import CarteDemo

    questions = []
    f, messages = fenetre(tmp_path, carte=CarteDemo(tmp_path, "nvidia-ancienne", 1),
                          confirmer=lambda t: questions.append(t) or True)
    f.lancer(Mode.OC)
    assert messages[-1][0] == "Carte non prise en charge" and not questions and f.fil is None
    f.close()


def test_boutons_pendant_une_recherche_dans_une_autre_fenetre(app, tmp_path):
    f, messages = fenetre(tmp_path)
    with verrou.Verrou(tmp_path):
        f.lancer(Mode.OC)
        assert f.fil is None and messages[-1] == ("Recherche déjà en cours", verrou.OCCUPE)
        f.revenir_origine()
        assert messages[-1][1] == verrou.OCCUPE
        ok, motif = f._ecrire(lambda p: (True, ""))
        assert not ok and motif == verrou.OCCUPE
        f.afficher_resultats()
        assert verrou.OCCUPE in textes(f.page_resultats)
    f.close()


def test_pilote_mis_a_jour_fenetre_ouverte(tmp_path):
    """NVML ne répond plus après une mise à jour du pilote : la carte est rouverte au lieu d'une erreur."""
    from gpu_tuner.interface.cartes import CarteReelle

    carte = creer_scenario("nvidia-rtx50", 1)
    c = CarteReelle(tmp_path, materiel=reel.Materiel(nvml=NvmlSimule([carte]), tension=lambda n: None,
                                                     systeme=object()))  # type: ignore[arg-type]
    ancien = c.pilote()
    carte.appels_muets = 1
    assert "RTX 5070" in c.avec_pilote(lambda p: p.identifier()).nom
    assert c._pilote is not ancien


def test_erreur_imprevue_notee_et_montree(tmp_path, monkeypatch):
    from gpu_tuner import __version__
    from gpu_tuner.interface import gui
    from gpu_tuner.interface.gui import FICHIER_ERREURS, erreur_imprevue, texte_carte_inaccessible
    from gpu_tuner.materiel.choix import ChoixImpossible

    monkeypatch.delenv("LOCALAPPDATA", raising=False)  # sous Windows, le dossier des tests est dedans
    try:
        raise ValueError("oups")
    except ValueError:
        texte = erreur_imprevue(tmp_path, *sys.exc_info())
    assert "oups" in texte and str(tmp_path / FICHIER_ERREURS) in texte
    assert "ValueError: oups" in (tmp_path / FICHIER_ERREURS).read_text(encoding="utf-8")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(gui, "TAILLE_MAX_ERREURS", 10)
    try:
        open(r"C:\Users\jeanne\AppData\absent")  # noqa: SIM115
    except OSError:
        texte = erreur_imprevue(tmp_path, *sys.exc_info())
    assert f"%LOCALAPPDATA%{os.sep}{FICHIER_ERREURS}" in texte and str(tmp_path) not in texte
    note = (tmp_path / FICHIER_ERREURS).read_text(encoding="utf-8")  # fait pour être publié sur GitHub
    assert "jeanne" not in note and "FileNotFoundError" in note and f"Gpu-auto-tweak {__version__}" in note
    assert "oups" not in note  # trop gros : recommencé
    assert "--carte" not in texte_carte_inaccessible(ChoixImpossible("… avec --carte N"))
    assert "NVIDIA" in texte_carte_inaccessible(OSError("nvml.dll"))
