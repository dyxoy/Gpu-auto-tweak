//! Seul chemin d'écriture des ventilateurs dans ce programme, avec les mêmes règles que `GardeVentilateurs`
//! (`gpu_tuner/securite/garde.py`). Une vitesse imposée reste en place si plus personne ne s'en occupe : le gardien est
//! toujours lancé avant.

use crate::carte::{Carte, Erreur};
use crate::courbe::ARRET_C;

pub const VITESSE_MIN: i32 = 20; // % : jamais moins, sauf l'arrêt complet d'une carte froide qui l'accepte
pub const TEMP_PLAUSIBLE_MIN: f64 = 5.0;

/// Demandé par toute écriture. Son contenu est privé : aucun autre fichier ne peut en fabriquer un.
pub struct Jeton(());

pub fn regler(carte: &impl Carte, vitesse: i32) -> Result<(), Erreur> {
    let l = carte.limites()?.ok_or(Erreur::Refus)?;
    let arret = vitesse == 0 && l.mini == 0 && (TEMP_PLAUSIBLE_MIN..ARRET_C).contains(&carte.temperature()?);
    if !(arret || (l.mini.max(VITESSE_MIN)..=l.maxi).contains(&vitesse)) {
        return Err(Erreur::Refus);
    }
    let v = u32::try_from(vitesse).map_err(|_| Erreur::Refus)?;
    chaque(l.nombre, |i| carte.imposer(&Jeton(()), i, v))?;
    carte.limites()?;
    if carte.suivi(l.nombre).manuel == Some(false) {
        return Err(Erreur::Refus); // la vitesse demandée n'a pas été prise en compte
    }
    Ok(())
}

/// Rend les ventilateurs à la carte. Vrai si la relecture ne dit pas le contraire ; faux : à retenter.
pub fn automatique(carte: &impl Carte) -> bool {
    let l = match carte.limites() {
        Ok(Some(l)) => l,
        Ok(None) => return true, // jamais réglables : rien à rendre
        Err(_) => return false,
    };
    chaque(l.nombre, |i| carte.rendre(&Jeton(()), i)).is_ok()
        && carte.limites().is_ok()
        && carte.suivi(l.nombre).manuel != Some(true)
}

/// Tous, même si l'un d'eux refuse : les autres ne doivent pas rester à une ancienne vitesse.
fn chaque(nombre: u32, ecrire: impl Fn(u32) -> Result<(), Erreur>) -> Result<(), Erreur> {
    let mut resultat = Ok(());
    for i in 0..nombre {
        resultat = resultat.and(ecrire(i));
    }
    resultat
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::simulee::{Simulee, Vue};

    #[test]
    fn impose_et_rend() {
        let c = Simulee::nouvelle();
        assert_eq!(regler(&c, 45), Ok(()));
        assert_eq!(c.vue().ecritures, [Vue::Impose(0, 45), Vue::Impose(1, 45)]);
        assert!(automatique(&c) && c.vue().vitesse == -1);
    }

    #[test]
    fn hors_des_limites_de_la_carte() {
        let c = Simulee::nouvelle();
        for v in [-1, 0, 19, 29, 101, i32::MIN, i32::MAX] {
            assert_eq!(regler(&c, v), Err(Erreur::Refus), "{v}");
        }
        assert!(c.vue().ecritures.is_empty());
    }

    #[test]
    fn arret_complet_seulement_froide_et_si_la_carte_l_accepte() {
        let c = Simulee::nouvelle();
        c.vue().mini = 0;
        c.vue().temperature = 59;
        assert!(regler(&c, 0).is_ok() && c.vue().vitesse == 0);
        assert!(regler(&c, 20).is_ok());
        for v in [1, 19] {
            assert_eq!(regler(&c, v), Err(Erreur::Refus)); // entre l'arrêt et 20 %, un ventilateur peut caler
        }
        for t in [60, 0] {
            c.vue().temperature = t; // chaude, ou température illisible
            assert_eq!(regler(&c, 0), Err(Erreur::Refus));
        }
        assert_eq!(c.vue().vitesse, 20);
    }

    #[test]
    fn carte_non_reglable_ou_muette() {
        let c = Simulee::nouvelle();
        c.vue().reglable = false;
        assert!(regler(&c, 50).is_err() && automatique(&c));
        c.vue().reglable = true;
        c.vue().muette = 1;
        assert!(!automatique(&c)); // à refaire, jamais supposé
        assert!(c.vue().ecritures.is_empty());
    }

    #[test]
    fn un_ventilateur_refuse_les_autres_sont_ecrits() {
        let c = Simulee::nouvelle();
        c.vue().refuse = Some(0);
        assert!(regler(&c, 50).is_err());
        assert_eq!(c.vue().ecritures, [Vue::Impose(1, 50)]);
        assert!(!automatique(&c));
        assert_eq!(c.vue().ecritures.last(), Some(&Vue::Rendu(1)));
        c.vue().refuse = None;
        c.vue().ignore = true; // la carte dit oui et ne fait rien
        c.vue().vitesse = -1;
        assert_eq!(regler(&c, 50), Err(Erreur::Refus));
        c.vue().vitesse = 50;
        assert!(!automatique(&c));
    }
}
