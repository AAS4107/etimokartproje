#!/usr/bin/env python3
"""Etimokart sunucusu (Raspberry Pi 4B için).

Yalnızca Python standart kütüphanesini kullanır (pip kurulumu gerekmez).
Oyunu SUNUCU yönetir: kelimeyi sunucu verir, cevabı ve puanı sunucu hesaplar.
İstemci sunucuya "şu kadar puan ekle" diyemez; bu yüzden puan hilesi kapalıdır.

Ortam değişkenleri (hepsi isteğe bağlı):
  ETIMOKART_DB               veritabanı dosyası            (varsayılan: ./etimokart.db)
  ETIMOKART_HOST             dinlenecek adres              (varsayılan: 127.0.0.1)
  ETIMOKART_PORT             port                          (varsayılan: 8080)
  ETIMOKART_TRUST_PROXY      1 ise Cloudflare/Nginx arkasındaki gerçek IP başlığına güvenilir
  ETIMOKART_ALLOWED_ORIGINS  CORS izinli adresler, virgülle (ör. https://etimokart.com.tr)
"""
import collections
import datetime
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data  # noqa: E402
import etimozeka  # noqa: E402
import gecis  # noqa: E402
import kelimeler  # noqa: E402

VERSION = "6.0"


DB_PATH = os.environ.get("ETIMOKART_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "etimokart.db"))
HOST = os.environ.get("ETIMOKART_HOST", "127.0.0.1")
PORT = int(os.environ.get("ETIMOKART_PORT", "8080"))
TRUST_PROXY = os.environ.get("ETIMOKART_TRUST_PROXY", "0") == "1"
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ETIMOKART_ALLOWED_ORIGINS", "").split(",") if o.strip()]

ADMINS = {a.strip().lower() for a in os.environ.get("ETIMOKART_ADMINS", "").split(",") if a.strip()}

ADMIN_PASSWORD = os.environ.get("ETIMOKART_ADMIN_PASSWORD", "Etimokart-Admin-2026")
ADMIN_TOKEN_HOURS = 12

DOWNLOAD_DIR = os.environ.get("ETIMOKART_DOWNLOAD_DIR", os.path.join(os.path.dirname(os.path.abspath(
    os.environ.get("ETIMOKART_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "etimokart.db")))), "indir"))
ADMIN_ONLY_EXT = (".aab",)
MAX_UPLOAD_BYTES = int(os.environ.get("ETIMOKART_MAX_UPLOAD_MB", "600")) * 1024 * 1024

SURUM = os.environ.get("ETIMOKART_SURUM", "6.0")
DOSYA_YUVALARI = [
    ("android-apk",      f"Etimokart-{SURUM}-Android.apk",                  "Android (APK)", "", 0),
    ("android-aab",      f"Etimokart-{SURUM}-Android.aab",                  "Android (AAB · Play Store paketi)", "", 1),
    ("windows-kurulum",  f"Etimokart-Kurulum-{SURUM}.exe",                  "Windows · Kurulum (Setup)", "", 10),
    ("windows-10-11",    f"Etimokart-{SURUM}-Windows-10-11-Tasinabilir.exe", "Windows 10 / 11 · Taşınabilir", "", 11),
    ("windows-7-8",      f"Etimokart-{SURUM}-Windows-7-8.exe",              "Windows 7 / 8", "", 12),
    ("macos-apple",      f"Etimokart-{SURUM}-macOS-AppleSilicon.dmg",       "macOS · Apple Silicon (M1/M2/M3/M4)", "", 20),
    ("macos-intel",      f"Etimokart-{SURUM}-macOS-Intel.dmg",              "macOS · Intel", "", 21),
    ("debian-amd64",     f"Etimokart-{SURUM}-Debian-Ubuntu-amd64.deb",      "Debian / Ubuntu · amd64 (.deb)", "", 30),
    ("debian-arm64",     f"Etimokart-{SURUM}-Debian-Ubuntu-arm64.deb",      "Debian / Ubuntu · arm64 (.deb)", "", 31),
    ("pardus-amd64",     f"Etimokart-{SURUM}-Pardus-amd64.deb",             "Pardus · amd64 (.deb)", "", 32),
    ("fedora-x86_64",    f"Etimokart-{SURUM}-Fedora-x86_64.rpm",            "Fedora · x86_64 (.rpm)", "", 33),
    ("fedora-aarch64",   f"Etimokart-{SURUM}-Fedora-aarch64.rpm",           "Fedora · aarch64 (.rpm)", "", 34),
    ("chromebook-amd64", f"Etimokart-{SURUM}-Chromebook-amd64.deb",         "Chromebook · amd64 (.deb)", "", 40),
    ("chromebook-arm64", f"Etimokart-{SURUM}-Chromebook-ARM64.deb",         "Chromebook · ARM64 (.deb)", "", 41),
    ("raspberry-arm64",  f"Etimokart-{SURUM}-RaspberryPi-arm64.deb",        "Raspberry Pi · 64 bit (arm64, .deb)", "", 50),
    ("raspberry-armhf",  f"Etimokart-{SURUM}-RaspberryPi-armhf.deb",        "Raspberry Pi · 32 bit (armhf, .deb)", "", 51),
]
SLOT_BY_NAME = {y[1]: y for y in DOSYA_YUVALARI}
UPLOAD_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,118}\.[A-Za-z0-9]{1,10}$")
DOWNLOADS_PER_HOUR = 60

MAX_BODY = 4096
TOKEN_DAYS = 365
NAME_MIN, NAME_MAX = 2, 20
PASS_MIN, PASS_MAX = 6, 72
LEVELS = ("kolay", "orta", "zor")

MIN_FIRST_GUESS = 1.2
MIN_GUESS_GAP = 0.4
GAME_IDLE_SECONDS = 2 * 3600
DAILY_SCORE_CAP = int(os.environ.get("ETIMOKART_DAILY_SCORE_CAP", "20000"))
MAX_SESSIONS_PER_USER = 10

# Kapışma
DUEL_ROUNDS = 10
ROUND_SECONDS = 20.0
BETWEEN_SECONDS = 3.0
COUNTDOWN_SECONDS = 3.0
WRONG_LOCK_SECONDS = 1.5
FORFEIT_SECONDS = 45.0
INVITE_TTL = 300.0
DUEL_GOLD = {"win": 30, "lose": 5, "draw": 10}
DUEL_REWARD_PER_DAY = 10
MIN_ROUNDS_FOR_REWARD = 3
MAX_FRIENDS, MAX_PENDING = 100, 30


ERROR_LOG = os.environ.get("ETIMOKART_ERROR_LOG", os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "hata.log"))


EVENT_LOG = os.environ.get("ETIMOKART_EVENT_LOG", os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "olay.log"))
RING = collections.deque(maxlen=3000)
RING_ACCESS = collections.deque(maxlen=1500)
RING_LOCK = threading.Lock()


def olay(kind, msg):
    """Sunucu olayı kaydı. kind: olay (kayıt/giriş/indirme), yonetici (yönetici işlemleri), erisim (HTTP istekleri), hata."""
    t = time.time()
    line = "%s [%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)), kind, msg)
    with RING_LOCK:
        if kind == "erisim":
            RING_ACCESS.append((t, kind, str(msg)))
            return
        RING.append((t, kind, str(msg)))
        try:
            if os.path.exists(EVENT_LOG) and os.path.getsize(EVENT_LOG) > 2 * 1024 * 1024:
                os.replace(EVENT_LOG, EVENT_LOG + ".eski")
            with open(EVENT_LOG, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def log_error(where, exc=None):
    """Beklenmeyen hatayı tam ayrıntısıyla (satır numaralarıyla) hem günlüğe (journalctl) hem hata.log dosyasına yazar."""
    text = "[%s] %s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), where, traceback.format_exc() if exc is not None else "")
    sys.stderr.write(text)
    with RING_LOCK:
        RING.append((time.time(), "hata", where + ((" - " + repr(exc)) if exc is not None else "")))
    try:
        if os.path.exists(ERROR_LOG) and os.path.getsize(ERROR_LOG) > 1024 * 1024:
            os.replace(ERROR_LOG, ERROR_LOG + ".eski")
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass

LOCK = threading.RLock()
_db = None


def tr_lower(text):
    if not text:
        return ""
    return text.replace("İ", "i").replace("I", "ı").lower().strip()


def now():
    return time.time()


class ApiError(Exception):
    def __init__(self, status, msg, code="error"):
        super().__init__(msg)
        self.status, self.msg, self.code = status, msg, code


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_KDF_SLOTS = threading.BoundedSemaphore(3)


def _scrypt(pw, salt):
    with _KDF_SLOTS:
        return hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def hash_pw(pw):
    salt = os.urandom(16)
    return f"scrypt${salt.hex()}${_scrypt(pw, salt).hex()}"


_DUMMY_HASH = hash_pw("dummy-password-for-timing")


def check_pw(pw, stored):
    try:
        _, salt, digest = stored.split("$")
        h = _scrypt(pw, bytes.fromhex(salt))
        return hmac.compare_digest(h.hex(), digest)
    except (ValueError, TypeError, AttributeError):
        return False


class Limiter:
    """Bellekte basit hız sınırlayıcı: son `window` saniyede en fazla `limit` istek."""

    def __init__(self):
        self.hits, self.lock = {}, threading.Lock()

    def allow(self, key, limit, window):
        t = now()
        with self.lock:
            lst = [x for x in self.hits.get(key, ()) if t - x < window]
            ok = len(lst) < limit
            if ok:
                lst.append(t)
            self.hits[key] = lst
            if len(self.hits) > 20000:
                self.hits = {k: v for k, v in self.hits.items() if v and t - v[-1] < 3600}
            return ok

    def clear(self):
        with self.lock:
            self.hits.clear()


LIMITER = Limiter()
FAILS = {}
FAILS_LOCK = threading.Lock()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL,
  username_lc TEXT NOT NULL UNIQUE,
  pw_hash TEXT NOT NULL,
  created REAL NOT NULL,
  last_seen REAL NOT NULL DEFAULT 0,
  total_score INTEGER NOT NULL DEFAULT 0,
  best_score INTEGER NOT NULL DEFAULT 0,
  gold INTEGER NOT NULL DEFAULT 50,
  wins INTEGER NOT NULL DEFAULT 0,
  losses INTEGER NOT NULL DEFAULT 0,
  draws INTEGER NOT NULL DEFAULT 0,
  owned TEXT NOT NULL,
  active TEXT NOT NULL,
  banned INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS users_score_idx ON users(total_score DESC);
CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created REAL NOT NULL,
  expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_progress(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  stat TEXT NOT NULL,
  value INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(user_id, day, stat)
);
CREATE TABLE IF NOT EXISTS daily_claims(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  key TEXT NOT NULL,
  PRIMARY KEY(user_id, day, key)
);
CREATE TABLE IF NOT EXISTS security_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  t REAL NOT NULL,
  event TEXT NOT NULL,
  ip TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS security_log_user ON security_log(user_id, t);
CREATE TABLE IF NOT EXISTS games(
  id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  level TEXT NOT NULL,
  lives_enabled INTEGER NOT NULL,
  lives INTEGER NOT NULL,
  score INTEGER NOT NULL DEFAULT 0,
  gold INTEGER NOT NULL DEFAULT 0,
  correct INTEGER NOT NULL DEFAULT 0,
  wrong INTEGER NOT NULL DEFAULT 0,
  pool TEXT NOT NULL,
  cur INTEGER NOT NULL,
  hint_used INTEGER NOT NULL DEFAULT 0,
  issued REAL NOT NULL,
  last_action REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  summary TEXT,
  gain INTEGER NOT NULL DEFAULT 0,
  finished_at REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS games_user_idx ON games(user_id, status);
CREATE TABLE IF NOT EXISTS friendships(
  a INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  b INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  requester INTEGER NOT NULL,
  status TEXT NOT NULL,
  created REAL NOT NULL,
  PRIMARY KEY(a, b),
  CHECK(a < b)
);
CREATE TABLE IF NOT EXISTS duels(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  a_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  b_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  level TEXT NOT NULL,
  status TEXT NOT NULL,
  created REAL NOT NULL,
  words TEXT NOT NULL,
  round INTEGER NOT NULL DEFAULT 0,
  round_started REAL NOT NULL DEFAULT 0,
  round_ended REAL,
  score_a INTEGER NOT NULL DEFAULT 0,
  score_b INTEGER NOT NULL DEFAULT 0,
  seen_a REAL NOT NULL DEFAULT 0,
  seen_b REAL NOT NULL DEFAULT 0,
  lock_a REAL NOT NULL DEFAULT 0,
  lock_b REAL NOT NULL DEFAULT 0,
  log TEXT NOT NULL DEFAULT '[]',
  winner INTEGER,
  finished REAL,
  reward_a INTEGER NOT NULL DEFAULT 0,
  reward_b INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS user_stats(
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  correct_total INTEGER NOT NULL DEFAULT 0, wrong_total INTEGER NOT NULL DEFAULT 0, games_total INTEGER NOT NULL DEFAULT 0,
  correct_kolay INTEGER NOT NULL DEFAULT 0, correct_orta INTEGER NOT NULL DEFAULT 0, correct_zor INTEGER NOT NULL DEFAULT 0,
  perfect_games INTEGER NOT NULL DEFAULT 0, best_correct_streak INTEGER NOT NULL DEFAULT 0,
  win_streak INTEGER NOT NULL DEFAULT 0, best_win_streak INTEGER NOT NULL DEFAULT 0,
  login_streak INTEGER NOT NULL DEFAULT 0, best_login_streak INTEGER NOT NULL DEFAULT 0, last_claim_day TEXT NOT NULL DEFAULT '',
  purchases INTEGER NOT NULL DEFAULT 0, best_pass_tier INTEGER NOT NULL DEFAULT 0, month_wins INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pass_state(
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  season TEXT NOT NULL, jeton INTEGER NOT NULL DEFAULT 0, premium INTEGER NOT NULL DEFAULT 0,
  claimed_free TEXT NOT NULL DEFAULT '[]', claimed_premium TEXT NOT NULL DEFAULT '[]',
  day TEXT NOT NULL DEFAULT '', day_jeton INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS achievements(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  key TEXT NOT NULL, claimed REAL NOT NULL,
  PRIMARY KEY(user_id, key)
);
CREATE TABLE IF NOT EXISTS season_scores(
  season TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  score INTEGER NOT NULL DEFAULT 0, updated REAL NOT NULL DEFAULT 0,
  PRIMARY KEY(season, user_id)
);
CREATE TABLE IF NOT EXISTS season_winners(
  season TEXT PRIMARY KEY, user_id INTEGER, username TEXT NOT NULL DEFAULT '', score INTEGER NOT NULL DEFAULT 0,
  gold INTEGER NOT NULL DEFAULT 0, paid REAL NOT NULL DEFAULT 0
);
"""


def db():
    global _db
    if _db is None:
        _db = sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)
        _db.row_factory = sqlite3.Row
        _db.execute("PRAGMA journal_mode=WAL")
        _db.execute("PRAGMA foreign_keys=ON")
        _db.execute("PRAGMA synchronous=NORMAL")
        _db.executescript(SCHEMA)
        cols = {r[1] for r in _db.execute("PRAGMA table_info(games)").fetchall()}
        if "gain" not in cols:
            _db.execute("ALTER TABLE games ADD COLUMN gain INTEGER NOT NULL DEFAULT 0")
        if "finished_at" not in cols:
            _db.execute("ALTER TABLE games ADD COLUMN finished_at REAL NOT NULL DEFAULT 0")
        if "streak" not in cols:
            _db.execute("ALTER TABLE games ADD COLUMN streak INTEGER NOT NULL DEFAULT 0")
        if "best_streak" not in cols:
            _db.execute("ALTER TABLE games ADD COLUMN best_streak INTEGER NOT NULL DEFAULT 0")
        ucols = {r[1] for r in _db.execute("PRAGMA table_info(users)").fetchall()}
        if "banned" not in ucols:
            _db.execute("ALTER TABLE users ADD COLUMN banned INTEGER NOT NULL DEFAULT 0")
        if "recovery_hash" not in ucols:
            _db.execute("ALTER TABLE users ADD COLUMN recovery_hash TEXT NOT NULL DEFAULT ''")
    return _db


def reset_db_connection():
    """Testler için: bağlantıyı kapatır (yeni DB_PATH ile yeniden açılır)."""
    global _db
    with LOCK:
        if _db is not None:
            _db.close()
        _db = None


def _build_words():
    out = {}
    for level, lst in (("kolay", data.EASY_LIST), ("orta", data.MEDIUM_LIST), ("zor", data.HARD_LIST)):
        seen, words = set(), []
        for raw in lst:
            if raw in seen:
                continue
            seen.add(raw)
            steps = [p.strip() for p in raw.split("->") if p.strip()]
            if len(steps) >= 2 and steps[0] != steps[-1]:
                words.append(steps)
        bilinen = {tr_lower(w[-1]) for w in words}
        for steps in kelimeler.ZINCIRLER[level]:
            if tr_lower(steps[-1]) not in bilinen:
                bilinen.add(tr_lower(steps[-1]))
                words.append(steps)
        out[level] = words
    return out


def _info(w):
    return kelimeler.META.get(tr_lower(w))


WORDS = _build_words()


def rank_info(score):
    cur, nxt = data.RANKS[0][1], (data.RANKS[1] if len(data.RANKS) > 1 else None)
    for i, (need, name) in enumerate(data.RANKS):
        if score >= need:
            cur = name
            nxt = data.RANKS[i + 1] if i + 1 < len(data.RANKS) else None
    return cur, nxt


def default_owned():
    return {key: [items[0]["id"]] for key, _, items in data.SHOP}


def default_active():
    return {key: items[0]["id"] for key, _, items in data.SHOP}


def inv_of(u):
    """(sahip olunanlar, kullanımdakiler) - sonradan eklenen kategoriler için varsayılanlar tamamlanır."""
    owned, active = json.loads(u["owned"]), json.loads(u["active"])
    for key, ids in default_owned().items():
        lst = owned.setdefault(key, [])
        if ids[0] not in lst:
            lst.insert(0, ids[0])
    for key, first in default_active().items():
        active.setdefault(key, first)
    return owned, active


NAME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789çğıöşüÇĞİÖŞÜ _-.@")


def validate_username(name):
    if not isinstance(name, str):
        raise ApiError(400, "Kullanıcı adı geçersiz.", "bad_username")
    name = " ".join(name.split())
    if len(name) < NAME_MIN:
        raise ApiError(400, f"Kullanıcı adı en az {NAME_MIN} karakter olmalı.", "bad_username")
    if len(name) > NAME_MAX:
        raise ApiError(400, f"Kullanıcı adı en fazla {NAME_MAX} karakter olabilir.", "bad_username")
    if not all(ch in NAME_CHARS for ch in name):
        raise ApiError(400, "Kullanıcı adında sadece harf (a-z, Türkçe harfler), rakam, boşluk ve _ - . @ kullanılabilir.", "bad_username")
    return name


SIK_SIFRELER = frozenset("""123456 1234567 12345678 123456789 1234567890 111111 000000 654321 123123 121212 112233 123321 654321
password password1 parola sifre sifre123 şifre şifre123 qwerty qwerty123 qwertyuiop asdfgh asdfghjkl zxcvbnm abc123 abcdef
iloveyou admin admin123 letmein welcome etimokart etimokart1 etimokart123 galatasaray fenerbahce besiktas trabzonspor
türkiye turkiye 1q2w3e4r 1qaz2wsx q1w2e3r4 aaaaaa aaaaaaaa""".split())


def validate_password(pw, username=None):
    """Uzunluk, çok bilinen şifreler, kullanıcı adının aynısı ve tek karakterlik şifreleri engeller."""
    if not isinstance(pw, str) or len(pw) < PASS_MIN:
        raise ApiError(400, f"Şifre en az {PASS_MIN} karakter olmalı.", "bad_password")
    if len(pw) > PASS_MAX:
        raise ApiError(400, f"Şifre en fazla {PASS_MAX} karakter olabilir.", "bad_password")
    k = tr_lower(pw)
    if k in SIK_SIFRELER or len(set(k)) <= 2:
        raise ApiError(400, "Bu şifre çok kolay tahmin edilir. Başka bir şifre seç.", "weak_password")
    if username and k == tr_lower(" ".join(str(username).split())):
        raise ApiError(400, "Şifre kullanıcı adınla aynı olamaz.", "weak_password")
    return pw


def mask_ip(ip):
    """Güvenlik günlüğünde IP'nin yalnızca ilk bölümü saklanır (gizlilik)."""
    ip = str(ip or "")
    if ":" in ip:
        return ":".join(ip.split(":")[:2]) + ":*"
    p = ip.split(".")
    return ".".join(p[:2]) + ".*.*" if len(p) == 4 else "?"


def guvenlik(uid, event, ip):
    db().execute("INSERT INTO security_log(user_id,t,event,ip) VALUES(?,?,?,?)", (uid, now(), event, mask_ip(ip)))
    db().execute("DELETE FROM security_log WHERE user_id=? AND id NOT IN "
                 "(SELECT id FROM security_log WHERE user_id=? ORDER BY id DESC LIMIT 40)", (uid, uid))


KURTARMA_HARFLER = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def yeni_kurtarma_kodu():
    """16 karakter (80 bit), 4'lü gruplar: ABCD-EF23-..."""
    ham = "".join(secrets.choice(KURTARMA_HARFLER) for _ in range(16))
    return "-".join(ham[i:i + 4] for i in range(0, 16, 4))


def _kurtarma_ozeti(kod):
    ham = "".join(ch for ch in str(kod).upper() if ch in KURTARMA_HARFLER)
    return sha256("etimokart-kurtarma:" + ham)


def user_by_name(name):
    if not isinstance(name, str):
        return None
    row = db().execute("SELECT * FROM users WHERE username_lc=?", (tr_lower(" ".join(name.split())),)).fetchone()
    return row


def user_by_id(uid):
    return db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def new_session(uid):
    token = secrets.token_urlsafe(32)
    t = now()
    db().execute("INSERT INTO sessions(token_hash,user_id,created,expires) VALUES(?,?,?,?)",
                 (sha256(token), uid, t, t + TOKEN_DAYS * 86400))
    db().execute("DELETE FROM sessions WHERE user_id=? AND token_hash NOT IN "
                 "(SELECT token_hash FROM sessions WHERE user_id=? ORDER BY created DESC LIMIT ?)",
                 (uid, uid, MAX_SESSIONS_PER_USER))
    return token


def is_admin(u):
    return tr_lower(u["username"]) in {tr_lower(a) for a in ADMINS}


def public_user(u, with_private=False):
    total_players = db().execute("SELECT COUNT(*) FROM users").fetchone()[0]
    rank = db().execute("SELECT COUNT(*) FROM users WHERE total_score>?", (u["total_score"],)).fetchone()[0] + 1
    name, nxt = rank_info(u["total_score"])
    out = {"username": u["username"], "total_score": u["total_score"], "best_score": u["best_score"],
           "title": name, "next_title": {"need": nxt[0], "name": nxt[1]} if nxt else None,
           "rank": rank, "total_players": total_players,
           "wins": u["wins"], "losses": u["losses"], "draws": u["draws"]}
    if with_private:
        out["is_admin"] = is_admin(u)
        out["gold"] = u["gold"]
        out["owned"], out["active"] = inv_of(u)
        out["claimable"] = claimable_count(u)
        out["look"] = {k: _item_brief(v) for k, v in out["active"].items() if v}
        out["pending_friend_requests"] = db().execute(
            "SELECT COUNT(*) FROM friendships WHERE status='pending' AND requester!=? AND (a=? OR b=?)",
            (u["id"], u["id"], u["id"])).fetchone()[0]
        out["pending_duel_invites"] = db().execute(
            "SELECT COUNT(*) FROM duels WHERE status='pending' AND b_id=? AND created>?",
            (u["id"], now() - INVITE_TTL)).fetchone()[0]
    return out


class Ctx:
    def __init__(self, method, path, query, body, ip, token):
        self.method, self.path, self.query, self.body, self.ip, self.token = method, path, query, body, ip, token
        self.user = None
        self.admin = False

    def need_str(self, key, maxlen=200):
        v = self.body.get(key)
        if not isinstance(v, str) or not v or len(v) > maxlen:
            raise ApiError(400, "Geçersiz istek.", "bad_request")
        return v


ROUTES = {}


def route(method, path, auth=True, limit=None):
    """limit = (adet, saniye): IP başına bu yol için ek sınır."""
    def deco(fn):
        ROUTES[(method, path)] = (fn, auth, limit)
        return fn
    return deco


def _lock_state(keys):
    t = now()
    with FAILS_LOCK:
        for k, limit in keys:
            n, first, until = FAILS.get(k, (0, 0, 0))
            if until > t:
                return int(until - t) + 1
    return 0


def _register_fail(ip, lc):
    t = now()
    with FAILS_LOCK:
        for k, limit, lock_for in (((ip, lc), 5, 300), (lc, 30, 900)):
            n, first, until = FAILS.get(k, (0, t, 0))
            if t - first > 900 and until < t:
                n, first = 0, t
            n += 1
            if n >= limit:
                FAILS[k] = (0, t, t + lock_for)
            else:
                FAILS[k] = (n, first, until)
        if len(FAILS) > 20000:
            for k in [k for k, (n, f, u) in FAILS.items() if u < t and t - f > 900]:
                FAILS.pop(k, None)


def _clear_fails(ip, lc):
    with FAILS_LOCK:
        FAILS.pop((ip, lc), None)


@route("POST", "/api/register", auth=False, limit=(40, 3600))
def h_register(c):
    name = validate_username(c.body.get("username"))
    pw = validate_password(c.body.get("password"), name)
    pw_hash = hash_pw(pw)
    kurtarma = yeni_kurtarma_kodu()
    with LOCK:
        if user_by_name(name):
            raise ApiError(409, "Bu kullanıcı adı zaten alınmış.", "name_taken")
        t = now()
        try:
            cur = db().execute(
                "INSERT INTO users(username,username_lc,pw_hash,created,last_seen,owned,active,recovery_hash) VALUES(?,?,?,?,?,?,?,?)",
                (name, tr_lower(name), pw_hash, t, t, json.dumps(default_owned()), json.dumps(default_active()), _kurtarma_ozeti(kurtarma)))
        except sqlite3.IntegrityError:
            raise ApiError(409, "Bu kullanıcı adı zaten alınmış.", "name_taken")
        uid = cur.lastrowid
        token = new_session(uid)
        guvenlik(uid, "kayit", c.ip)
        olay("olay", "Yeni kayıt: %s (%s)" % (name, c.ip))
        return {"token": token, "user": public_user(user_by_id(uid), True), "recovery_code": kurtarma}


@route("POST", "/api/login", auth=False, limit=(100, 600))
def h_login(c):
    name = c.body.get("username")
    pw = c.body.get("password")
    if not isinstance(name, str) or not isinstance(pw, str) or not name or not pw or len(pw) > 200:
        raise ApiError(400, "Kullanıcı adı ve şifreyi gir.", "bad_request")
    lc = tr_lower(" ".join(name.split()))
    wait = _lock_state([((c.ip, lc), 5), (lc, 30)])
    if wait:
        raise ApiError(429, f"Çok fazla hatalı deneme. {wait} saniye sonra tekrar dene.", "locked")
    with LOCK:
        row = user_by_name(name)
    ok = check_pw(pw, row["pw_hash"] if row else _DUMMY_HASH)
    if not row or not ok:
        _register_fail(c.ip, lc)
        if row:
            with LOCK:
                guvenlik(row["id"], "giris_hatali", c.ip)
        olay("olay", "Başarısız giriş: %s (%s)" % (lc[:40], c.ip))
        raise ApiError(401, "Kullanıcı adı veya şifre hatalı.", "bad_credentials")
    _clear_fails(c.ip, lc)
    if row["banned"]:
        olay("olay", "Engelli hesap girmeyi denedi: %s (%s)" % (row["username"], c.ip))
        raise ApiError(403, "Hesabın yönetici tarafından engellendi.", "banned")
    olay("olay", "Giriş: %s (%s)" % (row["username"], c.ip))
    with LOCK:
        token = new_session(row["id"])
        guvenlik(row["id"], "giris", c.ip)
        db().execute("UPDATE users SET last_seen=? WHERE id=?", (now(), row["id"]))
        return {"token": token, "user": public_user(user_by_id(row["id"]), True)}


@route("POST", "/api/logout")
def h_logout(c):
    with LOCK:
        db().execute("DELETE FROM sessions WHERE token_hash=?", (sha256(c.token),))
    return {"ok": True}


@route("GET", "/api/me")
def h_me(c):
    with LOCK:
        return {"user": public_user(c.user, True)}


@route("POST", "/api/change_password", limit=(10, 600))
def h_change_password(c):
    """Eski şifreyi isteyerek şifre değiştirir; bu oturum dışındaki tüm oturumları kapatır (çalınmış oturumlar düşer)."""
    old, new = c.body.get("old_password"), c.body.get("new_password")
    if not isinstance(old, str) or not old or len(old) > 200:
        raise ApiError(400, "Eski şifreni gir.", "bad_request")
    anahtar = (c.ip, "chg:" + c.user["username_lc"])
    wait = _lock_state([(anahtar, 5)])
    if wait:
        raise ApiError(429, f"Çok fazla hatalı deneme. {wait} saniye sonra tekrar dene.", "locked")
    if not check_pw(old, c.user["pw_hash"]):
        _register_fail(c.ip, "chg:" + c.user["username_lc"])
        raise ApiError(403, "Eski şifre hatalı.", "bad_credentials")
    validate_password(new, c.user["username"])
    if new == old:
        raise ApiError(400, "Yeni şifre eskisiyle aynı olamaz.", "weak_password")
    with LOCK:
        db().execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(new), c.user["id"]))
        db().execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (c.user["id"], sha256(c.token)))
        guvenlik(c.user["id"], "sifre_degisti", c.ip)
    _clear_fails(c.ip, "chg:" + c.user["username_lc"])
    return {"ok": True, "message": "Şifren değişti. Diğer cihazlardaki oturumların kapatıldı."}


@route("POST", "/api/logout_all")
def h_logout_all(c):
    with LOCK:
        db().execute("DELETE FROM sessions WHERE user_id=?", (c.user["id"],))
        guvenlik(c.user["id"], "her_yerden_cikis", c.ip)
    return {"ok": True, "message": "Tüm cihazlardaki oturumlar kapatıldı."}


@route("GET", "/api/security")
def h_security(c):
    with LOCK:
        olaylar = [{"t": r["t"], "event": r["event"], "ip": r["ip"]} for r in db().execute(
            "SELECT t,event,ip FROM security_log WHERE user_id=? ORDER BY id DESC LIMIT 20", (c.user["id"],)).fetchall()]
        n = db().execute("SELECT COUNT(*) FROM sessions WHERE user_id=? AND expires>?", (c.user["id"], now())).fetchone()[0]
        return {"events": olaylar, "sessions": n, "has_recovery": bool(c.user["recovery_hash"])}


@route("POST", "/api/recovery/new", limit=(10, 600))
def h_recovery_new(c):
    """Yeni kurtarma kodu üretir (eskisi geçersiz olur). Şifre ister; kod yalnızca bu yanıtta gösterilir."""
    pw = c.body.get("password")
    if not isinstance(pw, str) or not pw or len(pw) > 200:
        raise ApiError(400, "Şifreni gir.", "bad_request")
    if _lock_state([((c.ip, "rec:" + c.user["username_lc"]), 5)]):
        raise ApiError(429, "Çok fazla hatalı deneme. Biraz sonra tekrar dene.", "locked")
    if not check_pw(pw, c.user["pw_hash"]):
        _register_fail(c.ip, "rec:" + c.user["username_lc"])
        raise ApiError(403, "Şifre hatalı.", "bad_credentials")
    kod = yeni_kurtarma_kodu()
    with LOCK:
        db().execute("UPDATE users SET recovery_hash=? WHERE id=?", (_kurtarma_ozeti(kod), c.user["id"]))
        guvenlik(c.user["id"], "kurtarma_kodu_yenilendi", c.ip)
    return {"recovery_code": kod, "message": "Yeni kurtarma kodun hazır. Güvenli bir yere yaz; bir daha gösterilmez."}


@route("POST", "/api/recover", auth=False, limit=(20, 3600))
def h_recover(c):
    """Şifreni unuttuysan: kullanıcı adı + kurtarma kodu + yeni şifre. Başarılıysa tüm oturumlar kapanır, yeni kod verilir."""
    name, kod, new = c.body.get("username"), c.body.get("recovery_code"), c.body.get("new_password")
    if not isinstance(name, str) or not isinstance(kod, str) or not name or not kod or len(kod) > 64:
        raise ApiError(400, "Kullanıcı adını ve kurtarma kodunu gir.", "bad_request")
    lc = "rec:" + tr_lower(" ".join(name.split()))
    wait = _lock_state([((c.ip, lc), 5), (lc, 10)])
    if wait:
        raise ApiError(429, f"Çok fazla hatalı deneme. {wait} saniye sonra tekrar dene.", "locked")
    with LOCK:
        row = user_by_name(name)
    beklenen = row["recovery_hash"] if row and row["recovery_hash"] else sha256("yok")
    ok = hmac.compare_digest(_kurtarma_ozeti(kod), beklenen) and bool(row and row["recovery_hash"])
    if not ok:
        _register_fail(c.ip, lc)
        olay("olay", "Başarısız kurtarma: %s (%s)" % (lc[4:44], c.ip))
        raise ApiError(403, "Kullanıcı adı ya da kurtarma kodu hatalı.", "bad_credentials")
    if row["banned"]:
        raise ApiError(403, "Hesabın yönetici tarafından engellendi.", "banned")
    validate_password(new, row["username"])
    yeni_kod = yeni_kurtarma_kodu()
    with LOCK:
        db().execute("UPDATE users SET pw_hash=?, recovery_hash=? WHERE id=?",
                     (hash_pw(new), _kurtarma_ozeti(yeni_kod), row["id"]))
        db().execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
        guvenlik(row["id"], "kurtarma_ile_sifre_yenilendi", c.ip)
        token = new_session(row["id"])
    _clear_fails(c.ip, lc)
    olay("olay", "Kurtarma koduyla şifre yenilendi: %s (%s)" % (row["username"], c.ip))
    return {"token": token, "user": public_user(user_by_id(row["id"]), True), "recovery_code": yeni_kod,
            "message": "Şifren yenilendi. Yeni kurtarma kodunu güvenli bir yere yaz."}


@route("POST", "/api/delete_account", limit=(5, 600))
def h_delete_account(c):
    pw = c.body.get("password")
    if not isinstance(pw, str) or not pw or len(pw) > 200:
        raise ApiError(400, "Şifreni gir.", "bad_request")
    wait = _lock_state([((c.ip, "del:" + c.user["username_lc"]), 5)])
    if wait:
        raise ApiError(429, f"Çok fazla hatalı deneme. {wait} saniye sonra tekrar dene.", "locked")
    if not check_pw(pw, c.user["pw_hash"]):
        _register_fail(c.ip, "del:" + c.user["username_lc"])
        raise ApiError(403, "Şifre hatalı.", "bad_credentials")
    with LOCK:
        db().execute("DELETE FROM users WHERE id=?", (c.user["id"],))
    return {"ok": True}


ADMIN_TOKENS = {}
ADMIN_LOCK = threading.Lock()
DOWNLOAD_TICKETS = {}


def admin_token_ok(token):
    if not token:
        return False
    h, t = sha256(token), now()
    with ADMIN_LOCK:
        for k in [k for k, v in ADMIN_TOKENS.items() if v < t]:
            ADMIN_TOKENS.pop(k, None)
        return h in ADMIN_TOKENS


def _need_admin(c):
    if not getattr(c, "admin", False):
        raise ApiError(403, "Bu işlem için Yönetici modu gerekli.", "forbidden")


def _admin_log(c, msg):
    olay("yonetici", "%s (%s)" % (msg, c.ip))


def _admin_target(c):
    name = c.need_str("username", 40)
    u = user_by_name(name)
    if not u:
        raise ApiError(404, "Böyle bir oyuncu bulunamadı.", "no_user")
    return u


def _catalog():
    return {key: {"title": title, "items": [{"id": it["id"], "name": it["name"], "price": it["price"]} for it in items]}
            for key, title, items in data.SHOP}


def _shop_lookup(item_id):
    for key, _, items in data.SHOP:
        for i, it in enumerate(items):
            if it["id"] == item_id:
                return key, i, it
    return None


@route("POST", "/api/admin/login", auth=False, limit=(30, 600))
def h_admin_login(c):
    pw = c.body.get("password")
    if not isinstance(pw, str) or not pw or len(pw) > 200:
        raise ApiError(400, "Yönetici şifresini gir.", "bad_request")
    wait = _lock_state([((c.ip, "yonetici-modu"), 5)])
    if wait:
        raise ApiError(429, f"Çok fazla hatalı deneme. {wait} saniye sonra tekrar dene.", "locked")
    if not ADMIN_PASSWORD or not hmac.compare_digest(sha256(pw), sha256(ADMIN_PASSWORD)):
        _register_fail(c.ip, "yonetici-modu")
        olay("yonetici", "HATALI yönetici şifresi denemesi (%s)" % c.ip)
        raise ApiError(403, "Yönetici şifresi hatalı.", "bad_credentials")
    _clear_fails(c.ip, "yonetici-modu")
    token = secrets.token_urlsafe(32)
    with ADMIN_LOCK:
        ADMIN_TOKENS[sha256(token)] = now() + ADMIN_TOKEN_HOURS * 3600
    olay("yonetici", "Yönetici moduna giriş (%s)" % c.ip)
    return {"token": token, "expires_in": ADMIN_TOKEN_HOURS * 3600}


@route("POST", "/api/admin/logout", auth="admin")
def h_admin_logout(c):
    _need_admin(c)
    with ADMIN_LOCK:
        ADMIN_TOKENS.pop(sha256(c.token), None)
    olay("yonetici", "Yönetici modundan çıkış (%s)" % c.ip)
    return {"ok": True}


@route("GET", "/api/admin/stats", auth="admin", limit=(120, 60))
def h_admin_stats(c):
    _need_admin(c)
    with LOCK:
        q = lambda sql, a=(): db().execute(sql, a).fetchone()[0]
        return {"users": q("SELECT COUNT(*) FROM users"),
                "active_24h": q("SELECT COUNT(*) FROM users WHERE last_seen>?", (now() - 86400,)),
                "games": q("SELECT COUNT(*) FROM games"),
                "duels": q("SELECT COUNT(*) FROM duels"),
                "banned": q("SELECT COUNT(*) FROM users WHERE banned=1"),
                "total_gold": q("SELECT COALESCE(SUM(gold),0) FROM users"),
                "version": VERSION}


@route("GET", "/api/admin/users", auth="admin", limit=(120, 60))
def h_admin_users(c):
    _need_admin(c)
    search = tr_lower(c.query.get("q", [""])[0])[:40]
    with LOCK:
        rows = db().execute(
            "SELECT username,total_score,best_score,gold,wins,losses,draws,created,last_seen,banned FROM users "
            "WHERE username_lc LIKE ? ORDER BY last_seen DESC LIMIT 100", ("%" + search + "%",)).fetchall()
    return {"users": [dict(r) for r in rows]}


@route("GET", "/api/admin/user", auth="admin", limit=(120, 60))
def h_admin_user(c):
    _need_admin(c)
    u = user_by_name(c.query.get("username", [""])[0][:40])
    if not u:
        raise ApiError(404, "Böyle bir oyuncu bulunamadı.", "no_user")
    with LOCK:
        out = {k: u[k] for k in ("username", "total_score", "best_score", "gold", "wins", "losses", "draws", "created", "last_seen", "banned")}
        out["owned"], out["active"] = inv_of(u)
        out["sessions"] = db().execute("SELECT COUNT(*) FROM sessions WHERE user_id=? AND expires>?", (u["id"], now())).fetchone()[0]
        out["title"] = rank_info(u["total_score"])[0]
        pst = pass_get(u["id"])
        out["premium_pass"], out["jeton"] = bool(pst["premium"]), pst["jeton"]
    return {"user": out, "catalog": _catalog()}


@route("POST", "/api/admin/gold", auth="admin", limit=(120, 600))
def h_admin_gold(c):
    _need_admin(c)
    u = _admin_target(c)
    amount = c.body.get("amount")
    if not isinstance(amount, int) or isinstance(amount, bool) or not -100000 <= amount <= 100000:
        raise ApiError(400, "Miktar -100000 ile 100000 arasında tam sayı olmalı.", "bad_request")
    with LOCK:
        new_gold = max(0, u["gold"] + amount)
        db().execute("UPDATE users SET gold=? WHERE id=?", (new_gold, u["id"]))
    _admin_log(c, "Altın: %s %+d > %d" % (u["username"], amount, new_gold))
    return {"ok": True, "gold": new_gold, "message": f"{u['username']} altını: {new_gold}"}


@route("POST", "/api/admin/score", auth="admin", limit=(120, 600))
def h_admin_score(c):
    """Toplam puanı artırır/düşürür (puan kırma): {username, amount} ya da kesin değer için {username, set}."""
    _need_admin(c)
    u = _admin_target(c)
    amount, setv = c.body.get("amount"), c.body.get("set")
    for v in (amount, setv):
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not -10_000_000 <= v <= 10_000_000):
            raise ApiError(400, "Puan tam sayı olmalı.", "bad_request")
    if (amount is None) == (setv is None):
        raise ApiError(400, "Ya 'amount' ya da 'set' ver.", "bad_request")
    with LOCK:
        new = max(0, setv if setv is not None else u["total_score"] + amount)
        db().execute("UPDATE users SET total_score=? WHERE id=?", (new, u["id"]))
        _LB_CACHE["t"] = 0
    _admin_log(c, "Puan: %s %d > %d" % (u["username"], u["total_score"], new))
    return {"ok": True, "total_score": new, "message": f"{u['username']} toplam puanı: {new}"}


@route("POST", "/api/admin/item", auth="admin", limit=(120, 600))
def h_admin_item(c):
    """Eşya verir/alır: {username, item_id, action: "give"|"take"}."""
    _need_admin(c)
    u = _admin_target(c)
    action = c.body.get("action")
    if action not in ("give", "take"):
        raise ApiError(400, "action 'give' ya da 'take' olmalı.", "bad_request")
    found = _shop_lookup(c.need_str("item_id", 60))
    if not found:
        raise ApiError(404, "Böyle bir eşya yok.", "no_item")
    key, idx, it = found
    with LOCK:
        owned, active = inv_of(u)
        lst = owned.setdefault(key, [])
        if action == "give":
            if it["id"] in lst:
                raise ApiError(409, "Oyuncu bu eşyaya zaten sahip.", "already_owned")
            lst.append(it["id"])
            msg = f"{u['username']} oyuncusuna «{it['name']}» verildi."
        else:
            if idx == 0:
                raise ApiError(400, "Varsayılan (ücretsiz) eşya geri alınamaz.", "bad_request")
            if it["id"] not in lst:
                raise ApiError(409, "Oyuncuda bu eşya yok.", "not_owned")
            lst.remove(it["id"])
            if active.get(key) == it["id"]:
                active[key] = default_active()[key]
            msg = f"{u['username']} oyuncusundan «{it['name']}» alındı."
        db().execute("UPDATE users SET owned=?, active=? WHERE id=?", (json.dumps(owned), json.dumps(active), u["id"]))
    _admin_log(c, "Eşya %s: %s ← %s" % (action, u["username"], it["id"]))
    return {"ok": True, "owned": owned, "active": active, "message": msg}


@route("POST", "/api/admin/ban", auth="admin", limit=(120, 600))
def h_admin_ban(c):
    """Hesabı engeller/engeli kaldırır: {username, banned: true|false}. Engellenenin oturumları kapanır."""
    _need_admin(c)
    u = _admin_target(c)
    banned = c.body.get("banned")
    if not isinstance(banned, bool):
        raise ApiError(400, "banned true/false olmalı.", "bad_request")
    with LOCK:
        db().execute("UPDATE users SET banned=? WHERE id=?", (1 if banned else 0, u["id"]))
        if banned:
            db().execute("DELETE FROM sessions WHERE user_id=?", (u["id"],))
        _LB_CACHE["t"] = 0
    _admin_log(c, "%s: %s" % ("ENGEL" if banned else "Engel kaldırıldı", u["username"]))
    return {"ok": True, "message": f"{u['username']} {'engellendi' if banned else 'engeli kaldırıldı'}."}


@route("POST", "/api/admin/reset_password", auth="admin", limit=(60, 600))
def h_admin_reset_password(c):
    _need_admin(c)
    u = _admin_target(c)
    pw = c.need_str("new_password", PASS_MAX)
    validate_password(pw)
    with LOCK:
        db().execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(pw), u["id"]))
        db().execute("DELETE FROM sessions WHERE user_id=?", (u["id"],))
        guvenlik(u["id"], "yonetici_sifre_sifirladi", c.ip)
    _admin_log(c, "Şifre sıfırlandı: %s" % u["username"])
    return {"ok": True, "message": f"{u['username']} için yeni şifre ayarlandı."}


@route("POST", "/api/admin/delete_user", auth="admin", limit=(60, 600))
def h_admin_delete_user(c):
    _need_admin(c)
    u = _admin_target(c)
    if c.user is not None and u["id"] == c.user["id"]:
        raise ApiError(400, "Kendi hesabını burada silemezsin.", "self")
    with LOCK:
        db().execute("DELETE FROM users WHERE id=?", (u["id"],))
        _LB_CACHE["t"] = 0
    _admin_log(c, "Oyuncu SİLİNDİ: %s" % u["username"])
    return {"ok": True, "message": f"{u['username']} silindi."}


@route("GET", "/api/admin/logs", auth="admin", limit=(120, 60))
def h_admin_logs(c):
    """Sunucu günlüğü. ?kind=hepsi|olay|yonetici|erisim|hata  &n=satır sayısı (en çok 1000)  &q=süzgeç metni"""
    _need_admin(c)
    kind = c.query.get("kind", ["hepsi"])[0]
    if kind not in ("hepsi", "olay", "yonetici", "erisim", "hata"):
        raise ApiError(400, "Geçersiz tür.", "bad_request")
    try:
        n = max(1, min(1000, int(c.query.get("n", ["300"])[0])))
    except ValueError:
        n = 300
    q = c.query.get("q", [""])[0][:60].lower()
    with RING_LOCK:
        items = sorted(list(RING) + (list(RING_ACCESS) if kind == "erisim" else []), key=lambda x: x[0])
    lines = []
    for t, k, msg in items:
        if kind != "hepsi" and k != kind:
            continue
        line = "%s [%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)), k, msg)
        if q and q not in line.lower():
            continue
        lines.append(line)
    out = {"lines": lines[-n:], "kind": kind}
    if kind in ("hepsi", "hata"):
        try:
            with open(ERROR_LOG, "rb") as f:
                f.seek(0, os.SEEK_END)
                f.seek(max(0, f.tell() - 20000))
                out["error_log_tail"] = f.read().decode("utf-8", "replace").splitlines()[-120:]
        except OSError:
            out["error_log_tail"] = []
    return out


def _ext_icon(name):
    low = name.lower()
    return ""


def _list_downloads(include_admin):
    """İndirme klasörünü listeler (ls gibi). Bilinen dosyalar görünen ad/simge/sıra ile gelir; AAB yalnızca yönetici için."""
    out = []
    try:
        names = os.listdir(DOWNLOAD_DIR)
    except OSError:
        return out
    for name in names:
        admin_only = name.lower().endswith(ADMIN_ONLY_EXT)
        if name.startswith(".") or (admin_only and not include_admin):
            continue
        p = os.path.join(DOWNLOAD_DIR, name)
        if not os.path.isfile(p) or os.path.islink(p):
            continue
        slot = SLOT_BY_NAME.get(name)
        st = os.stat(p)
        out.append({"name": name, "size": st.st_size, "mtime": st.st_mtime, "admin_only": admin_only,
                    "label": slot[2] if slot else name, "icon": slot[3] if slot else _ext_icon(name),
                    "order": slot[4] if slot else 100})
    out.sort(key=lambda f: (f["order"], f["name"]))
    return out


@route("GET", "/api/downloads", auth=False, limit=(120, 60))
def h_downloads(c):
    return {"files": _list_downloads(False)}


@route("GET", "/api/admin/downloads", auth="admin", limit=(120, 60))
def h_admin_downloads(c):
    _need_admin(c)
    files = _list_downloads(True)
    have = {f["name"]: f for f in files}
    slots = [{"id": i, "name": n, "label": lb, "icon": ic, "admin_only": n.lower().endswith(ADMIN_ONLY_EXT),
              "present": n in have, "size": have[n]["size"] if n in have else 0, "mtime": have[n]["mtime"] if n in have else 0}
             for i, n, lb, ic, _ in DOSYA_YUVALARI]
    return {"files": files, "slots": slots, "max_upload": MAX_UPLOAD_BYTES}


@route("POST", "/api/admin/download_ticket", auth="admin", limit=(60, 600))
def h_admin_download_ticket(c):
    """Yönetici dosyası için 60 sn geçerli, tek kullanımlık indirme bağlantısı üretir."""
    _need_admin(c)
    name = c.need_str("name", 200)
    if not any(f["name"] == name for f in _list_downloads(True)):
        raise ApiError(404, "Dosya bulunamadı.", "not_found")
    t = now()
    with ADMIN_LOCK:
        for k in [k for k, v in DOWNLOAD_TICKETS.items() if v[1] < t]:
            DOWNLOAD_TICKETS.pop(k, None)
        ticket = secrets.token_urlsafe(24)
        DOWNLOAD_TICKETS[ticket] = (name, t + 60)
    return {"url": "/api/download/%s?t=%s" % (urllib.parse.quote(name), ticket)}


UPLOAD_TICKETS = {}


def _valid_target(name):
    if not isinstance(name, str) or ".." in name or not UPLOAD_NAME_RE.match(name):
        raise ApiError(400, "Geçersiz dosya adı (harf, rakam, boşluk, . _ - ve bir uzantı olmalı).", "bad_name")
    return name


@route("GET", "/api/admin/upload_check", auth="admin", limit=(60, 600))
def h_admin_upload_check(c):
    """1. adım: yüklemeden ÖNCE sorar. Hedef dosya varsa bilgisini döner (yerini alacak); onay için 10 dk'lık tek kullanımlık bilet verir."""
    _need_admin(c)
    name = _valid_target(c.query.get("target", [""])[0])
    p = os.path.join(DOWNLOAD_DIR, name)
    exists = os.path.isfile(p) and not os.path.islink(p)
    t = now()
    with ADMIN_LOCK:
        for k in [k for k, v in UPLOAD_TICKETS.items() if v[1] < t]:
            UPLOAD_TICKETS.pop(k, None)
        ticket = secrets.token_urlsafe(24)
        UPLOAD_TICKETS[ticket] = (name, t + 600)
    slot = SLOT_BY_NAME.get(name)
    return {"target": name, "exists": exists, "size": os.path.getsize(p) if exists else 0,
            "mtime": os.path.getmtime(p) if exists else 0, "label": slot[2] if slot else None,
            "ticket": ticket, "max_upload": MAX_UPLOAD_BYTES}


def _use_upload_ticket(ticket, name):
    t = now()
    with ADMIN_LOCK:
        v = UPLOAD_TICKETS.pop(ticket, None)
    return bool(v) and v[0] == name and v[1] >= t


def _use_ticket(ticket, name):
    t = now()
    with ADMIN_LOCK:
        v = DOWNLOAD_TICKETS.pop(ticket, None)
    return bool(v) and v[0] == name and v[1] >= t

#  OYUN (sunucu yönetimli)

def _new_id():
    return secrets.token_hex(12)


def _game_row(c, gid):
    if not isinstance(gid, str) or len(gid) > 40:
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    g = db().execute("SELECT * FROM games WHERE id=? AND user_id=?", (gid, c.user["id"])).fetchone()
    if not g:
        raise ApiError(404, "Oyun bulunamadı.", "no_game")
    if g["status"] != "active":
        raise ApiError(409, "Bu oyun bitti.", "game_over")
    return g


def _word_payload(g, pool=None, hint_used=None):
    pool = json.loads(g["pool"]) if pool is None else pool
    steps = WORDS[g["level"]][g["cur"]]
    hint = g["hint_used"] if hint_used is None else hint_used
    shown = steps[:-1] if hint else steps[:1]
    return {"id": g["cur"] + 1, "shown": shown, "can_hint": (not hint) and len(steps) > 2,
            "remaining": len(pool) + 1}


def _finish_game(g, reason, answer=None):
    """Oyunu bitirir, puanı kullanıcıya İŞLER (tek sefer). Özeti döndürür."""
    u = user_by_id(g["user_id"])
    t = now()
    old_title = rank_info(u["total_score"])[0]
    gain = max(0, g["score"])
    capped = False
    if DAILY_SCORE_CAP > 0:
        used = db().execute("SELECT COALESCE(SUM(gain),0) FROM games WHERE user_id=? AND status='finished' AND finished_at>?",
                            (u["id"], t - 86400)).fetchone()[0]
        room = max(0, DAILY_SCORE_CAP - used)
        if gain > room:
            gain, capped = room, True
    total = u["total_score"] + gain
    record = g["score"] > u["best_score"]
    best = g["score"] if record else u["best_score"]
    db().execute("UPDATE users SET total_score=?, best_score=? WHERE id=?", (total, best, u["id"]))
    new_title = rank_info(total)[0]
    jeton = _after_game(u, db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone(), gain, t)
    summary = {"score": g["score"], "gold": g["gold"], "correct": g["correct"], "wrong": g["wrong"],
               "best": best, "total": total, "record": bool(record and g["score"] > 0),
               "rank_up": new_title if new_title != old_title else None, "reason": reason,
               "gain": gain, "capped": capped, "jeton": jeton}
    if capped:
        summary["note"] = "Günlük puan sınırına ulaştın; kalan puanlar toplama eklenmedi."
    if answer:
        summary["answer"] = answer
    db().execute("UPDATE games SET status='finished', summary=?, gain=?, finished_at=? WHERE id=?",
                 (json.dumps(summary), gain, t, g["id"]))
    return summary


def _pick_next(g, pool):
    """Havuzdan sıradaki kelimeyi seçer. Havuz bittiyse None."""
    if not pool:
        return None
    return pool.pop(0)


@route("POST", "/api/game/start", limit=(60, 600))
def h_game_start(c):
    level = c.body.get("level")
    lives_enabled = bool(c.body.get("lives", True))
    if level not in LEVELS:
        raise ApiError(400, "Geçersiz seviye.", "bad_level")
    with LOCK:
        for g in db().execute("SELECT * FROM games WHERE user_id=? AND status='active'", (c.user["id"],)).fetchall():
            _finish_game(g, "Yeni oyun başlatıldı.")
        order = list(range(len(WORDS[level])))
        random.shuffle(order)
        cur = order.pop(0)
        gid, t = _new_id(), now()
        db().execute(
            "INSERT INTO games(id,user_id,level,lives_enabled,lives,pool,cur,issued,last_action) VALUES(?,?,?,?,?,?,?,?,?)",
            (gid, c.user["id"], level, 1 if lives_enabled else 0, data.LIVES[level], json.dumps(order), cur, t, t))
        g = db().execute("SELECT * FROM games WHERE id=?", (gid,)).fetchone()
        return {"game_id": gid, "level": level, "lives_enabled": lives_enabled, "lives": g["lives"],
                "score": 0, "gold": 0, "word": _word_payload(g, order)}


def _too_fast(g):
    t = now()
    if t - g["issued"] < MIN_FIRST_GUESS or t - g["last_action"] < MIN_GUESS_GAP:
        raise ApiError(429, "Çok hızlı! Biraz bekle.", "too_fast")


def _advance(g, pool):
    """Sıradaki kelime dizini; havuz bittiyse None."""
    return _pick_next(g, pool)


@route("POST", "/api/game/guess", limit=(120, 60))
def h_game_guess(c):
    guess = c.body.get("guess")
    if not isinstance(guess, str) or len(guess) > 60:
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    with LOCK:
        g = _game_row(c, c.body.get("game_id"))
        _too_fast(g)
        guess_lc = tr_lower(guess)
        if not guess_lc:
            return {"result": "empty"}
        steps = WORDS[g["level"]][g["cur"]]
        pool = json.loads(g["pool"])
        t = now()
        level = g["level"]
        if guess_lc == tr_lower(steps[-1]):
            db().execute("UPDATE games SET streak=streak+1, best_streak=MAX(best_streak, streak+1) WHERE id=?", (g["id"],))
            correct = g["correct"] + 1
            earned = 0
            if level == "kolay":
                earned = 10 if correct % 2 == 0 else 0
            elif level == "orta":
                earned = 10
            else:
                earned = 20
            score, gold = g["score"] + data.POINTS_CORRECT, g["gold"] + earned
            if earned:
                db().execute("UPDATE users SET gold=gold+? WHERE id=?", (earned, c.user["id"]))
            nxt = _advance(g, pool)
            if nxt is None:
                db().execute("UPDATE games SET score=?,gold=?,correct=?,last_action=? WHERE id=?",
                             (score, gold, correct, t, g["id"]))
                g = db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone()
                summary = _finish_game(g, "Tebrikler! Bu seviyedeki tüm kelimeleri tamamladın!")
                return {"result": "correct", "gold": earned, "score": score, "lives": g["lives"],
                        "finished": True, "summary": summary, "word": None, "info": _info(steps[-1])}
            db().execute("UPDATE games SET score=?,gold=?,correct=?,pool=?,cur=?,hint_used=0,issued=?,last_action=? WHERE id=?",
                         (score, gold, correct, json.dumps(pool), nxt, t, t, g["id"]))
            g = db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone()
            return {"result": "correct", "gold": earned, "score": score, "lives": g["lives"],
                    "finished": False, "word": _word_payload(g, pool), "info": _info(steps[-1])}
        # yanlış
        penalty = data.WRONG_PENALTY[level]
        score, wrong = g["score"] - penalty, g["wrong"] + 1
        lives = g["lives"]
        if g["lives_enabled"]:
            lives -= 1
        db().execute("UPDATE games SET score=?,wrong=?,lives=?,last_action=?,streak=0 WHERE id=?",
                     (score, wrong, lives, t, g["id"]))
        g = db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone()
        if g["lives_enabled"] and lives <= 0:
            summary = _finish_game(g, f"Canların bitti! Doğru cevap: {steps[-1]}", steps[-1])
            return {"result": "gameover", "penalty": penalty, "score": score, "lives": 0,
                    "answer": steps[-1], "finished": True, "summary": summary, "info": _info(steps[-1])}
        return {"result": "wrong", "penalty": penalty, "score": score, "lives": lives, "finished": False}


@route("POST", "/api/game/hint", limit=(120, 60))
def h_game_hint(c):
    with LOCK:
        g = _game_row(c, c.body.get("game_id"))
        _too_fast(g)
        steps = WORDS[g["level"]][g["cur"]]
        if g["hint_used"] or len(steps) <= 2:
            raise ApiError(409, "Bu kelime için ipucu kullanılamaz.", "no_hint")
        score = g["score"] - data.POINTS_HINT
        db().execute("UPDATE games SET hint_used=1, score=?, last_action=? WHERE id=?", (score, now(), g["id"]))
        g = db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone()
        return {"score": score, "word": _word_payload(g)}


@route("POST", "/api/game/reveal", limit=(120, 60))
def h_game_reveal(c):
    with LOCK:
        g = _game_row(c, c.body.get("game_id"))
        _too_fast(g)
        steps = WORDS[g["level"]][g["cur"]]
        pool = json.loads(g["pool"])
        t = now()
        score = g["score"] - data.POINTS_REVEAL
        lives = g["lives"] - 1 if g["lives_enabled"] else g["lives"]
        db().execute("UPDATE games SET score=?,lives=?,last_action=?,streak=0 WHERE id=?", (score, lives, t, g["id"]))
        g = db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone()
        if g["lives_enabled"] and lives <= 0:
            summary = _finish_game(g, f"Canların bitti! Doğru cevap: {steps[-1]}", steps[-1])
            return {"result": "gameover", "answer": steps[-1], "score": score, "lives": 0,
                    "finished": True, "summary": summary, "info": _info(steps[-1])}
        nxt = _advance(g, pool)
        if nxt is None:
            summary = _finish_game(g, "Tebrikler! Bu seviyedeki tüm kelimeleri tamamladın!")
            return {"result": "revealed", "answer": steps[-1], "score": score, "lives": lives,
                    "finished": True, "summary": summary, "word": None, "info": _info(steps[-1])}
        db().execute("UPDATE games SET pool=?,cur=?,hint_used=0,issued=?,last_action=? WHERE id=?",
                     (json.dumps(pool), nxt, t, t, g["id"]))
        g = db().execute("SELECT * FROM games WHERE id=?", (g["id"],)).fetchone()
        return {"result": "revealed", "answer": steps[-1], "score": score, "lives": lives,
                "finished": False, "word": _word_payload(g, pool), "info": _info(steps[-1])}


@route("POST", "/api/game/finish", limit=(60, 600))
def h_game_finish(c):
    gid = c.body.get("game_id")
    if not isinstance(gid, str) or len(gid) > 40:
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    with LOCK:
        g = db().execute("SELECT * FROM games WHERE id=? AND user_id=?", (gid, c.user["id"])).fetchone()
        if not g:
            raise ApiError(404, "Oyun bulunamadı.", "no_game")
        if g["status"] == "finished":
            return {"summary": json.loads(g["summary"] or "{}")}
        return {"summary": _finish_game(g, "Oyun sonlandırıldı.")}


_LB_CACHE = {"t": 0, "rows": []}


@route("GET", "/api/leaderboard", auth=False, limit=(120, 60))
def h_leaderboard(c):
    with LOCK:
        if now() - _LB_CACHE["t"] > 10:
            rows = db().execute(
                "SELECT username,total_score,best_score,wins,active FROM users ORDER BY total_score DESC, username_lc ASC LIMIT 100"
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                act = json.loads(d.pop("active") or "{}")
                d["look"] = {k: _item_brief(act[k]) for k in ("avatar", "frame", "title", "badge") if act.get(k)}
                out.append(d)
            _LB_CACHE["rows"] = out
            _LB_CACHE["t"] = now()
        return _LB_CACHE["rows"]


SHOP_INDEX = {it["id"]: (key, it) for key, _t, items in data.SHOP for it in items}
BASE_IDS = {it["id"] for _k, _t, items in data.BASE_SHOP for it in items}
RARITY_RANK = {r: i for i, r in enumerate(gecis.katalog.RARITIES)}


def _find_item(item_id):
    return SHOP_INDEX.get(item_id, (None, None))


def _item_brief(item_id):
    key, it = _find_item(item_id)
    if not it:
        return None
    return {"id": it["id"], "name": it["name"], "icon": it.get("icon"), "rarity": it.get("rarity"), "tint": it.get("tint"),
            "tint2": it.get("tint2"), "category": key,
            "style": {k: True for k in ("italic", "mono", "bold", "glow") if it.get(k)}}


def _shop_view(key, it, owned, active):
    return {**it, "owned": it["id"] in owned.get(key, []), "active": active.get(key) == it["id"],
            "locked": it.get("src", "shop") != "shop"}


@route("GET", "/api/shop")
def h_shop(c):
    """Parametresiz: eski istemciler için küçük katalog (temel ürünler + sahip olunanlar)."""
    cat = c.query.get("cat", [""])[0]
    with LOCK:
        u = user_by_id(c.user["id"])
        owned, active = inv_of(u)
        if not cat:
            cats = []
            for key, title, items in data.SHOP:
                cats.append({"key": key, "title": title, "items": [
                    _shop_view(key, it, owned, active) for it in items if it["id"] in BASE_IDS or it["id"] in owned.get(key, [])]})
            return {"gold": u["gold"], "categories": cats}
        tabs = [{"key": k, "title": t, "count": len(items)} for k, t, items in data.SHOP]
        found = [(k, t, items) for k, t, items in data.SHOP if k == cat]
        if not found:
            raise ApiError(400, "Geçersiz kategori.", "bad_request")
        key, title, items = found[0]
        text = tr_lower(c.query.get("q", [""])[0])[:40]
        rarity = c.query.get("rarity", [""])[0]
        only = c.query.get("only", [""])[0]
        sort = c.query.get("sort", ["fiyat"])[0]
        rows = []
        for it in items:
            if text and text not in tr_lower(it["name"]):
                continue
            if rarity and it.get("rarity") != rarity:
                continue
            own = it["id"] in owned.get(key, [])
            locked = it.get("src", "shop") != "shop"
            if only == "sahip" and not own:
                continue
            if only == "satilik" and (own or locked):
                continue
            if only == "ozel" and not locked:
                continue
            rows.append(it)
        if sort == "nadirlik":
            rows.sort(key=lambda i: (-RARITY_RANK.get(i.get("rarity"), 0), i["price"], i["name"]))
        elif sort == "ad":
            rows.sort(key=lambda i: tr_lower(i["name"]))
        else:
            rows.sort(key=lambda i: (i.get("src", "shop") != "shop", i["price"], tr_lower(i["name"])))
        try:
            per = max(6, min(100, int(c.query.get("per", ["48"])[0])))
            page = max(1, int(c.query.get("page", ["1"])[0]))
        except ValueError:
            raise ApiError(400, "Geçersiz sayfa.", "bad_request")
        pages = max(1, -(-len(rows) // per))
        page = min(page, pages)
        chunk = rows[(page - 1) * per: page * per]
        return {"gold": u["gold"], "tabs": tabs, "cat": key, "title": title, "total": len(rows), "page": page, "pages": pages,
                "rarities": gecis.katalog.RARITIES, "items": [_shop_view(key, it, owned, active) for it in chunk]}


def _shop_item_from_body(c):
    item_id = c.body.get("item_id")
    if not isinstance(item_id, str) or len(item_id) > 40:
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    key, item = _find_item(item_id)
    if not item:
        raise ApiError(404, "Böyle bir ürün yok.", "no_item")
    return key, item


@route("POST", "/api/shop/buy", limit=(60, 600))
def h_shop_buy(c):
    key, item = _shop_item_from_body(c)
    if item.get("src", "shop") != "shop":
        raise ApiError(403, "Bu ürün mağazada satılmaz; Etimoyol, başarım veya aylık birincilikten kazanılır.", "not_for_sale")
    with LOCK:
        u = user_by_id(c.user["id"])
        owned, active = inv_of(u)
        if item["id"] in owned.get(key, []):
            raise ApiError(409, "Bu ürüne zaten sahipsin.", "already_owned")
        if u["gold"] < item["price"]:
            raise ApiError(402, f"Yetersiz altın: {item['price']} gerekli, sende {u['gold']} var.", "no_gold")
        owned.setdefault(key, []).append(item["id"])
        active[key] = item["id"]
        db().execute("UPDATE users SET gold=gold-?, owned=?, active=? WHERE id=?",
                     (item["price"], json.dumps(owned), json.dumps(active), u["id"]))
        stat_add(u["id"], purchases=1)
        return {"message": f"'{item['name']}' satın alındı ve kullanılıyor.", "user": public_user(user_by_id(u["id"]), True)}


@route("POST", "/api/shop/equip", limit=(120, 600))
def h_shop_equip(c):
    key, item = _shop_item_from_body(c)
    with LOCK:
        u = user_by_id(c.user["id"])
        owned, active = inv_of(u)
        if item["id"] not in owned.get(key, []):
            raise ApiError(403, "Bu ürüne sahip değilsin.", "not_owned")
        active[key] = item["id"]
        db().execute("UPDATE users SET active=? WHERE id=?", (json.dumps(active), u["id"]))
        return {"message": f"'{item['name']}' kullanılıyor.", "user": public_user(user_by_id(u["id"]), True)}


TZ_OFFSET = 3 * 3600


def _ldt(t=None):
    return datetime.datetime.fromtimestamp((now() if t is None else t) + TZ_OFFSET, datetime.timezone.utc)


def day_key(t=None):
    return _ldt(t).strftime("%Y-%m-%d")


def season_key(t=None):
    return _ldt(t).strftime("%Y-%m")


def season_end(t=None):
    d = _ldt(t)
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return datetime.datetime(y, m, 1, tzinfo=datetime.timezone.utc).timestamp() - TZ_OFFSET


def season_title(sk):
    mo = int(sk[5:7])
    return "%s %s - %s" % (gecis.MONTH_NAMES[mo], sk[:4], gecis.season_theme(mo))


def stats_row(uid):
    db().execute("INSERT OR IGNORE INTO user_stats(user_id) VALUES(?)", (uid,))
    return db().execute("SELECT * FROM user_stats WHERE user_id=?", (uid,)).fetchone()


def stat_add(uid, **kw):
    stats_row(uid)
    sets = ",".join("%s=%s+?" % (k, k) for k in kw)
    db().execute("UPDATE user_stats SET %s WHERE user_id=?" % sets, (*kw.values(), uid))


def stat_max(uid, col, value):
    stats_row(uid)
    db().execute("UPDATE user_stats SET %s=MAX(%s,?) WHERE user_id=?" % (col, col), (value, uid))


def pass_get(uid):
    sk = season_key()
    db().execute("INSERT OR IGNORE INTO pass_state(user_id,season) VALUES(?,?)", (uid, sk))
    p = db().execute("SELECT * FROM pass_state WHERE user_id=?", (uid,)).fetchone()
    if p["season"] != sk:
        db().execute("UPDATE pass_state SET season=?, jeton=0, premium=0, claimed_free='[]', claimed_premium='[]', day='', day_jeton=0 "
                     "WHERE user_id=?", (sk, uid))
        p = db().execute("SELECT * FROM pass_state WHERE user_id=?", (uid,)).fetchone()
    return p


def pass_tier(jeton):
    return min(gecis.TIERS, jeton // gecis.JETON_PER_TIER)


def jeton_add(uid, n, force=False):
    """Jeton ekler (günlük sınır uygulanır; force=True sınırı atlar). Gerçekten eklenen miktarı döndürür."""
    p = pass_get(uid)
    today = day_key()
    used = p["day_jeton"] if p["day"] == today else 0
    if not force:
        n = min(n, gecis.DAILY_JETON_CAP - used)
    n = min(n, gecis.TIERS * gecis.JETON_PER_TIER - p["jeton"])
    if n <= 0:
        return 0
    nj = p["jeton"] + n
    db().execute("UPDATE pass_state SET jeton=?, day=?, day_jeton=? WHERE user_id=?",
                 (nj, today, used + (0 if force else n), uid))
    stat_max(uid, "best_pass_tier", pass_tier(nj))
    return n


def _after_game(u, g, gain, t):
    uid = u["id"]
    lv = g["level"] if g["level"] in LEVELS else "kolay"
    kw = {"games_total": 1, "correct_total": g["correct"], "wrong_total": g["wrong"], "correct_" + lv: g["correct"]}
    if g["wrong"] == 0 and g["correct"] >= 10:
        kw["perfect_games"] = 1
    stat_add(uid, **kw)
    stat_max(uid, "best_correct_streak", g["best_streak"])
    gorev_ilerlet(uid, "oyun", 1)
    gorev_ilerlet(uid, "dogru", g["correct"])
    if lv == "zor":
        gorev_ilerlet(uid, "zor_dogru", g["correct"])
    gorev_ilerlet(uid, "kombo", g["best_streak"], en_yuksek=True)
    if gain > 0:
        db().execute("INSERT INTO season_scores(season,user_id,score,updated) VALUES(?,?,?,?) "
                     "ON CONFLICT(season,user_id) DO UPDATE SET score=score+excluded.score, updated=excluded.updated",
                     (season_key(t), uid, gain, t))
    if g["correct"] <= 0:
        return 0
    amount = min(g["correct"] * gecis.JETON_PER_CORRECT, 100) + (gecis.JETON_GAME_BONUS if g["correct"] >= 5 else 0)
    return jeton_add(uid, amount)


def _after_duel(uid, kind):
    stats_row(uid)
    gorev_ilerlet(uid, "kapisma", 1)
    if kind == "win":
        gorev_ilerlet(uid, "galibiyet", 1)
    if kind == "win":
        db().execute("UPDATE user_stats SET win_streak=win_streak+1, best_win_streak=MAX(best_win_streak, win_streak+1) WHERE user_id=?", (uid,))
    elif kind == "lose":
        db().execute("UPDATE user_stats SET win_streak=0 WHERE user_id=?", (uid,))
    jeton_add(uid, gecis.JETON_DUEL.get(kind, 0))


def _grant(uid, reward):
    """Ödülü (altın / jeton / ürün) hesaba işler; kısa bir açıklama döndürür."""
    parts = []
    if reward.get("gold"):
        db().execute("UPDATE users SET gold=gold+? WHERE id=?", (reward["gold"], uid))
        parts.append("%d altın" % reward["gold"])
    if reward.get("jeton"):
        got = jeton_add(uid, reward["jeton"], force=True)
        if got:
            parts.append("%d jeton" % got)
    iid = reward.get("item")
    if iid:
        key, it = _find_item(iid)
        if it:
            u = user_by_id(uid)
            owned, active = inv_of(u)
            if iid in owned.get(key, []):
                db().execute("UPDATE users SET gold=gold+50 WHERE id=?", (uid,))
                parts.append("%s zaten sende, yerine 50 altın" % it["name"])
            else:
                owned.setdefault(key, []).append(iid)
                db().execute("UPDATE users SET owned=? WHERE id=?", (json.dumps(owned), uid))
                parts.append(it["name"])
    return ", ".join(parts)


def _reward_view(r):
    return {"gold": r.get("gold", 0), "jeton": r.get("jeton", 0), "item": _item_brief(r["item"]) if r.get("item") else None}


def _close_seasons():
    """Biten ayların puan birincisine 1000 altın verir (her ay bir kez; sunucu kapalı kalsa bile geriye dönük tamamlanır)."""
    cur = season_key()
    rows = db().execute("SELECT DISTINCT season FROM season_scores WHERE season<? AND season NOT IN (SELECT season FROM season_winners) "
                        "ORDER BY season LIMIT 36", (cur,)).fetchall()
    for r in rows:
        sk = r["season"]
        w = db().execute("SELECT s.user_id, s.score, u.username FROM season_scores s JOIN users u ON u.id=s.user_id "
                         "WHERE s.season=? AND s.score>0 ORDER BY s.score DESC, s.updated ASC, s.user_id ASC LIMIT 1", (sk,)).fetchone()
        if not w:
            db().execute("INSERT INTO season_winners(season,user_id,username,score,gold,paid) VALUES(?,NULL,'',0,0,?)", (sk, now()))
            continue
        db().execute("INSERT INTO season_winners(season,user_id,username,score,gold,paid) VALUES(?,?,?,?,?,?)",
                     (sk, w["user_id"], w["username"], w["score"], gecis.MONTHLY_WINNER_GOLD, now()))
        _grant(w["user_id"], {"gold": gecis.MONTHLY_WINNER_GOLD, "item": gecis.katalog.SEASON_ITEM[1]["id"]})
        stat_add(w["user_id"], month_wins=1)
        olay("olay", "Aylık birinci (%s): %s, %d puan > %d altın" % (sk, w["username"], w["score"], gecis.MONTHLY_WINNER_GOLD))


def _claimed(p, track):
    return set(json.loads(p["claimed_" + track]))


def _pass_view(u):
    p = pass_get(u["id"])
    month = int(p["season"][5:7])
    tier = pass_tier(p["jeton"])
    cf, cp = _claimed(p, "free"), _claimed(p, "premium")
    tiers = []
    for t in range(1, gecis.TIERS + 1):
        r = gecis.tier_rewards(month, t)
        tiers.append({"tier": t, "reached": t <= tier,
                      "free": {**_reward_view(r["free"]), "claimed": t in cf},
                      "premium": {**_reward_view(r["premium"]), "claimed": t in cp}})
    today = day_key()
    used = p["day_jeton"] if p["day"] == today else 0
    return {"season": p["season"], "title": season_title(p["season"]), "ends_in": max(0, int(season_end() - now())),
            "jeton": p["jeton"], "tier": tier, "tiers_total": gecis.TIERS, "jeton_per_tier": gecis.JETON_PER_TIER,
            "into_tier": 0 if tier >= gecis.TIERS else p["jeton"] % gecis.JETON_PER_TIER, "premium": bool(p["premium"]),
            "premium_cost": gecis.PREMIUM_COST, "gold": u["gold"], "daily_jeton_left": max(0, gecis.DAILY_JETON_CAP - used),
            "daily_jeton_cap": gecis.DAILY_JETON_CAP, "rewards": tiers}


@route("GET", "/api/pass")
def h_pass(c):
    with LOCK:
        _close_seasons()
        return _pass_view(user_by_id(c.user["id"]))


@route("POST", "/api/pass/premium", limit=(20, 600))
def h_pass_premium(c):
    with LOCK:
        u = user_by_id(c.user["id"])
        p = pass_get(u["id"])
        if p["premium"]:
            raise ApiError(409, "Etimoyol Artı zaten açık.", "already_premium")
        if u["gold"] < gecis.PREMIUM_COST:
            raise ApiError(402, f"Yetersiz altın: {gecis.PREMIUM_COST} gerekli, sende {u['gold']} var.", "no_gold")
        db().execute("UPDATE users SET gold=gold-? WHERE id=?", (gecis.PREMIUM_COST, u["id"]))
        db().execute("UPDATE pass_state SET premium=1 WHERE user_id=?", (u["id"],))
        return {"message": "Etimoyol Artı açıldı! Ödüllü yoldaki tüm kademeleri alabilirsin.", "pass": _pass_view(user_by_id(u["id"]))}


def _claim_tier(uid, p, track, tier):
    month = int(p["season"][5:7])
    if tier > pass_tier(p["jeton"]):
        raise ApiError(403, "Bu kademeye henüz ulaşmadın.", "tier_locked")
    if track == "premium" and not p["premium"]:
        raise ApiError(403, "Bu ödül için Etimoyol Artı gerekli.", "need_premium")
    lst = sorted(_claimed(p, track) | {tier})
    db().execute("UPDATE pass_state SET claimed_%s=? WHERE user_id=?" % track, (json.dumps(lst), uid))
    return _grant(uid, gecis.tier_rewards(month, tier)[track])


@route("POST", "/api/pass/claim", limit=(120, 600))
def h_pass_claim(c):
    track, tier = c.body.get("track"), c.body.get("tier")
    if track not in ("free", "premium") or not isinstance(tier, int) or isinstance(tier, bool) or not 1 <= tier <= gecis.TIERS:
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    with LOCK:
        u = user_by_id(c.user["id"])
        p = pass_get(u["id"])
        if tier in _claimed(p, track):
            raise ApiError(409, "Bu ödülü zaten aldın.", "already_claimed")
        msg = _claim_tier(u["id"], p, track, tier)
        return {"message": "Ödül alındı: " + msg, "pass": _pass_view(user_by_id(u["id"]))}


@route("POST", "/api/pass/claim_all", limit=(30, 600))
def h_pass_claim_all(c):
    with LOCK:
        u = user_by_id(c.user["id"])
        p = pass_get(u["id"])
        tier, got = pass_tier(p["jeton"]), []
        for track in ("free", "premium"):
            if track == "premium" and not p["premium"]:
                continue
            for t in range(1, tier + 1):
                p = pass_get(u["id"])
                if t not in _claimed(p, track):
                    got.append(_claim_tier(u["id"], p, track, t))
        if not got:
            raise ApiError(409, "Alınacak ödül yok.", "nothing_to_claim")
        return {"message": "%d ödül alındı." % len(got), "pass": _pass_view(user_by_id(u["id"]))}


def _ach_values(u):
    st = stats_row(u["id"])
    owned, _ = inv_of(u)
    friends = db().execute("SELECT COUNT(*) FROM friendships WHERE status='accepted' AND (a=? OR b=?)", (u["id"], u["id"])).fetchone()[0]
    v = {k: st[k] for k in ("correct_total", "games_total", "best_correct_streak", "best_login_streak", "perfect_games",
                            "purchases", "best_pass_tier", "month_wins", "correct_zor", "best_win_streak")}
    v.update({"wins": u["wins"], "total_score": u["total_score"], "friends": friends,
              "owned_count": sum(len(x) for x in owned.values()) - len(default_owned())})
    return v


def _ach_view(u):
    vals = _ach_values(u)
    claimed = {r["key"] for r in db().execute("SELECT key FROM achievements WHERE user_id=?", (u["id"],)).fetchall()}
    out = []
    for a in gecis.ACHIEVEMENTS:
        val = vals.get(a["stat"], 0)
        out.append({"key": a["key"], "name": a["name"], "desc": a["desc"], "icon": a["icon"], "target": a["target"],
                    "value": min(val, a["target"]), "done": val >= a["target"], "claimed": a["key"] in claimed,
                    "reward": _reward_view(a)})
    return out


def _claim_ach(u, a):
    db().execute("INSERT INTO achievements(user_id,key,claimed) VALUES(?,?,?)", (u["id"], a["key"], now()))
    return _grant(u["id"], a)


@route("GET", "/api/achievements")
def h_achievements(c):
    with LOCK:
        lst = _ach_view(user_by_id(c.user["id"]))
        return {"achievements": lst, "done": sum(1 for a in lst if a["done"]), "total": len(lst)}


@route("POST", "/api/achievements/claim", limit=(120, 600))
def h_achievements_claim(c):
    key = c.need_str("key", 40)
    with LOCK:
        u = user_by_id(c.user["id"])
        vals = _ach_values(u)
        claimed = {r["key"] for r in db().execute("SELECT key FROM achievements WHERE user_id=?", (u["id"],)).fetchall()}
        todo = []
        if key == "hepsi":
            todo = [a for a in gecis.ACHIEVEMENTS if vals.get(a["stat"], 0) >= a["target"] and a["key"] not in claimed]
            if not todo:
                raise ApiError(409, "Alınacak başarım ödülü yok.", "nothing_to_claim")
        else:
            a = gecis.ACH_BY_KEY.get(key)
            if not a:
                raise ApiError(404, "Böyle bir başarım yok.", "no_achievement")
            if a["key"] in claimed:
                raise ApiError(409, "Bu ödülü zaten aldın.", "already_claimed")
            if vals.get(a["stat"], 0) < a["target"]:
                raise ApiError(403, "Bu başarım henüz tamamlanmadı.", "not_done")
            todo = [a]
        msgs = [_claim_ach(u, a) for a in todo]
        u2 = user_by_id(u["id"])
        return {"message": "Başarım ödülü: " + "; ".join(m for m in msgs if m), "count": len(todo), "user": public_user(u2, True),
                "achievements": _ach_view(u2)}


def gorev_ilerlet(uid, stat, n, en_yuksek=False):
    """Bugünün görev sayacını artırır (en_yuksek=True ise yalnızca büyükse yazar)."""
    if n <= 0:
        return
    gun = day_key()
    db().execute("INSERT OR IGNORE INTO daily_progress(user_id,day,stat,value) VALUES(?,?,?,0)", (uid, gun, stat))
    if en_yuksek:
        db().execute("UPDATE daily_progress SET value=MAX(value,?) WHERE user_id=? AND day=? AND stat=?", (n, uid, gun, stat))
    else:
        db().execute("UPDATE daily_progress SET value=value+? WHERE user_id=? AND day=? AND stat=?", (n, uid, gun, stat))


def _gorev_gorunumu(uid):
    gun = day_key()
    ilerleme = {r["stat"]: r["value"] for r in db().execute("SELECT stat,value FROM daily_progress WHERE user_id=? AND day=?", (uid, gun)).fetchall()}
    alinan = {r["key"] for r in db().execute("SELECT key FROM daily_claims WHERE user_id=? AND day=?", (uid, gun)).fetchall()}
    liste = []
    for g in gecis.bugunun_gorevleri(gun):
        v = ilerleme.get(g["stat"], 0)
        liste.append({"key": g["key"], "name": g["name"], "desc": g["desc"], "target": g["target"], "value": min(v, g["target"]),
                      "done": v >= g["target"], "claimed": g["key"] in alinan, "gold": g["gold"], "jeton": g["jeton"]})
    hepsi = all(x["done"] for x in liste)
    return {"day": gun, "quests": liste, "chest": {"gold": gecis.GOREV_SANDIK["gold"], "jeton": gecis.GOREV_SANDIK["jeton"],
            "ready": hepsi and all(x["claimed"] for x in liste), "claimed": "sandik" in alinan},
            "done": sum(1 for x in liste if x["done"]), "total": len(liste)}


@route("GET", "/api/quests")
def h_quests(c):
    with LOCK:
        return _gorev_gorunumu(c.user["id"])


@route("POST", "/api/quests/claim", limit=(60, 600))
def h_quests_claim(c):
    key = c.need_str("key", 40)
    with LOCK:
        uid = c.user["id"]
        gun = day_key()
        gv = _gorev_gorunumu(uid)
        if key == "sandik":
            if gv["chest"]["claimed"]:
                raise ApiError(409, "Günün sandığını zaten açtın.", "already_claimed")
            if not gv["chest"]["ready"]:
                raise ApiError(403, "Önce üç görevin ödülünü de al.", "not_done")
            ode = gecis.GOREV_SANDIK
        else:
            q = next((x for x in gv["quests"] if x["key"] == key), None)
            if not q:
                raise ApiError(404, "Bu görev bugünün görevleri arasında değil.", "no_quest")
            if q["claimed"]:
                raise ApiError(409, "Bu görevin ödülünü zaten aldın.", "already_claimed")
            if not q["done"]:
                raise ApiError(403, "Bu görev henüz tamamlanmadı.", "not_done")
            ode = {"gold": q["gold"], "jeton": q["jeton"]}
        db().execute("INSERT INTO daily_claims(user_id,day,key) VALUES(?,?,?)", (uid, gun, key))
        msg = _grant(uid, ode)
        u2 = user_by_id(uid)
        return {"message": "Ödül: " + msg, "user": public_user(u2, True), **_gorev_gorunumu(uid)}


def _streak_view(u):
    st = stats_row(u["id"])
    today, yest = day_key(), day_key(now() - 86400)
    last = st["last_claim_day"]
    claimed_today = last == today
    eff = st["login_streak"] if last in (today, yest) else 0
    idx = ((eff - 1) % 7) if claimed_today else (eff % 7)
    cycle = []
    for d in range(7):
        state = "claimed" if (d < idx or (claimed_today and d == idx)) else ("today" if d == idx else "future")
        cycle.append({"day": d + 1, "gold": gecis.DAILY_GOLD[d], "jeton": gecis.JETON_DAILY + gecis.DAILY_JETON_BONUS[d], "state": state})
    ms = [{"days": d, "reward": {**_reward_view(r)}, "reached": st["best_login_streak"] >= d} for d, r in sorted(gecis.STREAK_MILESTONES.items())]
    return {"today": today, "claimed_today": claimed_today, "login_streak": eff, "best_login_streak": st["best_login_streak"],
            "cycle": cycle, "milestones": ms, "best_correct_streak": st["best_correct_streak"],
            "win_streak": st["win_streak"], "best_win_streak": st["best_win_streak"]}


@route("GET", "/api/streaks")
def h_streaks(c):
    with LOCK:
        return _streak_view(user_by_id(c.user["id"]))


@route("POST", "/api/streaks/claim", limit=(30, 600))
def h_streaks_claim(c):
    with LOCK:
        u = user_by_id(c.user["id"])
        st = stats_row(u["id"])
        today, yest = day_key(), day_key(now() - 86400)
        if st["last_claim_day"] == today:
            raise ApiError(409, "Bugünkü ödülü zaten aldın. Yarın tekrar gel!", "already_claimed")
        streak = st["login_streak"] + 1 if st["last_claim_day"] == yest else 1
        d = (streak - 1) % 7
        reward = {"gold": gecis.DAILY_GOLD[d], "jeton": gecis.JETON_DAILY + gecis.DAILY_JETON_BONUS[d]}
        db().execute("UPDATE user_stats SET login_streak=?, best_login_streak=MAX(best_login_streak,?), last_claim_day=? WHERE user_id=?",
                     (streak, streak, today, u["id"]))
        msg = _grant(u["id"], reward)
        bonus = gecis.STREAK_MILESTONES.get(streak)
        if bonus:
            msg += " + %d. gün bonusu: %s" % (streak, _grant(u["id"], bonus))
        return {"message": "%d. gün serisi! %s" % (streak, msg), "streaks": _streak_view(user_by_id(u["id"])),
                "user": public_user(user_by_id(u["id"]), True)}


@route("GET", "/api/etimozeka/durum")
def h_etimozeka_status(c):
    return {"enabled": etimozeka.AI_ENABLED, "model_ready": etimozeka.model_ready(), "model": etimozeka.AI_MODEL}


@route("POST", "/api/etimozeka", limit=(15, 60))
def h_etimozeka(c):
    """Yalnızca etimoloji ve site soruları yanıtlanır; model çağrısı sırasında kilit tutulmaz."""
    q = c.need_str("message", 1000)
    if not etimozeka.clean(q):
        raise ApiError(400, "Bir soru yaz.", "bad_request")
    r = etimozeka.answer(q)
    olay("olay", "Etimozeka sorusu (%s, %d karakter)" % (r["source"], len(q)))
    return r


@route("GET", "/api/season")
def h_season(c):
    with LOCK:
        _close_seasons()
        sk = season_key()
        top = db().execute("SELECT u.username, s.score FROM season_scores s JOIN users u ON u.id=s.user_id WHERE s.season=? AND s.score>0 "
                           "ORDER BY s.score DESC, s.updated ASC, s.user_id ASC LIMIT 10", (sk,)).fetchall()
        mine = db().execute("SELECT score FROM season_scores WHERE season=? AND user_id=?", (sk, c.user["id"])).fetchone()
        my_score = mine["score"] if mine else 0
        my_rank = (db().execute("SELECT COUNT(*) FROM season_scores WHERE season=? AND score>?", (sk, my_score)).fetchone()[0] + 1) if my_score else None
        winners = db().execute("SELECT season, username, score, gold FROM season_winners WHERE user_id IS NOT NULL ORDER BY season DESC LIMIT 12").fetchall()
        return {"season": sk, "title": season_title(sk), "ends_in": max(0, int(season_end() - now())), "prize_gold": gecis.MONTHLY_WINNER_GOLD,
                "top": [{"rank": i + 1, "username": r["username"], "score": r["score"]} for i, r in enumerate(top)],
                "my_score": my_score, "my_rank": my_rank, "winners": [dict(w) for w in winners]}


def claimable_count(u):
    """Rozet için: alınmayı bekleyen ödül sayısı (günlük + Etimoyol + başarımlar)."""
    n = 0
    st = stats_row(u["id"])
    if st["last_claim_day"] != day_key():
        n += 1
    p = pass_get(u["id"])
    tier = pass_tier(p["jeton"])
    n += tier - len([t for t in _claimed(p, "free") if t <= tier])
    if p["premium"]:
        n += tier - len([t for t in _claimed(p, "premium") if t <= tier])
    n += sum(1 for a in _ach_view(u) if a["done"] and not a["claimed"])
    return n


@route("POST", "/api/admin/pass", auth="admin", limit=(120, 600))
def h_admin_pass(c):
    _need_admin(c)
    u = _admin_target(c)
    with LOCK:
        jeton = c.body.get("jeton", 0)
        if not isinstance(jeton, int) or isinstance(jeton, bool) or abs(jeton) > 100000:
            raise ApiError(400, "Jeton sayısı geçersiz.", "bad_request")
        p = pass_get(u["id"])
        nj = max(0, min(gecis.TIERS * gecis.JETON_PER_TIER, p["jeton"] + jeton))
        prem = p["premium"] if c.body.get("premium") is None else (1 if c.body.get("premium") else 0)
        db().execute("UPDATE pass_state SET jeton=?, premium=? WHERE user_id=?", (nj, prem, u["id"]))
        stat_max(u["id"], "best_pass_tier", pass_tier(nj))
    _admin_log(c, "Etimoyol: %s jeton %+d > %d, Artı=%d" % (u["username"], jeton, nj, prem))
    return {"ok": True, "message": "%s: %d jeton, Artı yol %s" % (u["username"], nj, "açık" if prem else "kapalı")}


def _pair(x, y):
    return (x, y) if x < y else (y, x)


def _friendship(x, y):
    a, b = _pair(x, y)
    return db().execute("SELECT * FROM friendships WHERE a=? AND b=?", (a, b)).fetchone()


def _target_user(c):
    name = c.body.get("username")
    if not isinstance(name, str) or not name or len(name) > 60:
        raise ApiError(400, "Kullanıcı adı gir.", "bad_request")
    other = user_by_name(" ".join(name.split()))
    if not other:
        raise ApiError(404, "Böyle bir oyuncu bulunamadı.", "no_user")
    if other["id"] == c.user["id"]:
        raise ApiError(400, "Kendini arkadaş ekleyemezsin.", "self")
    return other


def _friend_entry(u):
    return {"username": u["username"], "total_score": u["total_score"], "title": rank_info(u["total_score"])[0],
            "online": now() - u["last_seen"] < 90, "wins": u["wins"], "losses": u["losses"]}


@route("GET", "/api/friends")
def h_friends(c):
    me = c.user["id"]
    with LOCK:
        rows = db().execute("SELECT * FROM friendships WHERE a=? OR b=?", (me, me)).fetchall()
        friends, incoming, outgoing = [], [], []
        for r in rows:
            other = user_by_id(r["b"] if r["a"] == me else r["a"])
            if not other:
                continue
            e = _friend_entry(other)
            if r["status"] == "accepted":
                friends.append(e)
            elif r["requester"] == me:
                outgoing.append(e)
            else:
                incoming.append(e)
        friends.sort(key=lambda e: (not e["online"], tr_lower(e["username"])))
        return {"friends": friends, "incoming": incoming, "outgoing": outgoing}


@route("POST", "/api/friends/request", limit=(40, 600))
def h_friend_request(c):
    other = _target_user(c)
    me = c.user["id"]
    with LOCK:
        fr = _friendship(me, other["id"])
        if fr:
            if fr["status"] == "accepted":
                raise ApiError(409, "Zaten arkadaşsınız.", "already_friends")
            if fr["requester"] == me:
                raise ApiError(409, "İstek zaten gönderilmiş.", "already_sent")
            db().execute("UPDATE friendships SET status='accepted' WHERE a=? AND b=?", _pair(me, other["id"]))
            return {"status": "accepted", "message": f"{other['username']} ile arkadaş oldunuz!"}
        n = db().execute("SELECT COUNT(*) FROM friendships WHERE requester=? AND status='pending'", (me,)).fetchone()[0]
        if n >= MAX_PENDING:
            raise ApiError(429, "Çok fazla bekleyen isteğin var.", "too_many")
        a, b = _pair(me, other["id"])
        db().execute("INSERT INTO friendships(a,b,requester,status,created) VALUES(?,?,?,'pending',?)", (a, b, me, now()))
        return {"status": "pending", "message": f"{other['username']} adlı oyuncuya istek gönderildi."}


@route("POST", "/api/friends/accept", limit=(60, 600))
def h_friend_accept(c):
    other = _target_user(c)
    me = c.user["id"]
    with LOCK:
        fr = _friendship(me, other["id"])
        if not fr or fr["status"] != "pending" or fr["requester"] == me:
            raise ApiError(404, "Bu oyuncudan bekleyen istek yok.", "no_request")
        n = db().execute("SELECT COUNT(*) FROM friendships WHERE status='accepted' AND (a=? OR b=?)", (me, me)).fetchone()[0]
        if n >= MAX_FRIENDS:
            raise ApiError(409, "Arkadaş listesi dolu.", "too_many")
        db().execute("UPDATE friendships SET status='accepted' WHERE a=? AND b=?", _pair(me, other["id"]))
        return {"message": f"{other['username']} ile arkadaş oldunuz!"}


@route("POST", "/api/friends/decline", limit=(60, 600))
def h_friend_decline(c):
    other = _target_user(c)
    me = c.user["id"]
    with LOCK:
        fr = _friendship(me, other["id"])
        if not fr or fr["status"] != "pending":
            raise ApiError(404, "Bu oyuncudan bekleyen istek yok.", "no_request")
        db().execute("DELETE FROM friendships WHERE a=? AND b=?", _pair(me, other["id"]))
        return {"message": "İstek kaldırıldı."}


@route("POST", "/api/friends/remove", limit=(60, 600))
def h_friend_remove(c):
    other = _target_user(c)
    with LOCK:
        db().execute("DELETE FROM friendships WHERE a=? AND b=?", _pair(c.user["id"], other["id"]))
        return {"message": "Arkadaşlıktan çıkarıldı."}


def _side(d, uid):
    return "a" if d["a_id"] == uid else "b"


def _duel_for(c, duel_id):
    if not isinstance(duel_id, int) or isinstance(duel_id, bool) or not (0 < duel_id < 2 ** 62):
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    d = db().execute("SELECT * FROM duels WHERE id=?", (duel_id,)).fetchone()
    if not d or c.user["id"] not in (d["a_id"], d["b_id"]):
        raise ApiError(404, "Kapışma bulunamadı.", "no_duel")
    return d


def _finish_duel(d, winner_side, reason=None):
    """winner_side: 'a' | 'b' | None (berabere). Altın ve istatistikleri işler."""
    t = now()
    a, b = d["a_id"], d["b_id"]
    played = len(json.loads(d["log"]))
    enough = played >= min(MIN_ROUNDS_FOR_REWARD, DUEL_ROUNDS)

    def reward(uid, kind):
        cnt = db().execute(
            "SELECT COUNT(*) FROM duels WHERE finished>? AND status='finished' AND ((a_id=? AND reward_a>0) OR (b_id=? AND reward_b>0))",
            (t - 86400, uid, uid)).fetchone()[0]
        return DUEL_GOLD[kind] if cnt < DUEL_REWARD_PER_DAY else 0

    if reason == "abandoned":
        kinds = {a: None, b: None}
    elif winner_side is None:
        kinds = {a: "draw", b: "draw"}
    elif winner_side == "a":
        kinds = {a: "win", b: "lose"}
    else:
        kinds = {a: "lose", b: "win"}
    if reason == "forfeit" and not enough:
        for uid in (a, b):
            if kinds[uid] == "win":
                kinds[uid] = None
    gold = {a: 0, b: 0}
    for uid, kind in kinds.items():
        if kind is None:
            continue
        if reason == "forfeit" and (kind == "lose" or not enough):
            continue
        gold[uid] = reward(uid, kind)
    winner_id = a if winner_side == "a" else b if winner_side == "b" else None
    db().execute("UPDATE duels SET status='finished', finished=?, winner=?, reward_a=?, reward_b=? WHERE id=?",
                 (t, winner_id, gold[a], gold[b], d["id"]))
    for uid, kind in kinds.items():
        if kind is None:
            continue
        col = {"win": "wins", "lose": "losses", "draw": "draws"}[kind]
        db().execute(f"UPDATE users SET {col}={col}+1, gold=gold+? WHERE id=?", (gold[uid], uid))
        _after_duel(uid, kind)


def _tick(d):
    """Zamana bağlı durum geçişlerini uygular (süre bitti, sıradaki tur, çekilme...)."""
    for _ in range(DUEL_ROUNDS * 3 + 5):
        t = now()
        if d["status"] == "pending":
            if t - d["created"] > INVITE_TTL:
                db().execute("UPDATE duels SET status='expired' WHERE id=?", (d["id"],))
            return db().execute("SELECT * FROM duels WHERE id=?", (d["id"],)).fetchone()
        if d["status"] != "active":
            return d
        # çekilme: bir tarafın haber vermemesi
        stale_a = t - d["seen_a"] > FORFEIT_SECONDS
        stale_b = t - d["seen_b"] > FORFEIT_SECONDS
        if stale_a and stale_b:
            _finish_duel(d, None, "abandoned")
        elif stale_a:
            _finish_duel(d, "b", "forfeit")
        elif stale_b:
            _finish_duel(d, "a", "forfeit")
        else:
            changed = False
            if d["round_ended"] is None and t >= d["round_started"] + ROUND_SECONDS:
                log = json.loads(d["log"])
                steps = WORDS[d["level"]][json.loads(d["words"])[d["round"]]]
                log.append({"answer": steps[-1], "winner": None})
                db().execute("UPDATE duels SET round_ended=?, log=? WHERE id=?",
                             (d["round_started"] + ROUND_SECONDS, json.dumps(log), d["id"]))
                changed = True
            else:
                ended = d["round_ended"]
                if ended is not None and t >= ended + BETWEEN_SECONDS:
                    if d["round"] + 1 >= DUEL_ROUNDS:
                        w = "a" if d["score_a"] > d["score_b"] else "b" if d["score_b"] > d["score_a"] else None
                        _finish_duel(d, w)
                    else:
                        db().execute("UPDATE duels SET round=round+1, round_started=?, round_ended=NULL, lock_a=0, lock_b=0 WHERE id=?",
                                     (ended + BETWEEN_SECONDS, d["id"]))
                        changed = True
                    if not changed:
                        d = db().execute("SELECT * FROM duels WHERE id=?", (d["id"],)).fetchone()
                        continue
            if not changed:
                return d
        d = db().execute("SELECT * FROM duels WHERE id=?", (d["id"],)).fetchone()
        if d["status"] != "active":
            return d
    return d


def _duel_view(d, uid):
    t = now()
    me = _side(d, uid)
    opp = "b" if me == "a" else "a"
    opp_id = d["b_id"] if me == "a" else d["a_id"]
    opp_user = user_by_id(opp_id)
    view = {"id": d["id"], "status": d["status"], "level": d["level"], "total": DUEL_ROUNDS,
            "round": d["round"] + 1, "me": user_by_id(uid)["username"],
            "opponent": opp_user["username"] if opp_user else "?",
            "my_score": d[f"score_{me}"], "opp_score": d[f"score_{opp}"], "server_time": t,
            "log": json.loads(d["log"])}
    if d["status"] == "pending":
        view["phase"] = "pending"
        view["invited_by_me"] = (me == "a")
        view["expires_in"] = max(0.0, INVITE_TTL - (t - d["created"]))
    elif d["status"] == "active":
        if t < d["round_started"]:
            view["phase"] = "countdown"
            view["starts_in"] = d["round_started"] - t
        elif d["round_ended"] is None:
            view["phase"] = "round"
            idx = json.loads(d["words"])[d["round"]]
            view["word"] = {"id": idx + 1, "shown": WORDS[d["level"]][idx][:1]}
            view["time_left"] = max(0.0, ROUND_SECONDS - (t - d["round_started"]))
            view["locked_for"] = max(0.0, d[f"lock_{me}"] - t)
        else:
            view["phase"] = "between"
            view["next_in"] = max(0.0, d["round_ended"] + BETWEEN_SECONDS - t)
            last = view["log"][-1] if view["log"] else {}
            view["last"] = {"answer": last.get("answer"),
                            "winner": ("me" if last.get("winner") == me else "opp" if last.get("winner") == opp else None)}
    else:
        view["phase"] = d["status"]
        if d["status"] == "finished":
            view["result"] = ("draw" if d["winner"] is None else "win" if d["winner"] == uid else "lose")
            view["gold"] = d[f"reward_{me}"]
    return view


def _load_duel(c, duel_id, touch=True):
    """Kapışmayı yükler, 'görüldü' damgasını yazar ve zaman geçişlerini uygular."""
    d = _duel_for(c, duel_id)
    if touch and d["status"] == "active":
        db().execute(f"UPDATE duels SET seen_{_side(d, c.user['id'])}=? WHERE id=?", (now(), d["id"]))
        d = db().execute("SELECT * FROM duels WHERE id=?", (d["id"],)).fetchone()
    return _tick(d)


def _has_active_duel(uid):
    return db().execute("SELECT 1 FROM duels WHERE status='active' AND (a_id=? OR b_id=?)", (uid, uid)).fetchone() is not None


@route("POST", "/api/duel/invite", limit=(30, 600))
def h_duel_invite(c):
    other = _target_user(c)
    level = c.body.get("level")
    if level not in LEVELS:
        raise ApiError(400, "Geçersiz seviye.", "bad_level")
    me = c.user["id"]
    with LOCK:
        fr = _friendship(me, other["id"])
        if not fr or fr["status"] != "accepted":
            raise ApiError(403, "Sadece arkadaşlarına meydan okuyabilirsin.", "not_friends")
        if _has_active_duel(me):
            raise ApiError(409, "Devam eden bir kapışman var.", "busy")
        if _has_active_duel(other["id"]):
            raise ApiError(409, f"{other['username']} şu an başka bir kapışmada.", "opp_busy")
        # eski bekleyen davetlerimi iptal et
        db().execute("UPDATE duels SET status='cancelled' WHERE a_id=? AND status='pending'", (me,))
        ids = list(range(len(WORDS[level])))
        words = random.sample(ids, DUEL_ROUNDS)
        t = now()
        cur = db().execute(
            "INSERT INTO duels(a_id,b_id,level,status,created,words,seen_a,seen_b) VALUES(?,?,?,'pending',?,?,?,?)",
            (me, other["id"], level, t, json.dumps(words), t, t))
        return {"duel_id": cur.lastrowid, "message": f"{other['username']} adlı oyuncuya kapışma daveti gönderildi."}


@route("GET", "/api/duels")
def h_duels(c):
    me = c.user["id"]
    with LOCK:
        t = now()
        incoming = []
        for d in db().execute("SELECT * FROM duels WHERE b_id=? AND status='pending' AND created>?", (me, t - INVITE_TTL)).fetchall():
            u = user_by_id(d["a_id"])
            incoming.append({"id": d["id"], "from": u["username"], "level": d["level"],
                             "expires_in": max(0.0, INVITE_TTL - (t - d["created"]))})
        act = db().execute("SELECT id FROM duels WHERE status='active' AND (a_id=? OR b_id=?)", (me, me)).fetchone()
        hist = []
        for d in db().execute("SELECT * FROM duels WHERE status='finished' AND (a_id=? OR b_id=?) ORDER BY finished DESC LIMIT 10", (me, me)).fetchall():
            side = _side(d, me)
            opp = user_by_id(d["b_id"] if side == "a" else d["a_id"])
            hist.append({"opponent": opp["username"] if opp else "?", "level": d["level"],
                         "my_score": d[f"score_{side}"], "opp_score": d["score_b" if side == "a" else "score_a"],
                         "result": "draw" if d["winner"] is None else "win" if d["winner"] == me else "lose"})
        kuyruk = RANDOM_KUYRUK.get(me)
        return {"incoming": incoming, "active": act["id"] if act else None, "history": hist,
                "searching": ({"level": kuyruk[0]} if kuyruk and t - kuyruk[1] <= RANDOM_BEKLEME else None)}


RANDOM_KUYRUK = {}  # kullanıcı_id -> (seviye, zaman); yalnızca bellekte, LOCK altında
RANDOM_BEKLEME = 90.0


def _kuyruk_temizle():
    t = now()
    for uid in [u for u, (_, z) in RANDOM_KUYRUK.items() if t - z > RANDOM_BEKLEME or _has_active_duel(u)]:
        RANDOM_KUYRUK.pop(uid, None)


@route("POST", "/api/duel/random", limit=(40, 600))
def h_duel_random(c):
    """Rastgele rakip: aynı seviyede bekleyen biri varsa hemen eşleşir, yoksa sıraya girer."""
    level = c.body.get("level")
    if level not in LEVELS:
        raise ApiError(400, "Geçersiz seviye.", "bad_level")
    me = c.user["id"]
    with LOCK:
        if _has_active_duel(me):
            raise ApiError(409, "Devam eden bir kapışman var.", "busy")
        _kuyruk_temizle()
        RANDOM_KUYRUK.pop(me, None)
        db().execute("UPDATE duels SET status='cancelled' WHERE a_id=? AND status='pending'", (me,))
        adaylar = [u for u, (lv, _) in RANDOM_KUYRUK.items() if lv == level and u != me]
        if not adaylar:
            RANDOM_KUYRUK[me] = (level, now())
            return {"matched": False, "waiting": True, "level": level, "message": "Rakip aranıyor..."}
        rakip = random.choice(adaylar)
        RANDOM_KUYRUK.pop(rakip, None)
        ids = list(range(len(WORDS[level])))
        words = random.sample(ids, DUEL_ROUNDS)
        t = now()
        cur = db().execute(
            "INSERT INTO duels(a_id,b_id,level,status,created,words,round,round_started,seen_a,seen_b) VALUES(?,?,?,'active',?,?,0,?,?,?)",
            (rakip, me, level, t, json.dumps(words), t + COUNTDOWN_SECONDS, t, t))
        opp = user_by_id(rakip)
        return {"matched": True, "duel_id": cur.lastrowid, "opponent": opp["username"] if opp else "?",
                "message": "Rakip bulundu!"}


@route("POST", "/api/duel/random_cancel", limit=(60, 600))
def h_duel_random_cancel(c):
    with LOCK:
        RANDOM_KUYRUK.pop(c.user["id"], None)
        return {"ok": True}


@route("POST", "/api/duel/accept", limit=(60, 600))
def h_duel_accept(c):
    with LOCK:
        d = _duel_for(c, c.body.get("duel_id"))
        me = c.user["id"]
        d = _tick(d)
        if d["status"] != "pending" or d["b_id"] != me:
            raise ApiError(409, "Bu davet artık geçerli değil.", "invalid_invite")
        if _has_active_duel(me) or _has_active_duel(d["a_id"]):
            raise ApiError(409, "Oyunculardan biri başka bir kapışmada.", "busy")
        t = now()
        db().execute("UPDATE duels SET status='active', round=0, round_started=?, round_ended=NULL, seen_a=?, seen_b=? WHERE id=?",
                     (t + COUNTDOWN_SECONDS, t, t, d["id"]))
        return {"duel_id": d["id"]}


@route("POST", "/api/duel/decline", limit=(60, 600))
def h_duel_decline(c):
    with LOCK:
        d = _duel_for(c, c.body.get("duel_id"))
        if d["status"] != "pending" or d["b_id"] != c.user["id"]:
            raise ApiError(409, "Bu davet artık geçerli değil.", "invalid_invite")
        db().execute("UPDATE duels SET status='declined' WHERE id=?", (d["id"],))
        return {"message": "Davet reddedildi."}


@route("POST", "/api/duel/cancel", limit=(60, 600))
def h_duel_cancel(c):
    with LOCK:
        d = _duel_for(c, c.body.get("duel_id"))
        if d["status"] == "pending" and d["a_id"] == c.user["id"]:
            db().execute("UPDATE duels SET status='cancelled' WHERE id=?", (d["id"],))
            return {"message": "Davet iptal edildi."}
        if d["status"] == "active":
            side = _side(d, c.user["id"])
            _finish_duel(d, "b" if side == "a" else "a", "forfeit")
            return {"message": "Kapışmadan çekildin."}
        raise ApiError(409, "İptal edilecek bir şey yok.", "invalid")


@route("GET", "/api/duel/state", limit=(300, 60))
def h_duel_state(c):
    try:
        duel_id = int(c.query.get("duel_id", ["x"])[0])
    except (ValueError, TypeError):
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    with LOCK:
        d = _load_duel(c, duel_id)
        return _duel_view(d, c.user["id"])


@route("POST", "/api/duel/guess", limit=(200, 60))
def h_duel_guess(c):
    guess = c.body.get("guess")
    if not isinstance(guess, str) or len(guess) > 60:
        raise ApiError(400, "Geçersiz istek.", "bad_request")
    with LOCK:
        d = _load_duel(c, c.body.get("duel_id"))
        me = _side(d, c.user["id"])
        t = now()
        if d["status"] != "active" or t < d["round_started"] or d["round_ended"] is not None:
            return {"result": "late"}
        if t - d["round_started"] < MIN_FIRST_GUESS:
            raise ApiError(429, "Çok hızlı! Biraz bekle.", "too_fast")
        if t < d[f"lock_{me}"]:
            return {"result": "locked", "locked_for": d[f"lock_{me}"] - t}
        guess_lc = tr_lower(guess)
        if not guess_lc:
            return {"result": "empty"}
        steps = WORDS[d["level"]][json.loads(d["words"])[d["round"]]]
        if guess_lc == tr_lower(steps[-1]):
            log = json.loads(d["log"])
            log.append({"answer": steps[-1], "winner": me})
            db().execute(f"UPDATE duels SET score_{me}=score_{me}+1, round_ended=?, log=? WHERE id=?",
                         (t, json.dumps(log), d["id"]))
            return {"result": "correct"}
        db().execute(f"UPDATE duels SET lock_{me}=? WHERE id=?", (t + WRONG_LOCK_SECONDS, d["id"]))
        return {"result": "wrong", "locked_for": WRONG_LOCK_SECONDS}


@route("GET", "/api/health", auth=False)
def h_health(c):
    return {"ok": True, "version": VERSION}


@route("GET", "/api/sources", auth=False)
def h_sources(c):
    return {"sources": SOZLUKLER, "word_count": {k: len(v) for k, v in WORDS.items()},
            "verified_count": len(kelimeler.META),
            "note": "Doğrulanan kelimeler köken dili açısından en az üç kaynakta kontrol edilir; Nişanyan ve Etimoloji Türkçe içerik olarak örtüşebilir."}


SOZLUKLER = [
    "https://sozluk.gov.tr/",
    "https://www.nisanyansozluk.com/",
    "https://www.etimolojiturkce.com/",
    "https://tr.wiktionary.org/",
    "https://en.wiktionary.org/",
]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Etimokart"
    sys_version = ""
    timeout = 10

    def log_message(self, fmt, *args):
        msg = "%s %s" % (self.client_ip(), fmt % args)
        msg = re.sub(r"([?&](?:t|token)=)[^&\s\"]+", r"\1***", msg)
        olay("erisim", msg)
        if os.environ.get("ETIMOKART_QUIET") != "1":
            sys.stderr.write(msg + "\n")

    def _send_file(self, parsed, query):
        """GET /api/download/<dosya>: büyük dosyayı parça parça gönderir (Range destekli). .aab için yönetici bileti şart."""
        name = urllib.parse.unquote(parsed.path[len("/api/download/"):])
        ip = self.client_ip()
        if not LIMITER.allow(("indir", ip), DOWNLOADS_PER_HOUR, 3600):
            raise ApiError(429, "Çok fazla indirme isteği. Biraz sonra tekrar dene.", "rate_limited")
        low = name.lower()
        if "/" in name or "\\" in name or name.startswith("."):
            raise ApiError(404, "Dosya bulunamadı.", "not_found")
        path = os.path.join(DOWNLOAD_DIR, name)
        if not os.path.isfile(path) or os.path.islink(path):
            raise ApiError(404, "Dosya bulunamadı.", "not_found")
        if low.endswith(ADMIN_ONLY_EXT):
            ticket = query.get("t", [""])[0]
            if not _use_ticket(ticket, name):
                olay("yonetici", "Yetkisiz yönetici dosyası isteği: %s (%s)" % (name, ip))
                raise ApiError(403, "Bu dosya yalnızca Yönetici modunda indirilebilir.", "forbidden")
        size = os.path.getsize(path)
        start, end, status = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes=") and "," not in rng:
            a, _, b = rng[6:].partition("-")
            try:
                if a == "":
                    start = max(0, size - int(b))
                else:
                    start = int(a)
                    end = min(size - 1, int(b)) if b else size - 1
            except ValueError:
                start, end = 0, size - 1
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = 206
        ctype = "application/vnd.android.package-archive" if low.endswith(".apk") else "application/octet-stream"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(name))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command == "HEAD":
            return
        if start == 0:
            olay("olay", "İndirme: %s (%s)" % (name, ip))
        self.connection.settimeout(120)
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(256 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def client_ip(self):
        ip = self.client_address[0]
        if TRUST_PROXY and ip in ("127.0.0.1", "::1"):
            fwd = self.headers.get("CF-Connecting-IP") or (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip()
            if fwd:
                return fwd[:64]
        return ip

    def _headers(self, status, length, origin):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if origin and origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
        self.end_headers()

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._headers(status, len(body), self.headers.get("Origin"))
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_OPTIONS(self):
        self._headers(204, 0, self.headers.get("Origin"))

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        """PUT /api/admin/upload?target=<ad>&ticket=<bilet>: ham dosya gövdesini parça parça alır (yalnızca Yönetici modu)."""
        try:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/admin/upload":
                self.close_connection = True
                raise ApiError(404, "Bulunamadı.", "not_found")
            self._receive_upload(urllib.parse.parse_qs(parsed.query))
        except ApiError as e:
            self.close_connection = True
            self._send(e.status, {"error": e.msg, "code": e.code})
        except (BrokenPipeError, ConnectionResetError, TimeoutError, OSError) as e:
            self.close_connection = True
            if not isinstance(e, (BrokenPipeError, ConnectionResetError, TimeoutError)):
                log_error("Yükleme hatası", e)
        except Exception as e:
            self.close_connection = True
            log_error("Yükleme hatası: %s" % self.path, e)
            try:
                self._send(500, {"error": "Sunucu hatası.", "code": "server_error"})
            except Exception:
                pass

    def _receive_upload(self, query):
        ip = self.client_ip()
        authz = self.headers.get("Authorization") or ""
        if not (authz.startswith("Bearer ") and admin_token_ok(authz[7:].strip())):
            raise ApiError(401, "Yönetici modunda değilsin.", "unauthorized")
        if not LIMITER.allow(("yukle", ip), 30, 3600):
            raise ApiError(429, "Çok fazla yükleme. Biraz sonra tekrar dene.", "rate_limited")
        name = _valid_target(query.get("target", [""])[0])
        if not _use_upload_ticket(query.get("ticket", [""])[0], name):
            raise ApiError(403, "Önce yüklemeyi onaylaman gerekiyor (süre dolmuş olabilir).", "confirm_required")
        if self.headers.get("Transfer-Encoding"):
            raise ApiError(411, "Content-Length gerekli.", "length_required")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(400, "Geçersiz istek.", "bad_request")
        if length <= 0:
            raise ApiError(400, "Dosya boş.", "empty")
        if length > MAX_UPLOAD_BYTES:
            raise ApiError(413, "Dosya çok büyük (en çok %d MB)." % (MAX_UPLOAD_BYTES // 1048576), "too_large")
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        if shutil.disk_usage(DOWNLOAD_DIR).free < length + 200 * 1048576:
            raise ApiError(507, "Sunucuda yeterli disk alanı yok.", "no_space")
        final = os.path.join(DOWNLOAD_DIR, name)
        replaced = os.path.isfile(final)
        tmp = os.path.join(DOWNLOAD_DIR, ".yukleniyor-" + secrets.token_hex(6))
        self.connection.settimeout(120)
        try:
            with open(tmp, "wb") as f:
                left = length
                while left > 0:
                    chunk = self.rfile.read(min(256 * 1024, left))
                    if not chunk:
                        raise ConnectionResetError("yükleme yarıda kesildi")
                    f.write(chunk)
                    left -= len(chunk)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, 0o644)
            os.replace(tmp, final)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        olay("yonetici", "Dosya %s: %s (%d bayt) (%s)" % ("DEĞİŞTİRİLDİ" if replaced else "yüklendi", name, length, ip))
        self._send(200, {"ok": True, "name": name, "size": length, "replaced": replaced,
                         "message": "%s %s." % (name, "değiştirildi" if replaced else "yüklendi")})

    def _read_body(self, method):
        """Gövdeyi HER ZAMAN, başka bir şey yapmadan önce okur: okunmamış gövde keep-alive bağlantısını bozardı."""
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            raise ApiError(411, "Content-Length gerekli.", "length_required")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self.close_connection = True
            raise ApiError(400, "Geçersiz istek.", "bad_request")
        if length < 0 or length > MAX_BODY:
            self.close_connection = True
            raise ApiError(413, "İstek çok büyük.", "too_large")
        if method != "POST" and length:
            self.close_connection = True
        return self.rfile.read(length) if length else b""

    def _handle(self, method):
        try:
            ip = self.client_ip()
            raw = self._read_body(method)
            if not LIMITER.allow(("all", ip), 1500, 60):
                raise ApiError(429, "Çok fazla istek. Biraz yavaşla.", "rate_limited")
            parsed = urllib.parse.urlparse(self.path)
            if method == "GET" and parsed.path.startswith("/api/download/"):
                self._send_file(parsed, urllib.parse.parse_qs(parsed.query))
                return
            entry = ROUTES.get((method, parsed.path))
            if not entry:
                raise ApiError(404, "Bulunamadı.", "not_found")
            fn, auth, limit = entry
            if limit and not LIMITER.allow((parsed.path, ip), limit[0], limit[1]):
                raise ApiError(429, "Çok fazla istek. Biraz sonra tekrar dene.", "rate_limited")

            body = {}
            if method == "POST" and raw:
                try:
                    body = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    raise ApiError(400, "Geçersiz JSON.", "bad_json")
                if not isinstance(body, dict):
                    raise ApiError(400, "Geçersiz istek.", "bad_request")
            token = ""
            authz = self.headers.get("Authorization") or ""
            if authz.startswith("Bearer "):
                token = authz[7:].strip()
            ctx = Ctx(method, parsed.path, urllib.parse.parse_qs(parsed.query), body, ip, token)

            if auth == "admin" and admin_token_ok(token):
                ctx.admin = True
            elif auth:
                if not token or len(token) > 100:
                    raise ApiError(401, "Giriş yapman gerekiyor.", "unauthorized")
                with LOCK:
                    row = db().execute(
                        "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?",
                        (sha256(token), now())).fetchone()
                    if not row or row["banned"]:
                        raise ApiError(401, "Oturumun süresi doldu, tekrar giriş yap.", "unauthorized")
                    if now() - row["last_seen"] > 20:
                        db().execute("UPDATE users SET last_seen=? WHERE id=?", (now(), row["id"]))
                    db().execute("UPDATE sessions SET expires=? WHERE token_hash=?",
                                 (now() + TOKEN_DAYS * 86400, sha256(token)))
                ctx.user = row
                if auth == "admin":
                    ctx.admin = is_admin(row)
            self._send(200, fn(ctx))
        except ApiError as e:
            self._send(e.status, {"error": e.msg, "code": e.code})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as e:
            log_error("İstek hatası: %s %s" % (method, self.path), e)
            try:
                self._send(500, {"error": "Sunucu hatası.", "code": "server_error"})
            except Exception:
                pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def cleanup_once():
    with LOCK:
        t = now()
        db().execute("DELETE FROM sessions WHERE expires<?", (t,))
        _close_seasons()
        db().execute("DELETE FROM games WHERE status='finished' AND finished_at>0 AND finished_at<?", (t - 7 * 86400,))
        db().execute("DELETE FROM duels WHERE status IN ('declined','expired','cancelled') AND created<?", (t - 86400,))
        for g in db().execute("SELECT * FROM games WHERE status='active' AND last_action<?", (t - GAME_IDLE_SECONDS,)).fetchall():
            _finish_game(g, "Oyun zaman aşımına uğradı.")


def cleanup_loop():
    """Süresi dolan oturumları, eski oyunları/kapışmaları temizler; boşta kalan oyunları bitirir."""
    while True:
        time.sleep(3600)
        try:
            cleanup_once()
        except Exception as e:
            log_error("Temizlik hatası", e)


def make_server(host=HOST, port=PORT):
    db()
    return Server((host, port), Handler)


def main():
    srv = make_server()
    threading.Thread(target=cleanup_loop, daemon=True).start()
    print(f"Etimokart sunucusu {HOST}:{PORT} adresinde çalışıyor (veritabanı: {DB_PATH})", flush=True)
    try:
        etimozeka.warm_async()
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
