//! Windows, par appels directs. user32 n'est chargée que par le conducteur : elle coûte de la mémoire, et le gardien n'en
//! a pas besoin.

use std::cell::{Cell, RefCell};
use std::ffi::{CStr, OsStr, c_char, c_void};
use std::io::{self, Read};
use std::os::windows::ffi::OsStrExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::{ChildStdout, Command};
use std::ptr::{null, null_mut};
use std::thread;
use std::time::{Duration, Instant};

use super::Reveil;

type Poignee = *mut c_void;

pub const NVML: &str = "nvml.dll";
const LOAD_LIBRARY_SEARCH_SYSTEM32: u32 = 0x800;
const NORMAL_PRIORITY_CLASS: u32 = 0x20;
const PROCESS_POWER_THROTTLING: i32 = 4; // classe d'information de SetProcessInformation
const DETACHED_PROCESS: u32 = 0x8;
const CREATE_NEW_PROCESS_GROUP: u32 = 0x200;
const FILE_NOTIFY_CHANGE_FILE_NAME: u32 = 1; // créé, effacé, remplacé : le logiciel remplace toujours ses fichiers
const QS_ALLINPUT: u32 = 0x4ff;
const MWMO_INPUTAVAILABLE: u32 = 4;
const PM_REMOVE: u32 = 1;
const WAIT_FAILED: u32 = u32::MAX;
const WAIT_TIMEOUT: u32 = 258;
const WM_ENDSESSION: u32 = 0x16;
const INVALIDE: isize = -1;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryExW(nom: *const u16, fichier: Poignee, options: u32) -> Poignee;
    fn GetProcAddress(b: Poignee, nom: *const c_char) -> *mut c_void;
    fn FreeLibrary(b: Poignee) -> i32;
    fn GetModuleHandleW(nom: *const u16) -> Poignee;
    fn PeekNamedPipe(t: Poignee, o: *mut u8, taille: u32, lus: *mut u32, prets: *mut u32, reste: *mut u32) -> i32;
    fn GetCurrentProcess() -> Poignee;
    fn SetPriorityClass(p: Poignee, classe: u32) -> i32;
    fn SetProcessInformation(p: Poignee, classe: i32, valeur: *const c_void, taille: u32) -> i32;
    fn SetProcessWorkingSetSize(p: Poignee, mini: usize, maxi: usize) -> i32;
    fn FindFirstChangeNotificationW(dossier: *const u16, sous_dossiers: i32, filtre: u32) -> Poignee;
    fn FindNextChangeNotification(p: Poignee) -> i32;
    fn FindCloseChangeNotification(p: Poignee) -> i32;
}

fn large(t: &OsStr) -> Vec<u16> {
    t.encode_wide().chain([0]).collect()
}

pub struct Bibliotheque(Poignee);

impl Bibliotheque {
    pub fn systeme(nom: &str) -> Option<Bibliotheque> {
        Self::ouvrir(OsStr::new(nom), LOAD_LIBRARY_SEARCH_SYSTEM32)
    }

    #[cfg(feature = "essai")]
    pub fn essai(chemin: &OsStr) -> Option<Bibliotheque> {
        Self::ouvrir(chemin, 0)
    }

    fn ouvrir(nom: &OsStr, options: u32) -> Option<Bibliotheque> {
        let b = unsafe { LoadLibraryExW(large(nom).as_ptr(), null_mut(), options) };
        (!b.is_null()).then_some(Bibliotheque(b))
    }

    pub fn fonction(&self, nom: &CStr) -> Option<*mut c_void> {
        let f = unsafe { GetProcAddress(self.0, nom.as_ptr()) };
        (!f.is_null()).then_some(f)
    }
}

impl Drop for Bibliotheque {
    fn drop(&mut self) {
        unsafe { FreeLibrary(self.0) };
    }
}

/// Lit ce qui est déjà arrivé, sans attendre (0 : rien). Erreur : l'autre programme a disparu.
pub fn lire_si_pret(tuyau: &mut ChildStdout, octets: &mut [u8]) -> io::Result<usize> {
    let mut prets = 0;
    if unsafe { PeekNamedPipe(tuyau.as_raw_handle(), null_mut(), 0, null_mut(), &mut prets, null_mut()) } == 0 {
        return Err(io::Error::last_os_error());
    }
    let n = octets.len().min(prets as usize);
    if n == 0 { Ok(0) } else { tuyau.read(&mut octets[..n]) }
}

/// Priorité normale (une tâche planifiée tourne en priorité basse : la courbe attendrait derrière un jeu), mais au
/// régime le plus économe du processeur. Refusé par un vieux Windows : sans importance.
pub fn discret() {
    let economie: [u32; 3] = [1, 1, 1]; // version, réglage visé (vitesse d'exécution), activé
    unsafe {
        let p = GetCurrentProcess();
        SetPriorityClass(p, NORMAL_PRIORITY_CLASS);
        SetProcessInformation(p, PROCESS_POWER_THROTTLING, economie.as_ptr().cast(), size_of_val(&economie) as u32);
    }
}

/// Rend à Windows la mémoire qui n'a servi qu'au démarrage.
pub fn alleger() {
    unsafe { SetProcessWorkingSetSize(GetCurrentProcess(), usize::MAX, usize::MAX) };
}

/// Reste après la fin de celui qui le lance.
pub fn detacher(c: &mut Command) -> &mut Command {
    c.creation_flags(DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)
}

#[repr(C)]
struct Classe {
    style: u32,
    procedure: extern "system" fn(Poignee, u32, usize, isize) -> isize,
    extra_classe: i32,
    extra_fenetre: i32,
    programme: Poignee,
    icone: Poignee,
    curseur: Poignee,
    fond: Poignee,
    menu: *const u16,
    nom: *const u16,
}

#[repr(C)]
struct Message {
    fenetre: Poignee,
    message: u32,
    w: usize,
    l: isize,
    heure: u32,
    x: i32,
    y: i32,
    prive: u32,
}

type DefWindowProc = unsafe extern "system" fn(Poignee, u32, usize, isize) -> isize;
type RegisterClass = unsafe extern "system" fn(*const Classe) -> u16;
type CreateWindowEx = unsafe extern "system" fn(
    u32,
    *const u16,
    *const u16,
    u32,
    i32,
    i32,
    i32,
    i32,
    Poignee,
    Poignee,
    Poignee,
    *const c_void,
) -> Poignee;
type MsgWait = unsafe extern "system" fn(u32, *const Poignee, u32, u32, u32) -> u32;
type PeekMessage = unsafe extern "system" fn(*mut Message, Poignee, u32, u32, u32) -> i32;
type DispatchMessage = unsafe extern "system" fn(*const Message) -> isize;

/// Fonctions de user32 utiles une fois la fenêtre ouverte. La bibliothèque n'est jamais retirée de la mémoire.
#[derive(Clone, Copy)]
struct User32 {
    attendre: MsgWait,
    prendre: PeekMessage,
    distribuer: DispatchMessage,
}

thread_local! {
    static HABITUEL: Cell<Option<DefWindowProc>> = const { Cell::new(None) };
    static A_LA_FIN: RefCell<Option<Box<dyn FnOnce()>>> = const { RefCell::new(None) };
    static FINIE: Cell<bool> = const { Cell::new(false) };
}

/// Windows prévient les fenêtres qu'il ferme la session ou s'éteint, et attend leur réponse (5 s au plus) : les
/// ventilateurs sont rendus avant de répondre.
extern "system" fn recevoir(fenetre: Poignee, message: u32, w: usize, l: isize) -> isize {
    if message == WM_ENDSESSION {
        if w != 0 {
            // faux : arrêt annulé par quelqu'un d'autre
            FINIE.set(true);
            if let Some(f) = A_LA_FIN.take() {
                f();
            }
        }
        return 0;
    }
    HABITUEL.get().map_or(0, |f| unsafe { f(fenetre, message, w, l) })
}

/// Fenêtre invisible : Windows n'annonce sa fermeture qu'aux fenêtres.
fn ouvrir_fenetre() -> Option<User32> {
    let b = Bibliotheque::systeme("user32.dll")?;
    let nom = large(OsStr::new("gpu-tuner-ventilateurs"));
    // Sûr : signatures de la documentation de Microsoft, et la bibliothèque reste chargée.
    unsafe {
        use std::mem::transmute;
        let u = User32 {
            attendre: transmute::<*mut c_void, MsgWait>(b.fonction(c"MsgWaitForMultipleObjectsEx")?),
            prendre: transmute::<*mut c_void, PeekMessage>(b.fonction(c"PeekMessageW")?),
            distribuer: transmute::<*mut c_void, DispatchMessage>(b.fonction(c"DispatchMessageW")?),
        };
        let enregistrer = transmute::<*mut c_void, RegisterClass>(b.fonction(c"RegisterClassW")?);
        let creer = transmute::<*mut c_void, CreateWindowEx>(b.fonction(c"CreateWindowExW")?);
        HABITUEL.set(Some(transmute::<*mut c_void, DefWindowProc>(b.fonction(c"DefWindowProcW")?)));
        std::mem::forget(b);
        let programme = GetModuleHandleW(null());
        let rien = null_mut();
        let classe = Classe {
            style: 0,
            procedure: recevoir,
            extra_classe: 0,
            extra_fenetre: 0,
            programme,
            icone: rien,
            curseur: rien,
            fond: rien,
            menu: null(),
            nom: nom.as_ptr(),
        };
        if enregistrer(&classe) == 0 {
            return None;
        }
        let f = creer(0, nom.as_ptr(), nom.as_ptr(), 0, 0, 0, 0, 0, rien, rien, programme, null());
        (!f.is_null()).then_some(u)
    }
}

/// Dort jusqu'à l'heure dite, un changement dans le dossier, ou la fin de Windows. Aucun réveil pour rien.
pub struct Guet {
    changement: Option<Poignee>,
    user32: Option<User32>,
}

impl Guet {
    pub fn nouveau(dossier: &Path, a_la_fin: Box<dyn FnOnce()>) -> Guet {
        A_LA_FIN.set(Some(a_la_fin));
        let c = unsafe {
            FindFirstChangeNotificationW(large(dossier.as_os_str()).as_ptr(), 0, FILE_NOTIFY_CHANGE_FILE_NAME)
        };
        Guet { changement: (c as isize != INVALIDE && !c.is_null()).then_some(c), user32: ouvrir_fenetre() }
    }

    /// `fichiers` : un changement dans le dossier réveille aussi.
    pub fn attendre(&mut self, duree: Duration, fichiers: bool) -> Reveil {
        let debut = Instant::now();
        let Some(u) = self.user32 else {
            thread::sleep(duree);
            return Reveil::Dossier;
        };
        loop {
            // Même quand le délai est passé : un message en attente est toujours traité.
            let reste = duree.saturating_sub(debut.elapsed());
            let ms = u32::try_from(reste.as_micros().div_ceil(1000)).unwrap_or(1000);
            let surveille = self.changement.as_ref().filter(|_| fichiers);
            let (n, p) = surveille.map_or((0, null()), |c| (1, std::ptr::from_ref(c)));
            let r = unsafe { (u.attendre)(n, p, ms, QS_ALLINPUT, MWMO_INPUTAVAILABLE) };
            if r == n {
                let mut m: Message = unsafe { std::mem::zeroed() };
                while unsafe { (u.prendre)(&mut m, null_mut(), 0, 0, PM_REMOVE) } != 0 {
                    unsafe { (u.distribuer)(&m) };
                }
                if FINIE.get() {
                    return Reveil::FinDeSession;
                }
            } else if r < n {
                // Réarmé avant la lecture des fichiers : un changement de plus réveillera de nouveau.
                if let Some(c) = self.changement.filter(|&c| unsafe { FindNextChangeNotification(c) } == 0) {
                    unsafe { FindCloseChangeNotification(c) };
                    self.changement = None;
                }
                return Reveil::Dossier;
            } else {
                if r == WAIT_FAILED {
                    thread::sleep(reste);
                } else {
                    debug_assert_eq!(r, WAIT_TIMEOUT);
                }
                // Dossier impossible à surveiller : les fichiers sont relus à chaque tour.
                return if self.changement.is_some() { Reveil::Heure } else { Reveil::Dossier };
            }
        }
    }
}

impl Drop for Guet {
    fn drop(&mut self) {
        if let Some(c) = self.changement {
            unsafe { FindCloseChangeNotification(c) };
        }
        A_LA_FIN.set(None);
    }
}
