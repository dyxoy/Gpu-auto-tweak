"""Réglage personnalisé (« Mes résultats », « Entrer mes valeurs… ») : les valeurs de l'utilisateur, appliquées
sans test, par la garde, après un avertissement. Cartes simulées seulement : sur le vrai PC, à tester."""

import os

import pytest

from gpu_tuner import resultats
from gpu_tuner.interface.cli import carte_pour
from gpu_tuner.materiel.simulation import creer_scenario, pilote_pour
from gpu_tuner.modeles import Marque, Plage, Reglage
from gpu_tuner.securite.bornes import PERSONNALISE, bornes_application, bornes_personnalisees

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def carte_et_pilote(dossier, scenario="nvidia-rtx50"):
    carte = carte_pour(dossier, scenario, 1)
    return carte, pilote_pour(carte)


def test_bornes_personnalisees_gardent_les_securites():
    plages = {"decalage_gpu_mhz": Plage(-1000, 1000, 1, 0), "plafond_gpu_mhz": Plage(210, 3300, 15, 0),
              "decalage_vram_mhz": Plage(-2000, 6000, 1, 0), "limite_puissance_w": Plage(125, 300, 1, 250)}
    origine = Reglage(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=0, limite_puissance_w=250)
    b = bornes_personnalisees(Marque.NVIDIA, plages, origine)
    assert (b.plages["decalage_gpu_mhz"].min, b.plages["decalage_gpu_mhz"].max) == (-500, 500)  # nos bornes
    assert (b.plages["decalage_vram_mhz"].min, b.plages["decalage_vram_mhz"].max) == (-2000, 3000)
    assert (b.plages["limite_puissance_w"].min, b.plages["limite_puissance_w"].max) == (125, 300)  # fabricant
    # Aucune règle de mode : un décalage sans plafond, ou la mémoire seule, sont permis…
    assert b.verifier(Reglage(decalage_gpu_mhz=300, plafond_gpu_mhz=0, decalage_vram_mhz=500,
                              limite_puissance_w=300)) is None
    # …mais jamais hors des bornes.
    assert "hors bornes" in b.verifier(Reglage(decalage_gpu_mhz=900, plafond_gpu_mhz=0, decalage_vram_mhz=0,
                                               limite_puissance_w=250))
    assert "hors bornes" in b.verifier(Reglage(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=0,
                                               limite_puissance_w=320))

    amd = {"freq_max_gpu": Plage(500, 3000, 1, 2500), "tension_gpu": Plage(700, 1175, 1, 1150),
           "freq_max_vram": Plage(2000, 2300, 1, 2000), "limite_puissance_pct": Plage(-10, 15, 1, 0)}
    o = Reglage(freq_max_gpu=2500, tension_gpu=1150, freq_max_vram=2000, limite_puissance_pct=0)
    b = bornes_personnalisees(Marque.AMD, amd, o)
    assert b.plages["tension_gpu"].max == 1150  # jamais au-dessus de l'origine


def test_mode_1_applique_avec_la_puissance_relevee():
    """Bug corrigé le 21/12/2026 : « Appliquer » et la tâche de démarrage refusaient un résultat du mode 1 dont la
    limite de puissance était relevée (bornes calculées sans la hausse permise au mode 1)."""
    plages = {"decalage_gpu_mhz": Plage(-1000, 1000, 1, 0), "plafond_gpu_mhz": Plage(210, 3300, 15, 0),
              "decalage_vram_mhz": Plage(-2000, 6000, 1, 0), "limite_puissance_w": Plage(125, 300, 1, 220)}
    origine = Reglage(decalage_gpu_mhz=0, plafond_gpu_mhz=0, decalage_vram_mhz=0, limite_puissance_w=220)
    oc = Reglage(decalage_gpu_mhz=300, plafond_gpu_mhz=0, decalage_vram_mhz=500, limite_puissance_w=300)
    assert bornes_application(Marque.NVIDIA, "oc", plages, origine).verifier(oc) is None
    assert bornes_application(Marque.NVIDIA, "uv", plages, origine).plages["limite_puissance_w"].max == 220
    assert bornes_application(Marque.NVIDIA, PERSONNALISE, plages, origine).libre


def test_appliquer_relire_revenir(tmp_path):
    carte, p = carte_et_pilote(tmp_path)
    plages, proposees = resultats.plages_personnalisees(p, tmp_path)
    assert set(plages) == set(proposees) == {"decalage_gpu_mhz", "plafond_gpu_mhz", "decalage_vram_mhz",
                                             "limite_puissance_w"}
    origine = dict(p.lire_reglage())
    valeurs = {**proposees, "decalage_gpu_mhz": 300, "decalage_vram_mhz": 500, "plafond_gpu_mhz": 0}
    ok, motif = resultats.appliquer_personnalise(p, tmp_path, valeurs)
    assert ok, motif
    assert p.lire_reglage()["decalage_gpu_mhz"] == 300 and p.lire_reglage()["decalage_vram_mhz"] == 500
    assert resultats.personnalise_actif(tmp_path) and resultats.reglage_applique(tmp_path)
    assert resultats.actif(tmp_path) is None  # aucun des trois modes n'est « appliqué »
    # Les valeurs sont gardées : proposées à la prochaine ouverture.
    assert resultats.plages_personnalisees(p, tmp_path)[1]["decalage_gpu_mhz"] == 300

    ok, _ = resultats.revenir_origine(p, tmp_path)
    assert ok and dict(p.lire_reglage()) == origine and not resultats.reglage_applique(tmp_path)


@pytest.mark.parametrize("valeurs,motif", [
    ({"decalage_gpu_mhz": 900}, "sécurités"),  # au-delà de nos ±500 MHz
    ({"limite_puissance_w": 10_000}, "sécurités"),  # au-delà du maximum du fabricant
    ({"decalage_gpu_mhz": "beaucoup"}, "non entières"),
])
def test_valeurs_refusees_rien_n_est_ecrit(tmp_path, valeurs, motif):
    carte, p = carte_et_pilote(tmp_path)
    avant = dict(p.lire_reglage())
    ok, message = resultats.appliquer_personnalise(p, tmp_path, valeurs)
    assert not ok and motif in message
    assert dict(p.lire_reglage()) == avant and carte.appels_ecriture == []
    assert not resultats.reglage_applique(tmp_path)


def test_amd_tension_au_dessus_de_l_origine_refusee(tmp_path):
    carte = creer_scenario("amd", 1)
    p = pilote_pour(carte)
    o = dict(p.lire_reglage())
    ok, message = resultats.appliquer_personnalise(p, tmp_path, {"tension_gpu": o["tension_gpu"] + 10})
    assert not ok and "sécurités" in message and carte.appels_ecriture == []
    ok, message = resultats.appliquer_personnalise(p, tmp_path, {"tension_gpu": o["tension_gpu"] - 50})
    assert ok, message


def test_remis_au_demarrage_de_windows(tmp_path):
    from gpu_tuner.interface.materiel import demarrage_dans

    carte, p = carte_et_pilote(tmp_path)
    ok, _ = resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 150, "decalage_vram_mhz": 400})
    assert ok
    resultats.noter_demarrage(tmp_path, True)
    origine = Reglage(resultats._profil(tmp_path)["origine"])
    resultats._garde(p, PERSONNALISE, origine).restaurer("redémarrage simulé")  # le redémarrage efface tout
    assert demarrage_dans(tmp_path, p, arret_anormal=False) == 0
    assert p.lire_reglage()["decalage_gpu_mhz"] == 150 and p.lire_reglage()["decalage_vram_mhz"] == 400
    resultats._garde(p, PERSONNALISE, origine).restaurer("redémarrage simulé")
    assert demarrage_dans(tmp_path, p, arret_anormal=True) == 3  # après un plantage : rien n'est remis
    assert p.lire_reglage()["decalage_gpu_mhz"] == 0 and not resultats.reglage_applique(tmp_path)


@pytest.fixture
def app():
    from PySide6 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_ecran_avertissement_puis_application(app, tmp_path):
    from gpu_tuner.interface.accueil import ATTENTION_PERSONNALISE, FenetreAccueil
    from gpu_tuner.interface.cartes import CarteDemo

    vus: list[tuple[str, str]] = []
    reponses = iter([None, 0, 1])  # avertissement annulé ; puis accepté ; puis « Non, seulement maintenant »
    saisies: list[dict] = []

    def choisir(titre, texte, options):
        vus.append((titre, texte))
        return next(reponses)

    def saisir(plages, proposees):
        saisies.append(proposees)
        return {**proposees, "decalage_gpu_mhz": 200}

    dossier = tmp_path / "d"
    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=choisir, informer=lambda t, x: vus.append((t, x)),
                       saisir=saisir, carte=CarteDemo(dossier, "nvidia-rtx50", 1))
    f.afficher_resultats()
    assert f.b_personnalise.isEnabled() and not f.etat_personnalise.isVisible()

    f.reglage_personnalise()  # avertissement : « Annuler »
    assert vus[0] == ("Attention : réglage non testé", ATTENTION_PERSONNALISE)
    assert not resultats.reglage_applique(dossier)
    assert carte_pour(dossier, None, None).appels_ecriture == []

    f.reglage_personnalise()  # avertissement accepté, puis pas de remise au démarrage
    assert resultats.personnalise_actif(dossier)
    assert carte_pour(dossier, None, None).reglage["decalage_gpu_mhz"] == 200
    assert any("Réglage personnalisé appliqué et vérifié" in x and "Entrer mes valeurs" in x for _, x in vus)
    assert "réglage personnalisé appliqué" in f.info.text()
    assert f.etat_personnalise.text() == "✔ Appliqué"

    f.revenir_origine()
    assert carte_pour(dossier, None, None).reglage["decalage_gpu_mhz"] == 0
    assert not resultats.reglage_applique(dossier)


def test_fenetre_de_saisie_bornee(app, tmp_path):
    """La vraie fenêtre de saisie : une case par réglage, limitée aux bornes permises."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QSpinBox

    from gpu_tuner.interface.accueil import FenetreAccueil

    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, choisir=lambda t, x, o: None,
                       informer=lambda t, x: None)
    plages = {"decalage_gpu_mhz": Plage(-500, 500, 1, 0), "plafond_gpu_mhz": Plage(210, 3300, 15, 0),
              "decalage_vram_mhz": Plage(-2000, 3000, 1, 0), "limite_puissance_w": Plage(125, 250, 1, 250)}
    vu: dict = {}

    def remplir():
        boite = next(w for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible())
        cases = boite.findChildren(QSpinBox)
        vu["n"] = len(cases)
        vu["textes"] = " ".join(lab.text() for lab in boite.findChildren(QLabel))
        cases[0].setValue(9999)  # au-delà : ramené au maximum permis
        vu["max"] = cases[0].value()
        boite.accept()

    QTimer.singleShot(50, remplir)
    valeurs = f._saisir_dialogue(plages, {"decalage_gpu_mhz": 0, "plafond_gpu_mhz": 0, "decalage_vram_mhz": 0,
                                          "limite_puissance_w": 250})
    textes = vu.pop("textes")
    assert vu == {"n": 4, "max": 500}
    # L'undervolting NVIDIA (décalage + plafond) est expliqué dans la fenêtre.
    assert "Plafond de fréquence (undervolting)" in textes and "Undervolting sur NVIDIA" in textes
    assert valeurs == {"decalage_gpu_mhz": 500, "plafond_gpu_mhz": 0, "decalage_vram_mhz": 0,
                       "limite_puissance_w": 250}


def test_fleches_du_theme_presentes():
    """Le thème sombre dessine les flèches des cases à chiffres avec ces images (incluses dans la publication)."""
    from gpu_tuner.interface.accueil import ICONES, theme

    for nom in ("fleche_haut.png", "fleche_bas.png"):
        assert (ICONES / nom).is_file()
        assert f"{ICONES.as_posix()}/{nom}" in theme(("Segoe UI", "Segoe UI"))
