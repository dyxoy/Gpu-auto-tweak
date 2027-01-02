"""Journal des essais : JSON Lines, écrit et synchronisé AVANT chaque application.

Chaque ligne est un objet {"n": numéro, "horodatage": ..., "type": ..., ...}.
Après un arrêt brutal, la dernière ligne peut être tronquée : `lire_journal`
la signale et l'ignore, le reste reste lisible.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .modeles import Verdict

# Types d'événements
DEBUT_SESSION = "debut_session"
ORIGINE = "origine"
REFERENCE = "reference"
ESSAI_PREVU = "essai_prevu"  # écrit avant l'application : l'essai est « en cours »
ECRITURE = "ecriture"  # chaque écriture : demandé / appliqué / origine
VERDICT = "verdict"  # fin d'un essai
RESTAURATION = "restauration"
ARRET_SECURITE = "arret_securite"
PAUSE = "pause"
RECUPERATION = "recuperation"  # essai en cours marqué instable à la reprise
RESULTAT = "resultat"
FIN_SESSION = "fin_session"
PILOTE_CHANGE = "pilote_change"
INFO = "info"
VALIDATION_ENTAMEE = "validation_entamee"  # clé d'une ligne « info » : tests déjà passés d'un test long mis en pause
REFROIDISSEMENT = "refroidissement"  # clé d'une ligne « info » : ce que les ventilateurs ont fait avant un test (rapport)
REFUS = "refus"  # réglage refusé par la garde (SPEC.md §12.2)
SAUVEGARDE = "sauvegarde"  # état de la carte au départ, avant toute écriture (SPEC.md §9 étape 2)

FINS_DE_SESSION = (FIN_SESSION, ARRET_SECURITE, PILOTE_CHANGE)


class Journal:
    def __init__(self, chemin: Path | str, synchroniser: bool = True) -> None:
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self.synchroniser = synchroniser
        existants = lire_journal(self.chemin)
        self._n = existants.entrees[-1]["n"] if existants.entrees else 0
        # Dernière ligne coupée : la suivante commencera sur une ligne propre. Rien n'est écrit ici : avec un disque plein, le
        # surveillant doit pouvoir ouvrir le journal et remettre l'origine.
        self._coupee = existants.ligne_tronquee

    def ecrire(self, type_: str, **donnees: Any) -> dict[str, Any]:
        self._n += 1
        entree = {"n": self._n, "horodatage": datetime.now(UTC).isoformat(timespec="milliseconds"),
                  "type": type_, **donnees}
        ligne = json.dumps(entree, ensure_ascii=False, sort_keys=False, default=_serialiser) + "\n"
        avant, self._coupee = "\n" if self._coupee else "", True  # vrai tant que l'écriture n'a pas abouti (disque plein)
        with open(self.chemin, "a", encoding="utf-8") as f:
            f.write(avant + ligne)
            f.flush()
            if self.synchroniser:
                os.fsync(f.fileno())
        self._coupee = False
        return entree


def _serialiser(o: Any) -> Any:
    if hasattr(o, "en_dict"):
        return o.en_dict()
    if isinstance(o, set | tuple):
        return list(o)
    return str(o)


@dataclass
class ContenuJournal:
    entrees: list[dict[str, Any]] = field(default_factory=list)
    ligne_tronquee: bool = False
    lignes_illisibles: int = 0

    def du_type(self, type_: str) -> list[dict[str, Any]]:
        return [e for e in self.entrees if e.get("type") == type_]

    def derniere_session(self) -> list[dict[str, Any]]:
        debut = 0
        for i, e in enumerate(self.entrees):
            if e.get("type") == DEBUT_SESSION:
                debut = i
        return self.entrees[debut:]

    def essai_en_cours(self) -> dict[str, Any] | None:
        """Dernier essai prévu sans verdict ni récupération, dans la dernière session."""
        ouverts = self.essais_ouverts([self.derniere_session()])
        return ouverts[-1] if ouverts else None

    @staticmethod
    def essais_ouverts(sessions: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """Essais prévus sans verdict ni récupération dans ces sessions (une chaîne de reprises : un
        arrêt brutal pendant une reprise ne doit pas faire oublier l'essai que cette reprise devait clore)."""
        ouverts: dict[int, dict[str, Any]] = {}
        for e in (x for s in sessions for x in s):
            t = e.get("type")
            if t == ESSAI_PREVU:
                ouverts[e["essai"]] = e
            elif t in (VERDICT, RECUPERATION) and "essai" in e:
                ouverts.pop(e["essai"], None)
        return [ouverts[k] for k in sorted(ouverts)]

    def session_terminee(self) -> bool:
        s = self.derniere_session()
        return bool(s) and s[-1].get("type") in (FIN_SESSION, PAUSE, ARRET_SECURITE, PILOTE_CHANGE)

    def sessions(self) -> list[list[dict[str, Any]]]:
        """Les sessions du journal, chacune commençant par son DEBUT_SESSION."""
        res: list[list[dict[str, Any]]] = []
        for e in self.entrees:
            if e.get("type") == DEBUT_SESSION:
                res.append([e])
            elif res:
                res[-1].append(e)
        return res

    def _derniere_ligne(self) -> dict[str, Any]:
        """La dernière ligne de la dernière session. L'origine remise (et confirmée) APRÈS une fin propre ne compte
        pas : désinstallation, commande « restaurer », surveillant qui voit le logiciel se fermer. Ce n'est pas un
        plantage : une recherche finie le reste, et une pause aussi."""
        lignes = [e for session in self.sessions()[-1:] for e in session]
        if lignes and lignes[-1].get("type") == RESTAURATION and lignes[-1].get("confirme"):
            avant = next((e for e in reversed(lignes) if e.get("type") != RESTAURATION), {})
            if avant.get("origine_remise") is not False:
                return avant
        return lignes[-1] if lignes else {}

    def etat_derniere_session(self) -> str:
        """« aucune », « terminee » (fin normale, arrêt de sécurité, pilote changé), « pause » ou
        « interrompue » (plantage, redémarrage, logiciel tué : la dernière ligne n'est pas une fin)."""
        s = self.sessions()
        if not s:
            # Remettre l'origine sans avoir jamais cherché (désinstallation) n'est pas une recherche interrompue.
            return "interrompue" if any(e.get("type") != RESTAURATION for e in self.entrees) else "aucune"
        dernier = self._derniere_ligne().get("type")
        if dernier == PAUSE:
            return "pause"
        return "terminee" if dernier in FINS_DE_SESSION else "interrompue"

    def recherche_en_cours(self) -> bool:
        """Vrai tant qu'une recherche n'est pas terminée (interrompue, même sans essai ouvert, ou en pause),
        ou si sa fin n'a pas pu confirmer le retour à l'origine : pendant ce temps, la tâche de démarrage ne
        réapplique rien (SPEC.md §12.7)."""
        if self.etat_derniere_session() in ("interrompue", "pause"):
            return True
        return self._derniere_ligne().get("origine_remise") is False

    def pause_propre(self) -> bool:
        """La dernière recherche est en pause, origine remise et relue : la carte est dans un état connu (rien
        à voir avec un plantage). La tâche de démarrage peut alors remettre un réglage que l'utilisateur a
        appliqué lui-même pendant la pause et demandé de garder (SPEC.md §12.7)."""
        if self.etat_derniere_session() != "pause":
            return False
        return self._derniere_ligne().get("origine_remise") is not False

    def origine_en_cours(self) -> dict[str, Any] | None:
        """Origine de la recherche en cours (la plus ancienne de la chaîne de reprises), si elle existe."""
        if not self.recherche_en_cours():
            return None
        for session in self.chaine_de_reprise():
            for e in session:
                if e.get("type") == ORIGINE:
                    return e
        return None

    def chaine_de_reprise(self) -> list[list[dict[str, Any]]]:
        """La dernière session et celles qu'elle reprend (DEBUT_SESSION marqué « reprise »), de la plus
        ancienne à la plus récente. Une nouvelle recherche ne réutilise jamais les sessions précédentes."""
        s = self.sessions()
        if not s:
            return []
        chaine = [s[-1]]
        i = len(s) - 1
        while i > 0 and s[i][0].get("reprise"):
            i -= 1
            chaine.insert(0, s[i])
        return chaine


def references(chaine: list[list[dict[str, Any]]], lire: Callable[[dict[str, Any]], Any] = lambda r: r) -> list[tuple[bool, Any]]:
    """Pour chaque session d'une recherche : ses essais étaient-ils mesurés carte refroidie (case de l'accueil), et la
    référence mesurée comme eux (None : pas encore). La case peut changer d'une reprise à l'autre, et une carte froide va
    plus vite. Démos 26 à 28 (`froide`) : « refroidir » y voulait dire « au début et à la fin », la montée était à chaud."""
    vues: dict[bool, Any] = {}
    derniere: dict[str, Any] = {"froide": True}  # aucune référence encore : rien n'a été mesuré
    trouvees = []
    for session in chaine:
        siennes = [e["reference"] for e in session if e.get("type") == REFERENCE]
        derniere = siennes[-1] if siennes else derniere
        froid = bool(session[0].get("refroidir")) and not derniere.get("froide")
        for r in siennes:
            if vues.get(froid) is None:
                vues[froid] = lire(r)
        trouvees.append((froid, vues.get(froid)))
    return trouvees


# ---------------------------------------------------------------- lignes abîmées
def _reglage(x: Any) -> bool:
    return isinstance(x, dict) and bool(x) and all(type(v) is int for v in x.values())


def _nombre(x: Any) -> bool:
    return x is None or type(x) in (int, float) and abs(x) < 1e12  # faux aussi pour NaN et l'infini


def _texte(x: Any) -> bool:
    return isinstance(x, str)


def _entier(x: Any) -> bool:
    return x is None or type(x) is int


def _reference(x: Any) -> bool:
    if not isinstance(x, dict):
        return False
    scores, hautes, froide = x.get("scores", []), x.get("f_hautes", {}), x.get("froide") or {}
    return (isinstance(scores, list) and isinstance(hautes, dict) and isinstance(froide, dict)
            and all(_nombre(v) for v in (*scores, *hautes.values(), *froide.values(), *(
                v for k, v in x.items() if k not in ("scores", "f_hautes", "froide")))))


def _refroidissement(x: Any) -> bool:
    return (isinstance(x, dict) and all(_texte(x.get(k)) for k in ("phase", "raison")) and type(x.get("rendus")) is bool
            and all(_nombre(x.get(k)) for k in ("de", "a", "duree_s", "vitesse", "tours")))


# Ce que le logiciel relit, et la forme attendue. Une ligne qui n'a pas cette forme est ignorée, comme une ligne
# tronquée : elle ne doit ni empêcher la fenêtre de s'ouvrir, ni fausser une reprise. Sans danger : un essai dont le
# verdict est perdu compte comme interrompu, donc instable.
_FORMES: dict[str, Callable[[Any], bool]] = {
    "essai": _entier, "depart_gpu": _entier, "reglage": _reglage, "reference": _reference,
    "applique": lambda x: x is None or _reglage(x), "verdict": lambda x: x in tuple(Verdict),
    "motifs": lambda x: isinstance(x, list) and all(_texte(y) for y in x),
    "origine_mesuree": lambda x: x is None or isinstance(x, dict) and all(_nombre(v) for v in x.values()),
    **dict.fromkeys(("raison_visible", "undervolting", "coeur", "vram_active", "refroidir"), lambda x: type(x) is bool),
    **dict.fromkeys(("motif", "phase", "mode", "duree", "empreinte", "marque"), _texte),
    **dict.fromkeys(("score", "puissance_w", "temp_max", "freq_score", "freq_legere", "tension_mv",
                     "puissance_max"), _nombre)}
_EXIGES = {ORIGINE: ("reglage",), REFERENCE: ("reference",), ESSAI_PREVU: ("essai", "reglage"),
           VERDICT: ("essai", "reglage", "verdict"), RECUPERATION: ("essai", "reglage")}


def _utilisable(e: Any) -> bool:
    return (isinstance(e, dict) and type(e.get("n")) is int and _texte(e.get("type"))
            and all(e.get(k) is not None for k in _EXIGES.get(e["type"], ()))
            and all(forme(e[k]) for k, forme in _FORMES.items() if k in e)
            and (e.get("cle") != "facteur_vram" or _nombre(e.get("valeur")))
            and (e.get("cle") != REFROIDISSEMENT or _refroidissement(e.get("valeur")))
            and (e.get("cle") != VALIDATION_ENTAMEE or _reglage(e.get("reglage")) and isinstance(e.get("valeur"), list)))


def lire_journal(chemin: Path | str) -> ContenuJournal:
    chemin = Path(chemin)
    contenu = ContenuJournal()
    if not chemin.exists():
        return contenu
    brut = chemin.read_bytes()
    lignes = brut.split(b"\n")
    for i, ligne in enumerate(lignes):
        if not ligne.strip():
            continue
        try:
            entree = json.loads(ligne.decode("utf-8"))
        except (ValueError, RecursionError):
            entree = None
        if _utilisable(entree):
            contenu.entrees.append(entree)
        else:
            if i == len(lignes) - 1:
                contenu.ligne_tronquee = True
            else:
                contenu.lignes_illisibles += 1
    return contenu
