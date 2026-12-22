"""Système Windows réel (B4) avec des imitations des fonctions Windows. Sur le PC : à tester sur le PC."""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path

from gpu_tuner.systeme import commandes
from gpu_tuner.systeme.windows import (
    ACCES_DISTANCE,
    ES_CONTINUOUS,
    ES_DISPLAY_REQUIRED,
    ES_SYSTEM_REQUIRED,
    LOGICIELS_REGLAGE,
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
