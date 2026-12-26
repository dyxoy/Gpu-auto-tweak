//! Lecture d'un petit fichier JSON écrit par le logiciel. Fichier abîmé (un PC qui plante en laisse) : None, jamais une
//! erreur fatale.

use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq)]
pub enum Json {
    Nul,
    Booleen(bool),
    Entier(i64),
    Decimal(f64),
    Texte(String),
    Liste(Vec<Json>),
    Objet(BTreeMap<String, Json>),
}

const PROFONDEUR_MAX: u32 = 32;

impl Json {
    pub fn lire(texte: &str) -> Option<Json> {
        let mut l = Lecteur { o: texte.as_bytes(), i: 0 };
        let v = l.valeur(0)?;
        l.espaces();
        (l.i == l.o.len()).then_some(v)
    }

    pub fn cle(&self, nom: &str) -> Option<&Json> {
        match self {
            Json::Objet(o) => o.get(nom),
            _ => None,
        }
    }

    pub fn entier(&self) -> Option<i64> {
        match self {
            Json::Entier(n) => Some(*n),
            _ => None,
        }
    }

    pub fn texte(&self) -> Option<&str> {
        match self {
            Json::Texte(t) => Some(t),
            _ => None,
        }
    }

    pub fn liste(&self) -> Option<&[Json]> {
        match self {
            Json::Liste(l) => Some(l),
            _ => None,
        }
    }
}

struct Lecteur<'a> {
    o: &'a [u8],
    i: usize,
}

impl Lecteur<'_> {
    fn voir(&self) -> Option<u8> {
        self.o.get(self.i).copied()
    }

    fn espaces(&mut self) {
        while matches!(self.voir(), Some(b' ' | b'\t' | b'\n' | b'\r')) {
            self.i += 1;
        }
    }

    fn attendu(&mut self, c: u8) -> Option<()> {
        (self.voir()? == c).then(|| self.i += 1)
    }

    fn mot(&mut self, mot: &str, v: Json) -> Option<Json> {
        self.o[self.i..].starts_with(mot.as_bytes()).then(|| {
            self.i += mot.len();
            v
        })
    }

    fn valeur(&mut self, profondeur: u32) -> Option<Json> {
        if profondeur > PROFONDEUR_MAX {
            return None;
        }
        self.espaces();
        match self.voir()? {
            b'{' => self.objet(profondeur),
            b'[' => self.liste(profondeur),
            b'"' => self.texte().map(Json::Texte),
            b't' => self.mot("true", Json::Booleen(true)),
            b'f' => self.mot("false", Json::Booleen(false)),
            b'n' => self.mot("null", Json::Nul),
            _ => self.nombre(),
        }
    }

    fn objet(&mut self, profondeur: u32) -> Option<Json> {
        self.attendu(b'{')?;
        let mut o = BTreeMap::new();
        self.espaces();
        if self.attendu(b'}').is_some() {
            return Some(Json::Objet(o));
        }
        loop {
            self.espaces();
            let cle = self.texte()?;
            self.espaces();
            self.attendu(b':')?;
            o.insert(cle, self.valeur(profondeur + 1)?);
            self.espaces();
            if self.attendu(b',').is_none() {
                self.attendu(b'}')?;
                return Some(Json::Objet(o));
            }
        }
    }

    fn liste(&mut self, profondeur: u32) -> Option<Json> {
        self.attendu(b'[')?;
        let mut l = Vec::new();
        self.espaces();
        if self.attendu(b']').is_some() {
            return Some(Json::Liste(l));
        }
        loop {
            l.push(self.valeur(profondeur + 1)?);
            self.espaces();
            if self.attendu(b',').is_none() {
                self.attendu(b']')?;
                return Some(Json::Liste(l));
            }
        }
    }

    fn chiffres(&mut self) -> Option<usize> {
        let debut = self.i;
        while matches!(self.voir(), Some(b'0'..=b'9')) {
            self.i += 1;
        }
        (self.i > debut).then_some(self.i - debut)
    }

    fn nombre(&mut self) -> Option<Json> {
        let debut = self.i;
        let _ = self.attendu(b'-');
        let zero = self.voir()? == b'0';
        if self.chiffres()? > 1 && zero {
            return None; // « 007 »
        }
        let mut decimal = false;
        if self.attendu(b'.').is_some() {
            self.chiffres()?;
            decimal = true;
        }
        if matches!(self.voir(), Some(b'e' | b'E')) {
            self.i += 1;
            if matches!(self.voir(), Some(b'+' | b'-')) {
                self.i += 1;
            }
            self.chiffres()?;
            decimal = true;
        }
        let texte = std::str::from_utf8(&self.o[debut..self.i]).ok()?;
        if decimal { texte.parse().ok().map(Json::Decimal) } else { texte.parse().ok().map(Json::Entier) }
    }

    fn texte(&mut self) -> Option<String> {
        self.attendu(b'"')?;
        let mut t = Vec::new();
        loop {
            let c = self.voir()?;
            self.i += 1;
            match c {
                b'"' => return String::from_utf8(t).ok(),
                0..=0x1f => return None,
                b'\\' => {
                    let e = self.voir()?;
                    self.i += 1;
                    let c = match e {
                        b'"' | b'\\' | b'/' => char::from(e),
                        b'b' => '\u{8}',
                        b'f' => '\u{c}',
                        b'n' => '\n',
                        b'r' => '\r',
                        b't' => '\t',
                        b'u' => self.unicode()?,
                        _ => return None,
                    };
                    t.extend_from_slice(c.encode_utf8(&mut [0; 4]).as_bytes());
                }
                _ => t.push(c),
            }
        }
    }

    fn hexa(&mut self) -> Option<u32> {
        let h = self.o.get(self.i..self.i + 4)?;
        if !h.iter().all(u8::is_ascii_hexdigit) {
            return None;
        }
        self.i += 4;
        u32::from_str_radix(std::str::from_utf8(h).ok()?, 16).ok()
    }

    fn unicode(&mut self) -> Option<char> {
        let a = self.hexa()?;
        if !(0xd800..0xdc00).contains(&a) {
            return char::from_u32(a);
        }
        self.attendu(b'\\')?;
        self.attendu(b'u')?;
        let b = self.hexa()?;
        if !(0xdc00..0xe000).contains(&b) {
            return None;
        }
        char::from_u32(0x10000 + ((a - 0xd800) << 10) + (b - 0xdc00))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn lit_ce_que_le_logiciel_ecrit() {
        let d = Json::lire(
            " {\"a\": [1, -2, 3.5, 1e2], \"b\": \"Zo\\u00e9 \\ud83d\\ude00\\n\", \"c\": null, \"d\": true}\n",
        )
        .unwrap();
        assert_eq!(
            d.cle("a").unwrap().liste().unwrap(),
            [Json::Entier(1), Json::Entier(-2), Json::Decimal(3.5), Json::Decimal(100.0)]
        );
        assert_eq!(d.cle("b").unwrap().texte(), Some("Zoé 😀\n"));
        assert_eq!((d.cle("c"), d.cle("d"), d.cle("e")), (Some(&Json::Nul), Some(&Json::Booleen(true)), None));
        assert_eq!(Json::lire("{}"), Some(Json::Objet(BTreeMap::new())));
    }

    #[test]
    fn abime_jamais_fatal() {
        let bon = "{\"choix\": \"manuelle\", \"courbe\": [[60, 30], [90, 100]], \"x\": \"\\u00e9\"}";
        for i in 0..bon.len() {
            assert_eq!(Json::lire(&bon[..i]), None, "coupé à {i}");
        }
        let trop = "[".repeat(100_000);
        for t in [
            "\0\0\0",
            "[1,]",
            "{\"a\"}",
            "007",
            "1.",
            "NaN",
            "-",
            "\"\\x\"",
            "\"\\ud800\"",
            "\"\\ud800\\u0041\"",
            "[1] 2",
            "99999999999999999999",
            "\"a\nb\"",
            "\"\\u00",
            &trop,
        ] {
            assert_eq!(Json::lire(t), None, "{}", &t[..t.len().min(20)]);
        }
    }
}
