"""Nouvelle version sur GitHub et paramètres gardés d'une version à l'autre (SPEC.md §15 bis)."""

import hashlib
import json
import os
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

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


def proposee(actuelle, publiees, betas=None):
    betas = maj.Version(actuelle, "").beta if betas is None else betas
    return maj.a_proposer(maj.plus_recentes(actuelle, publiees), betas)


def test_plus_recente():
    publiees = [version("v0.1.0-demo9"), version("v0.1.0-demo21"), version("v0.1.0-demo20"),
                version("v0.1.0-demo22", fichier=False), version("v0.1.0-demo23", draft=True)]
    assert proposee("0.1.0-demo19", publiees).nom == "0.1.0-demo21"
    assert proposee("0.1.0-demo21", publiees) is None
    assert [v.nom for v in maj.plus_recentes("0.1.0-demo9", publiees)] == ["0.1.0-demo21", "0.1.0-demo20"]
    # Une vraie version : proposée à tous. Une bêta : à ceux qui en utilisent une, ou qui le demandent.
    assert proposee("0.1.0-demo21", [*publiees, version("v0.1.0")]).nom == "0.1.0"
    assert proposee("0.1.0", [version("v0.2.0-demo1")]) is None
    assert proposee("0.1.0", [version("v0.2.0-demo1")], betas=True).nom == "0.2.0-demo1"
    assert proposee("0.1.0-demo9", [*publiees, version("v0.1.0")], betas=False).nom == "0.1.0"


def test_empreinte_taille_et_date_de_github():
    v = version("v0.2.0", published_at="2026-12-29T10:11:12Z")
    lue = lambda: maj.plus_recentes("0.1.0", [v])[0]  # noqa: E731
    assert lue().date == "2026-12-29" and (lue().empreinte, lue().taille) == ("", 0)
    a = v["assets"][0]
    a.update(digest="sha256:" + "ab" * 32, size=31_186_489)
    assert (lue().empreinte, lue().taille) == ("AB" * 32, 31_186_489)
    for champ, valeur in (("digest", None), ("digest", "md5:00"), ("digest", "sha256:" + "ab" * 32 + "0"),
                          ("size", 0), ("size", "12"), ("size", True)):
        v["assets"][0] = {**a, champ: valeur}
        assert (lue().empreinte, lue().taille) == ("", 0), (champ, valeur)
    v["published_at"] = "<b>demain</b>"
    assert lue().date == ""


@pytest.mark.parametrize("adresse", [
    "https://exemple.invalid/Gpu-auto-tweak-setup-0.2.0.exe", maj.FICHIERS + "v0.2.0/../../../../../autre/depot/x.exe",
    maj.FICHIERS + "v0.3.0/x.exe", maj.FICHIERS + "v0.2.0/x.exe?y=z.exe", maj.FICHIERS + "v0.2.0/x.exe#z.exe",
    maj.FICHIERS + "v0.2.0/x.exe\n", maj.FICHIERS.replace("https", "http") + "v0.2.0/x.exe"])
def test_adresse_etrangere_refusee(adresse):
    v = version("v0.2.0")
    assert proposee("0.1.0", [v]).installateur == maj.FICHIERS + "v0.2.0/Gpu-auto-tweak-setup-0.2.0.exe"
    v["assets"][0]["browser_download_url"] = adresse
    assert proposee("0.1.0", [v]) is None


def test_verification_ratee_ou_inutile():
    def hors_ligne():
        raise OSError("pas de réseau")

    assert maj.verifier("0.1.0-demo19", hors_ligne) == (False, [])
    assert maj.verifier("0.1.0-demo19", lambda: {"message": "limite atteinte"}) == (False, [])
    assert maj.verifier("0.1.0.dev0", lambda: pytest.fail("développement : aucune question")) == (False, [])
    assert maj.verifier("0.1.0-demo19", lambda: []) == (True, [])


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


def fenetre(dossier, choix=0, taches=None, **autres):
    from gpu_tuner.interface.accueil import FenetreAccueil

    vus: list = []

    def choisir(titre, texte, options):
        vus.append((titre, texte))
        return choix

    f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=choisir,
                       informer=lambda t, x: vus.append((t, x)), taches=taches, **autres)
    return f, vus


def ouvrir(app, f, reponse=(False, [])):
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
    f.choisir_betas(True)
    f.choisir = lambda t, x, o: vus.append((t, x))  # « Annuler »
    assert ouvrir(app, f, (True, [nouvelle])) == [1]
    assert not f.b_version.isHidden() and "0.1.0-demo21" in f.b_version.text()
    assert not adresses  # rien n'est téléchargé sans clic
    titre, texte = vus.pop()
    assert titre == "Mise à jour disponible" and "0.1.0-demo21" in texte and "bêta" in texte and not vus
    ouvrir(app, f, (True, [nouvelle]))
    assert not vus  # annoncée une seule fois
    f.choisir = lambda t, x, o: 0
    f.b_version.click()
    assert adresses == [nouvelle.installateur] and "sans rien désinstaller" in vus[-1][1]
    f.afficher_resultats()
    f.afficher_accueil()


def test_a_jour_ou_hors_ligne(app, tmp_path):
    f, vus = fenetre(tmp_path)
    ouvrir(app, f, (True, []))
    assert f.b_version.isHidden() and f.version.text().endswith("à jour")
    f, vus = fenetre(tmp_path)
    ouvrir(app, f, (False, []))
    assert f.b_version.isHidden() and "à jour" not in f.version.text() and not vus


# ---------------------------------------------------------------- onglet « Bêtas »
CONTENU = b"MZ" + bytes(range(256)) * 40
NORMALE = maj.Version("0.2.0", maj.FICHIERS + "v0.2.0/x.exe", hashlib.sha256(CONTENU).hexdigest().upper(), len(CONTENU))
BETA = replace(NORMALE, nom="0.3.0-demo2", installateur=maj.FICHIERS + "v0.3.0-demo2/x.exe", date="2026-12-29")


def test_onglet_betas(app, tmp_path):
    f, vus = fenetre(tmp_path, choix=None)
    page = f.page_betas
    ouvrir(app, f, (True, [BETA, NORMALE]))
    assert not page.case.isChecked() and f.nouvelle == NORMALE  # vraie version installée : une vraie version proposée
    assert [t for t, _ in vus] == ["Mise à jour disponible"] and "bêta" not in vus.pop()[1]
    assert len(page.boutons) == 1  # la bêta se trouve quand même ici
    page.boutons[0].click()
    assert "0.3.0-demo2" in vus[0][1] and "bêta" in vus.pop()[1] and not vus
    page.case.click()
    assert f.nouvelle == BETA and "0.3.0-demo2" in f.b_version.text() and not vus
    assert maj.betas_voulues(tmp_path, "0.1.0")
    assert fenetre(tmp_path)[0].page_betas.case.isChecked()  # gardé d'une ouverture à l'autre
    page.case.click()
    assert f.nouvelle == NORMALE and not maj.betas_voulues(tmp_path, "0.2.0-demo1")
    f.choisir_betas(True)
    ouvrir(app, f, (False, []))
    assert "GitHub n'a pas répondu" in page.etat.text() and len(page.boutons) == 1 and f.nouvelle == BETA
    ouvrir(app, f, (True, [NORMALE]))
    assert "Aucune bêta" in page.etat.text() and not page.boutons


def test_betas_par_defaut_et_choix_abime(tmp_path):
    assert maj.betas_voulues(tmp_path, "0.1.1-demo2") and not maj.betas_voulues(tmp_path, "0.1.1")
    assert not maj.betas_voulues(tmp_path, "0.1.0.dev0")
    for contenu in ("", "[]", '{"betas": "oui"}'):
        (tmp_path / maj.FICHIER_CHOIX).write_text(contenu, encoding="utf-8")
        assert maj.betas_voulues(tmp_path, "0.1.1-demo2") and not maj.deja_annoncee(tmp_path, BETA)
    maj.noter_annoncee(tmp_path, BETA)
    maj.garder_betas(tmp_path, False)
    assert maj.deja_annoncee(tmp_path, BETA) and not maj.deja_annoncee(tmp_path, NORMALE)
    assert not maj.betas_voulues(tmp_path, "0.1.1-demo2")


def test_chercher_de_nouveau(app, tmp_path):
    f, _ = fenetre(tmp_path, choix=None)
    ouvrir(app, f, (False, []))
    f.verifier_versions = lambda: (True, [BETA])
    f.page_betas.b_chercher.click()
    assert not f.page_betas.b_chercher.isEnabled()  # une demande à la fois
    attendre(app, lambda: f.page_betas.boutons)
    assert f.page_betas.b_chercher.isEnabled() and f.versions == [BETA]


def attendre(app, condition):
    t0 = time.time()
    while not condition() and time.time() - t0 < 5:
        app.processEvents()
        time.sleep(0.005)
    assert condition()


# ---------------------------------------------------------------- installation directe
class Telechargeur:
    """Imitation de `TelechargeurHttps` : le contenu arrive en deux morceaux."""

    def __init__(self, contenu=CONTENU):
        self.contenu = contenu

    def telecharger(self, url, destination, progres):
        self.url = url
        with open(destination, "wb") as fichier:
            for fin in (len(self.contenu) // 2, len(self.contenu)):
                if not progres(fin):
                    raise OSError("arrêté")
                fichier.write(self.contenu[fichier.tell():fin])


def test_installateur_verifie_avant_d_etre_garde(tmp_path):
    d, recus = tmp_path / "mise_a_jour", []
    t = Telechargeur()
    fichier = maj.telecharger(BETA, d, lambda n: recus.append(n) or True, t)
    assert fichier.read_bytes() == CONTENU and fichier.is_relative_to(d) and t.url == BETA.installateur
    assert recus == [len(CONTENU) // 2, len(CONTENU)]
    for contenu in (CONTENU[:-1], CONTENU + b"x", CONTENU[:-1] + b"x", b""):  # coupé, trop long, modifié, vide
        with pytest.raises((maj.ErreurInstallation, OSError)):
            maj.telecharger(BETA, d, lambda n: True, Telechargeur(contenu))
    with pytest.raises(OSError):
        maj.telecharger(BETA, d, lambda n: False, t)
    for v in (replace(BETA, empreinte=""), replace(BETA, installateur="https://exemple.invalid/x.exe")):
        with pytest.raises(maj.ErreurInstallation):
            maj.telecharger(v, d, lambda n: pytest.fail("rien à télécharger"), t)
    assert [p for p in d.rglob("*") if p.is_file()] == [fichier]  # un échec n'efface que ses propres fichiers
    maj.nettoyer(d)
    assert not d.exists()
    maj.nettoyer(None)


def test_lancement_de_l_installateur(tmp_path, monkeypatch):
    from gpu_tuner.interface import versions
    from gpu_tuner.systeme import windows

    fichier, appels = tmp_path / "mise_a_jour" / "a" / maj.NOM_INSTALLATEUR, []
    maj.lancer(fichier, lambda a, **o: appels.append((a, o)))
    (arguments, options), = appels
    assert arguments == [str(fichier), "/SILENT", "/NORESTART", "/MISEAJOUR=1"]
    assert options["cwd"] == str(fichier.parent) and options["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    # L'installateur ne doit pas demander de fermer un logiciel qui se ferme ; s'il ne part pas, le nom est repris.
    faits: list = []
    monkeypatch.setattr(versions, "ne_plus_signaler_ouvert", lambda: faits.append("rendu"))
    monkeypatch.setattr(versions, "signaler_ouvert", lambda: faits.append("repris"))
    monkeypatch.setattr(maj, "lancer", lambda x: faits.append(x))
    versions.Installateur(tmp_path).lancer(fichier)
    assert faits == ["rendu", fichier]

    def refuse(x):
        raise OSError("refusé par Windows")
    monkeypatch.setattr(maj, "lancer", refuse)
    with pytest.raises(OSError):
        versions.Installateur(tmp_path).lancer(fichier)
    assert faits[2:] == ["rendu", "repris"]
    fermes: list = []
    monkeypatch.setattr(windows, "_ouvert", (SimpleNamespace(CloseHandle=lambda h: fermes.append(h.value)), 0x1234))
    windows.ne_plus_signaler_ouvert()
    windows.ne_plus_signaler_ouvert()
    assert fermes == [0x1234]


def test_dossier_protege_seulement(tmp_path, monkeypatch):
    """Ailleurs que dans Program Files, un autre programme pourrait remplacer l'installateur avant son lancement."""
    from gpu_tuner.installation import automatique
    from gpu_tuner.interface import versions

    programmes = tmp_path / "Program Files"
    monkeypatch.setattr(automatique, "programmes_windows", lambda: [programmes])
    monkeypatch.setattr(automatique, "dossier_programme", lambda: programmes.resolve() / "gpu-tuner")
    assert maj.dossier_protege() is None and versions.installateur() is None  # pas le logiciel installé
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    d = programmes.resolve() / "gpu-tuner" / "mise_a_jour"
    (d / "avant").mkdir(parents=True)
    assert maj.dossier_protege() == d and versions.installateur().dossier == d and not d.exists()
    monkeypatch.setattr(automatique, "dossier_programme", lambda: tmp_path / "Jeux" / "gpu-tuner")
    assert maj.dossier_protege() is None


class FauxInstallateur:
    def __init__(self, tmp_path, erreur=None, refus=None):
        self.fichier, self.erreur, self.refus, self.lances = tmp_path / "x.exe", erreur, refus, []

    def telecharger(self, v, progres):
        progres(v.taille // 2)
        if self.erreur:
            raise self.erreur
        return self.fichier

    def lancer(self, fichier):
        if self.refus:
            raise self.refus
        self.lances.append(fichier)


def test_installation_directe(app, tmp_path):
    from gpu_tuner.systeme import verrou

    i = FauxInstallateur(tmp_path)
    f, vus = fenetre(tmp_path, installateur=i)
    f._ouvrir_adresse = lambda a: pytest.fail("navigateur ouvert")
    f.show()
    ouvrir(app, f, (True, [NORMALE]))  # le message, puis « Installer maintenant »
    assert i.lances == [i.fichier] and not f.isVisible()
    assert [t for t, _ in vus] == ["Mise à jour disponible"] and "se rouvre tout seul" in vus[0][1]
    assert not verrou.Verrou(tmp_path).prendre()  # aucune recherche ne démarre avant la fermeture
    f._cle_mise_a_jour.rendre()


@pytest.mark.parametrize("panne", [{"erreur": OSError("coupé")}, {"refus": OSError("refusé")}])
def test_installation_directe_ratee(app, tmp_path, panne):
    from gpu_tuner.systeme import verrou

    i = FauxInstallateur(tmp_path, **panne)
    f, vus = fenetre(tmp_path, installateur=i)
    adresses: list = []
    f._ouvrir_adresse = adresses.append
    f.show()
    f.installer_version(NORMALE)
    assert [t for t, _ in vus] == ["Mise à jour disponible", "Mise à jour non installée", "Nouvelle version"]
    assert adresses == [NORMALE.installateur] and f.isVisible() and not i.lances
    cle = verrou.Verrou(tmp_path)
    assert cle.prendre()
    # Une recherche dans une autre fenêtre : rien n'est lancé.
    i.erreur = i.refus = None
    vus.clear()
    f.installer_version(NORMALE)
    cle.rendre()
    assert vus[-1][1] == verrou.OCCUPE and not i.lances and f.isVisible()
    f.close()


def test_telechargement_annule(app, tmp_path):
    from PySide6 import QtCore

    from gpu_tuner.interface.versions import FenetreTelechargement

    vu_annule = threading.Event()

    class Lent(FauxInstallateur):
        def telecharger(self, v, progres):
            while progres(v.taille // 3):
                time.sleep(0.005)
            vu_annule.set()
            raise OSError("arrêté")

    i = Lent(tmp_path)
    f, vus = fenetre(tmp_path, installateur=i)
    f.show()
    barres: list = []

    def annuler():
        boite = app.activeModalWidget()
        if not isinstance(boite, FenetreTelechargement) or not boite.barre.value():
            QtCore.QTimer.singleShot(10, annuler)
            return
        barres.append(boite.barre.value())
        boite.b_annuler.click()

    QtCore.QTimer.singleShot(0, annuler)
    f.installer_version(NORMALE)
    assert vu_annule.wait(5) and barres == [33]
    assert len(vus) == 1 and not i.lances and f.isVisible()
    f.close()


def test_pas_d_annonce_pendant_une_recherche_ou_une_question(app, tmp_path):
    f, vus = fenetre(tmp_path, choix=None)
    f.fil = SimpleNamespace(isRunning=lambda: True)
    f._versions_lues(True, [NORMALE])
    f.installer_version(NORMALE)
    assert len(vus) == 1 and "Une recherche est en cours" in vus.pop()[1] and not maj.deja_annoncee(tmp_path, NORMALE)
    f.fil = None
    boite = QtWidgets.QDialog()
    boite.setModal(True)
    boite.show()
    f._annoncer_version()
    assert not vus
    boite.close()
    f._annoncer_version()
    assert [t for t, _ in vus] == ["Mise à jour disponible"]


# ---------------------------------------------------------------- paramètres gardés
def installe(base, mode=Mode.OC, personnalise=False):
    """Un réglage appliqué, les deux cases cochées, dans `<base>/materiel`."""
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
    resultats.noter_maj_pilote(d, True)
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
    assert f.case_demarrage.isChecked() and f.case_pilote.isChecked()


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
    assert resultats.au_demarrage(d) and resultats.garder_maj_pilote(d) and taches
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
    assert "localappdata" not in code.lower()
    effaces = code.split("[UninstallDelete]")[1].split("[")[0].split()
    assert effaces == ["Type:", "filesandordirs;", "Name:", f'"{{app}}\\{maj.DOSSIER}"']
    assert "{param:MISEAJOUR|0}" in code and maj.OPTIONS[-1] == "/MISEAJOUR=1"
