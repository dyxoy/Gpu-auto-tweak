"""Une recherche qui s'arrête toute seule au milieu (vu sur le PC de l'utilisateur avec la v0.1.0) : boutons gris, plus de
benchmark, et rien dans « Mes résultats » alors que des réglages stables étaient trouvés. Ils restent proposés, avec la
raison de l'arrêt ; une recherche figée le dit et la fenêtre se ferme. Cartes simulées : à tester sur le PC."""

from __future__ import annotations

import json

import pytest

from gpu_tuner import resultats
from gpu_tuner.config import Options
from gpu_tuner.journal import lire_journal
from gpu_tuner.materiel.simulation import creer_carte, pilote_pour
from gpu_tuner.modeles import Duree, Mode, Reglage
from gpu_tuner.moteur import ArretSecurite
from gpu_tuner.simulation import rechercher_en_simulation
from tests.test_avancee_gardee import app, attendre, ouvrir, ralentir  # noqa: F401 (fixtures)
from tests.test_chasse_interface import textes

OC = Options(mode=Mode.OC, duree=Duree.RAPIDE)
POURQUOI = "le pilote refuse tout"


def au_verdict(n, action):
    """`action(session)` juste après le n-ième verdict."""
    def sur_session(s):
        avant, vus = s.observateur, []

        def obs(type_, donnee):
            avant(type_, donnee)
            if type_ == "verdict":
                vus.append(1)
                if len(vus) == n:
                    action(s)
        s.observateur = obs
    return sur_session


def arret(_s):
    raise ArretSecurite(POURQUOI)


def demande(s):
    s.arret_urgence = True


def validation_impossible(s):
    s.valider_final = lambda *a, **k: (None, None)


def pilote_maj(s):
    s.pilote.version_pilote = lambda: "999.99"


@pytest.mark.parametrize("action, statut, raison", [
    (arret, "arret", POURQUOI), (demande, "arret", ""), (pilote_maj, "pilote_change", "Le pilote a changé"),
    (validation_impossible, "aucun", "Aucun réglage meilleur")])
def test_ce_qui_est_trouve_reste_applicable(tmp_path, action, statut, raison):
    carte = creer_carte("nvidia", 2)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC, sur_session=au_verdict(4, action))
    assert res.statut == statut and res.origine_remise and carte.reglage == carte.origine, res.motif
    assert resultats.recherche_en_pause(tmp_path) is None  # finie : rien à reprendre
    info = pilote_pour(carte).identifier()
    p = resultats.recherche_a_montrer(tmp_path, info)
    assert p is not None and p.trouve is not None and not p.reprenable
    assert p.raison.startswith(raison) and bool(p.raison) == bool(raison)
    instables = [e.reglage for e in res.historique if e.verdict.value == "instable"]
    assert p.meilleur not in instables
    texte = resultats.texte_fin(tmp_path, res)
    assert res.motif in texte and "Appliquer ce qui est déjà trouvé" in texte

    ok, motif = resultats.appliquer_personnalise(pilote_pour(carte), tmp_path, p.meilleur.en_dict())
    assert ok and Reglage(carte.reglage) == p.meilleur, motif


def test_rien_trouve_rien_propose(tmp_path):
    carte = creer_carte("nvidia", 2)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC, sur_session=au_verdict(1, arret))
    if resultats.avancee_recherche(tmp_path, coupee=True).trouve is None:
        assert resultats.recherche_sans_validation(tmp_path) is None
        assert "déjà trouvé" not in resultats.texte_fin(tmp_path, res)
    assert resultats.recherche_sans_validation(tmp_path / "vide") is None


def test_recherche_reussie_ou_revalidee_sans_panneau(tmp_path):
    carte = creer_carte("nvidia", 2)
    res, _ = rechercher_en_simulation(carte, tmp_path, OC)
    assert res.statut == "valide" and resultats.recherche_sans_validation(tmp_path) is None


def test_pilote_mis_a_jour_pendant_une_pause(tmp_path):
    """Windows Update installe un pilote pendant la pause : plus de reprise possible, mais rien n'est perdu."""
    carte = creer_carte("nvidia", 2)
    rechercher_en_simulation(carte, tmp_path, OC,
                             sur_session=au_verdict(4, lambda s: setattr(s, "pause_demandee", True)))
    avant = pilote_pour(carte).identifier()
    p = resultats.recherche_a_montrer(tmp_path, avant)
    assert p.reprenable and p.raison == ""  # pause voulue : rien à expliquer
    carte.pilote_version = "999.99"
    p = resultats.recherche_a_montrer(tmp_path, pilote_pour(carte).identifier())
    assert not p.reprenable and avant.pilote_version in p.raison and "999.99" in p.raison
    assert resultats.appliquer_personnalise(pilote_pour(carte), tmp_path, p.meilleur.en_dict())[0]
    autre = creer_carte("nvidia", 7)
    if autre.nom != carte.nom or autre.pci_id != carte.pci_id:
        assert resultats.recherche_a_montrer(tmp_path, pilote_pour(autre).identifier()) is None


def test_journal_de_la_v0_1_0(tmp_path):
    """Écrit sans `raison_visible` : la recherche perdue avec la v0.1.0 réapparaît."""
    carte = creer_carte("nvidia", 2)
    rechercher_en_simulation(carte, tmp_path, OC, sur_session=au_verdict(4, arret))
    chemin = tmp_path / "essais.jsonl"
    lignes = [json.loads(x) for x in chemin.read_text(encoding="utf-8").splitlines()]
    for e in lignes:
        e.pop("raison_visible", None)
    chemin.write_text("".join(json.dumps(e) + "\n" for e in lignes), encoding="utf-8")
    p = resultats.recherche_a_montrer(tmp_path, pilote_pour(carte).identifier())
    assert p.trouve is not None and p.raison == POURQUOI


def test_plafond_perdu_une_fois(tmp_path):
    """Pilote redémarré en plein essai : son plafond oublié arrêtait toute la recherche. L'essai est refait."""
    carte = creer_carte("nvidia", 2)
    oubli = au_verdict(3, lambda s: setattr(carte.pannes, "verrou_sans_effet", True))
    retour = au_verdict(4, lambda s: setattr(carte.pannes, "verrou_sans_effet", False))
    res, _ = rechercher_en_simulation(carte, tmp_path, Options(mode=Mode.UV, duree=Duree.RAPIDE),
                                      sur_session=lambda s: (oubli(s), retour(s)))
    assert any("plafond n'est pas appliqué" in m for e in res.historique for m in e.motifs), "panne pas atteinte"
    assert res.statut == "valide", res.motif
    assert lire_journal(tmp_path / "essais.jsonl").etat_derniere_session() == "terminee"


# ---------------------------------------------------------------- fenêtre
def piege(f, action, n=4):
    """`action` après le n-ième verdict de la recherche lancée par la fenêtre."""
    travailleur = f.carte.travailleur

    def faire(*a, **k):
        t = travailleur(*a, **k)
        noter = t._noter
        t._noter = lambda s: (noter(s), au_verdict(n, action)(s))
        return t
    f.carte.travailleur = faire


def test_fenetre_arret_au_milieu(app, ouvrir, tmp_path):  # noqa: F811
    f = ouvrir(tmp_path)
    piege(f, arret)
    f.lancer(Mode.OC)
    attendre(app, lambda: f.resultat is not None)
    assert f.resultat.statut == "arret" and POURQUOI in f.fin.text()
    assert f.b_voir.isEnabled() and not f.minuteur_signe.isActive()
    f.b_voir.click()
    vu = textes(f.panneau_pause)
    assert "TERMINÉE SANS RÉGLAGE VALIDÉ" in vu and POURQUOI in vu and "REPRENDRE LA RECHERCHE" not in vu
    assert f.b_appliquer_trouve.isEnabled()
    attendu = resultats.recherche_sans_validation(tmp_path).meilleur
    f.b_appliquer_trouve.click()
    assert resultats.reglage_applique(tmp_path) and dict(f.carte.avec_pilote(lambda p: p.lire_reglage())) == dict(attendu)

    f = ouvrir(tmp_path)  # logiciel rouvert : toujours là
    f.afficher_resultats()
    assert POURQUOI in textes(f.panneau_pause)


def test_recherche_figee(app, ouvrir, tmp_path, monkeypatch):  # noqa: F811
    from gpu_tuner.interface import accueil

    sorties = []
    f = ouvrir(tmp_path, quitter=lambda: sorties.append(1))
    ralentir(f, 0.05)
    f.lancer(Mode.OC)
    signes = iter([1, 2, *[2] * 100])
    f.travailleur.signe = lambda: next(signes)
    f.minuteur_signe.stop()  # les tours sont comptés à la main
    f.etape.setText("avant")
    for _ in range(accueil.TOURS_FIGE + 1):
        f._surveiller_signe()
    assert not f.figee
    f._surveiller_signe()
    assert f.figee and "ne répond plus" in f.etape.text()
    f.travailleur.signe = lambda: 3  # le pilote a fini par répondre
    f._surveiller_signe()
    assert not f.figee and f.etape.text() == "avant"
    f.travailleur.signe = lambda: None  # outils en cours d'installation : rien à surveiller
    for _ in range(3 * accueil.TOURS_FIGE):
        f._surveiller_signe()
    assert not f.figee

    f.figee = True
    assert f.close() and sorties == [1]
    f.travailleur.pause()
    f.fil.wait(20_000)


def test_signe_de_vie_de_la_vraie_recherche(tmp_path):
    from tests.test_recherche_reelle import arguments, lancer, preparer

    _, outils, m = preparer(tmp_path)
    vus = []
    m.observateur = lambda e, d: vus.append(m.signe)
    assert lancer(tmp_path, m, arguments(outils)) == 0
    assert m.signe is None and max(x for x in vus if x) > 10
