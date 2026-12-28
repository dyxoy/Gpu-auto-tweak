"""Réglage personnalisé (« Mes résultats », « Entrer mes valeurs… ») : les valeurs de l'utilisateur, appliquées
sans test, par la garde, après un avertissement. Cartes simulées seulement : sur le vrai PC, à tester."""

import json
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


def test_jamais_remis_au_demarrage_de_windows(tmp_path):
    """Aucun réglage ne devient permanent sans test de stabilité (28/12/2026), même noté par une ancienne version."""
    from gpu_tuner.interface.materiel import NOTIFICATIONS, demarrage_dans

    carte, p = carte_et_pilote(tmp_path)
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 150})[0]
    resultats.noter_demarrage(tmp_path, True)
    assert not resultats.au_demarrage(tmp_path)
    chemin = tmp_path / "profil.json"
    ancien = {**json.loads(chemin.read_text(encoding="utf-8")), "valide": True, "au_demarrage": True}
    chemin.write_text(json.dumps(ancien), encoding="utf-8")
    vues: list[str] = []
    assert demarrage_dans(tmp_path, p, arret_anormal=False, notifier=lambda t, x: vues.append(x)) == 3
    assert p.lire_reglage()["decalage_gpu_mhz"] == 0 and not resultats.reglage_applique(tmp_path)
    assert vues[0].startswith(NOTIFICATIONS["non_teste"])


@pytest.fixture
def app():
    from PySide6 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_ecran_avertissement_puis_application(app, tmp_path):
    from gpu_tuner.interface.accueil import ATTENTION_PERSONNALISE, FenetreAccueil
    from gpu_tuner.interface.cartes import CarteDemo

    vus: list[tuple[str, str]] = []
    reponses = iter([None, 0])  # avertissement annulé ; puis accepté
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

    f.reglage_personnalise()  # avertissement accepté ; la remise au démarrage n'est pas proposée
    assert resultats.personnalise_actif(dossier)
    assert carte_pour(dossier, None, None).reglage["decalage_gpu_mhz"] == 200
    assert any("Réglage personnalisé appliqué et vérifié" in x and resultats.NON_TESTE in x for _, x in vus)
    assert "réglage personnalisé appliqué" in f.info.text()
    assert f.etat_personnalise.text() == "✔ Appliqué"
    assert not f.case_demarrage.isEnabled() and f.case_demarrage.toolTip() == resultats.NON_TESTE
    f.garder_au_demarrage(True)
    assert vus[-1][1] == resultats.NON_TESTE and not resultats.au_demarrage(dossier)

    f.revenir_origine()
    assert carte_pour(dossier, None, None).reglage["decalage_gpu_mhz"] == 0
    assert not resultats.reglage_applique(dossier)


PLAGES_NVIDIA = {"decalage_gpu_mhz": Plage(-500, 500, 1, 0), "plafond_gpu_mhz": Plage(300, 3300, 15, 0),
                 "decalage_vram_mhz": Plage(-2000, 3000, 1, 0), "limite_puissance_w": Plage(125, 250, 1, 250)}


def saisir_dans_la_fenetre(tmp_path, plages, proposees, gestes):
    """Ouvre la vraie fenêtre, applique `gestes(boite, vu)`, valide ; rend (valeurs, vu)."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialog

    from gpu_tuner.interface.accueil import FenetreAccueil

    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, choisir=lambda t, x, o: None,
                       informer=lambda t, x: None)
    vu: dict = {}

    def agir():
        boite = next(w for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible())
        gestes(boite, vu)
        boite.accept()

    QTimer.singleShot(50, agir)
    return f._saisir_dialogue(plages, proposees), vu


def test_fenetre_overclocking_bornee(app, tmp_path):
    """Comme les logiciels d'overclocking : un curseur et une case liés par réglage, limités aux bornes ;
    l'undervolting est fermé par défaut, donc aucune fréquence maximale posée."""
    from PySide6.QtWidgets import QLabel, QPushButton, QSlider, QSpinBox

    def gestes(boite, vu):
        vu["uv_ouvert"] = boite.findChild(QPushButton, "bouton_uv").isChecked()
        case = boite.findChild(QSpinBox, "oc:decalage_gpu_mhz")
        case.setValue(9999)  # au-delà : ramené au maximum permis
        vu["max"] = case.value()
        vu["curseur"] = boite.findChild(QSlider, "curseur:oc:decalage_gpu_mhz").value()
        vu["texte"] = case.text()
        vram = boite.findChild(QSpinBox, "oc:decalage_vram_mhz")
        vram.lineEdit().setText("+150 MHz")  # « + » tapé comme il est affiché
        vram.interpretText()
        boite.findChild(QSlider, "curseur:oc:limite_puissance_w").setValue(200)  # le curseur règle la case
        vu["textes"] = " ".join(lab.text() for lab in boite.findChildren(QLabel))

    valeurs, vu = saisir_dans_la_fenetre(tmp_path, PLAGES_NVIDIA, {"limite_puissance_w": 250}, gestes)
    assert vu["uv_ouvert"] is False and vu["max"] == vu["curseur"] == 500 and vu["texte"] == "+500 MHz"
    assert "CORE CLOCK (MHz)" in vu["textes"] and "POWER LIMIT (W)" in vu["textes"]
    assert "80\u00a0% de l'origine" in vu["textes"]
    assert valeurs == {"decalage_gpu_mhz": 500, "plafond_gpu_mhz": 0, "decalage_vram_mhz": 150,
                       "limite_puissance_w": 200}


def test_fenetre_undervolting_nvidia(app, tmp_path):
    """« Undervolting » ouvert : Core Clock (l'avance) et la fréquence maximale ; refermé, rien n'est posé."""
    from PySide6.QtWidgets import QPushButton, QSpinBox

    def gestes(boite, vu):
        boite.findChild(QPushButton, "bouton_uv").setChecked(True)
        vu["defaut"] = boite.findChild(QSpinBox, "uv:plafond_gpu_mhz").value()
        boite.findChild(QSpinBox, "uv:plafond_gpu_mhz").setValue(2600)
        boite.findChild(QSpinBox, "oc:decalage_gpu_mhz").setValue(150)

    valeurs, vu = saisir_dans_la_fenetre(tmp_path, PLAGES_NVIDIA, {}, gestes)
    assert vu["defaut"] == 2800  # fréquence d'usine (3300 - 500 d'avance possible) : pas encore de baisse
    assert valeurs == {"decalage_gpu_mhz": 150, "plafond_gpu_mhz": 2600, "decalage_vram_mhz": 0,
                       "limite_puissance_w": 250}

    def refermer(boite, vu):
        boite.findChild(QPushButton, "bouton_uv").setChecked(False)

    valeurs, _ = saisir_dans_la_fenetre(tmp_path, PLAGES_NVIDIA, {"plafond_gpu_mhz": 2600}, refermer)
    assert valeurs["plafond_gpu_mhz"] == 0


def test_choix_et_valeurs_amd():
    """AMD : l'undervolting, c'est la tension ; fermé, elle reste à l'origine. Un réglage sauvegardé avec une
    tension basse rouvre la fenêtre avec l'undervolting ouvert."""
    from gpu_tuner.interface.accueil import choix_propose, valeurs_choisies

    plages = {"freq_max_gpu": Plage(500, 3000, 1, 2500), "tension_gpu": Plage(700, 1150, 5, 1150),
              "freq_max_vram": Plage(2000, 2500, 1, 2250), "limite_puissance_pct": Plage(-10, 15, 1, 0)}
    assert choix_propose(plages, {"tension_gpu": 1150}) == "oc"
    assert choix_propose(plages, {"tension_gpu": 1050}) == "uv"
    lues = {"oc": {"freq_max_gpu": 2400, "freq_max_vram": 2300, "limite_puissance_pct": 10},
            "uv": {"tension_gpu": 1050}}
    assert valeurs_choisies(False, plages, lues) == {"freq_max_gpu": 2400, "tension_gpu": 1150,
                                                    "freq_max_vram": 2300, "limite_puissance_pct": 10}
    assert valeurs_choisies(True, plages, lues)["tension_gpu"] == 1050
    assert choix_propose(PLAGES_NVIDIA, {"plafond_gpu_mhz": 2600}) == "uv"


def test_fleches_du_theme_presentes():
    """Le thème sombre dessine les flèches des cases à chiffres avec ces images (incluses dans la publication)."""
    from gpu_tuner.interface.accueil import ICONES, theme

    for nom in ("fleche_haut.png", "fleche_bas.png"):
        assert (ICONES / nom).is_file()
        assert f"{ICONES.as_posix()}/{nom}" in theme(("Segoe UI", "Segoe UI"))
