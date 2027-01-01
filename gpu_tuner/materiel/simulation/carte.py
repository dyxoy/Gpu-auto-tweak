"""Modèles physiques des cartes simulées (NVIDIA et AMD).

Chaque carte a :
- une **limite de stabilité cachée** (marge de décalage NVIDIA H(V), marge d'undervolting AMD Hv(f)),
  plus petite aux points hauts : un undervolt peut tenir en charge lourde (bridée par la puissance,
  donc à un point plus bas) et planter en charge légère (point le plus haut) ;
- du **bruit de mesure** sur le score ;
- une **température** qui suit la puissance ;
- une **limite de puissance** ;
- une **VRAM** dont les performances baissent (correction d'erreurs) avant de planter ;
- des **plantages** : réinitialisation du pilote (réglages remis à l'origine), plantage de l'outil seul,
  ou redémarrage du PC ;
- une **zone d'instabilité tardive** juste sous la limite : un réglage y passe les essais courts et ne
  plante qu'après plusieurs minutes de charge continue (seule la validation longue le voit) ;
- une **identité** (sous-système, BIOS vidéo, identifiant unique) propre à chaque exemplaire.

Les réglages sont exprimés dans les unités de l'API du fabricant (NVML ou ADLX).
L'état peut être sauvegardé dans un fichier, comme l'état d'un vrai pilote.
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ...fichiers import ecrire_atomique

# Facteur de charge (part de la puissance maximale demandée par une charge).
CHARGES = {"lourde": 1.0, "score": 0.97, "jeu": 0.8, "legere": 0.45, "creneaux": 0.45, "vram": 0.3,
           "repos": 0.05}
# Charges qui atteignent le point le plus haut de la courbe (fréquence la plus haute).
CHARGES_POINT_HAUT = ("legere", "creneaux", "jeu")
ECART_POINT_CHAUD_C = 12  # AMD : « hotspot », au-dessus de la température de la carte
VENTILATEUR_USINE = 48  # % : vitesse de l'automatique en charge lourde, à laquelle r_th est donnée


class RedemarrageSimule(BaseException):  # comme un arrêt du processus : rien ne l'intercepte
    """Le PC simulé a redémarré : le programme en cours « meurt »."""


@dataclass
class EvenementWindows:
    source: str
    id: int
    t: float
    niveau: str = "Erreur"


@dataclass
class Pannes:
    """Défauts injectables du pilote ou du système simulé."""

    fonctions_absentes: list[str] = field(default_factory=list)
    refus: dict[str, int] = field(default_factory=dict)  # fonction -> valeur à partir de laquelle refuser (0 = toujours)
    applique_autre: dict[str, int] = field(default_factory=dict)  # fonction -> écart ajouté à la valeur
    version_change_apres_ecritures: int = 0  # 0 = jamais
    capteurs_muets_apres_lectures: int = 0  # 0 = jamais
    outil_bloque: bool = False  # l'outil ne progresse plus
    surchauffe: bool = False  # refroidissement défaillant
    temperature_muette_apres_lectures: int = 0  # 0 = jamais ; ensuite la température lue vaut 0 (capteur muet)
    verrou_sans_effet: bool = False  # le pilote accepte le plafond de fréquence sans l'appliquer
    muet_apres_plantage: int = 0  # après un plantage du pilote, nombre d'appels NVML qui échouent (il redémarre)
    # Après un plantage du pilote, l'ancienne connexion ne répond plus jamais : NVML doit être fermé partout, puis rouvert.
    connexion_perdue_apres_plantage: bool = False
    plantage_silencieux: bool = False  # l'outil qui plante sort avec un code d'erreur, sans message de plantage
    proba_redemarrage: float = 0.05  # en cas de plantage
    proba_plantage_outil_seul: float = 0.15


@dataclass
class CarteSimulee:
    marque: str
    nom: str
    pci_id: str
    generation: str
    pilote_version: str
    vram_mo: int
    graine: int
    portable: bool = False
    prise_en_charge: bool = True
    sous_systeme: str = ""  # identifiant PCI du sous-système (fabricant de la carte)
    bios: str = ""  # version du BIOS vidéo
    uuid: str = ""  # identifiant unique de la puce
    integree: bool = False  # GPU intégré au processeur
    # --- état courant (unités de l'API) ---
    reglage: dict[str, int] = field(default_factory=dict)
    charge: str = "repos"
    temperature: float = 35.0
    t: float = 0.0
    lectures: int = 0
    ecritures: int = 0
    redemarrages: int = 0
    appels_muets: int = 0  # appels NVML qui échouent encore (pilote qui redémarre)
    connexion_perdue: bool = False
    evenements: list[dict[str, Any]] = field(default_factory=list)
    appels_ecriture: list[list[Any]] = field(default_factory=list)  # [fonction, valeur]
    tension_max_vue: float = 0.0
    ventilateur: int = -1  # vitesse imposée (%) ; -1 : automatique
    courbe: list[list[int]] = field(default_factory=list)  # AMD : courbe suivie par le pilote ; vide : celle d'usine
    arret_a_froid: bool = True  # AMD : mode 0 tour/minute
    reglage_auto: bool = False  # AMD : overclocking automatique choisi dans le logiciel d'AMD
    pannes: Pannes = field(default_factory=Pannes)
    params: dict[str, Any] = field(default_factory=dict)
    origine: dict[str, int] = field(default_factory=dict)
    chemin: str | None = None

    # ------------------------------------------------------------------ persistance
    def sauvegarder(self) -> None:
        if self.chemin:
            # Écriture atomique : le surveillant (autre processus) ne lit jamais un fichier à moitié écrit.
            ecrire_atomique(Path(self.chemin), json.dumps(asdict(self)))

    @staticmethod
    def charger(chemin: str | Path) -> CarteSimulee:
        d = json.loads(Path(chemin).read_text(encoding="utf-8"))
        d["pannes"] = Pannes(**d["pannes"])
        c = CarteSimulee(**d)
        c.chemin = str(chemin)
        return c

    # ------------------------------------------------------------------ outils communs
    def rng(self, *cle: Any) -> random.Random:
        # Graine textuelle : déterministe d'un processus à l'autre (contrairement à hash()).
        return random.Random("|".join(str(x) for x in (self.graine, *cle)))

    def remettre_origine(self) -> None:
        self.reglage = dict(self.origine)

    def ventilateurs_usine(self) -> None:
        self.ventilateur, self.courbe, self.arret_a_froid = -1, [], True

    def evenement(self, source: str, id_: int, niveau: str = "Erreur") -> None:
        self.evenements.append(asdict(EvenementWindows(source, id_, self.t, niveau)))

    def redemarrer(self) -> None:
        """Redémarrage du PC : NVML efface ses réglages, ADLX/Adrenalin les garde (courbe des ventilateurs comprise)."""
        self.redemarrages += 1
        self.charge = "repos"
        self.ventilateur = -1
        self.temperature = 35.0
        if self.marque == "nvidia":
            self.remettre_origine()
        self.sauvegarder()

    def plantage(self, rng: random.Random) -> str:
        """Conséquence d'une instabilité. Renvoie 'pilote', 'outil' ou 'redemarrage'."""
        x = rng.random()
        if x < self.pannes.proba_redemarrage:
            self.evenement("Microsoft-Windows-Kernel-Power", 41)
            self.redemarrer()
            raise RedemarrageSimule()
        if x < self.pannes.proba_redemarrage + self.pannes.proba_plantage_outil_seul:
            return "outil"
        # Réinitialisation du pilote : réglages remis à l'origine sans prévenir.
        self.evenement("Display", 4101, "Avertissement")
        self.evenement("nvlddmkm" if self.marque == "nvidia" else "amdkmdag", 153 if self.marque == "nvidia" else 1)
        self.remettre_origine()
        self.ventilateurs_usine()
        self.appels_muets = self.pannes.muet_apres_plantage
        self.connexion_perdue = self.pannes.connexion_perdue_apres_plantage
        self.sauvegarder()
        return "pilote"

    # ------------------------------------------------------------------ modèle commun
    def thermique(self, puissance: float, dt: float) -> float:
        p = self.params
        # Le pilote AMD suit sa courbe en continu : seconde par seconde, même quand la simulation avance de 15 s.
        pas = min(dt, 1.0) if self.courbe else dt
        while dt > 0:
            pas = min(pas, dt)
            dt -= pas
            r_th = p["r_th"] * (3.0 if self.pannes.surchauffe else 1.0) * self._refroidissement()
            t_eq = p["t_amb"] + r_th * puissance
            self.temperature += (t_eq - self.temperature) * (1 - math.exp(-pas / 40.0))
        return self.temperature

    def _refroidissement(self) -> float:
        """Résistance thermique selon la vitesse imposée aux ventilateurs, comparée à l'automatique (1,0)."""
        if self.ventilateur < 0 and not self.courbe:
            return 1.0
        return 0.4 + 0.6 * (VENTILATEUR_USINE / max(self.vitesse_ventilateur(), 5)) ** 0.8

    def vitesse_ventilateur(self) -> int:
        """Vitesse lue : imposée, ou celle de l'automatique (arrêt complet à froid si la carte sait faire)."""
        if self.ventilateur >= 0:
            return self.ventilateur
        if self.courbe:
            return self._vitesse_courbe()
        if self.temperature < 50 and self.params.get("arret_ventilateurs", True):
            return 0
        return round(min(100.0, max(30.0, 30 + (self.temperature - 55) * 1.6)))

    def _vitesse_courbe(self) -> int:
        """AMD : le pilote suit la courbe, selon la température de la carte ou celle de son point le plus chaud."""
        t = self.temperature + (ECART_POINT_CHAUD_C if self.params.get("courbe_point_chaud") else 0)
        if self.arret_a_froid and self.temperature < 50:
            return 0
        avant = self.courbe[0]
        for p in self.courbe:
            if t <= p[0]:
                part = (t - avant[0]) / max(1, p[0] - avant[0])
                return round(avant[1] + max(0.0, part) * (p[1] - avant[1]))
            avant = p
        return avant[1]

    def perte_chaleur(self) -> float:
        """Part de la fréquence perdue parce que la carte est chaude. Absente par défaut."""
        return max(0.0, self.temperature - 65.0) * self.params.get("perte_par_degre", 0.0)

    # Les méthodes suivantes sont spécialisées par marque.
    def point(self, charge: str) -> dict[str, float]:
        if self.marque == "nvidia":
            return point_nvidia(self, charge)
        return point_amd(self, charge)

    def instable(self, charge: str) -> bool:
        """Vrai si la charge exerce un point au-delà de la limite cachée."""
        if self.marque == "nvidia":
            return instable_nvidia(self, charge)
        return instable_amd(self, charge)

    def instable_tardif(self, charge: str) -> bool:
        """Vrai si la charge exerce un point de la zone tardive : stable quelques minutes, puis plantage."""
        if self.marque == "nvidia":
            return instable_nvidia(self, charge, self.params.get("zone_tardive", 0.0))
        return instable_amd(self, charge, self.params.get("zone_tardive", 0.0))

    def facteur_vram(self) -> float:
        p = self.params
        x = self._vram_relatif()
        gain = p["gain_vram"] * min(x, p["vram_ecc"]) / 1000.0
        penalite = p["penalite_ecc"] * max(0.0, x - p["vram_ecc"])
        return 1.0 + gain - penalite

    def erreurs_vram(self, zone: float = 0.0) -> int:
        """``zone`` : sous la limite, où la mémoire tient quelques minutes avant de faire des erreurs."""
        x, limite = self._vram_relatif(), self.params["vram_crash"] - zone
        return 0 if x <= limite else int(1 + (x - limite) * 7)

    def _vram_relatif(self) -> float:
        if self.marque == "nvidia":
            return float(self.reglage["decalage_vram_mhz"])
        return float(self.reglage["freq_max_vram"] - self.params["vram_defaut"])

    def score_vrai(self, charge: str = "score") -> float:
        """Score sans bruit (sert aux tests pour vérifier la perte de performance)."""
        pt = self.point(charge)
        return (self.params["score_base"] * (pt["f"] / self.params["f_score_origine"]) ** 0.92 * self.facteur_vram()
                * self.facteur_etirement(pt) * (1.0 - self.perte_chaleur()))

    def facteur_etirement(self, pt: dict[str, float]) -> float:
        """« Clock stretching » (NVIDIA) : sous-alimentée au-delà d'une certaine profondeur, la carte reste stable
        et affiche la même fréquence, mais travaille moins vite. Vu sur la RTX 5070 (partie 6, mode 3) : +450 à
        +480 MHz de décalage stables, score trop bas même au plafond d'origine. Absent par défaut."""
        p = self.params
        seuil = p.get("etirement_mv")
        if self.marque != "nvidia" or seuil is None:
            return 1.0
        v_origine = p["v_min"] + (pt["f"] - p["f_vmin"]) / p["pente"]  # tension d'origine à cette fréquence
        profondeur = v_origine - pt["v"]
        return max(0.5, 1.0 - p.get("etirement_k", 0.1) * max(0.0, profondeur - seuil) / 100.0)

    def score_mesure(self, rng: random.Random) -> float:
        derive = 1 - self.params.get("derive_par_heure", 0.0) * self.t / 3600
        return self.score_vrai() * (1 + rng.gauss(0, self.params["bruit"])) * derive


# ====================================================================== NVIDIA
def c0(p: dict[str, Any], v: float) -> float:
    """Courbe tension/fréquence d'origine (MHz), par paliers de 15 MHz."""
    f = p["f_vmin"] + p["pente"] * (v - p["v_min"])
    return 15.0 * round(f / 15.0)


def marge_nvidia(p: dict[str, Any], v: float) -> float:
    """Limite cachée : décalage max stable au point v (décroît avec la tension)."""
    r = (v - p["v_min"]) / (p["v_max"] - p["v_min"])
    return p["h_bas"] + (p["h_haut"] - p["h_bas"]) * r


def grille_v(p: dict[str, Any]) -> list[float]:
    n = int(round((p["v_max"] - p["v_min"]) / 12.5))
    return [p["v_min"] + 12.5 * i for i in range(n + 1)]


def point_nvidia(c: CarteSimulee, charge: str) -> dict[str, float]:
    p = c.params
    r = c.reglage
    d = r["decalage_gpu_mhz"]
    plafond = r["plafond_gpu_mhz"] - p["sous_plafond_mhz"] if r["plafond_gpu_mhz"] else math.inf
    limite = r["limite_puissance_w"]
    k = CHARGES[charge]
    if charge == "repos":
        return {"f": 210.0, "v": p["v_min"], "p": p["p_repos"], "bride": 0.0}
    meilleur: dict[str, float] | None = None
    bride = False
    for v in grille_v(p):
        f = min(c0(p, v) + d, plafond)
        puissance = p["p_repos"] + k * p["c_puissance"] * f * (v / 1000.0) ** 2
        if puissance > limite and meilleur is not None:
            bride = True
            break
        meilleur = {"f": f, "v": v, "p": puissance}
        if f >= plafond:
            break
    assert meilleur is not None
    meilleur["bride"] = float(bride)
    return meilleur


def instable_nvidia(c: CarteSimulee, charge: str, zone: float = 0.0) -> bool:
    p = c.params
    d = c.reglage["decalage_gpu_mhz"]
    if charge == "repos" or d <= 0:
        return False
    # Les créneaux passent par tous les points jusqu'au point de la charge légère.
    v = point_nvidia(c, "legere" if charge in CHARGES_POINT_HAUT else charge)["v"]
    return d > marge_nvidia(p, v) - zone


def creer_nvidia(graine: int, **surcharges: Any) -> CarteSimulee:
    rng = random.Random(graine)
    v_max = rng.choice([1050.0, 1075.0, 1100.0])
    p: dict[str, Any] = {
        "v_min": 700.0,
        "v_max": v_max,
        "f_vmin": float(15 * round(rng.uniform(900, 1300) / 15)),
        "pente": rng.uniform(3.0, 4.5),
        # Marge de la puce au point le plus haut. Une carte à moins de ~70 MHz de marge ne peut pas être
        # sous-voltée sans perte (testé à part : le logiciel doit alors l'expliquer).
        "h_haut": rng.uniform(75, 200),
        "p_repos": rng.uniform(15, 30),
        "t_amb": 25.0,
        "bruit": rng.uniform(0.002, 0.005),
        "score_base": rng.uniform(5000, 30000),
        "gain_vram": rng.uniform(1.5, 4.0) / 100.0,  # par 1000 unités
        "penalite_ecc": 0.0008,  # 2 % de score perdus tous les 25 unités au-delà du seuil
        "facteur_unite_vram": rng.choice([1, 2]),
        "vram_base_mhz": float(rng.choice([9500, 10500, 11000, 14000])),
        "plage_gpu": [-500, 1000],
        "plage_vram": [-1000, 3000],
        # Fonctions de décalage du pilote : « ancienne » (VfOffset), « r555 » (ClockOffsets seulement, l'ancienne
        # répond « Not Supported » : vu sur une RTX 5070, pilote 621.47) ou « les_deux ».
        "api_decalages": "ancienne",
        "puissance_verrouillee": False,  # portable : la limite de puissance répond « Not Supported »
        "puissance_bios_w": None,  # le BIOS ne va pas plus haut, même si le pilote annonce plus
        "puissance_bios_refuse": False,  # au-delà : refus (sinon, valeur baissée sans rien dire)
        "ecart_point_chaud": 0,  # °C en charge au-dessus de la température de la carte ; 0 : point chaud pas donné
        "tension_nvapi": False,  # tension lisible par NVAPI (lecture seule), comme sur la RTX 5070
        # « Clock stretching » (voir facteur_etirement) : absent par défaut.
        "etirement_mv": None,
        "etirement_k": 0.1,
        "sous_plafond_mhz": 0,  # carte qui tourne un peu sous le plafond demandé (RTX 5070 : 2872 MHz pour 2880)
        "derive_par_heure": 0.0,  # part du score perdue par heure, sans aucun réglage (le score bouge tout seul)
        "vram_tardive": 0.0,  # mémoire qui ne fait des erreurs qu'après quelques minutes, sous sa limite (en unités)
    }
    p["h_bas"] = p["h_haut"] + rng.uniform(0, 0.4) * (p["v_max"] - p["v_min"])
    # Générateurs séparés : ajouter ces tirages ne change pas les autres paramètres de la carte.
    p["zone_tardive"] = random.Random(f"{graine}|tardive").uniform(0, 45)  # MHz sous la limite des essais courts
    p["vram_ecc"] = rng.uniform(500, 1600)
    p["vram_crash"] = p["vram_ecc"] + rng.uniform(150, 500)
    puissance_defaut = float(rng.choice([170, 220, 285, 320, 450]))
    f_max = c0(p, v_max)
    # À l'origine, la charge lourde dépasse un peu la limite : la carte est bridée par la puissance.
    p["c_puissance"] = (puissance_defaut * rng.uniform(1.05, 1.25) - p["p_repos"]) / (f_max * (v_max / 1000) ** 2)
    p["r_th"] = rng.uniform(40, 52) / puissance_defaut
    p["puissance_defaut_w"] = puissance_defaut
    p["puissance_min_w"] = round(puissance_defaut * 0.6)
    p["puissance_max_w"] = round(puissance_defaut * rng.choice([1.0, 1.1, 1.2]))
    p["f_max_horloge"] = f_max
    if surcharges.pop("puissance_deja_max", False):  # limite d'origine = maximum du fabricant (RTX 5070 : 250 W)
        p["puissance_max_w"] = int(puissance_defaut)
    architecture = surcharges.pop("architecture", rng.choice([6, 7, 8, 10]))
    noms = {4: "GeForce GTX 1080 (simulée)", 6: "GeForce RTX 2070 (simulée)", 7: "GeForce RTX 3070 (simulée)",
            8: "GeForce RTX 4070 (simulée)", 10: "GeForce RTX 5070 (simulée)"}
    p["architecture"] = architecture
    origine = {"decalage_gpu_mhz": 0, "plafond_gpu_mhz": 0, "decalage_vram_mhz": 0,
               "limite_puissance_w": int(puissance_defaut)}
    c = CarteSimulee(
        marque="nvidia", nom=noms.get(architecture, "GeForce (simulée)"),
        pci_id=f"10de:{0x2700 + graine % 255:04x}", generation=str(architecture),
        pilote_version="591.44", vram_mo=rng.choice([6144, 8192, 12288, 16384]), graine=graine,
        reglage=dict(origine), origine=dict(origine), params=p, **_identite(graine, "nvidia"),
    )
    for cle, val in surcharges.items():
        if cle in p:
            p[cle] = val
        else:
            setattr(c, cle, val)
    p["f_score_origine"] = point_nvidia(c, "score")["f"]
    return c


# ====================================================================== AMD
def v0_amd(p: dict[str, Any], f: float) -> float:
    """Tension d'origine nécessaire à la fréquence f (mV)."""
    return p["v_defaut"] - (p["f_vmax"] - f) * p["k_v"]


def marge_amd(p: dict[str, Any], f: float) -> float:
    """Limite cachée : undervolt max stable (mV) à la fréquence f (décroît avec f)."""
    return p["a_uv"] - p["b_uv"] * (f - p["f_max_defaut"])


def _amd_valeurs(c: CarteSimulee) -> tuple[float, float, float]:
    """(fréquence max absolue, décalage de tension mV ≤ 0, facteur de puissance)."""
    p = c.params
    r = c.reglage
    if p["decalages"]:
        f_max = p["f_max_defaut"] + r["freq_max_gpu"]
        dv = float(r["tension_gpu"])
    else:
        f_max = float(r["freq_max_gpu"])
        dv = float(r["tension_gpu"] - p["v_defaut"])
    return f_max, dv, 1 + r["limite_puissance_pct"] / 100.0


def point_amd(c: CarteSimulee, charge: str) -> dict[str, float]:
    p = c.params
    f_max, dv, fp = _amd_valeurs(c)
    if charge == "repos":
        return {"f": 500.0, "v": p["v_min"], "p": p["p_repos"], "bride": 0.0}
    f_haut = min(f_max, p["f_vmax"])
    limite = p["puissance_defaut_w"] * fp
    k = CHARGES[charge]
    f = f_haut
    bride = False
    while f > 500:
        v = max(p["v_min"], v0_amd(p, f) + dv)
        puissance = p["p_repos"] + k * p["c_puissance"] * f * (v / 1000.0) ** 2
        if puissance <= limite:
            break
        bride = True
        f -= 10
    v = max(p["v_min"], v0_amd(p, f) + dv)
    return {"f": f, "v": v, "p": p["p_repos"] + k * p["c_puissance"] * f * (v / 1000.0) ** 2, "bride": float(bride)}


def instable_amd(c: CarteSimulee, charge: str, zone: float = 0.0) -> bool:
    if charge == "repos":
        return False
    p = c.params
    _, dv, _ = _amd_valeurs(c)
    f = point_amd(c, "legere" if charge in CHARGES_POINT_HAUT else charge)["f"]
    return -dv > marge_amd(p, f) - zone


def creer_amd(graine: int, **surcharges: Any) -> CarteSimulee:
    rng = random.Random(graine)
    generation = surcharges.pop("generation", rng.choice(["RDNA2", "RDNA3", "RDNA4"]))
    decalages = generation == "RDNA4"
    f_max_defaut = float(10 * round(rng.uniform(2300, 3000) / 10))
    v_defaut = float(rng.choice([1050, 1100, 1150]))
    p: dict[str, Any] = {
        "decalages": decalages,
        "f_max_defaut": f_max_defaut,
        "f_vmax": f_max_defaut + rng.uniform(80, 400),
        "v_defaut": v_defaut,
        "v_min": 650.0,
        "k_v": rng.uniform(0.18, 0.3),
        "a_uv": rng.uniform(45, 140),
        "b_uv": rng.uniform(0.12, 0.35),
        "p_repos": rng.uniform(12, 30),
        "t_amb": 25.0,
        "bruit": rng.uniform(0.002, 0.005),
        "score_base": rng.uniform(5000, 30000),
        "gain_vram": rng.uniform(1.0, 2.5) / 100.0 * 10,  # par 1000 MHz relatif → ×10 : par 100 MHz
        "penalite_ecc": 0.0016,
        "vram_defaut": float(rng.choice([2000, 2250, 2500, 2614])),
        "facteur_unite_vram": 1,
        "memoire_chaude": rng.random() < 0.4,  # par exemple certaines mémoires SK hynix
        "limite_temp_memoire": 110,
        "courbe_usine": [[50, 20], [62, 33], [75, 48], [87, 70], [95, 100]],
        "plage_ventilateurs": [15, 100],
        "plage_temperatures": [25, 100],
        "courbe_point_chaud": False,
        "ecart_point_chaud": ECART_POINT_CHAUD_C,
    }
    p["vram_ecc"] = rng.uniform(40, 160)
    p["vram_crash"] = p["vram_ecc"] + rng.uniform(25, 90)
    p["zone_tardive"] = random.Random(f"{graine}|tardive").uniform(0, 15)  # mV sous la limite des essais courts
    puissance_defaut = float(rng.choice([180, 230, 263, 304, 355]))
    f_haut = min(f_max_defaut, p["f_vmax"])
    v_haut = v0_amd(p, f_haut)
    p["c_puissance"] = (puissance_defaut * rng.uniform(1.05, 1.25) - p["p_repos"]) / (f_haut * (v_haut / 1000) ** 2)
    p["r_th"] = rng.uniform(40, 52) / puissance_defaut
    p["puissance_defaut_w"] = puissance_defaut
    if decalages:
        origine = {"freq_max_gpu": 0, "tension_gpu": 0, "freq_max_vram": int(p["vram_defaut"]),
                   "limite_puissance_pct": 0}
        p["plage_freq"] = [-500, 1000]
        p["plage_tension"] = [-200, 0]
    else:
        origine = {"freq_max_gpu": int(f_max_defaut), "tension_gpu": int(v_defaut),
                   "freq_max_vram": int(p["vram_defaut"]), "limite_puissance_pct": 0}
        p["plage_freq"] = [500, int(f_max_defaut) + 500]
        # Certaines cartes acceptent une tension au-dessus de l'origine : nos bornes l'interdisent.
        p["plage_tension"] = [int(v_defaut) - 350, int(v_defaut) + 25]
    p["plage_vram"] = [int(p["vram_defaut"]), int(p["vram_defaut"]) + 300]
    p["plage_puissance"] = [-10, 15]
    noms = {"RDNA2": "Radeon RX 6800 (simulée)", "RDNA3": "Radeon RX 7800 XT (simulée)",
            "RDNA4": "Radeon RX 9070 XT (simulée)", "RDNA1": "Radeon RX 5700 (simulée)"}
    c = CarteSimulee(
        marque="amd", nom=noms.get(generation, "Radeon (simulée)"), pci_id=f"1002:{0x7400 + graine % 255:04x}",
        generation=generation, pilote_version="25.12.1", vram_mo=rng.choice([8192, 12288, 16384]), graine=graine,
        reglage=dict(origine), origine=dict(origine), params=p, **_identite(graine, "amd"),
    )
    for cle, val in surcharges.items():
        if cle in p:
            p[cle] = val
        else:
            setattr(c, cle, val)
    p["f_score_origine"] = point_amd(c, "score")["f"]
    return c


# ====================================================================== identité
def _identite(graine: int, marque: str) -> dict[str, str]:
    """Sous-système, BIOS vidéo et identifiant unique : deux exemplaires du même modèle diffèrent."""
    r = random.Random(f"{graine}|identite|{marque}")
    fabricants = ["1043", "1458", "1462", "19da", "1da2", "1682", "3842"]
    return {
        "sous_systeme": f"{r.choice(fabricants)}:{r.randrange(0x10000):04x}",
        "bios": f"{r.randint(80, 96)}.{r.randint(0, 9)}.{r.randint(10, 99)}.00.{r.randint(10, 99)}",
        "uuid": f"GPU-{r.getrandbits(128):032x}",
    }
