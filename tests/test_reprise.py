"""Arrêt brutal à n'importe quelle étape : journal lisible, essai en cours marqué instable à la reprise,
aucun réglage laissé actif."""

import json

import pytest

import gpu_tuner.simulation as simulation
from gpu_tuner.config import Options
from gpu_tuner.journal import RECUPERATION, Journal, lire_journal
from gpu_tuner.materiel.simulation import creer_carte
from gpu_tuner.modeles import Duree, Mode


class ArretBrutal(BaseException):
    """Comme un processus tué : rien ne l'intercepte dans le logiciel."""


def journal_cassant(apres: int):
    class JournalCassant(Journal):
        compte = 0

        def ecrire(self, type_, **donnees):
            JournalCassant.compte += 1
            if JournalCassant.compte == apres:
                ligne = json.dumps({"n": 0, "type": type_, **{k: str(v) for k, v in donnees.items()}})
                with open(self.chemin, "a", encoding="utf-8") as f:
                    f.write(ligne[: len(ligne) // 2])  # écriture coupée au milieu
                raise ArretBrutal()
            return super().ecrire(type_, **donnees)
    return JournalCassant


def nombre_ecritures(marque, mode, tmp_path):
    carte = creer_carte(marque, 21)
    simulation.rechercher_en_simulation(carte, tmp_path / "compte", Options(mode=mode, duree=Duree.RAPIDE))
    return len(lire_journal(tmp_path / "compte" / "essais.jsonl").entrees)


@pytest.mark.parametrize("mode", [Mode.OC, Mode.OC_UV, Mode.UV])
@pytest.mark.parametrize("marque", ["nvidia", "amd"])
def test_arret_brutal_a_chaque_etape(tmp_path, monkeypatch, marque, mode):
    total = nombre_ecritures(marque, mode, tmp_path)
    assert total > 20
    for apres in range(1, total + 1, max(1, total // 40)):
        dossier = tmp_path / f"arret{apres}"
        carte = creer_carte(marque, 21)
        monkeypatch.setattr(simulation, "Journal", journal_cassant(apres))
        with pytest.raises(ArretBrutal):
            simulation.rechercher_en_simulation(carte, dossier, Options(mode=mode, duree=Duree.RAPIDE))
        monkeypatch.setattr(simulation, "Journal", Journal)

        avant = lire_journal(dossier / "essais.jsonl")  # 1) le journal reste lisible
        assert avant.lignes_illisibles == 0
        ouverts = avant.essais_ouverts(avant.chaine_de_reprise()) if avant.recherche_en_cours() else []
        en_cours = ouverts[-1] if ouverts else None

        # 2) Le programme est relancé (la carte garde l'état laissé par le plantage du logiciel).
        res, session = simulation.rechercher_en_simulation(carte, dossier, Options(mode=mode, duree=Duree.RAPIDE))
        apres_reprise = lire_journal(dossier / "essais.jsonl")
        # Récupérations écrites par la reprise (une reprise interne au 1er lancement, après un redémarrage
        # simulé, a pu en écrire avant l'arrêt brutal).
        # Seule la première session relancée compte : un redémarrage simulé pendant cette 2e recherche en
        # ouvre d'autres, avec leurs propres récupérations.
        nouvelles = apres_reprise.entrees[len(avant.entrees):]
        debuts = [i for i, e in enumerate(nouvelles) if e["type"] == "debut_session"]
        premiere = nouvelles[: debuts[1]] if len(debuts) > 1 else nouvelles
        recup = [e for e in premiere if e["type"] == RECUPERATION]
        if en_cours is not None:
            assert any(r["essai"] == en_cours["essai"] and r["verdict"] == "instable" for r in recup), apres
            # Ce réglage n'est jamais retenu ni revalidé comme stable.
            cle = json.dumps(en_cours["reglage"], sort_keys=True)
            assert not any(e["type"] == "verdict" and e["verdict"] == "stable"
                           and json.dumps(e["reglage"], sort_keys=True) == cle
                           for e in apres_reprise.entrees[len(avant.entrees):])
        else:
            assert recup == []
        # 3) Aucun réglage laissé actif, et la recherche aboutit.
        assert carte.reglage == carte.origine, apres
        assert res.statut in ("valide", "aucun"), (apres, res.statut, res.motif)
