"""Un pilote qui plante ne répond plus pendant quelques secondes : la recherche continue, l'origine est remise."""

from __future__ import annotations

import time

import pytest

from gpu_tuner.config import Options
from gpu_tuner.horloge import HorlogeReelle
from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.modeles import Duree, Mode, TypeCharge, Verdict
from gpu_tuner.moteur import ArretSecurite, CapteursPerdus, Session
from gpu_tuner.outils.base import Banc, DescriptionOutil, Fin, Tic
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.simulation import PAS_SIMULATION_S, rechercher_en_simulation
from gpu_tuner.systeme.simule import SystemeSimule

RAPIDE = Duree.RAPIDE


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("graine", range(1, 9))
@pytest.mark.parametrize("muet", [1, 6])
def test_plantages_du_pilote_sans_perdre_la_recherche(tmp_path, mode, graine, muet):
    """Chaque plantage rend la carte muette un moment : même résultat que si elle répondait tout de suite."""
    resultats = []
    for i, appels in enumerate((0, muet)):
        carte = creer_carte("nvidia", graine, api_decalages="r555", muet_apres_plantage=appels,
                            proba_redemarrage=0.0, proba_plantage_outil_seul=0.0)
        res, _ = rechercher_en_simulation(carte, tmp_path / str(i), Options(mode=mode, duree=RAPIDE))
        assert res.statut in ("valide", "aucun"), res.motif
        assert res.origine_remise and carte.reglage == carte.origine
        resultats.append((res.statut, res.final))
    assert resultats[0] == resultats[1]


class OutilScript:
    """Outil qui émet les tics donnés (durée, action) puis se termine."""

    def __init__(self, tics, charges=tuple(TypeCharge)):
        self.description = DescriptionOutil("script", "Outil de test", charges)
        self.tics = tics
        self.ferme = False

    def disponible(self):
        return True, ""

    def executer(self, charge, duree_s, contexte):
        try:
            for i, (dt, action) in enumerate(self.tics):
                if action:
                    action()
                yield Tic(dt, (i + 1) / len(self.tics))
            yield Fin(score=100.0)
        finally:
            self.ferme = True


def session(tmp_path, carte, tics):
    outil = OutilScript(tics)
    s = Session(pilote_pour(carte), Banc([outil]), SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                Options(mode=Mode.OC, duree=RAPIDE), dossier=tmp_path, pas_echantillon_s=1.0)
    s.demarrer()
    return s, outil


def test_un_a_coup_isole_est_tolere(tmp_path):
    s, _ = session(tmp_path, creer_scenario("nvidia-rtx50"), [(1, None)] * 5 + [(3.5, None)] + [(1, None)] * 5)
    res = s.executer_charge(TypeCharge.LOURDE, 15)
    assert res.termine and len(res.echantillons) == 11


@pytest.mark.parametrize("tics", [[(1, None), (6, None), (1, None)], [(2, None)] * 10])
def test_releves_trop_rares_ou_long_silence_refuses(tmp_path, tics):
    s, outil = session(tmp_path, creer_scenario("nvidia-rtx50"), tics)
    with pytest.raises(ArretSecurite):
        s.executer_charge(TypeCharge.LOURDE, 15)
    assert outil.ferme


def essai_muet(tmp_path, evenement: bool):
    """Une recherche dont la carte devient muette pendant chaque essai d'un décalage d'au moins 75 MHz."""
    carte = creer_scenario("nvidia-rtx50")
    p = pilote_pour(carte)
    banc = banc_simule(carte)
    vrai = p.capteurs

    def capteurs(t):
        if carte.reglage["decalage_gpu_mhz"] >= 75 and carte.charge != "repos":
            from gpu_tuner.materiel.base import CapteursMuets
            if evenement:
                carte.evenement("Display", 4101, "Avertissement")
            raise CapteursMuets("muet")
        return vrai(t)

    p.capteurs = capteurs
    s = Session(p, banc, SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                Options(mode=Mode.OC, duree=RAPIDE, vram=False), dossier=tmp_path,
                pas_echantillon_s=PAS_SIMULATION_S)
    return carte, s, s.rechercher()


@pytest.mark.parametrize("evenement", [True, False])
def test_carte_muette_pendant_un_essai(tmp_path, evenement):
    carte, s, res = essai_muet(tmp_path, evenement)
    assert res.statut in ("valide", "aucun"), res.motif  # la recherche va au bout
    assert res.origine_remise and carte.reglage == carte.origine
    hauts = [e for e in s.historique if e.reglage["decalage_gpu_mhz"] >= 75]
    assert hauts and not any(e.stable for e in hauts)
    assert hauts[0].verdict == (Verdict.INSTABLE if evenement else Verdict.NON_CONCLUANT)
    assert not lire_journal(tmp_path / "essais.jsonl").essai_en_cours()
    if res.final is not None:
        assert res.final["decalage_gpu_mhz"] < 75


def test_carte_vraiment_perdue_arrete_la_recherche(tmp_path):
    carte = creer_carte("nvidia", 7, capteurs_muets_apres_lectures=60)
    # Silence pendant une charge (pendant le refroidissement : test_refroidissement.py).
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=RAPIDE), soufflerie=None)
    assert res.statut == "arret" and "capteurs" in res.motif


def test_signal_de_vie_pendant_une_lecture_lente_de_windows(tmp_path):
    """Le journal d'événements de Windows peut mettre plus de 10 s à répondre : le surveillant ne doit pas croire
    le logiciel figé."""
    battements = []
    s, _ = session(tmp_path, creer_scenario("nvidia-rtx50"), [(1, None)])
    s.horloge, s.battement = HorlogeReelle(), lambda: battements.append(time.monotonic())
    assert s._pendant(lambda: time.sleep(1.2) or "lu") == "lu"
    assert len(battements) >= 2
    with pytest.raises(ValueError):
        s._pendant(lambda: int("x"))


def test_type_de_l_erreur():
    assert issubclass(CapteursPerdus, ArretSecurite)


@pytest.mark.parametrize("muets", range(1, 12))
def test_carte_muette_a_l_ouverture_jamais_prise_pour_une_carte_verrouillee(muets):
    """Interrogée pendant que le pilote redémarre, la carte était déclarée « sans décalage » pour toute la session :
    l'origine était dite remise, avec l'ancien décalage toujours en place."""
    carte = creer_scenario("nvidia-rtx50")
    carte.reglage.update(decalage_gpu_mhz=90)
    p = pilote_pour(carte)
    carte.appels_muets = muets
    for _ in range(20):
        try:
            info = p.identifier()
            break
        except Exception:  # noqa: BLE001 - la carte ne répond pas encore
            continue
    assert info.prise_en_charge, info.raison
    assert p.lire_reglage()["decalage_gpu_mhz"] == 90
    assert p.plages()["decalage_gpu_mhz"].max > 0


@pytest.mark.parametrize("muets", range(12))
def test_origine_dite_remise_seulement_si_elle_l_est(muets):
    from gpu_tuner.modeles import Reglage
    from gpu_tuner.securite.bornes import calculer_bornes
    from gpu_tuner.securite.garde import Garde

    carte = creer_scenario("nvidia-rtx50")
    origine = Reglage(dict(carte.origine))
    bornes = calculer_bornes(pilote_pour(carte).marque, Mode.OC_UV, pilote_pour(carte).plages(), origine)
    carte.reglage.update(decalage_gpu_mhz=90, decalage_vram_mhz=500)
    neuf = pilote_pour(carte)
    carte.appels_muets = muets
    garde = Garde(neuf, bornes, None, non_relisibles=("plafond_gpu_mhz",))
    for _ in range(12):
        if garde.restaurer("test"):
            break
    assert garde.derniere_restauration_ok and carte.reglage == carte.origine
