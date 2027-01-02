"""Résultats par mode, pour l'interface débutants (SPEC.md §15 bis).

À la fin d'une recherche validée, le moteur range le résultat du mode dans ``resultats/<mode>.json`` (et son
rapport dans ``resultats/<mode>.html``) : un résultat par mode, gardé quand on cherche un autre mode.
Ce module ne dépend pas de Qt : l'écran « Mes résultats » l'appelle, les tests aussi.

Toute écriture de réglage passe par la garde (``gpu_tuner/securite/garde.py``), comme la tâche de démarrage.
"""

from __future__ import annotations

import contextlib
import math
import statistics
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from . import pate_thermique
from .config import PHASE_VRAM_COURTE, Options
from .fichiers import ecrire_json, lire_json
from .journal import (
    FIN_SESSION,
    FINS_DE_SESSION,
    PAUSE,
    RECUPERATION,
    RESTAURATION,
    RESULTAT,
    VERDICT,
    ContenuJournal,
    Journal,
    lire_journal,
)
from .langue import a_traduire, date, joindre, liste, nombre, phrases, suite, tr, trn
from .materiel.base import PiloteGPU
from .modeles import Duree, InfoGPU, Mode, Plage, Reglage, Verdict
from .securite.bornes import PERSONNALISE
from .securite.garde import FICHIER_PUISSANCE
from .securite.origine import noter_origine, origine_relue, origine_sure

DOSSIER = "resultats"
PROFIL_DESINSTALLE = "profil.desactive.json"  # écrit par la désinstallation (interface/cli.py)
FICHIER_PERSONNALISE = "personnalise.json"  # dernières valeurs saisies (proposées à la prochaine ouverture)
A_JOUR, PILOTE_CHANGE, AUTRE_CARTE = "a_jour", "pilote_change", "autre_carte"

# SPEC.md §8.4 : durée totale typique, avant toute mesure sur le PC de l'utilisateur.
DUREES_TYPIQUES = {Duree.RAPIDE: a_traduire("environ 1 h 30 à 3 h 30"),
                   Duree.NORMALE: a_traduire("environ 3 à 5 h"), Duree.APPROFONDIE: a_traduire("environ 7 à 12 h")}
DUREE_ACCUEIL = Options().duree  # la durée par défaut, sans la case « Recherche rapide »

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
        "La fréquence d'origine est gardée et la tension est baissée au plus juste pour votre carte : mêmes performances, "
        "un peu moins de chaleur et de consommation. Dans un jeu très lourd, qui pousse déjà la carte à sa limite de "
        "puissance, la consommation reste la même et la carte va un peu plus vite."),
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
    Mode.UV: (a_traduire("Les mêmes, à la précision des mesures près"),
              a_traduire("Un peu plus fraîche, quelques degrés"), a_traduire("Parfois un peu plus silencieuse"),
              a_traduire("Un peu moins")),
}


TEXTE_FIN_PAUSE = a_traduire("Recherche en pause : votre avancée est sauvegardée et les réglages d'origine sont "
                             "remis.\n\nDans « Mes résultats » : « Appliquer ce qui est déjà trouvé », ou « Reprendre "
                             "la recherche » pour repartir de là où elle s'est arrêtée et aller plus loin.")


def texte_fin(dossier: Path, res: Any, revalidation: bool = False) -> str:
    """Fin d'une recherche en clair : dans la fenêtre, ou à la prochaine ouverture si le PC s'éteint."""
    if res.statut == "pause":  # l'origine a été remise : sinon le moteur dit « restauration_echouee »
        texte = (tr("Revalidation en pause : relancez-la depuis « Mes résultats », bouton « Appliquer ».")
                 if revalidation else tr(TEXTE_FIN_PAUSE))
        return texte if res.demande else f"{res.motif}\n\n{texte}"  # arrêtée toute seule : dire pourquoi d'abord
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
    garde = None if res.statut == "valide" or revalidation else recherche_sans_validation(dossier)
    if garde is not None:
        debut = tr("La recherche est finie, mais aucun réglage n'a pu être validé.") if res.statut == "aucun" else tr(
            "Recherche arrêtée.")
        texte = suite(debut, res.motif) + "\n\n" + tr(
            "Les réglages stables déjà trouvés sont gardés : « Mes résultats », puis « Appliquer ce qui est déjà trouvé ».")
    ref = getattr(res, "reference", None)
    if ref is not None and ref.point_chaud is not None and ref.ecart_point_chaud is not None and (
            pate := pate_thermique.remarque(ref.point_chaud, ref.ecart_point_chaud)):
        texte += "\n\n" + pate
    if not res.origine_remise:
        texte += "\n\n" + tr("Les réglages d'origine n'ont PAS pu être vérifiés : redémarrez le PC.")
    return texte


def carte_id(info: InfoGPU) -> str:
    return info.carte()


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
        """Lève KeyError, TypeError ou ValueError si le fichier est abîmé."""
        textes = [d[k] for k in ("date", "carte", "pilote", "empreinte", "carte_id")]
        mesures = list(d.get("mesures") or [])
        chiffres = [d.get("duree_s"), *(m.get(k) for m in mesures for k in ("avant", "apres", "ecart_pct"))]
        if not all(isinstance(t, str) for t in (*textes, *(m["mesure"] for m in mesures))) or not all(
                x is None or type(x) in (int, float) and abs(x) < 1e12 for x in chiffres):
            raise ValueError("résultat illisible")
        return ResultatMode(Mode(d["mode"]), *textes, Reglage.lu(d["origine"]), Reglage.lu(d["reglage"]),
                            Duree(d["duree"]), d.get("duree_s"), mesures)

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


def enregistrer(dossier: Path, res: Any, duree: Duree, complete: bool = True) -> Path:
    """Appelé par le moteur à la fin d'une recherche validée (origine remise et relue). ``complete`` : False si une partie
    était décochée (cœur, mémoire) : plus courte, elle ne dit pas combien dure une recherche entière."""
    from .rapport.rapport import construire, en_html

    assert res.info is not None and res.final is not None and res.mode is not None
    d = construire(res)
    r = ResultatMode(Mode(res.mode), datetime.now().isoformat(timespec="minutes"), res.info.nom,
                     res.info.pilote_version, res.info.empreinte(), carte_id(res.info),
                     res.origine or Reglage(), res.final, duree, res.duree_s if complete else None, d["mesures"])
    chemin = _chemin(dossier, r.mode)
    ecrire_json(chemin, r.en_dict())
    with contextlib.suppress(OSError):  # le rapport n'est qu'un plus : le résultat, lui, est enregistré
        chemin.with_suffix(".html").write_text(en_html(d), encoding="utf-8")
    return chemin


def lire(dossier: Path) -> dict[Mode, ResultatMode]:
    out = {}
    for m in Mode:
        d = lire_json(_chemin(dossier, m))
        if d is None:
            continue
        try:
            r = ResultatMode.depuis_dict(d)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue  # fichier abîmé : le résultat est simplement absent
        if r.mode == m:
            out[m] = r
    return out


def rapport(dossier: Path, mode: Mode) -> Path | None:
    h = _chemin(dossier, mode).with_suffix(".html")
    return h if h.exists() else None


def meme_carte(empreinte: str, info: InfoGPU) -> bool:
    from .securite.demarrage import sans_pilote

    return sans_pilote(empreinte) == info.carte()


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
    """Le profil enregistré (réglage appliqué, cases cochées). None : absent, ou abîmé (comme s'il était absent)."""
    p = lire_json(dossier / "profil.json")
    if p is None:
        return None
    try:
        Reglage.lu(p["reglage"])
        if p.get("origine") is not None:
            Reglage.lu(p["origine"])
        if p["mode"] != PERSONNALISE:
            Mode(p["mode"])
        if not isinstance(p["empreinte"], str):
            return None
    except (KeyError, TypeError, ValueError):
        return None
    return p


profil = _profil


def actif(dossier: Path) -> Mode | None:
    """Le mode dont le résultat a été appliqué par « Mes résultats » (un seul à la fois ; None aussi quand
    c'est un réglage personnalisé : voir `personnalise_actif`)."""
    p = _profil(dossier)
    if not (p and p.get("actif")) or p["mode"] == PERSONNALISE:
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
    l'efface sans prévenir. Pas comparés : le plafond de fréquence, que NVML ne sait pas relire, et la limite de
    puissance quand le réglage la laisse à l'origine (sur certains portables, elle bouge toute seule)."""
    p = _profil(dossier)
    if not (p and p.get("actif")):
        return True
    relu = pilote.lire_reglage()
    ignores = set() if pilote.capacites().plafond_relisible else {"plafond_gpu_mhz"}
    if p["reglage"].get("limite_puissance_w") == (p.get("origine") or {}).get("limite_puissance_w"):
        ignores.add("limite_puissance_w")
    if (dossier / FICHIER_PUISSANCE).exists():  # baissée un moment par les tests des ventilateurs
        ignores |= {"limite_puissance_w", "limite_puissance_pct"}
    return all(relu[k] == v for k, v in p["reglage"].items() if k in relu and k not in ignores)


def _poser(garde: Any, reglage: Reglage, dossier: Path, profil: dict[str, Any], info: InfoGPU) -> str:
    """Applique le réglage par la garde, puis note le profil avec l'heure (un arrêt anormal d'AVANT ne compte pas contre
    lui au démarrage). L'origine est notée avant toute écriture : la désinstallation et la commande « restaurer » la
    remettent. Profil impossible à noter (disque plein) : l'origine est remise, un réglage n'est jamais laissé sur la
    carte sans que le logiciel le sache. Renvoie « » ou ce qu'il faut dire."""
    noter_origine(dossier, garde.origine, info)
    raison = _ecrire(garde, reglage)
    if raison:
        return raison
    try:
        ecrire_json(dossier / "profil.json", {**profil, "applique_le": time.time()})
    except OSError as e:
        garde.restaurer("profil impossible à noter")
        return tr(NON_APPLIQUE if garde.derniere_restauration_ok else NON_REMIS, raison=e)
    return ""


def essai_reste(dossier: Path) -> bool:
    """Recherche coupée net, ou finie sans avoir pu remettre l'origine : un réglage d'essai est peut-être encore sur la
    carte. Faux si l'origine a été remise depuis (surveillant, ouverture d'avant)."""
    j = lire_journal(dossier / "essais.jsonl")
    derniere = j.entrees[-1] if j.entrees else {}
    return (j.recherche_en_cours() and not j.pause_propre()
            and not (derniere.get("type") == RESTAURATION and derniere.get("confirme")))


def remettre_interrompue(pilote: PiloteGPU, dossier: Path) -> tuple[bool, str]:
    """À l'ouverture de la fenêtre : l'origine, sans rien changer à la recherche coupée net. Une carte AMD garde ses
    réglages au redémarrage du PC : elle gardait celui qui l'avait fait planter si la reprise n'avait pas lieu."""
    j = lire_journal(dossier / "essais.jsonl")
    chaine = j.chaine_de_reprise()
    if not chaine or not meme_carte(str(chaine[-1][0].get("empreinte", "")), pilote.identifier()):
        return True, ""  # carte remplacée : aucun essai n'a été fait sur celle-ci
    origine = _origine_interrompue(pilote, dossier, j)
    ok = _garde(pilote, Mode.OC_UV, origine, Journal(dossier / "essais.jsonl")).restaurer(
        "recherche interrompue : ouverture de la fenêtre")
    return ok, "" if ok else tr("Les réglages d'origine n'ont pas pu être vérifiés : redémarrez le PC.")


def _origine_interrompue(pilote: PiloteGPU, dossier: Path, j: ContenuJournal) -> Reglage:
    """Celle de la recherche coupée net si c'est la même carte, sinon celle de la carte."""
    info, e, chaine = pilote.identifier(), j.origine_en_cours(), j.chaine_de_reprise()
    a_cette_carte = e is not None and bool(chaine) and chaine[-1][0].get("empreinte") == info.empreinte()
    lue = origine_relue(e["reglage"], pilote.plages()) if e is not None and a_cette_carte else None
    return lue or _origine(pilote, dossier, info)


def clore_interruption(pilote: PiloteGPU, dossier: Path) -> str:
    """Une recherche coupée net (PC planté, logiciel fermé de force) empêchait d'appliquer quoi que ce soit avant
    d'avoir tout repris. Elle devient une recherche en pause, comme si la reprise commençait : origine remise et
    relue par la garde, essai coupé marqué instable. Renvoie « » si tout va bien, sinon la raison."""
    from .moteur import MOTIF_COUPE

    j = lire_journal(dossier / "essais.jsonl")
    chaine = j.chaine_de_reprise()
    if not j.recherche_en_cours() or j.pause_propre() or not chaine:
        return ""
    origine = _origine_interrompue(pilote, dossier, j)
    journal = Journal(dossier / "essais.jsonl")
    if not _garde(pilote, Mode.OC_UV, origine, journal).restaurer("recherche interrompue : mise en pause"):
        return tr("Les réglages d'origine n'ont pas pu être vérifiés : redémarrez le PC.")
    for essai in ContenuJournal.essais_ouverts(chaine):
        journal.ecrire(RECUPERATION, essai=essai["essai"], reglage=essai["reglage"],
                       verdict=Verdict.INSTABLE.value, phase=essai.get("phase", ""), motif=tr(MOTIF_COUPE))
    reprenable = j.etat_derniere_session() in ("interrompue", "pause") and j.origine_en_cours() is not None
    journal.ecrire(PAUSE if reprenable else FIN_SESSION, origine_remise=True,
                   motif="recherche interrompue : réglages d'origine remis, avancée gardée", raison_visible=False)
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
NON_REMIS = a_traduire("Le réglage n'a pas pu être appliqué ({raison}), et les réglages d'origine n'ont pas pu être "
                       "vérifiés : redémarrez le PC.")


def _ecrire(garde: Any, reglage: Reglage) -> str:
    """Applique par la garde. Renvoie « » si le réglage est en place, sinon ce qu'il faut dire à l'utilisateur."""
    from .securite.garde import RefusReglage

    try:
        res = garde.appliquer(reglage)
    except RefusReglage as e:
        return tr(REFUSE, raison=e)
    if res.conforme:
        return ""
    return tr(NON_APPLIQUE if garde.derniere_restauration_ok else NON_REMIS, raison=res.motif)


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
    origine = origine_sure(pilote.plages(), r.origine.en_dict())
    ancien = _profil(dossier) or {}
    profil = {"empreinte": info.empreinte(), "carte": info.nom, "pilote": info.pilote_version,
              "mode": r.mode.value, "reglage": r.reglage.en_dict(), "origine": origine.en_dict(),
              "valide": True, "actif": True, "pilote_du_test": r.pilote, "force": e == PILOTE_CHANGE,
              "au_demarrage": bool(ancien.get("au_demarrage")),
              "garder_maj_pilote": bool(ancien.get("garder_maj_pilote"))}
    raison = _poser(_garde(pilote, r.mode, origine), r.reglage, dossier, profil, info)
    return (False, raison) if raison else (True, tr("Réglage appliqué et vérifié."))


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
    p = lire_json(garde) or {}
    try:
        trouve = ReglageRetrouve(bool(p.get("actif")), str(p["mode"]), Reglage.lu(p["reglage"]),
                                 bool(p.get("au_demarrage")), bool(p.get("garder_maj_pilote")),
                                 p["empreinte"] == info.empreinte(), str(p["pilote"]))
        carte = p["empreinte"] == replace(info, pilote_version=trouve.pilote).empreinte()
    except (ValueError, KeyError):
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
    les valeurs par défaut déclarées par le pilote. Jamais celle d'une carte remplacée depuis."""
    p = _profil(dossier)
    return origine_sure(pilote.plages(), p.get("origine") if p and meme_carte(p["empreinte"], info) else None,
                        *(r.origine.en_dict() for r in lire(dossier).values() if r.carte_id == carte_id(info)))


def plages_personnalisees(pilote: PiloteGPU, dossier: Path) -> tuple[dict[str, Plage], dict[str, int]]:
    """(bornes permises par paramètre, valeurs proposées) pour la fenêtre « Réglage personnalisé ». Les valeurs
    proposées : les dernières saisies sur cette carte, sinon le réglage actuel de la carte."""
    from .securite.bornes import bornes_personnalisees

    info = pilote.identifier()
    origine = _origine(pilote, dossier, info)
    bornes = bornes_personnalisees(info.marque, pilote.plages(), origine)
    proposees = dict(pilote.lire_reglage())
    dernier = lire_json(dossier / DOSSIER / FICHIER_PERSONNALISE) or {}
    try:
        lu = Reglage.lu(dernier.get("reglage"))
        if dernier.get("carte_id") == carte_id(info) and set(lu) == set(bornes.plages):
            proposees = lu.en_dict()
    except ValueError:
        pass  # jamais saisi, ou fichier abîmé
    proposees = {k: min(max(v, bornes.plages[k].min), bornes.plages[k].max) if not (
        k == "plafond_gpu_mhz" and v == 0) else 0 for k, v in proposees.items() if k in bornes.plages}
    return bornes.plages, proposees


def appliquer_personnalise(pilote: PiloteGPU, dossier: Path, valeurs: dict[str, int]) -> tuple[bool, str]:
    """Applique un réglage saisi par l'utilisateur, NON testé par Gpu-auto-tweak, par la garde (règles de sécurité
    seules : `bornes_personnalisees`). L'écran demande une confirmation avant d'appeler cette fonction."""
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
    ancien = _profil(dossier) or {}
    profil = {"empreinte": info.empreinte(), "carte": info.nom, "pilote": info.pilote_version,
              "mode": PERSONNALISE, "reglage": reglage.en_dict(), "origine": origine.en_dict(),
              "valide": True, "actif": True, "personnalise": True, "pilote_du_test": info.pilote_version,
              "force": False, "au_demarrage": bool(ancien.get("au_demarrage")),
              "garder_maj_pilote": bool(ancien.get("garder_maj_pilote"))}
    raison = _poser(_garde(pilote, PERSONNALISE, origine), reglage, dossier, profil, info)
    if raison:
        return False, raison
    with contextlib.suppress(OSError):  # les dernières valeurs saisies ne servent qu'à préremplir la fenêtre
        ecrire_json(dossier / DOSSIER / FICHIER_PERSONNALISE,
                    {"carte_id": carte_id(info), "date": datetime.now().isoformat(timespec="minutes"),
                     "reglage": reglage.en_dict()})
    return True, tr("Réglage personnalisé appliqué et vérifié.")


def revenir_origine(pilote: PiloteGPU, dossier: Path, garder_demarrage: bool = False) -> tuple[bool, str]:
    """Remet les réglages d'origine (relus) et désactive le résultat appliqué. ``garder_demarrage`` : avant une
    recherche, la case « Garder mon réglage après un redémarrage » reste cochée (rien n'est remis tant que rien
    n'est appliqué) ; le bouton « Revenir aux réglages d'origine », lui, la décoche. Origine non vérifiée : le réglage
    reste noté comme appliqué, il l'est peut-être encore."""
    p = _profil(dossier)
    origine = _origine(pilote, dossier, pilote.identifier())
    ok = _garde(pilote, p["mode"] if p else Mode.OC_UV, origine).restaurer("Mes résultats : retour aux réglages d'origine")
    if p is not None and (p.get("actif") or p.get("au_demarrage") and not garder_demarrage):
        p["actif"] = bool(p.get("actif")) and not ok
        if not garder_demarrage:
            p["au_demarrage"] = p["garder_maj_pilote"] = False
        with contextlib.suppress(OSError):  # disque plein : la carte, elle, est revenue à l'origine
            ecrire_json(dossier / "profil.json", p)
    if ok:
        return True, tr("Réglages d'origine remis et vérifiés.")
    return False, tr("Les réglages d'origine n'ont pas pu être vérifiés : redémarrez le PC.")


# ====================================================================== recherche en pause (bouton « Pause »)
PHASES_FINALES = ("mesure", "validation")  # réglages déjà pris avec leurs marges (fin de recherche)
MEMOIRE = ("decalage_vram_mhz", "freq_max_vram")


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
    test_long: bool = False  # a tenu le test long de fin de recherche (la validation)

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
    reprenable: bool = True  # faux : finie sans réglage validé, ou pilote changé ; il reste ce qui a été trouvé
    raison: str = ""  # pourquoi elle s'est arrêtée toute seule
    pilote: str = ""
    refroidir: bool = False  # case « Refroidir la carte avant chaque test », comme à sa dernière exécution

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
    a = avancee_recherche(dossier, j, coupee=True)
    if a is not None:
        a.interrompue = etat_ == "interrompue"
        a.raison = "" if a.interrompue else _raison(j)
    return a


def _raison(j: ContenuJournal) -> str:
    """Pourquoi la dernière recherche s'est arrêtée ; « » si c'est l'utilisateur qui l'a demandé."""
    fin = next((e for e in reversed(j.derniere_session()) if e.get("type") in (PAUSE, *FINS_DE_SESSION)), {})
    if fin.get("raison_visible") is False:
        return ""
    if fin.get("type") == FIN_SESSION:  # l'explication pour l'utilisateur est dans le résultat
        fin = next((e for e in reversed(j.derniere_session()) if e.get("type") == RESULTAT), {})
    return fin.get("motif", "")


def recherche_sans_validation(dossier: Path) -> RechercheEnPause | None:
    """La dernière recherche s'est terminée sans réglage validé (test long raté, arrêt, pilote changé…) mais des
    réglages ont tenu ses essais : ils restent proposés, sinon des heures d'essais seraient perdues. None : rien à
    garder."""
    j = lire_journal(dossier / "essais.jsonl")
    if j.etat_derniere_session() != "terminee" or any(
            e.get("type") == RESULTAT and e.get("statut") == "valide" for e in j.derniere_session()):
        return None
    a = avancee_recherche(dossier, j, coupee=True)
    if a is None or a.trouve is None:
        return None
    a.reprenable, a.raison = False, _avec_echec(_raison(j), j)
    return a


def _avec_echec(raison: str, j: ContenuJournal) -> str:
    """Les recherches faites jusqu'à la v0.1.1-demo4 ne disaient pas ce qui avait fait échouer le test long."""
    from .moteur import dernier_echec

    verdicts = [e for e in j.derniere_session() if e.get("type") == VERDICT]
    if not raison or not verdicts:
        return raison
    e = verdicts[-1]
    motifs = [str(m) for m in e.get("motifs") or []]
    if e.get("phase") not in PHASES_FINALES or e.get("verdict") == Verdict.STABLE.value or phrases(motifs[:2]) in raison:
        return raison
    return suite(raison, dernier_echec(motifs))


def recherche_a_montrer(dossier: Path, info: InfoGPU) -> RechercheEnPause | None:
    """Pour « Mes résultats » : la recherche en pause ou coupée, sinon celle qui s'est finie sans réglage validé. Un
    pilote mis à jour depuis empêche de reprendre, pas d'appliquer ce qui a été trouvé sur cette carte."""
    from .moteur import PILOTE_A_CHANGE

    p = recherche_en_pause(dossier) or recherche_sans_validation(dossier)
    if p is None or p.empreinte == info.empreinte():
        return p
    if p.trouve is None or not meme_carte(p.empreinte, info):
        return None
    if p.reprenable:
        p.reprenable, p.interrompue = False, False
        p.raison = tr(PILOTE_A_CHANGE, avant=p.pilote or "?", apres=info.pilote_version)
    return p


def avancee_recherche(dossier: Path, j: Any = None, coupee: bool = False) -> RechercheEnPause | None:
    """L'avancée de la dernière recherche du journal, quel que soit son état (en cours, en pause, finie) : les
    réglages stables retenus et leurs mesures, pour l'écran de recherche (en direct et à la fin). `coupee` : la
    recherche ne tourne plus, un essai resté ouvert (PC planté, carte muette…) compte donc comme instable."""
    from .journal import INFO, ORIGINE, references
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
    # Les sessions reprises par la même recherche (même carte, mode et durée).
    siennes = [s for s in chaine if (s[0].get("empreinte"), s[0].get("mode"), s[0].get("duree")) == (
        debut.get("empreinte"), debut["mode"], debut["duree"])]
    refs = references(siennes)
    for session, (_, sienne) in zip(siennes, refs, strict=True):
        ref = ref or sienne
        for e in session[1:]:
            t = e.get("type")
            if t == ORIGINE and origine is None:
                origine = Reglage(e["reglage"])
            elif t in (VERDICT, RECUPERATION):
                if sienne is not ref and sienne and not e.get("origine_mesuree"):  # case « Refroidir » changée depuis
                    e = {**e, "origine_mesuree": {k: sienne.get(k) for k in ("score", "puissance_w")}}
                verdicts.append(e)
            elif t == INFO and e.get("cle") == "facteur_vram":
                facteur = e.get("valeur")
    if coupee:
        verdicts += [{**e, "type": RECUPERATION} for e in j.essais_ouverts(chaine)]
    etapes = (etapes_trouvees(mode, marque, ref, origine, verdicts, facteur, debut.get("coeur", True))
              if ref is not None and origine is not None else [])
    juges = {e.get("essai") for e in verdicts if e.get("type") == VERDICT}
    return RechercheEnPause(mode, duree, str(debut.get("empreinte", "")), len(juges), etapes,
                            pilote=str(debut.get("pilote", "")), refroidir=refs[-1][0])


def etapes_trouvees(mode: Mode, marque: Any, ref: dict[str, Any], origine: Reglage, verdicts: list[dict[str, Any]],
                    facteur_vram: float | None = None, coeur: bool = True) -> list[EtapeTrouvee]:
    """Les réglages stables de la recherche, dans l'ordre où ils ont été trouvés. La recherche monte pas à pas :
    le dernier est donc le plus poussé qui a tenu. Sont écartés :

    - tout réglage jugé instable au moins une fois (même s'il a tenu une autre fois) ou aussi poussé qu'un réglage vu
      instable (`_aussi_pousse`), et la mesure de l'unité VRAM ;
    - ceux qui manquent le but du mode, sur la moyenne de toutes leurs mesures : mode 2, consommation au-delà de
      l'origine + 3 % ou performances sous l'origine (un réglage plus lent était proposé, RTX 5070, 01/01/2027) ; mode 3,
      perte au-delà de la variation normale. Le réglage appliqué, marges prises, doit l'atteindre aussi s'il a été mesuré ;
    - un simple plafond de fréquence (modes 2 et 3, NVIDIA) : sans décalage, la tension ne baisse pas ;
    - la mémoire essayée seule, cœur à l'origine, dès que le cœur a donné quelque chose (la mesure finale essaie les
      deux ensemble).

    Chaque réglage reçoit les marges de fin de recherche (SPEC.md §8.3), sauf s'il vient déjà de la validation
    (marges déjà prises). Il n'a PAS passé la validation longue : l'écran le dit avant de l'appliquer."""
    from . import config
    from .modeles import Verdict
    from .moteur import PHASE_CALIBRATION

    score_ref = ref.get("score") or 0.0
    t = ref.get("t") or 0.0
    p_ref = ref.get("puissance_w")
    temp_ref = ref.get("temp_max_gpu")
    instables = [e for e in verdicts if e.get("reglage") and (e.get("type") == "recuperation"
                                                              or e.get("verdict") == Verdict.INSTABLE.value)]
    valides = {Reglage(e["reglage"]).cle() for e in verdicts
               if e.get("phase") == "validation" and e.get("verdict") == Verdict.STABLE.value and e.get("reglage")}

    def origine_de(e: dict[str, Any]) -> float:
        """Score d'origine auquel comparer cet essai : celui mesuré dans les mêmes conditions (mesure finale), s'il existe."""
        return (e.get("origine_mesuree") or {}).get("score") or score_ref

    def watts_de(e: dict[str, Any]) -> float | None:
        return (e.get("origine_mesuree") or {}).get("puissance_w") or p_ref

    def rapport(e: dict[str, Any]) -> float:
        """Score de l'essai sur celui d'origine : la mesure finale se fait carte refroidie, les autres essais à chaud."""
        return float(e["score"]) / (origine_de(e) or 1.0)

    def retenu(e: dict[str, Any]) -> bool:
        if (e.get("type") != "verdict" or e.get("verdict") != Verdict.STABLE.value
                or e.get("phase") == PHASE_CALIBRATION or e.get("score") is None or not e.get("reglage")):
            return False
        r = Reglage(e["reglage"])
        return r != origine and not any(_aussi_pousse(r, i, origine, r.cle() in valides) for i in instables)

    def but_atteint(es: list[dict[str, Any]]) -> bool:
        if mode == Mode.OC:
            return True
        es = [e for e in es if e.get("phase") != "validation"] or es  # le test long se fait carte bien chaude : plus lent
        performances = statistics.fmean(rapport(e) for e in es)
        if mode == Mode.UV:
            return performances >= 1 - t
        watts = [(e.get("puissance_w"), w * (1 + config.TOLERANCE_PUISSANCE_MODE2)) for e in es if (w := watts_de(e))]
        return performances >= 1 and all(p is not None and p <= maximum for p, maximum in watts)

    def memoire_seule(e: dict[str, Any]) -> bool:
        return e.get("phase") in ("vram", PHASE_VRAM_COURTE) and all(
            v == origine[k] for k, v in e["reglage"].items() if k not in MEMOIRE and not k.startswith("limite"))

    def undervolte(e: dict[str, Any]) -> bool:
        return any(e["reglage"].get(k, origine.get(k)) != origine.get(k) for k in ("plafond_gpu_mhz", "tension_gpu"))

    retenus = [e for e in verdicts if retenu(e)]
    if mode == Mode.OC:  # « Undervolting » : seulement s'il va plus vite que sans
        sans = max((rapport(e) for e in retenus if not undervolte(e)
                    and all(e["reglage"].get(k, origine.get(k)) == origine.get(k) for k in MEMOIRE)), default=1.0)
        if not coeur:  # case « Cœur » décochée : il suffit qu'il ne perde pas de performances
            sans = 1 - t
        retenus = [e for e in retenus if not undervolte(e) or rapport(e) > sans]
    if not all(memoire_seule(e) for e in retenus):
        retenus = [e for e in retenus if not memoire_seule(e)]
    par_reglage: dict[str, list[dict[str, Any]]] = {}
    ordre: list[str] = []
    for e in retenus:
        cle = Reglage(e["reglage"]).cle()
        if cle in ordre:
            ordre.remove(cle)  # remesuré plus tard : il prend la place de son dernier essai
        ordre.append(cle)
        par_reglage.setdefault(cle, []).append(e)

    def moyenne(valeurs: list[float | None]) -> float | None:
        v = [x for x in valeurs if x is not None]
        return sum(v) / len(v) if v else None

    rates = {cle for cle, es in par_reglage.items() if not but_atteint(es)}
    etapes: list[EtapeTrouvee] = []
    for cle in ordre:
        es = par_reglage[cle]
        mesure = Reglage(es[-1]["reglage"])
        phases = {e.get("phase") for e in es}
        deja_marge = not phases.isdisjoint(PHASES_FINALES)
        reglage = mesure if deja_marge else _avec_marges(marque, mesure, origine, facteur_vram)
        if reglage == origine or not rates.isdisjoint((cle, reglage.cle())):
            continue
        if mode != Mode.OC and reglage.get("plafond_gpu_mhz") and not reglage.get("decalage_gpu_mhz"):
            continue
        score = moyenne([e.get("score") for e in es])
        avant = moyenne([origine_de(e) for e in es])
        watts = moyenne([e.get("puissance_w") for e in es])
        watts_avant = moyenne([watts_de(e) for e in es])
        temp = moyenne([e.get("temp_max") for e in es])
        etapes.append(EtapeTrouvee(
            mesure, reglage, len(es),
            perf_pct=(score / avant - 1) * 100 if score is not None and avant else None,
            watts=watts - watts_avant if watts is not None and watts_avant is not None else None,
            degres=temp - temp_ref if temp is not None and temp_ref is not None else None,
            score=score, score_origine=avant or None, puissance_w=watts, temp_max=temp,
            test_long="validation" in phases))
    return etapes


def meilleur_trouve(mode: Mode, marque: Any, ref: dict[str, Any], origine: Reglage, verdicts: list[dict[str, Any]],
                    facteur_vram: float | None = None) -> Reglage | None:
    """Le réglage qu'« Appliquer ce qui est déjà trouvé » applique : le dernier stable retenu, marges prises."""
    etapes = etapes_trouvees(mode, marque, ref, origine, verdicts, facteur_vram)
    return etapes[-1].reglage if etapes else None


def _aussi_pousse(r: Reglage, instable: dict[str, Any], origine: Reglage, valide: bool = False) -> bool:
    """`r` est-il au moins aussi poussé que ce réglage vu instable ? Exemple : +105 MHz tient les essais courts, puis
    +90 (sa marge prise) plante pendant le test long : ni l'un ni l'autre n'est proposé. Si c'est la fin de la recherche
    (mesure, test long) qui a échoué, on ne sait pas qui a planté : il faut moins de cœur ET moins de mémoire, sauf pour
    un réglage qui a lui-même tenu le test long (`valide`). Trop chaud : la mémoire n'y est pour rien."""
    def niveau(cle: str, v: int) -> float:
        if cle == "plafond_gpu_mhz" and v == 0:
            return math.inf  # aucun plafond
        return -v if cle == "tension_gpu" else v

    i = Reglage(instable["reglage"])
    if set(r) != set(i):
        return False
    pousses = {k for k in i if niveau(k, r[k]) >= niveau(k, i[k])}
    if valide or instable.get("phase") not in PHASES_FINALES:
        return len(pousses) == len(i)
    return pousses.issuperset(k for k in i if k not in MEMOIRE) or (
        not instable.get("thermique") and any(k in pousses and i[k] > origine[k] for k in MEMOIRE if k in i))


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
