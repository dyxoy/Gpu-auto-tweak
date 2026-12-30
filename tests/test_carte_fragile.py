"""Cartes qui tiennent les essais courts mais plantent en continu, loin sous leur limite (RTX 5070 de l'utilisateur, mode 3,
29/12/2026 : quatre tests longs ratés de suite, et toute la recherche perdue sans dire pourquoi)."""

import json

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode, Verdict
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_charges_par_mode import session, strategie
from tests.verifications_sim import avec_reglage, problemes, stable_cache


def chercher(dossier, marque, graine, zone, mode=Mode.UV, perte=0.0):
    carte = creer_carte(marque, graine, zone_tardive=zone, proba_redemarrage=0.0)
    res, s = rechercher_en_simulation(carte, dossier, Options(mode=mode, duree=Duree.RAPIDE, perte_max=perte))
    return carte, res, s


@pytest.mark.parametrize(("marque", "zone"), [("nvidia", 150.0), ("amd", 45.0)])
def test_mode_3_finit_par_trouver(tmp_path, marque, zone):
    plus_de_trois = 0
    for graine in range(1, 21):
        carte, res, s = chercher(tmp_path / str(graine), marque, graine, zone, perte=0.02)
        assert res.statut == "valide", (graine, res.motif)
        assert problemes(carte, Mode.UV, res.final.en_dict(), 0.02) == [] and carte.reglage == carte.origine
        rates = [e for e in s.historique if e.phase == "validation" and not e.stable]
        assert len(rates) <= 8
        plus_de_trois += len(rates) > 3
    assert plus_de_trois  # ceux-là finissaient sans rien


@pytest.mark.parametrize(("marque", "zone"), [("nvidia", 100.0), ("nvidia", 150.0), ("amd", 45.0)])
def test_mode_3_sans_perte_trouve_ou_dit_pourquoi(tmp_path, marque, zone):
    """Fréquence d'origine gardée : une carte trop fragile n'a pas d'undervolting possible. Alors rien n'est retenu (jamais
    un réglage qui ne change rien), et c'est vrai : même le plus petit pas plante en continu, ou coûte des performances."""
    trouves = 0
    for graine in range(1, 21):
        carte, res, _ = chercher(tmp_path / str(graine), marque, graine, zone)
        assert carte.reglage == carte.origine
        if res.statut == "valide":
            trouves += 1
            assert problemes(carte, Mode.UV, res.final.en_dict()) == []
            continue
        assert res.statut == "aucun" and res.motif
        petit = ({"decalage_gpu_mhz": 15, "plafond_gpu_mhz": round(carte.params["f_max_horloge"])} if marque == "nvidia"
                 else {"tension_gpu": carte.origine["tension_gpu"] - 5})
        petit = {**carte.origine, **petit}
        avant, apres = (avec_reglage(carte, r, carte.score_vrai) for r in (carte.origine, petit))
        assert not stable_cache(carte, petit) or apres < avant * 0.995, (graine, res.motif)
    assert trouves


def test_reculs_qui_doublent(tmp_path):
    s = session(tmp_path, Mode.UV)
    x = strategie(s, score=100.0, t=0.01, puissance_w=200.0)

    def reculer(d, n):
        r = s._reculer(x, x.o.avec(decalage_gpu_mhz=d, plafond_gpu_mhz=x._plafond_origine()), False, n)
        return r and r["decalage_gpu_mhz"]

    s.origine = x.o
    assert [reculer(465, n) for n in range(1, 8)] == [450, 450, 450, 435, 405, 345, 225]
    assert reculer(60, 6) == 15 and reculer(15, 1) is None  # sans décalage, il ne resterait que l'origine
    s.options.perte_max = 0.02  # fréquence abaissée : elle seule, à la tension d'origine, est encore un réglage
    assert reculer(60, 6) == 0 and reculer(15, 1) == 0
    assert reculer(0, 1) is None
    r = s._reculer(x, x.o.avec(decalage_gpu_mhz=60), False, 6)
    assert r["decalage_gpu_mhz"] == 15  # jamais l'origine elle-même : le dernier réglage avant elle est essayé


def test_echec_meme_sans_baisser_la_tension(tmp_path, monkeypatch):
    """Rien à voir avec le réglage : un outil ou le pilote plante à chaque test long. Le dire."""
    from gpu_tuner.moteur import ResultatEssai, Session

    vrai = Session.essai

    def essai(self, reglage, phase="gros", score_minimum=None):
        if phase != "validation":
            return vrai(self, reglage, phase, score_minimum)
        r = ResultatEssai(900, reglage, Verdict.INSTABLE, ["test de jeu : plantage"], phase=phase)
        self._noter_verdict(r)
        return r

    monkeypatch.setattr(Session, "essai", essai)
    _, res, s = chercher(tmp_path, "nvidia", 3, 0.0, perte=0.02)
    assert res.statut == "aucun" and s.historique[-1].reglage["decalage_gpu_mhz"] == 0
    assert "même sans baisser la tension" in res.motif
    assert res.motif.endswith("Ce qui a fait échouer le dernier essai : test de jeu : plantage.")


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("panne", ["sans_fin", "code", "leve"])
def test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(tmp_path, monkeypatch, marque, mode, panne):
    """RTX 5070, 29/12/2026 : le jeu « échouait » à chaque test long, donc aucun mode ne pouvait finir."""
    from gpu_tuner.modeles import TypeCharge
    from gpu_tuner.moteur import OutilEnPanne, Session

    vraie, lancements = Session.executer_charge, []

    def charge(self, type_, duree_s, index_outil=0):
        if type_ != TypeCharge.JEU:
            return vraie(self, type_, duree_s, index_outil)
        lancements.append(self.pilote.lire_reglage() == self.origine)
        if panne == "leve":
            raise OutilEnPanne("fichier absent")
        c = vraie(self, type_, duree_s, index_outil)
        c.sans_fin, c.code_sortie = panne == "sans_fin", 3 if panne == "code" else 0
        return c

    monkeypatch.setattr(Session, "executer_charge", charge)
    _, res, s = chercher(tmp_path, marque, 3, 0.0, mode)
    assert res.statut == "valide", res.motif
    assert lancements == [True]  # une seule fois, aux réglages d'origine
    assert not res.charge_de_jeu and any("jeu de test ne marche pas" in a for a in res.avertissements)


def test_jeu_verifie_puis_joue_pendant_le_test_long(tmp_path):
    _, res, s = chercher(tmp_path, "nvidia", 3, 0.0)
    assert res.statut == "valide" and res.charge_de_jeu and not any("jeu de test" in a for a in res.avertissements)
    lignes = [json.loads(x) for x in (tmp_path / "essais.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["valeur"] for e in lignes if e.get("cle") == "jeu_verifie"] == [True]


def test_raison_montree_pour_une_ancienne_recherche(tmp_path):
    """Jusqu'à la v0.1.1-demo4, le journal connaissait la cause, mais l'écran ne la disait pas."""
    chercher(tmp_path, "nvidia", 3, 0.0)
    fichier = tmp_path / "essais.jsonl"
    lignes = [json.loads(x) for x in fichier.read_text(encoding="utf-8").splitlines()]
    ancien = "La validation longue a échoué après 3 reculs vers l'origine : aucun réglage n'est assez sûr."
    dernier = max(i for i, e in enumerate(lignes) if e["type"] == "verdict")
    lignes[dernier] |= {"verdict": Verdict.NON_CONCLUANT.value, "motifs": ["test de score : erreur du pilote"]}
    for e in lignes:
        if e["type"] == "resultat":
            e |= {"statut": "aucun", "final": None, "motif": ancien}

    def raison():
        fichier.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in lignes), encoding="utf-8")
        return resultats.recherche_sans_validation(tmp_path).raison

    attendu = ancien + " Ce qui a fait échouer le dernier essai : test de score : erreur du pilote."
    assert raison() == attendu
    for e in lignes:
        if e["type"] == "resultat":
            e["motif"] = attendu
    assert raison() == attendu  # jamais dite deux fois
    lignes[dernier]["motifs"] = []
    assert raison() == attendu
