"""Adaptateurs des vrais outils de test (étape B3 de SPEC.md) : FurMark 2, Blender Benchmark, memtest_vulkan,
l'analyse des fichiers de PresentMon, et SuperTuxKart pour la charge de jeu (B7, écrit d'après son code source).

Écrits d'après les vraies sorties relevées sur le PC de l'utilisateur (RTX 5070, parties 2 et 3 de
TESTS_PC.md, `tests/fixtures/pc_rtx5070`) : options tirées de la vraie aide, formats des vrais fichiers.
Ce qui n'a pas encore été vu sur le PC est dit « à tester sur le PC » ; rien n'est inventé.

Règles communes :
- un tic au moins toutes les demi-secondes tant que l'outil tourne (capteurs relevés par le moteur) ;
- l'outil est toujours fermé à la sortie, même si le moteur arrête le test (surchauffe, Ctrl+C…) ;
- un problème de l'outil lui-même (fichier absent, lanceur périmé, autre carte chargée) lève
  `OutilInutilisable` : la recherche s'arrête, l'origine est remise, rien n'est compté contre le réglage ;
- un outil qui s'arrête trop tôt sans code d'erreur ne donne pas de `Fin` : le moteur le compte « arrêté
  sans résultat » (SPEC §10.2), comme un plantage silencieux.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import statistics
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ..langue import liste, tr, trt
from ..modeles import TypeCharge
from .base import Banc, Contexte, DescriptionOutil, Fin, OutilDeTest, OutilInutilisable, Tic
from .processus import Lanceur, Temps, fermer, lancer_reel, lire_depuis, pause, suivre, taille

T = TypeCharge

# Un outil qui s'arrête avant 80 % de la durée demandée, sans code d'erreur, n'a pas fini son test.
FRACTION_DUREE_MIN = 0.8


# ====================================================================== FurMark 2
FURMARK_DEMO = "furmark-vk"  # Vulkan : la démo lancée aux parties 3 et 4 (426 i/s, 2430–2490 MHz)
FURMARK_TAILLES = {T.LOURDE: (1280, 720), T.CRENEAUX: (1280, 720), T.LEGERE: (640, 360)}  # SPEC §9.2
# Partie 5 (20/12/2026) : en 640×360 sans limite, la RTX 5070 rendait 615 images/s à 250 W, sa limite de
# puissance : charge encore bridée, donc pas « légère » (2640–2677 MHz, contre 2872–2887 MHz à 159 W sous
# Blender). La synchronisation verticale (`--vsync 1`, option de la vraie aide) limite les images au
# rafraîchissement de l'écran : la carte monte haut sans être bridée. À tester sur le PC (le panneau NVIDIA
# peut forcer la synchronisation sur « désactivée »).
FURMARK_OPTIONS = {T.LEGERE: ["--vsync", "1"]}
CRENEAU_CHARGE_S = 15  # SPEC §9.2 : cycles de `--max-time 15`…
CRENEAU_REPOS_S = 10  # … séparés de 10 s de repos
FURMARK_CHAUFFE_S = 5.0  # images par seconde lues après les premières secondes (démarrage)
CHARGE_MIN_PCT = 90  # dans le journal de FurMark, la carte chargée est à 99 % (partie 3)


@dataclass
class JournalFurmark:
    """Journal des capteurs écrit par FurMark (`--log-gpu-data-filename`), lu au fur et à mesure.

    Format relevé sur le PC : « gpu_name, frame, time, dt, fps, gpu_temp, … » ; une ligne par seconde et
    par carte (toutes les cartes du PC sont mélangées : filtre sur `gpu_name`).
    """

    fichier: Path
    position: int = 0
    entete: list[str] | None = None
    lignes: list[dict[str, str]] = field(default_factory=list)

    def lire(self) -> int:
        texte, self.position = lire_depuis(self.fichier, self.position)
        if not texte:
            return 0
        rangs = list(csv.reader(texte.splitlines(), skipinitialspace=True))
        if self.entete is None and rangs:
            self.entete, rangs = rangs[0], rangs[1:]
        n = 0
        for rang in rangs:
            if self.entete and len(rang) == len(self.entete):
                self.lignes.append(dict(zip(self.entete, rang, strict=True)))
                n += 1
        return n

    def de(self, carte: str | None) -> list[dict[str, str]]:
        return [ligne for ligne in self.lignes if carte is None or meme_carte(ligne.get("gpu_name") or "", carte)]

    def temps(self, carte: str | None) -> float | None:
        t = [_nombre(ligne.get("time")) for ligne in self.de(carte)]
        t = [x for x in t if x is not None]
        return max(t) if t else None

    def images_par_seconde(self, carte: str | None) -> float | None:
        fps = [_nombre(ligne.get("fps")) for ligne in self.de(carte)
               if (_nombre(ligne.get("time")) or 0) >= FURMARK_CHAUFFE_S]
        fps = [x for x in fps if x is not None and x > 0]
        return statistics.median(fps) if fps else None

    def utilisation(self) -> dict[str, float]:
        """Utilisation de chaque carte du PC, médiane en % : une pointe d'une seconde ne compte pas."""
        par_carte: dict[str, list[float]] = {}
        for ligne in self.lignes:
            u = _nombre(ligne.get("gpu_usage"))
            if u is not None:
                par_carte.setdefault(ligne.get("gpu_name", ""), []).append(u)
        return {nom: statistics.median(u) for nom, u in par_carte.items()}


def meme_carte(a: str, b: str) -> bool:
    """AMD : le pilote et les outils n'écrivent pas toujours le même nom (« AMD Radeon(TM) RX 7600 », « Radeon RX 7600
    Series »). Le modèle, lui, doit être exactement le même."""
    def modele(nom: str) -> list[str]:
        mots = re.sub(r"\((tm|r|c)\)|[™®]", " ", nom.casefold()).split()
        return [m for m in mots if m not in ("amd", "nvidia", "ati", "series", "graphics")]
    return a == b or bool(modele(a)) and modele(a) == modele(b)


def _introuvable(outil: str, exe: Path) -> str:
    return trt("{outil} introuvable ({fichier})", outil=outil, fichier=exe)


def _mauvais_emploi(outil: str, charge: TypeCharge) -> str:
    return trt("{outil} ne sert pas pour la charge « {charge} ».", outil=outil, charge=charge.libelle)


def _code(outil: str, code: int | None) -> str:
    return tr("{outil} s'est arrêté avec le code {code}", outil=outil, code=code)


def _autre_carte(outil: str, vues: list[str], voulue: str) -> str:
    """Un PC à plusieurs cartes : l'utilisateur doit pouvoir comprendre pourquoi la recherche s'arrête."""
    return tr("{outil} a fait travailler une autre carte ({vues}) que celle à régler ({voulue}).", outil=outil,
              vues=liste(vues), voulue=voulue)


def _nombre(texte: str | None) -> float | None:
    try:
        return float(texte) if texte not in (None, "", "NA") else None
    except ValueError:
        return None


class ChargeFurmark(OutilDeTest):
    """Charges lourde, légère (petite fenêtre) et en créneaux (SPEC §9.2).

    Lancement : `furmark --demo furmark-vk --width W --height H --max-time S --log-gpu-data
    --log-gpu-data-filename <notre dossier>` (options de la vraie aide ; journal dans notre dossier confirmé
    sur le PC à la partie 3 relancée). Fermeture seule au bout de `--max-time`, code 0 (partie 3).

    À tester sur le PC : que le journal s'écrive PENDANT le test (sinon l'avancement suit le temps écoulé,
    sans détection d'un FurMark figé par le journal), la petite fenêtre 640×360 et les créneaux.
    """

    def __init__(self, exe: Path, dossier: Path, carte: str | None = None, *, lanceur: Lanceur = lancer_reel,
                 temps: Temps | None = None) -> None:
        self.exe = Path(exe)
        self.dossier = Path(dossier)
        self.carte = carte  # nom de la carte réglée, tel que FurMark l'écrit (« NVIDIA GeForce RTX 5070 »)
        self.lanceur = lanceur
        self.temps = temps or Temps()
        self.description = DescriptionOutil("furmark2", "FurMark 2", (T.LOURDE, T.LEGERE, T.CRENEAUX),
                                            infos={"demo": FURMARK_DEMO})
        self._n = 0
        # Dernier passage (rapport de la partie 5) : journal écrit pendant le test ? lignes de la carte lues.
        self.journal_vivant: bool | None = None
        self.journal_lignes = 0

    def disponible(self) -> tuple[bool, str]:
        if self.exe.is_file():
            return True, ""
        return False, _introuvable(self.description.nom, self.exe)

    def arguments(self, charge: TypeCharge, duree_s: float, journal: Path) -> list[str]:
        largeur, hauteur = FURMARK_TAILLES[charge]
        return [str(self.exe), "--demo", FURMARK_DEMO, "--width", str(largeur), "--height", str(hauteur),
                "--max-time", str(max(1, math.ceil(duree_s))), "--log-gpu-data",
                "--log-gpu-data-filename", str(journal), *FURMARK_OPTIONS.get(charge, [])]

    def executer(self, charge: TypeCharge, duree_s: float, contexte: Contexte) -> Iterator[Tic | Fin]:
        if charge not in FURMARK_TAILLES:
            raise OutilInutilisable(_mauvais_emploi(self.description.nom, charge))
        self.dossier.mkdir(parents=True, exist_ok=True)
        if charge != T.CRENEAUX:
            fin = yield from self._passage(charge, duree_s, contexte, 0.0, duree_s)
            if fin is not None:
                yield fin
            return
        # Créneaux : 15 s de FurMark, 10 s de repos, jusqu'à la durée demandée (au moins un cycle).
        fait = 0.0
        while True:
            fin = yield from self._passage(charge, CRENEAU_CHARGE_S, contexte, fait, duree_s)
            if fin is None or fin.code_sortie != 0 or fin.plantage:
                if fin is not None:
                    yield fin
                return
            fait += CRENEAU_CHARGE_S
            if fait + CRENEAU_REPOS_S >= duree_s:
                break
            base = fait
            yield from pause(CRENEAU_REPOS_S, contexte, self.temps, lambda e, b=base: (b + e) / duree_s)
            fait += CRENEAU_REPOS_S
        yield Fin()

    def _passage(self, charge: TypeCharge, duree_s: float, contexte: Contexte, deja: float,
                 total: float) -> Iterator[Tic]:
        """Un lancement de FurMark. Renvoie (par `return`) la `Fin`, ou None s'il s'est arrêté trop tôt."""
        self._n += 1
        journal = JournalFurmark(self.dossier / f"furmark_{charge.value}_{self._n}.csv")
        journal.fichier.unlink(missing_ok=True)
        t0 = self.temps.maintenant()
        p = self.lanceur(self.arguments(charge, duree_s, journal.fichier), self.exe.parent, None, None, False)
        vivant = False  # le journal s'écrit pendant le test : l'avancement le suit (FurMark figé = détecté)
        meilleur = deja / max(total, 1e-9)

        def avancement(ecoule: float) -> float:
            nonlocal vivant, meilleur
            if journal.lire():
                vivant = True
            t = journal.temps(self.carte) if vivant else None
            # Jamais en arrière (passage du temps écoulé au temps du journal) ; figé si le journal l'est.
            meilleur = max(meilleur, (deja + min(t if t is not None else ecoule, duree_s)) / max(total, 1e-9))
            return meilleur

        try:
            yield from suivre(p, contexte, self.temps, avancement)
            code = p.poll()
        finally:
            fermer(p)
        ecoule = self.temps.maintenant() - t0
        self.journal_vivant = vivant
        journal.lire()
        self.journal_lignes = len(journal.de(self.carte))
        self._verifier_carte(charge, journal)
        if code not in (0, None):
            return Fin(code_sortie=code, message=_code("FurMark", code))
        if ecoule < FRACTION_DUREE_MIN * duree_s:
            return None  # fermé trop tôt sans erreur : « arrêté sans résultat » pour le moteur
        return Fin(images_par_seconde=journal.images_par_seconde(self.carte))

    def _verifier_carte(self, charge: TypeCharge, journal: JournalFurmark) -> None:
        """Sur un PC à plusieurs cartes (GPU intégré, écran virtuel de Parsec…), la charge doit tomber sur la
        carte réglée : sinon le réglage serait « validé » sans avoir été testé.

        Pas en charge légère (images limitées à celles de l'écran) : la carte réglée n'y est jamais remplie, et il
        suffisait que le petit GPU du processeur le soit une seconde pour arrêter toute la recherche. FurMark choisit la
        même carte pour toutes ses charges."""
        travail = journal.utilisation()
        siennes = [u for nom, u in travail.items() if self.carte is not None and meme_carte(nom, self.carte)]
        if charge == T.LEGERE or self.carte is None or not siennes:
            return  # journal absent, ou carte écrite sous un autre nom : rien à vérifier ici
        autres = sorted(nom for nom, u in travail.items() if not meme_carte(nom, self.carte) and u >= CHARGE_MIN_PCT)
        if autres and max(siennes) < CHARGE_MIN_PCT / 2:
            raise OutilInutilisable(_autre_carte("FurMark", autres, self.carte))


# ====================================================================== Blender Benchmark
BLENDER_SCENE = "classroom"  # la seule téléchargée (partie 3 relancée)
BLENDER_ATTENDU_S = 120.0  # classroom : 34 s de rendu sur la RTX 5070 (limite du benchmark : 30 s de rendu)
LANCEUR_PERIME = "no longer supported"  # message du serveur pour un lanceur trop ancien (partie 3)
TYPES_APPAREIL = ("OPTIX", "CUDA", "HIP")  # par ordre de préférence (OPTIX : RTX ; CUDA : GTX 16 ; HIP : AMD)


def version_la_plus_recente(liste: str) -> str | None:
    """Sortie de `blender list` (« version<tab>taille », relevée sur le PC) → la version la plus récente."""
    versions = re.findall(r"(?m)^\s*(\d+\.\d+\.\d+)\b", liste)
    return max(versions, key=lambda v: tuple(map(int, v.split(".")))) if versions else None


def type_appareil(sortie_devices: str) -> str | None:
    """Sortie de `devices -b VERSION` → OPTIX, sinon CUDA, sinon HIP (même choix que la partie 3 ; format
    exact de la sortie pas encore relevé : on cherche le mot, à tester sur le PC pour HIP)."""
    for t in TYPES_APPAREIL:
        if re.search(rf"\b{t}\b", sortie_devices):
            return t
    return None


def score_blender(texte_json: str) -> tuple[float, list[str]] | None:
    """JSON de `benchmark … --json` (relevé sur le PC) → (échantillons par minute, cartes utilisées)."""
    try:
        donnees = json.loads(texte_json)
    except ValueError:
        return None
    resultats = donnees if isinstance(donnees, list) else [donnees]
    for r in resultats:
        if not isinstance(r, dict):
            continue
        spm = (r.get("stats") or {}).get("samples_per_minute")
        if isinstance(spm, int | float) and spm > 0:
            cartes = [a.get("name", "") for a in (r.get("device_info") or {}).get("compute_devices") or []
                      if isinstance(a, dict)]
            return float(spm), cartes
    return None


class ScoreBlender(OutilDeTest):
    """Score principal : `benchmark-launcher-cli benchmark classroom -b VERSION --device-type TYPE --json`
    (commande de la partie 3, jamais `--submit`). Score = `stats.samples_per_minute` du JSON.

    Blender et la scène doivent déjà être téléchargés (installation des outils). À tester sur le PC :
    l'adaptateur lui-même (même commande que la partie 3, mais lancée par Gpu-auto-tweak).
    """

    def __init__(self, exe: Path, version: str, appareil: str, dossier: Path, carte: str | None = None, *,
                 lanceur: Lanceur = lancer_reel, temps: Temps | None = None) -> None:
        self.exe = Path(exe)
        self.version = version
        self.appareil = appareil
        self.dossier = Path(dossier)
        self.carte = carte
        self.lanceur = lanceur
        self.temps = temps or Temps()
        self.description = DescriptionOutil("blender_benchmark", f"Blender Benchmark ({BLENDER_SCENE})", (T.SCORE,),
                                            infos={"blender": version, "appareil": appareil})
        self._n = 0

    def disponible(self) -> tuple[bool, str]:
        if not self.exe.is_file():
            return False, _introuvable("Blender Benchmark", self.exe)
        if not self.version or self.appareil not in TYPES_APPAREIL:
            return False, trt("Blender Benchmark : version de Blender ou type d'appareil inconnu (installation à "
                              "refaire).")
        return True, ""

    def arguments(self) -> list[str]:
        return [str(self.exe), "benchmark", BLENDER_SCENE, "-b", self.version, "--device-type", self.appareil,
                "--json"]

    def executer(self, charge: TypeCharge, duree_s: float, contexte: Contexte) -> Iterator[Tic | Fin]:
        if charge != T.SCORE:
            raise OutilInutilisable(_mauvais_emploi("Blender Benchmark", charge))
        self.dossier.mkdir(parents=True, exist_ok=True)
        self._n += 1
        sortie = self.dossier / f"blender_{self._n}.json"
        erreurs = self.dossier / f"blender_{self._n}_progression.txt"
        p = self.lanceur(self.arguments(), self.exe.parent, sortie, erreurs, False)
        try:
            yield from suivre(p, contexte, self.temps, lambda e: min(0.99, e / BLENDER_ATTENDU_S))
            code = p.poll()
        finally:
            fermer(p)
        texte = _lire(sortie)
        messages = _lire(erreurs)
        if LANCEUR_PERIME in texte or LANCEUR_PERIME in messages:
            raise OutilInutilisable(tr("Le serveur de Blender refuse cette version du test (« no longer supported ») "
                                       ": une mise à jour de Gpu-auto-tweak est nécessaire."))
        if code not in (0, None):
            derniere = next((ligne for ligne in reversed(messages.splitlines()) if ligne.strip()), "")
            yield Fin(code_sortie=code, message=f"{_code('Blender', code)} {derniere[-200:]}".strip())
            return
        lu = score_blender(texte)
        if lu is None:
            yield Fin(message=trt("aucun score dans la sortie de Blender"))  # « non concluant » pour le moteur
            return
        score, cartes = lu
        if self.carte is not None and cartes and not any(meme_carte(c, self.carte) for c in cartes):
            raise OutilInutilisable(_autre_carte("Blender", cartes, self.carte))
        yield Fin(score=score)


def _lire(fichier: Path) -> str:
    try:
        return fichier.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# ====================================================================== memtest_vulkan
MEMTEST_JOURNAL = "memtest_vulkan.log"  # même nom quel que soit le nom de l'exécutable (partie 3)
MEMTEST_REUSSI = "Standard 5-minute test PASSed"
MEMTEST_ERREUR = re.compile(r"error found", re.IGNORECASE)
MEMTEST_PASSE = re.compile(r"(?m)^\s*\d+ iteration\. Passed")
MEMTEST_PREMIERE_LIGNE_S = 45.0  # première ligne au bout de 5 s (partie 3) ; sans rien à 45 s : journal non lu
MEMTEST_INTERVALLE_S = 30.0  # une ligne toutes les 30 s ensuite


MEMTEST_NUMEROS = ("1", "2", "3", "4")  # numéros de carte essayés tour à tour (« 1 » = la RTX sur le PC)
MEMTEST_VERIF_S = 5.0  # après la 1re ligne « Passed » : la carte réglée doit travailler pendant ces secondes
MEMTEST_CHARGE_MIN_PCT = 50.0  # sur le PC, la carte testée est à 90 % ou plus pendant memtest_vulkan (partie 5)
MEMTEST_DEBUT_LIGNES = 30  # début du journal gardé pour le rapport (liste des cartes, format à relever sur le PC)


class _AutreCarte(Exception):
    """Le numéro essayé fait travailler une autre carte que celle réglée."""


class ControleVram(OutilDeTest):
    """Erreurs de VRAM : `memtest_vulkan <numéro de carte>` lancé dans son dossier, sans clavier (argument
    « 1 » confirmé sur le PC : la RTX, ~586 Go/s, sans question). Journal `memtest_vulkan.log` dans ce dossier,
    une ligne « N iteration. Passed » toutes les 30 s ; « Standard 5-minute test PASSed » au bout de 5 min.

    Bonne carte : le format de la liste des cartes de l'outil n'est pas connu, on ne la lit donc pas. Avec
    `charge_carte` (utilisation de la carte réglée, lue par son pilote), on vérifie après la première ligne
    « Passed » que c'est bien ELLE qui travaille ; sinon on ferme l'outil et on essaie le numéro suivant
    (1 à 4). Le numéro trouvé est gardé pour les passages suivants. Aucun numéro ne convient → outil
    inutilisable : un réglage ne doit jamais être validé sur la VRAM d'une autre carte.

    Arrêt : erreur vue, test standard réussi, ou durée demandée atteinte sans erreur. À tester sur le PC :
    le texte exact d'une erreur (on cherche « Error found », SPEC §9.2) et un PC à plusieurs cartes.
    """

    def __init__(self, exe: Path, appareil: str = "1", *, lanceur: Lanceur = lancer_reel,
                 temps: Temps | None = None, charge_carte: Callable[[], float | None] | None = None) -> None:
        self.exe = Path(exe)
        self.appareil = appareil
        self.lanceur = lanceur
        self.temps = temps or Temps()
        self.charge_carte = charge_carte
        self.verifie = charge_carte is None  # sans lecture de la carte : numéro pris tel quel
        self.debut_journal = ""  # dernier passage (rapport de la partie 5)
        self.numeros_essayes: list[str] = []
        self.description = DescriptionOutil("memtest_vulkan", "memtest_vulkan", (T.VRAM,))

    def disponible(self) -> tuple[bool, str]:
        if self.exe.is_file():
            return True, ""
        return False, _introuvable("memtest_vulkan", self.exe)

    def executer(self, charge: TypeCharge, duree_s: float, contexte: Contexte) -> Iterator[Tic | Fin]:
        if charge != T.VRAM:
            raise OutilInutilisable(_mauvais_emploi("memtest_vulkan", charge))
        if self.verifie:
            self.numeros_essayes = [self.appareil]
            yield from self._lancer(self.appareil, duree_s, contexte, 0.0)
            return
        numeros = [self.appareil] + [n for n in MEMTEST_NUMEROS if n != self.appareil]
        self.numeros_essayes = []
        for rang, numero in enumerate(numeros):
            self.numeros_essayes.append(numero)
            try:
                # Pendant la recherche, l'avancement monte un peu à chaque numéro (le moteur juge « bloqué »
                # un outil sans progrès pendant 60 s ; un numéro dure ~10 s, 45 s au plus).
                yield from self._lancer(numero, duree_s, contexte, 0.01 * rang)
                return
            except _AutreCarte:
                continue
            except OutilInutilisable:
                if rang == 0:
                    raise
                break  # numéro sans carte (rien écrit) : les suivants n'existent pas non plus
        raise OutilInutilisable(trt(
            "memtest_vulkan ne fait travailler la carte réglée avec aucun des numéros essayés ({numeros}) : la VRAM "
            "testée serait celle d'une autre carte.", numeros=", ".join(self.numeros_essayes)))

    def _lancer(self, numero: str, duree_s: float, contexte: Contexte, plancher: float) -> Iterator[Tic | Fin]:
        journal = self.exe.parent / MEMTEST_JOURNAL
        position = taille(journal)  # l'outil peut ajouter à un ancien journal : on ne lit que la suite
        lu = ""
        attendues = 1 + duree_s / MEMTEST_INTERVALLE_S
        t_premiere: float | None = None
        charges: list[float] = []
        verifie = self.verifie

        def lire() -> None:
            nonlocal lu, position
            texte, position = lire_depuis(journal, position)
            lu += texte
            self.debut_journal = "".join(lu.splitlines(keepends=True)[:MEMTEST_DEBUT_LIGNES])

        def avancement(ecoule: float) -> float:
            nonlocal t_premiere, verifie
            lire()
            n = len(MEMTEST_PASSE.findall(lu))
            if n == 0 and ecoule > MEMTEST_PREMIERE_LIGNE_S:
                raise OutilInutilisable(trt("memtest_vulkan n'écrit rien dans {fichier} : erreurs de VRAM impossibles "
                                            "à voir.", fichier=journal))
            if not verifie and n > 0:
                t_premiere = ecoule if t_premiere is None else t_premiere
                c = self.charge_carte() if self.charge_carte is not None else None
                if c is not None:
                    charges.append(c)
                if ecoule - t_premiere >= MEMTEST_VERIF_S:
                    if charges and statistics.median(charges) < MEMTEST_CHARGE_MIN_PCT:
                        raise _AutreCarte(numero)
                    verifie = True  # charge illisible : on ne peut pas mieux faire, numéro gardé
                    self.verifie, self.appareil = True, numero
            if not verifie:
                return plancher
            return max(plancher, n / attendues)

        def fini(ecoule: float) -> bool:
            if MEMTEST_ERREUR.search(lu):
                return True
            return verifie and (MEMTEST_REUSSI in lu or ecoule >= duree_s)

        t0 = self.temps.maintenant()
        p = self.lanceur([str(self.exe), numero], self.exe.parent, None, None, True)
        try:
            yield from suivre(p, contexte, self.temps, avancement, fini)
            code = p.poll()  # None : il tournait encore, c'est nous qui l'arrêtons (normal)
        finally:
            fermer(p)
        lire()
        erreurs = len(MEMTEST_ERREUR.findall(lu))
        if not verifie:
            if charges and statistics.median(charges) < MEMTEST_CHARGE_MIN_PCT:
                raise _AutreCarte(numero)  # erreurs éventuelles : celles d'une autre carte
            if plancher > 0 and not erreurs:  # numéro suivant arrêté tout seul : pas de carte à ce numéro
                raise OutilInutilisable(trt("memtest_vulkan s'est arrêté avec le numéro {numero}", numero=numero))
        if erreurs:
            yield Fin(erreurs_memoire=erreurs, message="Error found")
            return
        if code is not None:  # arrêté tout seul : il ne s'arrête jamais de lui-même normalement
            if code != 0:
                yield Fin(code_sortie=code, message=_code("memtest_vulkan", code))
            elif MEMTEST_REUSSI in lu or self.temps.maintenant() - t0 >= FRACTION_DUREE_MIN * duree_s:
                yield Fin()
            return  # sinon : arrêté trop tôt sans résultat
        yield Fin()


# ====================================================================== SuperTuxKart (benchmark de jeu, B7)
# Tout ce qui suit vient du code source de SuperTuxKart 1.5 (tag « 1.5 » de supertuxkart/stk-code), pas d'un
# essai : `--benchmark` (src/main.cpp) rejoue `data/replay/benchmark_black_forest.replay` (circuit
# « black_forest », 1 tour, environ 73 s), SANS limite d'images par seconde (src/main_loop.cpp), puis écrit le
# rapport et quitte seul (src/states_screens/race_result_gui.cpp). Le rapport s'écrit dans le dossier de
# configuration, que la variable SUPERTUXKART_SAVEDIR remplace (src/io/file_manager.cpp) : la configuration de
# Gpu-auto-tweak reste à part de celle d'un joueur. ATTENTION : le jeu y ajoute lui-même un sous-dossier à son numéro
# (« config-0.10 » en 1.5). Cherché un dossier trop haut jusqu'à la v0.1.1-demo5, le rapport n'était jamais trouvé :
# chaque test long échouait « sans résultat », quel que soit le réglage (RTX 5070 de l'utilisateur, 29/12/2026).
# À tester sur le PC : durée réelle d'un passage (chargement compris), charge de la carte.
STK_VARIABLE_DOSSIER = "SUPERTUXKART_SAVEDIR"
STK_RAPPORT = "stdout.log.perf-report-black_forest.csv"  # src/utils/profiler.cpp, Profiler::writeToFile
STK_COURSE_S = 73.0  # la course rejouée dure toujours autant
STK_PASSE_ATTENDUE_S = 100.0  # 73 s de course + chargement (estimation, à relever sur le PC)
STK_PASSE_MAX_S = 3 * STK_PASSE_ATTENDUE_S  # au-delà, l'avancement ne bouge plus : le moteur voit un blocage
# Options de la vraie aide (src/main.cpp, cmdLineHelp) : effets les plus lourds, en fenêtre de 1920×1080.
STK_OPTIONS = ["--benchmark", "--screensize=1920x1080", "--enable-dynamic-lights", "--enable-ssao",
               "--enable-mlaa", "--enable-glow", "--enable-light-shaft", "--enable-ibl", "--anisotropic=16"]
# Jeu muet (demande de l'utilisateur, 31/12/2026). Option absente de l'aide, mais lue par src/main.cpp (1.5) :
# « m_enable_sound = false », donc aucune sortie audio ouverte (src/audio/music_manager.cpp, sfx_manager.cpp).
# Le volume de Windows et le son des autres logiciels ne sont pas touchés.
STK_MUET = "--no-sound"


def images_par_seconde_stk(texte: str) -> float | None:
    """Rapport de SuperTuxKart → images par seconde moyennes. Format écrit par Profiler::writeToFile : une
    ligne « Total frame count, Total profiling time (ms), » puis les deux nombres sur la ligne suivante."""
    lignes = texte.splitlines()
    for i, ligne in enumerate(lignes[:-1]):
        if ligne.strip().lower().startswith("total frame count"):
            valeurs = [_nombre(v) for v in lignes[i + 1].split(",")]
            if len(valeurs) >= 2 and valeurs[0] and valeurs[1] and valeurs[0] > 0 and valeurs[1] > 0:
                return valeurs[0] / (valeurs[1] / 1000.0)
            return None
    return None


class JeuSuperTuxKart(OutilDeTest):
    """Charge de jeu (phase JEU) : la course de référence de SuperTuxKart, rejouée jusqu'à la durée demandée.

    Une vraie course : virages, effets, changements de vue, donc une charge qui varie sans cesse (les
    transitions où un undervolt instable plante). Aucun score comparé : la phase sert à la stabilité ; les
    images par seconde ne vont qu'au rapport.
    """

    def __init__(self, exe: Path, dossier: Path, *, lanceur: Lanceur = lancer_reel, temps: Temps | None = None) -> None:
        self.exe = Path(exe)
        self.dossier = Path(dossier)
        self.lanceur = lanceur
        self.temps = temps or Temps()
        self.description = DescriptionOutil("supertuxkart", "SuperTuxKart", (T.JEU,), jeu=True,
                                            infos={"circuit": "black_forest"})
        self._n = 0

    def disponible(self) -> tuple[bool, str]:
        if self.exe.is_file():
            return True, ""
        return False, _introuvable("SuperTuxKart", self.exe)

    def arguments(self) -> list[str]:
        return [str(self.exe), *STK_OPTIONS, STK_MUET]

    def executer(self, charge: TypeCharge, duree_s: float, contexte: Contexte) -> Iterator[Tic | Fin]:
        if charge != T.JEU:
            raise OutilInutilisable(_mauvais_emploi("SuperTuxKart", charge))
        fait = 0.0
        mesures: list[float] = []
        while True:
            debut = self.temps.maintenant()
            # Dénominateur fixe, assez grand pour que l'avancement n'atteigne jamais 1 avant la fin (le dernier
            # passage peut déborder de la durée demandée) et ne recule jamais d'un passage à l'autre.
            fin = yield from self._passage(contexte, fait, max(duree_s, STK_PASSE_ATTENDUE_S) + STK_PASSE_MAX_S)
            if fin is None or fin.code_sortie != 0 or fin.plantage:
                if fin is not None:
                    yield fin
                return
            if fin.images_par_seconde is not None:
                mesures.append(fin.images_par_seconde)
            fait += self.temps.maintenant() - debut
            # Un passage de plus seulement s'il tient à peu près dans la durée demandée (au moins un passage).
            if fait + STK_PASSE_ATTENDUE_S / 2 >= duree_s:
                break
        yield Fin(images_par_seconde=statistics.fmean(mesures) if mesures else None)

    def _passage(self, contexte: Contexte, deja: float, total: float) -> Iterator[Tic]:
        """Un lancement. Renvoie (par `return`) la `Fin`, ou None s'il s'est arrêté avant la fin de la course."""
        self._n += 1
        configuration = self.dossier / "configuration"
        configuration.mkdir(parents=True, exist_ok=True)
        for ancien_rapport in configuration.rglob(STK_RAPPORT):
            ancien_rapport.unlink(missing_ok=True)
        t0 = self.temps.maintenant()
        sortie = self.dossier / f"supertuxkart_{self._n}.txt"
        ancien = os.environ.get(STK_VARIABLE_DOSSIER)
        os.environ[STK_VARIABLE_DOSSIER] = str(configuration)  # hérité par SuperTuxKart au lancement
        try:
            p = self.lanceur(self.arguments(), self.exe.parent, sortie, sortie.with_suffix(".err.txt"), False)
        finally:
            if ancien is None:
                os.environ.pop(STK_VARIABLE_DOSSIER, None)
            else:
                os.environ[STK_VARIABLE_DOSSIER] = ancien
        try:
            # Avancement au temps écoulé, mais figé après STK_PASSE_MAX_S : une course qui ne finit jamais
            # (fenêtre bloquée, jeu figé) est vue par le moteur comme un outil bloqué.
            yield from suivre(p, contexte, self.temps,
                              lambda e: (deja + min(e, STK_PASSE_MAX_S)) / max(total, 1e-9))
            code = p.poll()
        finally:
            fermer(p)
        if code not in (0, None):
            return Fin(code_sortie=code, message=_code("SuperTuxKart", code))
        texte = next((t for f in configuration.rglob(STK_RAPPORT) if (t := _lire(f))), "")
        if not texte and self.temps.maintenant() - t0 < STK_COURSE_S:
            return None  # fermé en pleine course, sans code d'erreur : « arrêté sans résultat » pour le moteur
        # Course finie, sortie normale, mais rapport introuvable : il ne sert qu'aux images par seconde.
        return Fin(images_par_seconde=images_par_seconde_stk(texte))


# ====================================================================== PresentMon
@dataclass
class ImagesParSeconde:
    images: int
    moyenne: float  # images par seconde
    un_pourcent_bas: float  # « 1 % low » : images par seconde du 99e centile des durées d'image


def arguments_presentmon(exe: Path, processus: str, fichier: Path, duree_s: int) -> list[str]:
    """Options de PresentMon 2.6.1 utilisées et validées à la partie 3."""
    return [str(exe), "--process_name", processus, "--output_file", str(fichier), "--timed", str(duree_s),
            "--terminate_after_timed", "--stop_existing_session"]


def analyser_presentmon(texte: str, application: str | None = None, ignorer_s: float = 5.0) -> ImagesParSeconde | None:
    """CSV de PresentMon (colonnes relevées sur le PC) → images par seconde, en ignorant les premières
    secondes (chargement, partie 3). Valeurs manquantes écrites « NA »."""
    lignes = list(csv.DictReader(texte.splitlines()))
    if application is not None:
        lignes = [ligne for ligne in lignes if (ligne.get("Application") or "").lower() == application.lower()]
    temps = [_nombre(ligne.get("TimeInMs")) for ligne in lignes]
    debut = min((t for t in temps if t is not None), default=None)
    if debut is None:
        return None
    durees = [d for ligne, t in zip(lignes, temps, strict=True)
              if t is not None and t - debut >= ignorer_s * 1000
              and (d := _nombre(ligne.get("MsBetweenPresents"))) is not None and d > 0]
    if not durees:
        return None
    durees.sort()
    p99 = durees[min(len(durees) - 1, math.ceil(0.99 * len(durees)) - 1)]
    return ImagesParSeconde(len(durees), 1000.0 / statistics.fmean(durees), 1000.0 / p99)


# ====================================================================== banc réel
@dataclass
class CheminsOutils:
    furmark: Path | None = None
    blender: Path | None = None
    blender_version: str = ""
    blender_appareil: str = ""
    memtest: Path | None = None
    memtest_appareil: str = "1"
    jeu: Path | None = None  # SuperTuxKart (facultatif : sans lui, la phase de jeu est sautée)
    charge_carte: Callable[[], float | None] | None = None  # utilisation de la carte réglée (choix du numéro)


def banc_reel(chemins: CheminsOutils, dossier: Path, carte: str | None, *, lanceur: Lanceur = lancer_reel,
              temps: Temps | None = None) -> Banc:
    """Banc des vrais outils (les absents restent listés : le moteur affiche les tests impossibles)."""
    outils: list[OutilDeTest] = []
    if chemins.furmark is not None:
        outils.append(ChargeFurmark(chemins.furmark, dossier / "furmark", carte, lanceur=lanceur, temps=temps))
    if chemins.blender is not None:
        outils.append(ScoreBlender(chemins.blender, chemins.blender_version, chemins.blender_appareil,
                                   dossier / "blender", carte, lanceur=lanceur, temps=temps))
    if chemins.memtest is not None:
        outils.append(ControleVram(chemins.memtest, chemins.memtest_appareil, lanceur=lanceur, temps=temps,
                                     charge_carte=chemins.charge_carte))
    if chemins.jeu is not None:
        outils.append(JeuSuperTuxKart(chemins.jeu, dossier / "supertuxkart", lanceur=lanceur, temps=temps))
    return Banc(outils)
