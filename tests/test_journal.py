from gpu_tuner.journal import ESSAI_PREVU, VERDICT, Journal, lire_journal


def test_ecriture_et_lecture(tmp_path):
    j = Journal(tmp_path / "essais.jsonl")
    j.ecrire("debut_session", mode="oc")
    j.ecrire(ESSAI_PREVU, essai=1, reglage={"a": 1})
    j.ecrire(VERDICT, essai=1, reglage={"a": 1}, verdict="stable")
    c = lire_journal(tmp_path / "essais.jsonl")
    assert [e["n"] for e in c.entrees] == [1, 2, 3]
    assert c.essai_en_cours() is None
    assert not c.ligne_tronquee


def test_ligne_tronquee_apres_arret_brutal(tmp_path):
    chemin = tmp_path / "essais.jsonl"
    j = Journal(chemin)
    j.ecrire("debut_session")
    j.ecrire(ESSAI_PREVU, essai=7, reglage={"a": 1})
    with open(chemin, "a", encoding="utf-8") as f:
        f.write('{"n": 3, "type": "verdi')  # arrêt brutal au milieu d'une écriture
    c = lire_journal(chemin)
    assert c.ligne_tronquee
    assert c.essai_en_cours()["essai"] == 7  # le verdict n'a pas été écrit : l'essai reste « en cours »
    # On peut continuer à écrire, le journal reste lisible.
    j2 = Journal(chemin)
    j2.ecrire("recuperation", essai=7, reglage={"a": 1})
    c2 = lire_journal(chemin)
    assert c2.entrees[-1]["type"] == "recuperation"
    assert c2.essai_en_cours() is None
