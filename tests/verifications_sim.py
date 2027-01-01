"""Vérifications « de l'extérieur » d'un résultat, avec les limites cachées du GPU simulé."""

from __future__ import annotations

from gpu_tuner import config
from gpu_tuner.materiel.simulation.carte import CHARGES, CarteSimulee
from gpu_tuner.modeles import Marque, Mode

CHARGES_TESTEES = [c for c in CHARGES if c != "repos"]


def avec_reglage(carte: CarteSimulee, reglage: dict, fn):
    ancien = dict(carte.reglage)
    carte.reglage = dict(reglage)
    try:
        return fn()
    finally:
        carte.reglage = ancien


def stable_cache(carte: CarteSimulee, reglage: dict, tardive: bool = True) -> bool:
    """Stable vis-à-vis de la limite cachée ; avec `tardive`, aussi en charge continue de plusieurs minutes."""
    def ok() -> bool:
        return not any(carte.instable(c) or (tardive and carte.instable_tardif(c)) for c in CHARGES_TESTEES)
    return avec_reglage(carte, reglage, ok)


def a_un_cran_pres(a, b) -> bool:
    """Deux recherches sur la même carte, l'une interrompue : les mesures varient d'une fois à l'autre, le réglage trouvé peut
    donc différer d'un pas fin (une carte simulée sur cinq, avec 2 comme avec 3 passages du score)."""
    pas = {"decalage_gpu_mhz": 15, "decalage_vram_mhz": 50}
    return set(a) == set(b) and all(abs(a[k] - b[k]) <= pas.get(k, 0) for k in a)


def problemes(carte: CarteSimulee, mode: Mode, final: dict, perte_max: float = 0.0) -> list[str]:
    p = carte.params
    o = carte.origine
    pb = []
    if not stable_cache(carte, final):
        pb.append("réglage final au-delà de la limite cachée")
    if carte.marque == "nvidia":
        # Marge GPU : le réglage reste stable avec la marge de décalage en plus (même plafond).
        marge = config.MARGES[Marque.NVIDIA]
        plus = dict(final, decalage_gpu_mhz=final["decalage_gpu_mhz"] + marge["gpu_mhz"])
        if final["decalage_gpu_mhz"] > 0 and not stable_cache(carte, plus, tardive=False):
            pb.append(f"marge GPU de {marge['gpu_mhz']} MHz non respectée")
        m = final["decalage_vram_mhz"]
        # Un dépassement dont la perte est plus petite que le bruit de mesure ne peut pas se voir (1 recherche sur 200 environ,
        # de 7 MHz au plus, avec ou sans refroidissement : 1600 recherches simulées, 01/01/2027).
        if (m - p["vram_ecc"]) * p["penalite_ecc"] > config.T_MIN:
            pb.append(f"VRAM {m} au-delà du début des corrections d'erreurs ({p['vram_ecc']:.0f})")
        if m and m + marge["vram_mhz_mesures"] / p["facteur_unite_vram"] > p["vram_crash"]:
            pb.append("marge VRAM non respectée")
        v_origine = max(avec_reglage(carte, o, lambda c=c: carte.point(c)["v"]) for c in CHARGES_TESTEES)
        v_final_score = avec_reglage(carte, final, lambda: carte.point("score")["v"])
        v_origine_score = avec_reglage(carte, o, lambda: carte.point("score")["v"])
        v_final_max = max(avec_reglage(carte, final, lambda c=c: carte.point(c)["v"]) for c in CHARGES_TESTEES)
    else:
        if final["freq_max_gpu"] > o["freq_max_gpu"]:
            plus = dict(final, freq_max_gpu=final["freq_max_gpu"] + 20)
            if not stable_cache(carte, plus, tardive=False):
                pb.append("marge de fréquence de 20 MHz non respectée")
        if final["tension_gpu"] < o["tension_gpu"]:
            moins = dict(final, tension_gpu=final["tension_gpu"] - 10)
            if not stable_cache(carte, moins, tardive=False):
                pb.append("marge de tension de 10 mV non respectée")
        rel = final["freq_max_vram"] - p["vram_defaut"]
        if rel > p["vram_ecc"]:
            pb.append("VRAM au-delà du début des corrections d'erreurs")
        if rel > 0 and rel + 20 > p["vram_crash"]:
            pb.append("marge VRAM non respectée")
        if final["tension_gpu"] > o["tension_gpu"]:
            pb.append("tension réglée au-dessus de l'origine")
        v_origine = max(avec_reglage(carte, o, lambda c=c: carte.point(c)["v"]) for c in CHARGES_TESTEES)
        v_final_score = avec_reglage(carte, final, lambda: carte.point("score")["v"])
        v_origine_score = avec_reglage(carte, o, lambda: carte.point("score")["v"])
        v_final_max = max(avec_reglage(carte, final, lambda c=c: carte.point(c)["v"]) for c in CHARGES_TESTEES)
    # Plage de tension d'origine : sommet de la courbe d'origine (NVIDIA) ou tension max réglée (AMD).
    v_origine = p["v_max"] if carte.marque == "nvidia" else p["v_defaut"]
    if mode == Mode.OC:
        if v_final_max > v_origine + 1e-6:
            pb.append(f"mode 1 : tension {v_final_max:.1f} mV au-dessus de l'origine ({v_origine:.1f} mV)")
        if carte.tension_max_vue > v_origine + 1e-6:
            pb.append(f"mode 1 : un essai a dépassé la tension d'origine ({carte.tension_max_vue:.1f} mV)")
    cle_p = "limite_puissance_w" if carte.marque == "nvidia" else "limite_puissance_pct"
    if mode == Mode.OC:
        p_max = p["puissance_max_w"] if carte.marque == "nvidia" else p["plage_puissance"][1]
        if carte.marque == "nvidia" and p["puissance_bios_w"] is not None:  # le BIOS a le dernier mot
            p_max = min(p_max, p["puissance_bios_w"])
        # Relevée au maximum du fabricant, éventuellement redescendue si la validation longue a trop chauffé.
        if final[cle_p] > p_max or (p_max > o[cle_p] and final[cle_p] <= o[cle_p]):
            pb.append(f"mode 1 : limite de puissance {final[cle_p]} (origine {o[cle_p]}, maximum {p_max})")
    else:
        if final[cle_p] != o[cle_p]:
            pb.append(f"mode {mode.value} : limite de puissance modifiée ({final[cle_p]} au lieu de {o[cle_p]})")
    if mode == Mode.OC_UV:
        # Même chaleur (consommation en charge de score ≤ origine + 3 %), plus de performances.
        w_o = avec_reglage(carte, o, lambda: carte.point("score")["p"])
        w_f = avec_reglage(carte, final, lambda: carte.point("score")["p"])
        if w_f > w_o * 1.03 + 1e-6:
            pb.append(f"mode 2 : consommation {w_f:.0f} W au-delà de l'origine ({w_o:.0f} W + 3 %)")
        s_o = avec_reglage(carte, o, lambda: carte.score_vrai())
        s_f = avec_reglage(carte, final, lambda: carte.score_vrai())
        if s_f < s_o:
            pb.append(f"mode 2 : performances {100 * (s_f / s_o - 1):+.2f} % : pas de gain à chaleur égale")
    if mode == Mode.UV:
        s_o = avec_reglage(carte, o, lambda: carte.score_vrai())
        s_f = avec_reglage(carte, final, lambda: carte.score_vrai())
        # Sans perte permise : seulement ce qu'aucune mesure ne peut voir (1 %, variation normale).
        if s_f < s_o * (1 - (perte_max or 0.01)):
            pb.append(f"mode 3 : perte de performance {100 * (1 - s_f / s_o):.2f} % > {100 * perte_max:.0f} %")
        plafond = final["plafond_gpu_mhz"] if carte.marque == "nvidia" else final["freq_max_gpu"]
        haute = p["f_max_horloge"] if carte.marque == "nvidia" else o["freq_max_gpu"]
        if not perte_max and plafond < haute:
            pb.append(f"mode 3 : fréquence maximale abaissée ({plafond} MHz, {haute:.0f} à l'origine)")
        if not v_final_score <= v_origine_score:
            pb.append("mode 3 : tension en charge pas plus basse que l'origine")
    return pb
