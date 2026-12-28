"""Règles de sécurité du 28/12/2026 : température, outils de test, surveillance, avertissement avant la première recherche."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from gpu_tuner import config, resultats
from gpu_tuner.installation import automatique
from gpu_tuner.interface import cli
from gpu_tuner.interface import materiel as reel
from gpu_tuner.materiel.nvidia_nvml import PiloteNvml
from gpu_tuner.materiel.simulation import creer_scenario
from gpu_tuner.materiel.simulation.nvml_simule import NvmlSimule
from gpu_tuner.modeles import Mode
from gpu_tuner.outils import processus
from gpu_tuner.securite.surveillant import SurveillantAbsent
from tests.test_recherche_reelle import arguments, lancer, preparer
from tests.test_systeme_windows import systeme


# ---------------------------------------------------------------- température
@pytest.mark.parametrize("voulue,constructeur,seuil", [(83.0, None, 83.0), (95.0, None, 83.0), (95.0, 90, 83.0),
                                                       (83.0, 78, 78.0), (70.0, 78, 70.0)])
def test_temperature_la_plus_basse(voulue, constructeur, seuil):
    assert config.seuil_gpu(config.Temperatures(gpu=voulue), constructeur) == seuil


class NvmlAvecLimite(NvmlSimule):
    NVML_TEMPERATURE_THRESHOLD_GPU_MAX = 3
    limite: object = 78

    def nvmlDeviceGetTemperatureThreshold(self, h, quoi):  # noqa: N802
        assert quoi == 3
        if isinstance(self.limite, Exception):
            raise self.limite
        return self.limite


@pytest.mark.parametrize("limite,lue", [(78, 78), (0, None), (255, None), (RuntimeError("non pris en charge"), None)])
def test_limite_du_constructeur_lue(limite, lue):
    n = NvmlAvecLimite([creer_scenario("nvidia-rtx50", 1)])
    n.limite = limite
    assert PiloteNvml(n, 0).capacites().limite_temp_gpu == lue


def test_surveillant_et_recherche_suivent_la_limite_du_constructeur(tmp_path, monkeypatch):
    carte, outils, m = preparer(tmp_path)
    m.nvml = NvmlAvecLimite([carte])
    limites = []

    class Lien:
        def __init__(self, dossier, temp_max):
            limites.append(temp_max)

        def demarrer(self):
            raise SurveillantAbsent("pas de surveillant")

    monkeypatch.setattr(reel, "LienSurveillant", Lien)
    argv = [x for x in arguments(outils, "--temp-max-gpu", "95") if x != "--sans-surveillant"]
    assert lancer(tmp_path, m, argv) == 6 and limites == [78] and not carte.appels_ecriture


# ---------------------------------------------------------------- surveillance
def test_sans_surveillant_jamais_ecoute_sur_la_vraie_carte(tmp_path, monkeypatch):
    carte, outils, m = preparer(tmp_path)
    nvml, m.nvml = m.nvml, None  # la carte est ouverte par le vrai chemin, comme sur le PC
    monkeypatch.setattr(reel.ouverture, "importer", lambda: (nvml, None))

    class Lien:
        def __init__(self, *a, **k):
            pass

        def demarrer(self):
            raise SurveillantAbsent("pas de surveillant")

    monkeypatch.setattr(reel, "LienSurveillant", Lien)
    assert "--sans-surveillant" in arguments(outils)
    assert lancer(tmp_path, m, arguments(outils)) == 6 and not carte.appels_ecriture


# ---------------------------------------------------------------- plantage du pilote
@pytest.mark.parametrize("sortie,attendu", [
    ("[]", False), ("", None), ('[{"ProviderName":"Display","Id":4101}]', True),
    ('{"ProviderName":"nvlddmkm","Id":153}', True), ('[{"ProviderName":"nvlddmkm","Id":14}]', False),
    ('[{"ProviderName":"disk","Id":153}]', False)])
def test_plantage_du_pilote_dans_le_journal_de_windows(sortie, attendu):
    s, appels = systeme(sorties={"powershell": sortie}, maintenant=5000.0)
    assert s.plantage_pilote_depuis(3600) is attendu
    assert "AddSeconds(-3602); Id = 4101, 153 }" in appels[-1][-1]
    s.plantage_pilote_depuis(None)  # ancien profil, sans l'heure
    assert f"AddSeconds(-{30 * 86400 + 2})" in appels[-1][-1]


# ---------------------------------------------------------------- outils de test
def test_outils_telecharges_dans_le_dossier_protege(tmp_path, monkeypatch):
    recherches = tmp_path / "utilisateur" / "materiel"
    assert automatique.dossier_telecharges(recherches) == recherches.parent / "outils_externes"
    monkeypatch.setattr(automatique, "EDITION_PUBLIEE", True)
    monkeypatch.setattr(automatique, "dossier_programme", lambda: tmp_path / "Program Files" / "gpu-tuner")
    assert automatique.dossier_telecharges(recherches) == tmp_path / "Program Files" / "gpu-tuner" / "outils_externes"


def test_desinstallation_efface_les_outils_des_deux_endroits(tmp_path, monkeypatch, capsys):
    base, app = tmp_path / "base", tmp_path / "app"
    monkeypatch.setattr(automatique, "EDITION_PUBLIEE", True)
    monkeypatch.setattr(automatique, "dossier_programme", lambda: app)
    for d in (base, app):
        (d / "outils_externes").mkdir(parents=True)
    (app / "outils_externes" / "installes.json").write_text('["blender-benchmark"]', encoding="utf-8")
    (app / "gpu-tuner.exe").write_bytes(b"x")
    assert cli.main(["--dossier", str(base), "desinstallation"]) == 0
    assert not (base / "outils_externes").exists() and not (app / "outils_externes").exists()
    assert (app / "gpu-tuner.exe").exists() and "blender-benchmark" in capsys.readouterr().out


def test_blender_telecharge_a_cote_de_son_lanceur(tmp_path):
    env = processus.environnement(str(tmp_path / "benchmark-launcher-cli.exe"))
    assert env is not None and Path(env["LOCALAPPDATA"]) == tmp_path / "cache" and (tmp_path / "cache").is_dir()
    assert {k: v for k, v in env.items() if k != "LOCALAPPDATA"} == {
        k: v for k, v in os.environ.items() if k != "LOCALAPPDATA"}
    assert processus.environnement(str(tmp_path / "furmark.exe")) is None


# ---------------------------------------------------------------- avertissement
@pytest.fixture
def app():
    from PySide6 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_avertissement_avant_la_premiere_recherche_seulement(app, tmp_path):
    from gpu_tuner.interface.accueil import AVERTISSEMENT_LU, FenetreAccueil
    from gpu_tuner.interface.cartes import CarteReelle

    _, outils, m = preparer(tmp_path)
    dossier = tmp_path / "donnees" / "materiel"
    dossier.mkdir(parents=True)
    vus: list[str] = []
    accepte = [False]

    def confirmer(texte):
        vus.append(texte)
        return accepte[0] and "garantie" in texte  # l'avertissement seulement : la recherche elle-même n'est pas lancée

    f = FenetreAccueil(dossier, confirmer=confirmer, choisir=lambda t, x, o: None, informer=lambda t, x: None,
                       carte=CarteReelle(dossier, materiel=m, outils=lambda d, a: {}), taches=lambda a: 0)
    f.lancer(Mode.OC)  # refusé : la durée n'est même pas demandée, et la question sera reposée
    assert len(vus) == 1 and "5 fois au plus" in vus[0] and not (dossier / AVERTISSEMENT_LU).exists()
    accepte[0] = True
    f.lancer(Mode.OC)
    assert len(vus) == 3 and "garantie" in vus[1] and "Durée estimée" in vus[2]
    f.lancer(Mode.OC)
    assert len(vus) == 4 and "Durée estimée" in vus[3]  # une seule fois
    assert f.fil is None
    f.close()


# ---------------------------------------------------------------- promesses
def test_aucun_pourcentage_annonce_d_avance():
    assert not [x for effets in resultats.EFFETS.values() for x in effets if "%" in x]
    for fichier in (Path(__file__).parents[1] / "donnees" / "langues").glob("*.json"):
        textes = json.loads(fichier.read_text(encoding="utf-8"))
        assert not [textes[x] for effets in resultats.EFFETS.values() for x in effets if "%" in textes[x]], fichier.name
