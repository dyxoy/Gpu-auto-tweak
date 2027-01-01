"""Point le plus chaud de la puce, et remarque sur la pâte thermique (demande de l'utilisateur, 01/01/2027).

Windows, PawnIO et la carte sont imités. La vraie lecture : à tester sur le PC."""

from __future__ import annotations

import ctypes
import hashlib
import struct
from types import SimpleNamespace

import pytest

from gpu_tuner import pate_thermique, resultats
from gpu_tuner.config import Options
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel import point_chaud as pc
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_carte, creer_scenario, pilote_pour
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Duree, Mode
from gpu_tuner.moteur import Reference
from gpu_tuner.rapport.rapport import construire
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_accueil import app  # noqa: F401

RAPIDE = Options(mode=Mode.UV, duree=Duree.RAPIDE)


def sonde(t: float, valide: bool = True) -> int:
    return round(t * 256) | (pc.VALIDE if valide else 0)


class Noyau:
    """Les fonctions de kernel32 utilisées, et le pilote PawnIO derrière."""

    def __init__(self, sondes=(), present=True, module=1, lecture=1, mutex=0x77, attente=0) -> None:
        self.appels: list = []
        self.sondes, self.present, self.module, self.lecture = sondes, present, module, lecture
        self.mutex, self.attente = mutex, attente

    def CreateFileW(self, nom, *_):  # noqa: N802
        self.appels.append(("ouvrir", nom))
        return 0x55 if self.present else ctypes.c_void_p(-1).value

    def DeviceIoControl(self, h, code, entree, taille, sortie, taille_sortie, recu, _):  # noqa: N802
        assert h == 0x55 and len(entree) == taille
        if code == pc.CHARGER:
            self.appels.append(("module", bytes(entree)))
            return self.module
        assert code == pc.EXECUTER and taille_sortie == 48
        self.appels.append(("lire", *struct.unpack("<32s3q", bytes(entree))))
        for i, v in enumerate(self.sondes):
            sortie[i] = v
        recu._obj.value = 8 * len(self.sondes)
        return self.lecture

    def OpenMutexW(self, *_):  # noqa: N802
        return 0

    def CreateMutexW(self, *a):  # noqa: N802
        assert a[2] == pc.MUTEX_PCI
        return self.mutex

    def WaitForSingleObject(self, h, ms):  # noqa: N802
        return self.attente

    def ReleaseMutex(self, h):  # noqa: N802
        self.appels.append(("rendu", h))

    def CloseHandle(self, h):  # noqa: N802
        self.appels.append(("fermer", h))


SONDES = (sonde(71.5), sonde(88.25), sonde(300 / 256), sonde(120, valide=False), 0, sonde(64))


# ---------------------------------------------------------------- RTX 50 : PawnIO
def test_codes_de_pawnio():
    # Ceux de PawnIo.cs (LibreHardwareMonitor) : DEVICE_TYPE | (fonction << 2)
    assert (pc.CHARGER, pc.EXECUTER) == (0xA1B22084, 0xA1B22104)


def test_la_plus_chaude_des_sondes_valables():
    k = Noyau(SONDES)
    lecteur = pc.LecteurPawnio(k, b"module signe")
    assert lecteur.lire(1, 0) == 88.25
    assert k.appels[0] == ("ouvrir", r"\\?\GLOBALROOT\Device\PawnIO") and k.appels[1] == ("module", b"module signe")
    _, nom, bus, appareil, fonction = k.appels[2]
    assert nom.rstrip(b"\0") == b"ioctl_read_thermal_registers" and (bus, appareil, fonction) == (1, 0, 0)
    assert k.appels[3:] == [("rendu", 0x77), ("fermer", 0x77)]
    lecteur.fermer()
    lecteur.fermer()
    assert k.appels[5:] == [("fermer", 0x55)]


def test_pawnio_absent_ou_module_refuse():
    with pytest.raises(pc.PawnioAbsent):
        pc.LecteurPawnio(Noyau(present=False), b"m")
    k = Noyau(module=0)
    with pytest.raises(RuntimeError, match="module refusé"):
        pc.LecteurPawnio(k, b"m")
    assert k.appels[-1] == ("fermer", 0x55)


@pytest.mark.parametrize("panne", [
    {"lecture": 0, "sondes": SONDES}, {"sondes": SONDES[:3]}, {"sondes": (0,) * 6}, {"sondes": (sonde(200),) * 6},
    {"sondes": SONDES, "attente": 0x102}, {"sondes": SONDES, "mutex": 0}])
def test_lecture_impossible(panne):
    k = Noyau(**panne)
    with pytest.raises(RuntimeError):
        pc.LecteurPawnio(k, b"m").lire(1, 0)
    # L'accès partagé est toujours rendu s'il a été pris, et jamais s'il ne l'a pas été.
    assert (("rendu", 0x77) in k.appels) == (panne.get("attente", 0) == 0 and panne.get("mutex") != 0)


def test_acces_laisse_par_un_programme_mort():
    assert pc.LecteurPawnio(Noyau(SONDES, attente=0x80), b"m").lire(1, 0) == 88.25


def test_module_fourni():
    """Le module signé, tel que publié : PawnIO refuserait le moindre changement."""
    brut = pc.MODULE.read_bytes()
    assert hashlib.sha256(brut).hexdigest() == "2a51262b7215bf3ea82c0f507bc4af50243141f82542dfe611a885c71ce2629a"
    assert pc.LIRE_TEMPERATURES in brut and b"write" not in brut  # il ne sait que lire


# ---------------------------------------------------------------- RTX 20, 30 et 40
class Nvapi:
    """`LecteurTensionNvapi` imité : une carte à `n` sondes."""

    _poignees = (ctypes.c_void_p * 64)(0x99)

    def __init__(self, n=10, chaud=81.5) -> None:
        self.n, self.chaud, self.masques = n, chaud, []

    def _fonction(self, identifiant, *_):
        assert identifiant == pc.CAPTEURS

        def lire(poignee, adresse):
            assert poignee == 0x99
            version, masque = struct.unpack("<II", ctypes.string_at(adresse, 8))
            assert version == 0x200A8
            self.masques.append(masque)
            if masque >> self.n:
                return -5
            ctypes.memmove(adresse + 40, struct.pack("<2i", 60 * 256, round(self.chaud * 256)), 8)
            return 0
        return lire


def test_rtx_20_a_40():
    n = Nvapi()
    lecteur = pc.LecteurNvapi(n)
    assert lecteur.masque == (1 << 10) - 1 and lecteur.lire() == 81.5 and n.masques[-1] == lecteur.masque
    n.chaud = 0.0
    with pytest.raises(RuntimeError):
        lecteur.lire()
    with pytest.raises(RuntimeError):
        pc.LecteurNvapi(Nvapi(n=0))


@pytest.mark.parametrize("arch, cartes, attendu", [
    (10, 1, (70.0, "")), (10, 2, (70.0, "")), (8, 1, (80.0, "")), (6, 1, (80.0, "")), (8, 2, (None, pc.ILLISIBLE)),
    (9, 1, (None, pc.ILLISIBLE)), (4, 1, (None, pc.ILLISIBLE)), (11, 1, (None, pc.ILLISIBLE))])
def test_la_bonne_methode_pour_chaque_carte(arch, cartes, attendu):
    p = pc.PointChaud(pawnio=lambda: SimpleNamespace(lire=lambda bus, appareil: 70.0 if (bus, appareil) == (3, 0) else 0),
                      nvapi=lambda: SimpleNamespace(lire=lambda: 80.0))
    if arch == 9:  # Hopper : pas une carte de jeu ; sa lecture n'a jamais été décrite
        p._lecture_nvapi = lambda: pytest.fail("jamais lue")
    lire, empeche = p.pour(arch, 3, 0, cartes)
    assert (lire and lire(), empeche) == attendu


def test_un_seul_lecteur_et_pannes():
    ouverts = []
    p = pc.PointChaud(pawnio=lambda: ouverts.append(1) or SimpleNamespace(lire=lambda *_: 70.0))
    p.pour(10, 1, 0, 1)
    p.pour(10, 1, 0, 1)
    assert ouverts == [1]

    def leve(e):
        def f():
            raise e
        return f
    assert pc.PointChaud(pawnio=leve(pc.PawnioAbsent())).pour(10, 1, 0, 1) == (None, pc.PAWNIO_ABSENT)
    assert pc.PointChaud(pawnio=leve(OSError())).pour(10, 1, 0, 1) == (None, pc.ILLISIBLE)
    assert pc.PointChaud(nvapi=leve(OSError())).pour(8, 1, 0, 1) == (None, pc.ILLISIBLE)


# ---------------------------------------------------------------- pilote et moteur
def test_dans_les_capteurs_de_la_carte():
    carte = creer_scenario("nvidia-rtx50")
    lu = [55.0]

    def lire():
        if lu[0] is None:
            raise RuntimeError("occupé")
        return lu[0]
    p = PiloteNvml(NvmlSimule([carte]), 0, points_chauds=SimpleNamespace(
        pour=lambda *a: (lire, "") if a == (10, 1, 0, 1) else pytest.fail(str(a))))
    assert p.capacites().temp_point_chaud_lisible and p.capacites().point_chaud_indicatif
    assert p.capteurs(0.0).temp_point_chaud == 55.0
    lu[0] = None  # une lecture ratée ne rend pas la carte muette
    assert p.capteurs(0.0).temp_point_chaud is None and p.capteurs(0.0).temp_gpu is not None
    absent = PiloteNvml(NvmlSimule([carte]), 0, points_chauds=SimpleNamespace(pour=lambda *_: (None, pc.PAWNIO_ABSENT)))
    assert absent.capacites().point_chaud_empeche == pc.PAWNIO_ABSENT and absent.capteurs(0.0).temp_point_chaud is None
    assert not absent.capacites().temp_point_chaud_lisible


@pytest.mark.parametrize("marque", ["nvidia", "amd"])
@pytest.mark.parametrize("ecart, remarque", [(14, False), (29, False), (36, True)])
def test_remarque_a_la_fin_d_une_recherche(tmp_path, marque, ecart, remarque):
    carte = creer_carte(marque, 2, ecart_point_chaud=ecart, proba_redemarrage=0.0, t_amb=5.0)
    res, _ = rechercher_en_simulation(carte, tmp_path, RAPIDE)
    assert res.statut == "valide" and abs(res.reference.ecart_point_chaud - ecart) <= 1
    texte = resultats.texte_fin(tmp_path, res)
    assert ("pâte thermique" in texte) == remarque
    assert any("pâte thermique" in a for a in construire(res)["avertissements"]) == remarque
    notee = pate_thermique.notee(tmp_path, res.info.carte())
    assert bool(notee) == remarque and ("36\u00a0°C de plus" in notee) == remarque
    assert pate_thermique.notee(tmp_path, "une autre carte") == ""


def test_amd_trop_chaud_des_l_origine_dit_pourquoi(tmp_path):
    """AMD donne ce point officiellement : au-delà de 100 °C, la recherche s'arrête, et la pâte est une bonne piste."""
    carte = creer_carte("amd", 2, ecart_point_chaud=36)
    res, _ = rechercher_en_simulation(carte, tmp_path, RAPIDE)
    assert res.statut == "arret" and "point chaud" in res.motif and "pâte thermique" in res.motif
    assert res.origine_remise and pate_thermique.notee(tmp_path, res.info.carte())


def test_nvidia_ne_s_arrete_jamais_a_cause_de_lui(tmp_path):
    """Mesure non officielle, sans limite connue : elle prévient, et la recherche trouve le même réglage."""
    finals = [rechercher_en_simulation(creer_carte("nvidia", 2, proba_redemarrage=0.0, **k), tmp_path / str(i), RAPIDE)[0].final
              for i, k in enumerate(({}, {"ecart_point_chaud": 60}))]
    assert finals[0] is not None and finals[0] == finals[1]


def test_efface_quand_l_ecart_redevient_normal(tmp_path):
    pate_thermique.noter(tmp_path, "c", 100.0, 40.0)
    assert pate_thermique.notee(tmp_path, "c")
    pate_thermique.noter(tmp_path, "c", 80.0, 12.0)  # pâte changée, nouvelle recherche
    assert pate_thermique.notee(tmp_path, "c") == "" and not (tmp_path / pate_thermique.FICHIER).exists()
    pate_thermique.oublier(tmp_path)
    for abime in ("{", "[]", '{"carte": "c", "chaud": "x", "ecart": 40}', '{"carte": "c"}'):
        (tmp_path / pate_thermique.FICHIER).write_text(abime, encoding="utf-8")
        assert pate_thermique.notee(tmp_path, "c") == ""


def test_reprise_la_remarque_reste(tmp_path):
    carte, sessions = creer_carte("nvidia", 2, ecart_point_chaud=36, proba_redemarrage=0.0), []

    def pause(evt, _):
        if evt == "verdict":
            sessions[-1].pause_demandee = True
    rechercher_en_simulation(carte, tmp_path, RAPIDE, sur_session=sessions.append, observateur=pause)
    ref = lire_journal(tmp_path / "essais.jsonl").du_type("reference")[-1]["reference"]
    assert Reference.depuis_journal(ref).ecart_point_chaud > 30
    res, _ = rechercher_en_simulation(carte, tmp_path, RAPIDE, reprise=True)
    assert sum("pâte thermique" in a for a in res.avertissements) == 1


# ---------------------------------------------------------------- fenêtre
def fenetre(tmp_path):
    from gpu_tuner.interface.accueil import FenetreAccueil

    f = FenetreAccueil(tmp_path, confirmer=lambda t: True, informer=lambda t, x: None)
    f.show()
    return f


def test_remarque_a_l_accueil_jusqu_a_j_ai_compris(app, tmp_path):  # noqa: F811
    f = fenetre(tmp_path)
    assert not f.remarque_pate.isVisible()
    pate_thermique.noter(f.dossier, f._identifier().carte(), 104.0, 38.0)
    f.afficher_accueil()
    assert f.remarque_pate.isVisible() and "104\u00a0°C" in f.remarque_pate.texte.text()
    f.remarque_pate.b_compris.click()
    f.afficher_accueil()
    assert not f.remarque_pate.isVisible()
    f.close()


def test_onglet_des_ventilateurs(app, tmp_path, monkeypatch):  # noqa: F811
    f = fenetre(tmp_path)
    ecart = [12.0]

    def pilote(action):
        carte = creer_scenario("nvidia-rtx50")
        carte.params["ecart_point_chaud"] = ecart[0] / 0.3  # au repos, l'imitation n'en donne que 30 %
        return action(pilote_pour(carte))
    monkeypatch.setattr(f.carte, "avec_pilote", pilote)
    page = f.page_ventilateurs
    f.onglets.setCurrentWidget(f._defil[page])
    assert page.point_chaud.text() == "Point le plus chaud de la puce : 47\u00a0°C" and not page.pate.isVisible()
    ecart[0] = 34.0
    for _ in range(4):
        page._relever()
    assert not page.pate.isVisible()  # un pic ne suffit pas
    page._relever()
    assert page.pate.isVisible() and "pâte thermique" in page.pate.text()
    f.close()


@pytest.mark.parametrize("empeche, texte, bouton", [
    (pc.PAWNIO_ABSENT, "PawnIO", True), (pc.ILLISIBLE, "n'a pas donné", False), ("", "", False)])
def test_panneau_des_options(app, tmp_path, monkeypatch, empeche, texte, bouton):  # noqa: F811
    adresses = []
    f = fenetre(tmp_path)
    monkeypatch.setattr(f, "_ouvrir_adresse", adresses.append)
    p = f.panneau_point_chaud
    f.onglets.setCurrentWidget(f._defil[f.page_options])
    assert p.isVisible() and "En ce moment" in p.etat.text() and not p.b_site.isVisible()
    monkeypatch.setattr(f.carte, "avec_pilote", lambda action: action(PiloteNvml(
        NvmlSimule([creer_scenario("nvidia-rtx50")]), 0, points_chauds=SimpleNamespace(pour=lambda *_: (None, empeche)))))
    p.afficher()
    assert p.isVisible() == bool(texte) and texte in p.etat.text() and p.b_site.isVisible() == bouton
    if bouton:
        p.b_site.click()
        assert adresses == ["https://pawnio.eu/"]
    f.close()
