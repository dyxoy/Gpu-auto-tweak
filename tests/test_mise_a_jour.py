"""Nouvelle version sur GitHub et paramètres gardés d'une version à l'autre (SPEC.md §15 bis)."""

import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import cli
from gpu_tuner.interface.cli import carte_pour
from gpu_tuner.materiel.simulation import pilote_pour
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import mise_a_jour as maj

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


def version(tag, fichier=True, **autres):
    nom = f"Gpu-auto-tweak-setup-{tag[1:]}.exe"
    return {"tag_name": tag, "draft": False, **autres,
            "assets": [{"browser_download_url": f"{maj.FICHIERS}{tag}/{nom}"}] if fichier else []}


# ---------------------------------------------------------------- comparaison des versions
def test_ordre_des_versions():
    n = maj.numero
    assert n("v0.1.0-demo9") < n("v0.1.0-demo20") < n("0.1.0") < n("v0.1.1-demo1") < n("0.2.0")
    assert n("0.1.0.dev0") is None and n("nimporte") is None


def test_plus_recente():
    publiees = [version("v0.1.0-demo9"), version("v0.1.0-demo21"), version("v0.1.0-demo20"),
                version("v0.1.0-demo22", fichier=False), version("v0.1.0-demo23", draft=True)]
    assert maj.plus_recente("0.1.0-demo19", publiees).nom == "0.1.0-demo21"
    assert maj.plus_recente("0.1.0-demo21", publiees) is None
    # Une vraie version : proposée aux démonstrations, mais jamais une démonstration à une vraie version.
    assert maj.plus_recente("0.1.0-demo21", [*publiees, version("v0.1.0")]).nom == "0.1.0"
    assert maj.plus_recente("0.1.0", [version("v0.2.0-demo1")]) is None


@pytest.mark.parametrize("adresse", [
    "https://exemple.invalid/Gpu-auto-tweak-setup-0.2.0.exe", maj.FICHIERS + "v0.2.0/../../../../../autre/depot/x.exe",
    maj.FICHIERS + "v0.3.0/x.exe", maj.FICHIERS + "v0.2.0/x.exe?y=z.exe", maj.FICHIERS + "v0.2.0/x.exe#z.exe",
    maj.FICHIERS + "v0.2.0/x.exe\n", maj.FICHIERS.replace("https", "http") + "v0.2.0/x.exe"])
def test_adresse_etrangere_refusee(adresse):
    v = version("v0.2.0")
    assert maj.plus_recente("0.1.0", [v]).installateur == maj.FICHIERS + "v0.2.0/Gpu-auto-tweak-setup-0.2.0.exe"
    v["assets"][0]["browser_download_url"] = adresse
    assert maj.plus_recente("0.1.0", [v]) is None


def test_verification_ratee_ou_inutile():
    def hors_ligne():
        raise OSError("pas de réseau")

    assert maj.verifier("0.1.0-demo19", hors_ligne) == (False, None)
    assert maj.verifier("0.1.0-demo19", lambda: {"message": "limite atteinte"}) == (False, None)
    assert maj.verifier("0.1.0.dev0", lambda: pytest.fail("développement : aucune question")) == (False, None)
    assert maj.verifier("0.1.0-demo19", lambda: []) == (True, None)


def test_tache_de_demarrage_ne_verifie_jamais(monkeypatch, tmp_path):
    from gpu_tuner.interface import gui, materiel

    monkeypatch.setattr(maj, "lire_versions", lambda: pytest.fail("GitHub interrogé au démarrage de Windows"))
    monkeypatch.setattr(maj, "verifier", lambda *a: pytest.fail("vérification au démarrage de Windows"))
    monkeypatch.setattr(materiel, "demarrage", lambda base, notifier: 0)
    monkeypatch.setattr(sys, "argv", ["gpu-tuner.exe", "--dossier", str(tmp_path), "--demarrage"])
    assert gui.main() == 0


# ---------------------------------------------------------------- la fenêtre
@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def fenetre(dossier, choix=0, taches=None):
    from gpu_tuner.interface.accueil import FenetreAccueil

    vus: list = []

    def choisir(titre, texte, options):
        vus.append((titre, texte))
        return choix

    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=choisir,
                       informer=lambda t, x: vus.append((t, x)), taches=taches)
    return f, vus


def ouvrir(app, f, reponse=(False, None)):
    appels: list = []
    fini: list = []
    pret = threading.Event()

    def verifier():
        appels.append(1)
        pret.wait(5)  # la réponse arrive une fois l'attente en place
        return reponse

    f.ouverture(verifier)
    f._verification.fini.connect(lambda *a: fini.append(a))
    pret.set()
    t0 = time.time()
    while not fini and time.time() - t0 < 5:
        app.processEvents()
        time.sleep(0.005)
    return appels


def test_bouton_nouvelle_version(app, tmp_path):
    f, vus = fenetre(tmp_path)
    adresses: list = []
    f._ouvrir_adresse = adresses.append
    nouvelle = maj.Version("0.1.0-demo21", maj.FICHIERS + "v0.1.0-demo21/x.exe")
    assert ouvrir(app, f, (True, nouvelle)) == [1]
    assert not f.b_version.isHidden() and "0.1.0-demo21" in f.b_version.text()
    assert not adresses  # rien n'est téléchargé sans clic
    f.b_version.click()
    assert adresses == [nouvelle.installateur] and "sans rien désinstaller" in vus[-1][1]
    f.afficher_resultats()
    f.afficher_accueil()


def test_a_jour_ou_hors_ligne(app, tmp_path):
    f, vus = fenetre(tmp_path)
    ouvrir(app, f, (True, None))
    assert f.b_version.isHidden() and f.version.text().endswith("à jour")
    f, vus = fenetre(tmp_path)
    ouvrir(app, f, (False, None))
    assert f.b_version.isHidden() and "à jour" not in f.version.text() and not vus


# ---------------------------------------------------------------- paramètres gardés
def installe(base, mode=Mode.OC, personnalise=False):
    """Un réglage appliqué, la case cochée, dans `<base>/materiel`."""
    d = base / "materiel"
    d.mkdir()
    carte = carte_pour(d, "nvidia-rtx50", 1)
    res, _ = rechercher_en_simulation(carte, d, Options(mode=mode, duree=Duree.RAPIDE))
    assert res.statut == "valide"
    p = pilote_pour(carte)
    r = resultats.lire(d)[mode]
    valeurs = {**r.reglage.en_dict(), "decalage_gpu_mhz": 30}
    ok, motif = (resultats.appliquer_personnalise(p, d, valeurs) if personnalise
                 else resultats.appliquer(p, d, r))
    assert ok, motif
    carte.sauvegarder()
    resultats.noter_demarrage(d, True)
    return d


def lu(d):
    return pilote_pour(carte_pour(d, None, None)).lire_reglage()


def test_mise_a_jour_par_dessus_garde_tout(app, tmp_path):
    d = installe(tmp_path)
    avant, profil = lu(d), (d / "profil.json").read_bytes()
    taches: list = []
    f, vus = fenetre(d, taches=lambda a: taches.append(a) or 0)
    ouvrir(app, f)
    assert not vus and lu(d) == avant and (d / "profil.json").read_bytes() == profil
    assert [t[1] for t in taches] == ["/Create"]  # la tâche suit la version installée
    assert f.case_demarrage.isChecked()


@pytest.mark.parametrize("personnalise", [False, True])
def test_desinstaller_reinstaller_propose_le_reglage(app, tmp_path, monkeypatch, personnalise):
    from gpu_tuner.systeme import tache_demarrage

    monkeypatch.setattr(tache_demarrage, "supprimer_tache", lambda *a: None)
    d = installe(tmp_path, personnalise=personnalise)
    avant = dict(lu(d))
    assert cli.main(["--dossier", str(tmp_path), "desinstallation"]) == 0
    assert dict(lu(d)) != avant and Mode.OC in resultats.lire(d)
    taches: list = []
    f, vus = fenetre(d, taches=lambda a: taches.append(a) or 0)
    assert not resultats.reglage_applique(d)
    ouvrir(app, f)
    assert [t for t, _ in vus] == ["Votre réglage a été retrouvé"], vus
    assert dict(lu(d)) == avant and resultats.personnalise_actif(d) is personnalise
    # Des valeurs saisies à la main, jamais testées, ne reviennent pas au démarrage.
    assert resultats.au_demarrage(d) is not personnalise and bool(taches) is not personnalise
    vus.clear()
    ouvrir(app, f)
    assert not vus  # demandé une seule fois


def test_desinstallation_ne_passe_pas_pour_un_plantage(tmp_path):
    from gpu_tuner.journal import lire_journal

    d = installe(tmp_path)
    cli.main(["--dossier", str(tmp_path), "desinstallation"])
    chemin = d / "essais.jsonl"
    assert lire_journal(chemin).etat_derniere_session() == "terminee"
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    assert "désinstallation" in lignes[-1]
    # Une vraie interruption avant la désinstallation reste une interruption.
    chemin.write_text("\n".join([*lignes[:len(lignes) // 2], lignes[-1]]) + "\n", encoding="utf-8")
    assert lire_journal(chemin).etat_derniere_session() == "interrompue"


def test_reglage_retrouve_refuse(app, tmp_path):
    d = installe(tmp_path)
    cli.main(["--dossier", str(tmp_path), "desinstallation"])
    origine = dict(lu(d))
    taches: list = []
    f, vus = fenetre(d, choix=None, taches=lambda a: taches.append(a) or 0)
    ouvrir(app, f)
    assert dict(lu(d)) == origine and not taches and not f.case_demarrage.isChecked()
    assert Mode.OC in resultats.lire(d)


def test_autre_carte_ou_profil_abime_rien_n_est_repris(app, tmp_path):
    d = installe(tmp_path)
    cli.main(["--dossier", str(tmp_path), "desinstallation"])
    garde = d / resultats.PROFIL_DESINSTALLE
    p = json.loads(garde.read_text(encoding="utf-8"))
    for contenu in (json.dumps({**p, "empreinte": "autre|carte"}), "pas du json", "[]"):
        garde.write_text(contenu, encoding="utf-8")
        f, vus = fenetre(d)
        ouvrir(app, f)
        assert not vus and not (d / "profil.json").exists() and not garde.exists()


def test_pilote_change_entre_temps_le_dit(app, tmp_path):
    d = installe(tmp_path)
    cli.main(["--dossier", str(tmp_path), "desinstallation"])
    garde = d / resultats.PROFIL_DESINSTALLE
    p = json.loads(garde.read_text(encoding="utf-8"))
    p["empreinte"] = p["empreinte"].replace(p["pilote"], "600.00")
    p["pilote"] = "600.00"
    garde.write_text(json.dumps(p), encoding="utf-8")
    f, vus = fenetre(d, choix=None)
    ouvrir(app, f)
    assert "le pilote de la carte a changé" in vus[0][1]


def test_installateur_ne_touche_pas_aux_donnees():
    iss = (Path(__file__).parents[1] / "installateur" / "gpu-tuner.iss").read_text(encoding="utf-8-sig")
    code = "\n".join(x for x in iss.splitlines() if not x.lstrip().startswith(";"))
    assert "AppId=gpu-tuner\n" in code  # même identifiant : installation par-dessus, sans désinstaller
    assert "localappdata" not in code.lower() and "[UninstallDelete]" not in code
