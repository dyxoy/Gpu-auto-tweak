"""Vérifie que TOUTE écriture de réglage passe par le module de sécurité (SPEC.md §12).

Règles contrôlées par analyse du code (AST) :
1. `ecrire_reglage(...)`, `restaurer_origine(...)`, `ecrire_ventilateurs(...)`, `ecrire_courbe(...)`, `ecrire_puissance(...)` et
   `ventilateurs_automatiques(...)` d'un pilote ne sont appelées que depuis
   `gpu_tuner/securite/garde.py` (et, pour l'enchaînement interne, depuis l'adaptateur lui-même).
2. Les fonctions d'écriture des bibliothèques (NVML `nvmlDeviceSet*`/`nvmlDeviceReset*`, ADLX `Set*`,
   `ResetToFactory`) ne sont appelées que dans les adaptateurs `materiel/` et leurs imitations.
   Les appels indirects sont aussi vus : nom passé en texte (`getattr(n, "nvmlDevice" + "Set…")`,
   `operator.attrgetter`, `methodcaller`, recherche de pointeur de fonction par son nom…), les
   concaténations de textes constants étant recalculées.
3. Un accès par nom CALCULÉ (`getattr(x, variable)`, `attrgetter(variable)`…) n'est permis que dans les
   fichiers listés dans `ACCES_DYNAMIQUES_AUTORISES`, chacun avec sa raison : ailleurs, il pourrait cacher
   une écriture que la règle 2 ne voit pas.

4. Programme des ventilateurs (Rust, `ventilateurs/src/`) : seule la vitesse des ventilateurs y est écrite, seulement
   dans `nvml.rs`, avec un jeton que seule `garde.rs` peut fabriquer. L'imitation (`faux_nvml/`) n'est jamais livrée.

Dossiers analysés : `gpu_tuner/`, `outils_pc/` (scripts lancés à la main sur le PC) et `ventilateurs/src/`.

Code de sortie 0 si tout est conforme, 1 sinon (liste des violations).
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
PAQUET = RACINE / "gpu_tuner"
OUTILS_PC = RACINE / "outils_pc"
RUST = RACINE / "ventilateurs" / "src"
RUST_ECRITURES = {"nvmlDeviceSetFanSpeed_v2", "nvmlDeviceSetDefaultFanSpeed_v2"}
METHODES_PILOTE = {"ecrire_reglage", "restaurer_origine", "ecrire_ventilateurs", "ventilateurs_automatiques",
                   "ecrire_courbe", "ecrire_puissance"}
ADLX_ECRITURE = {"SetGPUMaxFrequency", "SetGPUVoltage", "SetMaxVRAMFrequency", "SetPowerLimit", "ResetToFactory",
                 "SetGPUMinFrequency", "SetMemoryTimingDescription", "SetTDCLimit", "SetFanTuningStates",
                 "SetFanSpeed", "SetTemperature", "SetZeroRPMState", "SetMinFanSpeed", "SetTargetFanSpeed", "SetMinAcousticLimit"}
AUTORISES_PILOTE = {"gpu_tuner/securite/garde.py", "gpu_tuner/materiel/amd_adlx.py",
                    "gpu_tuner/materiel/nvidia_nvml.py"}
AUTORISES_BIBLIOTHEQUE = ("gpu_tuner/materiel/nvidia_nvml.py", "gpu_tuner/materiel/amd_adlx.py",
                          "gpu_tuner/materiel/simulation/")
# Exceptions documentées, une par fichier, avec la raison.
EXCEPTIONS_BIBLIOTHEQUE = {
    "outils_pc/essai_nvml.py": "essai manuel de TESTS_PC.md (tests 15 et 16), hors du logiciel : écrit "
                               "0 ou +15 MHz seulement, relit, et remet 0 dans un `finally`",
}
ACCES_DYNAMIQUES_AUTORISES = {
    "gpu_tuner/materiel/": "adaptateurs : appels par nom aux bibliothèques, contrôlés par la règle 2",
    "gpu_tuner/analyse/criteres.py": "lecture des champs d'un échantillon (temperature_c, freq_gpu_mhz…)",
}
FONCTIONS_PAR_NOM = {"getattr", "attrgetter", "methodcaller"}


def ecriture_bibliotheque(nom: str) -> bool:
    return nom.startswith(("nvmlDeviceSet", "nvmlDeviceReset")) or nom in ADLX_ECRITURE


def texte_constant(n: ast.AST) -> str | None:
    """Valeur d'un texte constant, concaténations (`"a" + "b"`) et f-strings sans variable comprises."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        g, d = texte_constant(n.left), texte_constant(n.right)
        return g + d if g is not None and d is not None else None
    if isinstance(n, ast.JoinedStr):
        morceaux = [texte_constant(v) for v in n.values]
        return "".join(morceaux) if all(m is not None for m in morceaux) else None  # type: ignore[arg-type]
    return None


def nom_appele(f: ast.AST) -> str | None:
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return None


def autorise(relatif: str, prefixes) -> bool:  # noqa: ANN001
    return any(relatif == p or (p.endswith("/") and relatif.startswith(p)) for p in prefixes)


def analyser(fichier: Path, relatif: str) -> list[str]:
    violations = []
    lib_ok = relatif.startswith(AUTORISES_BIBLIOTHEQUE) or relatif in EXCEPTIONS_BIBLIOTHEQUE
    arbre = ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier))
    for noeud in ast.walk(arbre):
        if not isinstance(noeud, ast.Call):
            continue
        nom = nom_appele(noeud.func)
        if nom in METHODES_PILOTE and relatif not in AUTORISES_PILOTE:
            violations.append(f"{relatif}:{noeud.lineno} appelle {nom}() hors du module de sécurité")
        if nom and ecriture_bibliotheque(nom) and not lib_ok:
            violations.append(f"{relatif}:{noeud.lineno} appelle {nom}() hors des adaptateurs matériels")
        # Noms de fonctions passés en texte (getattr, attrgetter, pointeur de fonction…).
        for arg in noeud.args:
            t = texte_constant(arg)
            if t is not None and ecriture_bibliotheque(t) and not lib_ok:
                violations.append(f"{relatif}:{noeud.lineno} désigne {t} par son nom hors des adaptateurs "
                                  "matériels")
        if nom in FONCTIONS_PAR_NOM:
            position = 1 if nom == "getattr" else 0
            if len(noeud.args) > position and texte_constant(noeud.args[position]) is None \
                    and not autorise(relatif, ACCES_DYNAMIQUES_AUTORISES):
                violations.append(f"{relatif}:{noeud.lineno} {nom}() avec un nom calculé : écriture cachée "
                                  "possible (ajouter une exception motivée dans ACCES_DYNAMIQUES_AUTORISES)")
    return violations


def analyser_rust(texte: str, relatif: str) -> list[str]:
    violations = []
    for n, ligne in enumerate(texte.splitlines(), 1):
        code = ligne.split("//")[0]
        for nom in re.findall(r"nvmlDevice(?:Set|Reset)\w*", code):
            if relatif != "nvml.rs" or nom not in RUST_ECRITURES:
                violations.append(f"ventilateurs/src/{relatif}:{n} désigne {nom}, interdit à cet endroit")
        if relatif != "garde.rs" and re.search(r"\bJeton\s*\(", code):
            violations.append(f"ventilateurs/src/{relatif}:{n} fabrique un jeton hors de garde.rs")
        # Une fonction cherchée par un nom calculé pourrait cacher une écriture. Exceptions : là où elles sont définies.
        if re.search(r"\b(?:chercher|fonction)\((?!&b, c\"|c\")", code) and "fn " not in code \
                and code.strip() != "let p = b.fonction(nom)?;":
            violations.append(f"ventilateurs/src/{relatif}:{n} cherche une fonction par un nom calculé")
    return violations


def verifier(*dossiers: Path) -> list[str]:
    violations = []
    for dossier in dossiers or (PAQUET, OUTILS_PC):
        if not dossier.exists():
            continue
        for f in sorted(dossier.rglob("*.py")):
            relatif = f.relative_to(RACINE).as_posix() if f.is_relative_to(RACINE) else f.name
            violations += analyser(f, relatif)
    if not dossiers:
        sources = sorted(RUST.rglob("*.rs"))
        for f in sources:
            violations += analyser_rust(f.read_text(encoding="utf-8"), f.relative_to(RUST).as_posix())
        if not sources:
            violations.append("ventilateurs/src : introuvable")
    return violations


def main() -> int:
    v = verifier()
    for x in v:
        print("VIOLATION :", x)
    if not v:
        print("OK : toutes les écritures de réglage passent par gpu_tuner/securite/garde.py, ou par "
              "ventilateurs/src/garde.rs (ventilateurs seulement)")
        for f, raison in EXCEPTIONS_BIBLIOTHEQUE.items():
            print(f"  exception documentée : {f} ({raison})")
    return 1 if v else 0


if __name__ == "__main__":
    sys.exit(main())
