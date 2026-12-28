"""Interface en ligne de commande, pour les tests et le développement. Les messages suivent la langue de Windows :
français, sinon anglais ; l'aide (--help) et les essais sur la vraie carte de TESTS_PC.md restent en français.

Mode SIMULÉ par défaut. Le vrai matériel exige --hardware ET une confirmation tapée au clavier
(lancé par l'utilisateur uniquement) : recherche sur la vraie carte (interface/materiel.py),
reprise, et remise de l'origine (sans phrase). AMD : pas encore (B8).
Exceptions :
- `tests-pc` LIT la vraie carte (TESTS_PC.md, tests 1 à 5) sans rien modifier ;
- `essai-reglages --confirme` (TESTS_PC.md, partie 4, lancé par l'utilisateur depuis son raccourci) écrit deux
  réglages minimes par la garde : plafond 2000 MHz et +15 MHz, origine remise (materiel/essai_reglages.py) ;
- `essai-outils --confirme` (TESTS_PC.md, partie 5) lance les vrais outils de test par leurs adaptateurs, aux
  réglages d'origine : la carte est seulement LUE (outils/essai_outils.py).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from .. import EDITION_PUBLIEE, __version__, config, langue
from ..config import Options, Temperatures
from ..fichiers import chemin_lisible
from ..journal import Journal, lire_journal
from ..langue import OUI, tr, trt
from ..materiel.choix import ChoixImpossible, choisir_carte
from ..materiel.simulation import SCENARIOS, creer_scenario, pilote_pour
from ..materiel.simulation.carte import CarteSimulee, RedemarrageSimule
from ..modeles import Duree, Mode, Reglage
from ..moteur import Session
from ..outils.simules import banc_simule
from ..rapport.rapport import PHASES, exporter_anonyme, resume_console, statut_court
from ..rapport.rapport import ecrire as ecrire_rapport
from ..securite.surveillant import LienSurveillant, SurveillantAbsent
from ..simulation import PAS_SIMULATION_S
from ..systeme.simule import SystemeSimule
from ..systeme.windows import signaler_ouvert

PHRASE_CONFIRMATION = "J'AI COMPRIS"
# Pas à la racine du disque : n'importe quel compte du PC y prépare un dossier (un lien vers un fichier de Windows, par
# exemple), où ce programme lancé en administrateur irait écrire.
DOSSIER_TESTS = "tests"
AIDE_SORTIE = f"dossier du résultat (défaut : « {DOSSIER_TESTS} », dans le dossier des données)"


def dossier_defaut() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(Path.home(), ".local", "share")
    return Path(base) / "gpu-tuner"


def analyser(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="gpu-tuner", description=(
        "Trouve le meilleur réglage validé de votre carte graphique (NVIDIA ou AMD). "
        "Par défaut : mode SIMULÉ, aucun matériel n'est touché."))
    p.add_argument("--version", action="version", version=f"Gpu-auto-tweak {__version__}")
    p.add_argument("--dossier", type=Path, default=None, help="dossier des données (journal, profil, rapports)")
    p.add_argument("--langue", default=None, help=argparse.SUPPRESS)  # « de », « pt-BR »… ; sinon celle de Windows
    p.add_argument("--hardware", action="store_true",
                   help="utiliser le VRAI matériel (confirmation tapée obligatoire)")
    sp = p.add_subparsers(dest="commande", required=True)

    def simulation(q: argparse.ArgumentParser) -> None:
        q.add_argument("--simulation", choices=sorted(SCENARIOS), default="nvidia",
                       help="GPU simulé (mode par défaut pendant le développement)")
        q.add_argument("--graine", type=int, default=1, help="numéro du GPU simulé")
        q.add_argument("--absents", default="", help="outils simulés absents, ex. : jeu,memoire")
        q.add_argument("--carte", type=int, default=None,
                       help="numéro de la carte à régler si le PC a plusieurs cartes dédiées")

    d = sp.add_parser("diagnostic", help="vérifier la carte, le pilote et les outils (ne modifie rien)")
    simulation(d)
    d.add_argument("--json", action="store_true")
    d.add_argument("--amd", action="store_true",
                   help="avec --hardware : lire les cartes AMD (ADLX), y compris un GPU intégré ; ne modifie rien")

    r = sp.add_parser("rechercher", help="lancer une recherche")
    simulation(r)
    r.add_argument("--mode", choices=[m.value for m in Mode], required=True,
                   help="oc = overclocking seul, oc-uv = overclocking + undervolting, uv = undervolting seul")
    r.add_argument("--duree", choices=[x.value for x in Duree], default="normale")
    r.add_argument("--temp-max-gpu", type=float, default=Temperatures().gpu,
                   help="température maximale de la carte (jamais plus de 83 °C)")
    r.add_argument("--perte-max", type=float, default=2.0, help="mode uv : perte de performance max (%%)")
    r.add_argument("--autoriser-puissance", type=int, default=None,
                   help="mode oc : limite de puissance relevée au maximum du fabricant par défaut ; N = au plus "
                        "+N %%, 0 = limite d'origine. Modes oc-uv et uv : toujours la limite d'origine")
    r.add_argument("--vram", choices=["oui", "non", "defaut"], default="defaut")
    r.add_argument("--sans-surveillant", action="store_true", help=argparse.SUPPRESS)  # tests seulement
    r.add_argument("--oui", action="store_true",
                   help="confirmer la reprise d'une recherche interrompue sans terminal (tâche planifiée)")
    r.add_argument("--usine", action="store_true",
                   help="si les réglages de départ ne sont pas ceux d'usine, partir des réglages d'usine")
    r.add_argument("--ia", action="store_true", help="couche IA locale facultative (désactivée par défaut)")
    r.add_argument("--ralentir-ms", type=float, default=0.0, help=argparse.SUPPRESS)  # tests d'arrêt brutal

    rp = sp.add_parser("reprendre", help="reprendre une recherche interrompue ou en pause (confirmation demandée)")
    rp.add_argument("--oui", action="store_true", help="confirmer sans terminal")
    rp.add_argument("--carte", type=int, default=None, help=argparse.SUPPRESS)
    rp.add_argument("--sans-surveillant", action="store_true", help=argparse.SUPPRESS)  # tests seulement
    rp.add_argument("--automatique", action="store_true",
                    help="vraie carte : lancée par la tâche planifiée après un plantage (sans phrase, seulement "
                         "si la recherche en cours l'a autorisé)")
    for q in (r, rp):  # vraie carte seulement (--hardware) : outils trouvés par le script de la partie 6
        q.add_argument("--furmark", type=Path, default=None, help="vraie carte : chemin de FurMark 2")
        q.add_argument("--blender", type=Path, default=None, help="vraie carte : chemin de benchmark-launcher-cli")
        q.add_argument("--memtest", type=Path, default=None, help="vraie carte : chemin de memtest_vulkan")
        q.add_argument("--jeu", type=Path, default=None,
                       help="vraie carte : chemin de supertuxkart.exe (facultatif : charge de jeu)")
        q.add_argument("--copie", type=Path, default=None,
                       help="vraie carte : copier tout ce qui est affiché dans ce fichier à la fin")
    sp.add_parser("restaurer", help="remettre les réglages d'origine")
    sp.add_parser("demarrage", help="appelée par la tâche de démarrage de Windows : remet le réglage appliqué "
                                    "(seulement s'il est toujours valable)")
    sp.add_parser("desinstallation", help="appelée par le désinstalleur : remet l'origine, désactive le profil")
    ra = sp.add_parser("rapport", help="exporter le rapport")
    ra.add_argument("--anonyme", action="store_true", help="retirer toute information personnelle")
    sp.add_parser("arreter-ventilateurs", help="appelée par l'installateur avant une mise à jour : arrête le programme "
                  "qui suit la courbe des ventilateurs (la carte s'en occupe en attendant)")
    sp.add_parser("installer-outils", help="trouve ou installe les outils de test (téléchargés chez leur "
                                           "éditeur et vérifiés) ; ne touche pas à la carte")
    tp = sp.add_parser("tests-pc", help="tests du PC en LECTURE SEULE (TESTS_PC.md, tests 1 à 5) : lit la "
                                        "vraie carte, ne modifie rien, écrit un fichier à renvoyer")
    tp.add_argument("--sortie", type=Path, default=None, help=AIDE_SORTIE)
    tp.add_argument("--sans-bloc-notes", action="store_true", help="ne pas ouvrir le résultat à la fin")
    er = sp.add_parser("essai-reglages", help="TESTS_PC.md partie 4 (tests 14 à 16) : premiers réglages RÉELS, "
                                              "minimes (plafond 2000 MHz, +15 MHz), remis à l'origine")
    er.add_argument("--etape", type=int, choices=[1, 2], default=1,
                    help="1 : tests 14, 15 et début du 16 ; 2 : après le redémarrage")
    er.add_argument("--furmark", type=Path, default=None, help="chemin de FurMark pour la charge du test 14")
    er.add_argument("--sortie", type=Path, default=None, help=AIDE_SORTIE)
    er.add_argument("--confirme", action="store_true",
                    help="obligatoire : sans lui, rien n'est écrit (passé par le script de la partie 4)")
    eo = sp.add_parser("essai-outils", help="TESTS_PC.md partie 5 : les vrais outils de test lancés par Gpu-auto-tweak "
                                            "(aucun réglage modifié, environ 10 minutes)")
    eo.add_argument("--furmark", type=Path, default=None, help="chemin de FurMark 2 (furmark.exe)")
    eo.add_argument("--blender", type=Path, default=None, help="chemin de benchmark-launcher-cli.exe")
    eo.add_argument("--memtest", type=Path, default=None, help="chemin de l'exécutable de memtest_vulkan")
    eo.add_argument("--sortie", type=Path, default=None, help=AIDE_SORTIE)
    eo.add_argument("--confirme", action="store_true",
                    help="obligatoire : sans lui, aucun outil n'est lancé (passé par le script de la partie 5)")
    return p.parse_args(argv)


# ---------------------------------------------------------------- matériel réel : confirmation
def confirmer_materiel(entree=input) -> bool:
    print("\n⚠  " + trt("MODE MATÉRIEL RÉEL"))
    print(trt("Gpu-auto-tweak va modifier les réglages de votre carte graphique, dans les limites du pilote.\n"
              "Enregistrez votre travail et fermez les autres applications : un réglage instable peut faire\n"
              "planter un jeu, le pilote ou le PC (les réglages d'origine sont alors rétablis).\n"
              "Pour continuer, tapez exactement : {phrase}", phrase=PHRASE_CONFIRMATION))
    try:
        return entree("> ").strip() == PHRASE_CONFIRMATION
    except EOFError:
        return False


def mode_materiel(a: argparse.Namespace, dossier: Path, entree=input, materiel: object = None) -> int:
    """Vraie carte, NVIDIA ou AMD. `restaurer` remet l'origine sans phrase (retour arrière) ; `rechercher` et
    `reprendre` exigent la phrase tapée, sauf `reprendre --automatique` (tâche planifiée après un plantage) :
    elle ne reprend que la recherche pour laquelle la phrase a été tapée (accord noté), au plus 5 fois."""
    from . import materiel as reel

    if a.commande == "restaurer":
        return reel.remettre_origine(dossier)
    if a.commande == "demarrage":  # tâche de démarrage : aucune phrase, ne remet qu'un résultat appliqué
        return reel.demarrage(dossier)
    if a.commande == "reprendre" and getattr(a, "automatique", False):
        return reel.reprendre_automatique(a, dossier, materiel)  # type: ignore[arg-type]
    if a.commande not in ("rechercher", "reprendre"):
        print(trt("« {commande} » n'existe pas encore sur la vraie carte (diagnostic, rechercher, reprendre, "
                  "restaurer et demarrage seulement). Rien n'a été modifié.", commande=a.commande))
        return 2
    if not confirmer_materiel(entree):
        print(trt("Confirmation non reçue : rien n'a été modifié."))
        return 1
    if a.commande == "reprendre":
        return reel.reprendre(a, dossier, materiel)  # type: ignore[arg-type]
    return reel.rechercher(a, dossier, options_depuis(a), materiel=materiel)  # type: ignore[arg-type]


# ---------------------------------------------------------------- simulation persistante
def carte_simulee(a: argparse.Namespace, dossier: Path) -> CarteSimulee:
    return carte_pour(dossier, getattr(a, "simulation", None), getattr(a, "graine", None))


def carte_pour(dossier: Path, scenario: str | None, graine: int | None) -> CarteSimulee:
    """L'état de la carte simulée est gardé dans un fichier, comme celui d'un vrai pilote."""
    etat = dossier / "etat_carte.json"
    meta = dossier / "simulation.json"
    voulu = {"scenario": scenario, "graine": graine}
    if etat.exists() and meta.exists():
        ancien = json.loads(meta.read_text(encoding="utf-8"))
        if voulu["scenario"] is None or ancien == voulu:
            return CarteSimulee.charger(etat)
    if voulu["scenario"] is None:
        raise SystemExit(trt("Aucune simulation en cours dans ce dossier."))
    carte = creer_scenario(voulu["scenario"], voulu["graine"])
    carte.chemin = str(etat)
    carte.sauvegarder()
    meta.write_text(json.dumps(voulu), encoding="utf-8")
    return carte


def _etape(francais: str) -> str:
    """Les étapes du moteur (la fenêtre les dit autrement : ETAPES_SIMPLES)."""
    return {"Recherche à gros pas puis à pas fins": trt("Recherche à gros pas puis à pas fins"),
            "Marges de sécurité, validation longue et mesure finale":
                trt("Marges de sécurité, validation longue et mesure finale")}.get(francais) or tr(francais)


def afficher(evt: str, d: object) -> None:
    if evt == "etape":
        print(f"\n== {_etape(str(d))}")
    elif evt == "verdict":
        r = d  # type: ignore[assignment]
        motif = f" — {r.motifs[0]}" if r.motifs else ""  # type: ignore[attr-defined]
        phase = tr(PHASES.get(r.phase, r.phase))  # type: ignore[attr-defined]
        ligne = f"{trt('essai')} {r.numero:3d} [{phase}] {r.reglage.cle():70}"  # type: ignore[attr-defined]
        print(f"  {ligne} → {r.verdict.libelle}{motif}")  # type: ignore[attr-defined]


def verifier_choix_carte(a: argparse.Namespace, carte: CarteSimulee) -> str | None:
    """SPEC.md §16 cas 1 : la simulation n'a qu'une carte ; avec plusieurs cartes, le choix est obligatoire."""
    try:
        choisir_carte([pilote_pour(carte).identifier()], getattr(a, "carte", None))
    except ChoixImpossible as e:
        return str(e)
    return None


def cmd_diagnostic(a: argparse.Namespace, dossier: Path) -> int:
    carte = creer_scenario(a.simulation, a.graine)
    erreur = verifier_choix_carte(a, carte)
    if erreur:
        print(erreur)
        return 3
    absents = tuple(x for x in a.absents.split(",") if x)
    session = Session(pilote_pour(carte), banc_simule(carte, absents), SystemeSimule(carte),
                      Journal(dossier / "diagnostic.jsonl"), Options())
    d = session.verifier()
    if a.json:
        print(json.dumps({"carte": d.info.nom, "pilote": d.info.pilote_version, "prise_en_charge": d.info.prise_en_charge,
                          "bloquants": d.bloquants, "avertissements": d.avertissements,
                          "outils_manquants": d.outils_manquants, "charges_impossibles": d.charges_impossibles},
                         ensure_ascii=False, indent=2))
    else:
        print(trt("Carte : {carte} ({generation}) — pilote {pilote}  [SIMULÉE]", carte=d.info.nom,
                  generation=d.info.generation, pilote=d.info.pilote_version))
        print(trt("Prise en charge : oui (expérimental)") if d.info.prise_en_charge else trt("Prise en charge : NON"))
        for b in d.bloquants:
            print(f"  ✖ {b}")
        for w in d.avertissements:
            print(f"  ⚠ {w}")
        for o in d.outils_manquants:
            print("  ✖ " + trt("Outil manquant : {outil}", outil=o))
        if d.charges_impossibles:
            print("  " + trt("Tests impossibles faute d'outil : {tests}", tests=", ".join(d.charges_impossibles)))
        print(trt("Recherche possible.") if d.possible
              else trt("Recherche impossible : voir ci-dessus. Rien n'a été modifié."))
    assert not carte.appels_ecriture  # le diagnostic ne modifie jamais rien
    return 0 if d.possible else 3


def cmd_diagnostic_reel(a: argparse.Namespace) -> int:
    """Diagnostic de la VRAIE carte NVIDIA, en lecture seule (partie B, étape B1). À tester sur le PC."""
    from ..materiel import lecture_pc
    try:
        d = lecture_pc.diagnostic_gpu_tuner()
    except Exception as e:  # noqa: BLE001 - bibliothèque absente, pas de carte NVIDIA, pilote muet…
        print(trt("Lecture de la carte NVIDIA impossible : {erreur}. Rien n'a été modifié.",
                  erreur=f"{type(e).__name__}: {e}"))
        return 3
    try:
        d["tension_nvapi_mV"] = lecture_pc.lire_tension_nvapi()
    except Exception as e:  # noqa: BLE001
        d["tension_nvapi_mV"] = f"non disponible ({type(e).__name__}: {e})"
    try:  # B4 : ce que Gpu-auto-tweak voit de Windows (lecture seule)
        from ..systeme.windows import diagnostic_systeme
        d["windows"] = diagnostic_systeme()
    except Exception as e:  # noqa: BLE001 - pas Windows, fonction absente…
        d["windows"] = f"non disponible ({type(e).__name__}: {e})"
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        c = d["carte"]
        print(trt("Carte : {carte} ({generation}) — pilote {pilote}  [RÉELLE, lecture seule]", carte=c["nom"],
                  generation=c["generation"], pilote=c["pilote"]))
        print(trt("Prise en charge : oui (expérimental)") if d["prise_en_charge"]
              else trt("Prise en charge : NON — {raison}", raison=d["raison"]))
        decalages = ", ".join(f"{k} → {v}" for k, v in d["fonctions_decalage"].items())
        print(trt("Fonctions de décalage : {fonctions}", fonctions=decalages or "—"))
        for cle, etat in d["capacites"].items():
            print(f"  {cle}: {etat}")
        print(trt("Tension (NVAPI) : {tension}", tension=d["tension_nvapi_mV"]))
        w = d["windows"]
        print("Windows: " + (" ; ".join(f"{k} = {v}" for k, v in w.items()) if isinstance(w, dict) else str(w)))
        print(trt("Rien n'a été modifié."))
    return 0 if d["prise_en_charge"] else 3


def cmd_diagnostic_amd(a: argparse.Namespace, adlx=None) -> int:
    """Cartes AMD vues par ADLX, en lecture seule (B8 : vérifier la liaison, même sur un GPU intégré).
    Aucune carte AMD n'est réglée par Gpu-auto-tweak pour l'instant. À tester sur le PC."""
    from ..materiel.lecture_amd import diagnostic_amd
    try:
        d = diagnostic_amd(adlx)
    except Exception as e:  # noqa: BLE001 - liaison absente, pas de pilote AMD…
        print(f"Lecture AMD (ADLX) impossible : {type(e).__name__}: {e}. Rien n'a été modifié.")
        return 3
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        print(f"ADLX (liaison {d['liaison']}) : {d['nombre_de_cartes']} carte(s) AMD  [RÉELLES, lecture seule]")
        for c in d["cartes"]:
            print(f"- {c['nom']} ({c['type']}) — pilote {c['pilote']}")
            g = c["gpu_tuner"]
            if isinstance(g, dict):
                print("  Réglable par Gpu-auto-tweak : " + ("oui (expérimental)" if g["prise_en_charge"]
                                                       else f"non — {g['raison']}"))
            else:
                print(f"  Gpu-auto-tweak : {g}")
            print(f"  Capteurs : {c['capteurs']}")
        print("Rien n'a été modifié. Pour le rapport complet : ajouter --json.")
    return 0


def options_depuis(a: argparse.Namespace) -> Options:
    t = Temperatures(gpu=a.temp_max_gpu)
    vram = None if a.vram == "defaut" else a.vram == "oui"
    return Options(mode=Mode(a.mode), duree=Duree(a.duree), temperatures=t, perte_max=a.perte_max / 100,
                   autoriser_puissance_pct=a.autoriser_puissance, vram=vram, ia=a.ia)


def cmd_rechercher(a: argparse.Namespace, dossier: Path, options: Options | None = None,
                   reprise: bool = False) -> int:
    carte = carte_simulee(a, dossier)
    erreur = verifier_choix_carte(a, carte)
    if erreur:
        print(erreur)
        return 3
    options = options or options_depuis(a)
    absents = tuple(x for x in getattr(a, "absents", "").split(",") if x)
    ralentir = getattr(a, "ralentir_ms", 0.0) / 1000
    lien = None
    if not getattr(a, "sans_surveillant", False):
        # Le surveillant doit être prêt AVANT la moindre écriture ; sinon, aucune recherche.
        lien = LienSurveillant(dossier, temp_max=config.seuil_gpu(options.temperatures, None), avant_signal=carte.sauvegarder)
        try:
            lien.demarrer()
        except SurveillantAbsent as e:
            print(f"\n{e}")
            return 6

    def battement() -> None:
        if ralentir:
            time.sleep(ralentir)
        if lien is not None:
            lien.battement()

    conseiller = None
    if options.ia:
        from ..ia.conseiller import ConseillerOllama
        conseiller = ConseillerOllama()

    redemarrage_simule = [False]

    def confirmer() -> bool:
        if getattr(a, "oui", False):
            return True
        if redemarrage_simule[0]:
            # Démonstration : le « redémarrage » a lieu pendant cette même commande, que l'utilisateur vient de
            # lancer ; la relance simulée vaut confirmation. Une vraie relance demande toujours.
            print(trt("(simulation : reprise après le redémarrage simulé)"))
            return True
        if not sys.stdin.isatty():
            # §12.7 : la reprise exige une confirmation ; sans terminal, personne ne peut la donner.
            print(trt("Une recherche a été interrompue ou mise en pause : reprise NON confirmée (pas de terminal). "
                      "Les réglages d'origine sont remis. Pour reprendre sans terminal : --oui."))
            return False
        rep = input(trt("Une recherche a été interrompue (plantage ou redémarrage) ou mise en pause. Un essai "
                        "interrompu sera marqué instable. Reprendre ? [o/N]") + " ")
        return rep.strip().lower() in OUI

    def proposer_usine(actuel: Reglage, usine: Reglage) -> bool:
        if getattr(a, "usine", False):
            return True
        if not sys.stdin.isatty():
            return False
        ecarts = ", ".join(f"{k} = {actuel[k]} ≠ {usine[k]}" for k in actuel if actuel[k] != usine.get(k))
        rep = input(trt("Les réglages actuels de la carte ne sont pas ceux d'usine ({ecarts}). Ils sont sauvegardés. "
                        "Partir des réglages d'usine ? [o/N]", ecarts=ecarts) + " ")
        return rep.strip().lower() in OUI

    res = None
    try:
        while True:
            session = Session(pilote_pour(carte), banc_simule(carte, absents), SystemeSimule(carte),
                              Journal(dossier / "essais.jsonl"), options, battement=battement,
                              observateur=afficher, conseiller=conseiller, confirmer_reprise=confirmer,
                              dossier=dossier, pas_echantillon_s=PAS_SIMULATION_S, reprise=reprise,
                              proposer_usine=proposer_usine)
            try:
                res = session.rechercher()
                break
            except RedemarrageSimule:
                print("\n!! " + trt("Le PC simulé a redémarré : le logiciel est relancé et reprend depuis le journal."))
                reprise = False  # la relance reprend d'elle-même la recherche interrompue
                redemarrage_simule[0] = True
    finally:
        carte.sauvegarder()
        if lien is not None:
            # « Fin normale » seulement si l'origine a été relue ; sinon le surveillant reste et réessaie.
            lien.terminer(res is not None and res.origine_remise)
    j, h = ecrire_rapport(res, dossier)
    print("\n" + trt("Résultat : {resultat}", resultat=statut_court(res.statut))
          + (f" — {res.motif}" if res.motif else ""))
    for w in res.avertissements:
        print(f"  ⚠ {w}")
    if res.final is not None:
        print(trt("Meilleur réglage validé : {reglage}", reglage=res.final.cle()))
        print(trt("(réglages d'origine remis ; le profil est enregistré dans profil.json)"))
    for ligne in resume_console(res):
        print(ligne)
    print(trt("Rapport : {fichier}", fichier=h))
    if res.statut == "restauration_echouee":
        return 5
    return 0 if res.statut in ("valide", "aucun") else 4


def cmd_reprendre(a: argparse.Namespace, dossier: Path) -> int:
    contenu = lire_journal(dossier / "essais.jsonl")
    if not contenu.recherche_en_cours():
        print(trt("Aucune recherche interrompue ou en pause à reprendre."))
        return 1
    d = contenu.chaine_de_reprise()[-1][0]
    options = Options(mode=Mode(d["mode"]), duree=Duree(d["duree"]))
    options.reprendre_limites(d.get("limites"))  # ici aussi : le surveillant est lancé avec, avant le moteur
    a.simulation = None
    return cmd_rechercher(a, dossier, options, reprise=True)


def cmd_restaurer(a: argparse.Namespace, dossier: Path) -> int:
    from ..securite.surveillant import restaurer
    ok = restaurer(dossier, "demande de l'utilisateur")
    if ok is None:
        print(trt("Rien à restaurer (aucune simulation dans ce dossier)."))
        return 1
    if not ok:
        print(trt("ÉCHEC : les réglages d'origine n'ont pas pu être remis (relecture différente ou pilote muet). "
                  "Redémarrez le PC ; sur une carte AMD, remettez aussi les réglages par défaut dans le logiciel AMD."))
        return 5
    print(trt("Réglages d'origine remis (relecture confirmée)."))
    return 0


def cmd_demarrage(a: argparse.Namespace, dossier: Path) -> int:
    """Simulation : la tâche de démarrage sur la carte simulée du dossier."""
    from .materiel import demarrage_dans

    return demarrage_dans(dossier, None, arret_anormal=False)


def cmd_desinstallation(a: argparse.Namespace, dossier: Path) -> int:
    """Appelée par le désinstalleur ([UninstallRun] de installateur/gpu-tuner.iss)."""
    from ..securite import ventilateurs, ventilateurs_amd
    from ..securite.surveillant import restaurer
    from ..systeme import reprise_auto, tache_demarrage
    from ..ventilation import AUTOMATIQUE, lire_choix

    choix = lire_choix(dossier / "materiel")
    essais = dossier / "materiel" / ventilateurs_amd.FICHIER_ESSAIS  # courbe d'un test coupé net, encore dans le pilote
    if choix.actif or essais.exists() or ventilateurs.en_marche(dossier / "materiel"):  # la carte reprend la main
        choix.choix = AUTOMATIQUE
        ventilateurs.choisir(dossier / "materiel", choix, reprise_auto.executer_reel)
    tache_demarrage.supprimer_tache()  # plus rien n'est remis au démarrage de Windows
    reprise_auto.supprimer_tache()  # ni relance d'une recherche coupée par un plantage
    reel = dossier / "materiel" / "profil.json"
    remises: list[bool | None] = []
    if reel.exists():
        remises.append(restaurer(dossier / "materiel", "désinstallation de Gpu-auto-tweak"))
        reel.replace(reel.with_name("profil.desactive.json"))
    remises.append(restaurer(dossier, "désinstallation de Gpu-auto-tweak"))
    if False in remises:
        print("ÉCHEC de la remise des réglages d'origine : redémarrez le PC ; sur une carte AMD, remettez aussi "
              "les réglages par défaut dans le logiciel AMD.")
    elif True in remises:
        print("Réglages d'origine remis.")
    profil = dossier / "profil.json"
    if profil.exists():  # plus rien ne sera réappliqué au démarrage
        profil.replace(dossier / "profil.desactive.json")
        print("Profil désactivé : aucun réglage ne sera plus appliqué au démarrage.")
    import shutil

    from ..installation.automatique import DOSSIER, dossier_telecharges

    telecharges = {dossier / DOSSIER, dossier_telecharges(dossier / "materiel")}  # ancien endroit, et l'actuel
    outils: list[str] = []
    for registre in {*dossier.rglob("installes.json"), *(d / "installes.json" for d in telecharges)}:
        if not registre.is_file():
            continue
        try:
            outils += [str(x) for x in json.loads(registre.read_text(encoding="utf-8"))]
        except (OSError, ValueError, TypeError, RecursionError):  # fichier abîmé
            continue
    if outils:
        print("Outils installés par Gpu-auto-tweak (les autres ne sont jamais touchés) : " + ", ".join(outils))
        print("Leur désinstallation guidée est faite en partie B ; vous pouvez les retirer depuis Windows.")
    presents = [d for d in telecharges if d.is_dir()]
    for externes in presents:  # copies décompressées par Gpu-auto-tweak seul (Blender Benchmark, SuperTuxKart : ~2 Go)
        shutil.rmtree(externes, ignore_errors=True)
    if presents:
        print("Outils téléchargés par Gpu-auto-tweak effacés (Blender Benchmark, SuperTuxKart). FurMark 2, installé "
              "dans Windows, se retire depuis les applications installées.")
    return 5 if False in remises else 0


def cmd_installer_outils(dossier: Path) -> int:
    """Outils de test prêts dès l'installation (sinon, l'interface réessaie au premier lancement)."""
    from ..installation.automatique import OutilsIndisponibles, preparer
    from .materiel import dossier_materiel

    d = dossier_materiel(dossier)
    d.mkdir(parents=True, exist_ok=True)
    try:
        chemins = preparer(d)
    except OutilsIndisponibles as e:
        print(e)
        return 2
    for nom, chemin in chemins.items():
        print(f"{nom} : {chemin}")
    return 0


def cmd_arreter_ventilateurs(dossier: Path) -> int:
    """Avant une mise à jour ([Code] de installateur/gpu-tuner.iss) : le programme qui suit la courbe tient les anciens
    fichiers ouverts. Le choix de l'utilisateur est gardé : la fenêtre, ou le démarrage de Windows, le relance."""
    from ..securite import ventilateurs

    return 0 if ventilateurs.arreter(dossier / "materiel") else 1


def cmd_tests_pc(a: argparse.Namespace, dossier: Path) -> int:
    """Tests 1 à 5 de TESTS_PC.md en lecture seule (raccourci « Tester mon PC » de l'installateur)."""
    from ..materiel import lecture_pc
    print(trt("Tests du PC en LECTURE SEULE : aucun réglage de la carte n'est modifié. Environ une minute."))
    fichier = lecture_pc.tests_pc(a.sortie or dossier / DOSSIER_TESTS)
    print("\n" + trt("Terminé. Aucun réglage de la carte n'a été modifié."))
    print(trt("Ouvrez ce fichier, faites Ctrl+A puis Ctrl+C, et collez tout dans votre message :")
          + f"\n    {chemin_lisible(fichier)}")
    if not a.sans_bloc_notes and os.name == "nt":
        os.startfile(fichier)  # type: ignore[attr-defined]  # Bloc-notes (éditeur .txt par défaut)
    if getattr(sys, "frozen", False) and sys.stdin is not None and sys.stdin.isatty():
        try:  # lancé par le raccourci : la fenêtre se fermerait aussitôt
            input("\n" + trt("Appuyez sur Entrée pour fermer cette fenêtre."))
        except EOFError:
            pass
    return 0


def cmd_essai_reglages(a: argparse.Namespace, nvml: object = None) -> int:
    """Partie 4 de TESTS_PC.md sur la vraie carte NVIDIA. Toute écriture passe par la garde."""
    from ..materiel import essai_reglages
    from ..materiel.nvidia_nvml import PiloteNvml

    if not a.confirme:
        print("Partie 4 de TESTS_PC.md : écrit de VRAIS réglages, minimes (plafond 2000 MHz pendant 30 s de "
              "FurMark, puis +15 MHz), et remet l'origine. Rien n'a été fait : lancez le raccourci "
              "« Tests partie 4 », ou ajoutez --confirme.")
        return 2
    dossier = a.sortie or dossier_defaut() / DOSSIER_TESTS
    n = nvml
    if n is None:
        import pynvml as n  # paquet nvidia-ml-py, inclus dans le .exe
    n.nvmlInit()  # type: ignore[attr-defined]
    try:
        pilote = PiloteNvml(n, 0)
        if a.etape == 2:
            ok = essai_reglages.etape2(pilote, dossier)
        else:
            charge = essai_reglages.charge_furmark(str(a.furmark)) if a.furmark else None
            ok = essai_reglages.etape1(pilote, dossier, charge)
    finally:
        try:
            n.nvmlShutdown()  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - les essais sont faits, la fermeture est accessoire
            pass
    print(f"\nRésultat : {dossier / essai_reglages.FICHIER_RESULTATS}")
    return 0 if ok else 1


def cmd_essai_outils(a: argparse.Namespace, nvml: object = None, **options: object) -> int:
    """Partie 5 de TESTS_PC.md : les adaptateurs des vrais outils, carte LUE seulement (rien n'est écrit)."""
    from ..materiel.nvidia_nvml import PiloteNvml
    from ..outils import essai_outils
    from ..outils.reels import CheminsOutils

    if not a.confirme:
        print("Partie 5 de TESTS_PC.md : lance FurMark, Blender et memtest_vulkan par Gpu-auto-tweak, environ 10 minutes "
              "de charge aux réglages d'origine (aucun réglage modifié). Rien n'a été lancé : utilisez le raccourci "
              "« Tests partie 5 », ou ajoutez --confirme.")
        return 2
    dossier = a.sortie or dossier_defaut() / DOSSIER_TESTS
    chemins = CheminsOutils(furmark=a.furmark, blender=a.blender, memtest=a.memtest)
    n = nvml
    if n is None:
        import pynvml as n  # paquet nvidia-ml-py, inclus dans le .exe
    n.nvmlInit()  # type: ignore[attr-defined]
    try:
        ok = essai_outils.essai(PiloteNvml(n, 0), chemins, dossier, **options)  # type: ignore[arg-type]
    finally:
        try:
            n.nvmlShutdown()  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - les essais sont faits, la fermeture est accessoire
            pass
    print(f"\nRésultat : {dossier / essai_outils.FICHIER_RESULTATS}")
    return 0 if ok else 1


def cmd_rapport(a: argparse.Namespace, dossier: Path) -> int:
    if not (dossier / "rapport.json").exists():
        print(trt("Aucun rapport : lancez d'abord une recherche."))
        return 1
    if a.anonyme:
        j, h = exporter_anonyme(dossier)
        print(trt("Rapport anonymisé : {fichier}", fichier=h))
    else:
        print(trt("Rapport : {fichier}", fichier=dossier / "rapport.html"))
    return 0


def sortie_utf8() -> None:
    """Sous Windows, une sortie redirigée (fichier, tâche planifiée, tube) est encodée en cp1252 : un « → »
    ou un « ≥ » y lève UnicodeEncodeError et arrêtait la recherche. UTF-8, et remplacement en dernier recours."""
    for flux in (sys.stdout, sys.stderr):
        reconfigurer = getattr(flux, "reconfigure", None)
        if reconfigurer is not None:
            try:
                reconfigurer(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None, entree=input) -> int:
    sortie_utf8()
    a = analyser(argv)
    signaler_ouvert()
    dossier = a.dossier or dossier_defaut()
    langue.activer(a.langue, base=dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    if a.hardware and a.commande == "diagnostic":  # lecture seule de la vraie carte : pas de confirmation
        return cmd_diagnostic_amd(a) if a.amd else cmd_diagnostic_reel(a)
    if a.hardware:
        return mode_materiel(a, dossier, entree)
    if a.commande == "installer-outils":  # appelée par l'installateur : la carte n'est pas touchée
        return cmd_installer_outils(dossier)
    if a.commande == "arreter-ventilateurs":
        return cmd_arreter_ventilateurs(dossier)
    if a.commande == "tests-pc":  # lecture seule de la vraie carte : ni simulation ni confirmation
        return cmd_tests_pc(a, dossier)
    if a.commande == "essai-reglages":  # vraie carte : réglages minimes, seulement avec --confirme
        return cmd_essai_reglages(a)
    if a.commande == "essai-outils":  # vraie carte LUE, vrais outils aux réglages d'origine, avec --confirme
        return cmd_essai_outils(a)
    if not EDITION_PUBLIEE:
        print("[" + trt("mode simulé — développement : aucune carte réelle n'est touchée") + "]")
    commandes = {"diagnostic": cmd_diagnostic, "rechercher": cmd_rechercher, "reprendre": cmd_reprendre,
                 "restaurer": cmd_restaurer, "rapport": cmd_rapport, "desinstallation": cmd_desinstallation,
                 "demarrage": cmd_demarrage}
    return commandes[a.commande](a, dossier)


if __name__ == "__main__":
    sys.exit(main())
