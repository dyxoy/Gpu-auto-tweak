"""Écriture atomique retentée quand Windows refuse le remplacement (fichier lu par l'autre processus)."""

import os

import pytest

from gpu_tuner import fichiers
from gpu_tuner.fichiers import ecrire_atomique


def test_ecriture_simple(tmp_path):
    chemin = tmp_path / "signal_de_vie"
    ecrire_atomique(chemin, "1")
    ecrire_atomique(chemin, "2")
    assert chemin.read_text(encoding="utf-8") == "2"
    assert list(tmp_path.iterdir()) == [chemin]  # aucun fichier temporaire laissé


def test_refus_passager_retente(tmp_path, monkeypatch):
    # Vu dans la CI Windows : « [WinError 5] Access is denied » quand le surveillant lit le fichier au même
    # instant. Deux refus puis le remplacement passe : l'écriture réussit sans erreur.
    vrai_replace = os.replace
    refus = iter([PermissionError(13, "Access is denied"), PermissionError(13, "Access is denied")])

    def replace(src, dst):
        erreur = next(refus, None)
        if erreur:
            raise erreur
        vrai_replace(src, dst)

    monkeypatch.setattr(fichiers.os, "replace", replace)
    monkeypatch.setattr(fichiers, "PAUSE_REMPLACEMENT_S", 0)
    chemin = tmp_path / "etat_carte.json"
    ecrire_atomique(chemin, "{}")
    assert chemin.read_text(encoding="utf-8") == "{}"


def test_refus_durable_remonte_et_nettoie(tmp_path, monkeypatch):
    def replace(src, dst):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(fichiers.os, "replace", replace)
    monkeypatch.setattr(fichiers, "PAUSE_REMPLACEMENT_S", 0)
    with pytest.raises(PermissionError):
        ecrire_atomique(tmp_path / "signal_de_vie", "1")
    assert list(tmp_path.iterdir()) == []


def test_le_signal_de_vie_passe_par_l_ecriture_retentee(tmp_path, monkeypatch):
    from gpu_tuner.securite import surveillant

    appels = []
    monkeypatch.setattr(surveillant, "ecrire_atomique", lambda chemin, texte: appels.append(chemin.name))
    surveillant.ecrire_signal(tmp_path)
    assert appels == [surveillant.FICHIER_SIGNAL]
