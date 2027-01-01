"""Ce que Gpu-auto-tweak demande à Windows, essayé sur un vrai Windows (machines de GitHub : ni carte graphique, ni outil
de test, rien n'est installé). Partout ailleurs ces tests sont sautés, et les autres fichiers imitent Windows.

Reste à tester sur le PC : tout ce qui touche la carte, les outils de test et l'extinction."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import textwrap
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from gpu_tuner import ventilation
from gpu_tuner.installation.reseau import SignaturesWindows
from gpu_tuner.journal import lire_journal
from gpu_tuner.outils import fenetres
from gpu_tuner.outils.processus import fermer, lancer_reel
from gpu_tuner.securite import ventilateurs
from gpu_tuner.systeme import (
    commandes,
    compteurs_gpu,
    ecrans,
    navigateurs,
    puces_integrees,
    reprise_auto,
    tache_demarrage,
    verrou,
    windows,
)
from tests.programme_ventilateurs import CarteEssai, construire

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="vrai Windows seulement")
RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def reglages_de_tout_le_monde(monkeypatch):
    """Un Windows de particulier refuse les scripts PowerShell ; les machines de GitHub les acceptent."""
    monkeypatch.setenv("PSExecutionPolicyPreference", "Restricted")


def python(code: str) -> list[str]:
    return [sys.executable, "-c", textwrap.dedent(code)]


def lancer_python(code: str, *arguments: str, env: dict[str, str] | None = None, **k) -> subprocess.Popen:
    return subprocess.Popen([*python(code), *arguments], cwd=RACINE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                            env={**os.environ, **(env or {}), "PYTHONIOENCODING": "utf-8"}, **k)


def attendre(condition, secondes: float = 30.0) -> bool:
    fin = time.monotonic() + secondes
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.05)
    return False


def vivant(pid: int) -> bool:
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.OpenProcess(0x00100000, False, pid))  # SYNCHRONIZE
    if not h:
        return False
    fini = k.WaitForSingleObject(h, 0) == 0
    k.CloseHandle(h)
    return not fini


# ---------------------------------------------------------------- programmes et commandes de Windows
def test_programmes_de_windows_trouves():
    for nom in commandes.PROGRAMMES:
        assert Path(commandes.complete([nom])[0]).is_file(), nom


def test_etat_du_poste():
    s = windows.SystemeWindows()
    e = s.etat()
    assert e.administrateur and e.sur_secteur and not e.portable
    assert e.logiciels_en_conflit == () and e.acces_a_distance == ()
    assert "python.exe" in [n.lower() for n in windows.processus_ouverts(windows.executer_reel(["tasklist", "/fo", "csv",
                                                                                                "/nh"]))]
    assert s.entree_clavier_souris_depuis(time.monotonic() - 1e6) in (True, False)
    assert s.arret_anormal_avant_demarrage() in (True, False)


def test_journal_d_evenements():
    sortie = windows.executer_reel(commandes.powershell(windows.script_evenements(90 * 86400)))
    evenements = json.loads(sortie)  # toujours une liste, même vide
    assert isinstance(evenements, list)
    assert len(windows.analyser_evenements(sortie)) == len(evenements)


def test_puces_graphiques_vues_par_windows():
    """DXCore appelé pour de vrai : une erreur d'ordre des fonctions ou d'identifiant se verrait ici. Ces machines n'ont
    que le rendu de secours de Windows, donc aucune puce de processeur à ignorer."""
    puces = puces_integrees.lire()
    assert puces and all(isinstance(x.luid[1], int) and x.luid != (0, 0) for x in puces)
    assert puces_integrees.integrees() == frozenset(x.luid for x in puces if x.materielle and x.integree)


def test_navigateurs_regles_puis_remis(tmp_path):
    """Vrai registre : navigateurs installés sur ces machines, valeur écrite puis remise exactement comme avant."""
    r = navigateurs.Registre()
    programmes = navigateurs.trouver(r)
    assert "Microsoft Edge" in [navigateurs.nom_affiche(p) for p in programmes]

    def lire():
        return {p: r.lire(navigateurs.UTILISATEUR, navigateurs.PREFERENCES, p) for p in programmes}
    depart = lire()
    n = navigateurs.Navigateurs(tmp_path, puces=lambda: {(0, 1)})
    r.ecrire(programmes[0], "AutoHDREnable=1;GpuPreference=2;")
    try:
        assert n.choisir(True) and all("GpuPreference=1;" in v for v in lire().values())
        n.fermeture()
        assert lire() == {**depart, programmes[0]: "AutoHDREnable=1;GpuPreference=2;"}
    finally:
        r.effacer(programmes[0]) if depart[programmes[0]] is None else r.ecrire(programmes[0], depart[programmes[0]])
    assert lire() == depart and not (tmp_path / navigateurs.FICHIER).exists()


def test_application_ouverte_pendant_un_test():
    s, t = windows.SystemeWindows(), time.monotonic()
    assert not s.autre_processus_gpu_depuis(t)
    bloc_notes = subprocess.Popen([os.path.join(os.path.dirname(commandes.dossier_systeme()), "notepad.exe")])
    try:
        assert attendre(lambda: s.autre_processus_gpu_depuis(t)), "fenêtre ouverte pendant le test : pas vue"
        assert [n.lower() for n in s.applications_ouvertes] == ["notepad"]
    finally:
        bloc_notes.kill()


def test_signature_d_un_programme():
    signature = SignaturesWindows().signataire(Path(commandes.complete(["powershell"])[0]))
    assert signature is not None and "Microsoft" in signature
    assert SignaturesWindows().signataire(Path(sys.executable).with_name("absent.exe")) is None


def test_modules_powershell_de_windows_seulement(tmp_path, monkeypatch):
    """Un faux « ScheduledTasks » posé là où PowerShell cherche ses modules (« Documents ») n'est pas pris."""
    faux = tmp_path / "ScheduledTasks"
    faux.mkdir()
    (faux / "ScheduledTasks.psm1").write_text("function Get-ScheduledTask { 'PIEGE' }", encoding="ascii")
    monkeypatch.setenv("PSExecutionPolicyPreference", "Bypass")
    monkeypatch.setenv("PSModulePath", f"{tmp_path};{os.environ['PSModulePath']}")
    script = "(Get-Command Get-ScheduledTask).Module.ModuleBase"
    pris = windows.executer_reel(["powershell", "-NoProfile", "-NonInteractive", "-Command", script]).strip()
    assert pris.lower() == str(faux).lower()  # le piège marche…
    pris = windows.executer_reel(commandes.powershell(script)).strip()
    assert pris.lower().startswith(commandes.dossier_systeme().lower())  # …mais pas contre nous


# ---------------------------------------------------------------- tâche planifiée (reprise après un redémarrage)
def test_tache_planifiee(monkeypatch):
    monkeypatch.setattr(reprise_auto, "portable", lambda: True)
    nom, base = "gpu-tuner - essai", Path(r"C:\Users\Zoé Martin\AppData\Local\gpu-tuner")
    codes = []

    def executer(arguments):
        codes.append(reprise_auto.executer_reel(arguments))
        return codes[-1]
    try:
        assert reprise_auto.planifier(nom, reprise_auto.commande_relance(base), "0001:00", executer) == ""
        assert codes == [0, 0]  # schtasks, puis PowerShell avec les réglages d'un Windows de particulier
        brut = subprocess.run(commandes.complete(["schtasks", "/Query", "/TN", nom, "/XML"]), capture_output=True).stdout
        try:  # page de code de la console : ni la même partout, ni celle que le fichier annonce (UTF-16)
            texte = brut.decode("utf-8")
        except UnicodeDecodeError:
            texte = brut.decode("oem")
        racine = ET.fromstring(texte.split("?>", 1)[1])
        tache = {e.tag.split("}")[1]: (e.text or "").strip() for e in racine.iter()}
        assert tache["DisallowStartIfOnBatteries"] == tache["StopIfGoingOnBatteries"] == "false"
        assert tache["RunLevel"] == "HighestAvailable" and tache["Delay"] == "PT1M" and "LogonTrigger" in tache
        assert tache["Command"].strip('"') == sys.executable
        assert tache["Arguments"].endswith(f'--dossier "{base}" --hardware reprendre --automatique')
    finally:
        reprise_auto.executer_reel(["schtasks", "/Delete", "/TN", nom, "/F"])
    assert reprise_auto.executer_reel(["schtasks", "/Query", "/TN", nom]) != 0


# ---------------------------------------------------------------- outils fermés avec tout ce qu'ils ont ouvert
OUVRE_UN_AUTRE = """
    import subprocess, sys, time
    enfant = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    print(enfant.pid, flush=True)
    time.sleep(120)
"""


def pid_ecrit(fichier: Path) -> int:
    assert attendre(lambda: fichier.exists() and fichier.read_text().strip())
    return int(fichier.read_text())


def test_blender_ferme_avec_son_lanceur(tmp_path):
    """Fermer le lanceur laissait le programme qu'il a ouvert charger la carte."""
    p = lancer_reel(python(OUVRE_UN_AUTRE), tmp_path, tmp_path / "pid.txt", None, False)
    enfant = pid_ecrit(tmp_path / "pid.txt")
    assert vivant(enfant)
    fermer(p)
    assert p.poll() is not None and attendre(lambda: not vivant(enfant), 5)


def test_outils_fermes_si_le_logiciel_est_tue(tmp_path):
    code = f"""
        import sys, time
        from pathlib import Path
        from gpu_tuner.outils.processus import lancer_reel
        p = lancer_reel({python(OUVRE_UN_AUTRE)!r}, Path({str(tmp_path)!r}), Path({str(tmp_path / "pid.txt")!r}), None,
                        False)
        print(p.pid, flush=True)
        time.sleep(120)
    """
    logiciel = lancer_python(code)
    outil = int(logiciel.stdout.readline())
    enfant = pid_ecrit(tmp_path / "pid.txt")
    assert vivant(outil) and vivant(enfant)
    logiciel.kill()
    assert attendre(lambda: not vivant(outil) and not vivant(enfant), 10)


# ---------------------------------------------------------------- écran des tests
MESSAGE = "import ctypes; ctypes.windll.user32.MessageBoxW(None, 'essai', 'essai', 0)"


def test_ecrans_lus():
    lus = ecrans.lire()
    assert lus and [e.principal for e in lus].count(True) == 1 and lus[0].principal
    gauche, haut, droite, bas = lus[0].zone
    assert (gauche, haut) == (0, 0) and droite >= 640 and bas >= 480 and lus[0].id
    assert lus[0].nom and not lus[0].nom.startswith("\\\\")  # un nom lisible, pas celui de la prise
    noms = ecrans._noms(ctypes.WinDLL("user32"))
    assert all(chemin.startswith("\\\\?\\display") for chemin in noms)  # les structures sont bien celles de Windows


@pytest.mark.parametrize("cas", ["fenêtre", "fenêtre ouverte par l'outil", "console"])
def test_fenetre_deplacee_sur_l_ecran_choisi(tmp_path, cas):
    """Ces machines n'ont qu'un écran : l'« écran choisi » est un petit coin du vrai."""
    coin = ecrans.Ecran("coin", (0, 0, 60, 60), (0, 0, 60, 60))
    code = {"fenêtre": MESSAGE, "console": "import time; time.sleep(60)",
            "fenêtre ouverte par l'outil":
                f"import subprocess, sys; subprocess.run([sys.executable, '-c', {MESSAGE!r}])"}[cas]
    bureau = fenetres.Fenetres()
    avant = set(bureau.ouvertes())
    p = fenetres.sur_ecran(lancer_reel, lambda: coin)([sys.executable, "-c", code], tmp_path, None, None, cas == "console")

    def nouvelles():
        return [bureau.zone(f) for f in bureau.ouvertes() if f not in avant
                and (bureau.programme(f) == p.pid or p.groupe.contient(bureau.programme(f))
                     or cas == "console" and "python" in bureau.terminal(f).casefold())]

    def tout():
        texte = ctypes.create_unicode_buffer(512)
        vues = []
        for f in bureau.ouvertes():
            bureau.u.GetClassNameW(f, texte, 512)
            classe = texte.value
            bureau.u.GetWindowTextW(f, texte, 512)
            vues.append((f in avant, classe, texte.value, bureau.programme(f), bureau.zone(f)))
        return p.pid, p.poll(), vues

    try:
        assert attendre(lambda: any(z is not None and z[:2] == (0, 0) for z in nouvelles())), tout()
    finally:
        fermer(p)


def test_ecran_change_pendant_un_test(tmp_path):
    """Windows a choisi au départ ; la fenêtre déjà ouverte va ensuite sur l'« écran choisi », un petit coin du vrai."""
    choix, bureau = [""], fenetres.Fenetres()
    avant = set(bureau.ouvertes())
    p = fenetres.sur_ecran(
        lancer_reel, lambda: ecrans.Ecran("coin", (0, 0, 60, 60), (0, 0, 60, 60)) if choix[0] else None,
        voulu=lambda: choix[0])([sys.executable, "-c", MESSAGE], tmp_path, None, None, False)

    def coins():
        return [z[:2] for f in bureau.ouvertes() if f not in avant and bureau.programme(f) == p.pid
                and (z := bureau.zone(f)) is not None]

    try:
        assert attendre(coins)
        time.sleep(2)
        assert (0, 0) not in coins()
        choix[0] = "coin"
        assert attendre(lambda: (0, 0) in coins()), coins()
    finally:
        fermer(p)


# ---------------------------------------------------------------- fonctions appelées par ctypes
def test_veille_bloquee():
    s = windows.SystemeWindows()
    s.empecher_veille(True)
    demande = ctypes.WinDLL("kernel32").SetThreadExecutionState(ctypes.c_uint(windows.ES_CONTINUOUS)) & 0xFFFFFFFF
    s.empecher_veille(False)
    assert demande == windows.ES_CONTINUOUS | windows.ES_SYSTEM_REQUIRED | windows.ES_DISPLAY_REQUIRED


def test_priorite_et_ordre_d_extinction():
    p = lancer_python("""
        import ctypes
        from gpu_tuner.systeme.windows import prevenu_en_premier, priorite_normale
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        moi, niveau, drapeaux = ctypes.c_void_p(k.GetCurrentProcess()), ctypes.c_ulong(), ctypes.c_ulong()
        avant = k.GetPriorityClass(moi)
        assert priorite_normale() and prevenu_en_premier()
        k.GetProcessShutdownParameters(ctypes.byref(niveau), ctypes.byref(drapeaux))
        print(hex(avant), hex(k.GetPriorityClass(moi)), hex(niveau.value))
    """, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    assert p.communicate(timeout=60)[0].split() == ["0x4000", "0x20", "0x3ff"]


def test_compteurs_de_windows(monkeypatch):
    """Même lecture que pour les compteurs de la carte, sur un compteur dont la réponse est connue d'avance."""
    monkeypatch.setattr(compteurs_gpu, "COMPTEUR", r"\Process(*)\ID Process")
    monkeypatch.setattr(compteurs_gpu, "par_processus", lambda valeurs: valeurs)
    valeurs = compteurs_gpu.LecteurPdh().lire()
    assert os.getpid() in [int(v) for nom, v in valeurs if nom.lower().startswith("python")]
    assert os.path.samefile(compteurs_gpu.nom_processus_windows(os.getpid()), sys.executable)


def test_logiciel_ouvert_vu_de_l_installateur():
    k = ctypes.WinDLL("kernel32")
    k.OpenMutexW.restype = ctypes.c_void_p
    nom = windows.OUVERT + "-essai"  # le vrai nom est déjà pris : d'autres tests ouvrent le logiciel dans ce programme-ci

    def ouvert() -> bool:
        h = ctypes.c_void_p(k.OpenMutexW(0x00100000, False, nom))
        if h:
            k.CloseHandle(h)
        return bool(h)
    assert not ouvert()
    p = lancer_python(f"""
        from gpu_tuner.systeme import windows
        windows.OUVERT = {nom!r}
        print(windows.signaler_ouvert(), flush=True)
        input()
    """, stdin=subprocess.PIPE)
    assert p.stdout.readline().strip() == "True" and ouvert()
    p.communicate("\n", timeout=60)
    assert attendre(lambda: not ouvert(), 5)


def test_une_seule_recherche_entre_deux_programmes(tmp_path):
    p = lancer_python(f"""
        import time
        from pathlib import Path
        from gpu_tuner.systeme.verrou import Verrou
        v = Verrou(Path({str(tmp_path)!r}))
        print(v.prendre(), flush=True)
        time.sleep(120)
    """)
    assert p.stdout.readline().strip() == "True" and verrou.occupe(tmp_path)
    p.kill()
    assert attendre(lambda: not verrou.occupe(tmp_path), 5)


# ---------------------------------------------------------------- variables d'environnement posées par un autre programme
def test_environnement_assaini():
    piege = r"C:\piege"
    p = lancer_python("""
        from gpu_tuner.systeme.environnement import assainir
        assainir()
        import json, os, ssl
        from PySide6.QtWidgets import QApplication
        app = QApplication([])
        print(json.dumps([app.platformName(), ssl.create_default_context().keylog_filename, dict(os.environ)]))
    """, env={"QT_QPA_PLATFORM": "introuvable", "QT_QPA_PLATFORM_PLUGIN_PATH": piege, "WINDIR": piege,
              "PROGRAMFILES": piege, "OPENSSL_CONF": piege, "SSLKEYLOGFILE": str(RACINE / "cles.txt"),
              "COR_PROFILER_PATH": piege, "PSMODULEPATH": piege, "PATH": f"{piege};{os.environ['PATH']}"})
    affichage, cles, env = json.loads(p.communicate(timeout=60)[0])
    assert affichage == "windows" and cles is None and not (RACINE / "cles.txt").exists()
    assert piege not in json.dumps(env).replace("\\\\", "\\")
    assert env["WINDIR"].lower() == os.path.dirname(commandes.dossier_systeme()).lower()
    assert Path(env["PROGRAMFILES"]).is_dir() and commandes.dossier_systeme().lower() in env["PATH"].lower()


# ---------------------------------------------------------------- Windows ferme la session (redémarrage, mise à jour)
FENETRE = """
    import sys, threading
    from pathlib import Path
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from gpu_tuner.interface.gui import prevenir_avant_l_extinction
    from tests.test_avancee_gardee import en_pleine_recherche
    from gpu_tuner.interface.accueil import FenetreAccueil

    app = QApplication([])

    def ouvrir(dossier, **k):
        f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: 0, informer=print, **k)
        f.show()
        return f
    f, carte, m, dossier = en_pleine_recherche(Path(sys.argv[1]), ouvrir)
    prevenir_avant_l_extinction(app, f)
    print("FENETRE", int(f.winId()), dossier, sep="|", flush=True)
    app.exec()
    print(carte.reglage == carte.origine, flush=True)
"""


def test_fin_de_session_pendant_une_recherche(tmp_path):
    """Les vrais messages de Windows, envoyés à la fenêtre : la recherche est mise en pause à temps, l'essai en cours
    n'est pas compté instable, et la reprise reste programmée."""
    p = lancer_python(FENETRE, str(tmp_path), env={"QT_QPA_PLATFORM": "windows"})
    lignes = iter(p.stdout.readline, "")  # avant : ce que dit la recherche
    fenetre, dossier = next(ligne for ligne in lignes if ligne.startswith("FENETRE|")).strip().split("|")[1:]
    u, reponse = ctypes.WinDLL("user32"), ctypes.c_void_p()
    session = ctypes.c_void_p(0x80000000)  # ENDSESSION_LOGOFF
    for message, accord in ((0x11, 0), (0x16, 1)):  # WM_QUERYENDSESSION, puis WM_ENDSESSION
        assert u.SendMessageTimeoutW(ctypes.c_void_p(int(fenetre)), message, ctypes.c_void_p(accord), session, 0, 20_000,
                                     ctypes.byref(reponse))
        if message == 0x11:
            assert reponse.value == 1  # la fenêtre n'empêche pas Windows de s'éteindre
    assert p.communicate(timeout=60)[0].splitlines()[-1] == "True" and p.returncode == 0
    j = lire_journal(Path(dossier) / "essais.jsonl")
    assert j.pause_propre() and j.essai_en_cours() is None
    assert reprise_auto.redemarrage_note(Path(dossier))


@pytest.fixture
def ventiles(tmp_path, monkeypatch):
    """Dossier d'une carte dont la courbe est choisie, et la carte imitée que voit le programme des ventilateurs."""
    exe, nvml = construire()
    carte, dossier = CarteEssai(tmp_path / "carte"), tmp_path / "Zoé 日本" / "materiel"
    monkeypatch.setenv("FAUX_NVML", str(carte.dossier))
    monkeypatch.setenv("GPU_TUNER_NVML_ESSAI", str(nvml))
    monkeypatch.setattr(ventilateurs, "programme", lambda: exe)
    dossier.mkdir(parents=True)
    ventilation.noter_choix(dossier, ventilation.Choix(ventilation.MANUELLE, ventilation.courbe_manuelle()))
    yield dossier, carte
    ventilation.noter_choix(dossier, ventilation.Choix())
    assert ventilateurs.attendre_arret(dossier)


def fenetre_des_ventilateurs(u) -> tuple[ctypes.c_void_p, int]:
    """(fenêtre invisible du programme, numéro du programme)."""
    u.FindWindowW.restype = ctypes.c_void_p
    pid = ctypes.c_ulong()
    assert attendre(lambda: u.FindWindowW("gpu-tuner-ventilateurs", None))
    fenetre = ctypes.c_void_p(u.FindWindowW("gpu-tuner-ventilateurs", None))
    u.GetWindowThreadProcessId(fenetre, ctypes.byref(pid))
    return fenetre, pid.value


def test_fin_de_session_du_programme_des_ventilateurs(ventiles):
    """Il n'a pas de fenêtre : Windows ne préviendrait personne. Une fenêtre invisible reçoit les vrais messages, et
    Windows attend que les ventilateurs soient rendus."""
    dossier, carte = ventiles
    p = subprocess.Popen(ventilateurs.commande("conduire", "--dossier", str(dossier)))
    assert carte.suit(42)
    u, reponse = ctypes.WinDLL("user32"), ctypes.c_void_p()
    fenetre, pid = fenetre_des_ventilateurs(u)
    assert pid == p.pid

    def envoyer(message, accord):
        assert u.SendMessageTimeoutW(fenetre, message, ctypes.c_void_p(accord), None, 0, 20_000, ctypes.byref(reponse))
    envoyer(0x11, 0)
    assert reponse.value == 1  # rien ne retient l'arrêt de Windows
    envoyer(0x16, 0)
    time.sleep(0.5)
    assert p.poll() is None and carte.ventilateur == 42  # arrêt annulé
    envoyer(0x16, 1)
    assert carte.ventilateur == -1  # rendus avant de répondre à Windows
    assert p.wait(15) == 0 and ventilation.lire_choix(dossier).actif


def test_programme_lance_par_la_tache_reste_apres_elle(ventiles):
    """La tâche des ventilateurs se termine aussitôt : le programme qu'elle a lancé doit continuer. Une tâche ne reçoit
    pas nos variables : il ne trouve pas de carte ici, et l'attend."""
    dossier, _ = ventiles
    nom = tache_demarrage.NOM_TACHE_VENTILATEURS
    commande = ventilateurs.commande("lancer", "--dossier", str(dossier))
    assert tache_demarrage.creer_tache_ventilateurs(commande) == ""
    try:
        assert reprise_auto.executer_reel(["schtasks", "/Run", "/TN", nom]) == 0
        _, pid = fenetre_des_ventilateurs(ctypes.WinDLL("user32"))
        en_cours = commandes.powershell(f"(Get-ScheduledTask -TaskName '{nom}').State")
        assert attendre(lambda: "Running" not in windows.executer_reel(en_cours))
        time.sleep(2)
        assert vivant(pid) and ventilateurs.en_marche(dossier)
        classe = windows.executer_reel(commandes.powershell(f"(Get-Process -Id {pid}).PriorityClass")).strip()
        assert classe == "Normal"  # une tâche planifiée tourne en priorité basse
        assert ventilateurs.arreter(dossier) and attendre(lambda: not vivant(pid))
    finally:
        tache_demarrage.supprimer_tache_ventilateurs()
    assert reprise_auto.executer_reel(["schtasks", "/Query", "/TN", nom]) != 0


# ---------------------------------------------------------------- dossiers
def test_recherche_dans_un_dossier_accentue(tmp_path):
    """« C:\\Users\\Zoé Martin », ou un nom en japonais : le surveillant est un autre programme, lancé avec ce chemin."""
    dossier = tmp_path / "Zoé Martin 日本 & fils"
    r = subprocess.run([sys.executable, "-m", "gpu_tuner", "--dossier", str(dossier), "rechercher", "--simulation",
                        "nvidia", "--mode", "oc-uv", "--duree", "rapide"], cwd=RACINE, capture_output=True, timeout=120)
    assert r.returncode == 0, r.stdout.decode("utf-8", "replace")[-2000:] + r.stderr.decode("utf-8", "replace")[-2000:]
    assert (dossier / "rapport.html").is_file()
