"""Types de données communs."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from .langue import a_traduire, tr


class Marque(StrEnum):
    NVIDIA = "nvidia"
    AMD = "amd"


class Mode(StrEnum):
    OC = "oc"  # overclocking seul
    OC_UV = "oc-uv"  # overclocking + undervolting
    UV = "uv"  # undervolting seul

    @property
    def libelle(self) -> str:
        return tr({
            Mode.OC: a_traduire("Overclocking seul"),
            Mode.OC_UV: a_traduire("Overclocking + undervolting"),
            Mode.UV: a_traduire("Undervolting seul"),
        }[self])


class Duree(StrEnum):
    RAPIDE = "rapide"
    NORMALE = "normale"
    APPROFONDIE = "approfondie"


class Verdict(StrEnum):
    STABLE = "stable"
    INSTABLE = "instable"
    NON_CONCLUANT = "non concluant"

    @property
    def libelle(self) -> str:
        return tr({
            Verdict.STABLE: a_traduire("stable"),
            Verdict.INSTABLE: a_traduire("instable"),
            Verdict.NON_CONCLUANT: a_traduire("non concluant"),
        }[self])


class TypeCharge(StrEnum):
    SCORE = "score"  # benchmark de score (Blender, jeu)
    LOURDE = "lourde"  # charge lourde et constante (FurMark)
    LEGERE = "legere"  # charge légère, fréquence haute
    CRENEAUX = "creneaux"  # transitions repos/charge
    JEU = "jeu"  # benchmark de jeu
    VRAM = "vram"  # test mémoire (memtest_vulkan)

    @property
    def libelle(self) -> str:
        return tr({
            TypeCharge.SCORE: a_traduire("score"),
            TypeCharge.LOURDE: a_traduire("charge lourde"),
            TypeCharge.LEGERE: a_traduire("charge légère"),
            TypeCharge.CRENEAUX: a_traduire("charge en créneaux"),
            TypeCharge.JEU: a_traduire("jeu"),
            TypeCharge.VRAM: "VRAM",
        }[self])


# Noms des paramètres réglables, par marque.
PARAM_NVIDIA = ("decalage_gpu_mhz", "plafond_gpu_mhz", "decalage_vram_mhz", "limite_puissance_w")
PARAM_AMD = ("freq_max_gpu", "tension_gpu", "freq_max_vram", "limite_puissance_pct")
PARAMETRES = {Marque.NVIDIA: PARAM_NVIDIA, Marque.AMD: PARAM_AMD}

LIBELLES = {
    "decalage_gpu_mhz": a_traduire("Décalage fréquence GPU (MHz)"),
    "plafond_gpu_mhz": a_traduire("Plafond fréquence GPU (MHz, 0 = aucun)"),
    "decalage_vram_mhz": a_traduire("Décalage VRAM (unité du pilote)"),
    "limite_puissance_w": a_traduire("Limite de puissance (W)"),
    "freq_max_gpu": a_traduire("Fréquence max GPU"),
    "tension_gpu": a_traduire("Tension GPU"),
    "freq_max_vram": a_traduire("Fréquence max VRAM (MHz)"),
    "limite_puissance_pct": a_traduire("Limite de puissance (%)"),
}


class Reglage(Mapping[str, int]):
    """Ensemble immuable de valeurs entières, une par paramètre."""

    __slots__ = ("_v",)

    def __init__(self, valeurs: Mapping[str, int] | None = None, **kw: int) -> None:
        d = dict(valeurs or {})
        d.update(kw)
        self._v = dict(sorted(d.items()))

    @staticmethod
    def lu(valeurs: object) -> Reglage:
        """Relu dans un fichier : des entiers seulement (ValueError : fichier abîmé ou modifié)."""
        if not isinstance(valeurs, dict) or not valeurs or any(type(v) is not int for v in valeurs.values()):
            raise ValueError(f"réglage illisible : {str(valeurs)[:80]}")
        return Reglage(valeurs)

    def __getitem__(self, cle: str) -> int:
        return self._v[cle]

    def __iter__(self) -> Iterator[str]:
        return iter(self._v)

    def __len__(self) -> int:
        return len(self._v)

    def __hash__(self) -> int:
        return hash(tuple(self._v.items()))

    def __eq__(self, autre: object) -> bool:
        return isinstance(autre, Mapping) and dict(self._v) == dict(autre)

    def __repr__(self) -> str:
        return f"Reglage({self._v})"

    def avec(self, **kw: int) -> Reglage:
        d = dict(self._v)
        d.update(kw)
        return Reglage(d)

    def en_dict(self) -> dict[str, int]:
        return dict(self._v)

    def cle(self) -> str:
        return ",".join(f"{k}={v}" for k, v in self._v.items())


@dataclass(frozen=True)
class Plage:
    min: int
    max: int
    pas: int = 1
    defaut: int = 0

    def contient(self, v: int) -> bool:
        return self.min <= v <= self.max


@dataclass
class InfoGPU:
    marque: Marque
    nom: str
    pci_id: str
    generation: str
    pilote_version: str
    vram_mo: int
    dediee: bool = True
    portable: bool = False
    prise_en_charge: bool = True
    raison: str = ""
    experimental: bool = True
    integree: bool = False  # GPU intégré : jamais réglé (SPEC.md §3)
    sous_systeme: str = ""  # identifiant PCI du sous-système (fabricant de la carte)
    bios: str = ""  # version du BIOS vidéo
    identifiant_unique: str = ""  # empreinte (hachée) de l'identifiant unique de la puce, jamais exportée

    def empreinte(self) -> str:
        """Identifie la carte précise + le pilote (SPEC.md §16 cas 4) : modèle, sous-système, BIOS vidéo,
        version du pilote et identifiant unique de la puce. Deux cartes du même modèle n'ont pas la même
        empreinte : un réglage validé sur l'une n'est jamais appliqué à l'autre."""
        return "|".join((str(self.marque), self.pci_id, self.sous_systeme, self.bios, self.pilote_version,
                         self.identifiant_unique))

    def carte(self) -> str:
        """L'empreinte sans la version du pilote : la même carte, quel que soit le pilote."""
        return "|".join((str(self.marque), self.pci_id, self.sous_systeme, self.bios, self.identifiant_unique))


def hacher_identifiant(brut: object) -> str:
    """Identifiant unique de la puce, haché : il sert à reconnaître la carte sans être conservé en clair."""
    import hashlib

    texte = str(brut or "")
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()[:16] if texte else ""


@dataclass
class Capacite:
    disponible: bool
    explication: str = ""


@dataclass
class Capacites:
    parametres: dict[str, Capacite] = field(default_factory=dict)
    tension_lisible: bool = False
    plafond_relisible: bool = True
    temp_memoire_lisible: bool = False
    temp_point_chaud_lisible: bool = False
    # NVIDIA : mesure non officielle, sans limite connue. Elle sert à prévenir, jamais à arrêter un test.
    point_chaud_indicatif: bool = False
    point_chaud_empeche: str = ""  # pourquoi il n'est pas lu (`materiel/point_chaud.py`)
    limite_temp_memoire: int | None = None

    def disponible(self, param: str) -> bool:
        c = self.parametres.get(param)
        return bool(c and c.disponible)

    def explications(self) -> list[str]:
        return [tr("{nom} : {texte}", nom=tr(LIBELLES.get(p, p)), texte=c.explication)
                for p, c in self.parametres.items() if not c.disponible]


@dataclass(frozen=True)
class Ventilateurs:
    """Les ventilateurs de la carte, lus à l'instant. Vitesses en % de leur maximum ; None : pas donné."""

    nombre: int
    mini: int  # vitesses que la carte accepte ; un arrêt complet n'est possible qu'en automatique
    maxi: int
    vitesse: int | None
    tours: int | None  # tours par minute
    demandee: int | None  # vitesse visée en ce moment, par la carte ou par un logiciel
    manuel: bool | None  # vrai si un logiciel impose la vitesse, ou sa courbe


@dataclass(frozen=True)
class PointsVentilateurs:
    """La courbe que le pilote de la carte suit lui-même (AMD). Le nombre de points est fixé par la carte."""

    points: tuple[tuple[int, int], ...]  # (température °C, vitesse %)
    arret: bool | None = None  # ventilateurs coupés à froid (mode 0 tour/minute) ; None : la carte ne sait pas


@dataclass(slots=True)
class Echantillon:
    """Une mesure des capteurs. None = capteur muet ou non disponible."""

    t: float
    temp_gpu: float | None
    puissance_w: float | None
    freq_gpu: float | None
    freq_vram: float | None
    tension_mv: float | None = None
    temp_point_chaud: float | None = None
    temp_memoire: float | None = None
    charge_pct: float | None = None
    bride_puissance: bool = False
    bride_thermique: bool = False

    def muet(self) -> bool:
        return self.temp_gpu is None and self.puissance_w is None and self.freq_gpu is None
