# Contribuer à Gpu-auto-tweak

Merci ! Toute aide est bienvenue, en particulier si vous avez une carte graphique que les développeurs n'ont pas.

## Façons d'aider

1. **Signaler une carte testée avec succès** : ouvrez un ticket avec le modèle « Carte validée ». Après vérification, la génération est ajoutée à `donnees/validations.toml` et perd le bandeau « expérimental ».
2. **Signaler un bug** : modèle « Rapport de bug ». Joignez le **rapport anonymisé** (`gpu-tuner rapport --anonyme`), jamais un rapport complet.
3. **Faire les tests de TESTS_PC.md** sur votre machine et partager les sorties (vérifiez qu'elles ne contiennent rien de personnel).
4. **Ajouter un outil de test** : un fichier dans `gpu_tuner/outils/` qui implémente `OutilDeTest`, une entrée dans `donnees/outils.toml`, et des sorties réelles de l'outil dans `tests/fixtures/`.

## Règles pour le code

- Python 3.12, style vérifié par `ruff check .`, tests par `python -m pytest -q`. Les deux doivent passer.
- **Toute écriture de réglage passe par `gpu_tuner/securite/garde.py`.** Une contribution qui contourne la garde est refusée (vérifié par `scripts/verifier_ecritures.py`).
- Aucun modèle de carte, chemin ou seuil propre à une machine n'est codé en dur : on lit ce que le pilote déclare.
- Rien de ce qui demande Windows ou une vraie carte ne doit être présenté comme testé s'il ne l'a pas été : marquez-le « à tester sur le PC ».
- Interface et messages en français.
- Aucun envoi de données en ligne.
- Le code repris d'un autre projet doit avoir une licence compatible GPL-3.0, et son avis de copyright est conservé (et ajouté à `NOTICE`).
- Les outils externes ne sont jamais ajoutés au dépôt.

## Licence des contributions

En proposant une contribution, vous acceptez qu'elle soit publiée sous GPL-3.0-only.
