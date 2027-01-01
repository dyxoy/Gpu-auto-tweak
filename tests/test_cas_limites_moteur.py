"""Le moteur, juste sur ses limites : une seconde de plus, un degré de plus, un essai de trop.

Beaucoup de ces tests viennent d'erreurs volontaires dans le code (« et si ce signe était inversé ? ») qu'aucun autre test
ne voyait. L'outil et les capteurs suivent ici un scénario écrit à la main, seconde par seconde.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from gpu_tuner import config
from gpu_tuner.analyse.criteres import ResultatCharge
from gpu_tuner.config import Options
from gpu_tuner.horloge import HorlogeVirtuelle
from gpu_tuner.journal import Journal, lire_journal
from gpu_tuner.materiel.base import CapteursMuets
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, Reglage, TypeCharge, Verdict
from gpu_tuner.moteur import (
    ArretRecherche,
    ArretSecurite,
    CapteursPerdus,
    PauseDemandee,
    Reference,
    ResultatEssai,
    Session,
    conseil_restauration,
)
from gpu_tuner.outils.base import Banc, DescriptionOutil, Fin, OutilDeTest, Tic
from gpu_tuner.outils.simules import banc_simule
from gpu_tuner.securite.garde import RefusReglage
from gpu_tuner.simulation import PAS_SIMULATION_S, rechercher_en_simulation
from gpu_tuner.strategies.base import ETAPE_MEMOIRE
from gpu_tuner.systeme.base import EtatPoste
from gpu_tuner.systeme.simule import SystemeSimule

T = TypeCharge
INF = float("inf")
FENETRE_NOIRE = 0xC000013A  # code donné par Windows à un programme dont on ferme la fenêtre noire
STABLE, INSTABLE, RIEN_PROUVE = Verdict.STABLE, Verdict.INSTABLE, Verdict.NON_CONCLUANT


def mesure(t=0.0, **kw):
    normal = dict(temp_gpu=60.0, puissance_w=150.0, freq_gpu=2000.0, freq_vram=1000.0, tension_mv=900.0)
    return Echantillon(t, **{**normal, **kw})


class Script(OutilDeTest):
    """Un outil qui joue `suite` (une entrée par charge lancée) : nombre de secondes ou liste de (durée du tic, avancée),
    puis la fin (None : il s'arrête sans rien dire). Au-delà de la suite : 5 s sans histoire, score 100."""
    description = DescriptionOutil("script", "Outil de test", tuple(T))

    def __init__(self, carte):
        self.carte, self.suite, self.lances, self.ferme = carte, [], [], 0

    def disponible(self):
        return True, ""

    def executer(self, charge, duree_s, contexte):
        self.lances.append((charge, duree_s))
        tics, fin = self.suite.pop(0) if self.suite else (5, Fin(score=100.0))
        if isinstance(tics, int):
            tics = [(1.0, (i + 1) / tics) for i in range(tics)]
        try:
            for dt, avancee in tics:
                self.carte.t += dt
                yield Tic(dt, avancee)
            if fin is not None:
                yield fin
        finally:
            self.ferme += 1


@pytest.fixture
def scene(tmp_path):
    """Session prête à lancer des essais (origine 200 W, référence 100 points), avec l'outil et les capteurs du test."""
    def creer(mode=Mode.OC, marque="nvidia", demarrer=True, reference=True, **kw):
        carte = creer_carte(marque, 3, facteur_unite_vram=1.0, proba_redemarrage=0.0)
        outil, systeme = Script(carte), SystemeSimule(carte)
        s = Session(pilote_pour(carte), Banc([outil]), systeme, Journal(tmp_path / "essais.jsonl"),
                    Options(mode=mode, duree=Duree.RAPIDE, **kw), dossier=tmp_path, pas_echantillon_s=1.0)
        cle, depart = ("decalage_gpu_mhz", 0) if marque == "nvidia" else ("freq_max_gpu", carte.origine["freq_max_gpu"])
        s.pilote.capteurs = lambda t: mesure(t, freq_gpu=2000.0 + carte.reglage[cle] - depart)
        if demarrer:
            s.demarrer()
        if reference:
            s.reference = Reference([100.0] * 3, 100.0, 0.01, 200.0, 2000.0, 2000.0, 1000.0, 60.0, None, None, 900.0)
        return SimpleNamespace(s=s, carte=carte, outil=outil, systeme=systeme, dossier=tmp_path)
    return creer


def lignes(dossier, *types):
    return [e for e in lire_journal(dossier / "essais.jsonl").entrees if not types or e["type"] in types]


# ---------------------------------------------------------------- une charge : températures, silences, blocages
@pytest.mark.parametrize("cle,limite", [("temp_gpu", 90.0), ("temp_point_chaud", 100.0), ("temp_memoire", 100.0)])
@pytest.mark.parametrize("ecart,secondes,trop", [(0.0, 10, False), (0.1, 2, False), (0.1, 3, True)])
def test_trop_chaud_pendant_trois_secondes(scene, cle, limite, ecart, secondes, trop):
    x = scene()
    x.outil.suite = [(20, Fin())]
    x.s.pilote.capteurs = lambda t: mesure(t, **{cle: limite + ecart if t <= secondes else 60.0})
    r = x.s.executer_charge(T.LOURDE, 20)
    assert bool(r.surchauffe) == trop and len(r.echantillons) == (3 if trop else 20)
    assert not r.sans_fin and not r.bloque and x.outil.ferme == 1
    if trop:
        assert f"{limite:.0f} °C" in r.surchauffe.replace("\u00a0", " ")


def test_trop_chaud_par_a_coups_n_arrete_pas(scene):
    x = scene()
    x.outil.suite = [(30, Fin())]
    x.s.pilote.capteurs = lambda t: mesure(t, temp_gpu=60.0 if t % 3 == 0 else 97.0)  # deux secondes sur trois
    assert x.s.executer_charge(T.LOURDE, 30).surchauffe is None


@pytest.mark.parametrize("muet", ["capteurs muets", None, 4.9])
@pytest.mark.parametrize("secondes", [4, 5])
def test_capteurs_muets_cinq_secondes(scene, muet, secondes):
    x = scene()
    x.outil.suite = [(20, Fin())]

    def capteurs(t):
        if 5 < t <= 5 + secondes or 12 < t <= 16:  # deux silences séparés ne s'additionnent pas
            if isinstance(muet, str):
                raise CapteursMuets(muet)
            return mesure(t, temp_gpu=muet)
        return mesure(t, temp_gpu=5.0)

    x.s.pilote.capteurs = capteurs
    if secondes == 5:
        with pytest.raises(CapteursPerdus, match="ne répondent plus"):
            x.s.executer_charge(T.LOURDE, 20)
    else:
        r = x.s.executer_charge(T.LOURDE, 20)
        assert r.lectures_muettes == 8 and len(r.echantillons) == 12
    assert x.outil.ferme == 1


@pytest.mark.parametrize("retard,perdu", [(4.9, False), (5.0, True)])
def test_releves_trop_rares(scene, retard, perdu):
    """Un à-coup du PC est toléré ; cinq secondes sans relevé, non : la carte a pu chauffer sans surveillance."""
    x = scene()
    x.outil.suite = [([(1.0, 0.1), (retard, 0.5), (1.0, 0.6), (retard / 2, 0.9)], Fin())]
    if perdu:
        with pytest.raises(CapteursPerdus, match="pendant 5 s"):
            x.s.executer_charge(T.LOURDE, 20)
    else:
        assert x.s.executer_charge(T.LOURDE, 20).termine


@pytest.mark.parametrize("fige,bloque", [(59, False), (60, True)])
def test_outil_qui_n_avance_plus(scene, fige, bloque):
    x = scene()
    tics = [(1.0, 0.1)] * (fige + 1) + [(1.0, 0.2)] * 50
    x.outil.suite = [(tics, Fin())]
    r = x.s.executer_charge(T.LOURDE, 600)
    assert r.bloque == bloque and r.termine != bloque and not r.sans_fin and x.outil.ferme == 1


@pytest.mark.parametrize("duree,maxi", [(20, 150), (60, 150), (200, 360)])
def test_outil_qui_ne_finit_pas(scene, duree, maxi):
    """Il avance encore, mais dure plus d'une fois et demie le temps prévu (60 s au moins), et une minute de plus."""
    x = scene()
    for secondes, bloque in ((maxi, False), (maxi + 1, True)):
        x.outil.suite = [(secondes, Fin())]
        assert x.s.executer_charge(T.LOURDE, duree).bloque == bloque


@pytest.mark.parametrize("fin,termine,sans_fin", [
    (Fin(), True, False), (Fin(plantage=True), False, False), (Fin(code_sortie=1), False, False),
    (Fin(code_sortie=2, plantage=True), False, False), (None, False, True)])
def test_fin_d_un_outil(scene, fin, termine, sans_fin):
    x = scene()
    x.outil.suite = [(3, fin)]
    r = x.s.executer_charge(T.VRAM, 3)
    assert (r.termine, r.sans_fin) == (termine, sans_fin)
    if fin:
        assert (r.plantage, r.code_sortie) == (fin.plantage, fin.code_sortie)
    x.outil.suite = [(3, Fin(artefacts=4, erreurs_memoire=7, score=12.0))]
    r = x.s.executer_charge(T.VRAM, 3)
    assert (r.artefacts, r.erreurs_memoire, r.score) == (4, 7, 12.0)


def test_charge_sans_outil(scene):
    x = scene()
    x.s.banc = banc_simule(x.carte, absents=("memoire",))
    assert x.s.executer_charge(T.VRAM, 10) is None


# ---------------------------------------------------------------- portable débranché
def test_portable_debranche_pendant_une_charge(scene):
    x = scene()
    x.systeme.debranche = (x.carte.t + 3, INF)
    with pytest.raises(PauseDemandee, match="n'est plus branché.*(?s:.)*refait à la reprise"):
        x.s.executer_charge(T.LOURDE, 20)
    assert x.outil.ferme == 1


def test_portable_debranche_avant_un_essai(scene):
    x = scene()
    x.systeme.debranche = (0.0, INF)
    for lancer in (lambda: x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75)), lambda: x.s.calibrer_vram("decalage_vram_mhz"),
                   lambda: (setattr(x.s, "reference", None), x.s.mesurer_reference())):
        with pytest.raises(PauseDemandee, match="branché"):
            lancer()
    assert not x.outil.lances and not lignes(x.dossier, "essai_prevu", "verdict")


@pytest.mark.parametrize("quand", ["reference", "calibration_vram", "essai"])
def test_portable_debranche_pendant_la_recherche(tmp_path, quand):
    """Sur batterie, la carte est bridée : le réglage en cours était accusé. Maintenant : pause, puis il est refait."""
    sans_hasard = dict(proba_redemarrage=0.0, bruit=0.0, zone_tardive=0.0)  # ils dépendent de l'heure, que la pause change
    carte, vus = creer_carte("nvidia", 5, **sans_hasard), []
    attendu, _ = rechercher_en_simulation(creer_carte("nvidia", 5, **sans_hasard), tmp_path / "sans",
                                          Options(mode=Mode.OC, duree=Duree.RAPIDE))

    def observateur(evt, d):
        phase = d.get("phase") if evt == "essai" else "reference" if evt == "etape" and "référence" in str(d) else None
        if not vus and phase and (phase == quand or quand == "essai" and phase == "gros"):
            vus.append(d)
            systeme[0].debranche = (carte.t + 20, carte.t + 10_000)

    systeme = []
    options = Options(mode=Mode.OC, duree=Duree.RAPIDE)
    res, s = rechercher_en_simulation(carte, tmp_path / "avec", options, observateur=observateur,
                                      configurer_systeme=lambda x: systeme.append(x))
    assert res.statut == "pause" and "n'est plus branché" in res.motif and not res.demande
    assert carte.reglage == carte.origine and res.origine_remise
    coupe = s.historique[-1] if s.historique else None
    if quand != "reference":
        assert coupe.verdict == RIEN_PROUVE and coupe.environnement

    # Toujours sur batterie : la reprise est refusée, rien n'est perdu. Rebranché : l'essai est refait.
    def debranche(x):
        x.debranche = (0.0, INF)

    refus, _ = rechercher_en_simulation(carte, tmp_path / "avec", options, reprise=True, configurer_systeme=debranche)
    assert refus.statut == "arret" and "batterie" in refus.motif
    res, s = rechercher_en_simulation(carte, tmp_path / "avec", options, reprise=True)
    assert res.statut == attendu.statut == "valide" and res.final == attendu.final
    if coupe:
        assert [e.verdict for e in s.historique if e.reglage == coupe.reglage and e.phase == coupe.phase][1:] == [STABLE]


# ---------------------------------------------------------------- attendre, insister
def test_patienter_garde_le_signal_de_vie(scene):
    x, battements = scene(), []
    x.s.horloge = HorlogeVirtuelle()

    def battement():
        battements.append(x.s.horloge.maintenant())
        raise ArretSecurite("alerte") if len(battements) % 2 else OSError("disque plein")

    x.s.battement = battement
    x.s._patienter(1.2)
    assert battements == pytest.approx([0.5, 1.0, 1.2])
    x.s._patienter(0)
    assert len(battements) == 3


@pytest.mark.parametrize("echecs", [0, 9, 10])
def test_lecture_refaite_dix_fois(scene, echecs):
    """Un pilote qui redémarre ne répond plus pendant quelques secondes : dix essais, une seconde entre chacun."""
    x, essais = scene(), []
    x.s.horloge = HorlogeVirtuelle()

    def lire():
        essais.append(1)
        if len(essais) <= echecs:
            raise RuntimeError(f"panne {len(essais)}")
        return "lu"

    if echecs < 10:
        assert x.s._insister(lire, "essai") == "lu"
    else:
        with pytest.raises(CapteursPerdus, match="essai : panne 10"):
            x.s._insister(lire, "essai")
    assert x.s.horloge.maintenant() == echecs


@pytest.mark.parametrize("temp,repond", [(None, False), (4.9, False), (5.0, True)])
def test_carte_repond(scene, temp, repond):
    x = scene()
    x.s.pilote.capteurs = lambda t: mesure(t, temp_gpu=temp)
    assert x.s._carte_repond() is repond


def test_origine_remise_apres_plusieurs_tentatives(scene):
    x, motifs = scene(), []
    x.s.horloge = HorlogeVirtuelle()
    x.s.garde = SimpleNamespace(restaurer=lambda motif: motifs.append(motif) or len(motifs) == reussit)
    reussit = 40
    assert x.s._restaurer("fin") is True and x.s.horloge.maintenant() == 117.0  # 3 s entre deux tentatives
    assert motifs == ["fin"] + ["fin (nouvelle tentative)"] * 39
    motifs.clear()
    reussit = 41
    assert x.s._restaurer("fin") is False and len(motifs) == 40
    motifs.clear()
    with pytest.raises(ArretSecurite, match="ÉCHEC") as e:
        x.s._restaurer_ou_arreter("fin")
    assert e.value.reprenable  # l'avancée reste bonne
    motifs.clear()
    assert x.s._restaurer("fin") is False and len(motifs) == 5  # dernier passage, juste après : plus court


# ---------------------------------------------------------------- vérifications avant de commencer
@pytest.mark.parametrize("poste,texte", [
    ({"administrateur": False}, "administrateur"), ({"portable": True, "sur_secteur": False}, "batterie"),
    ({"bureau_a_distance": True}, "bureau à distance"), ({"logiciels_en_conflit": ("A", "B")}, "A, B"),
    ({"portable": True}, ""), ({"sur_secteur": False}, "")])
def test_ce_qui_empeche_de_commencer(scene, poste, texte):
    x = scene(demarrer=False)
    x.systeme.poste = EtatPoste(**poste)
    d = x.s.verifier()
    assert d.possible == (not texte) and all(texte in b for b in d.bloquants)
    if texte:
        with pytest.raises(ArretRecherche, match=texte):
            x.s.demarrer()
        assert not x.systeme.veille_bloquee and not lignes(x.dossier)


def test_avertissements_sans_bloquer(scene):
    x = scene(demarrer=False)
    x.systeme.poste = EtatPoste(redemarrage_en_attente=True, acces_a_distance=("Truc",))
    x.s.banc = banc_simule(x.carte, absents=("jeu",))
    x.s.demarrer()
    texte = "\n".join(x.s.avertissements)
    assert "redémarrage de Windows est en attente" in texte and "Truc" in texte and "charge de jeu" in texte
    assert all(e in x.s.avertissements for e in x.s.capacites.explications())


@pytest.mark.parametrize("absents,bloque", [(("score_rendu",), False), (("score_rendu", "jeu"), True), (("jeu",), False),
                                            (("stress",), True), (("memoire",), False)])
def test_outils_indispensables(scene, absents, bloque):
    x = scene(demarrer=False)
    x.s.banc = banc_simule(x.carte, absents=absents)
    d = x.s.verifier()
    assert d.possible != bloque and len(d.outils_manquants) == len(absents)


@pytest.mark.parametrize("marque,parametre", [("nvidia", "plafond_gpu_mhz"), ("amd", "tension_gpu")])
@pytest.mark.parametrize("mode", list(Mode))
def test_undervolting_impossible_sur_cette_carte(scene, marque, parametre, mode):
    x = scene(mode, marque, demarrer=False)
    capacites = x.s.pilote.capacites()
    x.s.pilote.capacites = lambda: SimpleNamespace(
        disponible=lambda p: p != parametre and capacites.disponible(p), explications=lambda: [])
    d = x.s.verifier()
    assert d.possible == (mode == Mode.OC) and (d.possible or "2 et 3" in d.bloquants[0])


# ---------------------------------------------------------------- début et fin
def test_veille_bloquee_pendant_la_recherche_seulement(tmp_path):
    carte, vus, fins = creer_carte("nvidia", 3), [], []
    systeme = []

    def observateur(evt, d):
        (fins if evt == "fin" else vus).append(systeme[0].veille_bloquee)

    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.UV, duree=Duree.RAPIDE), observateur=observateur,
                                      configurer_systeme=lambda x: systeme.append(x))
    assert res.statut == "valide" and all(vus) and fins == [False]
    (ligne,) = lignes(tmp_path, "resultat")
    assert ligne["statut"] == "valide" and ligne["final"] == res.final.en_dict() and res.charge_de_jeu
    assert res.duree_s == pytest.approx(carte.t)


def test_origine_notee_avant_toute_ecriture(scene):
    x = scene(demarrer=False)
    ecrire = x.s.pilote.ecrire_reglage
    vus = []

    def espion(*a, **kw):
        vus.append((x.dossier / "origine.json").exists() or (x.dossier / "origines.json").exists())
        return ecrire(*a, **kw)

    x.s.pilote.ecrire_reglage = espion
    x.s.demarrer()
    x.s.essai(x.s.origine.avec(decalage_gpu_mhz=15))
    assert vus and all(vus), list(x.dossier.iterdir())


@pytest.mark.parametrize("remettre", [False, True])
def test_carte_deja_reglee_avant_la_recherche(scene, remettre):
    """Réglage d'usine changé avant la recherche : sauvegardé, dit, et remis à l'usine seulement si on le demande."""
    x = scene(demarrer=False)
    x.carte.reglage["limite_puissance_w"] -= 10
    usine, avant = dict(x.carte.origine), dict(x.carte.reglage)
    x.s.proposer_usine = lambda a, u: (a.en_dict(), u.en_dict()) == (avant, usine) and remettre
    x.s.demarrer()
    (ligne,) = lignes(x.dossier, "sauvegarde")
    assert ligne["actuel"] == avant and ligne["usine"] == usine and ligne["ecarts"] == ["limite_puissance_w"]
    (fichier,) = (x.dossier / "sauvegardes").iterdir()
    assert str(fichier) == ligne["fichier"]
    assert json.loads(fichier.read_text(encoding="utf-8"))["usine"] == usine
    attendu = usine if remettre else avant
    assert x.s.origine.en_dict() == attendu == x.carte.reglage
    assert ("remis à l'usine à votre demande" if remettre else "seront remis") in "\n".join(x.s.avertissements)


def test_carte_a_ses_reglages_d_usine(scene):
    x = scene()
    (ligne,) = lignes(x.dossier, "sauvegarde")
    assert ligne["ecarts"] == [] and not [a for a in x.s.avertissements if "usine" in a]


def test_conseil_selon_la_marque():
    assert "NVIDIA" in conseil_restauration(Marque.NVIDIA) and "redémarrage" in conseil_restauration(Marque.NVIDIA)
    assert "AMD" in conseil_restauration(Marque.AMD) and "le redémarrage seul ne suffit pas" in conseil_restauration(Marque.AMD)


# ---------------------------------------------------------------- mesure de référence
def scores(*valeurs):
    return [(5, Fin(score=v)) for v in valeurs]


CHAUFFE = (5, Fin())


@pytest.mark.parametrize("valeurs,passages", [((100, 100, 100), 3), ((100, 101, 102), 3), ((100, 102, 104), 5)])
def test_scores_disperses_deux_passages_de_plus(scene, valeurs, passages):
    x = scene(reference=False)
    x.outil.suite = [CHAUFFE, *scores(*valeurs)]
    ref = x.s.mesurer_reference()
    assert len(ref.scores) == passages and ref.scores[:3] == list(valeurs)
    assert [c for c, _ in x.outil.lances] == [T.LOURDE] + [T.SCORE] * passages + [T.LEGERE]
    assert x.s.mesurer_reference() is ref  # une seule fois


@pytest.mark.parametrize("genees", [1, 2, 3])
def test_reference_genee_puis_refaite(scene, genees):
    x = scene(reference=False)
    # Chaque mesure fait cinq charges : une activité au clavier pendant la première suffit à la refaire.
    vu = [n < genees * 5 and n % 5 == 0 for n in range(15)]
    x.systeme.activite_utilisateur_depuis = lambda t: vu.pop(0) if vu else False
    if genees == 3:
        with pytest.raises(PauseDemandee, match="3 fois de suite.*clavier"):
            x.s.mesurer_reference()
    else:
        assert x.s.mesurer_reference().scores == [100.0] * 3
    assert len(x.outil.lances) == 5 * min(3, genees + 1)


@pytest.mark.parametrize("fois", [1, 2, 3])
def test_reference_fenetre_fermee(scene, fois):
    """Fermer la fenêtre du test pendant cette mesure faisait dire « la carte n'est pas stable à ses réglages d'origine »."""
    x = scene(reference=False)
    x.outil.suite = [(5, Fin(code_sortie=FENETRE_NOIRE)), *[(5, Fin(score=100.0))] * 4] * fois
    if fois == 3:
        with pytest.raises(PauseDemandee, match="3 fois de suite.*fenêtre du test a été fermée"):
            x.s.mesurer_reference()
    else:
        assert x.s.mesurer_reference().scores == [100.0] * 3


@pytest.mark.parametrize("silences,repond", [(1, True), (2, True), (3, True), (1, False)])
def test_reference_carte_muette(scene, silences, repond):
    """Un à-coup aux réglages d'origine n'est pas un plantage : la mesure est refaite, deux fois au plus."""
    x = scene(reference=False)
    x.s._carte_repond = lambda: repond
    debuts = []

    def capteurs(t):
        if t == 1.0 and x.outil.lances[-1][0] == T.LOURDE:
            debuts.append(1)
        if len(debuts) <= silences and x.outil.lances[-1][0] == T.LOURDE:
            raise CapteursMuets("muet")
        return mesure(t)

    x.s.pilote.capteurs = capteurs
    if silences < 3 and repond:
        assert x.s.mesurer_reference().score == 100.0
        assert len(debuts) == silences + 1
    else:
        with pytest.raises(CapteursPerdus):
            x.s.mesurer_reference()
        assert len(debuts) == (3 if repond else 1)


def test_reference_instable_ou_sans_score(scene):
    x = scene(reference=False)
    x.outil.suite = [(5, Fin(plantage=True))]
    with pytest.raises(ArretSecurite, match="pas stable à ses réglages d'origine"):
        x.s.mesurer_reference()
    x = scene(reference=False)
    x.s.banc.outils[0].description = DescriptionOutil("script", "Outil de test", (T.LOURDE, T.LEGERE, T.JEU))
    with pytest.raises(ArretRecherche, match="Aucun score"):
        x.s.mesurer_reference()


@pytest.mark.parametrize("bridees,libre", [(1, True), (2, False)])  # sur 5 mesures : 20 %, 40 %
def test_ce_que_note_la_reference(scene, bridees, libre):
    """Médianes du test de score et de la charge légère, chaleur maximale de toutes les charges ; la fréquence haute ne
    compte que si la charge est presque pas bridée (25 % au plus)."""
    x = scene(reference=False)
    freq = {T.LOURDE: 1700.0, T.SCORE: 1900.0, T.LEGERE: 2100.0}

    def capteurs(t):
        c = x.outil.lances[-1][0]
        return mesure(t, freq_gpu=1500.0 if t <= bridees else freq[c], bride_puissance=t <= bridees, puissance_w=100.0 + t,
                      temp_gpu=70.0 if c == T.LOURDE else 60.0, temp_memoire=80.0, temp_point_chaud=75.0,
                      freq_vram=1234.0 if c == T.LEGERE else 99.0, tension_mv=950.0 if c == T.SCORE else 1.0)

    x.s.pilote.capteurs = capteurs
    ref = x.s.mesurer_reference()
    assert (ref.score, ref.t, ref.puissance_w) == (100.0, 0.01, 103.0)
    assert (ref.temp_max_gpu, ref.temp_max_memoire, ref.temp_max_point_chaud) == (70.0, 80.0, 75.0)
    assert (ref.freq_vram_legere, ref.tension_mv) == (1234.0, 950.0)
    assert ref.f_hautes == ({"score": 1900.0, "legere": 2100.0} if libre else {})
    assert (ref.f_score, ref.f_legere, ref.f_haute) == (1900.0, 2100.0, 2100.0)
    (ligne,) = lignes(x.dossier, "reference")
    assert Reference.depuis_journal(ligne["reference"]) == ref


def test_reference_carte_qui_finit_de_chauffer(scene):
    """Premier passage plus froid : il sert de fin de préchauffage, pour la référence comme pour les essais."""
    x = scene(reference=False)
    x.outil.suite = [CHAUFFE, *scores(99, 100, 101, 102)]
    x.s.pilote.capteurs = lambda t: mesure(t, temp_gpu={2: 60.0}.get(len(x.outil.lances), 64.0))
    assert x.s.mesurer_reference().scores == [100.0, 101.0, 102.0]  # 3 passages comptés : un de plus


@pytest.mark.parametrize("champ", ["score", "t", "f_score", "f_legere"])
def test_reference_abimee_mesuree_de_nouveau(champ):
    bonne = {"scores": [100.0], "score": 100.0, "t": 0.01, "puissance_w": None, "f_score": 1.0, "f_legere": 1.0,
             "freq_vram_legere": None, "temp_max_gpu": None, "temp_max_memoire": None, "temp_max_point_chaud": None,
             "tension_mv": None}
    assert Reference.depuis_journal(bonne) is not None
    assert Reference.depuis_journal({**bonne, champ: None}) is None
    assert Reference.depuis_journal({k: v for k, v in bonne.items() if k != champ}) is None
    assert Reference.depuis_journal({**bonne, "scores": []}) is None
    assert Reference.depuis_journal({**bonne, "f_hautes": {"charge inconnue": 1.0}}) is None


# ---------------------------------------------------------------- carte déjà trop chaude à l'origine
@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("temp", [None, 88.0, 88.1])
def test_carte_deja_trop_chaude(scene, mode, temp):
    x = scene(mode)
    x.s.reference.temp_max_gpu = temp
    if temp == 88.1 and mode != Mode.UV:
        with pytest.raises(ArretSecurite, match="Seul le mode 3"):
            x.s.preparer_seuils()
    else:
        x.s.preparer_seuils()


@pytest.mark.parametrize("origine,fabricant,seuil", [(None, None, 100.0), (90.0, None, 100.0), (98.0, None, 103.0),
                                                     (98.0, 105, 100.0), (None, 95, 90.0)])
def test_limite_de_la_memoire_adaptee_a_la_carte(scene, origine, fabricant, seuil):
    x = scene()
    x.s.reference.temp_max_memoire, x.s.capacites.limite_temp_memoire = origine, fabricant
    x.s.preparer_seuils()
    assert x.s.seuil_memoire == seuil


@pytest.mark.parametrize("temp,refusee", [(82.0, False), (88.0, False), (89.0, True)])
def test_recherche_refusee_sur_une_carte_trop_chaude(tmp_path, temp, refusee):
    """Carte à moins de 2 °C du seuil sans aucun réglage : rien n'est essayé, et le mode 3 est conseillé. 82 °C : la RTX
    5070 de l'utilisateur (29/12/2026), dont la recherche s'arrêtait avec l'ancien seuil de 83 °C."""
    def chaude(s):
        vraie = s.mesurer_reference

        def mesurer():
            ref = vraie()
            ref.temp_max_gpu = temp
            return ref
        s.mesurer_reference = mesurer

    res, _ = rechercher_en_simulation(creer_carte("nvidia", 3), tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE),
                                      sur_session=chaude)
    assert (res.statut == "arret" and "Seul le mode 3" in res.motif) == refusee == (not res.historique), res.motif
    assert bool(lignes(tmp_path, "essai_prevu")) != refusee


# ---------------------------------------------------------------- un essai
def test_origine_remise_avant_le_verdict(scene):
    """Dans le journal : essai prévu, écriture, origine remise, verdict. Un PC qui s'éteint juste après un verdict ne
    laisse donc jamais de réglage d'essai."""
    x = scene()
    r = x.s.origine.avec(decalage_gpu_mhz=75)
    assert x.s.essai(r).verdict == STABLE
    x.outil.suite = [(5, Fin(plantage=True))]
    assert x.s.essai(r.avec(decalage_gpu_mhz=90)).verdict == INSTABLE
    x.s.pause_demandee = False
    capteurs = x.s.pilote.capteurs

    def pause(t):
        x.s.pause_demandee = x.carte.reglage["decalage_gpu_mhz"] == 105
        return capteurs(t)

    x.s.pilote.capteurs = pause
    with pytest.raises(PauseDemandee):
        x.s.essai(r.avec(decalage_gpu_mhz=105))
    x.s.pause_demandee = False

    def muette(t):
        if x.carte.reglage["decalage_gpu_mhz"] == 120:
            raise CapteursMuets("muet")
        return capteurs(t)

    x.s.pilote.capteurs = muette
    assert x.s.essai(r.avec(decalage_gpu_mhz=120)).verdict == INSTABLE  # muette trois fois de suite
    for e in lignes(x.dossier, "verdict"):
        apres = lignes(x.dossier)
        debut = next(i for i, y in enumerate(apres) if y["type"] == "essai_prevu" and y["essai"] == e["essai"])
        types = [y["type"] for y in apres[debut:apres.index(e) + 1]]
        assert types[0] == "essai_prevu" and types[-1] == "verdict" and types[-2] == "restauration", types
    assert [e["verdict"] for e in lignes(x.dossier, "verdict")] == [
        "stable", "instable", "non concluant", "non concluant", "non concluant", "instable"]
    assert all("numero" not in e for e in lignes(x.dossier, "verdict"))


def test_carte_qui_ne_revient_pas(scene):
    """Muette pour de bon après un essai : l'origine est essayée d'abord, puis la recherche s'arrête."""
    x, ordre = scene(), []
    restaurer = x.s.garde.restaurer
    x.s.garde.restaurer = lambda motif: ordre.append("origine") or restaurer(motif)

    def muette(t):
        ordre.append("lecture")
        raise CapteursMuets("muet")

    x.s.pilote.capteurs = muette
    with pytest.raises(CapteursPerdus):
        x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75))
    assert ordre == ["lecture"] * 5 + ["origine"] + ["lecture"] * 10
    assert not lignes(x.dossier, "verdict")  # l'essai reste ouvert : la reprise le comptera instable


@pytest.mark.parametrize("reponses,verdict,phrase", [
    ([True, True, True], INSTABLE, "3 fois de suite"), ([True, True, False], RIEN_PROUVE, ""),
    ([False, True, True], RIEN_PROUVE, "")])
def test_reglages_revenus_tout_seuls_trois_fois(scene, reponses, verdict, phrase):
    """`True` : le réglage est revenu à l'origine sans événement ; `False` : température instable (rien prouvé)."""
    x, faits = scene(), []

    def tentative(reglage, phase, score_minimum):
        faits.append(1)
        return ResultatEssai(len(faits), reglage, RIEN_PROUVE, ["raison"], phase=phase, revenu=reponses[len(faits) - 1]), None

    x.s._tentative = tentative
    r = x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75))
    assert r.verdict == verdict and len(faits) == 3 and phrase in "".join(r.motifs)
    assert [e["verdict"] for e in lignes(x.dossier, "verdict")] == ["non concluant"] * 2 + [verdict.value]


@pytest.mark.parametrize("genes", [1, 2, config.REFAIRE_CHARGE_MAX, config.REFAIRE_CHARGE_MAX + 1])
@pytest.mark.parametrize("rang", [0, 3])
def test_test_derange_refait_seul_puis_pause(scene, genes, rang):
    """Une application ouverte pendant un test : ce test est refait, pas tout l'essai (31/12/2026). Trop de fois : pause."""
    x = scene()
    faits, vrai = [], x.s.executer_charge

    def executer(charge, duree, index_outil=0):
        faits.append(charge)
        return vrai(charge, duree, index_outil=index_outil)

    x.s.executer_charge = executer
    x.systeme.activite_utilisateur_depuis = lambda t: rang < len(faits) <= rang + genes
    r = x.s.origine.avec(decalage_gpu_mhz=75)
    prevus = [c for c, _ in x.s.plan("gros")]
    if genes > config.REFAIRE_CHARGE_MAX:
        with pytest.raises(PauseDemandee, match="dérangés trop de fois.*clavier"):
            x.s.essai(r)
        assert faits == prevus[:rang] + [prevus[rang]] * genes and x.carte.reglage == x.carte.origine
        assert [e["verdict"] for e in lignes(x.dossier, "verdict")] == ["non concluant"]
    else:
        assert x.s.essai(r).verdict == STABLE
        assert faits == prevus[:rang] + [prevus[rang]] * genes + prevus[rang:]
        assert [e["verdict"] for e in lignes(x.dossier, "verdict")] == ["stable"]
    refaits = [e["valeur"] for e in lignes(x.dossier, "info") if e["cle"] == "test_refait"]
    assert refaits == [prevus[rang].value] * min(genes, config.REFAIRE_CHARGE_MAX)


def test_test_derange_puis_plantage_reste_instable(scene):
    """Une autre application n'excuse jamais un plantage : le test n'est pas refait."""
    x = scene()
    x.systeme.activite_utilisateur_depuis = lambda t: True
    x.outil.suite = [(5, Fin(plantage=True))]
    assert x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75)).verdict == INSTABLE
    assert not [e for e in lignes(x.dossier, "info") if e["cle"] == "test_refait"]


@pytest.mark.parametrize("fin,present,fermee", [
    (Fin(code_sortie=FENETRE_NOIRE), False, True), (Fin(code_sortie=FENETRE_NOIRE - 2**32), False, True),
    (Fin(code_sortie=FENETRE_NOIRE + 1), True, False), (None, True, True), (None, False, False),
    (Fin(plantage=True), True, False)])
def test_fenetre_de_test_fermee(scene, fin, present, fermee):
    """La fenêtre d'un test est là, sous les yeux de l'utilisateur : la fermer n'accuse pas le réglage, le test est refait.
    `None` : arrêt sans un mot. Personne devant le PC (`present`) : c'est un plantage silencieux."""
    x = scene()
    x.systeme.entree_clavier_souris_depuis = lambda t: present
    x.outil.suite = [(5, fin)]
    assert x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75)).verdict == (STABLE if fermee else INSTABLE)
    assert len(lignes(x.dossier, "verdict")) == 1
    assert ("test_refait" in [e["cle"] for e in lignes(x.dossier, "info")]) == fermee


def test_quelqu_un_devant_le_pc_n_annule_rien(scene):
    """Le clavier et la souris ne comptent que pour expliquer une fenêtre fermée, jamais pour refaire un essai réussi."""
    x = scene()
    x.systeme.entree_clavier_souris_depuis = lambda t: True
    assert x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75)).verdict == STABLE and len(lignes(x.dossier, "verdict")) == 1


def test_essai_connu_pas_refait(scene):
    x = scene()
    r = x.s.origine.avec(decalage_gpu_mhz=75)
    a = x.s.essai(r, "gros")
    assert x.s.essai(r, "fin") is a and x.s.essai(r, "vram") is a and x.s.essai(r, "vram_courte") is a
    m = x.s.origine.avec(decalage_vram_mhz=100)  # un essai court de la mémoire ne remplace jamais le long
    court = x.s.essai(m, "vram_courte")
    assert x.s.essai(m, "vram") is not court and x.s.essai(m, "vram_courte") is court
    assert x.s.essai(r, "mesure") is not a and x.s.essai(r, "validation") is not x.s.essai(r, "mesure")
    x.s.instables_reprise[r.cle()] = b = ResultatEssai(9, r, INSTABLE)  # le PC a planté avec lui : instable partout
    assert all(x.s.essai(r, p) is b for p in ("gros", "vram", "mesure", "validation"))


def test_mesures_d_un_essai(scene):
    """Watts, fréquence et tension : pendant le test de score ; chaleur maximale : toutes les charges."""
    x = scene()

    def capteurs(t):
        c = x.outil.lances[-1][0]
        return mesure(t, puissance_w=180.0 if c == T.SCORE else 300.0, temp_gpu=75.0 if c == T.LOURDE else 60.0,
                      freq_gpu={T.SCORE: 1900.0, T.LEGERE: 2075.0}.get(c, 1500.0), tension_mv=910.0 if c == T.SCORE else 1.0)

    x.s.pilote.capteurs = capteurs
    r = x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75))
    assert (r.score, r.puissance_w, r.temp_max, r.freq_score, r.freq_legere, r.tension_mv) == (
        100.0, 180.0, 75.0, 1900.0, 2075.0, 910.0)
    assert r.applique == r.reglage and r.phase == "gros" and not (r.thermique or r.environnement or r.revenu or r.memoire)


def test_carte_qui_finit_de_chauffer_pendant_un_essai(scene):
    """Le premier passage du test de score, plus froid de plus de 3 °C, faisait refaire l'essai trois fois pour rien."""
    x = scene()
    x.outil.suite = [CHAUFFE, *scores(130, 100, 101, 102)]
    x.s.pilote.capteurs = lambda t: mesure(t, freq_gpu=2075.0, **(
        dict(temp_gpu=60.0, puissance_w=100.0) if len(x.outil.lances) == 2 else dict(temp_gpu=64.0, puissance_w=200.0)))
    r = x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75))
    assert r.verdict == STABLE and r.score == 101.0 and r.puissance_w == 200.0  # un passage de plus : moyenne de 3
    assert len(lignes(x.dossier, "verdict")) == 1


@pytest.mark.parametrize("coupable,memoire", [((5, Fin(code_sortie=2, erreurs_memoire=3)), True),
                                              ((5, Fin(plantage=True)), False)])
def test_erreurs_du_test_de_memoire_notees(scene, coupable, memoire):
    x = scene()
    x.outil.suite = [coupable]
    r = x.s.essai(x.s.origine.avec(decalage_vram_mhz=500), "vram")
    assert r.verdict == INSTABLE and r.memoire == memoire
    (ligne,) = lignes(x.dossier, "verdict")
    assert ResultatEssai.depuis_journal(ligne).memoire == memoire


def test_verdict_d_une_ancienne_version():
    """Un journal d'avant n'a pas les nouveaux champs : rien n'est supposé."""
    r = ResultatEssai.depuis_journal({"essai": 4, "reglage": {"decalage_gpu_mhz": 75}, "verdict": "instable", "n": 12,
                                      "champ inconnu": 1})
    assert r == ResultatEssai(4, Reglage(decalage_gpu_mhz=75), INSTABLE, [])
    assert not (r.thermique or r.point_non_atteint or r.environnement or r.revenu or r.relecture or r.memoire)


def test_pilote_qui_refuse_et_origine_pas_remise(scene):
    """Écriture refusée, et la garde n'a pas pu relire l'origine : on insiste avant de continuer."""
    x, motifs = scene(), []
    x.s.garde = SimpleNamespace(
        valider=lambda r, n: None, derniere_restauration_ok=False, restaurer=lambda m: motifs.append(m) or True,
        appliquer=lambda r, essai: SimpleNamespace(conforme=False, motif="refusé", applique=None,
                                                          puissance_max=None))
    r = x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75))
    assert motifs == ["refus du pilote"] * 3 and r.verdict == RIEN_PROUVE and r.relecture and r.motifs == ["refusé"]


# ---------------------------------------------------------------- fréquence à atteindre
@pytest.mark.parametrize("d,plafond,legere,score", [(75, 0, 2175.0, 1975.0), (75, 2100, 2100.0, 1975.0),
                                                    (75, 1950, 1950.0, 1950.0), (0, 0, 2100.0, 1900.0)])
def test_frequence_visee_nvidia(scene, d, plafond, legere, score):
    x = scene()
    x.s.reference.f_hautes = {"legere": 2100.0, "score": 1900.0}
    visee = x.s.frequence_visee(x.s.origine.avec(decalage_gpu_mhz=d, plafond_gpu_mhz=plafond))
    assert visee == {T.LEGERE: legere, T.SCORE: score}


@pytest.mark.parametrize("ecart", [0, 60, -40])
def test_frequence_visee_amd(scene, ecart):
    x = scene(marque="amd")
    r = x.s.origine.avec(freq_max_gpu=x.s.origine["freq_max_gpu"] + ecart)
    assert x.s.frequence_visee(r) == ({T.LEGERE: 2000.0 + ecart} if ecart else None)


# ---------------------------------------------------------------- unité de la mémoire
@pytest.mark.parametrize("vue,facteur", [
    (1100.0, 1.0), (1109.0, 1.0), (1090.0, 1.0), (1111.0, None), (1200.0, 2.0), (1219.0, 2.0), (1221.0, None),
    (1050.0, 0.5), (1045.0, 0.5), (1044.0, None), (1000.0, None), (1300.0, None), (None, None)])
def test_unite_de_la_memoire(scene, vue, facteur):
    """+100 demandés : la mémoire monte de 50, 100 ou 200 MHz selon le pilote (10 % près), sinon elle n'est pas réglée."""
    x, essais = scene(), []
    x.s.observateur = lambda evt, d: essais.append(d["numero"]) if evt == "essai" else None
    x.s.pilote.capteurs = lambda t: mesure(t, freq_vram=vue)
    assert x.s.calibrer_vram("decalage_vram_mhz") == facteur == x.s.facteur_vram
    prevu, verdict = lignes(x.dossier, "essai_prevu", "verdict")
    assert prevu["phase"] == verdict["phase"] == "calibration_vram" and prevu["essai"] == verdict["essai"] == 1 == essais[0]
    assert prevu["reglage"]["decalage_vram_mhz"] == 100 and x.carte.reglage == x.carte.origine
    assert lignes(x.dossier, "info")[-1]["valeur"] == facteur
    assert any("VRAM" in a and "désactivé" in a for a in x.s.avertissements) == (facteur is None)
    if facteur:  # déjà mesurée : pas refaite
        assert x.s.calibrer_vram("decalage_vram_mhz") == facteur and len(lignes(x.dossier, "essai_prevu")) == 1


@pytest.mark.parametrize("place,petit", [(300, 100), (60, 60), (1, 1), (0, None)])
def test_unite_de_la_memoire_plage_etroite(scene, place, petit):
    x = scene()
    p = x.s.bornes.plages["decalage_vram_mhz"]
    x.s.bornes.plages["decalage_vram_mhz"] = type(p)(p.min, x.s.origine["decalage_vram_mhz"] + place, p.pas)
    x.s.pilote.capteurs = lambda t: mesure(t, freq_vram=1000.0 + 2 * (petit or 0))
    assert x.s.calibrer_vram("decalage_vram_mhz") == (2.0 if petit else None)
    assert [e["reglage"]["decalage_vram_mhz"] for e in lignes(x.dossier, "essai_prevu")] == ([petit] if petit else [])


def test_unite_de_la_memoire_impossible_a_mesurer(scene):
    x = scene()
    x.s.reference.freq_vram_legere = None
    assert x.s.calibrer_vram("decalage_vram_mhz") is None and not x.outil.lances


def test_unite_de_la_memoire_apres_un_plantage(scene):
    """Le PC a redémarré pendant cette mesure : elle n'est pas retentée, la mémoire reste à l'origine."""
    x = scene()
    r = x.s.origine.avec(decalage_vram_mhz=100)
    x.s.instables_reprise[r.cle()] = ResultatEssai(1, r, INSTABLE)
    assert x.s.calibrer_vram("decalage_vram_mhz") is None and not x.outil.lances
    assert "interrompue" in x.s.avertissements[-1] and lignes(x.dossier, "info")[-1]["valeur"] is None


@pytest.mark.parametrize("panne", ["plantage", "refus", "muette"])
def test_unite_de_la_memoire_qui_echoue(scene, panne):
    x = scene()
    x.s.pilote.capteurs = lambda t: mesure(t, freq_vram=1100.0)
    if panne == "plantage":
        x.outil.suite = [(5, Fin(plantage=True))]
    elif panne == "refus":
        x.s.garde.appliquer = lambda r, essai: SimpleNamespace(conforme=False, motif="refusé", applique=None)
        x.s.garde.derniere_restauration_ok = False
    else:
        def capteurs(t):
            if x.carte.reglage["decalage_vram_mhz"]:
                raise CapteursMuets("muet")
            return mesure(t)
        x.s.pilote.capteurs = capteurs
    remises = len(lignes(x.dossier, "restauration"))
    assert x.s.calibrer_vram("decalage_vram_mhz") is None and x.carte.reglage == x.carte.origine
    verdicts = [e["verdict"] for e in lignes(x.dossier, "verdict")]
    assert verdicts == (["instable"] if panne == "plantage" else ["non concluant"] * 3)
    assert len(lignes(x.dossier, "restauration")) > remises


@pytest.mark.parametrize("genees", [1, 2, 3])
def test_unite_de_la_memoire_genee_par_une_application(scene, genees):
    """Une application ouverte pendant ces 30 secondes faisait perdre tout le gain de la mémoire."""
    x = scene()
    x.s.pilote.capteurs = lambda t: mesure(t, freq_vram=1200.0)
    x.systeme.tests_avec_autre_processus = genees
    if genees == 3:
        with pytest.raises(PauseDemandee, match="dérangés trop de fois.*autre application"):
            x.s.calibrer_vram("decalage_vram_mhz")
        assert not [e for e in lignes(x.dossier, "info") if e["cle"] == "facteur_vram"]  # mesurée à la reprise
    else:
        assert x.s.calibrer_vram("decalage_vram_mhz") == 2.0 and "désactivé" not in "".join(x.s.avertissements)
    verdicts = lignes(x.dossier, "verdict")
    assert [e["environnement"] for e in verdicts] == [True] * genees + [False] * (genees < 3)
    assert [e["essai"] for e in verdicts] == list(range(1, len(verdicts) + 1)) and x.carte.reglage == x.carte.origine


# ---------------------------------------------------------------- fin de recherche : reculs
class Strategie:
    """Stratégie à un seul nombre : elle note ce que le moteur lui demande."""

    undervolt_abandonne, reculs_oublies, cle_memoire = False, 0, "decalage_vram_mhz"

    def __init__(self, puissance=0):
        self.explication, self.reculs, self.puissance = "", [], puissance

    def verifier_final(self, r, mesure):
        assert mesure.phase == "mesure" and mesure.reglage == r and mesure.stable
        return r

    def marges(self, r):
        return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - 15)

    def reculer(self, r, memoire, dernier=False):
        self.reculs.append((r["decalage_gpu_mhz"], memoire, dernier))
        return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - 15)

    def reculer_puissance(self, r):
        self.puissance -= 1
        return r.avec(limite_puissance_w=r["limite_puissance_w"] - 1) if self.puissance >= 0 else None


def fin_de_recherche(x, strat, **echecs):
    """`echecs` : ce qui arrive à chaque (phase, décalage), sinon stable."""
    vus = []

    def essai(r, phase="gros", score_minimum=None):
        d = r["decalage_gpu_mhz"]
        vus.append((phase, d))
        e = echecs.get(phase, {}).get(d)
        return ResultatEssai(len(vus), r, INSTABLE if e else STABLE, phase=phase, thermique=e == "chaud", memoire=e == "vram")

    x.s.essai = essai
    return x.s.valider_final(strat, x.s.origine.avec(decalage_gpu_mhz=150)), vus


def test_mesure_puis_validation_du_reglage_avec_ses_marges(scene):
    x, strat = scene(), Strategie()
    (final, mesure_), vus = fin_de_recherche(x, strat)
    assert final["decalage_gpu_mhz"] == 135 and mesure_.phase == "mesure" and not strat.reculs
    assert vus == [("mesure", 135), ("validation", 135)]


@pytest.mark.parametrize("phase", ["mesure", "validation"])
@pytest.mark.parametrize("echecs,reussit", [((135,), 120), ((135, 120, 105), 90), ((135, 120, 105, 90), 60),
                                            ((135, 120, 105, 90, 60), 15), ((135, 120, 105, 90, 60, 15), None)])
def test_trois_petits_reculs_puis_des_reculs_qui_doublent(scene, phase, echecs, reussit):
    x, strat = scene(), Strategie()
    (final, _), vus = fin_de_recherche(x, strat, **{phase: dict.fromkeys(echecs, "vram" if len(echecs) > 1 else "plante")})
    assert (final and final["decalage_gpu_mhz"]) == reussit
    # Chaque pas demandé : 1, 1, 1, 2, 4… Jamais l'origine (0), même pour finir : 15, le plus doux, est essayé.
    pas = [(135, 0), (120, 0), (105, 1), (90, 1), (75, 1), (60, 1), (45, 1), (30, 1), (15, 1), (15, 1)]
    n = {1: 1, 3: 3, 4: 5, 5: 9, 6: 10}[len(echecs)]
    assert strat.reculs == [(d, len(echecs) > 1, bool(dernier)) for d, dernier in pas[:n]]
    assert bool(strat.explication) == (reussit is None)
    assert {d for p, d in vus if p == phase} == {*echecs, *([reussit] if reussit else [])}


class AvecMemoire(Strategie):
    """Chaque recul : cœur − 15, mémoire − 100 ; mémoire à l'origine au dernier."""

    def reculer(self, r, memoire, dernier=False):
        return r.avec(decalage_gpu_mhz=r["decalage_gpu_mhz"] - 15,
                      decalage_vram_mhz=0 if dernier else r["decalage_vram_mhz"] - 100)


def fin_avec_memoire(x, limite_coeur, limite_memoire, gain_memoire=5.0):
    """Le test long ne tient que sous les deux limites ; la mesure, toujours."""
    vus = []

    def essai(r, phase="gros", score_minimum=None):
        d, m = r["decalage_gpu_mhz"], r["decalage_vram_mhz"]
        vus.append((phase, d, m))
        tient = phase == "mesure" or d <= limite_coeur and m <= limite_memoire
        return ResultatEssai(len(vus), r, STABLE if tient else INSTABLE, phase=phase, score=100.0 + gain_memoire * bool(m))

    x.s.essai = essai
    final, _ = x.s.valider_final(AvecMemoire(), x.s.origine.avec(decalage_gpu_mhz=150, decalage_vram_mhz=1000))
    return (final["decalage_gpu_mhz"], final["decalage_vram_mhz"]), [v[1:] for v in vus if v[0] == "validation"]


def test_memoire_innocente_rendue(scene):
    """RTX 5070 (31/12/2026) : mémoire stable jusqu'au bout, perdue au 3e échec alors que le cœur était seul en cause."""
    debut = [(135, 1000), (120, 900), (105, 800)]
    # Le cœur échoue aussi sans elle : elle revient avec lui (4e échec : deux pas).
    assert fin_avec_memoire(scene(), 75, 5000) == ((60, 700), [*debut, (90, 0), (60, 700)])
    # Il réussit sans elle : elle est essayée une fois avec lui.
    assert fin_avec_memoire(scene(), 90, 5000) == ((90, 700), [*debut, (90, 0), (90, 700)])
    # C'était bien elle : le réglage déjà validé sans elle reste.
    assert fin_avec_memoire(scene(), 200, 500) == ((90, 0), [*debut, (90, 0), (90, 700)])
    # Elle ne fait rien gagner : pas une demi-heure de test pour rien.
    assert fin_avec_memoire(scene(), 200, 500, gain_memoire=0.0) == ((90, 0), [*debut, (90, 0)])


def test_trop_chaud_baisse_trois_fois_la_puissance_puis_recule(scene):
    x, strat = scene(), Strategie(puissance=5)
    (final, _), vus = fin_de_recherche(x, strat, validation={135: "chaud"})
    assert final["decalage_gpu_mhz"] == 120 and final["limite_puissance_w"] == x.s.origine["limite_puissance_w"] - 3
    assert [v for v in vus if v[0] == "validation"] == [("validation", 135)] * 4 + [("validation", 120)]
    x, strat = scene(), Strategie(puissance=0)  # déjà à l'origine : rien à baisser de ce côté
    (final, _), _ = fin_de_recherche(x, strat, validation={135: "chaud"})
    assert final["decalage_gpu_mhz"] == 120 and final["limite_puissance_w"] == x.s.origine["limite_puissance_w"]


def test_plus_rien_a_essayer(scene):
    x = scene()
    for marges, corrige in (({}, {}), ({"marges": lambda r: x.s.origine}, {}), ({"marges": lambda r: None}, {}),
                            ({}, {"verifier_final": lambda r, m: None}), ({}, {"reculer": lambda r, *a, **k: None})):
        strat = Strategie()
        for nom, f in {**marges, **corrige}.items():
            setattr(strat, nom, f)
        (final, m), vus = fin_de_recherche(x, strat, validation={135: "plante"} if "reculer" in corrige else {})
        assert (final is None) == bool(marges or corrige) == (m is None)
        assert bool(strat.explication) == ("reculer" in corrige) and (vus or marges)


def test_correction_mesuree_avant_la_validation(scene):
    """Un réglage qui manque le but du mode est corrigé par des mesures de quelques minutes : une seule validation."""
    x, strat = scene(), Strategie()
    strat.verifier_final = lambda r, m: r if r["decalage_gpu_mhz"] <= 60 else r.avec(
        decalage_gpu_mhz=r["decalage_gpu_mhz"] - 15)
    (final, m), vus = fin_de_recherche(x, strat)
    assert final["decalage_gpu_mhz"] == 60 == m.reglage["decalage_gpu_mhz"]
    assert vus == [("mesure", d) for d in range(135, 45, -15)] + [("validation", 60)]


# ---------------------------------------------------------------- reprise
def test_reprise_remet_l_origine_avant_tout(tmp_path):
    """Radeon : le réglage d'essai survit au redémarrage. La reprise remet l'origine du journal avant la première charge."""
    carte = creer_carte("amd", 3, proba_redemarrage=0.0)
    s = Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                Options(mode=Mode.OC, duree=Duree.RAPIDE), dossier=tmp_path, pas_echantillon_s=PAS_SIMULATION_S)
    s.demarrer()
    r = s.origine.avec(freq_max_gpu=s.origine["freq_max_gpu"] + 50)
    s.journal.ecrire("essai_prevu", essai=1, reglage=r.en_dict(), phase="gros")
    carte.reglage.update(r.en_dict())  # le PC redémarre ici

    vus = []
    s2 = Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                 Options(mode=Mode.OC, duree=Duree.RAPIDE), dossier=tmp_path, pas_echantillon_s=PAS_SIMULATION_S,
                 confirmer_reprise=lambda: True)
    s2.demarrer()
    assert carte.reglage == carte.origine == s2.origine.en_dict()
    types = [e["type"] for e in lignes(tmp_path)]
    assert types.index("recuperation") < len(types) - 1 - types[::-1].index("restauration")
    assert s2.essai(r).verdict == INSTABLE and s2._numero == 1 and not vus
    assert [e.verdict for e in s2.historique] == [INSTABLE] and s2._essais_repris == 1


@pytest.mark.parametrize("meme", [True, False])
def test_recherche_coupee_d_une_autre_carte(tmp_path, meme):
    """Interrompue sur une autre carte (ou un autre pilote) : dite, et jamais reprise."""
    carte = creer_carte("nvidia", 3)

    def session(c, **kw):
        return Session(pilote_pour(c), banc_simule(c), SystemeSimule(c), Journal(tmp_path / "essais.jsonl"),
                       Options(mode=Mode.UV, duree=Duree.RAPIDE), dossier=tmp_path, pas_echantillon_s=PAS_SIMULATION_S, **kw)

    session(carte).demarrer()  # jamais finie : coupée net
    demandes = []
    s = session(carte if meme else creer_carte("nvidia", 9), confirmer_reprise=lambda: demandes.append(1) or True)
    s.demarrer()
    assert bool(demandes) == meme
    assert any("autre carte" in a for a in s.avertissements) != meme
    assert lignes(tmp_path, "debut_session")[-1]["reprise"] == meme


def journal_de(tmp_path, *entrees):
    j = Journal(tmp_path / "essais.jsonl")
    for type_, d in entrees:
        j.ecrire(type_, **d)


@pytest.mark.parametrize("instable,gene", [(True, False), (False, True), (False, False)])
def test_verdicts_repris(tmp_path, instable, gene):
    """À la reprise : un verdict connu n'est pas refait ; un essai gêné par le PC l'est ; l'unité de la mémoire est gardée
    et sa mesure ratée compte contre ce réglage partout."""
    carte = creer_scenario("nvidia-rtx50")

    def session(**kw):
        return Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                       Options(mode=Mode.OC, duree=Duree.RAPIDE), dossier=tmp_path, pas_echantillon_s=PAS_SIMULATION_S, **kw)

    s = session()
    s.demarrer()
    a, b, c = (s.origine.avec(decalage_gpu_mhz=x) for x in (75, 90, 105))
    vram = s.origine.avec(decalage_vram_mhz=100)
    for n, (r, v, phase, gene_) in enumerate(((a, STABLE, "gros", False), (b, INSTABLE if instable else RIEN_PROUVE, "fin", gene),
                                              (c, STABLE, "validation", False),
                                              (vram, INSTABLE if instable else STABLE, "calibration_vram", False)), 1):
        s.journal.ecrire("essai_prevu", essai=n, reglage=r.en_dict(), phase=phase)
        s._noter_verdict(ResultatEssai(n, r, v, phase=phase, environnement=gene_, score=100.0))
    s.journal.ecrire("info", cle="facteur_vram", valeur=2.0)
    s.journal.ecrire("info", cle="autre", valeur=5.0)
    s.journal.ecrire("pause", motif="", origine_remise=True)
    s2 = session(reprise=True)
    s2.demarrer()
    assert s2.facteur_vram == 2.0 and s2._numero == 4 and len(s2.historique) == 4
    assert set(s2.cache) == {a.cle(), c.cle() + "|validation", *([] if gene else [b.cle()])}
    assert set(s2.instables_reprise) == ({vram.cle()} if instable else set())


def test_deux_essais_du_meme_reglage_repris(tmp_path):
    """« Rien prouvé » puis stable : c'est le stable qui compte, dans cet ordre comme dans l'autre."""
    for i, ordre in enumerate(((RIEN_PROUVE, STABLE), (STABLE, RIEN_PROUVE))):
        carte = creer_scenario("nvidia-rtx50")
        dossier = tmp_path / str(i)
        dossier.mkdir()

        def session(carte=carte, dossier=dossier, **kw):
            return Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(dossier / "essais.jsonl"),
                           Options(mode=Mode.OC, duree=Duree.RAPIDE), dossier=dossier, pas_echantillon_s=PAS_SIMULATION_S,
                           **kw)

        s = session()
        s.demarrer()
        r = s.origine.avec(decalage_gpu_mhz=75)
        for n, v in enumerate(ordre, 1):
            s.journal.ecrire("essai_prevu", essai=n, reglage=r.en_dict(), phase="gros")
            s._noter_verdict(ResultatEssai(n, r, v, phase="gros"))
        s.journal.ecrire("pause", motif="", origine_remise=True)
        s2 = session(reprise=True)
        s2.demarrer()
        assert s2.cache[r.cle()].verdict == STABLE


# ---------------------------------------------------------------- durées des essais
@pytest.mark.parametrize("duree,secondes", [
    (Duree.RAPIDE, {"gros": 120, "fin": 360, "vram": 270, "vram_courte": 90, "mesure": 180}),
    (Duree.NORMALE, {"gros": 240, "fin": 360, "vram": 270, "vram_courte": 180, "mesure": 180}),
    (Duree.APPROFONDIE, {"gros": 480, "fin": 720, "vram": 540, "vram_courte": 360, "mesure": 180})])
@pytest.mark.parametrize("mode", list(Mode))
def test_duree_de_chaque_essai(scene, duree, secondes, mode):
    x = scene(mode, demarrer=False)
    x.s.options.duree = duree
    n = {Duree.RAPIDE: (3, 3), Duree.NORMALE: (3, 3), Duree.APPROFONDIE: (5, 5)}[duree]
    for phase, total in secondes.items():
        plan = x.s.plan(phase)
        assert sum(d for _, d in plan) == pytest.approx(total)
        # Mode 3 : au moins 5 passages pour la mesure finale, une petite perte ne se voit pas sur 3.
        attendu = 5 if (phase, mode) == ("mesure", Mode.UV) else n[phase != "gros"]
        assert [c for c, _ in plan].count(T.SCORE) == attendu
    assert x.s.plan("vram")[0] == (T.VRAM, secondes["fin"] / 2)
    longue = x.s.plan("validation")
    prevu = config.DUREES[duree]["validation"]
    un_tour = [c for i, (c, _) in enumerate(longue) if c not in [y for y, _ in longue[:i]]]
    assert set(un_tour) == set(T)  # tous les tests, à tour de rôle
    duree_du_tour = sum(d for _, d in longue[:len(un_tour)])
    assert prevu <= sum(d for _, d in longue) < prevu + duree_du_tour and len(longue) % len(un_tour) == 0
    assert all(d == (60 if c == T.LOURDE and mode != Mode.OC else 300) for c, d in longue)


@pytest.mark.parametrize("vram", [True, False])
def test_validation_du_mode_1_avec_la_memoire(scene, vram):
    x = scene(Mode.OC, demarrer=False, vram=vram)
    assert (T.VRAM in {c for c, _ in x.s.plan("validation")}) == vram


@pytest.mark.parametrize("dure,prevu,passages", [(100, 300, 3), (199, 300, 2), (201, 300, 1), (4, 300, 1), (5, 20, 4)])
def test_benchmark_en_boucle(scene, dure, prevu, passages):
    """Un benchmark finit tout seul : relancé jusqu'à la durée prévue, tant qu'au moins la moitié d'un passage y tient."""
    x = scene()
    x.outil.suite = [(dure, Fin(score=100.0))] * 5
    r = x.s._executer_plan([(T.SCORE, float(prevu)), (T.LEGERE, 10.0)], None)
    assert [c.charge for c in r] == [T.SCORE] * passages + [T.LEGERE]


def test_reglage_revenu_a_l_origine_vu_pendant_l_essai(scene):
    x = scene()
    r = x.s.origine.avec(decalage_gpu_mhz=75)
    x.carte.reglage.update(r.en_dict())
    ok = x.s._executer_plan([(T.LOURDE, 5.0), (T.LEGERE, 5.0)], r)
    assert [c.reglage_revenu for c in ok] == [False, False]
    x.carte.reglage.update(plafond_gpu_mhz=1500)  # jamais relu par ce pilote : ne compte pas
    assert not x.s._executer_plan([(T.LOURDE, 5.0)], r)[0].reglage_revenu
    x.carte.reglage.update(decalage_gpu_mhz=0)
    assert [c.reglage_revenu for c in x.s._executer_plan([(T.LOURDE, 5.0), (T.LEGERE, 5.0)], r)] == [True]


def test_essai_arrete_au_premier_echec(scene):
    x = scene()
    for fin in (Fin(plantage=True), Fin(code_sortie=1), Fin(code_sortie=2, erreurs_memoire=1), None):
        x.outil.suite = [(5, fin)]
        r = x.s._executer_plan([(T.LOURDE, 5.0), (T.LEGERE, 5.0)], None)
        assert len(r) == 1 and isinstance(r[0], ResultatCharge)


# ---------------------------------------------------------------- arrêts et barrières que rien d'autre ne vérifiait
@pytest.mark.parametrize("demande,erreur", [("arret_urgence", ArretSecurite), ("pause_demandee", PauseDemandee)])
def test_arreter_agit_dans_la_seconde(scene, demande, erreur):
    """Le bouton pressé à la troisième seconde d'un test de 100 s : l'outil est fermé tout de suite."""
    x = scene()
    x.outil.suite = [(100, Fin())]
    debut = x.carte.t

    def capteurs(t):
        if t >= 3:
            setattr(x.s, demande, True)
        return mesure(t)
    x.s.pilote.capteurs = capteurs
    with pytest.raises(erreur):
        x.s.executer_charge(T.LOURDE, 100)
    assert x.carte.t - debut == 3 and x.outil.ferme == 1


def test_pause_entre_deux_essais_rien_n_est_ecrit(scene):
    x = scene()
    x.s.pause_demandee = True
    ecritures = len(x.carte.appels_ecriture)
    with pytest.raises(PauseDemandee, match="Reprise possible plus tard"):
        x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75))
    assert len(x.carte.appels_ecriture) == ecritures and not lignes(x.dossier, "essai_prevu") and not x.outil.lances


def test_arret_entre_deux_essais_rien_n_est_ecrit(scene):
    x = scene()
    x.s.arret_urgence = True
    ecritures = len(x.carte.appels_ecriture)
    for lancer in (lambda: x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75)), lambda: x.s.calibrer_vram("decalage_vram_mhz")):
        with pytest.raises(ArretSecurite, match="Arrêt d'urgence demandé"):
            lancer()
    assert len(x.carte.appels_ecriture) == ecritures and not lignes(x.dossier, "essai_prevu") and not x.outil.lances


def test_reglage_refuse_par_la_garde_jamais_annonce(scene):
    """Une stratégie qui se tromperait : le refus arrive avant la ligne « essai prévu ». Sinon, à la reprise, un réglage
    jamais posé sur la carte serait compté instable."""
    x = scene()
    ecritures = len(x.carte.appels_ecriture)
    with pytest.raises(RefusReglage):
        x.s.essai(x.s.origine.avec(decalage_gpu_mhz=5000))
    p = x.s.bornes.plages["decalage_vram_mhz"]
    x.s.garde.bornes.plages["decalage_vram_mhz"] = type(p)(p.min, 40, p.pas)
    x.s.bornes = SimpleNamespace(plages={"decalage_vram_mhz": p})
    with pytest.raises(RefusReglage):
        x.s.calibrer_vram("decalage_vram_mhz")
    assert not lignes(x.dossier, "essai_prevu") and len(x.carte.appels_ecriture) == ecritures and not x.outil.lances


@pytest.mark.parametrize("ecart,trop_rares", [(1.0, False), (1.5, True)])
def test_releves_trop_espaces(scene, ecart, trop_rares):
    """Un outil qui ne rend la main que toutes les 1,5 s : la température n'est plus assez surveillée."""
    x = scene()
    x.outil.suite = [([(ecart, i / 60) for i in range(1, 61)], Fin())]
    if trop_rares:
        with pytest.raises(CapteursPerdus, match="n'ont pas pu être relevés pendant"):
            x.s.executer_charge(T.LOURDE, 60)
        assert x.outil.ferme == 1
    else:
        assert x.s.executer_charge(T.LOURDE, 60).termine


def test_outil_toujours_ferme(scene):
    """Trop chaud : l'outil est fermé avant la suite, même si quelque chose le retient."""
    x, gardes = scene(), []
    executer = x.outil.executer
    x.outil.executer = lambda *a: gardes.append(executer(*a)) or gardes[-1]
    x.outil.suite = [(20, Fin())]
    x.s.pilote.capteurs = lambda t: mesure(t, temp_gpu=97.0)
    assert x.s.executer_charge(T.LOURDE, 20).surchauffe and x.outil.ferme == 1 and len(gardes) == 1


def test_outil_qui_n_avance_jamais(scene):
    x = scene()
    x.outil.suite = [([(1.0, 0.0)] * 100, Fin())]
    debut = x.carte.t
    assert x.s.executer_charge(T.LOURDE, 100).bloque and x.carte.t - debut == 60


@pytest.mark.parametrize("mode,vram,permise", [
    (Mode.OC, None, True), (Mode.OC, False, False), (Mode.OC_UV, None, False), (Mode.OC_UV, True, True),
    (Mode.UV, None, False), (Mode.UV, True, False)])
def test_memoire_non_demandee_jamais_ecrite(scene, mode, vram, permise):
    """Deuxième barrière : même si une stratégie se trompait, la garde refuse de toucher à la mémoire."""
    x = scene(mode, vram=vram)
    r = x.s.origine.avec(decalage_vram_mhz=50)
    if permise:
        x.s.garde.valider(r)
    else:
        with pytest.raises(RefusReglage):
            x.s.garde.valider(r)


def test_retour_a_l_usine_demande_sur_amd(scene):
    """Carte AMD déjà réglée dans son logiciel, départ de l'usine demandé : la mesure de référence se fait à l'usine."""
    x = scene(marque="amd", demarrer=False)
    x.carte.reglage["freq_max_gpu"] -= 60
    x.s.proposer_usine = lambda actuel, usine: True
    x.s.demarrer()
    assert x.carte.reglage == x.carte.origine == x.s.origine.en_dict()


def test_unite_de_la_memoire_d_une_carte_deja_reglee(scene):
    """Mémoire déjà à +40 au départ, +60 au plus : il reste 20 à essayer, pas 100."""
    x = scene()
    x.s.origine = x.s.origine.avec(decalage_vram_mhz=40)
    p = x.s.bornes.plages["decalage_vram_mhz"]
    x.s.bornes.plages["decalage_vram_mhz"] = type(p)(p.min, 60, p.pas)
    x.s.pilote.capteurs = lambda t: mesure(t, freq_vram=1040.0)
    assert x.s.calibrer_vram("decalage_vram_mhz") == 2.0
    assert [e["reglage"]["decalage_vram_mhz"] for e in lignes(x.dossier, "essai_prevu")] == [60]


def test_reference_a_temperature_instable_acceptee(scene):
    """Refaire ne changerait rien : la carte chauffe pendant la série. La mesure sert quand même, sans pause."""
    x = scene(reference=False)
    x.s.pilote.capteurs = lambda t: mesure(t, temp_gpu=50.0 + 5 * len(x.outil.lances))
    assert x.s.mesurer_reference().scores == [100.0] * 5 and len(x.outil.lances) == 7  # 2 passages de plus


def test_chiffres_de_la_validation_longue(scene):
    """Score et watts de la validation : ceux du test de score, pas des autres charges."""
    x = scene()
    x.s.pilote.capteurs = lambda t: mesure(t, freq_gpu=2075.0,
                                           puissance_w=180.0 if x.outil.lances[-1][0] == T.SCORE else 300.0)
    r = x.s.essai(x.s.origine.avec(decalage_gpu_mhz=75), "validation")
    assert (r.verdict, r.score, r.puissance_w) == (STABLE, 100.0, 180.0)


@pytest.mark.parametrize("mode,duree,garde_tout", [
    (Mode.OC, Duree.RAPIDE, True), (Mode.UV, Duree.RAPIDE, False), (Mode.OC, Duree.NORMALE, False)])
def test_recherche_coupee_puis_autre_choix(tmp_path, mode, duree, garde_tout):
    """Le PC a planté, puis une recherche est lancée avec un autre mode ou une autre durée : le réglage fautif reste
    interdit, mais aucun résultat n'est repris. Et il reste interdit (et visible) à la reprise suivante."""
    carte = creer_scenario("nvidia-rtx50")

    def session(mode, duree, **kw):
        return Session(pilote_pour(carte), banc_simule(carte), SystemeSimule(carte), Journal(tmp_path / "essais.jsonl"),
                       Options(mode=mode, duree=duree), dossier=tmp_path, pas_echantillon_s=PAS_SIMULATION_S, **kw)

    s = session(Mode.OC, Duree.RAPIDE)
    s.demarrer()
    a, b = (s.origine.avec(decalage_gpu_mhz=x) for x in (75, 90))
    s.journal.ecrire("essai_prevu", essai=1, reglage=a.en_dict(), phase="gros")
    s._noter_verdict(ResultatEssai(1, a, STABLE, phase="gros", score=100.0))
    s.journal.ecrire("essai_prevu", essai=2, reglage=b.en_dict(), phase="gros")  # le PC plante ici
    s2 = session(mode, duree, confirmer_reprise=lambda: True)
    s2.demarrer()
    assert (a.cle() in s2.cache) == garde_tout and set(s2.instables_reprise) == {b.cle()}
    s2.journal.ecrire("pause", motif="", origine_remise=True)
    s3 = session(mode, duree, reprise=True)
    s3.demarrer()
    assert set(s3.instables_reprise) == {b.cle()}
    assert [r.numero for r in s3.historique if r.reglage == b and r.verdict == INSTABLE]


def test_etapes_annoncees_et_duree_totale(tmp_path):
    carte = creer_carte("nvidia", 3)
    carte.t = 500.0
    vus = []
    options = Options(mode=Mode.OC, duree=Duree.RAPIDE)
    res, s = rechercher_en_simulation(carte, tmp_path, options, observateur=lambda e, d: vus.append((e, d)))
    assert res.statut == "valide" and 3600 < res.duree_s == carte.t - 500
    assert [d for e, d in vus if e == "etape"] == [
        "Mesure de référence aux réglages d'origine", "Recherche à gros pas puis à pas fins", ETAPE_MEMOIRE,
        "Marges de sécurité, validation longue et mesure finale",
        "Mesure de référence aux réglages d'origine",  # refaite carte refroidie, juste avant la mesure finale
        "Marges de sécurité, validation longue et mesure finale"]
    assert [d for e, d in vus if e == "duree_validation"] == [sum(d for _, d in s.plan("validation"))]
    vus.clear()
    options.revalider = res.final.en_dict()
    res, _ = rechercher_en_simulation(carte, tmp_path, options, observateur=lambda e, d: vus.append((e, d)))
    assert res.statut == "valide"
    assert [d for e, d in vus if e == "etape"] == [
        "Mesure de référence aux réglages d'origine", "Revalidation du réglage enregistré"] * 2


@pytest.mark.parametrize("revalider,explication,phrase", [
    (False, "", "Aucun réglage meilleur"), (True, "", "ne tient plus"), (False, "Raison précise.", "Raison précise.")])
def test_rien_de_valide_est_explique(tmp_path, monkeypatch, revalider, explication, phrase):
    def valider(self, strat, r, marges=True):
        strat.explication = explication
        return None, None
    monkeypatch.setattr(Session, "valider_final", valider)
    options = Options(mode=Mode.OC, duree=Duree.RAPIDE)
    carte = creer_carte("nvidia", 3)
    if revalider:
        options.revalider = {**carte.origine, "decalage_gpu_mhz": 45}
    res, _ = rechercher_en_simulation(carte, tmp_path, options)
    assert res.statut == "aucun" and phrase in res.motif and res.final is None
