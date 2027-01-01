# Gpu-auto-tweak

[English](README.md) · **Français**

**Trouver automatiquement le meilleur réglage validé de votre carte graphique, sous Windows.**

Gpu-auto-tweak est un logiciel gratuit et open source (GPL-3.0) pour les cartes **NVIDIA GeForce** (GTX 16, RTX 20 et plus récentes) et **AMD Radeon** (RX 6000, RX 7000, RX 9000). Un clic lance la recherche : il essaie des réglages sur votre carte, les teste longuement, garde le meilleur qui reste stable, puis vous montre ce que vous gagnez. Vous l'appliquez d'un clic, et vous pouvez le garder après chaque redémarrage du PC.

Il règle la carte par l'interface officielle du fabricant, fournie avec le pilote (NVML pour NVIDIA, ADLX pour AMD), et se sert d'outils de test reconnus (FurMark, Blender Benchmark, memtest_vulkan, SuperTuxKart), installés tout seuls.

> **AMD : jamais testé sur une vraie carte AMD.** Ce qui concerne les Radeon (recherche, réglages, ventilateurs) a été écrit d'après la documentation officielle d'AMD et n'a tourné que sur des cartes simulées. Cela peut ne pas marcher, ou pas comme prévu, sur la vôtre : dites-le dans un [ticket GitHub](../../issues/new/choose). Sur un PC qui a une carte NVIDIA et une carte AMD, c'est la carte NVIDIA qui est réglée. Les cartes Intel ne sont pas prises en charge.
>
> **Projet entièrement « vibe codé ».** Tout le code, les tests et la documentation ont été écrits par une IA (Claude), à partir des demandes de l'auteur. Gardez-le en tête, d'autant que le logiciel modifie les réglages de votre carte graphique.
>
> **Testé seulement sur une RTX 5070 pour le moment.** C'est la seule vraie carte sur laquelle il a été essayé. Pour les autres cartes NVIDIA, il n'a tourné que sur des cartes simulées. Toutes les fonctions et les dernières corrections n'ont pas non plus été revérifiées sur cette carte : ce qui reste à vérifier est noté dans [SPEC.md](SPEC.md) et [TESTS_PC.md](TESTS_PC.md). Un problème ? Dites-le dans un [ticket GitHub](../../issues/new/choose).

## Installer et utiliser

1. Page **Releases** du projet (colonne de droite sur GitHub) → téléchargez `Gpu-auto-tweak-setup-….exe` et lancez-le. Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** → **Exécuter quand même** (le programme n'est pas signé, voir « Téléchargement et vérification »).
2. L'installateur télécharge les outils de test (environ 1 Go), puis Gpu-auto-tweak s'ouvre tout seul.
3. Enregistrez votre travail, fermez vos autres applications, choisissez un des trois modes et cliquez sur **LANCER**. La durée estimée est affichée avant de commencer (plusieurs heures : le mieux est de lancer la recherche quand vous n'utilisez pas le PC). Ce qui tourne sur la puce graphique du processeur ne gêne pas les tests ; dans l'onglet **Options**, une case y fait tourner vos navigateurs tant que Gpu-auto-tweak est ouvert (tout est remis comme avant à la fermeture), et une autre permet de compter cette puce aussi.
4. À la fin, la carte est revenue à ses réglages d'origine. Dans **Mes résultats**, regardez les gains mesurés, puis cliquez sur **APPLIQUER**. Pour garder le réglage après un redémarrage, cochez la case en bas de la fenêtre.

Si le PC plante ou redémarre pendant une recherche, c'est prévu : le réglage en cause est écarté, la carte revient à l'origine et la recherche reprend toute seule à l'ouverture de Windows.

## Langues

Le logiciel et son installateur suivent la langue de votre Windows. Pour en prendre une autre, ouvrez l'onglet **Options** et choisissez-la dans la liste : la fenêtre change tout de suite, et votre choix est gardé. Ils parlent 28 langues :

Français, English, Deutsch, Español, Italiano, Português (Brasil), Português (Portugal), Nederlands, Polski, Русский, Українська, Čeština, Magyar, Română, Ελληνικά, Svenska, Türkçe, العربية, اردو, हिन्दी, বাংলা, 简体中文, 繁體中文, 日本語, 한국어, ไทย, Tiếng Việt, Bahasa Indonesia.

Si votre Windows est dans une autre langue, tout est en anglais. Les mots que les joueurs disent partout en anglais, comme « undervolting », restent en anglais, sauf là où la communauté du pays utilise vraiment un autre mot.

Ces traductions ont été écrites par une IA et **n'ont pas encore été relues par des personnes dont c'est la langue**. Une faute ? Dites-le dans un [ticket GitHub](../../issues/new/choose), ou corrigez-la : voir [docs/TRADUCTIONS.md](docs/TRADUCTIONS.md).

## Trois modes

1. **Overclocking (« Plus de performances »)** : plus de performances, plus de chaleur. Fréquences relevées, limite de puissance au maximum permis par le fabricant, tension jamais au-dessus de l'origine. Si la carte ne permet pas de relever cette limite, elle est respectée : le logiciel cherche des fréquences plus hautes avec la même consommation. Un menu « Options » permet de choisir ce qui est réglé : cœur, mémoire (cochés au départ) et undervolting. Avec l'undervolting : si la carte est freinée par sa limite de puissance, une tension plus basse peut la faire aller un peu plus loin ; gardé seulement si la carte va plus vite, et les jeux légers peuvent alors tourner moins vite.
2. **Overclocking + undervolting (« Un peu plus de performances, sans chauffer plus »)** : même chaleur, plus de performances. Tension abaissée, fréquence relevée tant que la consommation en charge reste celle d'origine (+ 3 % au plus).
3. **Undervolting (« Un peu moins de chaleur et de bruit »)** : mêmes performances, moins de chaleur : la fréquence d'origine est gardée, seule la tension baisse, au plus bas que votre carte supporte.

Le résultat s'appelle **« meilleur réglage validé »**, jamais « réglage parfait » : aucun test ne garantit la stabilité dans tous les jeux.

**Pause** : le bouton « Pause » arrête tout de suite et sauvegarde l'avancée. Fermer la fenêtre, éteindre ou redémarrer Windows, débrancher un PC portable : la recherche se met aussi en pause, rien n'est perdu. Même si la recherche s'arrête sans réglage validé, les réglages stables déjà trouvés restent dans « Mes résultats », avec la raison de l'arrêt. Dans « Mes résultats », on peut alors appliquer ce qui est déjà trouvé (pas encore passé le test long : un avertissement le rappelle), puis « Reprendre la recherche » pour repartir de là où elle s'était arrêtée et aller plus loin. La reprise ramène sur l'écran de recherche, avec « Pause » et « Arrêter ». Pendant et après chaque recherche, l'écran liste les réglages stables trouvés avec leurs chiffres exacts (score, watts, degrés, nombre d'essais).

**Vérification longue** : une fois la limite trouvée, le logiciel redescend un peu, puis fait tourner tous les tests en boucle avec ce réglage, pendant 1 h à 1 h 20. Au moindre problème, il baisse encore et recommence.

**Carte refroidie pour la comparaison** : quand le réglage est trouvé, la carte est mesurée à ses réglages d'origine puis avec le nouveau réglage. Avant chacune de ces mesures, les ventilateurs passent à fond jusqu'à ce que la carte soit froide (2 minutes au plus), puis elle les reprend : les deux partent de la même température. La case « Refroidir la carte avant chaque test », en haut de l'accueil, fait de même avant tous les tests de performances de la recherche, qui est alors plus longue et plus bruyante. La vérification longue, elle, se fait toujours carte chaude.

**Recherche rapide** : cochez la case en haut de l'écran pour une montée et une vérification finale plus courtes (1 h 30 à 3 h 30 au lieu de 3 à 5 h environ). Près de la limite, les tests restent aussi longs que d'habitude. Le réglage final est vérifié moins longtemps : un plantage tardif en jeu est un peu plus probable.

**Écran des tests** : avec plusieurs écrans, choisissez dans l'onglet **Options** celui où s'ouvrent les fenêtres des tests. De préférence un écran branché sur la carte à régler. Vous pouvez en changer pendant une recherche, sur l'écran de recherche : la fenêtre du test s'y déplace aussitôt.

**Lancer le soir** : pendant la recherche, cochez « Éteindre le PC quand c'est fini ». À la fin, vous avez 60 secondes pour annuler, puis le PC s'éteint. Le résultat est montré à la prochaine ouverture ; il reste à l'appliquer. « Pause » et « Arrêter » n'éteignent jamais le PC.

**Réglage personnalisé** : dans « Mes résultats », « Entrer mes valeurs… » permet d'appliquer des valeurs connues sans nouvelle recherche : un curseur par réglage (Core Clock, Memory Clock, Power Limit), comme dans les logiciels d'overclocking connus, et une partie « Undervolting » à ouvrir. Un avertissement est affiché avant l'écriture : ce réglage n'est pas testé par Gpu-auto-tweak. Les sécurités restent les mêmes (tension jamais au-dessus de l'origine, limites du fabricant, relecture), et il peut être remis à chaque démarrage.

**Garder le réglage après un redémarrage** : les réglages de la carte s'effacent quand le PC redémarre. Cochez « Garder mon réglage après un redémarrage du PC », en bas de la fenêtre : le réglage appliqué est alors remis tout seul à chaque démarrage de Windows (sauf après un plantage ou une mise à jour du pilote). Rien n'est gardé sans ce clic. Décochez pour arrêter. Après une mise à jour du pilote, le réglage est retiré par sécurité et une notification en bas à droite de l'écran le dit (un clic ouvre Gpu-auto-tweak pour le remettre). Pour le garder quand même, cochez aussi « Même après une mise à jour du pilote ».

**Ventilateurs** (nouveau, onglet « Ventilateurs », cartes de bureau) : choisissez « Silencieux », « Équilibré » ou « Frais », ou dessinez votre propre courbe à la souris. Les trois préréglages sont trouvés par des tests sur votre carte (environ 1 h 30), à 80 % de sa limite de puissance, comme dans un jeu lourd : les vitesses les plus silencieuses sans perte de performances mesurable (moins de 1 %). Avec toutes les courbes, les ventilateurs sont coupés sous 60 °C si la carte sait le faire, et à 100 % à partir de 90 °C. La courbe est suivie même quand la fenêtre est fermée. Si quelque chose ne va pas, la carte reprend ses ventilateurs. Sur une carte AMD, c'est le pilote AMD qui suit la courbe : rien ne tourne en arrière-plan, et c'est lui qui décide quand une carte froide coupe ses ventilateurs. Pas encore essayé sur une vraie carte.

**Point chaud et pâte thermique** (nouveau) : Gpu-auto-tweak lit aussi le point le plus chaud de la puce. S'il dépasse de plus de 30 °C la température de la carte en pleine charge, une remarque conseille de faire changer la pâte thermique si la carte n'est plus sous garantie. Les cartes AMD donnent cette température directement, et les RTX 20, 30 et 40 par leur pilote. Sur les RTX 50, NVIDIA ne la donne plus : Gpu-auto-tweak installe [PawnIO](https://pawnio.eu), un petit pilote gratuit qui sert aussi à d'autres logiciels de surveillance, au début d'une recherche, et le retire tout seul à la fin ou à la pause. Il n'est donc plus là quand vous jouez, alors qu'un anti-triche pourrait le refuser. Si vous aviez déjà PawnIO, il reste en place. NVIDIA ne documente pas cette mesure : elle n'arrête donc jamais un test. Pas encore essayé sur une vraie carte.

## Sécurité

- Jamais de tension au-dessus de l'origine, de déverrouillage, de flash de BIOS.
- Limite de puissance d'origine, sauf en mode 1 (« Plus de performances ») : au plus le maximum permis par le fabricant de la carte.
- Arrêt et retour aux réglages d'origine en cas de chaleur excessive, de capteurs muets, de plantage ou d'appui sur « Arrêt ».
- Un processus de surveillance séparé remet les réglages d'origine si le logiciel se fige.
- Après un plantage du PC, l'essai en cours est marqué instable et le PC repart aux réglages d'origine.
- Une seule recherche à la fois : une seconde fenêtre refuse de toucher à la carte.
- Ce qui vient d'Internet est contrôlé : connexions chiffrées seulement, outils et mises à jour vérifiés par leur empreinte. Des résultats de la communauté, le logiciel ne garde que des nombres, dans des limites sûres.

L'overclocking et l'undervolting restent à vos risques : un réglage instable peut faire planter un jeu ou le pilote. Enregistrez votre travail avant une recherche.

## Vie privée et mises à jour

**Mettre à jour** : quand une nouvelle version normale existe, un bouton apparaît en haut à droite. Un clic : Gpu-auto-tweak télécharge la nouvelle version, la vérifie et l'installe pendant que la fenêtre reste ouverte, puis la nouvelle version prend sa place. Pas d'installateur à lancer, rien à accepter de nouveau. Résultats, réglage et cases cochées sont gardés. Rien ne s'installe sans votre clic.

**Bêtas** : les bêtas sont des versions d'essai (les « démos »), avec les dernières nouveautés mais moins testées. Pour les recevoir, cochez « Je veux les versions bêta » dans l'onglet « Options » : à côté apparaît « Mettre à jour » si une bêta plus récente existe, « Rechercher les mises à jour » sinon. Le bouton en haut à droite est réservé aux versions normales.

**Désinstaller** : si vous désinstallez puis réinstallez, les résultats restent et le logiciel propose de remettre votre réglage.

**Résultats de la communauté** : dans « Mes résultats », chaque mode montre le gain obtenu par ceux qui ont la même carte. Pour ajouter le vôtre : « Partager mon résultat » ouvre une page GitHub déjà remplie, que vous validez avec votre compte GitHub (gratuit). Seuls la carte, le mode, les gains mesurés, le réglage trouvé et la version du logiciel sont partagés ; ils sont publics, avec votre pseudo. Sans ce clic, rien n'est partagé.

Dès que deux personnes ont partagé leur réglage pour la même carte et le même mode, une nouvelle recherche part d'un des réglages les plus prudents pour faire moins d'essais. Rien n'est appliqué sans test : tout est vérifié sur votre carte.

Le logiciel n'envoie aucune donnée tout seul. Il ne se connecte à Internet que pour trois choses : lire les résultats de la communauté sur GitHub (quand « Mes résultats » s'affiche et au début d'une recherche), demander à GitHub, une fois à chaque ouverture de la fenêtre, s'il existe une nouvelle version (jamais au démarrage de Windows ; de nouveau si vous cliquez sur « Chercher de nouveau » ou installez une mise à jour), et télécharger les outils listés dans [OUTILS_EXTERNES.md](OUTILS_EXTERNES.md), directement chez leurs éditeurs, vérifiés par leur empreinte. Vous pouvez exporter un rapport anonymisé.

## Téléchargement et vérification

Les versions sont compilées par GitHub Actions et publiées dans **Releases** avec un fichier `SHA256SUMS.txt`. Le programme **n'est pas signé** : Windows SmartScreen peut afficher « éditeur inconnu » (Informations complémentaires → Exécuter quand même). Vérifiez d'abord l'empreinte :

```powershell
Get-FileHash .\Gpu-auto-tweak-setup-X.Y.Z.exe
```

et comparez-la à la ligne correspondante de `SHA256SUMS.txt`.

## Aider le projet en testant votre PC (5 minutes, lecture seule)

Ces tests **lisent** des informations sur votre carte graphique, sans modifier aucun réglage. Ils servent à vérifier que le logiciel comprend bien votre modèle de carte.

**Méthode la plus simple** : une fois Gpu-auto-tweak installé, menu Démarrer → Gpu-auto-tweak → Tests avancés → **Tester mon PC (lecture seule)**. Le Bloc-notes s'ouvre sur le fichier des résultats : **Ctrl+A**, **Ctrl+C**, et collez le texte dans un [nouveau ticket GitHub](../../issues/new/choose).

**Autre méthode, sans installateur** (Python à installer soi-même) :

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
3. Collez le texte dans un [nouveau ticket GitHub](../../issues/new/choose). Le fichier ne contient ni numéro de série ni nom d'ordinateur.
4. Appuyez sur une touche dans la fenêtre noire pour la fermer.

**En cas de problème**
- *« Le fichier outils_pc\partie1_lecture.ps1 est introuvable »* : le ZIP n'a pas été extrait. Refaites l'étape 2 (clic droit → Extraire tout), puis lancez le fichier depuis le dossier extrait.
- *« Python n'est pas installé »* alors que vous venez de l'installer : fermez la fenêtre noire et relancez `LANCER_TESTS.bat`. Si le message revient, réinstallez Python depuis python.org.
- *Une erreur rouge s'affiche* : copiez-la aussi et envoyez-la. C'est une information utile.

Les tests suivants (6 à 16) sont décrits pas à pas dans [TESTS_PC.md](TESTS_PC.md). Les raccourcis « Tests partie … » du menu Démarrer ont été retirés : les parties se relancent par les scripts du dossier `outils_pc` (voir TESTS_PC.md) ou `LANCER_PARTIE2.bat` / `LANCER_PARTIE3.bat` (à tester sur le PC).

## Essayer sans carte (développeurs)

Démonstration sur une carte simulée (Python 3.12 ou plus) :
```
pip install -e ".[dev]"
python -m gpu_tuner diagnostic --simulation nvidia
python -m gpu_tuner rechercher --simulation nvidia --mode oc-uv --duree rapide
python -m gpu_tuner.interface.gui
```

`python -m gpu_tuner --langue en …` impose une langue (`en`, `de`, `pt-BR`…).

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Le plus utile : **signaler une carte testée avec succès** (modèle « Carte validée »), ce qui retire le bandeau « expérimental » pour sa génération, et **corriger une traduction** dans votre langue ([docs/TRADUCTIONS.md](docs/TRADUCTIONS.md)).

## Licences

**Gpu-auto-tweak est un logiciel libre, sous licence [GPL-3.0](LICENSE).** En clair :
- vous pouvez l'utiliser gratuitement, l'étudier, le modifier et le partager ;
- si vous distribuez une version modifiée, elle doit rester sous GPL-3.0, avec son code source ;
- il est fourni **sans aucune garantie** : vous l'utilisez à vos risques.

Le texte de la licence fait foi, ce résumé non. Le code source exact de chaque version est sur cette page, à l'étiquette du même nom.

**Ce qui est inclus dans l'installateur**

| Composant | Sert à | Licence |
|---|---|---|
| Python | Faire tourner le logiciel | PSF |
| Qt / PySide6 | La fenêtre | LGPL-3.0 (bibliothèques non modifiées, remplaçables) |
| nvidia-ml-py | Parler au pilote NVIDIA | BSD |
| amd-adlx | Parler au pilote AMD | MIT |
| PawnIO | Lire le point chaud des RTX 50, pendant une recherche seulement | GPL-2.0 ou plus récente, avec exceptions |
| Module « Nvidia » de PawnIO | Pareil | LGPL-2.1 ou plus récente |
| Lanceur de PyInstaller | Démarrer les `.exe` | GPL-2.0 ou plus récente, avec exception |
| Inno Setup | L'installateur et ses traductions | Licence Inno Setup |
| Chakra Petch, Titillium Web | Les polices de caractères | SIL OFL 1.1 |
| memtest_vulkan | Tester la mémoire vidéo | zlib |

**Ce qui est téléchargé chez l'éditeur pendant l'installation**

| Outil | Sert à | Licence |
|---|---|---|
| FurMark 2 (Geeks3D) | Chauffer la carte | Propriétaire, gratuit. **Usage professionnel : lisez d'abord sa licence** |
| Blender Benchmark (Blender Foundation) | Mesurer les performances | GPL pour Blender |
| SuperTuxKart (SuperTuxKart Team), facultatif | Tester avec un jeu | GPL-3.0 ; images et sons sous GPL, CC-BY, CC-BY-SA ou domaine public |

Ces outils restent la propriété de leurs éditeurs. Gpu-auto-tweak ne les modifie pas : il les lance comme des programmes séparés. Détails : [NOTICE](NOTICE), [licences des composants](donnees/licences), [licences des outils](donnees/LICENCES_OUTILS.txt), [liste des outils](OUTILS_EXTERNES.md). Les mêmes textes sont copiés dans le dossier du programme installé.

**Marques** : NVIDIA, GeForce et RTX sont des marques de NVIDIA Corporation ; AMD et Radeon, d'Advanced Micro Devices, Inc. Gpu-auto-tweak est un projet indépendant, ni affilié à ces entreprises, ni approuvé par elles.

## Publier une version (mainteneur)

GitHub → **Actions** → **publication** → **Run workflow**, depuis la branche `main` :
- version de démonstration : `vX.Y.Z-demoN` (par exemple `v0.1.0-demo14`), publiée comme pré-version ;
- vraie version : `vX.Y.Z` (par exemple `v0.1.0`), et dans le champ de confirmation, exactement `PUBLIER v0.1.0`. Sans cette phrase, le bouton refuse.

Le numéro affiché par `gpu-tuner --version` est celui de l'étiquette. Le texte de la page de la version est dans `.github/notes/`.
