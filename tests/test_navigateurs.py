"""Navigateurs sur la puce du processeur tant que le logiciel est ouvert, puis tout comme avant. Faux registre ; le vrai est
essayé par `test_vrai_windows.py` sur les machines de GitHub."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from gpu_tuner.interface import cli, gui, materiel
from gpu_tuner.systeme import navigateurs, options, puces_integrees
from gpu_tuner.systeme.navigateurs import (
    MACHINE,
    PREFERENCES,
    UTILISATEUR,
    Navigateurs,
    avec_puce,
    remettre,
    trouver,
)
from tests.test_accueil import app  # noqa: F401

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
FIREFOX = r"C:\Users\moi\AppData\Local\Mozilla Firefox\firefox.exe"
PUCE = "GpuPreference=1;"


class FauxRegistre:
    def __init__(self, clients=None, preferences=None) -> None:
        self.clients = clients if clients is not None else {
            MACHINE: {"Google Chrome": f'"{CHROME}"'}, UTILISATEUR: {"Firefox-308046B0AF4A39CB": f'"{FIREFOX}" -url'}}
        self.preferences = dict(preferences or {})
        self.panne = ""

    def sous_cles(self, racine, cle):
        assert cle == navigateurs.CLIENTS
        return list(self.clients.get(racine, {}))

    def lire(self, racine, cle, nom):
        if cle == PREFERENCES:
            assert racine == UTILISATEUR
            return self.preferences.get(nom)
        assert nom == "" and cle.endswith(r"\shell\open\command")
        return self.clients[racine][cle.split("\\")[3]]

    def ecrire(self, programme, texte):
        if self.panne == programme:
            raise PermissionError("refusé")
        self.preferences[programme] = texte

    def effacer(self, programme):
        if self.panne == programme:
            raise PermissionError("refusé")
        del self.preferences[programme]


def nav(dossier, registre, puces=((0, 1),), **k) -> Navigateurs:
    return Navigateurs(dossier, registre=registre, puces=lambda: puces, existe=lambda p: True, **k)


@pytest.mark.parametrize("commande,trouve", [
    (f'"{CHROME}"', [CHROME]), (CHROME, [CHROME]), (f"{CHROME} --x y.exe", [CHROME]),
    (r"C:\Opera\Launcher.exe", [r"C:\Opera\opera.exe"]), (r"C:\Program Files\Internet Explorer\iexplore.exe", []),
    (r'"\\serveur\partage\chrome.exe"', []), (r'"\\?\C:\chrome.exe"', []), ("chrome.exe", []), (r'"C:\x\chrome.bat"', []),
    (None, []), (7, []), ("", []),
])
def test_programme_d_un_navigateur(commande, trouve):
    assert trouver(FauxRegistre({MACHINE: {"X": commande}}), lambda p: True) == trouve


def test_navigateurs_presents_une_seule_fois():
    r = FauxRegistre({MACHINE: {"A": CHROME, "B": FIREFOX}, UTILISATEUR: {"A": CHROME.upper()}})
    assert trouver(r, lambda p: p != FIREFOX) == [CHROME]


@pytest.mark.parametrize("ancien,nouveau", [
    (None, PUCE), ("", PUCE), ("GpuPreference=2;", PUCE), ("AutoHDREnable=1;GpuPreference=0;", "AutoHDREnable=1;" + PUCE),
    ("gpupreference=2;SwapEffectUpgradeEnable=0;", "SwapEffectUpgradeEnable=0;" + PUCE)])
def test_autres_reglages_du_meme_texte_gardes(ancien, nouveau):
    assert avec_puce(ancien) == nouveau


@pytest.mark.parametrize("depart", [{}, {CHROME: "AutoHDREnable=1;GpuPreference=2;"}, {CHROME: PUCE}, {"jeu.exe": "x"}])
def test_regles_puis_remis_exactement(tmp_path, depart):
    r = FauxRegistre(preferences=depart)
    n = nav(tmp_path, r)
    assert n.choisir(True) and n.voulu() and n.regles == ["Google Chrome", "Firefox"]
    assert PUCE in r.preferences[CHROME] and r.preferences[FIREFOX] == PUCE
    n.fermeture()
    assert r.preferences == depart and not (tmp_path / navigateurs.FICHIER).exists()
    assert n.voulu()  # la case reste cochée pour la prochaine ouverture


def test_plantage_puis_reouverture_garde_la_vraie_ancienne_valeur(tmp_path):
    depart = {CHROME: "GpuPreference=2;"}
    r = FauxRegistre(preferences=depart)
    nav(tmp_path, r).choisir(True)  # puis le PC plante : jamais fermé
    suivant = nav(tmp_path, r)
    suivant.ouverture()
    suivant.fermeture()
    assert r.preferences == depart


def test_plantage_puis_case_decochee_ailleurs(tmp_path):
    r = FauxRegistre()
    nav(tmp_path, r).choisir(True)
    options.garder(tmp_path, **{navigateurs.CLE: False})
    nav(tmp_path, r).ouverture()
    assert r.preferences == {}


def test_plantage_entre_la_note_et_l_ecriture(tmp_path):
    r = FauxRegistre(preferences={CHROME: "GpuPreference=2;"})
    (tmp_path / navigateurs.FICHIER).write_text(json.dumps(
        {"proprietaire": "x", "avant": {CHROME: "GpuPreference=2;", FIREFOX: None}}), encoding="utf-8")
    assert remettre(tmp_path, r) and r.preferences == {CHROME: "GpuPreference=2;"}


def test_choix_change_par_l_utilisateur_jamais_ecrase(tmp_path):
    r = FauxRegistre()
    n = nav(tmp_path, r)
    n.choisir(True)
    r.preferences[CHROME] = "GpuPreference=2;"
    n.fermeture()
    assert r.preferences == {CHROME: "GpuPreference=2;"}


def test_mise_a_jour_l_ancienne_fenetre_ne_rend_rien(tmp_path):
    r = FauxRegistre()
    ancienne, nouvelle = nav(tmp_path, r), nav(tmp_path, r)
    ancienne.choisir(True)
    nouvelle.ouverture()
    ancienne.fermeture()
    assert r.preferences == {CHROME: PUCE, FIREFOX: PUCE}
    nouvelle.fermeture()
    assert r.preferences == {}


def test_refus_de_windows_rien_ne_reste(tmp_path):
    r = FauxRegistre()
    r.panne = FIREFOX
    n = nav(tmp_path, r)
    assert not n.choisir(True) and not n.voulu() and n.raison and n.etat() == n.raison
    assert r.preferences == {}


def test_remise_impossible_retentee(tmp_path):
    r = FauxRegistre()
    nav(tmp_path, r).choisir(True)
    r.panne = CHROME
    assert not remettre(tmp_path, r) and r.preferences == {CHROME: PUCE}
    r.panne = ""
    assert remettre(tmp_path, r) and r.preferences == {}


def test_sans_puce_ou_sans_navigateur(tmp_path):
    r = FauxRegistre()
    n = nav(tmp_path, r, puces=())
    assert not n.choisir(True) and "BIOS" in n.raison and r.preferences == {} and not n.voulu()
    n = nav(tmp_path, FauxRegistre({}))
    assert not n.choisir(True) and "Aucun navigateur" in n.raison


def test_disque_plein(tmp_path, monkeypatch):
    def plein(*_):
        raise OSError("disque plein")
    r = FauxRegistre()
    monkeypatch.setattr(options, "ecrire_json", plein)
    assert not nav(tmp_path, r).choisir(True) and r.preferences == {}  # case non retenue : rien ne change
    monkeypatch.setattr(navigateurs, "ecrire_json", plein)
    assert not nav(tmp_path, r).choisir(True) and r.preferences == {}  # ancienne valeur impossible à noter


@pytest.mark.parametrize("texte", ["", "{abîmé", "[]", '{"avant": 3}', '{"avant": {"C:\\\\x.exe": 4}}'])
def test_note_abimee(tmp_path, texte):
    (tmp_path / navigateurs.FICHIER).write_text(texte, encoding="utf-8")
    r = FauxRegistre(preferences={CHROME: PUCE})
    assert remettre(tmp_path, r) and r.preferences == {CHROME: PUCE}


# ------------------------------------------------------------------ fenêtre, reprise automatique, désinstallation
def fenetre(tmp_path, r, puces=((0, 1),)):
    from gpu_tuner.interface.accueil import FenetreAccueil

    questions: list[str] = []
    messages: list[str] = []
    f = FenetreAccueil(tmp_path, confirmer=lambda t: questions.append(t) or False, choisir=lambda t, x, o: None,
                       informer=lambda t, x: messages.append(x), navigateurs=nav(tmp_path, r, puces=puces))
    return f, messages, questions


def test_case_de_la_fenetre(tmp_path, app):  # noqa: F811
    from gpu_tuner.modeles import Mode

    r = FauxRegistre()
    f, messages, questions = fenetre(tmp_path, r)
    f.lancer(Mode.UV)
    assert "navigateur" not in questions[-1]
    f.case_puce.click()
    f.case_navigateurs.click()
    assert "Google Chrome" in messages[-1] and "rouvrez-le" in messages[-1]
    assert not f.case_puce.isChecked() and not puces_integrees.compter(tmp_path)  # les deux se contredisent
    f._construire()  # la langue change
    assert f.case_navigateurs.isChecked() and "Firefox" in f.etat_navigateurs.text()
    f.lancer(Mode.UV)
    assert "rouvrez-le" in questions[-1]
    f.case_puce.click()
    assert not f.case_navigateurs.isChecked() and r.preferences == {}
    f.case_navigateurs.click()
    f.windows_ferme = True  # Windows redémarre pendant une recherche, qui reprendra toute seule
    f.rendre_navigateurs()
    assert r.preferences
    f.windows_ferme = False
    f.rendre_navigateurs()
    assert r.preferences == {}
    f.ouvrir_navigateurs()
    assert r.preferences


def test_case_refusee_sans_puce(tmp_path, app):  # noqa: F811
    f, messages, _ = fenetre(tmp_path, FauxRegistre(), puces=())
    f.case_navigateurs.click()
    assert not f.case_navigateurs.isChecked() and "BIOS" in messages[-1]


def test_pas_de_case_en_demonstration(tmp_path, app):  # noqa: F811
    from gpu_tuner.interface.accueil import FenetreAccueil

    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, choisir=lambda t, x, o: None, informer=lambda t, x: None)
    assert f.case_navigateurs.isHidden() and f.etat_navigateurs.isHidden()
    f.rendre_navigateurs()


def test_rendus_quand_le_logiciel_se_ferme():
    branches = {"commitDataRequest": [], "aboutToQuit": []}
    faux = SimpleNamespace(**{nom: SimpleNamespace(connect=lambda g, *_, x=liste: x.append(g))
                              for nom, liste in branches.items()})
    f = SimpleNamespace(fin_de_windows="fin", rendre_navigateurs="rendre")
    gui.prevenir_avant_l_extinction(faux, f)
    assert branches == {"commitDataRequest": ["fin"], "aboutToQuit": ["fin", "rendre"]}


def test_rendus_a_la_fin_d_une_reprise_automatique(tmp_path, monkeypatch):
    r = FauxRegistre()
    monkeypatch.setattr(navigateurs, "Registre", lambda: r)
    d = materiel.dossier_materiel(tmp_path)
    d.mkdir(parents=True)
    nav(d, r).choisir(True)
    m = materiel.Materiel(taches=lambda a: 0)
    materiel.reprendre_automatique(SimpleNamespace(), tmp_path, m)
    assert r.preferences == {}


def test_rendus_a_la_desinstallation(tmp_path, monkeypatch):
    r = FauxRegistre()
    monkeypatch.setattr(navigateurs, "Registre", lambda: r)
    d = tmp_path / "materiel"
    d.mkdir()
    nav(d, r).choisir(True)
    assert cli.main(["--dossier", str(tmp_path), "desinstallation"]) == 0
    assert r.preferences == {}
