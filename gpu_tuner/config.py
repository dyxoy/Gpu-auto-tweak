"""Seuils et paramètres chiffrés de SPEC.md, réunis en un seul endroit."""

from __future__ import annotations

from dataclasses import dataclass, field

from .modeles import Duree, Marque, Mode

# §10.1 variation normale : T = max(1 %, 2 × coefficient de variation)
T_MIN = 0.01
# §10.2 score anormalement bas : < attendu − max(5 %, 3 T)
BAISSE_ANORMALE_MIN = 0.05
# §10.3 non concluant : au plus 2 nouveaux essais
ESSAIS_NON_CONCLUANTS_MAX = 2
# Un test dérangé (autre application ouverte…) est refait tout de suite, seul : les autres tests de l'essai restent acquis.
# Au-delà de ce nombre de fois de suite, la recherche se met en pause.
REFAIRE_CHARGE_MAX = 8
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
# Mode 3 (demande de l'utilisateur, 29/12/2026) : fréquence d'origine gardée, seule la tension baisse. « Mêmes performances »
# se juge sur des moyennes de 5 passages, à la moitié de la variation normale près (0,5 % sur une carte régulière).
PASSAGES_UV = 5
# Tous les modes (demande de l'utilisateur, 30/12/2026) : un gain ou une perte ne se juge que sur la moyenne d'au moins 3
# passages du même benchmark, au même réglage et à température stable. Passages ajoutés au plus quand il en manque.
PASSAGES_MIN = 3
PASSAGES_EN_PLUS = 2
# Point le plus chaud de la puce : au-delà de cet écart avec la température de la carte, en charge lourde, la pâte
# thermique est à regarder (demande de l'utilisateur, 01/01/2027).
ECART_POINT_CHAUD_C = 30.0
# Avant les tests de performance de la fin (tous, si la case est cochée : `Options.refroidir`), et avant chaque étape des
# tests des ventilateurs (demandes de l'utilisateur, 01/01/2027) : ventilateurs à fond jusqu'à cette température, pour
# que tous partent d'une carte aussi froide. Pièce chaude : on n'attend pas plus quand elle n'a pas perdu 1 °C en
# `REFROIDIR_PALIER_S`.
REFROIDIE_C = 40.0
REFROIDIR_PALIER_S, REFROIDIR_MAX_S = 10.0, 120.0
# Mesure finale du mode 3 : comparée à la carte aux réglages d'origine, remesurée si la dernière mesure est plus ancienne.
FRAICHEUR_ORIGINE_S = 900.0
# Réglages du mode 3 trouvés avant ce changement (jusqu'à 2 % de moins) : une revalidation les accepte encore.
PERTE_REVALIDATION = 0.02
# Mode 3 avec une perte permise (--perte-max) : le plafond ne descend jamais sous cette part de la fréquence d'origine.
# Garde-fou : perdre 2 % de score demande 2 à 5 % de fréquence ; un score qui ne bougerait pas (test bridé par autre chose que la carte) mènerait à 300 MHz.
PLAFOND_UV_MIN = 0.75
# Validation longue : une charge finie avant sa durée est relancée (« en boucle »), sauf si elle n'a presque pas tourné.
PASSAGE_MIN_S = 5.0
# §10.3 capteurs : > 10 % de mesures manquantes = non concluant ; 5 s muets = arrêt
FRACTION_MUETTE_MAX = 0.10
CAPTEURS_MUETS_S = 5.0
# Après un plantage du pilote, Windows le redémarre en quelques secondes : la carte répond par des erreurs pendant ce
# temps. On la réinterroge (et on retente la remise de l'origine) avant de déclarer une panne.
CARTE_ESSAIS, CARTE_PAUSE_S = 10, 1.0
# Deux minutes d'essais, connexion rouverte à chaque fois (RTX 5070, 30/12/2026 : 5 essais en 8 s sur l'ancienne connexion
# ne suffisaient pas). Le dernier passage, juste après un échec complet, est plus court.
RESTAURATION_ESSAIS, RESTAURATION_PAUSE_S = 40, 3.0
RESTAURATION_DERNIERS = 5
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
# §8.3 échec de la validation longue : 3 reculs d'un pas fin, puis des reculs qui doublent, jusqu'au réglage le plus doux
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

# Montée de la mémoire : essai court, comme la montée du cœur. La limite trouvée passe toujours l'essai long (« vram »).
PHASE_VRAM_COURTE = "vram_courte"
CHAUFFE_REPRISE_S, LEGERE_REPRISE_S = 120.0, 60.0  # autour des tests qui restent d'un test long interrompu par une pause

# §8.4 durées (secondes de charge). « repetitions » : essais de la montée ; « repetitions_fin » : tous les autres.
# Rapide : seules la montée et la validation sont plus courtes. Autour de la limite, essais aussi longs qu'en normale
# (demande de l'utilisateur, 22/12/2026) : la validation échoue moins souvent, donc peu de temps perdu.
DUREES = {
    Duree.RAPIDE: {"gros": 120, "fin": 360, "repetitions": 3, "repetitions_fin": 3, "validation": 20 * 60},
    Duree.NORMALE: {"gros": 240, "fin": 360, "repetitions": 3, "repetitions_fin": 3, "validation": 60 * 60},
    Duree.APPROFONDIE: {"gros": 480, "fin": 720, "repetitions": 5, "repetitions_fin": 5, "validation": 180 * 60},
}


@dataclass
class Temperatures:
    """§10.4, profil « standard »."""

    # 83 °C jusqu'au 29/12/2026 : à 82 °C dès l'origine, la RTX 5070 de l'utilisateur ne pouvait plus rien chercher.
    gpu: float = 90.0
    point_chaud: float = 100.0  # AMD seulement (`Capacites.point_chaud_indicatif`)
    memoire_min: float = 100.0  # le seuil réel s'adapte à la carte (voir seuil_memoire)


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
    # Mode 3 : 0 = fréquence d'origine gardée. Au-dessus (seulement si l'utilisateur le demande), la fréquence peut baisser
    # tant que la perte de score reste sous cette part.
    perte_max: float = 0.0
    # Mode 1 seulement : None = maximum du fabricant ; N = au plus +N % ; 0 = limite d'origine.
    # Modes 2 et 3 : toujours la limite d'origine (même chaleur / moins de chaleur).
    autoriser_puissance_pct: int | None = None
    # Mode 1 seulement, case « Undervolting » : essayé en plus, gardé seulement si la carte va plus vite.
    undervolting: bool = False
    vram: bool | None = None  # None = valeur par défaut du mode
    # Mode 1 seulement, case « Cœur (GPU) ». False : le cœur ne dépasse pas sa fréquence d'origine, et la limite de
    # puissance n'est pas relevée ; restent la mémoire et l'undervolting, selon les autres cases.
    coeur: bool = True
    # Case « Refroidir la carte avant chaque test » : ventilateurs à fond avant chaque score, du premier au dernier.
    # Décochée : seulement à la fin, pour comparer le réglage trouvé à l'origine (`Session._origine_fraiche`).
    # None : pas de choix ; une recherche reprise continue alors comme elle était (reprise automatique après un plantage).
    refroidir: bool | None = None
    outils: tuple[str, ...] | None = None  # None = tous les outils disponibles
    bornes_utilisateur: dict[str, tuple[int, int]] = field(default_factory=dict)
    ia: bool = False
    # Revalidation seule (après une mise à jour du pilote, SPEC.md §15 bis) : ce réglage déjà validé repasse
    # la validation longue et la mesure, sans nouvelle recherche ni nouvelle marge.
    revalider: dict[str, int] | None = None
    # Décalage GPU stable chez d'autres joueurs avec la même carte (systeme/communaute.py) : d'où partent les essais,
    # pour en faire moins. Jamais appliqué sans essai, jamais au-delà des bornes.
    depart_gpu: int | None = None

    def puissance_pct(self) -> int:
        """Hausse permise de la limite de puissance pour ce mode (en %, bornée ensuite par le pilote)."""
        if self.mode != Mode.OC or not self.coeur_actif():
            return 0
        if self.autoriser_puissance_pct is None:
            return PUISSANCE_MAX_FABRICANT
        return max(0, self.autoriser_puissance_pct)

    def undervolting_permis(self) -> bool:
        """Mode 1 : un réglage à tension plus basse est permis. (Revalidation : il a pu être trouvé avec la case.)"""
        return self.mode == Mode.OC and (self.undervolting or self.revalider is not None)

    def coeur_actif(self) -> bool:
        return self.coeur or self.mode != Mode.OC or self.revalider is not None

    def undervolting_seul(self) -> bool:
        """Mode 1 sans le cœur, avec l'undervolting : la tension baisse à fréquence égale, comme dans le mode 3."""
        return self.undervolting and not self.coeur_actif()

    def sans_perte(self) -> bool:
        """Le but est de garder les performances d'origine : une petite perte se cherche avec des mesures plus précises."""
        return self.mode == Mode.UV or self.undervolting_seul()

    def vram_active(self) -> bool:
        if self.vram is not None:
            return self.vram and self.mode != Mode.UV
        return self.mode == Mode.OC
