"""Résultats de la communauté par les tickets GitHub, sans serveur (SPEC.md §15 bis)."""

import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface.cli import carte_pour
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import communaute as co

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

CARTE = "NVIDIA GeForce RTX 5070"
MODELE = yaml.safe_load((Path(__file__).parents[1] / ".github/ISSUE_TEMPLATE" / co.MODELE).read_text(encoding="utf-8"))


def ticket(compte, perf, temp="-3.0", watts="+10.0", carte=CARTE, mode="1"):
    """Le corps que GitHub écrit pour ce modèle : « ### Libellé », ligne vide, valeur."""
    valeurs = {"carte": carte, "mode": mode, "performances": perf, "temperature": temp, "consommation": watts,
               "version": "0.1.0-demo21"}
    corps = "\n\n".join(f"### {c['attributes']['label']}\n\n{valeurs[c['id']] or '_No response_'}"
                        for c in MODELE["body"] if "id" in c)
    return {"body": corps, "user": {"login": compte}}


def test_modele_et_adresse_vont_ensemble():
    q = {k: v[0] for k, v in parse_qs(urlsplit(co.adresse_partage(CARTE, Mode.UV, -0.42, -6, None, "0.1.0")).query,
                                      keep_blank_values=True).items()}
    ids = {c["id"] for c in MODELE["body"] if "id" in c}
    assert set(q) == ids | {"template", "title"} and MODELE["labels"] == [co.ETIQUETTE]
    assert set(co.CHAMPS.values()) | {"version"} == ids
    p = co.lire_ticket(ticket("a", q["performances"], q["temperature"], q["consommation"], q["carte"], q["mode"]))
    assert p == co.Partage("a", "geforce rtx 5070", Mode.UV, -0.4, -6.0, None)


@pytest.mark.parametrize("mauvais", [
    ticket("x", "+500"), ticket("x", "nan"), ticket("x", "beaucoup"), ticket("x", ""), ticket("x", "5", mode="9"),
    ticket("x", "5", temp="-90"), {"body": None, "user": {"login": "x"}}, {"body": "bonjour"}, {}, "texte"])
def test_tickets_faux_ecartes(mauvais):
    assert co.lire_ticket(mauvais) is None


def test_resume_median_un_partage_par_compte():
    ok, partages = co.lire(lambda n: [
        ticket("a", "+4"), ticket("a", "+30"), ticket("a", "+30"), ticket("b", "+5,0"), ticket("c", "+6", temp=""),
        ticket("d", "+9", carte="NVIDIA GeForce RTX 5080"), ticket("d", "+1", mode="2")])
    assert ok
    r = co.resumer(partages, "GeForce RTX 5070", Mode.OC)
    assert (r.nombre, r.performances, r.temperature) == (3, 5.0, -3.0)
    assert co.resumer(partages, CARTE, Mode.UV) is None


def test_pages_et_pannes():
    vues: list = []

    def page(n):
        vues.append(n)
        return [ticket(f"p{n}-{i}", "+3") for i in range(100 if n < 3 else 7)]

    assert len(co.lire(page)[1]) == 207 and vues == [1, 2, 3]
    assert co.lire(lambda n: {"message": "limite"}) == (False, [])
    assert co.lire(lambda n: 1 / 0) == (False, [])


# ---------------------------------------------------------------- la fenêtre
@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def attendre(app, condition):
    t0 = time.time()
    while not condition() and time.time() - t0 < 5:
        app.processEvents()
        time.sleep(0.005)
    assert condition()


def test_fenetre_affiche_et_partage(app, tmp_path):
    from gpu_tuner.interface.accueil import FenetreAccueil

    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
    rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    carte.sauvegarder()
    r = resultats.lire(tmp_path)[Mode.OC]
    lectures: list = []
    reponses = [(False, []), co.lire(lambda n: [ticket("a", "+4", carte=r.carte), ticket("b", "+5", carte=r.carte)])]

    def lire():
        lectures.append(1)
        return reponses[len(lectures) - 1]

    choix: list = [None, 0]
    textes: list = []
    f = FenetreAccueil(tmp_path, choisir=lambda t, x, o: (textes.append(x), choix.pop(0))[1],
                       informer=lambda t, x: None, lire_communaute=lire)
    adresses: list = []
    f._ouvrir_adresse = adresses.append
    assert not lectures  # rien n'est lu tant que « Mes résultats » n'est pas ouvert
    f.afficher_resultats()
    attendre(app, lambda: lectures and not f.communaute_demandee)  # hors ligne : rien ne s'affiche
    assert f.labels_communaute[Mode.OC].isHidden()
    f.afficher_resultats()
    attendre(app, lambda: f.partages is not None)
    assert "2 partages" in f.labels_communaute[Mode.OC].text() and "+4,5" in f.labels_communaute[Mode.OC].text()
    assert "aucun partage" in f.labels_communaute[Mode.UV].text()
    f.afficher_resultats()
    assert len(lectures) == 2 and not f.labels_communaute[Mode.OC].isHidden()
    bouton = f.cartes_resultat[Mode.OC]["partager"]
    bouton.click()
    assert not adresses  # refusé : rien ne s'ouvre
    bouton.click()
    assert len(adresses) == 1 and adresses[0].startswith("https://github.com/dyxoy/Gpu-auto-tweak/issues/new?")
    assert "publics" in textes[0]


def test_simulation_sans_partage_ni_lecture(app, tmp_path):
    from gpu_tuner.interface.accueil import FenetreAccueil

    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
    rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    carte.sauvegarder()
    f = FenetreAccueil(tmp_path)
    f.afficher_resultats()
    assert f.cartes_resultat[Mode.OC]["partager"].isHidden() and not f.communaute_demandee
