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


def proposee(actuelle, publiees):
    return maj.a_proposer(maj.plus_recentes(actuelle, publiees))


def test_plus_recente():
    publiees = [version("v0.1.0-demo9"), version("v0.1.0-demo21"), version("v0.1.0-demo20"),
                version("v0.1.0-demo22", fichier=False), version("v0.1.0-demo23", draft=True)]
    assert [v.nom for v in maj.plus_recentes("0.1.0-demo9", publiees)] == ["0.1.0-demo21", "0.1.0-demo20"]
    assert maj.plus_recentes("0.1.0-demo21", publiees) == []
    # En haut à droite : une vraie version seulement, même pour qui utilise une bêta.
    assert proposee("0.1.0-demo19", publiees) is None
    assert proposee("0.1.0-demo21", [*publiees, version("v0.1.0")]).nom == "0.1.0"
    assert proposee("0.1.0", [version("v0.2.0-demo1")]) is None
    assert proposee("0.1.0-demo9", [version("v0.2.0-demo1"), *publiees, version("v0.1.0")]).nom == "0.1.0"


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
    nouvelle = maj.Version("0.1.0", maj.FICHIERS + "v0.1.0/x.exe")
    assert ouvrir(app, f, (True, [nouvelle])) == [1]
    assert not f.b_version.isHidden() and "0.1.0" in f.b_version.text()
    assert not adresses  # rien n'est téléchargé sans clic
    assert not vus  # aucun message : le bouton suffit (demande de l'utilisateur, 29/12/2026)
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


# ---------------------------------------------------------------- bêtas, dans l'onglet « Options »
CONTENU = b"MZ" + bytes(range(256)) * 40
NORMALE = maj.Version("0.2.0", maj.FICHIERS + "v0.2.0/x.exe", hashlib.sha256(CONTENU).hexdigest().upper(), len(CONTENU))
BETA = replace(NORMALE, nom="0.3.0-demo2", installateur=maj.FICHIERS + "v0.3.0-demo2/x.exe", date="2026-12-29")


def test_betas_dans_l_onglet_options(app, tmp_path):
    f, vus = fenetre(tmp_path)
    demandees: list = []
    f.installer_version = demandees.append
    p = f.panneau_betas
    noms = [f.onglets.tabText(i) for i in range(f.onglets.count())]
    assert f.page_options.isAncestorOf(p) and noms[-1] == "Options"  # plus d'onglet « Bêtas »
    ouvrir(app, f, (True, [BETA, NORMALE]))
    assert f.nouvelle == NORMALE and "0.2.0" in f.b_version.text()  # en haut à droite : la vraie version
    assert not p.case.isChecked() and p.b_installer.isHidden() and p.b_chercher.isHidden() and p.etat.isHidden()
    p.case.click()  # le bouton apparaît tout de suite, sans nouvelle question à GitHub
    assert not p.b_installer.isHidden() and p.b_chercher.isHidden() and "0.3.0-demo2" in p.etat.text()
    assert f.nouvelle == NORMALE  # le bouton en haut à droite ne change pas
    p.b_installer.click()
    assert demandees == [BETA] and not vus
    assert fenetre(tmp_path)[0].panneau_betas.case.isChecked()  # gardé d'une ouverture à l'autre
    ouvrir(app, f, (False, []))
    assert not p.b_installer.isHidden() and f.nouvelle == NORMALE  # hors ligne : ce qui était trouvé reste
    ouvrir(app, f, (True, [NORMALE]))
    assert "Aucune bêta" in p.etat.text() and p.b_installer.isHidden() and not p.b_chercher.isHidden()
    ouvrir(app, f, (True, [NORMALE, replace(BETA, nom="0.2.0-demo3")]))
    assert f.beta is None  # une vraie version plus récente que la bêta : la bêta ne sert plus
    p.case.click()
    assert p.b_chercher.isHidden() and not maj.betas_voulues(tmp_path, "0.2.0-demo1")


def test_beta_jamais_proposee_en_haut_a_droite(app, tmp_path):
    f, vus = fenetre(tmp_path)
    f.choisir_betas(True)
    ouvrir(app, f, (True, [BETA]))
    assert f.nouvelle is None and f.b_version.isHidden() and f.beta == BETA and not vus
    assert not f.version.isHidden() and "à jour" not in f.version.text()  # une bêta voulue attend : ne pas le dire
    f.choisir_betas(False)
    assert "à jour" in f.version.text() and f.beta is None


def test_betas_par_defaut_et_choix_abime(tmp_path):
    assert maj.betas_voulues(tmp_path, "0.1.1-demo2") and not maj.betas_voulues(tmp_path, "0.1.1")
    assert not maj.betas_voulues(tmp_path, "0.1.0.dev0")
    for contenu in ("", "[]", '{"betas": "oui"}'):
        (tmp_path / maj.FICHIER_CHOIX).write_text(contenu, encoding="utf-8")
        assert maj.betas_voulues(tmp_path, "0.1.1-demo2")
    maj.garder_betas(tmp_path, False)
    assert not maj.betas_voulues(tmp_path, "0.1.1-demo2")


def test_rechercher_les_mises_a_jour(app, tmp_path):
    f, _ = fenetre(tmp_path, choix=None)
    f.choisir_betas(True)
    p = f.panneau_betas
    ouvrir(app, f, (False, []))
    assert "GitHub n'a pas répondu" in p.etat.text() and p.b_chercher.isEnabled()
    f.verifier_versions = lambda: (True, [BETA])
    p.b_chercher.click()
    assert not p.b_chercher.isEnabled() and "Recherche" in p.etat.text()  # une demande à la fois
    attendre(app, lambda: not p.b_installer.isHidden())
    assert p.b_chercher.isHidden() and f.versions == [BETA]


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


def test_installation_logiciel_ouvert(tmp_path):
    fichier, appels = tmp_path / "a" / maj.NOM_INSTALLATEUR, []

    def lancer(code):
        return lambda a, **o: appels.append((a, o)) or SimpleNamespace(returncode=code)
    maj.installer(fichier, lancer(0))
    (arguments, options), = appels
    assert arguments == [str(fichier), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS",
                         "/MISEAJOUR=2"]
    assert options["cwd"] == str(fichier.parent) and options["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    with pytest.raises(maj.ErreurInstallation):
        maj.installer(fichier, lancer(5))


def test_ouverture_de_la_nouvelle_version(tmp_path):
    (tmp_path / maj.FICHIER_OUVERTE).write_text('{"pid": 7}', encoding="utf-8")  # un ancien signal
    programme = tmp_path / "gpu-tuner.exe"
    p = maj.ouvrir_nouvelle(tmp_path, str(programme), lambda a, **o: SimpleNamespace(pid=os.getpid(), a=a, o=o))
    assert p.a == [str(programme)] and p.o["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert not maj.fenetre_affichee(tmp_path, 7) and not maj.fenetre_affichee(tmp_path, p.pid)
    maj.signaler_fenetre(tmp_path)
    assert maj.fenetre_affichee(tmp_path, p.pid) and not maj.fenetre_affichee(tmp_path, 7)


def test_menage_apres_une_mise_a_jour(tmp_path, monkeypatch):
    from gpu_tuner.installation import automatique
    from gpu_tuner.interface import versions

    monkeypatch.setattr(automatique, "dossier_programme", lambda: tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert versions.installateur(tmp_path) is None  # pas de désinstalleur : ce n'est pas le logiciel installé
    (tmp_path / "unins000.exe").touch()
    i = versions.installateur(tmp_path / "donnees")
    assert i.dossier == tmp_path / "mise_a_jour" and i.donnees == tmp_path / "donnees"
    (i.dossier / "anciens").mkdir(parents=True)
    i.occupe = True
    i.nettoyer()
    assert i.dossier.exists()  # une autre mise à jour est en train de s'y télécharger
    i.occupe = False
    i.nettoyer()
    assert not i.dossier.exists()
    monkeypatch.setattr(sys, "frozen", False)
    assert versions.installateur(tmp_path) is None


class FauxInstallateur:
    """Les quatre étapes, chacune pouvant rater."""

    def __init__(self, tmp_path, rate="", affichee=True):
        self.fichier, self.rate, self.visible, self.faits, self.pendant = tmp_path / "x.exe", rate, affichee, [], []
        self.a_chaque = lambda: None

    def _etape(self, nom):
        self.faits.append(nom)
        self.pendant.append(self.a_chaque())
        if self.rate == nom:
            raise OSError("raté")

    def telecharger(self, v, progres):
        progres(v.taille // 2)
        self._etape("telecharger")
        return self.fichier

    def installer(self, fichier):
        assert fichier == self.fichier
        self._etape("installer")

    def ouvrir(self):
        self._etape("ouvrir")
        return SimpleNamespace(pid=12, poll=lambda: None if self.visible else 1)

    def affichee(self, pid):
        return self.visible and pid == 12


def test_mise_a_jour_sans_fermer_la_fenetre(app, tmp_path):
    from gpu_tuner.systeme import verrou

    i = FauxInstallateur(tmp_path)
    f, vus = fenetre(tmp_path, installateur=i)
    f._ouvrir_adresse = lambda a: pytest.fail("navigateur ouvert")
    f.show()
    ouvrir(app, f, (True, [NORMALE]))
    assert not i.faits and not vus  # rien sans clic, et aucun message
    i.a_chaque = lambda: (f.isVisible(), verrou.Verrou(tmp_path).prendre())
    f.b_version.click()
    assert i.faits == ["telecharger", "installer", "ouvrir"] and not vus
    assert i.pendant == [(True, False)] * 3  # fenêtre toujours là ; aucune recherche ne peut démarrer
    assert not f.isVisible()  # la nouvelle version a pris sa place
    cle = verrou.Verrou(tmp_path)
    assert cle.prendre()
    cle.rendre()


@pytest.mark.parametrize(("rate", "affichee", "titre"), [
    ("telecharger", True, "Mise à jour non installée"), ("installer", True, "Mise à jour non installée"),
    ("ouvrir", True, "Mise à jour"), ("", False, "Mise à jour")])
def test_mise_a_jour_ratee(app, tmp_path, rate, affichee, titre):
    f, vus = fenetre(tmp_path, choix=None, installateur=FauxInstallateur(tmp_path, rate, affichee))
    f._ouvrir_adresse = lambda a: pytest.fail("navigateur ouvert sans l'avoir demandé")
    relances: list = []
    f.carte.relancer_ventilateurs = lambda: relances.append(1)
    f.show()
    f.installer_version(NORMALE)
    assert [t for t, _ in vus] == [titre] and f.isVisible() and relances == [1]
    f.close()


def test_mise_a_jour_ratee_puis_navigateur_ou_recherche_ailleurs(app, tmp_path):
    from gpu_tuner.systeme import verrou

    i = FauxInstallateur(tmp_path, "telecharger")
    f, vus = fenetre(tmp_path, installateur=i)
    adresses: list = []
    f._ouvrir_adresse = adresses.append
    f.installer_version(NORMALE)
    assert adresses == [NORMALE.installateur] and vus[-1][0] == "Nouvelle version"
    i.faits.clear()
    cle = verrou.Verrou(tmp_path)
    assert cle.prendre()
    f.installer_version(NORMALE)
    assert vus[-1][1] == verrou.OCCUPE and not i.faits
    cle.rendre()
    f.fil = SimpleNamespace(isRunning=lambda: True)
    f.installer_version(NORMALE)
    assert "Une recherche est en cours" in vus[-1][1] and not i.faits
    f.fil = None


def test_annuler_seulement_pendant_le_telechargement(app, tmp_path):
    from PySide6 import QtCore

    from gpu_tuner.interface.versions import FenetreMiseAJour

    vu_annule, installe = threading.Event(), threading.Event()

    class Lent(FauxInstallateur):
        def telecharger(self, v, progres):
            while progres(v.taille // 3):
                time.sleep(0.005)
            vu_annule.set()
            raise OSError("arrêté")

    def quand(pret, faire):
        def tour():
            boite = app.activeModalWidget()
            if isinstance(boite, FenetreMiseAJour) and pret(boite):
                faire(boite)
            else:
                QtCore.QTimer.singleShot(10, tour)
        QtCore.QTimer.singleShot(0, tour)

    f, vus = fenetre(tmp_path, installateur=Lent(tmp_path))
    f.show()
    quand(lambda b: b.barre.value() == 33, lambda b: b.b_annuler.click())
    f.installer_version(NORMALE)
    assert vu_annule.wait(5) and not vus and f.isVisible()

    class Installation(FauxInstallateur):
        def installer(self, fichier):
            assert installe.wait(5)
            super().installer(fichier)

    def fermer(boite):
        boite.close()  # la croix, puis Échap : sans effet, sinon le logiciel resterait à moitié installé
        boite.reject()
        assert boite.isVisible() and boite.b_annuler.isHidden()
        installe.set()

    f.installateur = i = Installation(tmp_path)
    quand(lambda b: not b.annulable, fermer)
    f.installer_version(NORMALE)
    assert i.faits == ["telecharger", "installer", "ouvrir"] and not f.isVisible()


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
    assert "{param:MISEAJOUR|0}') = '2'" in code and maj.OPTIONS[-1] == "/MISEAJOUR=2"
    assert "mise_a_jour\\anciens" in code and "BeforeInstall: Ecarter" in code
