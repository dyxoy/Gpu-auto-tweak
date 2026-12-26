//! Ce que le programme sait faire avec une carte, vraie ou simulée.

use crate::garde::{self, Jeton};

#[derive(Debug, PartialEq)]
pub enum Erreur {
    Nvml(i32),
    /// Bibliothèque ou fonction absente du pilote.
    Absente,
    /// Température ou numéro de carte illisible.
    Illisible,
    /// La garde a refusé, ou la carte n'a pas pris la vitesse.
    Refus,
}

/// `mini`, `maxi` : vitesses acceptées par la carte, en %.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Limites {
    pub nombre: u32,
    pub mini: i32,
    pub maxi: i32,
}

/// Vitesse demandée au ventilateur le plus lent, et si un logiciel l'impose. None : le pilote ne le dit pas.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Suivi {
    pub demandee: Option<i32>,
    pub manuel: Option<bool>,
}

pub trait Carte {
    /// None : cette carte ne laisse pas régler ses ventilateurs. Erreur : elle ne répond pas en ce moment.
    fn limites(&self) -> Result<Option<Limites>, Erreur>;
    fn temperature(&self) -> Result<f64, Erreur>;
    fn suivi(&self, nombre: u32) -> Suivi;
    /// La même que `InfoGPU.carte()` du logiciel.
    fn empreinte(&self) -> Result<String, Erreur>;
    /// Réservées à la garde : elle seule peut fabriquer un jeton.
    fn imposer(&self, jeton: &Jeton, ventilateur: u32, vitesse: u32) -> Result<(), Erreur>;
    fn rendre(&self, jeton: &Jeton, ventilateur: u32) -> Result<(), Erreur>;
}

/// La carte, ouverte au premier besoin et rouverte après une panne (pilote qui redémarre ou mis à jour).
pub struct Acces<C, F> {
    ouvrir: F,
    carte: Option<C>,
}

impl<C: Carte, F: FnMut() -> Result<C, Erreur>> Acces<C, F> {
    pub fn nouveau(ouvrir: F) -> Self {
        Acces { ouvrir, carte: None }
    }

    pub fn carte(&mut self) -> Result<&C, Erreur> {
        if self.carte.is_none() {
            self.carte = Some((self.ouvrir)()?);
        }
        self.carte.as_ref().ok_or(Erreur::Absente)
    }

    pub fn fermer(&mut self) {
        self.carte = None;
    }

    pub fn rendre(&mut self) -> bool {
        self.carte().is_ok_and(garde::automatique)
    }

    /// Insiste : un pilote qui redémarre refuse tout pendant quelques secondes.
    pub fn rendre_en_insistant(&mut self, essais: u32, pause: std::time::Duration) -> bool {
        for n in 0..essais {
            if n > 0 {
                std::thread::sleep(pause);
            }
            if self.rendre() {
                return true;
            }
            self.fermer(); // connexion rouverte à la tentative suivante
        }
        false
    }
}
