"""Outils communs aux stratégies : recherche à gros pas puis dichotomie à pas fins."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from .. import config
from ..langue import a_traduire, tr
from ..modeles import Reglage

if TYPE_CHECKING:
    from ..moteur import ResultatEssai, Session

SANS_UNDERVOLT = a_traduire("Cette carte ne tient pas avec une tension plus basse à sa fréquence d'origine : aucun undervolting "
                            "n'est possible sans perdre de performances.")
SANS_PLAFOND = a_traduire("Cette carte ne permet pas de limiter sa fréquence : l'undervolting n'est pas possible.")
ETAPE_MEMOIRE = a_traduire("Recherche du meilleur réglage de la mémoire vidéo…")
ETAPE_UNDERVOLT = a_traduire("Essai d'un undervolting en plus…")
UNDERVOLT_GARDE = a_traduire("Undervolting ajouté : la carte va plus vite avec lui, il est gardé.")
UNDERVOLT_ECARTE = a_traduire("Undervolting essayé : la carte n'allait pas plus vite avec lui, il n'est pas gardé.")


class Strategie:
    # Mode 1, « Undervolting » : écarté pendant la validation, et échecs qui ne comptent plus depuis.
    undervolt_abandonne: bool = False
    reculs_oublies: int = 0

    def __init__(self, session: Session) -> None:
        self.s = session
        assert session.origine is not None and session.bornes is not None and session.reference is not None
        self.o: Reglage = session.origine
        self.pl = session.bornes.plages
        self.ref = session.reference
        # Réglage de départ des essais. Mode 1 : limite de puissance au maximum permis par les bornes (maximum
        # du fabricant par défaut) ; modes 2 et 3 : limite d'origine (les bornes l'imposent).
        self.base: Reglage = self.o
        for cle in ("limite_puissance_w", "limite_puissance_pct"):
            if cle in self.pl and self.pl[cle].max > self.o[cle]:
                self.base = self.base.avec(**{cle: self.pl[cle].max})
        self.explication = ""  # pourquoi aucun réglage n'a été trouvé, en clair

    @property
    def cle_memoire(self) -> str:
        return "decalage_vram_mhz" if "decalage_vram_mhz" in self.o else "freq_max_vram"

    # ------------------------------------------------------------------ à spécialiser
    def rechercher(self) -> Reglage | None:
        raise NotImplementedError

    def marges(self, r: Reglage) -> Reglage | None:
        raise NotImplementedError

    def reculer(self, r: Reglage, memoire: bool = False, dernier: bool = False) -> Reglage | None:
        """Un pas vers l'origine, cœur et mémoire ensemble : on ne sait pas lequel des deux a fait échouer la validation.
        ``memoire`` : son test a vu des erreurs, elle recule d'un gros pas. ``dernier`` : elle
        revient à l'origine (ne pas perdre toute la recherche à cause d'elle)."""
        raise NotImplementedError

    # ------------------------------------------------------------------ mode 1 sans le cœur
    def _uv(self) -> Reglage | None:
        """La tension la plus basse, à la fréquence d'origine."""
        raise NotImplementedError

    def sans_coeur(self) -> Reglage:
        """Case « Cœur » décochée : le réglage du cœur sur lequel ajouter la mémoire. L'origine, ou la tension la plus basse
        à la fréquence d'origine (undervolting coché) : il est gardé dès qu'il ne perd pas de performances."""
        r = self._uv() if self.s.options.undervolting else None
        if r is None and self.s.options.vram_active() and self.explication:  # la recherche continue avec la mémoire
            self.s.avertissements.append(self.explication)
            self.explication = ""
        return r or self.o

    # ------------------------------------------------------------------ mode 1 : « Undervolting »
    def plus_rapide(self, sans: Reglage, avec: Reglage) -> bool:
        """Le réglage avec undervolting n'est gardé que si son gain dépasse le bruit de mesure (moyennes d'au moins 3
        passages). Les deux sont mesurés marges prises, comme ils seraient appliqués : un pas de moins peut faire tomber
        la carte sous un cran de tension, et le plus rapide des deux change (une carte simulée sur dix)."""
        sans, avec = self.marges(sans) or self.o, self.marges(avec) or self.o
        a = None if sans == self.o else self.s.essai(sans, "mesure").score
        e = self.s.essai(avec, "mesure")
        a = a or self.origine_mesuree(e, "score", self.ref.score)
        gagne = e.stable and e.score is not None and e.score > a * (1 + self.ref.t / 2)
        self.dire_undervolt(gagne)
        return gagne

    def dire_undervolt(self, garde: bool) -> None:
        """Une seule des deux phrases dans le rapport : la dernière dite."""
        a = self.s.avertissements
        a[:] = [x for x in a if x not in (tr(UNDERVOLT_GARDE), tr(UNDERVOLT_ECARTE))]
        a.append(tr(UNDERVOLT_GARDE) if garde else tr(UNDERVOLT_ECARTE))

    def tension_d_origine(self, r: Reglage) -> bool:
        """Ce réglage garde la courbe et la mémoire d'origine : au plus une fréquence maximale plus basse. S'il plante, la
        carte planterait sans doute aussi à l'origine."""
        return all(r[k] == self.o[k] for k in ("decalage_gpu_mhz", "decalage_vram_mhz", "tension_gpu", "freq_max_vram")
                   if k in r)

    def score_memoire_seule(self, seule: Reglage) -> float:
        """Score de départ de la mémoire : cœur d'origine, avec la limite de puissance du mode."""
        return self.ref.score if seule == self.o else self.s.essai(seule, config.PHASE_VRAM_COURTE).score or self.ref.score

    def chercher_memoire(self, seule: Reglage, cle: str, pas_gros: int, pas_fin: int) -> int:
        """La plus haute fréquence de mémoire qui tient, cœur à l'origine (`seule`). La montée se fait en essais courts et à
        pas qui doublent une fois : la mémoire d'une RTX 50 peut monter de 3000 MHz, soit 15 essais longs et 2 h de recherche
        « rapide » (31/12/2026). Autour de la limite, essais longs, et la valeur retenue en a toujours passé un."""
        debut = self.o[cle]
        scores: dict[int, float] = {debut: self.score_memoire_seule(seule)}

        def test(m: int, phase: str) -> bool:
            # Comparaison au meilleur score stable déjà mesuré plus bas (robuste au bruit de mesure).
            minimum = max(v for k, v in scores.items() if k < m) * (1 - self.ref.t)
            e = self.s.essai(seule.avec(**{cle: m}), config.PHASE_VRAM_COURTE if phase == "gros" else "vram",
                             score_minimum=minimum)
            if e.stable and e.score is not None:
                scores[m] = e.score
            return e.stable

        m = self.chercher_max(lambda x: seule.avec(**{cle: x}), debut, pas_gros, pas_fin, self.pl[cle].max, test=test,
                              pas_max=2 * pas_gros) or debut
        pas = pas_fin
        while m > debut and not test(m, "fin"):  # tenait l'essai court, pas le long
            scores.pop(m, None)
            m, pas = max(debut, m - pas), min(2 * pas, pas_gros)
        return m

    def memes_performances(self, mesure: ResultatEssai) -> bool:
        """Mode 3 : score mesuré à la hauteur de celui d'origine, au bruit de mesure près (ou à la perte demandée)."""
        options = self.s.options
        perte = options.perte_max or (config.PERTE_REVALIDATION if options.revalider is not None else self.ref.t / 2)
        origine = self.origine_mesuree(mesure, "score", self.ref.score)
        memes = mesure.score is not None and mesure.score >= origine * (1 - perte)
        if not memes:
            self.noter_plus_lent(mesure, origine)
        return memes

    @staticmethod
    def noter_plus_lent(e: ResultatEssai, attendu: float) -> None:
        if e.score is not None:
            e.noter(tr("score un peu trop bas ({score} au lieu de {attendu}) : réglage écarté", score=f"{e.score:.0f}",
                       attendu=f"{attendu:.0f}"))

    @staticmethod
    def origine_mesuree(mesure: ResultatEssai, cle: str, defaut: float) -> float:
        """La valeur à l'origine à laquelle comparer cette mesure : celle prise dans les mêmes conditions, si elle existe."""
        return (mesure.origine_mesuree or {}).get(cle) or defaut

    def verifier_final(self, r: Reglage, mesure: ResultatEssai) -> Reglage | None:
        """Le réglage final (marges prises, `mesure` stable) atteint-il le but du mode ? Lui-même si oui, un réglage corrigé à
        mesurer à son tour sinon, None s'il n'y en a pas. Les marges peuvent faire monter la consommation (avec un
        plafond, moins de décalage = plus de tension pour la même fréquence)."""
        return r

    def reculer_puissance(self, r: Reglage) -> Reglage | None:
        """Limite de puissance rapprochée de moitié de l'origine (au moins d'une unité). None : déjà à l'origine."""
        for cle in ("limite_puissance_w", "limite_puissance_pct"):
            if cle in self.pl and r[cle] > self.o[cle]:
                ecart = r[cle] - self.o[cle]
                return r.avec(**{cle: self.o[cle] + ecart // 2})
        return None

    # ------------------------------------------------------------------ recherche 1D
    def puissance_max_mode2(self, mesure: ResultatEssai | None = None) -> float | None:
        """Mode 2 « même chaleur » : consommation maximale permise en charge de score (None : non mesurable). `mesure` : la
        mesure finale à juger, comparée aux watts d'origine mesurés comme elle."""
        if not self.ref.puissance_w:
            return None
        origine = self.origine_mesuree(mesure, "puissance_w", self.ref.puissance_w) if mesure else self.ref.puissance_w
        return origine * (1 + config.TOLERANCE_PUISSANCE_MODE2)

    def meme_chaleur(self, puissance_w: float | None, mesure: ResultatEssai | None = None) -> bool:
        cap = self.puissance_max_mode2(mesure)
        return cap is None or (puissance_w is not None and puissance_w <= cap)

    def stable(self, r: Reglage, phase: str = "gros", **kw: object) -> bool:
        return self.s.essai(r, phase, **kw).stable  # type: ignore[arg-type]

    def chercher_max(self, construire: Callable[[int], Reglage], debut: int, pas_gros: int, pas_fin: int,
                     borne: int, debut_stable: bool = True,
                     test: Callable[[int, str], bool] | None = None, depart: int | None = None,
                     pas_max: int | None = None) -> int | None:
        """Plus grande valeur stable de la grille debut + k·pas_fin dans [debut, borne].

        Montée par pas_gros jusqu'au premier échec, puis dichotomie à pas_fin.
        Renvoie None si `debut` lui-même n'est pas stable.
        `depart` : valeur stable chez d'autres joueurs (même carte), essayée en premier ; la limite est ensuite
        cherchée autour d'elle, à petits pas qui doublent. Rien n'est cru sans essai.
        `pas_max` : la montée double son pas jusqu'à cette valeur (sinon, `pas_gros`).
        """
        if test is None:
            def test(v: int, phase: str) -> bool:
                return self.stable(construire(v), phase)
        borne = debut + ((borne - debut) // pas_fin) * pas_fin
        if borne < debut:
            return debut if debut_stable or test(debut, "gros") else None
        if not debut_stable and not test(debut, "gros"):
            return None
        bas, haut, pas = debut, None, pas_gros
        if depart is not None:
            depart = debut + (min(depart, borne) - debut) // pas_fin * pas_fin
        if depart is not None and depart > debut:
            pas = min(2 * pas_fin, pas_gros)
            if test(depart, "gros"):
                bas = depart
            else:
                haut = depart
                while (v := haut - pas) > debut and not test(v, "gros"):
                    haut, pas = v, min(2 * pas, pas_gros)
                bas = max(v, debut)
        while haut is None and bas < borne:
            v = min(bas + pas, borne)
            if test(v, "gros"):
                bas, pas = v, min(2 * pas, pas_max or pas_gros)
            else:
                haut = v
        if haut is None:
            return bas
        while haut - bas > pas_fin:
            milieu = bas + max(1, (haut - bas) // (2 * pas_fin)) * pas_fin
            milieu = self.conseil(construire, bas, haut, pas_fin, milieu)
            if test(milieu, "gros" if haut - bas > pas_gros else "fin"):
                bas = milieu
            else:
                haut = milieu
        return bas

    def chercher_min(self, construire: Callable[[int], Reglage], debut: int, pas_gros: int, pas_fin: int,
                     borne: int, debut_stable: bool = True) -> int | None:
        """Plus petite valeur stable dans [borne, debut] (ex. tension la plus basse)."""
        r = self.chercher_max(lambda x: construire(-x), -debut, pas_gros, pas_fin, -borne, debut_stable)
        return None if r is None else -r

    # ------------------------------------------------------------------ couche IA facultative
    def conseil(self, construire: Callable[[int], Reglage], bas: int, haut: int, pas: int, defaut: int) -> int:
        """Point de dichotomie proposé par l'IA s'il est valable, sinon le milieu (déterministe)."""
        conseiller = self.s.conseiller
        if conseiller is None:
            return defaut
        try:
            v = conseiller.proposer_valeur(bas=bas, haut=haut, pas=pas,
                                           historique=[e.en_dict() for e in self.s.historique[-20:]])
        except Exception:  # noqa: BLE001 - l'IA ne doit jamais bloquer le moteur
            return defaut
        if type(v) is not int or not (bas < v < haut) or (v - bas) % pas:
            return defaut
        try:
            assert self.s.garde is not None
            self.s.garde.valider(construire(v))
        except Exception:  # noqa: BLE001
            return defaut
        return v


def arrondir_bas(v: float, pas: int) -> int:
    return int(v // pas) * pas
