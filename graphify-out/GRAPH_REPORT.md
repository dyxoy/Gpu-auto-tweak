# Graph Report - Gpu-auto-tweak  (2027-01-01)

## Corpus Check
- 269 files · ~597,504 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 38 file(s) not represented in the graph (top: .isl 10, .toml 5, .ttf 5)

## Summary
- 6442 nodes · 20557 edges · 200 communities (155 shown, 45 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2666 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b68142c5`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- pathlib
- test_cas_limites_moteur.py
- Outils de test réels
- amd_adlx.py
- Journal
- test_anciennes_versions.py
- Session
- .executer_charge
- test_chemins_rares.py
- test_optimiser_ventilateurs.py
- test_systeme_windows.py
- lire_journal
- preparer
- materiel.py
- PiloteAdlx
- pawnio.py
- test_navigateurs.py
- PiloteGPU
- test_ventilateurs.py
- Imitation de NVML
- accueil.py
- Mode
- GPU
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
- activer
- Gardien des ventilateurs (Rust)
- .__init__
- _rechercher
- test_compteurs_gpu.py
- Tests limites généraux
- systeme/ecrans.py
- tr
- lire_json
- Tests des outils réels
- CapteursMuets
- CarteReelle
- StrategieAmd
- reprise_auto.py
- Ventilateurs : accès Linux (Rust)
- JSON et courbe (Rust)
- contextlib
- resultats.py
- test_pawnio.py
- FenetreAccueil
- test_essai_reglages.py
- Publication GitHub
- CarteSimulee
- Groupe
- test_cas_limites_surveillant.py
- Soufflerie
- test_cas_limites_outils.py
- ADLX_RESULT
- Lecture du journal
- .__init__
- TestsVentilateurs
- Garde des ventilateurs
- Ventilateurs AMD simulés
- Fausse bibliothèque NVML (Rust)
- Mises à jour
- test_amd_reel.py
- Contrôle des traductions
- Contrôles GitHub
- Reference
- essai_outils.py
- test_onglet_ventilateurs.py
- steps
- BarreBas
- simulation/__init__.py
- test_mise_a_jour.py
- test_jeu_supertuxkart.py
- PointsVentilateurs
- test_robustesse.py
- test_liaison_adlx.py
- ArretSecurite
- .avec
- Reglage
- EditeurCourbe
- restaurer()
- LienGardien
- test_chasse_nvidia.py
- puces_integrees.py
- charger
- nvml.rs
- Horloge
- CarteEssai
- PanneauEcrans
- adlx_simule.py
- Temps
- test_fenetres_de_windows()
- environnement.py
- test_scripts_pc.py
- re
- PageVentilateurs
- mise_a_jour.py
- creer_carte
- ADLX_RESULT
- ResultatRecherche
- attributes
- creer_scenario
- test_essai_outils.py
- Conducteur et gardien en Rust
- attributes (carte_validee.yml)
- test_cas_limites_strategies.py
- ConseillerOllama
- traduction.yml
- erreur_imprevue
- main
- langues_windows
- verifier_ecritures.py
- resultat_communaute.yml
- _Copie
- verifier_jeton
- test_cas_limites_nvidia.py
- ._passage
- sur_ecran
- resultats.py
- decompresser
- Ecran
- sur_session
- ventilation.py
- serveur
- Disque
- SystemServices
- Principal
- test_reglage_personnalise.py
- ManualPowerTuning
- chercher
- Script
- seuil_memoire
- test_extinction.py
- subprocess
- conseiller.py
- Verrouille
- .__init__()
- FausseDxcore
- afficher
- LecteurTensionNvapi
- reglages_de_tout_le_monde
- essai_installateur.ps1
- Bureau
- Mode 1 : overclocking
- FauxInstallateur
- test_ecran_des_tests.py
- test_vrai_windows.py
- _Reponse
- FauxKernel32
- main
- Acces<C, F>
- Interfaces des fabricants (NVML, ADLX) au lieu d'A
- test_puces_integrees.py
- Bibliotheque
- faux-nvml
- gpu-tuner
- gpu-tuner-ventilateurs
- Un seul point d'écriture des réglages
- Metriques
- CLAUDE.md
- ResultatMode
- LienSurveillant
- test_accueil.py
- fin_de_recherche
- fenetre
- Types de charge (lourde, légère, créneaux, score, jeu, VRAM)
- MortDuProcessus
- cli.py
- Kernel32Simule
- Banc
- Critères de non concluant
- ListeLangues
- garde_materiel.py
- Plage
- Menu « Options » du mode 1 (cœur, mémoire, undervolting)
- test_tests_pc.py

## God Nodes (most connected - your core abstractions)
1. `Mode` - 351 edges
2. `tr()` - 234 edges
3. `creer_carte()` - 227 edges
4. `Reglage` - 219 edges
5. `Options` - 187 edges
6. `rechercher_en_simulation()` - 175 edges
7. `pilote_pour()` - 164 edges
8. `Duree` - 155 edges
9. `FenetreAccueil` - 152 edges
10. `Session` - 136 edges

## Surprising Connections (you probably didn't know these)
- `Journal` --implements--> `Journal écrit avant application`  [INFERRED]
  gpu_tuner/journal.py → SPEC.md
- `PauseDemandee` --implements--> `Pause immédiate et reprise`  [INFERRED]
  gpu_tuner/moteur.py → SPEC.md
- `Regulateur` --implements--> `Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C)`  [INFERRED]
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

## Communities (200 total, 45 thin omitted)

### Community 0 - "pathlib"
Cohesion: 0.06
Nodes (13): ecrire_atomique(), noter(), noter_fin(), ouvrir_gpu_tuner(), main(), refus(), _ligne(), pawnio_jamais_lance() (+5 more)

### Community 1 - "test_cas_limites_moteur.py"
Cohesion: 0.03
Nodes (68): conseil_restauration(), Fin, piege(), executer_piege(), lignes(), mesure(), scores(), test_arret_entre_deux_essais_rien_n_est_ecrit() (+60 more)

### Community 2 - "Outils de test réels"
Cohesion: 0.07
Nodes (23): Contexte, OutilDeTest, OutilInutilisable, Tic, fermer(), LIMITES_DE_BASE, pause(), suivre() (+15 more)

### Community 3 - "amd_adlx.py"
Cohesion: 0.11
Nodes (10): _Connexion, ErreurAdlx, _nom(), _ok(), lue(), _plage(), _ReglageAutomatique, hacher_identifiant() (+2 more)

### Community 4 - "Journal"
Cohesion: 0.06
Nodes (41): Journal, banc_simule(), EtatPoste, SystemeSimule, diagnostic(), test_parsec_ouvert_avertit_sans_bloquer(), test_sans_acces_a_distance_pas_d_avertissement(), test_vraie_session_de_bureau_a_distance_toujours_refusee() (+33 more)

### Community 5 - "test_anciennes_versions.py"
Cohesion: 0.27
Nodes (4): ouvrir(), test_recherche_commencee_avec_une_ancienne_version(), verdicts(), Schtasks

### Community 6 - "Session"
Cohesion: 0.04
Nodes (76): Jugement, juger(), empeche(), manque_un_passage(), _motif(), passages_compares(), ResultatCharge, variation_normale() (+68 more)

### Community 7 - ".executer_charge"
Cohesion: 0.06
Nodes (3): PauseDemandee, Systeme, test_portable_debranche_pendant_une_charge()

### Community 8 - "test_chemins_rares.py"
Cohesion: 0.05
Nodes (19): TravailleurReel, EtapeTrouvee, app(), desinstaller(), executer(), Fenetre, ouvrir(), faire() (+11 more)

### Community 9 - "test_optimiser_ventilateurs.py"
Cohesion: 0.07
Nodes (35): ArretRecherche, PiloteChange, GardePuissance, test_limite_de_puissance_remise_a_l_ouverture(), arrete(), essais_pour(), outils(), suivre_les_charges() (+27 more)

### Community 10 - "test_systeme_windows.py"
Cohesion: 0.04
Nodes (47): LecteurPdh, nom_processus_windows(), portable(), alimentation(), analyser_evenements(), batterie(), correspondants(), diagnostic_systeme() (+39 more)

### Community 11 - "lire_journal"
Cohesion: 0.05
Nodes (33): lire_journal(), demandee(), app(), attendre(), chercher(), en_pleine_recherche(), erreur_a(), sur_session() (+25 more)

### Community 12 - "preparer"
Cohesion: 0.08
Nodes (38): analyser(), mode_materiel(), creer_tache(), reprise_automatique(), test_pause_pendant_la_preparation_de_blender(), test_windows_redemarre_pendant_une_recherche(), test_seconde_recherche_refusee_sans_rien_toucher(), test_carte_ou_windows_inaccessibles() (+30 more)

### Community 13 - "materiel.py"
Cohesion: 0.08
Nodes (25): demarrage_sans_fenetre(), _armer_reprise(), _chemins_notes(), demarrage(), _depart_communaute(), desarmer_reprise(), dossier_materiel(), _eteindre_apres_delai() (+17 more)

### Community 15 - "pawnio.py"
Cohesion: 0.12
Nodes (5): executer(), installe(), Pawnio, test_aucun_test_ne_l_installe(), test_lance_sans_fenetre_et_seulement_s_il_est_intact()

### Community 16 - "test_navigateurs.py"
Cohesion: 0.06
Nodes (32): avec_puce(), _lire_note(), Navigateurs, nom_affiche(), _programmes(), _racine(), Registre, remettre() (+24 more)

### Community 17 - "PiloteGPU"
Cohesion: 0.07
Nodes (20): PiloteGPU, charge_furmark(), etape1(), etape2(), _garde(), Sortie, _test14(), _test15() (+12 more)

### Community 18 - "test_ventilateurs.py"
Cohesion: 0.05
Nodes (47): ecrire_materiel(), main(), arreter(), attendre_arret(), choisir(), commande(), en_marche(), lancer() (+39 more)

### Community 19 - "Imitation de NVML"
Cohesion: 0.07
Nodes (6): _Memoire, NvmlSimule, _Pci, _Utilisation, NvmlMuette, Verrouillee

### Community 20 - "accueil.py"
Cohesion: 0.03
Nodes (72): etapes_courtes(), resume_reglage(), texte_stables(), appliquer_sens(), Fin, a_traduire(), accoler(), active() (+64 more)

### Community 21 - "Mode"
Cohesion: 0.05
Nodes (36): ConseillerScripte, Mode, meilleur_trouve(), RefusReglage, ecritures_hors_bornes(), environnement(), test_origine_pas_vraiment_remise_vue_par_la_relecture(), test_plafond_illisible_ne_fait_pas_croire_a_un_echec() (+28 more)

### Community 23 - ".__init__"
Cohesion: 0.09
Nodes (24): banc(), creer(), test_diagnostic_de_la_carte_en_texte(), app(), carte_neuve(), carte_reglable(), copie(), surveille() (+16 more)

### Community 24 - "Installation automatique des outils"
Cohesion: 0.08
Nodes (26): preparer(), noter_chemins_outils(), FauxGitHub, empreinte(), fabrique(), creer(), fichier(), manifeste_faux() (+18 more)

### Community 25 - "Conducteur des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (45): Acces, autre_carte_ou_carte_non_reglable(), autre_logiciel_on_lui_laisse_la_place(), Banc, BOUGE_C, carte_absente_cherchee_de_moins_en_moins_souvent(), carte_muette_puis_revenue(), carte_qui_refuse_a_la_fin_le_gardien_insiste() (+37 more)

### Community 26 - "Pilote NVIDIA (NVML)"
Cohesion: 0.06
Nodes (7): essayer(), diagnostic_gpu_tuner(), PiloteNvml, decalage(), lire(), tous(), Capacite

### Community 27 - "test_cas_limites_resultats.py"
Cohesion: 0.08
Nodes (27): _aussi_pousse(), etapes_trouvees(), origine_de(), rapport(), retenu(), watts_de(), fin(), test_bruit_annonce_selon_les_watts() (+19 more)

### Community 28 - "Ventilateurs : accès Windows (Rust)"
Cohesion: 0.06
Nodes (45): alleger(), Bibliotheque, Classe, CREATE_NEW_PROCESS_GROUP, CreateWindowEx, DefWindowProc, DETACHED_PROCESS, detacher() (+37 more)

### Community 29 - "SPEC.md"
Cohesion: 0.13
Nodes (21): Arrêt involontaire transformé en pause, Résultats de la communauté par tickets GitHub, « Appliquer ce qui est déjà trouvé », « Éteindre le PC quand c'est fini », Réglage remis au démarrage de Windows, Recherche à gros pas puis dichotomie, Critères d'instabilité, Interface pour débutants (+13 more)

### Community 30 - "Ventilateurs : fichiers et lancement (Rust)"
Cohesion: 0.05
Nodes (38): Motif, AutreCarte, AutreLogiciel, NonReglables, SansGardien, ARRET, arret_demande(), Choix (+30 more)

### Community 31 - "Tests d'installation"
Cohesion: 0.09
Nodes (36): Etat, test_archive_et_programme_verifies_tous_les_deux(), test_fichier_refuse_vraiment_efface(), test_registre_des_outils_installes_apres_une_desinstallation(), test_signataire_compare_exactement(), test_winget_ignore_s_il_telecharge_hors_editeur(), archive_zip(), FausseSignature (+28 more)

### Community 32 - "StrategieNvidia"
Cohesion: 0.09
Nodes (16): arrondir_bas(), StrategieNvidia, tient(), tient(), mesure(), test_memoire_comparee_au_coeur_d_origine_avec_la_puissance_du_mode(), test_mode_1_garde_tel_quel(), test_mode_2_trop_de_watts_avant_la_validation() (+8 more)

### Community 33 - "Gestionnaire d'outils"
Cohesion: 0.07
Nodes (12): Detecteur, Executeur, GestionnaireOutils, GitHub, Ligne, _mauvaise_empreinte(), RapportInstallation, sha256() (+4 more)

### Community 34 - "Carte et garde des ventilateurs (Rust)"
Cohesion: 0.09
Nodes (26): Carte, Erreur, Absente, Illisible, Nvml, Refus, Limites, Suivi (+18 more)

### Community 35 - "Téléchargements HTTPS"
Cohesion: 0.06
Nodes (42): dossier_programme(), emplacement_permis(), gestionnaire_reel(), inclure(), OutilsIndisponibles, _premier(), programmes_windows(), trouver() (+34 more)

### Community 36 - "Interface technique"
Cohesion: 0.06
Nodes (18): dossier_demande(), FenetrePrincipale, montrer(), _montrer_erreurs(), crochet(), prevenir_avant_l_extinction(), Travailleur, noter() (+10 more)

### Community 37 - "activer"
Cohesion: 0.08
Nodes (19): activer(), choix_garde(), code_pour(), garder_choix(), langue_systeme(), lire(), afficher(), coupes() (+11 more)

### Community 38 - "Gardien des ventilateurs (Rust)"
Cohesion: 0.07
Nodes (36): arreter(), attendre_pret(), bientot(), carte_muette_un_instant(), CHAUD_C, Delais, delais(), DEMARRAGE (+28 more)

### Community 39 - ".__init__"
Cohesion: 0.04
Nodes (25): taille_initiale(), CarteDemo, betas_voulues(), _CarteVide, mesurer_ventilateurs(), ouvrir_boite(), montrer(), preparer() (+17 more)

### Community 40 - "_rechercher"
Cohesion: 0.10
Nodes (14): afficher(), _etape(), _afficher(), _banc(), _point_chaud_empeche(), _rechercher(), observer(), tester_ventilateurs() (+6 more)

### Community 41 - "test_compteurs_gpu.py"
Cohesion: 0.07
Nodes (24): FilSuivi, par_processus(), PDH_FMT_COUNTERVALUE, PDH_FMT_COUNTERVALUE_ITEM_W, Releve, separer(), SuiviGpu, _Valeur (+16 more)

### Community 42 - "Tests limites généraux"
Cohesion: 0.07
Nodes (39): signataire_conforme(), decider(), DecisionDemarrage, sans_pilote(), _Jeton, _nouveau_jeton(), dossier_windows(), _carte_reglee() (+31 more)

### Community 43 - "systeme/ecrans.py"
Cohesion: 0.12
Nodes (15): choisi(), DISPLAY_DEVICEW, DISPLAYCONFIG_MODE_INFO, DISPLAYCONFIG_PATH_INFO, DISPLAYCONFIG_TARGET_DEVICE_NAME, garder(), lire(), _lire() (+7 more)

### Community 44 - "tr"
Cohesion: 0.07
Nodes (21): _bouton(), _carte_mode(), CaseReglage, pourcent(), ouvrir(), _label(), PanneauBetas, tr() (+13 more)

### Community 45 - "lire_json"
Cohesion: 0.11
Nodes (12): ecrire_json(), lire_json(), _refuser(), _age(), _carte_prete(), _demarrage_seul(), muette(), fermer_pilote() (+4 more)

### Community 46 - "Tests des outils réels"
Cohesion: 0.09
Nodes (47): test_blender_sans_fichier_de_sortie(), test_controle_de_memoire_arrete_a_la_seconde(), test_controle_de_memoire_bonne_carte_a_moitie_chargee(), test_furmark_ferme_avant_80_pour_cent(), test_journal_de_furmark_absent(), test_nombre_de_creneaux(), test_petit_gpu_du_processeur_n_arrete_pas_la_recherche(), test_vraie_sortie_de_blender_toujours_lue() (+39 more)

### Community 47 - "CapteursMuets"
Cohesion: 0.15
Nodes (12): CapteursMuets, lire(), capteurs(), test_capteurs_muets_cinq_secondes(), capteurs(), test_carte_qui_ne_revient_pas(), muette(), test_origine_remise_avant_le_verdict() (+4 more)

### Community 48 - "CarteReelle"
Cohesion: 0.07
Nodes (25): CarteMuette, CarteReelle, _vraie_carte(), concerne(), _bloquer(), occupe(), Verrou, Une seule recherche ou écriture à la fois (+17 more)

### Community 49 - "StrategieAmd"
Cohesion: 0.20
Nodes (5): StrategieAmd, test(), test_amd_but_du_mode_avant_la_validation(), test_amd_marges_vers_l_origine_jamais_au_dela(), test_amd_mode_3_un_peu_plus_de_tension_si_la_carte_ralentit()

### Community 50 - "reprise_auto.py"
Cohesion: 0.05
Nodes (35): _codage_console(), executer_systeme(), lecture_seule(), complete(), powershell(), commande_gpu_tuner(), commande_relance(), compter_reprise() (+27 more)

### Community 51 - "Ventilateurs : accès Linux (Rust)"
Cohesion: 0.08
Nodes (16): Reveil, Dossier, FinDeSession, Heure, Bibliotheque, detacher(), dlclose(), dlopen() (+8 more)

### Community 52 - "JSON et courbe (Rust)"
Cohesion: 0.09
Nodes (18): ARRET_APRES_S, ARRET_C, Courbe, HYSTERESIS_C, meme_vitesse_que_le_logiciel(), PLEIN_C, Regulateur, Json (+10 more)

### Community 53 - "contextlib"
Cohesion: 0.15
Nodes (10): cartes_amd(), cartes_nvidia(), choisir(), importer(), _infos(), muette(), ouvrir(), rouvrir() (+2 more)

### Community 54 - "resultats.py"
Cohesion: 0.04
Nodes (43): InfoGPU, au_demarrage(), avancee_recherche(), carte_id(), _chemin(), duree_estimee(), _ecrire(), enregistrer() (+35 more)

### Community 55 - "test_pawnio.py"
Cohesion: 0.08
Nodes (18): PawnioAbsent, PointChaud, Installateur, marque(), test_celui_de_l_utilisateur_n_est_jamais_retire(), test_desinstallation(), test_la_fenetre_lit_celui_de_l_utilisateur(), test_plantage_du_pc_puis_reprise() (+10 more)

### Community 56 - "FenetreAccueil"
Cohesion: 0.05
Nodes (12): FenetreAccueil, afficher(), fini(), seconde(), choisir(), _Verification, _vider(), duree_revalidation() (+4 more)

### Community 57 - "test_essai_reglages.py"
Cohesion: 0.16
Nodes (14): test_cases_du_bas(), test_journal_illisible_pendant_l_affichage(), charge_simulee(), resultats(), rtx50(), test_commande_sans_confirme_ne_touche_a_rien(), test_decalage_deja_en_place_rien_n_est_ecrit(), test_etape1_complete() (+6 more)

### Community 58 - "Publication GitHub"
Cohesion: 0.05
Nodes (37): concurrency, default, description, required, CONFIRMATION, GH_TOKEN, GITHUB_TOKEN, QT_QPA_PLATFORM (+29 more)

### Community 59 - "CarteSimulee"
Cohesion: 0.06
Nodes (17): _amd_valeurs(), c0(), CarteSimulee, creer_amd(), creer_nvidia(), EvenementWindows, grille_v(), _identite() (+9 more)

### Community 60 - "Groupe"
Cohesion: 0.09
Nodes (12): commande_reelle(), Groupe, LIMITES, test_consignes_donnees_a_windows(), _fonction(), test_programmes_ouverts_par_l_outil(), __init__(), ouvrir() (+4 more)

### Community 61 - "test_cas_limites_surveillant.py"
Cohesion: 0.05
Nodes (27): alerte(), lien(), Processus, Temps, temps(), test_battement(), test_bonne_carte_surveillee(), test_demarrage_du_surveillant() (+19 more)

### Community 62 - "Soufflerie"
Cohesion: 0.17
Nodes (8): lancer_detache(), Soufflerie, Lien, test_amd_coupe_net_pendant_un_refroidissement(), test_gardien_absent_ou_disparu(), test_gardien_pret_avant_l_ecriture_et_arrete_apres(), test_ventilateurs_pas_rendus_le_gardien_insiste(), test_vrai_gardien()

### Community 63 - "test_cas_limites_outils.py"
Cohesion: 0.10
Nodes (22): lire_depuis(), taille(), furmark_a_deux(), fabrique(), test_charge_sur_le_petit_gpu_vue(), test_controle_de_memoire_qui_n_ecrit_rien(), fabrique(), test_derniere_ligne_de_furmark_entiere() (+14 more)

### Community 64 - "ADLX_RESULT"
Cohesion: 0.14
Nodes (3): ManualGraphicsTuning2, ManualVRAMTuning2, _plage()

### Community 65 - "Lecture du journal"
Cohesion: 0.11
Nodes (11): ContenuJournal, _entier(), _nombre(), _reference(), _refroidissement(), _reglage(), _serialiser(), _texte() (+3 more)

### Community 66 - ".__init__"
Cohesion: 0.12
Nodes (12): c_nvmlClockOffset_t, appel(), NvmlRedemarre, _c(), carte_qui_refuse(), refus(), test_plage_de_puissance_impossible(), test_puissance_absente_ou_carte_qui_ne_repond_pas() (+4 more)

### Community 67 - "TestsVentilateurs"
Cohesion: 0.13
Nodes (6): Temperatures, suite(), _frequence(), _temperature(), TestsVentilateurs, Palier

### Community 68 - "Garde des ventilateurs"
Cohesion: 0.07
Nodes (25): ErreurPilote, GardeVentilateurs, arretes(), au_demarrage(), _bonne_carte(), choisir(), commande(), remettre_courbe() (+17 more)

### Community 69 - "Ventilateurs AMD simulés"
Cohesion: 0.14
Nodes (4): _Base, ManualFanTuning, ManualFanTuningState, ManualFanTuningStateList

### Community 70 - "Fausse bibliothèque NVML (Rust)"
Cohesion: 0.23
Nodes (25): ARGUMENT, chemin(), ecrire(), lire(), nvmlDeviceGetCount_v2(), nvmlDeviceGetFanControlPolicy_v2(), nvmlDeviceGetHandleByIndex_v2(), nvmlDeviceGetMinMaxFanSpeed() (+17 more)

### Community 71 - "Mises à jour"
Cohesion: 0.11
Nodes (7): FenetreMiseAJour, _Fil, mettre_a_jour(), beta_a_proposer(), Version, _mise_a_jour(), test_nouvelle_version()

### Community 72 - "test_amd_reel.py"
Cohesion: 0.09
Nodes (29): texte_carte_inaccessible(), ChoixImpossible, AdlxSimule, AdlxInterdit, fermee(), pousser(), preparer(), puce_ryzen() (+21 more)

### Community 73 - "Contrôle des traductions"
Cohesion: 0.14
Nodes (14): attendus(), _constante(), controler(), controler_notifications(), _controler_texte(), _ecriture(), _fichiers(), lire_code() (+6 more)

### Community 74 - "Contrôles GitHub"
Cohesion: 0.07
Nodes (26): QT_QPA_PLATFORM, jobs, tests, os, name, on, pull_request, push (+18 more)

### Community 75 - "Reference"
Cohesion: 0.23
Nodes (6): Reference, test_ce_que_note_la_reference(), capteurs(), test_reference_abimee_mesuree_de_nouveau(), test_haut_de_courbe_vient_du_score_si_la_charge_legere_tourne_plus_bas(), test_reference_d_un_ancien_journal_sans_frequences_hautes()

### Community 76 - "essai_outils.py"
Cohesion: 0.18
Nodes (9): decrire(), essai(), Mesure, mesurer(), _plage(), preparer_blender(), type_appareil(), version_la_plus_recente() (+1 more)

### Community 77 - "test_onglet_ventilateurs.py"
Cohesion: 0.14
Nodes (10): attendre(), CarteLente, faire_les_tests(), test_arreter_les_tests(), test_autre_reglage_applique_depuis_les_tests(), test_courbe_a_la_souris_et_au_clavier(), test_fenetre_fermee_ou_windows_qui_s_eteint(), test_outils_introuvables_dit() (+2 more)

### Community 78 - "steps"
Cohesion: 0.08
Nodes (25): GITHUB_TOKEN, PYTHONUTF8, jobs, windows, name, on, pull_request, workflow_dispatch (+17 more)

### Community 80 - "simulation/__init__.py"
Cohesion: 0.04
Nodes (24): Horloge, HorlogeReelle, NVMLError, motif_evenement(), test_carte_muette_a_l_ouverture_jamais_prise_pour_une_carte_verrouillee(), test_carte_muette_pendant_un_essai(), test_releves_trop_rares_ou_long_silence_refuses(), test_signal_de_vie_pendant_une_lecture_lente_de_windows() (+16 more)

### Community 81 - "test_mise_a_jour.py"
Cohesion: 0.14
Nodes (17): attendre(), fenetre(), installe(), lu(), ouvrir(), test_a_jour_ou_hors_ligne(), test_annuler_seulement_pendant_le_telechargement(), quand() (+9 more)

### Community 82 - "test_jeu_supertuxkart.py"
Cohesion: 0.12
Nodes (20): images_par_seconde_stk(), JeuSuperTuxKart, test_chaque_lancement_a_ses_fichiers(), test_nombre_de_courses(), test_rapport_de_course(), fabrique_jeu(), fabrique(), ecrire() (+12 more)

### Community 83 - "PointsVentilateurs"
Cohesion: 0.13
Nodes (3): _lu(), _mesure(), PointsVentilateurs

### Community 84 - "test_robustesse.py"
Cohesion: 0.21
Nodes (12): lancer(), test_activite_utilisateur_refait_le_test(), test_capteurs_muets(), test_fonction_absente_mode_impossible_explique(), test_frequence_visee_non_atteinte(), test_pilote_qui_applique_une_autre_valeur(), test_pilote_qui_change_de_version(), test_pilote_qui_refuse_une_valeur() (+4 more)

### Community 85 - "test_liaison_adlx.py"
Cohesion: 0.11
Nodes (7): _carte(), diagnostic_amd(), _lire(), ouvrir_adlx(), test_diagnostic_amd_carte_dediee_et_gpu_integre_sans_rien_ecrire(), test_diagnostic_amd_sans_pilote_amd(), test_noms_absents_de_la_vraie_bibliotheque_signales()

### Community 86 - "ArretSecurite"
Cohesion: 0.18
Nodes (8): HorlogeVirtuelle, ArretSecurite, CapteursPerdus, test_type_de_l_erreur(), test_lecture_refaite_dix_fois(), test_origine_remise_apres_plusieurs_tentatives(), test_patienter_garde_le_signal_de_vie(), battement()

### Community 87 - ".avec"
Cohesion: 0.15
Nodes (6): _avec_marges(), test_marges_prises_vers_l_origine_jamais_au_dela(), marges(), marges(), test_jamais_negatif(), test_rtx5070_partie6()

### Community 88 - "Reglage"
Cohesion: 0.04
Nodes (13): Reglage, ResultatEssai, Bornes, Strategie, test(), essai(), test_essai_connu_pas_refait(), tentative() (+5 more)

### Community 90 - "restaurer()"
Cohesion: 0.08
Nodes (22): _alerter(), _ecrire_atomique(), _importer_adlx(), _importer_nvml(), lire_temperature(), processus_vivant(), restaurer(), Silence (+14 more)

### Community 91 - "LienGardien"
Cohesion: 0.12
Nodes (10): _veilleur(), gardien(), EssaisEnCours, GardienPerdu, LienGardien, battement(), absent(), veilleur() (+2 more)

### Community 92 - "test_chasse_nvidia.py"
Cohesion: 0.20
Nodes (9): garde_pour(), noms(), test_limites_de_puissance_non_entieres(), test_ordre_de_la_remise_a_l_origine(), test_ordre_des_ecritures_undervolting_vers_overclocking(), test_plafond_pose_par_un_autre_processus_est_enleve(), test_portable_sans_limite_de_puissance_reglable(), test_raisons_de_bridage_avec_l_ancien_nom() (+1 more)

### Community 93 - "puces_integrees.py"
Cohesion: 0.15
Nodes (15): _windows(), _appeler(), _guid(), integrees(), lire(), _objet(), _propriete(), Puce (+7 more)

### Community 94 - "charger"
Cohesion: 0.09
Nodes (21): Licences des quatre outils de test, charger(), domaine_autorise(), github(), ManifesteInvalide, verifier(), Outils écartés (Cinebench, FFXIV, Wukong, PresentMon), Outils de test retenus (+13 more)

### Community 95 - "nvml.rs"
Cohesion: 0.16
Nodes (15): CAPTEUR_GPU, chercher(), CODE_INCONNU, CODES_PASSAGERS, Fonctions, Lire, LireTexte, LireVentilateur (+7 more)

### Community 96 - "Horloge"
Cohesion: 0.15
Nodes (5): test_repos_sans_depasser_ni_reculer(), FauxLanceur, FauxProcessus, Horloge, test_blender_mal_prepare()

### Community 98 - "PanneauEcrans"
Cohesion: 0.15
Nodes (3): ecran_qt(), _isole(), PanneauEcrans

### Community 99 - "adlx_simule.py"
Cohesion: 0.20
Nodes (4): ADLX_GPU_TYPE, MetriquesPrisesEnCharge, appel(), PerformanceMonitoringServices

### Community 100 - "Temps"
Cohesion: 0.16
Nodes (7): DescriptionOutil, Temps, arguments_presentmon(), banc_reel(), OutilScript, Lanceur, test_presentmon_options_deja_validees_sur_le_pc()

### Community 101 - "test_fenetres_de_windows()"
Cohesion: 0.14
Nodes (4): Fenetres, RECT, test_fenetres_de_windows(), texte()

### Community 102 - "environnement.py"
Cohesion: 0.13
Nodes (6): assainir(), lire_registre(), Variables d'environnement dangereuses retirées, test_environnement_une_valeur_illisible_n_empeche_pas_les_autres(), test_environnement_quand_windows_ne_repond_pas(), test_variables_d_environnement_hostiles()

### Community 103 - "test_scripts_pc.py"
Cohesion: 0.13
Nodes (7): test_bat_sans_conversion_de_fins_de_ligne(), test_lanceur_appelle_un_script_existant(), test_lanceur_ascii_et_crlf(), test_lanceur_etiquettes_definies(), test_parties_2_3_ne_reglent_rien(), test_parties_2_3_options_toutes_dans_tests_pc(), test_ps1_en_ascii()

### Community 104 - "re"
Cohesion: 0.15
Nodes (17): test_actions_github_sans_droit_inutile(), test_dependances_de_l_installateur_figees(), test_installateur_et_programmes_compiles(), lire(), options_furmark_utilisees(), test_blender_lanceur_perime_reconnu_et_remplace(), test_blender_liste_des_versions_et_choix_automatique(), test_blender_resultat_json() (+9 more)

### Community 105 - "PageVentilateurs"
Cohesion: 0.07
Nodes (10): PanneauPointChaud, RemarquePate, PageVentilateurs, notee(), noter(), oublier(), remarque(), fenetre() (+2 more)

### Community 106 - "mise_a_jour.py"
Cohesion: 0.05
Nodes (31): Installateur, installateur(), a_proposer(), _controle(), _date(), dossier_installe(), _environnement(), ErreurInstallation (+23 more)

### Community 107 - "creer_carte"
Cohesion: 0.02
Nodes (107): Options, creer_carte(), Duree, rechercher_en_simulation(), rechercher(), sur_session(), test_carte_vraiment_perdue_arrete_la_recherche(), test_plantages_du_pilote_sans_perdre_la_recherche() (+99 more)

### Community 109 - "ResultatRecherche"
Cohesion: 0.22
Nodes (4): _Fil, ResultatRecherche, ecrire(), test_fin_de_recherche_carte_muette_le_pc_s_eteint_quand_meme()

### Community 110 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 111 - "creer_scenario"
Cohesion: 0.08
Nodes (12): TravailleurVentilateurs, creer_scenario(), carte(), test_pilote_mis_a_jour_fenetre_ouverte(), test_reglage_personnalise_sans_recherche_remis_au_demarrage_et_desinstalle(), test_arret_avant_le_debut(), ouvrir(), faire() (+4 more)

### Community 112 - "test_essai_outils.py"
Cohesion: 0.15
Nodes (13): _chemins(), CheminsOutils, exe(), lancer(), rtx50(), test_commande_sans_confirme_ne_lance_rien(), test_partie5_arret_au_dela_de_85_degres(), test_partie5_carte_reglee_au_numero_2() (+5 more)

### Community 113 - "Conducteur et gardien en Rust"
Cohesion: 0.25
Nodes (6): Pièges non évidents du code, PuissanceLimitee, Conducteur et gardien en Rust, Origine remise avec insistance, Limite de puissance du BIOS respectée, Surveillant séparé

### Community 114 - "attributes (carte_validee.yml)"
Cohesion: 0.12
Nodes (15): description, label, multiple, options, placeholder, value, body, attributes (+7 more)

### Community 115 - "test_cas_limites_strategies.py"
Cohesion: 0.07
Nodes (37): amd(), besoin(), Essais, limite(), mode2(), mode3(), test_amd_memoire(), test_amd_mode_1_frequence() (+29 more)

### Community 116 - "ConseillerOllama"
Cohesion: 0.39
Nodes (4): ConseillerOllama, test_ia_ignore_le_mandataire(), test_ia_en_ligne_refusee(), test_ollama_absent_ne_bloque_pas()

### Community 117 - "traduction.yml"
Cohesion: 0.13
Nodes (14): description, label, placeholder, value, body, attributes, id, type (+6 more)

### Community 118 - "erreur_imprevue"
Cohesion: 0.29
Nodes (5): erreur_imprevue(), anonymiser(), nettoyer(), test_rien_de_personnel_dans_ce_qui_est_publie(), test_erreur_impossible_a_noter()

### Community 119 - "main"
Cohesion: 0.29
Nodes (4): main(), test_edition_publiee_ouvre_la_vraie_carte_sans_avertissement(), test_tache_de_demarrage_ne_verifie_jamais(), test_gpu_tuner_exe_demarrage_sans_fenetre()

### Community 120 - "langues_windows"
Cohesion: 0.40
Nodes (3): langues_windows(), _liste_windows(), test_windows_muet()

### Community 121 - "verifier_ecritures.py"
Cohesion: 0.25
Nodes (8): analyser(), analyser_rust(), autorise(), ecriture_bibliotheque(), main(), nom_appele(), texte_constant(), verifier()

### Community 122 - "resultat_communaute.yml"
Cohesion: 0.14
Nodes (13): description, label, value, body, attributes, id, type, validations (+5 more)

### Community 125 - "test_cas_limites_nvidia.py"
Cohesion: 0.13
Nodes (14): garde_de(), refuse(), test_bornes_de_puissance(), test_carte_sans_plafond_possible(), test_codes_passagers_de_la_bibliotheque(), test_fonctions_absentes_n_empechent_pas_les_autres(), test_limite_de_puissance_en_partie_illisible(), test_limite_de_puissance_refusee_a_la_remise() (+6 more)

### Community 126 - "._passage"
Cohesion: 0.11
Nodes (10): analyser_presentmon(), ImagesParSeconde, JournalFurmark, meme_carte(), _nombre(), score_blender(), test_meme_carte(), test_images_les_plus_lentes() (+2 more)

### Community 127 - "sur_ecran"
Cohesion: 0.14
Nodes (3): sur_ecran(), Processus, test_fenetre_deplacee_sur_l_ecran_choisi()

### Community 128 - "resultats.py"
Cohesion: 0.05
Nodes (58): carte_pour(), demarrage_dans(), pilote_pour(), actif(), appliquer(), appliquer_personnalise(), clore_interruption(), _garde() (+50 more)

### Community 129 - "decompresser"
Cohesion: 0.15
Nodes (6): decompresser(), ExecuteurOutils, test_outil_reinstalle_sans_melange_avec_l_ancien(), test_programmes_decompresses_en_dernier(), test_archive_avec_des_dossiers(), test_installateur_qui_ne_rend_pas_la_main()

### Community 130 - "Ecran"
Cohesion: 0.16
Nodes (9): Placeur, position(), _suivre(), lancer(), Ecran, Choix de l'écran des tests, test_l_utilisateur_peut_la_remettre_ailleurs(), test_position() (+1 more)

### Community 132 - "ventilation.py"
Cohesion: 0.07
Nodes (24): Courbe, courbe_pour(), _decalage(), _entier(), _entre(), courbe(), lire_mesures(), Mesures (+16 more)

### Community 133 - "serveur"
Cohesion: 0.33
Nodes (3): boites(), serveur(), installer()

### Community 134 - "Disque"
Cohesion: 0.22
Nodes (4): Disque, disque(), test_fenetre_carte_muette(), test_fenetre_disque_plein()

### Community 135 - "SystemServices"
Cohesion: 0.16
Nodes (4): _MonitoringMulti, _ServicesMulti, appel(), SystemServices

### Community 136 - "Principal"
Cohesion: 0.23
Nodes (4): Principal, test_heure_du_pc_changee_pendant_une_recherche(), test_reveil_du_pc_apres_une_veille(), test_signal_de_vie_illisible()

### Community 137 - "test_reglage_personnalise.py"
Cohesion: 0.08
Nodes (15): choix_propose(), theme(), valeurs_choisies(), bornes_application(), bornes_personnalisees(), test_frequence_maximale_sous_le_minimum_du_pilote(), app(), saisir_dans_la_fenetre() (+7 more)

### Community 139 - "chercher"
Cohesion: 0.19
Nodes (6): chercher(), test_memoire_qui_ne_plante_qu_au_bout_de_quelques_minutes(), test_memoire_retenue_apres_un_essai_long(), test_memoire_trouvee_pres_de_sa_vraie_limite(), test_pause_pendant_la_recherche_de_la_memoire(), test_validation_longue_jamais_refaite_pour_rien()

### Community 142 - "test_extinction.py"
Cohesion: 0.06
Nodes (22): RedemarrageSimule, eteindre(), reprendre_fin(), test_pc_eteint_apres_une_pause_automatique(), test_reprise_programmee_aussi_sur_batterie(), WindowsQuiAttend, test_revalidation_coupee_reprise_comme_revalidation(), test_partage_sans_mesure_et_extinction_absente() (+14 more)

### Community 143 - "subprocess"
Cohesion: 0.06
Nodes (28): Pannes, charger_pilote(), ecrire_signal(), scenario(), scenario(), scenario(), test_kill_9_pendant_la_recherche(), etat_carte() (+20 more)

### Community 144 - "conseiller.py"
Cohesion: 0.13
Nodes (6): analyser_valeur(), ConseillerIA, ouvreur_local(), _SansRedirection, test_analyse_stricte(), test_analyse_valide()

### Community 146 - ".__init__()"
Cohesion: 0.17
Nodes (3): test_lire_les_ecrans(), test_vieux_windows_ou_pas_windows(), User32

### Community 149 - "LecteurTensionNvapi"
Cohesion: 0.06
Nodes (13): lire_tension_nvapi(), LecteurTensionNvapi, LecteurNvapi, LecteurPawnio, _nvapi(), plausible(), Noyau, Nvapi (+5 more)

### Community 153 - "essai_installateur.ps1"
Cohesion: 0.52
Nodes (5): Echec(), Fermer(), Lancer(), Ouvrir(), Suivre-Courbe()

### Community 155 - "Mode 1 : overclocking"
Cohesion: 0.26
Nodes (10): Projet « vibe codé », testé sur RTX 5070 seulement, AMD jamais testé, Les trois modes de recherche, Vibe-coded, tested only on an RTX 5070, AMD never tested, Three search modes, Undervolting par décalage + plafond de fréquence, Mode 1 : overclocking, Mode 2 : overclocking + undervolting, Mode 3 : undervolting, mêmes performances (+2 more)

### Community 157 - "test_ecran_des_tests.py"
Cohesion: 0.09
Nodes (16): noms_ecrans(), attendre(), ouvrir(), Processus, test_choix_garde_et_ecran_debranche(), test_debranche_au_moment_du_clic(), test_disque_plein(), test_ecran_change_pendant_un_test() (+8 more)

### Community 158 - "test_vrai_windows.py"
Cohesion: 0.09
Nodes (20): lancer_reel(), dossier_systeme(), test_programmes_de_windows_par_leur_chemin_complet(), lancee(), attendre(), fenetre_des_ventilateurs(), lancer_python(), pid_ecrit() (+12 more)

### Community 162 - "main"
Cohesion: 0.06
Nodes (30): main(), sortie_utf8(), test_amd_ancienne_expliquee(), test_carte_non_prise_en_charge_expliquee(), test_diagnostic_reel_lecture_seule_sans_phrase(), test_diagnostic_reel_sans_carte_explique(), test_materiel_reel_exige_la_phrase_exacte(), test_materiel_reel_restaurer_sans_phrase_ni_recherche() (+22 more)

### Community 165 - "Interfaces des fabricants (NVML, ADLX) au lieu d'A"
Cohesion: 0.50
Nodes (4): ADLX plutôt qu'Afterburner pour AMD, Signature de code écartée, Trois voies pour régler une carte NVIDIA, Interfaces des fabricants (NVML, ADLX) au lieu d'Afterburner

### Community 177 - "test_puces_integrees.py"
Cohesion: 0.07
Nodes (28): JeuAilleurs, OutilEnPanne, construire(), _r(), chercher(), test_echec_meme_sans_baisser_la_tension(), test_jeu_qui_ne_marche_pas_n_accuse_pas_le_reglage(), charge() (+20 more)

### Community 191 - "Un seul point d'écriture des réglages"
Cohesion: 0.13
Nodes (14): Signaler une carte validée, Règles de contribution, Contrôle automatique des traductions, Définition d'une grande langue, Mots gardés en anglais, Bornes : intersection pilote, mode et nos maxima, Décalages NVIDIA par les fonctions R555+, Un seul point d'écriture des réglages (+6 more)

### Community 193 - "CLAUDE.md"
Cohesion: 0.25
Nodes (5): Écritures seulement par la garde, Publication automatique des démos, Temps virtuel en simulation, Texte de la page d'une démo, Texte de la page d'une vraie version

### Community 197 - "ResultatMode"
Cohesion: 0.24
Nodes (5): _chiffres(), texte_communaute(), ResultatMode, Resume, test_gains_en_mots_simples()

### Community 202 - "LienSurveillant"
Cohesion: 0.14
Nodes (7): LienSurveillant, SurveillantAbsent, test_processus_du_surveillant_pour_de_vrai(), demarrer(), test_pas_de_surveillant_pas_de_recherche(), absent(), test_fin_normale_seulement_si_origine_remise()

### Community 203 - "test_accueil.py"
Cohesion: 0.06
Nodes (40): charger_polices(), _polices_embarquees(), vram_fabricant(), app(), attendre(), fenetre(), test_accueil_trois_boutons_duree_et_sans_jargon(), test_memoire_video_du_fabricant() (+32 more)

### Community 204 - "fin_de_recherche"
Cohesion: 0.10
Nodes (11): AvecMemoire, fin_avec_memoire(), essai(), fin_de_recherche(), essai(), Strategie, test_correction_mesuree_avant_la_validation(), test_memoire_innocente_rendue() (+3 more)

### Community 205 - "fenetre"
Cohesion: 0.09
Nodes (20): app(), attendre(), fenetre(), interrompre(), observateur(), ProcessusTue, test_age_du_reglage(), test_bouton_pendant_le_telechargement_des_outils() (+12 more)

### Community 207 - "Types de charge (lourde, légère, créneaux, score, jeu, VRAM)"
Cohesion: 0.24
Nodes (9): Charge de jeu SuperTuxKart, Types de charge (lourde, légère, créneaux, score, jeu, VRAM), Courbe des ventilateurs (0 tour sous 60 °C, 100 % à 90 °C), Préréglages de ventilation testés à 80 % de puissance, Courbe confiée au pilote AMD, Annexe : carte AMD (jamais essayée), Partie 1 : lecture seule, Partie 5 : outils lancés par le logiciel (+1 more)

### Community 212 - "cli.py"
Cohesion: 0.05
Nodes (32): chemin_lisible(), simulation(), carte_simulee(), cmd_arreter_ventilateurs(), cmd_demarrage(), cmd_desinstallation(), cmd_diagnostic(), cmd_diagnostic_amd() (+24 more)

### Community 217 - "Critères de non concluant"
Cohesion: 0.29
Nodes (5): Navigateur utilisable pendant une recherche, Critères de non concluant, Puce graphique du processeur ignorée, Relecture de chaque valeur écrite, Partie 4 : premiers réglages réversibles

### Community 219 - "garde_materiel.py"
Cohesion: 0.50
Nodes (3): decision(), main(), Jamais de vrai matériel depuis Claude

### Community 225 - "Plage"
Cohesion: 0.10
Nodes (21): Plage, calculer_bornes(), _figes_par_le_mode(), origine_relue(), test_l_utilisateur_resserre_des_deux_cotes(), test_origine_relue_parametre_non_reglable(), test_bornes_contradictoires_figees_a_l_origine(), test_origine_relue() (+13 more)

### Community 232 - "test_tests_pc.py"
Cohesion: 0.06
Nodes (11): lire_nvml(), tests_pc(), FauxNvml, test_commande_cli_tests_pc(), test_installateur_lance_gpu_tuner_sans_terminal(), test_lecture_nvml_seulement_des_lectures(), test_lecture_seule_note_les_erreurs(), test_nom_affiche_gpu_auto_tweak() (+3 more)

## Knowledge Gaps
- **24 isolated node(s):** `Bibliotheque`, `faux-nvml`, `gpu-tuner`, `gpu-tuner-ventilateurs`, `Carte` (+19 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2137 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **45 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Mode` connect `Mode` to `test_cas_limites_moteur.py`, `Journal`, `test_anciennes_versions.py`, `Session`, `test_chemins_rares.py`, `test_optimiser_ventilateurs.py`, `lire_journal`, `preparer`, `materiel.py`, `test_navigateurs.py`, `PiloteGPU`, `test_ventilateurs.py`, `accueil.py`, `.__init__`, `Pilote NVIDIA (NVML)`, `test_cas_limites_resultats.py`, `StrategieNvidia`, `Interface technique`, `.__init__`, `_rechercher`, `Tests limites généraux`, `tr`, `Tests des outils réels`, `CarteReelle`, `StrategieAmd`, `reprise_auto.py`, `resultats.py`, `FenetreAccueil`, `test_amd_reel.py`, `simulation/__init__.py`, `test_mise_a_jour.py`, `test_robustesse.py`, `Reglage`, `restaurer()`, `test_chasse_nvidia.py`, `creer_carte`, `ResultatRecherche`, `test_cas_limites_strategies.py`, `resultats.py`, `test_reglage_personnalise.py`, `chercher`, `test_extinction.py`, `subprocess`, `test_ecran_des_tests.py`, `test_puces_integrees.py`, `ResultatMode`, `test_accueil.py`, `fenetre`, `cli.py`, `Plage`?**
  _High betweenness centrality (0.098) - this node is a cross-community bridge._
- **Are the 262 inferred relationships involving `Mode` (e.g. with `Options` and `_bouton()`) actually correct?**
  _`Mode` has 262 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Bibliotheque`, `faux-nvml`, `gpu-tuner` to the rest of the system?**
  _24 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `pathlib` be split into smaller, more focused modules?**
  _Cohesion score 0.06352941176470588 - nodes in this community are weakly interconnected._
- **Why does `Conducteur et gardien en Rust` connect `Conducteur et gardien en Rust` to `test_ventilateurs.py`, `Conducteur des ventilateurs (Rust)`, `SPEC.md`, `Carte et garde des ventilateurs (Rust)`, `Gardien des ventilateurs (Rust)`, `Types de charge (lourde, légère, créneaux, score, jeu, VRAM)`?**
  _High betweenness centrality (0.062) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `tr()` (e.g. with `langue.py` and `.valeurs()`) actually correct?**
  _`tr()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_cas_limites_moteur.py` be split into smaller, more focused modules?**
  _Cohesion score 0.03473814142126609 - nodes in this community are weakly interconnected._