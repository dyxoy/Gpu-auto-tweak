# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 262 files · ~567,574 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 37 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6147 nodes · 19632 edges · 191 communities (154 shown, 37 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2531 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1cb98066`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Cœur commun et langues
- Tests limites du moteur
- Outils de test réels
- Ligne de commande
- Options et scénarios simulés
- Windows et reprise automatique
- Verdicts et critères
- Session de recherche
- Carte réelle et chemins rares
- Recherche en simulation
- Journal et pilotes simulés
- Avancée gardée et arrêts
- Recherche sur vraie carte
- Fenêtre principale
- Pilote AMD (ADLX)
- Application et notification au démarrage
- Navigateurs
- Interface matérielle et garde
- Réglages déjà trouvés
- Imitation de NVML
- Traductions et affichage
- Modes et bornes
- Imitation d'ADLX
- Essai de réglages et fichiers abîmés
- Installation automatique des outils
- Conducteur des ventilateurs (Rust)
- Pilote NVIDIA (NVML)
- Options du mode 1
- Ventilateurs : accès Windows (Rust)
- Spécification et documents
- Ventilateurs : fichiers et lancement (Rust)
- Tests d'installation
- Tests limites des stratégies
- Gestionnaire d'outils
- Carte et garde des ventilateurs (Rust)
- Téléchargements HTTPS
- Interface technique
- Carte simulée
- Gardien des ventilateurs (Rust)
- Cartes de la fenêtre
- Recherche, rapport et surveillant
- Recherche en pause
- Tests limites généraux
- Accueil et communauté
- Éléments de la fenêtre
- Réglages et stratégie NVIDIA
- Tests des outils réels
- Onglet Ventilateurs et rapport HTML
- Verrou unique
- Stratégie commune
- Tests des ventilateurs
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- Choix de la carte
- Choix de ventilation
- Pannes rares NVML
- Tester mon PC
- Tests du système Windows
- Publication GitHub
- Programme des ventilateurs côté Python
- Processus des outils
- Stratégie NVIDIA
- Réglage personnalisé
- Appliquer depuis Mes résultats
- Tests des préréglages
- Lecture du journal
- Tests limites des outils
- Recherche des préréglages
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- Manifeste des outils
- Contrôle des traductions
- Contrôles GitHub
- ventilateurs_amd.py
- lire_ticket()
- SystemeWindows
- steps
- test_cas_limites_nvidia.py
- test_cas_limites_surveillant.py
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- StrategieAmd
- conseiller.py
- test_liaison_adlx.py
- SuiviGpu
- test_onglet_ventilateurs.py
- GardePuissance
- EditeurCourbe
- restaurer()
- LienGardien
- test_compteurs_gpu.py
- puces_integrees.py
- Horloge
- nvml.rs
- ecrire_atomique()
- test_robustesse.py
- Ecran
- nvidia_nvml.py
- test_essai_outils.py
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- AdlxSimule
- plus_recentes()
- test_limite_puissance_fixe.py
- ResultatMode
- test_depot.py
- attributes
- TravailleurReel
- fenetres.py
- test_ecran_des_tests.py
- attributes (carte_validee.yml)
- EtatPoste
- lien()
- traduction.yml
- Courbe
- ecrire_signal()
- test_processus_vivant_sous_windows()
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- LienSurveillant
- test_fonctions_de_windows()
- Principal
- test_surveillant_demarrage.py
- Path
- telecharger()
- Placeur
- surveiller()
- lire()
- rechercher()
- Disque
- Horloge (horloge.py)
- tester_ventilateurs()
- LecteurTensionNvapi
- .charger()
- Reference
- Palier
- CLAUDE.md
- processus_ouverts()
- Installateur
- SurveillantAbsent
- memtest()
- .__init__()
- FausseDxcore
- decompresser()
- ._lignes_reglage()
- test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage
- ctypes
- Outils de test retenus
- essai_installateur.ps1
- Bureau
- Kernel32Simule
- FauxInstallateur
- ListeLangues
- analyser_presentmon()
- _Reponse
- Temps
- FauxKernel32
- test_annuler_seulement_pendant_le_telechargement()
- Acces<C, F>
- garde_materiel.py
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- conftest.py
- _Redirections
- _Fil
- position()
- betas_voulues()
- _figes_par_le_mode()
- app()
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs

## God Nodes (most connected - your core abstractions)
1. `Mode` - 341 edges
2. `tr()` - 222 edges
3. `Reglage` - 219 edges
4. `creer_carte()` - 205 edges
5. `Options` - 178 edges
6. `rechercher_en_simulation()` - 156 edges
7. `pilote_pour()` - 153 edges
8. `Duree` - 146 edges
9. `FenetreAccueil` - 144 edges
10. `Marque` - 125 edges

## Surprising Connections (you probably didn't know these)
- `Verrou` --implements--> `Une seule recherche ou écriture à la fois`  [INFERRED]
  gpu_tuner/systeme/verrou.py → SPEC.md
- `PauseDemandee` --implements--> `Pause immédiate et reprise`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
- `PuissanceLimitee` --implements--> `Limite de puissance du BIOS respectée`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
- `Journal` --implements--> `Journal écrit avant application`  [INFERRED]
  gpu_tuner/journal.py → SPEC.md
- `Courbe` --implements--> `Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C)`  [INFERRED]
  gpu_tuner/ventilation.py → SPEC.md

## Import Cycles
- 1-file cycle: `ventilateurs/src/sha256.rs -> ventilateurs/src/sha256.rs`
- 2-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs.py -> gpu_tuner/securite/surveillant.py`
- 2-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs_amd.py -> gpu_tuner/securite/surveillant.py`
- 2-file cycle: `ventilateurs/src/carte.rs -> ventilateurs/src/garde.rs -> ventilateurs/src/carte.rs`
- 2-file cycle: `ventilateurs/src/garde.rs -> ventilateurs/src/simulee.rs -> ventilateurs/src/garde.rs`
- 2-file cycle: `ventilateurs/src/systeme/mod.rs -> ventilateurs/src/systeme/windows.rs -> ventilateurs/src/systeme/mod.rs`
- 2-file cycle: `ventilateurs/src/systeme/mod.rs -> ventilateurs/src/systeme/unix.rs -> ventilateurs/src/systeme/mod.rs`
- 3-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs_amd.py -> gpu_tuner/securite/ventilateurs.py -> gpu_tuner/securite/surveillant.py`
- 3-file cycle: `ventilateurs/src/carte.rs -> ventilateurs/src/garde.rs -> ventilateurs/src/simulee.rs -> ventilateurs/src/carte.rs`

## Hyperedges (group relationships)
- **Filets de sécurité** — spec_garde_unique, spec_bornes, spec_relecture, spec_surveillant, spec_journal_avant, spec_origine_remise, spec_verrou [EXTRACTED 1.00]
- **Fin d'une recherche** — spec_marges, spec_validation_longue, spec_reculs, spec_memoire_rendue [EXTRACTED 1.00]
- **Ventilateurs** — spec_courbe_ventilateurs, spec_conducteur_gardien, spec_prereglages_80, spec_ventilateurs_amd [EXTRACTED 1.00]

## Communities (191 total, 37 thin omitted)

### Community 0 - "Cœur commun et langues"
Cohesion: 0.04
Nodes (54): chemin_lisible(), ecrire_json(), lire_json(), _refuser(), lire_api(), _chiffres(), etapes_courtes(), texte_communaute() (+46 more)

### Community 1 - "Tests limites du moteur"
Cohesion: 0.02
Nodes (101): HorlogeVirtuelle, CapteursMuets, ArretRecherche, ArretSecurite, CapteursPerdus, conseil_restauration(), PauseDemandee, PiloteChange (+93 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.04
Nodes (54): TypeCharge, Banc, Contexte, DescriptionOutil, Fin, OutilDeTest, OutilInutilisable, Tic (+46 more)

### Community 3 - "Ligne de commande"
Cohesion: 0.03
Nodes (59): simulation(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_desinstallation(), cmd_diagnostic_amd(), cmd_diagnostic_reel(), cmd_essai_outils() (+51 more)

### Community 4 - "Options et scénarios simulés"
Cohesion: 0.04
Nodes (58): Options, creer_scenario(), Duree, test_mode_3_finit_par_trouver(), test_mode_3_sans_perte_trouve_ou_dit_pourquoi(), test_etapes_annoncees_et_duree_totale(), test_rapport_sans_balise_venue_des_donnees(), garde_pour() (+50 more)

### Community 5 - "Windows et reprise automatique"
Cohesion: 0.03
Nodes (56): _codage_console(), executer_systeme(), lecture_seule(), lancer_reel(), lancer_detache(), complete(), dossier_systeme(), powershell() (+48 more)

### Community 6 - "Verdicts et critères"
Cohesion: 0.04
Nodes (66): Jugement, juger(), empeche(), manque_un_passage(), _motif(), passages_compares(), ResultatCharge, _visees() (+58 more)

### Community 7 - "Session de recherche"
Cohesion: 0.04
Nodes (18): Pièges non évidents du code, suite(), _max(), _moy(), PARAM(), ResultatEssai, Session, motif_evenement() (+10 more)

### Community 8 - "Carte réelle et chemins rares"
Cohesion: 0.04
Nodes (37): CarteReelle, _vraie_carte(), Materiel, preparer(), radeon(), test_pc_eteint_apres_une_pause_automatique(), test_la_fenetre_rouvre_vraiment_la_carte(), test_pilote_mis_a_jour_fenetre_ouverte() (+29 more)

### Community 9 - "Recherche en simulation"
Cohesion: 0.04
Nodes (56): creer_carte(), rechercher_en_simulation(), puce_ryzen(), test_aucune_carte_ou_plusieurs(), test_carte_muette_n_importe_quand_jamais_prise_pour_une_autre(), test_ecriture_directe_refusee(), test_fichier_de_la_carte_abime(), test_portable_reconnu_a_son_nom() (+48 more)

### Community 10 - "Journal et pilotes simulés"
Cohesion: 0.06
Nodes (52): cmd_diagnostic(), Journal, pilote_pour(), banc_simule(), clore_interruption(), _restaurer_une_fois(), SystemeSimule, diagnostic() (+44 more)

### Community 11 - "Avancée gardée et arrêts"
Cohesion: 0.03
Nodes (47): prevenir_avant_l_extinction(), commande_reelle(), app(), attendre(), chercher(), en_pleine_recherche(), erreur_a(), sur_session() (+39 more)

### Community 12 - "Recherche sur vraie carte"
Cohesion: 0.06
Nodes (54): analyser(), mode_materiel(), RedemarrageSimule, lire_accord(), noter_accord(), redemarrage_note(), test_recherche_complete_sur_la_radeon_imitee(), ouvrir() (+46 more)

### Community 13 - "Fenêtre principale"
Cohesion: 0.05
Nodes (13): FenetreAccueil, choisir(), _Verification, _vider(), duree_estimee(), duree_revalidation(), _heures(), fenetres() (+5 more)

### Community 14 - "Pilote AMD (ADLX)"
Cohesion: 0.06
Nodes (16): _Connexion, ErreurAdlx, _lu(), _mesure(), _nom(), _ok(), PiloteAdlx, essayer() (+8 more)

### Community 15 - "Application et notification au démarrage"
Cohesion: 0.05
Nodes (41): demarrage_dans(), actif(), appliquer_personnalise(), au_demarrage(), _chemin(), _garde(), garder_maj_pilote(), noter_demarrage() (+33 more)

### Community 16 - "Navigateurs"
Cohesion: 0.05
Nodes (37): avec_puce(), _lire_note(), Navigateurs, nom_affiche(), _programmes(), _racine(), Registre, remettre() (+29 more)

### Community 17 - "Interface matérielle et garde"
Cohesion: 0.05
Nodes (29): PiloteGPU, _garde(), Sortie, _test14(), _test15(), _test16_avant(), _verifier_carte(), charger_pilote() (+21 more)

### Community 18 - "Réglages déjà trouvés"
Cohesion: 0.04
Nodes (49): appliquer(), _aussi_pousse(), avancee_recherche(), etapes_trouvees(), origine_de(), retenu(), meilleur_trouve(), revenir_origine() (+41 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.06
Nodes (9): c_nvmlClockOffset_t, NvmlSimule, NvmlRedemarre, NvmlMuette, sans_puissance(), refus(), Verrouillee, restaurer() (+1 more)

### Community 20 - "Traductions et affichage"
Cohesion: 0.04
Nodes (43): activer(), cle_pluriel(), code_pour(), forme(), langue_systeme(), langues_windows(), _liste_windows(), tr_capitales() (+35 more)

### Community 21 - "Modes et bornes"
Cohesion: 0.06
Nodes (41): analyser_valeur(), ConseillerScripte, Mode, calculer_bornes(), ecritures_hors_bornes(), environnement(), test_l_utilisateur_resserre_des_deux_cotes(), test_origine_pas_vraiment_remise_vue_par_la_relecture() (+33 more)

### Community 22 - "Imitation d'ADLX"
Cohesion: 0.05
Nodes (15): ADLX_GPU_TYPE, _Base, GPU, GPUTuningServices, ManualGraphicsTuning2, ManualPowerTuning, ManualVRAMTuning2, MetriquesPrisesEnCharge (+7 more)

### Community 23 - "Essai de réglages et fichiers abîmés"
Cohesion: 0.05
Nodes (37): cmd_essai_reglages(), charge_furmark(), etape1(), etape2(), banc(), creer(), test_raisons_de_bridage_avec_l_ancien_nom(), test_cases_du_bas() (+29 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.07
Nodes (38): dossier_programme(), emplacement_permis(), inclure(), OutilsIndisponibles, _premier(), preparer(), programmes_windows(), trouver() (+30 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (45): Acces, autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste() (+37 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (6): diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), Capacite

### Community 27 - "Options du mode 1"
Cohesion: 0.06
Nodes (44): app(), attendre(), fenetre(), test_recherche_puis_appliquer_depuis_mes_resultats(), chercher(), test_jeu_verifie_puis_joue_pendant_le_test_long(), test_raison_montree_pour_une_ancienne_recherche(), raison() (+36 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "Spécification et documents"
Cohesion: 0.05
Nodes (48): Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, seuil_memoire(), Bornes : intersection pilote, mode et nos maxima, Résultats de la communauté par tickets GitHub (+40 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.05
Nodes (38): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+30 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.09
Nodes (36): Etat, test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement(), test_winget_ignore_s_il_telecharge_hors_editeur(), archive_zip(), FausseSignature (+28 more)

### Community 32 - "Tests limites des stratégies"
Cohesion: 0.06
Nodes (36): amd(), besoin(), Essais, limite(), mode2(), mode3(), test_amd_memoire(), test_amd_mode_1_frequence() (+28 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.07
Nodes (12): Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation, sha256() (+4 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (26): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+18 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.07
Nodes (28): gestionnaire_reel(), ErreurTelechargement, HorsLigne, ExecuteurOutils, _exiger_https(), GitHubApi, _lire(), _ouvrir() (+20 more)

### Community 36 - "Interface technique"
Cohesion: 0.05
Nodes (24): demarrage_sans_fenetre(), dossier_demande(), erreur_imprevue(), FenetrePrincipale, main(), montrer(), _montrer_erreurs(), crochet() (+16 more)

### Community 37 - "Carte simulée"
Cohesion: 0.07
Nodes (15): _amd_valeurs(), c0(), CarteSimulee, creer_amd(), creer_nvidia(), EvenementWindows, grille_v(), _identite() (+7 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (36): arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais(), DEMARRAGE (+28 more)

### Community 39 - "Cartes de la fenêtre"
Cohesion: 0.05
Nodes (21): charger_polices(), _polices_embarquees(), taille_initiale(), CarteDemo, mesurer_ventilateurs(), test_polices_embarquees(), test_textes_jamais_ecrases_dans_une_petite_fenetre(), test_onglet_ventilateurs_de_bout_en_bout() (+13 more)

### Community 40 - "Recherche, rapport et surveillant"
Cohesion: 0.08
Nodes (28): afficher(), _etape(), _afficher(), _armer_reprise(), _banc(), _chemins(), _confirmer_reprise(), _copier_sortie() (+20 more)

### Community 41 - "Recherche en pause"
Cohesion: 0.06
Nodes (27): _age(), lire_journal(), recherche_en_pause(), app(), attendre(), fenetre(), interrompre(), observateur() (+19 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.08
Nodes (34): variation_normale(), signataire_conforme(), _Jeton, _nouveau_jeton(), origine_relue(), charge(), mesure(), test_baisse_anormale_du_score() (+26 more)

### Community 43 - "Accueil et communauté"
Cohesion: 0.07
Nodes (26): carte_pour(), lire(), chercher(), test_accueil_trois_boutons_duree_et_sans_jargon(), test_appliquer_puis_revenir_a_l_origine(), test_appliquer_un_resultat_malgre_une_recherche_interrompue(), test_autre_carte_jamais_appliquee(), test_duree_estimee_corrigee_par_la_mesure() (+18 more)

### Community 44 - "Éléments de la fenêtre"
Cohesion: 0.08
Nodes (6): BarreBas, _bouton(), _carte_mode(), _label(), PetitI, PanneauBetas

### Community 45 - "Réglages et stratégie NVIDIA"
Cohesion: 0.06
Nodes (12): Reglage, _avec_marges(), Bornes, test_marges_prises_vers_l_origine_jamais_au_dela(), marges(), test_regles_d_un_mode_verifiees_meme_avec_des_bornes_trop_larges(), marges(), test_jamais_negatif() (+4 more)

### Community 46 - "Tests des outils réels"
Cohesion: 0.11
Nodes (37): arguments_presentmon(), type_appareil(), test_blender_sans_fichier_de_sortie(), test_journal_de_furmark_absent(), test_vraie_sortie_de_blender_toujours_lue(), blender(), derouler(), fabrique_blender() (+29 more)

### Community 47 - "Onglet Ventilateurs et rapport HTML"
Cohesion: 0.08
Nodes (14): afficher(), fini(), seconde(), vram_fabricant(), PageVentilateurs, tr(), en_html(), historique() (+6 more)

### Community 48 - "Verrou unique"
Cohesion: 0.10
Nodes (21): rechercher(), Effacement, _bloquer(), occupe(), Verrou, choix(), test_autre_carte_jamais_reglee(), test_choix_refuse_pendant_une_recherche_ou_carte_muette() (+13 more)

### Community 49 - "Stratégie commune"
Cohesion: 0.06
Nodes (9): Strategie, test(), Projet « vibe codé », testé sur RTX 5070 seulement, AMD jamais testé, Les trois modes de recherche, Vibe-coded, tested only on an RTX 5070, AMD never tested, Three search modes, Mode 2 : overclocking + undervolting, Mode 3 : undervolting, mêmes performances (+1 more)

### Community 50 - "Tests des ventilateurs"
Cohesion: 0.07
Nodes (17): fermer_pilote(), Regulateur, attendre(), CarteEssai, construire(), carte(), enfants(), programme() (+9 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "Choix de la carte"
Cohesion: 0.08
Nodes (19): choisir_carte(), diagnostic_amd(), _lire(), ouvrir_adlx(), cartes_amd(), cartes_nvidia(), choisir(), importer() (+11 more)

### Community 54 - "Choix de ventilation"
Cohesion: 0.08
Nodes (23): Choix, courbe_manuelle(), courbe_pour(), _decalage(), _entier(), lire_choix(), courbe(), lire_mesures() (+15 more)

### Community 55 - "Pannes rares NVML"
Cohesion: 0.07
Nodes (22): _Memoire, NVMLError, _Pci, _Utilisation, score_blender(), boites(), carte_qui_refuse(), refus() (+14 more)

### Community 56 - "Tester mon PC"
Cohesion: 0.06
Nodes (11): lire_nvml(), tests_pc(), FauxNvml, test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak() (+3 more)

### Community 57 - "Tests du système Windows"
Cohesion: 0.09
Nodes (22): LASTINPUTINFO, SYSTEM_POWER_STATUS, test_arret_anormal_plus_ancien_que_le_reglage_ignore(), test_evenements_relus_une_fois_si_powershell_ne_repond_pas(), Kernel32, Shell32, _struct(), systeme() (+14 more)

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "Programme des ventilateurs côté Python"
Cohesion: 0.10
Nodes (21): arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer(), motif_arret(), programme() (+13 more)

### Community 60 - "Processus des outils"
Cohesion: 0.08
Nodes (15): Groupe, LIMITES, test_consignes_donnees_a_windows(), _fonction(), test_programmes_ouverts_par_l_outil(), __init__(), ouvrir(), FauxProgramme (+7 more)

### Community 61 - "Stratégie NVIDIA"
Cohesion: 0.13
Nodes (16): arrondir_bas(), StrategieNvidia, tient(), tient(), mesure(), test_memoire_comparee_au_coeur_d_origine_avec_la_puissance_du_mode(), test_mode_1_garde_tel_quel(), test_mode_2_trop_de_watts_avant_la_validation() (+8 more)

### Community 62 - "Réglage personnalisé"
Cohesion: 0.07
Nodes (16): choix_propose(), ouvrir(), theme(), valeurs_choisies(), bornes_application(), bornes_personnalisees(), test_frequence_maximale_sous_le_minimum_du_pilote(), app() (+8 more)

### Community 63 - "Appliquer depuis Mes résultats"
Cohesion: 0.07
Nodes (12): resume_reglage(), texte_stables(), EtapeTrouvee, recherche_sans_validation(), RechercheEnPause, texte_fin(), test_boutons_cliques_pendant_une_recherche(), test_etapes_courtes_du_mode_3() (+4 more)

### Community 64 - "Tests des préréglages"
Cohesion: 0.11
Nodes (20): arrete(), essais_pour(), suivre_les_charges(), test_arret_demande(), test_arret_puissance_remise(), test_aucune_perte_ni_de_score_ni_de_frequence(), test_carte_deja_trop_chaude_toute_seule(), test_carte_instable_rien_n_est_garde() (+12 more)

### Community 65 - "Lecture du journal"
Cohesion: 0.11
Nodes (10): ContenuJournal, _entier(), _nombre(), _reference(), _reglage(), _serialiser(), _texte(), _utilisable() (+2 more)

### Community 66 - "Tests limites des outils"
Cohesion: 0.11
Nodes (21): furmark_a_deux(), fabrique(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_controle_de_memoire_qui_n_ecrit_rien(), fabrique(), test_derniere_ligne_de_furmark_entiere(), fabrique() (+13 more)

### Community 67 - "Recherche des préréglages"
Cohesion: 0.14
Nodes (7): Temperatures, _fin_de_charge(), _frequence(), _score(), _temperature(), TestsVentilateurs, test_limite_de_temperature_sous_celle_de_la_recherche()

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.14
Nodes (14): GardeVentilateurs, RefusReglage, choisir(), test_carte_sans_mode_0_tour(), test_courbe_confiee_puis_rendue(), test_courbe_refusee_ou_pas_prise_en_compte(), test_courbe_trop_lente_ou_carte_non_reglable_refusee(), test_reglage_automatique_du_logiciel_d_amd() (+6 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.11
Nodes (4): ADLX_RESULT, ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.10
Nodes (8): FenetreMiseAJour, _Fil, mettre_a_jour(), a_proposer(), beta_a_proposer(), Version, _mise_a_jour(), test_nouvelle_version()

### Community 72 - "Manifeste des outils"
Cohesion: 0.10
Nodes (19): charger(), domaine_autorise(), github(), ManifesteInvalide, verifier(), main(), verifier(), test_adresse_de_l_editeur() (+11 more)

### Community 73 - "Contrôle des traductions"
Cohesion: 0.14
Nodes (15): lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture(), _fichiers() (+7 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "ventilateurs_amd.py"
Cohesion: 0.11
Nodes (11): main(), ouvrir_pilote(), arretes(), au_demarrage(), _bonne_carte(), commande(), concerne(), EssaisEnCours (+3 more)

### Community 76 - "lire_ticket()"
Cohesion: 0.11
Nodes (17): _champs(), depart(), lire(), lire_ticket(), nom_carte(), _nombre(), Partage, resumer() (+9 more)

### Community 77 - "SystemeWindows"
Cohesion: 0.12
Nodes (7): LecteurPdh, nom_processus_windows(), diagnostic_systeme(), SystemeWindows, fabrique(), test_compteurs_de_windows(), test_veille_bloquee()

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 79 - "test_cas_limites_nvidia.py"
Cohesion: 0.13
Nodes (15): garde_de(), refuse(), appel(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres(), test_limite_de_puissance_en_partie_illisible() (+7 more)

### Community 80 - "test_cas_limites_surveillant.py"
Cohesion: 0.12
Nodes (13): alerte(), test_bonne_carte_surveillee(), test_dix_secondes_de_silence(), test_fige_une_seule_remise_puis_de_nouveau_surveille(), test_limite_de_temperature(), test_logiciel_disparu_on_insiste(), test_pret_des_le_premier_tour(), test_remise_ratee_retentee_tant_qu_il_est_fige() (+5 more)

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.18
Nodes (18): attendre(), fenetre(), installe(), lu(), ouvrir(), test_a_jour_ou_hors_ligne(), test_autre_carte_ou_profil_abime_rien_n_est_repris(), test_beta_jamais_proposee_en_haut_a_droite() (+10 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.16
Nodes (18): images_par_seconde_stk(), test_chaque_lancement_a_ses_fichiers(), fabrique_jeu(), fabrique(), ecrire(), jeu(), rapport(), test_ancien_rapport_jamais_relu() (+10 more)

### Community 83 - "StrategieAmd"
Cohesion: 0.20
Nodes (6): StrategieAmd, test(), test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit(), test_amd_pas_du_pilote()

### Community 84 - "conseiller.py"
Cohesion: 0.12
Nodes (7): ConseillerIA, ConseillerOllama, ouvreur_local(), _SansRedirection, test_ia_ignore_le_mandataire(), test_ia_en_ligne_refusee(), test_ollama_absent_ne_bloque_pas()

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.09
Nodes (3): Metriques, test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 86 - "SuiviGpu"
Cohesion: 0.12
Nodes (10): FilSuivi, Releve, SuiviGpu, test_fil_de_releves(), test_systeme_windows_suit_la_carte_pendant_la_recherche(), suivi(), test_jeu_ouvert_sur_la_puce(), test_systeme_windows_relit_le_choix_a_chaque_recherche() (+2 more)

### Community 87 - "test_onglet_ventilateurs.py"
Cohesion: 0.11
Nodes (11): attendre(), CarteLente, session(), faire_les_tests(), test_arreter_les_tests(), test_autre_reglage_applique_depuis_les_tests(), test_courbe_a_la_souris_et_au_clavier(), test_fenetre_fermee_ou_windows_qui_s_eteint() (+3 more)

### Community 88 - "GardePuissance"
Cohesion: 0.16
Nodes (10): _carte_prete(), _demarrage_seul(), muette(), GardePuissance, test_fichier_de_puissance_abime_ou_d_une_autre_carte(), test_garde_puissance_apres_un_arret_brutal(), test_limite_changee_depuis_laissee_telle_quelle(), test_plafond_pose_par_un_autre_programme_garde() (+2 more)

### Community 90 - "restaurer()"
Cohesion: 0.17
Nodes (15): ecrire_materiel(), lire_temperature(), restaurer(), pousser(), test_surveillant_apres_un_plantage_du_pilote(), test_surveillant_remet_l_origine_meme_carte_deplacee(), test_connexion_vraiment_rouverte_apres_un_redemarrage_du_pilote(), test_temperature_illisible_le_surveillant_continue() (+7 more)

### Community 91 - "LienGardien"
Cohesion: 0.14
Nodes (8): GardienPerdu, LienGardien, outils(), test_vraie_carte_gardien_intervenu(), battement(), test_gardien_des_tests(), test_gardien_des_tests_absent(), test_gardien_des_tests_disparu_fige_ou_intervenu()

### Community 92 - "test_compteurs_gpu.py"
Cohesion: 0.13
Nodes (14): par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, separer(), _Valeur, suivi_avec(), test_charge_faible_ou_breve_ignoree(), test_compteurs_absents_la_recherche_continue() (+6 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.18
Nodes (12): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+4 more)

### Community 94 - "Horloge"
Cohesion: 0.11
Nodes (8): test_repos_sans_depasser_ni_reculer(), fabrique(), FauxLanceur, FauxProcessus, Horloge, test_memtest_erreurs_d_une_autre_carte_ignorees(), avec_erreur(), test_blender_mal_prepare()

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 96 - "ecrire_atomique()"
Cohesion: 0.13
Nodes (11): ecrire_atomique(), demandee(), eteindre(), noter(), noter_fin(), reprendre_fin(), test_commande(), test_ecriture_simple() (+3 more)

### Community 97 - "test_robustesse.py"
Cohesion: 0.16
Nodes (13): lancer(), test_activite_utilisateur_refait_le_test(), test_arret_d_urgence(), test_capteurs_muets(), test_fonction_absente_mode_impossible_explique(), test_frequence_visee_non_atteinte(), test_pilote_qui_applique_une_autre_valeur(), test_pilote_qui_change_de_version() (+5 more)

### Community 98 - "Ecran"
Cohesion: 0.15
Nodes (7): ecran_qt(), libelle(), nom_ecran(), PanneauEcrans, Ecran, garder(), voulu()

### Community 99 - "nvidia_nvml.py"
Cohesion: 0.10
Nodes (6): _ReglageAutomatique, ErreurPilote, hacher_identifiant(), Ventilateurs, test_echec_de_restauration_signale(), echec()

### Community 100 - "test_essai_outils.py"
Cohesion: 0.20
Nodes (10): CheminsOutils, exe(), lancer(), Outils, rtx50(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2(), test_partie5_complete_sans_rien_ecrire() (+2 more)

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.14
Nodes (4): Fenetres, RECT, test_fenetres_de_windows(), texte()

### Community 102 - "environnement.py"
Cohesion: 0.12
Nodes (7): assainir(), dossier_windows(), lire_registre(), Variables d'environnement dangereuses retirées, test_environnement_une_valeur_illisible_n_empeche_pas_les_autres(), test_environnement_quand_windows_ne_repond_pas(), test_variables_d_environnement_hostiles()

### Community 103 - "test_scripts_pc.py"
Cohesion: 0.13
Nodes (7): test_bat_sans_conversion_de_fins_de_ligne(), test_lanceur_appelle_un_script_existant(), test_lanceur_ascii_et_crlf(), test_lanceur_etiquettes_definies(), test_parties_2_3_ne_reglent_rien(), test_parties_2_3_options_toutes_dans_tests_pc(), test_ps1_en_ascii()

### Community 104 - "re"
Cohesion: 0.23
Nodes (14): test_options_de_furmark_dans_la_vraie_aide(), lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique(), test_blender_resultat_json(), test_furmark_fichier_de_score_s_allonge_a_chaque_passage(), test_furmark_journal_dans_notre_dossier_en_charge() (+6 more)

### Community 105 - "AdlxSimule"
Cohesion: 0.14
Nodes (7): ADLXHelper, AdlxSimule, SansPiloteNvidia, surveille(), brancher(), test_ni_nvidia_ni_amd(), test_pilote_nvidia_muet_dit_l_erreur_nvidia()

### Community 106 - "plus_recentes()"
Cohesion: 0.15
Nodes (11): _controle(), _date(), numero(), plus_recentes(), verifier(), proposee(), test_adresse_etrangere_refusee(), test_empreinte_taille_et_date_de_github() (+3 more)

### Community 107 - "test_limite_puissance_fixe.py"
Cohesion: 0.19
Nodes (10): carte_bios(), gagne(), test_autres_modes_jamais_concernes(), test_bios_qui_laisse_monter_un_peu(), test_bios_qui_ne_laisse_pas_monter(), test_carte_deja_au_maximum(), test_limite_basse_qui_freine_meme_la_charge_legere(), test_reprise_apres_un_refus() (+2 more)

### Community 108 - "ResultatMode"
Cohesion: 0.18
Nodes (4): _ecrire(), enregistrer(), ResultatMode, test_gains_en_mots_simples()

### Community 109 - "test_depot.py"
Cohesion: 0.13
Nodes (8): hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste(), test_installateur_et_programmes_compiles(), test_le_verificateur_lit_aussi_le_programme_en_rust(), test_programme_des_ventilateurs_livre()

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 112 - "fenetres.py"
Cohesion: 0.13
Nodes (3): sur_ecran(), Processus, test_fenetre_deplacee_sur_l_ecran_choisi()

### Community 113 - "test_ecran_des_tests.py"
Cohesion: 0.16
Nodes (8): attendre(), ouvrir(), Processus, test_disque_plein(), test_lanceur_deplace_puis_s_arrete_avec_l_outil(), test_pas_de_menu_sans_ecran_lu(), test_repere_se_referme_tout_seul(), test_une_panne_n_empeche_jamais_un_test()

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "EtatPoste"
Cohesion: 0.14
Nodes (3): EtatPoste, Systeme, test_avertissements_sans_bloquer()

### Community 116 - "lien()"
Cohesion: 0.15
Nodes (7): lien(), Processus, test_battement(), test_demarrage_du_surveillant(), test_fin_de_la_recherche(), test_surveillant_impossible_a_lancer(), test_surveillant_qui_ne_demarre_pas()

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - "Courbe"
Cohesion: 0.20
Nodes (6): Courbe, points_pour(), ecart(), test_points_de_la_courbe(), test_points_decales_ou_impossibles(), test_vitesses_entre_les_points()

### Community 119 - "ecrire_signal()"
Cohesion: 0.13
Nodes (9): ecrire_signal(), m(), surveiller(), scenario(), scenario(), scenario(), test_trois_secondes_de_suite_trop_chaud(), scenario() (+1 more)

### Community 120 - "test_processus_vivant_sous_windows()"
Cohesion: 0.16
Nodes (7): _importer_adlx(), _importer_nvml(), processus_vivant(), _vivant_windows(), test_processus_vivant(), test_processus_vivant_sous_windows(), test_processus_vivant_sous_windows_sans_os_kill()

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.25
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 123 - "_Copie"
Cohesion: 0.18
Nodes (3): _Copie, _Fermee, test_ecran_incapable_la_copie_continue()

### Community 124 - "LienSurveillant"
Cohesion: 0.22
Nodes (3): LienSurveillant, test_processus_du_surveillant_pour_de_vrai(), test_fin_normale_seulement_si_origine_remise()

### Community 125 - "test_fonctions_de_windows()"
Cohesion: 0.19
Nodes (6): portable(), alimentation(), batterie(), prevenu_en_premier(), test_fonctions_de_windows(), __init__()

### Community 126 - "Principal"
Cohesion: 0.23
Nodes (4): Principal, test_heure_du_pc_changee_pendant_une_recherche(), test_reveil_du_pc_apres_une_veille(), test_signal_de_vie_illisible()

### Community 127 - "test_surveillant_demarrage.py"
Cohesion: 0.31
Nodes (9): lancer_surveillant(), preparer_profil(), reglage_actif(), test_decision_demarrage(), test_logiciel_disparu(), test_logiciel_fige(), test_tache_ne_reapplique_rien_apres_arret_anormal(), test_tache_ne_reapplique_rien_apres_changement_de_pilote() (+1 more)

### Community 128 - "Path"
Cohesion: 0.18
Nodes (5): dossier_installe(), _environnement(), installer(), ouvrir_nouvelle(), test_installation_logiciel_ouvert()

### Community 129 - "telecharger()"
Cohesion: 0.18
Nodes (5): ErreurInstallation, nettoyer(), telecharger(), Telechargeur, test_installateur_verifie_avant_d_etre_garde()

### Community 130 - "Placeur"
Cohesion: 0.31
Nodes (5): Placeur, _suivre(), lancer(), test_l_utilisateur_peut_la_remettre_ailleurs(), test_seulement_les_nouvelles_fenetres_de_l_outil()

### Community 131 - "surveiller()"
Cohesion: 0.29
Nodes (4): _alerter(), _ecrire_atomique(), Silence, surveiller()

### Community 132 - "lire()"
Cohesion: 0.24
Nodes (7): DISPLAY_DEVICEW, lire(), _lire(), MONITORINFOEXW, _peripherique(), vrais_pixels(), test_ecrans_lus()

### Community 133 - "rechercher()"
Cohesion: 0.20
Nodes (5): _CarteVide, preparer(), rechercher(), sur_session(), test_rapport_entierement_traduit()

### Community 134 - "Disque"
Cohesion: 0.22
Nodes (4): Disque, disque(), test_fenetre_carte_muette(), test_fenetre_disque_plein()

### Community 135 - "Horloge (horloge.py)"
Cohesion: 0.22
Nodes (3): Horloge, HorlogeReelle, test_signal_de_vie_pendant_une_lecture_lente_de_windows()

### Community 136 - "tester_ventilateurs()"
Cohesion: 0.24
Nodes (4): tester_ventilateurs(), battement(), GardienIntervenu, test_vraie_carte_gardien_absent_rien_n_est_ecrit()

### Community 138 - ".charger()"
Cohesion: 0.22
Nodes (6): Pannes, etat_carte(), test_recherche_refusee_si_le_surveillant_ne_demarre_pas(), init(), lanceur(), test_surveillant_surveille_la_temperature()

### Community 139 - "Reference"
Cohesion: 0.31
Nodes (4): Reference, test_reference_abimee_mesuree_de_nouveau(), test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 140 - "Palier"
Cohesion: 0.29
Nodes (5): _entre(), Palier, Prereglage, prereglages(), test_prereglages_par_niveau_de_silence()

### Community 141 - "CLAUDE.md"
Cohesion: 0.22
Nodes (6): Écritures seulement par la garde, Publication automatique des démos, Temps virtuel en simulation, Texte de la page d'une démo, Texte de la page d'une vraie version, Cartes simulées NVIDIA et AMD

### Community 142 - "processus_ouverts()"
Cohesion: 0.28
Nodes (4): correspondants(), processus_ouverts(), test_logiciels_de_reglage_et_acces_a_distance(), test_etat_du_poste()

### Community 143 - "Installateur"
Cohesion: 0.36
Nodes (3): Installateur, installateur(), test_menage_apres_une_mise_a_jour()

### Community 144 - "SurveillantAbsent"
Cohesion: 0.25
Nodes (5): SurveillantAbsent, test_surveillant_absent_rien_n_est_programme(), demarrer(), test_pas_de_surveillant_pas_de_recherche(), absent()

### Community 145 - "memtest()"
Cohesion: 0.36
Nodes (9): test_controle_de_memoire_arrete_a_la_seconde(), fabrique_memtest(), memtest(), fabrique(), test_memtest_arrete_tout_seul_avec_un_code(), test_memtest_erreur_trouvee(), test_memtest_sans_erreur_arrete_a_la_duree(), test_memtest_sans_journal_inutilisable() (+1 more)

### Community 146 - ".__init__()"
Cohesion: 0.22
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 148 - "decompresser()"
Cohesion: 0.25
Nodes (5): decompresser(), test_decompression_jamais_hors_du_dossier(), test_programmes_decompresses_en_dernier(), zip_de(), test_archive_avec_des_dossiers()

### Community 150 - "test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage"
Cohesion: 0.32
Nodes (4): JeuAilleurs, OutilEnPanne, test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge()

### Community 151 - "ctypes"
Cohesion: 0.62
Nodes (3): ecrire(), lire(), main()

### Community 152 - "Outils de test retenus"
Cohesion: 0.33
Nodes (5): Licences des quatre outils de test, Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus, Installation automatique des outils, Versions et empreintes figées des outils

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 158 - "analyser_presentmon()"
Cohesion: 0.33
Nodes (4): analyser_presentmon(), ImagesParSeconde, test_images_les_plus_lentes(), test_presentmon_images_par_seconde()

### Community 164 - "garde_materiel.py"
Cohesion: 0.50
Nodes (3): decision(), main(), Jamais de vrai matériel depuis Claude

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 167 - "_Redirections"
Cohesion: 0.50
Nodes (3): _Redirections, test_redirections_en_https_et_sans_le_jeton(), suite()

### Community 170 - "betas_voulues()"
Cohesion: 0.50
Nodes (3): betas_voulues(), test_betas_dans_l_onglet_options(), test_betas_par_defaut_et_choix_abime()

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2030 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **37 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Mode` connect `Modes et bornes` to `Cœur commun et langues`, `Tests limites du moteur`, `Outils de test réels`, `Ligne de commande`, `Options et scénarios simulés`, `Windows et reprise automatique`, `Verdicts et critères`, `Session de recherche`, `Carte réelle et chemins rares`, `Recherche en simulation`, `Journal et pilotes simulés`, `Avancée gardée et arrêts`, `Recherche sur vraie carte`, `Fenêtre principale`, `Application et notification au démarrage`, `Navigateurs`, `Interface matérielle et garde`, `Réglages déjà trouvés`, `Traductions et affichage`, `Essai de réglages et fichiers abîmés`, `Pilote NVIDIA (NVML)`, `Options du mode 1`, `Tests limites des stratégies`, `Interface technique`, `Cartes de la fenêtre`, `Recherche, rapport et surveillant`, `Recherche en pause`, `Tests limites généraux`, `Accueil et communauté`, `Éléments de la fenêtre`, `Réglages et stratégie NVIDIA`, `Tests des outils réels`, `Onglet Ventilateurs et rapport HTML`, `Verrou unique`, `Pannes rares NVML`, `Stratégie NVIDIA`, `Réglage personnalisé`, `Appliquer depuis Mes résultats`, `Tests des préréglages`, `lire_ticket()`, `test_mise_a_jour.py`, `StrategieAmd`, `test_robustesse.py`, `test_limite_puissance_fixe.py`, `ResultatMode`, `test_surveillant_demarrage.py`, `rechercher()`, `tester_ventilateurs()`, `_figes_par_le_mode()`?**
  _High betweenness centrality (0.080) - this node is a cross-community bridge._
- **Are the 255 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 255 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Cœur commun et langues` be split into smaller, more focused modules?**
  _Cohesion score 0.037112777399075966 - nodes in this community are weakly interconnected._
- **Why does `tr()` connect `Onglet Ventilateurs et rapport HTML` to `Cœur commun et langues`, `Tests limites du moteur`, `Outils de test réels`, `Ligne de commande`, `Verdicts et critères`, `Session de recherche`, `Carte réelle et chemins rares`, `Journal et pilotes simulés`, `Fenêtre principale`, `Pilote AMD (ADLX)`, `Application et notification au démarrage`, `Navigateurs`, `Interface matérielle et garde`, `Réglages déjà trouvés`, `Traductions et affichage`, `Installation automatique des outils`, `Pilote NVIDIA (NVML)`, `Tests limites des stratégies`, `Interface technique`, `Recherche, rapport et surveillant`, `Accueil et communauté`, `Éléments de la fenêtre`, `Réglages et stratégie NVIDIA`, `Verrou unique`, `Stratégie commune`, `Programme des ventilateurs côté Python`, `Stratégie NVIDIA`, `Réglage personnalisé`, `Appliquer depuis Mes résultats`, `Recherche des préréglages`, `Garde des ventilateurs`, `Mises à jour`, `ventilateurs_amd.py`, `StrategieAmd`, `test_onglet_ventilateurs.py`, `GardePuissance`, `Ecran`, `nvidia_nvml.py`, `ResultatMode`, `TravailleurReel`, `EtatPoste`, `LienSurveillant`, `surveiller()`, `tester_ventilateurs()`, `Palier`, `._lignes_reglage()`?**
  _High betweenness centrality (0.051) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Tests limites du moteur` be split into smaller, more focused modules?**
  _Cohesion score 0.02292768959435626 - nodes in this community are weakly interconnected._