//! Le conducteur : température → vitesse voulue → écriture, seulement si elle change. Au moindre doute, il rend les
//! ventilateurs à la carte. Il ne lit que le strict nécessaire, et plus rarement quand rien ne bouge.

use std::time::Duration;

use crate::carte::{Acces, Carte, Erreur, Limites};
use crate::courbe::{ARRET_C, Regulateur};
use crate::fichiers::Choix;
use crate::garde;

const ECART_REGLE: i32 = 5; // % : au-delà, la vitesse visée par la carte n'est plus la nôtre (un autre logiciel la règle)
const CONFLITS_MAX: usize = 5; // en une minute : on laisse la place
const ERREURS_MAX: u32 = 3; // lectures ratées de suite avant de rendre les ventilateurs
const ROUVRIR_S: f64 = 5.0; // carte muette (pilote qui redémarre, mise à jour) : on la rouvre
const ROUVRIR_MAX_S: f64 = 60.0; // toujours rien (carte retirée) : de moins en moins souvent
const GARDIENS_MAX: usize = 3; // gardien perdu autant de fois en une heure : on s'arrête
const GARDIEN_OISIF_S: f64 = 120.0; // ventilateurs rendus depuis ce temps : le gardien ne sert plus, il s'en va

/// Entre deux tours. Un changement de courbe ou une demande d'arrêt réveille le programme sans attendre.
const PAUSE_S: f64 = 1.0; // la température bouge, ou elle est haute
const PAUSE_STABLE_S: f64 = 2.0;
const PAUSE_FROIDE_S: f64 = 4.0; // la carte s'occupe elle-même de ses ventilateurs, et elle est loin de 60 °C
const HAUTE_C: f64 = 80.0;
const LOIN_C: f64 = ARRET_C - 5.0;
const BOUGE_C: f64 = 2.0;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Motif {
    AutreLogiciel,
    SansGardien,
    NonReglables,
    AutreCarte,
}

impl Motif {
    pub fn nom(self) -> &'static str {
        match self {
            Motif::AutreLogiciel => "autre_logiciel",
            Motif::SansGardien => "sans_gardien",
            Motif::NonReglables => "non_reglables",
            Motif::AutreCarte => "autre_carte",
        }
    }
}

/// Le gardien n'a pas démarré, a disparu, ou est intervenu : plus aucune vitesse ne doit être imposée.
#[derive(Debug)]
pub struct GardienPerdu;

pub trait Lien {
    fn battement(&mut self) -> Result<(), GardienPerdu>;
    /// `rendus` : la carte s'occupe de nouveau de ses ventilateurs. Sinon, le gardien reste et insiste après nous.
    fn terminer(self, rendus: bool);
}

enum Rate {
    Carte,
    Gardien,
}

impl From<Erreur> for Rate {
    fn from(_: Erreur) -> Rate {
        Rate::Carte
    }
}

pub struct Conducteur<C, F, L, G> {
    acces: Acces<C, F>,
    lancer_gardien: G,
    lien: Option<L>,
    choix: Choix,
    limites: Option<Limites>, // lues à chaque ouverture, quand la carte est bien celle de la courbe
    regulateur: Option<Regulateur>,
    ecrite: Option<i32>, // vitesse imposée en ce moment ; None : la carte s'en occupe
    touches: bool,       // une vitesse a pu rester en place : la carte n'a pas confirmé depuis qu'elle s'en occupe
    rendus: bool,        // vrai si la carte a confirmé qu'elle s'en occupe
    rendus_depuis: f64,
    avant: f64, // température du tour précédent
    erreurs: u32,
    rouvrir_a: f64,
    rouvrir_s: f64,
    conflits: Vec<f64>,
    gardiens: Vec<f64>,
    /// Arrêt définitif.
    pub arret: Option<Motif>,
}

impl<C, F, L, G> Conducteur<C, F, L, G>
where
    C: Carte,
    F: FnMut() -> Result<C, Erreur>,
    L: Lien,
    G: FnMut() -> Result<L, GardienPerdu>,
{
    pub fn nouveau(ouvrir: F, lancer_gardien: G, choix: Choix) -> Self {
        Conducteur {
            acces: Acces::nouveau(ouvrir),
            lancer_gardien,
            lien: None,
            choix,
            limites: None,
            regulateur: None,
            ecrite: None,
            touches: false,
            rendus: false,
            rendus_depuis: 0.0,
            avant: 0.0,
            erreurs: 0,
            rouvrir_a: f64::NEG_INFINITY,
            rouvrir_s: ROUVRIR_S,
            conflits: Vec::new(),
            gardiens: Vec::new(),
            arret: None,
        }
    }

    pub fn suivre(&mut self, choix: Choix) {
        if choix.courbe != self.choix.courbe {
            self.regulateur = None;
        }
        if choix.carte != self.choix.carte {
            self.limites = None; // à reconnaître
        }
        self.choix = choix;
    }

    /// `efface` : une recherche ou des tests sont en cours, les ventilateurs sont laissés à la carte. Renvoie le temps à
    /// attendre avant le tour suivant, en secondes.
    pub fn tour(&mut self, maintenant: f64, efface: bool) -> f64 {
        if self.lien.as_mut().is_some_and(|l| l.battement().is_err()) {
            self.rendre(maintenant);
            self.gardien_perdu(maintenant);
        }
        if efface {
            if !self.rendre(maintenant) {
                self.fermer(); // rouverte au tour suivant
                return PAUSE_S;
            }
            self.congedier();
            self.fermer(); // plus rien à faire : ni mémoire, ni lecture pendant les mesures
            return PAUSE_STABLE_S;
        }
        if maintenant < self.rouvrir_a {
            return (self.rouvrir_a - maintenant).min(PAUSE_FROIDE_S);
        }
        match self.regler(maintenant) {
            Ok(pause) => {
                (self.erreurs, self.rouvrir_s) = (0, ROUVRIR_S);
                if self.rendus && maintenant - self.rendus_depuis >= GARDIEN_OISIF_S {
                    self.congedier();
                }
                pause
            }
            Err(Rate::Gardien) => {
                // Il n'a pas démarré : rien n'a été écrit.
                self.gardien_perdu(maintenant);
                self.rouvrir_a = maintenant + ROUVRIR_S;
                PAUSE_S
            }
            Err(Rate::Carte) => {
                self.erreurs += 1;
                if self.erreurs >= ERREURS_MAX || self.ecrite.is_none() {
                    self.rendre(maintenant);
                    self.fermer();
                    self.rouvrir_a = maintenant + self.rouvrir_s;
                    self.rouvrir_s = if self.touches {
                        ROUVRIR_S // notre vitesse est peut-être restée en place : on insiste
                    } else {
                        (self.rouvrir_s * 2.0).min(ROUVRIR_MAX_S)
                    };
                }
                PAUSE_S
            }
        }
    }

    fn regler(&mut self, maintenant: f64) -> Result<f64, Rate> {
        let carte = self.acces.carte()?;
        let l = match self.limites {
            Some(l) => l,
            None => {
                let Some(l) = carte.limites()? else {
                    self.arret = Some(Motif::NonReglables);
                    return Ok(0.0);
                };
                if !self.choix.carte.is_empty() && carte.empreinte()? != self.choix.carte {
                    self.arret = Some(Motif::AutreCarte);
                    return Ok(0.0);
                }
                *self.limites.insert(l)
            }
        };
        let t = carte.temperature()?;
        if t < garde::TEMP_PLAUSIBLE_MIN {
            return Err(Rate::Carte);
        }
        let bouge = (t - self.avant).abs() >= BOUGE_C;
        self.avant = t;
        let regulateur = self
            .regulateur
            .get_or_insert_with(|| Regulateur::nouveau(self.choix.courbe.clone(), l.mini.max(garde::VITESSE_MIN)));
        let voulue = match regulateur.consigne(t, maintenant) {
            None if l.mini > 0 => {
                self.rendre(maintenant); // seule la carte sait arrêter ses ventilateurs
                return Ok(if t < LOIN_C { PAUSE_FROIDE_S } else { PAUSE_S });
            }
            v => v.unwrap_or(0).min(l.maxi),
        };
        let pause = if t >= HAUTE_C || bouge { PAUSE_S } else { PAUSE_STABLE_S };
        if let Some(ecrite) = self.ecrite {
            // La carte ne suit plus notre vitesse : un autre logiciel règle aussi ses ventilateurs (ou la carte a été
            // réinitialisée). Quelques fois de suite : on lui laisse la place, sinon les deux se battraient sans fin.
            let s = carte.suivi(l.nombre);
            if s.manuel == Some(false) || s.demandee.is_some_and(|d| (d - ecrite).abs() > ECART_REGLE) {
                self.conflits.retain(|c| maintenant - c < 60.0);
                self.conflits.push(maintenant);
                self.ecrite = None; // à réécrire
                if self.conflits.len() >= CONFLITS_MAX {
                    self.arret = Some(Motif::AutreLogiciel);
                    return Ok(0.0);
                }
            }
        }
        if self.ecrite == Some(voulue) && self.lien.is_some() {
            return Ok(pause);
        }
        if self.lien.is_none() {
            // Le gardien d'abord : jamais une vitesse imposée sans lui.
            self.lien = Some((self.lancer_gardien)().map_err(|_| Rate::Gardien)?);
        }
        (self.rendus, self.touches) = (false, true);
        garde::regler(carte, voulue)?;
        self.ecrite = Some(voulue);
        Ok(pause)
    }

    /// À la carte. Déjà fait : rien n'est réécrit.
    fn rendre(&mut self, maintenant: f64) -> bool {
        if !self.rendus && self.acces.rendre() {
            (self.rendus, self.rendus_depuis) = (true, maintenant);
            (self.touches, self.ecrite) = (false, None);
        }
        self.rendus
    }

    fn fermer(&mut self) {
        self.acces.fermer();
        self.limites = None;
    }

    fn congedier(&mut self) {
        if let Some(l) = self.lien.take() {
            l.terminer(self.rendus);
        }
    }

    fn gardien_perdu(&mut self, maintenant: f64) {
        self.congedier();
        self.gardiens.retain(|g| maintenant - g < 3600.0);
        self.gardiens.push(maintenant);
        if self.gardiens.len() >= GARDIENS_MAX {
            self.arret = Some(Motif::SansGardien);
        }
    }

    /// Dernière chose faite. Si la carte refuse, le gardien reste et insiste après nous.
    pub fn finir(&mut self, essais: u32, pause: Duration) -> bool {
        let essais = if self.touches { essais } else { 1 }; // rien d'imposé : une fois, par prudence
        self.rendus =
            self.arret == Some(Motif::NonReglables) || self.rendus || self.acces.rendre_en_insistant(essais, pause);
        self.congedier();
        self.fermer();
        self.rendus
    }
}

#[cfg(test)]
mod tests {
    use std::cell::{Cell, RefCell};
    use std::rc::Rc;

    use super::*;
    use crate::courbe::tests::courbe;
    use crate::simulee::{Simulee, Vue};

    /// Gardien imité : note son ordre par rapport aux écritures.
    #[derive(Default)]
    struct Gardiens {
        absent: Cell<bool>,
        perdu: Cell<bool>,
        lances: Cell<usize>,
        avant_ecriture: Cell<bool>,
        fins: RefCell<Vec<bool>>,
    }

    struct Imite(Rc<Gardiens>);

    impl Lien for Imite {
        fn battement(&mut self) -> Result<(), GardienPerdu> {
            if self.0.perdu.take() { Err(GardienPerdu) } else { Ok(()) }
        }
        fn terminer(self, rendus: bool) {
            self.0.fins.borrow_mut().push(rendus);
        }
    }

    struct Banc {
        carte: Simulee,
        g: Rc<Gardiens>,
        choix: Choix,
    }

    impl Banc {
        fn nouveau(t: u32) -> Banc {
            let carte = Simulee::nouvelle();
            carte.vue().temperature = t;
            let choix = Choix { courbe: courbe([30, 35, 42, 52, 66, 83]), carte: String::new() };
            Banc { carte, g: Rc::default(), choix }
        }

        fn conducteur(
            &self,
        ) -> Conducteur<
            Simulee,
            impl FnMut() -> Result<Simulee, Erreur> + use<>,
            Imite,
            impl FnMut() -> Result<Imite, GardienPerdu> + use<>,
        > {
            let (c, c2, g) = (self.carte.clone(), self.carte.clone(), Rc::clone(&self.g));
            let ouvrir = move || {
                c.vue().ouvertures += 1;
                c.parler().map(|()| c.clone())
            };
            let lancer = move || {
                g.lances.set(g.lances.get() + 1);
                if g.absent.get() {
                    return Err(GardienPerdu);
                }
                g.avant_ecriture.set(!c2.vue().ecritures.iter().any(|e| matches!(e, Vue::Impose(..))));
                Ok(Imite(Rc::clone(&g)))
            };
            Conducteur::nouveau(ouvrir, lancer, self.choix.clone())
        }

        fn vitesse(&self) -> i32 {
            self.carte.vue().vitesse
        }
    }

    #[test]
    fn suit_la_courbe() {
        let b = Banc::nouveau(40);
        let mut c = b.conducteur();
        let mut vues = Vec::new();
        for (i, t) in [40, 59, 60, 70, 70, 85, 91, 91, 70].into_iter().enumerate() {
            b.carte.vue().temperature = t;
            c.tour(i as f64, false);
            vues.push(b.vitesse());
        }
        assert_eq!(vues, [-1, -1, 30, 42, 42, 83, 100, 100, 48]);
        let imposees = b.carte.vue().ecritures.iter().filter(|e| matches!(e, Vue::Impose(..))).count();
        assert_eq!(imposees, 2 * 5); // rien n'est réécrit quand la vitesse ne change pas
        assert!(b.g.lances.get() == 1 && b.g.avant_ecriture.get()); // le gardien d'abord
        b.carte.vue().temperature = 50;
        c.tour(10.0, false);
        assert_eq!(b.vitesse(), 30);
        c.tour(31.0, false);
        assert_eq!(b.vitesse(), -1); // la carte coupe elle-même ses ventilateurs
        let ecrits = b.carte.vue().ecritures.len();
        c.tour(32.0, false);
        assert_eq!(b.carte.vue().ecritures.len(), ecrits);
        assert!(c.finir(1, Duration::ZERO));
        assert_eq!(*b.g.fins.borrow(), [true]);
    }

    #[test]
    fn coupe_lui_meme_si_la_carte_le_permet() {
        let b = Banc::nouveau(45);
        b.carte.vue().mini = 0;
        let mut c = b.conducteur();
        c.tour(0.0, false);
        assert_eq!(b.vitesse(), 0);
        b.carte.vue().temperature = 60;
        c.tour(1.0, false);
        assert_eq!(b.vitesse(), 30);
        c.finir(1, Duration::ZERO);
        assert_eq!(b.vitesse(), -1);
    }

    #[test]
    fn nouvelle_courbe_suivie_aussitot() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        c.suivre(Choix { courbe: courbe([30, 30, 60, 70, 80, 90]), carte: String::new() });
        c.tour(1.0, false);
        assert_eq!(b.vitesse(), 60);
        c.suivre(Choix { courbe: courbe([30, 30, 40, 70, 80, 90]), carte: String::new() });
        c.tour(2.0, false);
        assert_eq!(b.vitesse(), 40); // plus lente : l'ancienne ne compte plus
    }

    #[test]
    fn temperature_illisible_ventilateurs_rendus() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.carte.vue().temperature = 0;
        for i in [1.0, 2.0] {
            c.tour(i, false);
            assert_eq!(b.vitesse(), 42); // un relevé raté ne suffit pas
        }
        c.tour(3.0, false);
        assert_eq!(b.vitesse(), -1);
        b.carte.vue().temperature = 70;
        c.tour(4.0, false);
        assert_eq!(b.vitesse(), -1); // on attend un peu avant de réessayer
        c.tour(3.0 + ROUVRIR_S, false);
        assert!(b.vitesse() == 42 && c.arret.is_none());
    }

    #[test]
    fn carte_muette_puis_revenue() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.carte.vue().muette = 15;
        b.carte.vue().vitesse = -1;
        for i in 1..60 {
            c.tour(f64::from(i), false);
        }
        assert!(b.vitesse() == 42 && c.arret.is_none());
    }

    #[test]
    fn quelques_lectures_ratees_de_temps_en_temps() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        for i in 0..30 {
            b.carte.vue().temperature = if i % 3 == 0 { 70 } else { 0 };
            c.tour(f64::from(i), false);
            assert_eq!(b.vitesse(), 42, "tour {i}");
        }
        assert_eq!(b.carte.vue().ecritures.len(), 2);
    }

    #[test]
    fn jamais_plus_vite_que_la_carte_ne_l_accepte() {
        let b = Banc::nouveau(91);
        b.carte.vue().maxi = 80;
        b.conducteur().tour(0.0, false);
        assert_eq!(b.vitesse(), 80);
    }

    #[test]
    fn carte_absente_cherchee_de_moins_en_moins_souvent() {
        let b = Banc::nouveau(70);
        b.carte.vue().muette = u32::MAX;
        let mut c = b.conducteur();
        let mut t = 0.0;
        while t < 3600.0 {
            let pause = c.tour(t, false);
            assert!((0.5..=PAUSE_FROIDE_S).contains(&pause));
            t += pause;
        }
        let ouvertures = b.carte.vue().ouvertures;
        assert!((60..140).contains(&ouvertures), "{ouvertures}"); // le tour, puis « rendre » : deux par essai
        b.carte.vue().muette = 0;
        for i in 0..70 {
            c.tour(t + f64::from(i), false);
        }
        assert_eq!(b.vitesse(), 42);
    }

    #[test]
    fn autre_logiciel_on_lui_laisse_la_place() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        let mut i = 0;
        while c.arret.is_none() && i < 50 {
            i += 1;
            b.carte.vue().vitesse = 60; // il remet la sienne chaque fois
            c.tour(f64::from(i), false);
        }
        assert!(c.arret == Some(Motif::AutreLogiciel) && i as usize == CONFLITS_MAX && b.vitesse() == 60);
        c.finir(1, Duration::ZERO);
        assert_eq!(*b.g.fins.borrow(), [true]);
    }

    #[test]
    fn un_changement_de_temps_en_temps_n_est_pas_un_conflit() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        for n in 0..20 {
            c.tour(f64::from(n) * 60.0, false);
            b.carte.vue().vitesse = -1; // carte réinitialisée (veille, pilote)
        }
        c.tour(1200.0, false);
        assert!(c.arret.is_none() && b.vitesse() == 42);
    }

    #[test]
    fn sans_gardien_jamais_de_vitesse_imposee() {
        let b = Banc::nouveau(85);
        b.g.absent.set(true);
        let mut c = b.conducteur();
        let mut i = 0;
        while c.arret.is_none() && i < 60 {
            c.tour(f64::from(i), false);
            i += 1;
        }
        assert!(c.arret == Some(Motif::SansGardien) && b.g.lances.get() == GARDIENS_MAX);
        assert!(!b.carte.vue().ecritures.iter().any(|e| matches!(e, Vue::Impose(..))));
    }

    #[test]
    fn gardien_perdu_ventilateurs_rendus_puis_nouveau_gardien() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.g.perdu.set(true);
        let avant = b.carte.vue().ecritures.len();
        c.tour(1.0, false);
        assert_eq!(b.carte.vue().ecritures[avant], Vue::Rendu(0)); // rendus avant tout
        assert_eq!(*b.g.fins.borrow(), [true]);
        assert!(b.g.lances.get() == 2 && b.vitesse() == 42);
        for i in 2..=10 {
            b.g.perdu.set(true);
            c.tour(f64::from(i), false);
        }
        assert_eq!(c.arret, Some(Motif::SansGardien));
        let mut c = b.conducteur();
        for i in 0..8 {
            c.tour(f64::from(i) * 1900.0, false);
            b.g.perdu.set(true); // deux fois par heure : on continue
        }
        assert!(c.arret.is_none() && b.vitesse() == 42);
    }

    #[test]
    fn gardien_perdu_et_carte_qui_refuse_de_reprendre_ses_ventilateurs() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.g.perdu.set(true);
        b.carte.vue().ignore = true; // elle dit oui et ne fait rien : la vitesse imposée reste
        c.tour(1.0, false);
        assert!(b.vitesse() == 42 && b.g.lances.get() == 2); // jamais sans gardien
    }

    #[test]
    fn courbe_choisie_ensuite_pour_une_autre_carte() {
        let mut b = Banc::nouveau(70);
        b.choix.carte = "simulée".into();
        let mut c = b.conducteur();
        c.tour(0.0, false);
        c.suivre(Choix { carte: "une autre".into(), ..b.choix.clone() });
        c.tour(1.0, false);
        assert!(c.arret == Some(Motif::AutreCarte) && c.finir(1, Duration::ZERO) && b.vitesse() == -1);
    }

    #[test]
    fn autre_carte_ou_carte_non_reglable() {
        let mut b = Banc::nouveau(85);
        b.choix.carte = "une autre".into();
        let mut c = b.conducteur();
        c.tour(0.0, false);
        assert!(c.arret == Some(Motif::AutreCarte) && b.carte.vue().ecritures.is_empty());
        b.choix.carte = "simulée".into();
        let mut c = b.conducteur();
        c.tour(0.0, false);
        assert!(c.arret.is_none() && b.vitesse() == 83);
        b.carte.vue().reglable = false;
        let mut c = b.conducteur();
        c.tour(0.0, false);
        assert!(c.arret == Some(Motif::NonReglables) && c.finir(1, Duration::ZERO));
    }

    #[test]
    fn s_efface_puis_reprend() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        c.tour(1.0, true);
        assert_eq!(b.vitesse(), -1);
        assert_eq!(*b.g.fins.borrow(), [true]); // plus rien à garder
        let etat = || {
            let v = b.carte.vue();
            (v.ecritures.len(), v.ouvertures)
        };
        let avant = etat();
        for i in 2..50 {
            c.tour(f64::from(i), true);
        }
        assert_eq!(etat(), avant); // carte laissée tranquille
        c.tour(50.0, false);
        assert!(b.vitesse() == 42 && b.g.lances.get() == 2);
    }

    #[test]
    fn s_efface_alors_que_la_carte_ne_repond_pas() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.carte.vue().muette = 6;
        for i in 1..12 {
            c.tour(f64::from(i), true);
        }
        assert_eq!(b.vitesse(), -1);
    }

    #[test]
    fn gardien_congedie_quand_la_carte_reste_froide() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.carte.vue().temperature = 45;
        for i in 1..=(20 + GARDIEN_OISIF_S as i32) {
            c.tour(f64::from(i), false);
        }
        assert!(b.vitesse() == -1 && b.g.fins.borrow().is_empty());
        c.tour(22.0 + GARDIEN_OISIF_S, false);
        assert_eq!(*b.g.fins.borrow(), [true]);
        b.carte.vue().temperature = 70;
        c.tour(200.0, false);
        assert!(b.vitesse() == 42 && b.g.lances.get() == 2 && c.arret.is_none()); // un départ normal n'est pas une perte
    }

    #[test]
    fn se_repose_quand_rien_ne_bouge() {
        let b = Banc::nouveau(45);
        let mut c = b.conducteur();
        let mut pauses = Vec::new();
        for (i, t) in [45, 45, 56, 65, 66, 66, 79, 80, 80].into_iter().enumerate() {
            b.carte.vue().temperature = t;
            pauses.push(c.tour(i as f64, false));
        }
        assert_eq!(pauses, [4.0, 4.0, 1.0, 1.0, 2.0, 2.0, 1.0, 1.0, 1.0]);
    }

    #[test]
    fn carte_qui_refuse_a_la_fin_le_gardien_insiste() {
        let b = Banc::nouveau(70);
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.carte.vue().muette = u32::MAX;
        b.carte.vue().ouvertures = 0;
        assert!(!c.finir(3, Duration::ZERO));
        assert_eq!((b.carte.vue().ouvertures, &*b.g.fins.borrow()), (2, &vec![false])); // rouverte à chaque tentative
        b.carte.vue().muette = 0;
        let mut c = b.conducteur();
        c.tour(0.0, false);
        b.carte.vue().muette = 2;
        assert!(c.finir(3, Duration::ZERO) && b.vitesse() == -1);
    }
}
