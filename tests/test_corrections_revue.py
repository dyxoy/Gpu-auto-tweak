"""Un test par problème relevé lors de la revue (mode simulé uniquement).

Chaque test échouait sur le code d'avant les corrections et décrit le scénario concret qu'il couvre.
Ce qui demande Windows ou une vraie carte n'est pas prouvé ici : « à tester sur le PC ».
"""

from __future__ import annotations

import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from gpu_tuner.analyse.criteres import ResultatCharge, juger
from gpu_tuner.config import Options
from gpu_tuner.interface import cli
from gpu_tuner.journal import DEBUT_SESSION, ECRITURE, ORIGINE, Journal, lire_journal
from gpu_tuner.materiel.base import ErreurPilote
from gpu_tuner.materiel.choix import ChoixImpossible, choisir_carte
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.carte import CarteSimulee, RedemarrageSimule
from gpu_tuner.modeles import Duree, Echantillon, InfoGPU, Marque, Mode, TypeCharge, Verdict
from gpu_tuner.moteur import Session
from gpu_tuner.securite import surveillant
from gpu_tuner.securite.demarrage import decider, executer_tache
from gpu_tuner.securite.garde import RefusReglage
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme.simule import SystemeSimule
from tests.aides import environnement

RAPIDE = ["--duree", "rapide"]
OC = Options(mode=Mode.OC, duree=Duree.RAPIDE)


def etat_carte(dossier: Path) -> CarteSimulee:
    return CarteSimulee.charger(dossier / "etat_carte.json")


class MortDuProcessus(BaseException):
    """Comme un arrêt brutal : rien ne l'intercepte (ni `except Exception`, ni Ctrl+C)."""


# ---------------------------------------------------------------- Ctrl+C
def test_ctrl_c_pendant_un_essai_remet_l_origine(tmp_path, monkeypatch):
    def interrompre(self, plan, applique, deja, **k):
        raise KeyboardInterrupt  # Ctrl+C pendant les charges du premier essai
    monkeypatch.setattr(Session, "_executer_plan", interrompre)
    cli.main(["--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia", "--mode", "oc", *RAPIDE])
    carte = etat_carte(tmp_path)
    assert carte.reglage == carte.origine, f"réglage d'essai laissé actif : {carte.reglage}"
    fin = lire_journal(tmp_path / "essais.jsonl").entrees[-1]
    assert fin.get("origine_remise") is True and "Ctrl+C" in fin.get("motif", ""), fin


# ---------------------------------------------------------------- capteur de température muet
def test_temperature_muette_arrete_la_recherche(tmp_path):
    carte = creer_carte("nvidia", 1, temperature_muette_apres_lectures=40)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC)
    assert res.statut == "arret" and "température" in res.motif.lower(), (res.statut, res.motif)
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- plafond accepté sans effet
def test_plafond_sans_effet_n_est_pas_valide(tmp_path):
    carte = creer_carte("nvidia", 1, verrou_sans_effet=True)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.UV, duree=Duree.RAPIDE))
    assert res.statut != "valide", f"undervolt validé alors que le plafond n'a jamais été appliqué : {res.final}"
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- mesure finale
def test_plantage_pendant_la_mesure_finale_n_est_pas_valide(tmp_path, monkeypatch):
    drapeau = {"mesure": False}
    origine_ev = SystemeSimule.evenements_depuis

    def evenements(self, t):
        return [("nvlddmkm", 153)] if drapeau["mesure"] else origine_ev(self, t)
    monkeypatch.setattr(SystemeSimule, "evenements_depuis", evenements)

    def observateur(evt, d):
        if evt == "essai" and d["phase"] == "mesure":
            drapeau["mesure"] = True
    carte = creer_carte("nvidia", 1)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC, observateur=observateur)
    assert drapeau["mesure"], "la mesure finale n'a pas été refaite"
    assert res.statut != "valide", "réinitialisation du pilote pendant la mesure finale, profil quand même validé"


# ---------------------------------------------------------------- surveillant
class FauxKernel32:
    """Imitation des appels Windows utilisés (OpenProcess, GetExitCodeProcess, CloseHandle)."""

    def __init__(self, ouvert: bool, code_sortie: int = 259) -> None:
        self.ouvert, self.code_sortie, self.fermes = ouvert, code_sortie, 0

    def OpenProcess(self, droits, heriter, pid):  # noqa: N802 - nom de la fonction Windows
        return 1234 if self.ouvert else 0

    def GetExitCodeProcess(self, h, ref):  # noqa: N802
        ref._obj.value = self.code_sortie
        return 1

    def CloseHandle(self, h):  # noqa: N802
        self.fermes += 1


@pytest.mark.parametrize(("noyau", "erreur", "attendu"), [
    (FauxKernel32(True, 259), 0, True),     # STILL_ACTIVE
    (FauxKernel32(True, 0), 0, False),      # processus terminé
    (FauxKernel32(False), 87, False),       # aucun processus de ce numéro
    (FauxKernel32(False), 5, True),         # accès refusé : il existe
])
def test_processus_vivant_sous_windows_sans_os_kill(monkeypatch, noyau, erreur, attendu):
    def kill(pid, sig):  # sous Windows, os.kill(pid, 0) enverrait CTRL_C_EVENT : ne doit pas être utilisé
        raise AssertionError("os.kill utilisé sous Windows")
    monkeypatch.setattr(os, "kill", kill)
    assert surveillant._vivant_windows(42, noyau, derniere_erreur=lambda: erreur) is attendu
    if erreur == 0:  # par la fonction publique, chemin Windows choisi par os.name == "nt"
        assert surveillant.processus_vivant(42, systeme="nt", kernel32=noyau) is attendu


def test_recherche_refusee_si_le_surveillant_ne_demarre_pas(tmp_path, monkeypatch):
    vrai = subprocess.Popen

    def lanceur(args, **kw):  # comme un exécutable qui ne comprend pas sa ligne de commande
        return vrai([sys.executable, "-c", "import sys; sys.exit(2)"], **kw)
    original = surveillant.LienSurveillant.__init__

    def init(self, *a, **kw):
        original(self, *a, **kw)
        self.lanceur = lanceur
    monkeypatch.setattr(surveillant.LienSurveillant, "__init__", init)
    code = cli.main(["--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia", "--mode", "oc", *RAPIDE])
    assert code == 6
    assert not etat_carte(tmp_path).appels_ecriture, "recherche menée sans surveillant"


def test_surveillant_toujours_actif_apres_une_alerte(tmp_path):
    surveillant.ecrire_signal(tmp_path)  # le dernier : le logiciel est figé
    t = threading.Thread(target=surveillant.surveiller, args=(tmp_path, os.getpid(), 0.5, 0.05), daemon=True)
    t.start()
    fin = time.monotonic() + 20
    while not (tmp_path / surveillant.FICHIER_ALERTE).exists() and time.monotonic() < fin:
        time.sleep(0.05)
    time.sleep(0.2)
    vivant = t.is_alive()
    (tmp_path / surveillant.FICHIER_FIN).write_text("1")
    t.join(2)
    assert vivant, "le surveillant s'est arrêté : le reste de la recherche n'est plus protégé"
    assert (tmp_path / surveillant.FICHIER_ALERTE).exists(), "alerte non transmise au logiciel principal"


def test_surveillant_surveille_la_temperature(tmp_path):
    carte = creer_scenario("nvidia", 1)
    carte.chemin = str(tmp_path / "etat_carte.json")
    (tmp_path / "origine.json").write_text(json.dumps(carte.origine))
    carte.reglage["decalage_gpu_mhz"] = 150
    carte.temperature = 120.0
    carte.sauvegarder()
    surveillant.ecrire_signal(tmp_path)
    t = threading.Thread(target=surveillant.surveiller, args=(tmp_path, os.getpid(), 10.0, 0.05),
                         kwargs={"temp_max": 95.0, "duree_temp": 0.2}, daemon=True)
    t.start()
    for _ in range(10):
        time.sleep(0.1)
        surveillant.ecrire_signal(tmp_path)
    (tmp_path / surveillant.FICHIER_FIN).write_text("1")
    t.join(2)
    assert etat_carte(tmp_path).reglage == carte.origine, "120 °C sans réaction du surveillant (SPEC §12.5)"


def test_fin_normale_seulement_si_origine_remise(tmp_path):
    lien = surveillant.LienSurveillant(tmp_path)
    lien.terminer(origine_remise=False)
    assert not (tmp_path / surveillant.FICHIER_FIN).exists()
    lien.terminer(origine_remise=True)
    assert (tmp_path / surveillant.FICHIER_FIN).exists()


# ---------------------------------------------------------------- restauration ratée
def test_echec_de_restauration_signale(tmp_path, monkeypatch):
    def echec(self, jeton, origine):
        raise ErreurPilote("restauration", "le pilote ne répond plus")
    monkeypatch.setattr(PiloteNvml, "restaurer_origine", echec)
    carte = creer_carte("nvidia", 1)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC)
    assert res.statut == "restauration_echouee" and "échec" in res.motif.lower(), (res.statut, res.motif)
    assert res.final is None and not res.origine_remise
    assert not (tmp_path / "profil.json").exists(), "profil enregistré alors que l'origine n'est pas remise"


# ---------------------------------------------------------------- tâche de démarrage
def test_autre_carte_du_meme_modele_pas_de_reapplication():
    c1, c2 = creer_carte("nvidia", 1), creer_carte("nvidia", 256)
    assert c1.pci_id == c2.pci_id  # même modèle
    p1, p2 = pilote_pour(c1), pilote_pour(c2)
    assert p1.identifier().empreinte() != p2.identifier().empreinte()
    profil = {"empreinte": p1.identifier().empreinte(), "valide": True, "mode": "oc",
              "reglage": p1.lire_reglage().avec(decalage_gpu_mhz=150).en_dict(),
              "origine": p1.lire_reglage().en_dict()}
    d = decider(profil, p2.identifier().empreinte(), arret_anormal=False, recherche_interrompue=False, accord=True)
    assert not d.reappliquer


def test_recherche_en_cours_sans_essai_ouvert_pas_de_reapplication(tmp_path):
    carte = creer_carte("nvidia", 1)
    p = pilote_pour(carte)
    o = p.lire_reglage()
    (tmp_path / "profil.json").write_text(json.dumps({
        "empreinte": p.identifier().empreinte(), "valide": True, "mode": "oc",
        "reglage": o.avec(decalage_gpu_mhz=90).en_dict(), "origine": o.en_dict()}))
    j = Journal(tmp_path / "essais.jsonl", synchroniser=False)
    j.ecrire(DEBUT_SESSION, empreinte=p.identifier().empreinte(), mode="oc", duree="rapide")
    j.ecrire(ORIGINE, reglage=o.en_dict())
    j.ecrire(ECRITURE, etape="avant", essai=None, demande=o.avec(decalage_vram_mhz=100).en_dict())
    d = executer_tache(p, tmp_path, arret_anormal=False, accord=True)  # PC figé, sans Kernel-Power
    assert not d.reappliquer


# ---------------------------------------------------------------- calibration VRAM
def test_plantage_pendant_la_calibration_vram_est_trace(tmp_path, monkeypatch):
    origine_ex = Session.executer_charge

    def executer(self, charge, duree_s, index_outil=0):
        if duree_s == 30:  # charge légère de la mesure d'unité VRAM
            self.systeme.carte.redemarrer()
            raise RedemarrageSimule()
        return origine_ex(self, charge, duree_s, index_outil)
    monkeypatch.setattr(Session, "executer_charge", executer)
    carte = creer_carte("amd", 1)
    with pytest.raises(RuntimeError):
        rechercher_en_simulation(carte, tmp_path, OC, max_redemarrages=0)
    en_cours = lire_journal(tmp_path / "essais.jsonl").essai_en_cours()
    assert en_cours is not None and en_cours.get("phase") == "calibration_vram", en_cours


# ---------------------------------------------------------------- critères
def _ech(**kw):
    base = dict(t=1.0, temp_gpu=60.0, puissance_w=200.0, freq_gpu=1800.0, freq_vram=10000.0)
    base.update(kw)
    return Echantillon(**base)


def test_code_de_sortie_anormal_est_instable():
    rc = ResultatCharge(TypeCharge.LOURDE, "outil", 60, code_sortie=3, plantage=False, echantillons=[_ech()])
    assert juger(Marque.NVIDIA, [rc], score_attendu=None, t=0.01, frequence_visee=None).verdict == Verdict.INSTABLE


def test_charge_sans_fin_est_instable():
    rc = ResultatCharge(TypeCharge.LOURDE, "outil", 60, sans_fin=True, echantillons=[_ech()])
    assert juger(Marque.NVIDIA, [rc], score_attendu=None, t=0.01, frequence_visee=None).verdict == Verdict.INSTABLE


def test_point_vise_sous_bridage_non_concluant():
    # SPEC §10.3 : plus de 25 % de mesures bridées pendant la charge légère → fréquence visée non vérifiable.
    rc = ResultatCharge(TypeCharge.LEGERE, "outil", 60, echantillons=[_ech(bride_puissance=True) for _ in range(10)])
    j = juger(Marque.NVIDIA, [rc], score_attendu=None, t=0.01, frequence_visee=1800.0)
    assert j.verdict == Verdict.NON_CONCLUANT and j.point_non_atteint


def test_frequence_au_dessus_du_plafond_detectee():
    rc = ResultatCharge(TypeCharge.LEGERE, "outil", 60, echantillons=[_ech(freq_gpu=2100.0) for _ in range(10)])
    j = juger(Marque.NVIDIA, [rc], score_attendu=None, t=0.01, frequence_visee=None, plafond=1500.0)
    assert j.verdict != Verdict.STABLE and j.plafond_depasse


def test_score_absent_non_concluant():
    rc = ResultatCharge(TypeCharge.SCORE, "outil", 0, score=None, echantillons=[_ech()])
    j = juger(Marque.NVIDIA, [rc], score_attendu=1000.0, t=0.01, frequence_visee=None)
    assert j.verdict == Verdict.NON_CONCLUANT


# ---------------------------------------------------------------- outil qui plante sans message
def test_plantage_silencieux_jamais_garde(tmp_path):
    carte = creer_carte("nvidia", 3, plantage_silencieux=True, proba_plantage_outil_seul=1.0, proba_redemarrage=0.0)
    res, s = rechercher_en_simulation(carte, tmp_path, OC)
    assert carte.reglage == carte.origine
    if res.final is not None:  # tout réglage gardé a passé ses essais sans plantage silencieux
        assert all(e.stable for e in s.historique if e.reglage == res.final.en_dict() and e.phase == "mesure")


# ---------------------------------------------------------------- nouvelle recherche dans le même dossier
def test_nouvelle_recherche_remesure(tmp_path):
    for _ in range(2):
        rechercher_en_simulation(creer_carte("nvidia", 1), tmp_path, OC)
    j = lire_journal(tmp_path / "essais.jsonl")
    debuts = [i for i, e in enumerate(j.entrees) if e["type"] == DEBUT_SESSION]
    n1 = sum(e["type"] == "essai_prevu" for e in j.entrees[debuts[0]:debuts[1]])
    n2 = sum(e["type"] == "essai_prevu" for e in j.entrees[debuts[1]:])
    refs = sum(e["type"] == "reference" for e in j.entrees)
    assert refs == 2 and n2 >= n1 // 2, f"2e recherche : {n2} essais réels (1re : {n1}), {refs} référence(s)"


# ---------------------------------------------------------------- reprise sans confirmation
def test_reprise_refusee_sans_terminal(tmp_path, monkeypatch):
    def mourir(self, plan, applique, deja, **k):
        raise MortDuProcessus
    with monkeypatch.context() as m:
        m.setattr(Session, "_executer_plan", mourir)
        with pytest.raises(MortDuProcessus):
            cli.main(["--dossier", str(tmp_path), "rechercher", "--simulation", "nvidia", "--mode", "oc",
                      "--sans-surveillant", *RAPIDE])
    assert lire_journal(tmp_path / "essais.jsonl").essai_en_cours() is not None
    monkeypatch.setattr(sys, "stdin", io.StringIO("o\n"))  # lancé par une tâche planifiée : pas de terminal
    code = cli.main(["--dossier", str(tmp_path), "reprendre"])
    entrees = lire_journal(tmp_path / "essais.jsonl").entrees
    debuts = [i for i, e in enumerate(entrees) if e["type"] == DEBUT_SESSION]
    apres = [e["type"] for e in entrees[debuts[-1]:]]
    # Refus : l'essai coupé est clos comme instable, l'origine est remise, AUCUN nouvel essai.
    assert code != 0 and "essai_prevu" not in apres, f"reprise effectuée sans confirmation (SPEC §12.7) : {apres}"
    carte = etat_carte(tmp_path)
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- interface graphique
def test_fermer_la_fenetre_met_la_recherche_en_pause(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets

    from gpu_tuner.interface.gui import FenetrePrincipale
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    # Ralenti assez pour que la recherche entière (des centaines de battements) ne puisse pas finir avant
    # la fermeture, même sur une machine de CI chargée (échec intermittent sous Windows avec 2 ms).
    f = FenetrePrincipale(tmp_path, confirmer=lambda t: True, ralentir_s=0.05)
    f.demarrer()
    t0 = time.time()
    while (f.travailleur.session is None or not f.travailleur.session.historique) and time.time() - t0 < 60:
        app.processEvents()
        time.sleep(0.01)
    assert f.fil.isRunning(), "la recherche s'est terminée avant la fermeture : le test ne vérifie rien"
    f.close()  # attend la fin du fil : origine remise avant de rendre la main
    app.processEvents()
    assert f.fil.isFinished(), "fenêtre fermée : le fil tourne encore"
    j = lire_journal(tmp_path / "essais.jsonl")
    assert j.etat_derniere_session() == "pause" and j.essai_en_cours() is None  # l'avancée est gardée
    carte = etat_carte(tmp_path)
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- désinstallation
def test_desinstallation_remet_l_origine_et_desactive_le_profil(tmp_path):
    rechercher_en_simulation(creer_carte("nvidia", 1), tmp_path, OC)
    assert (tmp_path / "profil.json").exists()
    assert cli.main(["--dossier", str(tmp_path), "desinstallation"]) == 0
    assert not (tmp_path / "profil.json").exists() and (tmp_path / "profil.desactive.json").exists()


def test_desinstallation_efface_les_outils_telecharges(tmp_path, capsys):
    jeu = tmp_path / "outils_externes" / "SuperTuxKart-1.5-win" / "stk-code" / "data" / "x"
    jeu.parent.mkdir(parents=True)
    jeu.write_bytes(b"x")
    autre = tmp_path / "materiel" / "garder.txt"  # rien d'autre n'est touché
    autre.parent.mkdir()
    autre.write_bytes(b"x")
    assert cli.main(["--dossier", str(tmp_path), "desinstallation"]) == 0
    assert not (tmp_path / "outils_externes").exists() and autre.exists()
    assert "SuperTuxKart" in capsys.readouterr().out


# ---------------------------------------------------------------- garde
def test_garde_refuse_decalage_sans_plafond_en_undervolting():
    _, _, garde = environnement("nvidia", 1, mode=Mode.UV)
    with pytest.raises(RefusReglage):
        garde.valider(garde.origine.avec(decalage_gpu_mhz=300, plafond_gpu_mhz=0))


def test_refus_de_la_garde_journalise(tmp_path):
    j = Journal(tmp_path / "j.jsonl", synchroniser=False)
    _, _, garde = environnement("nvidia", 1, mode=Mode.OC, journal=j)
    with pytest.raises(RefusReglage):
        garde.appliquer(garde.origine.avec(decalage_gpu_mhz=5000))
    assert [e["type"] for e in lire_journal(tmp_path / "j.jsonl").entrees] == ["refus"]


# ---------------------------------------------------------------- non concluant répété
def test_non_concluant_repete_met_en_pause(tmp_path):
    def agiter(s):
        s.tests_avec_activite = 10_000  # quelqu'un utilise le PC pendant toute la recherche
    carte = creer_carte("nvidia", 1)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC, configurer_systeme=agiter)
    assert res.statut == "pause", (res.statut, res.motif)
    assert carte.reglage == carte.origine


# ---------------------------------------------------------------- réglages déjà modifiés au départ
def test_reglage_modifie_au_depart_signale(tmp_path):
    carte = creer_carte("nvidia", 1)
    carte.reglage["decalage_gpu_mhz"] = 150  # laissé par un autre logiciel
    res, _ = rechercher_en_simulation(carte, tmp_path, OC)
    assert any("usine" in a for a in res.avertissements), res.avertissements
    assert list((tmp_path / "sauvegardes").glob("depart-*.json"))


def test_reglage_modifie_au_depart_remis_a_l_usine_si_accepte(tmp_path):
    carte = creer_carte("nvidia", 1)
    usine = dict(carte.reglage)
    carte.reglage["decalage_gpu_mhz"] = 150
    res, _ = rechercher_en_simulation(carte, tmp_path, OC, proposer_usine=lambda actuel, usine: True)
    assert res.origine.en_dict() == usine and carte.reglage == usine


# ---------------------------------------------------------------- choix de la carte
def _info(nom, integree=False):
    return InfoGPU(marque=Marque.NVIDIA, nom=nom, pci_id="2684", pilote_version="1", generation="ada",
                   vram_mo=8192, integree=integree)


def test_choix_de_carte():
    assert choisir_carte([_info("iGPU", True), _info("RTX")], None) == 1
    with pytest.raises(ChoixImpossible):
        choisir_carte([_info("RTX A"), _info("RTX B")], None)  # plusieurs cartes : choix explicite
    with pytest.raises(ChoixImpossible):
        choisir_carte([_info("iGPU", True)], 0)  # jamais un GPU intégré
    assert choisir_carte([_info("RTX A"), _info("RTX B")], 1) == 1


# ---------------------------------------------------------------- ADLX : succès explicite seulement
def test_adlx_succes_explicite_seulement():
    from gpu_tuner.materiel.amd_adlx import _ok

    class Res:
        def __init__(self, name):
            self.name = name
    assert _ok(Res("ADLX_OK")) and _ok(0)
    assert not _ok(None) and not _ok(Res("ADLX_FAIL")) and not _ok(1) and not _ok(True)


# ---------------------------------------------------------------- contrôle des écritures
def test_verifier_ecritures_voit_un_appel_indirect(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import verifier_ecritures as ve
    (tmp_path / "contournement.py").write_text(
        "def f(pilote):\n    getattr(pilote.n, 'nvmlDevice' + 'SetGpcClkVfOffset')(pilote.h, 900)\n")
    assert ve.verifier(tmp_path), "écriture NVML hors garde non détectée"
    (tmp_path / "contournement.py").write_text("def f(x, nom):\n    getattr(x, nom)(1)\n")
    assert ve.verifier(tmp_path), "accès par nom calculé non signalé"


# ---------------------------------------------------------------- installateur
def test_source_sur_github_d_un_autre_compte_refusee():
    from gpu_tuner.installation.manifeste import ManifesteInvalide, OutilExterne, domaine_autorise, verifier
    o = OutilExterne(id="presentmon", nom="PresentMon", role="r", editeur="Intel", licence="MIT", url_licence="",
                     facultatif=False, requis_pour=["jeu"], version="2.6.1",
                     source="url:https://github.com/inconnu/PresentMon/releases/download/v2.6.1/PresentMon.exe",
                     domaines_editeur=["github.com"])
    with pytest.raises(ManifesteInvalide):
        verifier(o)  # hébergeur partagé sans compte
    compte = ["github.com/GameTechDev"]
    assert domaine_autorise("https://github.com/GameTechDev/PresentMon/x.exe", compte)
    assert not domaine_autorise("https://github.com/inconnu/PresentMon/x.exe", compte)
    assert not domaine_autorise("https://github.com/GameTechDevil/x.exe", compte)
    assert not domaine_autorise("https://ed.example@evil.example/x.exe", ["ed.example"])


def test_signataire_compare_exactement(tmp_path):
    from gpu_tuner.installation.gestionnaire import Etat, GestionnaireOutils, signataire_conforme
    from tests.test_installation import FausseSignature, FauxTelechargeur, FauxWinget, outil

    class Ex:
        def installer(self, f, o):
            return 0

    class Det:
        def version_installee(self, o):
            return None
    g = GestionnaireOutils([outil(signataire="Maxon")], FauxTelechargeur(), FauxWinget(),
                           FausseSignature("CN=Maxon Imitation Ltd"), Ex(), Det(), tmp_path)
    assert g.installer({"outil"}, accord=True).lignes[0].etat == Etat.REFUSE
    assert signataire_conforme('CN="Maxon", O=Maxon, C=DE', "maxon")


def test_winget_ignore_s_il_telecharge_hors_editeur(tmp_path):
    from gpu_tuner.installation.gestionnaire import GestionnaireOutils
    from tests.test_installation import FausseSignature, FauxTelechargeur, FauxWinget, outil

    class Ex:
        def installer(self, f, o):
            return 0

    class Det:
        def version_installee(self, o):
            return None
    w = FauxWinget(adresse="https://ailleurs.example/o.exe")
    tel = FauxTelechargeur()
    o = outil(source="winget:Editeur.Outil", url_editeur="https://ed.example/o.exe")
    GestionnaireOutils([o], tel, w, FausseSignature(), Ex(), Det(), tmp_path).installer({"outil"}, accord=True)
    assert not w.demandes, "manifeste winget communautaire suivi vers un autre domaine"


# ---------------------------------------------------------------- IA : rien ne sort du PC
def test_ia_ignore_le_mandataire(monkeypatch):
    from gpu_tuner.ia.conseiller import ConseillerOllama
    recu = []
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    srv.settimeout(3)
    port = srv.getsockname()[1]

    def accepter():
        try:
            c, _ = srv.accept()
            recu.append(c.recv(200))
            c.close()
        except OSError:
            pass
    th = threading.Thread(target=accepter, daemon=True)
    th.start()
    for v in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("HTTP_PROXY", f"http://127.0.0.1:{port}")  # mandataire d'entreprise (distant en vrai)
    monkeypatch.setenv("http_proxy", f"http://127.0.0.1:{port}")
    ConseillerOllama("http://127.0.0.1:9", delai_s=1).repondre("historique des essais")
    srv.close()
    th.join(1)
    assert not recu, f"requête envoyée au mandataire : {recu[:1]}"

