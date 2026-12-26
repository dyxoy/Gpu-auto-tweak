//! Imitation de NVML : mêmes noms et mêmes formes que la vraie bibliothèque, une carte à deux ventilateurs dont l'état
//! est dans les fichiers du dossier `FAUX_NVML` :
//!
//! - `temperature` : en °C (50 si le fichier manque) ;
//! - `ventilateur` : vitesse imposée, ou -1 quand la carte s'en occupe. Écrit par cette bibliothèque ;
//! - `mini` : plus basse vitesse acceptée (30) ;
//! - `muette` : tant que ce fichier existe, la carte ne répond plus ;
//! - `appels` : une ligne par écriture reçue ;
//! - `lectures` : un octet par lecture de la température, seulement si ce fichier existe.

#![allow(clippy::missing_safety_doc)] // les mêmes règles que la vraie bibliothèque : pointeurs valides

use std::ffi::{c_char, c_int, c_uint, c_void};
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;

const REUSSI: c_int = 0;
const PERDUE: c_int = 15;
const ARGUMENT: c_int = 2;
const VENTILATEURS: c_uint = 2;

fn chemin(nom: &str) -> PathBuf {
    PathBuf::from(std::env::var_os("FAUX_NVML").unwrap_or_default()).join(nom)
}

fn lire(nom: &str, sinon: i64) -> i64 {
    // Écrit à l'instant par l'essai : fichier vide, ou tenu par un autre programme sous Windows.
    for _ in 0..50 {
        match fs::read_to_string(chemin(nom)) {
            Ok(t) => {
                if let Ok(v) = t.trim().parse() {
                    return v;
                }
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return sinon,
            Err(_) => {}
        }
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
    sinon
}

fn reponse(f: impl FnOnce()) -> c_int {
    if chemin("muette").exists() {
        return PERDUE;
    }
    f();
    REUSSI
}

fn ecrire(ligne: String, vitesse: i64) -> c_int {
    reponse(|| {
        if let Ok(mut f) = OpenOptions::new().append(true).create(true).open(chemin("appels")) {
            let _ = writeln!(f, "{ligne}");
        }
        let _ = fs::write(chemin("ventilateur"), vitesse.to_string());
    })
}

/// # Safety
/// `vers` a la place de `taille` octets.
unsafe fn texte(t: &str, vers: *mut c_char, taille: c_uint) -> c_int {
    if t.len() >= taille as usize {
        return 7; // « Insufficient Size »
    }
    reponse(|| unsafe {
        std::ptr::copy_nonoverlapping(t.as_ptr().cast(), vers, t.len());
        *vers.add(t.len()) = 0;
    })
}

#[repr(C)]
pub struct Pci {
    ancien_bus: [c_char; 16],
    domaine: c_uint,
    bus: c_uint,
    appareil: c_uint,
    identifiant: c_uint,
    sous_systeme: c_uint,
    nouveau_bus: [c_char; 32],
}

#[unsafe(no_mangle)]
pub extern "C" fn nvmlInit_v2() -> c_int {
    reponse(|| ())
}

#[unsafe(no_mangle)]
pub extern "C" fn nvmlShutdown() -> c_int {
    REUSSI
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetCount_v2(n: *mut c_uint) -> c_int {
    reponse(|| unsafe { *n = 1 })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetHandleByIndex_v2(index: c_uint, h: *mut *mut c_void) -> c_int {
    if index != 0 {
        return ARGUMENT;
    }
    reponse(|| unsafe { *h = std::ptr::dangling_mut::<u64>().cast() })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetTemperature(_: *mut c_void, _: c_int, t: *mut c_uint) -> c_int {
    if let Ok(mut f) = OpenOptions::new().append(true).open(chemin("lectures")) {
        let _ = f.write_all(b".");
    }
    reponse(|| unsafe { *t = lire("temperature", 50) as c_uint })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetName(_: *mut c_void, vers: *mut c_char, taille: c_uint) -> c_int {
    unsafe { texte("NVIDIA GeForce RTX 5070", vers, taille) }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetVbiosVersion(_: *mut c_void, vers: *mut c_char, taille: c_uint) -> c_int {
    unsafe { texte("98.05.36.00.01", vers, taille) }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetUUID(_: *mut c_void, vers: *mut c_char, taille: c_uint) -> c_int {
    unsafe { texte("GPU-00000000-essai", vers, taille) }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetPciInfo_v3(_: *mut c_void, pci: *mut Pci) -> c_int {
    reponse(|| unsafe {
        (*pci).identifiant = 0x2f04_10de;
        (*pci).sous_systeme = 0x1234_1043;
    })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetNumFans(_: *mut c_void, n: *mut c_uint) -> c_int {
    reponse(|| unsafe { *n = VENTILATEURS })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetMinMaxFanSpeed(_: *mut c_void, mini: *mut c_uint, maxi: *mut c_uint) -> c_int {
    reponse(|| unsafe {
        *mini = lire("mini", 30) as c_uint;
        *maxi = 100;
    })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetTargetFanSpeed(_: *mut c_void, i: c_uint, v: *mut c_uint) -> c_int {
    if i >= VENTILATEURS {
        return ARGUMENT;
    }
    reponse(|| unsafe { *v = lire("ventilateur", -1).max(0) as c_uint })
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn nvmlDeviceGetFanControlPolicy_v2(_: *mut c_void, i: c_uint, p: *mut c_uint) -> c_int {
    if i >= VENTILATEURS {
        return ARGUMENT;
    }
    reponse(|| unsafe { *p = c_uint::from(lire("ventilateur", -1) >= 0) })
}

#[unsafe(no_mangle)]
pub extern "C" fn nvmlDeviceSetFanSpeed_v2(_: *mut c_void, i: c_uint, v: c_uint) -> c_int {
    if i >= VENTILATEURS || v > 100 {
        return ARGUMENT;
    }
    ecrire(format!("imposer {i} {v}"), v.into())
}

#[unsafe(no_mangle)]
pub extern "C" fn nvmlDeviceSetDefaultFanSpeed_v2(_: *mut c_void, i: c_uint) -> c_int {
    if i >= VENTILATEURS {
        return ARGUMENT;
    }
    ecrire(format!("rendre {i}"), -1)
}
