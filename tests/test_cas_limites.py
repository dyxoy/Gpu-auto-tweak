"""Cas limites des règles de sécurité, du jugement et des fichiers.

Trouvés le 23/12/2026 en changeant exprès le logiciel d'une seule petite chose à la fois (« < » au lieu de « <= »,
« et » au lieu de « ou », une ligne enlevée) : aucun test ne voyait ces changements-là. Chaque test d'ici en voit un.
"""

import dataclasses
import json
import os

import pytest

from gpu_tuner.analyse.criteres import ResultatCharge, juger, variation_normale
from gpu_tuner.journal import (
    ARRET_SECURITE,
    DEBUT_SESSION,
    ESSAI_PREVU,
    FIN_SESSION,
    ORIGINE,
    PAUSE,
    RESTAURATION,
    VERDICT,
    Journal,
    lire_journal,
)
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Echantillon, Marque, Mode, Plage, Reglage, TypeCharge, Verdict
from gpu_tuner.securite import demarrage
from gpu_tuner.securite.bornes import bornes_personnalisees, calculer_bornes
from gpu_tuner.securite.demarrage import decider, executer_tache, sans_pilote
from gpu_tuner.securite.garde import Garde, _Jeton, verifier_jeton
from gpu_tuner.securite.origine import origine_relue
from tests.aides import environnement

NVIDIA, AMD = Marque.NVIDIA, Marque.AMD
PLAGES = {"decalage_gpu_mhz": Plage(-1000, 1000, 15, 0), "decalage_vram_mhz": Plage(-2000, 6000, 1, 0),
          "plafond_gpu_mhz": Plage(300, 4090, 15, 0), "limite_puissance_w": Plage(175, 250, 1, 250)}
USINE = Reglage(decalage_gpu_mhz=0, decalage_vram_mhz=0, plafond_gpu_mhz=0, limite_puissance_w=250)


# ---------------------------------------------------------------- garde
def test_jeton_fabrique_a_la_main_refuse():
    with pytest.raises(PermissionError):
        verifier_jeton(_Jeton())  # la bonne classe ne suffit pas : il doit venir d'une garde


def test_refus_au_milieu_d_une_ecriture_remet_l_origine(tmp_path):
    """Le plafond est déjà posé quand le pilote refuse le décalage : rien ne doit rester sur la carte."""
    j = Journal(tmp_path / "j.jsonl")
    carte, pilote, garde = environnement("nvidia", 4, Mode.OC_UV, journal=j, refus={"nvmlDeviceSetGpcClkVfOffset": 30})
    res = garde.appliquer(garde.origine.avec(decalage_gpu_mhz=30, plafond_gpu_mhz=1500), essai=1)
    assert ["nvmlDeviceSetGpuLockedClocks", 1500] in [list(a) for a in carte.appels_ecriture]
    assert not res.conforme and garde.derniere_restauration_ok and carte.reglage == carte.origine
    entrees = lire_journal(tmp_path / "j.jsonl").entrees
    assert [(e["type"], e.get("etape")) for e in entrees] == [
        ("ecriture", "avant"), (RESTAURATION, None), ("ecriture", "apres")]
    assert entrees[1]["confirme"] is True and entrees[2]["conforme"] is False


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_erreur_inattendue_pendant_l_ecriture_remet_l_origine(marque, monkeypatch):
    """Une erreur propre à la bibliothèque du fabricant (accès mémoire refusé…), pas un refus en règle : la carte ne
    doit pas garder la moitié du réglage pour autant."""
    carte, pilote, garde = environnement(marque, 4, Mode.OC_UV)
    vraie = pilote.ecrire_reglage

    def ecrire(jeton, reglage):
        vraie(jeton, reglage)
        raise OSError("exception: access violation reading 0x0000000000000008")

    monkeypatch.setattr(pilote, "ecrire_reglage", ecrire)
    o = garde.origine
    res = garde.appliquer(o.avec(decalage_gpu_mhz=30, plafond_gpu_mhz=1500) if marque == "nvidia"
                          else o.avec(tension_gpu=o["tension_gpu"] - 20))
    assert not res.conforme and "access violation" in res.motif
    assert garde.derniere_restauration_ok and carte.reglage == carte.origine


def test_relecture_impossible_apres_une_ecriture_remet_l_origine(monkeypatch):
    carte, pilote, garde = environnement("nvidia", 4, Mode.OC_UV)
    vraie, appels = pilote.lire_reglage, []

    def lire():
        appels.append(carte.reglage["decalage_gpu_mhz"])
        if appels == [0, 30]:  # la relecture qui suit l'écriture, et elle seule
            raise RuntimeError("le pilote redémarre")
        return vraie()

    monkeypatch.setattr(pilote, "lire_reglage", lire)
    res = garde.appliquer(garde.origine.avec(decalage_gpu_mhz=30, plafond_gpu_mhz=1500))
    assert not res.conforme and "relecture impossible" in res.motif and "redémarre" in res.motif
    assert garde.derniere_restauration_ok and carte.reglage == carte.origine


def test_origine_pas_vraiment_remise_vue_par_la_relecture(tmp_path, monkeypatch):
    """Le pilote dit « d'accord » mais ne fait rien : un seul écart suffit, le plafond (non relisible) à part."""
    j = Journal(tmp_path / "j.jsonl")
    carte, pilote, garde = environnement("nvidia", 6, Mode.OC_UV, journal=j)
    assert garde.appliquer(garde.origine.avec(decalage_gpu_mhz=30, plafond_gpu_mhz=1500)).conforme
    vraie = pilote.restaurer_origine
    monkeypatch.setattr(pilote, "restaurer_origine", lambda jeton, origine: None)
    assert not garde.restaurer("essai") and not garde.derniere_restauration_ok
    assert lire_journal(tmp_path / "j.jsonl").entrees[-1]["confirme"] is False
    monkeypatch.setattr(pilote, "restaurer_origine", vraie)
    assert garde.restaurer("essai") and garde.derniere_restauration_ok and carte.reglage == carte.origine


def test_plafond_illisible_ne_fait_pas_croire_a_un_echec(monkeypatch):
    carte, pilote, garde = environnement("nvidia", 6, Mode.OC_UV)
    vraie = pilote.lire_reglage
    monkeypatch.setattr(pilote, "lire_reglage", lambda: vraie().avec(plafond_gpu_mhz=1234))
    assert garde.non_relisibles == ("plafond_gpu_mhz",) and garde.restaurer("essai")


# ---------------------------------------------------------------- bornes
@pytest.mark.parametrize("mode", list(Mode))
def test_sans_plafond_les_autres_valeurs_restent_verifiees(mode):
    b = calculer_bornes(NVIDIA, mode, PLAGES, USINE)
    # L'ordre des paramètres ne doit pas compter : le plafond (0 = aucun) peut être vu en premier.
    ordre = Reglage.__new__(Reglage)
    object.__setattr__(ordre, "_v", {"plafond_gpu_mhz": 0, "decalage_gpu_mhz": 0, "decalage_vram_mhz": 0,
                                     "limite_puissance_w": 900})
    assert "limite_puissance_w" in (b.verifier(ordre) or "")


@pytest.mark.parametrize("mode", list(Mode))
def test_l_origine_est_toujours_permise(mode):
    """Même quand l'utilisateur avait déjà un petit décalage : c'est vers elle qu'on revient."""
    for o in (USINE, USINE.avec(decalage_gpu_mhz=60)):
        assert calculer_bornes(NVIDIA, mode, PLAGES, o).verifier(o) is None


def test_l_utilisateur_resserre_des_deux_cotes():
    b = calculer_bornes(NVIDIA, Mode.OC, PLAGES, USINE, utilisateur={"decalage_gpu_mhz": (45, 900)})
    assert (b.plages["decalage_gpu_mhz"].min, b.plages["decalage_gpu_mhz"].max) == (45, 500)


@pytest.mark.parametrize("decalage_max,plafond_max", [(1000, 3590), (500, 4090), (200, 4090)])
def test_plafond_personnalise_jamais_au_dela_de_ce_que_la_carte_peut_atteindre(decalage_max, plafond_max):
    """Plafond du pilote = fréquence max + décalage max du pilote ; le nôtre s'arrête à +500 MHz (SPEC.md §12)."""
    plages = {**PLAGES, "decalage_gpu_mhz": Plage(-decalage_max, decalage_max, 15, 0)}
    b = bornes_personnalisees(NVIDIA, plages, USINE)
    assert (b.plages["plafond_gpu_mhz"].min, b.plages["plafond_gpu_mhz"].max) == (300, plafond_max)
    assert b.plages["decalage_gpu_mhz"].max == min(500, decalage_max)


# ---------------------------------------------------------------- origine relue dans un fichier
@pytest.mark.parametrize("change,permise", [
    ({}, True), ({"plafond_gpu_mhz": 0}, True), ({"plafond_gpu_mhz": 299}, False), ({"plafond_gpu_mhz": 300}, True),
    ({"limite_puissance_w": 0}, False),  # 0 ne veut dire « aucun » que pour le plafond
    ({"limite_puissance_w": 174}, True), ({"limite_puissance_w": 173}, False),  # un watt d'écart : arrondi du pilote
    ({"limite_puissance_w": 251}, True), ({"limite_puissance_w": 252}, False),
    ({"decalage_gpu_mhz": 1000}, True), ({"decalage_gpu_mhz": 1001}, False)])
def test_origine_relue(change, permise):
    r = USINE.avec(**change)
    assert origine_relue(r.en_dict(), PLAGES) == (r if permise else None)


def test_origine_relue_parametre_non_reglable():
    plages = {**PLAGES, "limite_puissance_w": Plage(0, 0, 1, 0)}  # portable : jamais écrite, quelle que soit la valeur
    assert origine_relue(USINE.en_dict(), plages) == USINE


# ---------------------------------------------------------------- tâche de démarrage
PROFIL = {"valide": True, "empreinte": "a|b|c|d|pilote|e", "reglage": {}, "mode": "uv"}


def test_decision_sans_profil_valide():
    for profil in (None, {}, {**PROFIL, "valide": False}):
        d = decider(profil, PROFIL["empreinte"], False, False, True)
        assert not d.reappliquer and d.cause == demarrage.AUCUN


def test_meme_carte_sans_la_version_du_pilote():
    assert sans_pilote("a|b|c|d|pilote|e|f") == "a|b|c|d|e|f"
    assert sans_pilote("a|b|c") == "a|b|c" and sans_pilote("") == ""
    d = decider(PROFIL, "a|b|c|d|autre pilote|e", False, False, True)
    assert d.cause == demarrage.PILOTE and d.nouvelle_validation
    assert decider(PROFIL, "a|b|c|AUTRE CARTE|pilote|e", False, False, True, garder_pilote=True).cause == demarrage.CARTE


def _carte_reglee(tmp_path, **change):
    """Une Radeon : Adrenalin a gardé un réglage après le redémarrage. Renvoie aussi le réglage d'usine."""
    carte = creer_carte("amd", 32)
    pilote = pilote_pour(carte)
    o = pilote.lire_reglage()
    carte.reglage = o.avec(tension_gpu=o["tension_gpu"] - 20).en_dict()
    profil = {"valide": True, "empreinte": pilote.identifier().empreinte(), "origine": o.en_dict(), "mode": "uv",
              "reglage": o.avec(**{k: o[k] + v for k, v in change.items()}).en_dict()}
    (tmp_path / "profil.json").write_text(json.dumps(profil), encoding="utf-8")
    return carte, pilote, o


def test_demarrage_reglage_refuse_par_les_securites_remet_l_origine(tmp_path):
    carte, pilote, o = _carte_reglee(tmp_path, tension_gpu=+10)  # au-dessus de l'origine : jamais écrit
    d = executer_tache(pilote, tmp_path, arret_anormal=False, accord=True)
    assert not d.reappliquer and d.cause == demarrage.REFUS and d.nouvelle_validation
    assert carte.reglage == o.en_dict()


@pytest.mark.parametrize("meme_carte", [True, False])
def test_demarrage_apres_une_recherche_coupee(tmp_path, meme_carte):
    """L'origine remise est celle de la recherche coupée (l'utilisateur avait son propre réglage), sauf si la carte a été
    remplacée depuis : la nouvelle ne reçoit pas les valeurs de l'ancienne."""
    carte, pilote, usine = _carte_reglee(tmp_path)
    (tmp_path / "profil.json").unlink()
    sienne = usine.avec(freq_max_gpu=usine["freq_max_gpu"] - 50)
    empreinte = pilote.identifier().empreinte() if meme_carte else "une|autre|carte|x|y|z"
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, empreinte=empreinte, mode="uv")
    j.ecrire(ORIGINE, reglage=sienne.en_dict())
    j.ecrire(ESSAI_PREVU, essai=1, reglage=usine.en_dict())
    # Une reprise, coupée elle aussi : l'empreinte à regarder est celle de la dernière session.
    j.ecrire(DEBUT_SESSION, empreinte=empreinte, mode="uv", reprise=True)
    d = executer_tache(pilote, tmp_path, arret_anormal=True, accord=True)
    assert d.cause == demarrage.RECHERCHE and d.nouvelle_validation
    assert carte.reglage == (sienne if meme_carte else usine).en_dict()


# ---------------------------------------------------------------- jugement d'un essai
def mesure(n: int = 1, **kw) -> list[Echantillon]:
    base = dict(t=1.0, temp_gpu=60.0, puissance_w=200.0, freq_gpu=1800.0, freq_vram=10000.0)
    return [Echantillon(**{**base, **kw}) for _ in range(n)]


def charge(type_: TypeCharge = TypeCharge.LEGERE, **kw) -> ResultatCharge:
    kw.setdefault("echantillons", mesure(20))
    return ResultatCharge(type_, "outil", 60, **kw)


def verdict(*charges: ResultatCharge, marque: Marque = NVIDIA, **kw):
    return juger(marque, list(charges), **{"score_attendu": None, "t": 0.01, "frequence_visee": None, **kw})


def test_variation_normale():
    assert variation_normale([100.0]) == variation_normale([100.0, 100.0]) == 0.01  # jamais moins de 1 %
    assert variation_normale([100.0, 110.0]) == pytest.approx(2 * 50**0.5 / 105)


@pytest.mark.parametrize("t,score,stable", [(0.01, 95.0, True), (0.01, 94.9, False),  # 5 % au moins
                                            (0.03, 91.0, True), (0.03, 90.9, False)])  # ou 3 fois la variation
def test_baisse_anormale_du_score(t, score, stable):
    j = verdict(charge(TypeCharge.SCORE, score=score), score_attendu=100.0, t=t)
    assert j.verdict == (Verdict.STABLE if stable else Verdict.INSTABLE)


def test_score_minimum_atteint_tout_juste():
    assert verdict(charge(TypeCharge.SCORE, score=99.0), score_minimum=99.0).verdict == Verdict.STABLE
    assert verdict(charge(TypeCharge.SCORE, score=98.9), score_minimum=99.0).verdict == Verdict.INSTABLE


@pytest.mark.parametrize("muettes,stable", [(2, True), (3, False)])  # 10 % des mesures au plus (18 lues)
def test_mesures_manquantes(muettes, stable):
    j = verdict(charge(echantillons=mesure(18), lectures_muettes=muettes))
    assert (j.verdict == Verdict.STABLE) == stable and j.environnement != stable


@pytest.mark.parametrize("ecart,stable", [(3.0, True), (3.1, False)])
def test_temperature_qui_derive_pendant_la_serie(ecart, stable):
    a, b = (charge(TypeCharge.SCORE, score=100.0, echantillons=mesure(5, temp_gpu=60.0 + x)) for x in (0.0, ecart))
    assert (verdict(a, b).verdict == Verdict.STABLE) == stable
    assert verdict(a, b, serie_courte=False).verdict == Verdict.STABLE  # validation longue : la carte chauffe, normal


@pytest.mark.parametrize("freq,applique", [(1515.0, True), (1516.0, False)])
def test_plafond_respecte_a_un_pas_pres(freq, applique):
    j = verdict(charge(echantillons=mesure(9, freq_gpu=freq)), plafond=1500.0)
    assert j.plafond_depasse != applique and (j.verdict == Verdict.STABLE) == applique


@pytest.mark.parametrize("raison", ["bride_puissance", "bride_thermique"])
@pytest.mark.parametrize("bridees,prouve", [(5, True), (6, False)])  # 25 % des mesures bridées au plus
def test_point_vise_prouve_par_une_charge_presque_pas_bridee(raison, bridees, prouve):
    e = mesure(20 - bridees) + mesure(bridees, freq_gpu=900.0, **{raison: True})
    j = verdict(charge(echantillons=e), frequence_visee=1800.0)
    assert j.point_non_atteint != prouve and (j.verdict == Verdict.STABLE) == prouve


@pytest.mark.parametrize("raison", ["bride_puissance", "bride_thermique"])
def test_mesures_bridees_pas_comptees(raison):
    """Les mesures bridées sont écartées, quelle que soit la raison du bridage : ici, elles fausseraient le milieu."""
    c = charge(echantillons=mesure(8) + mesure(3, freq_gpu=900.0) + mesure(3, freq_gpu=950.0, **{raison: True}))
    assert c.median_non_bridee("freq_gpu") == 1800.0
    c.echantillons = mesure(2, freq_gpu=1000.0) + mesure(3, freq_gpu=1800.0, **{raison: True})
    assert c.median_non_bridee("freq_gpu") == 1000.0
    assert charge(echantillons=mesure(3, **{raison: True})).median_non_bridee("freq_gpu") is None


@pytest.mark.parametrize("freq,atteint", [(1785.0, True), (1784.0, False)])
def test_frequence_visee_nvidia_a_un_pas_pres(freq, atteint):
    j = verdict(charge(echantillons=mesure(5, freq_gpu=freq)), frequence_visee=1800.0)
    assert j.point_non_atteint != atteint


@pytest.mark.parametrize("hautes,freq,atteint", [(4, 1900.0, True), (3, 1900.0, False), (4, 1899.0, False)])
def test_frequence_visee_amd_une_mesure_sur_cinq(hautes, freq, atteint):
    """95 % de la fréquence visée (2000 MHz), pendant au moins un cinquième des mesures (20)."""
    e = mesure(hautes, freq_gpu=freq) + mesure(20 - hautes, freq_gpu=1500.0)
    assert verdict(charge(echantillons=e), marque=AMD, frequence_visee=2000.0).point_non_atteint != atteint


def test_maximum_moyenne_et_retour_a_l_origine_expliques():
    c = charge(echantillons=mesure(1, temp_gpu=60.0) + mesure(1, temp_gpu=70.0))
    assert (c.maximum("temp_gpu"), c.moyenne("temp_gpu"), c.maximum("temp_memoire")) == (70.0, 65.0, None)
    j = verdict(charge(evenements=["le pilote a redémarré"], reglage_revenu=True))
    assert j.verdict == Verdict.INSTABLE and len(j.motifs) == 2 and "réinitialisation" in j.motifs[1]


# ---------------------------------------------------------------- journal
def test_une_ligne_abimee_ne_cache_pas_les_suivantes(tmp_path):
    f = tmp_path / "essais.jsonl"
    j = Journal(f)
    j.ecrire(DEBUT_SESSION, mode="oc")
    with f.open("a", encoding="utf-8") as x:
        x.write("\n   \n\0\0\0\0\n")
    j.ecrire(ESSAI_PREVU, essai=1, reglage={"a": 1})
    c = lire_journal(f)
    assert [e["type"] for e in c.entrees] == [DEBUT_SESSION, ESSAI_PREVU] and c.lignes_illisibles == 1
    assert c.essai_en_cours()["essai"] == 1


@pytest.mark.parametrize("abime", [
    {"reglage": {"a": 1, "b": "x"}}, {"reglage": {}}, {"motifs": "texte"}, {"motifs": ["texte", 3]},
    {"applique": {"a": 1.5}}, {"score": float("nan")}, {"score": 1e13}, {"cle": "facteur_vram", "valeur": "x"},
    {"reference": {"scores": [100.0, "x"], "f_hautes": {}}}, {"reference": {"scores": [1.0], "f_hautes": {"a": "x"}}},
    {"verdict": "peut-être"}, {"phase": 3}])
def test_ligne_de_forme_impossible_ignoree(tmp_path, abime):
    f = tmp_path / "essais.jsonl"
    bonne = {"n": 1, "type": "info", "essai": 1, "reglage": {"a": 1, "b": 2}, "motifs": ["texte"], "score": 100.0,
             "applique": None, "cle": "facteur_vram", "valeur": 1.0, "verdict": "stable", "phase": "gros",
             "reference": {"scores": [100.0], "f_hautes": {"legere": 1800.0}, "score": 100.0}}
    f.write_text(json.dumps(bonne) + "\n" + json.dumps({**bonne, "n": 2, **abime}) + "\n", encoding="utf-8")
    assert [e["n"] for e in lire_journal(f).entrees] == [1]


@pytest.mark.parametrize("fin,remises,etat", [
    ((FIN_SESSION, True), [True], "terminee"), ((FIN_SESSION, True), [True, True], "terminee"),
    ((FIN_SESSION, True), [False, False, True], "terminee"), ((PAUSE, True), [True], "pause"),
    ((ARRET_SECURITE, True), [False, True], "terminee"),
    ((FIN_SESSION, True), [False], "interrompue"), ((PAUSE, True), [True, False], "interrompue"),  # non confirmée
    ((FIN_SESSION, False), [True], "interrompue"), ((PAUSE, False), [True], "interrompue"),  # la fin ne l'était pas
    ((VERDICT, True), [True], "interrompue"), (None, [True], "interrompue")])
def test_origine_remise_apres_la_fin(tmp_path, fin, remises, etat):
    """Désinstallation, commande « restaurer », surveillant qui voit le logiciel se fermer : une recherche finie le
    reste, et une pause aussi. Seulement si l'origine est confirmée."""
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, mode="oc")
    if fin:
        j.ecrire(fin[0], origine_remise=fin[1])
    for confirme in remises:
        j.ecrire(RESTAURATION, motif="surveillant : peu importe", confirme=confirme)
    c = lire_journal(j.chemin)
    assert c.etat_derniere_session() == etat and c.recherche_en_cours() is (etat != "terminee")
    assert c.pause_propre() is (etat == "pause")


@pytest.mark.parametrize("fin", [FIN_SESSION, PAUSE])
def test_fin_sans_origine_verifiee_reste_en_cours(tmp_path, fin):
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, mode="oc")
    j.ecrire(fin, origine_remise=False)
    c = lire_journal(j.chemin)
    assert c.recherche_en_cours() is True and c.pause_propre() is False
    j.ecrire(DEBUT_SESSION, mode="oc", reprise=True)
    j.ecrire(fin, origine_remise=True)
    c = lire_journal(j.chemin)
    assert c.recherche_en_cours() is (fin == PAUSE) and c.pause_propre() is (fin == PAUSE)
    assert len(c.chaine_de_reprise()) == 2


def test_chaine_de_reprise_dont_le_debut_est_perdu(tmp_path):
    """Première session du fichier marquée « reprise » (début du journal abîmé) : la chaîne s'arrête là."""
    j = Journal(tmp_path / "essais.jsonl")
    for _ in range(3):
        j.ecrire(DEBUT_SESSION, reprise=True)
    c = lire_journal(j.chemin)
    assert [s[0]["n"] for s in c.chaine_de_reprise()] == [1, 2, 3]
    assert lire_journal(tmp_path / "absent.jsonl").chaine_de_reprise() == []


# ---------------------------------------------------------------- fichiers, verrou, environnement
def test_journal_et_fichiers_gardes_vraiment_sur_le_disque(tmp_path, monkeypatch):
    """Le PC plante exprès pendant les recherches : une ligne ou un profil restés en mémoire seraient perdus."""
    from gpu_tuner import fichiers

    vus = []
    vrai = os.fsync
    monkeypatch.setattr(os, "fsync", lambda n: (vus.append(os.fstat(n).st_size), vrai(n))[1])
    Journal(tmp_path / "j.jsonl").ecrire(DEBUT_SESSION, mode="oc")
    assert vus and vus[-1] == (tmp_path / "j.jsonl").stat().st_size  # tout était déjà écrit
    vus.clear()
    fichiers.ecrire_json(tmp_path / "nouveau" / "dossier" / "profil.json", {"a": 1})
    assert vus == [(tmp_path / "nouveau" / "dossier" / "profil.json").stat().st_size]


def test_verrou_rendu_en_sortant(tmp_path):
    from gpu_tuner.systeme.verrou import Verrou, occupe

    v = Verrou(tmp_path)
    with v as pris:
        assert pris and occupe(tmp_path)
    assert v is not None and not occupe(tmp_path)  # rendu tout de suite, pas quand Python oublie l'objet
    with Verrou(tmp_path) as pris, Verrou(tmp_path) as deuxieme:
        assert pris and deuxieme is False


def test_environnement_une_valeur_illisible_n_empeche_pas_les_autres():
    from gpu_tuner.systeme import environnement as e

    def registre(cle, valeur):
        if valeur == "ProgramFilesDir":
            raise OSError("absente")
        return rf"C:\{valeur}"

    env = {"PROGRAMFILES": "avant", "PATH": "avant", "ProgramW6432": "avant", "QT_PLUGIN_PATH": "x"}
    e.assainir(env, windows=lambda: r"D:\Windows", registre=registre)
    assert env["PROGRAMFILES"] == "avant" and env["PATH"] == r"C:\Path" and env["PROGRAMW6432"] == r"C:\ProgramW6432Dir"
    assert env["SYSTEMDRIVE"] == "D:" and env["COMSPEC"] == r"D:\Windows\System32\cmd.exe"


@pytest.mark.parametrize("longueur,attendu", [(0, ""), (10, r"C:\Windows"), (259, r"C:\Windows"), (260, ""), (400, "")])
def test_dossier_de_windows(longueur, attendu):
    """Windows renvoie la longueur écrite ; 0 (échec) ou plus que la place donnée : rien n'est à croire."""
    from gpu_tuner.systeme.environnement import dossier_windows

    class Noyau:
        def GetSystemWindowsDirectoryW(self, tampon, taille):  # noqa: N802 - nom de Windows
            tampon.value = r"C:\Windows"
            return longueur

    assert dossier_windows(Noyau()) == attendu


# ---------------------------------------------------------------- outils téléchargés
@pytest.mark.parametrize("sujet,conforme", [
    ("CN=Éditeur, O=Autre, C=FR", True), ("O=Autre, CN=Éditeur", True), ("Éditeur", True),
    ("CN=Autre, O=Éditeur, C=FR", False),  # le nom de l'organisation n'est pas le nom du certificat
    ("CN=Autre, CN=Éditeur", False),  # le premier compte
    ('OU="x, CN=Éditeur", CN=Autre', False),  # une virgule entre guillemets ne sépare rien
    ('CN="Éditeur, Inc.", O=x', False), ("CN=, O=Éditeur", False), ("", False)])
def test_signataire_lu_dans_le_nom_du_certificat(sujet, conforme):
    from gpu_tuner.installation.gestionnaire import signataire_conforme

    assert signataire_conforme(sujet, "éditeur") is conforme


def test_signataire_avec_une_virgule_dans_son_nom():
    from gpu_tuner.installation.gestionnaire import signataire_conforme

    assert signataire_conforme('CN="Outils, Inc.", O="Outils, Inc.", C=US', "Outils, Inc.")
    assert signataire_conforme('CN="Les ""Bons"" Outils", C=US', 'Les "Bons" Outils')


@pytest.mark.parametrize("signataire,contenu,etat", [
    ("CN=Éditeur Officiel, C=FR", None, "INSTALLE"), ("CN=Inconnu", None, "REFUSE"), (None, None, "REFUSE"),
    ("CN=Éditeur Officiel, C=FR", b"autre chose", "REFUSE")])
def test_fichier_refuse_vraiment_efface(tmp_path, signataire, contenu, etat):
    from gpu_tuner.installation.gestionnaire import Etat
    from tests.test_installation import FausseSignature, FauxTelechargeur, gestionnaire, outil

    t = FauxTelechargeur({"https://ed.example/outil.exe": contenu} if contenu else {})
    g, ex = gestionnaire(tmp_path, [outil(signataire="Éditeur Officiel")], t=t, sig=FausseSignature(signataire))
    ligne = g.installer({"outil"}, accord=True).par_id("outil")
    assert ligne.etat == Etat[etat] and bool(ex.installes) == (etat == "INSTALLE")
    if etat == "REFUSE":
        assert [p for p in tmp_path.rglob("*") if p.is_file()] == []  # « le fichier a été supprimé »


@pytest.mark.parametrize("archive_bonne,programme_bon", [(True, True), (True, False), (False, True)])
def test_archive_et_programme_verifies_tous_les_deux(tmp_path, archive_bonne, programme_bon):
    import hashlib
    import io
    import zipfile

    from gpu_tuner.installation.gestionnaire import Etat
    from tests.test_installation import FauxTelechargeur, gestionnaire, outil

    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("../dehors.exe", b"programme")  # ignoré, sans empêcher de trouver le suivant
        z.writestr("lisezmoi.txt", b"bonjour")
        z.writestr("dossier/programme.exe", b"programme" if programme_bon else b"modifie")
    brut = tampon.getvalue()
    o = outil(sha256=hashlib.sha256(brut if archive_bonne else b"").hexdigest(),
              sha256_programme=hashlib.sha256(b"programme").hexdigest())
    g, ex = gestionnaire(tmp_path, [o], t=FauxTelechargeur({"https://ed.example/outil.exe": brut}))
    etat = g.installer({"outil"}, accord=True).par_id("outil").etat
    bon = archive_bonne and programme_bon
    assert etat == (Etat.INSTALLE if bon else Etat.REFUSE)
    assert [n for n, _ in ex.installes] == (["programme.exe"] if bon else [])
    assert not (tmp_path.parent / "dehors.exe").exists()


def test_registre_des_outils_installes_apres_une_desinstallation(tmp_path):
    from tests.test_installation import gestionnaire, outil

    g, ex = gestionnaire(tmp_path, [outil(), outil(id="autre")])
    g.installer({"outil", "autre"}, accord=True)
    assert g.desinstaller(garder={"autre"}) == ["outil"] and ex.retires == ["outil"]
    assert g.installes_par_nous() == ["autre"] and [o.id for o in g.desinstallables()] == ["autre"]


def test_adresse_de_l_editeur():
    from gpu_tuner.installation.manifeste import domaine_autorise

    domaines = ["github.com/Autre", "github.com/Compte", "ed.example"]
    assert domaine_autorise("https://github.com/compte/outil/x.zip", domaines)  # la 2e entrée du même site compte
    assert domaine_autorise("https://ed.example:443/x", domaines)
    for mauvaise in ("https://ed.example:444/x", "http://ed.example/x", "https://moi@ed.example/x",
                     "https://:mdp@ed.example/x", "https:///x", "https://ed.example.evil/x", "https://evil-ed.example/x"):
        assert domaine_autorise(mauvaise, domaines) is False


def test_manifeste_verifie_au_chargement(tmp_path):
    from gpu_tuner.installation.manifeste import CHEMIN_DEFAUT, ManifesteInvalide, charger

    texte = CHEMIN_DEFAUT.read_text(encoding="utf-8")
    assert charger()
    f = tmp_path / "outils.toml"
    f.write_text(texte + '\n[[outil]]\nid = "miroir"\nnom = "x"\nrole = "x"\nediteur = "x"\nlicence = "x"\n'
                 'url_licence = "https://ed.example/l"\nfacultatif = true\nrequis_pour = []\nversion = "1"\n'
                 'source = "url:https://miroir.example/x.exe"\ndomaines_editeur = ["ed.example"]\n'
                 'sha256 = ""\nsignataire = ""\n', encoding="utf-8")
    with pytest.raises(ManifesteInvalide, match="miroir"):
        charger(f)


class _Reponse:
    """Une réponse d'Internet qui se coupe après le premier morceau."""

    headers = {"Content-Length": "100"}

    def __init__(self, *morceaux):
        self.morceaux = list(morceaux)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def read1(self, taille):
        m = self.morceaux.pop(0)
        if isinstance(m, Exception):
            raise m
        return m


def test_connexion_coupee_au_milieu(tmp_path, monkeypatch):
    from gpu_tuner.installation import reseau
    from gpu_tuner.installation.gestionnaire import HorsLigne

    for suite in (ConnectionResetError("coupée"), TimeoutError("trop long"), b""):
        monkeypatch.setattr(reseau, "_ouvrir", lambda *a, suite=suite, **k: _Reponse(b"debut", suite))
        with pytest.raises(HorsLigne):
            reseau.TelechargeurHttps().telecharger("https://ed.example/x", tmp_path / "x")


def test_outil_reinstalle_sans_melange_avec_l_ancien(tmp_path, monkeypatch):
    import zipfile

    from gpu_tuner.installation import reseau

    archive = tmp_path / "outil.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("bin/outil.exe", b"nouveau")
    ex = reseau.ExecuteurOutils(tmp_path / "outils")
    ancien = tmp_path / "outils" / "outil" / "bin" / "ancien.dll"
    ancien.parent.mkdir(parents=True)
    ancien.write_bytes(b"ancien")
    assert ex.installer(archive, []) == 0
    assert not ancien.exists() and (tmp_path / "outils" / "outil" / "bin" / "outil.exe").read_bytes() == b"nouveau"

    def plein(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(reseau, "decompresser", plein)
    with pytest.raises(OSError, match="No space"):  # jamais « installé » quand le disque est plein
        ex.installer(archive, [])
    assert not (tmp_path / "outils" / "outil").exists()


def test_garde_sans_memoire_des_ecritures():
    """Une recherche de plusieurs heures ne doit rien accumuler dans la garde (ses écritures sont dans le journal)."""
    carte, pilote, garde = environnement("nvidia", 1)
    avant = {k: v for k, v in vars(garde).items() if isinstance(v, list | dict | set)}
    assert avant == {} and isinstance(garde, Garde) and not dataclasses.is_dataclass(garde)
