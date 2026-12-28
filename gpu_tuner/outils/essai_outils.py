"""Partie 5 de TESTS_PC.md : les vrais outils pilotés par Gpu-auto-tweak lui-même (adaptateurs de l'étape B3).

Lancé par le raccourci « Tests partie 5 » (script `outils_pc/partie5_outils.ps1`, qui appelle
`gpu-tuner-cli.exe essai-outils`). AUCUN réglage de la carte n'est modifié : comme à la partie 3, les outils
tournent aux réglages d'origine ; la carte n'est que LUE (capteurs, une fois par tic, comme pendant une
recherche). La différence avec la partie 3 : ce sont les adaptateurs du logiciel qui lancent, suivent,
arrêtent et lisent les outils. On vérifie ainsi, sur la vraie carte, ce que les tests ne peuvent que simuler :
- un relevé des capteurs au moins chaque seconde (écart maximal entre deux tics) ;
- l'avancement de chaque outil, et si le journal de FurMark s'écrit PENDANT le test ;
- les résultats lus (images par seconde, score de Blender, VRAM sans erreur) ;
- la fermeture des outils à la fin (et l'arrêt au-dessus de 85 °C, par sécurité).

Statut : simulé seulement (tests/test_essai_outils.py). À tester sur le PC.
"""

from __future__ import annotations

import contextlib
import statistics
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..langue import trt
from ..materiel.base import PiloteGPU
from ..materiel.essai_reglages import Sortie
from ..modeles import Echantillon, TypeCharge
from .base import Contexte, Fin, OutilDeTest, OutilInutilisable, Tic
from .processus import Groupe, Lanceur, Temps, environnement, lancer_reel
from .reels import (
    MEMTEST_DEBUT_LIGNES,
    ChargeFurmark,
    CheminsOutils,
    ControleVram,
    banc_reel,
    type_appareil,
    version_la_plus_recente,
)

FICHIER_RESULTATS = "resultats_partie5.txt"
TEMP_ARRET_C = 85.0  # aux réglages d'origine : 74 °C au plus sous FurMark (partie 3)
T = TypeCharge

# (outil, charge, durée en secondes ; 0 = durée propre à l'outil)
PLAN = [
    ("furmark2", T.LOURDE, 60),
    ("furmark2", T.LEGERE, 30),
    ("furmark2", T.CRENEAUX, 60),
    ("blender_benchmark", T.SCORE, 0),
    ("blender_benchmark", T.SCORE, 0),
    ("memtest_vulkan", T.VRAM, 90),
]

# commande(arguments, dossier, délai max) → (code, texte affiché)
Commande = Callable[[list[str], Path, float], tuple[int, str]]
DELAI_TELECHARGEMENT_S = 1800.0
DELAI_COMMANDE_S = 120.0


def commande_reelle(arguments: list[str], dossier: Path, delai: float) -> tuple[int, str]:
    """Un téléchargement peut durer des minutes : « Pause », « Arrêter » ou la fenêtre fermée l'arrêtent tout de suite."""
    from ..installation.reseau import ARRET

    try:
        p = subprocess.Popen(arguments, cwd=dossier, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                             env=environnement(arguments[0]),
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as e:
        return -1, f"(lancement impossible : {e})"
    groupe = Groupe(p)
    fin = time.monotonic() + delai
    try:
        while not ARRET.is_set() and time.monotonic() < fin:
            try:
                sortie, erreurs = p.communicate(timeout=0.5)
                return p.returncode, (sortie or "") + (erreurs or "")
            except subprocess.TimeoutExpired:
                continue
        p.kill()
    finally:
        groupe.fermer()
    with contextlib.suppress(subprocess.TimeoutExpired):  # un programme qu'il aurait lancé garde ses sorties ouvertes
        p.communicate(timeout=5)
    return -1, "(arrêté)" if ARRET.is_set() else f"(pas de réponse en {delai:.0f} s)"


def preparer_blender(exe: Path, commande: Commande, sortie: Sortie) -> tuple[str, str] | None:
    """Comme la partie 3 : version la plus récente, téléchargement de Blender et de la scène classroom (déjà
    là = rapide, à tester sur le PC), puis le type d'appareil (OPTIX, sinon CUDA, sinon HIP)."""
    dossier = exe.parent
    code, liste = commande([str(exe), "blender", "list"], dossier, DELAI_COMMANDE_S)
    version = version_la_plus_recente(liste)
    if version is None:
        sortie(trt("Blender : liste des versions illisible (code {code}) : {texte}", code=code,
                   texte=liste.strip()[-300:]))
        return None
    sortie(trt("Blender : version la plus récente {version}", version=version))
    for etape, arguments in (("Blender", [str(exe), "blender", "download", version]),
                             ("classroom", [str(exe), "scenes", "download", "--blender-version", version,
                                            "classroom"])):
        code, texte = commande(arguments, dossier, DELAI_TELECHARGEMENT_S)
        sortie(trt("Téléchargement de {fichier} : code {code}", fichier=etape, code=code))
        if code != 0:
            sortie(f"  {texte.strip()[-300:]}")
    code, appareils = commande([str(exe), "devices", "-b", version], dossier, DELAI_COMMANDE_S)
    appareil = type_appareil(appareils)
    sortie(trt("Appareils (code {code}) : {liste}", code=code, liste=" | ".join(
        ligne.strip() for ligne in appareils.splitlines() if ligne.strip())[:300]))
    if appareil is None:
        sortie(trt("Ni OPTIX, ni CUDA, ni HIP : Blender sauté."))
        return None
    sortie(trt("Type d'appareil choisi : {appareil}", appareil=appareil))
    return version, appareil


@dataclass
class Mesure:
    tics: int = 0
    dt_max: float = 0.0
    progression: float = 0.0
    duree_s: float = 0.0
    echantillons: list[Echantillon] = field(default_factory=list)
    fin: Fin | None = None
    arret: str = ""


def mesurer(outil: OutilDeTest, charge: TypeCharge, duree_s: float, pilote: PiloteGPU, contexte: Contexte,
            temps: Temps) -> Mesure:
    """Comme le moteur : capteurs relevés à chaque tic ; ici, arrêt simple au-dessus de 85 °C."""
    m = Mesure()
    t0 = temps.maintenant()
    ecoule = 0.0
    gen = outil.executer(charge, duree_s, contexte)
    try:
        for ev in gen:
            if isinstance(ev, Fin):
                m.fin = ev
                break
            assert isinstance(ev, Tic)
            m.tics += 1
            m.dt_max = max(m.dt_max, ev.dt)
            m.progression = ev.progression
            ecoule += ev.dt
            e = pilote.capteurs(ecoule)
            m.echantillons.append(e)
            if e.temp_gpu is not None and e.temp_gpu > TEMP_ARRET_C:
                m.arret = f"arrêté par sécurité : {e.temp_gpu:.0f} °C > {TEMP_ARRET_C:.0f} °C"
                break
    except OutilInutilisable as e:
        m.arret = f"outil inutilisable : {e}"
    finally:
        gen.close()  # ferme l'outil s'il tourne encore
    m.duree_s = temps.maintenant() - t0
    return m


def _plage(valeurs: list[float | None], unite: str) -> str:
    v = [x for x in valeurs if x is not None]
    if not v:
        return f"? {unite}"
    return f"{min(v):.0f}–{max(v):.0f} {unite}" if round(min(v)) != round(max(v)) else f"{v[0]:.0f} {unite}"


def decrire(nom: str, charge: TypeCharge, duree_s: float, m: Mesure) -> list[str]:
    titre = f"{nom}, charge {charge.value}" + (f" {duree_s:.0f} s" if duree_s else "")
    lignes = [f"\n--- {titre} ---"]
    if m.arret:
        lignes.append(f"Résultat : {m.arret}")
    elif m.fin is None:
        lignes.append("Résultat : arrêté sans résultat (fermé trop tôt sans code d'erreur)")
    else:
        f = m.fin
        details = [f"code {f.code_sortie}"]
        if f.score is not None:
            details.append(f"score {f.score:.2f}")
        if f.images_par_seconde is not None:
            details.append(f"{f.images_par_seconde:.0f} images/s")
        if charge == T.VRAM:
            details.append(f"{f.erreurs_memoire} erreur(s) de VRAM")
        if f.message:
            details.append(f.message)
        etat = "fin normale" if f.code_sortie == 0 and not f.plantage else "fin ANORMALE"
        lignes.append(f"Résultat : {etat} ({', '.join(details)})")
    lignes.append(f"Durée {m.duree_s:.0f} s ; {m.tics} relevés des capteurs, écart maximal {m.dt_max:.2f} s "
                  f"(au plus 1 s) ; avancement final {m.progression:.0%}")
    en_charge = [e for e in m.echantillons if (e.charge_pct or 0) >= 90]
    # Charge légère (synchronisation verticale) : la carte n'est jamais à 90 % ; on décrit alors les relevés
    # où elle travaille (au moins 10 %), sans quoi fréquence et puissance resteraient inconnues (partie 5 relancée).
    actifs = en_charge or [e for e in m.echantillons if (e.charge_pct or 0) >= 10]
    quoi = "en charge" if en_charge else "actifs (charge partielle)"
    usages = [e.charge_pct for e in actifs if e.charge_pct is not None]
    lignes.append(f"Carte : {len(actifs)} relevés {quoi} sur {len(m.echantillons)} ; "
                  f"{_plage([e.freq_gpu for e in actifs], 'MHz')} (médiane "
                  f"{statistics.median([e.freq_gpu for e in actifs if e.freq_gpu is not None] or [0]):.0f}) ; "
                  f"{_plage([e.temp_gpu for e in m.echantillons], '°C')} ; puissance médiane "
                  f"{statistics.median([e.puissance_w for e in actifs if e.puissance_w is not None] or [0]):.0f} W ; "
                  f"utilisation médiane {statistics.median(usages or [0]):.0f} %")
    if m.echantillons:
        bridees = sum(1 for e in m.echantillons if e.bride_puissance or e.bride_thermique) / len(m.echantillons)
        # Le moteur juge une charge légère « non concluante » au-delà de 25 % (SPEC §10.3).
        lignes.append(f"Bridée par la puissance ou la chaleur : {bridees:.0%} des relevés")
    return lignes


def essai(pilote: PiloteGPU, chemins: CheminsOutils, dossier: Path, *, lanceur: Lanceur = lancer_reel,
          temps: Temps | None = None, commande: Commande = commande_reelle,
          afficher: Callable[[str], None] = print) -> bool:
    """Toute la partie 5. Renvoie True si chaque outil présent a donné une fin normale."""
    temps = temps or Temps()
    dossier.mkdir(parents=True, exist_ok=True)
    sortie = Sortie(dossier / FICHIER_RESULTATS, afficher, ajouter=False)
    sortie("Gpu-auto-tweak : TESTS_PC.md, partie 5 : les outils pilotés par Gpu-auto-tweak (aucun réglage modifié)")
    info = pilote.identifier()
    sortie(f"Carte : {info.nom} (pilote {info.pilote_version})")
    avant = pilote.lire_reglage()
    sortie(f"Réglages de la carte (lus, jamais écrits) : {avant.en_dict()}")
    if chemins.blender is not None and chemins.blender.is_file():
        sortie("\n--- Préparation de Blender ---")
        prepare = preparer_blender(chemins.blender, commande, sortie)
        if prepare is not None:
            chemins.blender_version, chemins.blender_appareil = prepare
    if chemins.charge_carte is None:  # choix du numéro de carte de memtest_vulkan : la carte réglée travaille-t-elle ?
        chemins.charge_carte = lambda: pilote.capteurs(temps.maintenant()).charge_pct
    banc = banc_reel(chemins, dossier / "partie5_outils", info.nom, lanceur=lanceur, temps=temps)
    for outil, pourquoi in banc.manquants():
        sortie(f"Absent : {outil.description.nom} — {pourquoi}")
    contexte = Contexte(pas_echantillon_s=1.0)
    tout_ok = True
    vus = 0
    for id_, charge, duree in PLAN:
        outil = next((o for o in banc.disponibles() if o.description.id == id_), None)
        if outil is None:
            continue
        vus += 1
        m = mesurer(outil, charge, duree, pilote, contexte, temps)
        for ligne in decrire(outil.description.nom, charge, duree, m):
            sortie(ligne)
        if isinstance(outil, ChargeFurmark) and outil.journal_vivant is not None:
            sortie(f"Journal de FurMark écrit pendant le test : {'oui' if outil.journal_vivant else 'NON'} "
                   f"({outil.journal_lignes} lignes de la carte)")
        if isinstance(outil, ControleVram):
            sortie(f"Numéro de carte : {outil.appareil if outil.verifie else 'aucun vérifié'} (essayés : "
                   f"{', '.join(outil.numeros_essayes) or 'aucun'} ; vérifié par l'utilisation de la carte réglée)")
            sortie("Début du journal de memtest_vulkan (liste des cartes, à relever) :")
            for ligne in outil.debut_journal.splitlines()[:MEMTEST_DEBUT_LIGNES]:
                sortie(f"  | {ligne}")
        ok = (not m.arret and m.fin is not None and m.fin.code_sortie == 0 and not m.fin.plantage
              and not m.fin.erreurs_memoire and m.dt_max <= contexte.pas_echantillon_s)
        tout_ok = tout_ok and ok
    apres = pilote.lire_reglage()
    sortie(f"\nRéglages de la carte à la fin : {'inchangés' if apres == avant else 'DIFFÉRENTS'} ({apres.en_dict()})")
    sortie(f"Résumé : {vus} essai(s), {'tous normaux' if tout_ok and vus else 'à regarder'}")
    return tout_ok and vus > 0
