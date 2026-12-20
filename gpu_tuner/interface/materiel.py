"""Recherche sur la VRAIE carte NVIDIA (étape B6 de SPEC.md), lancée par l'utilisateur seulement.

Même moteur, même garde et même journal que la simulation. Ce qui change :
- le pilote : NVML (`PiloteNvml`, sa propre connexion), tension par NVAPI en lecture si une seule carte ;
- les outils : FurMark 2, Blender Benchmark et memtest_vulkan par leurs adaptateurs (B3, confirmés à la
  partie 5), chemins donnés par le script de la partie 6 ;
- Windows : `SystemeWindows` (B4) ; temps réel ; capteurs relevés au moins chaque seconde ;
- le surveillant ouvre lui aussi la vraie carte (`materiel.json`) pour remettre l'origine si gpu-tuner se fige
  ou disparaît ;
- un dossier à part (`…\\gpu-tuner\\materiel`) : jamais mélangé avec une simulation.

Blender est préparé AVANT le lancement du surveillant (téléchargements : aucun signal de vie pendant ce temps).
AMD : pas encore (B8). Statut : testé avec une carte simulée derrière l'imitation de NVML. À tester sur le PC.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import config
from ..config import Options
from ..horloge import Horloge, HorlogeReelle
from ..journal import Journal, lire_journal
from ..materiel.choix import ChoixImpossible, choisir_carte
from ..modeles import Duree, Mode, Reglage
from ..moteur import Session
from ..outils.essai_outils import Commande, commande_reelle, preparer_blender
from ..outils.processus import Lanceur, Temps, lancer_reel
from ..outils.reels import CheminsOutils, banc_reel
from ..rapport.rapport import ecrire as ecrire_rapport
from ..securite.surveillant import LienSurveillant, SurveillantAbsent, ecrire_materiel, restaurer
from ..systeme.base import Systeme

SOUS_DOSSIER = "materiel"


@dataclass
class Materiel:
    """Ce qui touche au vrai PC (remplacé par des imitations dans les tests)."""

    nvml: Any = None  # module pynvml
    systeme: Systeme | None = None
    lanceur: Lanceur = lancer_reel
    temps: Temps = field(default_factory=Temps)
    commande: Commande = commande_reelle
    horloge: Horloge = field(default_factory=HorlogeReelle)
    tension: Callable[[int], Callable[[], float] | None] | None = None  # nb de cartes → lecture NVAPI

    def ouvrir(self) -> None:
        if self.nvml is None:
            import pynvml  # paquet nvidia-ml-py, inclus dans le .exe

            self.nvml = pynvml
        if self.systeme is None:
            from ..systeme.windows import SystemeWindows

            self.systeme = SystemeWindows()
        if self.tension is None:
            from ..materiel.nvapi_tension import lecteur_pour_carte_unique

            self.tension = lambda n: lecteur_pour_carte_unique(n)[0]


def dossier_materiel(base: Path) -> Path:
    return base / SOUS_DOSSIER


def _afficher(texte: str) -> None:
    print(texte, flush=True)


def _confirmer_reprise(a: argparse.Namespace) -> Callable[[], bool]:
    def confirmer() -> bool:
        if getattr(a, "oui", False):
            return True
        if sys.stdin is None or not sys.stdin.isatty():
            print("Une recherche a été interrompue ou mise en pause : reprise NON confirmée (pas de terminal). "
                  "Les réglages d'origine sont remis.")
            return False
        rep = input("Une recherche sur la vraie carte a été interrompue (plantage ou redémarrage) ou mise en "
                    "pause. L'essai interrompu sera marqué instable. Reprendre ? [o/N] ")
        return rep.strip().lower() in ("o", "oui")
    return confirmer


def _proposer_usine(a: argparse.Namespace) -> Callable[[Reglage, Reglage], bool]:
    def proposer(actuel: Reglage, usine: Reglage) -> bool:
        if getattr(a, "usine", False):
            return True
        if sys.stdin is None or not sys.stdin.isatty():
            return False
        ecarts = ", ".join(f"{k} = {actuel[k]} (usine {usine[k]})" for k in actuel if actuel[k] != usine.get(k))
        rep = input(f"Les réglages actuels de la carte ne sont pas ceux d'usine ({ecarts}). Ils sont sauvegardés. "
                    "Partir des réglages d'usine ? [o/N] ")
        return rep.strip().lower() in ("o", "oui")
    return proposer


def choisir_index(n: Any, voulu: int | None) -> int:
    """Carte NVIDIA à régler (NVML ne liste que les cartes NVIDIA, toutes dédiées)."""
    from ..materiel.nvidia_nvml import PiloteNvml

    infos = [PiloteNvml(n, i).identifier() for i in range(n.nvmlDeviceGetCount())]
    return choisir_carte(infos, voulu)


FICHIER_SORTIE = "sortie_recherche.txt"  # tout ce qui est affiché, à renvoyer (script de la partie 6)


class _Copie:
    """Écrit ce qui est affiché à l'écran ET dans un fichier (UTF-8), au fil de l'eau."""

    def __init__(self, ecran: Any, fichier: Any) -> None:
        self.ecran, self.fichier = ecran, fichier

    def write(self, texte: str) -> int:
        self.fichier.write(texte)
        self.fichier.flush()
        return self.ecran.write(texte)

    def flush(self) -> None:
        self.ecran.flush()
        self.fichier.flush()

    def isatty(self) -> bool:
        return bool(self.ecran.isatty())

    @property
    def encoding(self) -> str:
        return str(self.ecran.encoding)


def rechercher(a: argparse.Namespace, base: Path, options: Options, reprise: bool = False,
               materiel: Materiel | None = None) -> int:
    dossier = dossier_materiel(base)
    dossier.mkdir(parents=True, exist_ok=True)
    ecran = sys.stdout
    with (dossier / FICHIER_SORTIE).open("a" if reprise else "w", encoding="utf-8") as f:
        sys.stdout = _Copie(ecran, f)  # type: ignore[assignment]
        try:
            return _rechercher(a, dossier, options, reprise, materiel)
        finally:
            sys.stdout = ecran


def _rechercher(a: argparse.Namespace, dossier: Path, options: Options, reprise: bool,
                materiel: Materiel | None) -> int:
    from ..materiel.nvidia_nvml import PiloteNvml
    from .cli import afficher

    m = materiel or Materiel()
    print(f"gpu-tuner : recherche sur la vraie carte, mode {options.mode.value}, durée {options.duree.value}"
          + (" (reprise)" if reprise else ""))
    try:
        m.ouvrir()
    except Exception as e:  # noqa: BLE001 - pynvml absent, pas Windows…
        print(f"Carte NVIDIA ou Windows inaccessibles ({type(e).__name__}: {e}). Rien n'a été modifié.")
        return 3
    n = m.nvml
    n.nvmlInit()
    try:
        try:
            index = choisir_index(n, getattr(a, "carte", None))
        except ChoixImpossible as e:
            print(f"{e} Rien n'a été modifié.")
            return 3
        assert m.tension is not None
        tension = m.tension(n.nvmlDeviceGetCount())
        pilote = PiloteNvml(n, index, tension=tension)
        info = pilote.identifier()
        print(f"Carte : {info.nom} (pilote {info.pilote_version}) — VRAIE carte, réglages par la garde.")

        chemins = CheminsOutils(furmark=getattr(a, "furmark", None), blender=getattr(a, "blender", None),
                                memtest=getattr(a, "memtest", None))
        if chemins.blender is not None and Path(chemins.blender).is_file():
            print("\nPréparation de Blender Benchmark (téléchargements la première fois)…")
            prepare = preparer_blender(Path(chemins.blender), m.commande, _afficher)
            if prepare is not None:
                chemins.blender_version, chemins.blender_appareil = prepare
        temps = m.temps
        chemins.charge_carte = lambda: pilote.capteurs(temps.maintenant()).charge_pct
        banc = banc_reel(chemins, dossier / "outils", info.nom, lanceur=m.lanceur, temps=temps)

        # Le surveillant ouvre la même carte (sa propre connexion) : prêt AVANT la moindre écriture.
        ecrire_materiel(dossier, "nvidia", index)
        lien = None
        if not getattr(a, "sans_surveillant", False):
            lien = LienSurveillant(dossier, temp_max=options.temperatures.gpu)
            try:
                lien.demarrer()
            except SurveillantAbsent as e:
                print(f"\n{e}")
                return 6

        def battement() -> None:
            if lien is not None:
                lien.battement()

        res = None
        try:
            assert m.systeme is not None
            session = Session(pilote, banc, m.systeme, Journal(dossier / "essais.jsonl"), options,
                              horloge=m.horloge, battement=battement, observateur=afficher,
                              confirmer_reprise=_confirmer_reprise(a), dossier=dossier,
                              pas_echantillon_s=config.PAS_ECHANTILLON_S, reprise=reprise,
                              proposer_usine=_proposer_usine(a))
            res = session.rechercher()
        finally:
            if lien is not None:
                lien.terminer(res is not None and res.origine_remise)
    finally:
        try:
            n.nvmlShutdown()
        except Exception:  # noqa: BLE001
            pass
    j, h = ecrire_rapport(res, dossier)
    print(f"\nRésultat : {res.statut} — {res.motif}" if res.motif else f"\nRésultat : {res.statut}")
    for w in res.avertissements:
        print(f"  ⚠ {w}")
    if res.final is not None:
        print("Meilleur réglage validé : " + res.final.cle())
        print("(réglages d'origine remis ; le profil est enregistré dans profil.json)")
    print(f"Rapport : {h}")
    if res.statut == "restauration_echouee":
        return 5
    return 0 if res.statut in ("valide", "aucun") else 4


def reprendre(a: argparse.Namespace, base: Path, materiel: Materiel | None = None) -> int:
    contenu = lire_journal(dossier_materiel(base) / "essais.jsonl")
    if not contenu.recherche_en_cours():
        print("Aucune recherche sur la vraie carte à reprendre.")
        return 1
    d = contenu.chaine_de_reprise()[-1][0]
    return rechercher(a, base, Options(mode=Mode(d["mode"]), duree=Duree(d["duree"])), reprise=True,
                      materiel=materiel)


def remettre_origine(base: Path) -> int:
    """Remet l'origine de la vraie carte, par la garde (sans phrase de confirmation : c'est un retour arrière)."""
    ok = restaurer(dossier_materiel(base), "demande de l'utilisateur")
    if ok is None:
        print("Rien à restaurer : aucune recherche sur la vraie carte dans ce dossier.")
        return 1
    if not ok:
        print("ÉCHEC : les réglages d'origine n'ont pas pu être remis et relus. Redémarrez le PC (les réglages "
              "NVIDIA s'effacent au redémarrage).")
        return 5
    print("Réglages d'origine remis (relecture confirmée).")
    return 0

