"""Installateur testé avec de faux téléchargements (aucun outil réel n'est téléchargé ni installé)."""

import hashlib
import io
import zipfile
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


# ---------------------------------------------------------------- source « github: » (version publiée officielle)
PROGRAMME = b"programme portable de test"
EMPREINTE_PROGRAMME = hashlib.sha256(PROGRAMME).hexdigest().upper()
BASE_GH = "https://github.com/Editeur/outil/releases/download/v1.0/"


def archive_zip(membres: dict[str, bytes]) -> bytes:
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        for nom, contenu in membres.items():
            z.writestr(nom, contenu)
    return tampon.getvalue()


class FauxGitHub:
    def __init__(self, fichiers):
        self.fichiers = fichiers
        self.demandes = []

    def fichiers_version(self, compte, depot, tag):
        self.demandes.append((compte, depot, tag))
        return self.fichiers


def outil_github(**kw) -> OutilExterne:
    return outil(source="github:Editeur/outil@v1.0", domaines_editeur=["github.com/Editeur"], sha256="",
                 motif_fichier=r"(?i)win.*\.(zip|exe)$", sha256_programme=EMPREINTE_PROGRAMME, **kw)


def gestionnaire_gh(tmp_path, fichiers_version, contenus):
    ex = FauxExecuteur()
    g = GestionnaireOutils([outil_github()], FauxTelechargeur(contenus), FauxWinget(), FausseSignature(), ex,
                           FauxDetecteur(), tmp_path, github=FauxGitHub(fichiers_version))
    return g, ex


@pytest.mark.parametrize("nom,contenu", [
    ("outil-v1.0-windows.zip", archive_zip({"outil/LISEZMOI.txt": b"x", "outil/outil-v1.0.exe": PROGRAMME})),
    ("outil-v1.0-win.exe", PROGRAMME),
])
def test_github_sans_clic_programme_verifie(tmp_path, nom, contenu):
    liste = [("outil-v1.0-linux.tar.gz", BASE_GH + "outil-v1.0-linux.tar.gz"), (nom, BASE_GH + nom)]
    g, ex = gestionnaire_gh(tmp_path, liste, {BASE_GH + nom: contenu})
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat.INSTALLE, ligne.message
    (installe, _), = ex.installes
    assert installe.endswith(".exe") and g.gh.demandes == [("Editeur", "outil", "v1.0")]
    assert g.t.demandes == [BASE_GH + nom]  # un seul fichier, celui de Windows, chez l'éditeur


def test_github_programme_modifie_refuse(tmp_path):
    nom = "outil-v1.0-windows.zip"
    g, ex = gestionnaire_gh(tmp_path, [(nom, BASE_GH + nom)],
                            {BASE_GH + nom: archive_zip({"outil.exe": b"programme modifie"})})
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat.REFUSE and "empreinte" in ligne.message and ex.installes == []


def test_github_archive_piegee_n_ecrit_rien_dehors(tmp_path):
    nom = "outil-v1.0-windows.zip"
    piege = archive_zip({"../../dehors.exe": PROGRAMME, "/absolu.exe": PROGRAMME})
    g, ex = gestionnaire_gh(tmp_path / "g", [(nom, BASE_GH + nom)], {BASE_GH + nom: piege})
    assert g.installer({"outil"}, accord=True).par_id("outil").etat == Etat.REFUSE
    assert not (tmp_path / "dehors.exe").exists() and not list(tmp_path.rglob("absolu.exe"))


@pytest.mark.parametrize("liste", [
    [],  # rien pour Windows
    [("a-win.zip", BASE_GH + "a-win.zip"), ("b-win.exe", BASE_GH + "b-win.exe")],  # deux candidats
    [("outil-win.zip", "https://github.com/Imposteur/outil/releases/download/v1.0/outil-win.zip")],  # autre compte
])
def test_github_cas_douteux_lien_officiel(tmp_path, liste):
    g, ex = gestionnaire_gh(tmp_path, liste, {})
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat.MANUEL and "github.com/Editeur/outil/releases/tag/v1.0" in ligne.message
    assert ex.installes == []


def test_motif_du_vrai_manifeste_trouve_le_fichier_windows():
    """1re publication du 21/12/2026 en échec : l'ancien motif exigeait « win » dans le nom, alors que le
    fichier Windows de la v0.5.0 s'appelle « …-v0.5.0.exe ». Noms vérifiés ce jour-là sur la version officielle
    (les deux existent ; la liste complète des fichiers n'a pas pu être lue d'ici)."""
    import re

    from gpu_tuner.installation.manifeste import charger

    o = next(x for x in charger() if x.id == "memtest_vulkan")
    noms = ["memtest_vulkan-v0.5.0.exe", "memtest_vulkan-v0.5.0_DesktopLinux_X86_64.tar.xz"]
    assert [n for n in noms if re.search(o.motif_fichier, n)] == ["memtest_vulkan-v0.5.0.exe"]


def test_github_echec_liste_les_fichiers_de_la_version(tmp_path):
    liste = [("outil-v1.0-linux.tar.gz", BASE_GH + "outil-v1.0-linux.tar.gz")]
    g, _ = gestionnaire_gh(tmp_path, liste, {})
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert "outil-v1.0-linux.tar.gz" in ligne.message  # le journal de publication dit ce qui a été vu


def test_github_manifeste_compte_de_l_editeur_obligatoire():
    with pytest.raises(ManifesteInvalide, match="compte GitHub"):
        verifier(replace(outil_github(), domaines_editeur=["github.com/Autre"]))
    with pytest.raises(ManifesteInvalide, match="mal écrite"):
        verifier(replace(outil_github(), source="github:Editeur/outil"))
    with pytest.raises(ManifesteInvalide, match="motif"):
        verifier(replace(outil_github(), motif_fichier=""))


def test_memtest_vulkan_sans_etape_a_la_main():
    o = next(x for x in charger() if x.id == "memtest_vulkan")
    assert o.type_source == "github" and o.valeur_source == "GpuZelenograd/memtest_vulkan@v0.5.0"
    # Empreinte du programme relevée sur le PC (partie 2, 19/12/2026).
    assert o.sha256_programme == "09E67704210762AE8D8AD70FE6D71275EEFBE815CC2C0658CD5AFC8E231D0DF6"
    assert o.coche_par_defaut and not o.facultatif


def test_empreinte_non_relevee_pas_d_installation_automatique(tmp_path):
    o = replace(outil(), sha256="")
    g, ex = gestionnaire(tmp_path, [o])
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat.MANUEL and ex.installes == []
