# SPEC V2 — Optimiseur Windows 11 pour joueurs, avec l'onglet « Carte graphique »

Date : 28 décembre 2026. Statut : **à valider**. Aucune ligne de code de ce document n'est écrite.

Ce document décrit le nouveau logiciel. `SPEC.md` reste la référence de la partie carte graphique et ne change pas.

**Signes utilisés**
- 🟢 **Microsoft** : la clé ou la commande est dans une page de Microsoft que j'ai lue.
- 🟠 **Microsoft, éditions limitées** : documenté, mais seulement pour Windows Entreprise et Éducation.
- 🟡 **Communauté** : utilisé par un ou plusieurs outils libres connus, pas trouvé chez Microsoft. C'est une hypothèse à confirmer.
- 🧪 : à prouver dans le faux PC (machine virtuelle) avant d'être proposé au public.
- 🖥️ : ne peut être prouvé que sur un vrai PC.

**Ce que je n'ai pas pu faire** : lire les deux rapports de recherche (absents du dépôt ; tu m'as dit de continuer sans eux) et tester quoi que ce soit sous Windows. Ce qui suit vient de pages lues et du code des outils libres. Quatre sources (EA, Activision, ITPro, Neowin) ne sont connues que par des résultats de recherche : leur site n'était pas accessible d'ici.

---

## 1. En bref

Un logiciel gratuit et open source pour Windows 11. La personne voit l'état réel de son PC, choisit ce qu'elle change, et peut tout ramener à l'état d'avant.

- **Produit principal** : nettoyage et réglages de Windows, pensés pour les joueurs.
- **Option secondaire** : le réglage automatique de la carte graphique déjà écrit, dans son propre onglet.
- **Pas de promesse de FPS.** Je n'ai trouvé aucun test sérieux qui prouve un gain net. Le logiciel mesure avant et après, et dit aussi quand il n'y a pas de différence.

### Décisions déjà prises
| Sujet | Décision |
|---|---|
| Distribution | Monde entier, gratuit, open source (GPL-3.0-only, comme aujourd'hui) |
| Partie carte graphique | Gardée telle quelle, dans un onglet. Seules les failles de sécurité sont corrigées (§9) |
| Outils de test (FurMark, Blender, SuperTuxKart) | Téléchargés à l'installation, comme aujourd'hui (voir le risque R1, §12) |
| Lieu des essais | Faux PC d'abord, ton PC (RTX 5070) à la fin seulement |
| Base technique | On étend le code Python existant. Pas de réécriture en C# |

---

## 2. Règles qui ne changent jamais

1. **Rien n'est coché au départ.** Un profil peut pré-cocher, jamais appliquer.
2. **Rien ne part sans un écran de résumé** qui liste chaque changement, puis un clic.
3. **Capturer avant de modifier.** Si l'état actuel ne peut pas être lu et enregistré, l'option est refusée.
4. **Relire après avoir écrit.** Une valeur qui n'a pas pris est affichée comme un échec, jamais comme un succès.
5. **Ce qui est irréversible est annoncé avant**, dans un encadré à part, avec une case propre à cocher.
6. **Aucun fichier personnel supprimé.** Jamais Bureau, Documents, Images, Vidéos, Musique, Téléchargements ou OneDrive.
7. **Pas de ton alarmant** : ni « 1 243 problèmes trouvés », ni score de santé, ni nettoyage du registre. Microsoft classe comme indésirables les logiciels qui [exagèrent l'état du PC](https://learn.microsoft.com/en-us/defender-xdr/criteria).
8. **Aucune donnée envoyée** sans un clic qui le demande.

### 2.1 Liste noire : jamais modifié, même en mode expert
Ces interdits sont écrits dans le code et contrôlés par un test automatique (§11, étape 2).

| Interdit | Raison |
|---|---|
| Defender (exclusions, envoi d'échantillons, services), pare-feu, SmartScreen, UAC | Protection du PC |
| Windows Update, certificats racine, services `wuauserv`, `UsoSvc`, `DoSvc`, `BITS` | Mises à jour de sécurité |
| Secure Boot, TPM, VBS, intégrité mémoire (HVCI), IOMMU, liste de pilotes bloqués | [Vanguard](https://support.riotgames.com/en-us/riot/performance/vanguard-pre-check) les demande tous pour son mode à la demande. [Battlefield 6](https://www.ea.com/games/battlefield/battlefield-6/news/get-ready-for-battlefield-6) et [Call of Duty](https://support.activision.com/articles/trusted-platform-module-and-secure-boot) en demandent une partie |
| `bcdedit` (démarrage, signature des pilotes, hyperviseur) | PC qui ne démarre plus, anti-triche |
| BitLocker, restauration du système, clichés instantanés (`VSS`) | Perte de données ou de secours |
| Services `EventLog`, `CryptSvc`, `Winmgmt`, `SysMain`, `WerSvc`, `RpcSs`, `BFE` | Microsoft écrit [« ne pas désactiver »](https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/optimize/services) pour chacun d'eux |
| Services Xbox (`XblAuthManager`, `XblGameSave`, `XboxNetApiSvc`, `XboxGipSvc`), `GamingServices` | Microsoft conseille de les couper **en entreprise**. Chez un joueur : connexion, sauvegardes et manettes cassées |
| Services et pilotes d'un anti-triche | Compte de jeu en danger |
| IPv6, fichier `hosts`, DNS, réglages TCP « miracle » | Pannes difficiles à comprendre, aucun gain prouvé |
| `DISM /ResetBase`, suppression directe dans `WinSxS` | [Mises à jour plus désinstallables](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder), Windows abîmé |
| Suppression forcée d'Edge, de WebView2, du Store ou de `winget` | Fonctions et jeux cassés |
| Tout pilote noyau ajouté (WinRing0, inpoutx64…) | [Bloqué par Defender](https://support.microsoft.com/en-us/windows/security/threat-malware-protection/microsoft-defender-antivirus-alert-vulnerabledriver-winnt-winring0). Aucun usage trouvé dans le dépôt |

### 2.2 PC où le nettoyage reste en lecture seule
- PC géré par une entreprise ou une école (domaine, Entra ID, gestion à distance).
- Fenêtre ouverte avec un **autre compte** que la session en cours : les réglages iraient au mauvais utilisateur.
- Windows 10 : l'onglet carte graphique marche comme aujourd'hui, le reste indique « Windows 11 seulement ».
- Version de Windows plus récente que la dernière testée : une option non prouvée sur cette version est grisée avec la raison.

---

## 3. Ce que voit la personne

Menu à gauche : **Mon PC · Confidentialité · Publicités · IA · Applications · OneDrive et Edge · Jeux · Démarrage et services · Nettoyage du disque · Mesurer · Carte graphique · Historique · Options**

- **Mon PC** : un bilan en lecture seule (§5.1), sans note ni alarme.
- **Une option = une ligne** : nom, état actuel lu sur le PC, interrupteur. En dessous : *ce que ça fait*, *ce que ça peut casser*, *réversible ou non*, *redémarrage nécessaire ou non*, *niveau de preuve*.
- **Résumé** : tous les changements choisis, les irréversibles en premier dans un encadré rouge. Boutons « Appliquer » et « Revenir ».
- **Résultat** : fait, échoué (avec la raison), ou en attente d'un redémarrage.
- **Historique** : chaque changement avec sa date. « Annuler » sur chaque ligne, et « Tout annuler ».

### 3.1 Profils (ils pré-cochent, rien de plus)
| Profil | Pré-coche |
|---|---|
| **Discret** | Confidentialité et Publicités réversibles, sauf P06, P10 et P12 ; recherche web S01 |
| **Joueur** | J01, J02, J03, S03, E01, E02. Ouvre aussi la liste des applications au démarrage (D01), sans rien y cocher |
| **Allégé** | Discret + Joueur + la liste des applications du groupe 1, **affichée mais non cochée** |

Aucune action irréversible n'est jamais pré-cochée.

---

## 4. Périmètre

### Version 1
Bilan du PC, catalogue du §5 (options prouvées seulement), annulation complète, trois profils, mesure avant/après, onglet carte graphique avec ses corrections, 28 langues.

### Version 1.1
- Recall et Click to Do, une fois testés par un volontaire : Recall demande un PC « Copilot+ », et ton PC fixe n'en est a priori pas un.
- Applications des fabricants (ASUS, MSI, HP, Lenovo…), avec un avertissement : certaines pilotent ventilateurs ou batterie.
- Bouton « Windows a remis ce réglage » : le détecter après une mise à jour et proposer de le refaire.
- Changement de la fréquence de l'écran, avec retour automatique après 15 secondes sans confirmation.

### Version 2
- Mode jeu temporaire : réglages appliqués au lancement d'un jeu, remis à la fermeture.
- Réglages par jeu ; export et import de ses choix.
- Fenêtre sans droits administrateur, avec un petit programme séparé pour les écritures (§6.2).

### Hors périmètre
Antivirus, mise à jour de pilotes, « nettoyage de registre », accélérateur de mémoire ou d'Internet, contournement de Windows (activation, compte Microsoft), modification de jeux.

---

## 5. Catalogue des options

**Une option n'entre dans une version publique qu'après sa preuve** : état lu, changement appliqué, effet visible, retour exact. Une option 🟡 qui échoue est retirée, pas « gardée au cas où ».

**Choix technique** : quand Windows a un interrupteur dans Paramètres, on écrit la même valeur que lui. La personne peut alors toujours changer d'avis dans Windows. Une « stratégie » (clé `Policies`) grise l'interrupteur et peut afficher « géré par votre organisation » ; quand elle est nécessaire, la fiche le dit.

Les pages de Microsoft ne citent presque jamais Windows **Famille**. Chaque option est donc essayée à part sur Famille et sur Professionnel.

Abréviations : `HKCU` = réglage de l'utilisateur, `HKLM` = réglage du PC. Sauf mention contraire, tout est **réversible** exactement.

### 5.1 Mon PC (lecture seule)
| Info | Utilité |
|---|---|
| Écran réglé sous sa fréquence maximale | Oubli fréquent et gratuit à corriger ; lien vers le réglage Windows |
| Espace libre, type de disque | Place pour les jeux et les mises à jour |
| Mode de gestion d'énergie, portable sur batterie | Explique des performances basses |
| Secure Boot, TPM 2.0, VBS, intégrité mémoire, IOMMU si lisible | « Prêt pour les anti-triche ? » Information seulement, **jamais un conseil de couper** |
| Mode Jeu, planification GPU (HAGS), optimisations des jeux fenêtrés | État des réglages de jeu |
| Version de Windows, carte, pilote, processeur | Savoir quelles options s'appliquent |

### 5.2 Confidentialité
| N° | Option | Comment | Peut casser | Preuve |
|---|---|---|---|---|
| P01 | Données de diagnostic au minimum | `HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection` `AllowTelemetry`=1 | Programme Insider. Grise le réglage Windows | 🟢🧪 |
| P02 | Identifiant publicitaire coupé | `HKCU\…\CurrentVersion\AdvertisingInfo` `Enabled`=0 | Rien de connu ; il reste des pubs, moins ciblées | 🟡🧪 (stratégie équivalente 🟢) |
| P03 | Pas de contenu personnalisé selon l'usage | `HKCU\…\CurrentVersion\Privacy` `TailoredExperiencesWithDiagnosticDataEnabled`=0 | Rien de connu | 🟡🧪 (stratégie équivalente 🟢) |
| P04 | Ne pas suivre les applications lancées | `HKCU\…\Explorer\Advanced` `Start_TrackProgs`=0 | Plus de liste « les plus utilisées » | 🟢🧪 |
| P05 | Ne pas donner la liste des langues aux sites | `HKCU\Control Panel\International\User Profile` `HttpAcceptLanguageOptOut`=1 | Certains sites en anglais | 🟢🧪 |
| P06 | Reconnaissance vocale en ligne coupée | `HKCU\…\Speech_OneCore\Settings\OnlineSpeechPrivacy` `HasAccepted`=0 | **Dictée vocale** (Win+H) | 🟢🧪 |
| P07 | Pas d'apprentissage de l'écriture et de la frappe | `HKCU\…\InputPersonalization` `RestrictImplicitTextCollection` et `RestrictImplicitInkCollection`=1 | Suggestions moins bonnes | 🟢🧪 |
| P08 | Historique d'activité non envoyé | `HKLM\…\Policies\Microsoft\Windows\System` `PublishUserActivities`, `UploadUserActivities`=0 | Reprise d'activité entre appareils | 🟢🧪 |
| P09 | Plus de demandes d'avis | `HKCU\…\Siuf\Rules` `NumberOfSIUFInPeriod`=0 | Rien de connu | 🟢🧪 |
| P10 | Service de télémétrie arrêté | service `DiagTrack` désactivé | À vérifier : Xbox, Store, Insider, rapports | 🟢🧪 (avis donné pour Windows IoT) |
| P11 | Ne plus partager les mises à jour avec d'autres PC | `HKLM\…\Policies\Microsoft\Windows\DeliveryOptimization` `DODownloadMode`=99 | Téléchargements plus longs s'il y a plusieurs PC chez soi. **Les mises à jour restent actives** | 🟢🧪 |
| P12 | Localisation coupée | `HKLM\…\Policies\Microsoft\Windows\LocationAndSensors` `DisableLocation`=1 | Météo locale, fuseau automatique, **Localiser mon appareil** | 🟢🧪 |

`AllowTelemetry`=0 (« tout couper ») n'est **pas** proposé sur Famille et Professionnel : Microsoft indique que cette valeur [ne marche que sur Entreprise, Éducation et Serveur](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-system). Les outils qui l'écrivent partout donnent une fausse impression.

### 5.3 Publicités et suggestions
Clés sous `HKCU\Software\Microsoft\Windows\CurrentVersion\`, `CDM` = `ContentDeliveryManager`.

| N° | Option | Comment | Peut casser | Preuve |
|---|---|---|---|---|
| A01 | Suggestions du menu Démarrer | `CDM` `SystemPaneSuggestionsEnabled`, `SubscribedContent-338388Enabled`=0 ; `Explorer\Advanced` `Start_IrisRecommendations`=0 | Rien de connu | 🟡🧪 |
| A02 | Suggestions dans Paramètres | `CDM` `SubscribedContent-338393/353694/353696Enabled`=0 | Rien de connu | 🟡🧪 |
| A03 | Astuces de Windows | `CDM` `SubscribedContent-338389Enabled`, `SoftLandingEnabled`=0 | Moins d'aide pour débuter | 🟡🧪 |
| A04 | Écran « Bienvenue » après une mise à jour, « Terminer la configuration » | `CDM` `SubscribedContent-310093Enabled`=0 ; `UserProfileEngagement` `ScoobeSystemSettingEnabled`=0 | Rien de connu | 🟡🧪 |
| A05 | Astuces sur l'écran de verrouillage | `CDM` `SubscribedContent-338387Enabled`, `RotatingLockScreenOverlayEnabled`=0 | L'image reste | 🟡🧪 |
| A06 | Installation silencieuse d'applications suggérées | `CDM` `SilentInstalledAppsEnabled`, `PreInstalledAppsEnabled`, `OemPreInstalledAppsEnabled`=0 | Rien de connu | 🟡🧪 |
| A07 | Publicités dans l'Explorateur | `Explorer\Advanced` `ShowSyncProviderNotifications`=0 | Peut cacher un avis utile de OneDrive | 🟡🧪 |
| A08 | Notifications « Suggestions » | `Notifications\Settings\Windows.SystemToast.Suggested` `Enabled`=0 | Rien de connu | 🟡🧪 |
| A09 | Pubs Microsoft 365 dans Paramètres | `HKLM\SOFTWARE\Policies\Microsoft\Windows\CloudContent` `DisableConsumerAccountStateContent`=1 | Rien de connu | 🟠🧪 |
| A10 | Expériences grand public | même clé, `DisableWindowsConsumerFeatures`=1 | Rien de connu | 🟠🧪 |

A09 et A10 ne sont montrées que si l'essai prouve un effet sur l'édition du PC.

### 5.4 Recherche, barre des tâches, menu Démarrer
| N° | Option | Comment | Peut casser | Preuve |
|---|---|---|---|---|
| S01 | Pas de résultats web dans la recherche | `HKCU\Software\Policies\Microsoft\Windows\Explorer` `DisableSearchBoxSuggestions`=1 | Plus de réponses web depuis Démarrer | 🟡🧪 (version officielle : Entreprise) |
| S02 | Pas d'images du jour dans la recherche | `HKLM\…\Policies\Microsoft\Windows\Windows Search` `EnableDynamicContentInWSB`=0 | Rien de connu | 🟢🧪 |
| S03 | Widgets coupés | `HKLM\SOFTWARE\Policies\Microsoft\Dsh` `AllowNewsAndInterests`=0 | Météo de la barre des tâches | 🟢🧪 |
| S04 | Pas de suggestions du Store dans la recherche | `HKCU\…\SearchSettings` `IsStoreSuggestionsEnabled`=0 | Rien de connu | 🟡🧪 |
| S05 | Fichiers récents cachés | `HKCU\…\Explorer\Advanced` `Start_TrackDocs`=0 | Récents vides aussi dans l'Explorateur | 🟢🧪 |

### 5.5 Intelligence artificielle
| N° | Option | Comment | Peut casser | Réversible | Preuve |
|---|---|---|---|---|---|
| I01 | Copilot désinstallé | `Remove-AppxPackage` sur `Microsoft.Copilot` | Touche Copilot sans effet | Réinstallable par le Store | 🟢🧪 |
| I02 | Bouton et rappels Copilot | `HKCU\…\Explorer\Advanced` `ShowCopilotButton`, `ShowCopilotNudges`=0 | Rien de connu | Oui | 🟡🧪 |
| I03 | IA de Paint | `HKLM\Software\Microsoft\Windows\CurrentVersion\Policies\Paint` `DisableCocreator`, `DisableGenerativeFill`, `DisableImageCreator`=1 | Ces outils de Paint | Oui | 🟢🧪 |
| I04 | IA du Bloc-notes | `HKLM\SOFTWARE\Policies\WindowsNotepad` `DisableAIFeatures`=1 | Réécriture, résumé | Oui | 🟡🧪 |
| I05 *(1.1)* | Recall : ne plus enregistrer l'écran | `HKLM\…\Policies\Microsoft\Windows\WindowsAI` `DisableAIDataAnalysis`=1 | Recherche Recall | ⛔ **Efface les captures déjà faites** | 🟢🖥️ |
| I06 *(1.1)* | Recall retiré | même clé, `AllowRecallEnablement`=0, redémarrage | Recall | ⛔ **Captures effacées** ; le composant peut revenir | 🟢🖥️ |
| I07 *(1.1)* | Click to Do coupé | même clé, `DisableClickToDo`=1 | Actions sur l'écran | Oui | 🟢 (documenté pour les versions Insider) 🖥️ |

L'ancien réglage `TurnOffWindowsCopilot`, encore utilisé par plusieurs outils, n'est pas repris : Microsoft le dit [bientôt abandonné](https://learn.microsoft.com/en-us/windows/client-management/manage-windows-copilot).

### 5.6 Applications
**Méthode** : retirer l'application pour l'utilisateur en cours seulement. Le paquet d'origine de Windows, s'il existe, est laissé en place, ce qui doit permettre de la remettre sans Internet 🧪. Une case à part, avancée, la retire aussi pour les futurs comptes.

⛔ **Les données de l'application sont perdues.** La commande de Microsoft ne sait les garder que pour des applications [en cours de développement](https://learn.microsoft.com/en-us/powershell/module/appx/remove-appxpackage?view=windowsserver2025-ps). L'application revient, pas son contenu. L'écran le dit à chaque fois.

| Groupe | Applications | Traitement |
|---|---|---|
| 1. Peu de risque | Actualités, Météo, Clipchamp, Solitaire, Hub de commentaires, Astuces, Cartes, Dev Home, Power Automate, anciennes applis (3D, Skype, Portail réalité mixte…), jeux et applis sponsorisés | Proposées |
| 2. Contiennent des données | **Pense-bêtes**, Enregistreur vocal, Outlook, OneNote, To Do, Clipchamp si des projets existent, WhatsApp | Avertissement propre à chacune : « sauvegardez d'abord » |
| 3. Rendent un vrai service | Teams, Mobile connecté, Assistance rapide, Office/Microsoft 365, Photos, Paint, Bloc-notes, Calculatrice, Capture d'écran, Caméra | Proposées, avec ce qu'on perd |
| 4. Jeux | Application Xbox (Game Pass), Game Bar | Avertissement fort. **Game Bar bloquée** sur les Ryzen X3D à deux blocs (7900X3D, 7950X3D, 9900X3D, 9950X3D), où elle [sert à reconnaître les jeux](https://www.neowin.net/news/microsofts-xbox-game-bar-boosts-windows-11-and-10-gaming-performance-on-amd-ryzen-7950x3d/) |
| 5. Contrôle parental | Microsoft Family | Bloquée si un compte enfant existe sur le PC |
| Jamais proposées | Store, Programme d'installation d'application (`winget`), WebView2, Sécurité Windows, Terminal, Obtenir de l'aide, `Xbox.TCUI`, `XboxIdentityProvider`, `XboxSpeechToTextOverlay`, codecs, bibliothèques (VCLibs, .NET, UI.Xaml) | Absentes de la liste |

Une application peut revenir après une grande mise à jour de Windows ; la fiche le dit.

### 5.7 OneDrive
| N° | Option | Comment | Preuve |
|---|---|---|---|
| O01 | OneDrive ne démarre plus avec Windows | même mécanisme que D01 ; la synchronisation s'arrête, la fiche le dit | 🟡🧪 |
| O02 | Caché dans l'Explorateur | `HKCU\Software\Classes\CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}` `System.IsPinnedToNameSpaceTree`=0 | 🟡🧪 |
| O03 | Désinstaller | le désinstalleur de Microsoft, signature vérifiée | 🟢🧪 |

**O03 est bloquée tant que l'une de ces conditions est vraie :**
1. Bureau, Documents, Images, Vidéos, Musique ou Téléchargements pointe vers un dossier OneDrive.
2. Au moins un fichier est « en ligne seulement ». Lu par ses [attributs](https://learn.microsoft.com/en-us/windows/win32/fileio/file-attribute-constants) (`0x00400000`, `0x00040000`, `0x1000`), **sans jamais ouvrir le fichier**, ce qui le téléchargerait.
3. Un dossier OneDrive ne peut pas être lu en entier. Dans le doute, on bloque.
4. OneDrive sert à un autre compte du PC, ou à un compte professionnel.

L'écran explique quoi faire (« Toujours conserver sur cet appareil », puis remettre les dossiers à leur place) et ne le fait pas à la place de la personne. Le logiciel ne sait pas voir avec certitude un envoi en attente : il demande de confirmer que OneDrive affiche « À jour ».

**Aucun fichier du dossier OneDrive n'est supprimé, déplacé ou renommé.** Le nombre de fichiers est compté avant et après.

### 5.8 Edge
Clés sous `HKLM\SOFTWARE\Policies\Microsoft\Edge`. Edge affichera « géré par votre organisation » : la fiche le dit.

| N° | Option | Comment | Peut casser | Preuve |
|---|---|---|---|---|
| E01 | Edge ne se précharge plus | `StartupBoostEnabled`=0 | Ouverture d'Edge un peu plus lente | 🟢🧪 |
| E02 | Edge ne reste plus en arrière-plan | `BackgroundModeEnabled`=0 | Notifications de sites web | 🟢🧪 |
| E03 | Page d'accueil sans actualités | `NewTabPageContentEnabled`=0 | Rien de connu | 🟢🧪 |
| E04 | Achats, récompenses, recommandations | `EdgeShoppingAssistantEnabled`, `ShowMicrosoftRewards`, `ShowRecommendationsEnabled`=0 | Ces fonctions | 🟡🧪 |
| E05 | Barre latérale et Copilot d'Edge | `HubsSidebarEnabled`=0 et clés Copilot | Ces fonctions | 🟡🧪 |
| E06 | Désinstaller Edge | Ouvre la page de Windows, rien de plus | Liens de certaines applications | Selon la région |

E06 n'apparaît que si Windows permet lui-même la désinstallation, en pratique dans l'[Espace économique européen](https://www.itpro.com/software/windows/windows-11-users-can-now-uninstall-edge-and-bing-as-microsoft-bows-to-eu-pressure). Ailleurs, Microsoft dit qu'Edge [ne peut pas être désinstallé](https://support.microsoft.com/en-us/edge/why-can-t-i-uninstall-microsoft-edge). Pas de contournement, pas de changement de région. Avant d'ouvrir la page, le logiciel vérifie qu'un autre navigateur est installé.

### 5.9 Jeux
| N° | Option | Comment | Peut casser | Preuve |
|---|---|---|---|---|
| J01 | Mode Jeu activé | `HKCU\Software\Microsoft\GameBar` `AutoGameModeEnabled`=1 | Rien de connu ; souvent déjà actif | 🟡🧪 |
| J02 | Enregistrement en arrière-plan coupé | `HKCU\…\GameDVR` `AppCaptureEnabled`=0, `HKCU\System\GameConfigStore` `GameDVR_Enabled`=0 | **Clips et captures** de la Game Bar | 🟡🧪 |
| J03 | Optimisations des jeux fenêtrés | `HKCU\Software\Microsoft\DirectX\UserGpuPreferences` `DirectXUserGlobalSettings`, partie `SwapEffectUpgradeEnable=1;`. Les autres parties du texte sont gardées | Jeux DirectX 10/11 ; se coupe jeu par jeu | Fonction 🟢, clé 🟡🧪🖥️ |
| J04 | Précision du pointeur coupée | `HKCU\Control Panel\Mouse` + fonction Windows, effet immédiat | Souris « différente » les premiers jours | 🟡🧪 |
| J05 | Planification GPU (HAGS) | `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers` `HwSchMode` 2 ou 1, redémarrage | La couper peut retirer la **génération d'images** de NVIDIA. Selon la carte et le pilote | 🟡🖥️ |
| J06 | Mode d'alimentation | `powercfg` ; l'ancien mode est noté | Plus de bruit et de consommation. Déconseillé sur portable et sur Ryzen X3D | 🟢🖥️ |
| J07 | La manette n'ouvre plus la Game Bar | `HKCU\SOFTWARE\Microsoft\GameBar` `UseNexusForGameBarEnabled`=0 | Raccourci de la manette | 🟡🧪 |

J03 : Microsoft dit que cette fonction [réduit la latence](https://support.microsoft.com/en-us/windows/hardware/display-graphics/optimizations-for-windowed-games-in-windows-11) des jeux DirectX 10 et 11 en fenêtre. C'est la seule option de ce tableau avec une telle phrase officielle.

**Refusés, faute de preuve** : réglages TCP, minuteries, priorités de processus, désactivation du MPO, « ultimate performance », vidage de la mémoire.

### 5.10 Démarrage et services
| N° | Option | Comment | Preuve |
|---|---|---|---|
| D01 | Applications au démarrage | Même liste et même interrupteur que le Gestionnaire des tâches (`StartupApproved`) | 🟡🧪 |
| V01 | Cartes hors ligne (`MapsBroker`) | Démarrage manuel | 🟢🧪 |
| V02 | Mode démonstration magasin (`RetailDemo`) | Désactivé | 🟢🧪 |
| V03 | Télécopie (`Fax`) | Désactivé si aucune imprimante-fax | 🟢🧪 |
| V04 | Partage Windows Media (`WMPNetworkSvc`) | Désactivé | 🟢🧪 |
| V05 | Impression (`Spooler`) | Proposé seulement si aucune imprimante n'est installée ; « Imprimer en PDF » ne marchera plus | 🟢🧪 |
| V06 | Indexation (`WSearch`) | Manuel ; la recherche de fichiers devient lente | 🟢🧪 |

- D01 affiche l'éditeur de chaque programme. Antivirus, pilotes et anti-triche sont montrés mais verrouillés.
- **La liste des services est courte exprès.** Un service « manuel » qui ne tourne pas ne consomme rien : le désactiver ne fait rien gagner. L'écran montre lesquels tournent vraiment et la mémoire qu'ils utilisent.

### 5.11 Nettoyage du disque
⛔ **Tout ce tableau est irréversible.** Le logiciel calcule d'abord la place, montre la liste, puis demande.

| N° | Élément | Règles |
|---|---|---|
| N01 | Fichiers temporaires (`%TEMP%`, `C:\Windows\Temp`) | Plus vieux que 7 jours et non utilisés |
| N02 | Corbeille | Nombre et taille affichés, case à part |
| N03 | Anciennes mises à jour | `DISM /StartComponentCleanup`, **sans** `/ResetBase`. On ne peut plus revenir aux versions précédentes des composants |
| N04 | Ancienne version de Windows (`Windows.old`) | Par l'outil de Windows. ⛔ Plus de retour à l'ancienne version |
| N05 | Cache des mises à jour partagées | Par l'outil de Windows |
| N06 | Cache des shaders (DirectX, NVIDIA, AMD) | Pour réparer un problème, pas pour gagner. **Saccades** le temps qu'il se refasse |

Règles de suppression : une liste fermée de dossiers ; aucun lien ou raccourci de dossier suivi (sinon un piège pourrait faire effacer autre chose avec les droits administrateur) ; un fichier utilisé est ignoré ; Téléchargements jamais proposé.

---

## 6. Architecture

### 6.1 Étendre, pas réécrire
On garde Python et PySide6. Le dépôt a déjà la capture d'origine, le journal, la relecture, l'installateur, 28 langues et plus de 2 000 tests qui passent. Une réécriture en C# les jetterait sans rien apporter au joueur.

```
gpu_tuner/              existant, moteur inchangé (corrections du §9 seulement)
optimiseur/             nouveau
  catalogue/            une fiche par option : lecture, écriture, textes, éditions, preuve
  interdits.py          la liste noire du §2.1
  moteur.py             capturer → noter → écrire → relire → noter
  journal.py            l'historique, à l'abri des modifications
  annulation.py         retour, option par option ou en bloc
  mesure.py             avant / après
  windows/              seul endroit qui touche registre, services, applis, OneDrive, disque
  simulation/           un faux Windows pour les tests, comme les fausses cartes d'aujourd'hui
  interface/            la nouvelle fenêtre ; « Carte graphique » y est un onglet
```

- Une fiche du catalogue **décrit** une option. Elle ne peut pas contenir de commande libre : seulement des actions connues (valeur de registre, service, application, plan d'alimentation, nettoyage d'un dossier de la liste).
- Les fiches et le programme sont dans Program Files, où un compte ordinaire ne peut pas les modifier.
- Noms techniques, dossier et identifiant d'installation gardés : une mise à jour retrouve les résultats actuels.

### 6.2 Droits administrateur : un changement par rapport à mon premier avis
J'avais proposé une fenêtre sans droits administrateur et un petit programme séparé. Le code montre que les écrans de la carte graphique utilisent le pilote **directement**, avec les droits administrateur (`installateur/gpu-tuner.spec`). Les séparer demanderait de réécrire la partie que tu veux garder telle quelle.

**Version 1** : une seule fenêtre, l'autorisation Windows est demandée à l'ouverture, comme aujourd'hui. C'est ce qui permet un vrai onglet.
**Version 2** : séparation, préparée dès maintenant car toutes les écritures passent par `moteur.py`.

En échange, en version 1 : aucun programme externe lancé depuis un dossier que tout le monde peut modifier (§9, G3), chemins complets vers les outils de Windows, liens web ouverts sans droits administrateur.

### 6.3 Le journal
- Dans `C:\ProgramData\…`, modifiable seulement par un administrateur. Sinon, un programme malveillant pourrait y écrire une fausse « valeur d'origine » que le logiciel remettrait.
- Chaque ligne est enregistrée sur le disque **avant** l'écriture correspondante.

---

## 7. Annulation

### 7.1 Ce qui est capturé
| Type | Capturé |
|---|---|
| Registre | Existence de la clé et de la valeur, type, contenu exact. « Absente » est un état : annuler = la supprimer |
| Service | Mode de démarrage, démarrage différé, en marche ou arrêté |
| Application | Nom, version, présence du paquet d'origine, lien du Store |
| Alimentation | Identifiant du mode actif |
| Démarrage | Valeur exacte de l'interrupteur |

### 7.2 Règles
1. **Première capture gardée.** Réappliquer une option n'écrase jamais l'état d'origine.
2. **Changé entre-temps ?** Si la valeur n'est plus celle que le logiciel a écrite (Windows ou la personne l'a modifiée), il le montre et demande. Pas d'écrasement silencieux.
3. **Tout annuler** : dans l'ordre inverse. Un échec n'arrête pas la suite ; la liste finale dit ce qui est revenu et ce qui ne l'est pas.
4. **Coupure de courant** : à l'ouverture suivante, un changement commencé et non terminé est montré, avec « Annuler » en premier choix.
5. **Secours sans le logiciel** : un fichier `.reg` d'annulation est gardé à jour et utilisable en mode sans échec. Il couvre le registre et les services.
6. **Désinstallation** : on demande « Remettre mon PC comme avant » ou « Garder mes réglages ». Sans réponse : garder les réglages Windows, remettre la carte graphique d'origine comme aujourd'hui.
7. **Point de restauration Windows** : proposé en plus, jamais présenté comme la garantie. Windows peut répondre « réussi » [sans en créer](https://learn.microsoft.com/en-us/windows/win32/api/srrestoreptapi/nf-srrestoreptapi-srsetrestorepointa) s'il en existe un de moins de 24 heures ; le logiciel vérifie donc qu'il existe vraiment.

### 7.3 Ce qui ne s'annule pas
Données des applications retirées, tout le nettoyage du disque, captures Recall. Affiché avant, avec une case à cocher à part.

---

## 8. Mesurer avant et après

PresentMon est déjà intégré et son analyse déjà écrite (`gpu_tuner/outils/reels.py`).

1. La personne choisit un jeu et une scène qu'elle peut refaire.
2. Trois mesures de 60 secondes avant, trois après, plus une mesure d'échauffement jetée.
3. Affichage : images par seconde moyennes, 1 % les plus basses, et **l'écart entre les mesures identiques**.
4. Si la différence est plus petite que cet écart : **« Aucune différence mesurable »**, écrit aussi gros qu'un gain. Une baisse est montrée de la même façon, avec « Annuler ».
5. Au repos : mémoire utilisée et nombre de processus, cinq minutes après l'ouverture de session.

Le résultat vaut pour ce PC et ce jeu. Il n'est jamais transformé en promesse. Le logiciel n'entre pas dans le jeu ; la fiche conseille quand même un mode solo, car je n'ai pas de garantie écrite de chaque anti-triche.

---

## 9. Onglet « Carte graphique »

Les écrans et le moteur actuels, dans un onglet. Rien ne se lance sans que la personne l'ouvre et accepte l'avertissement. Pendant une recherche, le reste du logiciel est verrouillé pour ne pas fausser les tests.

**Corrections obligatoires avant la version 1**, car le code actuel contredit tes règles de sécurité ou expose le PC :

| N° | Problème | Correction | Où |
|---|---|---|---|
| G1 | Un réglage choisi à la main est noté « validé » sans test et peut revenir à chaque démarrage | Jamais remis au démarrage avant un test de stabilité réussi | `gpu_tuner/resultats.py:555`, `gpu_tuner/interface/accueil.py:1494` |
| G2 | Au démarrage, seul un arrêt brutal du PC bloque le réglage, pas un plantage du pilote en jeu | Un plantage du pilote depuis la dernière application remet aussi l'origine | `gpu_tuner/systeme/windows.py:271` |
| G3 | Des outils de test tournent en administrateur depuis un dossier modifiable par tous | Dossier protégé, empreinte revérifiée juste avant chaque lancement | `gpu_tuner/installation/automatique.py:69`, `gpu_tuner/interface/materiel.py:144` |
| G4 | AMD : après un plantage, l'origine n'est pas remise si l'option de démarrage est coupée | Remise dans tous les cas | `gpu_tuner/interface/materiel.py:662` |
| G5 | L'option « même après une mise à jour du pilote » saute le nouveau test | Un nouveau pilote demande un nouveau test ; l'option disparaît | `gpu_tuner/securite/demarrage.py:71` |
| G6 | Avertissement trop faible | Avant la première recherche : chaleur, plantages possibles, garantie, redémarrages et **reprise automatique** (5 fois au plus) | `gpu_tuner/interface/gui.py:63`, `gui.py:507` |
| G7 | Limite de 83 °C fixe, et ligne de commande sans limite | La plus basse entre 83 °C et la limite du constructeur | `gpu_tuner/config.py:84`, `gpu_tuner/interface/cli.py:84` |
| G8 | Pourcentages de gain annoncés d'avance | Retirés ; seules les mesures du PC sont affichées | `gpu_tuner/resultats.py:63`, `resultats.py:66` |
| G9 | L'option cachée `--sans-surveillant` marche sur la vraie carte | Simulation seulement | `gpu_tuner/interface/materiel.py:362` |

**G5 et G6 reviennent sur des choix à toi** : la case « Même après une mise à jour du pilote », et le retrait de l'avertissement à l'ouverture (21/12/2026). Je les propose parce que tes nouvelles règles demandent un test avant tout réglage permanent et un avertissement clair. L'avertissement viendrait avant la première recherche, pas à chaque ouverture.

**Gardé** : écriture par la garde unique, surveillant séparé, origine notée avant tout, limites de tension du pilote.
**Après un plantage pendant une recherche** : valeurs d'origine d'abord, puis reprise automatique, comme aujourd'hui.
**AMD** : affiché « expérimental » tant qu'aucune vraie Radeon n'a été essayée.

---

## 10. Distribution

- **Langues** : les 28 actuelles. Un texte manquant fait échouer les tests, règle déjà en place.
- **Régions** : seule E06 dépend du pays. Le reste est identique partout.
- **Vie privée** : une page courte dans le logiciel et sur GitHub : ce qui est lu, ce qui reste sur le PC, ce qui part (rien sans clic). Les seules connexions sont celles d'aujourd'hui.
- **Licence** : GPL-3.0-only. Les faits techniques viennent en partie de Win11Debloat, WinUtil et Sophia Script (MIT) ; ils sont cités dans `NOTICE`. `ventilateurs/Cargo.toml:8` doit être corrigé (il annonce une autre licence).
- **Signature** : sans elle, Windows affiche un avertissement. [SignPath Foundation](https://signpath.org/terms) signe gratuitement des projets open source, mais décide seul. Il demande un projet déjà publié et connu, l'annonce des changements du système et une désinstallation propre. Demande à faire après les premières versions ; d'ici là, empreinte SHA-256 comme aujourd'hui.
- **Loi européenne sur la cybersécurité (CRA)** : d'après des analyses de cabinets d'avocats, un logiciel libre non commercial n'est pas visé. Une version payante changerait cela. Ce n'est pas un avis juridique.
- **Marques** : ne pas laisser croire que le logiciel vient de Microsoft.

---

## 11. Étapes, avec une vérification pour chacune

Une étape est finie quand sa vérification **réussit**. Sinon, on ne passe pas à la suivante. Les fichiers de test cités seront créés à leur étape.

### Partie A — sans Windows
| Étape | Travail | Réussi si… |
|---|---|---|
| 1 | Failles de la carte graphique G1 à G9, un test par correction | Chaque nouveau test échoue sur l'ancien code et passe sur le nouveau ; toute la suite actuelle passe (2 093 tests) ; `verifier_ecritures.py` passe |
| 2 | Liste noire et contrôle automatique | `pytest tests/test_interdits.py` : une fiche piégée pour **chaque** ligne du §2.1 est refusée ; aucune écriture Windows possible hors de `optimiseur/windows/` |
| 3 | Faux Windows, moteur et journal | 1 000 suites d'options tirées au hasard, appliquées puis annulées : état final **identique** à l'état de départ, à l'octet près |
| 4 | Coupures | Arrêt brutal simulé à **chaque** point entre capture et relecture : l'annulation retrouve toujours l'état d'origine |
| 5 | Catalogue | Chaque fiche a ses 5 textes, son niveau de preuve, sa source et sa méthode de lecture ; aucune n'est cochée au départ ; aucune irréversible dans un profil |
| 6 | Règles OneDrive | Les 4 cas de blocage du §5.7 bloquent, chacun seul ; un dossier illisible bloque ; aucun appel d'ouverture de fichier |
| 7 | Nettoyage | Lien piégé vers « Documents » : rien n'y est supprimé ; fichier récent ou utilisé : gardé |
| 8 | Nouvelle fenêtre et onglet carte graphique | Images de tous les écrans dans les 28 langues sans texte coupé ; fermeture de la fenêtre pendant une recherche : origine remise, comme avant |

### Partie B — faux PC
Un Windows 11 **Famille** et un **Professionnel**, versions prises en charge du moment. Je te guiderai pas à pas pour l'installer. Une copie de l'état propre est gardée et remise avant chaque série.

| Étape | Travail | Réussi si… |
|---|---|---|
| 9 | Chaque option, une par une, sur chaque édition | Quatre « oui » : état lu juste, valeur appliquée, **effet visible à l'écran**, retour exact après redémarrage. Sinon l'option est retirée pour cette édition |
| 10 | Tout appliquer, redémarrer, tout annuler | Comparaison complète du registre visé, des services et des applications : aucune différence, sauf la liste du §7.3 |
| 11 | Santé de Windows après « tout appliquer » | Windows Update trouve et installe, le Store installe, Defender et le pare-feu sont actifs, `sfc /verifyonly` sans erreur, une application se met à jour |
| 12 | OneDrive avec un compte d'essai | Fichier « en ligne seulement » : désinstallation refusée. Tout en local : désinstallé, **même nombre de fichiers** avant et après |
| 13 | Installation, mise à jour depuis la version actuelle, désinstallation | Résultats de la carte retrouvés ; les deux choix de désinstallation donnent l'état annoncé |
| 14 | Secours | Le fichier `.reg` remet les réglages en mode sans échec, sans le logiciel |

### Partie C — ton PC, avec ton accord à chaque fois
| Étape | Travail | Réussi si… |
|---|---|---|
| 15 | Bilan en lecture seule | Tout est juste par rapport à Windows ; rien n'a changé |
| 16 | Sauvegarde complète, puis options réversibles, puis annulation | Retour exact |
| 17 | J03, J05, J06 et mesure avant/après | Deux séries **sans** changement donnent « Aucune différence mesurable » : la mesure ne ment pas |
| 18 | Tes jeux avec anti-triche | Chacun se lance et se connecte, avant et après |
| 19 | Carte graphique : G1, G2, G3 et recherche courte | Réglage non testé absent après redémarrage ; plantage de pilote simulé : origine remise |

### Partie D — publication
| Étape | Travail | Réussi si… |
|---|---|---|
| 20 | Version bêta publique | Deux semaines sans PC bloqué ni fichier perdu signalé. Un seul cas arrête la sortie |
| 21 | Version 1.0, sur ta demande claire | Toutes les étapes 1 à 20 réussies, README français et anglais à jour |

---

## 12. Risques qui restent

| N° | Risque | Ce qu'on fait |
|---|---|---|
| R1 | **Outils de test téléchargés sans question.** Microsoft classe comme potentiellement indésirable un logiciel qui propose d'installer des programmes d'autres éditeurs [non nécessaires à son fonctionnement](https://learn.microsoft.com/en-us/defender-xdr/criteria). Avec l'optimiseur comme produit principal, FurMark et les autres ne sont plus nécessaires à tous. Une alerte Defender ou un refus de signature est possible | Ta décision est respectée dans ce document. **Je conseille de la revoir** : les télécharger à la première ouverture de l'onglet carte graphique (question 2 ci-dessous) |
| R2 | Microsoft change une clé ou remet un réglage | Relecture à chaque ouverture ; option grisée sur une version non testée |
| R3 | Un antivirus se méfie d'un « optimiseur » | Pas de ton alarmant, code public, envoi à Microsoft pour analyse avant la sortie |
| R4 | Un jeu refuse un PC modifié | Liste noire ; étape 18 ; « Tout annuler ». Je ne peux tester que tes jeux |
| R5 | Essais sur une seule carte | Bêta publique ; AMD « expérimental » |
| R6 | Le faux PC ne montre pas tout | HAGS, alimentation, Recall : marqués 🖥️, prouvés ailleurs ou reportés |

---

## 13. À valider

1. **Ce document dans son ensemble**, surtout la liste noire (§2.1), les corrections de la carte graphique (§9, dont G5 et G6 qui changent des choix à toi) et la fenêtre qui garde ses droits administrateur en version 1 (§6.2).
2. **Outils de test** : garder le téléchargement à l'installation, ou le déplacer à la première ouverture de l'onglet carte graphique ? *Je conseille de le déplacer.*
3. **Nom** : « Gpu-auto-tweak » ne décrit plus le produit principal. Le nom peut attendre l'étape 13. Sans réponse, je garde l'actuel.

Le code ne commence qu'après ton accord, par l'étape 1.
