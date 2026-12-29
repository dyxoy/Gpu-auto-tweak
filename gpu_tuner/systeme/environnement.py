"""Variables d'environnement d'un programme lancé en administrateur : aucune ne décide de ce qu'il exécute.

Même ouvert en administrateur, un programme reçoit de Windows les variables que n'importe quel autre programme du même
compte peut écrire (HKEY_CURRENT_USER\\Environment). Plusieurs disent où chercher du code : greffons de Qt, modules
d'OpenSSL, profileur de .NET (donc PowerShell), scripts de Blender, et WINDIR, où la liaison NVIDIA prend nvml.dll. Un
programme malveillant y gagnerait les droits administrateur. Plus souvent, un autre logiciel a laissé là une variable
qui empêche la fenêtre de s'ouvrir (« no Qt platform plugin could be initialized »).

`assainir` passe avant tout le reste dans les programmes compilés (`installateur/avant_tout.py`) : ces variables sont
retirées, et les dossiers de Windows demandés à Windows lui-même. Les outils de test, lancés ensuite, en héritent.
Les variables de proxy restent : elles peuvent être nécessaires pour aller sur Internet, et tout est vérifié en HTTPS.
Statut : testé avec une imitation, et pour de vrai sur les machines Windows de GitHub. À tester sur le PC.
"""

from __future__ import annotations

import ctypes
import os
import sys
from collections.abc import Callable, MutableMapping
from typing import Any

# Début du nom, en majuscules. PyInstaller donne ensuite à Qt ses vrais dossiers (QT_PLUGIN_PATH).
A_RETIRER = (
    "QT_", "QML", "QSG_",  # greffons et modules de Qt
    "OPENSSL_", "SSL_CERT_", "SSLKEYLOGFILE",  # modules d'OpenSSL, certificats, clés écrites dans un fichier
    "COR_", "CORECLR_", "COMPLUS_", "DOTNET_",  # profileur et modules de .NET
    "PSMODULEPATH", "PSEXECUTIONPOLICY",  # PowerShell
    "PYTHON", "BLENDER_", "CYCLES_", "BROWSER",
)
WINDOWS = r"SOFTWARE\Microsoft\Windows\CurrentVersion"
MACHINE = r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"
PROGRAMMES = {"PROGRAMFILES": "ProgramFilesDir", "PROGRAMFILES(X86)": "ProgramFilesDir (x86)",
              "PROGRAMW6432": "ProgramW6432Dir"}
TAILLE_CHEMIN = 260

LireRegistre = Callable[[str, str], str]  # (clé de HKEY_LOCAL_MACHINE, valeur) → texte, ou OSError


def dossier_windows(kernel32: Any = None) -> str:
    """« C:\\Windows », donné par Windows ; vide s'il ne répond pas."""
    k = kernel32 if kernel32 is not None else ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    tampon = ctypes.create_unicode_buffer(TAILLE_CHEMIN)
    return tampon.value if 0 < k.GetSystemWindowsDirectoryW(tampon, TAILLE_CHEMIN) < TAILLE_CHEMIN else ""


def lire_registre(cle: str, valeur: str) -> str:
    """Un texte de HKEY_LOCAL_MACHINE : seul un administrateur peut y écrire."""
    import winreg as w  # Windows seulement

    with w.OpenKey(w.HKEY_LOCAL_MACHINE, cle, 0, w.KEY_READ | w.KEY_WOW64_64KEY) as k:  # type: ignore[attr-defined]
        texte = str(w.QueryValueEx(k, valeur)[0])  # type: ignore[attr-defined]
    return w.ExpandEnvironmentStrings(texte)  # type: ignore[attr-defined]


def sortie_utf8() -> None:
    """Sous Windows, une sortie redirigée (fichier, tâche planifiée, tube, fenêtre rouverte
    par une mise à jour) est encodée en cp1252 : un « → »
    ou un « ≥ » y lève UnicodeEncodeError et arrêtait la recherche. UTF-8, et remplacement en dernier recours."""
    for flux in (sys.stdout, sys.stderr):
        reconfigurer = getattr(flux, "reconfigure", None)
        if reconfigurer is not None:
            try:
                reconfigurer(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def assainir(env: MutableMapping[str, str] | None = None, windows: Callable[[], str] = dossier_windows,
             registre: LireRegistre = lire_registre) -> None:
    """Ne lève jamais d'erreur : une valeur que Windows ne donne pas reste comme elle était."""
    env = os.environ if env is None else env
    for nom in [n for n in env if n.upper().startswith(A_RETIRER)]:
        del env[nom]
    try:
        dossier = windows()
    except (OSError, AttributeError):  # pas Windows
        return
    if dossier:
        env.update({"WINDIR": dossier, "SYSTEMROOT": dossier, "SYSTEMDRIVE": dossier[:2],
                    "COMSPEC": dossier + r"\System32\cmd.exe"})
    for nom, cle, valeur in [*((n, WINDOWS, v) for n, v in PROGRAMMES.items()),
                             ("PATH", MACHINE, "Path")]:  # sans la partie que le compte de l'utilisateur y ajoute
        try:
            env[nom] = registre(cle, valeur)
        except (OSError, ImportError):  # absente (« (x86) » sur certains Windows) ou illisible
            continue
