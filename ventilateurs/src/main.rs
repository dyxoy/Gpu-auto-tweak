//! Programme qui fait suivre la courbe choisie aux ventilateurs de la carte NVIDIA (SPEC.md §12 bis).
//!
//! NVIDIA n'a pas de courbe : NVML impose une vitesse FIXE, et prévient que c'est alors au logiciel de surveiller la
//! température. Il faut donc un programme qui tourne en permanence, et tout ce qui peut lui arriver doit rendre les
//! ventilateurs à la carte :
//!
//! - `conduire` (un seul par PC) lit la température et applique la courbe, par la garde ;
//! - `garder`, lancé AVANT la première écriture, rend les ventilateurs si celui qui les règle disparaît ou se fige ;
//! - `lancer` (tâche de démarrage de Windows) lance `conduire` et se termine aussitôt.
//!
//! Un redémarrage du PC suffit aussi : le pilote NVIDIA oublie la vitesse imposée.

#![cfg_attr(not(test), windows_subsystem = "windows")]

mod carte;
mod conducteur;
mod courbe;
mod fichiers;
mod garde;
mod gardien;
mod json;
mod nvml;
mod sha256;
#[cfg(test)]
mod simulee;
mod systeme;

use std::cell::RefCell;
use std::ffi::OsString;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode, Stdio};
use std::rc::Rc;
use std::time::{Duration, Instant};

use carte::Acces;
use conducteur::{Conducteur, GardienPerdu};
use fichiers::Surveille;
use gardien::{Delais, Tuyau};
use nvml::Nvml;
use systeme::{Guet, Reveil};

const SILENCE_S: f64 = 10.0; // plus aucun signe de vie : le gardien rend les ventilateurs
const RELIRE: Duration = Duration::from_secs(60); // de temps en temps, même si Windows n'a rien signalé
const INSISTER: u32 = 5;
const INSISTER_FIN_DE_SESSION: u32 = 3; // Windows coupe un programme qui ne répond pas après 5 s
const TOURS_AVANT_ALLEGER: u32 = 3;

struct Options {
    role: String,
    dossier: Option<PathBuf>,
    index: Option<i64>,
    silence: Duration,
}

impl Options {
    fn lire(mut arguments: impl Iterator<Item = OsString>) -> Option<Options> {
        let role = arguments.next()?.into_string().ok()?;
        let silence = Duration::try_from_secs_f64(SILENCE_S).ok()?;
        let mut o = Options { role, dossier: None, index: None, silence };
        while let Some(nom) = arguments.next() {
            let valeur = arguments.next()?;
            match nom.to_str()? {
                "--dossier" => o.dossier = Some(valeur.into()),
                "--index" => o.index = Some(valeur.to_str()?.parse().ok()?),
                "--delai" => o.silence = Duration::try_from_secs_f64(valeur.to_str()?.parse().ok()?).ok()?,
                _ => return None,
            }
        }
        Some(o)
    }
}

fn main() -> ExitCode {
    let Some(o) = Options::lire(std::env::args_os().skip(1)) else { return ExitCode::from(2) };
    match (o.role.as_str(), &o.dossier) {
        ("garder", _) => garder(o.index, o.silence),
        ("conduire", Some(d)) => conduire(d),
        ("lancer", Some(d)) => return if lancer(d) { ExitCode::SUCCESS } else { ExitCode::FAILURE },
        _ => return ExitCode::from(2),
    }
    ExitCode::SUCCESS
}

fn ce_programme() -> io::Result<Command> {
    std::env::current_exe().map(Command::new)
}

fn garder(index: Option<i64>, silence: Duration) {
    systeme::discret();
    let Ok(signes) = gardien::ecouter(io::stdin()) else { return };
    let mut sortie = io::stdout();
    let mut releves = 0;
    let ouvrir = || Nvml::ouvrir(index);
    let repondre = |o| {
        let _ = sortie.write_all(&[o]).and_then(|()| sortie.flush()); // plus personne au bout : le tuyau d'entrée le dira
        releves += 1;
        if releves == TOURS_AVANT_ALLEGER {
            systeme::alleger();
        }
    };
    gardien::garder(&mut Acces::nouveau(ouvrir), &signes, repondre, &Delais::nouveaux(silence));
}

fn lancer_gardien(dossier: &Path) -> Result<Tuyau, GardienPerdu> {
    let mut c = ce_programme().map_err(|_| GardienPerdu)?;
    c.arg("garder");
    if let Some(i) = fichiers::lire_index(dossier) {
        c.args(["--index", &i.to_string()]);
    }
    systeme::detacher(&mut c);
    Tuyau::lancer(c)
}

/// Suit la courbe choisie jusqu'à ce qu'elle soit retirée, ou qu'on lui demande de s'arrêter.
fn conduire(dossier: &Path) {
    let seconde = Duration::from_secs(1);
    let Some(_cle) = fichiers::prendre(&dossier.join(fichiers::VERROU_CONDUITE), seconde) else {
        return; // déjà lancé
    };
    let Some(choix) = fichiers::premier_choix(dossier) else { return };
    systeme::discret();
    let (d1, d2) = (dossier.to_owned(), dossier.to_owned());
    let ouvrir = move || Nvml::ouvrir(fichiers::lire_index(&d1));
    let conducteur = Rc::new(RefCell::new(Conducteur::nouveau(ouvrir, move || lancer_gardien(&d2), choix)));
    let a_la_fin = Rc::clone(&conducteur);
    let mut guet = Guet::nouveau(
        dossier,
        Box::new(move || {
            a_la_fin.borrow_mut().finir(INSISTER_FIN_DE_SESSION, seconde);
        }),
    );
    let mut effacement = Surveille::nouveau(dossier.join(fichiers::VERROU_EFFACEMENT));
    let debut = Instant::now();
    let (mut lu, mut relire, mut tours) = (debut, true, 0);
    loop {
        if relire {
            if fichiers::arret_demande(dossier) {
                break;
            }
            match fichiers::lire_choix(dossier) {
                Ok(Some(c)) => {
                    conducteur.borrow_mut().suivre(c);
                    (lu, relire) = (Instant::now(), false);
                }
                Ok(None) => break,
                Err(_) => {} // illisible en ce moment : la même courbe, et on relira
            }
        }
        let efface = effacement.tenu();
        let pause = conducteur.borrow_mut().tour(debut.elapsed().as_secs_f64(), efface);
        let arret = conducteur.borrow().arret;
        if let Some(motif) = arret {
            fichiers::noter_motif(dossier, motif);
            break;
        }
        tours += 1;
        if tours == TOURS_AVANT_ALLEGER {
            systeme::alleger();
        }
        // Une recherche écrit sans arrêt dans ce dossier : pendant ce temps, seule l'heure réveille.
        match guet.attendre(Duration::from_secs_f64(pause), !efface) {
            Reveil::FinDeSession => break,
            r => relire |= r == Reveil::Dossier || efface || lu.elapsed() >= RELIRE,
        }
    }
    conducteur.borrow_mut().finir(INSISTER, seconde);
}

/// Lance le conducteur s'il y a une courbe à suivre et qu'il ne tourne pas déjà. Faux : Windows a refusé.
fn lancer(dossier: &Path) -> bool {
    if fichiers::premier_choix(dossier).is_none() {
        return true;
    }
    let cle = fichiers::prendre(&dossier.join(fichiers::VERROU_CONDUITE), Duration::ZERO);
    if cle.is_none() {
        return true; // il tourne déjà
    }
    drop(cle);
    fichiers::oublier_arret(dossier);
    let Ok(mut c) = ce_programme() else { return false };
    c.arg("conduire").arg("--dossier").arg(dossier);
    c.stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null());
    systeme::detacher(&mut c).spawn().is_ok()
}
