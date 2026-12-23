"""Pannes rares des outils, du réseau, des fichiers et de la carte : ce que les autres tests n'exécutaient jamais.

Aucun outil réel, aucun réseau : tout est imité.
"""

from __future__ import annotations

import io
import json
import sys
import threading
import urllib.error
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from gpu_tuner import fichiers
from gpu_tuner.analyse.criteres import ResultatCharge, juger
from gpu_tuner.config import Options
from gpu_tuner.installation import automatique, manifeste, reseau
from gpu_tuner.installation.gestionnaire import ErreurTelechargement, Etat, HorsLigne
from gpu_tuner.interface.materiel import jeu_deja_essaye, lire_chemins_outils
from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario
from gpu_tuner.materiel.simulation.nvml_simule import NVMLError, NvmlSimule
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, Reglage, TypeCharge, Verdict
from gpu_tuner.outils.base import OutilInutilisable
from gpu_tuner.outils.reels import ScoreBlender, analyser_presentmon, score_blender
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_installation import gestionnaire, outil
from tests.test_outils_automatiques import fabrique
from tests.test_outils_reels import (
    CONTEXTE,
    LIGNES_MEMTEST,
    FauxLanceur,
    Horloge,
    ajouter,
    blender,
    derouler,
    fabrique_blender,
    fabrique_furmark,
    furmark,
    memtest,
    memtest_cartes,
)

T = TypeCharge


# ---------------------------------------------------------------- fichiers
@pytest.mark.parametrize("refus,lu", [(1, {"a": 1}), (49, {"a": 1}), (50, None)])
def test_fichier_tenu_par_l_antivirus(tmp_path, monkeypatch, refus, lu):
    """Windows : un antivirus tient le fichier un instant. Une demi-seconde de patience, puis il est tenu pour illisible."""
    f = tmp_path / "x.json"
    f.write_text('{"a": 1}', encoding="utf-8")
    vrai, essais, attentes = Path.read_text, [], []

    def tenu(self, *a, **k):
        essais.append(1)
        if len(essais) <= refus:
            raise PermissionError("tenu")
        return vrai(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", tenu)
    monkeypatch.setattr(fichiers.time, "sleep", attentes.append)
    assert fichiers.lire_json(f) == lu and len(attentes) == min(refus, 49) and sum(attentes) < 1


@pytest.mark.parametrize("texte", ['{"a": NaN}', '{"a": -Infinity}', "[1]", "3", "", "\0" * 50])
def test_fichier_impossible(tmp_path, texte):
    f = tmp_path / "x.json"
    f.write_text(texte, encoding="utf-8")
    assert fichiers.lire_json(f) is None


def test_journal_ecrit_tout_ce_qu_on_lui_donne(tmp_path):
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire("info", cle="divers", reglages=[Reglage({"a": 1})], ensemble={3}, chemin=tmp_path)
    (e,) = lire_journal(tmp_path / "essais.jsonl").entrees
    assert e["reglages"] == [{"a": 1}] and e["ensemble"] == [3] and e["chemin"] == str(tmp_path)


# ---------------------------------------------------------------- jugement d'une charge
@pytest.mark.parametrize("n,phrase", [(1, "1 artefact détecté"), (3, "3 artefacts détectés")])
def test_artefacts(n, phrase):
    j = juger(Marque.NVIDIA, [ResultatCharge(T.LOURDE, "outil", 60, artefacts=n)], score_attendu=None, t=0.01,
              frequence_visee=None)
    assert j.verdict == Verdict.INSTABLE and phrase in j.motifs[0] and not j.memoire


@pytest.mark.parametrize("evenements,verdict", [([], Verdict.NON_CONCLUANT), (["pilote réinitialisé"], Verdict.INSTABLE)])
def test_reglages_revenus_a_l_origine(evenements, verdict):
    """Sans événement noté par Windows, un autre logiciel a pu les remettre : l'essai est refait avant d'accuser."""
    c = ResultatCharge(T.LOURDE, "outil", 60, reglage_revenu=True, evenements=evenements)
    j = juger(Marque.NVIDIA, [c], score_attendu=None, t=0.01, frequence_visee=None)
    assert j.verdict == verdict and j.revenu == (not evenements) and not j.environnement
    assert "revenus à l'origine" in j.motifs[-1]


def test_frequence_illisible_ne_prouve_rien_contre_le_reglage():
    mesures = [Echantillon(float(t), 60.0, 150.0, None, 1000.0) for t in range(10)]
    c = ResultatCharge(T.LEGERE, "outil", 60, echantillons=mesures)
    assert ResultatCharge(T.LEGERE, "outil", 60).fraction_bridee() == 0.0
    j = juger(Marque.NVIDIA, [c], score_attendu=None, t=0.01, frequence_visee=2000.0)
    assert j.verdict == Verdict.STABLE


# ---------------------------------------------------------------- outils de test (faux processus)
@pytest.mark.parametrize("fin,resultat", [(40.0, False), (239.0, False), (241.0, True)])
def test_memtest_arrete_tout_seul_sans_code(tmp_path, fin, resultat):
    """Il ne s'arrête jamais de lui-même : avant 80 % de la durée, c'est un arrêt sans résultat."""
    lignes = LIGNES_MEMTEST[:min(9, int(fin / 30))]

    def lancer(arguments, sortie, erreurs):
        journal = Path(arguments[0]).parent / "memtest_vulkan.log"
        return [(5.0 + 30.0 * i, ajouter(journal, x)) for i, x in enumerate(lignes)], fin, 0
    outil, _, _ = memtest(tmp_path, lancer)
    _, f = derouler(outil.executer(T.VRAM, 300, CONTEXTE))
    assert (f is not None) == resultat and (f is None or (f.code_sortie, f.erreurs_memoire) == (0, 0))


def test_memtest_numero_sans_carte(tmp_path):
    """Numéro 1 : une autre carte. Numéro 2 : aucune carte, l'outil s'arrête aussitôt. Rien n'est compté."""
    outil, lanceur, h = memtest_cartes(tmp_path, None)
    normal = lanceur.fabrique
    lanceur.fabrique = lambda a, s, e: normal(a, s, e) if a[1] == "1" else ([], 2.0, 0)
    with pytest.raises(OutilInutilisable, match=r"\(1, 2\)|\(1, 0\)"):
        derouler(outil.executer(T.VRAM, 300, CONTEXTE))
    assert len(lanceur.lancements) == 2


@pytest.mark.parametrize("nom", ["furmark", "blender", "memtest"])
def test_outil_demande_pour_une_autre_charge(tmp_path, nom):
    creer = {"furmark": lambda: furmark(tmp_path, fabrique_furmark(10)), "memtest": lambda: memtest(tmp_path, None),
             "blender": lambda: blender(tmp_path, fabrique_blender())}[nom]
    outil, lanceur, *_ = creer()
    with pytest.raises(OutilInutilisable, match="ne sert pas pour la charge"):
        derouler(outil.executer(T.JEU, 60, CONTEXTE))
    assert not lanceur.lancements


@pytest.mark.parametrize("code,fin", [(5, 5), (0, None)])
def test_furmark_creneaux_arrete_au_deuxieme(tmp_path, code, fin):
    """Un plantage au deuxième créneau n'est pas rattrapé par les suivants."""
    normal, plante = fabrique_furmark(15), fabrique_furmark(15, code=code, fin=3.0)
    outil, lanceur, _ = furmark(tmp_path, lambda *a: (normal if len(lanceur.lancements) == 1 else plante)(*a))
    _, f = derouler(outil.executer(T.CRENEAUX, 120, CONTEXTE))
    assert len(lanceur.lancements) == 2 and (f.code_sortie if f else None) == fin


@pytest.mark.parametrize("version,appareil", [("", "OPTIX"), ("4.5.0", "CPU"), ("4.5.0", "")])
def test_blender_mal_prepare(tmp_path, version, appareil):
    exe = tmp_path / "benchmark-launcher-cli.exe"
    exe.write_bytes(b"")
    o = ScoreBlender(exe, version, appareil, tmp_path, lanceur=FauxLanceur(Horloge(), None))
    ok, raison = o.disponible()
    assert not ok and "installation" in raison


def test_sorties_d_outils_incomprehensibles():
    assert score_blender(json.dumps([3, {"stats": {"samples_per_minute": 0}}, {"stats": None}])) is None
    assert analyser_presentmon("Application,TimeInMs,MsBetweenPresents\na.exe,1,abc\na.exe,9000,NA\n") is None


# ---------------------------------------------------------------- réseau
class Reponse(io.BytesIO):
    def __init__(self, contenu, prevu=None):
        super().__init__(contenu)
        self.headers = {} if prevu is None else {"Content-Length": str(prevu)}


@pytest.fixture
def serveur(monkeypatch):
    """`serveur(reponse ou exception)` : ce que donnera la prochaine adresse ouverte."""
    demandes = []

    def installer(reponse):
        def ouvrir(requete, timeout):
            demandes.append(requete.full_url)
            if isinstance(reponse, Exception):
                raise reponse
            return reponse
        monkeypatch.setattr(reseau.urllib.request, "build_opener", lambda *a: SimpleNamespace(open=ouvrir))
        return demandes
    yield installer
    reseau.ARRET.clear()


@pytest.mark.parametrize("panne,erreur,phrase", [
    (urllib.error.HTTPError("https://x", 404, "absent", {}, None), ErreurTelechargement, "404"),
    (TimeoutError("trop long"), HorsLigne, "trop long"), (urllib.error.URLError("pas de réseau"), HorsLigne, "réseau")])
def test_telechargement_refuse(tmp_path, serveur, panne, erreur, phrase):
    serveur(panne)
    with pytest.raises(erreur, match=phrase):
        reseau.TelechargeurHttps().telecharger("https://x/y.zip", tmp_path / "y.zip")
    assert not (tmp_path / "y.zip").exists()


@pytest.mark.parametrize("quand", ["avant", "pendant"])
def test_telechargement_arrete_par_l_utilisateur(tmp_path, serveur, quand):
    reponse = Reponse(b"x" * 1000)
    demandes = serveur(reponse)
    if quand == "avant":
        reseau.ARRET.set()
    else:
        lire = reponse.read1
        reponse.read1 = lambda n: reseau.ARRET.set() or lire(10)
    with pytest.raises(ErreurTelechargement, match="arrêté à votre demande"):
        reseau.TelechargeurHttps().telecharger("https://x/y.zip", tmp_path / "y.zip")
    assert len(demandes) == (0 if quand == "avant" else 1)


@pytest.mark.parametrize("taille,ok", [(100, True), (101, False)])
def test_telechargement_anormalement_gros(tmp_path, serveur, monkeypatch, taille, ok):
    monkeypatch.setattr(reseau, "TAILLE_MAX", 100)
    serveur(Reponse(b"x" * taille, prevu=taille))
    if ok:
        reseau.TelechargeurHttps().telecharger("https://x/y.zip", tmp_path / "y.zip")
        assert (tmp_path / "y.zip").read_bytes() == b"x" * 100
    else:
        with pytest.raises(ErreurTelechargement, match="gros"):
            reseau.TelechargeurHttps().telecharger("https://x/y.zip", tmp_path / "y.zip")


def test_preparation_des_outils_arretee(tmp_path, serveur):
    """« Pause » pendant un téléchargement : c'est dit, et l'outil facultatif n'est pas compté « déjà essayé »."""
    dossier = tmp_path / "gpu-tuner" / "materiel"
    dossier.mkdir(parents=True)
    creer, _, _ = fabrique(tmp_path, hors_ligne=True)

    def arreter(outils, d):
        reseau.ARRET.set()
        return creer(outils, d)
    with pytest.raises(automatique.OutilsIndisponibles, match="arrêtée à votre demande"):
        automatique.preparer(dossier, lambda t: None, arreter, tmp_path / "app", [tmp_path / "pf"], tmp_path / "Outils")
    assert not jeu_deja_essaye(dossier) and lire_chemins_outils(dossier) is None


@pytest.mark.parametrize("reponse,signataire", [
    ('{"statut": "Valid", "sujet": "CN=Editeur"}', "CN=Editeur"), ('{"statut": "NotSigned", "sujet": "CN=Editeur"}', None),
    ('{"statut": "Valid", "sujet": ""}', None), ("", None), ("pas du json", None)])
def test_signature_lue_par_windows(tmp_path, reponse, signataire):
    s = reseau.SignaturesWindows(lancer=lambda *a, **k: SimpleNamespace(stdout=reponse))
    assert s.signataire(tmp_path / "x.exe") == signataire


def test_installateur_qui_ne_rend_pas_la_main(tmp_path):
    def bloque(*a, **k):
        raise reseau.subprocess.TimeoutExpired("setup", 1800)
    f = tmp_path / "setup.exe"
    f.write_bytes(b"MZ")
    assert reseau.ExecuteurOutils(tmp_path / "outils", lancer=bloque).installer(f, ["/VERYSILENT"]) == 1


def test_archive_avec_des_dossiers(tmp_path):
    a = tmp_path / "a.zip"
    with zipfile.ZipFile(a, "w") as z:
        z.writestr("vide/", b"")
        z.writestr("plein/x.exe", b"x")
        z.writestr("../dehors.txt", b"x")
    reseau.decompresser(a, tmp_path / "cible")
    assert (tmp_path / "cible" / "vide").is_dir() and (tmp_path / "cible" / "plein" / "x.exe").exists()
    assert not (tmp_path / "dehors.txt").exists()


# ---------------------------------------------------------------- outils à installer
def test_dossiers_de_windows(monkeypatch, tmp_path):
    for v in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        monkeypatch.delenv(v, raising=False)
    assert automatique.programmes_windows() == [Path("C:/Program Files")]
    monkeypatch.setenv("ProgramW6432", "P1")
    monkeypatch.setenv("ProgramFiles", "P1")
    monkeypatch.setenv("ProgramFiles(x86)", "P2")
    assert automatique.programmes_windows() == [Path("P1"), Path("P2")]
    assert (automatique.dossier_programme() / "gpu_tuner").is_dir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app" / "gpu-tuner.exe"))
    assert automatique.dossier_programme() == (tmp_path / "app").resolve()


def test_outil_sans_empreinte_connue_jamais_installe(tmp_path):
    """Sans empreinte relevée, un fichier (téléchargé ou choisi à la main) n'est jamais lancé."""
    f = tmp_path / "choisi.exe"
    f.write_bytes(b"MZ")
    # `github` : la liste officielle des fichiers est indisponible, aucun nom n'est deviné.
    for change in (dict(sha256=""), dict(source="page:https://ed.example/telecharger"),
                   dict(source="github:Editeur/outil@v1", domaines_editeur=["github.com/Editeur"], motif_fichier="exe")):
        g, executeur = gestionnaire(tmp_path, [outil(**change)])
        assert g.installer({"outil"}, accord=True).par_id("outil").etat == Etat.MANUEL
        if "sha256" in change:
            assert g.installer_fichier_local("outil", f).etat == Etat.MANUEL
        assert not executeur.installes


@pytest.mark.parametrize("change,phrase", [
    ({"source": "ftp:x"}, "type de source inconnu"), ({"sha256": "12"}, "SHA-256 mal formée"),
    ({"sha256_programme": "zz"}, "du programme mal formée")])
def test_manifeste_refuse(change, phrase):
    with pytest.raises(manifeste.ManifesteInvalide, match=phrase):
        manifeste.verifier(outil(**change))


def test_manifeste_en_double(tmp_path):
    source = Path(manifeste.CHEMIN_DEFAUT).read_text(encoding="utf-8")
    f = tmp_path / "m.toml"
    f.write_text(source + "\n" + source[source.index("[[outil]]"):], encoding="utf-8")
    with pytest.raises(manifeste.ManifesteInvalide, match="en double"):
        manifeste.charger(f)
    assert "store.steampowered.com/app/12" in outil(source="steam:12").lien_officiel


# ---------------------------------------------------------------- carte NVIDIA imitée
NON_PRIS_EN_CHARGE, PERDUE, INCONNU = 3, 15, 999


def carte_qui_refuse(fonction, code, temperature=True):
    carte = creer_scenario("nvidia-rtx50", 1)
    n = NvmlSimule([carte])

    def refus(*a):
        raise NVMLError(code)
    setattr(n, fonction, refus)
    if not temperature:
        n.nvmlDeviceGetTemperature = refus
    return carte, PiloteNvml(n, 0)


@pytest.mark.parametrize("code,temperature,absente", [
    (NON_PRIS_EN_CHARGE, True, True), (PERDUE, True, False), (INCONNU, True, True), (INCONNU, False, False)])
def test_puissance_absente_ou_carte_qui_ne_repond_pas(code, temperature, absente):
    """« Ne répond pas en ce moment » n'est jamais pris pour « cette carte ne sait pas faire » : le réglage ne serait
    ni remis à l'origine, ni signalé."""
    _, p = carte_qui_refuse("nvmlDeviceGetPowerManagementLimitConstraints", code, temperature)
    if not absente:
        with pytest.raises(NVMLError):
            p.capacites()
        return
    c = p.capacites().parametres["limite_puissance_w"]
    assert not c.disponible and "ne laisse pas régler" in c.explication
    assert p.capacites().disponible("decalage_gpu_mhz") and p.lire_reglage()["limite_puissance_w"] == 0


@pytest.mark.parametrize("bornes", [(0, 0), (300_000, 200_000)])
def test_plage_de_puissance_impossible(bornes):
    _, p = carte_qui_refuse("nvmlDeviceGetTotalEnergyConsumption", NON_PRIS_EN_CHARGE)
    p.n.nvmlDeviceGetPowerManagementLimitConstraints = lambda h: bornes
    assert "illisible" in p.capacites().parametres["limite_puissance_w"].explication


@pytest.mark.parametrize("mode", [Mode.OC, Mode.UV])
def test_recherche_sans_limite_de_puissance(tmp_path, mode):
    """Une carte qui ne donne pas sa limite de puissance est réglée quand même, sans jamais y toucher."""
    carte = creer_carte("nvidia", 4)

    def sans_puissance(s):
        def refus(*a):
            raise NVMLError(NON_PRIS_EN_CHARGE)
        for f in ("nvmlDeviceGetPowerManagementLimitConstraints", "nvmlDeviceGetPowerManagementDefaultLimit",
                  "nvmlDeviceGetPowerManagementLimit"):
            setattr(s.pilote.n, f, refus)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE), sur_session=sans_puissance)
    assert res.statut == "valide" and carte.reglage == carte.origine
    assert not [a for a in carte.appels_ecriture if "Power" in a[0]]


# ---------------------------------------------------------------- erreurs imprévues dans la fenêtre
@pytest.fixture
def boites(monkeypatch):
    pytest.importorskip("PySide6")
    from gpu_tuner.interface import gui

    vues: list[str] = []
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)  # remis après le test
    monkeypatch.setattr(gui, "montrer", lambda parent, icone, titre, texte: vues.append(texte))
    return vues


def test_une_seule_boite_d_erreur_a_la_fois(tmp_path, boites, monkeypatch):
    from gpu_tuner.interface import gui

    gui._montrer_erreurs(tmp_path)
    sys.excepthook(ValueError, ValueError("première"), None)
    assert len(boites) == 1 and "première" in boites[0]
    # Pendant qu'une boîte est ouverte, une autre erreur est notée sans en ouvrir une deuxième.
    monkeypatch.setattr(gui, "montrer", lambda *a: boites.append(a[-1]) or sys.excepthook(KeyError, KeyError("b"), None))
    sys.excepthook(ValueError, ValueError("deuxième"), None)
    assert len(boites) == 2
    fil = threading.Thread(target=lambda: sys.excepthook(OSError, OSError("autre fil"), None))
    fil.start()
    fil.join()
    assert len(boites) == 2  # jamais hors du fil de l'interface
    notees = (tmp_path / gui.FICHIER_ERREURS).read_text(encoding="utf-8")
    assert all(x in notees for x in ("première", "deuxième", "KeyError", "autre fil"))


def test_erreur_impossible_a_noter(tmp_path):
    pytest.importorskip("PySide6")
    from gpu_tuner.interface import gui

    (tmp_path / "bloque").write_text("un fichier là où il faut un dossier", encoding="utf-8")
    assert "imprévue" in gui.erreur_imprevue(tmp_path / "bloque", ValueError, ValueError("x"), None)


@pytest.mark.parametrize("panne", [None, "absente"])
def test_ouverture_de_la_version_publiee(tmp_path, boites, monkeypatch, panne):
    """Le chemin exact de la version installée : la fenêtre s'ouvre sur la carte, ou dit pourquoi elle ne peut pas."""
    from PySide6.QtCore import QObject, Signal
    from PySide6.QtWidgets import QApplication

    from gpu_tuner.interface import accueil, cartes, gui
    from gpu_tuner.interface.materiel import Materiel

    QApplication.instance() or QApplication([])

    class App(QObject):
        commitDataRequest, aboutToQuit = Signal(object), Signal()

        def exec(self):
            return 7

    carte = creer_scenario("nvidia-rtx50", 1)
    ouvertes = []
    monkeypatch.setattr(gui, "dossier_defaut", lambda: tmp_path)
    monkeypatch.setattr(accueil.FenetreAccueil, "ouverture", lambda self: None)  # pas de réseau
    monkeypatch.setattr(accueil.FenetreAccueil, "show", lambda self: ouvertes.append(self))
    vraie = cartes.CarteReelle

    def creer(dossier, materiel):
        m = Materiel(nvml=NvmlSimule([carte] if panne is None else []), tension=lambda n: None, systeme=object())
        return vraie(dossier, materiel=m)
    monkeypatch.setattr(cartes, "CarteReelle", creer)
    app = App()
    assert gui._vraie_carte(app) == (7 if panne is None else 3)
    assert len(ouvertes) == (panne is None) and len(boites) == (panne is not None)
    if panne is None:
        app.aboutToQuit.emit()  # Windows s'éteint : la fenêtre est prévenue, sans recherche elle n'a rien à faire
        ouvertes[0].close()
        assert not carte.appels_ecriture
