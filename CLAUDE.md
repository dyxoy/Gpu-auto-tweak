# CLAUDE.md — gpu-tuner

## Commandes
- Installation (une fois) : `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"` (Linux : `apt-get install libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3 fonts-noto-core fonts-noto-cjk` pour Qt)
- Tests : `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` (~1 min 30, dont 100 GPU simulés par marque et par mode ; ~25 s en lançant les fichiers de `tests/` en 4 processus)
- Lint : `.venv/bin/ruff check .`
- Programme des ventilateurs (Rust, `ventilateurs/`, version figée dans `rust-toolchain.toml`) : `cd ventilateurs && cargo fmt --all --check && cargo clippy --locked --workspace --all-targets --all-features -- -D warnings && cargo test --locked` ; le code propre à Windows se vérifie avec `--target x86_64-pc-windows-msvc` (clippy seulement)
- Contrôles : `.venv/bin/python scripts/verifier_ecritures.py && .venv/bin/python scripts/verifier_depot.py --ci`
- Démo : `.venv/bin/python -m gpu_tuner --dossier /tmp/demo rechercher --simulation nvidia --mode oc-uv --duree rapide`
- Dépendances de l'installateur (versions et empreintes figées) : la commande est en tête de `installateur/dependances.txt` ; à relancer avec `uv` après un changement de `pyproject.toml`, ou pour les mettre à jour (guillemets à remettre : `--exclude-newer "7 days"`)
- Traductions : `python scripts/traductions.py` (contrôle), `--manquants de` (ce qui reste) ; images de toutes les fenêtres : `.venv/bin/python -m tests.galerie dossier de ar`

## Règles absolues
- **Jamais de vrai matériel depuis Claude.** Ni outil de stress ou de réglage, ni écriture NVML/NVAPI/ADLX, ni installation d'outil externe, ni `--hardware`. Le hook `.claude/hooks/garde_materiel.py` bloque ces commandes Bash ; il bloque aussi toute commande dont le *texte* contient ces mots (heredoc, `python -c`, **message de commit** compris). Pour écrire un fichier qui en contient, utiliser Write/Edit ; pour un script d'édition, l'écrire dans un fichier puis le lancer.
- Toute écriture de réglage passe par `gpu_tuner/securite/garde.py` (méthodes `ecrire_reglage` / `restaurer_origine` des pilotes). Seule exception : les ventilateurs, dans le programme en Rust, par `ventilateurs/src/garde.rs` (mêmes règles que `GardeVentilateurs` : modifier les deux). `scripts/verifier_ecritures.py` échoue sinon.
- Ne rien inventer sur les outils réels (formats de fichier, options) : partie A = interface commune + simulation seulement.
- Tout texte montré à l'utilisateur est écrit en français dans `tr("…")` (`trn`, `trt`, `a_traduire` : voir `gpu_tuner/langue.py`), en phrase entière, puis traduit dans chaque `donnees/langues/*.json` (docs/TRADUCTIONS.md). `tests/test_langues.py` échoue sinon.
- Ne jamais prétendre avoir testé ce qui demande Windows ou une vraie carte : écrire « à tester sur le PC ».

## Publication (accord de l'utilisateur, 24/12/2026)
- **Démos** : après chaque fusion dans `main` qui change le logiciel, si toutes les vérifications GitHub sont vertes, Claude publie la démo suivante sans redemander : `gh api -X POST repos/dyxoy/Gpu-auto-tweak/actions/workflows/publication.yml/dispatches -f ref=main -f 'inputs[version]=v0.1.0-demoN'` (N : la dernière de `releases`, plus un ; ~10 min). Vérifier ensuite que la version est en ligne avec son installateur, et donner le lien.
- **Vraie version** (`vX.Y.Z`) : seulement si l'utilisateur la demande clairement, à ce moment-là. Elle ne se refait pas.
- Jamais d'étiquette ni de version créée à la main, ni de version publiée supprimée ou remplacée.

## Pièges non évidents
- Le temps est **virtuel** en simulation : une recherche complète prend ~15 ms. Pas de `time.sleep` dans le moteur ; seul le surveillant utilise le vrai temps (option cachée `--ralentir-ms` pour les tests d'arrêt brutal).
- `RedemarrageSimule` hérite de `BaseException` (comme la mort du processus) : le filet `except Exception` du moteur ne doit pas l'intercepter.
- Après un redémarrage, une carte AMD garde ses réglages (Adrenalin) : à la reprise, l'**origine vient du journal**, pas de la carte.
- Vraie carte : `materiel/ouverture.py` (`choisir`, `ouvrir`, `rouvrir`), jamais `PiloteNvml` ou `PiloteAdlx` directement dans l'interface. NVIDIA réglable d'abord ; ADLX n'est alors même pas ouvert. ADLX ne s'ouvre qu'une fois par processus (`_Connexion`, comptée) : chaque `PiloteAdlx` a son `fermer()`.
- ADLX muet ne lève rien : il répond « non » ou None, comme une carte non prise en charge. `PiloteAdlx._confirmer` relit avant d'y croire ; une valeur absente passe par `_lu` (`ErreurAdlx`). Les listes de points se lisent par les fonctions `…Raw` (les autres font planter le programme quand la carte est muette).
- Ventilateurs AMD : `pilote.suit_une_courbe`, `securite/ventilateurs_amd.py`, aucun programme Rust ni gardien. `ResetToFactory` efface aussi la courbe : seulement par `PiloteAdlx._usine`, qui la repose.
- Un réglage interrompu par un arrêt brutal est instable pour **toutes** les phases (`Session.instables_reprise`).
- Décalages NVIDIA : fonctions R555+ (`…ClockOffsets`, par pointeur + `byref` + `_nvmlCheckReturn`) d'abord, `…VfOffset` en secours ; sur la RTX 5070 de l'utilisateur, les anciennes disent « Not Supported » (SPEC §9.5). Scénario simulé `nvidia-rtx50` ; dans `appels_ecriture`, l'écriture R555+ est notée `nvmlDeviceSetClockOffsets:gpu` / `:vram`.
- NVML ne relit pas le plafond de fréquence : déclaré « non relisible », vérifié par la fréquence en charge légère.
- Les imitations `materiel/simulation/nvml_simule.py` et `adlx_simule.py` gardent les noms de fonctions des vraies bibliothèques. La forme exacte des retours de la liaison Python ADLX reste à confirmer sur le PC.
- Aucune décision sur un texte traduit : comparer les valeurs (`Verdict`, `Mode`, type de ligne du journal), jamais une raison affichée (les raisons du journal sont dans la langue du moment).
- `langue.code_actif` change à l'exécution : lire `langue.code_actif` ou `langue.active()`, jamais `from … import code_actif`. Les tests tournent en français (`GPU_TUNER_LANGUE=fr`, `tests/__init__.py`).
- Onglet « Options » : `FenetreAccueil.changer_langue` refait toute la fenêtre (`_construire`) ; un état à garder doit être un attribut hors de `_construire`. Choix lu par `langue.activer(base=…)`, où `base` est le dossier parent de `materiel/`.
- `Options.depart_gpu` (partages GitHub) n'est qu'un premier essai ; à la reprise, `Session.depart_gpu` vient du journal. `Materiel.communaute` et `FenetreAccueil(eteindre=…)` valent None par défaut : ni réseau ni extinction dans les tests.
- Les libellés français du modèle de ticket `resultat_communaute.yml` sont lus par le logiciel, anciennes versions comprises : ne pas les traduire.
- README.md est en anglais, README.fr.md en français : modifier les deux.
- Largeur des textes : elle dépend des polices. `tests/test_langues.py` les mesure avec Noto sous Linux et avec les vraies polices de Windows sur GitHub (`tests/galerie.py`) ; sans Noto, une police trop large le fait échouer.
- Journaux GitHub Actions illisibles depuis le cloud : les tests ratés sont aussi écrits en annotations (`tests/conftest.py`), lisibles par `gh api …/check-runs/<id>/annotations`.
- QComboBox renvoie les `StrEnum` en `str` : reconvertir (`Duree(...)`).
- Les graines textuelles (`random.Random("…")`) sont déterministes ; `hash()` ne l'est pas d'un processus à l'autre.
- Le moteur refuse un écart entre échantillons plus grand que `pas_echantillon_s` (1 s pour les vrais outils) : la simulation passe `PAS_SIMULATION_S` (15 s) ; un test qui crée une `Session` simulée à la main doit le passer aussi.
- Pause : `pause_demandee` est lu à chaque relevé de charge ; l'essai en cours est clos « non concluant, environnement » (`MOTIF_PAUSE`) après la remise de l'origine, pour être refait à la reprise (jamais instable). `resultats.recherche_en_pause` / `etapes_trouvees` (dernier réglage stable, jamais un réglage vu instable) lisent le journal pour « Appliquer ce qui est déjà trouvé ».
- Invariant : réglage ≠ origine seulement pendant un essai ouvert du journal ; origine remise et relue **avant** le verdict. Ctrl+C est intercepté (statut `arret`) ; une `BaseException` maison sert à imiter la mort du processus dans les tests.
- Surveillant : `LienSurveillant` (côté principal) attend le fichier `surveillant_pret`, lit `arret_surveillant` (alerte) et n'écrit `fin_normale` que si l'origine a été remise. `--sans-surveillant` (caché) seulement pour les tests.
- Carte muette (`CapteursPerdus`, sous-classe d'`ArretSecurite`) : `_tentative` remet l'origine, attend que la carte réponde, puis juge l'essai ; seul un vrai silence arrête la recherche. Panne simulée : `muet_apres_plantage` (nombre d'appels NVML en échec après un plantage). Attendre dans le moteur : `_patienter` ; action lente de Windows : `_pendant` (le signal de vie continue).
- `systeme/verrou.py` : une seule recherche ou écriture à la fois. `interface/materiel.rechercher` et `demarrage_dans` le prennent ; dans la fenêtre, toute écriture passe par `FenetreAccueil._ecrire` (jamais `_avec_pilote`, réservé aux lectures).
- `resultats.recherche_en_pause` renvoie aussi une recherche coupée net (`interrompue=True`) ; `clore_interruption` la transforme en pause avant toute application.
- Dans les tests, `RedemarrageSimule` est repris tout seul par `rechercher_en_simulation` : pour imiter la mort du processus, lever une autre `BaseException`.
- Fichiers relus : `fichiers.lire_json` (None si abîmé) et `Reglage.lu`, jamais `json.loads` tout seul. Une nouvelle clé du journal relue par le logiciel a sa forme dans `journal._FORMES`.
- Origine : `securite/origine.py` (`noter_origine` avant toute écriture, `origine_notee` pour la relire) ; elle peut être celle d'une carte remplacée depuis.
- Programme de Windows : `systeme/commandes.complete([...])`, jamais un nom seul (droits administrateur). Outil de test : `automatique.emplacement_permis`.
- NVML compte ses ouvertures (l'imitation aussi : « Uninitialized » quand toutes sont rendues). Dans la fenêtre, la recherche et le surveillant, chaque `nvmlInit` a son `nvmlShutdown` et chaque `PiloteNvml` son `fermer()` : une ouverture de trop, et la connexion n'est jamais vraiment rouverte.
- Carte muette dans la fenêtre : `CarteReelle.avec_pilote` lève `CarteMuette` ; passer par `FenetreAccueil._avec_pilote` ou `_ecrire`, qui renvoient (False, raison). `_toujours_en_place()` vaut None quand la carte ne répond pas.
- `resultats._poser` est le seul endroit qui applique **et** note un réglage (disque plein : origine remise). « Appliquer ce qui est déjà trouvé » écarte tout réglage `_aussi_pousse` qu'un réglage vu instable.
- Arrêt involontaire = pause, jamais une recherche perdue : `ArretRecherche(…, reprenable=True)` (surveillant, carte muette, outil en panne, erreur imprévue), `Systeme.sur_batterie()`, fenêtre fermée et Windows qui s'éteint (`FenetreAccueil.fin_de_windows`, clé `redemarrage` de l'accord de `reprise_auto`). `ResultatRecherche.demande` : pause voulue par l'utilisateur.
- Remis au démarrage de Windows : seulement un réglage testé avec ce pilote (`demarrage.teste`, `resultats.demarrage_permis`), jamais après un plantage du PC ou du pilote. AMD : la tâche existe dès qu'un réglage est appliqué (`resultats.tache_utile`), pour remettre l'origine.
- Température maximale : toujours `config.seuil_gpu`, jamais `options.temperatures.gpu` tout seul. Outils téléchargés : `automatique.dossier_telecharges`, jamais un dossier où l'utilisateur peut écrire.
- `Materiel.reel` : vraie carte ouverte ; `Materiel.sans_surveillant` ignore alors l'option des tests.
- Surveillant : le silence se compte sur le **contenu** du signal et avec sa propre horloge, jamais sur l'heure d'un fichier (heure changée, veille).
- Fenêtre d'un test fermée par quelqu'un (`ResultatCharge.fenetre_fermee`) : « non concluant, environnement », jamais instable. Dans le moteur, `entree_clavier_souris_depuis` ne sert qu'à cela : bouger la souris n'annule aucun essai.
- Fin de recherche : la mémoire est cherchée avec le cœur à l'origine (`strategies/*._vram`), puis marges → « mesure » → `verifier_final(r, mesure)` → **une seule** « validation ». Un échec fait reculer cœur et mémoire ensemble (`reculer(r, memoire, dernier)`). Premiers passages du score trop froids = préchauffage (`criteres.passages_compares`), sauf en validation.
- Logiciel administrateur : PowerShell seulement par `commandes.powershell`, outil lancé seulement dans un `processus.Groupe` (ferme aussi ses enfants), variables d'environnement dangereuses retirées par `environnement.assainir` (et `installateur/avant_tout.py`, avant tout import de Qt).
- `tests/test_vrai_windows.py` et `scripts/essai_installateur.ps1` ne tournent que sur les machines Windows de GitHub. `tests/fixtures/anciennes_versions` : dossiers écrits par de vraies démos, ne pas les régénérer. Actions GitHub figées par empreinte de commit (`git ls-remote` pour en changer).
- Ventilateurs (SPEC §12 bis) : NVML impose une vitesse fixe, donc un programme permanent en Rust (`ventilateurs/`), le conducteur, et son gardien ; `securite/ventilateurs.py` le lance et l'arrête. `ventilation.Courbe` et `Regulateur` existent aussi en Rust (`courbe.rs`) : modifier les deux, et `tests/fixtures/regulateur.csv`. Ses tests Python (`tests/programme_ventilateurs.py`) le compilent avec `--features essai`. Recherche ou tests : `Effacement` d'abord, sinon le conducteur écrit pendant les mesures. Sous 60 °C, les ventilateurs sont **rendus** à la carte (mode 0 tour), jamais « 0 % » écrit si sa plage ne commence pas à 0. Le choix est dans `ventilation.json`, les préréglages dans `ventilation_mesures.json`.
- `tests/test_cas_limites*.py` : cartes et horloges décrites par une formule, valeurs exactes. Une limite changée exprès s'y change aussi.
- Hook : même un heredoc qui ne fait qu'*éditer* un fichier est bloqué s'il contient un mot interdit (winget, noms d'écriture NVML…) : passer par Write/Edit.
