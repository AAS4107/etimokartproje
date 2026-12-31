mod kelime;

use kelime::{tr_kucuk, Kelimeler, SEVIYELER};
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::io::Read;
use std::sync::{Arc, Mutex};
use std::time::{Instant, SystemTime, UNIX_EPOCH};
use tiny_http::{Header, Method, Request, Response, Server};

const CAN: [i64; 3] = [10, 5, 3];
const CEZA: [i64; 3] = [0, 5, 10];
const DOGRU: i64 = 100;
const IPUCU: i64 = 25;
const CEVAP: i64 = 50;
const GUNLUK_SINIR: i64 = 20000;
const UNVANLAR: [(i64, &str); 7] = [
    (0, "Çırak Dilbilimci"),
    (500, "Kelime Meraklısı"),
    (1500, "Köken Avcısı"),
    (3000, "Dil Bilgini"),
    (6000, "Etimolog"),
    (10000, "Kelime Ustası"),
    (20000, "Dil Efsanesi"),
];
const ENVANTER: &str = r#"{"avatar":["av_free"],"bg":["bg_free"],"frame":["fr_free"],"wstyle":["ws_free"],"fx":["fx_none"],"title":["un_free"],"badge":["rz_free"]}"#;
const SECILI: &str = r#"{"avatar":"av_free","bg":"bg_free","frame":"fr_free","wstyle":"ws_free","fx":"fx_none","title":"un_free","badge":"rz_free"}"#;

struct Hata(u16, &'static str, &'static str);
type Sonuc = Result<Value, Hata>;

impl From<rusqlite::Error> for Hata {
    fn from(e: rusqlite::Error) -> Self {
        eprintln!("veritabani: {e}");
        Hata(500, "Sunucu hatası.", "server_error")
    }
}

struct Durum {
    db: Mutex<Connection>,
    kelimeler: Kelimeler,
    sinir: Mutex<HashMap<String, Vec<Instant>>>,
}

struct Oyun {
    id: String,
    kullanici: i64,
    seviye: usize,
    canli: bool,
    can: i64,
    puan: i64,
    altin: i64,
    dogru: i64,
    yanlis: i64,
    havuz: Vec<usize>,
    sira: usize,
    ipucu: bool,
    verildi: f64,
    son: f64,
    durum: String,
    ozet: Option<String>,
}

fn simdi() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

fn rastgele<const N: usize>() -> [u8; N] {
    let mut b = [0u8; N];
    getrandom::getrandom(&mut b).expect("rastgele sayi uretilemedi");
    b
}

fn rastgele_sayi(ust: usize) -> usize {
    (u64::from_le_bytes(rastgele::<8>()) % ust as u64) as usize
}

fn sha(s: &str) -> String {
    hex::encode(Sha256::digest(s.as_bytes()))
}

fn scrypt_ozet(sifre: &str, tuz: &[u8]) -> Vec<u8> {
    let ayar = scrypt::Params::new(14, 8, 1, 32).expect("scrypt ayari");
    let mut cikti = vec![0u8; 32];
    scrypt::scrypt(sifre.as_bytes(), tuz, &ayar, &mut cikti).expect("scrypt");
    cikti
}

fn sifre_uyar(sifre: &str, kayit: &str) -> bool {
    let p: Vec<&str> = kayit.split('$').collect();
    if p.len() != 3 {
        return false;
    }
    match (hex::decode(p[1]), hex::decode(p[2])) {
        (Ok(tuz), Ok(ozet)) => {
            let yeni = scrypt_ozet(sifre, &tuz);
            yeni.len() == ozet.len() && yeni.iter().zip(&ozet).fold(0, |f, (a, b)| f | (a ^ b)) == 0
        }
        _ => false,
    }
}

fn unvan(puan: i64) -> (&'static str, Value) {
    let i = UNVANLAR.iter().rposition(|u| puan >= u.0).unwrap_or(0);
    let sonraki = UNVANLAR.get(i + 1).map(|u| json!({"need": u.0, "name": u.1})).unwrap_or(Value::Null);
    (UNVANLAR[i].1, sonraki)
}

fn metin<'a>(g: &'a Value, alan: &str, en_cok: usize) -> Result<&'a str, Hata> {
    match g[alan].as_str() {
        Some(s) if !s.is_empty() && s.chars().count() <= en_cok => Ok(s),
        _ => Err(Hata(400, "Geçersiz istek.", "bad_request")),
    }
}

fn kullanici(db: &Connection, id: i64) -> Result<Value, Hata> {
    let mut v = db.query_row(
        "SELECT username,total_score,best_score,gold,wins,losses,draws,owned,active FROM users WHERE id=?",
        [id],
        |r| {
            Ok(json!({
                "username": r.get::<_, String>(0)?, "total_score": r.get::<_, i64>(1)?, "best_score": r.get::<_, i64>(2)?,
                "gold": r.get::<_, i64>(3)?, "wins": r.get::<_, i64>(4)?, "losses": r.get::<_, i64>(5)?, "draws": r.get::<_, i64>(6)?,
                "owned": serde_json::from_str::<Value>(&r.get::<_, String>(7)?).unwrap_or(json!({})),
                "active": serde_json::from_str::<Value>(&r.get::<_, String>(8)?).unwrap_or(json!({})),
            }))
        },
    )?;
    let puan = v["total_score"].as_i64().unwrap_or(0);
    let (ad, sonraki) = unvan(puan);
    let sira: i64 = db.query_row("SELECT COUNT(*)+1 FROM users WHERE total_score>?", [puan], |r| r.get(0))?;
    let toplam: i64 = db.query_row("SELECT COUNT(*) FROM users", [], |r| r.get(0))?;
    v["title"] = json!(ad);
    v["next_title"] = sonraki;
    v["rank"] = json!(sira);
    v["total_players"] = json!(toplam);
    Ok(v)
}

fn oturum_ac(db: &Connection, id: i64) -> Result<String, Hata> {
    let anahtar = hex::encode(rastgele::<32>());
    let t = simdi();
    db.execute(
        "INSERT INTO sessions(token_hash,user_id,created,expires) VALUES(?,?,?,?)",
        params![sha(&anahtar), id, t, t + 365.0 * 86400.0],
    )?;
    db.execute(
        "DELETE FROM sessions WHERE user_id=?1 AND token_hash NOT IN (SELECT token_hash FROM sessions WHERE user_id=?1 ORDER BY created DESC LIMIT 10)",
        [id],
    )?;
    Ok(anahtar)
}

fn kayit(d: &Durum, g: &Value) -> Sonuc {
    let ad = g["username"].as_str().unwrap_or("").split_whitespace().collect::<Vec<_>>().join(" ");
    let uzunluk = ad.chars().count();
    let uygun = |c: char| c.is_ascii_alphanumeric() || "çğıöşüÇĞİÖŞÜ _-.@".contains(c);
    if !(2..=20).contains(&uzunluk) || !ad.chars().all(uygun) {
        return Err(Hata(400, "Kullanıcı adı 2 ile 20 karakter arasında olmalı; harf, rakam, boşluk ve _ - . @ kullanılabilir.", "bad_username"));
    }
    let sifre = g["password"].as_str().unwrap_or("");
    let farkli: std::collections::HashSet<char> = tr_kucuk(sifre).chars().collect();
    if !(6..=72).contains(&sifre.chars().count()) {
        return Err(Hata(400, "Şifre 6 ile 72 karakter arasında olmalı.", "bad_password"));
    }
    if farkli.len() <= 2 || tr_kucuk(sifre) == tr_kucuk(&ad) {
        return Err(Hata(400, "Bu şifre çok kolay tahmin edilir. Başka bir şifre seç.", "weak_password"));
    }
    let tuz = rastgele::<16>();
    let ozet = format!("scrypt${}${}", hex::encode(tuz), hex::encode(scrypt_ozet(sifre, &tuz)));
    let harfler = b"ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    let ham: String = rastgele::<16>().iter().map(|b| harfler[*b as usize % 32] as char).collect();
    let kurtarma = [&ham[0..4], &ham[4..8], &ham[8..12], &ham[12..16]].join("-");
    let db = d.db.lock().unwrap();
    let t = simdi();
    let eklenen = db.execute(
        "INSERT OR IGNORE INTO users(username,username_lc,pw_hash,created,last_seen,owned,active,recovery_hash) VALUES(?,?,?,?,?,?,?,?)",
        params![ad, tr_kucuk(&ad), ozet, t, t, ENVANTER, SECILI, sha(&format!("etimokart-kurtarma:{ham}"))],
    )?;
    if eklenen == 0 {
        return Err(Hata(409, "Bu kullanıcı adı zaten alınmış.", "name_taken"));
    }
    let id = db.last_insert_rowid();
    Ok(json!({"token": oturum_ac(&db, id)?, "user": kullanici(&db, id)?, "recovery_code": kurtarma}))
}

fn giris(d: &Durum, g: &Value, ip: &str) -> Sonuc {
    let ad = tr_kucuk(&g["username"].as_str().unwrap_or("").split_whitespace().collect::<Vec<_>>().join(" "));
    let sifre = metin(g, "password", 200)?;
    if !izin(d, &format!("giris {ip} {ad}"), 5, 300) {
        return Err(Hata(429, "Çok fazla deneme. Biraz sonra tekrar dene.", "locked"));
    }
    let satir: Option<(i64, String, i64)> = d
        .db
        .lock()
        .unwrap()
        .query_row("SELECT id,pw_hash,banned FROM users WHERE username_lc=?", [&ad], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .optional()?;
    let yanlis = Hata(401, "Kullanıcı adı veya şifre hatalı.", "bad_credentials");
    let Some((id, ozet, engelli)) = satir else { return Err(yanlis) };
    if !sifre_uyar(sifre, &ozet) {
        return Err(yanlis);
    }
    if engelli != 0 {
        return Err(Hata(403, "Hesabın yönetici tarafından engellendi.", "banned"));
    }
    d.sinir.lock().unwrap().remove(&format!("giris {ip} {ad}"));
    let db = d.db.lock().unwrap();
    Ok(json!({"token": oturum_ac(&db, id)?, "user": kullanici(&db, id)?}))
}

fn izin(d: &Durum, anahtar: &str, adet: usize, saniye: u64) -> bool {
    let mut s = d.sinir.lock().unwrap();
    if s.len() > 20000 {
        s.retain(|_, v| v.last().is_some_and(|t| t.elapsed().as_secs() < 3600));
    }
    let liste = s.entry(anahtar.to_string()).or_default();
    liste.retain(|t| t.elapsed().as_secs() < saniye);
    if liste.len() >= adet {
        return false;
    }
    liste.push(Instant::now());
    true
}

fn oyun_oku(db: &Connection, id: &str, kim: i64) -> Result<Oyun, Hata> {
    db.query_row(
        "SELECT id,user_id,level,lives_enabled,lives,score,gold,correct,wrong,pool,cur,hint_used,issued,last_action,status,summary FROM games WHERE id=? AND user_id=?",
        params![id, kim],
        |r| {
            let seviye: String = r.get(2)?;
            Ok(Oyun {
                id: r.get(0)?,
                kullanici: r.get(1)?,
                seviye: SEVIYELER.iter().position(|s| *s == seviye).unwrap_or(0),
                canli: r.get::<_, i64>(3)? != 0,
                can: r.get(4)?,
                puan: r.get(5)?,
                altin: r.get(6)?,
                dogru: r.get(7)?,
                yanlis: r.get(8)?,
                havuz: serde_json::from_str(&r.get::<_, String>(9)?).unwrap_or_default(),
                sira: r.get::<_, i64>(10)? as usize,
                ipucu: r.get::<_, i64>(11)? != 0,
                verildi: r.get(12)?,
                son: r.get(13)?,
                durum: r.get(14)?,
                ozet: r.get(15)?,
            })
        },
    )
    .optional()?
    .ok_or(Hata(404, "Oyun bulunamadı.", "no_game"))
}

fn adimlar<'a>(d: &'a Durum, o: &Oyun) -> Result<&'a Vec<String>, Hata> {
    d.kelimeler.zincir[o.seviye].get(o.sira).ok_or(Hata(409, "Bu oyun bitti.", "game_over"))
}

fn soru(d: &Durum, o: &Oyun) -> Result<Value, Hata> {
    let a = adimlar(d, o)?;
    let gorunen = if o.ipucu { &a[..a.len() - 1] } else { &a[..1] };
    Ok(json!({"id": o.sira + 1, "shown": gorunen, "can_hint": !o.ipucu && a.len() > 2, "remaining": o.havuz.len() + 1}))
}

fn bilgi(d: &Durum, kelime: &str) -> Value {
    d.kelimeler.bilgi.get(&tr_kucuk(kelime)).cloned().unwrap_or(Value::Null)
}

fn yaz(db: &Connection, o: &Oyun) -> Result<(), Hata> {
    db.execute(
        "UPDATE games SET lives=?,score=?,gold=?,correct=?,wrong=?,pool=?,cur=?,hint_used=?,issued=?,last_action=? WHERE id=?",
        params![o.can, o.puan, o.altin, o.dogru, o.yanlis, json!(o.havuz).to_string(), o.sira as i64, o.ipucu as i64, o.verildi, o.son, o.id],
    )?;
    Ok(())
}

fn bitir(db: &Connection, o: &Oyun, neden: &str, cevap: Option<&str>) -> Sonuc {
    let (toplam, en_iyi): (i64, i64) =
        db.query_row("SELECT total_score,best_score FROM users WHERE id=?", [o.kullanici], |r| Ok((r.get(0)?, r.get(1)?)))?;
    let t = simdi();
    let bugun: i64 = db.query_row(
        "SELECT COALESCE(SUM(gain),0) FROM games WHERE user_id=? AND status='finished' AND finished_at>?",
        params![o.kullanici, t - 86400.0],
        |r| r.get(0),
    )?;
    let kazanc = o.puan.max(0).min((GUNLUK_SINIR - bugun).max(0));
    let sinirda = kazanc < o.puan.max(0);
    let yeni_toplam = toplam + kazanc;
    let rekor = o.puan > en_iyi;
    let yeni_en_iyi = if rekor { o.puan } else { en_iyi };
    db.execute("UPDATE users SET total_score=?, best_score=? WHERE id=?", params![yeni_toplam, yeni_en_iyi, o.kullanici])?;
    let terfi = (unvan(toplam).0 != unvan(yeni_toplam).0).then(|| unvan(yeni_toplam).0);
    let mut ozet = json!({"score": o.puan, "gold": o.altin, "correct": o.dogru, "wrong": o.yanlis, "best": yeni_en_iyi,
        "total": yeni_toplam, "record": rekor && o.puan > 0, "rank_up": terfi, "reason": neden, "gain": kazanc, "capped": sinirda, "jeton": 0});
    if let Some(c) = cevap {
        ozet["answer"] = json!(c);
    }
    db.execute(
        "UPDATE games SET status='finished', summary=?, gain=?, finished_at=? WHERE id=?",
        params![ozet.to_string(), kazanc, t, o.id],
    )?;
    Ok(ozet)
}

fn baslat(d: &Durum, g: &Value, kim: i64) -> Sonuc {
    let seviye = SEVIYELER.iter().position(|s| Some(*s) == g["level"].as_str()).ok_or(Hata(400, "Geçersiz seviye.", "bad_level"))?;
    let canli = g["lives"].as_bool().unwrap_or(true);
    let db = d.db.lock().unwrap();
    let acik: Vec<String> = db
        .prepare("SELECT id FROM games WHERE user_id=? AND status='active'")?
        .query_map([kim], |r| r.get(0))?
        .collect::<Result<_, _>>()?;
    for id in acik {
        let o = oyun_oku(&db, &id, kim)?;
        bitir(&db, &o, "Yeni oyun başlatıldı.", None)?;
    }
    let mut havuz: Vec<usize> = (0..d.kelimeler.zincir[seviye].len()).collect();
    if havuz.is_empty() {
        return Err(Hata(503, "Kelime listesi boş.", "no_words"));
    }
    for i in (1..havuz.len()).rev() {
        havuz.swap(i, rastgele_sayi(i + 1));
    }
    let sira = havuz.remove(0);
    let id = hex::encode(rastgele::<12>());
    let t = simdi();
    db.execute(
        "INSERT INTO games(id,user_id,level,lives_enabled,lives,pool,cur,issued,last_action) VALUES(?,?,?,?,?,?,?,?,?)",
        params![id, kim, SEVIYELER[seviye], canli as i64, CAN[seviye], json!(havuz).to_string(), sira as i64, t, t],
    )?;
    let o = oyun_oku(&db, &id, kim)?;
    Ok(json!({"game_id": id, "level": SEVIYELER[seviye], "lives_enabled": canli, "lives": o.can, "score": 0, "gold": 0, "word": soru(d, &o)?}))
}

fn siradaki(o: &mut Oyun, t: f64) -> bool {
    if o.havuz.is_empty() {
        return false;
    }
    o.sira = o.havuz.remove(0);
    o.ipucu = false;
    o.verildi = t;
    true
}

fn hamle(d: &Durum, yol: &str, g: &Value, kim: i64) -> Sonuc {
    let id = metin(g, "game_id", 40)?;
    let db = d.db.lock().unwrap();
    let mut o = oyun_oku(&db, id, kim)?;
    if yol == "finish" {
        if o.durum == "finished" {
            let ozet: Value = serde_json::from_str(o.ozet.as_deref().unwrap_or("{}")).unwrap_or(json!({}));
            return Ok(json!({"summary": ozet}));
        }
        return Ok(json!({"summary": bitir(&db, &o, "Oyun sonlandırıldı.", None)?}));
    }
    if o.durum != "active" {
        return Err(Hata(409, "Bu oyun bitti.", "game_over"));
    }
    let t = simdi();
    if t - o.verildi < 1.2 || t - o.son < 0.4 {
        return Err(Hata(429, "Çok hızlı! Biraz bekle.", "too_fast"));
    }
    let a = adimlar(d, &o)?;
    let hedef = a.last().cloned().unwrap_or_default();
    o.son = t;
    if yol == "hint" {
        if o.ipucu || a.len() <= 2 {
            return Err(Hata(409, "Bu kelime için ipucu kullanılamaz.", "no_hint"));
        }
        o.ipucu = true;
        o.puan -= IPUCU;
        yaz(&db, &o)?;
        return Ok(json!({"score": o.puan, "word": soru(d, &o)?}));
    }
    let neden = format!("Canların bitti! Doğru cevap: {hedef}");
    if yol == "reveal" {
        o.puan -= CEVAP;
        o.can -= i64::from(o.canli);
        db.execute("UPDATE games SET streak=0 WHERE id=?", [&o.id])?;
        yaz(&db, &o)?;
        if o.canli && o.can <= 0 {
            let ozet = bitir(&db, &o, &neden, Some(&hedef))?;
            return Ok(json!({"result": "gameover", "answer": hedef, "score": o.puan, "lives": 0, "finished": true, "summary": ozet, "info": bilgi(d, &hedef)}));
        }
        if !siradaki(&mut o, t) {
            let ozet = bitir(&db, &o, "Tebrikler! Bu seviyedeki tüm kelimeleri tamamladın!", None)?;
            return Ok(json!({"result": "revealed", "answer": hedef, "score": o.puan, "lives": o.can, "finished": true, "summary": ozet, "word": null, "info": bilgi(d, &hedef)}));
        }
        yaz(&db, &o)?;
        return Ok(json!({"result": "revealed", "answer": hedef, "score": o.puan, "lives": o.can, "finished": false, "word": soru(d, &o)?, "info": bilgi(d, &hedef)}));
    }
    let tahmin = g["guess"].as_str().filter(|s| s.chars().count() <= 60).ok_or(Hata(400, "Geçersiz istek.", "bad_request"))?;
    let tahmin = tr_kucuk(tahmin);
    if tahmin.is_empty() {
        return Ok(json!({"result": "empty"}));
    }
    if tahmin == tr_kucuk(&hedef) {
        o.dogru += 1;
        let altin = match o.seviye {
            0 if o.dogru % 2 == 0 => 10,
            0 => 0,
            1 => 10,
            _ => 20,
        };
        o.puan += DOGRU;
        o.altin += altin;
        db.execute("UPDATE games SET streak=streak+1, best_streak=MAX(best_streak, streak+1) WHERE id=?", [&o.id])?;
        db.execute("UPDATE users SET gold=gold+? WHERE id=?", params![altin, kim])?;
        let devam = siradaki(&mut o, t);
        yaz(&db, &o)?;
        let mut yanit = json!({"result": "correct", "gold": altin, "score": o.puan, "lives": o.can, "finished": !devam, "word": null, "info": bilgi(d, &hedef)});
        if devam {
            yanit["word"] = soru(d, &o)?;
        } else {
            yanit["summary"] = bitir(&db, &o, "Tebrikler! Bu seviyedeki tüm kelimeleri tamamladın!", None)?;
        }
        return Ok(yanit);
    }
    let ceza = CEZA[o.seviye];
    o.puan -= ceza;
    o.yanlis += 1;
    o.can -= i64::from(o.canli);
    db.execute("UPDATE games SET streak=0 WHERE id=?", [&o.id])?;
    yaz(&db, &o)?;
    if o.canli && o.can <= 0 {
        let ozet = bitir(&db, &o, &neden, Some(&hedef))?;
        return Ok(json!({"result": "gameover", "penalty": ceza, "score": o.puan, "lives": 0, "answer": hedef, "finished": true, "summary": ozet, "info": bilgi(d, &hedef)}));
    }
    Ok(json!({"result": "wrong", "penalty": ceza, "score": o.puan, "lives": o.can, "finished": false}))
}

fn siralama(d: &Durum) -> Sonuc {
    let db = d.db.lock().unwrap();
    let satirlar: Vec<Value> = db
        .prepare("SELECT username,total_score,best_score,wins FROM users ORDER BY total_score DESC, username_lc LIMIT 100")?
        .query_map([], |r| {
            Ok(json!({"username": r.get::<_, String>(0)?, "total_score": r.get::<_, i64>(1)?, "best_score": r.get::<_, i64>(2)?, "wins": r.get::<_, i64>(3)?, "look": {}}))
        })?
        .collect::<Result<_, _>>()?;
    Ok(json!(satirlar))
}

fn oturum(d: &Durum, anahtar: &str) -> Result<i64, Hata> {
    d.db.lock()
        .unwrap()
        .query_row(
            "SELECT u.id FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>? AND u.banned=0",
            params![sha(anahtar), simdi()],
            |r| r.get(0),
        )
        .optional()?
        .ok_or(Hata(401, "Giriş yapman gerekiyor.", "unauthorized"))
}

fn yonlendir(d: &Durum, post: bool, yol: &str, g: &Value, anahtar: &str, ip: &str) -> Sonuc {
    if !izin(d, ip, 1500, 60) {
        return Err(Hata(429, "Çok fazla istek. Biraz yavaşla.", "rate_limited"));
    }
    match (post, yol) {
        (false, "/api/health") => Ok(json!({"ok": true, "version": "rust-onizleme"})),
        (false, "/api/leaderboard") => siralama(d),
        (true, "/api/register") if izin(d, &format!("kayit {ip}"), 40, 3600) => kayit(d, g),
        (true, "/api/register") => Err(Hata(429, "Çok fazla istek. Biraz sonra tekrar dene.", "rate_limited")),
        (true, "/api/login") => giris(d, g, ip),
        (false, "/api/me") => {
            let id = oturum(d, anahtar)?;
            Ok(json!({"user": kullanici(&d.db.lock().unwrap(), id)?}))
        }
        (true, "/api/logout") => {
            oturum(d, anahtar)?;
            d.db.lock().unwrap().execute("DELETE FROM sessions WHERE token_hash=?", [sha(anahtar)])?;
            Ok(json!({"ok": true}))
        }
        (true, "/api/game/start") => baslat(d, g, oturum(d, anahtar)?),
        (true, "/api/game/guess" | "/api/game/hint" | "/api/game/reveal" | "/api/game/finish") => {
            hamle(d, &yol["/api/game/".len()..], g, oturum(d, anahtar)?)
        }
        _ => Err(Hata(404, "Bulunamadı.", "not_found")),
    }
}

fn baslik(istek: &Request, ad: &'static str) -> String {
    istek.headers().iter().find(|h| h.field.equiv(ad)).map(|h| h.value.to_string()).unwrap_or_default()
}

fn isle(d: &Durum, mut istek: Request) {
    let adres = istek.remote_addr().map(|a| a.ip().to_string()).unwrap_or_default();
    let iletilen = baslik(&istek, "X-Forwarded-For");
    let ip = match iletilen.rsplit(',').next().map(str::trim) {
        Some(x) if !x.is_empty() && (adres == "127.0.0.1" || adres == "::1") => x.to_string(),
        _ => adres,
    };
    let yol = istek.url().split('?').next().unwrap_or("").to_string();
    let anahtar = baslik(&istek, "Authorization").strip_prefix("Bearer ").unwrap_or("").trim().to_string();
    let post = *istek.method() == Method::Post;
    let mut ham = Vec::new();
    let okundu = istek.as_reader().take(65537).read_to_end(&mut ham).is_ok();
    let sonuc = if !okundu || ham.len() > 65536 {
        Err(Hata(413, "İstek çok büyük.", "too_large"))
    } else if post && !ham.is_empty() {
        match serde_json::from_slice::<Value>(&ham) {
            Ok(g) if g.is_object() => yonlendir(d, post, &yol, &g, &anahtar, &ip),
            _ => Err(Hata(400, "Geçersiz JSON.", "bad_json")),
        }
    } else {
        yonlendir(d, post, &yol, &json!({}), &anahtar, &ip)
    };
    let (kod, govde) = match sonuc {
        Ok(v) => (200, v),
        Err(Hata(k, mesaj, ad)) => (k, json!({"error": mesaj, "code": ad})),
    };
    let mut yanit = Response::from_string(govde.to_string()).with_status_code(kod);
    for (ad, deger) in [("Content-Type", "application/json; charset=utf-8"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")] {
        yanit.add_header(Header::from_bytes(ad, deger).expect("baslik"));
    }
    let _ = istek.respond(yanit);
}

fn main() {
    let ortam = |ad: &str, yoksa: &str| std::env::var(ad).unwrap_or_else(|_| yoksa.to_string());
    let db = Connection::open(ortam("ETIMOKART_DB", "etimokart.db")).expect("veritabani acilamadi");
    db.execute_batch("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;").expect("veritabani ayari");
    db.execute_batch(include_str!("../sema.sql")).expect("sema kurulamadi");
    for (tablo, sutun) in [
        ("games", "gain INTEGER NOT NULL DEFAULT 0"),
        ("games", "finished_at REAL NOT NULL DEFAULT 0"),
        ("games", "streak INTEGER NOT NULL DEFAULT 0"),
        ("games", "best_streak INTEGER NOT NULL DEFAULT 0"),
        ("pass_state", "claimed_plus TEXT NOT NULL DEFAULT '[]'"),
        ("users", "banned INTEGER NOT NULL DEFAULT 0"),
        ("users", "recovery_hash TEXT NOT NULL DEFAULT ''"),
    ] {
        let _ = db.execute(&format!("ALTER TABLE {tablo} ADD COLUMN {sutun}"), []);
    }
    let durum = Arc::new(Durum {
        db: Mutex::new(db),
        kelimeler: kelime::yukle(include_str!("../../server/kelime_sonuc.json")),
        sinir: Mutex::new(HashMap::new()),
    });
    let adres = format!("{}:{}", ortam("ETIMOKART_HOST", "127.0.0.1"), ortam("ETIMOKART_PORT", "8081"));
    let sunucu = Arc::new(Server::http(&adres).expect("port acilamadi"));
    println!("Etimokart (Rust önizleme) {adres}");
    let isciler: Vec<_> = (0..8)
        .map(|_| {
            let (s, d) = (sunucu.clone(), durum.clone());
            std::thread::spawn(move || {
                for istek in s.incoming_requests() {
                    let sonuc = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| isle(&d, istek)));
                    if sonuc.is_err() {
                        eprintln!("istek islenirken hata");
                    }
                }
            })
        })
        .collect();
    for i in isciler {
        let _ = i.join();
    }
}
