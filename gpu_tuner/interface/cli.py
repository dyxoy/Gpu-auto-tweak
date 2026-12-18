"""Interface en ligne de commande (français).

Mode SIMULÉ par défaut. Le vrai matériel exige --hardware ET une confirmation tapée au clavier
(lancé par l'utilisateur uniquement). En partie A, les pilotes réels ne sont pas encore branchés :
--hardware l'explique et ne modifie rien.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from .. import EDITION_PUBLIEE, __version__
from ..config import Options, Temperatures
from ..journal import Journal, lire_journal
from ..materiel.simulation import SCENARIOS, creer_scenario, pilote_pour
from ..materiel.simulation.carte import CarteSimulee, RedemarrageSimule
from ..modeles import Duree, Mode
from ..moteur import Session
from ..outils.simules import banc_simule
from ..rapport.rapport import ecrire as ecrire_rapport
from ..rapport.rapport import exporter_anonyme
from ..securite.surveillant import ecrire_signal
from ..systeme.simule import SystemeSimule

PHRASE_CONFIRMATION = "J'AI COMPRIS"


def dossier_defaut() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(Path.home(), ".local", "share")
    return Path(base) / "gpu-tuner"


def analyser(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="gpu-tuner", description=(
        "Trouve le meilleur réglage validé de votre carte graphique (NVIDIA ou AMD). "
        "Par défaut : mode SIMULÉ, aucun matériel n'est touché."))
    p.add_argument("--version", action="version", version=f"gpu-tuner {__version__}")
    p.add_argument("--dossier", type=Path, default=None, help="dossier des données (journal, profil, rapports)")
    p.add_argument("--hardware", action="store_true",
                   help="utiliser le VRAI matériel (confirmation tapée obligatoire)")
    sp = p.add_subparsers(dest="commande", required=True)

    def simulation(q: argparse.ArgumentParser) -> None:
        q.add_argument("--simulation", choices=sorted(SCENARIOS), default="nvidia",
                       help="GPU simulé (mode par défaut pendant le développement)")
        q.add_argument("--graine", type=int, default=1, help="numéro du GPU simulé")
        q.add_argument("--absents", default="", help="outils simulés absents, ex. : jeu,memoire")

    d = sp.add_parser("diagnostic", help="vérifier la carte, le pilote et les outils (ne modifie rien)")
    simulation(d)
    d.add_argument("--json", action="store_true")

    r = sp.add_parser("rechercher", help="lancer une recherche")
    simulation(r)
    r.add_argument("--mode", choices=[m.value for m in Mode], required=True,
                   help="oc = overclocking seul, oc-uv = overclocking + undervolting, uv = undervolting seul")
    r.add_argument("--duree", choices=[x.value for x in Duree], default="normale")
    r.add_argument("--temp-max-gpu", type=float, default=Temperatures().gpu)
    r.add_argument("--perte-max", type=float, default=2.0, help="mode uv : perte de performance max (%%)")
    r.add_argument("--autoriser-puissance", type=int, default=0,
                   help="augmenter la limite de puissance de N %% (dans la plage du constructeur)")
    r.add_argument("--vram", choices=["oui", "non", "defaut"], default="defaut")
    r.add_argument("--sans-surveillant", action="store_true", help="ne pas lancer le processus de surveillance")
    r.add_argument("--ia", action="store_true", help="couche IA locale facultative (désactivée par défaut)")
    r.add_argument("--ralentir-ms", type=float, default=0.0, help=argparse.SUPPRESS)  # tests d'arrêt brutal

    sp.add_parser("reprendre", help="reprendre une recherche interrompue (confirmation demandée)")
    sp.add_parser("restaurer", help="remettre les réglages d'origine")
    ra = sp.add_parser("rapport", help="exporter le rapport")
    ra.add_argument("--anonyme", action="store_true", help="retirer toute information personnelle")
    return p.parse_args(argv)


# ---------------------------------------------------------------- matériel réel : confirmation
def confirmer_materiel(entree=input) -> bool:
    print("\n⚠  MODE MATÉRIEL RÉEL")
    print("gpu-tuner va modifier les réglages de votre carte graphique, dans les limites du pilote.")
    print("Enregistrez votre travail et fermez les autres applications : un réglage instable peut faire")
    print("planter un jeu, le pilote ou le PC (les réglages d'origine sont alors rétablis).")
    print(f"Pour continuer, tapez exactement : {PHRASE_CONFIRMATION}")
    try:
        return entree("> ").strip() == PHRASE_CONFIRMATION
    except EOFError:
        return False


def mode_materiel(a: argparse.Namespace, entree=input) -> int:
    if not confirmer_materiel(entree):
        print("Confirmation non reçue : rien n'a été modifié.")
        return 1
    print("Les pilotes réels (NVML pour NVIDIA, ADLX pour AMD) et les vrais outils de test sont branchés en "
          "partie B, après les tests de TESTS_PC.md. Dans cette version, rien n'a été modifié.")
    return 2


# ---------------------------------------------------------------- simulation persistante
def carte_simulee(a: argparse.Namespace, dossier: Path) -> CarteSimulee:
    """L'état de la carte simulée est gardé dans un fichier, comme celui d'un vrai pilote."""
    etat = dossier / "etat_carte.json"
    meta = dossier / "simulation.json"
    voulu = {"scenario": getattr(a, "simulation", None), "graine": getattr(a, "graine", None)}
    if etat.exists() and meta.exists():
        ancien = json.loads(meta.read_text(encoding="utf-8"))
        if voulu["scenario"] is None or ancien == voulu:
            return CarteSimulee.charger(etat)
    if voulu["scenario"] is None:
        raise SystemExit("Aucune simulation en cours dans ce dossier.")
    carte = creer_scenario(voulu["scenario"], voulu["graine"])
    carte.chemin = str(etat)
    carte.sauvegarder()
    meta.write_text(json.dumps(voulu), encoding="utf-8")
    return carte


def lancer_surveillant(dossier: Path) -> subprocess.Popen | None:
    try:
        return subprocess.Popen([sys.executable, "-m", "gpu_tuner.securite.surveillant", "--dossier", str(dossier),
                                 "--pid", str(os.getpid())], stdout=subprocess.DEVNULL)
    except OSError:
        return None


def afficher(evt: str, d: object) -> None:
    if evt == "etape":
        print(f"\n== {d}")
    elif evt == "verdict":
        r = d  # type: ignore[assignment]
        motif = f" — {r.motifs[0]}" if r.motifs else ""  # type: ignore[attr-defined]
        print(f"  essai {r.numero:3d} [{r.phase:10}] {r.reglage.cle():70} → {r.verdict.value}{motif}")  # type: ignore[attr-defined]


def cmd_diagnostic(a: argparse.Namespace, dossier: Path) -> int:
    carte = creer_scenario(a.simulation, a.graine)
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
        print(f"Carte : {d.info.nom} ({d.info.generation}) — pilote {d.info.pilote_version}  [SIMULÉE]")
        print("Prise en charge : " + ("oui (expérimental)" if d.info.prise_en_charge else "NON"))
        for b in d.bloquants:
            print(f"  ✖ {b}")
        for w in d.avertissements:
            print(f"  ⚠ {w}")
        for o in d.outils_manquants:
            print(f"  ✖ Outil manquant : {o}")
        if d.charges_impossibles:
            print("  Tests impossibles faute d'outil : " + ", ".join(d.charges_impossibles))
        print("Recherche possible." if d.possible else "Recherche impossible : voir ci-dessus. Rien n'a été modifié.")
    assert not carte.appels_ecriture  # le diagnostic ne modifie jamais rien
    return 0 if d.possible else 3


def options_depuis(a: argparse.Namespace) -> Options:
    t = Temperatures(gpu=a.temp_max_gpu)
    vram = None if a.vram == "defaut" else a.vram == "oui"
    return Options(mode=Mode(a.mode), duree=Duree(a.duree), temperatures=t, perte_max=a.perte_max / 100,
                   autoriser_puissance_pct=a.autoriser_puissance, vram=vram, ia=a.ia)


def cmd_rechercher(a: argparse.Namespace, dossier: Path, options: Options | None = None) -> int:
    carte = carte_simulee(a, dossier)
    options = options or options_depuis(a)
    absents = tuple(x for x in getattr(a, "absents", "").split(",") if x)
    pilote = pilote_pour(carte)
    (dossier / "origine.json").write_text(json.dumps(pilote.lire_reglage().en_dict()), encoding="utf-8") \
        if not (dossier / "origine.json").exists() or lire_journal(dossier / "essais.jsonl").session_terminee() \
        else None
    (dossier / "fin_normale").unlink(missing_ok=True)
    surveillant = None if getattr(a, "sans_surveillant", False) else lancer_surveillant(dossier)
    dernier = [0.0]

    ralentir = getattr(a, "ralentir_ms", 0.0) / 1000

    def battement() -> None:
        if ralentir:
            time.sleep(ralentir)
        if time.time() - dernier[0] > 0.5:
            ecrire_signal(dossier)
            dernier[0] = time.time()

    ecrire_signal(dossier)
    conseiller = None
    if options.ia:
        from ..ia.conseiller import ConseillerOllama
        conseiller = ConseillerOllama()

    def confirmer() -> bool:
        if not sys.stdin.isatty():
            return True
        rep = input("Une recherche a été interrompue (plantage ou redémarrage). L'essai en cours sera marqué "
                    "instable. Reprendre ? [o/N] ")
        return rep.strip().lower() in ("o", "oui")

    try:
        while True:
            session = Session(pilote_pour(carte), banc_simule(carte, absents), SystemeSimule(carte),
                              Journal(dossier / "essais.jsonl"), options, battement=battement,
                              observateur=afficher, conseiller=conseiller, confirmer_reprise=confirmer,
                              dossier=dossier)
            try:
                res = session.rechercher()
                break
            except RedemarrageSimule:
                print("\n!! Le PC simulé a redémarré : le logiciel est relancé et reprend depuis le journal.")
    finally:
        (dossier / "fin_normale").write_text("1", encoding="utf-8")
        if surveillant is not None:
            surveillant.wait(timeout=10)
    j, h = ecrire_rapport(res, dossier)
    print(f"\nRésultat : {res.statut} — {res.motif}" if res.motif else f"\nRésultat : {res.statut}")
    if res.final is not None:
        print("Meilleur réglage validé : " + res.final.cle())
        print("(réglages d'origine remis ; le profil est enregistré dans profil.json)")
    print(f"Rapport : {h}")
    return 0 if res.statut in ("valide", "aucun") else 4


def cmd_reprendre(a: argparse.Namespace, dossier: Path) -> int:
    contenu = lire_journal(dossier / "essais.jsonl")
    debuts = contenu.du_type("debut_session")
    if not debuts:
        print("Aucune recherche à reprendre.")
        return 1
    d = debuts[-1]
    options = Options(mode=Mode(d["mode"]), duree=Duree(d["duree"]))
    a.simulation = None
    return cmd_rechercher(a, dossier, options)


def cmd_restaurer(a: argparse.Namespace, dossier: Path) -> int:
    from ..securite.surveillant import restaurer
    ok = restaurer(dossier, "demande de l'utilisateur")
    print("Réglages d'origine remis." if ok else "Rien à restaurer (aucune simulation dans ce dossier).")
    return 0 if ok else 1


def cmd_rapport(a: argparse.Namespace, dossier: Path) -> int:
    if not (dossier / "rapport.json").exists():
        print("Aucun rapport : lancez d'abord une recherche.")
        return 1
    if a.anonyme:
        j, h = exporter_anonyme(dossier)
        print(f"Rapport anonymisé : {h}")
    else:
        print(f"Rapport : {dossier / 'rapport.html'}")
    return 0


def main(argv: list[str] | None = None, entree=input) -> int:
    a = analyser(argv)
    dossier = a.dossier or dossier_defaut()
    dossier.mkdir(parents=True, exist_ok=True)
    if a.hardware:
        return mode_materiel(a, entree)
    if not EDITION_PUBLIEE:
        print("[mode simulé — développement : aucune carte réelle n'est touchée]")
    commandes = {"diagnostic": cmd_diagnostic, "rechercher": cmd_rechercher, "reprendre": cmd_reprendre,
                 "restaurer": cmd_restaurer, "rapport": cmd_rapport}
    return commandes[a.commande](a, dossier)


if __name__ == "__main__":
    sys.exit(main())
