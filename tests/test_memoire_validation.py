"""La mémoire vidéo, cherchée avec le cœur à l'origine, et la validation longue, faite une seule fois.

Avant (jusqu'à la démo 20) : la mémoire était essayée avec le cœur à sa limite. C'est le cœur qui plantait, la mémoire
était accusée, et une carte simulée sur deux perdait presque tout son gain de mémoire. En mode 2, un réglage qui
consommait un peu trop refaisait la validation d'une heure jusqu'à 13 fois."""

import pytest

from gpu_tuner import config, resultats
from gpu_tuner.analyse.criteres import ResultatCharge, juger, passages_compares
from gpu_tuner.config import Options
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Echantillon, Marque, Mode, TypeCharge, Verdict
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_charges_par_mode import session, strategie

COEUR = {"nvidia": ("decalage_gpu_mhz", "plafond_gpu_mhz"), "amd": ("freq_max_gpu", "tension_gpu")}
MEMOIRE = {"nvidia": "decalage_vram_mhz", "amd": "freq_max_vram"}


def chercher(dossier, marque, graine, mode=Mode.OC, duree=Duree.RAPIDE, params=None, **kw):
    carte = creer_carte(marque, graine, proba_redemarrage=0.0)
    carte.params.update(params or {})
    res, s = rechercher_en_simulation(carte, dossier / f"{marque}{graine}", Options(mode=mode, duree=duree), **kw)
    return carte, res, s


# ---------------------------------------------------------------- recherche
@pytest.mark.parametrize("mode", [Mode.OC, Mode.OC_UV])
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_memoire_cherchee_avec_le_coeur_a_l_origine(tmp_path, marque, mode):
    etapes = []
    carte = creer_carte(marque, 4, proba_redemarrage=0.0)
    res, s = rechercher_en_simulation(carte, tmp_path, Options(mode=mode, duree=Duree.RAPIDE, vram=True),
                                      observateur=lambda evt, d: etapes.append(str(d)) if evt == "etape" else None)
    assert res.statut == "valide" and any("mémoire vidéo" in e for e in etapes)
    vus = {"vram": 0, "coeur": 0}
    for e in res.historique:
        origine = [e.reglage[c] == s.origine[c] for c in COEUR[marque]]
        if e.phase in ("vram", "vram_courte"):
            assert all(origine), e.reglage
            vus["vram"] += e.reglage[MEMOIRE[marque]] != s.origine[MEMOIRE[marque]]
        elif e.phase in ("gros", "fin"):
            assert e.reglage[MEMOIRE[marque]] == s.origine[MEMOIRE[marque]]
            vus["coeur"] += not all(origine)
        elif e.phase in ("mesure", "validation"):  # les deux ensemble : mesurés, puis longuement validés
            assert e.reglage[MEMOIRE[marque]] != s.origine[MEMOIRE[marque]] and not all(origine)
    assert min(vus.values()) >= 3
    phases = [e.phase for e in res.historique if e.reglage == res.final]
    assert phases == ["mesure", "validation"]


def test_memoire_trouvee_pres_de_sa_vraie_limite(tmp_path):
    """Sur les cartes simulées 1 à 25, la mémoire finit à moins de 200 MHz de sa vraie limite (marge comprise)."""
    loin = []
    for graine in range(1, 26):
        carte, res, _ = chercher(tmp_path, "nvidia", graine)
        p = carte.params
        limite = min(p["vram_ecc"], p["vram_crash"]) * p["facteur_unite_vram"]
        ecart = limite - res.final["decalage_vram_mhz"] * p["facteur_unite_vram"]
        assert res.statut == "valide" and ecart > 0
        if ecart > 200:
            loin.append((graine, round(ecart)))
    assert not loin


@pytest.mark.parametrize("marque,tardive", [("nvidia", 120.0), ("nvidia", 300.0), ("amd", 40.0)])
def test_memoire_qui_ne_plante_qu_au_bout_de_quelques_minutes(tmp_path, marque, tardive):
    """Erreurs seulement pendant la longue validation : la mémoire recule assez, et la recherche n'est pas perdue."""
    recule = 0
    for graine in range(1, 21):
        carte, res, s = chercher(tmp_path, marque, graine, params={"penalite_ecc": 0.0, "vram_tardive": tardive})
        assert res.statut == "valide", (graine, res.motif)
        assert carte.reglage == carte.origine
        carte.reglage = res.final.en_dict()
        assert carte.erreurs_vram(tardive) == 0, "réglage final encore dans la zone des erreurs"
        recule += any(e.phase == "validation" and e.memoire for e in res.historique)
    assert recule >= 3


@pytest.mark.parametrize("graine", [2, 5])
def test_pause_pendant_la_recherche_de_la_memoire(tmp_path, graine):
    """« Appliquer ce qui est déjà trouvé » : le cœur trouvé, avec ses marges ; la mémoire seule n'est pas proposée à sa
    place. Et la reprise donne le même résultat que sans la pause."""
    sans_hasard = {"bruit": 0.0, "zone_tardive": 0.0}  # ils dépendent de l'heure, que la pause change
    _, attendu, _ = chercher(tmp_path / "sans", "nvidia", graine, params=sans_hasard)
    sessions, vus = [], []

    def observateur(evt, d):
        if evt == "essai" and d["phase"] in ("vram", "vram_courte"):
            vus.append(d["reglage"])
            if len(vus) == 3:
                sessions[-1].pause_demandee = True

    carte, res, s = chercher(tmp_path, "nvidia", graine, params=sans_hasard, sur_session=sessions.append,
                             observateur=observateur)
    dossier = tmp_path / f"nvidia{graine}"
    assert res.statut == "pause" and res.demande
    trouve = resultats.recherche_en_pause(dossier)
    coeur = max(e.reglage["decalage_gpu_mhz"] for e in res.historique if e.stable and e.phase in ("gros", "fin"))
    marge = config.MARGES[Marque.NVIDIA]["gpu_mhz"]
    assert trouve.meilleur["decalage_gpu_mhz"] == coeur - marge and trouve.meilleur["decalage_vram_mhz"] == 0
    assert all(e.reglage["decalage_gpu_mhz"] > 0 for e in trouve.etapes)

    res, _ = rechercher_en_simulation(carte, dossier, Options(mode=Mode.OC, duree=Duree.RAPIDE), reprise=True)
    assert res.statut == "valide" and res.final == attendu.final


@pytest.mark.parametrize("duree", [Duree.RAPIDE, Duree.NORMALE])
def test_memoire_qui_monte_tres_haut_en_peu_d_essais(tmp_path, duree):
    """RTX 50 : jusqu'à +3000 MHz. 15 essais longs, soit la moitié d'une recherche « rapide » qui en durait 6 h (31/12/2026)."""
    for graine in range(1, 11):
        carte = creer_carte("nvidia", graine, puissance_deja_max=True, facteur_unite_vram=1, vram_ecc=2900.0, vram_crash=3100.0)
        res, _ = rechercher_en_simulation(carte, tmp_path / str(graine), Options(mode=Mode.OC, duree=duree))
        phases = [e.phase for e in res.historique]
        assert res.statut == "valide" and 2700 <= res.final["decalage_vram_mhz"] <= 2900
        assert phases.count("vram") <= 4 and phases.count("vram_courte") <= 9
        if duree == Duree.RAPIDE:
            assert carte.t < 3 * 3600


@pytest.mark.parametrize("tardive", [100.0, 400.0])
def test_memoire_retenue_apres_un_essai_long(tmp_path, tardive):
    """Tenue pendant l'essai court, erreurs après quelques minutes : l'essai long le voit avant la validation."""
    for graine in range(1, 11):
        _, res, s = chercher(tmp_path, "nvidia", graine, params={"penalite_ecc": 0.0, "vram_tardive": tardive})
        essais = [e for e in res.historique if e.phase == "vram"]
        stables = [e.reglage["decalage_vram_mhz"] for e in essais if e.stable]
        pas = round(50 / s.facteur_vram)
        assert res.statut == "valide" and stables
        mesure = next(e for e in res.historique if e.phase == "mesure")
        assert mesure.reglage["decalage_vram_mhz"] == max(stables) - pas  # la marge


@pytest.mark.parametrize("graine", range(1, 9))
def test_coeur_qui_ne_plante_qu_a_la_longue(tmp_path, graine):
    """Comme la RTX 5070 du 31/12/2026 : le cœur tient les essais courts puis plante dans les longs, et la mémoire tient
    jusqu'au bout. Elle était perdue 5 fois sur 6."""
    carte = creer_carte("nvidia", graine, proba_redemarrage=0.0)
    carte.params.update(zone_tardive=75.0, h_haut=300.0, h_bas=320.0, vram_ecc=5000.0, vram_crash=5500.0)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC, duree=Duree.RAPIDE))
    assert res.statut == "valide" and res.final["decalage_vram_mhz"] > 0 and res.final["decalage_gpu_mhz"] > 0
    fin = [e for e in res.historique if e.reglage == res.final]
    assert [e.phase for e in fin] == ["mesure", "validation"] and all(e.stable for e in fin)


# ---------------------------------------------------------------- une seule validation longue
@pytest.mark.parametrize("mode,graines", [(Mode.OC_UV, (352, 3, 170, 309, 36)), (Mode.UV, (20, 390, 194, 72, 271))])
def test_validation_longue_jamais_refaite_pour_rien(tmp_path, mode, graines):
    """Ces cartes simulées refaisaient de 2 à 10 fois une validation réussie : trop de watts, ou score trop bas."""
    for graine in graines:
        _, res, s = chercher(tmp_path, "nvidia", graine, mode)
        validations = [e for e in res.historique if e.phase == "validation"]
        assert res.statut == "valide" and [e.stable for e in validations] == [False] * (len(validations) - 1) + [True]
        mesures = [e for e in res.historique if e.phase == "mesure"]
        final = mesures[-1]
        assert final.reglage == res.final == validations[-1].reglage
        if mode == Mode.OC_UV:
            assert final.puissance_w <= s.reference.puissance_w * (1 + config.TOLERANCE_PUISSANCE_MODE2)
        else:
            assert final.score >= s.reference.score * (1 - s.reference.t / 2)


# ---------------------------------------------------------------- reculer après un échec
def test_recul_nvidia(tmp_path):
    x = strategie(session(tmp_path, Mode.OC), score=100.0, t=0.01, puissance_w=200.0)
    x.s.facteur_vram = 2.0  # pas de 50 MHz mesurés = 25 dans l'unité du pilote

    def reculer(d, m, **kw):
        r = x.reculer(x.o.avec(decalage_gpu_mhz=d, decalage_vram_mhz=m), **kw)
        return r and (r["decalage_gpu_mhz"], r["decalage_vram_mhz"])

    assert reculer(150, 500) == (135, 475)  # on ne sait pas lequel des deux a planté : les deux
    assert reculer(150, 500, memoire=True) == (135, 375)  # le test de mémoire a vu des erreurs : un gros pas
    assert reculer(150, 500, dernier=True) == reculer(150, 500, memoire=True, dernier=True) == (135, 0)
    assert reculer(150, 20) == (135, 0) and reculer(150, 0) == (135, 0)
    assert reculer(150, -100) == (135, -100)  # mémoire ralentie à l'origine : jamais « remontée » ni baissée
    assert reculer(15, 0) == (0, 0) and reculer(10, 50) == (10, 25) and reculer(0, 0) is None is reculer(14, 0)
    x.s.facteur_vram = None
    assert reculer(150, 500) == (135, 450)
    x.s.options.mode = Mode.OC_UV  # sans décalage, le mode 2 ne gagne plus rien
    assert reculer(30, 500) == (15, 450) and not x.explication
    assert reculer(29, 500) is None and "mode 3" in x.explication


def test_recul_amd(tmp_path):
    x = strategie(session(tmp_path, Mode.OC, marque="amd"), score=100.0, t=0.01, puissance_w=200.0)
    f, v, m = (x.o[c] for c in ("freq_max_gpu", "tension_gpu", "freq_max_vram"))

    def reculer(df=0, dv=0, dm=0, **kw):
        r = x.reculer(x._r(f=f + df, v=v + dv, m=m + dm), **kw)
        return r and (r["freq_max_gpu"] - f, r["tension_gpu"] - v, r["freq_max_vram"] - m)

    pas_f, pas_v, pas_m, gros_m = x._p("freq_max_gpu", 10), x._p("tension_gpu", 5), x._p("freq_max_vram", 10), x._p(
        "freq_max_vram", 40)
    assert reculer(100, -50, 100) == (100 - pas_f, -50 + pas_v, 100 - pas_m)
    assert reculer(100, -50, 100, memoire=True) == (100 - pas_f, -50 + pas_v, 100 - gros_m)
    assert reculer(100, -50, 100, dernier=True) == (100 - pas_f, -50 + pas_v, 0)
    assert reculer(100, 0, 1) == (100 - pas_f, 0, 0) and reculer(1, -1, 100, memoire=True) == (0, 0, 100 - gros_m)
    assert reculer(pas_f, 0, 0) == (0, 0, 0)  # reste la limite de puissance relevée du mode 1
    assert reculer() is None
    x.base = x.o  # modes 2 et 3 : il ne resterait que l'origine
    assert reculer(pas_f, 0, 0) is None


# ---------------------------------------------------------------- carte qui finit de chauffer
def score(valeur, temp, n=5):
    relevés = [Echantillon(float(t), temp, 150.0, 2000.0, 1000.0) for t in range(n)]
    return ResultatCharge(TypeCharge.SCORE, "x", 60.0, termine=True, score=valeur, echantillons=relevés)


@pytest.mark.parametrize("temps,gardes", [
    ((60, 64, 65), 2), ((61, 64, 64), 3), ((60.9, 64, 64), 2), ((70, 66, 65), 2), ((60, 64, 68), 3), ((60, 70, 65, 66), 2),
    ((50, 60, 64, 65, 66), 3), ((60, 64), 2), ((60,), 1), ((None, None, None), 3), ((60, None, 65), 2), ((), 0)])
def test_premiers_passages_comptes_comme_prechauffage(temps, gardes):
    """Écart de plus de 3 °C : les premiers passages ne comptent pas. Il en faut au moins deux, sinon tous sont gardés
    (« température instable », l'essai est refait)."""
    charges = [ResultatCharge(TypeCharge.LOURDE, "x", 60.0, termine=True), *(score(100.0 + i, t) for i, t in enumerate(temps))]
    r = passages_compares(charges)
    assert [c.score for c in r] == [100.0 + i for i in range(len(temps))][len(temps) - gardes:]


def test_verdict_sur_les_passages_a_temperature_stable():
    def verdict(temps, serie_courte=True):
        j = juger(Marque.NVIDIA, [score(100.0, t) for t in temps], score_attendu=100.0, t=0.01, frequence_visee=None,
                  serie_courte=serie_courte)
        assert j.verdict == Verdict.STABLE or "température instable" in j.motifs[0]
        return j.verdict

    assert verdict((60, 64, 65)) == Verdict.STABLE
    assert verdict((60, 64)) == verdict((60, 64, 68)) == Verdict.NON_CONCLUANT
    # Longue validation : une heure de tests à tour de rôle, la température y varie normalement.
    assert verdict((60, 64, 68), serie_courte=False) == Verdict.STABLE


def test_scores_trop_bas_au_prechauffage_ne_comptent_pas():
    """Carte encore chaude de la charge lourde : son premier score, plus bas, n'accuse pas le réglage."""
    charges = [score(90.0, 80.0), score(100.0, 70.0), score(101.0, 71.0)]
    j = juger(Marque.NVIDIA, charges, score_attendu=100.0, t=0.01, frequence_visee=None)
    assert j.verdict == Verdict.STABLE
