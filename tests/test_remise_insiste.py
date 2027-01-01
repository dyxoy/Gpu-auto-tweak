"""« ÉCHEC de la remise des réglages d'origine » sur la RTX 5070 de l'utilisateur (30/12/2026) : le pilote venait de planter, et
le logiciel abandonnait après 5 essais en 8 secondes, toujours avec l'ancienne connexion."""

from __future__ import annotations

import pytest

from gpu_tuner import config
from gpu_tuner.config import Options
from gpu_tuner.interface.cartes import CarteReelle
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.materiel.simulation.nvml_simule import NVMLError, NvmlSimule
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_accueil import app  # noqa: F401

OPTIONS = Options(mode=Mode.OC, duree=Duree.RAPIDE)
PLANTE = dict(proba_redemarrage=0.0, proba_plantage_outil_seul=0.0)


def carte(graine=2, **pannes):
    return creer_carte("nvidia", graine, api_decalages="r555", **PLANTE, **pannes)


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("graine", [1, 2, 3])
@pytest.mark.parametrize("muet", [0, 30])
def test_ancienne_connexion_perdue_meme_resultat(tmp_path, mode, graine, muet):
    """La connexion d'avant le plantage ne répond plus jamais, et la nouvelle seulement après un long moment."""
    o, resultats = Options(mode=mode, duree=Duree.RAPIDE), []
    for i, pannes in enumerate(({}, dict(connexion_perdue_apres_plantage=True, muet_apres_plantage=muet))):
        c = carte(graine, **pannes)
        c.params.update(bruit=0.0, zone_tardive=0.0)  # ce hasard dépend de l'heure, qui change avec la panne
        res, _ = rechercher_en_simulation(c, tmp_path / str(i), o)
        assert res.origine_remise and c.reglage == c.origine, res.motif
        resultats.append((res.statut, res.final))
    assert resultats[0] == resultats[1]


def test_reouverture_malgre_la_connexion_de_la_fenetre():
    """NVML compte ses ouvertures : celle de la fenêtre, gardée pendant la recherche, empêchait toute vraie réouverture."""
    c = carte()
    n = NvmlSimule([c])
    fenetre, recherche = PiloteNvml(n), PiloteNvml(n)
    c.connexion_perdue = True
    with pytest.raises(NVMLError):
        recherche.lire_reglage()
    recherche.rouvrir()
    assert recherche.lire_reglage().en_dict() == c.reglage and n._ouvertures == 1
    fenetre.fermer()  # déjà fermée : ne prend pas l'ouverture de la recherche
    assert recherche.lire_reglage() and n._ouvertures == 1
    recherche.fermer()
    recherche.fermer()
    assert n._ouvertures == 0


def test_reouverture_impossible_puis_possible():
    c = carte()
    n = NvmlSimule([c])
    p = PiloteNvml(n)
    c.appels_muets = 2
    for _ in range(2):
        with pytest.raises(NVMLError):
            p.rouvrir()
        assert n._ouvertures == 0
    p.rouvrir()
    assert n._ouvertures == 1 and p.lire_reglage().en_dict() == c.reglage


def test_la_fenetre_rend_sa_connexion(tmp_path):
    n = NvmlSimule([carte()])
    f = CarteReelle(tmp_path)
    f._pilote = PiloteNvml(n)
    f.rendre()
    assert f._pilote is None and n._ouvertures == 0
    f.rendre()


def suivre(s, vus, casser):
    s.observateur = lambda t, d: vus.append((t, d, s.horloge.maintenant()))
    remettre = s.pilote.restaurer_origine

    def restaurer(jeton, origine):
        if casser(s):
            raise NVMLError(15)
        remettre(jeton, origine)
    s.pilote.restaurer_origine = restaurer


@pytest.mark.parametrize("ratees", [6, 30])
def test_insiste_et_le_dit(tmp_path, ratees):
    vus, reste = [], [ratees]

    def casser(s):
        if s._numero < 3 or not reste[0]:
            return False
        reste[0] -= 1
        return True
    c = carte()
    res, _ = rechercher_en_simulation(c, tmp_path, OPTIONS, sur_session=lambda s: suivre(s, vus, casser))
    assert res.statut == "valide" and res.origine_remise and not reste[0]
    assert [d for t, d, _ in vus if t == "carte_muette"] == [True] * ratees + [False]


def test_deux_minutes_puis_abandon_avec_la_raison(tmp_path):
    vus = []
    c = carte()
    res, _ = rechercher_en_simulation(c, tmp_path, OPTIONS, sur_session=lambda s: suivre(s, vus, lambda s: s._numero >= 4))
    assert res.statut == "restauration_echouee" and not res.origine_remise and res.final is None
    assert res.motif.endswith("(NVML erreur 15)") and res.motif.count("ÉCHEC") == 1
    temps = [x for t, _, x in vus if t == "carte_muette"]
    assert temps[config.RESTAURATION_ESSAIS - 2] - temps[0] == (config.RESTAURATION_ESSAIS - 2) * config.RESTAURATION_PAUSE_S
    assert len(temps) == config.RESTAURATION_ESSAIS - 1 + config.RESTAURATION_DERNIERS - 1
    assert (config.RESTAURATION_ESSAIS - 1) * config.RESTAURATION_PAUSE_S >= 110
    # Rien n'est perdu : une fois le PC redémarré, la recherche reprend. Le réglage interrompu n'est plus essayé.
    coupe = lire_journal(tmp_path / "essais.jsonl").essai_en_cours()
    c.reglage.update(c.origine)
    suite, _ = rechercher_en_simulation(c, tmp_path, OPTIONS, reprise=True, confirmer_reprise=lambda: True)
    assert suite.statut == "valide" and suite.final.en_dict() != coupe["reglage"]


def test_fenetre_dit_qu_elle_reessaie(app, tmp_path):  # noqa: F811
    from tests.test_accueil import fenetre

    f, _ = fenetre(tmp_path)
    f._evenement("etape", "Recherche à gros pas puis à pas fins")
    avant = f.etape.text()
    f._evenement("carte_muette", True)
    f._evenement("carte_muette", True)
    assert "réessaie" in f.etape.text()
    f._evenement("carte_muette", False)
    assert f.etape.text() == avant
    f.close()


def test_amd_redemande_ses_services_sans_fermer_adlx():
    from gpu_tuner.materiel.simulation import pilote_pour

    p = pilote_pour(creer_carte("amd", 1))
    avant, systeme = p.lire_reglage(), p.sys
    p.rouvrir()
    assert p.sys is systeme and p.lire_reglage() == avant
    p.fermer()
    p.rouvrir()  # rendu : rien à refaire
    assert p.gpu is None
