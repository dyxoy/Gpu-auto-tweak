"""Marges de sécurité NVIDIA (SPEC.md §8.3), réduites le 20/12/2026 à la demande de l'utilisateur."""

from __future__ import annotations

from types import SimpleNamespace

from gpu_tuner import config
from gpu_tuner.modeles import Marque, Reglage
from gpu_tuner.strategies.nvidia import StrategieNvidia


def marges(r: Reglage, facteur: float) -> Reglage:
    faux = SimpleNamespace(s=SimpleNamespace(facteur_vram=facteur))
    return StrategieNvidia.marges(faux, r)  # type: ignore[arg-type]


def test_valeurs():
    assert config.MARGES[Marque.NVIDIA] == {"gpu_mhz": 15, "vram_mhz_mesures": 50}


def test_rtx5070_partie6():
    """Partie 6 sur le PC : cœur stable à +330 (instable à +345), mémoire stable à +700 (instable à +800) ;
    la RTX 5070 compte 2 MHz de décalage pour 1 MHz mesuré. Avec les nouvelles marges : +315 / +600."""
    dernier = Reglage(decalage_gpu_mhz=330, decalage_vram_mhz=700, limite_puissance_w=250, plafond_gpu_mhz=0)
    final = marges(dernier, facteur=0.5)
    assert final == dernier.avec(decalage_gpu_mhz=315, decalage_vram_mhz=600)


def test_jamais_negatif():
    r = Reglage(decalage_gpu_mhz=10, decalage_vram_mhz=20, limite_puissance_w=250, plafond_gpu_mhz=0)
    assert marges(r, facteur=1.0) == r.avec(decalage_gpu_mhz=0, decalage_vram_mhz=0)
