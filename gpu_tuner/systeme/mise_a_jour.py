"""Le logiciel est-il à jour ? (SPEC.md §15 bis) Comparaison avec les versions publiées sur GitHub, sans serveur.

Une seule question à GitHub par ouverture de la fenêtre, hors du fil de l'interface. Jamais par la tâche de
démarrage de Windows (`gpu-tuner.exe --demarrage`), ni par la ligne de commande, ni pendant une recherche.
Rien n'est téléchargé ni installé tout seul : la fenêtre propose, l'utilisateur clique. Aucune information sur
le PC n'est envoyée. Sans Internet : rien ne s'affiche.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

DEPOT = "dyxoy/Gpu-auto-tweak"
ADRESSE = f"https://api.github.com/repos/{DEPOT}/releases?per_page=30"
FICHIERS = f"https://github.com/{DEPOT}/releases/download/"  # seule origine acceptée pour l'installateur
DELAI_S = 8
TAILLE_MAX = 4 << 20

Numero = tuple[int, int, int, float]


@dataclass(frozen=True)
class Version:
    nom: str  # « 0.1.0-demo20 »
    installateur: str  # adresse du fichier .exe


def numero(version: str) -> Numero | None:
    """« v0.1.0-demo20 » → (0, 1, 0, 20) ; la vraie version « v0.1.0 » passe après toutes ses démonstrations.
    None : version de développement ou étiquette inconnue."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-demo(\d+))?", version.strip())
    if m is None:
        return None
    return int(m[1]), int(m[2]), int(m[3]), float(m[4]) if m[4] else math.inf


def lire_versions() -> Any:
    from ..installation.reseau import _ouvrir

    with _ouvrir(ADRESSE, "application/vnd.github+json", delai_s=DELAI_S) as reponse:
        return json.loads(reponse.read(TAILLE_MAX).decode("utf-8"))


def plus_recente(actuelle: str, versions: Any) -> Version | None:
    """La version publiée la plus récente, si elle est plus récente que ``actuelle``. Les démonstrations ne sont
    proposées qu'à ceux qui en utilisent déjà une ; une version sans installateur est ignorée."""
    ici = numero(actuelle)
    if ici is None:
        return None
    demo = ici[3] != math.inf
    trouvees: list[tuple[Numero, Version]] = []
    for v in versions:
        n = numero(str(v.get("tag_name", "")))
        if n is None or n <= ici or v.get("draft") or (n[3] != math.inf and not demo):
            continue
        for a in v.get("assets", []):
            adresse = str(a.get("browser_download_url", ""))
            if adresse.startswith(FICHIERS) and adresse.endswith(".exe"):
                trouvees.append((n, Version(str(v["tag_name"]).lstrip("v"), adresse)))
                break
    return max(trouvees, key=lambda t: t[0])[1] if trouvees else None


def verifier(actuelle: str, lire: Callable[[], Any] = lire_versions) -> tuple[bool, Version | None]:
    """(GitHub a répondu, version plus récente). Ne lève jamais : une vérification ratée ne gêne personne."""
    if numero(actuelle) is None:
        return False, None
    try:
        return True, plus_recente(actuelle, lire())
    except Exception:  # noqa: BLE001 - hors ligne, limite de GitHub, réponse inattendue…
        return False, None
