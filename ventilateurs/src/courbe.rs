//! De la température à la vitesse voulue. Mêmes règles que `gpu_tuner/ventilation.py` (les tests des préréglages suivent
//! la courbe en Python) : `tests/fixtures/regulateur.csv` vérifie que les deux donnent toujours la même vitesse.

use crate::json::Json;

pub const ARRET_C: f64 = 60.0; // en dessous : ventilateurs coupés
pub const PLEIN_C: f64 = 90.0; // à partir de là : 100 %
const HYSTERESIS_C: f64 = 3.0; // la vitesse ne redescend, et les ventilateurs ne se coupent, que 3 °C plus bas
const ARRET_APRES_S: f64 = 20.0; // et seulement après 20 s

#[derive(Debug, Clone, PartialEq)]
pub struct Courbe(Vec<(i64, i64)>);

impl Courbe {
    /// Relue dans un fichier (None : impossible) : de 60 à 90 °C, sans jamais redescendre, 100 % au bout.
    pub fn lue(valeur: &Json) -> Option<Courbe> {
        let points: Vec<(i64, i64)> = valeur
            .liste()?
            .iter()
            .map(|p| match p.liste()? {
                [t, v] => Some((t.entier()?, v.entier()?)),
                _ => None,
            })
            .collect::<Option<_>>()?;
        let bonne = (2..=20).contains(&points.len())
            && points[0].0 == ARRET_C as i64
            && points[0].1 >= 0
            && points[points.len() - 1] == (PLEIN_C as i64, 100)
            && points.windows(2).all(|p| p[1].0 > p[0].0 && p[1].1 >= p[0].1);
        bonne.then_some(Courbe(points))
    }

    pub fn vitesse(&self, t: f64) -> i32 {
        if t >= PLEIN_C {
            return 100;
        }
        let mut avant = self.0[0];
        if t <= avant.0 as f64 {
            return avant.1 as i32;
        }
        for &p in &self.0[1..] {
            if t <= p.0 as f64 {
                let part = (t - avant.0 as f64) / (p.0 - avant.0) as f64;
                return (avant.1 as f64 + part * (p.1 - avant.1) as f64).round_ties_even() as i32;
            }
            avant = p;
        }
        100
    }
}

#[derive(Debug)]
pub struct Regulateur {
    courbe: Courbe,
    mini: i32,
    marche: bool,
    voulue: i32,
    froid_depuis: Option<f64>,
}

impl Regulateur {
    /// `mini` : plus basse vitesse acceptée par la carte.
    pub fn nouveau(courbe: Courbe, mini: i32) -> Regulateur {
        Regulateur { courbe, mini, marche: false, voulue: 0, froid_depuis: None }
    }

    /// None : laisser la carte faire (ventilateurs coupés si elle sait).
    pub fn consigne(&mut self, t: f64, maintenant: f64) -> Option<i32> {
        if t >= ARRET_C {
            self.froid_depuis = None;
            if !self.marche {
                (self.marche, self.voulue) = (true, 0);
            }
        } else if self.marche {
            if t > ARRET_C - HYSTERESIS_C {
                self.froid_depuis = None;
            } else if maintenant - *self.froid_depuis.get_or_insert(maintenant) >= ARRET_APRES_S {
                (self.marche, self.froid_depuis) = (false, None);
            }
        }
        if !self.marche {
            return None;
        }
        let v = self.courbe.vitesse(t).max(self.voulue.min(self.courbe.vitesse(t + HYSTERESIS_C)));
        self.voulue = v.max(self.mini).min(100);
        Some(self.voulue)
    }
}

#[cfg(test)]
pub mod tests {
    use super::*;

    pub fn courbe(v: [i64; 6]) -> Courbe {
        let points: Vec<String> = v.iter().enumerate().map(|(i, v)| format!("[{}, {v}]", 60 + 5 * i)).collect();
        Courbe::lue(&Json::lire(&format!("[{}, [90, 100]]", points.join(", "))).unwrap()).unwrap()
    }

    #[test]
    fn courbes_impossibles_refusees() {
        for t in [
            "null",
            "60",
            "[]",
            "[[90, 100]]",
            "[[60, 30], [90, 99]]",
            "[[60, 30], [91, 100]]",
            "[[59, 30], [90, 100]]",
            "[[60, 30], [70, 20], [90, 100]]",
            "[[60, 30], [60, 40], [90, 100]]",
            "[[60, -1], [90, 100]]",
            "[[60, true], [90, 100]]",
            "[[60, 30.0], [90, 100]]",
            "[[60], [90, 100]]",
            "[[60, 30, 1], [90, 100]]",
            "[[60, 30], [70, 101], [90, 100]]",
        ] {
            assert_eq!(Courbe::lue(&Json::lire(t).unwrap()), None, "{t}");
        }
        let longue: Vec<String> = (61..80).map(|t| format!("[{t}, 40]")).collect();
        let longue = format!("[[60, 30], {}, [90, 100]]", longue.join(", "));
        assert_eq!(Courbe::lue(&Json::lire(&longue).unwrap()), None);
    }

    /// Le même fichier est vérifié par `tests/test_ventilateurs.py` : les deux programmes ne peuvent pas diverger.
    #[test]
    fn meme_vitesse_que_le_logiciel() {
        let mut r: Option<Regulateur> = None;
        let mut lignes = 0;
        for ligne in include_str!("../../tests/fixtures/regulateur.csv").lines() {
            let champs: Vec<&str> = ligne.split(';').collect();
            if champs[0] == "courbe" {
                let c = Courbe::lue(&Json::lire(champs[2]).unwrap()).unwrap();
                r = Some(Regulateur::nouveau(c, champs[1].parse().unwrap()));
                continue;
            }
            let (t, s): (f64, f64) = (champs[0].parse().unwrap(), champs[1].parse().unwrap());
            let voulue = r.as_mut().unwrap().consigne(t, s);
            assert_eq!(voulue.map_or("carte".into(), |v| v.to_string()), champs[2], "ligne {ligne}");
            lignes += 1;
        }
        assert!(lignes > 1000);
    }
}
