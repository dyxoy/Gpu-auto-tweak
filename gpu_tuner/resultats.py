"""Résultats par mode, pour l'interface débutants (SPEC.md §15 bis).

À la fin d'une recherche validée, le moteur range le résultat du mode dans ``resultats/<mode>.json`` (et son
rapport dans ``resultats/<mode>.html``) : un résultat par mode, gardé quand on cherche un autre mode.
Ce module ne dépend pas de Qt : l'écran « Mes résultats » l'appelle, les tests aussi.

Toute écriture de réglage passe par la garde (``gpu_tuner/securite/garde.py``), comme la tâche de démarrage.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import Options
from .fichiers import ecrire_json
from .journal import FIN_SESSION, PAUSE, RECUPERATION, ContenuJournal, Journal, lire_journal
from .langue import a_traduire, date, joindre, liste, nombre, suite, tr, trn
from .materiel.base import PiloteGPU
from .modeles import Duree, InfoGPU, Mode, Plage, Reglage, Verdict
from .securite.bornes import PERSONNALISE

DOSSIER = "resultats"
PROFIL_DESINSTALLE = "profil.desactive.json"  # écrit par la désinstallation (interface/cli.py)
FICHIER_PERSONNALISE = "personnalise.json"  # dernières valeurs saisies (proposées à la prochaine ouverture)
A_JOUR, PILOTE_CHANGE, AUTRE_CARTE = "a_jour", "pilote_change", "autre_carte"

# SPEC.md §8.4 : durée totale typique, avant toute mesure sur le PC de l'utilisateur.
DUREES_TYPIQUES = {Duree.RAPIDE: a_traduire("environ 1 h 30 à 2 h 30"),
                   Duree.NORMALE: a_traduire("environ 3 à 5 h"), Duree.APPROFONDIE: a_traduire("environ 7 à 12 h")}
DUREE_ACCUEIL = Options().duree  # la durée par défaut : l'écran d'accueil ne propose pas de choix

# Les mots de l'écran d'accueil (SPEC.md §15 bis) : pas de jargon. Traduits à l'affichage (`tr`).
TITRES = {
    Mode.OC: a_traduire("Plus de performances"),
    Mode.OC_UV: a_traduire("Un peu plus de performances, sans chauffer plus"),
    Mode.UV: a_traduire("Un peu moins de chaleur et de bruit"),
}
NOMS_TECHNIQUES = {Mode.OC: a_traduire("Overclocking"), Mode.OC_UV: a_traduire("Overclocking + undervolting"),
                   Mode.UV: a_traduire("Undervolting")}
EXPLICATIONS = {
    Mode.OC: a_traduire(
        "Pousse la carte le plus loin possible : la tension n'est pas baissée et la limite de puissance passe au "
        "maximum du fabricant. C'est le mode qui gagne le plus de performances, mais le gain dépend de la carte. En "
        "échange, la carte chauffe, fait plus de bruit et consomme plus."),
    Mode.OC_UV: a_traduire(
        "La tension est baissée, ce qui libère un peu de marge pour monter la fréquence sans consommer ni chauffer "
        "beaucoup plus qu'aujourd'hui. Le gain est plus petit qu'en mode 1, parfois presque nul."),
    Mode.UV: a_traduire(
        "La carte chauffe un peu moins, fait parfois un peu moins de bruit et consomme un peu moins ; les "
        "performances restent à peu près les mêmes. L'écart dépend de la carte."),
}
# Ce qui change, en quatre lignes (performances, chaleur, bruit, consommation).
# Volontairement prudent et approximatif (demande de l'utilisateur, 20/12/2026) : mieux vaut une bonne surprise
# qu'une promesse. Les chiffres réels dépendent de la carte : seule la recherche les mesure.
EFFETS = {
    Mode.OC: (a_traduire("Un peu plus, souvent +3 à +6\u00a0% environ"),
              a_traduire("Plus chaude, de plusieurs degrés"), a_traduire("Ventilateurs plus audibles"),
              a_traduire("Nettement plus, jusqu'au maximum du fabricant")),
    Mode.OC_UV: (a_traduire("Un peu plus, souvent +1 à +4\u00a0% environ"),
                 a_traduire("À peu près la même, parfois un peu plus"), a_traduire("À peu près le même"),
                 a_traduire("À peu près la même")),
    Mode.UV: (a_traduire("À peu près les mêmes, parfois jusqu'à 2\u00a0% de moins"),
              a_traduire("Un peu plus fraîche, quelques degrés"), a_traduire("Parfois un peu plus silencieuse"),
              a_traduire("Un peu moins")),
}


def texte_fin(dossier: Path, res: Any, revalidation: bool = False) -> str:
    """Fin d'une recherche en clair (hors pause) : dans la fenêtre, ou à la prochaine ouverture si le PC s'éteint."""
    if res.statut == "valide":
        r = lire(dossier).get(Mode(res.mode))
        gains = r.gains() if r else ""
        texte = (tr("Revalidé avec ce pilote ! {gains}.", gains=gains) if revalidation
                 else tr("Terminé ! {gains}.", gains=gains)) + "\n\n" + tr(
            "Réglages d'origine remis. Pour utiliser ce résultat : « Mes résultats », puis « Appliquer ».")
    elif res.statut == "aucun" and revalidation:
        texte = res.motif
    elif res.statut == "aucun":
        texte = suite(tr("Aucun réglage meilleur que celui d'origine n'a été trouvé."), res.motif)
    else:
        texte = suite(tr("Recherche arrêtée."), res.motif)
    if not res.origine_remise:
        texte += "\n\n" + tr("Les réglages d'origine n'ont PAS pu être vérifiés : redémarrez le PC.")
    return texte


def carte_id(info: InfoGPU) -> str:
    """L'empreinte sans la version du pilote : la même carte, quel que soit le pilote."""
    return "|".join((str(info.marque), info.pci_id, info.sous_systeme, info.bios, info.identifiant_unique))


@dataclass
class ResultatMode:
    mode: Mode
    date: str
    carte: str
    pilote: str
    empreinte: str
    carte_id: str
    origine: Reglage
    reglage: Reglage
    duree: Duree
    duree_s: float | None = None
    mesures: list[dict[str, Any]] = field(default_factory=list)

    def en_dict(self) -> dict[str, Any]:
        return {"mode": self.mode.value, "date": self.date, "carte": self.carte, "pilote": self.pilote,
                "empreinte": self.empreinte, "carte_id": self.carte_id, "origine": self.origine.en_dict(),
                "reglage": self.reglage.en_dict(), "duree": self.duree.value, "duree_s": self.duree_s,
                "mesures": self.mesures}

    @staticmethod
    def depuis_dict(d: dict[str, Any]) -> ResultatMode:
        return ResultatMode(Mode(d["mode"]), d["date"], d["carte"], d["pilote"], d["empreinte"], d["carte_id"],
                            Reglage(d["origine"]), Reglage(d["reglage"]), Duree(d["duree"]), d.get("duree_s"),
                            list(d.get("mesures") or []))

    def _mesure(self, cle: str) -> dict[str, Any] | None:
        """Par sa clé ; les résultats enregistrés avant les traductions n'ont que le nom français."""
        debut = {"score": "Score", "puissance": "Puissance", "temperature": "Température"}[cle]
        return next((m for m in self.mesures if m.get("cle", "") == cle
                     or "cle" not in m and m["mesure"].startswith(debut)), None)

    def gains(self) -> str:
        """En mots simples et volontairement pessimistes : les performances arrondies vers le bas, la
        consommation (par 5 W) et la température arrondies vers le haut ; le bruit, non mesuré, déduit de la
        consommation. Exemple : « environ +6 % de performances, environ +15 W, environ +3 °C, ventilateurs
        sans doute plus audibles »."""
        perf, degres, watts = self.chiffres()
        return texte_gains(perf, watts, degres)

    def chiffres(self) -> tuple[float | None, float | None, float | None]:
        """(performances en %, température en °C, consommation en W), tels que mesurés."""
        score = self._mesure("score")
        return (score.get("ecart_pct") if score else None), self._ecart("temperature"), self._ecart("puissance")

    def _ecart(self, cle: str) -> float | None:
        m = self._mesure(cle)
        if m and m.get("avant") is not None and m.get("apres") is not None:
            return float(m["apres"] - m["avant"])
        return None

    def date_lisible(self) -> str:
        try:
            return date(datetime.fromisoformat(self.date))
        except ValueError:
            return self.date


def texte_gains(perf_pct: float | None, watts: float | None, degres: float | None) -> str:
    """En mots simples et volontairement pessimistes : les performances arrondies vers le bas, la consommation
    (par 5 W) et la température arrondies vers le haut ; le bruit, non mesuré, déduit de la consommation.
    Exemple : « environ +6 % de performances, environ +15 W, environ +3 °C, ventilateurs sans doute plus
    audibles »."""
    morceaux = []
    if perf_pct is not None:
        p = math.floor(perf_pct)
        morceaux.append(tr("à peu près les mêmes performances") if p == 0
                        else tr("environ {gain}\u00a0% de performances", gain=_signe(p)))
    if watts is not None:
        w = 5 * math.ceil(watts / 5)
        morceaux.append(tr("à peu près la même consommation") if w == 0
                        else tr("environ {ecart}\u00a0W", ecart=_signe(w)))
    if degres is not None:
        c = math.ceil(degres)
        morceaux.append(tr("à peu près la même température") if c == 0
                        else tr("environ {ecart}\u00a0°C", ecart=_signe(c)))
    if watts is not None:
        morceaux.append(tr("ventilateurs sans doute plus audibles") if watts >= 5
                        else tr("peut-être un peu plus silencieuse") if watts <= -15
                        else tr("bruit à peu près le même"))
    return liste(morceaux) if morceaux else tr("gains non mesurés")


def _signe(x: float) -> str:
    return f"+{x:g}" if x > 0 else f"−{abs(x):g}"  # vrai signe moins, plus lisible


def _chemin(dossier: Path, mode: Mode) -> Path:
    return dossier / DOSSIER / f"{mode.value}.json"


def enregistrer(dossier: Path, res: Any, duree: Duree) -> Path:
    """Appelé par le moteur à la fin d'une recherche validée (origine remise et relue)."""
    from .rapport.rapport import construire, en_html

    assert res.info is not None and res.final is not None and res.mode is not None
    d = construire(res)
    r = ResultatMode(Mode(res.mode), datetime.now().isoformat(timespec="minutes"), res.info.nom,
                     res.info.pilote_version, res.info.empreinte(), carte_id(res.info),
                     res.origine or Reglage(), res.final, duree, res.duree_s, d["mesures"])
    chemin = _chemin(dossier, r.mode)
    ecrire_json(chemin, r.en_dict())
    chemin.with_suffix(".html").write_text(en_html(d), encoding="utf-8")
    return chemin


def lire(dossier: Path) -> dict[Mode, ResultatMode]:
    out = {}
    for m in Mode:
        c = _chemin(dossier, m)
        if c.exists():
            try:
                out[m] = ResultatMode.depuis_dict(json.loads(c.read_text(encoding="utf-8")))
            except (ValueError, KeyError, TypeError):
                continue  # fichier abîmé : le résultat est simplement absent
    return out


def rapport(dossier: Path, mode: Mode) -> Path | None:
    h = _chemin(dossier, mode).with_suffix(".html")
    return h if h.exists() else None


def etat(r: ResultatMode, info: InfoGPU) -> str:
    if carte_id(info) != r.carte_id:
        return AUTRE_CARTE
    return A_JOUR if info.empreinte() == r.empreinte else PILOTE_CHANGE


def duree_estimee(mode: Mode, dossier: Path, duree: Duree = DUREE_ACCUEIL) -> str:
    """SPEC.md §8.4, corrigée par la durée mesurée sur ce PC quand ce mode y a déjà été cherché."""
    r = lire(dossier).get(mode)
    if r is not None and r.duree == duree and r.duree_s:
        return tr("environ {duree} (mesuré sur ce PC)", duree=_heures(r.duree_s))
    return tr(DUREES_TYPIQUES[duree])


def duree_revalidation(r: ResultatMode) -> str:
    """Validation longue de la durée du test d'origine, plus la référence et la mesure (environ 10 min). La validation finit
    toujours un tour complet des charges : jusqu'à un quart d'heure de plus."""
    from .config import DUREES

    return tr("environ {duree}", duree=_heures(DUREES[r.duree]["validation"] + 25 * 60))


def _heures(s: float) -> str:
    minutes = max(5, round(s / 60 / 5) * 5)
    h, m = divmod(minutes, 60)
    if h == 0:
        return tr("{m} min", m=m)
    return tr("{h} h", h=h) if m == 0 else tr("{h} h {m}", h=h, m=f"{m:02d}")


# ---------------------------------------------------------------- appliquer / revenir à l'origine
def _profil(dossier: Path) -> dict[str, Any] | None:
    c = dossier / "profil.json"
    if not c.exists():
        return None
    try:
        p = json.loads(c.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return p if isinstance(p, dict) else None


def actif(dossier: Path) -> Mode | None:
    """Le mode dont le résultat a été appliqué par « Mes résultats » (un seul à la fois ; None aussi quand
    c'est un réglage personnalisé : voir `personnalise_actif`)."""
    p = _profil(dossier)
    if not (p and p.get("actif") and p.get("mode")) or p["mode"] == PERSONNALISE:
        return None
    return Mode(p["mode"])


def personnalise_actif(dossier: Path) -> bool:
    p = _profil(dossier)
    return bool(p and p.get("actif") and p.get("mode") == PERSONNALISE)


def reglage_applique(dossier: Path) -> bool:
    """Un réglage (résultat d'un mode ou réglage personnalisé) est appliqué : la carte n'est pas à l'origine."""
    p = _profil(dossier)
    return bool(p and p.get("actif"))


def toujours_en_place(pilote: PiloteGPU, dossier: Path) -> bool:
    """Le réglage noté comme appliqué est-il encore sur la carte ? Un redémarrage du PC ou un plantage du pilote
    l'efface sans prévenir. Le plafond de fréquence, que NVML ne sait pas relire, n'est pas comparé."""
    p = _profil(dossier)
    if not (p and p.get("actif") and isinstance(p.get("reglage"), dict)):
        return True
    relu = pilote.lire_reglage()
    ignores = set() if pilote.capacites().plafond_relisible else {"plafond_gpu_mhz"}
    return all(relu[k] == v for k, v in p["reglage"].items() if k in relu and k not in ignores)


def _noter_applique(dossier: Path, profil: dict[str, Any]) -> None:
    """Le profil appliqué, avec l'heure (un arrêt anormal d'AVANT ne compte pas contre lui au démarrage), et son
    origine, que la désinstallation et la commande « restaurer » remettent."""
    profil["applique_le"] = time.time()
    ecrire_json(dossier / "origine.json", profil["origine"])
    ecrire_json(dossier / "profil.json", profil)


def clore_interruption(pilote: PiloteGPU, dossier: Path) -> str:
    """Une recherche coupée net (PC planté, logiciel fermé de force) empêchait d'appliquer quoi que ce soit avant
    d'avoir tout repris. Elle devient une recherche en pause, comme si la reprise commençait : origine remise et
    relue par la garde, essai coupé marqué instable. Renvoie « » si tout va bien, sinon la raison."""
    from .moteur import MOTIF_COUPE

    j = lire_journal(dossier / "essais.jsonl")
    etat_ = j.etat_derniere_session()
    chaine = j.chaine_de_reprise()
    if not j.recherche_en_cours() or etat_ == "pause" or not chaine:
        return ""
    info = pilote.identifier()
    e = j.origine_en_cours()
    meme_carte = str(chaine[-1][0].get("empreinte")) == info.empreinte()
    origine = Reglage(e["reglage"]) if e is not None and meme_carte else _origine(pilote, dossier, info)
    journal = Journal(dossier / "essais.jsonl")
    if not _garde(pilote, Mode.OC_UV, origine, journal).restaurer("recherche interrompue : mise en pause"):
        return tr("Les réglages d'origine n'ont pas pu être vérifiés : redémarrez le PC.")
    for essai in ContenuJournal.essais_ouverts(chaine):
        journal.ecrire(RECUPERATION, essai=essai["essai"], reglage=essai["reglage"],
                       verdict=Verdict.INSTABLE.value, phase=essai.get("phase", ""), motif=tr(MOTIF_COUPE))
    reprenable = etat_ == "interrompue" and e is not None
    journal.ecrire(PAUSE if reprenable else FIN_SESSION, origine_remise=True,
                   motif="recherche interrompue : réglages d'origine remis, avancée gardée")
    return ""


def _garde(pilote: PiloteGPU, mode: Mode | str, origine: Reglage, journal: Journal | None = None) -> Any:
    from .securite.bornes import bornes_application
    from .securite.garde import Garde

    info = pilote.identifier()
    bornes = bornes_application(info.marque, str(getattr(mode, "value", mode)), pilote.plages(), origine)
    nr = () if pilote.capacites().plafond_relisible else ("plafond_gpu_mhz",)
    return Garde(pilote, bornes, journal, non_relisibles=nr)


REFUSE = a_traduire("Réglage refusé par les sécurités ({raison}) : rien n'a été modifié.")
NON_APPLIQUE = a_traduire("Le réglage n'a pas pu être appliqué ({raison}) : réglages d'origine remis.")


def appliquer(pilote: PiloteGPU, dossier: Path, r: ResultatMode, forcer: bool = False) -> tuple[bool, str]:
    """Applique un résultat validé, par la garde. Après une mise à jour du pilote, seulement si ``forcer``."""
    info = pilote.identifier()
    e = etat(r, info)
    if e == AUTRE_CARTE:
        return False, tr("Ce résultat a été trouvé sur une autre carte graphique : il n'est pas appliqué.")
    if e == PILOTE_CHANGE and not forcer:
        return False, tr("Le pilote a changé depuis le test : une confirmation est demandée.")
    raison = clore_interruption(pilote, dossier)
    if raison:
        return False, raison
    from .securite.garde import RefusReglage

    try:
        res = _garde(pilote, r.mode, r.origine).appliquer(r.reglage)
    except RefusReglage as ex:
        return False, tr(REFUSE, raison=ex)
    if not res.conforme:
        return False, tr(NON_APPLIQUE, raison=res.motif)
    ancien = _profil(dossier) or {}
    profil = {"empreinte": info.empreinte(), "carte": info.nom, "pilote": info.pilote_version,
              "mode": r.mode.value, "reglage": r.reglage.en_dict(), "origine": r.origine.en_dict(),
              "valide": True, "actif": True, "pilote_du_test": r.pilote, "force": e == PILOTE_CHANGE,
              "au_demarrage": bool(ancien.get("au_demarrage")),
              "garder_maj_pilote": bool(ancien.get("garder_maj_pilote"))}
    _noter_applique(dossier, profil)
    return True, tr("Réglage appliqué et vérifié.")


@dataclass
class ReglageRetrouve:
    """Ce qui était en place avant la désinstallation (`profil.desactive.json`)."""

    applique: bool
    mode: str
    reglage: Reglage
    demarrage: bool
    maj_pilote: bool
    meme_pilote: bool
    pilote: str


def retrouver_avant(dossier: Path, info: InfoGPU) -> ReglageRetrouve | None:
    """Après une désinstallation puis une réinstallation : le réglage et les cases d'avant, une seule fois. Le
    profil est remis en place sans rien appliquer (inactif, cases décochées) : la fenêtre demande d'abord.
    Une autre carte : rien n'est repris."""
    garde, profil = dossier / PROFIL_DESINSTALLE, dossier / "profil.json"
    if profil.exists() or not garde.exists():
        return None
    try:
        p = json.loads(garde.read_text(encoding="utf-8"))
        trouve = ReglageRetrouve(bool(p.get("actif")), str(p["mode"]), Reglage(p["reglage"]),
                                 bool(p.get("au_demarrage")), bool(p.get("garder_maj_pilote")),
                                 p["empreinte"] == info.empreinte(), str(p["pilote"]))
        carte = p["empreinte"] == replace(info, pilote_version=trouve.pilote).empreinte()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        carte = False
    if not carte:
        garde.replace(dossier / "profil.ancien.json")
        return None
    p.update(actif=False, au_demarrage=False, garder_maj_pilote=False)
    ecrire_json(profil, p)
    garde.unlink()
    return trouve


def remettre(pilote: PiloteGPU, dossier: Path, t: ReglageRetrouve) -> tuple[bool, str]:
    """Réapplique le réglage retrouvé, par la garde, comme le ferait « Mes résultats »."""
    r = next((x for x in lire(dossier).values() if x.mode.value == t.mode), None)
    if r is not None and r.reglage.en_dict() == t.reglage.en_dict():
        return appliquer(pilote, dossier, r, forcer=True)
    return appliquer_personnalise(pilote, dossier, t.reglage.en_dict())


def au_demarrage(dossier: Path) -> bool:
    p = _profil(dossier)
    return bool(p and p.get("actif") and p.get("au_demarrage"))


def preference_demarrage(dossier: Path) -> bool:
    """La case « Garder mon réglage après un redémarrage du PC » est cochée (même si rien n'est appliqué en ce
    moment, par exemple pendant une recherche : le prochain réglage appliqué sera gardé)."""
    p = _profil(dossier)
    return bool(p and p.get("au_demarrage"))


def garder_maj_pilote(dossier: Path) -> bool:
    """La case « Même après une mise à jour du pilote » est cochée."""
    p = _profil(dossier)
    return bool(p and p.get("au_demarrage") and p.get("garder_maj_pilote"))


def noter_maj_pilote(dossier: Path, oui: bool) -> None:
    """Accord pour remettre le réglage au démarrage même si le pilote a été mis à jour (même carte)."""
    p = _profil(dossier)
    if p is not None:
        p["garder_maj_pilote"] = oui
        ecrire_json(dossier / "profil.json", p)


def noter_demarrage(dossier: Path, oui: bool) -> None:
    """Accord de l'utilisateur pour remettre le réglage appliqué à chaque démarrage de Windows (décocher retire
    aussi « Même après une mise à jour du pilote »)."""
    p = _profil(dossier)
    if p is not None:
        p["au_demarrage"] = oui
        if not oui:
            p["garder_maj_pilote"] = False
        ecrire_json(dossier / "profil.json", p)


def _origine(pilote: PiloteGPU, dossier: Path, info: InfoGPU) -> Reglage:
    """L'origine de la carte : celle du profil, sinon celle mesurée avant une recherche sur cette carte, sinon
    les valeurs par défaut déclarées par le pilote."""
    p = _profil(dossier)
    if p and p.get("origine") and p.get("empreinte") == info.empreinte():
        return Reglage(p["origine"])
    for r in lire(dossier).values():
        if r.carte_id == carte_id(info):
            return r.origine
    return Reglage({k: pl.defaut for k, pl in pilote.plages().items()})


def plages_personnalisees(pilote: PiloteGPU, dossier: Path) -> tuple[dict[str, Plage], dict[str, int]]:
    """(bornes permises par paramètre, valeurs proposées) pour la fenêtre « Réglage personnalisé ». Les valeurs
    proposées : les dernières saisies sur cette carte, sinon le réglage actuel de la carte."""
    from .securite.bornes import bornes_personnalisees

    info = pilote.identifier()
    origine = _origine(pilote, dossier, info)
    bornes = bornes_personnalisees(info.marque, pilote.plages(), origine)
    proposees = dict(pilote.lire_reglage())
    try:
        dernier = json.loads((dossier / DOSSIER / FICHIER_PERSONNALISE).read_text(encoding="utf-8"))
        if dernier.get("carte_id") == carte_id(info) and set(dernier.get("reglage", {})) == set(bornes.plages):
            proposees = {k: int(v) for k, v in dernier["reglage"].items()}
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    proposees = {k: min(max(v, bornes.plages[k].min), bornes.plages[k].max) if not (
        k == "plafond_gpu_mhz" and v == 0) else 0 for k, v in proposees.items() if k in bornes.plages}
    return bornes.plages, proposees


def appliquer_personnalise(pilote: PiloteGPU, dossier: Path, valeurs: dict[str, int]) -> tuple[bool, str]:
    """Applique un réglage saisi par l'utilisateur, NON testé par Gpu-auto-tweak, par la garde (règles de sécurité
    seules : `bornes_personnalisees`). L'écran demande une confirmation avant d'appeler cette fonction."""
    from .securite.garde import RefusReglage

    info = pilote.identifier()
    if not info.prise_en_charge:
        return False, tr("Cette carte ne peut pas être réglée : {raison}", raison=info.raison)
    raison = clore_interruption(pilote, dossier)
    if raison:
        return False, raison
    origine = _origine(pilote, dossier, info)
    try:
        reglage = Reglage({**origine.en_dict(), **{k: int(v) for k, v in valeurs.items()}})
    except (TypeError, ValueError):
        return False, tr("Valeurs non entières : rien n'a été modifié.")
    try:
        res = _garde(pilote, PERSONNALISE, origine).appliquer(reglage)
    except RefusReglage as ex:
        return False, tr(REFUSE, raison=ex)
    if not res.conforme:
        return False, tr(NON_APPLIQUE, raison=res.motif)
    ancien = _profil(dossier) or {}
    profil = {"empreinte": info.empreinte(), "carte": info.nom, "pilote": info.pilote_version,
              "mode": PERSONNALISE, "reglage": reglage.en_dict(), "origine": origine.en_dict(),
              "valide": True, "actif": True, "personnalise": True, "pilote_du_test": info.pilote_version,
              "force": False, "au_demarrage": bool(ancien.get("au_demarrage")),
              "garder_maj_pilote": bool(ancien.get("garder_maj_pilote"))}
    _noter_applique(dossier, profil)
    ecrire_json(dossier / DOSSIER / FICHIER_PERSONNALISE,
                {"carte_id": carte_id(info), "date": datetime.now().isoformat(timespec="minutes"),
                 "reglage": reglage.en_dict()})
    return True, tr("Réglage personnalisé appliqué et vérifié.")


def revenir_origine(pilote: PiloteGPU, dossier: Path, garder_demarrage: bool = False) -> tuple[bool, str]:
    """Remet les réglages d'origine (relus) et désactive le résultat appliqué. ``garder_demarrage`` : avant une
    recherche, la case « Garder mon réglage après un redémarrage » reste cochée (rien n'est remis tant que rien
    n'est appliqué) ; le bouton « Revenir aux réglages d'origine », lui, la décoche."""
    p = _profil(dossier)
    if p and p.get("origine"):
        origine, mode = Reglage(p["origine"]), str(p.get("mode") or Mode.OC_UV.value)
    else:
        connus = list(lire(dossier).values())
        if connus:
            origine, mode = connus[0].origine, connus[0].mode
        else:
            origine, mode = Reglage({k: pl.defaut for k, pl in pilote.plages().items()}), Mode.OC_UV
    ok = _garde(pilote, mode, origine).restaurer("Mes résultats : retour aux réglages d'origine")
    if p is not None and (p.get("actif") or p.get("au_demarrage") and not garder_demarrage):
        p["actif"] = False
        if not garder_demarrage:
            p["au_demarrage"] = p["garder_maj_pilote"] = False
        ecrire_json(dossier / "profil.json", p)
    if ok:
        return True, tr("Réglages d'origine remis et vérifiés.")
    return False, tr("Les réglages d'origine n'ont pas pu être vérifiés : redémarrez le PC.")


# ====================================================================== recherche en pause (bouton « Pause »)
PHASES_FINALES = ("validation", "mesure")  # réglages déjà pris avec leurs marges (fin de recherche)


@dataclass
class EtapeTrouvee:
    """Un réglage stable de la recherche en pause, avec ce qui a été mesuré pendant ses essais."""
    mesure: Reglage  # le réglage essayé
    reglage: Reglage  # ce qui serait appliqué : le réglage essayé, marges de fin de recherche prises
    essais: int  # nombre d'essais stables de ce réglage (chacun = plusieurs passages du test de score)
    perf_pct: float | None  # écart de score moyen avec l'origine, en %
    watts: float | None  # écart de consommation moyen avec l'origine
    degres: float | None  # écart de température maximale moyen avec l'origine
    score: float | None = None  # score moyen mesuré
    score_origine: float | None = None  # score à l'origine (référence)
    puissance_w: float | None = None  # consommation moyenne mesurée
    temp_max: float | None = None  # température maximale moyenne mesurée
    test_long: bool = False  # a tenu le test long de fin de recherche (validation ou mesure finale)

    def gains(self) -> str:
        return texte_gains(self.perf_pct, self.watts, self.degres)

    def precis(self) -> str:
        """Les chiffres exacts mesurés : « score 10 432 (origine 10 150, +2,8 %) · 236 W (+6 W) · 66 °C (+2 °C)
        · 2 essais »."""
        morceaux = []
        if self.score is not None:
            score, origine = _nombre(self.score), _nombre(self.score_origine)
            if not self.score_origine:
                morceaux.append(tr("score {score}", score=score))
            elif self.perf_pct is None:
                morceaux.append(tr("score {score} (origine {origine})", score=score, origine=origine))
            else:
                morceaux.append(tr("score {score} (origine {origine}, {ecart} %)", score=score, origine=origine,
                                   ecart=signe_precis(self.perf_pct)))
        if self.puissance_w is not None:
            ecart = f" ({signe_precis(self.watts, 0)}\u00a0W)" if self.watts is not None else ""
            morceaux.append(f"{self.puissance_w:.0f}\u00a0W{ecart}")
        if self.temp_max is not None:
            ecart = f" ({signe_precis(self.degres, 0)}\u00a0°C)" if self.degres is not None else ""
            morceaux.append(f"{self.temp_max:.0f}\u00a0°C{ecart}")
        morceaux.append(trn("{n} essai", "{n} essais", self.essais))
        return joindre(morceaux, " · ")


def _nombre(x: float | None) -> str:
    """Un score lisible : espaces entre les milliers, une décimale sous 100."""
    return "?" if x is None else nombre(x, 0 if abs(x) >= 100 else 1)


def signe_precis(x: float | None, decimales: int = 1) -> str:
    if x is None:
        return "?"
    signe = "±" if round(abs(x), decimales) == 0 else "+" if x >= 0 else "−"
    return signe + nombre(abs(x), decimales)


@dataclass
class RechercheEnPause:
    """Une recherche arrêtée par le bouton « Pause » : son avancée est dans le journal (``essais.jsonl``)."""
    mode: Mode
    duree: Duree
    empreinte: str
    essais: int  # essais déjà jugés
    etapes: list[EtapeTrouvee] = field(default_factory=list)  # réglages stables retenus, dans l'ordre
    interrompue: bool = False  # arrêt brutal (plantage, PC éteint), pas le bouton « Pause »

    @property
    def trouve(self) -> EtapeTrouvee | None:
        """Le DERNIER réglage stable retenu : celui qu'« Appliquer ce qui est déjà trouvé » applique."""
        return self.etapes[-1] if self.etapes else None

    @property
    def meilleur(self) -> Reglage | None:
        return self.trouve.reglage if self.trouve else None


def recherche_en_pause(dossier: Path) -> RechercheEnPause | None:
    """La recherche en pause ou coupée net (plantage), avec les réglages stables déjà trouvés, pour « Mes
    résultats ». Une revalidation n'est pas concernée (elle se relance par « Appliquer »)."""
    j = lire_journal(dossier / "essais.jsonl")
    etat_ = j.etat_derniere_session()
    if etat_ not in ("pause", "interrompue"):
        return None
    if etat_ == "interrompue" and j.origine_en_cours() is None:
        return None  # coupée avant d'avoir commencé : rien à reprendre
    a = avancee_recherche(dossier, j)
    if a is not None:
        a.interrompue = etat_ == "interrompue"
    return a


def avancee_recherche(dossier: Path, j: Any = None) -> RechercheEnPause | None:
    """L'avancée de la dernière recherche du journal, quel que soit son état (en cours, en pause, finie) : les
    réglages stables retenus et leurs mesures, pour l'écran de recherche (en direct et à la fin)."""
    from .journal import INFO, ORIGINE, RECUPERATION, REFERENCE, VERDICT
    from .modeles import Marque

    j = j if j is not None else lire_journal(dossier / "essais.jsonl")
    chaine = j.chaine_de_reprise()
    if not chaine:
        return None
    debut = chaine[-1][0]
    if debut.get("revalidation") or debut.get("type") != "debut_session":
        return None
    try:
        mode, duree, marque = Mode(debut["mode"]), Duree(debut["duree"]), Marque(debut["marque"])
    except (KeyError, ValueError):
        return None
    ref: dict[str, Any] | None = None
    origine: Reglage | None = None
    facteur: float | None = None
    verdicts: list[dict[str, Any]] = []
    for session in chaine:  # les sessions reprises par la même recherche (même carte, mode et durée)
        d = session[0]
        if (d.get("empreinte"), d.get("mode"), d.get("duree")) != (debut.get("empreinte"), debut["mode"],
                                                                    debut["duree"]):
            continue
        for e in session[1:]:
            t = e.get("type")
            if t == REFERENCE and ref is None:
                ref = e.get("reference")
            elif t == ORIGINE and origine is None:
                origine = Reglage(e["reglage"])
            elif t in (VERDICT, RECUPERATION):
                verdicts.append(e)
            elif t == INFO and e.get("cle") == "facteur_vram":
                facteur = e.get("valeur")
    etapes = (etapes_trouvees(mode, marque, ref, origine, verdicts, facteur)
              if ref is not None and origine is not None else [])
    juges = {e.get("essai") for e in verdicts if e.get("type") == VERDICT}
    return RechercheEnPause(mode, duree, str(debut.get("empreinte", "")), len(juges), etapes)


def etapes_trouvees(mode: Mode, marque: Any, ref: dict[str, Any], origine: Reglage, verdicts: list[dict[str, Any]],
                    facteur_vram: float | None = None) -> list[EtapeTrouvee]:
    """Les réglages stables de la recherche, dans l'ordre où ils ont été trouvés. La recherche monte pas à pas :
    le dernier est donc le plus poussé qui a tenu. Sont écartés :

    - tout réglage jugé instable au moins une fois (même s'il a tenu une autre fois), et la mesure de l'unité
      VRAM ;
    - ceux qui manquent le but du mode : mode 2, consommation au-delà de l'origine + 3 % ou performances en
      baisse ; mode 3, perte de performances au-delà de la perte tolérée.

    Chaque réglage reçoit les marges de fin de recherche (SPEC.md §8.3), sauf s'il vient déjà de la validation
    (marges déjà prises). Il n'a PAS passé la validation longue : l'écran le dit avant de l'appliquer."""
    from . import config
    from .modeles import Verdict
    from .moteur import PHASE_CALIBRATION

    score_ref = ref.get("score") or 0.0
    t = ref.get("t") or 0.0
    p_ref = ref.get("puissance_w")
    temp_ref = ref.get("temp_max_gpu")
    instables = {Reglage(e["reglage"]).cle() for e in verdicts
                 if e.get("reglage") and (e.get("type") == "recuperation"
                                         or e.get("verdict") == Verdict.INSTABLE.value)}
    cap = p_ref * (1 + config.TOLERANCE_PUISSANCE_MODE2) if p_ref else None
    seuil_uv = score_ref * (1 - Options().perte_max)

    def retenu(e: dict[str, Any]) -> bool:
        if (e.get("type") != "verdict" or e.get("verdict") != Verdict.STABLE.value
                or e.get("phase") == PHASE_CALIBRATION or e.get("score") is None or not e.get("reglage")):
            return False
        r = Reglage(e["reglage"])
        if r == origine or r.cle() in instables:
            return False
        if mode == Mode.OC_UV:
            return e["score"] >= score_ref * (1 - t) and (
                cap is None or (e.get("puissance_w") is not None and e["puissance_w"] <= cap))
        if mode == Mode.UV:
            return e["score"] >= seuil_uv
        return True

    par_reglage: dict[str, list[dict[str, Any]]] = {}
    ordre: list[str] = []
    for e in verdicts:
        if not retenu(e):
            continue
        cle = Reglage(e["reglage"]).cle()
        if cle in ordre:
            ordre.remove(cle)  # remesuré plus tard : il prend la place de son dernier essai
        ordre.append(cle)
        par_reglage.setdefault(cle, []).append(e)

    def moyenne(valeurs: list[float | None]) -> float | None:
        v = [x for x in valeurs if x is not None]
        return sum(v) / len(v) if v else None

    etapes: list[EtapeTrouvee] = []
    for cle in ordre:
        es = par_reglage[cle]
        mesure = Reglage(es[-1]["reglage"])
        deja_marge = any(e.get("phase") in PHASES_FINALES for e in es)
        reglage = mesure if deja_marge else _avec_marges(marque, mesure, origine, facteur_vram)
        if reglage == origine:
            continue
        score = moyenne([e.get("score") for e in es])
        watts = moyenne([e.get("puissance_w") for e in es])
        temp = moyenne([e.get("temp_max") for e in es])
        etapes.append(EtapeTrouvee(
            mesure, reglage, len(es),
            perf_pct=(score / score_ref - 1) * 100 if score is not None and score_ref else None,
            watts=watts - p_ref if watts is not None and p_ref is not None else None,
            degres=temp - temp_ref if temp is not None and temp_ref is not None else None,
            score=score, score_origine=score_ref or None, puissance_w=watts, temp_max=temp, test_long=deja_marge))
    return etapes


def meilleur_trouve(mode: Mode, marque: Any, ref: dict[str, Any], origine: Reglage, verdicts: list[dict[str, Any]],
                    facteur_vram: float | None = None) -> Reglage | None:
    """Le réglage qu'« Appliquer ce qui est déjà trouvé » applique : le dernier stable retenu, marges prises."""
    etapes = etapes_trouvees(mode, marque, ref, origine, verdicts, facteur_vram)
    return etapes[-1].reglage if etapes else None


def _avec_marges(marque: Any, r: Reglage, origine: Reglage, facteur_vram: float | None) -> Reglage:
    """Les marges de la fin de recherche (mêmes valeurs que les stratégies, `config.MARGES`), vers l'origine."""
    from . import config
    from .modeles import Marque

    mg = config.MARGES[Marque(marque)]
    v = r.en_dict()
    if Marque(marque) == Marque.NVIDIA:
        if "decalage_gpu_mhz" in v:
            v["decalage_gpu_mhz"] = max(0, v["decalage_gpu_mhz"] - mg["gpu_mhz"])
        if v.get("decalage_vram_mhz"):
            v["decalage_vram_mhz"] = max(0, v["decalage_vram_mhz"]
                                         - math.ceil(mg["vram_mhz_mesures"] / (facteur_vram or 1.0)))
    else:
        o = origine.en_dict()
        if v.get("freq_max_gpu", 0) > o.get("freq_max_gpu", 0):
            v["freq_max_gpu"] = max(o["freq_max_gpu"], v["freq_max_gpu"] - mg["gpu_mhz"])
        if "tension_gpu" in v and v["tension_gpu"] < o.get("tension_gpu", v["tension_gpu"]):
            v["tension_gpu"] = min(o["tension_gpu"], v["tension_gpu"] + mg["tension_mv"])
        if v.get("freq_max_vram", 0) > o.get("freq_max_vram", 0):
            v["freq_max_vram"] = max(o["freq_max_vram"], v["freq_max_vram"] - mg["vram_mhz"])
    return Reglage(v)
