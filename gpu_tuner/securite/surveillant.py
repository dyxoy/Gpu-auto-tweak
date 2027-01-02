"""Processus de surveillance SÉPARÉ (SPEC.md §12.5).

Le logiciel principal écrit un « signal de vie » (fichier) au moins une fois par seconde.
Le surveillant remet les réglages d'origine par la bibliothèque du pilote, et l'écrit dans le journal :
- si le processus principal a disparu (il s'arrête alors) ;
- si le signal de vie n'est plus mis à jour pendant `delai` secondes (logiciel figé) ;
- si la température du GPU dépasse sa propre limite (seuil du moteur + 5 °C) pendant 3 s.
Dans les deux derniers cas le logiciel principal est peut-être encore là : le surveillant dépose un
fichier d'alerte, que le logiciel principal lit à chaque battement pour s'arrêter, et CONTINUE de
surveiller jusqu'à la fin de la recherche.

Le silence est compté avec l'horloge du surveillant, tour par tour, en regardant si le CONTENU du signal
change : l'heure du PC peut avancer ou reculer d'un coup (mise à l'heure par Internet), et une mise en veille
arrête les deux programmes à la fois.

Le logiciel principal ne lance aucune recherche tant que le surveillant n'a pas signalé qu'il est
prêt (`LienSurveillant`). À la fin, il ne dépose « fin normale » que si l'origine a été remise et
relue ; sinon le surveillant tente encore la restauration quand le logiciel principal se ferme.

En simulation, il pilote le GPU simulé dont l'état est enregistré dans un fichier (comme un vrai
pilote). Pendant une recherche sur la vraie carte, le logiciel principal dépose `materiel.json` (marque et
numéro de la carte) : le surveillant ouvre alors SA PROPRE connexion NVML ou ADLX (plusieurs processus peuvent
l'utiliser en même temps), une seule fois, et remet l'origine par la même garde (partie B, à tester sur le PC).

Utilisation : python -m gpu_tuner.securite.surveillant --dossier DOSSIER --pid PID [--delai 10]
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import config, langue
from ..fichiers import ecrire_atomique, lire_json
from ..journal import Journal
from ..langue import tr

FICHIER_SIGNAL = "signal_de_vie"
FICHIER_PRET = "surveillant_pret"  # écrit par le surveillant quand il surveille (contient son pid)
FICHIER_ALERTE = "arret_surveillant"  # écrit par le surveillant quand il a remis l'origine de lui-même
FICHIER_FIN = "fin_normale"  # écrit par le logiciel principal : recherche finie, origine relue
FICHIER_MATERIEL = "materiel.json"  # écrit par le logiciel principal : recherche sur la vraie carte
STILL_ACTIVE = 259  # GetExitCodeProcess : processus toujours actif


def ecrire_signal(dossier: Path) -> None:
    """Un contenu différent à chaque fois : c'est son changement que le surveillant regarde."""
    _ecrire_atomique(dossier / FICHIER_SIGNAL, str(time.perf_counter_ns()))


def _ecrire_atomique(chemin: Path, texte: str) -> None:
    ecrire_atomique(chemin, texte)  # retente si l'autre processus lit le fichier au même instant (Windows)


# ---------------------------------------------------------------- processus principal vivant ?
def processus_vivant(pid: int, systeme: str = os.name, kernel32: Any = None) -> bool:
    """Vrai si le processus existe. En cas de doute : vrai (le signal de vie couvre le logiciel figé).

    Sous Windows, `os.kill(pid, 0)` ne teste rien (il envoie CTRL_C_EVENT ou échoue) : on interroge
    le processus par OpenProcess / GetExitCodeProcess (« à tester sur le PC »)."""
    if systeme == "nt":
        return _vivant_windows(pid, kernel32)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:  # PermissionError (processus d'un autre utilisateur) ou erreur inattendue
        return True
    return True


def _vivant_windows(pid: int, kernel32: Any = None, derniere_erreur: Callable[[], int] | None = None) -> bool:
    import ctypes

    if kernel32 is None:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    if derniere_erreur is None:
        derniere_erreur = getattr(ctypes, "get_last_error", lambda: 0)
    process_query_limited_information = 0x1000
    h = kernel32.OpenProcess(process_query_limited_information, False, pid)
    if not h:
        erreur = derniere_erreur()
        return erreur != 87  # ERROR_INVALID_PARAMETER : aucun processus de ce numéro ; sinon (accès refusé) : vivant
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
            return True
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(h)


# ---------------------------------------------------------------- pilote de la carte
def _importer_nvml() -> Any:
    import pynvml  # paquet nvidia-ml-py, inclus dans les .exe (installateur/gpu-tuner.spec)

    return pynvml


def _importer_adlx() -> Any:
    from ..materiel.lecture_amd import ouvrir_adlx as ouvrir

    return ouvrir()


ouvrir_nvml: Callable[[], Any] = _importer_nvml  # remplacés par une imitation dans les tests
ouvrir_adlx: Callable[[], Any] = _importer_adlx
_pilote_reel: Any = None


def ecrire_materiel(dossier: Path, marque: str, index: int) -> None:
    """Côté logiciel principal, avant le lancement du surveillant : la recherche porte sur la vraie carte."""
    _ecrire_atomique(dossier / FICHIER_MATERIEL, json.dumps({"marque": marque, "index": index}))


def ouvrir_pilote(dossier: Path) -> Any:
    """Pilote de la carte surveillée : la vraie carte (ouverte une seule fois) ou la carte simulée (relue à
    chaque fois : son état est dans un fichier). None : rien à piloter."""
    global _pilote_reel
    materiel = dossier / FICHIER_MATERIEL
    if materiel.exists():
        if _pilote_reel is None:
            from ..materiel.ouverture import rouvrir

            d = lire_json(materiel) or {}
            if d.get("marque") == "nvidia":
                nvml, adlx = ouvrir_nvml(), None
            elif d.get("marque") == "amd":
                nvml, adlx = None, ouvrir_adlx()
            else:  # fichier abîmé
                nvml = adlx = None
                with contextlib.suppress(Exception):
                    nvml = ouvrir_nvml()
                with contextlib.suppress(Exception):
                    adlx = ouvrir_adlx()
            _pilote_reel = rouvrir(d, nvml, adlx)
        return _pilote_reel
    etat = dossier / "etat_carte.json"
    if not etat.exists():
        return None
    from ..materiel.simulation import charger_pilote

    return charger_pilote(etat)[1]


def fermer_pilote() -> None:
    """Connexion avec la vraie carte à refaire : la prochaine ouverture sera une vraie."""
    global _pilote_reel
    pilote, _pilote_reel = _pilote_reel, None
    if pilote is not None:
        pilote.fermer()


class Silence:
    """Depuis combien de temps le CONTENU du signal de vie n'a pas changé, avec l'horloge de celui qui regarde."""

    def __init__(self, signal: Path, delai: float) -> None:
        self.signal, self.delai = signal, delai
        self.vu: str | None = None
        self.duree, self._tour = 0.0, time.monotonic()

    def tour(self) -> float:
        try:
            contenu: str | None = self.signal.read_text(encoding="utf-8")
        except (OSError, ValueError):  # effacé, tenu par un antivirus… : rien de nouveau
            contenu = self.vu
        maintenant = time.monotonic()
        if contenu != self.vu:
            self.vu, self.duree = contenu, 0.0
        else:  # un tour très long (PC réveillé d'une veille, pilote bloqué) ne suffit jamais à lui seul
            self.duree += min(maintenant - self._tour, self.delai / 2)
        self._tour = maintenant
        return self.duree

    def repartir(self) -> None:
        self.duree = 0.0


# ---------------------------------------------------------------- actions
ESSAIS_RESTAURATION, PAUSE_RESTAURATION_S = 5, 1.0
INSISTER_SEUL = 12  # logiciel principal disparu : personne d'autre ne remettra l'origine, on insiste une minute


def restaurer(dossier: Path, motif: str) -> bool | None:
    """Remet l'origine enregistrée. None : rien à restaurer ; False : ÉCHEC ; True : origine relue. Un pilote qui
    vient de planter refuse tout pendant quelques secondes, et l'ancienne connexion peut ne plus servir : en cas
    d'échec, la carte est rouverte et la remise retentée."""
    ok: bool | None = False
    for n in range(ESSAIS_RESTAURATION):
        if n:
            time.sleep(PAUSE_RESTAURATION_S)
        ok = _restaurer_une_fois(dossier, motif + (" (nouvelle tentative)" if n else ""))
        if ok is not False:
            break
        fermer_pilote()  # connexion rouverte à la tentative suivante
    return ok


def _restaurer_une_fois(dossier: Path, motif: str) -> bool | None:
    from ..modeles import Mode
    from .bornes import calculer_bornes
    from .garde import Garde
    from .origine import FICHIER, origine_notee

    if not (dossier / FICHIER).exists():
        return None
    try:
        pilote = ouvrir_pilote(dossier)
        if pilote is None:
            return None
        bornes = calculer_bornes(pilote.marque, Mode.OC_UV, pilote.plages(), origine_notee(dossier, pilote))
        nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
        journal = Journal(dossier / "essais.jsonl")
        return Garde(pilote, bornes, journal, non_relisibles=nr).restaurer("surveillant : " + motif)
    except Exception:  # noqa: BLE001 - le surveillant ne doit jamais s'arrêter sur une erreur
        return False


def lire_temperature(dossier: Path) -> float | None:
    """Température du GPU lue par le surveillant lui-même (lecture seule)."""
    try:
        pilote = ouvrir_pilote(dossier)
        return None if pilote is None else pilote.capteurs(0.0).temp_gpu
    except Exception:  # noqa: BLE001 - capteurs muets, bibliothèque absente… : le surveillant continue
        return None


def _alerter(dossier: Path, motif: str, ok: bool | None) -> None:
    """``motif`` : dans la langue du logiciel, comme l'alerte (c'est le logiciel principal qui la montre)."""
    etat = (tr("réglages d'origine remis") if ok else tr("rien à remettre") if ok is None
            else tr("ÉCHEC de la remise des réglages d'origine"))
    with contextlib.suppress(OSError):  # disque plein : continuer à surveiller (le logiciel principal le voit aussi)
        _ecrire_atomique(dossier / FICHIER_ALERTE, f"{motif} ({etat})")


def surveiller(dossier: Path, pid: int, delai: float = config.SURVEILLANT_DELAI_S, intervalle: float = 0.2,
               temp_max: float = config.Temperatures().gpu + config.SURVEILLANT_MARGE_TEMP,
               duree_temp: float = config.DEPASSEMENT_TEMP_S,
               vivant: Callable[[int], bool] = processus_vivant) -> str:
    """Surveille jusqu'à la fin normale ou la disparition du logiciel principal. Renvoie ce qui s'est passé."""
    signal = Silence(dossier / FICHIER_SIGNAL, delai)
    _ecrire_atomique(dossier / FICHIER_PRET, str(os.getpid()))
    evenements: list[str] = []
    fige = False
    chaud_depuis: float | None = None
    while True:
        if (dossier / FICHIER_FIN).exists():
            return " ; ".join(evenements + ["fin normale"])
        if not vivant(pid):
            for _ in range(INSISTER_SEUL):  # le pilote a pu planter avec lui : il ne répond qu'une fois redémarré
                if restaurer(dossier, "le logiciel principal a disparu") is not False:
                    break
            return " ; ".join(evenements + ["processus disparu"])
        silence = signal.tour()
        if silence > delai and not fige:
            ok = restaurer(dossier, f"aucun signal de vie depuis {silence:.0f} s (logiciel figé)")
            _alerter(dossier, tr("aucun signal de vie depuis {duree} s : logiciel figé", duree=f"{silence:.0f}"), ok)
            evenements.append("logiciel figé")
            fige = ok is not False
            if not fige:  # échec : retenté après un nouveau silence, tant que le logiciel ne donne pas signe de vie
                signal.repartir()
        elif silence <= delai:
            fige = False
        t = lire_temperature(dossier)
        if t is not None and t > temp_max:
            chaud_depuis = chaud_depuis if chaud_depuis is not None else time.monotonic()
            if time.monotonic() - chaud_depuis >= duree_temp:
                ok = restaurer(dossier, f"température {t:.0f} °C au-delà de {temp_max:.0f} °C")
                _alerter(dossier, tr("température de {degres} °C, au-delà de {limite} °C", degres=f"{t:.0f}",
                                     limite=f"{temp_max:.0f}"), ok)
                evenements.append("température trop haute")
                chaud_depuis = None
        else:
            chaud_depuis = None
        time.sleep(intervalle)


# ---------------------------------------------------------------- côté logiciel principal
class SurveillantAbsent(Exception):
    """Le surveillant n'a pas démarré : aucune recherche ne doit commencer."""


class LienSurveillant:
    """Lance le surveillant, attend qu'il soit prêt, envoie le signal de vie et lit ses alertes."""

    def __init__(self, dossier: Path, temp_max: float = config.Temperatures().gpu,
                 delai: float = config.SURVEILLANT_DELAI_S, attente_s: float = 15.0,
                 lanceur: Callable[..., subprocess.Popen] = subprocess.Popen,
                 avant_signal: Callable[[], None] | None = None) -> None:
        self.dossier = dossier
        self.temp_max = temp_max + config.SURVEILLANT_MARGE_TEMP
        self.delai = delai
        self.attente_s = attente_s
        self.lanceur = lanceur
        self.avant_signal = avant_signal or (lambda: None)  # ex. : enregistrer l'état de la carte simulée
        self.processus: subprocess.Popen | None = None
        self._dernier = float("-inf")

    def commande(self) -> list[str]:
        args = ["--dossier", str(self.dossier), "--pid", str(os.getpid()), "--delai", str(self.delai),
                "--temp-max", str(self.temp_max)]
        if getattr(sys, "frozen", False):  # version installée : exécutable séparé (installateur/gpu-tuner.spec)
            nom = "gpu-tuner-surveillant.exe" if os.name == "nt" else "gpu-tuner-surveillant"
            return [str(Path(sys.executable).with_name(nom)), *args]
        return [sys.executable, "-m", "gpu_tuner.securite.surveillant", *args]

    def demarrer(self) -> None:
        for f in (FICHIER_PRET, FICHIER_ALERTE, FICHIER_FIN):
            (self.dossier / f).unlink(missing_ok=True)
        ecrire_signal(self.dossier)
        try:
            self.processus = self.lanceur(self.commande(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            raise SurveillantAbsent(tr("Le processus de surveillance n'a pas pu être lancé ({erreur}) : recherche "
                                       "refusée, rien n'a été modifié.", erreur=e)) from e
        fin = time.monotonic() + self.attente_s
        pret = self.dossier / FICHIER_PRET
        while time.monotonic() < fin:
            if pret.exists() and pret.read_text(encoding="utf-8").strip() == str(self.processus.pid):
                return
            if self.processus.poll() is not None:
                break
            time.sleep(0.02)
        self._arreter_processus()
        raise SurveillantAbsent(tr("Le processus de surveillance n'a pas démarré : recherche refusée, rien n'a été "
                                   "modifié (sans lui, un logiciel figé laisserait un réglage d'essai actif)."))

    def battement(self) -> None:
        """À chaque tic du moteur. Lève ArretSecurite si le surveillant a agi ou s'est arrêté."""
        maintenant = time.monotonic()
        if maintenant - self._dernier < 0.5:
            return
        self._dernier = maintenant
        from ..moteur import ArretSecurite  # import tardif : le surveillant n'a pas besoin du moteur

        alerte = self.dossier / FICHIER_ALERTE
        if alerte.exists():
            raise ArretSecurite(tr("Recherche arrêtée par le surveillant : {motif}.",
                                   motif=alerte.read_text(encoding="utf-8").strip()), reprenable=True)
        if self.processus is not None and self.processus.poll() is not None:
            raise ArretSecurite(tr("Le processus de surveillance s'est arrêté : recherche arrêtée par prudence."),
                                reprenable=True)
        self.avant_signal()
        ecrire_signal(self.dossier)

    def terminer(self, origine_remise: bool) -> None:
        """Fin de la recherche. « Fin normale » seulement si l'origine a été remise et relue : sinon le
        surveillant reste actif et retente la restauration quand le logiciel principal se ferme."""
        if not origine_remise:
            return
        try:
            _ecrire_atomique(self.dossier / FICHIER_FIN, "1")
        except OSError:  # disque plein : plus rien à remettre ; il enlèverait sinon un réglage appliqué ensuite
            self._arreter_processus()
        if self.processus is not None:
            try:
                self.processus.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._arreter_processus()

    def _arreter_processus(self) -> None:
        if self.processus is not None and self.processus.poll() is None:
            self.processus.kill()
            self.processus.wait(timeout=10)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if "--ventilateurs" in arguments:
        from . import ventilateurs, ventilateurs_amd

        dossier = Path(arguments[arguments.index("--dossier") + 1])
        if ventilateurs_amd.concerne(dossier):
            return ventilateurs_amd.au_demarrage(dossier)
        return ventilateurs.relancer_ancienne_tache(dossier)
    p = argparse.ArgumentParser(description="Surveillant Gpu-auto-tweak")
    p.add_argument("--dossier", required=True)
    p.add_argument("--pid", type=int, required=True)
    p.add_argument("--delai", type=float, default=config.SURVEILLANT_DELAI_S)
    p.add_argument("--temp-max", type=float, default=config.Temperatures().gpu + config.SURVEILLANT_MARGE_TEMP)
    a = p.parse_args(argv)
    langue.activer()  # celle du logiciel principal, transmise avec les variables d'environnement
    resultat = surveiller(Path(a.dossier), a.pid, a.delai, temp_max=a.temp_max)
    try:  # sortie absente (exécutable sans console) ou encodage limité : le surveillant ne doit pas planter
        reconfigurer = getattr(sys.stdout, "reconfigure", None)
        if reconfigurer is not None:
            reconfigurer(encoding="utf-8", errors="replace")
        print(resultat, flush=True)
    except (OSError, ValueError, AttributeError):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
