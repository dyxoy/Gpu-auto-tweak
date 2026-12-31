"""Les stratégies, sur des cartes inventées décrites par une formule : ni moteur, ni simulation, ni hasard.

La carte simulée ordinaire varie d'une mesure à l'autre : une limite décalée d'un pas n'y fait échouer aucun test. Ici,
chaque essai répond exactement ce que dit la formule, et la liste des essais demandés est vérifiée."""

from __future__ import annotations

import random
from types import SimpleNamespace

import pytest

from gpu_tuner import config
from gpu_tuner.config import Options
from gpu_tuner.modeles import Marque, Mode, Plage, Reglage, Verdict
from gpu_tuner.moteur import Reference, ResultatEssai
from gpu_tuner.strategies.amd import StrategieAmd
from gpu_tuner.strategies.base import Strategie, arrondir_bas
from gpu_tuner.strategies.nvidia import StrategieNvidia

D, P, M = "decalage_gpu_mhz", "plafond_gpu_mhz", "decalage_vram_mhz"
F, V, MA = "freq_max_gpu", "tension_gpu", "freq_max_vram"
NVIDIA = {D: Plage(-1000, 1000, 1), P: Plage(210, 3000, 15), M: Plage(-1000, 3000, 1), "limite_puissance_w": Plage(100, 200, 1)}
AMD = {F: Plage(500, 3000, 1), V: Plage(700, 1200, 1), MA: Plage(2400, 2700, 1), "limite_puissance_pct": Plage(-10, 0, 1)}


COURTE = "vram_courte"


class Essais:
    """Remplace la session du moteur. `carte(reglage)` renvoie ce qui change d'une carte sans histoire : {"stable": …,
    "score": …, "watts": …}."""

    def __init__(self, carte, mode=Mode.OC, plages=NVIDIA, origine=None, depart=None, vram=None, **ref):
        self.carte, self.faits, self.vus = carte, {}, []
        self.origine = Reglage(origine or {D: 0, P: 0, M: 0, "limite_puissance_w": 200})
        self.bornes, self.options = SimpleNamespace(plages=dict(plages)), Options(mode=mode, vram=vram)
        self.reference = Reference(**{**dict(
            scores=[100.0] * 3, score=100.0, t=0.01, puissance_w=200.0, f_score=2000.0, f_legere=2400.0,
            freq_vram_legere=None, temp_max_gpu=60.0, temp_max_memoire=None, temp_max_point_chaud=None, tension_mv=None), **ref})
        self.depart_gpu, self.facteur_vram, self.conseiller, self.historique = depart, 1.0, None, []
        self.garde = SimpleNamespace(valider=lambda r: None)
        self.observateur, self.calibrations = lambda *a: None, []

    def calibrer_vram(self, cle):
        self.calibrations.append(cle)
        return self.facteur_vram

    def essai(self, r, phase="gros", score_minimum=None):
        final = phase in ("mesure", "validation", COURTE)
        if phase == COURTE and (r.cle(), False) in self.faits:
            final = False
        cle = (r.cle(), final and phase)
        if cle in self.faits:
            return self.faits[cle]
        c = {"stable": True, "score": 100.0, "watts": 200.0, "freq": 2000.0, **self.carte(r)}
        ok = c["stable"] and (score_minimum is None or c["score"] is None or c["score"] >= score_minimum)
        self.vus.append((phase, r))
        self.faits[cle] = e = ResultatEssai(len(self.vus), r, Verdict.STABLE if ok else Verdict.INSTABLE, [], c["score"],
                                            c["watts"], freq_score=c["freq"], phase=phase)
        return e

    def valeurs(self, cle, *phases):
        return [r[cle] for p, r in self.vus if not phases or p in phases]


# ---------------------------------------------------------------- trouver une limite
def limite(s, seuil, **kw):
    vus = []

    def test(v, phase):
        vus.append((v, phase))
        return v <= seuil

    r = Strategie(s).chercher_max(lambda v: s.origine.avec(**{D: v}), 0, 75, 15, kw.pop("borne", 1000), test=test, **kw)
    return r, [v for v, _ in vus], "".join(p[0] for _, p in vus)


@pytest.mark.parametrize("seuil,depart,trouve,essais,phases", [
    (200, None, 195, [75, 150, 225, 180, 195, 210], "gggfff"),
    (195, 180, 195, [180, 210, 195], "ggf"),  # réglage d'autres joueurs : essayé en premier, puis de petits pas
    (330, 189, 330, [180, 210, 270, 345, 300, 315, 330], "ggggfff"),  # des pas qui doublent, 75 au plus ; 189 → 180
    (195, 300, 195, [300, 270, 210, 135, 165, 180, 195], "ggggfff"),  # trop haut pour cette carte : on redescend
    (10, 60, 0, [60, 30, 15], "ggf"), (14, 15, 0, [15], "g"), (15, 15, 15, [15, 45, 30], "ggf"),
    (200, 0, 195, [75, 150, 225, 180, 195, 210], "gggfff"), (200, 14, 195, [75, 150, 225, 180, 195, 210], "gggfff"),
    (5000, None, 990, [*range(75, 990, 75), 990], "g" * 14), (5000, 5000, 990, [990], "g"), (0, None, 0, [75, 30, 15], "gff")])
def test_recherche_d_une_limite(seuil, depart, trouve, essais, phases):
    assert limite(Essais(dict), seuil, depart=depart) == (trouve, essais, phases)


@pytest.mark.parametrize("graine", range(30))
def test_limite_toujours_exacte(graine):
    """Bornes, pas, départ : tirés au hasard ; la valeur trouvée est toujours la plus haute qui tient."""
    rng = random.Random(graine)
    for _ in range(50):
        debut, fin = rng.randrange(-300, 300), rng.choice([1, 5, 10, 15, 25])
        gros, borne = fin * rng.randrange(1, 8), debut + rng.randrange(0, 900)
        seuil, depart = debut + rng.randrange(0, 1000), rng.choice([None, debut + rng.randrange(-200, 1200)])
        vus = []

        def test(v, phase, vus=vus, seuil=seuil):
            vus.append(v)
            return v <= seuil

        x = Strategie(Essais(dict))
        r = x.chercher_max(lambda v: Reglage(x=v), debut, gros, fin, borne, test=test, depart=depart)
        assert r == max(v for v in range(debut, borne + 1, fin) if v <= seuil)
        assert len(set(vus)) == len(vus) and all(debut < v <= borne and (v - debut) % fin == 0 for v in vus)
        haut = [v for v in vus if v > seuil]
        assert not haut or min(haut) - r == fin  # jamais plus d'un pas au-dessus sans l'avoir vérifié


@pytest.mark.parametrize("stable,debut_stable,borne,trouve,essais", [
    (True, True, -1, 0, []), (True, False, -1, 0, [0]), (False, False, -1, None, [0]), (False, False, 100, None, [0]),
    (False, True, 14, 0, []), (True, True, 100, 90, [75, 90]), (True, False, 30, 30, [0, 30])])
def test_plage_vide_ou_depart_instable(stable, debut_stable, borne, trouve, essais):
    r, vus, _ = limite(Essais(dict), 1000 if stable else -1, borne=borne, debut_stable=debut_stable)
    assert (r, vus) == (trouve, essais)


def test_tension_la_plus_basse():
    s = Essais(lambda r: {"stable": r[V] >= 957}, plages=AMD, origine={F: 2500, V: 1100, MA: 2400, "limite_puissance_pct": 0})
    x = Strategie(s)
    assert x.chercher_min(lambda v: s.origine.avec(**{V: v}), 1100, 25, 5, 700) == 960
    assert s.valeurs(V) == [1075, 1050, 1025, 1000, 975, 950, 965, 960, 955]
    assert x.chercher_min(lambda v: s.origine.avec(**{V: v}), 900, 25, 5, 700, debut_stable=False) is None


@pytest.mark.parametrize("propose,essaye", [
    (195, 195), (165, 165), (150, 180), (225, 180), (170, 180), (True, 180), (180.0, 180), (None, 180), ("refus", 180),
    ("panne", 180)])
def test_conseil_de_l_ia_verifie(propose, essaye):
    """L'IA facultative ne choisit qu'une valeur entre les deux bornes, sur la grille, et permise par la garde."""
    s, recu = Essais(dict), []
    s.historique = [SimpleNamespace(en_dict=lambda i=i: i) for i in range(30)]

    def proposer(**kw):
        recu.append(kw)
        if propose == "panne":
            raise RuntimeError("pas d'Internet")
        return 195 if propose == "refus" else propose

    def valider(r):
        if propose == "refus" and r[D] == 195:
            raise ValueError("hors bornes")

    s.conseiller, s.garde = SimpleNamespace(proposer_valeur=proposer), SimpleNamespace(valider=valider)
    assert Strategie(s).conseil(lambda v: s.origine.avec(**{D: v}), 150, 225, 15, 180) == essaye
    assert recu == [{"bas": 150, "haut": 225, "pas": 15, "historique": list(range(10, 30))}]


@pytest.mark.parametrize("limite_w,apres", [(300, 250), (203, 201), (201, 200), (200, None), (150, None)])
def test_limite_de_puissance_rapprochee_de_l_origine(limite_w, apres):
    x = Strategie(Essais(dict))
    r = x.reculer_puissance(x.o.avec(limite_puissance_w=limite_w))
    assert (r and r["limite_puissance_w"]) == apres


@pytest.mark.parametrize("watts,origine,ok", [(206.0, 200.0, True), (206.1, 200.0, False), (None, 200.0, False),
                                              (999.0, None, True), (None, None, True)])
def test_meme_chaleur(watts, origine, ok):
    assert Strategie(Essais(dict, puissance_w=origine)).meme_chaleur(watts) is ok


@pytest.mark.parametrize("maxi,base", [(200, 200), (201, 201), (150, 200)])
def test_limite_de_puissance_des_essais(maxi, base):
    s = Essais(dict, plages={**NVIDIA, "limite_puissance_w": Plage(100, maxi, 1)})
    assert Strategie(s).base["limite_puissance_w"] == base


# ---------------------------------------------------------------- NVIDIA, mode 2
def mode2(carte, **kw):
    s = Essais(carte, Mode.OC_UV, **kw)
    x = StrategieNvidia(s)
    r = x.rechercher()
    return r and (r[D], r[P], r[M]), x.explication, s


@pytest.mark.parametrize("dmax,attendu", [(150, (150, 2400, 0)), (45, (45, 2400, 0)), (59, (45, 2400, 0)), (44, None), (0, None)])
def test_mode_2_decalage_minimal(dmax, attendu):
    """Après la marge (15 MHz), il doit rester deux pas de décalage : 45 MHz au moins."""
    r, texte, _ = mode2(lambda r: {"stable": r[D] <= dmax})
    assert r == attendu and bool(texte) == (attendu is None)
    if attendu is None:
        assert f"{dmax // 15 * 15} MHz" in texte.replace("\u00a0", " ") and "mode 3" in texte


@pytest.mark.parametrize("f_haute,plafond", [(2414.0, 2400), (2415.0, 2415), (5000.0, 3000), (100.0, 210)])
def test_mode_2_plafond_dans_les_limites_du_pilote(f_haute, plafond):
    r, _, _ = mode2(lambda r: {"stable": r[D] <= 60}, f_legere=f_haute)
    assert r == (60, plafond, 0)


def test_mode_2_trop_de_watts_plafond_redescendu():
    """200 W à l'origine, 206 W permis : le plafond le plus haut qui les respecte ET qui tient."""
    def carte(r, casse=9999):
        return {"stable": r[D] <= 100 and not (r[D] > 60 and r[P] >= casse), "watts": 200 + (r[P] - 2200) / 10}

    r, _, s = mode2(carte)
    assert r == (90, 2250, 0)  # 205 W ; un pas de 15 MHz plus haut : 206,5 W
    assert s.valeurs(P)[s.valeurs(P).index(1995):][:3] == [1995, 2055, 2115]  # part de la fréquence d'origine sous charge
    r, texte, _ = mode2(lambda r: {"stable": r[D] <= 100, "watts": 206.1})
    assert r is None and "Même avec la fréquence d'origine" in texte
    assert mode2(lambda r: {"stable": r[D] <= 100, "watts": 206.0})[0] == (90, 2400, 0)
    # Watts respectés partout sous 2 300 MHz, mais instable à partir de 2 100 : c'est la stabilité qui décide.
    r, _, _ = mode2(lambda r: {"stable": r[D] <= 100 and not (r[D] == 90 and 2100 <= r[P] < 2400),
                               "watts": 210 if r[P] > 2300 else 200})
    assert r == (90, 2085, 0)


@pytest.mark.parametrize("score,garde", [(99.0, True), (98.9, False), (None, True)])
def test_mode_2_au_moins_les_performances_d_origine(score, garde):
    r, texte, _ = mode2(lambda r: {"stable": r[D] <= 100, "score": score})
    assert (r is not None) == garde and bool(texte) != garde


# ---------------------------------------------------------------- NVIDIA, mode 3
def mode3(carte, perte=0.02, **kw):
    s = Essais(carte, Mode.UV, **kw)
    s.options.perte_max = perte
    r = StrategieNvidia(s).rechercher()
    return r and (r[D], r[P]), s


@pytest.mark.parametrize("limite,trouve,marge,plafond", [(130, 120, 105, 2400), (44, 30, 15, 2400), (29, None, None, None)])
def test_mode_3_frequence_d_origine_gardee(limite, trouve, marge, plafond):
    r, s = mode3(lambda r: {"stable": r[D] <= limite}, perte=0)
    x = StrategieNvidia(s)
    assert r == (trouve and (trouve, plafond))
    assert set(s.valeurs(P)) == {2400} and min(s.valeurs(D)) > 0  # aucun essai à une fréquence plus basse
    if r:
        assert x.marges(x._r(*r))[D] == marge
    else:
        assert x.rechercher() is None and "aucun undervolting" in x.explication


@pytest.mark.parametrize("haute,plafond", [(2400.0, 2400), (2401.0, 2415), (2399.0, 2400), (3100.0, 3000)])
def test_mode_3_plafond_jamais_sous_l_origine(haute, plafond):
    r, _ = mode3(lambda r: {"stable": r[D] <= 100}, perte=0, f_legere=haute)
    assert r == (90, plafond)


@pytest.mark.parametrize("score,d,attendu", [
    (99.5, 90, 90), (99.4, 90, 75), (None, 90, 75), (99.4, 30, 15), (99.4, 15, None), (120.0, 90, 90)])
def test_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit(score, d, attendu):
    x = StrategieNvidia(Essais(dict, Mode.UV))
    r = x.verifier_final(x._r(d, 2400), mesure(score=score))
    assert (r and (r[D], r[P])) == (attendu and (attendu, 2400))
    assert ("aucun undervolting" in x.explication) == (attendu is None)


@pytest.mark.parametrize("origine,score,attendu", [
    ({"score": 98.0}, 97.6, 90), ({"score": 98.0}, 97.5, 75), ({"score": 101.0}, 100.4, 75), ({"score": None}, 99.5, 90),
    (None, 99.5, 90)])
def test_mode_3_compare_a_l_origine_mesuree_juste_avant(origine, score, attendu):
    x = StrategieNvidia(Essais(dict, Mode.UV))
    e = mesure(score=score, origine_mesuree=origine)
    assert x.verifier_final(x._r(90, 2400), e)[D] == attendu
    assert [m for m in e.motifs if "score un peu trop bas" in m] == e.motifs and bool(e.motifs) == (attendu == 75)


@pytest.mark.parametrize("freq,d,avant,attendu", [
    (1995.0, 90, 2400, (90, 2400)), (1994.9, 90, 2400, (90, 2415)), (1985.0, 30, 2400, (30, 2415)),
    (1985.0, 15, 2400, (15, 2400)),  # rien à gagner : la tension serait celle d'origine
    (1985.0, 90, 2415, (90, 2415)),  # une seule fois
    (None, 90, 2400, (90, 2400))])
def test_mode_3_carte_qui_tourne_sous_le_plafond(freq, d, avant, attendu):
    x = StrategieNvidia(Essais(dict, Mode.UV))
    e = mesure(freq_score=freq)
    r = x.verifier_final(x._r(d, avant), e)
    assert (r[D], r[P]) == attendu
    assert bool(e.motifs) == (attendu != (d, avant))


def test_mode_3_plafond_au_maximum_de_la_carte():
    x = StrategieNvidia(Essais(dict, Mode.UV, f_legere=3000.0))
    r = x._r(90, 3000)
    assert x.verifier_final(r, mesure(freq_score=1980.0)) == r


def test_mode_3_sous_le_plafond_des_le_premier_essai():
    """La perte vient du plafond, pas de la tension : elle ne doit pas arrêter la montée."""
    def carte(r):
        return {"stable": r[D] <= 130, "freq": r[P] - 2410.0 + 2000, "score": 98.9 if r[P] == 2400 else 100.0}
    r, s = mode3(carte, perte=0)
    assert r == (120, 2415)
    assert s.valeurs(D) == [60, 60, 120, 180, 150, 135] and s.valeurs(P) == [2400] + [2415] * 5
    # Toujours trop lente un pas plus haut : la montée s'arrête, sans refaire le premier essai.
    r, s = mode3(lambda r: {"score": 98.9 if r[D] > 45 else 100.0}, perte=0)
    assert r == (45, 2400) and s.valeurs(D) == [60, 30, 45]
    # Décalage qui ne fait qu'atteindre le plafond relevé : la tension ne baisserait pas.
    r, s = mode3(lambda r: {"stable": r[D] in (15, 30) or r[P] == 2400, "freq": 1990.0}, perte=0)
    assert r is None and "aucun undervolting" in StrategieNvidia(s).explication + "aucun undervolting"
    x = StrategieNvidia(s)
    assert x.reculer(x._r(45, 2415))[D] == 30 and x.reculer(x._r(30, 2415)) is None and x.reculer(x._r(30, 2400))[D] == 15


def test_mode_3_revalider_un_reglage_d_avant():
    """Trouvé quand le mode 3 permettait 2 % de moins : une mise à jour du pilote ne doit pas le faire refuser."""
    x = StrategieNvidia(Essais(dict, Mode.UV))
    x.s.options.revalider = {}
    r = x._r(150, 2100)
    assert x.verifier_final(r, mesure(score=98.0)) is r and x.verifier_final(r, mesure(score=97.9))[P] == 2115


@pytest.mark.parametrize("carte,attendu,plafonds", [
    # Performances gardées : 98,5 points au moins (perte de 2 % permise, moins la moitié du bruit de 1 %).
    (lambda r: {"score": min(100.0, r[P] / 20)}, 1980, [1995, 1980, 1965]),
    (lambda r: {"score": 98.5 if r[P] >= 1950 else 98.4}, 1950, [1995, 1980, 1965, 1950, 1935]),
    (lambda r: {"score": 100.0 if r[P] >= 2100 else 90.0}, 2100, [*range(1995, 2101, 15)]),
    (lambda r: {"stable": r[P] != 1995}, 2010, [1995, 2010]),
    (lambda r: {"stable": r[P] >= 1980}, 1980, [1995, 1980, 1965]),
    (lambda r: {"score": 100.0 if r[P] >= 2400 else 90.0}, 2400, [*range(1995, 2401, 15)]),
    (lambda r: {"score": 90.0}, None, [*range(1995, 2401, 15)]), (lambda r: {"score": None}, None, [*range(1995, 2401, 15)]),
    (lambda r: {"stable": False}, None, [*range(1995, 2401, 15)])])
def test_mode_3_plafond_le_plus_bas_sans_perte(carte, attendu, plafonds):
    r, s = mode3(lambda r: {**carte(r), "stable": carte(r).get("stable", True) and r[D] == 0})
    assert r == (attendu and (0, attendu))
    assert [r[P] for _, r in s.vus if r[D] == 0] == plafonds


def test_mode_3_score_qui_ne_depend_pas_de_la_frequence():
    """Test bridé par autre chose que la carte : jamais sous les trois quarts de la fréquence d'origine (pas 300 MHz)."""
    r, s = mode3(lambda r: {"stable": r[D] == 0})
    assert r == (0, 1500) and min(s.valeurs(P)) == 1500 == 0.75 * 2000
    r, s = mode3(lambda r: {"stable": r[D] == 0}, f_score=2001.0)
    assert r == (0, 1515) and min(s.valeurs(P)) == 1515


def test_mode_3_plafond_jusqu_au_minimum_du_pilote():
    r, s = mode3(lambda r: {"stable": r[D] == 0}, plages={**NVIDIA, P: Plage(1935, 3000, 15)})
    assert r == (0, 1935) and min(s.valeurs(P)) == 1935
    r, s = mode3(lambda r: {"stable": r[D] == 0}, plages={**NVIDIA, P: Plage(1936, 3000, 15)})
    assert r == (0, 1950) and min(s.valeurs(P)) == 1950


@pytest.mark.parametrize("carte,decalage", [
    (lambda d: {"stable": d <= 130}, 120),
    # Trop sous-alimentée, la carte ne plante pas mais ralentit : 1 % sous le meilleur score vu plus bas, on s'arrête.
    (lambda d: {"score": 100.0 if d <= 60 else 98.9}, 60), (lambda d: {"score": 100.0 - d / 110}, 105),
    (lambda d: {"score": 100.0 if d < 60 else 102.0 if d == 60 else 100.9}, 60),
    (lambda d: {"score": 100.0 if d < 60 else 102.0 if d == 60 else 101.0}, 1000 // 15 * 15),
    (lambda d: {"score": None if d == 0 else 98.9}, 0), (lambda d: {"score": None if d else 100.0}, 990)])
def test_mode_3_decalage_tant_que_les_performances_tiennent(carte, decalage):
    r, s = mode3(lambda r: carte(r[D]) if r[P] == 1995 else {"stable": False})
    if carte(0).get("score", 1) is None:  # score illisible sans décalage : le plafond n'est pas prouvé, il monte
        assert r is None
    else:
        assert r == (decalage, 1995)


# ---------------------------------------------------------------- NVIDIA, mémoire
@pytest.mark.parametrize("vram,maxi,facteur,cherchee", [(None, 3000, 1.0, True), (False, 3000, 1.0, False),
                                                        (True, 0, 1.0, False), (True, 1, 1.0, True), (True, 3000, None, False)])
def test_memoire_cherchee_ou_non(vram, maxi, facteur, cherchee):
    s = Essais(lambda r: {"stable": r[D] <= 100}, vram=vram, plages={**NVIDIA, M: Plage(-1000, maxi, 1)})
    s.facteur_vram = facteur
    r = StrategieNvidia(s).rechercher()
    assert r[D] == 90 and bool(s.valeurs(M, "vram", COURTE)) == (cherchee and maxi >= 50)
    assert bool(s.calibrations) == (vram is not False and maxi > 0)


@pytest.mark.parametrize("facteur,pas,trouve", [(1.0, 50, 400), (2.0, 25, 400), (0.5, 100, 400), (100.0, 1, 400)])
def test_memoire_qui_corrige_ses_erreurs(facteur, pas, trouve):
    """Au-delà de 400, elle ne plante pas mais perd du temps à corriger : 1 % sous le meilleur score, c'est trop."""
    s = Essais(lambda r: {"stable": r[D] <= 100, "score": 100 + min(r[M], 400) / 100 - max(0, r[M] - 400)})
    s.facteur_vram = facteur
    x = StrategieNvidia(s)
    assert x._pas_vram() == pas
    r = x.rechercher()
    assert (r[D], r[M]) == (90, trouve + (0 if pas > 1 else 1)) and s.valeurs(M, COURTE)[0] == 5 * pas
    assert x.marges(r)[M] == r[M] - max(1, round(50 / facteur)) and x.marges(r)[D] == 75
    s.facteur_vram = None
    assert x.marges(r)[M] == r[M] - 50


def test_memoire_comparee_au_coeur_d_origine_avec_la_puissance_du_mode():
    """Limite de puissance relevée : la carte gagne déjà 5 % sans la mémoire. Une mémoire qui les perd n'est pas gardée."""
    def carte(r):
        return {"stable": r[D] <= 0, "score": 105.0 if not r[M] else 102.0}

    s = Essais(carte, plages={**NVIDIA, "limite_puissance_w": Plage(100, 220, 1)})
    r = StrategieNvidia(s).rechercher()
    assert (r[D], r[M], r["limite_puissance_w"]) == (0, 0, 220)
    assert (COURTE, s.origine.avec(limite_puissance_w=220)) in s.vus  # le score de départ est mesuré, pas supposé


# ---------------------------------------------------------------- NVIDIA, but du mode avant la validation
def mesure(**kw):
    return ResultatEssai(1, Reglage(), Verdict.STABLE, **{**dict(score=100.0, puissance_w=200.0, freq_score=2300.0), **kw})


@pytest.mark.parametrize("plafond,freq,attendu", [
    (2400, 2389.0, 2385), (2400, 2400.0, 2385), (2400, 2312.0, 2310), (2400, None, 2385), (2010, 2005.0, 1995), (2000, 2005.0, None),
    (2400, 1995.0, 1995), (2400, 1994.0, None)])
def test_mode_2_trop_de_watts_avant_la_validation(plafond, freq, attendu):
    x = StrategieNvidia(Essais(dict, Mode.OC_UV))
    r = x.verifier_final(x._r(90, plafond), mesure(puissance_w=210.0, freq_score=freq))
    assert (r and r[P]) == attendu and (r is None or r[D] == 90)


def test_mode_2_trop_de_watts_limite_basse_du_pilote():
    x = StrategieNvidia(Essais(dict, Mode.OC_UV, plages={**NVIDIA, P: Plage(2100, 3000, 15)}))
    assert x.verifier_final(x._r(90, 2115), mesure(puissance_w=210.0))[P] == 2100
    assert x.verifier_final(x._r(90, 2100), mesure(puissance_w=210.0)) is None


@pytest.mark.parametrize("score,plafond,attendu", [
    (98.0, 2100, 2100), (97.9, 2100, 2115), (None, 2100, 2115), (90.0, 2385, 2400), (90.0, 2400, None)])
def test_mode_3_plafond_releve_avant_la_validation(score, plafond, attendu):
    x = StrategieNvidia(Essais(dict, Mode.UV))
    x.s.options.perte_max = 0.02
    r = x.verifier_final(x._r(90, plafond), mesure(score=score))
    assert (r and r[P]) == attendu


def test_mode_1_garde_tel_quel():
    x = StrategieNvidia(Essais(dict))
    r = x._r(150)
    assert x.verifier_final(r, mesure(score=1.0, puissance_w=999.0)) is r


# ---------------------------------------------------------------- AMD
REPOS = {F: 2500, V: 1100, MA: 2400, "limite_puissance_pct": 0}


def amd(carte, mode, perte=0.0, **kw):
    s = Essais(carte, mode, plages=kw.pop("plages", AMD), origine=REPOS, **kw)
    s.options.perte_max = perte
    x = StrategieAmd(s)
    r = x.rechercher()
    return r and (r[F], r[V], r[MA]), x, s


@pytest.mark.parametrize("gain,stable,trouve", [
    (lambda f: 100 * f / 2500, 2743, 2740), (lambda f: 100 * f / 2500, 5000, 3000),
    # Bridée au-delà de 2 600 MHz : après deux gros pas sans gain (1 %), on ne monte plus.
    (lambda f: 100 * min(f, 2600) / 2500, 5000, 2690), (lambda f: 100.0, 5000, 2590)])
def test_amd_mode_1_frequence(gain, stable, trouve):
    r, _, s = amd(lambda r: {"stable": r[F] <= stable, "score": gain(r[F])}, Mode.OC, vram=False)
    assert r == (trouve, 1100, 2400) and not s.calibrations


@pytest.mark.parametrize("vram,maxi,trouve", [(None, 2700, 2520), (None, 2480, 2480), (None, 2400, 2400), (False, 2700, 2400)])
def test_amd_memoire(vram, maxi, trouve):
    r, _, s = amd(lambda r: {"stable": r[F] <= 2500 and r[MA] <= 2529, "score": 100 + (r[MA] - 2400) / 50}, Mode.OC, vram=vram,
                  plages={**AMD, MA: Plage(2400, maxi, 1)})
    assert r == (2500, 1100, trouve) and all(f == 2500 for f in s.valeurs(F, "vram"))


def besoin(f):
    """Tension qu'il faut pour cette fréquence : 1 000 mV à 2 500 MHz, 1 mV de plus tous les 2 MHz."""
    return 1000 + (f - 2500) / 2


def test_amd_mode_2_tension_puis_frequence():
    """La tension la plus basse à la fréquence d'origine ; la fréquence ne monte que si elle y tient encore."""
    r, _, _ = amd(lambda r: {"stable": r[V] >= besoin(r[F]), "score": 100 + (1100 - r[V]) / 20}, Mode.OC_UV)
    assert r == (2500, 1000, 2400)
    # Une carte qui tient à 1 000 mV jusqu'à 2 580 MHz. Un pas de 25 MHz n'y gagne qu'1 %, moins que le bruit de mesure :
    # la montée s'arrêtait toujours au deuxième (2 550 MHz), le gain est maintenant compté sur deux pas.
    r, _, _ = amd(lambda r: {"stable": r[V] >= 1000 and r[F] <= 2580, "score": 100 * r[F] / 2500}, Mode.OC_UV)
    assert r == (2575, 1000, 2400)  # 2 585 plante : à moins d'un pas de 10 MHz de la limite


@pytest.mark.parametrize("vmin,trouve", [(1085, False), (1086, False), (1080, True)])
def test_amd_mode_2_pas_assez_de_marge(vmin, trouve):
    r, _, _ = amd(lambda r: {"stable": r[V] >= vmin and r[F] == 2500}, Mode.OC_UV)
    assert (r is not None) == trouve


def test_amd_mode_2_meme_chaleur():
    def carte(r, w):
        return {"stable": r[V] >= 1000 and r[F] <= 2600, "score": 100 * r[F] / 2500, "watts": w(r[F])}

    assert amd(lambda r: carte(r, lambda f: 200 + (f - 2540) / 10), Mode.OC_UV)[0] == (2600, 1000, 2400)  # 206 W : permis
    assert amd(lambda r: carte(r, lambda f: 201 + (f - 2540) / 10), Mode.OC_UV)[0] == (2590, 1000, 2400)
    r, x, _ = amd(lambda r: carte(r, lambda f: 207.0), Mode.OC_UV)
    assert r is None and "Même avec la fréquence d'origine" in x.explication


@pytest.mark.parametrize("score,freq", [(98.9, 2500), (99.0, 2545)])
def test_amd_mode_2_frequence_relevee_mais_plus_lente(score, freq):
    r, _, _ = amd(lambda r: {"stable": r[V] >= 1000 and r[F] < 2550,
                             "score": 100.0 if r[F] == 2500 else score if r[F] == 2545 else 102.0}, Mode.OC_UV)
    assert r == (freq, 1000, 2400)


@pytest.mark.parametrize("score,freq", [(lambda f: 100.0, 2110), (lambda f: 100.0 if f >= 2300 else 90.0, 2300),
                                        (lambda f: 98.5 if f >= 2200 else 98.4, 2200), (lambda f: 90.0, 2500)])
def test_amd_mode_3(score, freq):
    """Plafond près de la fréquence atteinte sous charge (2 000 MHz sur 2 400), relevé tant que les performances baissent."""
    r, x, _ = amd(lambda r: {"stable": r[V] >= 1002, "score": score(r[F])}, Mode.UV, perte=0.02)
    assert r == (freq, 1005, 2400)


@pytest.mark.parametrize("vmin,trouve", [(1002, 1005), (1000, 1000), (1085, 1085), (1086, None), (1100, None)])
def test_amd_mode_3_frequence_d_origine_gardee(vmin, trouve):
    r, x, s = amd(lambda r: {"stable": r[V] >= vmin}, Mode.UV)
    assert r == (trouve and (2500, trouve, 2400)) and set(s.valeurs(F)) == {2500}
    assert ("aucun undervolting" in x.explication) == (trouve is None)


@pytest.mark.parametrize("score,v,attendu", [(99.5, 1000, 1000), (99.4, 1000, 1005), (None, 1000, 1005), (99.4, 1095, None)])
def test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit(score, v, attendu):
    x = StrategieAmd(Essais(dict, Mode.UV, plages=AMD, origine=REPOS))
    r = x.verifier_final(x._r(v=v), mesure(score=score))
    assert (r and (r[F], r[V])) == (attendu and (2500, attendu))
    assert ("aucun undervolting" in x.explication) == (attendu is None)


@pytest.mark.parametrize("mode,watts,score,f,attendu", [
    (Mode.OC_UV, 206.0, 100.0, 2550, 2550), (Mode.OC_UV, 206.1, 100.0, 2550, 2540), (Mode.OC_UV, 210.0, 100.0, 2510, 2500),
    (Mode.OC_UV, 210.0, 100.0, 2509, None), (Mode.UV, 999.0, 98.0, 2300, 2300), (Mode.UV, 200.0, 97.9, 2300, 2310),
    (Mode.UV, 200.0, None, 2300, 2310), (Mode.UV, 200.0, 90.0, 2490, 2500), (Mode.UV, 200.0, 90.0, 2491, None),
    (Mode.OC, 999.0, 1.0, 2700, 2700)])
def test_amd_but_du_mode_avant_la_validation(mode, watts, score, f, attendu):
    x = StrategieAmd(Essais(dict, mode, plages=AMD, origine=REPOS))
    x.s.options.perte_max = 0.02
    r = x.verifier_final(x._r(f=f, v=1000), mesure(puissance_w=watts, score=score))
    assert (r and r[F]) == attendu


def test_amd_marges_vers_l_origine_jamais_au_dela():
    x = StrategieAmd(Essais(dict, plages=AMD, origine=REPOS))
    mg = config.MARGES[Marque.AMD]
    r = x.marges(x._r(2700, 1000, 2600))
    assert (r[F], r[V], r[MA]) == (2700 - mg["gpu_mhz"], 1000 + mg["tension_mv"], 2600 - mg["vram_mhz"])
    assert x.marges(x._r(2501, 1099, 2401)) == x._r() and x.marges(x._r(2300, 1100, 2400))[F] == 2300


@pytest.mark.parametrize("pas,demande,attendu", [(1, 10, 10), (5, 10, 10), (25, 10, 25), (4, 10, 12), (0, 10, 10)])
def test_amd_pas_du_pilote(pas, demande, attendu):
    x = StrategieAmd(Essais(dict, plages={**AMD, F: Plage(500, 3000, pas)}, origine=REPOS))
    assert x._p(F, demande) == attendu


@pytest.mark.parametrize("v,pas,attendu", [(2414.9, 15, 2400), (2415.0, 15, 2415), (-1.0, 15, -15), (0.0, 10, 0)])
def test_arrondi_vers_le_bas(v, pas, attendu):
    assert arrondir_bas(v, pas) == attendu
