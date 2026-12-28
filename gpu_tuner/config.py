"""Seuils et paramètres chiffrés de SPEC.md, réunis en un seul endroit."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .modeles import Duree, Marque, Mode

# §10.1 variation normale : T = max(1 %, 2 × coefficient de variation)
T_MIN = 0.01
# §10.2 score anormalement bas : < attendu − max(5 %, 3 T)
BAISSE_ANORMALE_MIN = 0.05
# §10.3 non concluant : au plus 2 nouveaux essais
ESSAIS_NON_CONCLUANTS_MAX = 2
# §10.3 point non atteint NVIDIA : médiane < visée − 15 MHz
TOLERANCE_POINT_MHZ = 15
# AMD : ≥ 95 % de la fréquence visée pendant au moins 20 % du temps léger
AMD_FRACTION_FREQ = 0.95
AMD_FRACTION_TEMPS = 0.20
# §10.3 bridage : > 25 % des mesures bridées = mesure de score non concluante
FRACTION_BRIDEE_MAX = 0.25
# Modes 2 et 3 : charge lourde courte (préchauffage, chaleur, watts) ; elle bride la carte loin du point
# éprouvé par un undervolt (94 % de mesures bridées sous FurMark sur le PC de test, partie 5).
LOURDE_UV_S = 60.0
# Mode 3 : le plafond ne descend jamais sous cette part de la fréquence d'origine. Garde-fou : perdre 2 % de score demande
# 2 à 5 % de fréquence ; un score qui ne bougerait pas (test bridé par autre chose que la carte) mènerait à 300 MHz.
PLAFOND_UV_MIN = 0.75
# Validation longue : une charge finie avant sa durée est relancée (« en boucle »), sauf si elle n'a presque pas tourné.
PASSAGE_MIN_S = 5.0
# §10.3 capteurs : > 10 % de mesures manquantes = non concluant ; 5 s muets = arrêt
FRACTION_MUETTE_MAX = 0.10
CAPTEURS_MUETS_S = 5.0
# Après un plantage du pilote, Windows le redémarre en quelques secondes : la carte répond par des erreurs pendant ce
# temps. On la réinterroge (et on retente la remise de l'origine) avant de déclarer une panne.
CARTE_ESSAIS, CARTE_PAUSE_S = 10, 1.0
RESTAURATION_ESSAIS, RESTAURATION_PAUSE_S = 5, 2.0
# §10.2 dépassement de température pendant 3 s
DEPASSEMENT_TEMP_S = 3.0
# §10.2 blocage : aucune progression pendant 60 s, ou durée > 1,5 × prévue + 60 s
BLOCAGE_S = 60.0
# §9.1 série de mesures valable si la température reste à ± 3 °C
DERIVE_TEMP_MAX = 3.0
# §9.3 autre processus > 5 % du GPU pendant > 5 s
AUTRE_PROCESSUS_PCT = 5.0
AUTRE_PROCESSUS_S = 5.0
# Une température sous 5 °C est impossible pour un GPU allumé : capteur muet (certains pilotes renvoient 0)
TEMP_PLAUSIBLE_MIN = 5.0
# §12.5 surveillant : sans signal de vie pendant 10 s
SURVEILLANT_DELAI_S = 10.0
# §12.5 surveillant : sa propre limite de température (au-dessus du seuil du moteur, en dernier recours)
SURVEILLANT_MARGE_TEMP = 5.0
# §8.3 échec de la validation longue : recul d'un pas fin, au plus 3 fois
RECULS_VALIDATION_MAX = 3
# Mode 1 : trop chaud en validation avec la limite de puissance relevée → limite rapprochée de l'origine
RECULS_PUISSANCE_MAX = 3
# Capteurs relevés au moins une fois par seconde avec un vrai outil (en simulation : pas plus long)
PAS_ECHANTILLON_S = 1.0
# §7 mode 2 « même chaleur » : consommation moyenne en charge de score au plus celle d'origine + 3 %
TOLERANCE_PUISSANCE_MODE2 = 0.03
# §7 mode 1 : limite de puissance relevée au maximum autorisé par le fabricant (borné par la plage du pilote)
PUISSANCE_MAX_FABRICANT = 10_000

# §8.3 marges (NVIDIA réduites le 20/12/2026 à la demande de l'utilisateur : 1 pas de 15 MHz sur le cœur,
# 50 MHz mesurés sur la VRAM ; la validation longue qui suit recule d'elle-même si c'est trop juste)
MARGES = {
    Marque.NVIDIA: {"gpu_mhz": 15, "vram_mhz_mesures": 50},
    Marque.AMD: {"gpu_mhz": 20, "vram_mhz": 20, "tension_mv": 10},
}

# §8.4 durées (secondes de charge). « repetitions » : essais de la montée ; « repetitions_fin » : tous les autres.
# Rapide : seules la montée et la validation sont plus courtes. Autour de la limite, essais aussi longs qu'en normale
# (demande de l'utilisateur, 22/12/2026) : la validation échoue moins souvent, donc peu de temps perdu.
DUREES = {
    Duree.RAPIDE: {"gros": 120, "fin": 360, "repetitions": 2, "repetitions_fin": 3, "validation": 20 * 60},
    Duree.NORMALE: {"gros": 240, "fin": 360, "repetitions": 3, "repetitions_fin": 3, "validation": 60 * 60},
    Duree.APPROFONDIE: {"gros": 480, "fin": 720, "repetitions": 5, "repetitions_fin": 5, "validation": 180 * 60},
}


@dataclass
class Temperatures:
    """§10.4, profil « standard »."""

    gpu: float = 83.0
    point_chaud: float = 100.0
    memoire_min: float = 100.0  # le seuil réel s'adapte à la carte (voir seuil_memoire)


def seuil_gpu(temps: Temperatures, limite_constructeur: int | None) -> float:
    """La plus basse : 83 °C, la limite du constructeur (si la carte la donne), celle demandée par l'utilisateur."""
    return min(temps.gpu, Temperatures.gpu, limite_constructeur if limite_constructeur is not None else math.inf)


def seuil_memoire(temps: Temperatures, max_origine: float | None, limite_constructeur: int | None) -> float:
    """§10.4 : max(100 °C, max à l'origine + 5 °C), sans dépasser limite constructeur − 5 °C."""
    s = temps.memoire_min
    if max_origine is not None:
        s = max(s, max_origine + 5.0)
    if limite_constructeur is not None:
        s = min(s, limite_constructeur - 5.0)
    return s


@dataclass
class Options:
    mode: Mode = Mode.OC_UV
    duree: Duree = Duree.NORMALE
    temperatures: Temperatures = field(default_factory=Temperatures)
    perte_max: float = 0.02  # mode 3
    # Mode 1 seulement : None = maximum du fabricant ; N = au plus +N % ; 0 = limite d'origine.
    # Modes 2 et 3 : toujours la limite d'origine (même chaleur / moins de chaleur).
    autoriser_puissance_pct: int | None = None
    vram: bool | None = None  # None = valeur par défaut du mode
    outils: tuple[str, ...] | None = None  # None = tous les outils disponibles
    bornes_utilisateur: dict[str, tuple[int, int]] = field(default_factory=dict)
    ia: bool = False
    # Revalidation seule (après une mise à jour du pilote, SPEC.md §15 bis) : ce réglage déjà validé repasse
    # la validation longue et la mesure, sans nouvelle recherche ni nouvelle marge.
    revalider: dict[str, int] | None = None
    # Décalage GPU stable chez d'autres joueurs avec la même carte (systeme/communaute.py) : d'où partent les essais,
    # pour en faire moins. Jamais appliqué sans essai, jamais au-delà des bornes.
    depart_gpu: int | None = None

    def limites(self) -> dict[str, float | bool | None]:
        """Ce que l'utilisateur a choisi en plus du mode et de la durée, gardé au début du journal."""
        return {"temp_gpu": self.temperatures.gpu, "perte_max": self.perte_max,
                "puissance_pct": self.autoriser_puissance_pct, "vram": self.vram}

    def reprendre_limites(self, notees: object) -> None:
        """Reprise : les choix du départ valent toujours, sauf ceux refaits aujourd'hui. Valeur absente (journal d'une
        ancienne version) ou abîmée : celle d'aujourd'hui."""
        if not isinstance(notees, dict):
            return
        defaut, d = Options(), notees
        t, perte, watts, vram = (d.get(k) for k in ("temp_gpu", "perte_max", "puissance_pct", "vram"))
        if self.temperatures.gpu == defaut.temperatures.gpu and type(t) in (int, float) and 0 < t < math.inf:
            self.temperatures.gpu = float(t)
        if self.perte_max == defaut.perte_max and type(perte) in (int, float) and 0 <= perte < 1:
            self.perte_max = float(perte)
        if self.autoriser_puissance_pct is None and type(watts) is int:
            self.autoriser_puissance_pct = watts
        if self.vram is None and type(vram) is bool:
            self.vram = vram

    def puissance_pct(self) -> int:
        """Hausse permise de la limite de puissance pour ce mode (en %, bornée ensuite par le pilote)."""
        if self.mode != Mode.OC:
            return 0
        if self.autoriser_puissance_pct is None:
            return PUISSANCE_MAX_FABRICANT
        return max(0, self.autoriser_puissance_pct)

    def vram_active(self) -> bool:
        if self.vram is not None:
            return self.vram and self.mode != Mode.UV
        return self.mode == Mode.OC
