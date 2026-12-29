"""Puce graphique du processeur : ce qui tourne dessus ne gêne pas les essais, sauf si la case d'« Options » le demande.

Fausse DXCore : de vraies tables de fonctions, appelées comme celles de Windows. Avec un vrai processeur : à tester sur
le PC.
"""

from __future__ import annotations

import ctypes
import json
import uuid
from types import SimpleNamespace

import pytest

from gpu_tuner.modeles import TypeCharge
from gpu_tuner.moteur import JeuAilleurs, Session
from gpu_tuner.systeme import puces_integrees
from gpu_tuner.systeme.compteurs_gpu import SuiviGpu, separer
from gpu_tuner.systeme.puces_integrees import Puce
from gpu_tuner.systeme.simule import SystemeSimule
from gpu_tuner.systeme.windows import PROCESSUS_ATTENDUS
from tests.test_accueil import app, fenetre  # noqa: F401
from tests.test_carte_fragile import chercher
from tests.test_systeme_windows import systeme

RTX, RYZEN, SECOURS = (0, 0xD1B6), (0, 0xE2C7), (0, 0xF000)
P = ctypes.c_void_p
JEU = "supertuxkart*"


class FausseDxcore:
    """Fabrique → liste → puces, chacune avec sa table de fonctions. ``rendus`` : objets rendus à Windows."""

    def __init__(self, puces: list[Puce], code: int = 0) -> None:
        self.puces, self.code = puces, code
        self.gardes: list = []
        self.ouverts = 0
        self.DXCoreCreateAdapterFactory = ctypes.CFUNCTYPE(ctypes.c_int32, P, P)(self._fabrique)

    def _objet(self, fonctions: dict, sortie: int) -> int:
        table = (P * 12)()
        rendre = ctypes.CFUNCTYPE(ctypes.c_uint32, P)(self._rendre)
        self.gardes += [table, rendre]
        for rang, (retour, types, f) in fonctions.items():
            appel = ctypes.CFUNCTYPE(retour, P, *types)(f)
            self.gardes.append(appel)
            table[rang] = ctypes.cast(appel, P)
        table[2] = ctypes.cast(rendre, P)
        objet = P(ctypes.addressof(table))
        self.gardes.append(objet)
        P.from_address(sortie).value = ctypes.addressof(objet)
        self.ouverts += 1
        return 0

    def _rendre(self, _soi) -> int:
        self.ouverts -= 1
        return 0

    @staticmethod
    def _est(adresse: int, guid: str) -> bool:
        return ctypes.string_at(adresse, 16) == uuid.UUID(guid).bytes_le

    def _fabrique(self, iid, sortie) -> int:
        if self.code:
            return self.code
        assert self._est(iid, puces_integrees.FABRIQUE)
        return self._objet({3: (ctypes.c_int32, [ctypes.c_uint32, P, P, P], self._liste)}, sortie)

    def _liste(self, _soi, nombre, filtre, iid, sortie) -> int:
        assert nombre == 1 and self._est(filtre, puces_integrees.GRAPHIQUE_D3D11)
        assert self._est(iid, puces_integrees.LISTE)
        return self._objet({3: (ctypes.c_int32, [ctypes.c_uint32, P, P], self._puce),
                            4: (ctypes.c_uint32, [], lambda _soi: len(self.puces))}, sortie)

    def _puce(self, _soi, i, iid, sortie) -> int:
        assert self._est(iid, puces_integrees.ADAPTATEUR)
        x = self.puces[i]

        def propriete(_soi, numero, taille, adresse) -> int:
            octets = {0: x.luid[1].to_bytes(4, "little") + x.luid[0].to_bytes(4, "little"),
                      11: bytes([x.materielle]), 12: bytes([x.integree])}[numero]
            assert taille == len(octets)
            ctypes.memmove(adresse, octets, taille)
            return 0
        return self._objet({6: (ctypes.c_int32, [ctypes.c_uint32, ctypes.c_size_t, P], propriete)}, sortie)


def test_puce_du_processeur_reconnue_et_objets_rendus():
    puces = [Puce(RTX, True, False), Puce(RYZEN, True, True), Puce(SECOURS, False, True)]
    d = FausseDxcore(puces)
    assert puces_integrees.lire(d) == puces and d.ouverts == 0
    assert puces_integrees.integrees(d) == {RYZEN}  # le rendu de secours de Windows n'est pas une puce


def test_dans_le_doute_aucune_puce():
    assert puces_integrees.integrees(FausseDxcore([Puce(RYZEN, True, True)])) == frozenset()  # sans carte dédiée
    assert puces_integrees.integrees(FausseDxcore([])) == frozenset()
    assert puces_integrees.integrees(FausseDxcore([], code=-2147467262)) == frozenset()  # Windows refuse
    assert puces_integrees.integrees(SimpleNamespace()) == frozenset()  # DXCore d'un vieux Windows


def instance(pid: int, luid: tuple[int, int], moteur: str = "3D") -> str:
    return f"pid_{pid}_luid_0x{luid[0]:08X}_0x{luid[1]:08X}_phys_0_eng_0_engtype_{moteur}"


def test_compteurs_separes_par_puce():
    valeurs = [(instance(10, RTX), 3.0), (instance(10, RYZEN, "VideoDecode"), 40.0), (instance(20, RYZEN), 9.0),
               ("pid_30_eng_0", 12.0)]  # puce illisible : comptée
    assert separer(valeurs, frozenset({RYZEN})) == ({10: 3.0, 30: 12.0}, {10: 40.0, 20: 9.0})
    assert separer(valeurs, frozenset()) == ({10: 40.0, 20: 9.0, 30: 12.0}, {})


NOMS = {10: r"C:\Program Files\Mozilla Firefox\firefox.exe", 50: r"C:\outils\supertuxkart.exe"}


def suivi(carte: dict[int, float], puce: dict[int, float], secondes: int = 10, compter: bool = False) -> SuiviGpu:
    t = {"v": 0.0}
    noms = dict(NOMS)
    s = SuiviGpu(lambda: dict(carte), noms.get, lambda: t["v"], exclus=PROCESSUS_ATTENDUS, a_cote=lambda: dict(puce),
                 compter_a_cote=compter)
    for _ in range(secondes):
        s.relever()
        t["v"] += 1.0
    noms.pop(50)  # le jeu est déjà fermé quand on se pose la question : Windows ne donne plus son nom
    return s


def test_video_sur_la_puce_ignoree_sauf_demande():
    assert suivi({10: 2.0}, {10: 40.0}).consommateurs_depuis(0.0) == []
    assert suivi({10: 2.0}, {10: 40.0}, compter=True).consommateurs_depuis(0.0) == ["firefox.exe"]
    assert suivi({10: 40.0}, {10: 2.0}).consommateurs_depuis(0.0) == ["firefox.exe"]  # sur la carte : gêne toujours


@pytest.mark.parametrize("carte,puce,ailleurs", [
    ({}, {50: 95.0}, True),
    ({50: 80.0}, {50: 15.0}, False),  # rendu par la carte, seulement affiché par la puce
    ({50: 80.0}, {}, False),
    ({}, {50: 4.0}, False),
    ({}, {10: 95.0}, False),  # une vidéo, pas le jeu
])
def test_jeu_ouvert_sur_la_puce(carte, puce, ailleurs):
    s = suivi(carte, puce)
    assert s.surtout_a_cote_depuis(0.0, JEU) is ailleurs
    assert not s.surtout_a_cote_depuis(100.0, JEU)  # seulement depuis le début de l'essai


def test_systeme_windows_relit_le_choix_a_chaque_recherche():
    s = SuiviGpu(lambda: {}, NOMS.get, lambda: 1000.0, a_cote=lambda: {50: 90.0})
    vus = []
    s.reconnaitre = lambda: vus.append(1)
    w, _ = systeme(suivi=lambda: s, sorties={"powershell": "[]"})
    assert not w.jeu_sur_puce_integree_depuis(0.0)  # aucun relevé encore
    for choix in (False, True):
        w.compter_puce_integree = choix
        w.empecher_veille(True)
        w.empecher_veille(False)
        assert s.compter_a_cote is choix
    assert len(vus) == 2
    s.releves.clear()
    s.relever()
    assert w.jeu_sur_puce_integree_depuis(0.0)


def test_jeu_sur_la_puce_ecarte_avec_la_bonne_raison(tmp_path, monkeypatch):
    monkeypatch.setattr(SystemeSimule, "jeu_sur_puce_integree_depuis", lambda self, t: True)
    _, res, _ = chercher(tmp_path, "nvidia", 3, 0.0)
    assert res.statut == "valide" and not res.charge_de_jeu
    assert any("puce graphique du processeur" in a and "sans lui" in a for a in res.avertissements)


def test_jeu_passe_sur_la_puce_pendant_le_test_long(tmp_path, monkeypatch):
    """Écran débranché en route : l'essai ne prouve rien, la recherche se met en pause et rien n'accuse le réglage."""
    vus = []
    monkeypatch.setattr(SystemeSimule, "jeu_sur_puce_integree_depuis", lambda self, t: vus.append(t) or len(vus) > 1)
    _, res, s = chercher(tmp_path, "nvidia", 3, 0.0)
    assert res.statut == "pause" and "puce graphique du processeur" in res.motif
    lignes = [json.loads(x) for x in (tmp_path / "essais.jsonl").read_text(encoding="utf-8").splitlines()]
    dernier = [e for e in lignes if e.get("phase") == "validation" and "verdict" in e][-1]
    assert dernier["verdict"] == "non concluant" and dernier["environnement"]
    assert s.pilote.lire_reglage() == s.origine


def test_plantage_note_par_windows_accuse_quand_meme(tmp_path, monkeypatch):
    monkeypatch.setattr(SystemeSimule, "jeu_sur_puce_integree_depuis", lambda self, t: True)
    carte, _, s = chercher(tmp_path, "nvidia", 3, 0.0)
    from gpu_tuner.outils.simules import banc_simule

    s.banc = banc_simule(carte)
    with pytest.raises(JeuAilleurs):
        s.executer_charge(TypeCharge.JEU, 60)
    monkeypatch.setattr(Session, "_evenements", lambda self, t: ["plantage du pilote"])
    assert s.executer_charge(TypeCharge.JEU, 60).evenements == ["plantage du pilote"]


def test_case_de_l_onglet_options(tmp_path, app):  # noqa: F811
    f, _ = fenetre(tmp_path)
    assert not f.case_puce.isChecked() and not puces_integrees.compter(f.dossier)
    f.case_puce.click()
    assert puces_integrees.compter(f.dossier)
    f._construire()  # la langue change : le choix reste
    assert f.case_puce.isChecked()
    f.case_puce.click()
    assert not puces_integrees.compter(f.dossier)
    (f.dossier / puces_integrees.FICHIER_OPTIONS).write_text("{abîmé", encoding="utf-8")
    assert not puces_integrees.compter(f.dossier)


def test_disque_plein_la_case_dit_vrai(tmp_path, app, monkeypatch):  # noqa: F811
    f, _ = fenetre(tmp_path)

    def plein(*_):
        raise OSError("disque plein")
    monkeypatch.setattr(puces_integrees, "ecrire_json", plein)
    f.case_puce.click()
    assert not f.case_puce.isChecked()
