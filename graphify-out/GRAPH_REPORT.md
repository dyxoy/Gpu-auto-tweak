# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 262 files · ~568,270 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 36 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6161 nodes · 19657 edges · 204 communities (160 shown, 44 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2533 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `69065514`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- materiel.py
- test_cas_limites_moteur.py
- Outils de test réels
- main
- Mode
- test_vrai_windows.py
- Verdicts et critères
- Session de recherche
- CarteReelle
- creer_carte
- lire_journal
- Avancée gardée et arrêts
- Recherche sur vraie carte
- Fenêtre principale
- PiloteAdlx
- appliquer_personnalise
- Navigateurs
- Interface matérielle et garde
- Réglages déjà trouvés
- Imitation de NVML
- Traductions et affichage
- Marque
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
- ProcessusTue
- Tests limites généraux
- test_accueil.py
- Éléments de la fenêtre
- _avec_marges
- Tests des outils réels
- Onglet Ventilateurs et rapport HTML
- Verrou unique
- Reglage
- test_ventilateurs.py
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- Choix de la carte
- Choix de ventilation
- test_pannes_rares.py
- Tester mon PC
- Tests du système Windows
- Publication GitHub
- Programme des ventilateurs côté Python
- test_cas_limites_outils.py
- carte_pour
- ._saisir_dialogue
- active
- en_pleine_recherche
- Lecture du journal
- Tests limites des outils
- optimiser_ventilateurs.py
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- essai
- Contrôle des traductions
- Contrôles GitHub
- arretes
- lire_ticket()
- windows.py
- steps
- test_cas_limites_nvidia.py
- test_cas_limites_surveillant.py
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- lignes
- conseiller.py
- test_liaison_adlx.py
- gestionnaire.py
- test_onglet_ventilateurs.py
- GardePuissance
- EditeurCourbe
- restaurer()
- LienGardien
- test_compteurs_gpu.py
- puces_integrees.py
- .retrouver_parametres
- nvml.rs
- eteindre
- mesure
- Ecran
- PointsVentilateurs
- test_essai_outils.py
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- AdlxSimule
- mise_a_jour.py
- test_limite_puissance_fixe.py
- ResultatMode
- test_depot.py
- attributes
- Any
- sur_ecran
- test_ecran_des_tests.py
- attributes (carte_validee.yml)
- amd_adlx.py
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
- FenetrePrincipale
- enregistrer
- telecharger
- Placeur
- surveiller()
- systeme/ecrans.py
- fenetres
- Disque
- creer_scenario
- .choisir_ventilateurs
- test_tension_bornes.py
- .charger()
- Reference
- ._passage
- CapteursMuets
- Windows
- Strategie
- redemarrer
- Verrouille
- .__init__()
- FausseDxcore
- CarteEssai
- HorlogeVirtuelle
- test_puces_integrees.py
- fin_de_recherche
- Outils de test retenus
- essai_installateur.ps1
- Bureau
- saisir_dans_la_fenetre
- FauxInstallateur
- ListeLangues
- test_aucune_commande_de_windows_sans_chemin_complet
- _Reponse
- Temps
- FauxKernel32
- test_annuler_seulement_pendant_le_telechargement()
- Acces<C, F>
- garde_materiel.py
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- conftest.py
- ouvrir_pilote
- diagnostic_amd
- pause_au_test
- Path
- Ventilateurs
- choisi
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- scores
- 28 langues
- bornes_personnalisees
- test_ouverture_de_la_version_publiee
- test_ecran_incapable_la_copie_continue
- test_portable_debranche_pendant_la_recherche
- test_reglage_retrouve_apres_reinstallation
- clavier
- ArretBrutal
- conseil_restauration
- _carte_reglee
- MortDuProcessus
- test_retour_a_l_usine_demande_sur_amd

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
- `PauseDemandee` --implements--> `Pause immédiate et reprise`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
- `Journal` --implements--> `Journal écrit avant application`  [INFERRED]
  gpu_tuner/journal.py → SPEC.md
- `Courbe` --implements--> `Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C)`  [INFERRED]
  gpu_tuner/ventilation.py → SPEC.md
- `PiloteAdlx` --implements--> `Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner`  [INFERRED]
  gpu_tuner/materiel/amd_adlx.py → SPEC.md
- `Garde` --implements--> `Un seul point d'écriture des réglages`  [INFERRED]
  gpu_tuner/securite/garde.py → SPEC.md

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

## Communities (204 total, 44 thin omitted)

### Community 0 - "materiel.py"
Cohesion: 0.03
Nodes (43): chemin_lisible(), ecrire_atomique(), ecrire_json(), lire_json(), _refuser(), Horloge, dossier_defaut(), texte_carte_inaccessible() (+35 more)

### Community 1 - "test_cas_limites_moteur.py"
Cohesion: 0.07
Nodes (27): test_benchmark_en_boucle(), test_carte_deja_reglee_avant_la_recherche(), test_carte_deja_trop_chaude(), test_charge_sans_outil(), test_duree_de_chaque_essai(), test_essai_arrete_au_premier_echec(), test_essai_connu_pas_refait(), test_fenetre_de_test_fermee() (+19 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.07
Nodes (35): TypeCharge, Banc, Contexte, DescriptionOutil, Fin, OutilDeTest, OutilInutilisable, Tic (+27 more)

### Community 3 - "main"
Cohesion: 0.06
Nodes (27): cmd_arreter_ventilateurs(), main(), anonymiser(), nettoyer(), test_amd_ancienne_expliquee(), test_carte_non_prise_en_charge_expliquee(), test_diagnostic_reel_lecture_seule_sans_phrase(), test_diagnostic_reel_sans_carte_explique() (+19 more)

### Community 4 - "Mode"
Cohesion: 0.03
Nodes (101): Options, pilote_pour(), Duree, Mode, banc_simule(), rechercher_en_simulation(), EtatPoste, SystemeSimule (+93 more)

### Community 5 - "test_vrai_windows.py"
Cohesion: 0.06
Nodes (31): complete(), dossier_systeme(), powershell(), planifier(), script_batterie(), executer_reel(), test_programmes_de_windows_par_leur_chemin_complet(), lancee() (+23 more)

### Community 6 - "Verdicts et critères"
Cohesion: 0.07
Nodes (42): juger(), empeche(), _motif(), ResultatCharge, Echantillon, Verdict, charge(), duree_de() (+34 more)

### Community 7 - "Session de recherche"
Cohesion: 0.03
Nodes (19): Jugement, liste(), ArretSecurite, CapteursPerdus, Diagnostic, _max(), _moy(), ResultatEssai (+11 more)

### Community 8 - "CarteReelle"
Cohesion: 0.07
Nodes (17): CarteMuette, CarteReelle, prevenir_avant_l_extinction(), _vraie_carte(), radeon(), test_reglage_applique_garde_au_demarrage_puis_desinstalle(), test_pc_eteint_apres_une_pause_automatique(), test_signaux_de_fin_de_windows_branches() (+9 more)

### Community 9 - "creer_carte"
Cohesion: 0.04
Nodes (64): RedemarrageSimule, creer_carte(), puce_ryzen(), test_aucune_carte_ou_plusieurs(), test_carte_muette_n_importe_quand_jamais_prise_pour_une_autre(), test_ecriture_directe_refusee(), test_fichier_de_la_carte_abime(), test_pilote_nvidia_muet_dit_l_erreur_nvidia() (+56 more)

### Community 10 - "lire_journal"
Cohesion: 0.08
Nodes (36): simulation(), Journal, lire_journal(), journal_de(), test_ni_origine_ni_revalidation_ni_recherche_illisible(), test_recherche_coupee_l_origine_vient_du_journal(), test_chaine_de_reprise_dont_le_debut_est_perdu(), test_demarrage_apres_une_recherche_coupee() (+28 more)

### Community 11 - "Avancée gardée et arrêts"
Cohesion: 0.05
Nodes (38): avancee_recherche(), _raison(), recherche_en_pause(), recherche_sans_validation(), texte_fin(), app(), attendre(), chercher() (+30 more)

### Community 12 - "Recherche sur vraie carte"
Cohesion: 0.09
Nodes (38): analyser(), test_recherche_complete_sur_la_radeon_imitee(), ouvrir(), test_recherche_commencee_avec_une_ancienne_version(), verdicts(), test_pause_pendant_la_preparation_de_blender(), test_revalidation_coupee_reprise_comme_revalidation(), test_seconde_recherche_refusee_sans_rien_toucher() (+30 more)

### Community 13 - "Fenêtre principale"
Cohesion: 0.05
Nodes (10): FenetreAccueil, _Verification, _vider(), vram_fabricant(), duree_estimee(), duree_revalidation(), _heures(), noter() (+2 more)

### Community 14 - "PiloteAdlx"
Cohesion: 0.12
Nodes (10): ErreurAdlx, _lu(), PiloteAdlx, lue(), _plage(), _carte(), fermee(), test_carte_absente_ne_garde_pas_adlx_ouvert() (+2 more)

### Community 15 - "appliquer_personnalise"
Cohesion: 0.07
Nodes (36): demarrage_dans(), appliquer_personnalise(), clore_interruption(), _garde(), garder_maj_pilote(), noter_demarrage(), noter_maj_pilote(), _origine() (+28 more)

### Community 16 - "Navigateurs"
Cohesion: 0.05
Nodes (37): avec_puce(), _lire_note(), Navigateurs, nom_affiche(), _programmes(), _racine(), Registre, remettre() (+29 more)

### Community 17 - "Interface matérielle et garde"
Cohesion: 0.07
Nodes (20): cmd_essai_reglages(), PiloteGPU, charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14() (+12 more)

### Community 18 - "Réglages déjà trouvés"
Cohesion: 0.07
Nodes (33): _aussi_pousse(), etapes_trouvees(), origine_de(), retenu(), « Appliquer ce qui est déjà trouvé », carte(), fin(), poser_resultat() (+25 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.07
Nodes (7): c_nvmlClockOffset_t, _Memoire, NvmlSimule, _Pci, _Utilisation, NvmlMuette, test_structure_et_codes_comme_la_bibliotheque()

### Community 20 - "Traductions et affichage"
Cohesion: 0.04
Nodes (40): theme(), activer(), choix_garde(), code_pour(), date(), forme(), garder_choix(), langue_systeme() (+32 more)

### Community 21 - "Marque"
Cohesion: 0.04
Nodes (57): analyser_valeur(), ConseillerScripte, Pannes, charger_pilote(), Marque, PARAM(), meilleur_trouve(), Bornes (+49 more)

### Community 22 - "Imitation d'ADLX"
Cohesion: 0.06
Nodes (13): ADLX_GPU_TYPE, ADLX_RESULT, ADLXHelper, _Base, GPU, GPUTuningServices, ManualGraphicsTuning2, ManualPowerTuning (+5 more)

### Community 23 - "Essai de réglages et fichiers abîmés"
Cohesion: 0.06
Nodes (34): banc(), creer(), test_raisons_de_bridage_avec_l_ancien_nom(), test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), test_diagnostic_de_la_carte_en_texte(), charge_simulee(), resultats() (+26 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.06
Nodes (42): dossier_programme(), emplacement_permis(), inclure(), OutilsIndisponibles, _premier(), preparer(), programmes_windows(), trouver() (+34 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (45): Acces, autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste() (+37 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.08
Nodes (6): essayer(), diagnostic_gpu_tuner(), PiloteNvml, decalage(), Capacite, Capacites

### Community 27 - "Options du mode 1"
Cohesion: 0.08
Nodes (34): app(), mesurer(), choix(), test_autres_cases_autre_recherche(), test_bornes_sans_le_coeur(), test_duree_mesuree_seulement_sur_une_recherche_entiere(), test_la_case_coeur_ne_touche_que_le_mode_1(), test_menu_se_deplie_sur_place() (+26 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "Spécification et documents"
Cohesion: 0.04
Nodes (61): Écritures seulement par la garde, Pièges non évidents du code, Publication automatique des démos, Temps virtuel en simulation, Signaler une carte validée, Règles de contribution, Texte de la page d'une démo, Texte de la page d'une vraie version (+53 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.05
Nodes (38): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+30 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.09
Nodes (37): Etat, test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement(), test_winget_ignore_s_il_telecharge_hors_editeur(), archive_zip(), FausseSignature (+29 more)

### Community 32 - "Tests limites des stratégies"
Cohesion: 0.04
Nodes (60): Plage, arrondir_bas(), StrategieNvidia, tient(), tient(), amd(), besoin(), Essais (+52 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.07
Nodes (23): GestionnaireOutils, Ligne, _mauvaise_empreinte(), RapportInstallation, charger(), domaine_autorise(), github(), ManifesteInvalide (+15 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (26): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+18 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.06
Nodes (33): gestionnaire_reel(), ErreurTelechargement, HorsLigne, decompresser(), ExecuteurOutils, _exiger_https(), GitHubApi, _lire() (+25 more)

### Community 36 - "Interface technique"
Cohesion: 0.05
Nodes (18): appliquer_sens(), demarrage_sans_fenetre(), dossier_demande(), erreur_imprevue(), _Fil, main(), montrer(), _montrer_erreurs() (+10 more)

### Community 37 - "Carte simulée"
Cohesion: 0.05
Nodes (18): _MonitoringMulti, _ServicesMulti, appel(), SystemServices, _amd_valeurs(), c0(), CarteSimulee, creer_amd() (+10 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (36): arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais(), DEMARRAGE (+28 more)

### Community 39 - "Cartes de la fenêtre"
Cohesion: 0.06
Nodes (20): charger_polices(), _polices_embarquees(), taille_initiale(), CarteDemo, test_polices_embarquees(), test_textes_jamais_ecrases_dans_une_petite_fenetre(), horloge(), ouvrir() (+12 more)

### Community 40 - "Recherche, rapport et surveillant"
Cohesion: 0.06
Nodes (33): afficher(), confirmer_materiel(), _etape(), mode_materiel(), _armer_reprise(), _carte_prete(), _confirmer_reprise(), _copier_sortie() (+25 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.09
Nodes (30): variation_normale(), signataire_conforme(), _Jeton, _nouveau_jeton(), charge(), mesure(), test_adresse_de_l_editeur(), test_baisse_anormale_du_score() (+22 more)

### Community 43 - "test_accueil.py"
Cohesion: 0.07
Nodes (35): actif(), appliquer(), _chemin(), etat(), lire(), rapport(), ReglageRetrouve, remettre() (+27 more)

### Community 44 - "Éléments de la fenêtre"
Cohesion: 0.08
Nodes (6): BarreBas, _bouton(), _carte_mode(), _label(), PetitI, PanneauBetas

### Community 45 - "_avec_marges"
Cohesion: 0.50
Nodes (3): _avec_marges(), test_marges_prises_vers_l_origine_jamais_au_dela(), marges()

### Community 46 - "Tests des outils réels"
Cohesion: 0.09
Nodes (44): arguments_presentmon(), type_appareil(), version_la_plus_recente(), test_controle_de_memoire_arrete_a_la_seconde(), test_furmark_ferme_avant_80_pour_cent(), test_vraie_sortie_de_blender_toujours_lue(), blender(), fabrique_blender() (+36 more)

### Community 47 - "Onglet Ventilateurs et rapport HTML"
Cohesion: 0.08
Nodes (16): CaseReglage, afficher(), fini(), seconde(), pourcent(), PageVentilateurs, tr(), tr_capitales() (+8 more)

### Community 48 - "Verrou unique"
Cohesion: 0.13
Nodes (13): Effacement, _bloquer(), occupe(), Verrou, Une seule recherche ou écriture à la fois, test_essais_coupes_net_puis_ventilateurs_rendus(), test_verrou_rendu_en_sortant(), test_verrou_entre_processus() (+5 more)

### Community 49 - "Reglage"
Cohesion: 0.05
Nodes (13): Reglage, origine_relue(), StrategieAmd, test(), Strategie, test(), strategie_pour(), Case « Undervolting » du mode 1 (+5 more)

### Community 50 - "test_ventilateurs.py"
Cohesion: 0.16
Nodes (11): Regulateur, attendre(), enfants(), test_choix_abime_automatique(), test_courbe_impossible_refusee(), test_jamais_moins_vite_quand_il_fait_plus_chaud(), test_memes_vitesses_que_le_programme_en_rust(), test_mesures_abimees_ignorees() (+3 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "Choix de la carte"
Cohesion: 0.14
Nodes (13): choisir_carte(), ouvrir_adlx(), cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos(), muette() (+5 more)

### Community 54 - "Choix de ventilation"
Cohesion: 0.09
Nodes (21): fermer_pilote(), Choix, courbe_manuelle(), lire_choix(), noter_choix(), noter_mesures(), construire(), test_choix_note_avec_son_decalage() (+13 more)

### Community 55 - "test_pannes_rares.py"
Cohesion: 0.06
Nodes (20): analyser_presentmon(), ImagesParSeconde, score_blender(), FauxLanceur, FauxProcessus, Horloge, test_presentmon_images_par_seconde(), boites() (+12 more)

### Community 56 - "Tester mon PC"
Cohesion: 0.06
Nodes (11): lire_nvml(), tests_pc(), FauxNvml, test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak() (+3 more)

### Community 57 - "Tests du système Windows"
Cohesion: 0.08
Nodes (25): Releve, signaler_ouvert(), test_arret_anormal_plus_ancien_que_le_reglage_ignore(), test_evenements_relus_une_fois_si_powershell_ne_repond_pas(), Kernel32, Shell32, _struct(), systeme() (+17 more)

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "Programme des ventilateurs côté Python"
Cohesion: 0.10
Nodes (21): cmd_desinstallation(), main(), arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer() (+13 more)

### Community 60 - "test_cas_limites_outils.py"
Cohesion: 0.05
Nodes (26): commande_reelle(), fermer(), Groupe, lancer_reel(), LIMITES, LIMITES_DE_BASE, lire_depuis(), pause() (+18 more)

### Community 61 - "carte_pour"
Cohesion: 0.07
Nodes (21): carte_pour(), carte_simulee(), cmd_demarrage(), cmd_diagnostic(), cmd_diagnostic_amd(), cmd_rapport(), cmd_rechercher(), cmd_reprendre() (+13 more)

### Community 62 - "._saisir_dialogue"
Cohesion: 0.22
Nodes (5): choix_propose(), ouvrir(), valeurs_choisies(), test_frequence_maximale_sous_le_minimum_du_pilote(), test_choix_et_valeurs_amd()

### Community 63 - "active"
Cohesion: 0.07
Nodes (20): etapes_courtes(), resume_reglage(), texte_stables(), accoler(), active(), _de_droite_a_gauche(), joindre(), Langue (+12 more)

### Community 64 - "en_pleine_recherche"
Cohesion: 0.08
Nodes (20): demandee(), commande_relance(), compter_reprise(), creer_tache(), lire_accord(), noter_accord(), noter_redemarrage(), redemarrage_note() (+12 more)

### Community 65 - "Lecture du journal"
Cohesion: 0.11
Nodes (11): ContenuJournal, _entier(), _nombre(), _reference(), _reglage(), _serialiser(), _texte(), _utilisable() (+3 more)

### Community 66 - "Tests limites des outils"
Cohesion: 0.12
Nodes (18): furmark_a_deux(), fabrique(), test_controle_de_memoire_qui_n_ecrit_rien(), fabrique(), test_derniere_ligne_de_furmark_entiere(), fabrique(), test_erreur_de_memoire_ecrite_au_dernier_moment(), fabrique() (+10 more)

### Community 67 - "optimiser_ventilateurs.py"
Cohesion: 0.07
Nodes (20): manque_un_passage(), passages_compares(), _visees(), phrases(), suite(), dernier_echec(), _fin_de_charge(), _frequence() (+12 more)

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.11
Nodes (18): ErreurPilote, GardeVentilateurs, RefusReglage, choisir(), commande(), rendre(), test_carte_sans_mode_0_tour(), test_courbe_confiee_puis_rendue() (+10 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.13
Nodes (3): ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.12
Nodes (4): FenetreMiseAJour, _Fil, Fin, mettre_a_jour()

### Community 72 - "essai"
Cohesion: 0.09
Nodes (14): cmd_essai_outils(), _afficher(), _banc(), _chemins(), essai(), preparer_blender(), banc_reel(), CheminsOutils (+6 more)

### Community 73 - "Contrôle des traductions"
Cohesion: 0.13
Nodes (16): cle_pluriel(), lire(), attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture() (+8 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "arretes"
Cohesion: 0.15
Nodes (5): arretes(), au_demarrage(), _bonne_carte(), remettre_courbe(), remettre_si_libre()

### Community 76 - "lire_ticket()"
Cohesion: 0.07
Nodes (28): _depart_communaute(), adresse_partage(), _champs(), depart(), lire(), lire_page(), lire_ticket(), nom_carte() (+20 more)

### Community 77 - "windows.py"
Cohesion: 0.06
Nodes (20): LecteurPdh, nom_processus_windows(), alimentation(), analyser_applications(), analyser_evenements(), correspondants(), diagnostic_systeme(), LASTINPUTINFO (+12 more)

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 79 - "test_cas_limites_nvidia.py"
Cohesion: 0.06
Nodes (28): NVMLError, garde_de(), refuse(), appel(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres() (+20 more)

### Community 80 - "test_cas_limites_surveillant.py"
Cohesion: 0.13
Nodes (12): alerte(), test_dix_secondes_de_silence(), test_fige_une_seule_remise_puis_de_nouveau_surveille(), test_limite_de_temperature(), test_logiciel_disparu_on_insiste(), test_pret_des_le_premier_tour(), test_remise_ratee_retentee_tant_qu_il_est_fige(), scenario() (+4 more)

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.13
Nodes (23): app(), attendre(), fenetre(), installe(), lu(), ouvrir(), proposee(), test_a_jour_ou_hors_ligne() (+15 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.11
Nodes (24): images_par_seconde_stk(), test_chaque_lancement_a_ses_fichiers(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_nombre_de_courses(), test_nombre_de_creneaux(), test_petit_gpu_du_processeur_n_arrete_pas_la_recherche(), test_rapport_de_course() (+16 more)

### Community 83 - "lignes"
Cohesion: 0.08
Nodes (19): ArretRecherche, PauseDemandee, PiloteChange, lignes(), test_arret_entre_deux_essais_rien_n_est_ecrit(), test_carte_a_ses_reglages_d_usine(), test_ce_qui_empeche_de_commencer(), test_erreurs_du_test_de_memoire_notees() (+11 more)

### Community 84 - "conseiller.py"
Cohesion: 0.15
Nodes (7): ConseillerIA, ConseillerOllama, ouvreur_local(), _SansRedirection, test_ia_ignore_le_mandataire(), test_ia_en_ligne_refusee(), test_ollama_absent_ne_bloque_pas()

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.08
Nodes (5): Metriques, point_amd(), test_capteur_absent_donne_none_et_puissance_de_la_puce_en_secours(), test_diagnostic_amd_sans_pilote_amd(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 86 - "gestionnaire.py"
Cohesion: 0.11
Nodes (7): Detecteur, Executeur, GitHub, sha256(), Signatures, Telechargeur, Winget

### Community 87 - "test_onglet_ventilateurs.py"
Cohesion: 0.12
Nodes (14): _decalage(), _entier(), lire_mesures(), _nombre(), test_onglet_ventilateurs_de_bout_en_bout(), attendre(), CarteLente, session() (+6 more)

### Community 88 - "GardePuissance"
Cohesion: 0.19
Nodes (9): _demarrage_seul(), muette(), GardePuissance, test_limite_de_puissance_remise_a_l_ouverture(), test_fichier_de_puissance_abime_ou_d_une_autre_carte(), test_garde_puissance_apres_un_arret_brutal(), test_limite_changee_depuis_laissee_telle_quelle(), test_plafond_pose_par_un_autre_programme_garde() (+1 more)

### Community 90 - "restaurer()"
Cohesion: 0.19
Nodes (14): ecrire_materiel(), lire_temperature(), restaurer(), pousser(), test_surveillant_apres_un_plantage_du_pilote(), test_surveillant_remet_l_origine_meme_carte_deplacee(), test_connexion_vraiment_rouverte_apres_un_redemarrage_du_pilote(), preparer() (+6 more)

### Community 91 - "LienGardien"
Cohesion: 0.08
Nodes (14): tester_ventilateurs(), battement(), GardienIntervenu, EssaisEnCours, GardienPerdu, lancer_detache(), LienGardien, outils() (+6 more)

### Community 92 - "test_compteurs_gpu.py"
Cohesion: 0.10
Nodes (18): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, SuiviGpu, _Valeur, suivi_avec(), test_charge_faible_ou_breve_ignoree() (+10 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.15
Nodes (15): _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce, _verifier() (+7 more)

### Community 94 - ".retrouver_parametres"
Cohesion: 0.11
Nodes (5): choisir(), au_demarrage(), preference_demarrage(), commande(), creer_tache()

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 97 - "mesure"
Cohesion: 0.08
Nodes (16): mesure(), test_arreter_agit_dans_la_seconde(), capteurs(), test_carte_repond(), test_ce_que_note_la_reference(), capteurs(), test_chiffres_de_la_validation_longue(), test_mesures_d_un_essai() (+8 more)

### Community 98 - "Ecran"
Cohesion: 0.15
Nodes (5): ecran_qt(), _isole(), noms_ecrans(), PanneauEcrans, garder()

### Community 99 - "PointsVentilateurs"
Cohesion: 0.10
Nodes (4): PointsVentilateurs, verifier_jeton(), test_echec_de_restauration_signale(), echec()

### Community 100 - "test_essai_outils.py"
Cohesion: 0.22
Nodes (8): exe(), lancer(), rtx50(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2(), test_partie5_complete_sans_rien_ecrire(), test_partie5_outil_inutilisable_signale_et_suite(), test_partie5_outils_absents()

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.13
Nodes (4): Fenetres, RECT, test_fenetres_de_windows(), texte()

### Community 102 - "environnement.py"
Cohesion: 0.12
Nodes (7): assainir(), dossier_windows(), lire_registre(), Variables d'environnement dangereuses retirées, test_environnement_une_valeur_illisible_n_empeche_pas_les_autres(), test_environnement_quand_windows_ne_repond_pas(), test_variables_d_environnement_hostiles()

### Community 103 - "test_scripts_pc.py"
Cohesion: 0.13
Nodes (7): test_bat_sans_conversion_de_fins_de_ligne(), test_lanceur_appelle_un_script_existant(), test_lanceur_ascii_et_crlf(), test_lanceur_etiquettes_definies(), test_parties_2_3_ne_reglent_rien(), test_parties_2_3_options_toutes_dans_tests_pc(), test_ps1_en_ascii()

### Community 104 - "re"
Cohesion: 0.25
Nodes (13): lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique(), test_blender_resultat_json(), test_furmark_fichier_de_score_s_allonge_a_chaque_passage(), test_furmark_journal_dans_notre_dossier_en_charge(), test_furmark_journal_des_capteurs_melange_les_cartes() (+5 more)

### Community 105 - "AdlxSimule"
Cohesion: 0.16
Nodes (6): AdlxSimule, SansPiloteNvidia, surveille(), brancher(), test_ni_nvidia_ni_amd(), test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire()

### Community 106 - "mise_a_jour.py"
Cohesion: 0.09
Nodes (18): a_proposer(), beta_a_proposer(), _controle(), _date(), _environnement(), ErreurInstallation, installer(), lire_versions() (+10 more)

### Community 107 - "test_limite_puissance_fixe.py"
Cohesion: 0.19
Nodes (10): carte_bios(), gagne(), test_autres_modes_jamais_concernes(), test_bios_qui_laisse_monter_un_peu(), test_bios_qui_ne_laisse_pas_monter(), test_carte_deja_au_maximum(), test_limite_basse_qui_freine_meme_la_charge_legere(), test_reprise_apres_un_refus() (+2 more)

### Community 108 - "ResultatMode"
Cohesion: 0.20
Nodes (5): _chiffres(), texte_communaute(), ResultatMode, Resume, test_gains_en_mots_simples()

### Community 109 - "test_depot.py"
Cohesion: 0.13
Nodes (8): hook(), test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_depot_complet(), test_hook_bloque_le_materiel_et_laisse_le_reste(), test_installateur_et_programmes_compiles(), test_le_verificateur_lit_aussi_le_programme_en_rust(), test_programme_des_ventilateurs_livre()

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 111 - "Any"
Cohesion: 0.08
Nodes (7): TravailleurReel, TravailleurVentilateurs, executer(), test_bouton_clique_avant_que_la_recherche_commence(), test_carte_muette_juste_avant_la_recherche(), test_erreur_apres_la_recherche_son_resultat_reste(), test_arret_avant_le_debut()

### Community 113 - "test_ecran_des_tests.py"
Cohesion: 0.13
Nodes (12): attendre(), ouvrir(), Processus, test_debranche_au_moment_du_clic(), test_disque_plein(), test_lanceur_deplace_puis_s_arrete_avec_l_outil(), test_menu_des_ecrans(), test_nom_illisible_les_ecrans_sont_lus_quand_meme() (+4 more)

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "amd_adlx.py"
Cohesion: 0.13
Nodes (7): _Connexion, _mesure(), _nom(), _ok(), _ReglageAutomatique, hacher_identifiant(), test_adlx_succes_explicite_seulement()

### Community 116 - "lien()"
Cohesion: 0.15
Nodes (7): lien(), Processus, test_battement(), test_demarrage_du_surveillant(), test_fin_de_la_recherche(), test_surveillant_impossible_a_lancer(), test_surveillant_qui_ne_demarre_pas()

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - "Courbe"
Cohesion: 0.16
Nodes (9): Courbe, courbe_pour(), courbe(), points_pour(), ecart(), test_points_de_la_courbe(), test_points_decales_ou_impossibles(), test_dessin_ne_plante_pas() (+1 more)

### Community 119 - "ecrire_signal()"
Cohesion: 0.12
Nodes (10): ecrire_signal(), m(), surveiller(), scenario(), scenario(), scenario(), test_trois_secondes_de_suite_trop_chaud(), scenario() (+2 more)

### Community 120 - "test_processus_vivant_sous_windows()"
Cohesion: 0.16
Nodes (7): _importer_adlx(), _importer_nvml(), processus_vivant(), _vivant_windows(), test_processus_vivant(), test_processus_vivant_sous_windows(), test_processus_vivant_sous_windows_sans_os_kill()

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.25
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 124 - "LienSurveillant"
Cohesion: 0.26
Nodes (3): LienSurveillant, test_processus_du_surveillant_pour_de_vrai(), test_fin_normale_seulement_si_origine_remise()

### Community 125 - "test_fonctions_de_windows()"
Cohesion: 0.18
Nodes (6): portable(), batterie(), prevenu_en_premier(), priorite_normale(), test_fonctions_de_windows(), __init__()

### Community 126 - "Principal"
Cohesion: 0.23
Nodes (4): Principal, test_heure_du_pc_changee_pendant_une_recherche(), test_reveil_du_pc_apres_une_veille(), test_signal_de_vie_illisible()

### Community 127 - "FenetrePrincipale"
Cohesion: 0.18
Nodes (10): Temperatures, FenetrePrincipale, test_fermer_la_fenetre_met_la_recherche_en_pause(), app(), attendre_fin(), test_arret_d_urgence(), test_recherche_affiche_origine_demande_applique_et_journal(), test_refus_avant_de_commencer() (+2 more)

### Community 128 - "enregistrer"
Cohesion: 0.11
Nodes (12): carte_id(), _ecrire(), enregistrer(), meme_carte(), _poser(), recherche_a_montrer(), decider(), DecisionDemarrage (+4 more)

### Community 129 - "telecharger"
Cohesion: 0.14
Nodes (7): Installateur, installateur(), nettoyer(), telecharger(), Telechargeur, test_installateur_verifie_avant_d_etre_garde(), test_menage_apres_une_mise_a_jour()

### Community 130 - "Placeur"
Cohesion: 0.20
Nodes (9): Placeur, position(), _suivre(), lancer(), Ecran, Choix de l'écran des tests, test_l_utilisateur_peut_la_remettre_ailleurs(), test_position() (+1 more)

### Community 131 - "surveiller()"
Cohesion: 0.29
Nodes (4): _alerter(), _ecrire_atomique(), Silence, surveiller()

### Community 132 - "systeme/ecrans.py"
Cohesion: 0.16
Nodes (12): DISPLAY_DEVICEW, DISPLAYCONFIG_MODE_INFO, DISPLAYCONFIG_PATH_INFO, DISPLAYCONFIG_TARGET_DEVICE_NAME, lire(), _lire(), LUID, MONITORINFOEXW (+4 more)

### Community 133 - "fenetres"
Cohesion: 0.10
Nodes (13): application(), _CarteVide, charger_polices_windows(), coupes(), fenetres(), main(), mesurer_ventilateurs(), _mise_a_jour() (+5 more)

### Community 134 - "Disque"
Cohesion: 0.22
Nodes (4): Disque, disque(), test_fenetre_carte_muette(), test_fenetre_disque_plein()

### Community 135 - "creer_scenario"
Cohesion: 0.09
Nodes (23): HorlogeReelle, creer_scenario(), AdlxInterdit, test_carte_nvidia_d_abord_sans_ouvrir_adlx(), session(), test_carte_muette_a_l_ouverture_jamais_prise_pour_une_carte_verrouillee(), test_carte_muette_pendant_un_essai(), test_origine_dite_remise_seulement_si_elle_l_est() (+15 more)

### Community 136 - ".choisir_ventilateurs"
Cohesion: 0.20
Nodes (10): concerne(), motif_arret(), texte_motif(), choix(), test_autre_carte_jamais_reglee(), test_choix_refuse_pendant_une_recherche_ou_carte_muette(), test_courbe_choisie_ailleurs_jamais_ecrasee(), test_courbe_choisie_effacee_puis_remise() (+2 more)

### Community 137 - "test_tension_bornes.py"
Cohesion: 0.08
Nodes (17): cmd_diagnostic_reel(), lire_tension_nvapi(), lecteur_pour_carte_unique(), LecteurTensionNvapi, Tension lue par NVAPI (lecture seule), FauxLecteur, pilote_avec(), plages_rtx5070() (+9 more)

### Community 138 - ".charger()"
Cohesion: 0.22
Nodes (7): etat_carte(), test_ctrl_c_pendant_un_essai_remet_l_origine(), test_recherche_refusee_si_le_surveillant_ne_demarre_pas(), init(), lanceur(), test_reprise_refusee_sans_terminal(), test_surveillant_surveille_la_temperature()

### Community 139 - "Reference"
Cohesion: 0.33
Nodes (3): Reference, test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 140 - "._passage"
Cohesion: 0.18
Nodes (4): JournalFurmark, meme_carte(), _nombre(), test_meme_carte()

### Community 141 - "CapteursMuets"
Cohesion: 0.15
Nodes (13): CapteursMuets, lire(), capteurs(), test_capteurs_muets_cinq_secondes(), capteurs(), test_carte_qui_ne_revient_pas(), muette(), muette() (+5 more)

### Community 142 - "Windows"
Cohesion: 0.12
Nodes (4): WindowsQuiAttend, Fenetre, WindowsAvecQuelquun, Windows

### Community 143 - "Strategie"
Cohesion: 0.14
Nodes (5): AvecMemoire, fin_avec_memoire(), essai(), Strategie, test_memoire_innocente_rendue()

### Community 144 - "redemarrer"
Cohesion: 0.23
Nodes (5): preparer(), Outils, HorlogeOutils, PiloteNom, redemarrer()

### Community 145 - "Verrouille"
Cohesion: 0.17
Nodes (5): app(), ouvrir(), faire(), piege(), Verrouille

### Community 146 - ".__init__()"
Cohesion: 0.17
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 149 - "HorlogeVirtuelle"
Cohesion: 0.27
Nodes (5): HorlogeVirtuelle, test_lecture_refaite_dix_fois(), test_origine_remise_apres_plusieurs_tentatives(), test_patienter_garde_le_signal_de_vie(), battement()

### Community 150 - "test_puces_integrees.py"
Cohesion: 0.08
Nodes (20): JeuAilleurs, OutilEnPanne, separer(), chercher(), test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge(), test_jeu_verifie_puis_joue_pendant_le_test_long(), test_mode_3_finit_par_trouver() (+12 more)

### Community 151 - "fin_de_recherche"
Cohesion: 0.29
Nodes (7): fin_de_recherche(), essai(), test_correction_mesuree_avant_la_validation(), test_mesure_puis_validation_du_reglage_avec_ses_marges(), test_plus_rien_a_essayer(), test_trois_petits_reculs_puis_des_reculs_qui_doublent(), test_trop_chaud_baisse_trois_fois_la_puissance_puis_recule()

### Community 152 - "Outils de test retenus"
Cohesion: 0.33
Nodes (5): Licences des quatre outils de test, Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus, Installation automatique des outils, Versions et empreintes figées des outils

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 155 - "saisir_dans_la_fenetre"
Cohesion: 0.20
Nodes (3): saisir_dans_la_fenetre(), test_fenetre_overclocking_bornee(), test_fenetre_undervolting_nvidia()

### Community 158 - "test_aucune_commande_de_windows_sans_chemin_complet"
Cohesion: 0.25
Nodes (3): _codage_console(), executer_systeme(), test_aucune_commande_de_windows_sans_chemin_complet()

### Community 164 - "garde_materiel.py"
Cohesion: 0.50
Nodes (3): decision(), main(), Jamais de vrai matériel depuis Claude

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 167 - "ouvrir_pilote"
Cohesion: 0.25
Nodes (4): ouvrir_pilote(), _restaurer_une_fois(), test_bonne_carte_surveillee(), test_temperature_illisible_le_surveillant_continue()

### Community 169 - "pause_au_test"
Cohesion: 0.29
Nodes (3): pause_au_test(), sur_session(), sur_session()

### Community 170 - "Path"
Cohesion: 0.18
Nodes (8): betas_voulues(), dossier_installe(), fenetre_affichee(), garder_betas(), signaler_fenetre(), test_betas_dans_l_onglet_options(), test_betas_par_defaut_et_choix_abime(), test_ouverture_de_la_nouvelle_version()

### Community 175 - "Ventilateurs"
Cohesion: 0.40
Nodes (3): lire(), tous(), Ventilateurs

### Community 177 - "choisi"
Cohesion: 0.40
Nodes (3): choisi(), voulu(), lire_texte()

### Community 191 - "scores"
Cohesion: 0.33
Nodes (4): scores(), test_carte_qui_finit_de_chauffer_pendant_un_essai(), test_reference_carte_qui_finit_de_chauffer(), test_scores_disperses_deux_passages_de_plus()

### Community 192 - "28 langues"
Cohesion: 0.50
Nodes (4): Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, 28 langues

### Community 193 - "bornes_personnalisees"
Cohesion: 0.40
Nodes (3): bornes_personnalisees(), test_plafond_personnalise_jamais_au_dela_de_ce_que_la_carte_peut_atteindre(), test_bornes_personnalisees_gardent_les_securites()

### Community 194 - "test_ouverture_de_la_version_publiee"
Cohesion: 0.40
Nodes (3): test_ouverture_de_la_version_publiee(), creer(), arreter()

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2037 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **44 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Mode` connect `Mode` to `materiel.py`, `test_cas_limites_moteur.py`, `Verdicts et critères`, `Session de recherche`, `CarteReelle`, `creer_carte`, `lire_journal`, `Avancée gardée et arrêts`, `Recherche sur vraie carte`, `Fenêtre principale`, `appliquer_personnalise`, `Navigateurs`, `Interface matérielle et garde`, `Réglages déjà trouvés`, `Traductions et affichage`, `Marque`, `Pilote NVIDIA (NVML)`, `Options du mode 1`, `Tests limites des stratégies`, `Cartes de la fenêtre`, `Recherche, rapport et surveillant`, `Tests limites généraux`, `test_accueil.py`, `Éléments de la fenêtre`, `Tests des outils réels`, `Reglage`, `test_pannes_rares.py`, `carte_pour`, `active`, `en_pleine_recherche`, `lire_ticket()`, `test_mise_a_jour.py`, `LienGardien`, `test_limite_puissance_fixe.py`, `ResultatMode`, `Any`, `FenetrePrincipale`, `enregistrer`, `fenetres`, `creer_scenario`, `.choisir_ventilateurs`, `test_tension_bornes.py`, `test_puces_integrees.py`, `ouvrir_pilote`, `bornes_personnalisees`, `test_portable_debranche_pendant_la_recherche`?**
  _High betweenness centrality (0.113) - this node is a cross-community bridge._
- **Are the 255 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 255 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `materiel.py` be split into smaller, more focused modules?**
  _Cohesion score 0.03425884460367219 - nodes in this community are weakly interconnected._
- **Why does `Reglage` connect `Reglage` to `materiel.py`, `test_cas_limites_moteur.py`, `Mode`, `Verdicts et critères`, `Session de recherche`, `lire_journal`, `Avancée gardée et arrêts`, `PiloteAdlx`, `appliquer_personnalise`, `Interface matérielle et garde`, `Réglages déjà trouvés`, `Marque`, `Essai de réglages et fichiers abîmés`, `Pilote NVIDIA (NVML)`, `Options du mode 1`, `Tests limites des stratégies`, `Recherche, rapport et surveillant`, `Tests limites généraux`, `test_accueil.py`, `_avec_marges`, `test_pannes_rares.py`, `carte_pour`, `active`, `test_cas_limites_nvidia.py`, `PointsVentilateurs`, `ResultatMode`, `amd_adlx.py`, `enregistrer`, `creer_scenario`, `test_tension_bornes.py`, `bornes_personnalisees`?**
  _High betweenness centrality (0.063) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_cas_limites_moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06968641114982578 - nodes in this community are weakly interconnected._