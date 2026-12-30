"""Module de sécurité : SEUL point d'écriture des réglages (SPEC.md §12).

Chaque écriture :
1. est validée (types, bornes, règles du mode) ;
2. est écrite dans le journal AVANT d'être appliquée ;
3. est appliquée avec un jeton que seul ce module délivre ;
4. est relue ; si la relecture diffère de la demande, l'origine est remise
   et l'écriture est déclarée non conforme (essai non concluant).
"""

from __future__ import annotations

import contextlib
import weakref
from dataclasses import dataclass, field
from pathlib import Path

from .. import config
from ..fichiers import ecrire_json, lire_json
from ..journal import ECRITURE, REFUS, RESTAURATION, Journal
from ..langue import liste, trt
from ..materiel.base import ErreurPilote, PiloteGPU
from ..modeles import PointsVentilateurs, Reglage
from ..ventilation import ARRET_C, Courbe, points_pour
from .bornes import Bornes


class RefusReglage(Exception):
    """Réglage refusé par la garde (jamais transmis au pilote)."""


class _Jeton:
    __slots__ = ("__weakref__",)


_JETONS: weakref.WeakSet[_Jeton] = weakref.WeakSet()


def verifier_jeton(jeton: object) -> None:
    """Appelée par les pilotes avant toute écriture."""
    if not isinstance(jeton, _Jeton) or jeton not in _JETONS:
        raise PermissionError("écriture refusée : seul le module de sécurité peut modifier un réglage")


def _nouveau_jeton() -> _Jeton:
    j = _Jeton()
    _JETONS.add(j)
    return j


PUISSANCES = ("limite_puissance_w", "limite_puissance_pct")


@dataclass
class ResultatEcriture:
    demande: Reglage
    applique: Reglage | None
    origine: Reglage
    conforme: bool
    motif: str = ""
    non_relisibles: list[str] = field(default_factory=list)
    # La limite de puissance demandée est la seule chose que la carte n'a pas acceptée : celle qu'elle permet (son BIOS).
    puissance_max: int | None = None


class Garde:
    def __init__(self, pilote: PiloteGPU, bornes: Bornes, journal: Journal | None,
                 non_relisibles: tuple[str, ...] = ()) -> None:
        self.pilote = pilote
        self.bornes = bornes
        self.journal = journal
        self.origine = bornes.origine
        self.non_relisibles = non_relisibles
        self._jeton = _nouveau_jeton()
        self.derniere_restauration_ok = True
        self.derniere_erreur = ""  # pourquoi la dernière remise de l'origine a échoué, à montrer

    def valider(self, reglage: object, essai: int | None = None) -> Reglage:
        """Vérifie un réglage sans rien écrire. Un refus est journalisé (SPEC.md §12.2)."""
        motif = None
        if not isinstance(reglage, Reglage):
            try:
                reglage = Reglage(reglage)  # type: ignore[arg-type]
            except Exception as e:  # noqa: BLE001
                motif = trt("réglage illisible : {erreur}", erreur=e)
        if motif is None:
            assert isinstance(reglage, Reglage)
            motif = self.bornes.verifier(reglage)
        if motif:
            if self.journal:
                self.journal.ecrire(REFUS, essai=essai, motif=motif,
                                    demande=reglage.en_dict() if isinstance(reglage, Reglage) else repr(reglage))
            raise RefusReglage(motif)
        assert isinstance(reglage, Reglage)
        return reglage

    def appliquer(self, reglage: object, essai: int | None = None) -> ResultatEcriture:
        r = self.valider(reglage, essai)
        if self.journal:
            self.journal.ecrire(ECRITURE, etape="avant", essai=essai, demande=r.en_dict(),
                                origine=self.origine.en_dict())
        try:
            self.pilote.ecrire_reglage(self._jeton, r)
        except Exception as e:  # noqa: BLE001 - refus (ErreurPilote), ou erreur propre à la bibliothèque du fabricant
            self.restaurer(f"refus du pilote ({e})")  # une partie du réglage est peut-être déjà posée
            cle = getattr(e, "parametre", None)
            res = ResultatEcriture(r, None, self.origine, False, trt("le pilote a refusé : {erreur}", erreur=e),
                                   puissance_max=self.origine[cle] if cle in PUISSANCES and r[cle] > self.origine[cle]
                                   else None)
            self._noter(res, essai)
            return res
        try:
            relu = self.pilote.lire_reglage()
        except Exception as e:  # noqa: BLE001 - erreur propre à la bibliothèque du fabricant (pilote qui redémarre)
            self.restaurer(f"relecture impossible ({e})")
            res = ResultatEcriture(r, None, self.origine, False, trt("relecture impossible : {erreur}", erreur=e))
            self._noter(res, essai)
            return res
        ecarts = [k for k in r if k not in self.non_relisibles and relu[k] != r[k]]
        if ecarts:
            details = ", ".join(f"{k} demandé {r[k]}, relu {relu[k]}" for k in ecarts)
            self.restaurer(f"relecture différente ({details})")
            res = ResultatEcriture(r, relu, self.origine, False, trt(
                "relecture différente : {ecarts}", ecarts=liste(
                    trt("{cle} demandé {demande}, relu {relu}", cle=k, demande=r[k], relu=relu[k]) for k in ecarts)),
                                   list(self.non_relisibles))
            if len(ecarts) == 1 and (k := ecarts[0]) in PUISSANCES and self.origine[k] <= relu[k] < r[k]:
                res.puissance_max = relu[k]
        else:
            applique = Reglage({k: (r[k] if k in self.non_relisibles else relu[k]) for k in r})
            res = ResultatEcriture(r, applique, self.origine, True, "", list(self.non_relisibles))
        self._noter(res, essai)
        return res

    def restaurer(self, motif: str) -> bool:
        """Remet l'origine. Renvoie True si la relecture confirme."""
        ok, self.derniere_erreur = True, ""
        try:
            self.pilote.restaurer_origine(self._jeton, self.origine)
            relu = self.pilote.lire_reglage()
            ecarts = [k for k in self.origine if k not in self.non_relisibles and relu[k] != self.origine[k]]
            if ecarts:
                ok = False
                self.derniere_erreur = liste(trt("{cle} demandé {demande}, relu {relu}", cle=k, demande=self.origine[k],
                                                 relu=relu[k]) for k in ecarts)
        except Exception as e:  # noqa: BLE001 - on veut tout noter, et ne jamais lever ici
            ok, self.derniere_erreur = False, str(e) or type(e).__name__
        if not ok:
            motif = f"{motif} ; ÉCHEC de la restauration : {self.derniere_erreur}"
        self.derniere_restauration_ok = ok
        if self.journal:
            with contextlib.suppress(OSError):  # disque plein : l'origine est remise, c'est ce qui compte
                self.journal.ecrire(RESTAURATION, motif=motif, confirme=ok, origine=self.origine.en_dict())
        return ok

    def _noter(self, res: ResultatEcriture, essai: int | None) -> None:
        if self.journal:
            self.journal.ecrire(ECRITURE, etape="apres", essai=essai, demande=res.demande.en_dict(),
                                applique=res.applique.en_dict() if res.applique else None,
                                origine=res.origine.en_dict(), conforme=res.conforme, motif=res.motif,
                                non_relisibles=res.non_relisibles)


FICHIER_PUISSANCE = "puissance_essais.json"  # limite de puissance baissée le temps des tests des ventilateurs


class GardePuissance:
    """Baisse la limite de puissance le temps des tests des ventilateurs, et rien d'autre (SPEC.md §12 bis). Jamais
    au-dessus de la valeur trouvée. Celle-ci est notée AVANT l'écriture : si le programme disparaît, `remettre` la remet
    à l'ouverture suivante. En attendant, la carte est seulement un peu moins rapide."""

    def __init__(self, pilote: PiloteGPU, dossier: Path) -> None:
        self.pilote = pilote
        self.fichier = dossier / FICHIER_PUISSANCE
        self._jeton = _nouveau_jeton()

    def baisser(self, pourcentage: int) -> int | None:
        """À ce pourcentage de la limite actuelle, ou au plus bas que la carte permet. Renvoie le pourcentage obtenu ;
        None : cette carte ne le permet pas, sa limite n'a pas changé."""
        cap = self.pilote.capacites()
        cle = next((c for c in ("limite_puissance_w", "limite_puissance_pct") if cap.disponible(c)), None)
        if cle is None:
            return None
        avant, mini = self.pilote.lire_reglage()[cle], self.pilote.plages()[cle].min
        zero = 100 if cle == "limite_puissance_pct" else 0  # AMD compte en écart : 0 veut dire 100 %
        baissee = max(mini, -(-(avant + zero) * pourcentage // 100) - zero)
        if avant + zero <= 0 or baissee >= avant:
            return None
        ecrire_json(self.fichier, {"carte": self.pilote.identifier().carte(), "cle": cle, "avant": avant,
                                   "baissee": baissee})
        try:
            self.pilote.ecrire_puissance(self._jeton, baissee)
            if self.pilote.lire_reglage()[cle] == baissee:
                return round((baissee + zero) * 100 / (avant + zero))
        except ErreurPilote:
            pass
        self.remettre()
        return None

    def remettre(self) -> bool:
        """Remet la limite notée. Vrai : elle est en place, ou il n'y avait rien à remettre. Ne lève rien. Une limite
        changée depuis (redémarrage du PC, autre logiciel) est laissée telle quelle."""
        if not self.fichier.exists():
            return True
        d = lire_json(self.fichier) or {}
        cle, avant, baissee = d.get("cle"), d.get("avant"), d.get("baissee")
        try:
            if d.get("carte") == self.pilote.identifier().carte() and type(avant) is int and type(baissee) is int:
                plages = self.pilote.plages()
                if (cle in ("limite_puissance_w", "limite_puissance_pct") and cle in plages and baissee < avant
                        and plages[cle].contient(avant) and self.pilote.lire_reglage()[cle] == baissee):
                    self.pilote.ecrire_puissance(self._jeton, avant)
                    if self.pilote.lire_reglage()[cle] != avant:
                        return False
            self.fichier.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001 - carte muette (pilote qui redémarre), refus : à retenter par l'appelant
            return False
        return True


VITESSE_MIN = 20  # % : jamais moins, sauf l'arrêt complet d'une carte froide qui l'accepte


class GardeVentilateurs:
    """Seul chemin d'écriture des ventilateurs (SPEC.md §12 bis). Une vitesse imposée reste en place si plus personne ne
    s'en occupe : celui qui s'en sert lance d'abord le gardien (`securite/ventilateurs.py`). AMD : c'est toujours une
    courbe, suivie par le pilote de la carte, et qui finit à 100 % : aucun gardien."""

    def __init__(self, pilote: PiloteGPU) -> None:
        self.pilote = pilote
        self._jeton = _nouveau_jeton()

    def regler(self, vitesse: int) -> None:
        """Lève `RefusReglage` (hors des limites de la carte) ou `ErreurPilote` (la carte a refusé)."""
        v = self.pilote.ventilateurs()
        if v is None:
            raise RefusReglage(trt("les ventilateurs de cette carte ne sont pas réglables"))
        arret = vitesse == 0 == v.mini and self._froide()  # carte qui accepte l'arrêt complet demandé par un logiciel
        if type(vitesse) is not int or not (arret or max(v.mini, VITESSE_MIN) <= vitesse <= v.maxi):
            raise RefusReglage(trt("vitesse de ventilateur hors limites : {vitesse} %", vitesse=vitesse))
        self.pilote.ecrire_ventilateurs(self._jeton, vitesse)
        relu = self.pilote.ventilateurs()
        if relu is None or relu.manuel is False:
            raise ErreurPilote(trt("ventilateurs"), trt("la vitesse demandée n'a pas été prise en compte"))

    def points(self, courbe: Courbe, decalage: int = 0) -> PointsVentilateurs:
        """Ce que le pilote (AMD) recevra pour cette courbe. Lève `RefusReglage`."""
        v, actuels = self.pilote.ventilateurs(), self.pilote.points_ventilateurs()
        if v is None or actuels is None:
            raise RefusReglage(trt("les ventilateurs de cette carte ne sont pas réglables"))
        try:
            points = points_pour(Courbe.lue(courbe.en_liste()), len(actuels.points), (max(v.mini, VITESSE_MIN), v.maxi),
                                 self.pilote.limites_ventilateurs()[1], decalage)
        except ValueError as e:
            raise RefusReglage(trt("cette carte n'accepte pas cette courbe ({erreur})", erreur=e)) from e
        return PointsVentilateurs(points, None if actuels.arret is None else True)

    def suivre(self, courbe: Courbe, decalage: int = 0) -> None:
        """Confie la courbe au pilote de la carte. Lève `RefusReglage` ou `ErreurPilote` ; la carte reprend alors ses
        ventilateurs."""
        points = self.points(courbe, decalage)
        try:
            self.pilote.ecrire_courbe(self._jeton, points)
            if self.pilote.points_ventilateurs() != points:
                raise ErreurPilote(trt("ventilateurs"), trt("la courbe demandée n'a pas été prise en compte"))
        except Exception:
            self.automatique()
            raise

    def _froide(self) -> bool:
        t = self.pilote.capteurs(0.0).temp_gpu
        return t is not None and config.TEMP_PLAUSIBLE_MIN <= t < ARRET_C

    def automatique(self) -> bool:
        """Rend les ventilateurs à la carte. Vrai si la relecture ne dit pas le contraire. Ne lève rien."""
        try:
            if self.pilote.ventilateurs() is None:
                return True  # jamais réglables : rien à rendre
            self.pilote.ventilateurs_automatiques(self._jeton)
            relu = self.pilote.ventilateurs()
        except Exception:  # noqa: BLE001 - carte muette (pilote qui redémarre) : à retenter par l'appelant
            return False
        return relu is None or relu.manuel is not True
