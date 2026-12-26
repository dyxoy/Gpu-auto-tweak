//! Le gardien : un second programme, lancé avant la première écriture. Il rend les ventilateurs à la carte si celui qui
//! les règle disparaît ou se fige, ou s'il les laisse trop lents alors que la carte est très chaude.
//!
//! Les deux se parlent par deux tuyaux (entrée et sortie du gardien), un octet à la fois : rien n'est écrit sur le
//! disque, et Windows ferme les tuyaux tout seul quand l'un des deux disparaît, même tué.

use std::io::{Read, Write};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use crate::carte::{Acces, Carte, Erreur};
use crate::conducteur::{GardienPerdu, Lien};
use crate::courbe::PLEIN_C;
use crate::systeme;

// Du gardien vers celui qui règle les ventilateurs, et retour. Aussi connus de `gpu_tuner/securite/ventilateurs.py`.
pub const PRET: u8 = b'P';
pub const VIVANT: u8 = b'.';
pub const INTERVENU: u8 = b'!';
pub const FIN: u8 = b'F';

const ESSAIS: u32 = 5;
const INSISTER_SEUL: u32 = 12; // personne d'autre ne rendra les ventilateurs : on insiste une minute
const CHAUD_C: f64 = 70.0; // à l'arrêt complet au-dessus : anormal
const TRES_CHAUD_C: f64 = PLEIN_C + 2.0;
const ECART_REGLE: i32 = 10;
const PILE: usize = 64 * 1024; // le fil de lecture ne fait qu'attendre un octet

pub struct Delais {
    pub silence: Duration,   // plus aucun signe de vie : figé
    pub tour: Duration,      // entre deux relevés de la carte
    pub trop_lent: Duration, // carte très chaude et ventilateurs lents : délai avant d'intervenir
    pub pause: Duration,     // entre deux tentatives
}

impl Delais {
    pub fn nouveaux(silence: Duration) -> Delais {
        let s = Duration::from_secs;
        Delais { silence, tour: s(2), trop_lent: s(5), pause: s(1) }
    }
}

#[derive(Debug, PartialEq)]
pub enum Issue {
    FinNormale,
    Disparu,
}

/// Lit les octets un par un dans un fil à part. Le bout du tuyau ferme aussi `Receiver`.
pub fn ecouter(mut entree: impl Read + Send + 'static) -> std::io::Result<Receiver<u8>> {
    let (envoi, reception) = mpsc::channel();
    thread::Builder::new().stack_size(PILE).spawn(move || {
        let mut o = [0];
        while entree.read_exact(&mut o).is_ok() && envoi.send(o[0]).is_ok() {}
    })?;
    Ok(reception)
}

pub fn garder<C: Carte, F: FnMut() -> Result<C, Erreur>>(
    acces: &mut Acces<C, F>,
    signes: &Receiver<u8>,
    mut repondre: impl FnMut(u8),
    d: &Delais,
) -> Issue {
    repondre(PRET);
    let mut muet = Duration::ZERO;
    let mut avant = Instant::now();
    let mut releve: Option<Instant> = None;
    let mut lents_depuis: Option<Instant> = None;
    loop {
        // Un signe de vie arrive à chaque tour du conducteur : la carte est relevée au même moment, sans autre réveil.
        let attente = if releve.is_none() { Duration::ZERO } else { d.tour * 3 / 2 };
        match signes.recv_timeout(attente) {
            Ok(FIN) => return Issue::FinNormale,
            Ok(_) => {
                repondre(VIVANT);
                (muet, avant) = (Duration::ZERO, Instant::now());
            }
            Err(RecvTimeoutError::Timeout) => {
                // Un tour très long (PC réveillé d'une veille, pilote bloqué) ne suffit jamais à lui seul.
                muet += avant.elapsed().min(d.silence / 2);
                avant = Instant::now();
            }
            Err(RecvTimeoutError::Disconnected) => {
                for _ in 0..INSISTER_SEUL {
                    if acces.rendre_en_insistant(ESSAIS, d.pause) {
                        break;
                    }
                }
                return Issue::Disparu;
            }
        }
        if muet > d.silence {
            repondre(INTERVENU);
            acces.rendre_en_insistant(ESSAIS, d.pause);
            muet = Duration::ZERO;
        }
        if releve.is_some_and(|r| r.elapsed() < d.tour * 9 / 10) {
            continue;
        }
        releve = Some(Instant::now());
        if !trop_lents(acces) {
            lents_depuis = None;
        } else if lents_depuis.get_or_insert_with(Instant::now).elapsed() >= d.trop_lent {
            repondre(INTERVENU);
            acces.rendre_en_insistant(ESSAIS, d.pause);
            lents_depuis = None;
        }
    }
}

/// Carte très chaude, et ventilateurs que quelqu'un impose trop lents.
fn trop_lents<C: Carte, F: FnMut() -> Result<C, Erreur>>(acces: &mut Acces<C, F>) -> bool {
    let lire = |c: &C| {
        let t = c.temperature()?;
        if t < CHAUD_C {
            return Ok(false); // le plus souvent, une seule lecture suffit
        }
        let Some(l) = c.limites()? else { return Ok(false) };
        let s = c.suivi(l.nombre);
        let Some(d) = s.demandee.filter(|_| s.manuel == Some(true)) else { return Ok(false) };
        Ok::<bool, Erreur>(d == 0 || t >= TRES_CHAUD_C && d < l.maxi - ECART_REGLE)
    };
    // Carte muette : le conducteur, lui aussi, le verra. Elle est rouverte au relevé suivant.
    acces.carte().and_then(lire).unwrap_or_else(|_| {
        acces.fermer();
        false
    })
}

/// Côté conducteur : le gardien lancé, et ce qu'il dit.
pub struct Tuyau {
    gardien: Child,
    entree: ChildStdin,
    sortie: ChildStdout,
    sans_reponse: u32,
}

const DEMARRAGE: Duration = Duration::from_secs(15);
const PARTIR: Duration = Duration::from_secs(3); // Windows qui s'éteint n'attend pas plus de 5 s
const SANS_REPONSE_MAX: u32 = 10; // autant de signes de vie sans réponse : il est figé

impl Tuyau {
    /// Ne rend la main que quand le gardien veille pour de vrai.
    pub fn lancer(mut commande: Command) -> Result<Tuyau, GardienPerdu> {
        commande.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null());
        let mut gardien = commande.spawn().map_err(|_| GardienPerdu)?;
        if let (Some(entree), Some(mut sortie)) = (gardien.stdin.take(), gardien.stdout.take())
            && attendre_pret(&mut sortie)
        {
            return Ok(Tuyau { gardien, entree, sortie, sans_reponse: 0 });
        }
        arreter(&mut gardien);
        Err(GardienPerdu)
    }
}

impl Lien for Tuyau {
    fn battement(&mut self) -> Result<(), GardienPerdu> {
        let mut dit = [0; 32];
        let n = systeme::lire_si_pret(&mut self.sortie, &mut dit).map_err(|_| GardienPerdu)?;
        if n > 0 {
            self.sans_reponse = 0;
        }
        if dit[..n].contains(&INTERVENU) || self.sans_reponse >= SANS_REPONSE_MAX {
            return Err(GardienPerdu);
        }
        self.sans_reponse += 1;
        self.entree.write_all(&[VIVANT]).map_err(|_| GardienPerdu)
    }

    fn terminer(mut self, rendus: bool) {
        if !rendus {
            return; // tuyau fermé sans « fin » : le gardien rend les ventilateurs, et insiste
        }
        let _ = self.entree.write_all(&[FIN]);
        let debut = Instant::now();
        while matches!(self.gardien.try_wait(), Ok(None)) {
            if debut.elapsed() > PARTIR {
                return arreter(&mut self.gardien);
            }
            thread::sleep(Duration::from_millis(10));
        }
    }
}

fn attendre_pret(sortie: &mut ChildStdout) -> bool {
    let debut = Instant::now();
    let mut dit = [0];
    while debut.elapsed() < DEMARRAGE {
        match systeme::lire_si_pret(sortie, &mut dit) {
            Ok(0) => thread::sleep(Duration::from_millis(10)),
            lu => return lu.is_ok() && dit == [PRET],
        }
    }
    false
}

fn arreter(gardien: &mut Child) {
    let _ = gardien.kill();
    let _ = gardien.wait();
}

#[cfg(test)]
mod tests {
    use std::sync::mpsc::Sender;

    use super::*;
    use crate::simulee::Simulee;

    fn delais() -> Delais {
        let ms = Duration::from_millis;
        Delais { silence: ms(200), tour: ms(10), trop_lent: ms(50), pause: ms(1) }
    }

    /// Fait tourner le gardien ; `pendant` est appelée à chacune de ses réponses et à chaque relevé.
    fn garder_avec(c: &Simulee, signes: Receiver<u8>, repondre: impl FnMut(u8)) -> Issue {
        let c = c.clone();
        garder(&mut Acces::nouveau(move || c.parler().map(|()| c.clone())), &signes, repondre, &delais())
    }

    fn imposee(vitesse: i32, temperature: u32) -> Simulee {
        let c = Simulee::nouvelle();
        c.vue().vitesse = vitesse;
        c.vue().temperature = temperature;
        c
    }

    fn bientot(ms: u64, f: impl FnOnce(Sender<u8>) + Send + 'static) -> Receiver<u8> {
        let (e, r) = mpsc::channel();
        thread::spawn(move || {
            thread::sleep(Duration::from_millis(ms));
            f(e);
        });
        r
    }

    #[test]
    fn fin_normale_rien_n_est_touche() {
        let c = imposee(40, 50);
        let mut dit = Vec::new();
        assert_eq!(garder_avec(&c, bientot(50, |e| e.send(FIN).unwrap()), |o| dit.push(o)), Issue::FinNormale);
        assert!(dit == [PRET] && c.vue().vitesse == 40);
    }

    #[test]
    fn programme_disparu_meme_si_la_carte_met_du_temps_a_repondre() {
        let c = imposee(40, 50);
        c.vue().muette = 20;
        assert_eq!(garder_avec(&c, bientot(0, drop), |_| ()), Issue::Disparu);
        assert_eq!(c.vue().vitesse, -1);
    }

    #[test]
    fn programme_fige_puis_vivant() {
        let c = imposee(40, 50);
        let mut dit = Vec::new();
        let signes = bientot(400, |e| {
            for _ in 0..30 {
                e.send(VIVANT).unwrap();
                thread::sleep(Duration::from_millis(10));
            }
            e.send(FIN).unwrap();
        });
        assert_eq!(garder_avec(&c, signes, |o| dit.push(o)), Issue::FinNormale);
        assert_eq!(dit.iter().filter(|&&o| o == INTERVENU).count(), 1); // plus une fois qu'il donne signe de vie
        assert!(dit.iter().filter(|&&o| o == VIVANT).count() == 30 && c.vue().vitesse == -1);
    }

    #[test]
    fn ventilateurs_trop_lents() {
        for (t, vitesse, mini, trop) in [
            (92, 80, 30, true),
            (92, 95, 30, false),
            (91, 30, 30, false),
            (70, 0, 0, true),
            (69, 0, 0, false),
            (99, -1, 30, false),
        ] {
            let c = imposee(vitesse, t);
            c.vue().mini = mini;
            let mut dit = Vec::new();
            garder_avec(&c, bientot(150, |e| e.send(FIN).unwrap()), |o| dit.push(o));
            assert_eq!((dit.contains(&INTERVENU), c.vue().vitesse), (trop, if trop { -1 } else { vitesse }), "{t} °C");
        }
    }

    #[test]
    fn pc_reveille_d_une_veille() {
        // Un tour qui a duré très longtemps ne veut pas dire que l'autre programme est figé : il se réveille aussi.
        let c = imposee(40, 50);
        let mut dit = Vec::new();
        let signes = bientot(650, |e| {
            e.send(VIVANT).unwrap();
            e.send(FIN).unwrap();
        });
        let ouvrir = || {
            thread::sleep(Duration::from_millis(600));
            Ok(c.clone())
        };
        garder(&mut Acces::nouveau(ouvrir), &signes, |o| dit.push(o), &delais());
        assert_eq!(dit, [PRET, VIVANT]);
    }

    #[test]
    fn lents_deux_fois_mais_jamais_longtemps() {
        let c = imposee(0, 80);
        c.vue().mini = 0;
        let ms = Duration::from_millis;
        let signes = bientot(150, move |e| {
            for _ in 0..2 {
                e.send(VIVANT).unwrap();
                thread::sleep(ms(150));
            }
            e.send(FIN).unwrap();
        });
        let mut dit = Vec::new();
        let repondre = |o| {
            dit.push(o);
            if o == VIVANT {
                let t = c.vue().temperature;
                c.vue().temperature = 120 - t; // 80, 40, puis 80
            }
        };
        let d = Delais { silence: ms(5000), trop_lent: ms(250), ..delais() };
        garder(&mut Acces::nouveau(|| Ok(c.clone())), &signes, repondre, &d);
        assert_eq!(dit, [PRET, VIVANT, VIVANT]);
    }

    #[test]
    fn carte_muette_un_instant() {
        let c = imposee(0, 80);
        c.vue().mini = 0;
        let c2 = c.clone();
        let mut acces = Acces::nouveau(move || Ok(c2.clone()));
        assert!(trop_lents(&mut acces));
        c.vue().muette = 1;
        assert!(!trop_lents(&mut acces) && trop_lents(&mut acces)); // muette une fois : rouverte
    }
}
