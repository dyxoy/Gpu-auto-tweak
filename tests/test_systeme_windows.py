"""Système Windows réel (B4) avec des imitations des fonctions Windows. Sur le PC : à tester sur le PC."""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path

import pytest

from gpu_tuner.systeme import commandes, environnement
from gpu_tuner.systeme.compteurs_gpu import Releve, SuiviGpu
from gpu_tuner.systeme.windows import (
    ACCES_DISTANCE,
    ES_CONTINUOUS,
    ES_DISPLAY_REQUIRED,
    ES_SYSTEM_REQUIRED,
    LOGICIELS_REGLAGE,
    PROCESSUS_ATTENDUS,
    SM_REMOTESESSION,
    SystemeWindows,
    analyser_evenements,
    correspondants,
    processus_ouverts,
    script_evenements,
)


def _struct(ref):
    return ref._obj  # objet passé par ctypes.byref


class Kernel32:
    def __init__(self, ac=1, batterie=128, tick=100_000):
        self.ac, self.batterie, self.tick = ac, batterie, tick
        self.veille: list[int] = []

    def GetSystemPowerStatus(self, ref):  # noqa: N802
        s = _struct(ref)
        s.ACLineStatus, s.BatteryFlag = self.ac, self.batterie
        return 1

    def GetTickCount(self):  # noqa: N802
        return self.tick

    def SetThreadExecutionState(self, etat):  # noqa: N802
        self.veille.append(etat.value)
        return 1


class User32:
    def __init__(self, distance=0, derniere_entree=0):
        self.distance, self.derniere_entree = distance, derniere_entree

    def GetSystemMetrics(self, indice):  # noqa: N802
        return self.distance if indice == SM_REMOTESESSION else 0

    def GetLastInputInfo(self, ref):  # noqa: N802
        s = _struct(ref)
        assert s.cbSize == 8
        s.dwTime = self.derniere_entree
        return 1


class Shell32:
    def __init__(self, admin=1):
        self.admin = admin

    def IsUserAnAdmin(self):  # noqa: N802
        return self.admin


TASKLIST = '"System Idle Process","0","Services","0","8 K"\n"explorer.exe","4321","Console","1","90 000 K"\n'


def systeme(*, kernel32=None, user32=None, shell32=None, sorties=None, cles=(), maintenant=1000.0, suivi=None):
    appels: list[list[str]] = []
    sorties = sorties or {}

    def executer(arguments):
        appels.append(arguments)
        return sorties.get(arguments[0], "")
    s = SystemeWindows(kernel32=kernel32 or Kernel32(), user32=user32 or User32(), shell32=shell32 or Shell32(),
                       executer=executer, cle_existe=lambda c: c in cles, maintenant=lambda: maintenant,
                       fabrique_suivi=suivi)
    return s, appels


def test_poste_ordinaire():
    s, appels = systeme(sorties={"tasklist": TASKLIST})
    e = s.etat()
    assert e.administrateur and e.sur_secteur and not e.portable and not e.bureau_a_distance
    assert not e.redemarrage_en_attente and e.logiciels_en_conflit == () and e.acces_a_distance == ()
    assert ["tasklist", "/fo", "csv", "/nh"] in appels


def test_portable_sur_batterie_sans_droits_a_distance_redemarrage():
    s, _ = systeme(kernel32=Kernel32(ac=0, batterie=1), user32=User32(distance=1), shell32=Shell32(admin=0),
                   cles=(r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired",))
    e = s.etat()
    assert not e.administrateur and not e.sur_secteur and e.portable and e.bureau_a_distance
    assert e.redemarrage_en_attente


def test_etat_secteur_inconnu_pas_de_refus():
    e = systeme(kernel32=Kernel32(ac=255, batterie=255))[0].etat()
    assert e.sur_secteur and not e.portable


@pytest.mark.parametrize("ac,batterie,debranche", [
    (0, 1, True), (0, 9, True), (1, 1, False), (1, 8, False),  # portable, sur batterie puis branché (8 : en charge)
    (0, 128, False), (1, 128, False),  # PC de bureau : pas de batterie
    (255, 1, False), (0, 255, False)])  # Windows ne sait pas : la recherche n'est pas arrêtée
def test_portable_debranche(ac, batterie, debranche):
    k = Kernel32(ac=ac, batterie=batterie)
    assert systeme(kernel32=k)[0].sur_batterie() is debranche
    k.GetSystemPowerStatus = lambda ref: 0  # Windows ne répond pas
    assert systeme(kernel32=k)[0].sur_batterie() is False


BRUTAL = '[{"ProviderName":"Microsoft-Windows-Kernel-Power","Id":41},{"ProviderName":"Display","Id":4101}]'


@pytest.mark.parametrize("sorties,attendu", [
    ([BRUTAL], True), (["[]"], False), (['{"ProviderName":"Microsoft-Windows-Kernel-Power","Id":41}'], True),
    (['[{"ProviderName":"Microsoft-Windows-Kernel-Power","Id":42},{"ProviderName":"Display","Id":41}]'], False),
    (["", BRUTAL], True), (["\n", "[]"], False), (["", ""], None)])
def test_dernier_arret_du_pc(sorties, attendu):
    """Le réglage n'est remis au démarrage que si l'arrêt d'avant est connu et normal."""
    s, _ = systeme()
    s.k.GetTickCount64 = lambda: 60_000
    reste = list(sorties)
    s.executer = lambda commande: reste.pop(0)
    assert s.arret_anormal_avant_demarrage() is attendu and not reste


def test_logiciels_de_reglage_et_acces_a_distance():
    sortie = TASKLIST + '"MSIAfterburner.exe","10","Console","1","1 K"\n"parsecd.exe","11","Console","1","1 K"\n'
    e = systeme(sorties={"tasklist": sortie})[0].etat()
    assert e.logiciels_en_conflit == ("MSIAfterburner.exe",) and e.acces_a_distance == ("parsecd.exe",)
    assert correspondants(["PrecisionX_x64.exe", "GPUTweakIII.exe", "notepad.exe"], LOGICIELS_REGLAGE) == (
        "PrecisionX_x64.exe", "GPUTweakIII.exe")
    assert correspondants(["Parsec.exe", "parsec.exe"], ACCES_DISTANCE) == ("Parsec.exe", "parsec.exe")
    assert processus_ouverts("") == []


def test_evenements_depuis_le_debut_du_test():
    sortie = json.dumps([{"ProviderName": "nvlddmkm", "Id": 153}, {"ProviderName": "Display", "Id": 4101}])
    s, appels = systeme(sorties={"powershell": sortie}, maintenant=1000.0)
    assert s.evenements_depuis(880.0) == [("nvlddmkm", 153), ("Display", 4101)]
    script = appels[-1][-1]
    assert "AddSeconds(-122)" in script  # 120 s de test + 2 s de marge
    assert "'nvlddmkm'" in script and "'Microsoft-Windows-Kernel-Power'" in script


def test_evenements_formes_de_sortie():
    assert analyser_evenements("") == []
    assert analyser_evenements("[]") == []
    assert analyser_evenements('{"ProviderName": "Display", "Id": 4101}') == [("Display", 4101)]
    assert analyser_evenements("pas du json") == []
    assert analyser_evenements('[{"ProviderName": 3, "Id": "x"}]') == []
    assert "ConvertTo-Json -InputObject $e" in script_evenements(10)


def test_activite_clavier_souris():
    # Dernière entrée il y a 30 s (tick 100 000 ms, entrée à 70 000 ms).
    s, _ = systeme(kernel32=Kernel32(tick=100_000), user32=User32(derniere_entree=70_000), maintenant=1000.0)
    assert s.entree_clavier_souris_depuis(900.0)  # test commencé il y a 100 s
    assert not s.entree_clavier_souris_depuis(980.0)  # commencé il y a 20 s : entrée avant le test
    assert not s.activite_utilisateur_depuis(900.0)  # un mouvement de souris n'annule plus le test


def test_activite_compteur_qui_repasse_a_zero():
    # GetTickCount repasse à 0 tous les 49,7 jours : différence calculée sur 32 bits.
    s, _ = systeme(kernel32=Kernel32(tick=5_000), user32=User32(derniere_entree=0xFFFFFFFF - 4_999),
                   maintenant=1000.0)
    assert s.entree_clavier_souris_depuis(980.0)  # entrée il y a 10 s


def test_veille_bloquee_puis_rendue():
    k = Kernel32()
    s, _ = systeme(kernel32=k)
    s.empecher_veille(True)
    s.empecher_veille(False)
    assert k.veille == [ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED, ES_CONTINUOUS]
    assert not s.veille_bloquee


def test_application_ouverte_pendant_le_test():
    sorties = iter(['["furmark","Discord","conhost","LockApp","WindowsTerminal","Discord"]', '["FurMark"]',
                    '"chrome"', "", "erreur"])
    commandes = []

    def executer(c):
        commandes.append(c)
        return next(sorties)
    s, _ = systeme(maintenant=1000.0)
    s.executer = executer
    assert s.autre_processus_gpu_depuis(900.0) and s.applications_ouvertes == ("Discord",)
    assert "AddSeconds(-102)" in commandes[0][-1] and "MainWindowHandle" in commandes[0][-1]
    assert not s.autre_processus_gpu_depuis(900.0)  # seulement l'outil de test lui-même
    assert s.autre_processus_gpu_depuis(900.0) and s.applications_ouvertes == ("chrome",)  # un seul : texte
    assert not s.autre_processus_gpu_depuis(900.0)  # rien
    assert not s.autre_processus_gpu_depuis(900.0)  # sortie illisible : rien


def test_overlay_nvidia_et_navigateur_permis():
    """RTX 5070 (31/12/2026) : l'overlay NVIDIA, ouvert par le test lui-même, et Brave faisaient refaire les tests."""
    usages = {}
    suivi = SuiviGpu(lambda: dict(usages), {1: "brave.exe", 2: "NVIDIA Overlay.exe"}.get, lambda: 1000.0,
                    exclus=PROCESSUS_ATTENDUS)
    s, _ = systeme(maintenant=1000.0, sorties={"powershell": '["NVIDIA Overlay", "brave"]'})
    assert s.autre_processus_gpu_depuis(900.0) and s.applications_ouvertes == ("brave",)
    s.navigateurs_permis = True  # case cochée, mais les compteurs de la carte ne disent rien : prudence
    assert s.autre_processus_gpu_depuis(900.0)
    s.suivi_gpu = suivi
    assert s.autre_processus_gpu_depuis(900.0)
    suivi.relever()
    assert not s.autre_processus_gpu_depuis(900.0)  # ouvert, sans toucher à la carte
    usages.update({1: 40.0, 2: 40.0})
    suivi.releves = [Releve(990.0 + i, dict(usages)) for i in range(8)]
    assert s.autre_processus_gpu_depuis(900.0) and s.applications_ouvertes == ("brave",)  # il s'en sert : compté


def test_programmes_de_windows_par_leur_chemin_complet(monkeypatch):
    """Un faux schtasks.exe posé à côté du logiciel ne doit jamais être lancé à sa place (droits administrateur)."""
    class Noyau:
        def GetSystemDirectoryW(self, tampon, taille):  # noqa: N802
            tampon.value = "W:/sys32"
            return len(tampon.value)

    dossier = commandes.dossier_systeme(Noyau())
    assert dossier == "W:/sys32"

    def lancee(*mots, systeme="nt"):
        return [m.replace(os.sep, "/") for m in commandes.complete(list(mots), systeme, lambda: dossier)]
    assert lancee("schtasks", "/Delete") == ["W:/sys32/schtasks.exe", "/Delete"]
    assert lancee("shutdown", "/s") == ["W:/sys32/shutdown.exe", "/s"]
    assert lancee("tasklist") == ["W:/sys32/tasklist.exe"]
    assert lancee("powershell", "-x") == ["W:/sys32/WindowsPowerShell/v1.0/powershell.exe", "-x"]
    assert lancee("autre", "x") == ["autre", "x"]
    assert lancee("tasklist", systeme="posix") == ["tasklist"]

    class Muet:
        def GetSystemDirectoryW(self, tampon, taille):  # noqa: N802
            return 0
    monkeypatch.setenv("SystemRoot", "V:")
    assert commandes.dossier_systeme(Muet()) == os.path.join("V:", "System32")


def test_powershell_seulement_avec_les_modules_de_windows():
    """PowerShell cherche d'abord ses modules dans « Documents » et lance le profil de l'utilisateur : tout programme
    sans droits peut y écrire du code, qui tournerait en administrateur."""
    script = commandes.powershell("Get-Date")[-1]
    assert commandes.powershell("Get-Date")[:-1] == ["powershell", "-NoProfile", "-NonInteractive", "-Command"]
    assert script.startswith("$env:PSModulePath = $PSHOME + '\\Modules'; ") and script.endswith("; Get-Date")
    code = Path(commandes.__file__).parents[1]
    assert [f.name for f in code.rglob("*.py") if "-NoProfile" in f.read_text(encoding="utf-8")] == ["commandes.py"]


def test_variables_d_environnement_hostiles():
    """HKEY_CURRENT_USER\\Environment : un programme sans droits y met ce qu'il veut, Windows le donne au logiciel ouvert
    en administrateur (nvml.dll est chargée depuis %WINDIR%, les greffons de Qt depuis QT_QPA_PLATFORM_PLUGIN_PATH…)."""
    piege = r"C:\Users\x\piege"
    hostiles = ["QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH", "QML_IMPORT_PATH", "OPENSSL_CONF", "SSLKEYLOGFILE",
                "SSL_CERT_FILE", "COR_PROFILER_PATH", "COR_ENABLE_PROFILING", "COMPlus_Version", "DOTNET_STARTUP_HOOKS",
                "PSModulePath", "BROWSER", "PYTHONPATH", "BLENDER_SYSTEM_SCRIPTS"]
    gardees = {"HTTPS_PROXY": "http://proxy:8080", "LOCALAPPDATA": r"C:\Users\x\AppData\Local", "TEMP": r"C:\T",
               "GPU_TUNER_LANGUE": "de"}
    env = {**dict.fromkeys([*hostiles, "WINDIR", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATH", "PROGRAMFILES",
                            "PROGRAMFILES(X86)", "PROGRAMW6432"], piege), **gardees}
    registre = {"ProgramFilesDir": r"C:\Program Files", "ProgramFilesDir (x86)": r"C:\Program Files (x86)",
                "ProgramW6432Dir": r"C:\Program Files", "Path": r"C:\Windows\system32;C:\Windows"}
    environnement.assainir(env, lambda: r"C:\Windows", lambda cle, valeur: registre[valeur])
    assert env == {**gardees, "WINDIR": r"C:\Windows", "SYSTEMROOT": r"C:\Windows", "SYSTEMDRIVE": "C:",
                   "COMSPEC": r"C:\Windows\System32\cmd.exe", "PATH": registre["Path"],
                   "PROGRAMFILES": r"C:\Program Files", "PROGRAMFILES(X86)": r"C:\Program Files (x86)",
                   "PROGRAMW6432": r"C:\Program Files"}


def test_environnement_quand_windows_ne_repond_pas():
    """Premier code du programme : une erreur ici l'empêcherait de s'ouvrir."""
    def absent(*_):
        raise FileNotFoundError

    env = {"WINDIR": "W", "PATH": "P", "QT_X": "1"}
    environnement.assainir(env, lambda: "", absent)
    assert env == {"WINDIR": "W", "PATH": "P"}

    class Noyau:
        def GetSystemWindowsDirectoryW(self, tampon, taille):  # noqa: N802
            tampon.value = "W:\\Windows"
            return len(tampon.value)
    assert environnement.dossier_windows(Noyau()) == "W:\\Windows"
    if os.name != "nt":
        environnement.assainir(env)
        assert env == {"WINDIR": "W", "PATH": "P"}


def test_logiciel_ouvert_connu_de_l_installateur():
    class Noyau:
        noms: list = []

        def __init__(self):
            def creer(attributs, a_nous, nom):
                self.noms.append((attributs, a_nous, nom))
                return 0x1234
            self.CreateMutexW = creer

    from gpu_tuner.systeme.windows import OUVERT, signaler_ouvert
    assert signaler_ouvert(Noyau()) and Noyau.noms == [(None, False, OUVERT)]
    if os.name != "nt":
        assert not signaler_ouvert()


def test_aucune_commande_de_windows_sans_chemin_complet(monkeypatch):
    """Tous les lanceurs réels passent par `commandes.complete`."""
    import subprocess

    from gpu_tuner.installation import reseau
    from gpu_tuner.materiel import lecture_pc
    from gpu_tuner.systeme import reprise_auto, windows

    lances = []

    def run(arguments, **k):
        lances.append(arguments[0])
        vide = "" if k.get("text") else b""
        return subprocess.CompletedProcess(arguments, 0, stdout=vide, stderr=vide)
    monkeypatch.setattr(subprocess, "run", run)
    for module in (reprise_auto, windows, lecture_pc, reseau):
        monkeypatch.setattr(module, "complete", lambda c: ["COMPLET/" + c[0], *c[1:]])
    reprise_auto.executer_reel(["schtasks"])
    windows.executer_reel(["tasklist"])
    lecture_pc.executer_systeme(["powershell"])
    assert reseau.SignaturesWindows(run).signataire(Path("x.exe")) is None  # réponse vide : non signé
    assert lances == ["COMPLET/schtasks", "COMPLET/tasklist", "COMPLET/powershell", "COMPLET/powershell"]


def test_structures_windows():
    from gpu_tuner.systeme.windows import LASTINPUTINFO, SYSTEM_POWER_STATUS
    assert ctypes.sizeof(LASTINPUTINFO) == 8 and ctypes.sizeof(SYSTEM_POWER_STATUS) == 12  # tailles Windows


def test_diagnostic_systeme():
    from gpu_tuner.systeme.windows import diagnostic_systeme
    sortie = json.dumps([{"ProviderName": "nvlddmkm", "Id": 153}])
    s, appels = systeme(sorties={"powershell": sortie, "tasklist": TASKLIST})
    d = diagnostic_systeme(s)
    assert d["administrateur"] is True and d["evenements_24h"] == ["nvlddmkm 153"]
    assert "AddSeconds(-86402)" in appels[-1][-1]
    assert "illisibles" in d["applications_sur_la_carte"]  # ici (Linux) : pas de compteurs, dit tel quel
    json.dumps(d)  # sortie JSON du diagnostic
