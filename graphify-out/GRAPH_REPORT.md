# Graph Report - Gpu-auto-tweak  (2027-01-02)

## Corpus Check
- 271 files · ~601,956 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 38 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6544 nodes · 20879 edges · 210 communities (161 shown, 49 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2708 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `a57c121e`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- securite/ventilateurs.py
- test_cas_limites_moteur.py
- TypeCharge
- PointsVentilateurs
- Options
- interface/__init__.py
- Marque
- Session
- test_refroidissement.py
- test_optimiser_ventilateurs.py
- test_systeme_windows.py
- test_avancee_gardee.py
- preparer
- materiel.py
- StrategieNvidia
- pawnio.py
- test_navigateurs.py
- PiloteGPU
- test_ventilateurs.py
- Imitation de NVML
- test_langues.py
- Strategie
- GPU
- creer_scenario
- Installation automatique des outils
- Conducteur des ventilateurs (Rust)
- Pilote NVIDIA (NVML)
- test_cas_limites_resultats.py
- Ventilateurs : accès Windows (Rust)
- SPEC.md
- Ventilateurs : fichiers et lancement (Rust)
- Tests d'installation
- test_pause_immediate.py
- Gestionnaire d'outils
- Carte et garde des ventilateurs (Rust)
- Téléchargements HTTPS
- Interface technique
- rechercher_en_simulation
- Gardien des ventilateurs (Rust)
- .__init__
- tr
- test_compteurs_gpu.py
- Tests limites généraux
- systeme/ecrans.py
- _label
- SystemeWindows
- test_cas_limites_outils.py
- CapteursMuets
- .__init__
- PageVentilateurs
- Windows
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- contextlib
- Reglage
- carte.py
- _label
- test_limite_puissance_fixe.py
- Publication GitHub
- CarteSimulee
- Groupe
- parametrize
- AdlxSimule
- adlx_simule.py
- test_chasse_interface.py
- Lecture du journal
- ResultatEssai
- TestsVentilateurs
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- .__init__
- Contrôle des traductions
- Contrôles GitHub
- Reference
- ManualGraphicsTuning2
- points_pour
- steps
- test_depot.py
- amd_adlx.py
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- _lu
- creer_carte
- test_liaison_adlx.py
- ArretSecurite
- test_pawnio.py
- StrategieAmd
- EditeurCourbe
- restaurer
- conseiller.py
- test_outils_reels.py
- puces_integrees.py
- OutilInutilisable
- nvml.rs
- Horloge
- PanneauBetas
- PanneauEcrans
- blender
- ._maj_case_demarrage
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- noter
- mise_a_jour.py
- test_charges_par_mode.py
- LienGardien
- .meme_chaleur
- attributes
- test_amd_reel.py
- test_essai_outils.py
- ArretRecherche
- attributes (carte_validee.yml)
- test_cas_limites_strategies.py
- ecrire_signal
- traduction.yml
- lien
- pytest
- test_processus_vivant_sous_windows
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- test_pannes.py
- test_cas_limites_nvidia.py
- preparer_blender
- test_chasse_nvidia.py
- resultats.py
- Reveil
- 28 langues
- test_ecran_des_tests.py
- SystemServices
- Horloge
- io
- test_mode2_loin_de_la_limite.py
- ChoixImpossible
- etapes_courtes
- pause_au_test
- _lu
- Fenetre
- Kernel32Simule
- test_extinction.py
- test_surveillant_demarrage.py
- test_chemins_rares.py
- Motif
- FausseDxcore
- Script
- LecteurTensionNvapi
- vram_fabricant
- _Fil
- fenetres
- essai_installateur.ps1
- test_essai_reglages.py
- lire_journal
- _vraie_carte
- test_vrai_windows.py
- conseil_restauration
- options.py
- FauxKernel32
- main
- Acces<C, F>
- afficher
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- FenetreAccueil
- Systeme
- conftest.py
- Outils de test retenus
- fin_de_recherche
- Bibliotheque
- test_chasse_disque_plein.py
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- Metriques
- CLAUDE.md
- Temps
- ResultatMode
- test_onglet_ventilateurs.py
- Bureau
- LienSurveillant
- test_puces_integrees.py
- test_recherche_arretee.py
- FauxInstallateur
- json
- meilleur_trouve
- windows.py
- m
- moteur.py
- etat_carte
- test_annuler_seulement_pendant_le_telechargement
- ListeLangues
- Plage
- telecharger
- test_tests_pc.py

## God Nodes (most connected - your core abstractions)
1. `Mode` - 360 edges
2. `tr()` - 236 edges
3. `creer_carte()` - 230 edges
4. `Reglage` - 221 edges
5. `Options` - 192 edges
6. `rechercher_en_simulation()` - 180 edges
7. `pilote_pour()` - 164 edges
8. `Duree` - 160 edges
9. `FenetreAccueil` - 156 edges
10. `Session` - 137 edges

## Surprising Connections (you probably didn't know these)
- `Verrou` --implements--> `Une seule recherche ou écriture à la fois`  [INFERRED]
  gpu_tuner/systeme/verrou.py → SPEC.md
- `PiloteAdlx` --implements--> `Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner`  [INFERRED]
  gpu_tuner/materiel/amd_adlx.py → SPEC.md
- `Journal` --implements--> `Journal écrit avant application`  [INFERRED]
  gpu_tuner/journal.py → SPEC.md
- `Garde` --implements--> `Un seul point d'écriture des réglages`  [INFERRED]
  gpu_tuner/securite/garde.py → SPEC.md
- `TypeCharge` --implements--> `Types de charge (lourde, légère, créneaux, score, jeu, VRAM)`  [INFERRED]
  gpu_tuner/modeles.py → SPEC.md

## Import Cycles
- 1-file cycle: `ventilateurs/src/sha256.rs -> ventilateurs/src/sha256.rs`
- 2-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs.py -> gpu_tuner/securite/surveillant.py`
- 2-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs_amd.py -> gpu_tuner/securite/surveillant.py`
- 2-file cycle: `ventilateurs/src/systeme/mod.rs -> ventilateurs/src/systeme/unix.rs -> ventilateurs/src/systeme/mod.rs`
- 2-file cycle: `ventilateurs/src/systeme/mod.rs -> ventilateurs/src/systeme/windows.rs -> ventilateurs/src/systeme/mod.rs`
- 2-file cycle: `ventilateurs/src/carte.rs -> ventilateurs/src/garde.rs -> ventilateurs/src/carte.rs`
- 2-file cycle: `ventilateurs/src/garde.rs -> ventilateurs/src/simulee.rs -> ventilateurs/src/garde.rs`
- 3-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs_amd.py -> gpu_tuner/securite/ventilateurs.py -> gpu_tuner/securite/surveillant.py`
- 3-file cycle: `ventilateurs/src/carte.rs -> ventilateurs/src/garde.rs -> ventilateurs/src/simulee.rs -> ventilateurs/src/carte.rs`

## Hyperedges (group relationships)
- **Filets de sécurité** — spec_garde_unique, spec_bornes, spec_relecture, spec_surveillant, spec_journal_avant, spec_origine_remise, spec_verrou [EXTRACTED 1.00]
- **Fin d'une recherche** — spec_marges, spec_validation_longue, spec_reculs, spec_memoire_rendue [EXTRACTED 1.00]
- **Ventilateurs** — spec_courbe_ventilateurs, spec_conducteur_gardien, spec_prereglages_80, spec_ventilateurs_amd [EXTRACTED 1.00]

## Communities (210 total, 49 thin omitted)

### Community 0 - "securite/ventilateurs.py"
Cohesion: 0.06
Nodes (24): ecrire_atomique(), ecrire_json(), lire_json(), _refuser(), _age(), _demarrage_seul(), commande_reelle(), fermer_pilote() (+16 more)

### Community 1 - "test_cas_limites_moteur.py"
Cohesion: 0.04
Nodes (63): Fin, piege(), executer_piege(), lignes(), mesure(), scores(), test_arret_entre_deux_essais_rien_n_est_ecrit(), test_arreter_agit_dans_la_seconde() (+55 more)

### Community 2 - "TypeCharge"
Cohesion: 0.04
Nodes (42): TypeCharge, Banc, Contexte, DescriptionOutil, OutilDeTest, Tic, decrire(), essai() (+34 more)

### Community 3 - "PointsVentilateurs"
Cohesion: 0.09
Nodes (8): _Connexion, _nom(), _ok(), PointsVentilateurs, verifier_jeton(), test_adlx_succes_explicite_seulement(), test_echec_de_restauration_signale(), echec()

### Community 4 - "Options"
Cohesion: 0.05
Nodes (42): Options, pilote_pour(), banc_simule(), EtatPoste, SystemeSimule, diagnostic(), test_parsec_ouvert_avertit_sans_bloquer(), test_sans_acces_a_distance_pas_d_avertissement() (+34 more)

### Community 5 - "interface/__init__.py"
Cohesion: 0.27
Nodes (4): ouvrir(), test_recherche_commencee_avec_une_ancienne_version(), verdicts(), Schtasks

### Community 6 - "Marque"
Cohesion: 0.06
Nodes (46): juger(), manque_un_passage(), _motif(), passages_compares(), ResultatCharge, variation_normale(), _visees(), Echantillon (+38 more)

### Community 7 - "Session"
Cohesion: 0.06
Nodes (7): Jugement, _max(), _moy(), PauseDemandee, Session, strategie_pour(), jouer()

### Community 8 - "test_refroidissement.py"
Cohesion: 0.06
Nodes (27): construire(), test_rapport_sans_balise_venue_des_donnees(), test_remarque_a_la_fin_d_une_recherche(), a_fond(), espionner(), executer(), reprendre(), test_amd_coupe_net_pendant_un_refroidissement() (+19 more)

### Community 9 - "test_optimiser_ventilateurs.py"
Cohesion: 0.07
Nodes (32): GardePuissance, arrete(), essais_pour(), outils(), suivre_les_charges(), test_arret_demande(), test_arret_puissance_remise(), test_aucune_perte_ni_de_score_ni_de_frequence() (+24 more)

### Community 10 - "test_systeme_windows.py"
Cohesion: 0.09
Nodes (23): correspondants(), LASTINPUTINFO, processus_ouverts(), test_arret_anormal_plus_ancien_que_le_reglage_ignore(), Kernel32, Shell32, _struct(), systeme() (+15 more)

### Community 11 - "test_avancee_gardee.py"
Cohesion: 0.06
Nodes (21): app(), attendre(), en_pleine_recherche(), erreur_a(), sur_session(), horloge(), Principal, python() (+13 more)

### Community 12 - "preparer"
Cohesion: 0.10
Nodes (36): analyser(), simulation(), confirmer_materiel(), mode_materiel(), test_recherche_complete_sur_la_radeon_imitee(), reprise_automatique(), test_pause_pendant_la_preparation_de_blender(), test_windows_redemarre_pendant_une_recherche() (+28 more)

### Community 13 - "materiel.py"
Cohesion: 0.03
Nodes (67): chemin_lisible(), afficher(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_diagnostic(), cmd_diagnostic_amd(), cmd_diagnostic_reel() (+59 more)

### Community 14 - "StrategieNvidia"
Cohesion: 0.09
Nodes (17): arrondir_bas(), StrategieNvidia, tient(), tient(), tient(), mesure(), test_arrondi_vers_le_bas(), test_mode_1_garde_tel_quel() (+9 more)

### Community 15 - "pawnio.py"
Cohesion: 0.12
Nodes (5): executer(), installe(), Pawnio, test_aucun_test_ne_l_installe(), test_lance_sans_fenetre_et_seulement_s_il_est_intact()

### Community 16 - "test_navigateurs.py"
Cohesion: 0.06
Nodes (31): avec_puce(), _lire_note(), Navigateurs, nom_affiche(), _programmes(), _racine(), Registre, remettre() (+23 more)

### Community 17 - "PiloteGPU"
Cohesion: 0.06
Nodes (23): cmd_essai_reglages(), PiloteGPU, charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14() (+15 more)

### Community 18 - "test_ventilateurs.py"
Cohesion: 0.05
Nodes (40): choisir(), commande(), lancer(), programme(), Choix, courbe_manuelle(), lire_choix(), noter_choix() (+32 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.05
Nodes (18): point_nvidia(), c_nvmlClockOffset_t, _Memoire, NVMLError, NvmlSimule, _Pci, _Utilisation, appel() (+10 more)

### Community 20 - "test_langues.py"
Cohesion: 0.03
Nodes (51): accoler(), activer(), choix_garde(), cle_pluriel(), code_pour(), forme(), garder_choix(), langue_systeme() (+43 more)

### Community 21 - "Strategie"
Cohesion: 0.07
Nodes (7): Strategie, test_conseil_de_l_ia_verifie(), test_limite_de_puissance_des_essais(), test_limite_de_puissance_rapprochee_de_l_origine(), test_limite_toujours_exacte(), test_meme_chaleur(), test_tension_la_plus_basse()

### Community 23 - "creer_scenario"
Cohesion: 0.06
Nodes (33): creer_scenario(), AdlxInterdit, test_carte_nvidia_d_abord_sans_ouvrir_adlx(), test_pilote_nvidia_muet_dit_l_erreur_nvidia(), banc(), creer(), carte(), test_surveillant_remet_l_origine_journal_coupe_et_disque_plein() (+25 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.05
Nodes (40): dossier_programme(), emplacement_permis(), inclure(), OutilsIndisponibles, _premier(), preparer(), programmes_windows(), trouver() (+32 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (40): autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste(), Conducteur (+32 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (10): essayer(), diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), Capacite, Capacites (+2 more)

### Community 27 - "test_cas_limites_resultats.py"
Cohesion: 0.06
Nodes (38): etapes_trouvees(), but_atteint(), origine_de(), rapport(), watts_de(), EtapeTrouvee, _signe(), texte_gains() (+30 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "SPEC.md"
Cohesion: 0.05
Nodes (59): Écritures seulement par la garde, Pièges non évidents du code, Temps virtuel en simulation, empeche(), PuissanceLimitee, Arrêt involontaire transformé en pause, Bornes : intersection pilote, mode et nos maxima, Charge de jeu SuperTuxKart (+51 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.07
Nodes (33): ARRET, arret_demande(), Choix, CHOIX, choix_relu_abime_ou_absent(), Dossier, index_de_la_carte(), lire() (+25 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.07
Nodes (48): Etat, charger(), main(), verifier(), test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement() (+40 more)

### Community 32 - "test_pause_immediate.py"
Cohesion: 0.08
Nodes (14): test_moteur_outil_inutilisable_en_pause_sans_compter_d_echec(), app(), pause_apres(), sur_session(), test_but_du_mode_et_validation(), test_chiffres_precis_des_etapes(), test_gains_mesures_sur_plusieurs_essais(), test_le_dernier_stable_est_applique_jamais_un_instable() (+6 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.06
Nodes (22): gestionnaire_reel(), Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation (+14 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (26): Carte, Erreur, Absente, Illisible, Nvml, Refus, Suivi, Rate (+18 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.04
Nodes (41): ErreurTelechargement, HorsLigne, ExecuteurOutils, _exiger_https(), GitHubApi, _lire(), lire_api(), _ouvrir() (+33 more)

### Community 36 - "Interface technique"
Cohesion: 0.10
Nodes (10): FenetrePrincipale, Travailleur, noter(), test_fermer_la_fenetre_met_la_recherche_en_pause(), app(), attendre_fin(), test_arret_d_urgence(), test_recherche_affiche_origine_demande_applique_et_journal() (+2 more)

### Community 37 - "rechercher_en_simulation"
Cohesion: 0.06
Nodes (42): options_depuis(), rechercher_en_simulation(), test_etapes_annoncees_et_duree_totale(), test_desinstallation_remet_l_origine_et_desactive_le_profil(), test_nouvelle_recherche_remesure(), test_plafond_sans_effet_n_est_pas_valide(), test_plantage_pendant_la_calibration_vram_est_trace(), test_plantage_silencieux_jamais_garde() (+34 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (37): Acces, arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais() (+29 more)

### Community 39 - ".__init__"
Cohesion: 0.07
Nodes (16): taille_initiale(), theme(), CarteDemo, test_textes_jamais_ecrases_dans_une_petite_fenetre(), ouvrir(), faire(), test_fenetre_ouverte_apres_un_plantage_origine_remise(), test_demonstration_sans_windows() (+8 more)

### Community 40 - "tr"
Cohesion: 0.13
Nodes (16): muette(), tr(), en_html(), historique(), oui_non(), refroidissements(), ligne(), tableau() (+8 more)

### Community 41 - "test_compteurs_gpu.py"
Cohesion: 0.07
Nodes (24): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, Releve, separer(), SuiviGpu, _Valeur (+16 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.06
Nodes (41): signataire_conforme(), decider(), DecisionDemarrage, sans_pilote(), _Jeton, _nouveau_jeton(), _carte_reglee(), charge() (+33 more)

### Community 43 - "systeme/ecrans.py"
Cohesion: 0.07
Nodes (23): ecran_qt(), Placeur, position(), _suivre(), lancer(), Processus, DISPLAY_DEVICEW, DISPLAYCONFIG_MODE_INFO (+15 more)

### Community 45 - "SystemeWindows"
Cohesion: 0.08
Nodes (12): LecteurPdh, nom_processus_windows(), analyser_evenements(), diagnostic_systeme(), script_evenements(), SystemeWindows, fabrique(), test_evenements_sans_dependre_des_sources_absentes() (+4 more)

### Community 46 - "test_cas_limites_outils.py"
Cohesion: 0.09
Nodes (26): images_par_seconde_stk(), furmark_a_deux(), fabrique(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_controle_de_memoire_qui_n_ecrit_rien(), fabrique(), test_derniere_ligne_de_furmark_entiere() (+18 more)

### Community 47 - "CapteursMuets"
Cohesion: 0.17
Nodes (11): CapteursMuets, lire(), capteurs(), capteurs(), test_carte_qui_ne_revient_pas(), muette(), test_origine_remise_avant_le_verdict(), muette() (+3 more)

### Community 48 - ".__init__"
Cohesion: 0.18
Nodes (8): _bloquer(), occupe(), Verrou, test_verrou_rendu_en_sortant(), test_verrou_entre_processus(), test_limite_de_puissance_remise_a_l_ouverture(), test_tests_refuses(), test_deux_a_la_fois_refuse()

### Community 50 - "Windows"
Cohesion: 0.10
Nodes (14): preparer(), test_pc_eteint_apres_une_pause_automatique(), fenetre(), ouvrir(), test_extinction_annulee_ou_refusee(), Outils, WindowsAvecQuelquun, vraie() (+6 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.09
Nodes (11): Bibliotheque, detacher(), dlclose(), dlopen(), dlsym(), lire_si_pret(), NVML, poll() (+3 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (19): ARRET_APRES_S, ARRET_C, Courbe, courbe(), HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur (+11 more)

### Community 53 - "contextlib"
Cohesion: 0.13
Nodes (11): choisir_carte(), cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos(), muette(), ouvrir() (+3 more)

### Community 54 - "Reglage"
Cohesion: 0.06
Nodes (18): Reglage, _aussi_pousse(), _avec_marges(), retenu(), RechercheEnPause, reglage(), test_verdict_d_une_ancienne_version(), test_marges_prises_vers_l_origine_jamais_au_dela() (+10 more)

### Community 55 - "carte.py"
Cohesion: 0.18
Nodes (11): _amd_valeurs(), c0(), creer_amd(), creer_nvidia(), grille_v(), _identite(), instable_amd(), marge_amd() (+3 more)

### Community 56 - "_label"
Cohesion: 0.08
Nodes (12): _bouton(), _carte_mode(), choisir(), _label(), resume_reglage(), _vider(), au_demarrage(), Schtasks (+4 more)

### Community 57 - "test_limite_puissance_fixe.py"
Cohesion: 0.19
Nodes (10): carte_bios(), gagne(), test_autres_modes_jamais_concernes(), test_bios_qui_laisse_monter_un_peu(), test_bios_qui_ne_laisse_pas_monter(), test_carte_deja_au_maximum(), test_limite_basse_qui_freine_meme_la_charge_legere(), test_reprise_apres_un_refus() (+2 more)

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "CarteSimulee"
Cohesion: 0.07
Nodes (4): CarteSimulee, EvenementWindows, instable_nvidia(), _PointChaudSimule

### Community 60 - "Groupe"
Cohesion: 0.10
Nodes (11): Groupe, LIMITES, test_consignes_donnees_a_windows(), _fonction(), test_programmes_ouverts_par_l_outil(), __init__(), ouvrir(), FauxProgramme (+3 more)

### Community 61 - "parametrize"
Cohesion: 0.15
Nodes (5): test_bonne_carte_surveillee(), test_logiciel_disparu_on_insiste(), test_remise_retentee_cinq_fois(), test_texte_de_l_alerte(), test_un_seul_tour_tres_long_ne_suffit_pas()

### Community 62 - "AdlxSimule"
Cohesion: 0.13
Nodes (7): ADLXHelper, AdlxSimule, SansPiloteNvidia, surveille(), brancher(), test_ni_nvidia_ni_amd(), test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire()

### Community 63 - "adlx_simule.py"
Cohesion: 0.15
Nodes (6): ADLX_GPU_TYPE, _Base, ManualPowerTuning, MetriquesPrisesEnCharge, appel(), PerformanceMonitoringServices

### Community 64 - "test_chasse_interface.py"
Cohesion: 0.10
Nodes (18): app(), attendre(), fenetre(), observateur(), ProcessusTue, test_bouton_pendant_le_telechargement_des_outils(), test_boutons_pendant_une_recherche_dans_une_autre_fenetre(), test_carte_trop_ancienne_dite_avant_tout_telechargement() (+10 more)

### Community 65 - "Lecture du journal"
Cohesion: 0.11
Nodes (12): ContenuJournal, _entier(), _nombre(), _reference(), references(), _refroidissement(), _reglage(), _serialiser() (+4 more)

### Community 66 - "ResultatEssai"
Cohesion: 0.08
Nodes (12): ResultatEssai, resultats_connus(), test_echec_meme_sans_baisser_la_tension(), essai(), fin_avec_memoire(), essai(), test_erreurs_du_test_de_memoire_notees(), test_essai_connu_pas_refait() (+4 more)

### Community 67 - "TestsVentilateurs"
Cohesion: 0.07
Nodes (17): seuil_memoire(), Temperatures, phrases(), suite(), dernier_echec(), _temperature(), TestsVentilateurs, _avec_echec() (+9 more)

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.09
Nodes (21): GardeVentilateurs, arretes(), _bonne_carte(), choisir(), commande(), remettre_courbe(), remettre_si_libre(), retirer_essais() (+13 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.12
Nodes (4): ADLX_RESULT, ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.14
Nodes (3): FenetreMiseAJour, _Fil, mettre_a_jour()

### Community 72 - ".__init__"
Cohesion: 0.32
Nodes (3): fermee(), test_carte_absente_ne_garde_pas_adlx_ouvert(), test_connexion_partagee_et_rendue_une_seule_fois()

### Community 73 - "Contrôle des traductions"
Cohesion: 0.13
Nodes (15): lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture(), _fichiers() (+7 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "Reference"
Cohesion: 0.23
Nodes (6): Reference, test_ce_que_note_la_reference(), capteurs(), test_reference_abimee_mesuree_de_nouveau(), test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 76 - "ManualGraphicsTuning2"
Cohesion: 0.13
Nodes (3): ManualGraphicsTuning2, ManualVRAMTuning2, _plage()

### Community 77 - "points_pour"
Cohesion: 0.20
Nodes (8): points_pour(), ecart(), test_points_de_la_courbe(), test_points_decales_ou_impossibles(), test_jamais_moins_vite_quand_il_fait_plus_chaud(), test_regulateur_jamais_sous_la_courbe(), test_regulateur_sans_a_coups(), test_vitesses_entre_les_points()

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 79 - "test_depot.py"
Cohesion: 0.13
Nodes (8): hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste(), test_installateur_et_programmes_compiles(), test_le_verificateur_lit_aussi_le_programme_en_rust(), test_programme_des_ventilateurs_livre()

### Community 80 - "amd_adlx.py"
Cohesion: 0.33
Nodes (4): _carte(), diagnostic_amd(), _lire(), ouvrir_adlx()

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.13
Nodes (24): plus_recentes(), app(), attendre(), fenetre(), installe(), lu(), ouvrir(), proposee() (+16 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.18
Nodes (19): test_chaque_lancement_a_ses_fichiers(), test_nombre_de_courses(), fabrique_jeu(), fabrique(), ecrire(), jeu(), rapport(), test_ancien_rapport_jamais_relu() (+11 more)

### Community 83 - "_lu"
Cohesion: 0.15
Nodes (6): ErreurAdlx, _lu(), _mesure(), lue(), _plage(), test_plage_illisible_jamais_utilisee()

### Community 84 - "creer_carte"
Cohesion: 0.05
Nodes (43): creer_carte(), puce_ryzen(), test_aucune_carte_ou_plusieurs(), test_carte_muette_n_importe_quand_jamais_prise_pour_une_autre(), test_ecriture_directe_refusee(), test_fichier_de_la_carte_abime(), test_portable_reconnu_a_son_nom(), test_radeon_trouvee_et_puce_du_processeur_ignoree() (+35 more)

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.13
Nodes (3): test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours(), test_diagnostic_amd_sans_pilote_amd(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 86 - "ArretSecurite"
Cohesion: 0.20
Nodes (8): HorlogeVirtuelle, ArretSecurite, CapteursPerdus, test_type_de_l_erreur(), test_lecture_refaite_dix_fois(), test_origine_remise_apres_plusieurs_tentatives(), test_patienter_garde_le_signal_de_vie(), battement()

### Community 87 - "test_pawnio.py"
Cohesion: 0.08
Nodes (19): PawnioAbsent, PointChaud, Installateur, marque(), test_celui_de_l_utilisateur_n_est_jamais_retire(), test_desinstallation(), test_erreur_imprevue(), test_la_fenetre_lit_celui_de_l_utilisateur() (+11 more)

### Community 88 - "StrategieAmd"
Cohesion: 0.17
Nodes (7): StrategieAmd, test(), test(), test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit(), test_amd_pas_du_pilote()

### Community 90 - "restaurer"
Cohesion: 0.11
Nodes (21): charger_pilote(), _alerter(), _ecrire_atomique(), ecrire_materiel(), lire_temperature(), main(), ouvrir_pilote(), restaurer() (+13 more)

### Community 91 - "conseiller.py"
Cohesion: 0.13
Nodes (7): ConseillerIA, ConseillerOllama, ouvreur_local(), _SansRedirection, test_ia_ignore_le_mandataire(), test_ia_en_ligne_refusee(), test_ollama_absent_ne_bloque_pas()

### Community 92 - "test_outils_reels.py"
Cohesion: 0.16
Nodes (25): arguments_presentmon(), test_controle_de_memoire_arrete_a_la_seconde(), fabrique_furmark(), fabrique_memtest(), furmark(), memtest(), test_furmark_charge_legere_petite_fenetre(), test_furmark_charge_lourde() (+17 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.18
Nodes (12): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+4 more)

### Community 94 - "OutilInutilisable"
Cohesion: 0.14
Nodes (10): OutilInutilisable, memtest_cartes(), fabrique(), test_memtest_aucun_numero_ne_fait_travailler_la_carte(), test_memtest_erreurs_d_une_autre_carte_ignorees(), test_memtest_recherche_jamais_bloquee_pour_le_moteur(), test_memtest_rien_ecrit_au_premier_numero_inutilisable(), piege() (+2 more)

### Community 95 - "nvml.rs"
Cohesion: 0.12
Nodes (18): Limites, CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte (+10 more)

### Community 96 - "Horloge"
Cohesion: 0.15
Nodes (5): test_repos_sans_depasser_ni_reculer(), FauxLanceur, FauxProcessus, Horloge, test_blender_mal_prepare()

### Community 99 - "blender"
Cohesion: 0.26
Nodes (11): test_blender_sans_fichier_de_sortie(), test_vraie_sortie_de_blender_toujours_lue(), blender(), fabrique_blender(), lire(), test_blender_lanceur_perime(), test_blender_plantage_pendant_le_rendu(), test_blender_sans_score_lisible() (+3 more)

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.10
Nodes (5): Fenetres, RECT, test_fenetres_de_windows(), texte(), test_fenetre_deplacee_sur_l_ecran_choisi()

### Community 102 - "environnement.py"
Cohesion: 0.12
Nodes (7): assainir(), dossier_windows(), lire_registre(), Variables d'environnement dangereuses retirées, test_environnement_une_valeur_illisible_n_empeche_pas_les_autres(), test_environnement_quand_windows_ne_repond_pas(), test_variables_d_environnement_hostiles()

### Community 103 - "test_scripts_pc.py"
Cohesion: 0.13
Nodes (7): test_bat_sans_conversion_de_fins_de_ligne(), test_lanceur_appelle_un_script_existant(), test_lanceur_ascii_et_crlf(), test_lanceur_etiquettes_definies(), test_parties_2_3_ne_reglent_rien(), test_parties_2_3_options_toutes_dans_tests_pc(), test_ps1_en_ascii()

### Community 104 - "re"
Cohesion: 0.21
Nodes (15): test_options_de_furmark_dans_la_vraie_aide(), lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique(), test_blender_resultat_json(), test_furmark_fichier_de_score_s_allonge_a_chaque_passage(), test_furmark_journal_dans_notre_dossier_en_charge() (+7 more)

### Community 105 - "noter"
Cohesion: 0.12
Nodes (9): PanneauPointChaud, RemarquePate, notee(), noter(), oublier(), remarque(), fenetre(), test_efface_quand_l_ecart_redevient_normal() (+1 more)

### Community 106 - "mise_a_jour.py"
Cohesion: 0.06
Nodes (26): a_proposer(), beta_a_proposer(), betas_voulues(), _controle(), _date(), dossier_installe(), _environnement(), ErreurInstallation (+18 more)

### Community 107 - "test_charges_par_mode.py"
Cohesion: 0.05
Nodes (47): Duree, Mode, rechercher(), sur_session(), test_reculs_qui_doublent(), test_recherche_refusee_sur_une_carte_trop_chaude(), chaude(), test_rien_de_valide_est_explique() (+39 more)

### Community 108 - "LienGardien"
Cohesion: 0.09
Nodes (16): gardien(), GardienPerdu, lancer_detache(), LienGardien, Soufflerie, battement(), Lien, test_gardien_absent_ou_disparu() (+8 more)

### Community 109 - ".meme_chaleur"
Cohesion: 0.23
Nodes (7): Projet « vibe codé », testé sur RTX 5070 seulement, AMD jamais testé, Les trois modes de recherche, Vibe-coded, tested only on an RTX 5070, AMD never tested, Three search modes, Mode 2 : overclocking + undervolting, Mode 3 : undervolting, mêmes performances, Origine remesurée avant la mesure finale

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 111 - "test_amd_reel.py"
Cohesion: 0.06
Nodes (19): CarteMuette, CarteReelle, TravailleurVentilateurs, concerne(), motif_arret(), texte_motif(), choix(), radeon() (+11 more)

### Community 112 - "test_essai_outils.py"
Cohesion: 0.19
Nodes (9): exe(), lancer(), rtx50(), test_commande_sans_confirme_ne_lance_rien(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2(), test_partie5_complete_sans_rien_ecrire(), test_partie5_outil_inutilisable_signale_et_suite() (+1 more)

### Community 113 - "ArretRecherche"
Cohesion: 0.28
Nodes (5): ArretRecherche, OutilEnPanne, PiloteChange, test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge()

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "test_cas_limites_strategies.py"
Cohesion: 0.08
Nodes (30): amd(), besoin(), Essais, limite(), mode2(), mode3(), test_amd_memoire(), test_amd_mode_1_frequence() (+22 more)

### Community 116 - "ecrire_signal"
Cohesion: 0.11
Nodes (15): ecrire_signal(), alerte(), test_dix_secondes_de_silence(), scenario(), test_fige_une_seule_remise_puis_de_nouveau_surveille(), scenario(), test_limite_de_temperature(), scenario() (+7 more)

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - "lien"
Cohesion: 0.13
Nodes (9): lien(), Processus, test_battement(), test_demarrage_du_surveillant(), test_fin_de_la_recherche(), test_signal_efface_ou_illisible(), test_surveillant_impossible_a_lancer(), test_surveillant_qui_ne_demarre_pas() (+1 more)

### Community 119 - "pytest"
Cohesion: 0.04
Nodes (56): carte_pour(), lire(), depart(), lire(), lire_ticket(), nom_carte(), Partage, resumer() (+48 more)

### Community 120 - "test_processus_vivant_sous_windows"
Cohesion: 0.16
Nodes (7): _importer_adlx(), _importer_nvml(), processus_vivant(), _vivant_windows(), test_processus_vivant(), test_processus_vivant_sous_windows(), test_processus_vivant_sous_windows_sans_os_kill()

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.27
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 124 - "test_pannes.py"
Cohesion: 0.09
Nodes (11): ResultatRecherche, app(), Disque, disque(), modele(), test_disque_plein_pendant_une_recherche(), chercher(), test_fenetre_carte_muette() (+3 more)

### Community 125 - "test_cas_limites_nvidia.py"
Cohesion: 0.08
Nodes (18): _ReglageAutomatique, ErreurPilote, hacher_identifiant(), Ventilateurs, garde_de(), refuse(), test_bornes_de_puissance(), test_carte_sans_plafond_possible() (+10 more)

### Community 126 - "preparer_blender"
Cohesion: 0.17
Nodes (8): analyser_presentmon(), ImagesParSeconde, score_blender(), type_appareil(), test_images_les_plus_lentes(), test_blender_choix_version_et_appareil(), test_presentmon_images_par_seconde(), test_sorties_d_outils_incomprehensibles()

### Community 127 - "test_chasse_nvidia.py"
Cohesion: 0.21
Nodes (7): noms(), test_limites_de_puissance_non_entieres(), test_ordre_de_la_remise_a_l_origine(), test_ordre_des_ecritures_undervolting_vers_overclocking(), test_portable_sans_limite_de_puissance_reglable(), test_une_mesure_absente_ne_rend_pas_les_capteurs_muets(), test_une_recherche_commence_sans_ancien_plafond()

### Community 128 - "resultats.py"
Cohesion: 0.05
Nodes (56): demarrage_dans(), InfoGPU, actif(), appliquer(), appliquer_personnalise(), carte_id(), _chemin(), clore_interruption() (+48 more)

### Community 129 - "Reveil"
Cohesion: 0.28
Nodes (5): Reveil, Dossier, FinDeSession, Heure, Guet

### Community 130 - "28 langues"
Cohesion: 0.29
Nodes (6): Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, 28 langues

### Community 131 - "test_ecran_des_tests.py"
Cohesion: 0.07
Nodes (18): noms_ecrans(), attendre(), ouvrir(), Processus, test_debranche_au_moment_du_clic(), test_disque_plein(), test_ecran_change_pendant_un_test(), test_lanceur_deplace_puis_s_arrete_avec_l_outil() (+10 more)

### Community 132 - "SystemServices"
Cohesion: 0.16
Nodes (4): _MonitoringMulti, _ServicesMulti, appel(), SystemServices

### Community 135 - "test_mode2_loin_de_la_limite.py"
Cohesion: 0.16
Nodes (11): carte(), essayer(), test_aucun_plafond_plus_haut_le_reglage_reste(), test_carte_freinee_par_sa_puissance_rien_ne_change(), test_decalage_a_sa_limite_un_peu_plus_de_tension(), test_le_plafond_monte_avec_les_watts_economises(), test_le_plafond_s_arrete_a_la_stabilite(), test_le_plafond_s_arrete_aux_watts_d_origine() (+3 more)

### Community 136 - "ChoixImpossible"
Cohesion: 0.48
Nodes (4): texte_carte_inaccessible(), ChoixImpossible, test_textes_carte_inaccessible(), test_erreur_imprevue_notee_et_montree()

### Community 137 - "etapes_courtes"
Cohesion: 0.07
Nodes (11): CaseReglage, choix_propose(), etapes_courtes(), pourcent(), ouvrir(), texte_stables(), test_etapes_courtes_du_mode_3(), e() (+3 more)

### Community 138 - "pause_au_test"
Cohesion: 0.29
Nodes (3): pause_au_test(), sur_session(), sur_session()

### Community 142 - "test_extinction.py"
Cohesion: 0.09
Nodes (18): RedemarrageSimule, demandee(), eteindre(), noter(), reprendre_fin(), test_eteindre_le_pc_disque_plein(), test_revalidation_coupee_reprise_comme_revalidation(), executer() (+10 more)

### Community 143 - "test_surveillant_demarrage.py"
Cohesion: 0.17
Nodes (12): Pannes, test_kill_9_pendant_la_recherche(), carte_persistee(), lancer_surveillant(), preparer_profil(), reglage_actif(), test_decision_demarrage(), test_logiciel_disparu() (+4 more)

### Community 145 - "test_chemins_rares.py"
Cohesion: 0.05
Nodes (22): valeurs_choisies(), TravailleurReel, app(), desinstaller(), executer(), ouvrir(), faire(), test_bouton_clique_avant_que_la_recherche_commence() (+14 more)

### Community 146 - "Motif"
Cohesion: 0.33
Nodes (5): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien

### Community 149 - "LecteurTensionNvapi"
Cohesion: 0.05
Nodes (18): lire_tension_nvapi(), LecteurTensionNvapi, LecteurNvapi, LecteurPawnio, _nvapi(), plausible(), _windows(), Noyau (+10 more)

### Community 152 - "fenetres"
Cohesion: 0.09
Nodes (10): afficher(), fini(), seconde(), montrer(), _CarteVide, fenetres(), mesurer_ventilateurs(), ouvrir_boite() (+2 more)

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 154 - "test_essai_reglages.py"
Cohesion: 0.17
Nodes (13): test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), charge_simulee(), resultats(), rtx50(), test_commande_sans_confirme_ne_touche_a_rien(), test_decalage_deja_en_place_rien_n_est_ecrit(), test_etape1_complete() (+5 more)

### Community 155 - "lire_journal"
Cohesion: 0.07
Nodes (35): Journal, lire_journal(), avancee_recherche(), recherche_en_pause(), journal_de(), test_marge_de_la_memoire_dans_l_unite_du_pilote(), test_ni_origine_ni_revalidation_ni_recherche_illisible(), test_recherche_coupee_l_origine_vient_du_journal() (+27 more)

### Community 157 - "_vraie_carte"
Cohesion: 0.08
Nodes (16): erreur_imprevue(), main(), _montrer_erreurs(), crochet(), prevenir_avant_l_extinction(), _vraie_carte(), sortie_utf8(), test_edition_publiee_ouvre_la_vraie_carte_sans_avertissement() (+8 more)

### Community 158 - "test_vrai_windows.py"
Cohesion: 0.05
Nodes (36): cmd_desinstallation(), lancer_reel(), dossier_systeme(), commande_gpu_tuner(), executer_reel(), planifier(), script_batterie(), commande() (+28 more)

### Community 160 - "options.py"
Cohesion: 0.21
Nodes (7): garder(), garder(), lire(), lire_texte(), compter(), garder(), test_choix_garde_et_ecran_debranche()

### Community 162 - "main"
Cohesion: 0.04
Nodes (37): main(), _codage_console(), executer_systeme(), lecture_seule(), anonymiser(), nettoyer(), test_amd_ancienne_expliquee(), test_carte_non_prise_en_charge_expliquee() (+29 more)

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 166 - "FenetreAccueil"
Cohesion: 0.07
Nodes (4): FenetreAccueil, test_pas_de_case_en_demonstration(), test_cases_de_la_fenetre(), test_case_de_l_accueil()

### Community 168 - "conftest.py"
Cohesion: 0.29
Nodes (3): _ligne(), pawnio_jamais_lance(), pytest_terminal_summary()

### Community 169 - "Outils de test retenus"
Cohesion: 0.33
Nodes (4): Licences des quatre outils de test, Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus, Versions et empreintes figées des outils

### Community 177 - "fin_de_recherche"
Cohesion: 0.13
Nodes (9): AvecMemoire, fin_de_recherche(), essai(), Strategie, test_correction_mesuree_avant_la_validation(), test_mesure_puis_validation_du_reglage_avec_ses_marges(), test_plus_rien_a_essayer(), test_trois_petits_reculs_puis_des_reculs_qui_doublent() (+1 more)

### Community 183 - "test_chasse_disque_plein.py"
Cohesion: 0.09
Nodes (10): disque(), journal_plein(), Mort, plantage_amd(), brancher(), _reprise(), test_carte_notee_des_que_le_disque_a_de_la_place(), test_reprise_impossible_disque_plein_origine_remise() (+2 more)

### Community 193 - "CLAUDE.md"
Cohesion: 0.40
Nodes (3): Publication automatique des démos, Texte de la page d'une démo, Texte de la page d'une vraie version

### Community 198 - "test_onglet_ventilateurs.py"
Cohesion: 0.07
Nodes (21): courbe_pour(), _decalage(), _entier(), courbe(), lire_mesures(), _nombre(), test_onglet_ventilateurs_de_bout_en_bout(), attendre() (+13 more)

### Community 202 - "LienSurveillant"
Cohesion: 0.19
Nodes (4): LienSurveillant, test_processus_du_surveillant_pour_de_vrai(), test_fin_de_recherche_disque_plein_surveillant_ferme(), test_fin_normale_seulement_si_origine_remise()

### Community 203 - "test_puces_integrees.py"
Cohesion: 0.05
Nodes (37): analyser_valeur(), ConseillerScripte, ecritures_hors_bornes(), chercher(), test_jeu_verifie_puis_joue_pendant_le_test_long(), test_mode_3_finit_par_trouver(), test_mode_3_sans_perte_trouve_ou_dit_pourquoi(), test_raison_montree_pour_une_ancienne_recherche() (+29 more)

### Community 205 - "test_recherche_arretee.py"
Cohesion: 0.10
Nodes (15): recherche_sans_validation(), texte_fin(), arret(), au_verdict(), sur_session(), piege(), faire(), test_ce_qui_est_trouve_reste_applicable() (+7 more)

### Community 208 - "json"
Cohesion: 0.13
Nodes (13): decision(), main(), Jamais de vrai matériel depuis Claude, commande_relance(), compter_reprise(), creer_tache(), lire_accord(), noter_accord() (+5 more)

### Community 210 - "meilleur_trouve"
Cohesion: 0.29
Nodes (6): meilleur_trouve(), test_jamais_aussi_pousse_qu_un_reglage_vu_instable(), trouve(), test_deja_trouve_ne_propose_pas_un_undervolting_plus_lent(), trouve(), verdict()

### Community 212 - "windows.py"
Cohesion: 0.09
Nodes (15): portable(), alimentation(), analyser_applications(), batterie(), prevenu_en_premier(), script_applications(), signaler_ouvert(), SYSTEM_POWER_STATUS (+7 more)

### Community 214 - "moteur.py"
Cohesion: 0.05
Nodes (27): charger_polices(), _chiffres(), _polices_embarquees(), texte_communaute(), appliquer_sens(), Fin, a_traduire(), active() (+19 more)

### Community 215 - "etat_carte"
Cohesion: 0.22
Nodes (7): etat_carte(), test_ctrl_c_pendant_un_essai_remet_l_origine(), test_recherche_refusee_si_le_surveillant_ne_demarre_pas(), init(), lanceur(), test_reprise_refusee_sans_terminal(), test_surveillant_surveille_la_temperature()

### Community 225 - "Plage"
Cohesion: 0.06
Nodes (34): Plage, Bornes, bornes_application(), bornes_personnalisees(), calculer_bornes(), _figes_par_le_mode(), RefusReglage, origine_relue() (+26 more)

### Community 227 - "telecharger"
Cohesion: 0.15
Nodes (7): Installateur, installateur(), nettoyer(), telecharger(), Telechargeur, test_installateur_verifie_avant_d_etre_garde(), test_menage_apres_une_mise_a_jour()

### Community 232 - "test_tests_pc.py"
Cohesion: 0.06
Nodes (11): lire_nvml(), tests_pc(), FauxNvml, test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak() (+3 more)

## Knowledge Gaps
- **24 isolated node(s):** `Dossier`, `FinDeSession`, `Heure`, `AutreCarte`, `AutreLogiciel` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2182 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **49 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Mode` connect `test_charges_par_mode.py` to `securite/ventilateurs.py`, `test_cas_limites_moteur.py`, `Options`, `interface/__init__.py`, `Marque`, `Session`, `test_refroidissement.py`, `test_optimiser_ventilateurs.py`, `test_avancee_gardee.py`, `preparer`, `materiel.py`, `StrategieNvidia`, `test_navigateurs.py`, `PiloteGPU`, `test_langues.py`, `creer_scenario`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `test_pause_immediate.py`, `Téléchargements HTTPS`, `Interface technique`, `rechercher_en_simulation`, `.__init__`, `tr`, `Tests limites généraux`, `Windows`, `Reglage`, `_label`, `test_limite_puissance_fixe.py`, `test_chasse_interface.py`, `test_mise_a_jour.py`, `creer_carte`, `StrategieAmd`, `restaurer`, `test_outils_reels.py`, `mise_a_jour.py`, `test_amd_reel.py`, `test_cas_limites_strategies.py`, `pytest`, `test_pannes.py`, `test_chasse_nvidia.py`, `resultats.py`, `test_ecran_des_tests.py`, `test_mode2_loin_de_la_limite.py`, `etapes_courtes`, `test_extinction.py`, `test_surveillant_demarrage.py`, `test_chemins_rares.py`, `fenetres`, `lire_journal`, `main`, `FenetreAccueil`, `test_chasse_disque_plein.py`, `ResultatMode`, `test_puces_integrees.py`, `test_recherche_arretee.py`, `meilleur_trouve`, `moteur.py`, `Plage`?**
  _High betweenness centrality (0.081) - this node is a cross-community bridge._
- **Are the 269 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 269 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Dossier`, `FinDeSession`, `Heure` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `securite/ventilateurs.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06398809523809523 - nodes in this community are weakly interconnected._
- **Why does `Reglage` connect `Reglage` to `test_cas_limites_moteur.py`, `Options`, `Session`, `test_avancee_gardee.py`, `materiel.py`, `StrategieNvidia`, `PiloteGPU`, `Strategie`, `creer_scenario`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `SPEC.md`, `test_pause_immediate.py`, `Téléchargements HTTPS`, `rechercher_en_simulation`, `Tests limites généraux`, `_label`, `test_chasse_interface.py`, `ResultatEssai`, `creer_carte`, `StrategieAmd`, `test_charges_par_mode.py`, `test_cas_limites_strategies.py`, `pytest`, `test_pannes.py`, `test_cas_limites_nvidia.py`, `test_chasse_nvidia.py`, `resultats.py`, `etapes_courtes`, `_lu`, `test_surveillant_demarrage.py`, `.plus_rapide`, `test_chemins_rares.py`, `lire_journal`, `._respecter_puissance`, `ResultatMode`, `test_recherche_arretee.py`, `meilleur_trouve`, `moteur.py`, `Plage`?**
  _High betweenness centrality (0.047) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_cas_limites_moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.03986562150055991 - nodes in this community are weakly interconnected._