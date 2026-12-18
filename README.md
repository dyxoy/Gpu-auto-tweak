# gpu-tuner

**Trouver automatiquement le meilleur réglage validé de votre carte graphique, sous Windows.**

gpu-tuner est un logiciel gratuit et open source (GPL-3.0) pour les cartes **NVIDIA GeForce** (GTX 16 / RTX 20 et plus récentes) et **AMD Radeon** (RX 6000 et plus récentes). Ce n'est ni un outil d'overclocking ni un benchmark de plus : c'est un **chef d'orchestre**. Il règle la carte par les interfaces officielles des fabricants (NVML pour NVIDIA, ADLX pour AMD, fournies avec le pilote) et pilote des outils de test reconnus (FurMark, Cinebench, Blender Benchmark, memtest_vulkan, PresentMon, des benchmarks de jeu gratuits), lit leurs résultats, décide si c'est stable, ajuste et recommence.

> **Statut : partie A terminée (développement sur cartes graphiques simulées).** Le logiciel complet fonctionne en simulation : 3 modes pour NVIDIA et AMD, sécurité, reprise après plantage, interface, rapport, installateur (testé avec de faux téléchargements). **Il ne pilote pas encore de vraie carte** : c'est la partie B, après les tests de [TESTS_PC.md](TESTS_PC.md). Voir [SPEC.md](SPEC.md).
>
> Essayer la démonstration (Python 3.12+) :
> ```
> pip install -e ".[dev]"
> python -m gpu_tuner diagnostic --simulation amd
> python -m gpu_tuner rechercher --simulation nvidia --mode oc-uv --duree rapide
> python -m gpu_tuner.interface.gui
> ```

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
