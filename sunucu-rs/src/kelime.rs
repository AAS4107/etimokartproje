use serde_json::{json, Value};
use std::collections::HashMap;

pub const SEVIYELER: [&str; 3] = ["kolay", "orta", "zor"];

pub struct Kelimeler {
    pub zincir: [Vec<Vec<String>>; 3],
    pub bilgi: HashMap<String, Value>,
}

pub fn tr_kucuk(s: &str) -> String {
    s.replace('İ', "i").replace('I', "ı").to_lowercase().trim().to_string()
}

fn iskelet(s: &str) -> Vec<char> {
    s.to_lowercase()
        .chars()
        .filter(|c| !matches!(*c, '\u{300}'..='\u{36f}'))
        .map(|c| match c {
            'â' | 'ā' | 'á' | 'à' | 'ä' => 'a',
            'ç' | 'č' => 'c',
            'é' | 'è' | 'ê' | 'ē' => 'e',
            'ı' | 'î' | 'ī' | 'í' => 'i',
            'ö' | 'ô' | 'ō' | 'ó' => 'o',
            'ü' | 'û' | 'ū' | 'ú' => 'u',
            'ş' | 'š' => 's',
            'ğ' | 'ġ' => 'g',
            'ŋ' | 'ñ' => 'n',
            'q' => 'k',
            x => x,
        })
        .collect()
}

fn benzerlik(a: &str, b: &str) -> f64 {
    let (a, b) = (iskelet(a), iskelet(b));
    if a.is_empty() || b.is_empty() {
        return 0.0;
    }
    let mut onceki: Vec<usize> = (0..=b.len()).collect();
    for (i, x) in a.iter().enumerate() {
        let mut sira = vec![i + 1];
        for (j, y) in b.iter().enumerate() {
            sira.push((sira[j] + 1).min(onceki[j + 1] + 1).min(onceki[j] + usize::from(x != y)));
        }
        onceki = sira;
    }
    1.0 - onceki[b.len()] as f64 / a.len().max(b.len()) as f64
}

pub fn yukle(metin: &str) -> Kelimeler {
    let veri: Value = serde_json::from_str(metin).expect("kelime dosyasi bozuk");
    let mut hepsi = Vec::new();
    for k in veri["kelimeler"].as_array().into_iter().flatten() {
        let c: Vec<String> = k["c"].as_array().into_iter().flatten().filter_map(|x| x.as_str().map(String::from)).collect();
        if k["dogrulandi"] == json!(true) && c.len() >= 2 && c.first() != c.last() {
            let s = benzerlik(&c[0], k["w"].as_str().unwrap_or(""));
            hepsi.push((s, c, k));
        }
    }
    let mut skor: Vec<f64> = hepsi.iter().map(|x| x.0).collect();
    skor.sort_by(f64::total_cmp);
    let mut sonuc = Kelimeler { zincir: Default::default(), bilgi: HashMap::new() };
    if skor.is_empty() {
        return sonuc;
    }
    let (alt, ust) = (skor[skor.len() / 3], skor[skor.len() * 2 / 3]);
    for (s, c, k) in hepsi {
        let seviye = if s <= alt { 2 } else if s <= ust { 1 } else { 0 };
        sonuc.bilgi.insert(
            tr_kucuk(c.last().unwrap()),
            json!({"dil": k["d"], "koken": c[0], "anlam": k["m"]}),
        );
        sonuc.zincir[seviye].push(c);
    }
    sonuc
}
