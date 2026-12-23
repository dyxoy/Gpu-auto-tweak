"""Mise à jour du pilote et tâche de démarrage (SPEC.md §12.7 bis) : notification en bas à droite quand le réglage
n'est pas remis ; case « Même après une mise à jour du pilote » pour le remettre quand même (même carte)."""

from __future__ import annotations

import sys

import pytest

from gpu_tuner import resultats
from gpu_tuner.interface.cli import carte_pour
from gpu_tuner.interface.materiel import (
    NOTIFICATION_REMIS,
    NOTIFICATIONS,
    TITRE_REMIS,
    TITRE_RETIRE,
    demarrage_dans,
)
from gpu_tuner.materiel.simulation import pilote_pour
from gpu_tuner.modeles import Reglage
from gpu_tuner.securite import demarrage as dem
from gpu_tuner.securite.bornes import PERSONNALISE

EMPREINTE = "nvidia|10de:2f04|sous|bios|591.44|abc"
PROFIL = {"valide": True, "empreinte": EMPREINTE}


@pytest.fixture
def app():
    from PySide6 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_decider_selon_le_pilote_et_la_carte():
    nouveau_pilote = EMPREINTE.replace("591.44", "600.10")
    autre_carte = EMPREINTE.replace("abc", "def")
    d = dem.decider(PROFIL, nouveau_pilote, False, False, True)
    assert not d.reappliquer and d.cause == dem.PILOTE and d.nouvelle_validation
    d = dem.decider(PROFIL, nouveau_pilote, False, False, True, garder_pilote=True)
    assert d.reappliquer and d.cause == dem.REMIS_NOUVEAU_PILOTE
    d = dem.decider(PROFIL, autre_carte, False, False, True, garder_pilote=True)  # jamais sur une autre carte
    assert not d.reappliquer and d.cause == dem.CARTE
    d = dem.decider(PROFIL, nouveau_pilote, True, False, True, garder_pilote=True)  # ni après un plantage
    assert not d.reappliquer and d.cause == dem.PLANTAGE
    assert dem.decider(PROFIL, EMPREINTE, False, False, True).cause == dem.REMIS


def _applique(tmp_path, garder_pilote: bool):
    carte = carte_pour(tmp_path, "nvidia-rtx50", 1)
    p = pilote_pour(carte)
    ok, motif = resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 150})
    assert ok, motif
    resultats.noter_demarrage(tmp_path, True)
    resultats.noter_maj_pilote(tmp_path, garder_pilote)
    origine = Reglage(resultats._profil(tmp_path)["origine"])
    resultats._garde(p, PERSONNALISE, origine).restaurer("redémarrage simulé")  # le redémarrage efface tout
    carte.pilote_version = "600.10"  # mise à jour du pilote pendant le redémarrage
    return carte, p


def test_pilote_mis_a_jour_reglage_retire_et_notification(tmp_path):
    carte, p = _applique(tmp_path, garder_pilote=False)
    vues: list[tuple[str, str]] = []
    assert demarrage_dans(tmp_path, p, arret_anormal=False, notifier=lambda t, x: vues.append((t, x))) == 3
    assert p.lire_reglage()["decalage_gpu_mhz"] == 0 and not resultats.reglage_applique(tmp_path)
    assert vues == [(TITRE_RETIRE, NOTIFICATIONS["pilote"] + " Cliquez ici pour ouvrir Gpu-auto-tweak.")]
    assert "mis à jour" in vues[0][1] and "« Mes résultats »" in vues[0][1]


def test_pilote_mis_a_jour_reglage_garde_si_case_cochee(tmp_path):
    carte, p = _applique(tmp_path, garder_pilote=True)
    vues: list[tuple[str, str]] = []
    assert demarrage_dans(tmp_path, p, arret_anormal=False, notifier=lambda t, x: vues.append((t, x))) == 0
    assert p.lire_reglage()["decalage_gpu_mhz"] == 150
    assert vues == [(TITRE_REMIS, NOTIFICATION_REMIS)]
    # Le redémarrage suivant, même pilote : remis sans nouvelle notification.
    origine = Reglage(resultats._profil(tmp_path)["origine"])
    resultats._garde(p, PERSONNALISE, origine).restaurer("redémarrage simulé")
    assert demarrage_dans(tmp_path, p, arret_anormal=False, notifier=lambda t, x: vues.append((t, x))) == 0
    assert len(vues) == 1 and p.lire_reglage()["decalage_gpu_mhz"] == 150
    # Après un plantage : rien n'est remis, et la notification le dit.
    resultats._garde(p, PERSONNALISE, origine).restaurer("redémarrage simulé")
    assert demarrage_dans(tmp_path, p, arret_anormal=True, notifier=lambda t, x: vues.append((t, x))) == 3
    assert vues[-1] == (TITRE_RETIRE, NOTIFICATIONS["plantage"] + " Cliquez ici pour ouvrir Gpu-auto-tweak.")


def test_dernier_arret_inconnu_reglage_retire(tmp_path, monkeypatch):
    """Windows ne dit pas comment le PC s'est arrêté (PowerShell bloqué) : le réglage n'est pas remis tout seul."""
    from gpu_tuner.systeme.windows import SystemeWindows

    carte, p = _applique(tmp_path, garder_pilote=True)
    vues: list[tuple[str, str]] = []
    monkeypatch.setattr(SystemeWindows, "__init__", lambda self: None)
    monkeypatch.setattr(SystemeWindows, "arret_anormal_avant_demarrage", lambda self, age: None)
    assert demarrage_dans(tmp_path, p, arret_anormal=None, notifier=lambda t, x: vues.append((t, x))) == 3
    assert p.lire_reglage()["decalage_gpu_mhz"] == 0 and not resultats.reglage_applique(tmp_path)
    assert vues == [(TITRE_RETIRE, NOTIFICATIONS["refus"] + " Cliquez ici pour ouvrir Gpu-auto-tweak.")]


@pytest.mark.parametrize("question", range(1, 60, 3))
@pytest.mark.parametrize("duree", [2, 9, 40, 10**6, None])  # None : jusqu'à ce que la connexion soit vraiment rouverte
def test_la_carte_se_tait_pendant_la_tache(tmp_path, monkeypatch, question, duree):
    """Le pilote redémarre pile à ce moment-là : la tâche insiste une minute, et ne dit « réglages d'origine » que si
    c'est vrai. Avant, un seul essai : une partie du réglage pouvait rester sur la carte sans que rien ne le dise."""
    from gpu_tuner.interface import materiel as reel
    from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
    from gpu_tuner.materiel.simulation import creer_scenario
    from gpu_tuner.materiel.simulation.nvml_simule import NVMLError, NvmlSimule
    from gpu_tuner.securite import surveillant as sv

    class Nvml(NvmlSimule):
        restantes, muette = 0, False

        def _c(self, h):
            self.restantes -= 1
            if self.restantes == 0:
                self._cartes[h].appels_muets = duree or 0
                self.muette = duree is None
            if self.muette:
                raise NVMLError(1)
            return super()._c(h)

        def nvmlShutdown(self):
            super().nvmlShutdown()
            self.muette = self.muette and self._ouvertures > 0

    carte = creer_scenario("nvidia-rtx50", 1)
    n = Nvml([carte])
    voulu = {"decalage_gpu_mhz": 150, "decalage_vram_mhz": 1400, "limite_puissance_w": carte.origine["limite_puissance_w"] - 40}
    avant = PiloteNvml(n, 0)
    ok, motif = resultats.appliquer_personnalise(avant, tmp_path, voulu)
    assert ok, motif
    avant.fermer()  # la tâche est un autre programme
    resultats.noter_demarrage(tmp_path, True)
    sv.ecrire_materiel(tmp_path, "nvidia", 0)
    carte.reglage.update(carte.origine)  # le redémarrage efface tout
    monkeypatch.setattr(sv, "ouvrir_nvml", lambda: n)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    monkeypatch.setattr(reel.time, "sleep", lambda s: None)
    vues: list[tuple[str, str]] = []
    n.restantes = question
    code = demarrage_dans(tmp_path, None, arret_anormal=False, notifier=lambda t, x: vues.append((t, x)))
    if code == 0:
        assert all(carte.reglage[k] == v for k, v in voulu.items()) and not vues
        return
    (titre, texte), = vues
    if "redémarrez le PC" in texte:  # toujours muette : dit comme c'est, et le réglage reste noté comme appliqué
        assert code == 1 and (duree or 0) >= 40 and titre == "Gpu-auto-tweak" and resultats.reglage_applique(tmp_path)
    else:
        assert titre == TITRE_RETIRE and texte.startswith(NOTIFICATIONS["refus"])
        assert carte.reglage == carte.origine
        assert code == (3 if not resultats.reglage_applique(tmp_path) else 1)


def test_tache_lance_l_interface_sans_terminal(monkeypatch, tmp_path):
    from gpu_tuner.systeme import reprise_auto, tache_demarrage

    exe = tmp_path / "gpu-tuner" / "gpu-tuner.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    cmd = tache_demarrage.commande(tmp_path / "donnees")
    assert cmd.startswith(str(exe)) and cmd.endswith("--demarrage") and "--hardware" not in cmd
    # La reprise après un plantage garde l'exécutable en ligne de commande, même créée depuis l'interface.
    assert reprise_auto.commande_relance(tmp_path).startswith(str(exe.with_name("gpu-tuner-cli.exe")))


def test_gpu_tuner_exe_demarrage_sans_fenetre(monkeypatch, tmp_path):
    from gpu_tuner.interface import gui, materiel

    vus = {}

    def demarrage(base, notifier=None):
        vus["base"], vus["notifier"] = base, notifier
        return 0

    monkeypatch.setattr(materiel, "demarrage", demarrage)
    monkeypatch.setattr(sys, "argv", ["gpu-tuner.exe", "--dossier", str(tmp_path), "--demarrage"])
    assert gui.main() == 0
    assert vus["base"] == tmp_path and callable(vus["notifier"])


def test_notification_sans_zone_de_notification(app):
    from gpu_tuner.systeme import notification

    # Écran virtuel des tests : pas de zone de notification, rien n'est montré et rien ne bloque.
    assert notification.afficher("titre", "texte", duree_s=1, au_clic=None) is False


def test_cases_de_la_fenetre(app, tmp_path):
    from gpu_tuner.interface.accueil import ATTENTION_PILOTE, FenetreAccueil
    from gpu_tuner.interface.cartes import CarteDemo

    vus: list[tuple[str, str]] = []
    reponses = iter([0, 1, None, 0])  # « Appliquer ce réglage » ; « Non, seulement maintenant » ; refusé ; accepté
    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, choisir=lambda t, x, o: (vus.append((t, x)),
                                                                                     next(reponses))[1],
                       informer=lambda t, x: vus.append((t, x)), saisir=lambda pl, pr: {"decalage_gpu_mhz": 60},
                       carte=CarteDemo(tmp_path))
    f.afficher_accueil()
    assert not f.case_pilote.isEnabled()
    f.reglage_personnalise()  # appliqué, sans le garder au démarrage
    assert resultats.reglage_applique(tmp_path)
    assert not f.case_pilote.isEnabled()  # seulement quand « Garder après un redémarrage » est cochée
    f.case_demarrage.click()
    assert f.case_demarrage.isChecked() and f.case_pilote.isEnabled() and not f.case_pilote.isChecked()

    f.case_pilote.click()  # avertissement refusé : rien n'est noté
    assert vus[-1] == ("Même après une mise à jour du pilote", ATTENTION_PILOTE)
    assert not f.case_pilote.isChecked() and not resultats.garder_maj_pilote(tmp_path)
    f.case_pilote.click()  # accepté
    assert f.case_pilote.isChecked() and resultats.garder_maj_pilote(tmp_path)

    f.case_demarrage.click()  # décocher la première décoche aussi la seconde
    assert not f.case_pilote.isChecked() and not f.case_pilote.isEnabled()
    assert not resultats.garder_maj_pilote(tmp_path)
