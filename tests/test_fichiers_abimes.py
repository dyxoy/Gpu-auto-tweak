"""Fichiers locaux abîmés (le PC plante exprès pendant les recherches) et carte graphique remplacée.

Un fichier peut rester vide, coupé, rempli de zéros, ou avoir été modifié par un autre programme : la fenêtre s'ouvre
quand même, la tâche de démarrage répond, le surveillant et la désinstallation remettent la carte à SON origine.
Cartes simulées et NVML imité ; à tester sur le PC."""

from __future__ import annotations

import json
import os
import shutil

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface.materiel import NOTIFICATIONS, Materiel, demarrage_dans
from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Duree, Mode, Plage, Reglage
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.securite.origine import noter_origine, origine_notee, origine_relue
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import reprise_auto
from tests.test_recherche_reelle import Windows

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(scope="module")
def modele(tmp_path_factory):
    """Un vrai dossier : un résultat appliqué et gardé au démarrage, une recherche en pause, un réglage personnalisé."""
    d = tmp_path_factory.mktemp("modele")
    carte = creer_scenario("nvidia-rtx50", 1)
    res, _ = rechercher_en_simulation(carte, d, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    assert res.statut == "valide"
    vus = []

    def session(s):
        s.observateur = lambda e, x: (vus.append(1), setattr(s, "pause_demandee", len(vus) >= 4)) if e == "verdict" else None
    res, _ = rechercher_en_simulation(carte, d, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE), sur_session=session)
    assert res.statut == "pause"
    p = pilote_pour(carte)
    assert resultats.appliquer_personnalise(p, d, {"decalage_gpu_mhz": 60})[0]
    assert resultats.appliquer(p, d, resultats.lire(d)[Mode.OC])[0]
    resultats.noter_demarrage(d, True)
    sv.ecrire_materiel(d, "nvidia", 0)
    (d / "outils_chemins.json").write_text('{"furmark": "C:/f.exe"}', encoding="utf-8")
    return d, dict(carte.reglage)


def copie(modele, tmp_path, nom):
    d = tmp_path / nom / "materiel"
    shutil.copytree(modele[0], d)
    return d


def carte_neuve(modele=None):
    """La carte du dossier, à l'origine (Windows vient de redémarrer) ou encore réglée."""
    c = creer_scenario("nvidia-rtx50", 1)
    if modele is not None:
        c.reglage.update(modele[1])
        assert c.reglage != c.origine
    return c


@pytest.fixture
def surveille(monkeypatch):
    """La carte que le surveillant et la désinstallation ouvrent eux-mêmes."""
    monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)

    def brancher(*cartes):
        monkeypatch.setattr(sv, "_pilote_reel", None)
        monkeypatch.setattr(sv, "ouvrir_nvml", lambda: NvmlSimule(list(cartes)))
        return cartes[0]
    return brancher


ABIMES = {"vide": lambda b: b"", "zéros": lambda b: b"\0" * len(b), "coupé": lambda b: b[: len(b) // 2],
          "nombre": lambda b: b"42", "vide mais valable": lambda b: b"{}", "sans fin": lambda b: b"[" * 20000}
FICHIERS = ["profil.json", "origine.json", "materiel.json", "essais.jsonl", "resultats/oc.json",
            "resultats/personnalise.json", "outils_chemins.json"]


@pytest.mark.parametrize("fichier", FICHIERS)
def test_un_fichier_abime_ne_bloque_rien(app, modele, tmp_path, surveille, fichier):
    from gpu_tuner.interface.cartes import CarteReelle
    from tests.test_chasse_interface import fenetre

    for nom, abimer in ABIMES.items():
        def dossier(quoi, nom=nom, abimer=abimer):
            d = copie(modele, tmp_path, f"{nom}-{quoi}")
            (d / fichier).write_bytes(abimer((d / fichier).read_bytes()))
            return d

        carte, d = carte_neuve(modele), dossier("fenetre")
        m = Materiel(nvml=NvmlSimule([carte]), systeme=Windows(), tension=lambda n: None, taches=lambda a: 0)
        f, messages = fenetre(d, carte=CarteReelle(d, materiel=m, outils=lambda d, a: {}),
                              saisir=lambda plages, proposees: dict(proposees))
        f.ouverture(lambda: (False, None))
        f.afficher_resultats()
        f.reglage_personnalise()
        f.revenir_origine()
        assert carte.reglage == carte.origine, (nom, messages[-1:])
        f.close()

        carte = carte_neuve()
        code = demarrage_dans(dossier("demarrage"), PiloteNvml(NvmlSimule([carte]), 0), False, lambda t, x: None)
        assert code == 0 or carte.reglage == carte.origine, nom

        carte = surveille(carte_neuve(modele))
        assert sv.restaurer(dossier("surveillant"), "essai") is True, nom
        assert carte.reglage == carte.origine, nom


@pytest.mark.parametrize(("cle", "valeur"), [("mode", "inconnu"), ("reglage", {"decalage_gpu_mhz": "60"}),
                                             ("reglage", None), ("empreinte", 3), ("origine", [1])])
def test_profil_incoherent_dit_une_seule_fois(modele, tmp_path, cle, valeur):
    d = copie(modele, tmp_path, "a")
    profil = json.loads((d / "profil.json").read_text(encoding="utf-8"))
    profil[cle] = valeur
    (d / "profil.json").write_text(json.dumps(profil), encoding="utf-8")
    assert resultats.actif(d) is None and not resultats.reglage_applique(d)
    carte, vues = carte_neuve(), []
    p = PiloteNvml(NvmlSimule([carte]), 0)
    assert demarrage_dans(d, p, False, lambda t, x: vues.append(x)) == 1
    assert demarrage_dans(d, p, False, lambda t, x: vues.append(x)) == 0  # le redémarrage suivant : plus rien à dire
    assert len(vues) == 1 and vues[0].startswith(NOTIFICATIONS["refus"]) and carte.appels_ecriture == []


def test_profil_sans_origine_utilisable(modele, tmp_path):
    d = copie(modele, tmp_path, "a")
    profil = json.loads((d / "profil.json").read_text(encoding="utf-8"))
    del profil["origine"]
    (d / "profil.json").write_text(json.dumps(profil), encoding="utf-8")
    carte = carte_neuve(modele)
    p = PiloteNvml(NvmlSimule([carte]), 0)
    assert resultats.toujours_en_place(p, d)
    assert resultats.revenir_origine(p, d)[0] and carte.reglage == carte.origine


def test_journal_lignes_impossibles_ignorees(modele, tmp_path):
    """Une ligne d'une autre forme compte comme une ligne tronquée ; un verdict perdu rend son essai instable."""
    d = copie(modele, tmp_path, "a")
    avant = lire_journal(d / "essais.jsonl")
    assert avant.lignes_illisibles == 0
    lignes = (d / "essais.jsonl").read_text(encoding="utf-8").splitlines()
    dernier = max(i for i, x in enumerate(lignes) if json.loads(x)["type"] == "verdict")
    perdu = json.loads(lignes[dernier])
    lignes[dernier] = json.dumps({**perdu, "verdict": "peut-être"})
    folles = ["42", "[]", '"x"', "null", "[" * 20000, '{"n": "1", "type": "verdict"}', '{"type": "debut_session"}',
              '{"n": 9, "type": "reference", "reference": {"score": Infinity}}',
              '{"n": 9, "type": "origine", "reglage": {"decalage_gpu_mhz": 1.5}}']
    (d / "essais.jsonl").write_text("\n".join([*folles, *lignes, ""]), encoding="utf-8")
    apres = lire_journal(d / "essais.jsonl")
    assert apres.lignes_illisibles == len(folles) + 1 and len(apres.entrees) == len(avant.entrees) - 1
    assert [e["essai"] for e in apres.essais_ouverts(apres.chaine_de_reprise())] == [perdu["essai"]]
    assert resultats.recherche_en_pause(d) is not None  # l'avancée reste utilisable
    assert Journal(d / "essais.jsonl").ecrire("info", cle="suite")["n"] > avant.entrees[-1]["n"]


def test_resultat_abime_absent(modele, tmp_path):
    d = copie(modele, tmp_path, "a")
    c = d / "resultats" / "oc.json"
    bon = json.loads(c.read_text(encoding="utf-8"))
    for cle, valeur in (("mesures", [{"mesure": "Score", "avant": "1"}]), ("mesures", [3]), ("date", 5), ("mode", "uv"),
                        ("duree_s", "x"), ("reglage", {}), ("origine", {"decalage_gpu_mhz": 1.0})):
        c.write_text(json.dumps({**bon, cle: valeur}), encoding="utf-8")
        assert resultats.lire(d) == {}, (cle, valeur)
    c.write_text(json.dumps(bon), encoding="utf-8")
    assert list(resultats.lire(d)) == [Mode.OC]


# ---------------------------------------------------------------- l'origine relue
PLAGES = {"decalage_gpu_mhz": Plage(-1000, 1000, 1, 0), "plafond_gpu_mhz": Plage(210, 3300, 15, 0),
          "decalage_vram_mhz": Plage(0, 0, 1, 0), "limite_puissance_w": Plage(125, 300, 1, 220)}
ORIGINE = {"decalage_gpu_mhz": 0, "plafond_gpu_mhz": 0, "decalage_vram_mhz": 0, "limite_puissance_w": 220}


def test_origine_relue():
    assert origine_relue(ORIGINE, PLAGES) == Reglage(ORIGINE)
    assert origine_relue({**ORIGINE, "limite_puissance_w": 301}, PLAGES) is not None  # arrondi du pilote (milliwatts)
    assert origine_relue({**ORIGINE, "decalage_vram_mhz": 40}, PLAGES) is not None  # non réglable : jamais écrit
    for autre in ({**ORIGINE, "limite_puissance_w": 450}, {**ORIGINE, "decalage_gpu_mhz": 5000},
                  {**ORIGINE, "decalage_gpu_mhz": True}, {**ORIGINE, "decalage_gpu_mhz": 0.0}, {**ORIGINE, "x": 1},
                  {"decalage_gpu_mhz": 0}, {}, None, [], "x"):
        assert origine_relue(autre, PLAGES) is None, autre


def test_origine_notee_avec_sa_carte(tmp_path):
    p, autre = (pilote_pour(creer_carte("nvidia", g)) for g in (1, 2))
    origine = p.lire_reglage()
    reglee = Reglage(origine, decalage_gpu_mhz=45)  # un réglage de l'utilisateur, d'avant la recherche
    noter_origine(tmp_path, reglee, p.identifier())
    assert origine_notee(tmp_path, p) == reglee
    assert origine_notee(tmp_path, autre) == autre.lire_reglage()  # une autre carte : ses valeurs d'usine
    (tmp_path / "origine.json").write_text(json.dumps(reglee.en_dict()), encoding="utf-8")  # anciennes versions
    assert origine_notee(tmp_path, p) == reglee


# ---------------------------------------------------------------- carte graphique remplacée
def carte_reglable(graine):
    return creer_carte("nvidia", graine, architecture=10, api_decalages="r555", plage_gpu=[-1000, 1000],
                       plage_vram=[-2000, 6000])


@pytest.mark.parametrize("graines", [(10, 9), (3, 5)])
@pytest.mark.parametrize("quoi", ["démarrage", "revenir", "désinstallation"])
def test_carte_remplacee_garde_ses_propres_valeurs(tmp_path, surveille, graines, quoi):
    """La nouvelle carte recevait la limite de puissance de l'ancienne (285 W au lieu de 320 W)."""
    ancienne, nouvelle = (carte_reglable(g) for g in graines)
    assert ancienne.origine["limite_puissance_w"] != nouvelle.origine["limite_puissance_w"]
    assert resultats.appliquer_personnalise(PiloteNvml(NvmlSimule([ancienne]), 0), tmp_path, {"decalage_gpu_mhz": 60})[0]
    resultats.noter_demarrage(tmp_path, True)
    resultats.noter_maj_pilote(tmp_path, True)
    sv.ecrire_materiel(tmp_path, "nvidia", 0)
    p = PiloteNvml(NvmlSimule([surveille(nouvelle)]), 0)
    if quoi == "démarrage":
        vues = []
        assert demarrage_dans(tmp_path, p, False, lambda t, x: vues.append(x)) == 3
        assert vues[0].startswith(NOTIFICATIONS["carte"])
    elif quoi == "revenir":
        assert resultats.revenir_origine(p, tmp_path)[0]
    else:
        assert sv.restaurer(tmp_path, "désinstallation") is True
    assert nouvelle.reglage == nouvelle.origine
    watts = [v for nom, v in nouvelle.appels_ecriture if "Power" in nom]
    assert set(watts) <= {nouvelle.origine["limite_puissance_w"] * 1000}


def test_reglage_refuse_au_demarrage(tmp_path):
    """Le nouveau pilote permet moins qu'avant : l'origine est remise et la notification le dit."""
    carte = creer_scenario("nvidia-rtx50", 1)
    p = PiloteNvml(NvmlSimule([carte]), 0)
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 60})[0]
    resultats.noter_demarrage(tmp_path, True)
    profil = json.loads((tmp_path / "profil.json").read_text(encoding="utf-8"))
    profil["reglage"]["decalage_gpu_mhz"] = 5000
    (tmp_path / "profil.json").write_text(json.dumps(profil), encoding="utf-8")
    carte.reglage.update(carte.origine)
    vues = []
    assert demarrage_dans(tmp_path, p, False, lambda t, x: vues.append(x)) == 3
    assert vues[0].startswith(NOTIFICATIONS["refus"]) and carte.reglage == carte.origine
    assert not resultats.reglage_applique(tmp_path)


# ---------------------------------------------------------------- surveillant : quelle carte ?
def test_surveillant_fichier_de_carte_abime(tmp_path, surveille):
    noter_origine(tmp_path, Reglage(creer_scenario("nvidia-rtx50", 1).origine),
                  PiloteNvml(NvmlSimule([creer_scenario("nvidia-rtx50", 1)]), 0).identifier())
    for contenu in ("", "{}", '{"marque": "nvidia", "index": 7}', '{"marque": "nvidia", "index": "0"}'):
        (tmp_path / "materiel.json").write_text(contenu, encoding="utf-8")
        carte = carte_neuve()
        carte.reglage["decalage_gpu_mhz"] = 90
        surveille(carte)
        assert sv.restaurer(tmp_path, "essai") is True and carte.reglage == carte.origine, contenu
        # Deux cartes : laquelle ? Jamais au hasard.
        surveille(carte_neuve(), creer_scenario("nvidia-rtx50", 2))
        assert sv.restaurer(tmp_path, "essai") is False, contenu


# ---------------------------------------------------------------- reprise automatique
def test_accord_de_reprise_abime(tmp_path):
    c = tmp_path / reprise_auto.FICHIER
    assert reprise_auto.lire_accord(tmp_path) is None
    for contenu in ("", "[]", "[" * 20000, "3"):
        c.write_text(contenu, encoding="utf-8")
        assert reprise_auto.lire_accord(tmp_path) is None
    c.write_text('{"chemins": ["x"], "copie": "C:/Windows/x.exe", "reprises": -1}', encoding="utf-8")
    # Le fichier noté est écrit puis ouvert avec les droits administrateur : un texte, rien d'autre.
    assert reprise_auto.lire_accord(tmp_path) == {"chemins": {}, "copie": None, "reprises": reprise_auto.REPRISES_MAX,
                                                  "redemarrage": False}
    c.write_text('{"redemarrage": "oui"}', encoding="utf-8")
    assert reprise_auto.lire_accord(tmp_path)["redemarrage"] is False
    reprise_auto.noter_accord(tmp_path, {"furmark": "C:/f.exe", "jeu": None}, "C:/r.txt")
    assert reprise_auto.lire_accord(tmp_path) == {"chemins": {"furmark": "C:/f.exe"}, "copie": "C:/r.txt", "reprises": 0,
                                                  "redemarrage": False}
