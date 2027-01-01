# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 269 files · ~593,957 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 38 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6431 nodes · 20494 edges · 225 communities (167 shown, 58 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2656 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `226e6b1f`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- moteur.py
- test_cas_limites_moteur.py
- Outils de test réels
- Any
- Options
- test_reprise_auto.py
- Verdict
- Session
- Materiel
- test_optimiser_ventilateurs.py
- systeme
- lire_journal
- preparer
- fenetres
- PiloteAdlx
- pawnio.py
- test_navigateurs.py
- PiloteGPU
- Choix
- Imitation de NVML
- resultats.py
- Mode
- adlx_simule.py
- .__init__
- Installation automatique des outils
- Conducteur des ventilateurs (Rust)
- Pilote NVIDIA (NVML)
- test_cas_limites_resultats.py
- Ventilateurs : accès Windows (Rust)
- SPEC.md
- Ventilateurs : fichiers et lancement (Rust)
- Tests d'installation
- StrategieNvidia
- Gestionnaire d'outils
- Carte et garde des ventilateurs (Rust)
- Téléchargements HTTPS
- Interface technique
- carte.py
- Gardien des ventilateurs (Rust)
- Cartes de la fenêtre
- materiel.py
- test_compteurs_gpu.py
- Tests limites généraux
- .__init__
- _label
- Strategie
- Tests des outils réels
- CapteursMuets
- Verrou unique
- StrategieAmd
- reprise_auto.py
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- contextlib
- choisir
- test_pawnio.py
- tr
- diagnostic_systeme
- Publication GitHub
- CarteSimulee
- Groupe
- test_cas_limites_surveillant.py
- phrases
- test_cas_limites_outils.py
- ADLX_RESULT
- Lecture du journal
- Navigateurs
- TestsVentilateurs
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- test_amd_reel.py
- Contrôle des traductions
- Contrôles GitHub
- Reference
- lire_ticket()
- test_onglet_ventilateurs.py
- steps
- BarreBas
- redemarrer
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- PointsVentilateurs
- test_navigateurs_regles_puis_remis
- test_liaison_adlx.py
- _vraie_carte
- lire_nvml
- Reglage
- EditeurCourbe
- restaurer()
- LienGardien
- windows.py
- puces_integrees.py
- charger
- nvml.rs
- FauxProcessus
- CarteEssai
- PanneauEcrans
- _lu
- Temps
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- PageVentilateurs
- mise_a_jour.py
- creer_carte
- ._lignes_reglage
- test_depot.py
- attributes
- CarteReelle
- test_essai_outils.py
- PanneauPointChaud
- attributes (carte_validee.yml)
- test_cas_limites_strategies.py
- Telechargeur
- traduction.yml
- .choisir_ventilateurs
- en_pleine_recherche
- nvidia.py
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- verifier_jeton
- test_cas_limites_nvidia.py
- ._passage
- test_fenetre_deplacee_sur_l_ecran_choisi
- resultats.py
- decompresser
- Ecran
- pause_au_test
- test_ventilateurs.py
- test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage
- Disque
- SystemServices
- Principal
- saisir_dans_la_fenetre
- m
- test_charges_par_mode.py
- separer
- test_tests_pc.py
- test_extinction.py
- json
- conseiller.py
- Verrouille
- .__init__()
- FausseDxcore
- test_une_panne_n_empeche_jamais_un_test
- .__init__
- Systeme
- sur_ecran
- noter
- essai_installateur.ps1
- Bureau
- Mode 1 : overclocking
- FauxInstallateur
- test_ecran_des_tests.py
- attendre
- _Reponse
- FauxRegistre
- FauxKernel32
- main
- Acces<C, F>
- _Redirections
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- conftest.py
- test_processus_vivant_sous_windows
- diagnostic_amd
- position
- parametrize
- test_uv_origine_remesuree.py
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- Un seul point d'écriture des réglages
- Metriques
- Conducteur et gardien en Rust
- LecteurTensionNvapi
- .identifier
- etat_carte
- FenetreAccueil
- FauxLecteur
- reprendre
- test_diagnostic_reel_lecture_seule_sans_phrase
- test_kill_9_pendant_la_recherche
- test_pas_de_surveillant_pas_de_recherche
- modeles.py
- fin_de_recherche
- fenetre
- ArretBrutal
- Outils de test retenus
- MortDuProcessus
- cli.py
- Kernel32Simule
- amd_adlx.py
- ResultatEssai
- Critères de non concluant
- ListeLangues
- garde_materiel.py
- PanneauBetas
- test_reglage_retrouve_apres_reinstallation
- pilote_avec
- Menu « Options » du mode 1 (cœur, mémoire, undervolting)
- clavier
- dossier_systeme
- test_phrase_impossible_a_taper
- test_logiciel_ouvert_connu_de_l_installateur
- test_tests_pc.py

## God Nodes (most connected - your core abstractions)
1. `Mode` - 348 edges
2. `tr()` - 230 edges
3. `creer_carte()` - 224 edges
4. `Reglage` - 219 edges
5. `Options` - 184 edges
6. `rechercher_en_simulation()` - 172 edges
7. `pilote_pour()` - 164 edges
8. `Duree` - 152 edges
9. `FenetreAccueil` - 152 edges
10. `Session` - 136 edges

## Surprising Connections (you probably didn't know these)
- `Journal` --implements--> `Journal écrit avant application`  [INFERRED]
  gpu_tuner/journal.py → SPEC.md
- `Regulateur` --implements--> `Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C)`  [INFERRED]
  gpu_tuner/ventilation.py → SPEC.md
- `PiloteAdlx` --implements--> `Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner`  [INFERRED]
  gpu_tuner/materiel/amd_adlx.py → SPEC.md
- `Garde` --implements--> `Un seul point d'écriture des réglages`  [INFERRED]
  gpu_tuner/securite/garde.py → SPEC.md
- `TypeCharge` --implements--> `Types de charge (lourde, légère, créneaux, score, jeu, VRAM)`  [INFERRED]
  gpu_tuner/modeles.py → SPEC.md

## Import Cycles
- 1-file cycle: `ventilateurs/src/sha256.rs -> ventilateurs/src/sha256.rs`
- 2-file cycle: `ventilateurs/src/carte.rs -> ventilateurs/src/garde.rs -> ventilateurs/src/carte.rs`
- 2-file cycle: `ventilateurs/src/garde.rs -> ventilateurs/src/simulee.rs -> ventilateurs/src/garde.rs`
- 2-file cycle: `ventilateurs/src/systeme/mod.rs -> ventilateurs/src/systeme/windows.rs -> ventilateurs/src/systeme/mod.rs`
- 2-file cycle: `ventilateurs/src/systeme/mod.rs -> ventilateurs/src/systeme/unix.rs -> ventilateurs/src/systeme/mod.rs`
- 2-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs.py -> gpu_tuner/securite/surveillant.py`
- 2-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs_amd.py -> gpu_tuner/securite/surveillant.py`
- 3-file cycle: `gpu_tuner/securite/surveillant.py -> gpu_tuner/securite/ventilateurs_amd.py -> gpu_tuner/securite/ventilateurs.py -> gpu_tuner/securite/surveillant.py`
- 3-file cycle: `ventilateurs/src/carte.rs -> ventilateurs/src/garde.rs -> ventilateurs/src/simulee.rs -> ventilateurs/src/carte.rs`

## Hyperedges (group relationships)
- **Filets de sécurité** — spec_garde_unique, spec_bornes, spec_relecture, spec_surveillant, spec_journal_avant, spec_origine_remise, spec_verrou [EXTRACTED 1.00]
- **Fin d'une recherche** — spec_marges, spec_validation_longue, spec_reculs, spec_memoire_rendue [EXTRACTED 1.00]
- **Ventilateurs** — spec_courbe_ventilateurs, spec_conducteur_gardien, spec_prereglages_80, spec_ventilateurs_amd [EXTRACTED 1.00]

## Communities (225 total, 58 thin omitted)

### Community 0 - "moteur.py"
Cohesion: 0.05
Nodes (27): ecrire_atomique(), ecrire_json(), lire_json(), _refuser(), Fin, a_traduire(), LIMITES_DE_BASE, main() (+19 more)

### Community 1 - "test_cas_limites_moteur.py"
Cohesion: 0.03
Nodes (73): conseil_restauration(), Fin, piege(), executer_piege(), lignes(), mesure(), scores(), test_arret_entre_deux_essais_rien_n_est_ecrit() (+65 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.07
Nodes (20): TypeCharge, Banc, Contexte, DescriptionOutil, OutilDeTest, OutilInutilisable, Tic, mesurer() (+12 more)

### Community 3 - "Any"
Cohesion: 0.26
Nodes (4): _Connexion, _nom(), _ok(), test_adlx_succes_explicite_seulement()

### Community 4 - "Options"
Cohesion: 0.05
Nodes (55): Options, cmd_diagnostic(), _depart_communaute(), creer_scenario(), pilote_pour(), banc_simule(), SystemeSimule, diagnostic() (+47 more)

### Community 5 - "test_reprise_auto.py"
Cohesion: 0.12
Nodes (22): analyser(), confirmer_materiel(), mode_materiel(), reprendre(), RedemarrageSimule, reprise_automatique(), test_revalidation_coupee_reprise_comme_revalidation(), test_seconde_recherche_refusee_sans_rien_toucher() (+14 more)

### Community 6 - "Verdict"
Cohesion: 0.07
Nodes (38): Jugement, juger(), empeche(), manque_un_passage(), _motif(), passages_compares(), ResultatCharge, _visees() (+30 more)

### Community 7 - "Session"
Cohesion: 0.04
Nodes (7): ArretSecurite, _max(), _moy(), PauseDemandee, Session, mesurer(), jouer()

### Community 8 - "Materiel"
Cohesion: 0.09
Nodes (12): _eteindre_apres_delai(), Materiel, reprendre_fin(), test_pc_eteint_apres_une_pause_automatique(), test_reglage_personnalise_sans_recherche_remis_au_demarrage_et_desinstalle(), Fenetre, test_extinction_annulee_ou_refusee(), WindowsAvecQuelquun (+4 more)

### Community 9 - "test_optimiser_ventilateurs.py"
Cohesion: 0.07
Nodes (32): GardePuissance, arrete(), essais_pour(), outils(), suivre_les_charges(), test_arret_demande(), test_arret_puissance_remise(), test_aucune_perte_ni_de_score_ni_de_frequence() (+24 more)

### Community 10 - "systeme"
Cohesion: 0.09
Nodes (23): correspondants(), processus_ouverts(), test_arret_anormal_plus_ancien_que_le_reglage_ignore(), test_evenements_relus_une_fois_si_powershell_ne_repond_pas(), Kernel32, Shell32, _struct(), systeme() (+15 more)

### Community 11 - "lire_journal"
Cohesion: 0.04
Nodes (55): Journal, lire_journal(), avancee_recherche(), clore_interruption(), recherche_en_pause(), attendre(), chercher(), erreur_a() (+47 more)

### Community 12 - "preparer"
Cohesion: 0.12
Nodes (27): EtatPoste, test_recherche_complete_sur_la_radeon_imitee(), test_pause_pendant_la_preparation_de_blender(), test_windows_redemarre_pendant_une_recherche(), test_carte_ou_windows_inaccessibles(), test_copie_de_l_affichage_impossible(), test_surveillant_absent_rien_n_est_programme(), demarrer() (+19 more)

### Community 13 - "fenetres"
Cohesion: 0.07
Nodes (12): choix_propose(), afficher(), fini(), seconde(), ouvrir(), a_proposer(), _CarteVide, fenetres() (+4 more)

### Community 15 - "pawnio.py"
Cohesion: 0.12
Nodes (5): executer(), installe(), Pawnio, test_aucun_test_ne_l_installe(), test_lance_sans_fenetre_et_seulement_s_il_est_intact()

### Community 16 - "test_navigateurs.py"
Cohesion: 0.19
Nodes (20): fenetre(), nav(), test_autres_reglages_du_meme_texte_gardes(), test_case_de_la_fenetre(), test_case_refusee_sans_puce(), test_choix_change_par_l_utilisateur_jamais_ecrase(), test_disque_plein(), test_mise_a_jour_l_ancienne_fenetre_ne_rend_rien() (+12 more)

### Community 17 - "PiloteGPU"
Cohesion: 0.04
Nodes (39): cmd_essai_reglages(), PiloteGPU, charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14() (+31 more)

### Community 18 - "Choix"
Cohesion: 0.08
Nodes (28): Choix, courbe_manuelle(), courbe_pour(), _decalage(), _entier(), _entre(), lire_choix(), courbe() (+20 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.07
Nodes (6): _Memoire, NvmlSimule, _Pci, _Utilisation, NvmlMuette, test_structure_et_codes_comme_la_bibliotheque()

### Community 20 - "resultats.py"
Cohesion: 0.03
Nodes (62): etapes_courtes(), resume_reglage(), texte_stables(), accoler(), active(), activer(), choix_garde(), cle_pluriel() (+54 more)

### Community 21 - "Mode"
Cohesion: 0.04
Nodes (62): ConseillerScripte, valeurs_choisies(), Marque, Mode, Plage, EtapeTrouvee, RechercheEnPause, _signe() (+54 more)

### Community 22 - "adlx_simule.py"
Cohesion: 0.08
Nodes (8): ADLX_GPU_TYPE, _Base, GPU, GPUTuningServices, ManualPowerTuning, ManualVRAMTuning2, MetriquesPrisesEnCharge, PerformanceMonitoringServices

### Community 23 - ".__init__"
Cohesion: 0.07
Nodes (32): banc(), creer(), test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), charge_simulee(), resultats(), rtx50(), test_commande_sans_confirme_ne_touche_a_rien() (+24 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.06
Nodes (40): dossier_programme(), emplacement_permis(), inclure(), OutilsIndisponibles, _premier(), preparer(), programmes_windows(), trouver() (+32 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (45): Acces, autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste() (+37 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (8): diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), test_raisons_de_bridage_avec_l_ancien_nom(), test_dans_les_capteurs_de_la_carte(), test_reouverture_impossible_puis_possible()

### Community 27 - "test_cas_limites_resultats.py"
Cohesion: 0.04
Nodes (47): _aussi_pousse(), _avec_marges(), etapes_trouvees(), origine_de(), rapport(), retenu(), watts_de(), meilleur_trouve() (+39 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "SPEC.md"
Cohesion: 0.16
Nodes (20): Arrêt involontaire transformé en pause, Résultats de la communauté par tickets GitHub, « Appliquer ce qui est déjà trouvé », « Éteindre le PC quand c'est fini », Recherche à gros pas puis dichotomie, Critères d'instabilité, Interface pour débutants, Journal écrit avant application (+12 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.05
Nodes (38): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+30 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.09
Nodes (36): Etat, test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement(), test_winget_ignore_s_il_telecharge_hors_editeur(), archive_zip(), FausseSignature (+28 more)

### Community 32 - "StrategieNvidia"
Cohesion: 0.11
Nodes (16): StrategieNvidia, tient(), mesure(), test_memoire_cherchee_ou_non(), test_memoire_comparee_au_coeur_d_origine_avec_la_puissance_du_mode(), test_memoire_qui_corrige_ses_erreurs(), test_mode_1_garde_tel_quel(), test_mode_2_trop_de_watts_avant_la_validation() (+8 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.07
Nodes (12): Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation, sha256() (+4 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (26): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+18 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.05
Nodes (39): gestionnaire_reel(), ErreurTelechargement, HorsLigne, _exiger_https(), GitHubApi, _lire(), _ouvrir(), SansWinget (+31 more)

### Community 36 - "Interface technique"
Cohesion: 0.13
Nodes (8): FenetrePrincipale, test_fermer_la_fenetre_met_la_recherche_en_pause(), app(), attendre_fin(), test_arret_d_urgence(), test_recherche_affiche_origine_demande_applique_et_journal(), test_refus_avant_de_commencer(), test_trois_modes_et_bandeau_demo()

### Community 37 - "carte.py"
Cohesion: 0.13
Nodes (14): _amd_valeurs(), c0(), creer_amd(), creer_nvidia(), grille_v(), _identite(), instable_amd(), instable_nvidia() (+6 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (36): arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais(), DEMARRAGE (+28 more)

### Community 39 - "Cartes de la fenêtre"
Cohesion: 0.12
Nodes (8): CarteDemo, test_textes_jamais_ecrases_dans_une_petite_fenetre(), test_carte_trop_ancienne_dite_avant_tout_telechargement(), test_demonstration_sans_windows(), test_graphique_pareil_en_arabe(), test_case_recherche_rapide(), test_liste_des_stables_en_direct(), test_ecran_avertissement_puis_application()

### Community 40 - "materiel.py"
Cohesion: 0.04
Nodes (52): afficher(), ecran_qt(), _afficher(), _age(), _armer_reprise(), _banc(), _carte_prete(), _chemins() (+44 more)

### Community 41 - "test_compteurs_gpu.py"
Cohesion: 0.08
Nodes (23): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, Releve, SuiviGpu, _Valeur, suivi_avec() (+15 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.07
Nodes (34): signataire_conforme(), origine_relue(), dossier_windows(), _carte_reglee(), charge(), mesure(), test_baisse_anormale_du_score(), test_decision_sans_profil_valide() (+26 more)

### Community 43 - ".__init__"
Cohesion: 0.07
Nodes (16): charger_polices(), _polices_embarquees(), taille_initiale(), theme(), test_polices_embarquees(), test_onglet_ventilateurs_de_bout_en_bout(), horloge(), ouvrir() (+8 more)

### Community 44 - "_label"
Cohesion: 0.11
Nodes (4): _bouton(), _carte_mode(), _label(), PetitI

### Community 45 - "Strategie"
Cohesion: 0.10
Nodes (7): Strategie, strategie_pour(), test_conseil_de_l_ia_verifie(), test_limite_de_puissance_des_essais(), test_limite_de_puissance_rapprochee_de_l_origine(), test_meme_chaleur(), test_tension_la_plus_basse()

### Community 46 - "Tests des outils réels"
Cohesion: 0.09
Nodes (47): test_blender_sans_fichier_de_sortie(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_arrete_a_la_seconde(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_furmark_ferme_avant_80_pour_cent(), test_journal_de_furmark_absent(), test_nombre_de_creneaux(), test_petit_gpu_du_processeur_n_arrete_pas_la_recherche() (+39 more)

### Community 47 - "CapteursMuets"
Cohesion: 0.09
Nodes (19): HorlogeVirtuelle, CapteursMuets, CapteursPerdus, lire(), capteurs(), test_type_de_l_erreur(), test_capteurs_muets_cinq_secondes(), capteurs() (+11 more)

### Community 48 - "Verrou unique"
Cohesion: 0.13
Nodes (18): rechercher(), Effacement, _bloquer(), occupe(), Verrou, Une seule recherche ou écriture à la fois, test_essais_coupes_net_puis_ventilateurs_rendus(), test_verrou_rendu_en_sortant() (+10 more)

### Community 49 - "StrategieAmd"
Cohesion: 0.20
Nodes (6): StrategieAmd, test(), test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit(), test_amd_pas_du_pilote()

### Community 50 - "reprise_auto.py"
Cohesion: 0.06
Nodes (29): _codage_console(), executer_systeme(), lancer_detache(), complete(), powershell(), commande_gpu_tuner(), commande_relance(), compter_reprise() (+21 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "contextlib"
Cohesion: 0.11
Nodes (15): texte_carte_inaccessible(), choisir_carte(), ChoixImpossible, cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos() (+7 more)

### Community 54 - "choisir"
Cohesion: 0.10
Nodes (22): cmd_desinstallation(), arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer(), motif_arret() (+14 more)

### Community 55 - "test_pawnio.py"
Cohesion: 0.07
Nodes (17): remettre_origine(), reprendre_automatique(), PawnioAbsent, PointChaud, test_remettre_l_origine_depuis_la_console(), Installateur, marque(), test_celui_de_l_utilisateur_n_est_jamais_retire() (+9 more)

### Community 56 - "tr"
Cohesion: 0.09
Nodes (5): choisir(), _vider(), vram_fabricant(), tr(), test_vraie_carte_imitee_recherche_appliquer_revenir()

### Community 57 - "diagnostic_systeme"
Cohesion: 0.12
Nodes (7): LecteurPdh, nom_processus_windows(), diagnostic_systeme(), SystemeWindows, fabrique(), test_compteurs_de_windows(), test_veille_bloquee()

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "CarteSimulee"
Cohesion: 0.09
Nodes (3): CarteSimulee, EvenementWindows, _PointChaudSimule

### Community 60 - "Groupe"
Cohesion: 0.07
Nodes (13): fermer(), Groupe, LIMITES, Processus, test_consignes_donnees_a_windows(), _fonction(), test_programmes_ouverts_par_l_outil(), __init__() (+5 more)

### Community 61 - "test_cas_limites_surveillant.py"
Cohesion: 0.05
Nodes (30): alerte(), lien(), NvmlRedemarre, Processus, Temps, temps(), test_battement(), test_bonne_carte_surveillee() (+22 more)

### Community 62 - "phrases"
Cohesion: 0.29
Nodes (9): phrases(), dernier_echec(), en_html(), historique(), tableau(), tableau_mesures(), tableau_reglages(), valeur() (+1 more)

### Community 63 - "test_cas_limites_outils.py"
Cohesion: 0.11
Nodes (21): lire_depuis(), taille(), furmark_a_deux(), fabrique(), test_controle_de_memoire_qui_n_ecrit_rien(), fabrique(), test_derniere_ligne_de_furmark_entiere(), fabrique() (+13 more)

### Community 64 - "ADLX_RESULT"
Cohesion: 0.14
Nodes (4): ADLX_RESULT, ADLXHelper, ManualGraphicsTuning2, _plage()

### Community 65 - "Lecture du journal"
Cohesion: 0.10
Nodes (11): ContenuJournal, _entier(), _nombre(), _reference(), _reglage(), _serialiser(), _texte(), _utilisable() (+3 more)

### Community 66 - "Navigateurs"
Cohesion: 0.20
Nodes (4): avec_puce(), _lire_note(), Navigateurs, remettre()

### Community 67 - "TestsVentilateurs"
Cohesion: 0.08
Nodes (13): variation_normale(), seuil_memoire(), Temperatures, muette(), suite(), ArretRecherche, PiloteChange, _fin_de_charge() (+5 more)

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.06
Nodes (27): ErreurPilote, _ecrire(), GardeVentilateurs, _Jeton, _nouveau_jeton(), RefusReglage, arretes(), _bonne_carte() (+19 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.13
Nodes (3): ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.06
Nodes (15): FenetreMiseAJour, _Fil, mettre_a_jour(), beta_a_proposer(), numero(), plus_recentes(), verifier(), Version (+7 more)

### Community 72 - "test_amd_reel.py"
Cohesion: 0.08
Nodes (24): AdlxSimule, Courbe, points_pour(), ecart(), AdlxInterdit, fermee(), pousser(), puce_ryzen() (+16 more)

### Community 73 - "Contrôle des traductions"
Cohesion: 0.14
Nodes (15): lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture(), _fichiers() (+7 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "Reference"
Cohesion: 0.31
Nodes (4): Reference, test_reference_abimee_mesuree_de_nouveau(), test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 76 - "lire_ticket()"
Cohesion: 0.07
Nodes (30): adresse_partage(), _champs(), depart(), lire(), lire_page(), lire_ticket(), nom_carte(), _nombre() (+22 more)

### Community 77 - "test_onglet_ventilateurs.py"
Cohesion: 0.11
Nodes (12): attendre(), CarteLente, session(), faire_les_tests(), test_arret_avant_le_debut(), test_arreter_les_tests(), test_autre_logiciel_ouvert(), test_autre_reglage_applique_depuis_les_tests() (+4 more)

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 80 - "redemarrer"
Cohesion: 0.15
Nodes (7): Horloge, HorlogeReelle, preparer(), Outils, HorlogeOutils, PiloteNom, redemarrer()

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.15
Nodes (21): app(), attendre(), fenetre(), installe(), lu(), ouvrir(), test_a_jour_ou_hors_ligne(), test_adresse_etrangere_refusee() (+13 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.13
Nodes (20): images_par_seconde_stk(), JeuSuperTuxKart, test_chaque_lancement_a_ses_fichiers(), test_nombre_de_courses(), test_rapport_de_course(), fabrique_jeu(), fabrique(), ecrire() (+12 more)

### Community 84 - "test_navigateurs_regles_puis_remis"
Cohesion: 0.16
Nodes (6): nom_affiche(), _programmes(), _racine(), Registre, trouver(), test_navigateurs_regles_puis_remis()

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.11
Nodes (5): cmd_diagnostic_amd(), test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours(), test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire(), test_diagnostic_amd_sans_pilote_amd(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 86 - "_vraie_carte"
Cohesion: 0.16
Nodes (8): montrer(), _montrer_erreurs(), crochet(), prevenir_avant_l_extinction(), _vraie_carte(), test_signaux_de_fin_de_windows_branches(), test_rendus_quand_le_logiciel_se_ferme(), test_une_seule_boite_d_erreur_a_la_fois()

### Community 87 - "lire_nvml"
Cohesion: 0.18
Nodes (3): lire_nvml(), FauxNvml, test_lecture_nvml_seulement_des_lectures()

### Community 88 - "Reglage"
Cohesion: 0.07
Nodes (9): Reglage, test(), tient(), marges(), test_jamais_negatif(), test_rtx5070_partie6(), test_valeurs(), test_apres_trop_de_reculs_la_courbe_n_est_plus_coupee() (+1 more)

### Community 90 - "restaurer()"
Cohesion: 0.13
Nodes (15): _alerter(), _ecrire_atomique(), ecrire_materiel(), lire_temperature(), restaurer(), Silence, surveiller(), test_surveillant_apres_un_plantage_du_pilote() (+7 more)

### Community 91 - "LienGardien"
Cohesion: 0.09
Nodes (14): gardien(), GardienPerdu, LienGardien, Soufflerie, Lien, test_amd_coupe_net_pendant_un_refroidissement(), test_gardien_absent_ou_disparu(), absent() (+6 more)

### Community 92 - "windows.py"
Cohesion: 0.06
Nodes (19): portable(), alimentation(), analyser_applications(), analyser_evenements(), batterie(), executer_reel(), LASTINPUTINFO, prevenu_en_premier() (+11 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.15
Nodes (15): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+7 more)

### Community 94 - "charger"
Cohesion: 0.13
Nodes (16): charger(), domaine_autorise(), github(), ManifesteInvalide, verifier(), test_adresse_de_l_editeur(), test_manifeste_verifie_au_chargement(), test_source_sur_github_d_un_autre_compte_refusee() (+8 more)

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 98 - "PanneauEcrans"
Cohesion: 0.16
Nodes (3): _isole(), noms_ecrans(), PanneauEcrans

### Community 99 - "_lu"
Cohesion: 0.14
Nodes (6): ErreurAdlx, _lu(), _mesure(), lue(), _plage(), test_plage_illisible_jamais_utilisee()

### Community 100 - "Temps"
Cohesion: 0.09
Nodes (16): pause(), Temps, arguments_presentmon(), banc_reel(), ChargeFurmark, _introuvable(), ScoreBlender, test_repos_sans_depasser_ni_reculer() (+8 more)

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
Cohesion: 0.21
Nodes (15): test_options_de_furmark_dans_la_vraie_aide(), lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique(), test_blender_resultat_json(), test_furmark_fichier_de_score_s_allonge_a_chaque_passage(), test_furmark_journal_dans_notre_dossier_en_charge() (+7 more)

### Community 106 - "mise_a_jour.py"
Cohesion: 0.06
Nodes (26): lire_api(), Installateur, installateur(), betas_voulues(), _controle(), _date(), dossier_installe(), _environnement() (+18 more)

### Community 107 - "creer_carte"
Cohesion: 0.02
Nodes (103): cmd_reprendre(), creer_carte(), Duree, rechercher_en_simulation(), test_ecriture_directe_refusee(), test_portable_reconnu_a_son_nom(), test_etapes_annoncees_et_duree_totale(), test_portable_debranche_pendant_la_recherche() (+95 more)

### Community 109 - "test_depot.py"
Cohesion: 0.13
Nodes (8): hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste(), test_installateur_et_programmes_compiles(), test_le_verificateur_lit_aussi_le_programme_en_rust(), test_programme_des_ventilateurs_livre()

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 111 - "CarteReelle"
Cohesion: 0.07
Nodes (8): CarteMuette, CarteReelle, TravailleurReel, TravailleurVentilateurs, radeon(), test_reglage_applique_garde_au_demarrage_puis_desinstalle(), test_la_fenetre_rouvre_vraiment_la_carte(), test_pilote_mis_a_jour_fenetre_ouverte()

### Community 112 - "test_essai_outils.py"
Cohesion: 0.19
Nodes (9): exe(), lancer(), rtx50(), test_commande_sans_confirme_ne_lance_rien(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2(), test_partie5_complete_sans_rien_ecrire(), test_partie5_outil_inutilisable_signale_et_suite() (+1 more)

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "test_cas_limites_strategies.py"
Cohesion: 0.10
Nodes (26): amd(), besoin(), limite(), mode2(), mode3(), test_amd_memoire(), test_amd_mode_1_frequence(), test_amd_mode_2_frequence_relevee_mais_plus_lente() (+18 more)

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - ".choisir_ventilateurs"
Cohesion: 0.23
Nodes (8): texte_motif(), choix(), test_autre_carte_jamais_reglee(), test_choix_refuse_pendant_une_recherche_ou_carte_muette(), test_courbe_choisie_ailleurs_jamais_ecrasee(), test_courbe_choisie_effacee_puis_remise(), test_courbe_refusee_oubliee(), test_courbe_retiree_pendant_une_recherche_puis_reposee()

### Community 119 - "en_pleine_recherche"
Cohesion: 0.16
Nodes (6): demandee(), en_pleine_recherche(), test_arret_de_windows_annule_puis_recherche_relancee(), test_pause_voulue_puis_windows_eteint(), test_reprise_programmee_aussi_sur_batterie(), WindowsQuiAttend

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.25
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 125 - "test_cas_limites_nvidia.py"
Cohesion: 0.07
Nodes (23): NVMLError, garde_de(), refuse(), appel(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres() (+15 more)

### Community 126 - "._passage"
Cohesion: 0.08
Nodes (13): analyser_presentmon(), _autre_carte(), _AutreCarte, ImagesParSeconde, JournalFurmark, meme_carte(), _nombre(), score_blender() (+5 more)

### Community 128 - "resultats.py"
Cohesion: 0.03
Nodes (85): carte_pour(), demarrage_dans(), actif(), appliquer(), appliquer_personnalise(), au_demarrage(), _chemin(), duree_estimee() (+77 more)

### Community 129 - "decompresser"
Cohesion: 0.14
Nodes (6): decompresser(), ExecuteurOutils, test_outil_reinstalle_sans_melange_avec_l_ancien(), test_programmes_decompresses_en_dernier(), test_archive_avec_des_dossiers(), test_installateur_qui_ne_rend_pas_la_main()

### Community 130 - "Ecran"
Cohesion: 0.23
Nodes (5): Placeur, _suivre(), lancer(), test_l_utilisateur_peut_la_remettre_ailleurs(), test_seulement_les_nouvelles_fenetres_de_l_outil()

### Community 131 - "pause_au_test"
Cohesion: 0.29
Nodes (3): pause_au_test(), sur_session(), sur_session()

### Community 132 - "test_ventilateurs.py"
Cohesion: 0.08
Nodes (18): Regulateur, attendre(), carte(), enfants(), Taches, test_choisir_ce_qui_ne_marche_pas_est_dit(), test_choix_abime_automatique(), test_courbe_impossible_refusee() (+10 more)

### Community 133 - "test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage"
Cohesion: 0.47
Nodes (3): OutilEnPanne, test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge()

### Community 134 - "Disque"
Cohesion: 0.19
Nodes (5): Disque, disque(), test_fenetre_carte_muette(), test_fenetre_disque_plein(), verifier()

### Community 135 - "SystemServices"
Cohesion: 0.15
Nodes (5): _MonitoringMulti, appel(), _ServicesMulti, appel(), SystemServices

### Community 136 - "Principal"
Cohesion: 0.23
Nodes (4): Principal, test_heure_du_pc_changee_pendant_une_recherche(), test_reveil_du_pc_apres_une_veille(), test_signal_de_vie_illisible()

### Community 137 - "saisir_dans_la_fenetre"
Cohesion: 0.20
Nodes (3): saisir_dans_la_fenetre(), test_fenetre_overclocking_bornee(), test_fenetre_undervolting_nvidia()

### Community 139 - "test_charges_par_mode.py"
Cohesion: 0.08
Nodes (25): test_reculs_qui_doublent(), duree_de(), session(), strategie(), test_au_moins_3_passages_a_chaque_etape(), test_mode_2_jamais_plus_lent_si_possible(), test_overclocking_garde_la_charge_lourde_entiere(), test_overclocking_validation_inchangee() (+17 more)

### Community 140 - "separer"
Cohesion: 0.40
Nodes (3): separer(), instance(), test_compteurs_separes_par_puce()

### Community 141 - "test_tests_pc.py"
Cohesion: 0.17
Nodes (3): tests_pc(), test_outils_absents_et_erreur_ne_bloquent_pas(), test_rapport_complet_et_seulement_des_lectures()

### Community 142 - "test_extinction.py"
Cohesion: 0.17
Nodes (9): eteindre(), app(), bouton(), finir(), test_annulee_ou_refusee(), test_case_absente_en_simulation(), test_cochee_compte_a_rebours_puis_extinction(), test_commande() (+1 more)

### Community 143 - "json"
Cohesion: 0.13
Nodes (16): charger_pilote(), ecrire_signal(), main(), verifier(), test_surveillant_toujours_actif_apres_une_alerte(), test_le_signal_de_vie_passe_par_l_ecriture_retentee(), carte_persistee(), lancer_surveillant() (+8 more)

### Community 144 - "conseiller.py"
Cohesion: 0.10
Nodes (10): analyser_valeur(), ConseillerIA, ConseillerOllama, ouvreur_local(), _SansRedirection, test_ia_ignore_le_mandataire(), test_analyse_stricte(), test_analyse_valide() (+2 more)

### Community 145 - "Verrouille"
Cohesion: 0.17
Nodes (5): app(), ouvrir(), faire(), piege(), Verrouille

### Community 146 - ".__init__()"
Cohesion: 0.17
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 149 - ".__init__"
Cohesion: 0.11
Nodes (8): LecteurPawnio, plausible(), _windows(), Noyau, test_acces_laisse_par_un_programme_mort(), test_la_plus_chaude_des_sondes_valables(), test_lecture_impossible(), test_pawnio_absent_ou_module_refuse()

### Community 151 - "sur_ecran"
Cohesion: 0.22
Nodes (4): attendre(), Processus, test_ecran_change_pendant_un_test(), test_lanceur_deplace_puis_s_arrete_avec_l_outil()

### Community 152 - "noter"
Cohesion: 0.23
Nodes (6): notee(), noter(), oublier(), remarque(), test_efface_quand_l_ecart_redevient_normal(), test_remarque_a_l_accueil_jusqu_a_j_ai_compris()

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 155 - "Mode 1 : overclocking"
Cohesion: 0.21
Nodes (10): Projet « vibe codé », testé sur RTX 5070 seulement, AMD jamais testé, Les trois modes de recherche, Vibe-coded, tested only on an RTX 5070, AMD never tested, Three search modes, Undervolting par décalage + plafond de fréquence, Mode 1 : overclocking, Mode 2 : overclocking + undervolting, Mode 3 : undervolting, mêmes performances (+2 more)

### Community 157 - "test_ecran_des_tests.py"
Cohesion: 0.27
Nodes (8): ouvrir(), test_debranche_au_moment_du_clic(), test_disque_plein(), test_menu_des_ecrans(), test_menu_sur_l_ecran_de_recherche(), test_noms_des_ecrans(), test_pas_de_menu_sans_ecran_lu(), test_repere_se_referme_tout_seul()

### Community 158 - "attendre"
Cohesion: 0.18
Nodes (11): attendre(), lancer_python(), pid_ecrit(), python(), test_blender_ferme_avec_son_lanceur(), test_fin_de_session_pendant_une_recherche(), test_logiciel_ouvert_vu_de_l_installateur(), test_outils_fermes_si_le_logiciel_est_tue() (+3 more)

### Community 162 - "main"
Cohesion: 0.11
Nodes (17): main(), test_amd_ancienne_expliquee(), test_carte_non_prise_en_charge_expliquee(), test_diagnostic_reel_sans_carte_explique(), test_materiel_reel_exige_la_phrase_exacte(), test_materiel_reel_restaurer_sans_phrase_ni_recherche(), test_outil_manquant_explique(), test_portable_verrouille_explique() (+9 more)

### Community 164 - "_Redirections"
Cohesion: 0.50
Nodes (3): _Redirections, test_redirections_en_https_et_sans_le_jeton(), suite()

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 166 - "conftest.py"
Cohesion: 0.29
Nodes (3): _ligne(), pawnio_jamais_lance(), pytest_terminal_summary()

### Community 167 - "test_processus_vivant_sous_windows"
Cohesion: 0.16
Nodes (7): _importer_adlx(), _importer_nvml(), processus_vivant(), _vivant_windows(), test_processus_vivant(), test_processus_vivant_sous_windows(), test_processus_vivant_sous_windows_sans_os_kill()

### Community 168 - "diagnostic_amd"
Cohesion: 0.33
Nodes (4): _carte(), diagnostic_amd(), _lire(), ouvrir_adlx()

### Community 175 - "parametrize"
Cohesion: 0.50
Nodes (3): test_desinstallation_dit_ce_qui_s_est_passe(), test_desinstallation_la_vraie_carte_compte(), test_restaurer()

### Community 177 - "test_uv_origine_remesuree.py"
Cohesion: 0.24
Nodes (9): construire(), test_rapport_sans_balise_venue_des_donnees(), test_remarque_a_la_fin_d_une_recherche(), carte_libre(), chercher(), test_autres_modes_origine_remesuree_a_la_fin(), test_meme_vitesse_et_vrai_undervolting(), test_mesure_recente_gardee() (+1 more)

### Community 191 - "Un seul point d'écriture des réglages"
Cohesion: 0.13
Nodes (14): Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, Bornes : intersection pilote, mode et nos maxima, Décalages NVIDIA par les fonctions R555+, Un seul point d'écriture des réglages (+6 more)

### Community 193 - "Conducteur et gardien en Rust"
Cohesion: 0.12
Nodes (12): Écritures seulement par la garde, Pièges non évidents du code, Publication automatique des démos, Temps virtuel en simulation, Texte de la page d'une démo, Texte de la page d'une vraie version, PuissanceLimitee, Conducteur et gardien en Rust (+4 more)

### Community 194 - "LecteurTensionNvapi"
Cohesion: 0.13
Nodes (8): lire_tension_nvapi(), LecteurTensionNvapi, LecteurNvapi, _nvapi(), Nvapi, lire(), test_la_bonne_methode_pour_chaque_carte(), test_rtx_20_a_40()

### Community 196 - "etat_carte"
Cohesion: 0.25
Nodes (6): etat_carte(), test_ctrl_c_pendant_un_essai_remet_l_origine(), test_recherche_refusee_si_le_surveillant_ne_demarre_pas(), init(), lanceur(), test_reprise_refusee_sans_terminal()

### Community 197 - "FenetreAccueil"
Cohesion: 0.08
Nodes (7): _chiffres(), FenetreAccueil, texte_communaute(), Resume, test_pas_de_case_en_demonstration(), test_cases_de_la_fenetre(), test_case_de_l_accueil()

### Community 199 - "reprendre"
Cohesion: 0.25
Nodes (3): reprendre(), test_reprise_d_une_recherche_d_une_ancienne_version(), test_reprise_d_une_recherche_des_demos_26_a_28()

### Community 203 - "modeles.py"
Cohesion: 0.04
Nodes (62): options_depuis(), c_nvmlClockOffset_t, JeuAilleurs, app(), attendre(), fenetre(), test_accueil_trois_boutons_duree_et_sans_jargon(), test_memoire_video_du_fabricant() (+54 more)

### Community 204 - "fin_de_recherche"
Cohesion: 0.10
Nodes (12): AvecMemoire, fin_avec_memoire(), essai(), fin_de_recherche(), essai(), Strategie, test_correction_mesuree_avant_la_validation(), test_memoire_innocente_rendue() (+4 more)

### Community 205 - "fenetre"
Cohesion: 0.10
Nodes (17): app(), attendre(), fenetre(), observateur(), ProcessusTue, test_age_du_reglage(), test_bouton_pendant_le_telechargement_des_outils(), test_boutons_pendant_une_recherche_dans_une_autre_fenetre() (+9 more)

### Community 206 - "ArretBrutal"
Cohesion: 0.40
Nodes (3): ArretBrutal, journal_cassant(), ecrire()

### Community 207 - "Outils de test retenus"
Cohesion: 0.22
Nodes (8): Licences des quatre outils de test, Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus, Charge de jeu SuperTuxKart, Types de charge (lourde, légère, créneaux, score, jeu, VRAM), Installation automatique des outils, Versions et empreintes figées des outils, Partie 5 : outils lancés par le logiciel

### Community 212 - "cli.py"
Cohesion: 0.03
Nodes (47): chemin_lisible(), simulation(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_diagnostic_reel(), cmd_essai_outils(), cmd_rapport() (+39 more)

### Community 214 - "amd_adlx.py"
Cohesion: 0.16
Nodes (6): essayer(), _ReglageAutomatique, Capacite, Capacites, Ventilateurs, Diagnostic

### Community 215 - "ResultatEssai"
Cohesion: 0.10
Nodes (7): ResultatEssai, test_echec_meme_sans_baisser_la_tension(), essai(), test_verdict_d_une_ancienne_version(), Essais, carte(), essai()

### Community 217 - "Critères de non concluant"
Cohesion: 0.17
Nodes (10): Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C), Navigateur utilisable pendant une recherche, Critères de non concluant, Préréglages de ventilation testés à 80 % de puissance, Puce graphique du processeur ignorée, Relecture de chaque valeur écrite, Annexe : carte AMD (jamais essayée), Partie 1 : lecture seule (+2 more)

### Community 219 - "garde_materiel.py"
Cohesion: 0.50
Nodes (3): decision(), main(), Jamais de vrai matériel depuis Claude

### Community 225 - "pilote_avec"
Cohesion: 0.25
Nodes (5): pilote_avec(), test_tension_absente_au_demarrage_expliquee(), test_tension_impossible_ignoree(), test_tension_lue_par_nvapi(), test_tension_qui_echoue_ne_rend_pas_les_capteurs_muets()

### Community 229 - "dossier_systeme"
Cohesion: 0.25
Nodes (5): dossier_systeme(), test_programmes_de_windows_par_leur_chemin_complet(), lancee(), test_application_ouverte_pendant_un_test(), test_environnement_assaini()

### Community 231 - "test_logiciel_ouvert_connu_de_l_installateur"
Cohesion: 0.40
Nodes (3): signaler_ouvert(), test_logiciel_ouvert_connu_de_l_installateur(), __init__()

### Community 232 - "test_tests_pc.py"
Cohesion: 0.13
Nodes (5): test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak(), test_resultats_dans_le_dossier_de_donnees()

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2133 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **58 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Reglage` connect `Reglage` to `moteur.py`, `test_cas_limites_moteur.py`, `Options`, `Verdict`, `Session`, `lire_journal`, `PiloteAdlx`, `PiloteGPU`, `resultats.py`, `Mode`, `.__init__`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `StrategieNvidia`, `Téléchargements HTTPS`, `materiel.py`, `Tests limites généraux`, `Strategie`, `StrategieAmd`, `Garde des ventilateurs`, `creer_carte`, `test_cas_limites_strategies.py`, `nvidia.py`, `test_cas_limites_nvidia.py`, `resultats.py`, `test_charges_par_mode.py`, `json`, `modeles.py`, `fenetre`, `cli.py`, `amd_adlx.py`, `ResultatEssai`?**
  _High betweenness centrality (0.073) - this node is a cross-community bridge._
- **Are the 259 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 259 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0483513779527559 - nodes in this community are weakly interconnected._
- **Why does `Mode` connect `Mode` to `moteur.py`, `test_cas_limites_moteur.py`, `Options`, `test_reprise_auto.py`, `Verdict`, `Session`, `Materiel`, `test_optimiser_ventilateurs.py`, `lire_journal`, `fenetres`, `test_navigateurs.py`, `PiloteGPU`, `resultats.py`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `StrategieNvidia`, `Téléchargements HTTPS`, `Interface technique`, `Cartes de la fenêtre`, `materiel.py`, `Tests limites généraux`, `.__init__`, `_label`, `Tests des outils réels`, `StrategieAmd`, `reprise_auto.py`, `tr`, `test_amd_reel.py`, `lire_ticket()`, `test_mise_a_jour.py`, `creer_carte`, `test_cas_limites_strategies.py`, `.choisir_ventilateurs`, `en_pleine_recherche`, `nvidia.py`, `resultats.py`, `test_charges_par_mode.py`, `test_extinction.py`, `json`, `test_ecran_des_tests.py`, `test_uv_origine_remesuree.py`, `FenetreAccueil`, `reprendre`, `modeles.py`, `fenetre`, `cli.py`, `ResultatEssai`?**
  _High betweenness centrality (0.068) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_cas_limites_moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.033087633087633087 - nodes in this community are weakly interconnected._