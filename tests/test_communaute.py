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


def ticket(compte, perf, temp="-3.0", watts="+10.0", carte=CARTE, mode="1", gpu=""):
    """Le corps que GitHub écrit pour ce modèle : « ### Libellé », ligne vide, valeur."""
    valeurs = {"carte": carte, "mode": mode, "performances": perf, "temperature": temp, "consommation": watts,
               "decalage_gpu_mhz": gpu, "plafond_gpu_mhz": "", "decalage_vram_mhz": "", "version": "0.1.0-demo21"}
    corps = "\n\n".join(f"### {c['attributes']['label']}\n\n{valeurs[c['id']] or '_No response_'}"
                        for c in MODELE["body"] if "id" in c)
    return {"body": corps, "user": {"login": compte}}


def test_modele_et_adresse_vont_ensemble():
    q = {k: v[0] for k, v in parse_qs(urlsplit(co.adresse_partage(
        CARTE, Mode.UV, -0.42, -6, None, "0.1.0",
        {"decalage_gpu_mhz": 300, "plafond_gpu_mhz": 2835, "decalage_vram_mhz": 0, "limite_puissance_w": 250})).query,
        keep_blank_values=True).items()}
    ids = {c["id"] for c in MODELE["body"] if "id" in c}
    assert set(q) == ids | {"template", "title"} and MODELE["labels"] == [co.ETIQUETTE]
    assert set(co.CHAMPS.values()) | set(co.REGLAGES) | {"version"} == ids
    assert [q[c] for c in co.REGLAGES] == ["300", "2835", ""]
    p = co.lire_ticket(ticket("a", q["performances"], q["temperature"], q["consommation"], q["carte"], q["mode"],
                              q["decalage_gpu_mhz"]))
    assert p == co.Partage("a", "geforce rtx 5070", Mode.UV, -0.4, -6.0, None, 300)


@pytest.mark.parametrize("mauvais", [
    ticket("x", "+500"), ticket("x", "nan"), ticket("x", "beaucoup"), ticket("x", ""), ticket("x", "5", mode="9"),
    ticket("x", "5", temp="-90"), ticket("x", "5", gpu="900"), {"body": None, "user": {"login": "x"}}, {"body": "bonjour"}, {}, "texte"])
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


def test_depart_prudent_et_a_partir_de_deux_comptes():
    def depart(*valeurs, carte=CARTE, mode="1"):
        tickets = [ticket(c, "+4", gpu=g, carte=carte, mode=mode) for c, g in valeurs]
        return co.depart(co.lire(lambda n: tickets)[1], CARTE, Mode.OC)

    assert depart(("a", "300"), ("b", "270"), ("c", "330")) == (3, 270)  # le plus prudent
    assert depart(*zip("abcde", ("330", "270", "315", "285", "300"), strict=True)) == (5, 285)  # le quart le plus bas
    assert depart(("a", "240"), ("faux1", "500"), ("faux2", "500")) == (3, 240)
    assert depart(("faux1", "500"), ("faux2", "500")) == (2, co.DEPART_MAX)  # que des faux : plafonné
    assert depart(("a", "300"), ("a", "315"), ("b", "")) is None  # un seul compte ; ancien partage sans réglage
    assert depart(("a", "300"), ("b", "300"), carte="NVIDIA GeForce RTX 5080") is None
    assert depart(("a", "300"), ("b", "300"), mode="3") is None


def comme_la_rtx5070(dossier, graine, mode, depart=None):
    """Une carte simulée dont la limite est proche de celle du PC de test (vers +330 MHz)."""
    dossier.mkdir()
    carte = carte_pour(dossier, "nvidia-rtx50", graine)
    carte.params["h_haut"] += 200
    carte.params["h_bas"] += 200
    res, _ = rechercher_en_simulation(carte, dossier, Options(mode=mode, depart_gpu=depart))
    assert res.statut == "valide" and carte.reglage == carte.origine
    essais = [e for e in res.historique if e.phase in ("gros", "fin")]
    return res.final["decalage_gpu_mhz"], len(essais), essais


@pytest.mark.parametrize("mode", [Mode.OC, Mode.UV])
def test_partir_des_autres_fait_moins_d_essais(tmp_path, mode):
    sans, avec, faux = [], [], []
    for g in range(12):
        zero = comme_la_rtx5070(tmp_path / f"s{g}", g, mode)
        sans.append(zero)
        avec.append(comme_la_rtx5070(tmp_path / f"a{g}", g, mode, 300))
        faux.append(comme_la_rtx5070(tmp_path / f"f{g}", g, mode, 5000))  # borné, puis redescendu tout seul
    moyenne = [sum(x[1] for x in serie) / 12 for serie in (sans, avec)]
    assert moyenne[1] < moyenne[0] - 1.5, moyenne
    for serie in (avec, faux):  # le même réglage à la fin, à peu près : seul le chemin change
        assert abs(sum(x[0] for x in serie) - sum(x[0] for x in sans)) / 12 < 20
    decalages = [e.reglage["decalage_gpu_mhz"] for e in avec[0][2]]
    assert next(d for d in decalages if d) == 300
    assert max(e.reglage["decalage_gpu_mhz"] for e in faux[0][2]) <= 500


def test_reprise_garde_le_depart(tmp_path):
    from gpu_tuner.journal import lire_journal

    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)

    def pause(s):
        s.observateur = lambda evt, _: setattr(s, "pause_demandee", s.pause_demandee or evt == "verdict")

    options = Options(mode=Mode.OC, duree=Duree.RAPIDE, depart_gpu=90)
    assert rechercher_en_simulation(carte, tmp_path, options, sur_session=pause)[0].statut == "pause"
    res, session = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE), reprise=True)
    assert res.statut == "valide" and session.depart_gpu == 90
    assert lire_journal(tmp_path / "essais.jsonl").entrees[0]["depart_gpu"] == 90


def test_recherche_reelle_lit_les_partages(tmp_path, capsys):
    from gpu_tuner.journal import lire_journal
    from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
    from tests.test_recherche_reelle import arguments, lancer, preparer

    for nom, reponse, attendu in (("oui", True, 90), ("hors ligne", False, None)):
        carte, outils, m = preparer(tmp_path / nom)
        nom_lu = PiloteNvml(m.nvml, 0).identifier().nom
        tickets = [ticket(x, "+4", gpu="90", carte=nom_lu) for x in "ab"]
        partages = co.lire(lambda n, x=tickets: x)[1]
        m.communaute = lambda r=reponse, p=partages: (r, p if r else [])
        vus: list = []
        m.observateur = lambda e, d, v=vus: v.append(d) if e == "depart" else None
        assert lancer(tmp_path / nom, m, arguments(outils)) == 0
        lignes = lire_journal(tmp_path / nom / "donnees" / "materiel" / "essais.jsonl").entrees
        assert lignes[0]["depart_gpu"] == attendu and bool(vus) == reponse
        assert ("autres joueurs" in capsys.readouterr().out) == reponse


def test_pages_et_pannes():
    vues: list = []

    def page(n):
        vues.append(n)
        return [ticket(f"p{n}-{i}", "+3") for i in range(100 if n < 3 else 7)]

    assert len(co.lire(page)[1]) == 207 and vues == [1, 2, 3]
    assert co.lire(lambda n: {"message": "limite"}) == (False, [])
    assert co.lire(lambda n: 1 / 0) == (False, [])
    ok, partages = co.lire(lambda n: page(n) if n < 3 else 1 / 0)  # coupure en route : ce qui est lu est gardé
    assert ok and len(partages) == 200
    ok, partages = co.lire(lambda n: None if n == 1 else page(4))  # page bourrée de tickets géants : la suivante est lue
    assert ok and len(partages) == 7
    assert co.lire(lambda n: None) == (False, [])


def test_tickets_pieges_lus_vite(monkeypatch):
    """N'importe qui peut écrire un ticket : un texte tordu ne doit ni bloquer le logiciel, ni cacher les vrais partages."""
    enorme = 60_000
    pieges = ["### " + " " * enorme + "x", "### Carte" + "\n" * enorme, "### Performances (%)\n" + "9" * enorme,
              "### Mode\n" * (enorme // 9), "### Carte\n### Mode\n### Performances (%)", "\x00" * enorme, "#" * enorme]
    tickets = [{"body": x, "user": {"login": f"p{i}"}} for i, x in enumerate(pieges * 14)] + [ticket("a", "+4")]
    t0 = time.perf_counter()
    ok, partages = co.lire(lambda n: tickets)
    assert ok and [p.compte for p in partages] == ["a"] and time.perf_counter() - t0 < 2
    # Connexion très lente : la recherche n'attend pas toutes les pages.
    monkeypatch.setattr(co, "DUREE_MAX_S", -1.0)
    vues: list = []
    assert co.lire(lambda n: vues.append(n) or tickets + [None])[0] and vues == [1]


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
    assert "publics" in textes[0] and f"+{r.reglage['decalage_gpu_mhz']}" in textes[0]


def test_simulation_sans_partage_ni_lecture(app, tmp_path):
    from gpu_tuner.interface.accueil import FenetreAccueil

    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
    rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    carte.sauvegarder()
    f = FenetreAccueil(tmp_path)
    f.afficher_resultats()
    assert f.cartes_resultat[Mode.OC]["partager"].isHidden() and not f.communaute_demandee
