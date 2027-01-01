# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 263 files · ~572,600 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 36 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6235 nodes · 19918 edges · 206 communities (155 shown, 51 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2586 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ad1d104b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- materiel.py
- test_cas_limites_moteur.py
- Outils de test réels
- Any
- SystemeSimule
- test_vrai_windows.py
- Verdicts et critères
- Session
- CarteReelle
- test_optimiser_ventilateurs.py
- lire_journal
- Avancée gardée et arrêts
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
- GPU
- creer_scenario
- Installation automatique des outils
- Conducteur des ventilateurs (Rust)
- Pilote NVIDIA (NVML)
- modeles.py
- Ventilateurs : accès Windows (Rust)
- SPEC.md
- Ventilateurs : fichiers et lancement (Rust)
- Tests d'installation
- test_cas_limites_strategies.py
- Gestionnaire d'outils
- Carte et garde des ventilateurs (Rust)
- Téléchargements HTTPS
- Interface technique
- CarteSimulee
- Gardien des ventilateurs (Rust)
- Cartes de la fenêtre
- _rechercher
- analyser
- Tests limites généraux
- test_accueil.py
- _label
- Reglage
- Tests des outils réels
- tr
- Verrou unique
- StrategieAmd
- reprise_auto.py
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- Choix de la carte
- securite/ventilateurs.py
- test_limite_puissance_fixe.py
- Tester mon PC
- systeme
- Publication GitHub
- tache_demarrage.py
- Groupe
- cli.py
- en_html
- adlx_simule.py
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
- lire_json
- test_cas_limites_surveillant.py
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- complete
- conseiller.py
- test_liaison_adlx.py
- test_recherche_arretee.py
- test_onglet_ventilateurs.py
- StrategieNvidia
- EditeurCourbe
- restaurer()
- LienGardien
- test_compteurs_gpu.py
- puces_integrees.py
- charger
- nvml.rs
- script_evenements
- ManualGraphicsTuning2
- PanneauEcrans
- PointsVentilateurs
- test_essai_outils.py
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- ADLX_RESULT
- mise_a_jour.py
- Options
- ResultatMode
- test_depot.py
- attributes
- Any
- sur_ecran
- test_ecran_des_tests.py
- attributes (carte_validee.yml)
- PiloteGPU
- telecharger
- traduction.yml
- test_amd_reel.py
- m
- test_processus_vivant_sous_windows()
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- LienSurveillant
- test_cas_limites_nvidia.py
- Installateur
- ChoixImpossible
- resultats.py
- Path
- Placeur
- ecrire_signal
- essai_nvml.py
- fenetres
- Disque
- a_proposer
- pause_au_test
- Plage
- Fenetre
- Reference
- test_annuler_seulement_pendant_le_telechargement
- CapteursMuets
- test_extinction.py
- ResultatEssai
- Metriques
- Verrouille
- .__init__()
- FausseDxcore
- CarteEssai
- ManualPowerTuning
- .executer_charge
- vram_fabricant
- _Fil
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
- __init__
- test_undervolting_mode1.py
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- 28 langues
- lecteur_pour_carte_unique
- test_sortie_affichee.py
- rechercher_en_simulation
- Conducteur et gardien en Rust
- Strategie
- test_chasse_interface.py
- test_recherche_avec_ia_absurde
- test_ecran_change_pendant_un_test
- SurveillantAbsent
- Kernel32Simule
- Processus
- .autre_processus_gpu_depuis
- test_une_panne_n_empeche_jamais_un_test
- test_phrase_impossible_a_taper

## God Nodes (most connected - your core abstractions)
1. `Mode` - 344 edges
2. `tr()` - 223 edges
3. `Reglage` - 219 edges
4. `creer_carte()` - 218 edges
5. `Options` - 180 edges
6. `rechercher_en_simulation()` - 165 edges
7. `pilote_pour()` - 160 edges
8. `Duree` - 148 edges
9. `FenetreAccueil` - 146 edges
10. `Session` - 132 edges

## Surprising Connections (you probably didn't know these)
- `Temperatures` --implements--> `Températures maximales`  [INFERRED]
  gpu_tuner/config.py → SPEC.md
- `seuil_memoire()` --implements--> `Températures maximales`  [INFERRED]
  gpu_tuner/config.py → SPEC.md
- `Journal` --implements--> `Journal écrit avant application`  [INFERRED]
  gpu_tuner/journal.py → SPEC.md
- `PauseDemandee` --implements--> `Pause immédiate et reprise`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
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

## Communities (206 total, 51 thin omitted)

### Community 0 - "materiel.py"
Cohesion: 0.03
Nodes (53): ecrire_atomique(), Horloge, HorlogeReelle, HorlogeVirtuelle, ecran_qt(), appliquer_sens(), demarrage_sans_fenetre(), dossier_demande() (+45 more)

### Community 1 - "test_cas_limites_moteur.py"
Cohesion: 0.04
Nodes (66): conseil_restauration(), PauseDemandee, lignes(), mesure(), scores(), test_arret_entre_deux_essais_rien_n_est_ecrit(), test_arreter_agit_dans_la_seconde(), capteurs() (+58 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.04
Nodes (55): Licences des quatre outils de test, TypeCharge, Banc, Contexte, DescriptionOutil, Fin, OutilDeTest, OutilInutilisable (+47 more)

### Community 3 - "Any"
Cohesion: 0.11
Nodes (7): _Connexion, _nom(), _ok(), _ReglageAutomatique, test_adlx_succes_explicite_seulement(), test_echec_de_restauration_signale(), echec()

### Community 4 - "SystemeSimule"
Cohesion: 0.08
Nodes (21): banc_simule(), EtatPoste, SystemeSimule, diagnostic(), test_parsec_ouvert_avertit_sans_bloquer(), test_sans_acces_a_distance_pas_d_avertissement(), test_vraie_session_de_bureau_a_distance_toujours_refusee(), test_avertissements_sans_bloquer() (+13 more)

### Community 5 - "test_vrai_windows.py"
Cohesion: 0.07
Nodes (24): dossier_systeme(), powershell(), executer_reel(), test_powershell_seulement_avec_les_modules_de_windows(), attendre(), fenetre_des_ventilateurs(), lancer_python(), pid_ecrit() (+16 more)

### Community 6 - "Verdicts et critères"
Cohesion: 0.05
Nodes (54): juger(), empeche(), manque_un_passage(), _motif(), passages_compares(), ResultatCharge, _visees(), Echantillon (+46 more)

### Community 7 - "Session"
Cohesion: 0.05
Nodes (6): Jugement, dernier_echec(), _max(), _moy(), Session, jouer()

### Community 8 - "CarteReelle"
Cohesion: 0.06
Nodes (20): CarteMuette, CarteReelle, prevenir_avant_l_extinction(), _vraie_carte(), Materiel, radeon(), test_signaux_de_fin_de_windows_branches(), test_la_fenetre_rouvre_vraiment_la_carte() (+12 more)

### Community 9 - "test_optimiser_ventilateurs.py"
Cohesion: 0.07
Nodes (30): _demarrage_seul(), muette(), GardePuissance, test_limite_de_puissance_remise_a_l_ouverture(), arrete(), essais_pour(), suivre_les_charges(), test_arret_demande() (+22 more)

### Community 10 - "lire_journal"
Cohesion: 0.09
Nodes (27): Journal, test_prereglages_sans_perte(), journal_de(), test_heures_arrondies_a_5_minutes(), test_marge_de_la_memoire_dans_l_unite_du_pilote(), test_ni_origine_ni_revalidation_ni_recherche_illisible(), test_recherche_coupee_l_origine_vient_du_journal(), test_sessions_d_une_autre_recherche_ignorees_au_milieu() (+19 more)

### Community 11 - "Avancée gardée et arrêts"
Cohesion: 0.05
Nodes (23): app(), attendre(), en_pleine_recherche(), erreur_a(), sur_session(), horloge(), Principal, python() (+15 more)

### Community 12 - "Recherche sur vraie carte"
Cohesion: 0.08
Nodes (35): RedemarrageSimule, test_pause_pendant_la_preparation_de_blender(), test_revalidation_coupee_reprise_comme_revalidation(), test_seconde_recherche_refusee_sans_rien_toucher(), test_bouton_clique_avant_que_la_recherche_commence(), test_carte_ou_windows_inaccessibles(), test_copie_de_l_affichage_impossible(), executer() (+27 more)

### Community 13 - "FenetreAccueil"
Cohesion: 0.06
Nodes (9): FenetreAccueil, choisir(), resume_reglage(), texte_stables(), _vider(), noter(), supprimer_tache(), test_liste_des_stables_en_direct() (+1 more)

### Community 14 - "PiloteAdlx"
Cohesion: 0.12
Nodes (6): _lu(), _mesure(), PiloteAdlx, essayer(), lue(), _plage()

### Community 15 - "test_notification_demarrage.py"
Cohesion: 0.20
Nodes (8): demarrage_dans(), test_notification_une_fois_le_verrou_rendu(), app(), _applique(), test_dernier_arret_inconnu_reglage_retire(), test_gpu_tuner_exe_demarrage_sans_fenetre(), test_pilote_mis_a_jour_reglage_garde_si_case_cochee(), test_pilote_mis_a_jour_reglage_retire_et_notification()

### Community 16 - "Navigateurs"
Cohesion: 0.06
Nodes (31): avec_puce(), _lire_note(), Navigateurs, nom_affiche(), _programmes(), _racine(), Registre, remettre() (+23 more)

### Community 17 - "Interface matérielle et garde"
Cohesion: 0.12
Nodes (13): charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14(), _test15(), _test16_avant() (+5 more)

### Community 18 - ".__init__"
Cohesion: 0.15
Nodes (14): test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), charge_simulee(), resultats(), rtx50(), test_commande_sans_confirme_ne_touche_a_rien(), test_decalage_deja_en_place_rien_n_est_ecrit(), test_etape1_complete() (+6 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.06
Nodes (9): _Memoire, NvmlSimule, _Pci, _Utilisation, NvmlRedemarre, test_raisons_de_bridage_avec_l_ancien_nom(), NvmlMuette, Verrouillee (+1 more)

### Community 20 - "accueil.py"
Cohesion: 0.03
Nodes (58): accoler(), active(), activer(), choix_garde(), cle_pluriel(), code_pour(), date(), _de_droite_a_gauche() (+50 more)

### Community 21 - "Mode"
Cohesion: 0.06
Nodes (32): Mode, construire(), ecritures_hors_bornes(), environnement(), test_plafond_illisible_ne_fait_pas_croire_a_un_echec(), test_relecture_impossible_apres_une_ecriture_remet_l_origine(), test_rapport_sans_balise_venue_des_donnees(), app() (+24 more)

### Community 23 - "creer_scenario"
Cohesion: 0.05
Nodes (31): creer_scenario(), AdlxInterdit, test_carte_nvidia_d_abord_sans_ouvrir_adlx(), banc(), creer(), carte(), garde_pour(), noms() (+23 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.06
Nodes (41): dossier_programme(), emplacement_permis(), inclure(), OutilsIndisponibles, _premier(), preparer(), programmes_windows(), trouver() (+33 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.08
Nodes (41): autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste(), Conducteur (+33 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (7): diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), Capacite, test_reouverture_impossible_puis_possible()

### Community 27 - "modeles.py"
Cohesion: 0.05
Nodes (31): seuil_memoire(), fin(), test_but_du_mode_a_la_limite(), test_marges_prises_une_seule_fois(), test_memoire_essayee_seule_pas_proposee_a_la_place_du_coeur(), etapes(), test_mode_1_sans_undervolting_garde_tout_reglage_stable(), test_on_ne_sait_pas_qui_a_plante() (+23 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "SPEC.md"
Cohesion: 0.05
Nodes (52): Pièges non évidents du code, PuissanceLimitee, Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Arrêt involontaire transformé en pause, Bornes : intersection pilote, mode et nos maxima, Charge de jeu SuperTuxKart, Résultats de la communauté par tickets GitHub, Conducteur et gardien en Rust (+44 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.08
Nodes (29): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+21 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.07
Nodes (43): Etat, domaine_autorise(), github(), ManifesteInvalide, verifier(), test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation() (+35 more)

### Community 32 - "test_cas_limites_strategies.py"
Cohesion: 0.07
Nodes (43): amd(), besoin(), Essais, limite(), mesure(), mode2(), mode3(), test_amd_memoire() (+35 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.07
Nodes (12): Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation, sha256() (+4 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.08
Nodes (29): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+21 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.05
Nodes (38): gestionnaire_reel(), ErreurTelechargement, HorsLigne, decompresser(), ExecuteurOutils, _exiger_https(), GitHubApi, _lire() (+30 more)

### Community 36 - "Interface technique"
Cohesion: 0.08
Nodes (15): erreur_imprevue(), FenetrePrincipale, montrer(), _montrer_erreurs(), crochet(), Travailleur, test_fermer_la_fenetre_met_la_recherche_en_pause(), app() (+7 more)

### Community 37 - "CarteSimulee"
Cohesion: 0.06
Nodes (17): _amd_valeurs(), c0(), CarteSimulee, creer_amd(), creer_nvidia(), EvenementWindows, grille_v(), _identite() (+9 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.05
Nodes (46): Acces, arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais() (+38 more)

### Community 39 - "Cartes de la fenêtre"
Cohesion: 0.05
Nodes (21): charger_polices(), _polices_embarquees(), taille_initiale(), theme(), CarteDemo, test_polices_embarquees(), test_textes_jamais_ecrases_dans_une_petite_fenetre(), test_onglet_ventilateurs_de_bout_en_bout() (+13 more)

### Community 40 - "_rechercher"
Cohesion: 0.05
Nodes (38): _armer_reprise(), _carte_prete(), _chemins(), _chemins_notes(), _confirmer_reprise(), _copier_sortie(), _depart_communaute(), desarmer_reprise() (+30 more)

### Community 41 - "analyser"
Cohesion: 0.11
Nodes (17): analyser(), simulation(), confirmer_materiel(), mode_materiel(), noter_accord(), ouvrir(), test_recherche_commencee_avec_une_ancienne_version(), verdicts() (+9 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.08
Nodes (31): variation_normale(), signataire_conforme(), dossier_windows(), _carte_reglee(), charge(), mesure(), test_adresse_de_l_editeur(), test_baisse_anormale_du_score() (+23 more)

### Community 43 - "test_accueil.py"
Cohesion: 0.07
Nodes (36): carte_pour(), actif(), appliquer(), duree_estimee(), duree_revalidation(), etat(), _heures(), lire() (+28 more)

### Community 44 - "_label"
Cohesion: 0.08
Nodes (5): BarreBas, _bouton(), _carte_mode(), _label(), PetitI

### Community 45 - "Reglage"
Cohesion: 0.04
Nodes (37): Reglage, _aussi_pousse(), avancee_recherche(), _avec_marges(), etapes_trouvees(), origine_de(), retenu(), EtapeTrouvee (+29 more)

### Community 46 - "Tests des outils réels"
Cohesion: 0.05
Nodes (82): analyser_presentmon(), arguments_presentmon(), ImagesParSeconde, score_blender(), type_appareil(), furmark_a_deux(), fabrique(), test_blender_sans_fichier_de_sortie() (+74 more)

### Community 47 - "tr"
Cohesion: 0.09
Nodes (9): _chiffres(), afficher(), fini(), seconde(), texte_communaute(), PageVentilateurs, tr(), Resume (+1 more)

### Community 48 - "Verrou unique"
Cohesion: 0.10
Nodes (21): rechercher(), concerne(), Effacement, _bloquer(), occupe(), Verrou, Une seule recherche ou écriture à la fois, choix() (+13 more)

### Community 49 - "StrategieAmd"
Cohesion: 0.17
Nodes (5): StrategieAmd, test(), test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit()

### Community 50 - "reprise_auto.py"
Cohesion: 0.15
Nodes (12): commande_gpu_tuner(), commande_relance(), compter_reprise(), creer_tache(), lire_accord(), noter_redemarrage(), redemarrage_note(), retirer_accord() (+4 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "Choix de la carte"
Cohesion: 0.11
Nodes (11): choisir_carte(), cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos(), muette(), ouvrir() (+3 more)

### Community 54 - "securite/ventilateurs.py"
Cohesion: 0.06
Nodes (39): main(), arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer(), motif_arret() (+31 more)

### Community 55 - "test_limite_puissance_fixe.py"
Cohesion: 0.19
Nodes (10): carte_bios(), gagne(), test_autres_modes_jamais_concernes(), test_bios_qui_laisse_monter_un_peu(), test_bios_qui_ne_laisse_pas_monter(), test_carte_deja_au_maximum(), test_limite_basse_qui_freine_meme_la_charge_legere(), test_reprise_apres_un_refus() (+2 more)

### Community 56 - "Tester mon PC"
Cohesion: 0.06
Nodes (11): lire_nvml(), tests_pc(), FauxNvml, test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak() (+3 more)

### Community 57 - "systeme"
Cohesion: 0.10
Nodes (21): LASTINPUTINFO, SYSTEM_POWER_STATUS, test_arret_anormal_plus_ancien_que_le_reglage_ignore(), test_evenements_relus_une_fois_si_powershell_ne_repond_pas(), Kernel32, Shell32, _struct(), systeme() (+13 more)

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "tache_demarrage.py"
Cohesion: 0.23
Nodes (7): planifier(), script_batterie(), commande(), creer_tache(), creer_tache_ventilateurs(), supprimer_tache_ventilateurs(), test_tache_lance_l_interface_sans_terminal()

### Community 60 - "Groupe"
Cohesion: 0.08
Nodes (14): commande_reelle(), Groupe, LIMITES, portable(), test_fonctions_de_windows(), __init__(), test_consignes_donnees_a_windows(), _fonction() (+6 more)

### Community 61 - "cli.py"
Cohesion: 0.05
Nodes (40): chemin_lisible(), afficher(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_desinstallation(), cmd_diagnostic(), cmd_diagnostic_amd() (+32 more)

### Community 62 - "en_html"
Cohesion: 0.27
Nodes (10): anonymiser(), nettoyer(), en_html(), historique(), tableau(), tableau_mesures(), tableau_reglages(), valeur() (+2 more)

### Community 63 - "adlx_simule.py"
Cohesion: 0.15
Nodes (6): ADLX_GPU_TYPE, _Base, ManualVRAMTuning2, MetriquesPrisesEnCharge, appel(), PerformanceMonitoringServices

### Community 64 - "creer_carte"
Cohesion: 0.06
Nodes (41): creer_carte(), chercher(), reprendre(), test_carte_muette_pour_de_bon(), test_erreur_imprevue_reprise_sans_tourner_en_rond(), test_outil_ferme_par_windows_pendant_la_pause(), test_pause_automatique_expliquee(), test_pause_pendant_la_validation_longue() (+33 more)

### Community 65 - "Lecture du journal"
Cohesion: 0.10
Nodes (11): ContenuJournal, _entier(), _nombre(), _reference(), _reglage(), _serialiser(), _texte(), _utilisable() (+3 more)

### Community 67 - "optimiser_ventilateurs.py"
Cohesion: 0.06
Nodes (25): Temperatures, suite(), _fin_de_charge(), _frequence(), _score(), _temperature(), TestsVentilateurs, courbe_pour() (+17 more)

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.07
Nodes (32): ErreurPilote, pilote_pour(), GardeVentilateurs, RefusReglage, arretes(), au_demarrage(), _bonne_carte(), choisir() (+24 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.13
Nodes (3): ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.10
Nodes (6): FenetreMiseAJour, _Fil, mettre_a_jour(), beta_a_proposer(), Version, test_nouvelle_version()

### Community 72 - "SystemServices"
Cohesion: 0.16
Nodes (4): _MonitoringMulti, _ServicesMulti, appel(), SystemServices

### Community 73 - "Contrôle des traductions"
Cohesion: 0.13
Nodes (15): lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture(), _fichiers() (+7 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "test_puces_integrees.py"
Cohesion: 0.16
Nodes (9): separer(), instance(), suivi(), test_compteurs_separes_par_puce(), test_disque_plein_la_case_dit_vrai(), test_jeu_ouvert_sur_la_puce(), test_jeu_passe_sur_la_puce_pendant_le_test_long(), test_jeu_sur_la_puce_ecarte_avec_la_bonne_raison() (+1 more)

### Community 76 - "lire_ticket()"
Cohesion: 0.07
Nodes (27): _champs(), depart(), lire(), lire_page(), lire_ticket(), nom_carte(), _nombre(), Partage (+19 more)

### Community 77 - "SystemeWindows"
Cohesion: 0.10
Nodes (11): LecteurPdh, nom_processus_windows(), correspondants(), diagnostic_systeme(), processus_ouverts(), SystemeWindows, fabrique(), test_logiciels_de_reglage_et_acces_a_distance() (+3 more)

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 79 - "lire_json"
Cohesion: 0.17
Nodes (6): lire_json(), _refuser(), charger_pilote(), ouvrir_pilote(), garder(), test_fichier_temporaire_retire_si_le_disque_est_plein()

### Community 80 - "test_cas_limites_surveillant.py"
Cohesion: 0.13
Nodes (9): lien(), Processus, test_battement(), test_demarrage_du_surveillant(), test_fin_de_la_recherche(), test_signal_efface_ou_illisible(), test_surveillant_impossible_a_lancer(), test_surveillant_qui_ne_demarre_pas() (+1 more)

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.15
Nodes (20): app(), attendre(), fenetre(), installe(), lu(), ouvrir(), test_a_jour_ou_hors_ligne(), test_autre_carte_ou_profil_abime_rien_n_est_repris() (+12 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.10
Nodes (18): images_par_seconde_stk(), fabrique_jeu(), fabrique(), ecrire(), jeu(), rapport(), test_ancien_rapport_jamais_relu(), test_au_moins_une_course() (+10 more)

### Community 83 - "complete"
Cohesion: 0.18
Nodes (8): complete(), executer_reel(), test_aucune_commande_de_windows_sans_chemin_complet(), test_programmes_de_windows_par_leur_chemin_complet(), lancee(), test_programmes_de_windows_trouves(), test_tache_planifiee(), executer()

### Community 84 - "conseiller.py"
Cohesion: 0.12
Nodes (7): ConseillerIA, ConseillerOllama, ouvreur_local(), _SansRedirection, test_ia_ignore_le_mandataire(), test_ia_en_ligne_refusee(), test_ollama_absent_ne_bloque_pas()

### Community 86 - "test_recherche_arretee.py"
Cohesion: 0.12
Nodes (12): arret(), au_verdict(), sur_session(), piege(), faire(), test_fenetre_arret_au_milieu(), test_journal_de_la_v0_1_0(), test_pilote_mis_a_jour_pendant_une_pause() (+4 more)

### Community 87 - "test_onglet_ventilateurs.py"
Cohesion: 0.14
Nodes (9): attendre(), CarteLente, faire_les_tests(), test_arreter_les_tests(), test_autre_reglage_applique_depuis_les_tests(), test_courbe_a_la_souris_et_au_clavier(), test_fenetre_fermee_ou_windows_qui_s_eteint(), test_outils_introuvables_dit() (+1 more)

### Community 88 - "StrategieNvidia"
Cohesion: 0.10
Nodes (10): arrondir_bas(), StrategieNvidia, tient(), tient(), test_memoire_comparee_au_coeur_d_origine_avec_la_puissance_du_mode(), test_mode_1_garde_tel_quel(), test_mode_2_trop_de_watts_limite_basse_du_pilote(), test_mode_3_frequence_d_origine_gardee() (+2 more)

### Community 90 - "restaurer()"
Cohesion: 0.11
Nodes (20): _alerter(), _ecrire_atomique(), ecrire_materiel(), fermer_pilote(), lire_temperature(), restaurer(), Silence, surveiller() (+12 more)

### Community 91 - "LienGardien"
Cohesion: 0.07
Nodes (19): _veilleur(), gardien(), EssaisEnCours, GardienPerdu, lancer_detache(), LienGardien, Soufflerie, battement() (+11 more)

### Community 92 - "test_compteurs_gpu.py"
Cohesion: 0.09
Nodes (19): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, Releve, SuiviGpu, suivi_avec(), test_charge_faible_ou_breve_ignoree() (+11 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.18
Nodes (12): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+4 more)

### Community 94 - "charger"
Cohesion: 0.15
Nodes (10): charger(), main(), verifier(), test_manifeste_verifie_au_chargement(), test_installation_par_defaut_sans_etape_a_la_main(), test_manifeste_du_depot_valide(), test_memtest_vulkan_sans_etape_a_la_main(), test_motif_du_vrai_manifeste_trouve_le_fichier_windows() (+2 more)

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 96 - "script_evenements"
Cohesion: 0.40
Nodes (3): analyser_evenements(), script_evenements(), test_evenements_formes_de_sortie()

### Community 98 - "PanneauEcrans"
Cohesion: 0.17
Nodes (3): _isole(), noms_ecrans(), PanneauEcrans

### Community 99 - "PointsVentilateurs"
Cohesion: 0.15
Nodes (3): PointsVentilateurs, verifier_jeton(), test_jeton_fabrique_a_la_main_refuse()

### Community 100 - "test_essai_outils.py"
Cohesion: 0.14
Nodes (13): _afficher(), _banc(), CheminsOutils, exe(), lancer(), rtx50(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2() (+5 more)

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.14
Nodes (4): Fenetres, RECT, test_fenetres_de_windows(), texte()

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
Cohesion: 0.13
Nodes (12): _controle(), _date(), _environnement(), ErreurInstallation, installer(), lire_versions(), numero(), plus_recentes() (+4 more)

### Community 107 - "Options"
Cohesion: 0.04
Nodes (47): Options, Duree, test_carte_vraiment_perdue_arrete_la_recherche(), test_etapes_annoncees_et_duree_totale(), test_portable_debranche_pendant_la_recherche(), test_rien_de_valide_est_explique(), test_veille_bloquee_pendant_la_recherche_seulement(), duree_de() (+39 more)

### Community 108 - "ResultatMode"
Cohesion: 0.10
Nodes (11): ResultatMode, _signe(), texte_gains(), test_gains_en_mots_simples(), poser_resultat(), resultat(), test_bruit_annonce_selon_les_watts(), test_disque_plein_au_moment_de_noter_le_reglage() (+3 more)

### Community 109 - "test_depot.py"
Cohesion: 0.13
Nodes (8): hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste(), test_installateur_et_programmes_compiles(), test_le_verificateur_lit_aussi_le_programme_en_rust(), test_programme_des_ventilateurs_livre()

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 113 - "test_ecran_des_tests.py"
Cohesion: 0.22
Nodes (9): ouvrir(), test_choix_garde_et_ecran_debranche(), test_debranche_au_moment_du_clic(), test_disque_plein(), test_menu_des_ecrans(), test_menu_sur_l_ecran_de_recherche(), test_noms_des_ecrans(), test_pas_de_menu_sans_ecran_lu() (+1 more)

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "PiloteGPU"
Cohesion: 0.09
Nodes (11): PiloteGPU, Capacites, hacher_identifiant(), Ventilateurs, _Jeton, _nouveau_jeton(), origine_notee(), origine_relue() (+3 more)

### Community 116 - "telecharger"
Cohesion: 0.20
Nodes (4): nettoyer(), telecharger(), Telechargeur, test_installateur_verifie_avant_d_etre_garde()

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - "test_amd_reel.py"
Cohesion: 0.09
Nodes (28): ErreurAdlx, AdlxSimule, Courbe, points_pour(), ecart(), fermee(), preparer(), puce_ryzen() (+20 more)

### Community 120 - "test_processus_vivant_sous_windows()"
Cohesion: 0.16
Nodes (7): _importer_adlx(), _importer_nvml(), processus_vivant(), _vivant_windows(), test_processus_vivant(), test_processus_vivant_sous_windows(), test_processus_vivant_sous_windows_sans_os_kill()

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.27
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 124 - "LienSurveillant"
Cohesion: 0.22
Nodes (3): LienSurveillant, test_processus_du_surveillant_pour_de_vrai(), test_fin_normale_seulement_si_origine_remise()

### Community 125 - "test_cas_limites_nvidia.py"
Cohesion: 0.08
Nodes (25): NVMLError, garde_de(), refuse(), appel(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres() (+17 more)

### Community 126 - "Installateur"
Cohesion: 0.36
Nodes (3): Installateur, installateur(), test_menage_apres_une_mise_a_jour()

### Community 127 - "ChoixImpossible"
Cohesion: 0.48
Nodes (4): texte_carte_inaccessible(), ChoixImpossible, test_textes_carte_inaccessible(), test_erreur_imprevue_notee_et_montree()

### Community 128 - "resultats.py"
Cohesion: 0.06
Nodes (43): ecrire_json(), InfoGPU, appliquer_personnalise(), au_demarrage(), carte_id(), _chemin(), clore_interruption(), _ecrire() (+35 more)

### Community 129 - "Path"
Cohesion: 0.15
Nodes (9): betas_voulues(), dossier_installe(), fenetre_affichee(), garder_betas(), ouvrir_nouvelle(), signaler_fenetre(), test_betas_dans_l_onglet_options(), test_betas_par_defaut_et_choix_abime() (+1 more)

### Community 130 - "Placeur"
Cohesion: 0.23
Nodes (5): Placeur, _suivre(), lancer(), test_l_utilisateur_peut_la_remettre_ailleurs(), test_seulement_les_nouvelles_fenetres_de_l_outil()

### Community 131 - "ecrire_signal"
Cohesion: 0.12
Nodes (15): ecrire_signal(), alerte(), test_dix_secondes_de_silence(), scenario(), test_fige_une_seule_remise_puis_de_nouveau_surveille(), scenario(), test_limite_de_temperature(), scenario() (+7 more)

### Community 132 - "essai_nvml.py"
Cohesion: 0.67
Nodes (3): ecrire(), lire(), main()

### Community 133 - "fenetres"
Cohesion: 0.13
Nodes (10): _CarteVide, fenetres(), mesurer_ventilateurs(), _mise_a_jour(), ouvrir_boite(), montrer(), preparer(), rechercher() (+2 more)

### Community 134 - "Disque"
Cohesion: 0.16
Nodes (7): Disque, disque(), test_disque_plein_pendant_une_recherche(), chercher(), test_fenetre_carte_muette(), test_fenetre_disque_plein(), verifier()

### Community 135 - "a_proposer"
Cohesion: 0.33
Nodes (6): a_proposer(), proposee(), test_adresse_etrangere_refusee(), test_empreinte_taille_et_date_de_github(), test_plus_recente(), version()

### Community 136 - "pause_au_test"
Cohesion: 0.29
Nodes (3): pause_au_test(), sur_session(), sur_session()

### Community 137 - "Plage"
Cohesion: 0.08
Nodes (23): choix_propose(), valeurs_choisies(), Plage, PARAM(), Bornes, bornes_application(), bornes_personnalisees(), calculer_bornes() (+15 more)

### Community 139 - "Reference"
Cohesion: 0.11
Nodes (11): Reference, session(), test_carte_muette_a_l_ouverture_jamais_prise_pour_une_carte_verrouillee(), test_releves_trop_rares_ou_long_silence_refuses(), test_signal_de_vie_pendant_une_lecture_lente_de_windows(), test_un_a_coup_isole_est_tolere(), scene(), creer() (+3 more)

### Community 141 - "CapteursMuets"
Cohesion: 0.09
Nodes (20): CapteursMuets, ArretSecurite, CapteursPerdus, lire(), essai_muet(), capteurs(), test_type_de_l_erreur(), test_capteurs_muets_cinq_secondes() (+12 more)

### Community 142 - "test_extinction.py"
Cohesion: 0.13
Nodes (12): demandee(), eteindre(), reprendre_fin(), test_extinction_annulee_ou_refusee(), app(), bouton(), finir(), test_annulee_ou_refusee() (+4 more)

### Community 143 - "ResultatEssai"
Cohesion: 0.07
Nodes (19): ResultatEssai, resultats_connus(), test_echec_meme_sans_baisser_la_tension(), essai(), AvecMemoire, fin_avec_memoire(), essai(), fin_de_recherche() (+11 more)

### Community 146 - ".__init__()"
Cohesion: 0.17
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 150 - ".executer_charge"
Cohesion: 0.07
Nodes (6): Diagnostic, JeuAilleurs, OutilEnPanne, Systeme, test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge()

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 155 - "etapes_courtes"
Cohesion: 0.09
Nodes (7): CaseReglage, etapes_courtes(), pourcent(), ouvrir(), saisir_dans_la_fenetre(), test_fenetre_overclocking_bornee(), test_fenetre_undervolting_nvidia()

### Community 158 - "subprocess"
Cohesion: 0.17
Nodes (5): _codage_console(), executer_systeme(), lecture_seule(), main(), refus()

### Community 162 - "test_commandes_rares.py"
Cohesion: 0.12
Nodes (11): clavier(), en_pause(), piege(), test_desinstallation_dit_ce_qui_s_est_passe(), test_desinstallation_la_vraie_carte_compte(), test_partir_des_reglages_d_usine(), test_reprise_demandee_au_clavier(), test_restaurer() (+3 more)

### Community 164 - "garde_materiel.py"
Cohesion: 0.50
Nodes (3): decision(), main(), Jamais de vrai matériel depuis Claude

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 167 - "parametrize"
Cohesion: 0.15
Nodes (5): test_bonne_carte_surveillee(), test_logiciel_disparu_on_insiste(), test_remise_retentee_cinq_fois(), test_texte_de_l_alerte(), test_un_seul_tour_tres_long_ne_suffit_pas()

### Community 168 - "diagnostic_amd"
Cohesion: 0.33
Nodes (4): _carte(), diagnostic_amd(), _lire(), ouvrir_adlx()

### Community 170 - "test_surveillant_demarrage.py"
Cohesion: 0.12
Nodes (19): Pannes, decider(), DecisionDemarrage, executer_tache(), sans_pilote(), test_decision_sans_profil_valide(), test_meme_carte_sans_la_version_du_pilote(), test_autre_carte_du_meme_modele_pas_de_reapplication() (+11 more)

### Community 177 - "test_undervolting_mode1.py"
Cohesion: 0.07
Nodes (36): app(), chercher(), test_jeu_verifie_puis_joue_pendant_le_test_long(), test_mode_3_finit_par_trouver(), test_mode_3_sans_perte_trouve_ou_dit_pourquoi(), test_raison_montree_pour_une_ancienne_recherche(), raison(), test_reculs_qui_doublent() (+28 more)

### Community 192 - "28 langues"
Cohesion: 0.29
Nodes (6): Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, 28 langues

### Community 194 - "lecteur_pour_carte_unique"
Cohesion: 0.15
Nodes (5): lire_tension_nvapi(), lecteur_pour_carte_unique(), LecteurTensionNvapi, FauxLecteur, test_tension_seulement_avec_une_seule_carte_nvidia()

### Community 195 - "test_sortie_affichee.py"
Cohesion: 0.24
Nodes (3): _Fermee, test_ecran_incapable_la_copie_continue(), test_fenetre_rouverte_par_une_mise_a_jour()

### Community 196 - "rechercher_en_simulation"
Cohesion: 0.04
Nodes (43): lire_journal(), rechercher_en_simulation(), test_carte_muette_pendant_un_essai(), test_plantages_du_pilote_sans_perdre_la_recherche(), test_kill_9_pendant_la_recherche(), etat_carte(), _info(), MortDuProcessus (+35 more)

### Community 201 - "Conducteur et gardien en Rust"
Cohesion: 0.25
Nodes (5): Écritures seulement par la garde, Publication automatique des démos, Temps virtuel en simulation, Texte de la page d'une démo, Texte de la page d'une vraie version

### Community 202 - "Strategie"
Cohesion: 0.06
Nodes (10): Strategie, test(), strategie_pour(), Projet « vibe codé », testé sur RTX 5070 seulement, AMD jamais testé, Les trois modes de recherche, Vibe-coded, tested only on an RTX 5070, AMD never tested, Three search modes, Mode 2 : overclocking + undervolting (+2 more)

### Community 203 - "test_chasse_interface.py"
Cohesion: 0.08
Nodes (21): _age(), app(), attendre(), fenetre(), interrompre(), observateur(), ProcessusTue, test_age_du_reglage() (+13 more)

### Community 206 - "test_recherche_avec_ia_absurde"
Cohesion: 0.17
Nodes (7): analyser_valeur(), ConseillerScripte, test_analyse_stricte(), test_analyse_valide(), test_ia_muette_le_moteur_continue(), test_ia_utile_utilisee_dans_les_bornes(), test_recherche_avec_ia_absurde()

### Community 207 - "test_ecran_change_pendant_un_test"
Cohesion: 0.22
Nodes (4): attendre(), Processus, test_ecran_change_pendant_un_test(), test_lanceur_deplace_puis_s_arrete_avec_l_outil()

### Community 212 - "SurveillantAbsent"
Cohesion: 0.25
Nodes (5): SurveillantAbsent, test_surveillant_absent_rien_n_est_programme(), demarrer(), test_pas_de_surveillant_pas_de_recherche(), absent()

### Community 215 - "Processus"
Cohesion: 0.18
Nodes (3): sur_ecran(), Processus, test_ecran_change_pendant_un_test()

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2063 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **51 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Mode` connect `Mode` to `materiel.py`, `test_cas_limites_moteur.py`, `SystemeSimule`, `Verdicts et critères`, `Session`, `CarteReelle`, `test_optimiser_ventilateurs.py`, `lire_journal`, `Avancée gardée et arrêts`, `Recherche sur vraie carte`, `FenetreAccueil`, `Navigateurs`, `Interface matérielle et garde`, `accueil.py`, `Pilote NVIDIA (NVML)`, `modeles.py`, `test_cas_limites_strategies.py`, `Interface technique`, `Cartes de la fenêtre`, `_rechercher`, `analyser`, `Tests limites généraux`, `test_accueil.py`, `_label`, `Reglage`, `Tests des outils réels`, `tr`, `Verrou unique`, `StrategieAmd`, `securite/ventilateurs.py`, `test_limite_puissance_fixe.py`, `cli.py`, `creer_carte`, `lire_ticket()`, `test_mise_a_jour.py`, `test_recherche_arretee.py`, `StrategieNvidia`, `Options`, `ResultatMode`, `test_ecran_des_tests.py`, `PiloteGPU`, `test_amd_reel.py`, `resultats.py`, `fenetres`, `Disque`, `Plage`, `Reference`, `CapteursMuets`, `test_extinction.py`, `etapes_courtes`, `subprocess`, `test_commandes_rares.py`, `test_surveillant_demarrage.py`, `test_undervolting_mode1.py`, `rechercher_en_simulation`, `test_chasse_interface.py`, `test_recherche_avec_ia_absurde`?**
  _High betweenness centrality (0.077) - this node is a cross-community bridge._
- **Are the 256 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 256 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `materiel.py` be split into smaller, more focused modules?**
  _Cohesion score 0.03189174486604107 - nodes in this community are weakly interconnected._
- **Why does `tr()` connect `tr` to `materiel.py`, `test_cas_limites_moteur.py`, `Outils de test réels`, `Any`, `Verdicts et critères`, `Session`, `CarteReelle`, `test_optimiser_ventilateurs.py`, `FenetreAccueil`, `Navigateurs`, `accueil.py`, `Mode`, `Installation automatique des outils`, `Pilote NVIDIA (NVML)`, `modeles.py`, `test_cas_limites_strategies.py`, `Interface technique`, `_rechercher`, `test_accueil.py`, `_label`, `Verrou unique`, `StrategieAmd`, `securite/ventilateurs.py`, `cli.py`, `en_html`, `PanneauBetas`, `optimiser_ventilateurs.py`, `Garde des ventilateurs`, `Mises à jour`, `test_onglet_ventilateurs.py`, `StrategieNvidia`, `restaurer()`, `PanneauEcrans`, `ResultatMode`, `Any`, `PiloteGPU`, `LienSurveillant`, `ChoixImpossible`, `resultats.py`, `fenetres`, `.executer_charge`, `vram_fabricant`, `etapes_courtes`, `Strategie`?**
  _High betweenness centrality (0.055) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_cas_limites_moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.03502760327431944 - nodes in this community are weakly interconnected._