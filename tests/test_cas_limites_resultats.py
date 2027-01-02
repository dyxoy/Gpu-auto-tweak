"""Cas limites de « Mes résultats » : appliquer, revenir à l'origine, retrouver après une réinstallation, textes de fin.

Même origine que `test_cas_limites.py` : une petite erreur mise exprès dans `resultats.py` passait inaperçue.
"""

import json
from types import SimpleNamespace

import pytest

from gpu_tuner import resultats
from gpu_tuner.journal import DEBUT_SESSION, ESSAI_PREVU, ORIGINE, RECUPERATION, Journal, lire_journal
from gpu_tuner.materiel.simulation import creer_scenario, pilote_pour
from gpu_tuner.modeles import Duree, Marque, Mode, Reglage
from tests.test_pause_immediate import ORIGINE as REPOS
from tests.test_pause_immediate import REF, v


@pytest.fixture
def carte():
    return creer_scenario("nvidia-rtx50", 1)


def resultat(pilote, mode=Mode.OC, **reglage) -> resultats.ResultatMode:
    info, o = pilote.identifier(), pilote.lire_reglage()
    return resultats.ResultatMode(mode, "2026-12-23T10:00", info.nom, info.pilote_version, info.empreinte(),
                                  info.carte(), o, o.avec(**(reglage or {"decalage_gpu_mhz": 60})), Duree.RAPIDE)


def poser_resultat(dossier, r: resultats.ResultatMode) -> None:
    f = dossier / resultats.DOSSIER / f"{r.mode.value}.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps(r.en_dict()), encoding="utf-8")


# ---------------------------------------------------------------- textes de fin
def fin(statut, **kw):
    return SimpleNamespace(**{"statut": statut, "motif": "LA RAISON", "origine_remise": True, "demande": False,
                              "mode": Mode.OC, **kw})


def test_texte_de_fin_pour_chaque_cas(tmp_path):
    def texte(statut, revalidation=False, **kw):
        return resultats.texte_fin(tmp_path, fin(statut, **kw), revalidation)

    assert texte("aucun").startswith("Aucun réglage meilleur") and "LA RAISON" in texte("aucun")
    assert texte("aucun", revalidation=True) == "LA RAISON"
    assert texte("arret").startswith("Recherche arrêtée.") and "LA RAISON" in texte("arret")
    assert texte("pause").startswith("LA RAISON") and "LA RAISON" not in texte("pause", demande=True)
    assert texte("pause", revalidation=True, demande=True).startswith("Revalidation en pause")
    for statut in ("aucun", "arret", "valide"):
        assert "PAS" not in texte(statut)
        assert "n'ont PAS pu être vérifiés : redémarrez le PC" in texte(statut, origine_remise=False)


@pytest.mark.parametrize("secondes,texte", [(0, "5 min"), (55 * 60, "55 min"), (3600, "1 h"), (3900, "1 h 05"),
                                            (2 * 3600 + 31 * 60, "2 h 30"), (59 * 60, "1 h")])
def test_heures_arrondies_a_5_minutes(secondes, texte):
    assert resultats._heures(secondes) == texte


def test_un_resultat_abime_ne_cache_pas_les_autres(tmp_path, carte):
    p = pilote_pour(carte)
    for mode in Mode:
        poser_resultat(tmp_path, resultat(p, mode))
    premier = next(iter(Mode))
    (tmp_path / resultats.DOSSIER / f"{premier.value}.json").write_text('{"mode": 3}', encoding="utf-8")
    assert set(resultats.lire(tmp_path)) == set(Mode) - {premier}


# ---------------------------------------------------------------- appliquer
@pytest.mark.parametrize("remise", [True, False])
def test_disque_plein_au_moment_de_noter_le_reglage(tmp_path, monkeypatch, carte, remise):
    """Jamais « appliqué et vérifié » quand rien n'a pu être noté : l'origine est remise, et c'est dit."""
    p = pilote_pour(carte)
    vrai = resultats.ecrire_json

    def ecrire(chemin, donnees):
        if chemin.name == "profil.json":
            if not remise:
                monkeypatch.setattr(p, "restaurer_origine", lambda jeton, origine: None)
            raise OSError(28, "No space left on device")
        vrai(chemin, donnees)

    monkeypatch.setattr(resultats, "ecrire_json", ecrire)
    ok, texte = resultats.appliquer(p, tmp_path, resultat(p))
    assert not ok and "No space" in texte
    assert ("réglages d'origine remis" in texte) == remise and ("redémarrez le PC" in texte) != remise
    assert (carte.reglage == carte.origine) == remise and not resultats.reglage_applique(tmp_path)


def test_ce_qui_est_note_quand_un_reglage_est_applique(tmp_path, carte):
    p = pilote_pour(carte)
    assert resultats.appliquer(p, tmp_path, resultat(p))[0]
    profil = json.loads((tmp_path / "profil.json").read_text(encoding="utf-8"))
    assert (profil["valide"], profil["actif"], profil["force"], profil["au_demarrage"]) == (True, True, False, False)
    assert resultats.actif(tmp_path) == Mode.OC and not resultats.personnalise_actif(tmp_path)
    resultats.noter_demarrage(tmp_path, True)
    resultats.noter_maj_pilote(tmp_path, True)
    # Les deux cases restent cochées quand un autre réglage prend la place.
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 30})[0]
    profil = json.loads((tmp_path / "profil.json").read_text(encoding="utf-8"))
    assert (profil["valide"], profil["actif"], profil["force"], profil["personnalise"]) == (True, True, False, True)
    assert resultats.au_demarrage(tmp_path) and resultats.garder_maj_pilote(tmp_path)
    resultats.noter_demarrage(tmp_path, True)  # recocher ne décoche pas l'autre case
    assert resultats.garder_maj_pilote(tmp_path)
    resultats.noter_demarrage(tmp_path, False)
    assert not resultats.au_demarrage(tmp_path) and not resultats.garder_maj_pilote(tmp_path)
    resultats.noter_demarrage(tmp_path, True)
    assert not resultats.garder_maj_pilote(tmp_path)  # décochée avec l'autre : à recocher exprès


def test_revenir_a_l_origine_decoche_sauf_avant_une_recherche(tmp_path, carte):
    p = pilote_pour(carte)
    for garder in (True, False):
        assert resultats.appliquer(p, tmp_path, resultat(p))[0]
        resultats.noter_demarrage(tmp_path, True)
        ok, _ = resultats.revenir_origine(p, tmp_path, **({"garder_demarrage": True} if garder else {}))
        assert ok and carte.reglage == carte.origine and not resultats.reglage_applique(tmp_path)
        assert resultats.preference_demarrage(tmp_path) == garder


def test_limite_de_puissance_comparee_seulement_si_le_reglage_la_change(tmp_path, carte):
    """Sur certains portables, elle bouge toute seule : pas un signe que le réglage a disparu… sauf s'il la change."""
    p = pilote_pour(carte)
    o = p.lire_reglage()
    maxi = p.plages()["limite_puissance_w"].max
    for reglage in ({"decalage_gpu_mhz": 60}, {"decalage_gpu_mhz": 60, "limite_puissance_w": maxi - 5}):
        change = "limite_puissance_w" in reglage
        assert resultats.appliquer_personnalise(p, tmp_path, reglage)[0] and resultats.toujours_en_place(p, tmp_path)
        carte.reglage["limite_puissance_w"] = o["limite_puissance_w"] - (20 if change else 10)
        assert resultats.toujours_en_place(p, tmp_path) != change
        assert resultats.revenir_origine(p, tmp_path)[0]
    assert maxi - 5 != o["limite_puissance_w"]
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 60})[0]
    carte.reglage["decalage_gpu_mhz"] = 0  # Windows a redémarré
    assert not resultats.toujours_en_place(p, tmp_path)


def test_origine_du_profil_seulement_si_c_est_la_meme_carte(tmp_path, carte):
    """L'utilisateur avait son propre décalage avant : c'est vers lui qu'on revient, pas vers l'usine. Une autre carte a
    été mise depuis : ses valeurs à elle."""
    p = pilote_pour(carte)
    usine = p.lire_reglage()
    carte.reglage["decalage_gpu_mhz"] = 45
    assert resultats.appliquer(p, tmp_path, resultat(p))[0]
    info = p.identifier()
    assert resultats._origine(p, tmp_path, info) == usine.avec(decalage_gpu_mhz=45)
    f = tmp_path / "profil.json"
    profil = json.loads(f.read_text(encoding="utf-8"))
    autre_pilote = info.empreinte().replace(info.pilote_version, "1.23")
    for empreinte, decalage in ((autre_pilote, 45), ("une|autre|carte|x|1.23|z", 0)):
        f.write_text(json.dumps({**profil, "empreinte": empreinte}), encoding="utf-8")
        assert resultats._origine(p, tmp_path, info)["decalage_gpu_mhz"] == decalage


def test_valeurs_proposees_seulement_celles_de_cette_carte(tmp_path, carte):
    p = pilote_pour(carte)
    assert resultats.appliquer_personnalise(p, tmp_path, {"decalage_gpu_mhz": 105})[0]
    assert resultats.revenir_origine(p, tmp_path)[0]
    assert resultats.plages_personnalisees(p, tmp_path)[1]["decalage_gpu_mhz"] == 105
    f = tmp_path / resultats.DOSSIER / resultats.FICHIER_PERSONNALISE
    d = json.loads(f.read_text(encoding="utf-8"))
    sans_plafond = {k: x for k, x in d["reglage"].items() if k != "plafond_gpu_mhz"}
    for change in ({"carte_id": "autre"}, {"reglage": sans_plafond}, {"reglage": {**d["reglage"], "autre": 1}}):
        f.write_text(json.dumps({**d, **change}), encoding="utf-8")
        proposees = resultats.plages_personnalisees(p, tmp_path)[1]
        assert proposees["decalage_gpu_mhz"] == 0 and set(proposees) == set(p.plages())


# ---------------------------------------------------------------- recherche coupée net, puis « Appliquer »
@pytest.mark.parametrize("meme_carte", [True, False])
def test_recherche_coupee_l_origine_vient_du_journal(tmp_path, carte, meme_carte):
    p = pilote_pour(carte)
    usine = p.lire_reglage()
    carte.reglage["decalage_gpu_mhz"] = 90  # l'essai coupé est resté sur la carte
    j = Journal(tmp_path / "essais.jsonl")
    empreinte = p.identifier().empreinte() if meme_carte else "une|autre|carte|x|y|z"
    j.ecrire(DEBUT_SESSION, empreinte=empreinte, mode="oc", duree="rapide", marque="nvidia")
    j.ecrire(ORIGINE, reglage=usine.avec(decalage_gpu_mhz=30).en_dict())
    j.ecrire(ESSAI_PREVU, essai=1, reglage=usine.avec(decalage_gpu_mhz=90).en_dict(), phase="gros")
    assert resultats.clore_interruption(p, tmp_path) == ""
    assert carte.reglage["decalage_gpu_mhz"] == (30 if meme_carte else 0)
    c = lire_journal(j.chemin)
    assert [e["essai"] for e in c.du_type(RECUPERATION)] == [1] and c.pause_propre()
    n = len(c.entrees)
    assert resultats.clore_interruption(p, tmp_path) == "" and len(lire_journal(j.chemin).entrees) == n  # une fois


def test_rien_a_clore(tmp_path, carte):
    assert resultats.clore_interruption(pilote_pour(carte), tmp_path) == ""
    assert carte.appels_ecriture == []


# ---------------------------------------------------------------- désinstallation puis réinstallation
def test_reglage_retrouve_mais_rien_n_est_actif_sans_accord(tmp_path, carte):
    """Tant que l'utilisateur n'a pas répondu, rien ne doit être remis au prochain démarrage de Windows."""
    p = pilote_pour(carte)
    assert resultats.appliquer(p, tmp_path, resultat(p))[0]
    resultats.noter_demarrage(tmp_path, True)
    resultats.noter_maj_pilote(tmp_path, True)
    garde = tmp_path / resultats.PROFIL_DESINSTALLE
    (tmp_path / "profil.json").replace(garde)
    t = resultats.retrouver_avant(tmp_path, p.identifier())
    assert t is not None and (t.applique, t.demarrage, t.maj_pilote, t.meme_pilote) == (True, True, True, True)
    profil = json.loads((tmp_path / "profil.json").read_text(encoding="utf-8"))
    assert (profil["actif"], profil["au_demarrage"], profil["garder_maj_pilote"]) == (False, False, False)
    assert not garde.exists() and resultats.retrouver_avant(tmp_path, p.identifier()) is None  # une seule fois
    # Un profil est déjà là (réglage appliqué depuis) : l'ancien ne prend pas sa place.
    garde.write_text(json.dumps({**profil, "mode": "uv"}), encoding="utf-8")
    assert resultats.retrouver_avant(tmp_path, p.identifier()) is None
    assert json.loads((tmp_path / "profil.json").read_text(encoding="utf-8")) == profil


# ---------------------------------------------------------------- ce qui est déjà trouvé
def test_reglage_remesure_plus_tard_compte_a_sa_derniere_place():
    verdicts = [v(1, 103, 210, decalage_gpu_mhz=150), v(2, 102, 210, decalage_gpu_mhz=90),
                v(3, 105, 220, decalage_gpu_mhz=150)]
    etapes = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, REPOS, verdicts)
    assert [(e.mesure["decalage_gpu_mhz"], e.essais) for e in etapes] == [(90, 1), (150, 2)]
    assert etapes[-1].score == 104.0 and etapes[-1].score_origine == 100.0 and not etapes[-1].test_long


def test_ni_origine_ni_revalidation_ni_recherche_illisible(tmp_path):
    """L'origine elle-même n'est pas « trouvée » ; sans mesure de départ, rien à proposer ; une revalidation n'est pas une
    recherche ; un début de recherche illisible ne bloque pas la fenêtre."""
    assert resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, REPOS, [v(1, 103, 200)]) == []
    debut = {"empreinte": "e", "mode": "oc", "duree": "rapide", "marque": "nvidia"}
    for i, (change, attendu) in enumerate((({}, []), ({"revalidation": True}, None), ({"mode": "autre"}, None),
                                          ({"duree": "?"}, None))):
        j = Journal(tmp_path / f"{i}.jsonl")
        j.ecrire(DEBUT_SESSION, **{**debut, **change})
        j.ecrire(ORIGINE, reglage=REPOS.en_dict())  # pas encore de mesure de référence
        a = resultats.avancee_recherche(tmp_path, lire_journal(j.chemin))
        assert (a.etapes if a is not None else None) == attendu
        assert a is None or not a.interrompue


def test_sessions_d_une_autre_recherche_ignorees_au_milieu(tmp_path):
    """Dans une suite de reprises, une session d'un autre mode ne compte pas, mais les suivantes comptent toujours."""
    j = Journal(tmp_path / "essais.jsonl")
    debut = {"empreinte": "e", "mode": "oc", "duree": "rapide", "marque": "nvidia"}

    def session(n, decalage, **change):
        j.ecrire(DEBUT_SESSION, **{**debut, **change}, reprise=n > 1)
        j.ecrire(ORIGINE, reglage=REPOS.en_dict())
        j.ecrire("reference", reference=REF)
        e = v(n, 103, 210, decalage_gpu_mhz=decalage)
        j.ecrire("essai_prevu", essai=n, reglage=e["reglage"], phase="gros")
        j.ecrire(e.pop("type"), **e)

    session(1, 60, mode="uv")
    session(2, 90)
    session(3, 120)
    a = resultats.avancee_recherche(tmp_path)
    assert a is not None and [e.mesure["decalage_gpu_mhz"] for e in a.etapes] == [90, 120] and a.essais == 2


def test_marges_prises_vers_l_origine_jamais_au_dela():
    """Radeon : une marge ramène vers l'origine et s'y arrête ; ce qui n'a pas bougé ne bouge pas."""
    from gpu_tuner import config

    mg = config.MARGES[Marque.AMD]
    o = Reglage(freq_max_gpu=2500, tension_gpu=1150, freq_max_vram=2000, limite_puissance_pct=0)

    def marges(**kw):
        return resultats._avec_marges(Marque.AMD, o.avec(**kw), o, None)

    assert marges() == o
    pousse = marges(freq_max_gpu=2700, tension_gpu=1000, freq_max_vram=2200)
    assert pousse == o.avec(freq_max_gpu=2700 - mg["gpu_mhz"], tension_gpu=1000 + mg["tension_mv"],
                            freq_max_vram=2200 - mg["vram_mhz"])
    assert marges(freq_max_gpu=2501, tension_gpu=1149, freq_max_vram=2001) == o
    assert marges(freq_max_gpu=2300)["freq_max_gpu"] == 2300  # plus bas que l'origine (mode 3) : laissé tel quel
    n = config.MARGES[Marque.NVIDIA]
    r = REPOS.avec(decalage_gpu_mhz=150, decalage_vram_mhz=1000)
    assert resultats._avec_marges(Marque.NVIDIA, r, REPOS, 2.0) == REPOS.avec(
        decalage_gpu_mhz=150 - n["gpu_mhz"], decalage_vram_mhz=1000 - -(-n["vram_mhz_mesures"] // 2))
    assert resultats._avec_marges(Marque.NVIDIA, REPOS.avec(decalage_gpu_mhz=5), REPOS, None) == REPOS


def test_marges_prises_une_seule_fois():
    """Essayé pendant la recherche puis de nouveau pendant la validation : ses marges étaient déjà prises."""
    verdicts = [v(1, 103, 210, decalage_gpu_mhz=135), v(2, 103, 210, phase="validation", decalage_gpu_mhz=135)]
    (e,) = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, REPOS, verdicts)
    assert e.reglage == e.mesure == REPOS.avec(decalage_gpu_mhz=135) and e.test_long and e.essais == 2


@pytest.mark.parametrize("plafond,plafond_instable,ecarte", [
    (0, 2700, True), (2700, 2700, True), (2715, 2700, True), (2685, 2700, False), (2700, 0, False), (0, 0, True)])
def test_sans_plafond_c_est_le_plus_pousse(plafond, plafond_instable, ecarte):
    instable = v(1, 103, 210, "instable", decalage_gpu_mhz=90, plafond_gpu_mhz=plafond_instable)
    r = REPOS.avec(decalage_gpu_mhz=90, plafond_gpu_mhz=plafond)
    assert resultats._aussi_pousse(r, instable, REPOS) == ecarte


@pytest.mark.parametrize("coeur,memoire,court,long,chaud,valide", [
    # Instable à +90 / +400 : pendant un essai court, à la fin de la recherche, trop chaud à la fin ; puis le même
    # réglage proposé quand il a lui-même tenu le test long.
    (90, 400, True, True, True, True),
    (105, 500, True, True, True, True),
    (90, 0, False, True, True, False),  # le cœur a pu planter tout seul
    (0, 400, False, True, False, False),  # ou la mémoire : +400 seule n'est pas plus sûre
    (75, 400, False, True, False, False),
    (75, 350, False, False, False, False), (0, 350, False, False, False, False)])
def test_on_ne_sait_pas_qui_a_plante(coeur, memoire, court, long, chaud, valide):
    r = REPOS.avec(decalage_gpu_mhz=coeur, decalage_vram_mhz=memoire)

    def ecarte(phase, valide=False, **kw):
        i = v(1, None, None, "instable", phase, decalage_gpu_mhz=90, decalage_vram_mhz=400)
        return resultats._aussi_pousse(r, {**i, **kw}, REPOS, valide)

    assert ecarte("vram") == ecarte("fin") == ecarte("") == court
    assert ecarte("mesure") == ecarte("validation") == long
    assert ecarte("mesure", thermique=True) == ecarte("validation", thermique=True) == chaud
    assert ecarte("mesure", valide=True) == ecarte("validation", valide=True) == valide


def test_plante_a_la_fin_sans_memoire_reglee():
    """Mémoire restée à l'origine : elle n'y est pour rien, moins de cœur suffit."""
    i = v(1, None, None, "instable", "validation", decalage_gpu_mhz=90)
    assert not resultats._aussi_pousse(REPOS.avec(decalage_gpu_mhz=75), i, REPOS)
    assert not resultats._aussi_pousse(REPOS.avec(decalage_vram_mhz=500), i, REPOS)
    assert not resultats._aussi_pousse(Reglage(freq_max_gpu=3000), i, REPOS)  # réglages d'une autre marque


def test_memoire_essayee_seule_pas_proposee_a_la_place_du_coeur():
    """La mémoire est cherchée cœur à l'origine : en pause à ce moment-là, c'est le cœur qui est proposé. Seule la mesure
    finale essaie les deux ensemble."""
    o = REPOS.avec(limite_puissance_w=200)
    haut = {"limite_puissance_w": 230}

    def etapes(*verdicts):
        return [e.mesure for e in resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, o, list(verdicts))]

    seule = [v(3, 101, 215, phase="vram", **haut), v(4, 102, 215, phase="vram", decalage_vram_mhz=250, **haut),
             v(5, 103, 215, phase="vram", decalage_vram_mhz=500, **haut)]
    coeur = v(2, 104, 220, phase="fin", decalage_gpu_mhz=105, **haut)
    ensemble = v(6, 106, 222, phase="mesure", decalage_gpu_mhz=90, decalage_vram_mhz=450, **haut)
    r = [Reglage(e["reglage"]) for e in (coeur, ensemble)]
    assert etapes(coeur, *seule) == r[:1] and etapes(coeur, *seule, ensemble) == r
    # Le cœur n'a rien donné : la mémoire toute seule est un vrai résultat.
    assert etapes(*seule) == [Reglage(e["reglage"]) for e in seule]
    # Un journal d'avant : la mémoire y était essayée avec le cœur, ces réglages restent proposés.
    avant = v(3, 105, 222, phase="vram", decalage_gpu_mhz=105, decalage_vram_mhz=250, **haut)
    assert etapes(coeur, avant) == [r[0], Reglage(avant["reglage"])]
    # Le test long a planté : ni ce cœur, ni cette mémoire. Reste la mémoire essayée nettement plus bas.
    rate = v(7, None, None, "instable", "validation", decalage_gpu_mhz=90, decalage_vram_mhz=450, **haut)
    assert etapes(coeur, *seule, ensemble, rate) == [Reglage(e["reglage"]) for e in seule[:2]]


def test_test_long_dit_reussi_seulement_apres_la_validation():
    mesure = v(1, 103, 210, phase="mesure", decalage_gpu_mhz=135)
    (e,) = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, REPOS, [mesure])
    assert e.reglage == e.mesure and not e.test_long  # marges déjà prises, mais une heure de test encore à faire
    (e,) = resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, REPOS, [mesure, {**mesure, "phase": "validation"}])
    assert e.test_long


@pytest.mark.parametrize("mode,score,watts,garde", [
    (Mode.OC, 100.0, 300, False), (Mode.OC, 100.1, 300, True),  # mode 1 avec undervolting : seulement s'il va plus vite
    (Mode.OC_UV, 100.0, 206.0, True), (Mode.OC_UV, 99.9, 206.0, False),  # « un peu plus de performances » : jamais moins
    (Mode.OC_UV, 102.0, 206.1, False), (Mode.OC_UV, 102.0, None, False),  # origine (200 W) + 3 % au plus, et mesurée
    (Mode.UV, 99.0, 150, True), (Mode.UV, 98.9, 150, False)])
def test_but_du_mode_a_la_limite(mode, score, watts, garde):
    from gpu_tuner.config import Options

    assert Options().perte_max == 0
    verdicts = [v(1, score, watts, decalage_gpu_mhz=150, plafond_gpu_mhz=2700)]
    assert bool(resultats.etapes_trouvees(mode, Marque.NVIDIA, REF, REPOS, verdicts)) == garde
    sans_watts = {**REF, "puissance_w": None}  # portable qui ne donne pas ses watts : on ne peut pas les comparer
    e = resultats.etapes_trouvees(mode, Marque.NVIDIA, sans_watts, REPOS, verdicts)
    assert bool(e) == (garde or (mode == Mode.OC_UV and score >= 100)) and all(x.watts is None for x in e)


def test_mode_2_jamais_un_reglage_plus_lent_que_l_origine():
    """RTX 5070 de l'utilisateur, 01/01/2027 : « aucun réglage plus performant », et la fenêtre en proposait un à -0,9 %."""
    f = {"plafond_gpu_mhz": 2880}
    rapide, lent = v(1, 102.0, 190, decalage_gpu_mhz=120, **f), v(2, 99.1, 180, decalage_gpu_mhz=135, **f)
    fin = v(3, 98.0, 182, phase="mesure", decalage_gpu_mhz=105, **f)  # le premier, marge prise : c'est lui qui serait appliqué

    def proposes(*verdicts, mode=Mode.OC_UV):
        return [e.reglage["decalage_gpu_mhz"] for e in resultats.etapes_trouvees(mode, Marque.NVIDIA, REF, REPOS, verdicts)]

    assert proposes(rapide, lent) == [105] and proposes(rapide, fin) == [] and proposes(lent) == []
    # Une seule bonne mesure ne suffit pas : c'est la moyenne de toutes celles de ce réglage qui compte.
    assert proposes(rapide, {**rapide, "score": 97.0}) == [] and proposes(rapide, {**rapide, "score": 98.5}) == [105]
    # Le test long se fait carte chaude : son score plus bas n'écarte pas le réglage.
    assert proposes({**rapide, "phase": "mesure"}, {**rapide, "phase": "validation", "score": 97.0}) == [120]
    assert proposes({**lent, "score": 98.5}, mode=Mode.UV) == [] and proposes(lent, mode=Mode.UV) == [120]


@pytest.mark.parametrize("mode", [Mode.OC_UV, Mode.UV])
def test_simple_plafond_jamais_propose(mode):
    """+15 MHz, marge prise : il ne resterait qu'une fréquence limitée, sans baisse de tension."""
    def proposes(d, **r):
        verdicts = [v(1, 101.0, 190, decalage_gpu_mhz=d, plafond_gpu_mhz=2880, **r)]
        return [e.reglage["decalage_gpu_mhz"] for e in resultats.etapes_trouvees(mode, Marque.NVIDIA, REF, REPOS, verdicts)]

    assert proposes(15) == [] and proposes(30) == [15]


def test_mode_1_sans_undervolting_garde_tout_reglage_stable():
    assert resultats.etapes_trouvees(Mode.OC, Marque.NVIDIA, REF, REPOS, [v(1, 90.0, 300, decalage_gpu_mhz=150)])


@pytest.mark.parametrize("facteur,marge", [(None, 50), (2.0, 25), (0.5, 100), (3.0, 17)])
def test_marge_de_la_memoire_dans_l_unite_du_pilote(tmp_path, facteur, marge):
    """1 MHz demandé au pilote peut en donner 2 sur la carte : la marge (en MHz réels) en tient compte."""
    from gpu_tuner import config

    assert config.MARGES[Marque.NVIDIA]["vram_mhz_mesures"] == 50
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire(DEBUT_SESSION, empreinte="e", mode="oc", duree="rapide", marque="nvidia")
    j.ecrire(ORIGINE, reglage=REPOS.en_dict())
    j.ecrire("reference", reference=REF)
    j.ecrire("info", cle="autre chose", valeur=7.0)
    if facteur is not None:
        j.ecrire("info", cle="facteur_vram", valeur=facteur)
    e = v(1, 103, 210, decalage_gpu_mhz=150, decalage_vram_mhz=1000)
    j.ecrire("essai_prevu", essai=1, reglage=e["reglage"], phase="gros")
    j.ecrire(e.pop("type"), **e)
    a = resultats.avancee_recherche(tmp_path)
    assert a is not None and a.meilleur is not None and a.meilleur["decalage_vram_mhz"] == 1000 - marge


@pytest.mark.parametrize("watts,bruit", [
    (5, "ventilateurs sans doute plus audibles"), (4, "bruit à peu près le même"), (-14, "bruit à peu près le même"),
    (-15, "peut-être un peu plus silencieuse")])
def test_bruit_annonce_selon_les_watts(watts, bruit):
    assert resultats.texte_gains(1.0, float(watts), 0.0).endswith(bruit)


def test_origine_d_un_resultat_seulement_si_c_est_la_meme_carte(tmp_path, carte):
    p = pilote_pour(carte)
    r = resultat(p)
    r.origine = r.origine.avec(decalage_gpu_mhz=45)
    poser_resultat(tmp_path, r)
    assert resultats._origine(p, tmp_path, p.identifier())["decalage_gpu_mhz"] == 45  # pas encore de profil
    r.carte_id = "autre"
    poser_resultat(tmp_path, r)
    assert resultats._origine(p, tmp_path, p.identifier())["decalage_gpu_mhz"] == 0
