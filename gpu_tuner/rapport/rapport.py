"""Rapport avant/après (HTML + JSON) et export anonymisé (SPEC.md §13)."""

from __future__ import annotations

import getpass
import html
import json
import os
import platform
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from ..modeles import LIBELLES, Mode
from ..moteur import ResultatRecherche

STATUTS = {
    "valide": "Meilleur réglage validé trouvé",
    "aucun": "Aucun réglage meilleur que l'origine",
    "arret": "Recherche arrêtée par sécurité",
    "pause": "Recherche en pause",
    "pilote_change": "Pilote modifié pendant la recherche",
}


def construire(res: ResultatRecherche) -> dict[str, Any]:
    info = res.info
    ref = res.reference
    fin = res.mesure_finale
    tension_dispo = bool(ref and ref.tension_mv is not None)

    def mesure(nom: str, avant: float | None, apres: float | None, unite: str) -> dict[str, Any]:
        d: dict[str, Any] = {"mesure": nom, "avant": avant, "apres": apres, "unite": unite}
        if avant and apres is not None:
            d["ecart_pct"] = round(100 * (apres - avant) / avant, 1)
        return d

    mesures = []
    if ref:
        mesures = [
            mesure("Score (moyenne)", round(ref.score), round(fin.score) if fin and fin.score else None, ""),
            mesure("Puissance en charge de score", _r(ref.puissance_w), _r(fin.puissance_w if fin else None), "W"),
            mesure("Température GPU max", _r(ref.temp_max_gpu), _r(fin.temp_max if fin else None), "°C"),
            mesure("Fréquence GPU en charge de score", _r(ref.f_score), _r(fin.freq_score if fin else None), "MHz"),
            mesure("Fréquence GPU en charge légère", _r(ref.f_legere), _r(fin.freq_legere if fin else None), "MHz"),
        ]
        if tension_dispo:
            mesures.append(mesure("Tension en charge de score", _r(ref.tension_mv),
                                  _r(fin.tension_mv if fin else None), "mV"))
    niveau = None
    if res.statut == "valide":
        niveau = "Validé automatiquement et aussi en charge de jeu" if res.charge_de_jeu else \
            "Validé automatiquement — non testé en charge de jeu"
    return {
        "logiciel": "Gpu-auto-tweak",
        "date": datetime.now().isoformat(timespec="minutes"),
        "carte": info.nom if info else None,
        "identifiant_modele": info.pci_id if info else None,
        "generation": info.generation if info else None,
        "pilote": info.pilote_version if info else None,
        "experimental": bool(info.experimental) if info else True,
        "mode": res.mode.value if res.mode else None,
        "mode_libelle": Mode(res.mode).libelle if res.mode else None,
        "statut": res.statut,
        "statut_libelle": STATUTS.get(res.statut, res.statut),
        "motif": res.motif,
        "niveau_validation": niveau,
        "origine": res.origine.en_dict() if res.origine else None,
        "meilleur_reglage_valide": res.final.en_dict() if res.final else None,
        "mesures": mesures,
        "tension": None if tension_dispo else
        "Tension non disponible par l'interface du pilote : le gain est jugé par les watts et les performances.",
        "avertissements": res.avertissements,
        "historique": [{"essai": e.numero, "phase": e.phase, "reglage": e.reglage.en_dict(),
                        "verdict": e.verdict.value, "motifs": e.motifs,
                        "score": _r(e.score), "puissance_w": _r(e.puissance_w)} for e in res.historique],
        "systeme": {"windows": platform.platform(), "ordinateur": platform.node(), "utilisateur": _utilisateur()},
    }


def resume_console(res: ResultatRecherche) -> list[str]:
    """Le tableau « Avant / après » du rapport, en texte : il figure ainsi dans la sortie copiée (partie 6)."""
    mesures = construire(res)["mesures"]
    if not mesures or res.final is None:
        return []
    lignes = ["Avant / après (origine → meilleur réglage validé) :"]
    for m in mesures:
        ecart = f"  ({m['ecart_pct']:+.1f} %)" if m.get("ecart_pct") is not None else ""
        unite = f" {m['unite']}" if m["unite"] else ""
        lignes.append(f"  {m['mesure']:<36} {_v(m['avant'])}{unite} → {_v(m['apres'])}{unite}{ecart}")
    return lignes


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 1)


def _utilisateur() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------- anonymisation
CLES_PRIVEES = {"ordinateur", "utilisateur", "chemin", "dossier", "numero_serie", "uuid", "adresse_mac"}
MOTIF_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
MOTIF_CHEMIN_PERSO = re.compile(r"([A-Za-z]:\\Users\\|/home/|/Users/)[^\\/\s\"']+", re.IGNORECASE)


def anonymiser(donnees: Any, secrets: list[str] | None = None) -> Any:
    """Retire nom d'utilisateur, nom du PC, chemins personnels, numéros de série et identifiants uniques.
    L'identifiant PCI du modèle de carte est conservé (il désigne un modèle, pas une machine)."""
    secrets = [s for s in (secrets or [_utilisateur(), platform.node(), os.environ.get("COMPUTERNAME", "")])
               if s and len(s) >= 3]

    def nettoyer(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: ("(retiré)" if k in CLES_PRIVEES else nettoyer(x)) for k, x in v.items()}
        if isinstance(v, list):
            return [nettoyer(x) for x in v]
        if isinstance(v, str):
            v = MOTIF_UUID.sub("(identifiant retiré)", v)
            v = MOTIF_CHEMIN_PERSO.sub(r"\1(utilisateur)", v)
            for s in secrets:
                v = re.sub(re.escape(s), "(retiré)", v, flags=re.IGNORECASE)
            return v
        return v

    return nettoyer(donnees)


# ---------------------------------------------------------------- HTML
def en_html(d: dict[str, Any]) -> str:
    e = html.escape

    def tableau_reglages() -> str:
        o, f = d.get("origine") or {}, d.get("meilleur_reglage_valide") or {}
        lignes = "".join(f"<tr><td>{e(LIBELLES.get(k, k))}</td><td>{o.get(k)}</td><td><b>{f.get(k, '—')}</b></td></tr>"
                         for k in o)
        return f"<table><tr><th>Réglage</th><th>Origine</th><th>Meilleur réglage validé</th></tr>{lignes}</table>"

    def tableau_mesures() -> str:
        lignes = "".join(
            f"<tr><td>{e(m['mesure'])}</td><td>{_v(m['avant'])} {e(m['unite'])}</td>"
            f"<td>{_v(m['apres'])} {e(m['unite'])}</td><td>{_v(m.get('ecart_pct'))}{' %' if m.get('ecart_pct') is not None else ''}</td></tr>"
            for m in d["mesures"])
        return f"<table><tr><th>Mesure</th><th>Avant</th><th>Après</th><th>Écart</th></tr>{lignes}</table>"

    def historique() -> str:
        lignes = "".join(
            f"<tr class='{e(h['verdict'].replace(' ', '-'))}'><td>{h['essai']}</td><td>{e(h['phase'])}</td>"
            f"<td><code>{e(', '.join(f'{k}={v}' for k, v in h['reglage'].items()))}</code></td>"
            f"<td>{e(h['verdict'])}</td><td>{e('; '.join(h['motifs']))}</td></tr>" for h in d["historique"])
        return ("<table><tr><th>N°</th><th>Phase</th><th>Réglage</th><th>Verdict</th><th>Raison</th></tr>"
                f"{lignes}</table>")

    bandeau = ("<p class='exp'>⚠ Génération de carte <b>expérimentale</b> : pas encore validée sur du vrai "
               "matériel par la communauté.</p>") if d.get("experimental") else ""
    avert = "".join(f"<li>{e(a)}</li>" for a in d.get("avertissements", []))
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Rapport Gpu-auto-tweak</title>
<style>body{{font-family:system-ui,sans-serif;max-width:980px;margin:2em auto;color:#222}}
table{{border-collapse:collapse;width:100%;margin:1em 0}}td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}
th{{background:#f2f2f2}}.exp{{background:#fff3cd;padding:.6em;border-radius:6px}}
tr.instable td{{background:#fde2e2}}tr.non-concluant td{{background:#eef}}code{{font-size:.85em}}</style></head>
<body><h1>Rapport Gpu-auto-tweak</h1>{bandeau}
<p><b>Carte :</b> {e(str(d.get('carte')))} — pilote {e(str(d.get('pilote')))}<br>
<b>Mode :</b> {e(str(d.get('mode_libelle')))}<br><b>Résultat :</b> {e(d['statut_libelle'])}
{('<br><b>Validation :</b> ' + e(d['niveau_validation'])) if d.get('niveau_validation') else ''}
{('<br>' + e(d['motif'])) if d.get('motif') else ''}</p>
<p><i>« Meilleur réglage validé » ne veut pas dire « réglage parfait » : aucun test ne garantit la stabilité
dans tous les jeux.</i></p>
<h2>Réglages</h2>{tableau_reglages()}
<h2>Avant / après</h2>{tableau_mesures()}{('<p>' + e(d['tension']) + '</p>') if d.get('tension') else ''}
{('<h2>Avertissements</h2><ul>' + avert + '</ul>') if avert else ''}
<h2>Historique des essais</h2>{historique()}
</body></html>"""


def _v(x: Any) -> str:
    return "—" if x is None else str(x)


def ecrire(res: ResultatRecherche, dossier: Path) -> tuple[Path, Path]:
    d = construire(res)
    j = dossier / "rapport.json"
    h = dossier / "rapport.html"
    j.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    h.write_text(en_html(d), encoding="utf-8")
    return j, h


def exporter_anonyme(dossier: Path) -> tuple[Path, Path]:
    d = anonymiser(json.loads((dossier / "rapport.json").read_text(encoding="utf-8")))
    j = dossier / "rapport_anonyme.json"
    h = dossier / "rapport_anonyme.html"
    j.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    h.write_text(en_html(d), encoding="utf-8")
    return j, h
