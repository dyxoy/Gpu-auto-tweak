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

from .. import langue
from ..config import PHASE_VRAM_COURTE
from ..fichiers import ecrire_atomique
from ..journal import ORIGINE
from ..langue import a_traduire, active, liste, phrases, pourcent, tr, trt
from ..modeles import LIBELLES, Mode, Verdict
from ..moteur import DEJA_FROIDE, ResultatRecherche
from ..securite.ventilateurs import AILLEURS, FIXES, REFUSES, SANS_PROGRAMME

STATUTS = {
    "valide": a_traduire("Meilleur réglage validé trouvé"),
    "aucun": a_traduire("Aucun réglage meilleur que l'origine"),
    "arret": a_traduire("Recherche arrêtée par sécurité"),
    "pause": a_traduire("Recherche en pause"),
    "pilote_change": a_traduire("Pilote modifié pendant la recherche"),
    "restauration_echouee": a_traduire("Les réglages d'origine n'ont pas pu être remis"),
}


def statut_court(statut: str) -> str:
    """Le mot de la console (« Résultat : valide »)."""
    return {"valide": trt("valide"), "aucun": trt("aucun"), "arret": trt("arret"), "pause": trt("pause"),
            "pilote_change": trt("pilote_change"),
            "restauration_echouee": trt("restauration_echouee")}.get(statut, statut)


PHASES = {  # étapes d'une recherche (moteur.py)
    "gros": a_traduire("recherche à gros pas"), "fin": a_traduire("recherche à pas fins"), "vram": "VRAM",
    PHASE_VRAM_COURTE: "VRAM",
    "validation": a_traduire("validation longue"), "mesure": a_traduire("mesure finale"),
    "calibration_vram": a_traduire("mesure de l'unité de la VRAM"), "reprise": a_traduire("reprise"),
}

# Ce que les ventilateurs ont fait avant un test : pourquoi ils n'ont pas soufflé.
RAISONS = {
    DEJA_FROIDE: a_traduire("carte déjà froide"), FIXES: a_traduire("pas réglables sur cette carte"),
    AILLEURS: a_traduire("réglés par un autre logiciel"), REFUSES: a_traduire("refusé par la carte"),
    SANS_PROGRAMME: a_traduire("programme de surveillance absent ou arrêté"),
}


def construire(res: ResultatRecherche) -> dict[str, Any]:
    info = res.info
    ref = res.reference
    fin = res.mesure_finale
    # « Avant » vient des scores d'origine auxquels le réglage a été comparé, pris juste avant la mesure finale.
    avant = {k: v for k, v in ((fin.origine_mesuree if fin else None) or {}).items() if v is not None}
    tension_dispo = bool(ref and ref.tension_mv is not None)

    def mesure(cle: str, nom: str, avant: float | None, apres: float | None, unite: str) -> dict[str, Any]:
        d: dict[str, Any] = {"cle": cle, "mesure": nom, "avant": avant, "apres": apres, "unite": unite}
        if avant and apres is not None:
            d["ecart_pct"] = round(100 * (apres - avant) / avant, 1)
        return d

    mesures = []
    if ref:
        mesures = [
            mesure("score", tr("Score (moyenne)"), round(avant.get("score", ref.score)),
                   round(fin.score) if fin and fin.score else None, ""),
            mesure("puissance", tr("Puissance en charge de score"), _r(avant.get("puissance_w", ref.puissance_w)),
                   _r(fin.puissance_w if fin else None), "W"),
            mesure("temperature", tr("Température GPU max"), _r(ref.temp_max_gpu),
                   _r(fin.temp_max if fin else None), "°C"),
            mesure("frequence_score", tr("Fréquence GPU en charge de score"), _r(avant.get("freq_score", ref.f_score)),
                   _r(fin.freq_score if fin else None), "MHz"),
            mesure("frequence_legere", tr("Fréquence GPU en charge légère"), _r(ref.f_legere),
                   _r(fin.freq_legere if fin else None), "MHz"),
        ]
        if tension_dispo:
            mesures.append(mesure("tension", tr("Tension en charge de score"), _r(avant.get("tension_mv", ref.tension_mv)),
                                  _r(fin.tension_mv if fin else None), "mV"))
    niveau = None
    if res.statut == "valide":
        niveau = (tr("Validé automatiquement et aussi en charge de jeu") if res.charge_de_jeu
                  else tr("Validé automatiquement — non testé en charge de jeu"))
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
        "statut_libelle": tr(STATUTS.get(res.statut, res.statut)),
        "motif": res.motif,
        "niveau_validation": niveau,
        "origine": res.origine.en_dict() if res.origine else None,
        "meilleur_reglage_valide": res.final.en_dict() if res.final else None,
        "mesures": mesures,
        "tension": None if tension_dispo else tr("Tension non disponible par l'interface du pilote : le gain est jugé "
                                                 "par les watts et les performances."),
        "point_chaud": res.reference.point_chaud if res.reference else None,
        "refroidissements": res.refroidissements,
        "pawnio": [{"action": a, "reussi": ok, "code": code} for a, ok, code in res.pawnio],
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
    lignes = [trt("Avant / après (origine → meilleur réglage validé) :")]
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
# Un nom peut contenir des espaces (« Jean Dupont ») ; Python double les « \\ » dans ses messages d'erreur.
MOTIF_CHEMIN_PERSO = re.compile(r"([A-Za-z]:[\\/]+Users[\\/]+|/home/|/Users/)"
                                r"(?:[^\\/\"<>|:*?\r\n]+(?=[\\/])|[^\\/\s\"']+)", re.IGNORECASE)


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
            for s in secrets:  # d'abord le nom entier : couper « Jean » d'un chemin laisserait « Dupont »
                v = re.sub(rf"(?<!\w){re.escape(s)}(?!\w)", "(retiré)", v, flags=re.IGNORECASE)  # « Max » ≠ « maximum »
            return MOTIF_CHEMIN_PERSO.sub(r"\1(utilisateur)", v)
        return v

    return nettoyer(donnees)


# ---------------------------------------------------------------- HTML
def en_html(d: dict[str, Any]) -> str:
    e = html.escape

    def tableau(titres: list[str], lignes: str) -> str:
        return "<table><tr>" + "".join(f"<th>{e(t)}</th>" for t in titres) + f"</tr>{lignes}</table>"

    def tableau_reglages() -> str:
        o, f = d.get("origine") or {}, d.get("meilleur_reglage_valide") or {}
        return tableau([tr("Réglage"), tr("Origine"), tr("Meilleur réglage validé")], "".join(
            f"<tr><td>{e(tr(LIBELLES.get(k, k)))}</td><td>{e(_v(o.get(k)))}</td><td><b>{e(_v(f.get(k)))}</b></td></tr>"
            for k in o))

    def valeur(x: Any, unite: str) -> str:
        return f"<td><bdi>{e(_v(x))}{' ' + e(unite) if x is not None and unite else ''}</bdi></td>"

    def tableau_mesures() -> str:
        return tableau([tr("Mesure"), tr("Avant"), tr("Après"), tr("Écart")], "".join(
            f"<tr><td>{e(m['mesure'])}</td>{valeur(m['avant'], m['unite'])}{valeur(m['apres'], m['unite'])}"
            f"{valeur(m.get('ecart_pct'), '%')}</tr>" for m in d["mesures"]))

    def historique() -> str:
        return tableau([tr("N°"), tr("Étape"), tr("Réglage"), tr("Verdict"), tr("Raison")], "".join(
            f"<tr class='{e(h['verdict'].replace(' ', '-'))}'><td>{e(_v(h['essai']))}</td>"
            f"<td>{e(tr(PHASES.get(h['phase'], h['phase'])))}</td>"
            f"<td><code><bdi>{e(', '.join(f'{k}={v}' for k, v in h['reglage'].items()))}</bdi></code></td>"
            f"<td>{e(Verdict(h['verdict']).libelle)}</td><td>{e(phrases(h['motifs']))}</td></tr>"
            for h in d["historique"]))

    def refroidissements() -> str:
        def ligne(r: dict[str, Any]) -> str:
            raison = tr(RAISONS[r["raison"]]) if r["raison"] in RAISONS else ""
            vitesse = "" if r["vitesse"] is None else pourcent(str(r["vitesse"]))
            cases = [tr("Origine") if r["phase"] == ORIGINE else tr(PHASES.get(r["phase"], r["phase"])),
                     f"{_v(r['de'])} → {_v(r['a'])} °C", f"{_v(r['duree_s'])} s",
                     liste(x for x in (vitesse, raison) if x) or _v(None), _v(r["tours"]), oui_non(r["rendus"])]
            return "<tr>" + "".join(f"<td><bdi>{e(c)}</bdi></td>" for c in cases) + "</tr>"
        return tableau([tr("Étape"), tr("Température"), tr("Durée"), tr("Ventilateurs"), tr("Tours/min"),
                        tr("Rendus à la carte")], "".join(map(ligne, d["refroidissements"])))

    def verifications() -> str:
        """Ce que la carte et Windows ont vraiment fait : lu par celui qui reçoit le rapport."""
        pawnio = [(tr("PawnIO installé") if p["action"] == "pose" else tr("PawnIO retiré"),
                   oui_non(p["reussi"]) + ("" if p["code"] is None else f" ({p['code']})")) for p in d.get("pawnio", [])]
        if pawnio:
            pawnio.insert(1, (tr("Point le plus chaud de la puce lu"), oui_non(d.get("point_chaud") is not None)))
        texte = "".join(f"<li>{e(nom)} — <bdi>{e(x)}</bdi></li>" for nom, x in pawnio)
        texte = f"<ul>{texte}</ul>" if texte else ""
        if d.get("refroidissements"):
            texte += f"<p>{e(tr('Carte refroidie avant les tests de performances'))}</p>{refroidissements()}"
        return f"<h2>{e(tr('Vérifications'))}</h2>{texte}" if texte else ""

    def oui_non(x: bool) -> str:
        return tr("Oui") if x else tr("Non")

    bandeau = ("<p class='exp'>⚠ " + e(tr("Génération de carte expérimentale : pas encore validée sur du vrai "
                                          "matériel par la communauté.")) + "</p>") if d.get("experimental") else ""
    avert = "".join(f"<li>{e(a)}</li>" for a in d.get("avertissements", []))
    entete = [tr("Carte : {carte} — pilote {pilote}", carte=d.get("carte"), pilote=d.get("pilote")),
              tr("Mode : {mode}", mode=d.get("mode_libelle")),
              tr("Résultat : {resultat}", resultat=d["statut_libelle"])]
    if d.get("niveau_validation"):
        entete.append(tr("Validation : {niveau}", niveau=d["niveau_validation"]))
    if d.get("point_chaud") is not None:
        entete.append(tr("Point le plus chaud de la puce : {temp} °C", temp=round(d["point_chaud"])))
    if d.get("motif"):
        entete.append(d["motif"])
    titre = e(tr("Rapport Gpu-auto-tweak"))
    sens = "rtl" if active().droite_a_gauche else "ltr"
    return f"""<!DOCTYPE html>
<html lang="{langue.code_actif}" dir="{sens}"><head><meta charset="utf-8"><title>{titre}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:980px;margin:2em auto;color:#222}}
table{{border-collapse:collapse;width:100%;margin:1em 0}}td,th{{border:1px solid #ccc;padding:4px 8px;text-align:start}}
th{{background:#f2f2f2}}.exp{{background:#fff3cd;padding:.6em;border-radius:6px}}
tr.instable td{{background:#fde2e2}}tr.non-concluant td{{background:#eef}}code{{font-size:.85em}}</style></head>
<body><h1>{titre}</h1>{bandeau}
<p>{"<br>".join(e(x) for x in entete)}</p>
<p><i>{e(tr("« Meilleur réglage validé » ne veut pas dire « réglage parfait » : aucun test ne garantit la stabilité "
            "dans tous les jeux."))}</i></p>
<h2>{e(tr("Réglages"))}</h2>{tableau_reglages()}
<h2>{e(tr("Avant / après"))}</h2>{tableau_mesures()}{('<p>' + e(d['tension']) + '</p>') if d.get('tension') else ''}
{('<h2>' + e(tr("Avertissements")) + '</h2><ul>' + avert + '</ul>') if avert else ''}
<h2>{e(tr("Historique des essais"))}</h2>{historique()}
{verifications()}
</body></html>"""


def _v(x: Any) -> str:
    return "—" if x is None else str(x)


def ecrire(res: ResultatRecherche, dossier: Path) -> tuple[Path, Path]:
    d = construire(res)
    j = dossier / "rapport.json"
    h = dossier / "rapport.html"
    ecrire_atomique(j, json.dumps(d, ensure_ascii=False, indent=2))  # disque plein : jamais un rapport à moitié écrit
    ecrire_atomique(h, en_html(d))
    return j, h


def exporter_anonyme(dossier: Path) -> tuple[Path, Path]:
    d = anonymiser(json.loads((dossier / "rapport.json").read_text(encoding="utf-8")))
    j = dossier / "rapport_anonyme.json"
    h = dossier / "rapport_anonyme.html"
    j.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    h.write_text(en_html(d), encoding="utf-8")
    return j, h
