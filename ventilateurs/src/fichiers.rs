//! Fichiers partagés avec le logiciel, dans le dossier de la vraie carte : le choix de l'utilisateur, « arrête-toi »,
//! pourquoi le programme s'est arrêté, et les verrous. Mêmes noms que dans `gpu_tuner/securite/ventilateurs.py`.

use std::fs::{self, File, TryLockError};
use std::io::{self, ErrorKind};
use std::path::{Path, PathBuf};
use std::thread;
use std::time::{Duration, Instant};

use crate::conducteur::Motif;
use crate::courbe::Courbe;
use crate::json::Json;

pub const VERROU_CONDUITE: &str = "verrou_ventilateurs"; // tenu tant que le conducteur tourne
pub const VERROU_EFFACEMENT: &str = "verrou_ventilateurs_pause"; // tenu par une recherche ou des tests
const ARRET: &str = "ventilateurs_arret"; // « arrête-toi » : désinstallation, mise à jour du logiciel
const MOTIF: &str = "ventilateurs_motif.json";
const CHOIX: &str = "ventilation.json";
const MATERIEL: &str = "materiel.json";
const TAILLE_MAX: u64 = 64 * 1024;

#[derive(Debug, Clone, PartialEq)]
pub struct Choix {
    pub courbe: Courbe,
    /// Carte pour laquelle la courbe a été choisie (« » : non notée).
    pub carte: String,
}

/// None : absent ou abîmé. Erreur : illisible en ce moment (tenu par un antivirus), à relire plus tard.
fn lire(chemin: &Path) -> io::Result<Option<Json>> {
    match fs::metadata(chemin) {
        Ok(m) if m.len() > TAILLE_MAX => return Ok(None),
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(None),
        _ => {}
    }
    Ok(std::str::from_utf8(&fs::read(chemin)?).ok().and_then(Json::lire))
}

/// Le choix de l'utilisateur. None : automatique, la carte s'occupe de ses ventilateurs.
pub fn lire_choix(dossier: &Path) -> io::Result<Option<Choix>> {
    Ok(lire(&dossier.join(CHOIX))?.and_then(|d| {
        if !matches!(d.cle("choix")?.texte()?, "manuelle" | "silencieux" | "equilibre" | "frais") {
            return None;
        }
        let carte = match d.cle("carte") {
            None | Some(Json::Nul) => String::new(),
            Some(c) => c.texte().unwrap_or("illisible").to_owned(),
        };
        Some(Choix { courbe: Courbe::lue(d.cle("courbe")?)?, carte })
    }))
}

/// Au lancement : un fichier tenu un instant (antivirus, démarrage de Windows) ne doit pas faire renoncer.
pub fn premier_choix(dossier: &Path) -> Option<Choix> {
    for _ in 0..20 {
        if let Ok(c) = lire_choix(dossier) {
            return c;
        }
        thread::sleep(Duration::from_millis(100));
    }
    None
}

/// Numéro de la carte réglée par le logiciel. None : fichier absent ou abîmé.
pub fn lire_index(dossier: &Path) -> Option<i64> {
    lire(&dossier.join(MATERIEL)).ok()??.cle("index")?.entier()
}

pub fn noter_motif(dossier: &Path, motif: Motif) {
    let provisoire = dossier.join(format!("{MOTIF}.tmp"));
    if fs::write(&provisoire, format!("{{\"motif\": \"{}\"}}", motif.nom())).is_ok() {
        let _ = fs::rename(&provisoire, dossier.join(MOTIF)); // jamais à moitié écrit
    }
}

pub fn oublier_arret(dossier: &Path) {
    for f in [ARRET, MOTIF] {
        let _ = fs::remove_file(dossier.join(f));
    }
}

fn ouvrir(chemin: &Path) -> io::Result<File> {
    File::options().read(true).write(true).create(true).truncate(false).open(chemin)
}

pub fn arret_demande(dossier: &Path) -> bool {
    dossier.join(ARRET).exists()
}

/// Pris pour de bon, ou None s'il est tenu par un autre. Il disparaît avec le programme, même tué. La fenêtre le touche
/// un instant pour savoir si le conducteur tourne : on insiste.
pub fn prendre(chemin: &Path, attente: Duration) -> Option<File> {
    let debut = Instant::now();
    loop {
        if let Ok(f) = ouvrir(chemin)
            && f.try_lock().is_ok()
        {
            return Some(f);
        }
        if debut.elapsed() >= attente {
            return None;
        }
        thread::sleep(Duration::from_millis(50));
    }
}

/// Un verrou qu'on regarde sans arrêt : le fichier reste ouvert.
pub struct Surveille {
    chemin: PathBuf,
    fichier: Option<File>,
}

impl Surveille {
    pub fn nouveau(chemin: PathBuf) -> Surveille {
        Surveille { chemin, fichier: None }
    }

    /// Dans le doute : tenu.
    pub fn tenu(&mut self) -> bool {
        if self.fichier.is_none() {
            self.fichier = ouvrir(&self.chemin).ok();
        }
        let Some(f) = &self.fichier else { return true };
        match f.try_lock() {
            Ok(()) if f.unlock().is_ok() => false,
            Err(TryLockError::WouldBlock) => true,
            _ => {
                self.fichier = None;
                true
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    pub struct Dossier(pub PathBuf);

    impl Dossier {
        pub fn nouveau(nom: &str) -> Dossier {
            let d = std::env::temp_dir().join(format!("gpu-tuner-{nom}-{} Zoé 日本", std::process::id()));
            fs::create_dir_all(&d).unwrap();
            Dossier(d)
        }
    }

    impl Drop for Dossier {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn choix_relu_abime_ou_absent() {
        let d = Dossier::nouveau("choix");
        assert_eq!(lire_choix(&d.0).unwrap(), None);
        let ecrire = |t: &str| {
            fs::write(d.0.join(CHOIX), t).unwrap();
            lire_choix(&d.0).unwrap()
        };
        let c = ecrire("{\"choix\": \"frais\", \"courbe\": [[60, 30], [90, 100]], \"carte\": \"A\"}").unwrap();
        assert!(c.carte == "A" && c.courbe.vitesse(75.0) == 65);
        let c = ecrire("{\"choix\": \"manuelle\", \"courbe\": [[60, 30], [90, 100]], \"carte\": null}").unwrap();
        assert_eq!(c.carte, "");
        for t in [
            "",
            "[]",
            "{\"choix\": \"manuelle\"}",
            "{\"choix\": \"automatique\", \"courbe\": [[60, 30], [90, 100]]}",
            "{\"choix\": \"turbo\", \"courbe\": [[60, 30], [90, 100]]}",
            "{\"choix\": \"manuelle\", \"courbe\": [[60, 30], [90, 20]]}",
            "{\"choix\": [\"manuelle\"], \"courbe\": 3}",
        ] {
            assert_eq!(ecrire(t), None, "{t}");
        }
        let bon = "{\"choix\": \"frais\", \"courbe\": [[60, 30], [90, 100]]}";
        assert!(ecrire(bon).is_some());
        assert_eq!(ecrire(&format!("{bon}{}", " ".repeat(TAILLE_MAX as usize))), None); // jamais lu en entier
    }

    #[test]
    fn index_de_la_carte() {
        let d = Dossier::nouveau("index");
        assert_eq!(lire_index(&d.0), None);
        for (t, index) in
            [("{\"marque\": \"nvidia\", \"index\": 1}", Some(1)), ("{\"index\": \"1\"}", None), ("\0", None)]
        {
            fs::write(d.0.join(MATERIEL), t).unwrap();
            assert_eq!(lire_index(&d.0), index);
        }
    }

    #[test]
    fn motif_note_puis_oublie() {
        let d = Dossier::nouveau("motif");
        noter_motif(&d.0, Motif::AutreCarte);
        assert_eq!(fs::read_to_string(d.0.join(MOTIF)).unwrap(), "{\"motif\": \"autre_carte\"}");
        oublier_arret(&d.0);
        assert!(!d.0.join(MOTIF).exists());
    }

    #[test]
    fn verrous() {
        let d = Dossier::nouveau("verrou");
        let chemin = d.0.join(VERROU_EFFACEMENT);
        let mut s = Surveille::nouveau(chemin.clone());
        assert!(!s.tenu());
        let pris = prendre(&chemin, Duration::ZERO).unwrap();
        assert!(s.tenu() && prendre(&chemin, Duration::from_millis(60)).is_none());
        drop(pris);
        assert!(!s.tenu() && prendre(&chemin, Duration::ZERO).is_some());
        assert!(Surveille::nouveau(d.0.join("absent").join("verrou")).tenu()); // dans le doute
    }
}
