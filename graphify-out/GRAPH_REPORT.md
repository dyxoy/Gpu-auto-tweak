# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 269 files · ~592,802 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 38 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6422 nodes · 20465 edges · 217 communities (172 shown, 45 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2646 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ec5af5ce`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- cli.py
- lignes
- Outils de test réels
- Any
- Journal
- erreur_imprevue
- Verdict
- Session
- CarteReelle
- test_optimiser_ventilateurs.py
- systeme
- test_avancee_gardee.py
- Recherche sur vraie carte
- tr
- PiloteAdlx
- pawnio.py
- test_navigateurs.py
- Interface matérielle et garde
- parametrize
- Imitation de NVML
- test_langues.py
- pilote_pour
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
- ._plafond_corrige
- Gestionnaire d'outils
- Carte et garde des ventilateurs (Rust)
- Téléchargements HTTPS
- Interface technique
- mesure
- Gardien des ventilateurs (Rust)
- Cartes de la fenêtre
- materiel.py
- test_compteurs_gpu.py
- Tests limites généraux
- test_accueil.py
- _label
- Strategie
- Tests des outils réels
- Plage
- Verrou unique
- StrategieAmd
- reprise_auto.py
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- Choix de la carte
- securite/ventilateurs.py
- test_pawnio.py
- CapteursMuets
- diagnostic_systeme
- Publication GitHub
- CarteSimulee
- Groupe
- lien
- en_html
- parametrize
- creer_carte
- Lecture du journal
- .mesurer_reference
- TestsVentilateurs
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- AdlxSimule
- Contrôle des traductions
- Contrôles GitHub
- Reference
- lire_ticket()
- test_onglet_ventilateurs.py
- steps
- Travailleur
- test_cas_limites_surveillant.py
- fenetre
- test_jeu_supertuxkart.py
- ._lancer
- ConseillerOllama
- test_liaison_adlx.py
- piege
- Menu « Options » du mode 1 (cœur, mémoire, undervolting)
- Reglage
- EditeurCourbe
- restaurer()
- LienGardien
- test_systeme_windows.py
- puces_integrees.py
- charger
- nvml.rs
- banc_reel
- CarteEssai
- PanneauEcrans
- _lu
- test_essai_outils.py
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- PageVentilateurs
- Path
- creer_carte
- RechercheEnPause
- test_depot.py
- attributes
- Any
- essai
- test_sortie_affichee.py
- attributes (carte_validee.yml)
- test_cas_limites_strategies.py
- telecharger
- traduction.yml
- .choisir_ventilateurs
- fin_de_recherche
- demarrage_sans_fenetre
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- LienSurveillant
- test_cas_limites_nvidia.py
- ._passage
- Installateur
- resultats.py
- ArretSecurite
- test_ecran_des_tests.py
- ecrire_signal
- Regulateur
- activer
- Disque
- test_uv_origine_remesuree.py
- Principal
- test_reglage_personnalise.py
- surveiller
- test_charges_par_mode.py
- Nvapi
- test_tests_pc.py
- test_extinction.py
- Strategie
- ConseillerOllama
- Verrouille
- .__init__()
- FausseDxcore
- Installateur
- .__init__
- .executer_charge
- installer
- noter
- essai_installateur.ps1
- Bureau
- proposee
- FauxInstallateur
- langues_windows
- test_vrai_windows.py
- _Reponse
- Temps
- FauxKernel32
- main
- Acces<C, F>
- PointChaud
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- conftest.py
- test_processus_vivant_sous_windows
- diagnostic_amd
- lire
- test_surveillant_demarrage.py
- scores
- Mode
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- lire_json
- montrer
- nombre
- lecture_pc.py
- amd_adlx.py
- etat_carte
- ResultatMode
- serveur
- lecteur_pour_carte_unique
- mise_a_jour.py
- Texte de la page d'une démo
- Noyau
- test_amd_reel.py
- fin_avec_memoire
- ProcessusTue
- ArretBrutal
- test_raison_montree_pour_une_ancienne_recherche
- MortDuProcessus
- accueil.py
- .__init__
- LecteurNvapi
- cmd_rechercher
- Kernel32Simule
- Essais
- test_annuler_seulement_pendant_le_telechargement
- test_reglage_retrouve_apres_reinstallation

## God Nodes (most connected - your core abstractions)
1. `Mode` - 346 edges
2. `tr()` - 230 edges
3. `creer_carte()` - 224 edges
4. `Reglage` - 219 edges
5. `Options` - 181 edges
6. `rechercher_en_simulation()` - 171 edges
7. `pilote_pour()` - 164 edges
8. `FenetreAccueil` - 150 edges
9. `Duree` - 149 edges
10. `Session` - 136 edges

## Surprising Connections (you probably didn't know these)
- `PauseDemandee` --implements--> `Pause immédiate et reprise`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
- `PiloteAdlx` --implements--> `Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner`  [INFERRED]
  gpu_tuner/materiel/amd_adlx.py → SPEC.md
- `Banc` --implements--> `Types de charge (lourde, légère, créneaux, score, jeu, VRAM)`  [INFERRED]
  gpu_tuner/outils/base.py → SPEC.md
- `Garde` --implements--> `Un seul point d'écriture des réglages`  [INFERRED]
  gpu_tuner/securite/garde.py → SPEC.md
- `PiloteNvml` --implements--> `Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner`  [INFERRED]
  gpu_tuner/materiel/nvidia_nvml.py → SPEC.md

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

## Communities (217 total, 45 thin omitted)

### Community 0 - "cli.py"
Cohesion: 0.04
Nodes (22): ecrire_atomique(), a_traduire(), charger_pilote(), PARAM(), ResultatRecherche, construire(), ecrire(), exporter_anonyme() (+14 more)

### Community 1 - "lignes"
Cohesion: 0.09
Nodes (14): lignes(), test_arret_entre_deux_essais_rien_n_est_ecrit(), test_carte_a_ses_reglages_d_usine(), test_carte_deja_reglee_avant_la_recherche(), test_ce_qui_empeche_de_commencer(), test_fenetre_de_test_fermee(), test_pause_entre_deux_essais_rien_n_est_ecrit(), test_portable_debranche_avant_un_essai() (+6 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.08
Nodes (27): TypeCharge, Banc, Contexte, DescriptionOutil, Fin, OutilDeTest, Tic, decrire() (+19 more)

### Community 3 - "Any"
Cohesion: 0.13
Nodes (5): _Connexion, _nom(), _ok(), test_adlx_succes_explicite_seulement(), echec()

### Community 4 - "Journal"
Cohesion: 0.04
Nodes (57): cmd_diagnostic(), Journal, lire_journal(), conseil_restauration(), banc_simule(), recherche_en_pause(), EtatPoste, motif_evenement() (+49 more)

### Community 5 - "erreur_imprevue"
Cohesion: 0.15
Nodes (9): chemin_lisible(), erreur_imprevue(), _montrer_erreurs(), crochet(), anonymiser(), nettoyer(), test_rien_de_personnel_dans_ce_qui_est_publie(), test_erreur_impossible_a_noter() (+1 more)

### Community 6 - "Verdict"
Cohesion: 0.06
Nodes (44): Jugement, juger(), empeche(), manque_un_passage(), _motif(), passages_compares(), ResultatCharge, _visees() (+36 more)

### Community 7 - "Session"
Cohesion: 0.05
Nodes (13): Diagnostic, ResultatEssai, Session, noter_origine(), Origine remise avec insistance, Surveillant séparé, resultats_connus(), test_echec_meme_sans_baisser_la_tension() (+5 more)

### Community 8 - "CarteReelle"
Cohesion: 0.07
Nodes (20): CarteMuette, CarteReelle, prevenir_avant_l_extinction(), _vraie_carte(), radeon(), test_reglage_applique_garde_au_demarrage_puis_desinstalle(), test_pc_eteint_apres_une_pause_automatique(), test_signaux_de_fin_de_windows_branches() (+12 more)

### Community 9 - "test_optimiser_ventilateurs.py"
Cohesion: 0.06
Nodes (36): _age(), _demarrage_seul(), muette(), GardePuissance, test_age_du_reglage(), test_limite_de_puissance_remise_a_l_ouverture(), arrete(), essais_pour() (+28 more)

### Community 10 - "systeme"
Cohesion: 0.09
Nodes (18): test_arret_anormal_plus_ancien_que_le_reglage_ignore(), test_evenements_relus_une_fois_si_powershell_ne_repond_pas(), test_compteurs_absents_la_recherche_continue(), Kernel32, Shell32, _struct(), systeme(), test_activite_clavier_souris() (+10 more)

### Community 11 - "test_avancee_gardee.py"
Cohesion: 0.05
Nodes (30): app(), attendre(), chercher(), en_pleine_recherche(), erreur_a(), sur_session(), horloge(), pause_au_test() (+22 more)

### Community 12 - "Recherche sur vraie carte"
Cohesion: 0.07
Nodes (48): analyser(), confirmer_materiel(), mode_materiel(), preparer(), test_recherche_complete_sur_la_radeon_imitee(), ouvrir(), reprise_automatique(), test_pause_pendant_la_preparation_de_blender() (+40 more)

### Community 13 - "tr"
Cohesion: 0.04
Nodes (25): _chiffres(), FenetreAccueil, afficher(), fini(), seconde(), choisir(), resume_reglage(), texte_communaute() (+17 more)

### Community 15 - "pawnio.py"
Cohesion: 0.11
Nodes (5): executer(), installe(), Pawnio, test_aucun_test_ne_l_installe(), test_lance_sans_fenetre_et_seulement_s_il_est_intact()

### Community 16 - "test_navigateurs.py"
Cohesion: 0.06
Nodes (31): avec_puce(), _lire_note(), Navigateurs, nom_affiche(), _programmes(), _racine(), Registre, remettre() (+23 more)

### Community 17 - "Interface matérielle et garde"
Cohesion: 0.09
Nodes (12): cmd_essai_reglages(), PiloteGPU, charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14() (+4 more)

### Community 18 - "parametrize"
Cohesion: 0.09
Nodes (15): test_benchmark_en_boucle(), test_carte_deja_trop_chaude(), test_fin_d_un_outil(), test_frequence_visee_amd(), test_frequence_visee_nvidia(), test_limite_de_la_memoire_adaptee_a_la_carte(), test_memoire_non_demandee_jamais_ecrite(), test_outil_qui_n_avance_plus() (+7 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.05
Nodes (16): c_nvmlClockOffset_t, _Memoire, NvmlSimule, _Pci, _Utilisation, appel(), NvmlRedemarre, test_raisons_de_bridage_avec_l_ancien_nom() (+8 more)

### Community 20 - "test_langues.py"
Cohesion: 0.08
Nodes (19): forme(), tr_capitales(), francais_ensuite(), lire_isl(), lire_iss(), ouvrir(), pseudo_langue(), recherches() (+11 more)

### Community 21 - "pilote_pour"
Cohesion: 0.05
Nodes (47): creer_scenario(), pilote_pour(), Garde, RefusReglage, _restaurer_une_fois(), environnement(), session(), test_carte_muette_a_l_ouverture_jamais_prise_pour_une_carte_verrouillee() (+39 more)

### Community 22 - "adlx_simule.py"
Cohesion: 0.04
Nodes (17): ADLX_GPU_TYPE, ADLX_RESULT, ADLXHelper, _Base, GPU, GPUTuningServices, ManualGraphicsTuning2, ManualPowerTuning (+9 more)

### Community 23 - ".__init__"
Cohesion: 0.05
Nodes (44): banc(), creer(), test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), charge_simulee(), resultats(), rtx50(), test_commande_sans_confirme_ne_touche_a_rien() (+36 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.06
Nodes (32): preparer(), cmd_installer_outils(), lire_chemins_outils(), noter_chemins_outils(), FauxDetecteur, FauxGitHub, empreinte(), fabrique() (+24 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.08
Nodes (41): autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste(), Conducteur (+33 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (7): essayer(), diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), Capacite

### Community 27 - "test_cas_limites_resultats.py"
Cohesion: 0.09
Nodes (25): avancee_recherche(), etapes_trouvees(), carte(), fin(), test_bruit_annonce_selon_les_watts(), test_but_du_mode_a_la_limite(), test_heures_arrondies_a_5_minutes(), test_marge_de_la_memoire_dans_l_unite_du_pilote() (+17 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "SPEC.md"
Cohesion: 0.04
Nodes (60): Écritures seulement par la garde, Pièges non évidents du code, Temps virtuel en simulation, Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais (+52 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.08
Nodes (29): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+21 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.10
Nodes (35): Etat, test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement(), test_winget_ignore_s_il_telecharge_hors_editeur(), archive_zip(), FausseSignature (+27 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.07
Nodes (12): Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation, sha256() (+4 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.08
Nodes (29): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+21 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.05
Nodes (41): dossier_programme(), emplacement_permis(), gestionnaire_reel(), inclure(), OutilsIndisponibles, _premier(), programmes_windows(), trouver() (+33 more)

### Community 36 - "Interface technique"
Cohesion: 0.13
Nodes (8): FenetrePrincipale, test_fermer_la_fenetre_met_la_recherche_en_pause(), app(), attendre_fin(), test_arret_d_urgence(), test_recherche_affiche_origine_demande_applique_et_journal(), test_refus_avant_de_commencer(), test_trois_modes_et_bandeau_demo()

### Community 37 - "mesure"
Cohesion: 0.10
Nodes (14): mesure(), test_arreter_agit_dans_la_seconde(), capteurs(), test_carte_repond(), test_chiffres_de_la_validation_longue(), test_mesures_d_un_essai(), capteurs(), test_outil_toujours_ferme() (+6 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.05
Nodes (46): Acces, arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais() (+38 more)

### Community 39 - "Cartes de la fenêtre"
Cohesion: 0.05
Nodes (23): taille_initiale(), CarteDemo, main(), _CarteVide, mesurer_ventilateurs(), test_edition_publiee_ouvre_la_vraie_carte_sans_avertissement(), test_textes_jamais_ecrases_dans_une_petite_fenetre(), ouvrir() (+15 more)

### Community 40 - "materiel.py"
Cohesion: 0.05
Nodes (45): Horloge, HorlogeReelle, afficher(), _etape(), _afficher(), _armer_reprise(), _banc(), _carte_prete() (+37 more)

### Community 41 - "test_compteurs_gpu.py"
Cohesion: 0.07
Nodes (25): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, Releve, separer(), SuiviGpu, _Valeur (+17 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.09
Nodes (32): signataire_conforme(), _Jeton, _nouveau_jeton(), dossier_windows(), _carte_reglee(), charge(), mesure(), test_baisse_anormale_du_score() (+24 more)

### Community 43 - "test_accueil.py"
Cohesion: 0.08
Nodes (26): carte_pour(), chercher(), test_appliquer_un_resultat_malgre_une_recherche_interrompue(), test_autre_carte_jamais_appliquee(), test_duree_estimee_corrigee_par_la_mesure(), test_pilote_change_annuler_ne_touche_a_rien(), test_revalidation_seule_apres_mise_a_jour_du_pilote(), test_revalider_depuis_mes_resultats() (+18 more)

### Community 44 - "_label"
Cohesion: 0.06
Nodes (7): BarreBas, _bouton(), _carte_mode(), _label(), ListeLangues, PetitI, noter()

### Community 45 - "Strategie"
Cohesion: 0.05
Nodes (9): Strategie, Marges de sécurité, Case « Undervolting » du mode 1, test_conseil_de_l_ia_verifie(), test_limite_de_puissance_des_essais(), test_limite_de_puissance_rapprochee_de_l_origine(), test_limite_toujours_exacte(), test_meme_chaleur() (+1 more)

### Community 46 - "Tests des outils réels"
Cohesion: 0.06
Nodes (71): OutilInutilisable, furmark_a_deux(), fabrique(), test_blender_sans_fichier_de_sortie(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_arrete_a_la_seconde(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_controle_de_memoire_qui_n_ecrit_rien() (+63 more)

### Community 47 - "Plage"
Cohesion: 0.14
Nodes (11): Plage, bornes_personnalisees(), origine_notee(), origine_relue(), origine_sure(), test_origine_relue_parametre_non_reglable(), test_plafond_personnalise_jamais_au_dela_de_ce_que_la_carte_peut_atteindre(), test_frequence_maximale_sous_le_minimum_du_pilote() (+3 more)

### Community 48 - "Verrou unique"
Cohesion: 0.12
Nodes (16): rechercher(), remettre_si_libre(), Effacement, _bloquer(), occupe(), Verrou, Une seule recherche ou écriture à la fois, test_essais_coupes_net_puis_ventilateurs_rendus() (+8 more)

### Community 49 - "StrategieAmd"
Cohesion: 0.16
Nodes (7): StrategieAmd, test(), test(), test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit(), test_amd_pas_du_pilote()

### Community 50 - "reprise_auto.py"
Cohesion: 0.08
Nodes (25): commande_gpu_tuner(), commande_relance(), compter_reprise(), creer_tache(), executer_reel(), lire_accord(), noter_accord(), noter_redemarrage() (+17 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "Choix de la carte"
Cohesion: 0.16
Nodes (10): cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos(), muette(), ouvrir(), rouvrir() (+2 more)

### Community 54 - "securite/ventilateurs.py"
Cohesion: 0.06
Nodes (35): main(), arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer(), motif_arret() (+27 more)

### Community 55 - "test_pawnio.py"
Cohesion: 0.16
Nodes (11): RedemarrageSimule, executer(), marque(), test_celui_de_l_utilisateur_n_est_jamais_retire(), test_desinstallation(), test_plantage_du_pc_puis_reprise(), test_pose_puis_retire(), test_pose_refusee_ou_disque_plein() (+3 more)

### Community 56 - "CapteursMuets"
Cohesion: 0.15
Nodes (14): CapteursMuets, lire(), capteurs(), test_capteurs_muets_cinq_secondes(), capteurs(), test_carte_qui_ne_revient_pas(), muette(), test_origine_remise_avant_le_verdict() (+6 more)

### Community 57 - "diagnostic_systeme"
Cohesion: 0.16
Nodes (7): LecteurPdh, nom_processus_windows(), diagnostic_systeme(), fabrique(), test_diagnostic_systeme(), test_compteurs_de_windows(), test_veille_bloquee()

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "CarteSimulee"
Cohesion: 0.06
Nodes (16): _amd_valeurs(), c0(), CarteSimulee, creer_amd(), creer_nvidia(), EvenementWindows, grille_v(), _identite() (+8 more)

### Community 60 - "Groupe"
Cohesion: 0.09
Nodes (13): commande_reelle(), fermer(), Groupe, LIMITES, test_consignes_donnees_a_windows(), _fonction(), test_programmes_ouverts_par_l_outil(), __init__() (+5 more)

### Community 61 - "lien"
Cohesion: 0.15
Nodes (6): lien(), Processus, test_battement(), test_demarrage_du_surveillant(), test_surveillant_impossible_a_lancer(), test_surveillant_qui_ne_demarre_pas()

### Community 62 - "en_html"
Cohesion: 0.50
Nodes (7): en_html(), historique(), tableau(), tableau_mesures(), tableau_reglages(), valeur(), _v()

### Community 63 - "parametrize"
Cohesion: 0.15
Nodes (9): SignaturesWindows, complete(), test_fichier_impossible(), test_fichier_tenu_par_l_antivirus(), test_manifeste_refuse(), test_puissance_absente_ou_carte_qui_ne_repond_pas(), test_signature_lue_par_windows(), test_programmes_de_windows_trouves() (+1 more)

### Community 64 - "creer_carte"
Cohesion: 0.20
Nodes (13): lancer(), session_prete(), test_activite_utilisateur_refait_le_test(), test_capteurs_muets(), test_fonction_absente_mode_impossible_explique(), test_frequence_visee_non_atteinte(), test_pilote_qui_applique_une_autre_valeur(), test_pilote_qui_change_de_version() (+5 more)

### Community 65 - "Lecture du journal"
Cohesion: 0.10
Nodes (11): ContenuJournal, _entier(), _nombre(), _reference(), _reglage(), _serialiser(), _texte(), _utilisable() (+3 more)

### Community 66 - ".mesurer_reference"
Cohesion: 0.16
Nodes (7): variation_normale(), _max(), _moy(), mesurer(), Origine remesurée avant la mesure finale, Variation normale T, test_variation_normale()

### Community 67 - "TestsVentilateurs"
Cohesion: 0.10
Nodes (9): seuil_memoire(), Temperatures, phrases(), suite(), dernier_echec(), _temperature(), TestsVentilateurs, Températures maximales (+1 more)

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.08
Nodes (22): GardeVentilateurs, fermer_pilote(), ouvrir_pilote(), arretes(), au_demarrage(), _bonne_carte(), choisir(), commande() (+14 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.13
Nodes (3): ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.10
Nodes (9): FenetreMiseAJour, _Fil, Fin, mettre_a_jour(), a_proposer(), beta_a_proposer(), Version, _mise_a_jour() (+1 more)

### Community 72 - "AdlxSimule"
Cohesion: 0.17
Nodes (6): AdlxSimule, SansPiloteNvidia, surveille(), brancher(), test_ni_nvidia_ni_amd(), test_pilote_nvidia_muet_dit_l_erreur_nvidia()

### Community 73 - "Contrôle des traductions"
Cohesion: 0.13
Nodes (16): cle_pluriel(), lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture() (+8 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "Reference"
Cohesion: 0.23
Nodes (6): Reference, test_ce_que_note_la_reference(), capteurs(), test_reference_abimee_mesuree_de_nouveau(), test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 76 - "lire_ticket()"
Cohesion: 0.07
Nodes (27): adresse_partage(), _champs(), depart(), lire(), lire_page(), lire_ticket(), nom_carte(), _nombre() (+19 more)

### Community 77 - "test_onglet_ventilateurs.py"
Cohesion: 0.05
Nodes (39): Courbe, courbe_manuelle(), courbe_pour(), _decalage(), _entier(), _entre(), lire_choix(), courbe() (+31 more)

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 79 - "Travailleur"
Cohesion: 0.17
Nodes (5): Travailleur, noter(), SurveillantAbsent, test_pas_de_surveillant_pas_de_recherche(), absent()

### Community 80 - "test_cas_limites_surveillant.py"
Cohesion: 0.11
Nodes (14): alerte(), test_bonne_carte_surveillee(), test_dix_secondes_de_silence(), test_fige_une_seule_remise_puis_de_nouveau_surveille(), test_fin_de_la_recherche(), test_limite_de_temperature(), test_logiciel_disparu_on_insiste(), test_pret_des_le_premier_tour() (+6 more)

### Community 81 - "fenetre"
Cohesion: 0.26
Nodes (10): attendre(), fenetre(), ouvrir(), test_a_jour_ou_hors_ligne(), test_autre_carte_ou_profil_abime_rien_n_est_repris(), test_beta_jamais_proposee_en_haut_a_droite(), test_betas_dans_l_onglet_options(), test_bouton_nouvelle_version() (+2 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.16
Nodes (17): images_par_seconde_stk(), test_chaque_lancement_a_ses_fichiers(), fabrique_jeu(), fabrique(), ecrire(), jeu(), rapport(), test_ancien_rapport_jamais_relu() (+9 more)

### Community 83 - "._lancer"
Cohesion: 0.24
Nodes (6): lire_depuis(), taille(), _AutreCarte, avancement(), lire(), test_lignes_completes_seulement()

### Community 84 - "ConseillerOllama"
Cohesion: 0.12
Nodes (6): analyser_valeur(), ConseillerIA, ouvreur_local(), _SansRedirection, test_analyse_stricte(), test_analyse_valide()

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.07
Nodes (6): cmd_diagnostic_amd(), Metriques, test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours(), test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire(), test_diagnostic_amd_sans_pilote_amd(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 88 - "Reglage"
Cohesion: 0.05
Nodes (24): Reglage, _aussi_pousse(), _avec_marges(), origine_de(), rapport(), retenu(), watts_de(), « Appliquer ce qui est déjà trouvé » (+16 more)

### Community 90 - "restaurer()"
Cohesion: 0.17
Nodes (15): ecrire_materiel(), lire_temperature(), restaurer(), pousser(), test_surveillant_apres_un_plantage_du_pilote(), test_surveillant_remet_l_origine_meme_carte_deplacee(), test_connexion_vraiment_rouverte_apres_un_redemarrage_du_pilote(), test_temperature_illisible_le_surveillant_continue() (+7 more)

### Community 91 - "LienGardien"
Cohesion: 0.08
Nodes (17): _veilleur(), gardien(), EssaisEnCours, GardienPerdu, LienGardien, Soufflerie, Lien, test_amd_coupe_net_pendant_un_refroidissement() (+9 more)

### Community 92 - "test_systeme_windows.py"
Cohesion: 0.06
Nodes (27): powershell(), portable(), alimentation(), analyser_applications(), analyser_evenements(), batterie(), correspondants(), executer_reel() (+19 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.15
Nodes (15): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+7 more)

### Community 94 - "charger"
Cohesion: 0.08
Nodes (23): Licences des quatre outils de test, charger(), domaine_autorise(), github(), ManifesteInvalide, verifier(), Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus (+15 more)

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 96 - "banc_reel"
Cohesion: 0.11
Nodes (10): arguments_presentmon(), banc_reel(), CheminsOutils, _introuvable(), _lire(), test_banc_reel_avec_le_jeu(), Lanceur, test_banc_reel_liste_les_absents() (+2 more)

### Community 98 - "PanneauEcrans"
Cohesion: 0.15
Nodes (3): ecran_qt(), _isole(), PanneauEcrans

### Community 100 - "test_essai_outils.py"
Cohesion: 0.09
Nodes (13): test_repos_sans_depasser_ni_reculer(), exe(), lancer(), rtx50(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2(), test_partie5_complete_sans_rien_ecrire(), test_partie5_outil_inutilisable_signale_et_suite() (+5 more)

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.10
Nodes (5): Fenetres, RECT, test_fenetres_de_windows(), texte(), test_fenetre_deplacee_sur_l_ecran_choisi()

### Community 102 - "environnement.py"
Cohesion: 0.15
Nodes (5): assainir(), Variables d'environnement dangereuses retirées, test_environnement_une_valeur_illisible_n_empeche_pas_les_autres(), test_environnement_quand_windows_ne_repond_pas(), test_variables_d_environnement_hostiles()

### Community 103 - "test_scripts_pc.py"
Cohesion: 0.13
Nodes (7): test_bat_sans_conversion_de_fins_de_ligne(), test_lanceur_appelle_un_script_existant(), test_lanceur_ascii_et_crlf(), test_lanceur_etiquettes_definies(), test_parties_2_3_ne_reglent_rien(), test_parties_2_3_options_toutes_dans_tests_pc(), test_ps1_en_ascii()

### Community 104 - "re"
Cohesion: 0.17
Nodes (17): decision(), main(), Jamais de vrai matériel depuis Claude, test_options_de_furmark_dans_la_vraie_aide(), lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique() (+9 more)

### Community 106 - "Path"
Cohesion: 0.16
Nodes (8): betas_voulues(), dossier_installe(), fenetre_affichee(), garder_betas(), ouvrir_nouvelle(), signaler_fenetre(), test_betas_par_defaut_et_choix_abime(), test_ouverture_de_la_nouvelle_version()

### Community 107 - "creer_carte"
Cohesion: 0.02
Nodes (119): Options, creer_carte(), Duree, rechercher_en_simulation(), rechercher(), sur_session(), test_carte_vraiment_perdue_arrete_la_recherche(), test_plantages_du_pilote_sans_perdre_la_recherche() (+111 more)

### Community 108 - "RechercheEnPause"
Cohesion: 0.16
Nodes (6): EtapeTrouvee, RechercheEnPause, test_boutons_cliques_pendant_une_recherche(), test_etapes_courtes_du_mode_3(), e(), test_modifier_les_valeurs_avec_une_carte_muette()

### Community 109 - "test_depot.py"
Cohesion: 0.10
Nodes (11): lancer_detache(), main(), refus(), hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste() (+3 more)

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 111 - "Any"
Cohesion: 0.11
Nodes (3): TravailleurReel, TravailleurVentilateurs, test_arret_avant_le_debut()

### Community 112 - "essai"
Cohesion: 0.12
Nodes (11): essai(), preparer_blender(), analyser_presentmon(), ImagesParSeconde, score_blender(), type_appareil(), version_la_plus_recente(), test_images_les_plus_lentes() (+3 more)

### Community 113 - "test_sortie_affichee.py"
Cohesion: 0.24
Nodes (3): _Fermee, test_ecran_incapable_la_copie_continue(), test_fenetre_rouverte_par_une_mise_a_jour()

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "test_cas_limites_strategies.py"
Cohesion: 0.08
Nodes (42): arrondir_bas(), StrategieNvidia, tient(), amd(), besoin(), limite(), mesure(), mode2() (+34 more)

### Community 116 - "telecharger"
Cohesion: 0.22
Nodes (4): nettoyer(), telecharger(), Telechargeur, test_installateur_verifie_avant_d_etre_garde()

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - ".choisir_ventilateurs"
Cohesion: 0.21
Nodes (9): concerne(), texte_motif(), choix(), test_autre_carte_jamais_reglee(), test_choix_refuse_pendant_une_recherche_ou_carte_muette(), test_courbe_choisie_ailleurs_jamais_ecrasee(), test_courbe_choisie_effacee_puis_remise(), test_courbe_refusee_oubliee() (+1 more)

### Community 119 - "fin_de_recherche"
Cohesion: 0.29
Nodes (7): fin_de_recherche(), essai(), test_correction_mesuree_avant_la_validation(), test_mesure_puis_validation_du_reglage_avec_ses_marges(), test_plus_rien_a_essayer(), test_trois_petits_reculs_puis_des_reculs_qui_doublent(), test_trop_chaud_baisse_trois_fois_la_puissance_puis_recule()

### Community 120 - "demarrage_sans_fenetre"
Cohesion: 0.25
Nodes (4): demarrage_sans_fenetre(), afficher(), test_notification_sans_zone_de_notification(), test_erreur_a_l_ouverture_de_session_jamais_montree_par_windows()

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
Nodes (24): ErreurPilote, NVMLError, garde_de(), refuse(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres() (+16 more)

### Community 126 - "._passage"
Cohesion: 0.15
Nodes (5): _autre_carte(), JournalFurmark, meme_carte(), _nombre(), test_meme_carte()

### Community 127 - "Installateur"
Cohesion: 0.36
Nodes (3): Installateur, installateur(), test_menage_apres_une_mise_a_jour()

### Community 128 - "resultats.py"
Cohesion: 0.04
Nodes (69): ecrire_json(), demarrage_dans(), InfoGPU, actif(), appliquer(), appliquer_personnalise(), au_demarrage(), carte_id() (+61 more)

### Community 129 - "ArretSecurite"
Cohesion: 0.10
Nodes (13): HorlogeVirtuelle, ArretRecherche, ArretSecurite, CapteursPerdus, OutilEnPanne, PiloteChange, test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge() (+5 more)

### Community 130 - "test_ecran_des_tests.py"
Cohesion: 0.06
Nodes (26): noms_ecrans(), Placeur, position(), _suivre(), sur_ecran(), lancer(), Processus, Ecran (+18 more)

### Community 131 - "ecrire_signal"
Cohesion: 0.12
Nodes (10): ecrire_signal(), m(), surveiller(), scenario(), scenario(), scenario(), test_trois_secondes_de_suite_trop_chaud(), scenario() (+2 more)

### Community 132 - "Regulateur"
Cohesion: 0.28
Nodes (5): Regulateur, test_jamais_moins_vite_quand_il_fait_plus_chaud(), test_memes_vitesses_que_le_programme_en_rust(), test_regulateur_jamais_sous_la_courbe(), test_regulateur_sans_a_coups()

### Community 133 - "activer"
Cohesion: 0.07
Nodes (21): activer(), choix_garde(), code_pour(), garder_choix(), langue_systeme(), afficher(), application(), charger_polices_windows() (+13 more)

### Community 134 - "Disque"
Cohesion: 0.22
Nodes (4): Disque, disque(), test_fenetre_carte_muette(), test_fenetre_disque_plein()

### Community 135 - "test_uv_origine_remesuree.py"
Cohesion: 0.47
Nodes (6): carte_libre(), chercher(), test_autres_modes_comparaison_aux_tout_premiers_scores(), test_meme_vitesse_et_vrai_undervolting(), test_mesure_recente_gardee(), test_origine_remesuree_juste_avant_et_montree_dans_le_rapport()

### Community 136 - "Principal"
Cohesion: 0.15
Nodes (6): Principal, test_heure_du_pc_changee_pendant_une_recherche(), test_pause_voulue_puis_windows_eteint(), test_reprise_programmee_aussi_sur_batterie(), test_reveil_du_pc_apres_une_veille(), test_signal_de_vie_illisible()

### Community 137 - "test_reglage_personnalise.py"
Cohesion: 0.09
Nodes (12): choix_propose(), ouvrir(), valeurs_choisies(), app(), carte_et_pilote(), saisir_dans_la_fenetre(), test_amd_tension_au_dessus_de_l_origine_refusee(), test_choix_et_valeurs_amd() (+4 more)

### Community 138 - "surveiller"
Cohesion: 0.29
Nodes (4): _alerter(), _ecrire_atomique(), Silence, surveiller()

### Community 139 - "test_charges_par_mode.py"
Cohesion: 0.10
Nodes (20): strategie_pour(), duree_de(), session(), strategie(), test_au_moins_3_passages_a_chaque_etape(), test_overclocking_garde_la_charge_lourde_entiere(), test_overclocking_validation_inchangee(), test_rapide_essais_complets_autour_de_la_limite() (+12 more)

### Community 141 - "test_tests_pc.py"
Cohesion: 0.06
Nodes (11): lire_nvml(), tests_pc(), FauxNvml, test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak() (+3 more)

### Community 142 - "test_extinction.py"
Cohesion: 0.08
Nodes (13): demandee(), eteindre(), Fenetre, app(), bouton(), finir(), test_annulee_ou_refusee(), test_case_absente_en_simulation() (+5 more)

### Community 144 - "ConseillerOllama"
Cohesion: 0.39
Nodes (4): ConseillerOllama, test_ia_ignore_le_mandataire(), test_ia_en_ligne_refusee(), test_ollama_absent_ne_bloque_pas()

### Community 145 - "Verrouille"
Cohesion: 0.17
Nodes (5): app(), ouvrir(), faire(), piege(), Verrouille

### Community 146 - ".__init__()"
Cohesion: 0.17
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 149 - ".__init__"
Cohesion: 0.21
Nodes (7): LecteurPawnio, plausible(), _windows(), test_acces_laisse_par_un_programme_mort(), test_la_plus_chaude_des_sondes_valables(), test_lecture_impossible(), test_pawnio_absent_ou_module_refuse()

### Community 150 - ".executer_charge"
Cohesion: 0.09
Nodes (3): PauseDemandee, Systeme, test_portable_debranche_pendant_une_charge()

### Community 151 - "installer"
Cohesion: 0.25
Nodes (4): _environnement(), ErreurInstallation, installer(), test_installation_logiciel_ouvert()

### Community 152 - "noter"
Cohesion: 0.19
Nodes (6): notee(), noter(), oublier(), remarque(), test_efface_quand_l_ecart_redevient_normal(), test_remarque_a_l_accueil_jusqu_a_j_ai_compris()

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 155 - "proposee"
Cohesion: 0.33
Nodes (6): proposee(), test_adresse_etrangere_refusee(), test_empreinte_taille_et_date_de_github(), test_mise_a_jour_ratee(), test_plus_recente(), version()

### Community 157 - "langues_windows"
Cohesion: 0.40
Nodes (3): langues_windows(), _liste_windows(), test_windows_muet()

### Community 158 - "test_vrai_windows.py"
Cohesion: 0.08
Nodes (21): lancer_reel(), dossier_systeme(), attendre(), fenetre_des_ventilateurs(), lancer_python(), pid_ecrit(), python(), test_application_ouverte_pendant_un_test() (+13 more)

### Community 162 - "main"
Cohesion: 0.06
Nodes (29): main(), test_amd_ancienne_expliquee(), test_carte_non_prise_en_charge_expliquee(), test_diagnostic_reel_lecture_seule_sans_phrase(), test_diagnostic_reel_sans_carte_explique(), test_kill_9_pendant_la_recherche(), test_materiel_reel_exige_la_phrase_exacte(), test_materiel_reel_restaurer_sans_phrase_ni_recherche() (+21 more)

### Community 164 - "PointChaud"
Cohesion: 0.18
Nodes (4): PointChaud, test_la_bonne_methode_pour_chaque_carte(), test_un_seul_lecteur_et_pannes(), leve()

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

### Community 169 - "lire"
Cohesion: 0.16
Nodes (12): DISPLAY_DEVICEW, DISPLAYCONFIG_MODE_INFO, DISPLAYCONFIG_PATH_INFO, DISPLAYCONFIG_TARGET_DEVICE_NAME, lire(), _lire(), LUID, MONITORINFOEXW (+4 more)

### Community 170 - "test_surveillant_demarrage.py"
Cohesion: 0.12
Nodes (18): Pannes, decider(), DecisionDemarrage, executer_tache(), sans_pilote(), Réglage remis au démarrage de Windows, test_meme_carte_sans_la_version_du_pilote(), test_decider_selon_le_pilote_et_la_carte() (+10 more)

### Community 175 - "scores"
Cohesion: 0.33
Nodes (4): scores(), test_carte_qui_finit_de_chauffer_pendant_un_essai(), test_reference_carte_qui_finit_de_chauffer(), test_scores_disperses_deux_passages_de_plus()

### Community 177 - "Mode"
Cohesion: 0.03
Nodes (77): ConseillerScripte, options_depuis(), Marque, Mode, JeuAilleurs, meilleur_trouve(), Bornes, bornes_application() (+69 more)

### Community 191 - "lire_json"
Cohesion: 0.12
Nodes (10): lire_json(), _refuser(), choisi(), garder(), voulu(), garder(), lire_texte(), garder() (+2 more)

### Community 193 - "nombre"
Cohesion: 0.40
Nodes (3): nombre(), _nombre(), signe_precis()

### Community 194 - "lecture_pc.py"
Cohesion: 0.11
Nodes (7): cmd_diagnostic_reel(), _codage_console(), executer_systeme(), lecture_seule(), lire_tension_nvapi(), LecteurTensionNvapi, test_aucune_commande_de_windows_sans_chemin_complet()

### Community 195 - "amd_adlx.py"
Cohesion: 0.11
Nodes (9): ErreurAdlx, _lu(), _mesure(), lue(), _plage(), _ReglageAutomatique, hacher_identifiant(), Ventilateurs (+1 more)

### Community 196 - "etat_carte"
Cohesion: 0.25
Nodes (6): etat_carte(), test_ctrl_c_pendant_un_essai_remet_l_origine(), test_recherche_refusee_si_le_surveillant_ne_demarre_pas(), init(), lanceur(), test_reprise_refusee_sans_terminal()

### Community 197 - "ResultatMode"
Cohesion: 0.12
Nodes (5): _Verification, PanneauBetas, date(), ResultatMode, test_gains_en_mots_simples()

### Community 198 - "serveur"
Cohesion: 0.33
Nodes (3): boites(), serveur(), installer()

### Community 199 - "lecteur_pour_carte_unique"
Cohesion: 0.33
Nodes (3): lecteur_pour_carte_unique(), FauxLecteur, test_tension_seulement_avec_une_seule_carte_nvidia()

### Community 200 - "mise_a_jour.py"
Cohesion: 0.22
Nodes (7): _controle(), _date(), lire_versions(), numero(), plus_recentes(), verifier(), test_verification_ratee_ou_inutile()

### Community 201 - "Texte de la page d'une démo"
Cohesion: 0.40
Nodes (3): Publication automatique des démos, Texte de la page d'une démo, Texte de la page d'une vraie version

### Community 202 - "Noyau"
Cohesion: 0.14
Nodes (3): Noyau, test_programmes_de_windows_par_leur_chemin_complet(), lancee()

### Community 203 - "test_amd_reel.py"
Cohesion: 0.12
Nodes (17): texte_carte_inaccessible(), choisir_carte(), ChoixImpossible, AdlxInterdit, puce_ryzen(), test_aucune_carte_ou_plusieurs(), test_carte_muette_n_importe_quand_jamais_prise_pour_une_autre(), test_carte_nvidia_d_abord_sans_ouvrir_adlx() (+9 more)

### Community 204 - "fin_avec_memoire"
Cohesion: 0.40
Nodes (3): fin_avec_memoire(), essai(), test_memoire_innocente_rendue()

### Community 209 - "accueil.py"
Cohesion: 0.05
Nodes (23): CaseReglage, charger_polices(), etapes_courtes(), pourcent(), _polices_embarquees(), theme(), vram_fabricant(), appliquer_sens() (+15 more)

### Community 210 - ".__init__"
Cohesion: 0.32
Nodes (3): fermee(), test_carte_absente_ne_garde_pas_adlx_ouvert(), test_connexion_partagee_et_rendue_une_seule_fois()

### Community 211 - "LecteurNvapi"
Cohesion: 0.48
Nodes (3): LecteurNvapi, _nvapi(), test_rtx_20_a_40()

### Community 212 - "cmd_rechercher"
Cohesion: 0.11
Nodes (15): simulation(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_desinstallation(), cmd_essai_outils(), cmd_rapport(), cmd_rechercher() (+7 more)

### Community 215 - "Essais"
Cohesion: 0.25
Nodes (3): Essais, test_mode_2_trop_de_watts_plafond_redescendu(), carte()

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2128 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **45 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Mode` connect `Mode` to `cli.py`, `Journal`, `Verdict`, `Session`, `CarteReelle`, `test_optimiser_ventilateurs.py`, `test_avancee_gardee.py`, `Recherche sur vraie carte`, `tr`, `test_navigateurs.py`, `Interface matérielle et garde`, `parametrize`, `test_langues.py`, `pilote_pour`, `.__init__`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `Interface technique`, `Cartes de la fenêtre`, `materiel.py`, `Tests limites généraux`, `test_accueil.py`, `_label`, `Tests des outils réels`, `Plage`, `StrategieAmd`, `creer_carte`, `lire_ticket()`, `Reglage`, `creer_carte`, `RechercheEnPause`, `test_cas_limites_strategies.py`, `.choisir_ventilateurs`, `test_cas_limites_nvidia.py`, `resultats.py`, `test_ecran_des_tests.py`, `test_uv_origine_remesuree.py`, `test_charges_par_mode.py`, `test_extinction.py`, `main`, `test_surveillant_demarrage.py`, `lecture_pc.py`, `ResultatMode`, `test_amd_reel.py`, `accueil.py`, `cmd_rechercher`, `Essais`?**
  _High betweenness centrality (0.064) - this node is a cross-community bridge._
- **Are the 257 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 257 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `cli.py` be split into smaller, more focused modules?**
  _Cohesion score 0.04317153592515911 - nodes in this community are weakly interconnected._
- **Why does `tr()` connect `tr` to `cli.py`, `Outils de test réels`, `Any`, `Journal`, `erreur_imprevue`, `Verdict`, `Session`, `test_optimiser_ventilateurs.py`, `PiloteAdlx`, `test_navigateurs.py`, `test_langues.py`, `Installation automatique des outils`, `Pilote NVIDIA (NVML)`, `._plafond_corrige`, `Téléchargements HTTPS`, `Interface technique`, `materiel.py`, `_label`, `Strategie`, `Verrou unique`, `StrategieAmd`, `securite/ventilateurs.py`, `en_html`, `.mesurer_reference`, `TestsVentilateurs`, `Garde des ventilateurs`, `Mises à jour`, `test_onglet_ventilateurs.py`, `PanneauEcrans`, `PageVentilateurs`, `Any`, `test_cas_limites_strategies.py`, `.choisir_ventilateurs`, `LienSurveillant`, `._passage`, `resultats.py`, `ArretSecurite`, `test_ecran_des_tests.py`, `activer`, `test_reglage_personnalise.py`, `surveiller`, `.executer_charge`, `noter`, `Mode`, `montrer`, `amd_adlx.py`, `ResultatMode`, `test_amd_reel.py`, `accueil.py`, `Essais`?**
  _High betweenness centrality (0.054) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `lignes` be split into smaller, more focused modules?**
  _Cohesion score 0.08695652173913043 - nodes in this community are weakly interconnected._