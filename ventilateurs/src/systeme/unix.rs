//! Développement et essais seulement : le logiciel est fait pour Windows.

use std::ffi::{CStr, CString, OsStr, c_char, c_int, c_short, c_ulong, c_void};
use std::fs;
use std::io::{self, ErrorKind, Read};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{ChildStdout, Command};
use std::thread;
use std::time::{Duration, Instant, SystemTime};

use super::Reveil;

pub const NVML: &str = "libnvidia-ml.so.1";
const RTLD_NOW: c_int = 2;
const POLLIN: c_short = 1;

#[repr(C)]
struct PollFd {
    fd: c_int,
    attendu: c_short,
    vu: c_short,
}

unsafe extern "C" {
    fn dlopen(nom: *const c_char, options: c_int) -> *mut c_void;
    fn dlsym(b: *mut c_void, nom: *const c_char) -> *mut c_void;
    fn dlclose(b: *mut c_void) -> c_int;
    fn poll(fds: *mut PollFd, nombre: c_ulong, ms: c_int) -> c_int;
}

pub struct Bibliotheque(*mut c_void);

impl Bibliotheque {
    pub fn systeme(nom: &str) -> Option<Bibliotheque> {
        Self::ouvrir(OsStr::new(nom))
    }

    #[cfg(feature = "essai")]
    pub fn essai(chemin: &OsStr) -> Option<Bibliotheque> {
        Self::ouvrir(chemin)
    }

    fn ouvrir(nom: &OsStr) -> Option<Bibliotheque> {
        let nom = CString::new(nom.as_bytes()).ok()?;
        let b = unsafe { dlopen(nom.as_ptr(), RTLD_NOW) };
        (!b.is_null()).then_some(Bibliotheque(b))
    }

    pub fn fonction(&self, nom: &CStr) -> Option<*mut c_void> {
        let f = unsafe { dlsym(self.0, nom.as_ptr()) };
        (!f.is_null()).then_some(f)
    }
}

impl Drop for Bibliotheque {
    fn drop(&mut self) {
        unsafe { dlclose(self.0) };
    }
}

/// Lit ce qui est déjà arrivé, sans attendre (0 : rien). Erreur : l'autre programme a disparu.
pub fn lire_si_pret(tuyau: &mut ChildStdout, octets: &mut [u8]) -> io::Result<usize> {
    let mut p = PollFd { fd: tuyau.as_raw_fd(), attendu: POLLIN, vu: 0 };
    match unsafe { poll(&mut p, 1, 0) } {
        0 => Ok(0),
        n if n < 0 => Err(io::Error::last_os_error()),
        _ => match tuyau.read(octets)? {
            0 => Err(ErrorKind::BrokenPipe.into()),
            n => Ok(n),
        },
    }
}

pub fn discret() {}

pub fn alleger() {}

/// Reste après la fin de celui qui le lance.
pub fn detacher(c: &mut Command) -> &mut Command {
    c.process_group(0)
}

pub struct Guet {
    dossier: PathBuf,
    vu: Option<SystemTime>,
}

impl Guet {
    pub fn nouveau(dossier: &Path, _a_la_fin: Box<dyn FnOnce()>) -> Guet {
        Guet { dossier: dossier.to_owned(), vu: Self::date(dossier) }
    }

    fn date(dossier: &Path) -> Option<SystemTime> {
        fs::metadata(dossier).and_then(|m| m.modified()).ok()
    }

    /// `fichiers` : un changement dans le dossier réveille aussi.
    pub fn attendre(&mut self, duree: Duration, fichiers: bool) -> Reveil {
        let debut = Instant::now();
        loop {
            let date = Self::date(&self.dossier);
            if fichiers && (date != self.vu || date.is_none()) {
                self.vu = date;
                return Reveil::Dossier;
            }
            let Some(reste) = duree.checked_sub(debut.elapsed()) else { return Reveil::Heure };
            thread::sleep(reste.min(Duration::from_millis(100)));
        }
    }
}
