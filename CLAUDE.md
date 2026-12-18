# CLAUDE.md — gpu-tuner

## Commandes
- Tests : `python3 -m pytest -q` (rapide) ; tests longs (100 GPU simulés par marque) : `python3 -m pytest -q -m lent`
- Lint : `python3 -m ruff check .`
- Démo en simulation : `python3 -m gpu_tuner rechercher --simulation nvidia --mode oc-uv --duree rapide`
- Interface graphique sans écran (tests) : `QT_QPA_PLATFORM=offscreen python3 -m pytest -q tests/interface`

## Règles absolues
- **Jamais de vrai matériel depuis Claude.** Ni outil de stress ou de réglage, ni écriture NVML/NVAPI/ADLX, ni installation d'outil externe, ni `--hardware`. Le hook `.claude/hooks/garde_materiel.py` bloque ces commandes Bash ; il bloque aussi toute commande dont le *texte* contient ces mots (y compris un heredoc ou un message de commit). Pour écrire un fichier qui en contient, utiliser l'outil Write/Edit, pas `cat <<EOF`.
- Toute écriture de réglage passe par `gpu_tuner/securite/garde.py`. `scripts/verifier_ecritures.py` (lancé par les tests) échoue si un autre module appelle une méthode d'écriture d'un pilote.
- Ne rien inventer sur les outils réels (formats de fichier, options de ligne de commande) : partie A = interface commune + simulation seulement.
- Ne jamais prétendre avoir testé ce qui demande Windows ou une vraie carte : écrire « à tester sur le PC ».

## Pièges non évidents
- Le temps est **virtuel** en simulation (`gpu_tuner/horloge.py`) : un test de « 4 min » dure quelques millisecondes. Ne pas utiliser `time.sleep` dans le moteur ; seul le processus de surveillance utilise le vrai temps.
- L'état de la carte simulée peut être **persisté dans un fichier** (comme l'état d'un vrai pilote) : c'est ce qui permet au processus de surveillance, séparé, de remettre l'origine après un « plantage » du logiciel principal.
- NVML ne permet pas de relire le plafond de fréquence : il est vérifié par la fréquence mesurée en charge légère (imité par la simulation).
- Les imitations `materiel/simulation/nvml_simule.py` et `adlx_simule.py` gardent les **noms de fonctions des vraies bibliothèques** pour que les adaptateurs servent tels quels en partie B. La forme exacte des retours de la liaison Python ADLX reste à confirmer sur le PC.
- Un redémarrage simulé efface les réglages NVIDIA (comme NVML), mais **pas** ceux d'AMD (Adrenalin les réapplique) : la récupération doit appeler `ResetToFactory`.
- Le journal `essais.jsonl` est écrit et synchronisé (`fsync`) **avant** chaque application ; sa dernière ligne peut être tronquée après un arrêt brutal, le lecteur la signale et l'ignore.
- La reprise rejoue les verdicts du journal : la recherche est déterministe, donc un même historique redonne les mêmes décisions.
