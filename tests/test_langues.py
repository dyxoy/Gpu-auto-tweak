"""Langues du logiciel (docs/TRADUCTIONS.md) : traductions complètes, langue de Windows, fenêtres dans chaque langue."""

import html
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pytest

from gpu_tuner import langue
from gpu_tuner.interface import cli
from gpu_tuner.langue import (
    accoler,
    date,
    forme,
    joindre,
    liste,
    nombre,
    phrases,
    pourcent,
    suite,
    tr,
    tr_capitales,
    trn,
)
from gpu_tuner.modeles import Mode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import traductions  # noqa: E402

TEXTES, ERREURS_DU_CODE = traductions.lire_code()


@pytest.fixture(autouse=True)
def francais_ensuite(monkeypatch):
    """Chaque test repart du français, et y laisse les suivants."""
    monkeypatch.setenv(langue.VARIABLE, "fr")
    langue.activer("fr")
    yield
    langue.activer("fr")
    galerie = sys.modules.get("tests.galerie")
    if galerie is not None:
        galerie.application()  # sens d'écriture remis


# ---------------------------------------------------------------- traductions
def test_tout_est_traduit():
    assert traductions.tout_controler() == []
    assert len(langue.LANGUES) == 28 and len(TEXTES) > 400


def test_le_controle_voit_les_textes_mal_ecrits(tmp_path):
    f = tmp_path / "essai.py"
    f.write_text('tr(f"{x} essais")\ntr("deux " + "bouts")\ntr("il reste {n} min", m=3)\ntrn("un", n, 2)\n'
                 'tr("bien {x}", x=1)\ntr(constante)\n', encoding="utf-8")
    textes, erreurs = traductions.lire_code([f])
    assert [e.split(" : ")[0] for e in erreurs] == ["essai.py:1", "essai.py:2", "essai.py:3", "essai.py:4"]
    assert set(textes) == {"il reste {n} min", "bien {x}"}


@pytest.mark.parametrize("code, francais, faux, faute", [
    ("de", "Il reste {n} min", "Noch Min.", "valeurs"),
    ("de", "Attendre 30 s", "20 s warten", "chiffres différents"),
    ("de", "Ouvrir Windows Update", "Update öffnen", "a disparu"),
    ("de", "Le réglage est remis tout de suite", "Le réglage est remis tout de suite", "pas traduit"),
    ("de", "Une\nDeux", "Eins zwei", "lignes"),
    ("en", "Choisir « OK »", "Choose « OK »", "guillemets"),
    ("ru", "La carte chauffe", "Karta greetsya", "alphabet"),
    ("ar", "A → B", "أ → ب", "flèche"),
    ("th", "Long texte", "ก" * 80, "mots collés"),
    ("ru", "Une longue explication, avec tous les détails qu'il faut.", "Коротко", "longueur étrange"),
    ("de", "Fini", " Fertig", "espaces au bord")])
def test_le_controle_voit_les_fautes_de_traduction(code, francais, faux, faute):
    textes = {francais: traductions.Texte(francais, True, False)}
    assert any(faute in e for e in traductions.controler(code, textes, {francais: faux})), faute
    assert any("manque" in e for e in traductions.controler(code, textes, {}))
    assert any("en trop" in e for e in traductions.controler(code, {}, {francais: faux}))


def test_le_controle_voit_un_bouton_renomme():
    textes = {t: traductions.Texte(t, True, False) for t in ("Appliquer", "Cliquer sur « Appliquer »")}
    juste = {"Appliquer": "Anwenden", "Cliquer sur « Appliquer »": "Auf „Anwenden“ klicken"}
    assert traductions.controler("de", textes, juste) == []
    assert traductions.controler("de", textes, juste | {"Appliquer": "Übernehmen"})


def test_texte_absent_ou_abime_ne_bloque_jamais(monkeypatch):
    langue.activer("de")
    monkeypatch.setattr(langue, "_textes", {"Reste {n} min": "Noch {x} Min.", "Fini": 3})
    assert tr("Reste {n} min", n=5) == "Reste 5 min"  # traduction abîmée : le français
    assert tr("Fini") == "Fini" and tr("Jamais vu") == "Jamais vu"
    assert langue.lire("xx") == {}


# ---------------------------------------------------------------- langue de Windows
class Kernel32Simule:
    """Les fonctions de Windows qui donnent la langue d'affichage (à tester sur le PC : la vraie)."""

    def __init__(self, preferees, repli=(), numero=0):
        self.preferees, self.repli, self.numero = preferees, repli, numero

    def _donner(self, noms, nombre_, texte, taille):
        contenu = "".join(f"{n}\0" for n in noms) + "\0"
        nombre_._obj.value = len(noms)
        if texte is not None:
            assert taille._obj.value >= len(contenu)
            texte[:len(contenu)] = contenu
        taille._obj.value = len(contenu)
        return 1

    def GetUserPreferredUILanguages(self, options, *reste):  # noqa: N802
        assert options == 0x8
        return self._donner(self.preferees, *reste)

    def GetThreadPreferredUILanguages(self, options, *reste):  # noqa: N802
        assert options == 0x38
        return self._donner(self.repli, *reste)

    def GetUserDefaultUILanguage(self):  # noqa: N802
        return self.numero


@pytest.mark.parametrize("preferees, repli, numero, attendue", [
    (["fr-FR"], [], 0, "fr"), (["fr-CA"], [], 0, "fr"), (["de-AT"], [], 0, "de"), (["en-GB"], [], 0, "en"),
    (["zh-CN"], [], 0, "zh-Hans"), (["zh-TW"], [], 0, "zh-Hant"), (["zh-Hant-HK"], [], 0, "zh-Hant"),
    (["pt-BR"], [], 0, "pt-BR"), (["pt-PT"], [], 0, "pt-PT"), (["pt-AO"], [], 0, "pt-PT"),
    (["da-DK", "sv-SE"], [], 0, "sv"),  # danois, pas traduit : la langue suivante de Windows
    (["ca-ES"], ["ca-ES", "ca", "es-ES", "es"], 0, "es"),  # catalan : Windows complète avec l'espagnol
    (["fi-FI"], ["fi-FI", "fi", "en-US"], 0, "en"), (["fi-FI"], [], 0, "en"),
    ([], [], 0x0410, "it"), ([], [], 0, "en")])
def test_langue_de_windows(monkeypatch, preferees, repli, numero, attendue):
    vraie = langue.langues_windows
    monkeypatch.setattr(langue, "langues_windows", lambda: vraie(Kernel32Simule(preferees, repli, numero)))
    monkeypatch.delenv(langue.VARIABLE)
    assert langue.activer(systeme="nt") == attendue == langue.code_actif
    assert os.environ[langue.VARIABLE] == attendue  # le surveillant, lancé ensuite, parlera la même


def test_langue_transmise_ou_demandee(monkeypatch):
    monkeypatch.setattr(langue, "langues_windows", lambda: ["it-IT"])
    monkeypatch.setenv(langue.VARIABLE, "ja")
    assert langue.activer(systeme="nt") == "ja"  # celle du logiciel qui l'a lancé
    assert langue.activer("pl", systeme="nt") == "pl"  # option cachée --langue
    monkeypatch.setenv(langue.VARIABLE, "klingon")
    assert langue.activer("xx", systeme="nt") == "it"
    monkeypatch.delenv(langue.VARIABLE)
    assert langue.activer(systeme="posix") == "fr"  # développement


def test_langue_choisie_dans_les_options(monkeypatch, tmp_path):
    monkeypatch.setattr(langue, "langues_windows", lambda: ["it-IT"])
    monkeypatch.setenv(langue.VARIABLE, "ja")
    assert langue.choix_garde(tmp_path) is None and langue.activer(systeme="nt", base=tmp_path) == "ja"
    langue.garder_choix(tmp_path, "pt-BR")
    assert langue.activer(systeme="nt", base=tmp_path) == "pt-BR"  # à chaque lancement, tâche de démarrage comprise
    assert os.environ[langue.VARIABLE] == "pt-BR"  # le surveillant aussi
    assert langue.activer("pl", systeme="nt", base=tmp_path) == "pl"
    langue.garder_choix(tmp_path, langue.AUTO)
    assert langue.activer(systeme="nt", base=tmp_path) == "it"  # Windows, pas la langue d'avant
    monkeypatch.delenv(langue.VARIABLE)
    for abime in ("", "[]", "{}", '{"langue": "klingon"}', '{"langue": 3}', '{"langue": ["fr"]}'):
        (tmp_path / langue.FICHIER_CHOIX).write_text(abime, encoding="utf-8")
        assert langue.activer(systeme="nt", base=tmp_path) == "it", abime


def test_windows_muet(monkeypatch):
    class Casse:
        def __getattr__(self, nom):
            raise AttributeError(nom)

    assert langue.langues_windows(Casse()) == []


@pytest.mark.skipif(os.name != "nt", reason="la vraie fonction de Windows (lecture seule)")
def test_vraie_langue_de_windows():
    lues = langue.langues_windows()
    assert lues and all(re.fullmatch(r"[A-Za-z]{2,3}([-_]\w+)*", x) for x in lues), lues


# ---------------------------------------------------------------- pluriels, nombres, dates
@pytest.mark.parametrize("code, attendus", [
    ("fr", {0: 0, 1: 0, 2: 1}), ("en", {0: 1, 1: 0, 2: 1}), ("ja", {1: 0, 5: 0}),
    ("pl", {1: 0, 2: 1, 4: 1, 5: 2, 12: 2, 21: 2, 22: 1, 0: 2}),
    ("ru", {1: 0, 21: 0, 11: 2, 2: 1, 24: 1, 12: 2, 5: 2, 0: 2}),
    ("cs", {1: 0, 2: 1, 4: 1, 5: 2, 22: 2, 0: 2}),
    ("ro", {1: 0, 0: 1, 2: 1, 19: 1, 20: 2, 101: 1, 120: 2}),
    ("ar", {0: 0, 1: 1, 2: 2, 3: 3, 10: 3, 103: 3, 11: 4, 99: 4, 100: 5, 102: 5})])
def test_formes_du_pluriel(code, attendus):
    regle = langue.LANGUES[code].pluriel
    assert {n: forme(regle, n) for n in attendus} == attendus
    assert {forme(regle, n) for n in range(200)} == set(range(langue.FORMES[regle]))


def test_pluriel_dans_une_phrase():
    assert trn("{n} essai fait", "{n} essais faits", 1) == "1 essai fait"
    assert trn("{n} essai fait", "{n} essais faits", 3) == "3 essais faits"
    cle = next(t.cle for t in TEXTES.values() if t.pluriel and "{n}" in t.cle)
    un, plusieurs = cle.split(" ¦ ")
    valeurs = {v: "x" for v in traductions.variables(plusieurs) if v != "n"}
    for code in langue.LANGUES:
        langue.activer(code)
        assert "5" in trn(un, plusieurs, 5, **valeurs), code
        if code != "fr":
            assert trn(un, plusieurs, 5, **valeurs) != plusieurs.replace("{n}", "5"), code


@pytest.mark.parametrize("code, chiffre, jour, pour_cent", [
    ("fr", "10\u202f432,5", "22/12/2026", "+3\u00a0%"), ("en", "10\u202f432.5", "22 Dec 2026", "+3%"),
    ("de", "10\u202f432,5", "22.12.2026", "+3\u00a0%"), ("sv", "10\u202f432,5", "2026-12-22", "+3\u00a0%"),
    ("ja", "10\u202f432.5", "2026/12/22", "+3%"), ("ko", "10\u202f432.5", "2026. 12. 22.", "+3%"),
    ("tr", "10\u202f432,5", "22.12.2026", "+\u2060%3")])  # turc : le signe devant
def test_nombres_et_dates(code, chiffre, jour, pour_cent):
    langue.activer(code)
    assert nombre(10432.5, 1) == chiffre
    assert date(datetime(2026, 12, 22)) == jour
    assert pourcent("+3") == pour_cent


def test_listes():
    assert liste(["a", "b"]) == "a, b" and phrases(["a", "b"]) == "a ; b" and suite("A.", "", "B.") == "A. B."
    langue.activer("ja")
    assert liste(["a", "b"]) == "a、b" and suite("A。", "B。") == "A。B。"


def test_nombre_et_unite_jamais_separes():
    """« −15 » au bout d'une ligne et « W » au début de la suivante : illisible, dans toutes les langues."""
    coupable = re.compile(r"(\d|\{\w+\}) (%|°C|MHz\b|GB\b|W\b)")
    for code in langue.LANGUES:
        langue.activer(code)
        for t in TEXTES.values():
            valeurs = {v: "7" for v in traductions.variables(t.cle)}
            un, _, plusieurs = t.cle.partition(" ¦ ")
            texte = trn(un, plusieurs, 7, **{k: v for k, v in valeurs.items() if k != "n"}) if t.pluriel \
                else tr(t.cle, **valeurs)
            assert not coupable.search(texte), (code, texte)


def test_capitales():
    langue.activer("tr")
    turc = next(t for t in TEXTES if "i" in tr(t) and tr(t) != t and "{" not in t)
    assert "İ" in tr_capitales(turc)
    assert tr_capitales("Power Limit") == "POWER LIMIT"  # nom anglais : pas de İ
    langue.activer("el")
    assert not re.search("[ΆΈΉΊΌΎΏ]", tr_capitales("Démarrer") + tr_capitales("Reprendre la recherche"))


# ---------------------------------------------------------------- de droite à gauche
def test_arabe_nombres_et_listes():
    langue.activer("ar")
    assert joindre(["a", "b"], " → ") == "\u200f\u2068a\u2069 ← \u2068b\u2069"
    assert accoler("Core Clock", "+150 MHz") == "Core Clock \u2066+150 MHz\u2069"
    effet = tr("Un peu plus, souvent +3 à +6\u00a0% environ")  # sinon « 3+ » à l'écran
    assert "\u2066+3\u2069" in effet and "\u2066+6%\u2069" in effet
    for t in TEXTES:
        if "{" not in t and " ¦ " not in t:
            texte = tr(t)
            ouverts = texte.count("\u2066") + texte.count("\u2068")
            assert ouverts == texte.count("\u2069"), texte
    langue.activer("de")
    assert joindre(["a", "b"], " → ") == "a → b" and accoler("Core Clock", "+150 MHz") == "Core Clock +150 MHz"


# ---------------------------------------------------------------- fenêtres
@pytest.fixture(scope="module")
def recherches(tmp_path_factory):
    """Les recherches montrées par les fenêtres, faites une fois, en français."""
    from tests import galerie

    langue.activer("fr")
    dossier = tmp_path_factory.mktemp("recherches")
    return dossier, galerie.preparer(dossier)


@pytest.fixture
def ouvrir(recherches, tmp_path):
    from tests import galerie

    dossier, res = recherches
    shutil.copytree(dossier, tmp_path / "d")
    return lambda: galerie.fenetres(tmp_path / "d", res)


@pytest.mark.parametrize("code", langue.LANGUES)
def test_chaque_fenetre_dans_chaque_langue(code, ouvrir):
    """Aucun texte coupé, écrasé ou hors de la fenêtre, à la plus petite largeur prévue."""
    from tests import galerie

    langue.activer(code)
    faute = []
    for nom, w in ouvrir():
        if nom.startswith("message"):  # la même boîte, déjà vue avec le style du logiciel
            continue
        if hasattr(w, "onglets"):
            galerie.afficher(galerie.accueil.LARGEUR_CONFORT, w)
            if w.width() != galerie.accueil.LARGEUR_CONFORT:
                faute.append(f"{nom} : la fenêtre ne peut pas faire moins de {w.width()} px de large")
            faute += [f"{nom} : page trop large de {trop} px" for zone in w._defil.values()
                      if zone.isVisible() and (trop := zone.horizontalScrollBar().maximum())]
        else:
            galerie.afficher()
        faute += [f"{nom} : {x}" for x in galerie.coupes(w)]
    assert faute == []


@pytest.mark.skipif(os.name != "nt", reason="les polices de Windows")
@pytest.mark.parametrize("code", [c for c, x in langue.LANGUES.items() if x.polices])
def test_police_de_windows(code):
    from PySide6 import QtGui

    from tests import galerie

    galerie.application()
    familles = set(QtGui.QFontDatabase.families())
    assert set(langue.LANGUES[code].polices) & familles, sorted(familles)


def test_changer_de_langue_dans_la_fenetre(ouvrir, tmp_path, monkeypatch):
    from PySide6 import QtCore, QtWidgets

    from gpu_tuner.systeme import mise_a_jour
    from tests import galerie

    monkeypatch.delenv(langue.VARIABLE)
    etapes = ouvrir()
    f = next(f for nom, f in etapes if nom == "options")
    app = QtWidgets.QApplication.instance()
    assert f.choix_langue.currentData() == langue.AUTO and f.choix_langue.count() == len(langue.LANGUES) + 1
    f._versions_lues(True, [mise_a_jour.Version("9.9.9", "")])
    f.resize(1111, 777)
    galerie.afficher()
    f.choix_langue.showPopup()
    galerie.afficher()
    assert f.choix_langue.view().verticalScrollBar().isVisible()  # sinon rien ne dit qu'il y a d'autres langues
    f.choix_langue.hidePopup()
    def fichiers():
        """Tout ce que le logiciel a noté, sauf le nombre de lectures de la carte imitée (regarder, c'est lire)."""
        d = {p.name: json.loads(p.read_bytes()) for p in (tmp_path / "d").glob("*.json")}
        d["etat_carte.json"].pop("lectures")
        return d
    avant = fichiers()

    def choisir(code):
        f.choix_langue.setCurrentIndex(f.choix_langue.findData(code))
        f.choix_langue.activated.emit(f.choix_langue.currentIndex())  # comme un clic dans la liste
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        galerie.afficher()

    choisir("de")
    assert langue.code_actif == "de" and langue.choix_garde(tmp_path) == "de"
    assert f.onglets.tabText(1) == "Meine Ergebnisse" and "9.9.9" in f.b_version.text() and f.b_version.isVisible()
    assert f.choix_langue.currentData() == "de" and f.onglets.currentIndex() == 4
    assert (f.width(), f.height()) == (1111, 777)
    f._communaute_lue(True, f.partages)  # réponse de GitHub arrivée après le changement
    f.afficher_resultats()
    choisir("ar")
    assert f.layoutDirection() == QtCore.Qt.LayoutDirection.RightToLeft
    f.onglets.setCurrentIndex(1)
    choisir(langue.AUTO)
    assert langue.code_actif == langue.langue_systeme() and f.layoutDirection() == QtCore.Qt.LayoutDirection.LeftToRight
    assert avant == fichiers()  # ni réglage ni profil touché
    f.fil = type("Fil", (), {"isRunning": lambda self: True, "wait": lambda self, ms: True})()
    f.changer_langue("ja")  # recherche en cours : rien
    assert langue.code_actif != "ja" and langue.choix_garde(tmp_path) == langue.AUTO
    f.fil = None
    f.close()


def test_petit_ecran(ouvrir):
    """Écran plus étroit que prévu : les cases l'une sous l'autre, et les pages défilent aussi de côté."""
    from tests import galerie

    langue.activer("ru")
    _, f = next(ouvrir())
    galerie.afficher(1400, f)
    assert f.case_demarrage.y() == f.case_pilote.y()
    galerie.afficher(f.minimumSizeHint().width(), f)
    assert f.case_demarrage.y() < f.case_pilote.y()
    barre = f._defil[f.page_accueil].horizontalScrollBar()
    assert f.width() < f.page_accueil.minimumSizeHint().width() and barre.isVisible() and barre.maximum() > 0
    f.close()


ENTRE_CROCHETS = re.compile(r"⟦[^⟦⟧]*⟧")
# Ce qui n'est pas une phrase : la carte, les noms de réglages d'Afterburner, les unités, les noms de fabricants et d'écrans.
PAS_A_TRADUIRE = re.compile(r"LG ULTRAGEAR|DELL U2412M|GeForce RTX 5070|Blackwell|NVIDIA|Core Clock|Memory Clock|Power Limit|"
                            r"Afterburner|GitHub|Gpu-auto-tweak|MHz|mV|GB|°C|W|OC|UV|OK|-demo\d+|·  Language$", re.IGNORECASE)


@pytest.fixture
def pseudo_langue(monkeypatch):
    """Chaque texte marqué pour la traduction est écrit entre crochets : ce qui en sort a échappé à la traduction."""
    marques = {t.cle: [f"⟦{x}⟧" for x in t.cle.split(" ¦ ")] if t.pluriel else f"⟦{t.cle}⟧" for t in TEXTES.values()}
    monkeypatch.setattr(langue, "_textes", marques)

    def echappes(texte):
        while ENTRE_CROCHETS.search(texte):
            texte = ENTRE_CROCHETS.sub("", texte)
        return re.findall(r"[^\W\d_]{2,}", PAS_A_TRADUIRE.sub("", texte))

    return echappes


def test_rien_n_echappe_a_la_traduction(pseudo_langue, ouvrir):
    from tests import galerie

    for nom, w in ouvrir():
        for texte in galerie.textes(w):
            assert not pseudo_langue(texte), (nom, texte)


def test_rapport_entierement_traduit(pseudo_langue, tmp_path):
    from tests import galerie

    galerie.rechercher(tmp_path, Mode.OC_UV)
    page = (tmp_path / "resultats" / "oc-uv.html").read_text(encoding="utf-8")
    corps = re.sub(r"<style>.*?</style>|<code>.*?</code>", "", page, flags=re.S)
    for bout in re.findall(r">([^<]+)<", corps):
        assert not pseudo_langue(html.unescape(bout)), bout


def test_console_en_anglais(tmp_path, capsys):
    assert cli.main(["--langue", "en", "--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia",
                     "--mode", "oc-uv", "--duree", "rapide", "--sans-surveillant"]) == 0
    dit = capsys.readouterr().out
    assert "stable" in dit and not re.search(r"\b(le|la|les|des|réglages?|essais?|carte|avec|pour)\b", dit), dit


# ---------------------------------------------------------------- installateur
INSTALLATEUR = Path(__file__).resolve().parents[1] / "installateur"
# Identifiants de langue de Windows des fichiers fournis avec le dépôt (les autres viennent d'Inno Setup).
IDENTIFIANTS = {"ro": 0x0418, "el": 0x0408, "zh-Hant": 0x0404, "zh-Hans": 0x0804, "th": 0x041E, "vi": 0x042A,
                "id": 0x0421, "hi": 0x0439, "bn": 0x0845, "ur": 0x0420}


def lire_iss():
    return (INSTALLATEUR / "gpu-tuner.iss").read_text(encoding="utf-8-sig")


def lire_isl(nom):
    octets = (INSTALLATEUR / "langues" / f"{nom}.isl").read_bytes()
    assert octets.startswith(b"\xef\xbb\xbf"), nom  # Inno Setup lit alors toujours les accents correctement
    return dict(re.findall(r"(?m)^([A-Za-z0-9]+)=(.*?)\r?$", octets.decode("utf-8-sig")))


def test_installateur_dans_les_memes_langues_que_le_logiciel():
    iss = lire_iss()
    entrees = re.findall(r'(?m)^Name: "(\w+)"; MessagesFile: "([^"]+)"', iss)
    assert {c.replace("_", "-") for c, _ in entrees} == set(langue.LANGUES) and len(entrees) == len(langue.LANGUES)
    assert entrees[0][0] == langue.SECOURS  # la première sert quand Windows est dans une autre langue
    assert "\nShowLanguageDialog=no\n" in iss and "\nUsePreviousLanguage=no\n" in iss
    fournis = {c.replace("_", "-"): f.split("langues\\")[1] for c, f in entrees if "langues\\" in f}
    assert set(fournis) == set(IDENTIFIANTS)
    for code, fichier in fournis.items():
        d = lire_isl(fichier.removesuffix(".isl"))
        assert int(d["LanguageID"].strip().lstrip("$"), 16) == IDENTIFIANTS[code], fichier
        assert (d.get("RightToLeft", "no").strip() == "yes") == langue.LANGUES[code].droite_a_gauche, fichier


def test_installateur_textes_traduits():
    iss = lire_iss()
    messages = iss.split("\n[CustomMessages]\n", 1)[1].split("\n[", 1)[0]
    lus = {tuple(x.split("=", 1)[0].split(".")): x.split("=", 1)[1] for x in messages.splitlines() if x.strip()}
    noms = {nom for _, nom in lus}
    assert noms == set(re.findall(r"\{cm:(\w+)\}", iss.split("\n[Files]\n", 1)[1]))  # aucun texte oublié ni inutile
    for code in langue.LANGUES:
        for nom in noms:
            texte = lus[code.replace("-", "_"), nom]
            assert texte.strip() and (code == "fr" or texte != lus["fr", nom]), (code, nom)
            if nom in ("TestsAvances", "TesterMonPC"):  # noms de raccourcis : aucun caractère interdit par Windows
                assert not re.search(r'[\\/:*?"<>|]', texte), (code, texte)
            if nom == "OutilsDeTest":
                assert all(o in texte for o in ("FurMark 2", "Blender Benchmark", "SuperTuxKart")), code


def test_installateur_langues_ecrites_ici():
    """Hindi, bengali et ourdou sont écrits pour ce projet : mêmes messages, et les mêmes valeurs que les autres."""
    modele = lire_isl("Greek")  # complet, à jour pour Inno Setup 6.5 et plus
    ecrites = {nom: lire_isl(nom) for nom in ("Hindi", "Bengali", "Urdu")}
    options = {"DialogFontName", "WelcomeFontName", "RightToLeft"}
    assert len({frozenset(set(d) - options) for d in ecrites.values()}) == 1
    valeurs = re.compile(r"%\d|\[\w+(?:/ver)?\]")
    for nom, d in ecrites.items():
        for cle, texte in d.items():
            if cle in options or cle.startswith("Language"):
                continue
            assert cle in modele, (nom, cle)
            assert sorted(set(valeurs.findall(texte))) == sorted(set(valeurs.findall(modele[cle]))), (nom, cle)
