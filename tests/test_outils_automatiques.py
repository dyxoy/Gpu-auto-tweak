"""Étape B5 : outils de test trouvés ou installés tout seuls (faux téléchargements, aucun outil réel)."""

import hashlib
import http.client
import importlib.util
import io
import json
import urllib.error
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from gpu_tuner.installation import automatique, reseau
from gpu_tuner.installation.automatique import IDS, OutilsIndisponibles, inclure, preparer, trouver
from gpu_tuner.installation.gestionnaire import GestionnaireOutils, HorsLigne
from gpu_tuner.installation.manifeste import charger
from gpu_tuner.interface.materiel import lire_chemins_outils, noter_chemins_outils
from tests.test_installation import FausseSignature, FauxDetecteur, FauxGitHub, FauxTelechargeur, FauxWinget

RACINE = Path(__file__).resolve().parents[1]
SETUP = b"installateur de FurMark (faux)"
PROGRAMME = b"programme memtest_vulkan (faux)"


def empreinte(contenu: bytes) -> str:
    return hashlib.sha256(contenu).hexdigest().upper()


def zip_de(fichiers: dict[str, bytes]) -> bytes:
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        for nom, contenu in fichiers.items():
            z.writestr(nom, contenu)
    return tampon.getvalue()


ZIP_BLENDER = zip_de({"benchmark-launcher-cli.exe": b"lanceur (faux)", "LICENSE": b"GPL"})
ZIP_MEMTEST = zip_de({"memtest_vulkan-v0.5.0.exe": PROGRAMME, "LISEZMOI.txt": b"x"})
# Même arborescence que l'archive officielle de SuperTuxKart 1.5 (relevée dans le vrai fichier).
EXE_JEU = "SuperTuxKart-1.5-win/stk-code/build-x86_64/bin/supertuxkart.exe"
ZIP_JEU = zip_de({EXE_JEU: b"jeu (faux)", "SuperTuxKart-1.5-win/stk-code/build-i686/bin/supertuxkart.exe": b"32",
                  "SuperTuxKart-1.5-win/stk-code/data/replay/benchmark_black_forest.replay": b"r"})


def manifeste_faux(jeu_correct=True):
    """Le vrai manifeste, avec les empreintes des faux fichiers."""
    o = {x.id: x for x in charger()}
    return {
        IDS["furmark"]: replace(o[IDS["furmark"]], sha256=empreinte(SETUP)),
        IDS["blender"]: replace(o[IDS["blender"]], sha256=empreinte(ZIP_BLENDER)),
        IDS["memtest"]: replace(o[IDS["memtest"]], sha256_programme=empreinte(PROGRAMME)),
        IDS["jeu"]: replace(o[IDS["jeu"]], sha256=empreinte(ZIP_JEU) if jeu_correct else "0" * 64),
    }


class Lanceur:
    """L'installateur silencieux de FurMark : crée furmark.exe là où le vrai l'a mis sur le PC."""

    def __init__(self, programmes: Path, code=0):
        self.programmes, self.code, self.appels = programmes, code, []

    def __call__(self, arguments, timeout=None):
        self.appels.append(arguments)
        if self.code == 0:
            exe = self.programmes / "Geeks3D" / "FurMark2_x64" / "furmark.exe"
            exe.parent.mkdir(parents=True, exist_ok=True)
            exe.write_bytes(b"x")
        return type("P", (), {"returncode": self.code})()


def fabrique(tmp_path, hors_ligne=False, code=0, jeu_correct=True):
    faux = manifeste_faux(jeu_correct)
    o = faux[IDS["memtest"]]
    # Fichiers de la vraie version v0.5.0 (noms vérifiés le 21/12/2026) : le programme Windows est l'.exe nu.
    base_gh = f"https://github.com/GpuZelenograd/memtest_vulkan/releases/download/{o.version}/"
    url_gh = base_gh + "memtest_vulkan-v0.5.0.exe"
    fichiers_gh = [("memtest_vulkan-v0.5.0_DesktopLinux_X86_64.tar.xz",
                    base_gh + "memtest_vulkan-v0.5.0_DesktopLinux_X86_64.tar.xz"),
                   ("memtest_vulkan-v0.5.0.exe", url_gh)]
    contenus = {faux[IDS["furmark"]].url_editeur: SETUP, faux[IDS["blender"]].valeur_source: ZIP_BLENDER,
                url_gh: PROGRAMME, faux[IDS["jeu"]].valeur_source: ZIP_JEU}
    lanceur = Lanceur(tmp_path / "pf", code)
    telechargeur = FauxTelechargeur(contenus, hors_ligne=hors_ligne)

    def creer(outils, dossier):
        return GestionnaireOutils([faux[x.id] for x in outils], telechargeur, FauxWinget(present=False),
                                  FausseSignature(), reseau.ExecuteurOutils(dossier, lancer=lanceur),
                                  FauxDetecteur(), dossier, github=FauxGitHub(fichiers_gh))
    return creer, lanceur, telechargeur


def fichier(chemin: Path) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(b"x")
    return chemin


def test_trouver_inclus_installes_et_anciens(tmp_path):
    pf, outils, prog, ancien = tmp_path / "pf", tmp_path / "outils_externes", tmp_path / "app", tmp_path / "Outils"
    assert trouver(outils, prog, [pf], ancien) == {"furmark": None, "blender": None, "memtest": None, "jeu": None}
    f = fichier(pf / "Geeks3D" / "FurMark2_x64" / "furmark.exe")
    b_ancien = fichier(ancien / "blender-cli" / "benchmark-launcher-cli.exe")
    m_ancien = fichier(ancien / "memtest_vulkan" / "memtest_vulkan-v0.5.0.exe")
    assert trouver(outils, prog, [pf], ancien) == {"furmark": f, "blender": b_ancien, "memtest": m_ancien,
                                                   "jeu": None}
    b = fichier(outils / "benchmark-launcher-cli-3.3.0-windows" / "benchmark-launcher-cli.exe")
    m = fichier(prog / "outils" / "memtest_vulkan-v0.5.0" / "memtest_vulkan-v0.5.0.exe")  # inclus : d'abord
    j = fichier(outils / "SuperTuxKart-1.5-win" / EXE_JEU)  # archive décompressée dans outils_externes/<nom>
    assert trouver(outils, prog, [pf], ancien) == {"furmark": f, "blender": b, "memtest": m, "jeu": j}


def test_version_publiee_outils_seulement_aux_endroits_permis(tmp_path, monkeypatch):
    """Les outils sont lancés en administrateur : rien n'est pris dans un dossier où tout le monde peut écrire."""
    pf, app, ancien = tmp_path / "pf", tmp_path / "app", tmp_path / "Outils"
    dossier = tmp_path / "gpu-tuner" / "materiel"
    outils, avant = app / "outils_externes", dossier.parent / "outils_externes"  # le dossier de l'utilisateur ne sert plus
    dossier.mkdir(parents=True)
    monkeypatch.setattr(automatique, "EDITION_PUBLIEE", True)
    monkeypatch.setattr(automatique, "programmes_windows", lambda: [pf])
    monkeypatch.setattr(automatique, "dossier_programme", lambda: app)
    f = fichier(pf / "Geeks3D" / "FurMark2_x64" / "furmark.exe")
    m = fichier(app / "outils" / "memtest_vulkan-v0.5.0" / "memtest_vulkan-v0.5.0.exe")
    piege = fichier(ancien / "blender-cli" / "benchmark-launcher-cli.exe")
    assert trouver(outils, ancien=ancien) == {"furmark": f, "blender": None, "memtest": m, "jeu": None}
    noter_chemins_outils(dossier, {"furmark": str(f), "blender": str(piege), "memtest": str(m)})
    assert lire_chemins_outils(dossier) is None
    pieges = {"blender": fichier(avant / "b" / "benchmark-launcher-cli.exe"), "jeu": fichier(avant / "SuperTuxKart-1.5-win" / EXE_JEU)}
    noter_chemins_outils(dossier, {"furmark": str(f), "memtest": str(m), **{k: str(c) for k, c in pieges.items()}})
    assert lire_chemins_outils(dossier) is None  # chemins notés pendant les essais : l'outil sera repris ailleurs
    # Tout le chemin normal de la version publiée : ce qui manque est installé, puis retrouvé la fois suivante.
    creer, _, _ = fabrique(tmp_path)
    chemins = preparer(dossier, lambda t: None, creer, ancien=ancien)
    assert chemins["furmark"] == f and chemins["memtest"] == m
    assert chemins["blender"].is_relative_to(outils) and chemins["jeu"].is_relative_to(outils)
    assert lire_chemins_outils(dossier) == chemins and not avant.exists()


def test_preparer_installe_ce_qui_manque_sans_rien_demander(tmp_path):
    dossier = tmp_path / "gpu-tuner" / "materiel"
    dossier.mkdir(parents=True)
    m = fichier(tmp_path / "app" / "outils" / "memtest_vulkan-v0.5.0" / "memtest_vulkan-v0.5.0.exe")
    creer, lanceur, telechargeur = fabrique(tmp_path)
    textes = []
    chemins = preparer(dossier, textes.append, creer, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert "FurMark 2, Blender Benchmark, SuperTuxKart" in textes[0] and "memtest" not in textes[0]
    assert chemins["memtest"] == m  # inclus : rien à faire
    assert chemins["furmark"] == tmp_path / "pf" / "Geeks3D" / "FurMark2_x64" / "furmark.exe"
    assert chemins["blender"].name == "benchmark-launcher-cli.exe"
    assert chemins["blender"].is_relative_to(tmp_path / "gpu-tuner" / "outils_externes")
    assert chemins["jeu"] == tmp_path / "gpu-tuner" / "outils_externes" / "SuperTuxKart-1.5-win" / EXE_JEU
    # Chez l'éditeur, sans winget ni clic : options silencieuses du manifeste winget officiel.
    assert telechargeur.demandes == [manifeste_faux()[IDS["furmark"]].url_editeur,
                                     manifeste_faux()[IDS["blender"]].valeur_source,
                                     "https://github.com/supertuxkart/stk-code/releases/download/1.5/"
                                     "SuperTuxKart-1.5-win.zip"]
    (appel,) = lanceur.appels
    assert appel[1:] == ["/VERYSILENT", "/NORESTART"]
    assert not list((tmp_path / "gpu-tuner" / "outils_externes").glob("tmp*"))  # téléchargements effacés
    assert lire_chemins_outils(dossier) == chemins  # retenus pour la suite
    assert preparer(dossier, textes.append, lambda o, d: pytest.fail("déjà prêts")) == chemins


def test_preparer_hors_ligne_explique_sans_rien_modifier(tmp_path):
    dossier = tmp_path / "gpu-tuner" / "materiel"
    dossier.mkdir(parents=True)
    creer, _, _ = fabrique(tmp_path, hors_ligne=True)
    with pytest.raises(OutilsIndisponibles) as e:
        preparer(dossier, lambda t: None, creer, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert "connexion à Internet" in str(e.value) and "rien n'a été modifié" in str(e.value)
    assert lire_chemins_outils(dossier) is None


def test_preparer_echec_de_l_installateur(tmp_path):
    dossier = tmp_path / "gpu-tuner" / "materiel"
    dossier.mkdir(parents=True)
    fichier(tmp_path / "app" / "outils" / "m" / "memtest_vulkan.exe")
    creer, _, _ = fabrique(tmp_path, code=5)
    with pytest.raises(OutilsIndisponibles) as e:
        preparer(dossier, lambda t: None, creer, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert "FurMark 2" in str(e.value) and "code 5" in str(e.value) and "Blender" not in str(e.value).split("(")[1]


def test_chemins_retenus_par_la_partie_6_reutilises(tmp_path):
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    c = {k: str(fichier(tmp_path / f"{k}.exe")) for k in ("furmark", "blender", "memtest", "jeu")}
    noter_chemins_outils(dossier, c)
    assert preparer(dossier, fabrique=lambda o, d: pytest.fail("rien à installer")) == {
        k: Path(v) for k, v in c.items()}


def test_jeu_ajoute_une_fois_aux_chemins_deja_retenus(tmp_path):
    """Chemins notés avant SuperTuxKart (partie 6, demo11) : gardés ; le jeu est installé une seule fois."""
    base = tmp_path / "gpu-tuner"
    dossier = base / "materiel"
    dossier.mkdir(parents=True)
    c = {k: str(fichier(tmp_path / f"{k}.exe")) for k in ("furmark", "blender", "memtest")}
    noter_chemins_outils(dossier, c)
    creer, _, telechargeur = fabrique(tmp_path)
    textes = []
    chemins = preparer(dossier, textes.append, creer, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert {k: chemins[k] for k in c} == {k: Path(v) for k, v in c.items()}
    assert chemins["jeu"].name == "supertuxkart.exe" and len(telechargeur.demandes) == 1
    assert "SuperTuxKart" in textes[0] and "FurMark" not in textes[0]


def test_jeu_absent_n_empeche_pas_la_recherche_et_n_est_pas_retente(tmp_path):
    dossier = tmp_path / "gpu-tuner" / "materiel"
    dossier.mkdir(parents=True)
    fichier(tmp_path / "app" / "outils" / "m" / "memtest_vulkan.exe")
    creer, _, _ = fabrique(tmp_path, jeu_correct=False)  # empreinte différente : refusé, rien d'installé
    textes = []
    chemins = preparer(dossier, textes.append, creer, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert "jeu" not in chemins and set(chemins) == {"furmark", "blender", "memtest"}
    assert any("sans la charge de jeu" in t for t in textes)
    assert not list((tmp_path / "gpu-tuner" / "outils_externes").glob("SuperTuxKart*"))
    # 922 Mo : un échec n'est pas retenté à chaque recherche.
    assert preparer(dossier, textes.append, lambda o, d: pytest.fail("déjà essayé")) == chemins


def test_inclure_memtest_pour_la_publication(tmp_path):
    creer, _, telechargeur = fabrique(tmp_path)
    destination = tmp_path / "dist" / "gpu-tuner" / "outils"
    exe = inclure(destination, creer)
    assert exe.read_bytes() == PROGRAMME and exe.is_relative_to(destination)
    assert telechargeur.demandes[0].startswith("https://github.com/GpuZelenograd/")  # compte de l'éditeur
    assert sorted(p.name for p in destination.iterdir()) == [exe.parent.name]  # ni temporaire ni registre
    # Une fois installé ({app}\outils), c'est lui qui est trouvé.
    assert trouver(tmp_path / "x", destination.parent, [tmp_path / "pf"], tmp_path / "Outils")["memtest"] == exe


def test_inclure_refuse_un_programme_different(tmp_path):
    creer, _, _ = fabrique(tmp_path)

    def autre(outils, dossier):
        g = creer(outils, dossier)
        g.outils = [replace(g.outils[0], sha256_programme="0" * 64)]
        return g

    with pytest.raises(OutilsIndisponibles):
        inclure(tmp_path / "outils", autre)


def test_decompression_jamais_hors_du_dossier(tmp_path):
    archive = tmp_path / "a.zip"
    archive.write_bytes(zip_de({"../dehors.txt": b"x", "/absolu.txt": b"x", "C:/lecteur.txt": b"x",
                                "dossier/bon.exe": b"ok"}))
    reseau.decompresser(archive, tmp_path / "cible")
    assert [p.relative_to(tmp_path).as_posix() for p in sorted(tmp_path.rglob("*")) if p.is_file()] == [
        "a.zip", "cible/dossier/bon.exe"]


@pytest.mark.parametrize("ou", ["telechargement", "decompression"])
def test_disque_plein_n_arrete_pas_la_recherche(tmp_path, monkeypatch, ou):
    """SuperTuxKart est facultatif : une panne pendant son installation (disque plein…) ne bloque rien, et ne laisse pas
    un outil à moitié installé, qui passerait ensuite pour bon."""
    dossier = tmp_path / "gpu-tuner" / "materiel"
    dossier.mkdir(parents=True)
    fichier(tmp_path / "app" / "outils" / "m" / "memtest_vulkan.exe")
    creer, _, telechargeur = fabrique(tmp_path)
    plein = OSError(28, "No space left on device")
    if ou == "telechargement":
        vrai = telechargeur.telecharger

        def telecharger(url, destination):
            vrai(url, destination)
            if "supertuxkart" in url:
                raise plein
        telechargeur.telecharger = telecharger
    else:
        copier = reseau.shutil.copyfileobj

        def copyfileobj(source, destination):
            copier(source, destination)
            if "supertuxkart" in destination.name:
                raise plein
        monkeypatch.setattr(reseau.shutil, "copyfileobj", copyfileobj)
    textes = []
    chemins = preparer(dossier, textes.append, creer, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert set(chemins) == {"furmark", "blender", "memtest"} and "sans la charge de jeu" in textes[-1]
    outils = tmp_path / "gpu-tuner" / "outils_externes"
    assert [p.name for p in outils.iterdir() if p.is_dir()] == ["benchmark-launcher-cli-3.3.0-windows"]


def test_programmes_decompresses_en_dernier(tmp_path, monkeypatch):
    """Le PC s'éteint au milieu : sans programme, l'outil sera réinstallé."""
    archive = tmp_path / "jeu.zip"
    archive.write_bytes(ZIP_JEU)
    ordre = []
    copier = reseau.shutil.copyfileobj
    monkeypatch.setattr(reseau.shutil, "copyfileobj", lambda s, d: (ordre.append(Path(d.name).suffix), copier(s, d)))
    reseau.decompresser(archive, tmp_path / "cible")
    assert ordre == [".replay", ".exe", ".exe"]


def test_registre_des_outils_abime(tmp_path):
    creer, _, _ = fabrique(tmp_path)
    g = creer([x for x in charger() if x.id == IDS["blender"]], tmp_path / "outils")
    for contenu in ("pas du json", "{}", "[1, null]", ""):
        (tmp_path / "outils" / "installes.json").write_text(contenu, encoding="utf-8")
        assert g.installes_par_nous() == []
        assert g.installer({IDS["blender"]}, accord=True).lignes[0].etat.value == "installé"
        assert g.installes_par_nous() == [IDS["blender"]]


class Reponse(io.BytesIO):
    def __init__(self, contenu, annonce=None):
        super().__init__(contenu)
        self.headers = {"Content-Length": str(len(contenu) if annonce is None else annonce)}


def ouvrir_par(monkeypatch, fonction):
    monkeypatch.setattr(reseau.urllib.request.OpenerDirector, "open", lambda self, r, timeout=None: fonction(r))


def test_redirections_en_https_et_sans_le_jeton():
    def suite(vers):
        requete = reseau.urllib.request.Request("https://api.github.com/x", headers={"Authorization": "Bearer secret",
                                                                                     "Accept": "a"})
        return reseau._Redirections().redirect_request(requete, None, 302, "", {}, vers)

    assert suite("https://api.github.com/y").get_header("Authorization") == "Bearer secret"
    ailleurs = suite("https://ailleurs.example/y")
    assert ailleurs.get_header("Authorization") is None and ailleurs.get_header("Accept") == "a"
    for adresse in ("http://api.github.com/y", "ftp://api.github.com/y", "file:///etc/passwd"):
        with pytest.raises(reseau.ErreurTelechargement):
            suite(adresse)
    ouvreur = reseau.urllib.request.build_opener(reseau._Redirections)
    redirections = [h for h in ouvreur.handlers if isinstance(h, reseau.urllib.request.HTTPRedirectHandler)]
    assert [type(h) for h in redirections] == [reseau._Redirections]  # à la place de celle de Python, pas en plus


@pytest.mark.parametrize("panne", [None, ConnectionResetError("coupé"), TimeoutError(), http.client.IncompleteRead(b"")])
def test_telechargement_coupe_en_route(tmp_path, monkeypatch, panne):
    reponse = Reponse(b"debut", annonce=1000)
    if panne is not None:
        monkeypatch.setattr(Reponse, "read1", lambda self, n: (_ for _ in ()).throw(panne))
    ouvrir_par(monkeypatch, lambda r: reponse)
    with pytest.raises(HorsLigne):
        reseau.TelechargeurHttps().telecharger("https://ed.example/f.exe", tmp_path / "f.exe")


def test_reponse_de_github_bornee(monkeypatch):
    ouvrir_par(monkeypatch, lambda r: Reponse(b'[{"body": "' + b"x" * (reseau.REPONSE_MAX + 1) + b'"}]'))
    assert reseau.lire_api("https://api.github.com/x") is None  # trop grosse
    ouvrir_par(monkeypatch, lambda r: Reponse(b"[1, 2]"))
    assert reseau.lire_api("https://api.github.com/x") == [1, 2]
    assert reseau.lire_api("https://api.github.com/x", delai_s=-1) is None  # trop lente


def test_publication_donne_son_jeton_a_github(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("outils_inclus", RACINE / "scripts" / "outils_inclus.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    vus = []

    def inclure_faux(destination, creer):
        vus.append(creer([], destination).gh.jeton)
        return destination / "x.exe"

    monkeypatch.setattr(module, "inclure", inclure_faux)
    monkeypatch.setattr(module.TelechargeurHttps, "telecharger", lambda *a: None)
    monkeypatch.setenv("GITHUB_TOKEN", "jeton-de-publication")
    assert module.main([str(tmp_path)]) == 0 and vus == ["jeton-de-publication"]


def test_reseau_github_et_telechargement(tmp_path, monkeypatch):
    demandes = []
    jetons = []
    monkeypatch.setenv("GITHUB_TOKEN", "jeton-du-pc")

    def repondre(requete):
        demandes.append((requete.full_url, requete.get_header("User-agent")))
        jetons.append(requete.get_header("Authorization"))
        if "api.github.com" in requete.full_url:
            return Reponse(json.dumps({"assets": [{"name": "a-win.zip", "browser_download_url": "https://x/a"}]})
                           .encode())
        if "hors-ligne" in requete.full_url:
            raise urllib.error.URLError("pas de réseau")
        return Reponse(b"contenu")

    ouvrir_par(monkeypatch, repondre)
    assert reseau.GitHubApi().fichiers_version("C", "d", "v1") == [("a-win.zip", "https://x/a")]
    assert demandes[0] == ("https://api.github.com/repos/C/d/releases/tags/v1", "gpu-tuner")  # rien de personnel
    assert jetons == [None]  # sur le PC : aucun jeton, même s'il en traîne un dans l'environnement
    reseau.GitHubApi("jeton-de-publication").fichiers_version("C", "d", "v1")
    assert jetons[-1] == "Bearer jeton-de-publication"  # publication : limite des appels sans jeton évitée
    reseau.TelechargeurHttps().telecharger("https://ed.example/f.exe", tmp_path / "f.exe")
    assert (tmp_path / "f.exe").read_bytes() == b"contenu"
    with pytest.raises(HorsLigne):
        reseau.TelechargeurHttps().telecharger("https://hors-ligne.example/f", tmp_path / "g")
    with pytest.raises(reseau.ErreurTelechargement):
        reseau.TelechargeurHttps().telecharger("http://ed.example/f.exe", tmp_path / "h")
    assert not reseau.SansWinget().disponible()


def test_commande_installer_outils(tmp_path, monkeypatch, capsys):
    from gpu_tuner.interface import cli

    vus = []

    def faux(dossier, afficher=print):
        vus.append(dossier)
        if len(vus) == 2:
            raise OutilsIndisponibles("pas d'Internet")
        return {"furmark": Path("f.exe")}

    monkeypatch.setattr(automatique, "preparer", faux)
    assert cli.main(["--dossier", str(tmp_path), "installer-outils"]) == 0
    assert vus[0] == tmp_path / "materiel" and "f.exe" in capsys.readouterr().out
    assert cli.main(["--dossier", str(tmp_path), "installer-outils"]) == 2


def test_installateur_et_publication():
    iss = (RACINE / "installateur" / "gpu-tuner.iss").read_text(encoding="utf-8-sig")
    assert 'Parameters: "installer-outils"' in iss and "--ecran-outils" not in iss
    assert "Tests partie" not in "".join(ligne for ligne in iss.splitlines() if ligne.startswith("Name: "))
    spec = (RACINE / "installateur" / "gpu-tuner.spec").read_text(encoding="utf-8")
    assert "uac_admin=True" in spec  # l'interface règle la carte : droits administrateur demandés au lancement
    flux = (RACINE / ".github" / "workflows" / "publication.yml").read_text(encoding="utf-8")
    assert flux.index("scripts/outils_inclus.py") < flux.index("ISCC.exe")


def test_bouton_publie_une_vraie_version_seulement_avec_la_phrase():
    """Le bouton « Run workflow » publie une vraie version (vX.Y.Z) seulement si l'on tape « PUBLIER vX.Y.Z »."""
    import yaml

    flux = yaml.safe_load((RACINE / ".github" / "workflows" / "publication.yml").read_text(encoding="utf-8"))
    entrees = flux[True]["workflow_dispatch"]["inputs"]  # « on » est lu comme True par YAML 1.1
    assert entrees["confirmation"]["required"] is False and entrees["confirmation"]["default"] == ""
    etapes = flux["jobs"]["windows"]["steps"]
    verification = next(e for e in etapes if e.get("name") == "Version valide ?")["run"]
    assert '"$env:CONFIRMATION".Trim() -cne "PUBLIER $env:VERSION"' in verification
    assert "refs/heads/main" in verification  # depuis main seulement
    vraie = next(e for e in etapes if e.get("name") == "Publication")
    assert vraie["if"] == "env.DEMO != 'true'" and "--prerelease" not in vraie["run"]
    assert '--target "$env:GITHUB_SHA"' in vraie["run"]  # étiquette créée sur le commit publié
    edition = next(e for e in etapes if e.get("name") == "Édition publiée")["run"]
    assert "EDITION_PUBLIEE = True" in edition and "__version__" in edition  # « gpu-tuner --version » juste
    init = (RACINE / "gpu_tuner" / "__init__.py").read_text(encoding="utf-8")
    assert '__version__ = "' in init and "EDITION_PUBLIEE = False" in init  # motifs remplacés à la compilation
