# Gpu-auto-tweak

**Trouver automatiquement le meilleur réglage validé de votre carte graphique, sous Windows.**

Gpu-auto-tweak est un logiciel gratuit et open source (GPL-3.0) pour les cartes **NVIDIA GeForce** (GTX 16 / RTX 20 et plus récentes) et, à titre expérimental, **AMD Radeon** (RX 6000 et plus récentes). Ce n'est ni un outil d'overclocking ni un benchmark de plus : c'est un **chef d'orchestre**. Il règle la carte par les interfaces officielles des fabricants (NVML pour NVIDIA, ADLX pour AMD, fournies avec le pilote) et pilote des outils de test reconnus (FurMark, Blender Benchmark, memtest_vulkan, SuperTuxKart), lit leurs résultats, décide si c'est stable, ajuste et recommence. Un seul bouton : les outils s'installent tout seuls, la recherche dure 2 à 3 heures, le meilleur réglage validé est appliqué et remis à chaque démarrage de Windows.

> **Statut : version 0.1.0 en préparation.** Le pilotage d'une vraie carte NVIDIA est écrit et une partie a été vérifiée sur une RTX 5070 (lecture, premiers réglages, outils de test aux réglages d'origine). Les recherches complètes dans les trois modes, la phase de jeu, l'installation automatique des outils et l'application au démarrage restent à tester sur le PC ([TESTS_PC.md](TESTS_PC.md)). AMD n'a encore été essayé sur aucune vraie carte. Voir [SPEC.md](SPEC.md).
>
> Essayer la démonstration sur une carte simulée (Python 3.12+) :
> ```
> pip install -e ".[dev]"
> python -m gpu_tuner diagnostic --simulation amd
> python -m gpu_tuner rechercher --simulation nvidia --mode oc-uv --duree rapide
> python -m gpu_tuner.interface.gui
> ```

## Tuto : aider le projet en testant votre PC (5 minutes, lecture seule)

Ces tests **lisent** des informations sur votre carte graphique NVIDIA, sans modifier aucun réglage. Ils servent à préparer la partie B (le pilotage d'une vraie carte). Rien n'a encore été essayé sur un vrai PC : à tester sur le PC.

**Méthode la plus simple : l'installateur (Python inclus, rien d'autre à installer)**
1. Page **Releases** du projet (colonne de droite sur GitHub) → dernière version de démonstration → téléchargez `gpu-tuner-setup-….exe`.
2. Lancez-le. Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** → **Exécuter quand même** (programme non signé). Suivez l'installation.
3. Une fois les outils de test téléchargés, Gpu-auto-tweak s'ouvre tout seul : cliquez sur **Terminer** pour fermer l'installateur.
4. Pour ces tests en lecture seule : menu Démarrer → Gpu-auto-tweak → Tests avancés → **Tester mon PC (lecture seule)**. Le Bloc-notes s'ouvre sur `C:\gpu-tuner-tests\resultats_partie1.txt` : **Ctrl+A**, **Ctrl+C**, et collez le texte dans la conversation ou dans un [nouveau ticket GitHub](../../issues/new).

**Autre méthode, sans installateur** (Python à installer soi-même), si aucune version n'est encore publiée :

**1. Installer Python (une seule fois)**
1. Allez sur **python.org** → **Downloads** → **Windows**, et téléchargez l'installateur **Python 3.12** (« Windows installer (64-bit) »). Prenez bien la version du site : celle du Microsoft Store n'a pas la commande `py` dont le script a besoin.
2. Lancez l'installateur. En bas de la première fenêtre, cochez **« Add python.exe to PATH »**, puis cliquez sur **Install Now**.
3. À la fin, cliquez sur **Close**.

Sans Python, les tests 1 à 4 fonctionnent quand même ; seul le test 5 est sauté.

**2. Télécharger le projet**
1. En haut de cette page GitHub, cliquez sur le bouton vert **Code**, puis **Download ZIP**.
2. Dans vos Téléchargements, faites un clic droit sur `Gpu-auto-tweak-main.zip` → **Extraire tout…**, tapez `C:\gpu-tuner` comme destination, puis **Extraire**.
3. Si vous l'aviez déjà téléchargé avant, retéléchargez-le : les scripts changent souvent.

**3. Lancer les tests**
1. Ouvrez le dossier `C:\gpu-tuner\Gpu-auto-tweak-main`.
2. Double-cliquez sur **`LANCER_TESTS.bat`**. Si les extensions sont masquées, le fichier s'appelle juste `LANCER_TESTS`, avec une icône d'engrenage.
3. Si Windows affiche « Windows a protégé votre ordinateur », cliquez sur **Informations complémentaires**, puis **Exécuter quand même**. C'est l'avertissement normal pour un fichier venu d'Internet.
4. Une fenêtre noire s'ouvre et affiche les tests. Attendez environ une minute.

**4. Envoyer le résultat**
1. À la fin, le Bloc-notes s'ouvre sur `C:\gpu-tuner-tests\resultats_partie1.txt`.
2. Faites **Ctrl+A** (tout sélectionner), puis **Ctrl+C** (copier).
3. Collez le texte dans la conversation, ou dans un [nouveau ticket GitHub](../../issues/new). Le fichier ne contient ni numéro de série ni nom d'ordinateur.
4. Appuyez sur une touche dans la fenêtre noire pour la fermer.

**En cas de problème**
- *« Le fichier outils_pc\partie1_lecture.ps1 est introuvable »* : le ZIP n'a pas été extrait. Refaites l'étape 2 (clic droit → Extraire tout), puis lancez le fichier depuis le dossier extrait.
- *« Python n'est pas installé »* alors que vous venez de l'installer : fermez la fenêtre noire et relancez `LANCER_TESTS.bat`. Si le message revient, réinstallez Python depuis python.org.
- *Une erreur rouge s'affiche* : copiez-la aussi et envoyez-la. C'est une information utile.

Les tests suivants (6 à 16) sont décrits pas à pas dans [TESTS_PC.md](TESTS_PC.md). Les raccourcis « Tests partie … » du menu Démarrer ont été retirés : les parties se relancent par les scripts du dossier `outils_pc` (voir TESTS_PC.md) ou `LANCER_PARTIE2.bat` / `LANCER_PARTIE3.bat` (à tester sur le PC).

## Trois modes

1. **Overclocking (« Plus de performances »)** : plus de performances, plus de chaleur. Fréquences relevées, limite de puissance au maximum permis par le fabricant, tension jamais au-dessus de l'origine.
2. **Overclocking + undervolting (« Un peu plus de performances, sans chauffer plus »)** : même chaleur, plus de performances. Tension abaissée, fréquence relevée tant que la consommation en charge reste celle d'origine (+ 3 % au plus).
3. **Undervolting (« Un peu moins de chaleur et de bruit »)** : mêmes performances (2 % de perte max par défaut), moins de chaleur, avec la tension la plus basse possible.

Le résultat s'appelle **« meilleur réglage validé »**, jamais « réglage parfait » : aucun test ne garantit la stabilité dans tous les jeux.

**Pause** : le bouton « Pause » arrête tout de suite et sauvegarde l'avancée. Dans « Mes résultats », on peut alors appliquer ce qui est déjà trouvé (pas encore passé le test long : un avertissement le rappelle), puis « Reprendre la recherche » pour repartir de là où elle s'était arrêtée et aller plus loin. La reprise ramène sur l'écran de recherche, avec « Pause » et « Arrêter ». Pendant et après chaque recherche, l'écran liste les réglages stables trouvés avec leurs chiffres exacts (score, watts, degrés, nombre d'essais).

**Réglage personnalisé** : dans « Mes résultats », « Entrer mes valeurs… » permet d'appliquer des valeurs connues sans nouvelle recherche : un curseur par réglage (Core Clock, Memory Clock, Power Limit), comme dans les logiciels d'overclocking connus, et une partie « Undervolting » à ouvrir. Un avertissement est affiché avant l'écriture : ce réglage n'est pas testé par gpu-tuner. Les sécurités restent les mêmes (tension jamais au-dessus de l'origine, limites du fabricant, relecture), et il peut être remis à chaque démarrage.

**Garder le réglage après un redémarrage** : les réglages de la carte s'effacent quand le PC redémarre. Cochez « Garder mon réglage après un redémarrage du PC », en bas de la fenêtre : le réglage appliqué est alors remis tout seul à chaque démarrage de Windows (sauf après un plantage ou une mise à jour du pilote). Rien n'est gardé sans ce clic. Décochez pour arrêter. Après une mise à jour du pilote, le réglage est retiré par sécurité et une notification en bas à droite de l'écran le dit (un clic ouvre Gpu-auto-tweak pour le remettre). Pour le garder quand même, cochez aussi « Même après une mise à jour du pilote ».

## Sécurité

- Jamais de tension au-dessus de l'origine, de déverrouillage, de flash de BIOS.
- Limite de puissance d'origine, sauf option explicite.
- Arrêt et retour aux réglages d'origine en cas de chaleur excessive, de capteurs muets, de plantage ou d'appui sur « Arrêt ».
- Un processus de surveillance séparé remet les réglages d'origine si le logiciel se fige.
- Après un plantage du PC, l'essai en cours est marqué instable et le PC repart aux réglages d'origine.

L'overclocking et l'undervolting restent à vos risques : un réglage instable peut faire planter un jeu ou le pilote. Enregistrez votre travail avant une recherche.

## Vie privée

**Mettre à jour** : quand une nouvelle version existe, un bouton apparaît en haut à droite. Téléchargez, fermez Gpu-auto-tweak et lancez le fichier par-dessus l'ancienne version, sans désinstaller : résultats, réglage et cases cochées sont gardés. Si vous désinstallez puis réinstallez, les résultats restent et le logiciel propose de remettre votre réglage.

**Résultats de la communauté** : dans « Mes résultats », chaque mode montre le gain obtenu par ceux qui ont la même carte. Pour ajouter le vôtre : « Partager mon résultat » ouvre une page GitHub déjà remplie, que vous validez avec votre compte GitHub (gratuit). Seuls la carte, le mode, les gains mesurés et la version du logiciel sont partagés ; ils sont publics, avec votre pseudo. Sans ce clic, rien n'est partagé.

Le logiciel n'envoie aucune donnée tout seul. Il ne se connecte à Internet que pour trois choses : lire les résultats de la communauté sur GitHub (quand « Mes résultats » s'affiche), demander à GitHub, une fois à chaque ouverture de la fenêtre, s'il existe une nouvelle version (jamais au démarrage de Windows), et télécharger les outils listés dans [OUTILS_EXTERNES.md](OUTILS_EXTERNES.md), directement chez leurs éditeurs, vérifiés par leur empreinte. Vous pouvez exporter un rapport anonymisé.

## Téléchargement et vérification

Les versions sont compilées par GitHub Actions et publiées dans **Releases** avec un fichier `SHA256SUMS.txt`. Le programme **n'est pas signé** : Windows SmartScreen peut afficher « éditeur inconnu » (Informations complémentaires → Exécuter quand même). Vérifiez d'abord l'empreinte :

```powershell
Get-FileHash .\gpu-tuner-setup-X.Y.Z.exe
```

et comparez-la à la ligne correspondante de `SHA256SUMS.txt`.

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Le plus utile : **signaler une carte testée avec succès** (modèle « Carte validée »), ce qui retire le bandeau « expérimental » pour sa génération.

## Licence

GPL-3.0-only, voir [LICENSE](LICENSE) et [NOTICE](NOTICE). Les outils externes gardent leur propre licence ([donnees/LICENCES_OUTILS.txt](donnees/LICENCES_OUTILS.txt)) ; ils ne sont pas copiés dans ce dépôt. Seul memtest_vulkan (licence zlib) est inclus dans l'installateur, les autres sont téléchargés chez leur éditeur.

## Publier une version (mainteneur)

GitHub → **Actions** → **publication** → **Run workflow**, depuis la branche `main` :
- version de démonstration : `vX.Y.Z-demoN` (par exemple `v0.1.0-demo14`), publiée comme pré-version ;
- vraie version : `vX.Y.Z` (par exemple `v0.1.0`), et dans le champ de confirmation, exactement `PUBLIER v0.1.0`. Sans cette phrase, le bouton refuse.

Le numéro affiché par `gpu-tuner --version` est celui de l'étiquette.
