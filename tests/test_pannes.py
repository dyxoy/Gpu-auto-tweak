"""Pannes au mauvais moment : carte muette, disque plein, PC qui plante, carte de portable. Partout la même règle : la
carte revient à l'origine, et l'écran dit ce qui est vraiment arrivé.

Tout est imité ; sur le PC : à tester sur le PC.
"""

from __future__ import annotations

import os
import shutil

import pytest

from gpu_tuner import fichiers, resultats
from gpu_tuner.config import Options
from gpu_tuner.interface import gui
from gpu_tuner.interface.materiel import Materiel
from gpu_tuner.journal import DEBUT_SESSION, ESSAI_PREVU, ORIGINE, REFERENCE, Journal, lire_journal
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NVMLError, NvmlSimule
from gpu_tuner.modeles import Duree, Marque, Mode, Reglage
from gpu_tuner.moteur import ResultatRecherche, Session
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.simulation import PAS_SIMULATION_S, rechercher_en_simulation
from gpu_tuner.systeme.simule import SystemeSimule
from tests.test_pause_immediate import ORIGINE as REGLAGE_ORIGINE
from tests.test_pause_immediate import REF, v
from tests.test_recherche_reelle import Windows

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

PLEIN = OSError(28, "No space left on device")
TOUJOURS = 10**6


# ---------------------------------------------------------------- « Appliquer ce qui est déjà trouvé »
def test_jamais_aussi_pousse_qu_un_reglage_vu_instable():
    """+105 MHz tient les essais courts ; +90, sa marge prise, plante pendant le test long : c'est +90 qui était proposé."""
    o = REGLAGE_ORIGINE

    def trouve(*verdicts):
        return resultats.meilleur_trouve(Mode.OC, Marque.NVIDIA, REF, o, list(verdicts))

    courts = [v(1, 102, 230, decalage_gpu_mhz=75), v(2, 103, 235, phase="fin", decalage_gpu_mhz=105)]
    assert trouve(*courts) == o.avec(decalage_gpu_mhz=90)
    long_rate = v(3, None, None, "instable", "validation", decalage_gpu_mhz=90)
    assert trouve(*courts, long_rate) == o.avec(decalage_gpu_mhz=60)
    # Le test long avec la mémoire réglée : on ne sait pas qui a planté, moins de mémoire ne suffit pas.
    memoire = [*courts, v(4, 104, 236, phase="vram", decalage_gpu_mhz=105, decalage_vram_mhz=300)]
    assert trouve(*memoire, v(5, None, None, "instable", "validation", decalage_gpu_mhz=90, decalage_vram_mhz=200)
                  ) == o.avec(decalage_gpu_mhz=60)
    # Un essai court de la mémoire trop poussée ne dit rien du GPU.
    assert trouve(*courts, v(4, None, None, "instable", "vram", decalage_gpu_mhz=105, decalage_vram_mhz=300)
                  ) == o.avec(decalage_gpu_mhz=90)
    # Trop chaud, puis moins de puissance : ce réglage-là a tenu le test long, il reste proposé.
    froid = v(6, 102, 210, phase="validation", decalage_gpu_mhz=90, limite_puissance_w=225)
    assert trouve(*courts, long_rate, froid) == o.avec(decalage_gpu_mhz=90, limite_puissance_w=225)


def journal_coupe(dossier, ferme):
    """+75 et +105 stables, puis le PC plante pendant le test long de +90 (essai resté ouvert si `ferme` est faux)."""
    j = Journal(dossier / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, marque="nvidia", mode="oc", duree="rapide", empreinte="E", reprise=False)
    j.ecrire(ORIGINE, reglage=REGLAGE_ORIGINE.en_dict())
    j.ecrire(REFERENCE, reference={**REF, "scores": [100.0]})
    for n, d in ((1, 75), (2, 105)):
        e = v(n, 100 + n, 230, decalage_gpu_mhz=d)
        j.ecrire(ESSAI_PREVU, essai=n, reglage=e["reglage"], phase=e["phase"])
        j.ecrire(e.pop("type"), **e)
    j.ecrire(ESSAI_PREVU, essai=3, reglage=REGLAGE_ORIGINE.avec(decalage_gpu_mhz=90).en_dict(), phase="validation")
    if ferme:
        j.ecrire("pause", origine_remise=True, motif="")


def test_essai_reste_ouvert_apres_un_plantage(tmp_path):
    journal_coupe(tmp_path, ferme=False)
    coupee = resultats.recherche_en_pause(tmp_path)
    assert coupee.interrompue and coupee.meilleur == REGLAGE_ORIGINE.avec(decalage_gpu_mhz=60)
    # Pendant la recherche (écran en direct), l'essai ouvert est seulement en cours : rien ne disparaît de la liste.
    assert len(resultats.avancee_recherche(tmp_path).etapes) == 2


# ---------------------------------------------------------------- une recherche coupée ne donne pas son réglage d'essai
def test_reglage_d_essai_jamais_pris_pour_l_origine(tmp_path):
    """Radeon : ses réglages survivent au redémarrage. Pilote changé depuis : la recherche ne peut pas être reprise, et
    le réglage d'essai laissé sur la carte devenait « l'origine » de la suivante."""
    class Coupure(BaseException):
        pass

    carte = creer_carte("amd", 3)
    vus = []

    def observer(evt, d):
        vus.append(evt)
        if vus.count("ecriture") >= 4:
            raise Coupure

    with pytest.raises(Coupure):
        rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE), observateur=observer)
    assert carte.reglage != carte.origine
    carte.pilote_version += "-maj"
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE))
    assert res.origine == Reglage(carte.origine) and carte.reglage == carte.origine and res.origine_remise


# ---------------------------------------------------------------- portables : puissance lisible, mais pas réglable
class Verrouillee(NvmlSimule):
    """La limite de puissance se lit, mais la carte refuse qu'on l'écrive. `varie` : elle bouge toute seule."""

    varie = False
    lectures_puissance = 0

    def nvmlDeviceGetPowerManagementLimit(self, h):  # noqa: N802
        self.lectures_puissance += 1
        w = super().nvmlDeviceGetPowerManagementLimit(h)
        return w - 5000 * (self.lectures_puissance % 3) if self.varie else w

    def nvmlDeviceSetPowerManagementLimit(self, h, valeur):  # noqa: N802
        self._c(h)
        raise NVMLError(3)


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("nom, varie", [("NVIDIA GeForce GTX 1660 Ti", False),
                                        ("NVIDIA GeForce RTX 4070 Laptop GPU", True),
                                        ("NVIDIA GeForce RTX 2070 Super with Max-Q Design", True)])
def test_puissance_lisible_mais_pas_reglable(tmp_path, mode, nom, varie):
    """Toute recherche s'arrêtait aussitôt sur une fausse alerte : « ÉCHEC de la remise des réglages d'origine »."""
    carte = creer_carte("nvidia", 3, api_decalages="r555", proba_redemarrage=0.0)
    carte.nom = nom
    nvml = Verrouillee([carte])
    nvml.varie = varie
    nvml.nvmlInit()
    s = Session(PiloteNvml(nvml, 0), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                Options(mode=mode, duree=Duree.RAPIDE), dossier=tmp_path, pas_echantillon_s=PAS_SIMULATION_S)
    res = s.rechercher()
    assert res.statut == "valide", res.motif
    assert res.origine_remise and carte.reglage == carte.origine
    assert any("limite de puissance" in a for a in res.avertissements)
    # La fenêtre rouvre la carte après une recherche : elle ne sait plus que la limite est refusée.
    p = PiloteNvml(nvml, 0)
    ok, motif = resultats.appliquer(p, tmp_path, resultats.lire(tmp_path)[mode])
    assert ok, motif
    assert all(resultats.toujours_en_place(p, tmp_path) for _ in range(5))
    assert resultats.revenir_origine(p, tmp_path)[0] and carte.reglage == carte.origine


# ---------------------------------------------------------------- disque plein pendant une recherche
class Disque:
    """À partir de la `k`-ième écriture, plus de place pendant `duree` écritures."""

    def __init__(self, monkeypatch):
        import sys

        self.k, self.duree, self.compte = TOUJOURS, 0, 0
        ligne, fichier = Journal.ecrire, fichiers.ecrire_atomique
        monkeypatch.setattr(Journal, "ecrire", lambda j, t, **d: (self.compter(), ligne(j, t, **d))[1])
        for nom, m in list(sys.modules.items()):
            if nom.startswith("gpu_tuner") and getattr(m, "ecrire_atomique", None) is fichier:
                monkeypatch.setattr(m, "ecrire_atomique", lambda *a, **o: (self.compter(), fichier(*a, **o))[1])

    def compter(self):
        self.compte += 1
        if self.k <= self.compte < self.k + self.duree:
            raise PLEIN

    def remplir(self, k, duree=TOUJOURS):
        self.k, self.duree, self.compte = k, duree, 0

    def vider(self):
        self.k = TOUJOURS


@pytest.fixture
def disque(monkeypatch):
    return Disque(monkeypatch)


def test_disque_plein_pendant_une_recherche(tmp_path, disque):
    """L'origine est remise, sans fausse consigne « redémarrez le PC » ; la place revenue, la recherche reprend."""
    def chercher(dossier):
        carte = creer_scenario("nvidia-rtx50", 3)
        carte.pannes.proba_redemarrage = 0.0
        carte.params.update(bruit=0.0, zone_tardive=0.0)  # ce hasard dépend de l'heure, que la panne change
        return carte, lambda: rechercher_en_simulation(carte, dossier, Options(mode=Mode.OC, duree=Duree.RAPIDE))[0]

    disque.remplir(TOUJOURS)
    entiere = chercher(tmp_path / "entiere")[1]()
    assert entiere.statut == "valide"
    total = disque.compte
    for k in (1, 3, 9, total // 2, total - 4, total - 3, total - 1, total):
        dossier = tmp_path / str(k)
        carte, lancer = chercher(dossier)
        disque.remplir(k)
        res = lancer()
        # Rien à garder avant la mesure de référence, ni une fois la recherche réussie ; sinon : en pause.
        assert res.statut == ("pause" if 9 <= k < total - 3 else "arret"), (k, res.motif)
        assert res.origine_remise and carte.reglage == carte.origine, k
        assert "No space left" in res.motif and "Erreur interne" not in res.motif, (k, res.motif)
        assert res.final is None and Mode.OC not in resultats.lire(dossier), k
        # Les 5 dernières écritures : résultat dans le journal, origine remise, fin, profil, « Mes résultats ».
        assert ("La recherche a réussi" in res.motif) == (k >= total - 3), k
        assert not list(dossier.rglob("*.tmp"))
        disque.vider()
        res = lancer()
        assert res.statut == "valide" and carte.reglage == carte.origine, (k, res.motif)
        assert res.final["decalage_gpu_mhz"] <= entiere.final["decalage_gpu_mhz"], k
        assert lire_journal(dossier / "essais.jsonl").lignes_illisibles == 0


def test_fichier_temporaire_retire_si_le_disque_est_plein(tmp_path, monkeypatch):
    fichiers.ecrire_json(tmp_path / "a.json", {"a": 1})

    def plein(_):
        raise PLEIN

    monkeypatch.setattr(os, "fsync", plein)
    with pytest.raises(OSError):
        fichiers.ecrire_json(tmp_path / "a.json", {"a": 2})
    assert [p.name for p in tmp_path.iterdir()] == ["a.json"] and fichiers.lire_json(tmp_path / "a.json") == {"a": 1}


# ---------------------------------------------------------------- la fenêtre, carte muette ou disque plein
class NvmlMuette(NvmlSimule):
    """À la `k`-ième question, la carte ne répond plus pendant `duree` questions (son pilote redémarre)."""

    k, duree, compte = TOUJOURS, 0, 0

    def _c(self, h):
        self.compte += 1
        if self.compte == self.k:
            self._cartes[h].appels_muets = self.duree
        return super()._c(h)


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(scope="module")
def modele(tmp_path_factory):
    """Deux résultats, dont l'un est appliqué."""
    d = tmp_path_factory.mktemp("modele") / "materiel"
    carte = creer_scenario("nvidia-rtx50", 1)
    for mode in (Mode.OC, Mode.UV):
        assert rechercher_en_simulation(carte, d, Options(mode=mode, duree=Duree.RAPIDE))[0].statut == "valide"
    assert resultats.appliquer(pilote_pour(carte), d, resultats.lire(d)[Mode.OC])[0]
    return d, dict(carte.reglage)


@pytest.fixture
def ouvrir(app, modele, tmp_path):
    ouvertes = []

    def faire(**options):
        from gpu_tuner.interface.accueil import FenetreAccueil
        from gpu_tuner.interface.cartes import CarteReelle

        d = tmp_path / f"{len(ouvertes)}" / "materiel"
        shutil.copytree(modele[0], d)
        carte = creer_scenario("nvidia-rtx50", 1)
        carte.reglage.update(modele[1])
        nvml = NvmlMuette([carte])
        m = Materiel(nvml=nvml, systeme=Windows(), tension=lambda n: None, taches=lambda a: 0)
        f = FenetreAccueil(d, carte=CarteReelle(d, materiel=m, outils=lambda d, a: {}), confirmer=lambda t: True,
                           informer=lambda t, x: f.messages.append(f"{t} | {x}"), choisir=lambda t, x, o: 0,
                           saisir=lambda plages, proposees: dict(proposees, decalage_gpu_mhz=45),
                           taches=lambda a: 0, **options)
        f.messages = []
        ouvertes.append(f)
        return f, carte, nvml

    yield faire
    for f in ouvertes:
        f.close()


GESTES = {
    "appliquer": lambda f: f.appliquer(resultats.lire(f.dossier)[Mode.UV]),
    "valeurs": lambda f: f.reglage_personnalise(),
    "origine": lambda f: f.revenir_origine(),
}


def verifier(f, carte):
    """Ce que la fenêtre dit et note correspond à ce qu'il y a sur la carte."""
    dernier, reel = f.messages[-1], dict(carte.reglage)
    if "redémarrez le PC." in dernier:
        return
    note = resultats.profil(f.dossier)["reglage"] if resultats.reglage_applique(f.dossier) else carte.origine
    assert reel in (carte.origine, dict(note)), dernier
    if "réglages d'origine remis" in dernier.lower():
        assert reel == carte.origine, dernier


@pytest.mark.parametrize("geste", GESTES)
def test_fenetre_carte_muette(ouvrir, geste):
    """Le pilote NVIDIA redémarre au milieu d'un clic : une phrase claire, jamais une erreur ni un faux « remis »."""
    for k, duree in ((1, TOUJOURS), (2, 3), (4, TOUJOURS), (6, 1), (9, TOUJOURS), (12, 5), (16, TOUJOURS), (21, 2)):
        f, carte, nvml = ouvrir()
        nvml.k, nvml.duree, nvml.compte = k, duree, 0
        GESTES[geste](f)
        carte.appels_muets = 0
        assert f.messages, (k, duree)
        verifier(f, carte)


@pytest.mark.parametrize("geste", GESTES)
def test_fenetre_disque_plein(ouvrir, disque, geste):
    """Le réglage restait sur la carte sans être noté, et « Revenir aux réglages d'origine » ne faisait rien."""
    for k in range(1, 6):
        f, carte, _ = ouvrir()
        disque.remplir(k)
        GESTES[geste](f)
        disque.vider()
        verifier(f, carte)
        if geste == "origine":
            assert carte.reglage == carte.origine and "remis et vérifiés" in f.messages[-1]
        elif k == 1:
            assert "place sur le disque" in f.messages[-1] and carte.reglage != carte.origine  # l'ancien, intact


def test_carte_muette_la_fenetre_garde_ce_qu_elle_sait(ouvrir):
    f, carte, _ = ouvrir()
    f.afficher_carte()
    carte.appels_muets = TOUJOURS
    for afficher in (f.afficher_carte, f.afficher_resultats, f.afficher_accueil):
        afficher()
    assert "RTX 5070" in f.nom_carte.text() and "ne répond pas en ce moment" in f.info.text()
    carte.appels_muets = 0
    f.afficher_resultats()
    assert "mode 1 appliqué" in f.info.text()


def test_fin_de_recherche_carte_muette_le_pc_s_eteint_quand_meme(ouvrir):
    """La dernière question à la carte passait avant l'extinction : une erreur, et le PC restait allumé toute la nuit."""
    eteints = []
    f, carte, _ = ouvrir(eteindre=lambda: eteints.append(True) or "")
    f.case_eteindre.setChecked(True)
    carte.appels_muets = TOUJOURS
    f._termine(ResultatRecherche(statut="aucun", mode=Mode.OC, motif="rien de mieux"))
    assert "rien de mieux" in f.fin.text() and f.boite_extinction is not None
    next(b for b in f.boite_extinction.buttons() if b.text() == "Éteindre maintenant").click()
    assert eteints == [True]


def test_erreur_a_l_ouverture_de_session_jamais_montree_par_windows(tmp_path, monkeypatch):
    """Tâche de démarrage : une erreur imprévue est notée, elle n'ouvre pas la boîte technique de Windows."""
    from gpu_tuner.interface import materiel

    def rate(*a, **k):
        raise RuntimeError("imprévu")

    monkeypatch.setattr(materiel, "demarrage", rate)
    assert gui.demarrage_sans_fenetre(["--dossier", str(tmp_path), "--demarrage"]) == 1
    assert "imprévu" in (materiel.dossier_materiel(tmp_path) / gui.FICHIER_ERREURS).read_text(encoding="utf-8")
