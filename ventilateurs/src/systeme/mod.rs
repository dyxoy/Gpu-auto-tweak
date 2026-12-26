//! Ce qui dépend du système. Windows : appels directs, sans bibliothèque. À tester sur le PC.
//! Linux ne sert qu'au développement et aux essais.

#[cfg(unix)]
mod unix;
#[cfg(windows)]
mod windows;

#[cfg(unix)]
pub use unix::*;
#[cfg(windows)]
pub use windows::*;

/// Pourquoi l'attente entre deux tours s'est terminée.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Reveil {
    Heure,
    /// Un fichier du dossier a été remplacé, créé ou effacé : le choix de l'utilisateur a peut-être changé.
    Dossier,
    #[cfg_attr(not(windows), expect(dead_code))]
    /// Windows ferme la session ou s'éteint. Les ventilateurs sont déjà rendus.
    FinDeSession,
}

impl Bibliotheque {
    /// NVML, installée par le pilote. Prise seulement dans le dossier de Windows : ce programme est administrateur.
    pub fn nvml() -> Option<Bibliotheque> {
        #[cfg(feature = "essai")]
        if let Some(chemin) = std::env::var_os("GPU_TUNER_NVML_ESSAI") {
            return Bibliotheque::essai(&chemin);
        }
        Bibliotheque::systeme(NVML)
    }
}
