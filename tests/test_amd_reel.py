"""Une carte AMD par tout le chemin de la « vraie » carte : ouverture, recherche, application, démarrage de Windows,
surveillant, ventilateurs et fenêtre. ADLX, Windows et les outils sont imités ; rien n'a jamais été essayé sur une vraie
Radeon : à tester sur le PC."""

from __future__ import annotations

import argparse
import json
import os

import pytest

from gpu_tuner import resultats
from gpu_tuner import ventilation as v
from gpu_tuner.config import Options
from gpu_tuner.interface import cli
from gpu_tuner.interface import materiel as reel
from gpu_tuner.interface.materiel import demarrage_dans
from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel import ouverture
from gpu_tuner.materiel.amd_adlx import ErreurAdlx, PiloteAdlx, _Connexion, _plage
from gpu_tuner.materiel.base import CapteursMuets, ErreurPilote
from gpu_tuner.materiel.choix import ChoixImpossible
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.adlx_simule import ADLX_RESULT, AdlxSimule
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Marque, Mode, PointsVentilateurs
from gpu_tuner.optimiser_ventilateurs import TestsVentilateurs
from gpu_tuner.outils.reels import meme_carte
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.securite import surveillant as sv
from gpu_tuner.securite import ventilateurs as sven
from gpu_tuner.securite import ventilateurs_amd as va
from gpu_tuner.securite.garde import GardeVentilateurs, RefusReglage
from gpu_tuner.simulation import PAS_SIMULATION_S
from gpu_tuner.systeme import tache_demarrage, verrou
from gpu_tuner.systeme.simule import SystemeSimule
from tests.aides import appliquer_teste
from tests.test_essai_outils import Outils
from tests.test_recherche_reelle import HorlogeOutils, Windows, arguments, lancer

COURBE = v.Courbe(((60, 30), (70, 45), (80, 65), (90, 100)))
GENERATIONS = ("RDNA2", "RDNA3", "RDNA4")


def puce_ryzen():
    return creer_carte("amd", 9, integree=True, prise_en_charge=False, nom="AMD Radeon(TM) Graphics")


def preparer(tmp_path, cartes=None, **options):
    liste = cartes or [puce_ryzen(), creer_carte("amd", 1, **options)]  # le cas courant : Ryzen et Radeon
    carte = liste[-1]
    carte.charge = "legere"
    outils = Outils(tmp_path / "outils", carte.nom, carte=carte)
    m = reel.Materiel(adlx=AdlxSimule(liste), systeme=Windows(), lanceur=outils.lanceur, temps=outils.horloge.temps(),
                      commande=outils.commande, horloge=HorlogeOutils(outils), tension=lambda n: None,
                      taches=lambda arguments: 0, ouvrir_fichier=lambda chemin: None)
    return carte, outils, m


def fermee(adlx) -> bool:
    return adlx not in _Connexion.ouvertes and not adlx.ouvert


# ---------------------------------------------------------------- trouver la carte
class SansPiloteNvidia(NvmlSimule):
    """Pas de pilote NVIDIA sur ce PC."""

    def nvmlInit(self):  # noqa: N802
        raise self.NVMLError(ouverture.BIBLIOTHEQUE_ABSENTE)


class AdlxInterdit:
    def __getattr__(self, nom):
        raise AssertionError("ADLX ne doit pas être ouvert")


def test_carte_nvidia_d_abord_sans_ouvrir_adlx():
    nvml = NvmlSimule([creer_scenario("nvidia-rtx50", 1)])
    assert ouverture.choisir(nvml, AdlxInterdit()) == (Marque.NVIDIA, 0)
    assert nvml._ouvertures == 0


@pytest.mark.parametrize("nvml", [None, SansPiloteNvidia([]), NvmlSimule([])])
def test_radeon_trouvee_et_puce_du_processeur_ignoree(nvml):
    adlx = AdlxSimule([puce_ryzen(), creer_carte("amd", 1)])
    assert ouverture.choisir(nvml, adlx) == (Marque.AMD, 1)
    assert fermee(adlx)


def test_aucune_carte_ou_plusieurs():
    for cartes, plusieurs in (([puce_ryzen()], False), ([creer_carte("amd", 1), creer_carte("amd", 2)], True)):
        with pytest.raises(ChoixImpossible) as e:
            ouverture.choisir(None, AdlxSimule(cartes))
        assert e.value.plusieurs is plusieurs


def test_pilote_nvidia_muet_dit_l_erreur_nvidia():
    """GeForce dont le pilote redémarre, Ryzen avec sa puce Radeon : la puce ne remplace jamais la carte."""
    carte = creer_scenario("nvidia-rtx50", 1)
    carte.appels_muets = 10**6
    nvml = NvmlSimule([carte])
    with pytest.raises(nvml.NVMLError):
        ouverture.choisir(nvml, AdlxSimule([puce_ryzen()]))


def test_ni_nvidia_ni_amd():
    class Refuse(AdlxSimule):
        def ADLXHelper(self):  # noqa: N802
            aide = super().ADLXHelper()
            aide.Initialize = lambda: ADLX_RESULT.ADLX_FAIL
            return aide
    with pytest.raises(ErreurAdlx):
        ouverture.choisir(SansPiloteNvidia([]), Refuse([]))


def test_connexion_partagee_et_rendue_une_seule_fois():
    adlx = AdlxSimule([creer_carte("amd", 1), creer_carte("amd", 2)])
    a, b = PiloteAdlx(adlx, 0), PiloteAdlx(adlx, 1)
    assert adlx.ouvertures == 1
    a.fermer()
    a.fermer()  # deux fois : sans effet
    assert adlx.ouvert and b.identifier().nom
    b.fermer()
    assert fermee(adlx)
    with pytest.raises(ErreurAdlx):
        b.identifier()
    PiloteAdlx(adlx, 0).fermer()
    assert adlx.ouvertures == 2


def test_carte_absente_ne_garde_pas_adlx_ouvert():
    adlx = AdlxSimule([creer_carte("amd", 1)])
    with pytest.raises(IndexError):
        PiloteAdlx(adlx, 5)
    assert fermee(adlx)


@pytest.mark.parametrize("plage", [None, {"min_value": 9, "max_value": 1, "step": 1},
                                   {"min_value": -858993460, "max_value": 0, "step": 1},
                                   {"min_value": 0, "max_value": 10, "step": -3}])
def test_plage_illisible_jamais_utilisee(plage):
    with pytest.raises(ErreurAdlx):
        _plage(plage)


@pytest.mark.parametrize("nom,portable", [
    ("AMD Radeon RX 7900M", True), ("AMD Radeon RX 7600M XT", True), ("AMD Radeon RX 6800S", True),
    ("AMD Radeon RX 7800 XT", False), ("AMD Radeon RX 9070 XT", False), ("AMD Radeon RX 6650 XT", False)])
def test_portable_reconnu_a_son_nom(nom, portable):
    assert pilote_pour(creer_carte("amd", 1, nom=nom)).identifier().portable is portable


@pytest.mark.parametrize("muets", range(1, 40))
def test_carte_muette_n_importe_quand_jamais_prise_pour_une_autre(muets):
    """Le pilote redémarre au milieu d'une lecture : une erreur, ou la bonne réponse, jamais « non prise en charge »."""
    carte = creer_carte("amd", 1)
    attendu = pilote_pour(carte).identifier()
    p = pilote_pour(carte)
    carte.appels_muets = muets
    for lire, voulu in ((p.identifier, attendu), (p.ventilateurs, None)):
        try:
            lu = lire()
        except (ErreurAdlx, CapteursMuets):
            continue
        assert lu is not None and (voulu is None or (lu.nom, lu.prise_en_charge) == (voulu.nom, voulu.prise_en_charge))
    carte.appels_muets = 0
    assert p.identifier() == attendu and p.ventilateurs() is not None


# ---------------------------------------------------------------- recherche, application, démarrage
@pytest.mark.parametrize("generation", GENERATIONS)
def test_recherche_complete_sur_la_radeon_imitee(tmp_path, capsys, generation):
    carte, outils, m = preparer(tmp_path, generation=generation)
    code = lancer(tmp_path, m, arguments(outils))
    sortie = capsys.readouterr().out
    assert code == 0, sortie
    dossier = tmp_path / "donnees" / "materiel"
    assert json.loads((dossier / sv.FICHIER_MATERIEL).read_text(encoding="utf-8")) == {"marque": "amd", "index": 1}
    assert carte.appels_ecriture and carte.reglage == carte.origine
    assert not lire_journal(dossier / "essais.jsonl").recherche_en_cours()
    assert fermee(m.adlx) and "Résultat : valide" in sortie


@pytest.fixture
def surveille(monkeypatch):
    """Le surveillant et la tâche de démarrage ouvrent eux-mêmes la carte."""
    def brancher(*cartes):
        adlx = AdlxSimule(list(cartes))
        monkeypatch.setattr(sv, "ouvrir_adlx", lambda: adlx)
        monkeypatch.setattr(sv, "ouvrir_nvml", lambda: SansPiloteNvidia([]))
        monkeypatch.setattr(sv, "_pilote_reel", None)
        monkeypatch.setattr(sv, "PAUSE_RESTAURATION_S", 0.0)
        monkeypatch.setattr(reel, "PAUSE_CARTE_S", 0.0)
        monkeypatch.setattr(va, "PAUSE_CARTE_S", 0.0)
        return adlx
    yield brancher
    sv.fermer_pilote()


def pousser(carte, **valeurs):
    carte.reglage.update(valeurs)


def test_surveillant_remet_l_origine_meme_carte_deplacee(tmp_path, surveille):
    carte = creer_carte("amd", 1, generation="RDNA3")
    surveille(puce_ryzen(), carte)
    (tmp_path / "origine.json").write_text(json.dumps(dict(carte.origine)), encoding="utf-8")
    sv.ecrire_materiel(tmp_path, "amd", 0)  # la puce du processeur est passée devant depuis (réglage du BIOS)
    pousser(carte, freq_max_gpu=carte.origine["freq_max_gpu"] + 60)
    assert sv.lire_temperature(tmp_path) is not None
    assert sv.restaurer(tmp_path, "test") is True and carte.reglage == carte.origine


def test_surveillant_apres_un_plantage_du_pilote(tmp_path, surveille):
    carte = creer_carte("amd", 1, generation="RDNA3")
    surveille(carte)
    (tmp_path / "origine.json").write_text(json.dumps(dict(carte.origine)), encoding="utf-8")
    sv.ecrire_materiel(tmp_path, "amd", 0)
    assert sv.lire_temperature(tmp_path) is not None
    pousser(carte, tension_gpu=carte.origine["tension_gpu"] - 60)
    carte.appels_muets = 6
    assert sv.restaurer(tmp_path, "test") is True and carte.reglage == carte.origine


@pytest.mark.parametrize("contenu", ["{", '{"marque": "amd"}', '{"marque": "?", "index": "x"}'])
def test_fichier_de_la_carte_abime(tmp_path, surveille, contenu):
    carte = creer_carte("amd", 1)
    surveille(puce_ryzen(), carte)
    (tmp_path / sv.FICHIER_MATERIEL).write_text(contenu, encoding="utf-8")
    assert sv.ouvrir_pilote(tmp_path).identifier().nom == carte.nom


@pytest.mark.parametrize("generation", GENERATIONS)
def test_reglage_applique_garde_au_demarrage_puis_desinstalle(tmp_path, surveille, monkeypatch, generation):
    from gpu_tuner.interface.cartes import CarteReelle
    from gpu_tuner.systeme import reprise_auto

    carte, _, m = preparer(tmp_path, [creer_carte("amd", 1, generation=generation)])
    surveille(carte)
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    vraie = CarteReelle(dossier, materiel=m)
    voulu = {"freq_max_gpu": carte.origine["freq_max_gpu"] + 40}
    ok, motif = vraie.avec_pilote(lambda p: appliquer_teste(p, dossier, voulu))
    assert ok, motif
    assert vraie.choisir_ventilateurs(v.Choix(v.MANUELLE, COURBE, COURBE)) == ""
    resultats.noter_demarrage(dossier, True)
    ecrite = [list(p) for p in carte.courbe]
    assert ecrite
    for efface in (False, True):  # le pilote AMD garde ses réglages, sauf mise à jour ou plantage
        if efface:
            carte.reglage.update(carte.origine)
            carte.ventilateurs_usine()
        monkeypatch.setattr(sv, "_pilote_reel", None)
        assert demarrage_dans(dossier, None, arret_anormal=False) == 0
        assert carte.reglage["freq_max_gpu"] == voulu["freq_max_gpu"]
        assert sv.main(["--ventilateurs", "lancer", "--dossier", str(dossier)]) == 0
        assert carte.courbe == ecrite

    taches = []
    monkeypatch.setattr(reprise_auto, "executer_reel", lambda a: taches.append(a) or 0)
    monkeypatch.setattr(reprise_auto, "supprimer_tache", lambda *a: None)
    monkeypatch.setattr(tache_demarrage, "supprimer_tache", lambda *a: None)
    monkeypatch.setattr(sv, "_pilote_reel", None)
    assert cli.cmd_desinstallation(argparse.Namespace(), tmp_path) == 0
    assert carte.reglage == carte.origine and carte.courbe == [] and carte.arret_a_froid
    assert any(tache_demarrage.NOM_TACHE_VENTILATEURS in t for t in taches)


def test_reglage_automatique_du_logiciel_d_amd(tmp_path):
    """ADLX demande de repasser par l'usine avant tout réglage manuel ; pour les seuls ventilateurs, on ne le fait pas :
    cela effacerait un réglage choisi par l'utilisateur."""
    carte = creer_carte("amd", 1, generation="RDNA3")
    p = pilote_pour(carte)
    carte.reglage_auto = True
    with pytest.raises(ErreurPilote, match="réglage automatique"):
        GardeVentilateurs(p).suivre(COURBE)
    assert carte.reglage_auto
    ok, motif = resultats.appliquer_personnalise(p, tmp_path, {"freq_max_gpu": carte.origine["freq_max_gpu"] + 30})
    assert ok, motif
    assert not carte.reglage_auto and p.lire_reglage()["freq_max_gpu"] == carte.origine["freq_max_gpu"] + 30


def test_remise_d_usine_garde_la_courbe(tmp_path):
    carte = creer_carte("amd", 1)
    p = pilote_pour(carte)
    GardeVentilateurs(p).suivre(COURBE)
    avant = [list(x) for x in carte.courbe]
    assert resultats.appliquer_personnalise(p, tmp_path, {"freq_max_gpu": carte.origine["freq_max_gpu"] + 30})[0]
    assert resultats.revenir_origine(p, tmp_path)[0]
    assert ["ResetToFactory", 0] in carte.appels_ecriture and carte.courbe == avant


# ---------------------------------------------------------------- courbe confiée au pilote
@pytest.mark.parametrize("nombre", [2, 3, 5, 6, 8])
def test_points_de_la_courbe(nombre):
    for courbe in (COURBE, v.courbe_manuelle([20, 20, 60, 60, 100, 100]), v.courbe_manuelle([100] * 6)):
        points = v.points_pour(courbe, nombre, (20, 100), (25, 100))
        t = [p[0] for p in points]
        vitesses = [p[1] for p in points]
        assert len(points) == nombre and t == sorted(set(t)) and vitesses == sorted(vitesses)
        assert t[0] == 60 and points[-1] == (90, 100) and min(vitesses) >= 20
        if nombre >= len(courbe.points):
            essai = v.Courbe(points)
            assert all(abs(essai.vitesse(x) - courbe.vitesse(x)) <= 1 for x in range(60, 91))


def test_points_decales_ou_impossibles():
    normaux, decales = (v.points_pour(COURBE, 5, (20, 100), (25, 110), d) for d in (0, 12))
    assert [(t + 12, x) for t, x in normaux] == list(decales)
    assert v.points_pour(COURBE, 5, (35, 100), (25, 85))[-1] == (85, 100)  # carte qui s'arrête à 85 °C
    for limites in ((25, 62), (95, 100)):
        with pytest.raises(ValueError, match="impossible"):
            v.points_pour(COURBE, 5, (20, 100), limites)


def test_courbe_confiee_puis_rendue():
    carte = creer_carte("amd", 1)
    p = pilote_pour(carte)
    g = GardeVentilateurs(p)
    assert p.ventilateurs().manuel is False
    g.suivre(COURBE)
    assert p.ventilateurs().manuel is True and carte.courbe[-1] == [90, 100] and carte.arret_a_froid
    g.regler(45)  # vitesse fixe des tests
    assert carte.courbe[-1] == [100, 100] and {x for _, x in carte.courbe[:-1]} == {45} and not carte.arret_a_froid
    assert carte.vitesse_ventilateur() == 45
    assert g.automatique() and carte.courbe == [] and carte.arret_a_froid and p.ventilateurs().manuel is False


def test_carte_sans_mode_0_tour():
    carte = creer_carte("amd", 1)
    carte.params["arret_ventilateurs"] = False
    p = pilote_pour(carte)
    GardeVentilateurs(p).suivre(COURBE)
    assert p.points_ventilateurs().arret is None
    assert not any(a[0] == "SetZeroRPMState" for a in carte.appels_ecriture)


@pytest.mark.parametrize("panne", [{"refus": ("SetFanTuningStates",)}, {"applique_autre": {"SetFanTuningStates": 1}}])
def test_courbe_refusee_ou_pas_prise_en_compte(panne):
    carte = creer_carte("amd", 1)
    for k, x in panne.items():
        setattr(carte.pannes, k, x)
    with pytest.raises(ErreurPilote):
        GardeVentilateurs(pilote_pour(carte)).suivre(COURBE)
    assert carte.courbe == [] and carte.arret_a_froid


def test_courbe_trop_lente_ou_carte_non_reglable_refusee():
    carte = creer_carte("amd", 1)
    with pytest.raises(ValueError):
        v.Courbe.lue([[60, 30], [90, 80]])
    carte.params["ventilateurs_fixes"] = True
    with pytest.raises(RefusReglage):
        GardeVentilateurs(pilote_pour(carte)).suivre(COURBE)
    assert carte.appels_ecriture == []


def test_ecriture_directe_refusee():
    p = pilote_pour(creer_carte("amd", 1))
    for f, a in ((p.ecrire_courbe, PointsVentilateurs(((60, 30),))), (p.ecrire_ventilateurs, 50)):
        with pytest.raises(PermissionError):
            f(object(), a)


# ---------------------------------------------------------------- tests des préréglages
@pytest.mark.parametrize("point_chaud", [False, True])
@pytest.mark.parametrize("graine", range(1, 7))
def test_prereglages_sans_perte(tmp_path, graine, point_chaud):
    carte = creer_carte("amd", graine)
    carte.params["perte_par_degre"] = 0.001
    carte.params["courbe_point_chaud"] = point_chaud  # ce que regarde le pilote n'est pas documenté
    reglage = dict(carte.reglage)
    t = TestsVentilateurs(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "e.jsonl"),
                          Options(mode=Mode.OC), pas_echantillon_s=PAS_SIMULATION_S)
    m = t.optimiser()
    assert carte.courbe == [] and carte.reglage == reglage
    p = m.prereglages
    assert p["silencieux"].vitesse <= p["equilibre"].vitesse <= p["frais"].vitesse
    assert m.decalage == 0 or point_chaud and 10 <= m.decalage <= v.DECALAGE_MAX_C
    v.noter_mesures(tmp_path, m)
    assert v.lire_mesures(tmp_path, m.carte) == m


def test_choix_note_avec_son_decalage(tmp_path):
    for d in (0, 12):
        c = v.Choix(v.MANUELLE, COURBE, COURBE, True, "x", d)
        v.noter_choix(tmp_path, c)
        assert v.lire_choix(tmp_path) == c
    texte = (tmp_path / v.FICHIER).read_text(encoding="utf-8")
    (tmp_path / v.FICHIER).write_text(texte.replace("12", "99"), encoding="utf-8")
    assert v.lire_choix(tmp_path).decalage == 0


# ---------------------------------------------------------------- la courbe, d'un jour à l'autre
@pytest.fixture
def radeon(tmp_path):
    from gpu_tuner.interface.cartes import CarteReelle

    carte, o, m = preparer(tmp_path)
    taches: list[list[str]] = []
    m.taches = lambda a: taches.append(a) or 0
    dossier = tmp_path / "materiel"
    dossier.mkdir()
    chemins = {"furmark": o.furmark, "blender": o.blender, "memtest": o.memtest, "jeu": None}
    c = CarteReelle(dossier, materiel=m, sans_surveillant=True, outils=lambda d, a: chemins)
    c.lancer_programme = lambda a: pytest.fail("aucun programme pour une carte AMD")
    c.carte, c.vues = carte, taches
    c.identifier()
    return c


def choix(c):
    return v.Choix(v.MANUELLE, COURBE, COURBE, carte=c.identifier().carte())


def test_courbe_choisie_effacee_puis_remise(radeon):
    assert radeon.choisir_ventilateurs(choix(radeon)) == "" and radeon.ventilateurs_arretes() == ""
    assert any("/Create" in t and tache_demarrage.NOM_TACHE_VENTILATEURS in t for t in radeon.vues)
    ecrite = [list(p) for p in radeon.carte.courbe]
    radeon.carte.ventilateurs_usine()
    assert "s'est arrêté" in radeon.ventilateurs_arretes()
    radeon.relancer_ventilateurs()
    assert radeon.carte.courbe == ecrite and radeon.ventilateurs_arretes() == ""


def test_courbe_choisie_ailleurs_jamais_ecrasee(radeon):
    assert radeon.choisir_ventilateurs(choix(radeon)) == ""
    radeon.carte.courbe = [[50, 40], [60, 50], [70, 60], [80, 80], [90, 100]]
    radeon.relancer_ventilateurs()
    assert radeon.carte.courbe[0] == [50, 40] and "autre logiciel" in radeon.ventilateurs_arretes()


def test_autre_carte_jamais_reglee(radeon):
    c = choix(radeon)
    c.carte = "une autre"
    v.noter_choix(radeon.dossier, c)
    radeon.relancer_ventilateurs()
    assert radeon.carte.courbe == [] and "a changé" in radeon.ventilateurs_arretes()


def test_essais_coupes_net_puis_ventilateurs_rendus(radeon):
    va.EssaisEnCours(radeon.dossier)
    radeon.avec_pilote(lambda p: GardeVentilateurs(p).regler(35))
    assert radeon.carte.courbe
    cle = verrou.Verrou(radeon.dossier, sven.VERROU_EFFACEMENT)
    assert cle.prendre()  # les tests tournent encore, dans une autre fenêtre
    radeon.relancer_ventilateurs()
    assert radeon.carte.courbe
    cle.rendre()
    radeon.relancer_ventilateurs()
    assert radeon.carte.courbe == [] and not (radeon.dossier / va.FICHIER_ESSAIS).exists()


def test_courbe_retiree_pendant_une_recherche_puis_reposee(tmp_path, radeon):
    assert radeon.choisir_ventilateurs(choix(radeon)) == ""
    ecrite = [list(p) for p in radeon.carte.courbe]
    pendant = []
    m = radeon.materiel
    m.observateur = lambda e, d: pendant.append(list(radeon.carte.courbe))
    a = argparse.Namespace(oui=True, usine=False, carte=None, copie=None, automatique=False, sans_surveillant=True,
                           **radeon.outils(None, None))
    assert reel.rechercher(a, tmp_path, Options(mode=Mode.OC), False, m) == 0
    assert pendant and not any(pendant) and radeon.carte.courbe == ecrite


def test_choix_refuse_pendant_une_recherche_ou_carte_muette(radeon):
    with verrou.Verrou(radeon.dossier):
        assert "autre fenêtre" in radeon.choisir_ventilateurs(choix(radeon))
    c = choix(radeon)
    radeon.carte.appels_muets = 10**6
    assert "ne répond pas" in radeon.choisir_ventilateurs(c)
    assert radeon.ventilateurs_arretes() == ""  # l'onglet dit déjà que la carte ne répond pas
    radeon.relancer_ventilateurs()
    radeon.carte.appels_muets = 0
    assert radeon.carte.courbe == []


def test_courbe_refusee_oubliee(radeon):
    radeon.carte.pannes.refus = ("SetFanTuningStates",)
    assert "pas accepté cette courbe" in radeon.choisir_ventilateurs(choix(radeon))
    note = v.lire_choix(radeon.dossier)
    assert not note.actif and note.manuelle == COURBE


def test_demarrage_carte_jamais_prete(tmp_path, surveille):
    carte = creer_carte("amd", 1)
    surveille(carte)
    sv.ecrire_materiel(tmp_path, "amd", 0)
    v.noter_choix(tmp_path, v.Choix(v.MANUELLE, COURBE))
    carte.appels_muets = 10**6
    assert va.au_demarrage(tmp_path) == 1
    carte.appels_muets = 3
    assert va.au_demarrage(tmp_path) == 0 and carte.courbe


# ---------------------------------------------------------------- fenêtre
def test_onglet_ventilateurs_de_bout_en_bout(radeon):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")  # noqa: N806
    from gpu_tuner.interface.accueil import FenetreAccueil
    from tests.test_onglet_ventilateurs import faire_les_tests

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    f = FenetreAccueil(radeon.dossier, carte=radeon, confirmer=lambda t: True, choisir=lambda t, x, o: 1,
                       informer=lambda t, x: None)
    try:
        f.show()
        f.onglets.setCurrentWidget(f._defil[f.page_ventilateurs])
        p = f.page_ventilateurs
        assert not p.panneau.isHidden() and p.case.isHidden()  # le pilote AMD garde la courbe : rien à cocher
        faire_les_tests(f)
        assert isinstance(f.resultat, v.Mesures), f.resultat
        assert radeon.carte.courbe == [] and not (radeon.dossier / va.FICHIER_ESSAIS).exists()
        p.boutons[v.EQUILIBRE].click()
        assert "pilote AMD" in p.regles.text()
        p.b_appliquer.click()
        assert radeon.carte.courbe and "suivent" in p.message.text()
        f.ventilateurs_lances -= 60
        p._relever()
        assert p.alerte.isHidden()
        f.b_origine.click()
        assert radeon.carte.courbe == [] and not v.lire_choix(radeon.dossier).actif
    finally:
        f.close()
        f.deleteLater()


def test_textes_carte_inaccessible():
    pytest.importorskip("PySide6.QtWidgets")
    from gpu_tuner.interface.gui import texte_carte_inaccessible as texte

    assert "plusieurs cartes" in texte(ChoixImpossible("x", plusieurs=True))
    assert "n'a pas de carte" in texte(ChoixImpossible("x")) and "Radeon" in texte(ErreurAdlx("x"))


# ---------------------------------------------------------------- noms écrits par les outils
def test_meme_carte():
    for nom in ("AMD Radeon(TM) RX 7800 XT", "Radeon RX 7800 XT", "AMD Radeon RX 7800 XT Series"):
        assert meme_carte(nom, "AMD Radeon RX 7800 XT")
    for a, b in (("AMD Radeon RX 7800 XT", "AMD Radeon RX 7800"), ("AMD Radeon(TM) Graphics", "AMD Radeon RX 7800 XT"),
                 ("NVIDIA GeForce RTX 5070", "NVIDIA GeForce RTX 5070 Ti"), ("", "AMD")):
        assert not meme_carte(a, b)
