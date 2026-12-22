"""Critère : sur 100 GPU simulés différents par marque, chacun des 3 modes donne un réglage final
sous la limite cachée, avec la marge de SPEC.md ; mode 3 : perte max respectée ; mode 2 : même
consommation, plus de performances ; mode 1 : limite de puissance au maximum, jamais au-dessus de la
plage de tension d'origine."""

import pytest

from gpu_tuner.config import Options
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.simulation import rechercher_en_simulation
from tests.verifications_sim import problemes

N = 100


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_cent_gpu_simules(tmp_path, marque, mode):
    echecs = []
    for graine in range(1, N + 1):
        carte = creer_carte(marque, graine)
        res, _ = rechercher_en_simulation(carte, tmp_path / f"{graine}", Options(mode=mode, duree=Duree.RAPIDE))
        if res.statut != "valide":
            echecs.append((graine, res.statut, res.motif))
            continue
        pb = problemes(carte, mode, res.final.en_dict())
        if pb:
            echecs.append((graine, pb))
        # Fin de recherche : aucun réglage laissé actif (le profil est enregistré à part).
        if carte.reglage != carte.origine:
            echecs.append((graine, "réglage laissé actif", carte.reglage))
    assert echecs == [], echecs[:5]


def test_peu_de_marge_explique(tmp_path):
    """Une carte presque sans marge : pas de réglage inventé, une explication claire."""
    carte = creer_carte("nvidia", 25, h_haut=35.0, h_bas=40.0)
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.OC_UV, duree=Duree.RAPIDE))
    assert res.statut == "aucun"
    assert "trop peu de marge" in res.motif and "mode 3 (undervolting)" in res.motif
    assert carte.reglage == carte.origine


@pytest.mark.parametrize("perte", [0.01, 0.02, 0.05])
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_perte_configurable_mode_3(tmp_path, marque, perte):
    for graine in range(1, 21):
        carte = creer_carte(marque, graine)
        res, _ = rechercher_en_simulation(carte, tmp_path / str(graine),
                                          Options(mode=Mode.UV, duree=Duree.RAPIDE, perte_max=perte))
        assert res.statut == "valide", (graine, res.motif)
        assert problemes(carte, Mode.UV, res.final.en_dict(), perte_max=perte) == []


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_la_validation_longue_sert_a_quelque_chose(tmp_path, marque):
    # Mode 2 : il touche à la tension sur les deux marques (en mode 1, AMD s'arrête souvent faute de gain).
    """Les GPU simulés ont une zone d'instabilité tardive : certains réglages passent les essais courts et
    ne plantent qu'en charge continue. La validation longue doit en attraper, sinon elle n'est pas testée."""
    echecs = 0
    for graine in range(1, 41):
        _, s = rechercher_en_simulation(creer_carte(marque, graine), tmp_path / str(graine),
                                        Options(mode=Mode.OC_UV, duree=Duree.RAPIDE))
        echecs += sum(1 for e in s.historique if e.phase in ("validation", "mesure") and not e.stable)
    assert echecs > 0
