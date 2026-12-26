//! Carte simulée des tests : deux ventilateurs, comme la RTX 5070 simulée du logiciel.

use std::cell::{RefCell, RefMut};
use std::rc::Rc;

use crate::carte::{Carte, Erreur, Limites, Suivi};
use crate::garde::Jeton;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Vue {
    Impose(u32, u32),
    Rendu(u32),
}

pub struct Etat {
    pub temperature: u32,
    pub vitesse: i32, // -1 : la carte s'en occupe
    pub mini: i32,
    pub maxi: i32,
    pub reglable: bool,
    pub muette: u32, // nombre d'appels encore en échec
    pub refuse: Option<u32>,
    pub ignore: bool,
    pub ouvertures: u32,
    pub ecritures: Vec<Vue>,
}

#[derive(Clone)]
pub struct Simulee(Rc<RefCell<Etat>>);

impl Simulee {
    pub fn nouvelle() -> Simulee {
        Simulee(Rc::new(RefCell::new(Etat {
            temperature: 40,
            vitesse: -1,
            mini: 30,
            maxi: 100,
            reglable: true,
            muette: 0,
            refuse: None,
            ignore: false,
            ouvertures: 0,
            ecritures: Vec::new(),
        })))
    }

    pub fn vue(&self) -> RefMut<'_, Etat> {
        self.0.borrow_mut()
    }

    pub fn parler(&self) -> Result<(), Erreur> {
        let mut v = self.vue();
        if v.muette > 0 {
            v.muette -= u32::from(v.muette < u32::MAX);
            return Err(Erreur::Nvml(15));
        }
        Ok(())
    }

    fn ecrire(&self, ventilateur: u32, vue: Vue, vitesse: i32) -> Result<(), Erreur> {
        self.parler()?;
        let mut v = self.vue();
        if v.refuse == Some(ventilateur) {
            return Err(Erreur::Nvml(999));
        }
        v.ecritures.push(vue);
        if !v.ignore {
            v.vitesse = vitesse;
        }
        Ok(())
    }
}

impl Carte for Simulee {
    fn limites(&self) -> Result<Option<Limites>, Erreur> {
        self.parler()?;
        let v = self.vue();
        Ok(v.reglable.then_some(Limites { nombre: 2, mini: v.mini, maxi: v.maxi }))
    }
    fn temperature(&self) -> Result<f64, Erreur> {
        self.parler()?;
        Ok(f64::from(self.vue().temperature))
    }
    fn suivi(&self, _: u32) -> Suivi {
        let v = self.vue().vitesse;
        Suivi { demandee: Some(v.max(0)), manuel: Some(v >= 0) }
    }
    fn empreinte(&self) -> Result<String, Erreur> {
        self.parler().map(|()| "simulée".into())
    }
    fn imposer(&self, _: &Jeton, ventilateur: u32, vitesse: u32) -> Result<(), Erreur> {
        self.ecrire(ventilateur, Vue::Impose(ventilateur, vitesse), vitesse as i32)
    }
    fn rendre(&self, _: &Jeton, ventilateur: u32) -> Result<(), Erreur> {
        self.ecrire(ventilateur, Vue::Rendu(ventilateur), -1)
    }
}
