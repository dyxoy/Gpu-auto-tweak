# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 263 files · ~573,341 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 36 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6244 nodes · 19941 edges · 213 communities (171 shown, 42 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2591 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1e611476`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- materiel.py
- test_cas_limites_moteur.py
- Outils de test réels
- Any
- Journal
- test_vrai_windows.py
- Verdicts et critères
- Session
- CarteReelle
- test_optimiser_ventilateurs.py
- test_refroidissement.py
- lire_journal
- Recherche sur vraie carte
- FenetreAccueil
- PiloteAdlx
- test_notification_demarrage.py
- Navigateurs
- Interface matérielle et garde
- .__init__
- Imitation de NVML
- accueil.py
- Mode
- adlx_simule.py
- creer_scenario
- Installation automatique des outils
- Conducteur des ventilateurs (Rust)
- Pilote NVIDIA (NVML)
- test_cas_limites_resultats.py
- Ventilateurs : accès Windows (Rust)
- SPEC.md
- Ventilateurs : fichiers et lancement (Rust)
- Tests d'installation
- test_cas_limites_strategies.py
- Gestionnaire d'outils
- Carte et garde des ventilateurs (Rust)
- Téléchargements HTTPS
- Interface technique
- carte.py
- Gardien des ventilateurs (Rust)
- Cartes de la fenêtre
- materiel.py
- test_carte_fragile.py
- Tests limites généraux
- test_accueil.py
- _label
- Reglage
- Tests des outils réels
- appliquer_personnalise
- Verrou unique
- StrategieAmd
- en_pleine_recherche
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- Choix de la carte
- securite/ventilateurs.py
- test_limite_puissance_fixe.py
- Tester mon PC
- systeme
- Publication GitHub
- CarteSimulee
- Groupe
- cli.py
- liste
- simulation/__init__.py
- creer_carte
- Lecture du journal
- PanneauBetas
- optimiser_ventilateurs.py
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- SystemServices
- Contrôle des traductions
- Contrôles GitHub
- test_puces_integrees.py
- lire_ticket()
- SystemeWindows
- steps
- .charger
- test_cas_limites_surveillant.py
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- test_programmes_de_windows_par_leur_chemin_complet
- conseiller.py
- test_liaison_adlx.py
- test_recherche_arretee.py
- test_onglet_ventilateurs.py
- mesure
- EditeurCourbe
- restaurer()
- CarteEssai
- test_compteurs_gpu.py
- puces_integrees.py
- charger
- nvml.rs
- banc_reel
- lignes
- PanneauEcrans
- _lu
- test_essai_outils.py
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- ADLXHelper
- mise_a_jour.py
- Options
- ResultatMode
- test_depot.py
- attributes
- Any
- essai
- test_ecran_des_tests.py
- attributes (carte_validee.yml)
- moteur.py
- Telechargeur
- traduction.yml
- AdlxSimule
- m
- surveillant.py
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- LienSurveillant
- test_cas_limites_nvidia.py
- ._passage
- ChoixImpossible
- resultats.py
- Horloge
- Placeur
- ecrire_signal
- Navigateurs
- fenetres
- test_pannes.py
- decompresser
- Principal
- Plage
- surveiller
- Reference
- parametrize
- CapteursMuets
- test_extinction.py
- Strategie
- Metriques
- Verrouille
- .__init__()
- FausseDxcore
- fin_de_recherche
- date
- test_acces_distance.py
- .__init__
- test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage
- essai_installateur.ps1
- Bureau
- etapes_courtes
- FauxInstallateur
- ListeLangues
- subprocess
- _Reponse
- Temps
- FauxKernel32
- test_commandes_rares.py
- Acces<C, F>
- garde_materiel.py
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- conftest.py
- parametrize
- diagnostic_amd
- position
- test_surveillant_demarrage.py
- test_fonctions_de_windows
- test_undervolting_mode1.py
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C)
- 28 langues
- Outils de test retenus
- lecteur_pour_carte_unique
- ErreurAdlx
- rechercher_en_simulation
- scores
- serveur
- pilote_avec
- charger_polices
- Un seul point d'écriture des réglages
- Mode 1 : overclocking
- test_chasse_interface.py
- .chercher_memoire
- signaler_ouvert
- test_recherche_avec_ia_absurde
- test_ecran_change_pendant_un_test
- conseil_restauration
- SurveillantAbsent
- Processus
- windows.py
- test_une_panne_n_empeche_jamais_un_test

## God Nodes (most connected - your core abstractions)
1. `Mode` - 345 edges
2. `tr()` - 223 edges
3. `Reglage` - 219 edges
4. `creer_carte()` - 219 edges
5. `Options` - 180 edges
6. `rechercher_en_simulation()` - 166 edges
7. `pilote_pour()` - 160 edges
8. `Duree` - 148 edges
9. `FenetreAccueil` - 146 edges
10. `Session` - 134 edges

## Surprising Connections (you probably didn't know these)
- `Verrou` --implements--> `Une seule recherche ou écriture à la fois`  [INFERRED]
  gpu_tuner/systeme/verrou.py → SPEC.md
- `PauseDemandee` --implements--> `Pause immédiate et reprise`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
- `PiloteAdlx` --implements--> `Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner`  [INFERRED]
  gpu_tuner/materiel/amd_adlx.py → SPEC.md
- `Garde` --implements--> `Un seul point d'écriture des réglages`  [INFERRED]
  gpu_tuner/securite/garde.py → SPEC.md
- `TypeCharge` --implements--> `Types de charge (lourde, légère, créneaux, score, jeu, VRAM)`  [INFERRED]
  gpu_tuner/modeles.py → SPEC.md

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

## Communities (213 total, 42 thin omitted)

### Community 0 - "materiel.py"
Cohesion: 0.05
Nodes (29): ecran_qt(), appliquer_sens(), demarrage_sans_fenetre(), dossier_demande(), main(), Fin, a_traduire(), DISPLAY_DEVICEW (+21 more)

### Community 1 - "test_cas_limites_moteur.py"
Cohesion: 0.07
Nodes (27): PauseDemandee, test_benchmark_en_boucle(), test_carte_deja_trop_chaude(), test_charge_sans_outil(), test_duree_de_chaque_essai(), test_essai_arrete_au_premier_echec(), test_essai_connu_pas_refait(), test_fin_d_un_outil() (+19 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.07
Nodes (37): TypeCharge, Contexte, DescriptionOutil, Fin, OutilDeTest, OutilInutilisable, Tic, decrire() (+29 more)

### Community 3 - "Any"
Cohesion: 0.26
Nodes (4): _Connexion, _nom(), _ok(), test_adlx_succes_explicite_seulement()

### Community 4 - "Journal"
Cohesion: 0.06
Nodes (38): cmd_diagnostic(), Journal, Banc, banc_simule(), SystemeSimule, test_prereglages_sans_perte(), essai_muet(), session() (+30 more)

### Community 5 - "test_vrai_windows.py"
Cohesion: 0.07
Nodes (19): lancer_reel(), dossier_systeme(), attendre(), fenetre_des_ventilateurs(), lancer_python(), pid_ecrit(), python(), test_application_ouverte_pendant_un_test() (+11 more)

### Community 6 - "Verdicts et critères"
Cohesion: 0.08
Nodes (44): juger(), empeche(), _motif(), ResultatCharge, _visees(), Marque, Verdict, charge() (+36 more)

### Community 7 - "Session"
Cohesion: 0.04
Nodes (11): Jugement, manque_un_passage(), passages_compares(), ArretSecurite, _max(), _moy(), ResultatEssai, Session (+3 more)

### Community 8 - "CarteReelle"
Cohesion: 0.05
Nodes (19): CarteMuette, CarteReelle, prevenir_avant_l_extinction(), _vraie_carte(), radeon(), test_pc_eteint_apres_une_pause_automatique(), test_signaux_de_fin_de_windows_branches(), test_la_fenetre_rouvre_vraiment_la_carte() (+11 more)

### Community 9 - "test_optimiser_ventilateurs.py"
Cohesion: 0.07
Nodes (32): ArretRecherche, PiloteChange, GardePuissance, arrete(), essais_pour(), outils(), suivre_les_charges(), test_arret_demande() (+24 more)

### Community 10 - "test_refroidissement.py"
Cohesion: 0.08
Nodes (21): Soufflerie, a_fond(), espionner(), executer(), Lien, test_amd_coupe_net_pendant_un_refroidissement(), test_carte_muette_pendant_le_refroidissement(), battement() (+13 more)

### Community 11 - "lire_journal"
Cohesion: 0.05
Nodes (37): lire_journal(), avancee_recherche(), recherche_en_pause(), app(), chercher(), erreur_a(), sur_session(), horloge() (+29 more)

### Community 12 - "Recherche sur vraie carte"
Cohesion: 0.09
Nodes (39): analyser(), simulation(), confirmer_materiel(), mode_materiel(), preparer(), test_recherche_complete_sur_la_radeon_imitee(), test_pause_pendant_la_preparation_de_blender(), test_windows_redemarre_pendant_une_recherche() (+31 more)

### Community 13 - "FenetreAccueil"
Cohesion: 0.04
Nodes (21): _chiffres(), FenetreAccueil, afficher(), fini(), seconde(), choisir(), resume_reglage(), texte_communaute() (+13 more)

### Community 14 - "PiloteAdlx"
Cohesion: 0.12
Nodes (4): PiloteAdlx, essayer(), _ReglageAutomatique, verifier_jeton()

### Community 15 - "test_notification_demarrage.py"
Cohesion: 0.11
Nodes (16): demarrage_dans(), noter_demarrage(), reglage_applique(), test_notification_une_fois_le_verrou_rendu(), test_demarrage_de_windows_pendant_une_recherche(), test_pilote_pas_encore_pret_a_l_ouverture_de_session(), app(), _applique() (+8 more)

### Community 16 - "Navigateurs"
Cohesion: 0.07
Nodes (30): avec_puce(), _lire_note(), nom_affiche(), _programmes(), _racine(), Registre, remettre(), trouver() (+22 more)

### Community 17 - "Interface matérielle et garde"
Cohesion: 0.12
Nodes (13): charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14(), _test15(), _test16_avant() (+5 more)

### Community 18 - ".__init__"
Cohesion: 0.14
Nodes (15): cmd_essai_reglages(), test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), charge_simulee(), resultats(), rtx50(), test_commande_sans_confirme_ne_touche_a_rien(), test_decalage_deja_en_place_rien_n_est_ecrit() (+7 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.06
Nodes (10): c_nvmlClockOffset_t, _Memoire, NvmlSimule, _Pci, _Utilisation, NvmlRedemarre, test_raisons_de_bridage_avec_l_ancien_nom(), NvmlMuette (+2 more)

### Community 20 - "accueil.py"
Cohesion: 0.04
Nodes (39): activer(), choix_garde(), cle_pluriel(), code_pour(), forme(), garder_choix(), langue_systeme(), langues_windows() (+31 more)

### Community 21 - "Mode"
Cohesion: 0.09
Nodes (25): Mode, ecritures_hors_bornes(), environnement(), test_carte_muette_a_l_ouverture_jamais_prise_pour_une_carte_verrouillee(), test_carte_muette_pendant_un_essai(), test_carte_vraiment_perdue_arrete_la_recherche(), test_plantages_du_pilote_sans_perdre_la_recherche(), test_releves_trop_rares_ou_long_silence_refuses() (+17 more)

### Community 22 - "adlx_simule.py"
Cohesion: 0.06
Nodes (11): ADLX_GPU_TYPE, _Base, GPU, GPUTuningServices, ManualGraphicsTuning2, ManualPowerTuning, ManualVRAMTuning2, MetriquesPrisesEnCharge (+3 more)

### Community 23 - "creer_scenario"
Cohesion: 0.06
Nodes (33): creer_scenario(), AdlxInterdit, test_carte_nvidia_d_abord_sans_ouvrir_adlx(), test_un_a_coup_isole_est_tolere(), banc(), creer(), carte(), garde_pour() (+25 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.06
Nodes (37): dossier_programme(), emplacement_permis(), inclure(), OutilsIndisponibles, _premier(), preparer(), programmes_windows(), trouver() (+29 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (45): Acces, autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste() (+37 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (7): diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), Capacite, test_reouverture_impossible_puis_possible()

### Community 27 - "test_cas_limites_resultats.py"
Cohesion: 0.06
Nodes (35): etapes_trouvees(), origine_de(), rapport(), meilleur_trouve(), fin(), test_bruit_annonce_selon_les_watts(), test_but_du_mode_a_la_limite(), test_heures_arrondies_a_5_minutes() (+27 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "SPEC.md"
Cohesion: 0.11
Nodes (31): Pièges non évidents du code, Arrêt involontaire transformé en pause, Bornes : intersection pilote, mode et nos maxima, Charge de jeu SuperTuxKart, Types de charge (lourde, légère, créneaux, score, jeu, VRAM), Conducteur et gardien en Rust, Décalages NVIDIA par les fonctions R555+, « Appliquer ce qui est déjà trouvé » (+23 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.05
Nodes (38): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+30 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.09
Nodes (36): Etat, test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement(), test_winget_ignore_s_il_telecharge_hors_editeur(), archive_zip(), FausseSignature (+28 more)

### Community 32 - "test_cas_limites_strategies.py"
Cohesion: 0.05
Nodes (50): arrondir_bas(), StrategieNvidia, tient(), tient(), amd(), besoin(), limite(), mesure() (+42 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.06
Nodes (21): Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation, sha256() (+13 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (26): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+18 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.07
Nodes (30): gestionnaire_reel(), ErreurTelechargement, HorsLigne, _exiger_https(), GitHubApi, _lire(), lire_api(), _ouvrir() (+22 more)

### Community 36 - "Interface technique"
Cohesion: 0.06
Nodes (17): erreur_imprevue(), FenetrePrincipale, _Fil, montrer(), _montrer_erreurs(), crochet(), Travailleur, noter() (+9 more)

### Community 37 - "carte.py"
Cohesion: 0.13
Nodes (14): _amd_valeurs(), c0(), creer_amd(), creer_nvidia(), grille_v(), _identite(), instable_amd(), instable_nvidia() (+6 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (36): arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais(), DEMARRAGE (+28 more)

### Community 39 - "Cartes de la fenêtre"
Cohesion: 0.07
Nodes (13): taille_initiale(), CarteDemo, test_textes_jamais_ecrases_dans_une_petite_fenetre(), ouvrir(), faire(), test_demonstration_sans_windows(), ouvrir(), faire() (+5 more)

### Community 40 - "materiel.py"
Cohesion: 0.04
Nodes (59): afficher(), _afficher(), _age(), _armer_reprise(), _banc(), _carte_prete(), _chemins(), _chemins_notes() (+51 more)

### Community 41 - "test_carte_fragile.py"
Cohesion: 0.09
Nodes (22): chercher(), test_jeu_verifie_puis_joue_pendant_le_test_long(), test_mode_3_finit_par_trouver(), test_mode_3_sans_perte_trouve_ou_dit_pourquoi(), test_raison_montree_pour_une_ancienne_recherche(), raison(), test_reculs_qui_doublent(), strategie() (+14 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.08
Nodes (33): signataire_conforme(), _Jeton, _nouveau_jeton(), origine_relue(), dossier_windows(), _carte_reglee(), charge(), mesure() (+25 more)

### Community 43 - "test_accueil.py"
Cohesion: 0.07
Nodes (35): carte_pour(), pilote_pour(), actif(), lire(), attendre(), chercher(), fenetre(), Schtasks (+27 more)

### Community 44 - "_label"
Cohesion: 0.09
Nodes (5): BarreBas, _bouton(), _carte_mode(), _label(), PetitI

### Community 45 - "Reglage"
Cohesion: 0.04
Nodes (24): Reglage, _aussi_pousse(), _avec_marges(), retenu(), watts_de(), noter_origine(), Strategie, test() (+16 more)

### Community 46 - "Tests des outils réels"
Cohesion: 0.06
Nodes (68): furmark_a_deux(), fabrique(), test_blender_sans_fichier_de_sortie(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_arrete_a_la_seconde(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_controle_de_memoire_qui_n_ecrit_rien(), fabrique() (+60 more)

### Community 47 - "appliquer_personnalise"
Cohesion: 0.12
Nodes (18): appliquer(), appliquer_personnalise(), carte_id(), clore_interruption(), etat(), _garde(), _origine(), plages_personnalisees() (+10 more)

### Community 48 - "Verrou unique"
Cohesion: 0.12
Nodes (17): _bloquer(), occupe(), Verrou, choix(), test_autre_carte_jamais_reglee(), test_choix_refuse_pendant_une_recherche_ou_carte_muette(), test_courbe_choisie_ailleurs_jamais_ecrasee(), test_courbe_choisie_effacee_puis_remise() (+9 more)

### Community 49 - "StrategieAmd"
Cohesion: 0.12
Nodes (7): StrategieAmd, test(), Menu « Options » du mode 1 (cœur, mémoire, undervolting), Case « Undervolting » du mode 1, test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit()

### Community 50 - "en_pleine_recherche"
Cohesion: 0.09
Nodes (13): compter_reprise(), lire_accord(), noter_accord(), noter_redemarrage(), redemarrage_note(), en_pleine_recherche(), reprise_automatique(), test_arret_de_windows_annule() (+5 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "Choix de la carte"
Cohesion: 0.15
Nodes (10): cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos(), muette(), ouvrir(), rouvrir() (+2 more)

### Community 54 - "securite/ventilateurs.py"
Cohesion: 0.04
Nodes (52): arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer(), motif_arret(), programme() (+44 more)

### Community 55 - "test_limite_puissance_fixe.py"
Cohesion: 0.19
Nodes (10): carte_bios(), gagne(), test_autres_modes_jamais_concernes(), test_bios_qui_laisse_monter_un_peu(), test_bios_qui_ne_laisse_pas_monter(), test_carte_deja_au_maximum(), test_limite_basse_qui_freine_meme_la_charge_legere(), test_reprise_apres_un_refus() (+2 more)

### Community 56 - "Tester mon PC"
Cohesion: 0.07
Nodes (9): lire_nvml(), tests_pc(), FauxNvml, test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak(), test_outils_absents_et_erreur_ne_bloquent_pas() (+1 more)

### Community 57 - "systeme"
Cohesion: 0.09
Nodes (22): LASTINPUTINFO, SYSTEM_POWER_STATUS, test_arret_anormal_plus_ancien_que_le_reglage_ignore(), test_evenements_relus_une_fois_si_powershell_ne_repond_pas(), Kernel32, Shell32, _struct(), systeme() (+14 more)

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 60 - "Groupe"
Cohesion: 0.10
Nodes (12): commande_reelle(), Groupe, LIMITES, test_consignes_donnees_a_windows(), _fonction(), test_programmes_ouverts_par_l_outil(), __init__(), ouvrir() (+4 more)

### Community 61 - "cli.py"
Cohesion: 0.05
Nodes (36): chemin_lisible(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_desinstallation(), cmd_diagnostic_amd(), cmd_diagnostic_reel(), cmd_essai_outils() (+28 more)

### Community 62 - "liste"
Cohesion: 0.07
Nodes (22): CaseReglage, etapes_courtes(), pourcent(), theme(), accoler(), active(), _de_droite_a_gauche(), Langue (+14 more)

### Community 63 - "simulation/__init__.py"
Cohesion: 0.11
Nodes (10): test_limites_de_puissance_non_entieres(), test_une_mesure_absente_ne_rend_pas_les_capteurs_muets(), avec_reglage(), test_sans_etirement_rien_ne_change(), test_undervolt_s_arrete_quand_la_carte_ralentit(), carte(), test_amd_redemande_ses_services_sans_fermer_adlx(), test_ancienne_connexion_perdue_meme_resultat() (+2 more)

### Community 64 - "creer_carte"
Cohesion: 0.14
Nodes (16): creer_carte(), test_recherche_refusee_sur_une_carte_trop_chaude(), chaude(), lancer(), test_activite_utilisateur_refait_le_test(), test_arret_d_urgence(), test_capteurs_muets(), test_fonction_absente_mode_impossible_explique() (+8 more)

### Community 65 - "Lecture du journal"
Cohesion: 0.11
Nodes (11): ContenuJournal, _entier(), _nombre(), _reference(), _reglage(), _serialiser(), _texte(), _utilisable() (+3 more)

### Community 67 - "optimiser_ventilateurs.py"
Cohesion: 0.09
Nodes (13): seuil_memoire(), Temperatures, suite(), _fin_de_charge(), _frequence(), _score(), _temperature(), TestsVentilateurs (+5 more)

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.06
Nodes (39): ErreurPilote, GardeVentilateurs, RefusReglage, arretes(), au_demarrage(), _bonne_carte(), choisir(), commande() (+31 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.11
Nodes (4): ADLX_RESULT, ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.10
Nodes (7): FenetreMiseAJour, _Fil, mettre_a_jour(), beta_a_proposer(), Version, _mise_a_jour(), test_nouvelle_version()

### Community 72 - "SystemServices"
Cohesion: 0.16
Nodes (4): _MonitoringMulti, _ServicesMulti, appel(), SystemServices

### Community 73 - "Contrôle des traductions"
Cohesion: 0.14
Nodes (15): lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture(), _fichiers() (+7 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "test_puces_integrees.py"
Cohesion: 0.16
Nodes (9): separer(), instance(), suivi(), test_compteurs_separes_par_puce(), test_disque_plein_la_case_dit_vrai(), test_jeu_ouvert_sur_la_puce(), test_jeu_passe_sur_la_puce_pendant_le_test_long(), test_jeu_sur_la_puce_ecarte_avec_la_bonne_raison() (+1 more)

### Community 76 - "lire_ticket()"
Cohesion: 0.08
Nodes (27): adresse_partage(), _champs(), depart(), lire(), lire_page(), lire_ticket(), nom_carte(), _nombre() (+19 more)

### Community 77 - "SystemeWindows"
Cohesion: 0.11
Nodes (9): LecteurPdh, nom_processus_windows(), diagnostic_systeme(), SystemeWindows, fabrique(), reconnaitre(), test_compteurs_de_windows(), test_etat_du_poste() (+1 more)

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 79 - ".charger"
Cohesion: 0.25
Nodes (3): Pannes, charger_pilote(), test_kill_9_pendant_la_recherche()

### Community 80 - "test_cas_limites_surveillant.py"
Cohesion: 0.12
Nodes (10): lien(), Processus, test_battement(), test_demarrage_du_surveillant(), test_fin_de_la_recherche(), test_processus_vivant(), test_signal_efface_ou_illisible(), test_surveillant_impossible_a_lancer() (+2 more)

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.09
Nodes (29): app(), attendre(), fenetre(), installe(), lu(), ouvrir(), proposee(), test_a_jour_ou_hors_ligne() (+21 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.16
Nodes (17): images_par_seconde_stk(), test_chaque_lancement_a_ses_fichiers(), fabrique_jeu(), fabrique(), ecrire(), jeu(), rapport(), test_ancien_rapport_jamais_relu() (+9 more)

### Community 84 - "conseiller.py"
Cohesion: 0.18
Nodes (4): analyser_valeur(), ouvreur_local(), _SansRedirection, test_analyse_valide()

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.13
Nodes (3): test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours(), test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 86 - "test_recherche_arretee.py"
Cohesion: 0.07
Nodes (20): recherche_a_montrer(), recherche_sans_validation(), RechercheEnPause, texte_fin(), attendre(), ralentir(), test_fermeture_pendant_une_etape_longue(), arret() (+12 more)

### Community 87 - "test_onglet_ventilateurs.py"
Cohesion: 0.13
Nodes (11): test_onglet_ventilateurs_de_bout_en_bout(), attendre(), CarteLente, faire_les_tests(), test_arreter_les_tests(), test_autre_logiciel_ouvert(), test_autre_reglage_applique_depuis_les_tests(), test_courbe_a_la_souris_et_au_clavier() (+3 more)

### Community 88 - "mesure"
Cohesion: 0.08
Nodes (16): mesure(), test_arreter_agit_dans_la_seconde(), capteurs(), test_carte_repond(), test_ce_que_note_la_reference(), capteurs(), test_chiffres_de_la_validation_longue(), test_mesures_d_un_essai() (+8 more)

### Community 89 - "EditeurCourbe"
Cohesion: 0.09
Nodes (3): EditeurCourbe, PageVentilateurs, pourcent()

### Community 90 - "restaurer()"
Cohesion: 0.19
Nodes (14): ecrire_materiel(), lire_temperature(), restaurer(), pousser(), test_surveillant_apres_un_plantage_du_pilote(), test_surveillant_remet_l_origine_meme_carte_deplacee(), test_connexion_vraiment_rouverte_apres_un_redemarrage_du_pilote(), preparer() (+6 more)

### Community 91 - "CarteEssai"
Cohesion: 0.09
Nodes (11): gardien(), GardienPerdu, LienGardien, attendre(), CarteEssai, battement(), absent(), veilleur() (+3 more)

### Community 92 - "test_compteurs_gpu.py"
Cohesion: 0.09
Nodes (20): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, Releve, SuiviGpu, _Valeur, suivi_avec() (+12 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.16
Nodes (14): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+6 more)

### Community 94 - "charger"
Cohesion: 0.14
Nodes (10): charger(), main(), verifier(), test_manifeste_verifie_au_chargement(), test_installation_par_defaut_sans_etape_a_la_main(), test_manifeste_du_depot_valide(), test_memtest_vulkan_sans_etape_a_la_main(), test_motif_du_vrai_manifeste_trouve_le_fichier_windows() (+2 more)

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 96 - "banc_reel"
Cohesion: 0.12
Nodes (9): arguments_presentmon(), banc_reel(), CheminsOutils, _introuvable(), test_banc_reel_avec_le_jeu(), Lanceur, test_banc_reel_liste_les_absents(), test_furmark_absent() (+1 more)

### Community 97 - "lignes"
Cohesion: 0.09
Nodes (15): lignes(), test_arret_entre_deux_essais_rien_n_est_ecrit(), test_carte_a_ses_reglages_d_usine(), test_carte_deja_reglee_avant_la_recherche(), test_ce_qui_empeche_de_commencer(), test_erreurs_du_test_de_memoire_notees(), test_fenetre_de_test_fermee(), test_pause_entre_deux_essais_rien_n_est_ecrit() (+7 more)

### Community 98 - "PanneauEcrans"
Cohesion: 0.17
Nodes (3): _isole(), noms_ecrans(), PanneauEcrans

### Community 99 - "_lu"
Cohesion: 0.14
Nodes (4): _lu(), _mesure(), PointsVentilateurs, test_ecriture_directe_refusee()

### Community 100 - "test_essai_outils.py"
Cohesion: 0.09
Nodes (14): test_repos_sans_depasser_ni_reculer(), exe(), lancer(), rtx50(), test_commande_sans_confirme_ne_lance_rien(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2(), test_partie5_complete_sans_rien_ecrire() (+6 more)

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.14
Nodes (3): Fenetres, test_fenetres_de_windows(), texte()

### Community 102 - "environnement.py"
Cohesion: 0.18
Nodes (4): assainir(), test_environnement_une_valeur_illisible_n_empeche_pas_les_autres(), test_environnement_quand_windows_ne_repond_pas(), test_variables_d_environnement_hostiles()

### Community 103 - "test_scripts_pc.py"
Cohesion: 0.13
Nodes (7): test_bat_sans_conversion_de_fins_de_ligne(), test_lanceur_appelle_un_script_existant(), test_lanceur_ascii_et_crlf(), test_lanceur_etiquettes_definies(), test_parties_2_3_ne_reglent_rien(), test_parties_2_3_options_toutes_dans_tests_pc(), test_ps1_en_ascii()

### Community 104 - "re"
Cohesion: 0.23
Nodes (14): test_options_de_furmark_dans_la_vraie_aide(), lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique(), test_blender_resultat_json(), test_furmark_fichier_de_score_s_allonge_a_chaque_passage(), test_furmark_journal_dans_notre_dossier_en_charge() (+6 more)

### Community 106 - "mise_a_jour.py"
Cohesion: 0.06
Nodes (28): ecrire_json(), lire_json(), _refuser(), Installateur, installateur(), betas_voulues(), _controle(), _date() (+20 more)

### Community 107 - "Options"
Cohesion: 0.04
Nodes (42): Options, Duree, test_etapes_annoncees_et_duree_totale(), test_portable_debranche_pendant_la_recherche(), test_rien_de_valide_est_explique(), test_veille_bloquee_pendant_la_recherche_seulement(), test_reference_frequences_hautes_et_haut_de_courbe(), test_rapport_sans_balise_venue_des_donnees() (+34 more)

### Community 108 - "ResultatMode"
Cohesion: 0.16
Nodes (7): ResultatMode, test_gains_en_mots_simples(), poser_resultat(), resultat(), test_disque_plein_au_moment_de_noter_le_reglage(), test_origine_d_un_resultat_seulement_si_c_est_la_meme_carte(), test_revenir_a_l_origine_decoche_sauf_avant_une_recherche()

### Community 109 - "test_depot.py"
Cohesion: 0.12
Nodes (8): hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste(), test_installateur_et_programmes_compiles(), test_le_verificateur_lit_aussi_le_programme_en_rust(), test_programme_des_ventilateurs_livre()

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 112 - "essai"
Cohesion: 0.11
Nodes (11): essai(), preparer_blender(), analyser_presentmon(), ImagesParSeconde, score_blender(), type_appareil(), version_la_plus_recente(), test_images_les_plus_lentes() (+3 more)

### Community 113 - "test_ecran_des_tests.py"
Cohesion: 0.24
Nodes (8): ouvrir(), test_debranche_au_moment_du_clic(), test_disque_plein(), test_menu_des_ecrans(), test_menu_sur_l_ecran_de_recherche(), test_noms_des_ecrans(), test_pas_de_menu_sans_ecran_lu(), test_repere_se_referme_tout_seul()

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "moteur.py"
Cohesion: 0.06
Nodes (16): variation_normale(), phrases(), PiloteGPU, Capacites, Echantillon, hacher_identifiant(), InfoGPU, Ventilateurs (+8 more)

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - "AdlxSimule"
Cohesion: 0.13
Nodes (12): AdlxSimule, fermee(), puce_ryzen(), SansPiloteNvidia, surveille(), brancher(), test_aucune_carte_ou_plusieurs(), test_carte_absente_ne_garde_pas_adlx_ouvert() (+4 more)

### Community 120 - "surveillant.py"
Cohesion: 0.08
Nodes (18): ecrire_atomique(), _importer_adlx(), _importer_nvml(), main(), ouvrir_pilote(), processus_vivant(), _vivant_windows(), noter() (+10 more)

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.25
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 124 - "LienSurveillant"
Cohesion: 0.26
Nodes (3): LienSurveillant, test_processus_du_surveillant_pour_de_vrai(), test_fin_normale_seulement_si_origine_remise()

### Community 125 - "test_cas_limites_nvidia.py"
Cohesion: 0.08
Nodes (24): NVMLError, garde_de(), refuse(), appel(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres() (+16 more)

### Community 126 - "._passage"
Cohesion: 0.15
Nodes (5): _autre_carte(), JournalFurmark, meme_carte(), _nombre(), test_meme_carte()

### Community 127 - "ChoixImpossible"
Cohesion: 0.26
Nodes (6): texte_carte_inaccessible(), choisir_carte(), ChoixImpossible, test_textes_carte_inaccessible(), test_erreur_imprevue_notee_et_montree(), test_choix_de_carte()

### Community 128 - "resultats.py"
Cohesion: 0.09
Nodes (20): au_demarrage(), _chemin(), duree_estimee(), duree_revalidation(), _ecrire(), enregistrer(), garder_maj_pilote(), _heures() (+12 more)

### Community 129 - "Horloge"
Cohesion: 0.14
Nodes (7): Horloge, HorlogeReelle, HorlogeVirtuelle, test_lecture_refaite_dix_fois(), test_origine_remise_apres_plusieurs_tentatives(), test_patienter_garde_le_signal_de_vie(), battement()

### Community 130 - "Placeur"
Cohesion: 0.23
Nodes (5): Placeur, _suivre(), lancer(), test_l_utilisateur_peut_la_remettre_ailleurs(), test_seulement_les_nouvelles_fenetres_de_l_outil()

### Community 131 - "ecrire_signal"
Cohesion: 0.18
Nodes (10): alerte(), test_dix_secondes_de_silence(), scenario(), test_fige_une_seule_remise_puis_de_nouveau_surveille(), scenario(), test_limite_de_temperature(), scenario(), test_pret_des_le_premier_tour() (+2 more)

### Community 132 - "Navigateurs"
Cohesion: 0.18
Nodes (4): Navigateurs, compter(), garder(), test_case_de_l_onglet_options()

### Community 133 - "fenetres"
Cohesion: 0.09
Nodes (15): application(), _CarteVide, charger_polices_windows(), coupes(), fenetres(), main(), mesurer_ventilateurs(), ouvrir_boite() (+7 more)

### Community 134 - "test_pannes.py"
Cohesion: 0.09
Nodes (14): ResultatRecherche, anonymiser(), nettoyer(), construire(), _r(), _utilisateur(), Disque, disque() (+6 more)

### Community 135 - "decompresser"
Cohesion: 0.14
Nodes (6): decompresser(), ExecuteurOutils, test_outil_reinstalle_sans_melange_avec_l_ancien(), test_programmes_decompresses_en_dernier(), test_archive_avec_des_dossiers(), test_installateur_qui_ne_rend_pas_la_main()

### Community 136 - "Principal"
Cohesion: 0.23
Nodes (4): Principal, test_heure_du_pc_changee_pendant_une_recherche(), test_reveil_du_pc_apres_une_veille(), test_signal_de_vie_illisible()

### Community 137 - "Plage"
Cohesion: 0.05
Nodes (37): valeurs_choisies(), Plage, EtapeTrouvee, Bornes, bornes_application(), bornes_personnalisees(), calculer_bornes(), _figes_par_le_mode() (+29 more)

### Community 138 - "surveiller"
Cohesion: 0.29
Nodes (4): _alerter(), _ecrire_atomique(), Silence, surveiller()

### Community 139 - "Reference"
Cohesion: 0.19
Nodes (5): Reference, Essais, carte(), test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 140 - "parametrize"
Cohesion: 0.18
Nodes (6): test_fichier_impossible(), test_fichier_tenu_par_l_antivirus(), test_manifeste_refuse(), test_plage_de_puissance_impossible(), test_puissance_absente_ou_carte_qui_ne_repond_pas(), test_reglages_revenus_a_l_origine()

### Community 141 - "CapteursMuets"
Cohesion: 0.11
Nodes (18): CapteursMuets, CapteursPerdus, lire(), capteurs(), test_type_de_l_erreur(), test_capteurs_muets_cinq_secondes(), capteurs(), test_carte_qui_ne_revient_pas() (+10 more)

### Community 142 - "test_extinction.py"
Cohesion: 0.08
Nodes (20): RedemarrageSimule, demandee(), eteindre(), ouvrir(), test_recherche_commencee_avec_une_ancienne_version(), verdicts(), test_revalidation_coupee_reprise_comme_revalidation(), executer() (+12 more)

### Community 143 - "Strategie"
Cohesion: 0.14
Nodes (5): AvecMemoire, fin_avec_memoire(), essai(), Strategie, test_memoire_innocente_rendue()

### Community 145 - "Verrouille"
Cohesion: 0.17
Nodes (5): app(), ouvrir(), faire(), piege(), Verrouille

### Community 146 - ".__init__()"
Cohesion: 0.17
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 148 - "fin_de_recherche"
Cohesion: 0.29
Nodes (7): fin_de_recherche(), essai(), test_correction_mesuree_avant_la_validation(), test_mesure_puis_validation_du_reglage_avec_ses_marges(), test_plus_rien_a_essayer(), test_trois_petits_reculs_puis_des_reculs_qui_doublent(), test_trop_chaud_baisse_trois_fois_la_puissance_puis_recule()

### Community 149 - "date"
Cohesion: 0.25
Nodes (5): date(), nombre(), _nombre(), signe_precis(), test_nombres_et_dates()

### Community 150 - "test_acces_distance.py"
Cohesion: 0.10
Nodes (8): EtatPoste, motif_evenement(), Systeme, diagnostic(), test_parsec_ouvert_avertit_sans_bloquer(), test_sans_acces_a_distance_pas_d_avertissement(), test_vraie_session_de_bureau_a_distance_toujours_refusee(), test_avertissements_sans_bloquer()

### Community 152 - "test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage"
Cohesion: 0.32
Nodes (4): JeuAilleurs, OutilEnPanne, test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge()

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 155 - "etapes_courtes"
Cohesion: 0.13
Nodes (5): choix_propose(), ouvrir(), saisir_dans_la_fenetre(), test_fenetre_overclocking_bornee(), test_fenetre_undervolting_nvidia()

### Community 158 - "subprocess"
Cohesion: 0.05
Nodes (27): _codage_console(), executer_systeme(), lecture_seule(), lancer_detache(), powershell(), commande_gpu_tuner(), commande_relance(), creer_tache() (+19 more)

### Community 162 - "test_commandes_rares.py"
Cohesion: 0.10
Nodes (13): clavier(), en_pause(), piege(), test_desinstallation_dit_ce_qui_s_est_passe(), test_desinstallation_la_vraie_carte_compte(), test_deux_cartes_refusees_partout(), test_partir_des_reglages_d_usine(), test_phrase_impossible_a_taper() (+5 more)

### Community 164 - "garde_materiel.py"
Cohesion: 0.50
Nodes (3): decision(), main(), Jamais de vrai matériel depuis Claude

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 167 - "parametrize"
Cohesion: 0.10
Nodes (8): test_bonne_carte_surveillee(), test_logiciel_disparu_on_insiste(), test_processus_vivant_sous_windows(), test_remise_retentee_cinq_fois(), test_texte_de_l_alerte(), test_trois_secondes_de_suite_trop_chaud(), scenario(), test_un_seul_tour_tres_long_ne_suffit_pas()

### Community 168 - "diagnostic_amd"
Cohesion: 0.33
Nodes (4): _carte(), diagnostic_amd(), _lire(), ouvrir_adlx()

### Community 169 - "position"
Cohesion: 0.29
Nodes (3): position(), RECT, test_position()

### Community 170 - "test_surveillant_demarrage.py"
Cohesion: 0.11
Nodes (21): meme_carte(), decider(), DecisionDemarrage, executer_tache(), sans_pilote(), origine_sure(), ecrire_signal(), test_decision_sans_profil_valide() (+13 more)

### Community 175 - "test_fonctions_de_windows"
Cohesion: 0.29
Nodes (4): portable(), batterie(), test_fonctions_de_windows(), __init__()

### Community 177 - "test_undervolting_mode1.py"
Cohesion: 0.12
Nodes (23): app(), choix(), test_autres_cases_autre_recherche(), test_bornes_sans_le_coeur(), test_duree_mesuree_seulement_sur_une_recherche_entiere(), test_la_case_coeur_ne_touche_que_le_mode_1(), test_menu_se_deplie_sur_place(), test_reprise_garde_les_cases_de_la_recherche_commencee() (+15 more)

### Community 191 - "Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C)"
Cohesion: 0.32
Nodes (7): Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C), Préréglages de ventilation testés à 80 % de puissance, Courbe confiée au pilote AMD, Annexe : carte AMD (jamais essayée), Partie 1 : lecture seule, Partie 5 : outils lancés par le logiciel, Partie 7 : ventilateurs

### Community 192 - "28 langues"
Cohesion: 0.29
Nodes (6): Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, 28 langues

### Community 193 - "Outils de test retenus"
Cohesion: 0.33
Nodes (5): Licences des quatre outils de test, Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus, Installation automatique des outils, Versions et empreintes figées des outils

### Community 195 - "ErreurAdlx"
Cohesion: 0.33
Nodes (4): ErreurAdlx, lue(), _plage(), test_plage_illisible_jamais_utilisee()

### Community 196 - "rechercher_en_simulation"
Cohesion: 0.06
Nodes (30): rechercher_en_simulation(), comme_la_rtx5070(), etat_carte(), MortDuProcessus, test_autre_carte_du_meme_modele_pas_de_reapplication(), test_ctrl_c_pendant_un_essai_remet_l_origine(), test_desinstallation_remet_l_origine_et_desactive_le_profil(), test_echec_de_restauration_signale() (+22 more)

### Community 197 - "scores"
Cohesion: 0.33
Nodes (4): scores(), test_carte_qui_finit_de_chauffer_pendant_un_essai(), test_reference_carte_qui_finit_de_chauffer(), test_scores_disperses_deux_passages_de_plus()

### Community 198 - "serveur"
Cohesion: 0.33
Nodes (3): boites(), serveur(), installer()

### Community 199 - "pilote_avec"
Cohesion: 0.33
Nodes (4): pilote_avec(), test_tension_absente_au_demarrage_expliquee(), test_tension_lue_par_nvapi(), test_tension_qui_echoue_ne_rend_pas_les_capteurs_muets()

### Community 200 - "charger_polices"
Cohesion: 0.40
Nodes (3): charger_polices(), _polices_embarquees(), test_polices_embarquees()

### Community 201 - "Un seul point d'écriture des réglages"
Cohesion: 0.12
Nodes (12): Écritures seulement par la garde, Publication automatique des démos, Temps virtuel en simulation, Texte de la page d'une démo, Texte de la page d'une vraie version, Un seul point d'écriture des réglages, Conseiller IA local facultatif, Navigateur utilisable pendant une recherche (+4 more)

### Community 202 - "Mode 1 : overclocking"
Cohesion: 0.15
Nodes (14): PuissanceLimitee, Projet « vibe codé », testé sur RTX 5070 seulement, AMD jamais testé, Les trois modes de recherche, Vibe-coded, tested only on an RTX 5070, AMD never tested, Three search modes, Résultats de la communauté par tickets GitHub, Undervolting par décalage + plafond de fréquence, Recherche à gros pas puis dichotomie (+6 more)

### Community 203 - "test_chasse_interface.py"
Cohesion: 0.10
Nodes (18): app(), attendre(), fenetre(), interrompre(), observateur(), ProcessusTue, test_bouton_pendant_le_telechargement_des_outils(), test_boutons_pendant_une_recherche_dans_une_autre_fenetre() (+10 more)

### Community 205 - "signaler_ouvert"
Cohesion: 0.40
Nodes (3): signaler_ouvert(), test_logiciel_ouvert_connu_de_l_installateur(), __init__()

### Community 206 - "test_recherche_avec_ia_absurde"
Cohesion: 0.12
Nodes (10): ConseillerIA, ConseillerOllama, ConseillerScripte, test_ia_ignore_le_mandataire(), test_analyse_stricte(), test_ia_en_ligne_refusee(), test_ia_muette_le_moteur_continue(), test_ia_utile_utilisee_dans_les_bornes() (+2 more)

### Community 207 - "test_ecran_change_pendant_un_test"
Cohesion: 0.22
Nodes (4): attendre(), Processus, test_ecran_change_pendant_un_test(), test_lanceur_deplace_puis_s_arrete_avec_l_outil()

### Community 212 - "SurveillantAbsent"
Cohesion: 0.25
Nodes (5): SurveillantAbsent, test_surveillant_absent_rien_n_est_programme(), demarrer(), test_pas_de_surveillant_pas_de_recherche(), absent()

### Community 219 - "windows.py"
Cohesion: 0.09
Nodes (12): alimentation(), analyser_applications(), analyser_evenements(), correspondants(), prevenu_en_premier(), priorite_normale(), processus_ouverts(), script_applications() (+4 more)

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2067 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **42 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Reglage` connect `Reglage` to `materiel.py`, `test_cas_limites_moteur.py`, `Journal`, `Verdicts et critères`, `Session`, `lire_journal`, `FenetreAccueil`, `PiloteAdlx`, `test_notification_demarrage.py`, `Interface matérielle et garde`, `Mode`, `creer_scenario`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `test_cas_limites_strategies.py`, `materiel.py`, `Tests limites généraux`, `Tests des outils réels`, `appliquer_personnalise`, `StrategieAmd`, `cli.py`, `liste`, `simulation/__init__.py`, `test_recherche_arretee.py`, `Options`, `ResultatMode`, `moteur.py`, `test_cas_limites_nvidia.py`, `resultats.py`, `test_pannes.py`, `Plage`, `Reference`, `test_surveillant_demarrage.py`, `test_undervolting_mode1.py`, `test_chasse_interface.py`, `.chercher_memoire`?**
  _High betweenness centrality (0.079) - this node is a cross-community bridge._
- **Are the 257 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 257 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `materiel.py` be split into smaller, more focused modules?**
  _Cohesion score 0.04503792667509482 - nodes in this community are weakly interconnected._
- **Why does `Mode` connect `Mode` to `materiel.py`, `test_cas_limites_moteur.py`, `Journal`, `Verdicts et critères`, `Session`, `CarteReelle`, `test_optimiser_ventilateurs.py`, `test_refroidissement.py`, `lire_journal`, `Recherche sur vraie carte`, `FenetreAccueil`, `Navigateurs`, `Interface matérielle et garde`, `accueil.py`, `creer_scenario`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `test_cas_limites_strategies.py`, `Interface technique`, `Cartes de la fenêtre`, `materiel.py`, `test_carte_fragile.py`, `Tests limites généraux`, `test_accueil.py`, `_label`, `Reglage`, `Tests des outils réels`, `appliquer_personnalise`, `Verrou unique`, `StrategieAmd`, `en_pleine_recherche`, `test_limite_puissance_fixe.py`, `cli.py`, `liste`, `simulation/__init__.py`, `creer_carte`, `Garde des ventilateurs`, `lire_ticket()`, `test_mise_a_jour.py`, `test_recherche_arretee.py`, `Options`, `ResultatMode`, `test_ecran_des_tests.py`, `moteur.py`, `surveillant.py`, `resultats.py`, `fenetres`, `test_pannes.py`, `Plage`, `Reference`, `test_extinction.py`, `test_acces_distance.py`, `subprocess`, `test_commandes_rares.py`, `test_surveillant_demarrage.py`, `test_undervolting_mode1.py`, `rechercher_en_simulation`, `test_chasse_interface.py`, `test_recherche_avec_ia_absurde`?**
  _High betweenness centrality (0.061) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_cas_limites_moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07317073170731707 - nodes in this community are weakly interconnected._