//! La vraie carte, par la bibliothèque NVML du pilote NVIDIA. Même lecture que `gpu_tuner/materiel/nvidia_nvml.py`.
//! Testé avec une imitation (`faux_nvml`) : à tester sur le PC.

use std::ffi::{CStr, c_char, c_int, c_uint, c_void};

use crate::carte::{Carte, Erreur, Limites, Suivi};
use crate::garde::Jeton;
use crate::sha256;
use crate::systeme::Bibliotheque;

type Poignee = *mut c_void;
type Lire = unsafe extern "C" fn(Poignee, *mut c_uint) -> c_int;
type LireVentilateur = unsafe extern "C" fn(Poignee, c_uint, *mut c_uint) -> c_int;
type LireTexte = unsafe extern "C" fn(Poignee, *mut c_char, c_uint) -> c_int;

/// « Ne répond pas en ce moment », à ne jamais confondre avec « cette carte ne sait pas faire ».
const CODES_PASSAGERS: [c_int; 12] = [1, 9, 10, 11, 15, 16, 17, 18, 19, 27, 28, 29];
const CODE_INCONNU: c_int = 999; // ambigu : la carte répond-elle à une lecture que toutes savent faire ?
const PORTABLES: [&str; 2] = ["laptop", "max-q"]; // ventilateurs gérés par le fabricant du portable
const POLITIQUE_MANUELLE: c_uint = 1;
const CAPTEUR_GPU: c_int = 0;

#[repr(C)]
struct Pci {
    ancien_bus: [c_char; 16],
    domaine: c_uint,
    bus: c_uint,
    appareil: c_uint,
    identifiant: c_uint,
    sous_systeme: c_uint,
    nouveau_bus: [c_char; 32],
}

/// Toutes les fonctions utilisées, cherchées une seule fois à l'ouverture. Facultative : absente d'un vieux pilote.
struct Fonctions {
    fermer: unsafe extern "C" fn() -> c_int,
    temperature: unsafe extern "C" fn(Poignee, c_int, *mut c_uint) -> c_int,
    nom: LireTexte,
    pci: unsafe extern "C" fn(Poignee, *mut Pci) -> c_int,
    bios: Option<LireTexte>,
    uuid: Option<LireTexte>,
    nombre: Option<Lire>,
    plage: Option<unsafe extern "C" fn(Poignee, *mut c_uint, *mut c_uint) -> c_int>,
    demandee: Option<LireVentilateur>,
    politique: Option<LireVentilateur>,
    imposer: Option<unsafe extern "C" fn(Poignee, c_uint, c_uint) -> c_int>,
    rendre: Option<unsafe extern "C" fn(Poignee, c_uint) -> c_int>,
}

pub struct Nvml {
    f: Fonctions,
    h: Poignee,
    // En dernier : la bibliothèque n'est retirée de la mémoire qu'après sa fermeture. Un pilote mis à jour est ainsi
    // relu pour de vrai à la prochaine ouverture.
    _bibliotheque: Bibliotheque,
}

fn verifier(code: c_int) -> Result<(), Erreur> {
    if code == 0 { Ok(()) } else { Err(Erreur::Nvml(code)) }
}

fn chercher<T: Copy>(b: &Bibliotheque, nom: &CStr) -> Option<T> {
    const { assert!(size_of::<T>() == size_of::<*mut c_void>()) };
    let p = b.fonction(nom)?;
    // Sûr : T est toujours un type de fonction de la bibliothèque, de la taille d'un pointeur (vérifiée au-dessus).
    Some(unsafe { std::mem::transmute_copy(&p) })
}

impl Nvml {
    /// `index` : numéro de la carte (None : fichier abîmé), sans importance quand le PC n'a qu'une carte NVIDIA.
    pub fn ouvrir(index: Option<i64>) -> Result<Nvml, Erreur> {
        let b = Bibliotheque::nvml().ok_or(Erreur::Absente)?;
        let ouvrir: unsafe extern "C" fn() -> c_int = chercher(&b, c"nvmlInit_v2").ok_or(Erreur::Absente)?;
        let compter: unsafe extern "C" fn(*mut c_uint) -> c_int =
            chercher(&b, c"nvmlDeviceGetCount_v2").ok_or(Erreur::Absente)?;
        let prendre: unsafe extern "C" fn(c_uint, *mut Poignee) -> c_int =
            chercher(&b, c"nvmlDeviceGetHandleByIndex_v2").ok_or(Erreur::Absente)?;
        let f = Fonctions {
            fermer: chercher(&b, c"nvmlShutdown").ok_or(Erreur::Absente)?,
            temperature: chercher(&b, c"nvmlDeviceGetTemperature").ok_or(Erreur::Absente)?,
            nom: chercher(&b, c"nvmlDeviceGetName").ok_or(Erreur::Absente)?,
            pci: chercher(&b, c"nvmlDeviceGetPciInfo_v3").ok_or(Erreur::Absente)?,
            bios: chercher(&b, c"nvmlDeviceGetVbiosVersion"),
            uuid: chercher(&b, c"nvmlDeviceGetUUID"),
            nombre: chercher(&b, c"nvmlDeviceGetNumFans"),
            plage: chercher(&b, c"nvmlDeviceGetMinMaxFanSpeed"),
            demandee: chercher(&b, c"nvmlDeviceGetTargetFanSpeed"),
            politique: chercher(&b, c"nvmlDeviceGetFanControlPolicy_v2"),
            imposer: chercher(&b, c"nvmlDeviceSetFanSpeed_v2"),
            rendre: chercher(&b, c"nvmlDeviceSetDefaultFanSpeed_v2"),
        };
        verifier(unsafe { ouvrir() })?;
        let mut carte = Nvml { f, h: std::ptr::null_mut(), _bibliotheque: b }; // refermée quoi qu'il arrive ensuite
        let mut combien = 0;
        verifier(unsafe { compter(&mut combien) })?;
        let index = if combien == 1 { Some(0) } else { index.and_then(|i| c_uint::try_from(i).ok()) };
        verifier(unsafe { prendre(index.ok_or(Erreur::Illisible)?, &mut carte.h) })?;
        Ok(carte)
    }

    fn texte(&self, f: LireTexte) -> Result<String, Erreur> {
        let mut t = [0u8; 96];
        verifier(unsafe { f(self.h, t.as_mut_ptr().cast(), t.len() as c_uint) })?;
        let fin = t.iter().position(|&o| o == 0).unwrap_or(t.len());
        Ok(String::from_utf8_lossy(&t[..fin]).into_owned())
    }

    fn passagere(&self, e: &Erreur) -> bool {
        match e {
            Erreur::Nvml(CODE_INCONNU) => self.temperature().is_err(),
            Erreur::Nvml(c) => CODES_PASSAGERS.contains(c),
            _ => false,
        }
    }

    fn lire_limites(&self) -> Result<Option<Limites>, Erreur> {
        let (Some(nombre), Some(plage), Some(_), Some(_)) =
            (self.f.nombre, self.f.plage, self.f.imposer, self.f.rendre)
        else {
            return Ok(None);
        };
        let (mut n, mut mini, mut maxi) = (0, 0, 0);
        verifier(unsafe { nombre(self.h, &mut n) })?;
        verifier(unsafe { plage(self.h, &mut mini, &mut maxi) })?;
        if n == 0 || mini >= maxi || mini > 100 {
            return Ok(None);
        }
        Ok(Some(Limites { nombre: n, mini: mini as i32, maxi: maxi.min(100) as i32 }))
    }
}

impl Drop for Nvml {
    fn drop(&mut self) {
        unsafe { (self.f.fermer)() };
    }
}

impl Carte for Nvml {
    fn limites(&self) -> Result<Option<Limites>, Erreur> {
        let nom = self.texte(self.f.nom)?.to_lowercase();
        if PORTABLES.iter().any(|p| nom.contains(p)) {
            return Ok(None);
        }
        match self.lire_limites() {
            Err(e) if !self.passagere(&e) => Ok(None),
            r => r,
        }
    }

    fn temperature(&self) -> Result<f64, Erreur> {
        let mut t = 0;
        verifier(unsafe { (self.f.temperature)(self.h, CAPTEUR_GPU, &mut t) })?;
        Ok(f64::from(t))
    }

    fn suivi(&self, nombre: u32) -> Suivi {
        let tous = |f: Option<LireVentilateur>| {
            (0..nombre).filter_map(move |i| {
                let mut v = 0;
                verifier(unsafe { f?(self.h, i, &mut v) }).ok().map(|()| v)
            })
        };
        // La plus lente : un seul ventilateur resté en arrière doit se voir.
        let demandee = tous(self.f.demandee).min().map(|v| v.min(1000) as i32);
        let manuel = tous(self.f.politique).map(|p| p == POLITIQUE_MANUELLE).reduce(|a, b| a || b);
        Suivi { demandee, manuel }
    }

    fn empreinte(&self) -> Result<String, Erreur> {
        let mut pci: Pci = unsafe { std::mem::zeroed() };
        verifier(unsafe { (self.f.pci)(self.h, &mut pci) })?;
        let facultatif = |f: Option<LireTexte>| f.and_then(|f| self.texte(f).ok()).unwrap_or_default();
        let sous = match pci.sous_systeme {
            0 => String::new(),
            s => format!("{:04x}:{:04x}", s & 0xffff, s >> 16),
        };
        let mut unique = facultatif(self.f.uuid);
        if !unique.is_empty() {
            unique = sha256::hexa(unique.as_bytes());
            unique.truncate(16);
        }
        Ok(format!("nvidia|10de:{:04x}|{sous}|{}|{unique}", pci.identifiant >> 16, facultatif(self.f.bios)))
    }

    fn imposer(&self, _: &Jeton, ventilateur: u32, vitesse: u32) -> Result<(), Erreur> {
        verifier(unsafe { self.f.imposer.ok_or(Erreur::Absente)?(self.h, ventilateur, vitesse) })
    }

    fn rendre(&self, _: &Jeton, ventilateur: u32) -> Result<(), Erreur> {
        verifier(unsafe { self.f.rendre.ok_or(Erreur::Absente)?(self.h, ventilateur) })
    }
}
