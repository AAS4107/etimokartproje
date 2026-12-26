#!/usr/bin/env python3
import base64, gzip, json, os, sqlite3, sys, time, urllib.error, urllib.parse, urllib.request

def load_env(path):
    try:
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    except OSError:
        pass

def basliklar(key):
    h = {"apikey": key, "Content-Type": "application/json"}
    if not key.startswith("sb_"):
        h["Authorization"] = "Bearer " + key
    return h


def supabase_tani(http_kodu, govde=""):
    g = str(govde)
    if "row-level security" in g or "42501" in g or "permission denied" in g.lower():
        return "Yazma izni yok: Supabase > SQL Editor'de tools/supabase_yedek.sql dosyasının TAMAMINI (politika bölümü dahil) çalıştır."
    if http_kodu in (401, 403) or "Invalid JWT" in g or "Invalid API key" in g:
        return "Anahtar geçersiz: Supabase > Project Settings > API Keys'ten anahtarı Copy düğmesiyle kopyala (secret: sb_secret_..., ya da publishable); başında/sonunda boşluk olmasın."
    if http_kodu == 404 or "PGRST205" in g or "does not exist" in g or "Could not find the table" in g:
        return "`yedekler` tablosu yok: Supabase > SQL Editor'de tools/supabase_yedek.sql dosyasının içeriğini çalıştır."
    if http_kodu == 413:
        return "Yedek çok büyük, Supabase kabul etmedi."
    if http_kodu >= 500:
        return "Supabase şu an yanıt vermiyor (sunucu hatası); biraz sonra tekrar dene."
    return "Beklenmeyen yanıt."


def yalniz_ekleme_modu(key):
    return key.startswith("sb_publishable_")


def test_istegi(url, key):
    if yalniz_ekleme_modu(key):
        r = urllib.request.Request(url + "/rest/v1/yedekler", method="POST", headers=dict(basliklar(key), Prefer="return=minimal"),
                                   data=json.dumps({"ad": "baglanti-testi", "boyut": 0, "veri": ""}).encode())
    else:
        r = urllib.request.Request(url + "/rest/v1/yedekler?select=id&limit=1", headers=basliklar(key))
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            resp.read()
            return resp.status, ""
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "replace")


def supabase_test():
    url = os.environ.get("ETIMOKART_SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("ETIMOKART_SUPABASE_SECRET_KEY", "").strip()
    if not url:
        print("EKSİK: ETIMOKART_SUPABASE_URL yazılmamış."); return 2
    if not key:
        print("EKSİK: ETIMOKART_SUPABASE_SECRET_KEY yazılmamış (Supabase > Project Settings > API Keys)."); return 2
    try:
        kod, g = test_istegi(url, key)
    except urllib.error.URLError as e:
        print("BAĞLANTI HATASI: adrese ulaşılamadı (%s). Proje adresini ve internetini kontrol et." % e.reason); return 1
    if kod in (200, 201, 204):
        print("TAMAM: Supabase bağlantısı çalışıyor (%s)." % ("yalnızca-ekleme modu: publishable anahtar" if yalniz_ekleme_modu(key) else "secret anahtar")); return 0
    print("HATA (%d): %s\n   Ayrıntı: %s" % (kod, supabase_tani(kod, g), g)); return 1


def anahtar_sec(adaylar):
    url = os.environ.get("ETIMOKART_SUPABASE_URL", "").strip().rstrip("/")
    for a in [x.strip() for x in adaylar.split(",") if x.strip()]:
        try:
            kod, g = test_istegi(url, a)
        except urllib.error.URLError as e:
            print("BAĞLANTI HATASI: %s" % e.reason, file=sys.stderr); return 2
        if kod != 401 and "Invalid API key" not in g and "Invalid JWT" not in g:
            print(a); return 0
    return 1


def supabase_yukle(out):
    url = os.environ.get("ETIMOKART_SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("ETIMOKART_SUPABASE_SECRET_KEY", "").strip()
    if not url or not key:
        return None
    keep_days = float(os.environ.get("ETIMOKART_SUPABASE_KEEP_DAYS", "2"))
    head = basliklar(key)

    def istek(method, path, body=None, extra=None):
        h = dict(head); h.update(extra or {})
        r = urllib.request.Request(url + "/rest/v1/" + path, method=method, headers=h,
                                   data=json.dumps(body).encode() if body is not None else None)
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.read()

    try:
        with open(out, "rb") as f:
            veri = base64.b64encode(gzip.compress(f.read())).decode()
        if len(veri) > 40 * 1024 * 1024:
            print("Supabase: yedek çok büyük (40 MB üstü), yüklenmedi."); return False
        istek("POST", "yedekler", {"ad": os.path.basename(out), "boyut": os.path.getsize(out), "veri": veri},
              {"Prefer": "return=minimal"})
        if yalniz_ekleme_modu(key):
            print("Supabase'e yüklendi:", os.path.basename(out), "(eski yedekleri Supabase'deki pg_cron işi siler)")
        else:
            sinir = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - keep_days * 86400))
            istek("DELETE", "yedekler?olusturma=lt." + urllib.parse.quote(sinir), extra={"Prefer": "return=minimal"})
            print("Supabase'e yüklendi:", os.path.basename(out), f"(en çok {keep_days:g} gün tutulur)")
        return True
    except urllib.error.HTTPError as e:
        g = e.read()[:300].decode("utf-8", "replace")
        print("Supabase hatası (%d): %s | %s" % (e.code, supabase_tani(e.code, g), g)); return False
    except Exception as e:
        print("Supabase bağlantı hatası:", e); return False


def main():
    if "--env" in sys.argv:
        load_env(sys.argv[sys.argv.index("--env") + 1])
    if "--supabase-test" in sys.argv:
        return supabase_test()
    if "--anahtar-sec" in sys.argv:
        return anahtar_sec(sys.argv[sys.argv.index("--anahtar-sec") + 1])
    here = os.path.dirname(os.path.abspath(__file__))
    db = os.environ.get("ETIMOKART_DB", os.path.join(here, "data", "etimokart.db"))
    d = os.environ.get("ETIMOKART_BACKUP_DIR", os.path.join(os.path.dirname(db), "backups"))
    max_bytes = int(os.environ.get("ETIMOKART_BACKUP_MAX_MB", "1024")) * 1024 * 1024
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(db):
        print("Veritabanı yok, yedek alınmadı:", db); return 0
    out = os.path.join(d, "etimokart-" + time.strftime("%Y-%m-%d_%H%M") + ".db")
    src = sqlite3.connect(db); dst = sqlite3.connect(out)
    try:
        src.backup(dst)
    except Exception as e:
        dst.close(); src.close()
        try: os.remove(out)
        except OSError: pass
        print("Yedek alınamadı:", e); return 1
    dst.close(); src.close()
    files = sorted(f for f in os.listdir(d) if f.startswith("etimokart-") and f.endswith(".db"))
    total = sum(os.path.getsize(os.path.join(d, f)) for f in files)
    while total > max_bytes and len(files) > 1:
        old = files.pop(0)
        total -= os.path.getsize(os.path.join(d, old))
        os.remove(os.path.join(d, old))
        print("Eski yedek silindi:", old)
    print("Yedek alındı:", out)
    return 1 if supabase_yukle(out) is False else 0

if __name__ == "__main__":
    sys.exit(main())
