# Contribuer à Gpu-auto-tweak

**English**: thank you! Issues and pull requests are welcome in English or French. The most useful things: report a card that was tested successfully (“Validated card” form), report a bug (always the **anonymized** report, never the full one), and correct a translation ([docs/TRADUCTIONS.md](docs/TRADUCTIONS.md)). The code and its comments are in French. The rest of this page is in French.

Merci ! Toute aide est bienvenue, en particulier si vous avez une carte graphique que les développeurs n'ont pas.

## Façons d'aider

1. **Signaler une carte testée avec succès** : ouvrez un ticket avec le modèle « Carte validée ». Après vérification, la génération est ajoutée à `donnees/validations.toml` et perd le bandeau « expérimental ».
2. **Signaler un bug** : modèle « Rapport de bug ». Joignez le **rapport anonymisé** (`gpu-tuner rapport --anonyme`), jamais un rapport complet.
3. **Faire les tests de TESTS_PC.md** sur votre machine et partager les sorties (vérifiez qu'elles ne contiennent rien de personnel).
4. **Corriger une traduction** : modèle « Corriger une traduction », ou directement le fichier de la langue ([docs/TRADUCTIONS.md](docs/TRADUCTIONS.md)). Aucune connaissance en programmation n'est nécessaire.
5. **Ajouter un outil de test** : un fichier dans `gpu_tuner/outils/` qui implémente `OutilDeTest`, une entrée dans `donnees/outils.toml`, et des sorties réelles de l'outil dans `tests/fixtures/`.

## Règles pour le code

- Python 3.12, style vérifié par `ruff check .`, tests par `python -m pytest -q`. Les deux doivent passer.
- Le programme qui suit la courbe des ventilateurs est en Rust (`ventilateurs/`), sans dépendance : `cargo fmt`, `cargo clippy` et `cargo test` doivent passer aussi. Il tourne en permanence : rien qui le réveille ou l'alourdisse sans raison.
- **Toute écriture de réglage passe par `gpu_tuner/securite/garde.py`** (pour les ventilateurs, dans le programme en Rust : `ventilateurs/src/garde.rs`)**.** Une contribution qui contourne la garde est refusée (vérifié par `scripts/verifier_ecritures.py`).
- Aucun modèle de carte, chemin ou seuil propre à une machine n'est codé en dur : on lit ce que le pilote déclare.
- Rien de ce qui demande Windows ou une vraie carte ne doit être présenté comme testé s'il ne l'a pas été : marquez-le « à tester sur le PC ».
- Code et commentaires en français. Tout texte montré à l'utilisateur est écrit en français dans `tr("…")`, puis traduit dans chaque fichier de `donnees/langues` ([docs/TRADUCTIONS.md](docs/TRADUCTIONS.md)) ; `python scripts/traductions.py` dit ce qui manque.
- Aucun envoi de données en ligne.
- Le code repris d'un autre projet doit avoir une licence compatible GPL-3.0, et son avis de copyright est conservé (et ajouté à `NOTICE`).
- Les outils externes ne sont jamais ajoutés au dépôt.

## Licence des contributions

En proposant une contribution, vous acceptez qu'elle soit publiée sous GPL-3.0-only.
