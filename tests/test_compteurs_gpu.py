"""Autres applications sur la carte (compteurs « GPU Engine », SPEC §9.3) : imitations, aucun vrai compteur."""

from __future__ import annotations

import ctypes
import time

from gpu_tuner.analyse.criteres import ResultatCharge, juger
from gpu_tuner.modeles import Marque, TypeCharge, Verdict
from gpu_tuner.systeme.compteurs_gpu import (
    PDH_FMT_COUNTERVALUE,
    PDH_FMT_COUNTERVALUE_ITEM_W,
    FilSuivi,
    SuiviGpu,
    par_processus,
)
from gpu_tuner.systeme.windows import PROCESSUS_ATTENDUS
from tests.test_systeme_windows import systeme

NOMS = {10: r"C:\Program Files\Google\Chrome\Application\chrome.exe", 20: r"C:\Windows\System32\dwm.exe",
        30: r"C:\Program Files\Geeks3D\FurMark2_x64\furmark.exe", 40: r"C:\Jeux\Discord.exe"}


def test_instances_par_processus():
    valeurs = [("pid_10_luid_0x00000000_0x0000D1B6_phys_0_eng_0_engtype_3D", 3.0),
               ("pid_10_luid_0x00000000_0x0000D1B6_phys_0_eng_3_engtype_VideoDecode", 40.0),
               ("pid_20_luid_0x00000000_0x0000D1B6_phys_0_eng_0_engtype_3D", 2.5),
               ("_Total", 99.0), ("pid_x_luid", 5.0), ("pid_30_luid_0x0_eng_0", float("nan"))]
    assert par_processus(valeurs) == {10: 40.0, 20: 2.5}  # moteur le plus chargé, comme le Gestionnaire


def suivi_avec(serie: list[dict[int, float]]) -> SuiviGpu:
    t = {"v": 0.0}
    it = iter(serie)
    s = SuiviGpu(lambda: next(it), NOMS.get, lambda: t["v"], exclus=PROCESSUS_ATTENDUS)
    for _ in serie:
        s.relever()
        t["v"] += 1.0
    return s


def test_plus_de_5_pourcent_pendant_plus_de_5_secondes():
    # Chrome à 20 % pendant 7 s ; Discord à 20 % mais coupé au bout de 3 s, puis 3 s : jamais 5 s d'affilée.
    serie = [{10: 20.0, 40: 20.0 if i not in (3, 4) else 0.0} for i in range(7)]
    assert suivi_avec(serie).consommateurs_depuis(0.0) == ["chrome.exe"]


def test_charge_faible_ou_breve_ignoree():
    assert suivi_avec([{10: 4.9}] * 20).consommateurs_depuis(0.0) == []  # sous le seuil
    assert suivi_avec([{10: 50.0}] * 5).consommateurs_depuis(0.0) == []  # 4 s seulement


def test_outils_de_test_et_affichage_de_windows_exclus():
    serie = [{20: 30.0, 30: 99.0} for _ in range(10)]
    assert suivi_avec(serie).consommateurs_depuis(0.0) == []
    assert "furmark*" in PROCESSUS_ATTENDUS and "supertuxkart" in PROCESSUS_ATTENDUS


def test_seulement_depuis_le_debut_du_test():
    serie = [{10: 20.0}] * 8 + [{}] * 8  # Chrome fermé avant le test suivant
    s = suivi_avec(serie)
    assert s.consommateurs_depuis(0.0) == ["chrome.exe"] and s.consommateurs_depuis(8.0) == []


def test_processus_disparu_ignore_et_compteur_muet_sans_arret():
    s = suivi_avec([{99: 50.0}] * 10)
    assert s.consommateurs_depuis(0.0) == []  # nom illisible : processus fermé entre-temps

    def panne():
        raise OSError("PdhCollectQueryData : code 0xC0000BC6")
    muet = SuiviGpu(panne, NOMS.get)
    muet.relever()
    assert muet.releves == [] and "PdhCollectQueryData" in muet.erreur


def test_fil_de_releves():
    s = SuiviGpu(lambda: {10: 1.0}, NOMS.get)
    fil = FilSuivi(s, periode_s=0.01)
    fil.demarrer()
    time.sleep(0.1)
    fil.arreter()
    n = len(s.releves)
    assert n >= 2
    time.sleep(0.05)
    assert len(s.releves) == n  # arrêté


def test_systeme_windows_suit_la_carte_pendant_la_recherche():
    serie = iter([{40: 30.0}] * 100)
    horloge = {"t": 1000.0}
    suivi = SuiviGpu(lambda: next(serie), NOMS.get, lambda: horloge["t"])
    s, _ = systeme(suivi=lambda: suivi, sorties={"powershell": "[]"})
    s.empecher_veille(True)  # début de la recherche : relevés en fond
    assert s._fil_suivi is not None
    s.empecher_veille(False)
    assert s._fil_suivi is None
    suivi.releves.clear()
    for _ in range(7):  # relevés imités (sans attendre le fil)
        suivi.relever()
        horloge["t"] += 1.0
    assert s.autre_processus_gpu_depuis(1000.0) and s.applications_ouvertes == ("Discord",)


def test_compteurs_absents_la_recherche_continue():
    def absent():
        raise OSError("pdh.dll introuvable")
    s, _ = systeme(suivi=absent)
    s.empecher_veille(True)
    assert s.suivi_gpu is None and "pdh.dll" in s.erreur_compteurs
    s.empecher_veille(False)


def test_message_non_concluant_nomme_l_application():
    c = ResultatCharge(TypeCharge.LEGERE, "FurMark 2", 300, termine=True, autre_processus=True,
                       autres_applications=("chrome",))
    j = juger(Marque.NVIDIA, [c], score_attendu=None, t=0.01, frequence_visee=None)
    assert j.verdict == Verdict.NON_CONCLUANT and any("chrome" in m and "utilisé la carte" in m for m in j.motifs)


def test_structures_pdh():
    assert ctypes.sizeof(PDH_FMT_COUNTERVALUE) == 16  # DWORD + union de 8 octets alignée
    assert ctypes.sizeof(PDH_FMT_COUNTERVALUE_ITEM_W) == ctypes.sizeof(ctypes.c_void_p) + 16


def test_le_programme_de_la_recherche_ne_se_gene_pas_lui_meme(monkeypatch):
    """Dans opti, la fenêtre s'appelle opti.exe : son nom n'est pas dans la liste des programmes attendus."""
    import os

    from gpu_tuner.systeme import compteurs_gpu

    monkeypatch.setattr(compteurs_gpu, "nom_processus_windows", lambda pid, k=None: r"C:\opti\opti.exe")
    assert compteurs_gpu.nom_autre_processus(os.getpid()) is None
    assert compteurs_gpu.nom_autre_processus(os.getpid() + 1) == r"C:\opti\opti.exe"
