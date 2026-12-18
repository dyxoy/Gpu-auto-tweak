"""Couche IA facultative (SPEC.md §14) : LOCALE uniquement, désactivée par défaut.

- Elle lit l'historique et PROPOSE le prochain point d'essai, ou EXPLIQUE un résultat en français.
- Elle n'a aucun accès au pilote, aux fichiers ni au terminal : elle ne renvoie que du texte.
- Ce texte est analysé strictement ; toute réponse invalide est ignorée. Une proposition valable
  passe encore par la stratégie (doit être sur la grille, entre les bornes de la dichotomie) puis
  par la garde (bornes de sécurité). Si l'IA se tait ou se trompe, le moteur déterministe continue seul.
- Aucune donnée ne sort du PC : seule une adresse locale (127.0.0.1, localhost, ::1) est acceptée.
"""

from __future__ import annotations

import json
import math
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import urlparse

HOTES_LOCAUX = {"127.0.0.1", "localhost", "::1"}


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    """Une redirection pourrait envoyer les données hors du PC : refusée."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        raise urllib.error.HTTPError(req.full_url, code, "redirection refusée (IA locale uniquement)", headers, fp)


def ouvreur_local() -> urllib.request.OpenerDirector:
    """Ouvreur HTTP qui ignore les mandataires (HTTP_PROXY…) et refuse les redirections : la requête part
    uniquement vers l'adresse locale vérifiée."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _SansRedirection())


def analyser_valeur(texte: object) -> int | None:
    """Accepte uniquement un JSON {"valeur": <entier>} (espaces autour tolérés)."""
    if not isinstance(texte, str) or len(texte) > 2000:
        return None
    try:
        d = json.loads(texte.strip())
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(d, dict) or set(d) != {"valeur"}:
        return None
    v = d["valeur"]
    if type(v) is not int or isinstance(v, bool) or not math.isfinite(v) or abs(v) > 100_000:
        return None
    return v


class ConseillerIA:
    def repondre(self, consigne: str) -> str | None:
        raise NotImplementedError

    def proposer_valeur(self, bas: int, haut: int, pas: int, historique: list[dict[str, Any]]) -> int | None:
        consigne = (
            "Tu aides à régler une carte graphique. Voici les derniers essais (JSON) :\n"
            f"{json.dumps(historique[-10:], ensure_ascii=False, default=str)[:6000]}\n"
            f"La valeur stable connue est {bas}, la première instable est {haut}, le pas est {pas}. "
            'Réponds UNIQUEMENT par un JSON de la forme {"valeur": N}, N entier strictement entre les deux.')
        return analyser_valeur(self.repondre(consigne))

    def expliquer(self, rapport: dict[str, Any]) -> str | None:
        texte = self.repondre("Explique en français simple, en 5 phrases au plus, ce résultat de réglage de carte "
                              "graphique pour quelqu'un qui n'est pas expert :\n"
                              + json.dumps(rapport, ensure_ascii=False, default=str)[:6000])
        return texte.strip()[:2000] if isinstance(texte, str) else None


class ConseillerOllama(ConseillerIA):
    """Modèle local servi par Ollama (installé par l'utilisateur). À tester sur le PC."""

    def __init__(self, adresse: str = "http://127.0.0.1:11434", modele: str = "llama3.2", delai_s: float = 30) -> None:
        hote = urlparse(adresse).hostname
        if hote not in HOTES_LOCAUX:
            raise ValueError(f"Adresse refusée ({hote}) : la couche IA est locale uniquement, aucune donnée ne "
                             "doit sortir du PC.")
        self.adresse = adresse.rstrip("/")
        self.modele = modele
        self.delai_s = delai_s

    def repondre(self, consigne: str) -> str | None:
        corps = json.dumps({"model": self.modele, "prompt": consigne, "stream": False}).encode()
        req = urllib.request.Request(self.adresse + "/api/generate", data=corps,
                                     headers={"Content-Type": "application/json"})
        try:
            with ouvreur_local().open(req, timeout=self.delai_s) as r:  # adresse locale vérifiée, sans mandataire
                return str(json.loads(r.read().decode("utf-8")).get("response", ""))
        except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
            return None


class ConseillerScripte(ConseillerIA):
    """Pour les tests : renvoie des réponses préparées (texte arbitraire, éventuellement absurde)."""

    def __init__(self, reponses: Iterator[object] | Callable[[str], object]) -> None:
        self.reponses = reponses
        self.consignes: list[str] = []

    def repondre(self, consigne: str) -> str | None:  # type: ignore[override]
        self.consignes.append(consigne)
        if callable(self.reponses):
            return self.reponses(consigne)  # type: ignore[return-value]
        return next(self.reponses, None)  # type: ignore[arg-type]
