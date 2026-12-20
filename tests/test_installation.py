"""Installateur testé avec de faux téléchargements (aucun outil réel n'est téléchargé ni installé)."""

import hashlib
from dataclasses import replace
from pathlib import Path

import pytest

from gpu_tuner.installation.gestionnaire import Etat, GestionnaireOutils, HorsLigne
from gpu_tuner.installation.manifeste import ManifesteInvalide, OutilExterne, charger, verifier

CONTENU = b"installateur officiel de test"
EMPREINTE = hashlib.sha256(CONTENU).hexdigest().upper()


def outil(**kw) -> OutilExterne:
    base = dict(id="outil", nom="Outil", role="r", editeur="Éditeur", licence="MIT", url_licence="https://ed.example/l",
                facultatif=False, requis_pour=["lourde"], version="1.0", source="url:https://ed.example/outil.exe",
                domaines_editeur=["ed.example"], sha256=EMPREINTE, signataire="")
    base.update(kw)
    return OutilExterne(**base)


class FauxTelechargeur:
    def __init__(self, fichiers=None, hors_ligne=False):
        self.fichiers = fichiers or {}
        self.hors_ligne = hors_ligne
        self.demandes = []

    def telecharger(self, url, destination: Path):
        self.demandes.append(url)
        if self.hors_ligne:
            raise HorsLigne()
        destination.write_bytes(self.fichiers.get(url, CONTENU))


class FauxWinget:
    def __init__(self, present=True, contenu=CONTENU, adresse="https://ed.example/o.exe"):
        self.present = present
        self.contenu = contenu
        self.adresse = adresse  # adresse de l'installateur dans le manifeste winget
        self.demandes = []

    def disponible(self):
        return self.present

    def url_installateur(self, identifiant, version):
        return self.adresse

    def telecharger(self, identifiant, version, dossier: Path):
        self.demandes.append((identifiant, version))
        f = dossier / "installateur.exe"
        f.write_bytes(self.contenu)
        return f


class FausseSignature:
    def __init__(self, nom="Éditeur"):
        self.nom = nom

    def signataire(self, fichier):
        return self.nom


class FauxExecuteur:
    def __init__(self):
        self.installes, self.ouverts, self.retires = [], [], []

    def installer(self, fichier, options):
        self.installes.append((fichier.name, tuple(options)))
        return 0

    def ouvrir(self, adresse):
        self.ouverts.append(adresse)

    def desinstaller(self, outil_id):
        self.retires.append(outil_id)
        return 0


class FauxDetecteur:
    def __init__(self, presents=None):
        self.presents = presents or {}

    def version_installee(self, o):
        return self.presents.get(o.id)


def gestionnaire(tmp_path, outils, **kw):
    ex = kw.pop("executeur", FauxExecuteur())
    g = GestionnaireOutils(outils, kw.pop("t", FauxTelechargeur()), kw.pop("w", FauxWinget()),
                           kw.pop("sig", FausseSignature()), ex, kw.pop("det", FauxDetecteur()), tmp_path)
    return g, ex


def test_installation_normale(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil()])
    r = g.installer({"outil"}, accord=True)
    assert r.par_id("outil").etat == Etat.INSTALLE and ex.installes
    assert g.installes_par_nous() == ["outil"]


def test_empreinte_fausse_refusee_et_fichier_supprime(tmp_path):
    t = FauxTelechargeur({"https://ed.example/outil.exe": b"fichier modifie"})
    g, ex = gestionnaire(tmp_path, [outil()], t=t)
    r = g.installer({"outil"}, accord=True)
    ligne = r.par_id("outil")
    assert ligne.etat == Etat.REFUSE and "supprimé" in ligne.message and "empreinte" in ligne.message.lower()
    assert ex.installes == []  # jamais exécuté
    assert not any(p.is_file() and p.name == "outil.exe" for p in tmp_path.rglob("*"))


def test_signature_invalide_refusee(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil(signataire="Éditeur Officiel")], sig=FausseSignature(nom="Inconnu"))
    r = g.installer({"outil"}, accord=True)
    assert r.par_id("outil").etat == Etat.REFUSE and ex.installes == []


def test_outil_deja_present_reutilise(tmp_path):
    t = FauxTelechargeur()
    g, ex = gestionnaire(tmp_path, [outil()], t=t, det=FauxDetecteur({"outil": "1.0"}))
    r = g.installer({"outil"}, accord=True)
    assert r.par_id("outil").etat == Etat.REUTILISE and t.demandes == [] and ex.installes == []


def test_version_differente_signalee_pas_remplacee(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil()], det=FauxDetecteur({"outil": "0.9"}))
    r = g.installer({"outil"}, accord=True)
    assert r.par_id("outil").etat == Etat.VERSION_DIFFERENTE and ex.installes == []
    r2 = g.installer({"outil"}, accord=True, remplacer={"outil"})  # avec accord explicite
    assert r2.par_id("outil").etat == Etat.INSTALLE


def test_sans_internet_lien_officiel_puis_fichier_local(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil()], t=FauxTelechargeur(hors_ligne=True))
    r = g.installer({"outil"}, accord=True)
    ligne = r.par_id("outil")
    assert ligne.etat == Etat.MANUEL and "Internet" in ligne.message and "https://ed.example/outil.exe" in ligne.message
    assert r.tests_impossibles() == ["lourde"]
    bon = tmp_path / "telecharge.exe"
    bon.write_bytes(CONTENU)
    assert g.installer_fichier_local("outil", bon).etat == Etat.INSTALLE
    mauvais = tmp_path / "autre.exe"
    mauvais.write_bytes(b"pas le bon")
    assert g.installer_fichier_local("outil", mauvais).etat == Etat.REFUSE


def test_winget_present_utilise_seulement_si_source_winget(tmp_path):
    w = FauxWinget()
    g, ex = gestionnaire(tmp_path, [outil(source="winget:Editeur.Outil", url_editeur="https://ed.example/o.exe")], w=w)
    assert g.installer({"outil"}, accord=True).par_id("outil").etat == Etat.INSTALLE
    assert w.demandes == [("Editeur.Outil", "1.0")]


def test_sans_winget_adresse_de_l_editeur(tmp_path):
    t = FauxTelechargeur()
    g, ex = gestionnaire(tmp_path, [outil(source="winget:Editeur.Outil", url_editeur="https://ed.example/o.exe")],
                         t=t, w=FauxWinget(present=False))
    assert g.installer({"outil"}, accord=True).par_id("outil").etat == Etat.INSTALLE
    assert t.demandes == ["https://ed.example/o.exe"]


def test_sans_winget_ni_adresse_manuel(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil(source="winget:Editeur.Outil")], w=FauxWinget(present=False))
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat.MANUEL and "winget" in ligne.message


def test_steam_sans_identifiants(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil(id="jeu", source="steam:3132990", sha256="", facultatif=True)])
    ligne = g.installer({"jeu"}, accord=True).par_id("jeu")
    assert ligne.etat == Etat.ACTION_STEAM and ex.ouverts == ["steam://install/3132990"]
    assert "jamais vos identifiants" in ligne.message


def test_facultatif_decoche_et_sans_accord(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil(), outil(id="opt", facultatif=True)])
    r = g.installer({"outil"}, accord=True)
    assert r.par_id("opt").etat == Etat.IGNORE
    r2 = g.installer({"outil", "opt"}, accord=False)
    assert all(x.etat == Etat.IGNORE for x in r2.lignes) and len(ex.installes) == 1


def test_outil_decoche_par_defaut(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil(), outil(id="opt", facultatif=True, coche_par_defaut=False)])
    assert {e["id"]: e["coche"] for e in g.ecran()} == {"outil": True, "opt": False}
    assert g.choix_par_defaut() == {"outil"}
    r = g.installer(g.choix_par_defaut(), accord=True)  # « Tout accepter et installer » sans rien changer
    assert r.par_id("opt").etat == Etat.IGNORE and r.par_id("outil").etat == Etat.INSTALLE
    assert g.installer({"outil", "opt"}, accord=True).par_id("opt").etat == Etat.INSTALLE  # case cochée à la main


def test_outil_necessaire_jamais_decoche():
    with pytest.raises(ManifesteInvalide, match="décoché"):
        verifier(outil(facultatif=False, coche_par_defaut=False))


def test_installation_par_defaut_sans_etape_a_la_main():
    """Choix de l'utilisateur : par défaut, rien qui demande d'accepter une licence dans l'outil lui-même."""
    outils = {o.id: o for o in charger()}
    # Le second outil de rendu 3D (licence à accepter dans l'outil) a été retiré le 20/12/2026.
    assert not any("cinebench" in o.id for o in outils.values())
    assert outils["blender_benchmark"].coche_par_defaut and not outils["blender_benchmark"].facultatif
    a_la_main = [o.id for o in outils.values() if o.coche_par_defaut and "premier lancement" in o.licence]
    assert a_la_main == []


def test_desinstallation_seulement_nos_outils(tmp_path):
    g, ex = gestionnaire(tmp_path, [outil(), outil(id="autre")], det=FauxDetecteur({"autre": "1.0"}))
    g.installer({"outil", "autre"}, accord=True)
    assert [o.id for o in g.desinstallables()] == ["outil"]  # « autre » était déjà présent
    assert g.desinstaller(garder=set()) == ["outil"] and ex.retires == ["outil"]


def test_manifeste_refuse_un_miroir():
    with pytest.raises(ManifesteInvalide, match="miroir"):
        verifier(outil(source="url:https://ftp.miroir.example/outil.exe"))
    with pytest.raises(ManifesteInvalide):
        verifier(outil(source="url:http://ed.example/outil.exe"))  # pas de HTTPS


def test_manifeste_du_depot_valide():
    outils = charger()
    assert {o.id for o in outils} >= {"furmark2", "presentmon", "blender_benchmark", "memtest_vulkan"}
    assert not any("afterburner" in o.id for o in outils)  # Afterburner n'est ni nécessaire ni installé


def test_empreinte_non_relevee_pas_d_installation_automatique(tmp_path):
    o = replace(outil(), sha256="")
    g, ex = gestionnaire(tmp_path, [o])
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat.MANUEL and ex.installes == []
