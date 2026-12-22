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

from ..journal import ECRITURE, REFUS, RESTAURATION, Journal
from ..langue import liste, trt
from ..materiel.base import ErreurPilote, PiloteGPU
from ..modeles import Reglage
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


@dataclass
class ResultatEcriture:
    demande: Reglage
    applique: Reglage | None
    origine: Reglage
    conforme: bool
    motif: str = ""
    non_relisibles: list[str] = field(default_factory=list)


class Garde:
    def __init__(self, pilote: PiloteGPU, bornes: Bornes, journal: Journal | None,
                 non_relisibles: tuple[str, ...] = ()) -> None:
        self.pilote = pilote
        self.bornes = bornes
        self.journal = journal
        self.origine = bornes.origine
        self.non_relisibles = non_relisibles
        self._jeton = _nouveau_jeton()
        self.dernier_demande: Reglage = self.origine
        self.dernier_applique: Reglage = self.origine
        self.ecritures: list[ResultatEcriture] = []
        self.derniere_restauration_ok = True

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
        except ErreurPilote as e:
            self.restaurer(f"refus du pilote ({e})")
            res = ResultatEcriture(r, None, self.origine, False, trt("le pilote a refusé : {erreur}", erreur=e))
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
        else:
            applique = Reglage({k: (r[k] if k in self.non_relisibles else relu[k]) for k in r})
            self.dernier_demande, self.dernier_applique = r, applique
            res = ResultatEcriture(r, applique, self.origine, True, "", list(self.non_relisibles))
        self._noter(res, essai)
        return res

    def restaurer(self, motif: str) -> bool:
        """Remet l'origine. Renvoie True si la relecture confirme."""
        ok = True
        try:
            self.pilote.restaurer_origine(self._jeton, self.origine)
            relu = self.pilote.lire_reglage()
            ok = all(relu[k] == self.origine[k] for k in self.origine if k not in self.non_relisibles)
        except Exception as e:  # noqa: BLE001 - on veut tout noter, et ne jamais lever ici
            motif = f"{motif} ; ÉCHEC de la restauration : {e}"
            ok = False
        self.dernier_demande = self.dernier_applique = self.origine
        self.derniere_restauration_ok = ok
        if self.journal:
            with contextlib.suppress(OSError):  # disque plein : l'origine est remise, c'est ce qui compte
                self.journal.ecrire(RESTAURATION, motif=motif, confirme=ok, origine=self.origine.en_dict())
        return ok

    def _noter(self, res: ResultatEcriture, essai: int | None) -> None:
        self.ecritures.append(res)
        if self.journal:
            self.journal.ecrire(ECRITURE, etape="apres", essai=essai, demande=res.demande.en_dict(),
                                applique=res.applique.en_dict() if res.applique else None,
                                origine=res.origine.en_dict(), conforme=res.conforme, motif=res.motif,
                                non_relisibles=res.non_relisibles)
