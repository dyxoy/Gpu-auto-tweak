# Translations · Traductions

**[English](#correct-a-translation)** · **[Français](#corriger-une-traduction)**

Gpu-auto-tweak speaks 28 languages and follows the language of Windows. The translations were written by an AI and **have not been proofread by native speakers yet**: your corrections are precious.

## Correct a translation

**The easy way**: open the [“Correct a translation”](../../../issues/new?template=traduction.yml) form and say what is wrong. That is enough.

**By yourself**, on the GitHub website, without installing anything:
1. Open the file of your language in [`donnees/langues`](../donnees/langues) (for example `de.json`) and click the pencil.
2. On each line, the French text is on the left and your language on the right: `"Arrêter": "Stoppen"`. **Only change the right side.** The left side is how the software finds the text.
3. Click **Commit changes…**, then **Propose changes**. The checks run by themselves and say if something is wrong.

Rules, all checked automatically:
- Keep what is between braces as it is: `{duree}`, `{carte}`, `{n}`… The software replaces it with a value. You can move it in the sentence.
- Keep each `\n` (new line).
- Keep these names in English: Core Clock, Memory Clock, Power Limit (custom settings), and the names of programs and brands.
- When a sentence quotes a button (« Mes résultats »), use exactly the name this button has in your language.
- A list `["…", "…"]` holds the plural forms of your language, in the order of the [Unicode plural rules](https://www.unicode.org/cldr/charts/latest/supplemental/language_plural_rules.html) (one, few, many…).
- Thai: words are separated by an invisible space (U+200B), because Windows does not know where to cut the lines.
- Short texts are buttons: keep them about as short as in English.

With Python 3.12 or newer, `python scripts/traductions.py` does the same checks on your computer. With the development packages installed, `python -m tests.galerie pictures de` saves a picture of every window in German.

Use the words that players really say in your country. If they say “undervolting” in English, keep it in English.

## Corriger une traduction

**Le plus simple** : ouvrez le modèle [« Corriger une traduction »](../../../issues/new?template=traduction.yml) et dites ce qui ne va pas. Cela suffit.

**Soi-même**, sur le site de GitHub, sans rien installer : ouvrez le fichier de la langue dans [`donnees/langues`](../donnees/langues), cliquez sur le crayon, changez **seulement la partie droite** de la ligne (la partie gauche est le texte français, qui sert de repère au logiciel), puis **Commit changes…** → **Propose changes**. Les contrôles se lancent tout seuls. Mêmes règles que ci-dessus : garder ce qui est entre accolades, les `\n`, les noms propres et le nom exact des boutons.

## Quelles langues ?

Une **grande langue**, ici, est une langue qui remplit au moins une de ces conditions :
1. au moins **100 millions** de personnes la parlent dans le monde (langue maternelle ou apprise) ;
2. au moins **10 millions** de personnes la parlent en Europe ;
3. elle est un peu sous les 100 millions, mais c'est la langue d'un grand pays de joueurs sur PC : vietnamien, turc, coréen, thaï.

| Langue | Fichier | Dans le monde (millions) | En Europe (millions) |
|---|---|---|---|
| Anglais | `en` | 1 530 | 285 |
| Chinois (simplifié et traditionnel) | `zh-Hans`, `zh-Hant` | 1 180 | |
| Hindi | `hi` | 609 | |
| Espagnol | `es` | 559 | 69 |
| Arabe | `ar` | 335 | |
| Français | (dans le code) | 312 | 124 |
| Bengali | `bn` | 284 | |
| Portugais (Brésil et Portugal) | `pt-BR`, `pt-PT` | 267 | 11 |
| Russe | `ru` | 253 | 180 |
| Indonésien | `id` | 252 | |
| Ourdou | `ur` | 231 à 313 | 2 |
| Allemand | `de` | 135 à 143 | 138 |
| Japonais | `ja` | 118 à 125 | |
| Vietnamien | `vi` | 92 | |
| Turc | `tr` | 82 | 4 |
| Coréen | `ko` | 79 | |
| Italien | `it` | 70 | 68 |
| Thaï | `th` | 56 | |
| Polonais | `pl` | 42 | 41 |
| Néerlandais | `nl` | 33 | 32 |
| Ukrainien | `uk` | 25 | 25 |
| Roumain | `ro` | 20 | 20 |
| Suédois | `sv` | 13 | 13 |
| Tchèque | `cs` | 13 | 13 |
| Hongrois | `hu` | 12 | 12 |
| Grec | `el` | 12 | 11 |

Sources (22/12/2026). Dans le monde : *Ethnologue 2025* pour les dix premières ([résumé](https://affairscloud.com/?p=316253)) ; une édition plus ancienne ([Berlitz](https://www.berlitz.com/en-uy/blog/most-spoken-languages-world)) et [Unicode CLDR](https://github.com/unicode-org/cldr/blob/main/common/supplemental/supplementalData.xml) pour les trois qui ont deux nombres ; Unicode CLDR pour les suivantes. En Europe : calcul fait avec Unicode CLDR (58 pays et territoires, Russie comprise). Ce sont des estimations, qui changent d'une source à l'autre.

**Juste à côté de la limite**, pas encore faites :
- dans le monde, le swahili (87 millions selon Ethnologue 2025), le marathi, le télougou, le tamoul, le persan, le javanais et le pendjabi, qu'Ethnologue compte comme plusieurs langues. Unicode, qui compte autrement, en met trois au-dessus de 100 millions : pendjabi, swahili, télougou ;
- en Europe (5 à 8 millions), le serbe, le catalan, le bulgare, le danois, le slovaque, l'albanais, le croate, le finnois et le norvégien.

Un Windows dans une de ces langues affiche le logiciel dans la langue suivante de la liste de Windows, sinon en anglais.

## Quels mots restent en anglais ?

Règle : le mot anglais, sauf si les joueurs du pays disent vraiment autre chose. Vérifié sur des forums et des sites de matériel de chaque pays ; pour l'hindi, le bengali et l'ourdou, aucune source solide n'a été trouvée : mot anglais écrit dans leur alphabet.

| Langue | Undervolting | Overclocking | Vu chez |
|---|---|---|---|
| Allemand | Undervolting | Overclocking | [ComputerBase](https://www.computerbase.de/forum/threads/rtx-5070ti-undervolting.2257637/), [PCGH](https://www.pcgameshardware.de/Geforce-RTX-4080-16GB-Grafikkarte-279171/News/Anleitung-Undervolting-PCGH-Extreme-1411233/) |
| Espagnol | Undervolt | Overclock | [Profesional Review](https://www.profesionalreview.com/2019/04/27/undervolting-que-es/), [El Chapuzas](https://foro.elchapuzasinformatico.com/threads/rtx-3070-undervolt-overclock.119140/page-5) |
| Italien | Undervolt | Overclock | [Tom's Hardware Italia](https://forum.tomshw.it/threads/undervolt-rtx-ampere-ada-lovelace.842772/) |
| Portugais (Brésil) | Undervolt | Overclock | [Canaltech](https://canaltech.com.br/hardware/undervolt-em-placa-de-video-como-diminuir-a-temperatura-sem-perder-performance/) |
| Portugais (Portugal) | Undervolt | Overclock | [ZWAME](https://forum.zwame.pt/threads/overclock-undervolting-vega-56.1032791/) |
| Néerlandais | Undervolten | Overklokken | [tech-insider](https://tech-insider.org/msi-afterburner-overklokken-gpu-2026/) |
| Polonais | Undervolting | **Podkręcanie** | [PurePC](https://www.purepc.pl/nvidia-geforce-rtx-4090-jak-karta-graficzna-radzi-sobie-z-nizszym-power-limitem-i-undervoltingiem-zaskakujaco-dobrze), [ITHardware](https://ithardware.pl/poradniki/poradnik_optymalizacji_ustawien_amd_navi_podkrecanie_oraz_undervolting-11674.html) |
| Russe | Андервольт | **Разгон** | [ASUS ROG](https://rog.asus.com/ru/articles/guides/how-to-undervolt-your-graphics-card-with-gpu-tweak-iii-for-lower-temperatures/), [Т—Ж](https://t-j.ru/undervolting/) |
| Ukrainien | Андервольт | **Розгін** | [Overclockers.ua](https://www.overclockers.ua/ua/news/geforce-rtx-5070-ti-record-undervolting-143w-power/), [Telemart](https://telemart.ua/ua/reviews/razgon-videokarty-nvidia-i-amd-osobennosti-i-sovety.html) |
| Tchèque | Undervolting | **Přetaktování** | [Cnews](https://www.cnews.cz/clanky/undervolting-se-vraci-tiche-pc-nekdy-zacina-tim-ze-uberete-par-wattu/), [PCTuning](https://pctuning.cz/article/pretaktovani-radeon-rx-7700-xt-jak-zvysit-vykon-a-snizit-hlucnost-nebo-spotrebu?chapter=7) |
| Hongrois | **Alulfeszelés** | **Túlhajtás** | [Logout](https://logout.hu/bejegyzes/bobalazs_rtx_4070_super_undervolting_and_overclocking_alulf.html) |
| Roumain | Undervolting | Overclocking | [lab501](https://forum.lab501.ro/showthread.php?t=27240) |
| Grec | Undervolt | Overclock | [TheLab](https://www.thelab.gr/forums/topic/6662-%CE%BF%CE%B4%CE%B7%CE%B3%CE%BF%CF%83-overclocking/), [Insomnia](https://www.insomnia.gr/forums/topic/795081-undervolt-rx580/page/2/) |
| Suédois | Undervoltning | **Överklockning** | [SweClockers](https://www.sweclockers.com/forum/trad/1738932-snabbkoll-undervoltar-du) |
| Turc | Undervolt | Overclock | [DonanımHaber](https://www.donanimhaber.com/cpu-ve-gpu-voltaj-dusurme-ne-ise-yarar-nasil-yapilir--150416) |
| Arabe | Undervolt | **كسر السرعة** | [Arabhardware](https://arabhardware.net/articles/kaveri-overclocking-guide) |
| Ourdou | انڈر وولٹنگ | اوور کلاکنگ | |
| Hindi | अंडरवोल्टिंग | ओवरक्लॉकिंग | |
| Bengali | আন্ডারভোল্টিং | ওভারক্লকিং | |
| Chinois simplifié | **降压** | **超频** | [知乎](https://zhuanlan.zhihu.com/p/12887912004), [什么值得买](https://post.smzdm.com/p/a8pdrdm7/) |
| Chinois traditionnel | **降壓** | **超頻** | [巴哈姆特](https://forum.gamer.com.tw/C.php?bsn=60030&snA=585356), [Mobile01](https://www.mobile01.com/topicdetail.php?f=298&t=6520795) |
| Japonais | **低電圧化** | オーバークロック | [Qiita](https://qiita.com/osorezugoing/items/32efcdf5fd0a16a1ff02), [ちもろぐ](https://chimolog.co/bto-gpu-overclocking/) |
| Coréen | 언더볼팅 | 오버클럭 | [ITWorld](https://www.itworld.co.kr/news/223579) |
| Thaï | Undervolt | โอเวอร์คล็อก | [Notebookspec](https://notebookspec.com/web/330707-overclock-notebook-laptop), [Extreme IT](https://www.extremeit.com/msi-afterburner-overclock-gpu/) |
| Vietnamien | Undervolt | **Ép xung** | [VOZ](https://voz.vn/t/huong-dan-undervolt-cpu-gpu-ha-nhiet-cho-may-tinh-vao-he.93319/), [GearVN](https://gearvn.com/blogs/cong-nghe/undervolt-la-gi-khi-nao-ban-can-undervolt-cho-cpu-va-gpu) |
| Indonésien | Undervolt | Overclock | [Pemmz](https://pemmzchannel.com/2022/07/02/cara-undervolt-kartu-grafis-untuk-performa-terbaik/), [JagatOC](https://oc.jagatreview.com/2016/07/eksperimen-undervolting-radeon-rx480-dengan-wattman-turunkan-konsumsi-daya/) |

En **gras** : un mot du pays, et non l'anglais. Partout, « Core Clock », « Memory Clock » et « Power Limit » (réglage personnalisé) restent en anglais, comme dans les logiciels connus, ainsi que MHz, W et °C.

## Comment la langue est choisie

0. Une langue choisie dans l'onglet « Options » passe avant tout : elle est gardée dans `langue.json`, dans le dossier des données (`%LOCALAPPDATA%\gpu-tuner`), et vaut aussi pour les notifications au démarrage de Windows. « Automatique, comme Windows » : la suite.
1. Le logiciel lit la liste des langues d'affichage de Windows, dans l'ordre choisi par l'utilisateur.
2. Il prend la première qui soit traduite. Les variantes suivent leur langue : français du Canada → français ; chinois de Taïwan ou de Hong Kong → traditionnel ; portugais du Brésil à part, les autres → Portugal.
3. Aucune n'est traduite : anglais.

L'installateur suit toujours la langue d'affichage de Windows (les raccourcis du menu Démarrer aussi). Sans choix dans « Options », si la langue de Windows change, celle du logiciel change aussi, au lancement suivant. En ligne de commande : `gpu-tuner-cli --langue de diagnostic`. La lecture de la langue est vérifiée sur un vrai Windows en anglais à chaque modification (GitHub Actions) ; sur un Windows dans une autre langue : à tester sur le PC.

Ce qui reste en français ou en anglais :
- les messages techniques (console, panne rare) existent en français et en anglais seulement ;
- l'aide des commandes, les commandes de développement et les tests du PC (`outils_pc`) sont en français ;
- les tickets de la communauté gardent leurs titres français (« Carte », « Performances (%) »…) : les anciennes versions du logiciel les lisent.

## Ajouter un texte ou une langue (développement)

**Un texte** : l'écrire en français dans le code, en phrase entière, dans `tr("…")` (`trn` pour un pluriel, `trt` pour un message technique, `a_traduire` pour une constante ; voir `gpu_tuner/langue.py`). Puis l'ajouter à chaque `donnees/langues/*.json` : `python scripts/traductions.py` dit ce qui manque, `--manquants de` le liste. Aucune décision du logiciel ne doit dépendre d'un texte traduit.

**Une langue** : une ligne dans `LANGUES` (`gpu_tuner/langue.py`), son fichier `donnees/langues/<code>.json`, son entrée dans `installateur/gpu-tuner.iss` (`[Languages]` et quatre lignes de `[CustomMessages]`), et les nombres « 28 » des README et de ce fichier. Les tests (`tests/test_langues.py`) contrôlent le reste, y compris que rien n'est coupé dans les fenêtres.

**L'installateur** : 18 langues viennent d'Inno Setup lui-même. Celles qu'il n'a pas, ou qui ne sont pas à jour, sont dans `installateur/langues` : sept copies de ses traductions (thaï, vietnamien, indonésien, chinois simplifié et traditionnel, grec, roumain), et trois écrites pour ce projet (hindi, bengali, ourdou).

**Le turc** met le signe % avant le nombre (%5) et l'**arabe** et l'**ourdou** s'écrivent de droite à gauche : `gpu_tuner/langue.py` s'en charge.
