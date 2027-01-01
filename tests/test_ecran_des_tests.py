"""Écran où s'affichent les tests (demande de l'utilisateur, 31/12/2026) : lecture des écrans, fenêtres déplacées, menu de
l'onglet « Options ». Windows est imité ; le vrai est dans `test_vrai_windows.py`."""

from __future__ import annotations

import ctypes
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from gpu_tuner.outils import fenetres
from gpu_tuner.outils.fenetres import DEPLACER, Fenetres, Placeur, position, sur_ecran
from gpu_tuner.outils.processus import Groupe
from gpu_tuner.systeme import ecrans, options
from gpu_tuner.systeme.ecrans import Ecran
from tests.test_accueil import app  # noqa: F401
from tests.test_recherche_reelle import arguments, preparer

GAUCHE = Ecran("gauche", (0, 0, 2560, 1440), (0, 0, 2560, 1400), True, "NVIDIA GeForce RTX 5070", "LG ULTRAGEAR")
DROITE = Ecran("droite", (2560, 0, 4480, 1080), (2560, 0, 4480, 1040), False, "AMD Radeon(TM) Graphics",
               "Écran Plug-and-Play générique")

CARACTERE = ctypes.sizeof(ctypes.c_wchar)  # 2 octets sous Windows, 4 ailleurs


# ---------------------------------------------------------------- lecture des écrans
class User32:
    """Deux cartes (trois sorties), deux écrans ; Windows donne le principal en dernier."""

    def __init__(self, sans_identifiant: bool = False) -> None:
        self.sans_identifiant, self.contextes = sans_identifiant, []
        self.noms = {"GAUCHE": " LG ULTRAGEAR ", "droite": "", "ailleurs": None}  # par identifiant ; None : refusé
        self.codes = [122, 0]  # un écran vient d'être branché : il faut redemander
        self.sorties = [(r"\\.\DISPLAY1", "NVIDIA GeForce RTX 5070"), (r"\\.\DISPLAY2", "NVIDIA GeForce RTX 5070"),
                        (r"\\.\DISPLAY5", "AMD Radeon(TM) Graphics")]
        self.moniteurs = {11: (DROITE, r"\\.\DISPLAY5"), 12: (GAUCHE, r"\\.\DISPLAY1")}

        def enumerer(_dc, _zone, rappel, donnee):
            return all(rappel(m, None, None, donnee) for m in (*self.moniteurs, 13))  # le 13 vient d'être débranché

        def information(moniteur, adresse):
            if moniteur not in self.moniteurs:
                return 0
            i = ctypes.cast(adresse, ctypes.POINTER(ecrans.MONITORINFOEXW)).contents
            assert i.cbSize == ctypes.sizeof(ecrans.MONITORINFOEXW) == 40 + 32 * CARACTERE
            e, i.szDevice = self.moniteurs[moniteur]
            i.rcMonitor, i.rcWork = ecrans.RECT(*e.zone), ecrans.RECT(*e.utile)
            i.dwFlags = int(e.principal)
            return 1

        def peripheriques(nom, rang, adresse, drapeaux):
            d = ctypes.cast(adresse, ctypes.POINTER(ecrans.DISPLAY_DEVICEW)).contents
            assert d.cb == ctypes.sizeof(ecrans.DISPLAY_DEVICEW) == 8 + 416 * CARACTERE
            if nom is None:
                if rang >= len(self.sorties):
                    return 0
                d.DeviceName, d.DeviceString = self.sorties[rang]
                return 1
            assert (rang, drapeaux) == (0, 1)
            if self.sans_identifiant:
                return 0
            d.DeviceID = next(e.id for e, sortie in self.moniteurs.values() if sortie == nom)
            d.DeviceString = "Écran Plug-and-Play générique"
            return 1

        def tailles(drapeaux, chemins, modes):
            assert drapeaux == 2
            for adresse, n in ((chemins, 5), (modes, 7)):  # Windows annonce plus que ce qu'il donnera
                ctypes.cast(adresse, ctypes.POINTER(ctypes.c_uint32)).contents.value = n
            return 0

        def chemins_actifs(drapeaux, n_chemins, chemins, n_modes, modes, _topologie):
            assert (drapeaux, ctypes.sizeof(chemins), ctypes.sizeof(modes)) == (2, 5 * 72, 7 * 64)
            ctypes.cast(n_chemins, ctypes.POINTER(ctypes.c_uint32)).contents.value = len(self.noms)
            for rang in range(len(self.noms)):
                chemins[rang].carte, chemins[rang].ecran = ecrans.LUID(8, 9), 40 + rang
            return self.codes.pop(0)

        def nom_de_l_ecran(adresse):
            n = ctypes.cast(adresse, ctypes.POINTER(ecrans.DISPLAYCONFIG_TARGET_DEVICE_NAME)).contents
            assert (n.type, n.size, n.carte.bas, n.carte.haut) == (2, 36 + 192 * CARACTERE, 8, 9)
            n.chemin, nom = list(self.noms.items())[n.ecran - 40]
            n.nom = nom or ""
            return 0 if nom is not None else 31

        def contexte(valeur):
            self.contextes.append(valeur)
            return 7

        # De vraies fonctions, pas des méthodes : comme avec ctypes, on y pose `argtypes`.
        self.EnumDisplayMonitors, self.GetMonitorInfoW = enumerer, information
        self.EnumDisplayDevicesW, self.SetThreadDpiAwarenessContext = peripheriques, contexte
        self.GetDisplayConfigBufferSizes, self.QueryDisplayConfig = tailles, chemins_actifs
        self.DisplayConfigGetDeviceInfo = nom_de_l_ecran


def test_lire_les_ecrans():
    u = User32()
    assert ecrans.lire(u) == [GAUCHE, DROITE]  # le principal d'abord
    assert u.contextes == [ecrans.VRAIS_PIXELS, 7]  # puis comme avant
    assert [e.id for e in ecrans.lire(User32(sans_identifiant=True))] == [r"\\.\DISPLAY1", r"\\.\DISPLAY5"]


@pytest.mark.parametrize("panne", ["refus", "toujours trop petit", "tailles refusées", "fonction absente"])
def test_nom_illisible_les_ecrans_sont_lus_quand_meme(panne):
    u = User32()
    u.codes = {"refus": [5], "toujours trop petit": [122] * 3}.get(panne, [])
    if panne == "tailles refusées":
        u.GetDisplayConfigBufferSizes = lambda *a: 50
    if panne == "fonction absente":
        del u.GetDisplayConfigBufferSizes
    lus = ecrans.lire(u)
    assert lus == [replace(GAUCHE, nom="Écran Plug-and-Play générique"), DROITE] and u.codes == []


def test_vieux_windows_ou_pas_windows():
    u = User32()
    del u.SetThreadDpiAwarenessContext
    assert len(ecrans.lire(u)) == 2
    assert ecrans.lire(SimpleNamespace()) == []


def test_choix_garde_et_ecran_debranche(tmp_path):
    lus = []

    def lire():
        lus.append(1)
        return [GAUCHE, DROITE]

    assert ecrans.choisi(tmp_path, lire) is None and not lus  # rien de choisi : Windows n'est pas interrogé
    options.garder(tmp_path, compter_puce_integree=True)
    ecrans.garder(tmp_path, "droite")
    assert ecrans.choisi(tmp_path, lire) == DROITE and ecrans.choisi(tmp_path, lambda: [GAUCHE]) is None
    assert options.lire(tmp_path, "compter_puce_integree")  # les autres choix restent
    options.garder(tmp_path, ecran_tests=True)  # fichier abîmé
    assert ecrans.choisi(tmp_path, lire) is None


# ---------------------------------------------------------------- fenêtres déplacées
def test_position():
    assert position((100, 100, 1380, 820), GAUCHE) is None  # déjà sur le bon écran
    assert position((100, 100, 1380, 820), DROITE) == (2560 + (1920 - 1280) // 2, (1040 - 720) // 2)
    assert position((0, 0, 2576, 1479), DROITE) == (2560, 0)  # plus grande que l'écran : barre de titre visible
    assert position((2560, 0, 3000, 400), GAUCHE) == ((2560 - 440) // 2, 500)
    a_gauche = Ecran("x", (-1920, -200, 0, 880), (-1920, -200, 0, 840))
    assert position((0, 0, 1000, 500), a_gauche) == (-1920 + 460, -200 + 270)


class Bureau:
    """Fenêtres : numéro -> [programme, titre du Terminal, zone]."""

    def __init__(self) -> None:
        self.f: dict[int, list] = {1: [500, "", (0, 0, 400, 300)], 2: [600, "C:\\outil.exe", (0, 0, 400, 300)]}
        self.deplacees: list[tuple[int, int, int]] = []

    def ouvertes(self):
        return list(self.f)

    def programme(self, f):
        return self.f[f][0]

    def terminal(self, f):
        return self.f[f][1]

    def zone(self, f):
        return self.f[f][2]

    def deplacer(self, f, x, y):
        self.deplacees.append((f, x, y))
        g, h, d, b = self.f[f][2]
        self.f[f][2] = (x, y, x + d - g, y + b - h)


def test_seulement_les_nouvelles_fenetres_de_l_outil():
    b = Bureau()
    p = Placeur(DROITE, "C:\\Program Files\\Outil.EXE" if Path("a\\b").name == "b" else "/x/Outil.EXE", b)

    def a_l_outil(pid):
        return pid in (500, 501)

    p.passer(0.0, a_l_outil)
    assert b.deplacees == []  # ouvertes avant l'outil, même par lui
    b.f |= {3: [501, "", (0, 0, 1280, 720)], 4: [900, "", (0, 0, 500, 500)],
            5: [901, "C:\\outils\\outil.exe", (10, 10, 810, 610)], 6: [901, "PowerShell", (0, 0, 9, 9)]}
    p.passer(1.0, a_l_outil)
    assert [f for f, _, _ in b.deplacees] == [3, 5]  # la fenêtre de l'outil, et sa console dans le Terminal
    p.passer(1.1, a_l_outil)
    assert len(b.deplacees) == 2


def test_l_utilisateur_peut_la_remettre_ailleurs():
    b = Bureau()
    p = Placeur(DROITE, "outil.exe", b)
    b.f[3] = [500, "", (0, 0, 100, 100)]
    p.passer(10.0, lambda pid: pid == 500)
    b.f[3][2] = (0, 0, 100, 100)  # l'outil la recentre juste après l'avoir ouverte
    p.passer(12.0, lambda pid: pid == 500)
    assert len(b.deplacees) == 2
    b.f[3][2] = (0, 0, 100, 100)  # plus tard, c'est quelqu'un
    p.passer(14.0, lambda pid: pid == 500)
    assert len(b.deplacees) == 2


class Processus:
    pid = 500

    def __init__(self) -> None:
        self.code = None

    def poll(self):
        return self.code


def attendre(condition, secondes=10.0):
    fin = time.monotonic() + secondes
    while not condition() and time.monotonic() < fin:
        time.sleep(0.01)
    return condition()


def test_lanceur_deplace_puis_s_arrete_avec_l_outil(monkeypatch):
    monkeypatch.setattr(fenetres, "PAS_S", 0.005)
    b, p, recus = Bureau(), Processus(), []

    def lanceur(*a):
        recus.append(a)
        b.f[3] = [500, "", (0, 0, 640, 360)]
        return p

    assert sur_ecran(lanceur, lambda: DROITE, lambda: b)(["outil.exe"], Path("."), None, None, False) is p
    assert recus == [(["outil.exe"], Path("."), None, None, False)] and attendre(lambda: b.deplacees)
    fils = [t for t in fenetres.threading.enumerate() if t.name == "ecran-des-tests"]
    p.code = 0
    for t in fils:
        t.join(5)
        assert not t.is_alive()


def test_ecran_change_pendant_un_test(monkeypatch):
    """La fenêtre ouverte y va aussitôt, même si Windows avait choisi au départ et si elle est ouverte depuis longtemps."""
    monkeypatch.setattr(fenetres, "PAS_S", 0.005)
    monkeypatch.setattr(fenetres, "PAS_LENT_S", 0.005)
    monkeypatch.setattr(fenetres, "RELIRE_S", 0.01)
    monkeypatch.setattr(fenetres, "SUIVI_S", 0.2)
    b, p, choix, lus = Bureau(), Processus(), [""], []

    def choisi():
        lus.append(choix[0])
        return {"droite": DROITE, "gauche": GAUCHE}.get(choix[0])

    def lanceur(*a):
        b.f[3] = [500, "", (0, 0, 640, 360)]
        return p

    sur_ecran(lanceur, choisi, lambda: b, lambda: choix[0])(["outil.exe"], Path("."), None, None, False)
    time.sleep(0.3)
    assert b.deplacees == [] and lus == [""]  # rien de choisi : rien ne bouge, et Windows n'est pas interrogé sans cesse
    choix[0] = "droite"
    assert attendre(lambda: len(b.deplacees) == 1) and b.f[3][2][0] >= 2560
    time.sleep(0.3)
    b.f[3][2] = (0, 0, 640, 360)  # remise ailleurs à la main : elle y reste
    time.sleep(0.1)
    assert len(b.deplacees) == 1 and lus == ["", "droite"]
    b.f[3][2] = (2600, 0, 3240, 360)
    choix[0] = "gauche"
    assert attendre(lambda: len(b.deplacees) == 2) and b.f[3][2][0] < 2560
    choix[0] = ""
    assert attendre(lambda: lus[-1] == "")
    time.sleep(0.05)
    assert len(b.deplacees) == 2 and {f for f, _, _ in b.deplacees} == {3}  # « Automatique » : elle reste là
    fils = [t for t in fenetres.threading.enumerate() if t.name == "ecran-des-tests"]
    p.code = 0
    for t in fils:
        t.join(5)
        assert not t.is_alive()


@pytest.mark.parametrize("panne", ["rien de choisi", "écrans illisibles", "bureau illisible"])
def test_une_panne_n_empeche_jamais_un_test(panne):
    def choisi():
        if panne == "écrans illisibles":
            raise OSError("refusé")
        return None if panne == "rien de choisi" else DROITE

    def bureau():
        raise AttributeError("pas Windows")

    p, avant = Processus(), fenetres.threading.active_count()
    assert sur_ecran(lambda *a: p, choisi, bureau)(["outil.exe"], Path("."), None, None, False) is p
    assert fenetres.threading.active_count() == avant


def test_fenetres_de_windows():
    """Les fonctions de Windows reçoivent ce qu'elles attendent."""
    bureau = {21: ("Autre", "Jeu"), 22: (fenetres.TERMINAL, "C:\\outil.exe"), 23: ("Autre", "cachée"), 24: ("Autre", "réduite")}
    appels = []

    def enumerer(rappel, donnee):
        return all(rappel(f, donnee) for f in bureau)

    def texte(rang):
        def lire(f, tampon, taille):
            tampon.value = bureau[f][rang]
            return len(tampon.value)
        return lire

    def programme(f, adresse):
        ctypes.cast(adresse, ctypes.POINTER(ctypes.c_uint32)).contents.value = 500 + f
        return 1

    def rectangle(f, adresse):
        ctypes.cast(adresse, ctypes.POINTER(ecrans.RECT))[0] = ecrans.RECT(-5, 6, 7, 8)
        return f == 21

    w = Fenetres(SimpleNamespace(
        EnumWindows=enumerer, IsWindowVisible=lambda f: f != 23, IsIconic=lambda f: f == 24,
        GetWindowThreadProcessId=programme, GetClassNameW=texte(0), GetWindowTextW=texte(1), GetWindowRect=rectangle,
        SetWindowPos=lambda *a: appels.append(a)))
    assert w.ouvertes() == [21, 22] and w.programme(21) == 521
    assert w.terminal(21) == "" and w.terminal(22) == "C:\\outil.exe"
    assert w.zone(21) == (-5, 6, 7, 8) and w.zone(22) is None
    w.deplacer(21, 3, 4)
    assert appels == [(21, None, 3, 4, 0, 0, DEPLACER)]


def test_programmes_ouverts_par_l_outil():
    class Noyau:
        def __init__(self):
            self.fermes = []

            def ouvrir(droits, _heriter, pid):
                assert droits == 0x1000
                return pid * 10 if pid != 9 else None

            def dedans(programme, _job, adresse):
                ctypes.cast(adresse, ctypes.POINTER(ctypes.c_int32)).contents.value = programme.value == 70
                return 1

            self.CreateJobObjectW = lambda *a: 5
            self.OpenProcess, self.IsProcessInJob = ouvrir, dedans
            self.SetInformationJobObject = self.AssignProcessToJobObject = self.TerminateJobObject = lambda *a: 1
            self.CloseHandle = lambda h: self.fermes.append(h.value)

    k = Noyau()
    g = Groupe(SimpleNamespace(_handle=1), k)
    assert [g.contient(pid) for pid in (7, 8, 9, 0)] == [True, False, False, False] and k.fermes == [70, 80]
    g.fermer()
    assert not g.contient(7)
    assert not Groupe(SimpleNamespace(_handle=1), SimpleNamespace()).contient(7)  # pas Windows


def test_la_recherche_passe_par_l_ecran_choisi(tmp_path, monkeypatch):
    from gpu_tuner.interface import materiel as reel

    _, outils, m = preparer(tmp_path)
    m.ecrans = lambda: [GAUCHE, DROITE]
    vus = []

    def espion(lanceur, choisi, voulu):
        vus.extend([choisi, voulu])
        return lanceur

    monkeypatch.setattr(reel, "sur_ecran", espion)
    dossier = tmp_path / "materiel"
    dossier.mkdir(exist_ok=True)
    monkeypatch.setattr(reel.ARRET, "is_set", lambda: False)
    a = SimpleNamespace(furmark=None, blender=None, memtest=None, jeu=None)
    reel._banc(reel._chemins(a), dossier, None, "carte", m)
    assert vus[0]() is None and vus[1]() == ""
    ecrans.garder(dossier, "droite")
    assert vus[0]() == DROITE and vus[1]() == "droite" and arguments(outils)  # relu à chaque lancement


# ---------------------------------------------------------------- menu de l'onglet « Options »
def ouvrir(tmp_path, lire):
    from gpu_tuner.interface.accueil import FenetreAccueil

    return FenetreAccueil(tmp_path, confirmer=lambda t: True, informer=lambda t, x: None, ecrans=lire)


def test_menu_des_ecrans(app, tmp_path):  # noqa: F811
    from gpu_tuner.interface.cartes import CarteDemo

    principal = replace(GAUCHE, puce=CarteDemo(tmp_path).identifier().nom)
    branches = [principal, DROITE]
    f = ouvrir(tmp_path, lambda: list(branches))
    f.show()
    f.onglets.setCurrentWidget(f._defil[f.page_options])
    p = f.panneau_ecrans
    assert p.isVisible() and not p.zone.isVisible() and p.b_ouvrir.text().startswith("Automatique (Windows choisit)")
    p.b_ouvrir.click()
    textes = [c.text().replace("\u2066", "").replace("\u2069", "") for c in p.cases]
    assert p.zone.isVisible() and len(textes) == 3 and p.cases[0].isChecked()
    assert textes[1:] == ["LG ULTRAGEAR", "Écran Plug-and-Play générique"]  # le nom de Windows, et rien d'autre

    p.cases[2].click()
    assert [c.isChecked() for c in p.cases] == [False, False, True] and ecrans.voulu(tmp_path) == "droite"
    assert "Plug-and-Play" in p.b_ouvrir.text() and "AMD Radeon(TM) Graphics" in p.etat.text()  # pas la carte réglée
    p.cases[2].click()  # encore : toujours une case cochée, et une seule
    assert [c.isChecked() for c in p.cases] == [False, False, True]
    p.cases[1].click()
    assert ecrans.voulu(tmp_path) == "gauche" and p.etat.isHidden()
    assert p.repere.isVisible() and "Les tests s'afficheront ici" in p.texte_repere.text()
    assert "LG ULTRAGEAR" in p.texte_repere.text()

    branches.remove(principal)
    p.afficher()  # débranché : dit, et le choix est gardé pour quand il reviendra
    assert p.cases[0].isChecked() and "plus branché" in p.etat.text() and ecrans.voulu(tmp_path) == "gauche"
    branches.insert(0, principal)
    f.changer_langue("en")
    try:
        p = f.panneau_ecrans
        app.processEvents()
        assert p.zone.isVisible() and p.cases[1].isChecked() and p.cases[0].text().startswith("Automatic")
    finally:
        f.changer_langue("fr")
    f.panneau_ecrans.cases[0].click()
    assert ecrans.voulu(tmp_path) == "" and not f.panneau_ecrans.repere.isVisible()
    f.close()


def test_noms_des_ecrans(app, tmp_path):  # noqa: F811
    from gpu_tuner.interface.ecrans import noms_ecrans

    a, b, sans, autre = GAUCHE, replace(GAUCHE, id="b"), replace(DROITE, nom=""), replace(DROITE, nom="A & B")
    assert noms_ecrans([a, sans, b, autre]) == ["LG ULTRAGEAR (1)", "Écran 2", "LG ULTRAGEAR (2)", "A & B"]
    f = ouvrir(tmp_path, lambda: [a, autre])
    assert "A && B" in f.panneau_ecrans.cases[2].text()  # un seul « & » disparaîtrait dans une case
    f.panneau_ecrans.choisir(2)
    f.panneau_ecrans.montrer("A & B", a)
    assert "A & B" in f.panneau_ecrans.texte_repere.text()
    f.close()


def test_menu_sur_l_ecran_de_recherche(app, tmp_path, monkeypatch):  # noqa: F811
    from gpu_tuner.modeles import Mode

    f = ouvrir(tmp_path, lambda: [GAUCHE, DROITE])
    f.show()
    f.panneau_ecrans.ouvrir(True)
    p = f.panneau_ecrans_recherche
    assert p.isHidden()
    f._ouvrir_page_recherche(Mode.OC, "essai")
    assert p.isVisible() and not p.zone.isVisible() and not f.onglets.tabBar().isEnabled()
    monkeypatch.setattr(f, "_en_cours", lambda: True)
    monkeypatch.setattr(f, "_identifier", lambda: pytest.fail("la carte ne doit pas être interrogée pendant les tests"))
    p.b_ouvrir.click()
    p.cases[2].click()
    assert "AMD Radeon(TM) Graphics" in p.etat.text()  # branché sur une autre puce : dit quand même
    monkeypatch.undo()
    assert ecrans.voulu(tmp_path) == "droite" and p.cases[2].isChecked() and p.zone.isVisible()
    assert f.panneau_ecrans.cases[2].isChecked()  # celui de l'onglet « Options » suit
    f._fermer_page_recherche()
    p.afficher()  # écran branché après la fin
    assert p.isHidden()
    f._ouvrir_page_recherche(Mode.OC, "essai")
    assert p.isVisible() and not p.zone.isVisible() and p.cases[2].isChecked()
    f._fermer_page_recherche()
    f.close()


def test_debranche_au_moment_du_clic(app, tmp_path):  # noqa: F811
    branches = [GAUCHE, DROITE]
    f = ouvrir(tmp_path, lambda: list(branches))
    branches.remove(DROITE)
    f.panneau_ecrans.choisir(2)
    assert f.panneau_ecrans.cases[0].isChecked() and not f.panneau_ecrans.repere.isVisible()
    f.close()


def test_repere_se_referme_tout_seul(app, tmp_path, monkeypatch):  # noqa: F811
    from gpu_tuner.interface import ecrans as menu

    monkeypatch.setattr(menu, "REPERE_MS", 20)
    f = ouvrir(tmp_path, lambda: [GAUCHE])
    f.show()
    f.panneau_ecrans.choisir(1)
    fin = time.monotonic() + 5
    while f.panneau_ecrans.repere.isVisible() and time.monotonic() < fin:
        app.processEvents()
    assert not f.panneau_ecrans.repere.isVisible()
    f.close()


def test_pas_de_menu_sans_ecran_lu(app, tmp_path):  # noqa: F811
    for lire in (None, lambda: []):
        f = ouvrir(tmp_path, lire)
        f.show()
        f.onglets.setCurrentWidget(f._defil[f.page_options])
        assert f.panneau_ecrans.isHidden()
        f.close()


def test_disque_plein(app, tmp_path, monkeypatch):  # noqa: F811
    f = ouvrir(tmp_path, lambda: [GAUCHE, DROITE])

    def plein(*a, **k):
        raise OSError("disque plein")

    monkeypatch.setattr(options, "ecrire_json", plein)
    f.panneau_ecrans.choisir(2)
    assert f.panneau_ecrans.cases[0].isChecked() and ecrans.voulu(tmp_path) == ""
    f.close()
