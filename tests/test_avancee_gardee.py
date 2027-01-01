"""Une recherche dure des heures : fenêtre fermée, Windows qui redémarre, carte muette, outil bloqué, surveillant arrêté
ou erreur imprévue ne font plus perdre l'avancée. Elle est mise en pause, la raison est montrée, et elle se reprend.

Cartes, outils et Windows imités. À tester sur le PC (la fin de session de Windows a aussi un essai sur un vrai
Windows : tests/test_vrai_windows.py)."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.installation import reseau
from gpu_tuner.interface import cli
from gpu_tuner.interface.materiel import ARRETE_AVANT, demarrage_dans
from gpu_tuner.journal import VALIDATION_ENTAMEE, lire_journal
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode, Reglage, TypeCharge, Verdict
from gpu_tuner.moteur import ResultatEssai, ResultatRecherche
from gpu_tuner.outils.base import Fin
from gpu_tuner.outils.essai_outils import commande_reelle
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import extinction, verrou, windows
from gpu_tuner.systeme import reprise_auto as ra
from tests.test_extinction import WindowsAvecQuelquun
from tests.test_notification_demarrage import _applique
from tests.test_recherche_reelle import Windows, arguments, lancer, preparer
from tests.test_reprise_auto import Schtasks, redemarrer
from tests.test_systeme_windows import Kernel32

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

OC = Options(mode=Mode.OC, duree=Duree.RAPIDE)


def chercher(dossier, carte=None, **k):
    return rechercher_en_simulation(carte or creer_carte("nvidia", 2), dossier, OC, **k)[0]


def reprendre(dossier, carte, **k):
    """Reprise : les essais déjà faits et la mesure de départ sont gardés, jamais refaits."""
    faits = [(e.numero, e.verdict) for e in resultats_connus(dossier)]
    res = chercher(dossier, carte, reprise=True, confirmer_reprise=lambda: True, **k)
    assert [x for x in ((e.numero, e.verdict) for e in res.historique) if x in faits] == faits
    assert len(lire_journal(dossier / "essais.jsonl").du_type("reference")) == 1
    return res


def resultats_connus(dossier):
    return [ResultatEssai.depuis_journal(e) for e in lire_journal(dossier / "essais.jsonl").du_type("verdict")]


def verifier_pause(res, dossier, carte):
    assert res.statut == "pause" and not res.demande and res.origine_remise, res.motif
    assert carte.reglage == carte.origine
    assert resultats.recherche_en_pause(dossier) is not None
    texte = resultats.texte_fin(dossier, res)
    assert texte.startswith(res.motif) and "Reprendre la recherche" in texte  # la raison, puis comment continuer


# ---------------------------------------------------------------- moteur
def test_carte_muette_pour_de_bon(tmp_path):
    carte = creer_carte("nvidia", 2, capteurs_muets_apres_lectures=400)
    res = chercher(tmp_path, carte, soufflerie=None)  # silence pendant une charge (pendant le refroidissement : test_refroidissement.py)
    verifier_pause(res, tmp_path, carte)
    assert "capteurs" in res.motif
    assert any(e.stable for e in res.historique)
    carte.pannes.capteurs_muets_apres_lectures = None  # le PC redémarré, la carte répond à nouveau
    assert reprendre(tmp_path, carte).statut == "valide"


def test_surveillant_arrete(tmp_path):
    """Tué par un antivirus ou fermé à la main : rien n'est perdu, mais l'essai en cours n'est plus tenu pour bon."""
    class Mort:
        def poll(self):
            return 1

    carte, lien, appels = creer_carte("nvidia", 2), sv.LienSurveillant(tmp_path), []

    def battement():
        appels.append(1)
        if len(appels) == 70:
            lien.processus, lien._dernier = Mort(), float("-inf")  # type: ignore[assignment]
        lien.battement()

    res = chercher(tmp_path, carte, battement=battement, soufflerie=None)  # 70 signes de vie : pendant le 1er essai
    verifier_pause(res, tmp_path, carte)
    assert "surveillance s'est arrêté" in res.motif
    coupe = lire_journal(tmp_path / "essais.jsonl").essai_en_cours()
    assert coupe is not None and coupe["reglage"]["decalage_gpu_mhz"] > 0
    assert Reglage(coupe["reglage"]) != resultats.recherche_en_pause(tmp_path).meilleur
    suite = reprendre(tmp_path, carte)
    assert suite.statut in ("valide", "aucun")
    assert any(e.numero == coupe["essai"] and e.verdict == Verdict.INSTABLE for e in suite.historique)
    assert suite.final is None or suite.final.en_dict() != coupe["reglage"]


def erreur_a(n):
    """Une erreur jamais prévue au n-ième essai."""
    def sur_session(s):
        executer, vus = s._executer_plan, []

        def piege(plan, applique, deja, **k):
            vus.append(1)
            if len(vus) == n:
                raise ZeroDivisionError("bogue")
            return executer(plan, applique, deja, **k)
        s._executer_plan = piege
    return sur_session


def test_erreur_imprevue_reprise_sans_tourner_en_rond(tmp_path):
    carte = creer_carte("nvidia", 2)
    res = chercher(tmp_path, carte, sur_session=erreur_a(4))
    verifier_pause(res, tmp_path, carte)
    assert "ZeroDivisionError" in res.motif
    res = reprendre(tmp_path, carte, sur_session=erreur_a(3))  # plus loin : l'avancée compte
    verifier_pause(res, tmp_path, carte)
    res = reprendre(tmp_path, carte, sur_session=erreur_a(1))  # la même tout de suite : reprendre ne sert à rien
    assert res.statut == "arret" and carte.reglage == carte.origine
    assert lire_journal(tmp_path / "essais.jsonl").etat_derniere_session() == "terminee"


def pause_au_test(n, charges):
    """L'utilisateur clique sur « Pause » au n-ième test de la validation longue ; `charges` : ce qui y est lancé."""
    def sur_session(s):
        executer, executer_plan = s.executer_charge, s._executer_plan

        def piege(type_, duree, index_outil=0):
            if s.test_long:
                charges.append(type_)
                if len(charges) == n:
                    s.pause_demandee = True
            return executer(type_, duree, index_outil=index_outil)

        def noter(plan, applique, deja, **k):
            s.test_long = TypeCharge.JEU in dict(plan)
            try:
                return executer_plan(plan, applique, deja, **k)
            finally:
                s.test_long = False
        s.test_long, s.executer_charge, s._executer_plan = False, piege, noter
    return sur_session


def test_pause_pendant_la_validation_longue(tmp_path):
    """RTX 5070 (31/12/2026) : chaque pause faisait refaire la demi-heure entière. Seul le test interrompu est refait."""
    T = TypeCharge
    complet = [T.LOURDE, T.LEGERE, T.CRENEAUX, T.JEU]
    carte, charges = creer_carte("nvidia", 2), []
    assert chercher(tmp_path, carte, sur_session=pause_au_test(4, charges)).statut == "pause"
    assert charges == complet  # coupé pendant le jeu
    entamee = [e for e in lire_journal(tmp_path / "essais.jsonl").entrees if e.get("cle") == VALIDATION_ENTAMEE]
    assert [e["valeur"] for e in entamee] == [["lourde", "legere", "creneaux"]]
    # Pause pendant la chauffe : ce qui était passé le reste. Puis la fin, carte chauffée, fréquence vérifiée.
    charges = []
    assert reprendre(tmp_path, carte, sur_session=pause_au_test(1, charges)).statut == "pause" and charges == [T.LOURDE]
    charges = []
    res = reprendre(tmp_path, carte, sur_session=pause_au_test(0, charges))
    assert res.statut == "valide" and charges[:2] == [T.LOURDE, T.JEU] and charges[-1] == T.LEGERE
    assert T.CRENEAUX not in charges and T.SCORE in charges
    validations = [e for e in res.historique if e.phase == "validation"]
    assert [e.verdict for e in validations] == [Verdict.NON_CONCLUANT] * 2 + [Verdict.STABLE]


def test_plantage_pendant_la_validation_ne_garde_rien(tmp_path):
    """Arrêt brutal : le réglage est instable, même si le début du test long était passé."""
    carte, charges = creer_carte("nvidia", 2), []

    class Mort(BaseException):
        pass

    def sur_session(s):
        pause_au_test(0, charges)(s)
        executer = s.executer_charge

        def mourir(type_, duree, index_outil=0):
            r = executer(type_, duree, index_outil=index_outil)
            if len(charges) == 3:
                raise Mort
            return r
        s.executer_charge = mourir
    with pytest.raises(Mort):
        chercher(tmp_path, carte, sur_session=sur_session)
    journal = lire_journal(tmp_path / "essais.jsonl")
    assert journal.essai_en_cours()["phase"] == "validation"
    assert not any(e.get("cle") == VALIDATION_ENTAMEE for e in journal.entrees)


def test_rien_a_garder_avant_la_mesure_de_depart(tmp_path):
    carte = creer_carte("nvidia", 2, capteurs_muets_apres_lectures=20)
    res = chercher(tmp_path, carte)
    assert res.statut == "arret" and resultats.recherche_en_pause(tmp_path) is None


def test_outil_ferme_par_windows_pendant_la_pause(tmp_path):
    """Windows qui s'éteint ferme aussi l'outil de test : le réglage essayé était compté comme un plantage."""
    vus = []

    def piege(session):
        outil = session.banc.pour(TypeCharge.LOURDE)[0]
        executer = outil.executer

        def executer_piege(charge, duree_s, contexte):
            vus.append(1)
            if len(vus) == 4:
                session.pause_demandee = True
                yield Fin(code_sortie=0x40010004)
                return
            yield from executer(charge, duree_s, contexte)
        outil.executer = executer_piege

    carte = creer_carte("nvidia", 2)
    res = chercher(tmp_path, carte, sur_session=piege)
    assert res.statut == "pause" and res.demande
    assert res.motif not in resultats.texte_fin(tmp_path, res)  # l'utilisateur sait pourquoi
    coupe = res.historique[-1]
    assert coupe.verdict == Verdict.NON_CONCLUANT and coupe.environnement
    suite = reprendre(tmp_path, carte)
    assert suite.statut == "valide" and suite.historique[len(res.historique)].reglage == coupe.reglage  # refait


def test_pause_automatique_expliquee(tmp_path):
    """Une autre application reste ouverte : la recherche se mettait en pause sans dire pourquoi, et la raison
    répétait la même phrase pour chaque charge."""
    def ouverte(session):
        session.systeme.applications_ouvertes = ("chrome",)
        session.systeme.autre_processus_gpu_depuis = lambda t: session.reference is not None

    carte = creer_carte("nvidia", 2)
    res = chercher(tmp_path, carte, sur_session=ouverte)
    verifier_pause(res, tmp_path, carte)
    assert res.motif.count("chrome") == 1, res.motif


def test_pause_automatique_a_la_mesure_de_depart_expliquee(tmp_path):
    def ouverte(session):
        session.systeme.applications_ouvertes = ("chrome",)
        session.systeme.autre_processus_gpu_depuis = lambda t: True

    res = chercher(tmp_path, sur_session=ouverte)
    assert res.statut == "pause" and res.motif.count("chrome") == 1, res.motif


# ---------------------------------------------------------------- fenêtre fermée
@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def attendre(app, condition, delai=60.0):
    fin = time.monotonic() + delai
    while not condition() and time.monotonic() < fin:
        app.processEvents()
        time.sleep(0.005)
    assert condition()


@pytest.fixture
def ouvrir(app):
    ouvertes = []

    def faire(dossier, **options):
        from gpu_tuner.interface.accueil import FenetreAccueil

        f = FenetreAccueil(dossier, confirmer=lambda t: True, choisir=lambda t, x, o: 0,
                           informer=lambda t, x: f.messages.append((t, x)), **options)
        f.messages = []
        ouvertes.append(f)
        f.show()
        return f

    yield faire
    for f in ouvertes:
        f.close()
        if f.fil is not None:
            f.fil.wait(20_000)


def ralentir(f, secondes):
    """La démonstration va 10 000 fois trop vite pour être arrêtée en route."""
    travailleur = f.carte.travailleur

    def lent(*a, **k):
        t = travailleur(*a, **k)
        t.ralentir_s = secondes
        return t
    f.carte.travailleur = lent


def test_fermer_la_fenetre_garde_l_avancee(app, ouvrir, tmp_path):
    f = ouvrir(tmp_path)
    ralentir(f, 0.02)
    f.lancer(Mode.OC)
    attendre(app, lambda: f.verdicts_vus)
    assert f.close(), "la fenêtre doit se fermer tout de suite"
    assert not f.fil.isRunning() and f.travailleur.carte.reglage == f.travailleur.carte.origine
    assert lire_journal(tmp_path / "essais.jsonl").pause_propre()

    f = ouvrir(tmp_path)
    f.lancer(Mode.OC, reprise=True)
    attendre(app, lambda: f.resultat is not None)
    assert f.resultat.statut == "valide"


def test_fermeture_pendant_une_etape_longue(app, ouvrir, tmp_path, monkeypatch):
    """La fenêtre reste affichée sans se figer, dit ce qu'elle attend, puis se ferme toute seule."""
    from gpu_tuner.interface import accueil

    monkeypatch.setattr(accueil, "FERMETURE_MS", 1)
    f = ouvrir(tmp_path)
    ralentir(f, 0.3)
    f.lancer(Mode.OC)
    attendre(app, lambda: f.travailleur.session is not None and f.travailleur.session.reference is None)
    assert not f.close() and f.isVisible() and "Fermeture" in f.etape.text()
    assert not f.close()  # croix cliquée deux fois
    attendre(app, lambda: not f.isVisible())
    assert not f.fil.isRunning() and f.travailleur.carte.reglage == f.travailleur.carte.origine


# ---------------------------------------------------------------- Windows s'éteint ou redémarre
class WindowsQuiAttend(Windows):
    """Au n-ième relevé (essai ouvert, en pleine charge), attend que la pause soit demandée : la fenêtre a la main."""

    def __init__(self, apres=12) -> None:
        super().__init__()
        self.apres, self.appels, self.session = apres, 0, None
        self.arrive = threading.Event()

    def activite_utilisateur_depuis(self, t):
        self.appels += 1
        if self.appels == self.apres:
            self.arrive.set()
            fin = time.monotonic() + 20
            while not self.session.pause_demandee and time.monotonic() < fin:
                time.sleep(0.005)
        return False


def en_pleine_recherche(tmp_path, ouvrir, **options):
    """La fenêtre de la vraie carte (imitée), arrêtée au milieu d'un essai ; « Éteindre le PC » cochée."""
    from gpu_tuner.interface.cartes import CarteReelle

    carte, outils, m = preparer(tmp_path)
    m.taches, m.systeme = Schtasks(), WindowsQuiAttend()
    dossier = tmp_path / "donnees" / "materiel"
    chemins = {"furmark": outils.furmark, "blender": outils.blender, "memtest": outils.memtest, "jeu": None}
    vraie = CarteReelle(dossier, materiel=m, sans_surveillant=True, outils=lambda d, a: chemins)
    f = ouvrir(dossier, carte=vraie, eteindre=lambda: pytest.fail("le PC ne doit pas s'éteindre"), **options)
    f.lancer(Mode.OC, duree=Duree.RAPIDE)
    f.case_eteindre.click()
    m.systeme.session = f.travailleur
    f.travailleur.pause_demandee = False
    transmettre = f.travailleur._transmettre

    def suivre(demande):
        transmettre(demande)
        f.travailleur.pause_demandee = True  # la demande est arrivée : l'essai continue
    f.travailleur._transmettre = suivre
    assert m.systeme.arrive.wait(30)
    return f, carte, m, dossier


def reprise_automatique(tmp_path, carte, taches):
    outils, m = redemarrer(tmp_path, carte, taches)
    m.eteints = []
    m.eteindre = lambda: m.eteints.append(1) or ""
    a = cli.analyser(["--hardware", "reprendre", "--automatique", "--sans-surveillant"])
    return cli.mode_materiel(a, tmp_path / "donnees", entree=lambda _: pytest.fail("aucune phrase"), materiel=m), m


def test_windows_redemarre_pendant_une_recherche(app, ouvrir, tmp_path, capsys):
    """Mise à jour de la nuit : l'essai coupé en deux était compté instable, et le réglage trouvé moins bon."""
    f, carte, m, dossier = en_pleine_recherche(tmp_path, ouvrir)
    f.fin_de_windows(None)  # `commitDataRequest`, puis `aboutToQuit` : le programme est tué juste après
    f.fin_de_windows()
    assert not f.fil.isRunning() and carte.reglage == carte.origine
    j = lire_journal(dossier / "essais.jsonl")
    assert j.pause_propre() and j.essai_en_cours() is None
    assert not any(e.get("verdict") == Verdict.INSTABLE.value for e in j.entrees)
    assert m.taches.tache is not None and ra.redemarrage_note(dossier) and extinction.demandee(dossier)

    capsys.readouterr()
    code, m2 = reprise_automatique(tmp_path, carte, m.taches)
    sortie = capsys.readouterr().out
    assert code == 0 and "Reprise automatique n° 1" in sortie and "Résultat : valide" in sortie, sortie
    assert m2.eteints == [1]  # la case cochée la veille compte toujours
    assert m.taches.tache is None and ra.lire_accord(dossier) is None

    carte2, outils2, m3 = preparer(tmp_path / "entiere")
    assert lancer(tmp_path / "entiere", m3, arguments(outils2)) == 0
    assert m2.resultat.final == m3.resultat.final  # même réglage que si Windows n'avait pas redémarré


def test_arret_de_windows_annule(app, ouvrir, tmp_path):
    """« Un programme empêche Windows de s'éteindre », Annuler : c'est une pause ordinaire, rien ne repart tout seul."""
    f, carte, m, dossier = en_pleine_recherche(tmp_path, ouvrir)
    f.fin_de_windows(None)
    attendre(app, lambda: f.resultat is not None)
    assert "Recherche en pause" in f.fin.text() and f.boite_extinction is None
    f._windows_est_reste()
    assert m.taches.tache is None and ra.lire_accord(dossier) is None and not extinction.demandee(dossier)
    code, _ = reprise_automatique(tmp_path, carte, m.taches)
    assert code == 1 and lire_journal(dossier / "essais.jsonl").pause_propre()


def test_arret_de_windows_annule_puis_recherche_relancee(app, ouvrir, tmp_path):
    f, carte, m, dossier = en_pleine_recherche(tmp_path, ouvrir)
    f.fin_de_windows(None)
    attendre(app, lambda: f.resultat is not None)
    m.systeme = WindowsQuiAttend(apres=3)
    f.lancer(Mode.OC, reprise=True)
    m.systeme.session = f.travailleur
    f.travailleur.pause_demandee = False
    assert m.systeme.arrive.wait(30)
    f._windows_est_reste()  # le minuteur de la première fois : la nouvelle recherche garde sa tâche
    assert m.taches.tache is not None and not f.windows_ferme and not extinction.demandee(dossier)
    f.travailleur.pause_demandee = True
    attendre(app, lambda: f.resultat is not None)
    assert f.resultat.statut == "valide" and m.taches.tache is None


@pytest.mark.parametrize("bouton", ["pause", "arreter"])
def test_pause_voulue_puis_windows_eteint(app, ouvrir, tmp_path, bouton):
    """L'utilisateur a arrêté la recherche puis éteint le PC : elle ne repart pas toute seule le lendemain."""
    f, carte, m, dossier = en_pleine_recherche(tmp_path, ouvrir)
    getattr(f, bouton)()
    f.fin_de_windows(None)
    assert not f.fil.isRunning() and carte.reglage == carte.origine
    assert m.taches.tache is None and ra.lire_accord(dossier) is None and not extinction.demandee(dossier)


def test_fin_de_windows_sans_recherche(ouvrir, tmp_path):
    f = ouvrir(tmp_path)
    f.fin_de_windows(None)
    f.fin_de_windows()
    assert not f.windows_ferme and not (tmp_path / ra.FICHIER).exists()


def test_signaux_de_fin_de_windows_branches(app, ouvrir, tmp_path):
    from gpu_tuner.interface.gui import prevenir_avant_l_extinction

    f, appels = ouvrir(tmp_path), []
    f.fin_de_windows = lambda *a: appels.append(a)
    prevenir_avant_l_extinction(app, f)
    app.aboutToQuit.emit()
    assert appels == [()]
    app.aboutToQuit.disconnect()
    app.commitDataRequest.disconnect()


# ---------------------------------------------------------------- « Éteindre le PC » après une pause automatique
@pytest.mark.parametrize("quelqu_un", [False, True])
def test_pc_eteint_apres_une_pause_automatique(app, ouvrir, tmp_path, quelqu_un):
    """La recherche s'arrête toute seule à 2 h du matin : le PC restait allumé jusqu'au matin."""
    from gpu_tuner.interface.cartes import CarteReelle

    _, _, m = preparer(tmp_path)
    m.systeme = WindowsAvecQuelquun() if quelqu_un else Windows()
    f = ouvrir(tmp_path / "d", carte=CarteReelle(tmp_path / "d", materiel=m), eteindre=lambda: "")
    f.case_eteindre.setChecked(True)
    f._termine(ResultatRecherche(statut="pause", mode=Mode.OC, motif="Les tests ont été dérangés trop de fois de suite."))
    assert (f.boite_extinction is not None) != quelqu_un
    assert f.fin.text().startswith("Les tests ont été dérangés")
    if f.boite_extinction is not None:
        f.boite_extinction.reject()


# ---------------------------------------------------------------- à l'ouverture de Windows
def test_notification_une_fois_le_verrou_rendu(tmp_path):
    """Elle reste 20 s : cliquer dessus ouvrait une fenêtre où tout était refusé (« travaille déjà »)."""
    _, p = _applique(tmp_path, garder_pilote=False)
    libre = []
    assert demarrage_dans(tmp_path, p, False, notifier=lambda t, x: libre.append(not verrou.occupe(tmp_path))) == 3
    assert libre == [True]


@pytest.mark.parametrize("portable", [False, True])
def test_reprise_programmee_aussi_sur_batterie(monkeypatch, tmp_path, portable):
    """schtasks interdit d'office de partir sur batterie, et Windows tue la tâche quand on débranche : la recherche ET
    le surveillant, avec un réglage d'essai sur la carte."""
    monkeypatch.setattr(ra, "portable", lambda: portable)
    s = Schtasks()
    assert ra.creer_tache(tmp_path, s) == ""
    assert [a[0] for a in s.appels] == ["schtasks", *(["powershell"] if portable else [])]
    if portable:
        script = s.appels[1][-1]
        assert f"'{ra.NOM_TACHE}'" in script
        assert "DisallowStartIfOnBatteries = $false" in script and "StopIfGoingOnBatteries = $false" in script
    assert ra.creer_tache(tmp_path, Schtasks(code=1)) != ""


def test_fonctions_de_windows():
    class Noyau(Kernel32):
        def __init__(self, **k):
            super().__init__(**k)
            self.appels = []

            def processus():
                return 0xFFFF_FFFF_FFFF_FFFF
            self.GetCurrentProcess = processus

        def SetPriorityClass(self, h, classe):  # noqa: N802
            self.appels.append((h.value, classe))
            return 1

        def SetProcessShutdownParameters(self, niveau, drapeaux):  # noqa: N802
            self.appels.append((niveau, drapeaux))
            return 1

    k = Noyau(batterie=1)
    assert windows.priorite_normale(k) and windows.prevenu_en_premier(k)
    assert k.appels == [(0xFFFF_FFFF_FFFF_FFFF, 0x20), (0x3FF, 0)]
    assert windows.batterie(k) and not windows.batterie(Noyau(batterie=128)) and not windows.batterie(Noyau(batterie=255))
    if os.name != "nt":
        assert not windows.batterie() and not windows.priorite_normale() and not windows.prevenu_en_premier()
        assert not ra.portable()


# ---------------------------------------------------------------- préparation de Blender (jusqu'à 1 Go à télécharger)
def python(code):
    return [sys.executable, "-c", code]


def test_programme_lance_puis_arrete(tmp_path):
    reseau.ARRET.clear()
    try:
        assert commande_reelle(python("import sys; print('x' * 300_000); sys.exit(3)"), tmp_path, 60) == (
            3, "x" * 300_000 + "\n")
        assert "impossible" in commande_reelle([str(tmp_path / "absent.exe")], tmp_path, 5)[1]
        debut = time.monotonic()
        assert commande_reelle(python("import time; time.sleep(60)"), tmp_path, 0.6)[0] == -1  # pas de réponse
        threading.Timer(0.6, reseau.ARRET.set).start()  # « Pause » pendant le téléchargement
        assert commande_reelle(python("import time; time.sleep(60)"), tmp_path, 100)[0] == -1
        assert time.monotonic() - debut < 20
    finally:
        reseau.ARRET.clear()


def test_pause_pendant_la_preparation_de_blender(tmp_path):
    carte, outils, m = preparer(tmp_path)
    m.taches, commande = Schtasks(), m.commande

    def interrompue(*a):
        reseau.ARRET.set()
        return commande(*a)

    m.commande = interrompue
    try:
        assert lancer(tmp_path, m, arguments(outils)) == 1
    finally:
        reseau.ARRET.clear()
    assert m.motif == ARRETE_AVANT
    assert carte.appels_ecriture == [] and m.taches.appels == [] and outils.lanceur.lancements == []


# ---------------------------------------------------------------- l'horloge du PC et le surveillant
class Principal:
    """Le logiciel principal : un signal de vie toutes les 0,1 s tant qu'il n'est pas figé."""

    def __init__(self, dossier) -> None:
        self.dossier, self.fige, self.fini = dossier, threading.Event(), threading.Event()
        sv.ecrire_signal(dossier)
        self.fils = [threading.Thread(target=self._vivre, daemon=True),
                     threading.Thread(target=self._surveiller, daemon=True)]
        self.resultat = ""
        for fil in self.fils:
            fil.start()

    def _vivre(self):
        while not self.fini.wait(0.1):
            if not self.fige.is_set():
                sv.ecrire_signal(self.dossier)

    def _surveiller(self):
        self.resultat = sv.surveiller(self.dossier, os.getpid(), delai=2.0, intervalle=0.05, vivant=lambda pid: True)

    def alerte(self, delai):
        fin = time.monotonic() + delai
        while not (self.dossier / sv.FICHIER_ALERTE).exists() and time.monotonic() < fin:
            time.sleep(0.05)
        return (self.dossier / sv.FICHIER_ALERTE).exists()

    def finir(self):
        self.fini.set()
        (self.dossier / sv.FICHIER_FIN).write_text("1")
        for fil in self.fils:
            fil.join(20)
        return self.resultat


@pytest.fixture
def horloge(monkeypatch):
    """L'heure de Windows : changée à la main, remise à l'heure par Internet, heure d'été…"""
    vraie, saut = time.time, [0.0]
    monkeypatch.setattr(time, "time", lambda: vraie() + saut[0])
    return saut


@pytest.mark.parametrize("saut", [3600.0, -3600.0])
def test_heure_du_pc_changee_pendant_une_recherche(tmp_path, horloge, saut):
    """Avancée d'une heure, elle faisait croire le logiciel figé : la recherche s'arrêtait. Reculée, elle rendait le
    surveillant aveugle pendant une heure."""
    p = Principal(tmp_path)
    time.sleep(0.4)
    horloge[0] = saut
    assert not p.alerte(1.0), "logiciel bien vivant déclaré figé"
    p.fige.set()
    assert p.alerte(20.0), "logiciel figé jamais vu"
    assert "logiciel figé" in p.finir()


def test_signal_de_vie_illisible(tmp_path):
    p = Principal(tmp_path)
    p.fige.set()
    time.sleep(0.2)
    (tmp_path / sv.FICHIER_SIGNAL).unlink()
    assert p.alerte(20.0)
    p.finir()


def test_reveil_du_pc_apres_une_veille(tmp_path, monkeypatch):
    """Au réveil, le dernier signal a des heures : c'est la veille, pas un logiciel figé."""
    class Temps:
        saut = 0.0
        sleep = staticmethod(time.sleep)
        perf_counter_ns = staticmethod(time.perf_counter_ns)

        @classmethod
        def monotonic(cls):
            return time.monotonic() + cls.saut

    monkeypatch.setattr(sv, "time", Temps)
    p = Principal(tmp_path)
    time.sleep(0.4)
    Temps.saut = 8 * 3600.0
    assert not p.alerte(1.0)
    assert p.finir() == "fin normale"


def test_processus_du_surveillant_pour_de_vrai(tmp_path):
    """Le vrai programme, dans son propre processus : prêt, puis fin normale."""
    lien = sv.LienSurveillant(tmp_path)
    lien.demarrer()
    lien.battement()
    assert lien.processus is not None and lien.processus.poll() is None
    lien.terminer(True)
    assert isinstance(lien.processus, subprocess.Popen) and lien.processus.returncode == 0
