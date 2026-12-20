# gpu-tuner

**Trouver automatiquement le meilleur réglage validé de votre carte graphique, sous Windows.**

gpu-tuner est un logiciel gratuit et open source (GPL-3.0) pour les cartes **NVIDIA GeForce** (GTX 16 / RTX 20 et plus récentes) et **AMD Radeon** (RX 6000 et plus récentes). Ce n'est ni un outil d'overclocking ni un benchmark de plus : c'est un **chef d'orchestre**. Il règle la carte par les interfaces officielles des fabricants (NVML pour NVIDIA, ADLX pour AMD, fournies avec le pilote) et pilote des outils de test reconnus (FurMark, Blender Benchmark, memtest_vulkan, PresentMon, des benchmarks de jeu gratuits), lit leurs résultats, décide si c'est stable, ajuste et recommence.

> **Statut : partie A terminée (développement sur cartes graphiques simulées).** Le logiciel complet fonctionne en simulation : 3 modes pour NVIDIA et AMD, sécurité, reprise après plantage, interface, rapport, installateur (testé avec de faux téléchargements). **Il ne pilote pas encore de vraie carte** : c'est la partie B, après les tests de [TESTS_PC.md](TESTS_PC.md). Voir [SPEC.md](SPEC.md).
>
> Essayer la démonstration (Python 3.12+) :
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
3. À la dernière page, laissez cochée **« Tester mon PC maintenant »**, puis **Terminer**. Plus tard, le test se relance par le menu Démarrer → gpu-tuner → **Tester mon PC (lecture seule)**.
4. Le Bloc-notes s'ouvre sur `C:\gpu-tuner-tests\resultats_partie1.txt` : **Ctrl+A**, **Ctrl+C**, et collez le texte dans la conversation ou dans un [nouveau ticket GitHub](../../issues/new).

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

Les tests suivants (6 à 16) sont décrits pas à pas dans [TESTS_PC.md](TESTS_PC.md). Les parties 2 et 3 (installer les outils de test, puis les lancer aux réglages d'origine, sans rien modifier) se lancent aussi en un clic : `LANCER_PARTIE2.bat` puis `LANCER_PARTIE3.bat`, ou les raccourcis « Tests partie 2 » et « Tests partie 3 » du menu Démarrer. La partie 3 demande l'autorisation administrateur et fait travailler la carte environ 20 minutes. La partie 4 (premiers réglages, minimes et toujours remis à l'origine) se lance par le raccourci « Tests partie 4 - 1 premiers réglages » : environ 3 minutes, puis un redémarrage, après lequel la suite se lance toute seule (NVIDIA seulement pour l'instant). La partie 5 (« Tests partie 5 - outils pilotés par gpu-tuner ») fait lancer les outils de test par gpu-tuner lui-même, environ 10 minutes, sans modifier aucun réglage (à tester sur le PC). La partie 6 (« Tests partie 6 - première recherche automatique ») est la première vraie recherche : 2 à 3 heures, réglages modifiés essai par essai puis remis à l'origine, après la phrase de confirmation tapée (à tester sur le PC).

## Trois modes

1. **Overclocking seul** : performances maximales, sans toucher à la tension.
2. **Overclocking + undervolting** : au moins les performances d'origine, avec moins de watts et de chaleur.
3. **Undervolting seul** : mêmes performances (2 % de perte max par défaut), tension la plus basse possible.

Le résultat s'appelle **« meilleur réglage validé »**, jamais « réglage parfait » : aucun test ne garantit la stabilité dans tous les jeux.

## Sécurité

- Jamais de tension au-dessus de l'origine, de déverrouillage, de flash de BIOS.
- Limite de puissance d'origine, sauf option explicite.
- Arrêt et retour aux réglages d'origine en cas de chaleur excessive, de capteurs muets, de plantage ou d'appui sur « Arrêt ».
- Un processus de surveillance séparé remet les réglages d'origine si le logiciel se fige.
- Après un plantage du PC, l'essai en cours est marqué instable et le PC repart aux réglages d'origine.

L'overclocking et l'undervolting restent à vos risques : un réglage instable peut faire planter un jeu ou le pilote. Enregistrez votre travail avant une recherche.

## Vie privée

Aucune donnée n'est envoyée en ligne. Le logiciel ne se connecte à Internet que pour télécharger, avec votre accord, les outils listés dans [OUTILS_EXTERNES.md](OUTILS_EXTERNES.md), directement chez leurs éditeurs. Vous pouvez exporter un rapport anonymisé.

## Téléchargement et vérification

Les versions seront compilées par GitHub Actions et publiées avec un fichier `SHA256SUMS.txt`. Le programme **n'est pas signé** : Windows SmartScreen peut afficher « éditeur inconnu » (Informations complémentaires → Exécuter quand même). Vérifiez d'abord l'empreinte :

```powershell
Get-FileHash .\gpu-tuner-setup-X.Y.Z.exe
```

et comparez-la à la ligne correspondante de `SHA256SUMS.txt`.

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Le plus utile : **signaler une carte testée avec succès** (modèle « Carte validée »), ce qui retire le bandeau « expérimental » pour sa génération.

## Licence

GPL-3.0-only, voir [LICENSE](LICENSE) et [NOTICE](NOTICE). Les outils externes gardent leur propre licence ; ils ne sont ni copiés dans ce dépôt ni inclus dans l'installateur.
