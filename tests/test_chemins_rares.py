"""Chemins rares : boutons cliqués au mauvais moment, disque plein, carte muette, fichier verrouillé, Windows qui refuse.
Chacun doit dire ce qui se passe et ne jamais laisser la fenêtre et la carte en désaccord.

Cartes, outils et Windows imités. À tester sur le PC."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from types import SimpleNamespace

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import materiel as reel
from gpu_tuner.journal import DEBUT_SESSION, Journal
from gpu_tuner.materiel.simulation import creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Duree, Marque, Mode, Plage, Reglage
from gpu_tuner.outils.processus import Temps
from gpu_tuner.resultats import EtapeTrouvee
from gpu_tuner.securite.bornes import Bornes, calculer_bornes
from gpu_tuner.securite.surveillant import SurveillantAbsent
from gpu_tuner.simulation import rechercher_en_simulation
from gpu_tuner.systeme import extinction, reprise_auto
from gpu_tuner.systeme.mise_a_jour import Version
from tests.test_recherche_reelle import Windows, arguments, lancer, preparer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

PLEIN = OSError(28, "No space left on device")
NV = Reglage({"decalage_gpu_mhz": 0, "decalage_vram_mhz": 0, "plafond_gpu_mhz": 0, "limite_puissance_w": 220})


# ---------------------------------------------------------------- la fenêtre
@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(scope="module")
def modele(tmp_path_factory):
    """Un résultat du mode 1, appliqué et gardé au démarrage."""
    d = tmp_path_factory.mktemp("modele") / "materiel"
    carte = creer_scenario("nvidia-rtx50", 1)
    assert rechercher_en_simulation(carte, d, Options(mode=Mode.OC, duree=Duree.RAPIDE))[0].statut == "valide"
    assert resultats.appliquer(pilote_pour(carte), d, resultats.lire(d)[Mode.OC])[0]
    return d, dict(carte.reglage)


class Fenetre:
    """La fenêtre sur la « vraie » carte imitée ; `choix` : réponses aux questions, dans l'ordre."""

    def __init__(self, dossier, applique, choix, **options):
        from gpu_tuner.interface.accueil import FenetreAccueil
        from gpu_tuner.interface.cartes import CarteReelle

        self.carte = creer_scenario("nvidia-rtx50", 1)
        self.carte.reglage.update(applique)
        self.taches, self.refus_tache, self.messages, self.adresses = [], 0, [], []
        self.questions, self.choix = [], list(choix)
        self.materiel = reel.Materiel(nvml=NvmlSimule([self.carte]), systeme=Windows(), tension=lambda n: None,
                                      taches=self._tache)
        options.setdefault("saisir", lambda plages, proposees: None)
        self.f = FenetreAccueil(dossier, carte=CarteReelle(dossier, materiel=self.materiel, outils=lambda d, a: {}),
                                informer=lambda t, x: self.messages.append((t, x)), choisir=self._choisir,
                                taches=self._tache, **{"confirmer": lambda t: True, **options})
        self.f._ouvrir_adresse = self.adresses.append
        self.dossier = dossier

    def _tache(self, a):
        self.taches.append(a)
        return self.refus_tache

    def _choisir(self, titre, texte, options):
        self.questions.append(titre)
        return self.choix.pop(0) if self.choix else None

    def occupee(self):
        self.f.fil = SimpleNamespace(isRunning=lambda: True, wait=lambda *a: True)

    def libre(self):
        self.f.fil = None


@pytest.fixture
def ouvrir(app, modele, tmp_path):
    ouvertes = []

    def faire(*choix, applique=True, **options):
        d = tmp_path / str(len(ouvertes)) / "materiel"
        shutil.copytree(modele[0], d)
        if not applique:
            (d / "profil.json").unlink()
        x = Fenetre(d, modele[1] if applique else {}, choix, **options)
        ouvertes.append(x)
        return x

    yield faire
    for x in ouvertes:
        x.libre()
        x.f.close()


def test_boutons_cliques_pendant_une_recherche(ouvrir):
    """Un clic parti juste avant que les boutons se grisent : rien n'est écrit, rien n'est ouvert."""
    x = ouvrir(0, 0, 0)
    f = x.f
    f.nouvelle = Version("9.0.0", "https://exemple/v9.exe")
    avant, ecritures = (x.dossier / "profil.json").read_text(encoding="utf-8"), len(x.carte.appels_ecriture)
    x.occupee()
    f.b_version.click()
    assert not x.adresses and "Une recherche est en cours" in x.messages.pop()[1]
    f.lancer(Mode.UV)
    f.reglage_personnalise()
    f.garder_au_demarrage(False)
    f.garder_maj_pilote(True)
    f.appliquer_trouve(SimpleNamespace(reprenable=True, trouve=EtapeTrouvee(NV, NV, 1, 1.0, 1.0, 1.0)))
    assert not x.messages and not x.questions and not x.taches
    assert (x.dossier / "profil.json").read_text(encoding="utf-8") == avant
    assert len(x.carte.appels_ecriture) == ecritures
    assert not f.case_demarrage.isEnabled() and not f.case_pilote.isEnabled()


def test_nouvelle_version(ouvrir):
    x = ouvrir(None, 0)
    x.f.nouvelle = None
    x.f.b_version.click()
    assert not x.adresses and not x.messages
    x.f.nouvelle = Version("9.0.0", "https://exemple/v9.exe")
    x.f.b_version.click()
    assert not x.adresses and not x.messages  # « Annuler »
    x.f.b_version.click()
    assert x.adresses == ["https://exemple/v9.exe"] and "navigateur" in x.messages[-1][1]


def test_questions_annulees_rien_ne_change(ouvrir):
    """« Annuler » à chaque question, ou fenêtre de réglage fermée : la carte et le profil restent les mêmes."""
    trouve = SimpleNamespace(reprenable=True, trouve=EtapeTrouvee(NV.avec(decalage_gpu_mhz=60), NV.avec(decalage_gpu_mhz=45), 1, 1.0, 1.0, 1.0))
    for choix, saisir, geste in (
            ((), None, lambda f: f.lancer(Mode.UV)),
            ((), None, lambda f: f.appliquer_trouve(trouve)),
            ((1,), None, lambda f: f.appliquer_trouve(trouve)),  # « Modifier les valeurs », puis fermée
            ((), None, lambda f: f.reglage_personnalise()),  # fenêtre de réglage fermée
            ((None,), 45, lambda f: f.reglage_personnalise())):  # avertissement refusé
        x = ouvrir(*choix, confirmer=lambda t: False,
                   saisir=lambda plages, proposees, v=saisir: None if v is None else dict(proposees, decalage_gpu_mhz=v))
        avant, reglage = (x.dossier / "profil.json").read_text(encoding="utf-8"), dict(x.carte.reglage)
        geste(x.f)
        assert not x.messages and x.f.fil is None
        assert (x.dossier / "profil.json").read_text(encoding="utf-8") == avant and x.carte.reglage == reglage


def test_recherche_impossible_a_lancer(ouvrir):
    x = ouvrir()
    x.f.carte.outils_manquants = lambda: "Il manque Blender."
    x.f.lancer(Mode.UV)
    assert x.messages.pop() == ("Outils de test", "Il manque Blender.") and x.f.fil is None
    # Un réglage est appliqué et la carte ne répond pas : l'origine ne peut pas être remise, rien ne part.
    x = ouvrir()
    x.f._identifier()
    x.f.carte.outils_manquants = lambda: setattr(x.carte, "appels_muets", 10**6) or ""
    x.f.lancer(Mode.UV)
    titre, texte = x.messages.pop()
    assert titre == "Impossible de commencer" and "ne répond pas" in texte and x.f.fil is None


def test_modifier_les_valeurs_avec_une_carte_muette(ouvrir):
    x = ouvrir(1)
    x.carte.appels_muets = 10**6
    x.f.appliquer_trouve(SimpleNamespace(reprenable=True, trouve=EtapeTrouvee(NV, NV, 1, 1.0, 1.0, 1.0)))
    assert x.messages[-1][0] == "Appliquer ce qui est déjà trouvé" and "ne répond pas" in x.messages[-1][1]


def test_cases_du_bas(ouvrir, monkeypatch):
    """La case montre toujours ce qui est vraiment noté."""
    x = ouvrir(applique=False)
    x.f.garder_au_demarrage(True)
    assert "Aucun réglage n'est appliqué" in x.messages.pop()[1] and not x.f.case_demarrage.isChecked()

    x = ouvrir()
    x.refus_tache = 1
    x.f.garder_au_demarrage(True)
    assert "n'a pas pu être programmée" in x.messages.pop()[1] and not x.f.case_demarrage.isChecked()
    x.refus_tache = 0
    x.f.garder_au_demarrage(True)
    assert "C'est noté" in x.messages.pop()[1] and x.f.case_demarrage.isChecked()
    x.f.garder_maj_pilote(True)  # avertissement refusé
    assert x.questions[-1] == "Même après une mise à jour du pilote" and not x.f.case_pilote.isChecked()

    def plein(*a, **k):
        raise PLEIN

    monkeypatch.setattr(resultats, "ecrire_json", plein)
    taches = len(x.taches)
    x.f.garder_au_demarrage(False)
    assert "place sur le disque" in x.messages.pop()[1]
    assert x.f.case_demarrage.isChecked() and resultats.au_demarrage(x.dossier) and len(x.taches) == taches
    x.choix = [0]
    x.f.garder_maj_pilote(True)
    assert "place sur le disque" in x.messages.pop()[1] and not x.f.case_pilote.isChecked()
    monkeypatch.undo()
    x.f.garder_au_demarrage(False)
    assert not x.f.case_demarrage.isChecked() and x.taches[-1][:2] == ["schtasks", "/Delete"]


def desinstaller(x, **changements):
    """Ce que laisse la désinstallation : le profil mis de côté, la carte à l'origine."""
    p = json.loads((x.dossier / "profil.json").read_text(encoding="utf-8"))
    (x.dossier / resultats.PROFIL_DESINSTALLE).write_text(json.dumps({**p, "au_demarrage": True, **changements}),
                                                          encoding="utf-8")
    (x.dossier / "profil.json").unlink()
    x.carte.reglage.update(x.carte.origine)


def test_reglage_retrouve_apres_reinstallation(ouvrir, monkeypatch):
    x = ouvrir(0)
    desinstaller(x)
    x.refus_tache = 1  # Windows refuse la tâche : dit, et la case reste décochée
    x.f.retrouver_parametres()
    assert x.questions == ["Votre réglage a été retrouvé"] and x.carte.reglage != x.carte.origine
    assert "n'a pas pu être programmée" in x.messages[-1][1] and not x.f.case_demarrage.isChecked()

    x = ouvrir(0)
    desinstaller(x)
    x.carte.pannes.refus = {"nvmlDeviceSetClockOffsets:gpu": 1}
    x.f.retrouver_parametres()
    assert x.messages[-1][0] == "Non appliqué" and x.carte.reglage == x.carte.origine and not x.taches

    x = ouvrir()
    desinstaller(x)

    def plein(*a, **k):
        raise PLEIN

    monkeypatch.setattr(resultats, "ecrire_json", plein)
    x.f.retrouver_parametres()  # proposé à la prochaine ouverture
    assert not x.questions and not x.messages and (x.dossier / resultats.PROFIL_DESINSTALLE).exists()


def test_details_de_la_vraie_carte(ouvrir, monkeypatch):
    from gpu_tuner.interface import accueil

    ouverts = []
    monkeypatch.setattr(accueil, "QDesktopServices", SimpleNamespace(openUrl=lambda u: ouverts.append(u.toLocalFile())))
    x = ouvrir()
    (x.dossier / "rapport.html").unlink(missing_ok=True)
    x.f.ouvrir_details()
    assert "Aucun rapport" in x.messages.pop()[1] and not ouverts
    (x.dossier / "rapport.html").write_text("<p>", encoding="utf-8")
    x.f.ouvrir_details()
    assert [os.path.basename(o) for o in ouverts] == ["rapport.html"] and not x.messages


def test_partage_sans_mesure_et_extinction_absente(ouvrir):
    x = ouvrir()
    r = resultats.lire(x.dossier)[Mode.OC]
    r.mesures = []
    x.f.partager(r)
    x.f._eteindre("fini")  # pas d'extinction possible dans cette fenêtre
    assert not x.questions and not x.adresses and not extinction.reprendre_fin(x.dossier)


def test_journal_illisible_pendant_l_affichage(ouvrir, monkeypatch):
    x = ouvrir()

    def refuse(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(resultats, "avancee_recherche", refuse)
    x.f._maj_stables("titre")  # la recherche continue, l'affichage attend le prochain verdict
    assert not x.messages


def test_etapes_courtes_du_mode_3():
    """« (−0 W, −2 °C) » était affiché pour un écart plus petit que l'arrondi."""
    from gpu_tuner.interface.accueil import etapes_courtes, texte_stables

    def e(watts, degres, **v):
        return EtapeTrouvee(NV.avec(**v), NV, 1, -0.2, watts, degres)

    textes = etapes_courtes([e(-3.0, -2.4, plafond_gpu_mhz=2700), e(-18.0, -0.3, plafond_gpu_mhz=2600),
                             e(None, None, plafond_gpu_mhz=2500), e(2.0, 0.5, plafond_gpu_mhz=2400)], Mode.UV)
    assert [t.partition(" (")[2] for t in textes] == ["−2\u00a0°C)", "−15\u00a0W)", "", "+5\u00a0W, +1\u00a0°C)"]
    assert all("−0" not in t for t in textes)
    assert texte_stables(SimpleNamespace(etapes=[], essais=2)) == "Aucun pour l'instant (2 essais faits)."


def test_frequence_maximale_sous_le_minimum_du_pilote():
    from gpu_tuner.interface.accueil import valeurs_choisies

    plages = {"plafond_gpu_mhz": Plage(210, 3100, 15, 0), "decalage_gpu_mhz": Plage(-500, 500, 1, 0)}
    lues = {"oc": {"decalage_gpu_mhz": 90}, "uv": {"plafond_gpu_mhz": 100}}
    assert valeurs_choisies(True, plages, lues) == {"plafond_gpu_mhz": 210, "decalage_gpu_mhz": 90}
    assert valeurs_choisies(False, plages, lues) == {"plafond_gpu_mhz": 0, "decalage_gpu_mhz": 90}


# ---------------------------------------------------------------- le fil de la recherche
def executer(m, dossier, avant=None, outils=lambda d, a: {}, options=None):
    from gpu_tuner.interface.cartes import CarteReelle, TravailleurReel

    fins = []
    t = TravailleurReel(CarteReelle(dossier, materiel=m, sans_surveillant=True, outils=outils),
                        options or Options(mode=Mode.OC, duree=Duree.RAPIDE), False)
    t.termine.connect(fins.append)
    if avant is not None:
        avant(t)
    t.executer()
    (res,) = fins
    return t, res


@pytest.mark.parametrize("bouton", ["pause", "urgence"])
def test_bouton_clique_avant_que_la_recherche_commence(app, tmp_path, bouton):
    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    _, res = executer(m, dossier, avant=lambda t: getattr(t, bouton)())
    assert res.statut == "arret" and res.motif == reel.tr(reel.ARRETE_AVANT) and not carte.appels_ecriture

    travailleurs = []

    def installer(d, afficher):
        getattr(travailleurs[0], bouton)()  # cliqué pendant l'installation, qui se finit quand même
        return {}

    _, res = executer(m, dossier, avant=travailleurs.append, outils=installer)
    assert res.motif == reel.tr(reel.ARRETE_AVANT) and not carte.appels_ecriture and not list(dossier.iterdir())


def test_carte_muette_juste_avant_la_recherche(app, tmp_path):
    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)

    def installer(d, afficher):
        carte.appels_muets = 10**6
        return {"furmark": outils.furmark, "blender": outils.blender, "memtest": outils.memtest}

    _, res = executer(m, dossier, outils=installer)
    assert res.statut == "arret" and res.origine_remise and "ne répond pas" in res.motif and res.final is None


def test_erreur_apres_la_recherche_son_resultat_reste(app, tmp_path, monkeypatch):
    """Rapport impossible à écrire, à la fin d'une recherche réussie : c'est la réussite qui est montrée."""
    carte, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)

    def refuse(*a):
        raise PermissionError(13, "rapport.html")

    monkeypatch.setattr(reel, "ecrire_rapport", refuse)
    chemins = {"furmark": outils.furmark, "blender": outils.blender, "memtest": outils.memtest}
    t, res = executer(m, dossier, outils=lambda d, a: chemins)
    assert res.statut == "valide" and carte.reglage == carte.origine and Mode.OC in resultats.lire(dossier)
    assert t.session is not None and t.carte._pilote is None  # la carte sera rouverte


def test_demonstration_sans_windows(tmp_path):
    from gpu_tuner.interface.cartes import CarteDemo

    c = CarteDemo(tmp_path)
    c.windows_ferme(True)
    assert not c.quelqu_un() and not list(tmp_path.iterdir()) and c.outils_manquants() == ""


# ---------------------------------------------------------------- la commande de recherche
class Verrouille:
    """Un fichier qu'on ne peut plus écrire après `k` écritures (disque plein, antivirus), ni même fermer sans erreur."""

    def __init__(self, vrai, k):
        self.vrai, self.k = vrai, k

    def write(self, texte):
        self.k -= 1
        if self.k < 0:
            raise PLEIN
        return self.vrai.write(texte)

    def flush(self):
        self.vrai.flush()

    def tell(self):
        return self.vrai.tell()

    def close(self):
        self.vrai.close()
        if self.k < 0:
            raise PLEIN


@pytest.mark.parametrize("k", [None, 0, 30])
def test_copie_de_l_affichage_impossible(tmp_path, monkeypatch, capsys, k):
    """Le fichier qui recopie l'affichage n'est pas la recherche : elle va au bout sans lui (elle était arrêtée)."""
    ouvrir, touches = reel.Path.open, []

    def piege(chemin, mode="r", *a, **o):
        if chemin.name == reel.FICHIER_SORTIE and mode in ("a", "w"):
            touches.append(mode)
            if k is None:
                raise PermissionError(13, "Permission denied")
            return Verrouille(ouvrir(chemin, mode, *a, **o), k)
        return ouvrir(chemin, mode, *a, **o)

    monkeypatch.setattr(reel.Path, "open", piege)
    carte, outils, m = preparer(tmp_path)
    assert lancer(tmp_path, m, arguments(outils)) == 0
    assert m.resultat.statut == "valide" and carte.reglage == carte.origine and touches == ["w"]
    assert "Meilleur réglage validé" in capsys.readouterr().out  # l'écran, lui, montre tout


def test_carte_ou_windows_inaccessibles(tmp_path, monkeypatch, capsys):
    carte, outils, m = preparer(tmp_path)

    def casse():
        raise ImportError("nvml.dll")

    monkeypatch.setattr(m, "ouvrir", casse)
    assert lancer(tmp_path, m, arguments(outils)) == 3
    assert "Rien n'a été modifié" in m.motif and "nvml.dll" in m.motif and m.resultat is None


def test_surveillant_absent_rien_n_est_programme(tmp_path, monkeypatch, capsys):
    """Sans surveillant, la recherche est refusée, et la tâche de reprise retirée."""
    carte, outils, m = preparer(tmp_path)
    taches = []
    m.taches = lambda a: taches.append(a[1]) or 0

    class Lien:
        def __init__(self, dossier, temp_max):
            pass

        def demarrer(self):
            raise SurveillantAbsent("pas de surveillant")

    monkeypatch.setattr(reel, "LienSurveillant", Lien)
    argv = [x for x in arguments(outils) if x != "--sans-surveillant"]
    assert lancer(tmp_path, m, argv) == 6
    dossier = tmp_path / "donnees" / "materiel"
    assert m.motif == "pas de surveillant" and not carte.appels_ecriture
    assert taches[-2:] == ["/Create", "/Delete"] and reprise_auto.lire_accord(dossier) is None


@pytest.mark.parametrize("lignes", [
    [],
    [dict(mode="inconnu", duree="rapide")],
    [dict(mode="oc", duree="rapide", revalidation=True)],  # résultat effacé depuis
])
def test_rien_a_reprendre(tmp_path, capsys, lignes):
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    for d in lignes:
        Journal(dossier / "essais.jsonl").ecrire(DEBUT_SESSION, marque="nvidia", empreinte="E", reprise=False, **d)
    assert reel.reprendre(argparse.Namespace(), tmp_path, reel.Materiel()) == 1
    sortie = capsys.readouterr().out
    assert "à reprendre" in sortie or "n'existe plus" in sortie


def test_extinction_annulee_ou_refusee(tmp_path, capsys):
    attendu = []
    m = reel.Materiel(systeme=Windows(), temps=Temps(lambda: 1e6, attendu.append), eteindre=lambda: "accès refusé")
    m.systeme.entree_clavier_souris_depuis = lambda t: False
    assert not reel._eteindre_apres_delai(tmp_path, "fini", m) and sum(attendu) == extinction.DELAI_S
    assert "accès refusé" in capsys.readouterr().out and not extinction.reprendre_fin(tmp_path)

    def ctrl_c(s):
        raise KeyboardInterrupt

    m.temps.dormir, eteint = ctrl_c, []
    m.eteindre = lambda: eteint.append(1) or ""
    assert not reel._eteindre_apres_delai(tmp_path, "fini", m)
    assert "annulée" in capsys.readouterr().out and not eteint and not extinction.reprendre_fin(tmp_path)


def test_remettre_l_origine_depuis_la_console(tmp_path, monkeypatch, capsys):
    for ok, code, mot in ((None, 1, "Rien à restaurer"), (False, 5, "ÉCHEC"), (True, 0, "remis")):
        monkeypatch.setattr(reel, "restaurer", lambda d, motif, r=ok: r)
        assert reel.remettre_origine(tmp_path) == code and mot in capsys.readouterr().out


# ---------------------------------------------------------------- règles d'un mode : seconde barrière
AMD = Reglage({"freq_max_gpu": 3000, "tension_gpu": 1100, "freq_max_vram": 2500, "limite_puissance_pct": 0})
LARGES = {**{k: Plage(-5000, 5000, 1, 0) for k in NV}, **{k: Plage(-5000, 5000, 1, 0) for k in AMD}}


@pytest.mark.parametrize("marque, mode, change, refus", [
    (Marque.NVIDIA, Mode.OC, {"plafond_gpu_mhz": 2500}, "pas de plafond"),
    (Marque.NVIDIA, Mode.OC, {"decalage_gpu_mhz": 90, "decalage_vram_mhz": 500}, None),
    (Marque.NVIDIA, Mode.UV, {"decalage_vram_mhz": 50, "plafond_gpu_mhz": 2500}, "VRAM d'origine"),
    (Marque.NVIDIA, Mode.UV, {"decalage_gpu_mhz": 90}, "exige un plafond"),
    (Marque.NVIDIA, Mode.OC_UV, {"decalage_gpu_mhz": 90}, "exige un plafond"),
    (Marque.NVIDIA, Mode.OC_UV, {"decalage_gpu_mhz": 90, "plafond_gpu_mhz": 2500, "decalage_vram_mhz": 50}, None),
    (Marque.AMD, Mode.OC, {"tension_gpu": 1090}, "tension d'origine"),
    (Marque.AMD, Mode.OC, {"freq_max_gpu": 3100, "freq_max_vram": 2600}, None),
    (Marque.AMD, Mode.UV, {"freq_max_vram": 2510}, "VRAM d'origine"),
    (Marque.AMD, Mode.UV, {"freq_max_gpu": 3001}, "au plus celle d'origine"),
    (Marque.AMD, Mode.UV, {"freq_max_gpu": 2900, "tension_gpu": 1050}, None),
])
def test_regles_d_un_mode_verifiees_meme_avec_des_bornes_trop_larges(marque, mode, change, refus):
    """`calculer_bornes` fige déjà ces valeurs ; la garde les revérifie, au cas où."""
    origine = NV if marque == Marque.NVIDIA else AMD
    b = Bornes(marque, mode, {k: LARGES[k] for k in origine}, origine)
    motif = b.verifier(origine.avec(**change))
    assert motif is None if refus is None else refus in motif
    assert b.verifier(origine) is None


def test_bornes_contradictoires_figees_a_l_origine():
    plages = {k: Plage(0, 3000, 1, 0) for k in NV}
    b = calculer_bornes(Marque.NVIDIA, Mode.OC_UV, plages, NV, utilisateur={"decalage_gpu_mhz": (400, 100)})
    assert (b.plages["decalage_gpu_mhz"].min, b.plages["decalage_gpu_mhz"].max) == (0, 0)
