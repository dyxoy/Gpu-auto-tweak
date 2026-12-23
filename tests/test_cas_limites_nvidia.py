"""Pilote NVIDIA, refus par refus : ce qui n'a pas pu être remis à l'origine doit toujours être dit.

Beaucoup de ces tests viennent d'erreurs volontaires dans le code qu'aucun autre test ne voyait. La bibliothèque est
imitée (`NvmlSimule`) : aucune vraie carte.
"""

from __future__ import annotations

import pytest

from gpu_tuner.materiel.base import ErreurPilote
from gpu_tuner.materiel.nvidia_nvml import CODES_PASSAGERS, PiloteNvml
from gpu_tuner.materiel.simulation import creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NVMLError, NvmlSimule
from gpu_tuner.modeles import Reglage
from gpu_tuner.securite.bornes import bornes_application
from gpu_tuner.securite.garde import Garde

PAS_PRIS_EN_CHARGE, PAS_LE_DROIT, INCONNU = 3, 4, 999
LIMITE = ("nvmlDeviceGetPowerManagementLimitConstraints", "nvmlDeviceGetPowerManagementDefaultLimit",
          "nvmlDeviceGetPowerManagementLimit")
POSER_LIMITE, ENLEVER_PLAFOND = "nvmlDeviceSetPowerManagementLimit", "nvmlDeviceResetGpuLockedClocks"


def refuse(n, fonction, code):
    def appel(*a):
        raise NVMLError(code)
    setattr(n, fonction, appel)


@pytest.fixture
def banc():
    """Une RTX 50 imitée, son pilote et sa garde : `banc(portable=…, cap="…", …)`."""
    def creer(portable=False, nom=None):
        carte = creer_scenario("nvidia-rtx50", 1)
        if nom:
            carte.nom = nom
        n = NvmlSimule([carte])
        p = PiloteNvml(n, 0, portable=portable)
        return carte, n, p
    return creer


def garde_de(p):
    origine = Reglage({k: pl.defaut for k, pl in p.plages().items()})
    return Garde(p, bornes_application(p.marque, "personnalise", p.plages(), origine), None,
                 non_relisibles=("plafond_gpu_mhz",))


# ---------------------------------------------------------------- origine : rien n'est caché
@pytest.mark.parametrize("code,remise", [(PAS_PRIS_EN_CHARGE, False), (INCONNU, False)])
def test_plafond_qui_refuse_de_partir(banc, code, remise):
    """NVML ne relit pas le plafond : si la carte refuse de l'enlever, seule cette erreur le dit."""
    carte, n, p = banc()
    g = garde_de(p)
    assert g.appliquer(g.origine.avec(decalage_gpu_mhz=150, plafond_gpu_mhz=2400)).conforme
    refuse(n, ENLEVER_PLAFOND, code)
    assert g.restaurer("test") == remise and carte.reglage["plafond_gpu_mhz"] == 2400
    assert carte.reglage["decalage_gpu_mhz"] == 0  # le reste est remis quand même
    with pytest.raises(ErreurPilote, match="plafond_gpu_mhz"):
        p.restaurer_origine(g._jeton, g.origine)


def test_carte_sans_plafond_possible(banc):
    """Une carte qui ne sait pas plafonner sa fréquence n'a rien à enlever : pas une erreur."""
    _, n, p = banc()
    g = garde_de(p)
    refuse(n, ENLEVER_PLAFOND, PAS_PRIS_EN_CHARGE)
    assert g.restaurer("test")


@pytest.mark.parametrize("deja_acceptee,code,remise", [
    (False, PAS_PRIS_EN_CHARGE, True), (False, PAS_LE_DROIT, True), (False, INCONNU, False), (True, PAS_LE_DROIT, False),
    (True, PAS_PRIS_EN_CHARGE, False)])
def test_limite_de_puissance_refusee_a_la_remise(banc, deja_acceptee, code, remise):
    """Une carte qui n'a jamais accepté d'autre limite n'a rien à remettre. Une carte qui en a accepté une, si : le refus
    est un échec, il doit être dit."""
    carte, n, p = banc()
    g = garde_de(p)
    if deja_acceptee:
        assert g.appliquer(g.origine.avec(limite_puissance_w=g.origine["limite_puissance_w"] - 20)).conforme
    refuse(n, POSER_LIMITE, code)
    assert g.restaurer("test") == remise
    if remise:  # désormais tenue pour non réglable : elle garde sa valeur, et la carte n'est plus sollicitée
        c = p.capacites().parametres["limite_puissance_w"]
        assert not c.disponible and "ne laisse pas régler" in c.explication
        assert p.lire_reglage() == g.origine and p.plages()["limite_puissance_w"].min == g.origine["limite_puissance_w"]
        assert p.plages()["limite_puissance_w"].max == g.origine["limite_puissance_w"]


def test_refus_sur_un_decalage_et_sur_la_puissance(banc):
    """Tout est refusé : c'est un manque de droits, pas une carte sans limite de puissance."""
    _, n, p = banc()
    g = garde_de(p)
    refuse(n, "_nvmlCheckReturn", PAS_LE_DROIT)
    refuse(n, POSER_LIMITE, PAS_LE_DROIT)
    with pytest.raises(ErreurPilote) as e:
        p.restaurer_origine(g._jeton, g.origine)
    assert all(x in str(e.value) for x in ("decalage_gpu_mhz", "decalage_vram_mhz", "limite_puissance_w"))
    assert "limite_puissance_w" in p.capacites().parametres and p.capacites().disponible("limite_puissance_w")


def test_memoire_absente_la_puissance_est_remise_quand_meme(banc):
    carte, _, p = banc()
    g = garde_de(p)
    assert g.appliquer(g.origine.avec(limite_puissance_w=g.origine["limite_puissance_w"] - 20)).conforme
    p.capacites().parametres["decalage_vram_mhz"].disponible = False
    assert g.restaurer("test") and carte.reglage == carte.origine


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_origine_remise_par_la_garde_seulement(marque):
    p = pilote_pour(creer_scenario({"nvidia": "nvidia-rtx50", "amd": "amd"}[marque], 1))
    with pytest.raises(PermissionError):
        p.restaurer_origine(object(), p.lire_reglage())
    with pytest.raises(PermissionError):
        p.ecrire_reglage(object(), p.lire_reglage())


# ---------------------------------------------------------------- ce que la carte sait faire
@pytest.mark.parametrize("nom,portable,reconnu", [
    ("NVIDIA GeForce RTX 4060 Laptop GPU", False, True), ("NVIDIA GeForce RTX 2070 with Max-Q Design", False, True),
    ("NVIDIA GeForce RTX 5070", True, True), ("NVIDIA GeForce RTX 5070", False, False)])
def test_portable_reconnu_a_son_nom(banc, nom, portable, reconnu):
    """Sa limite de puissance est gérée par son fabricant : elle n'est jamais touchée."""
    _, _, p = banc(portable, nom)
    c = p.capacites().parametres["limite_puissance_w"]
    assert p.identifier().portable is reconnu and c.disponible is not reconnu
    assert ("fabricant" in c.explication) is reconnu


@pytest.mark.parametrize("fonction", LIMITE)
def test_limite_de_puissance_en_partie_illisible(banc, fonction):
    _, n, p = banc()
    refuse(n, fonction, PAS_PRIS_EN_CHARGE)
    assert not p.capacites().disponible("limite_puissance_w") and p.capacites().disponible("plafond_gpu_mhz")


@pytest.mark.parametrize("bornes,reglable", [((200_000, 200_000), True), ((200_001, 200_000), False), ((0, 0), False),
                                             ((0, 1000), True)])
def test_bornes_de_puissance(banc, bornes, reglable):
    _, n, p = banc()
    setattr(n, LIMITE[0], lambda h: bornes)
    assert p.capacites().disponible("limite_puissance_w") is reglable


@pytest.mark.parametrize("code,passager", [(0, False), (3, False), (4, False), (13, False), *((c, True) for c in CODES_PASSAGERS)])
def test_silences_passagers(banc, code, passager):
    """Pilote qui redémarre, carte perdue ou occupée : à redemander. Tout autre code : la carte ne sait pas faire."""
    _, _, p = banc()
    assert p._passagere(NVMLError(code)) is passager and p._passagere(ValueError("autre")) is False


def test_codes_passagers_de_la_bibliotheque():
    """Numéros de nvml.h : 1 pas initialisée, 9 pilote absent, 10 délai, 11 interruption, 15 carte perdue, 16 à
    réinitialiser, 17 système, 18 version, 19 en cours d'utilisation, 27 état inconnu, 28 et 29 pas prête."""
    assert CODES_PASSAGERS == {1, 9, 10, 11, 15, 16, 17, 18, 19, 27, 28, 29}


def test_fonctions_absentes_n_empechent_pas_les_autres(banc):
    """Vieille bibliothèque sans plafond de fréquence : la limite de puissance reste réglable."""
    carte, _, p = banc()
    carte.pannes.fonctions_absentes = ["nvmlDeviceSetGpuLockedClocks"]
    cap = p.capacites()
    assert not cap.disponible("plafond_gpu_mhz") and cap.disponible("limite_puissance_w")
    assert p.capacites() is cap  # demandées une seule fois à la carte
