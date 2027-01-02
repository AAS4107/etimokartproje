#!/usr/bin/env python3
"""Sözlükleri okuyan yardımcılar."""
import html
import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

UA = "EtimokartKelimeDogrulama/7.0 (+https://etimokart.com.tr; etimokart@gmail.com)"

DILLER = ["Arapça", "Farsça", "Fransızca", "İtalyanca", "Yunanca", "Rusça", "İngilizce", "Almanca", "Moğolca",
          "Ermenice", "Latince", "İspanyolca", "Çince", "Sanskritçe"]
DIL_ESLE = {
    "arapça": "Arapça", "farsça": "Farsça", "fransızca": "Fransızca", "italyanca": "İtalyanca", "i̇talyanca": "İtalyanca",
    "yunanca": "Yunanca", "rumca": "Yunanca", "eski yunanca": "Yunanca", "rusça": "Rusça", "i̇ngilizce": "İngilizce",
    "ingilizce": "İngilizce", "almanca": "Almanca", "moğolca": "Moğolca", "ermenice": "Ermenice", "latince": "Latince",
    "ispanyolca": "İspanyolca", "i̇spanyolca": "İspanyolca", "çince": "Çince", "sanskritçe": "Sanskritçe",
}
KOD = {"ar": "Arapça", "fa": "Farsça", "fr": "Fransızca", "it": "İtalyanca", "el": "Yunanca", "grc": "Yunanca",
       "gkm": "Yunanca", "ru": "Rusça", "en": "İngilizce", "de": "Almanca", "mn": "Moğolca", "xmf": "Gürcüce",
       "hy": "Ermenice", "xcl": "Ermenice", "la": "Latince", "es": "İspanyolca", "zh": "Çince", "sa": "Sanskritçe",
       "ota": "~tr", "tr": "~tr", "otk": "~tr", "oui": "~tr", "trk-pro": "~tr", "tut-pro": "~tr", "chg": "~tr",
       "ae": "Farsça", "pal": "Farsça", "peo": "Farsça", "fro": "Fransızca", "itc-pro": "Latince", "la-lat": "Latince",
       "ml": "Latince", "VL.": "Latince", "VL": "Latince", "pt": "Portekizce", "nl": "Felemenkçe", "sq": "Arnavutça",
       "bg": "Bulgarca", "sr": "Sırpça", "ro": "Romence", "ku": "Kürtçe", "he": "İbranice", "syc": "Süryanice",
       "arc": "Aramice", "akk": "Akadca", "sux": "Sümerce", "hu": "Macarca", "ja": "Japonca", "hbo": "İbranice"}
TURK_KODLARI = ("ota", "tr", "otk", "oui", "trk", "tut", "chg", "ota-", "xqa", "kjh", "ky", "az", "tk", "crh", "uz", "kk", "tt")
TURK_ADLARI = ["Eski Anadolu Türkçesi", "Eski Türkçe", "Orta Türkçe", "Karahanlıca", "Çağatayca", "Kıpçakça", "Osmanlıca", "Türkçe"]
BOZUK = frozenset(
    "zarf küçültmeli dişil eril çoğul ikil tekil anlamındaki kullanılan fiil sıfat isim ad in iyyan dili beyi ek kök "
    "deyişi sözü sözcüğü bileşik mastar ettirgen edilgen bir bu şu aynı eski yeni olan kelime kelimesi biçimi fiili "
    "anlamda anlamlı".split())
KABA = ("kaba", "argo", "hakaret", "küfür", "eskimiş")
TR_HARF = re.compile(r"^[abcçdefgğhıijklmnoöprsştuüvyzâîû]{2,15}$")
TDK_DIL = ("Arapça|Farsça|Fransızca|İtalyanca|İngilizce|Rumca|Yunanca|Almanca|Latince|İspanyolca|Rusça|Ermenice|"
           "Bulgarca|Macarca|Japonca|Sırpça|İbranice|Sanskrit|Çince|Soğdca|Portekizce|Moğolca|Hintçe|Arnavutça|Romence|"
           "Gürcüce|Lehçe|Felemenkçe|Malezyaca|Tibetçe|Keltçe|Türkçe")
LISAN = re.compile(r"^(" + TDK_DIL + r")\d?(?![a-zçğıöşü])\s*(.*)$")


def kod_dil(k):
    k = k.strip()
    if k in KOD:
        return KOD[k]
    ana = k.split("-")[0]
    if ana == "ar":
        return "Arapça"
    if ana in ("fa", "peo", "pal"):
        return "Farsça"
    if ana in ("grc", "gkm", "el"):
        return "Yunanca"
    if ana in ("la", "ml"):
        return "Latince"
    if ana in ("fr", "fro", "frm"):
        return "Fransızca"
    if ana == "it":
        return "İtalyanca"
    if ana in TURK_KODLARI or k.startswith(TURK_KODLARI):
        return "~tr"
    return None


def norm(s):
    return (s or "").strip().lower().replace("i̇", "i")


def kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def iskelet(s):
    s = unicodedata.normalize("NFD", kucuk(s))
    s = "".join(c for c in s if not unicodedata.combining(c) and c not in "ʿʾ'’- .+")
    return s.replace("ı", "i").replace("ŋ", "n").replace("q", "k")


def latin_mi(s):
    if not s or len(s) > 30 or kucuk(s) in BOZUK or not any(c.isalpha() for c in s):
        return False
    return all(c in " -'’ʿʾ+." or unicodedata.combining(c) or unicodedata.category(c) == "Lm"
               or (c.isalpha() and "LATIN" in unicodedata.name(c, "")) for c in s)


def kisalt(metin, boy=110):
    metin = " ".join(str(metin or "").split()).strip(" .;:,")
    if len(metin) <= boy:
        return metin
    return metin[:boy].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


_kilit = {}
_son = {}


def bekle(host, aralik):
    k = _kilit.setdefault(host, threading.Lock())
    with k:
        dt = time.time() - _son.get(host, 0)
        if dt < aralik:
            time.sleep(aralik - dt)
        _son[host] = time.time()


def getir(url, host, aralik, deneme=4, veri=None):
    son = None
    for i in range(deneme):
        bekle(host, aralik)
        try:
            req = urllib.request.Request(url, data=veri, headers={"User-Agent": UA, "Accept": "application/json, text/html;q=0.8"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ""
            son = e
            bekleme = e.headers.get("Retry-After") if e.headers else None
            time.sleep(min(60, int(bekleme)) if bekleme and bekleme.isdigit() else 3 * (i + 1))
        except Exception as e:
            son = e
            time.sleep(3 * (i + 1))
    return "HATA:" + repr(son)


def lisan_coz(lisan):
    m = LISAN.match(lisan.strip())
    if not m:
        return None
    ilk, kalan = m.group(1), m.group(2)
    diller, sozler = [ilk], []
    for i, parca in enumerate(kalan.split("+")):
        parca = parca.strip()
        alt = LISAN.match(parca) if i else None
        if alt:
            diller.append(alt.group(1))
            parca = alt.group(2)
        parca = re.sub(r"\s*\b(?:sözünden|sözcüğünden|sözlerinden|özel adından|adından|kökünden|biçiminden|tescilli)\b.*$", "", parca)
        parca = re.split(r"[,;/(]", parca)[0].strip()
        sozler.append(parca)
    diller = [DIL_ESLE.get(norm(x), x) for x in diller]
    eski = " + ".join(sozler)
    if not all(latin_mi(x) for x in sozler) or (len(sozler) > 1 and diller[0] == "Türkçe"):
        eski = ""
    return {"durum": "var", "dil": diller[0], "diller": sorted(set(diller)), "eski": eski}


def tdk_oku(yol):
    with open(yol, encoding="utf-8") as f:
        veri = json.load(f)
    out = {}
    for m in veri:
        w = re.sub(r"\s*\(\d+\)\s*$", "", str(m.get("madde", "")).strip())
        if str(m.get("ozel_mi")) == "1" or not TR_HARF.match(w) or w in out:
            continue
        anlamlar = m.get("anlamlarListe") or []
        ilk = anlamlar[0] if anlamlar else {}
        etiket = " ".join(str(o.get("tam_adi", "")) for o in ilk.get("ozelliklerListe") or [])
        lisan = str(m.get("lisan") or "").strip()
        kayit = lisan_coz(lisan) if lisan else {"durum": "var", "dil": "Türkçe", "diller": ["Türkçe"], "eski": ""}
        if kayit is None:
            kayit = {"durum": "belirsiz"}
        kayit["anlam"] = kisalt(ilk.get("anlam"))
        kayit["kaba"] = any(y in etiket for y in KABA)
        out[w] = kayit
    return out


def viki_metinleri(wiki, basliklar):
    url = "https://%s.wiktionary.org/w/api.php" % wiki
    out = {}
    hatali = 0
    for i in range(0, len(basliklar), 50):
        grup = basliklar[i:i + 50]
        temel = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                 "format": "json", "formatversion": "2", "titles": "|".join(grup)}
        devam = {}
        while True:
            ham = getir(url, wiki + "wikt", 0.6, 5, urllib.parse.urlencode({**temel, **devam}).encode())
            try:
                veri = json.loads(ham)
                sayfalar = veri["query"]["pages"]
            except (ValueError, KeyError, TypeError):
                hatali += 1
                if hatali <= 3:
                    print(wiki, "viktionary hatasi:", ham[:200], flush=True)
                break
            for s in sayfalar:
                if s.get("missing"):
                    out[s["title"]] = ""
                    continue
                try:
                    out[s["title"]] = s["revisions"][0]["slots"]["main"]["content"]
                except (KeyError, IndexError):
                    pass
            devam = veri.get("continue") or {}
            if not devam:
                break
        if (i // 50) % 40 == 39:
            print(wiki, "viktionary:", i + len(grup), "/", len(basliklar), flush=True)
    return out


def _dil_bolumu(viki, ad):
    m = re.search(r"(?m)^==\s*" + ad + r"\s*==\s*$", viki)
    if not m:
        return None
    b = viki[m.end():]
    s = re.search(r"(?m)^==[^=]", b)
    return b[:s.start()] if s else b


def _koken_bolumu(b, baslik):
    e = re.search(r"(?m)^===+\s*" + baslik + r"[^=\n]*===+\s*$", b)
    if not e:
        return None
    b = b[e.end():]
    s = re.search(r"(?m)^===+[^=]", b)
    return b[:s.start()] if s else b


ATA = re.compile(r"\{\{\s*(?:bor\+?|lbor|slbor|ubor|obor|der\+?|uder|inh\+?|learned borrowing|bor-lite)\s*\|\s*tr\s*\|([^{}]*)\}\}")


def en_coz(viki):
    if viki is None:
        return {"durum": "hata"}
    b = _dil_bolumu(viki, "Turkish")
    if b is None:
        return {"durum": "yok"}
    kaba = bool(re.search(r"\{\{(?:lb|label)\|tr\|[^}]*(vulgar|slang|offensive|derogatory|obsolete)", b))
    b = _koken_bolumu(b, "Etymology")
    if b is None:
        return {"durum": "belirsiz", "kaba": kaba}
    atalar = []
    for m in ATA.finditer(b):
        alan = m.group(1).split("|")
        adli = dict(x.split("=", 1) for x in alan if "=" in x)
        sirali = [x.strip() for x in alan if "=" not in x]
        if not sirali or not sirali[0]:
            continue
        terim = sirali[2] if len(sirali) > 2 and sirali[2] else (sirali[1] if len(sirali) > 1 else "")
        terim = re.sub(r"\[\[|\]\]", "", terim).split("#")[0].strip()
        if terim == "-":
            terim = ""
        tr = (adli.get("tr") or adli.get("ts") or "").strip()
        atalar.append([sirali[0], terim, re.sub(r"\[\[|\]\]", "", tr)])
    dil = None
    for kod, _, _ in atalar:
        x = kod_dil(kod)
        if x != "~tr":
            dil = x or "?" + kod
            break
    if dil is None and atalar:
        dil = "Türkçe"
    if dil is None:
        return {"durum": "belirsiz", "kaba": kaba}
    return {"durum": "var", "dil": dil, "atalar": atalar, "kaba": kaba}


def tr_coz(viki):
    if viki is None:
        return {"durum": "hata"}
    b = _dil_bolumu(viki, "Türkçe")
    if b is None:
        return {"durum": "yok"}
    b = _koken_bolumu(b, "Köken")
    if b is None:
        return {"durum": "belirsiz"}
    kodlar = re.findall(r"\{\{\s*(?:kökenli|devralınan|türetilmiş|alıntı|öğrenilmiş alıntı|bor\+?|inh\+?|der\+?)\s*\|\s*tr\s*\|\s*([A-Za-z-]+)", b)
    for k in kodlar:
        dil = kod_dil(k)
        if dil != "~tr":
            return {"durum": "var", "dil": dil or "?" + k}
    return {"durum": "var", "dil": "Türkçe"} if kodlar else {"durum": "belirsiz"}


def fr_coz(viki):
    if viki is None:
        return {"durum": "hata"}
    m = re.search(r"==\s*\{\{langue\|tr\}\}\s*==", viki)
    if not m:
        return {"durum": "yok"}
    b = re.split(r"\n==\s*\{\{langue\|", viki[m.end():])[0]
    kodlar = re.findall(r"\{\{(?:étyl|emprunt|lien-ancêtre)\|([a-zA-Z-]+)\|tr\b", b)
    for k in kodlar:
        dil = kod_dil(k)
        if dil != "~tr":
            return {"durum": "var", "dil": dil or "?" + k}
    return {"durum": "var", "dil": "Türkçe"} if kodlar else {"durum": "belirsiz"}


def acilim(terimler):
    """Latin harfli olmayan biçimlerin okunuşunu Vikisözlük'e yazdırır."""
    out = {}
    url = "https://en.wiktionary.org/w/api.php"
    for i in range(0, len(terimler), 80):
        grup = terimler[i:i + 80]
        metin = "\n\n".join("@@%d@@ {{m|%s|%s}}" % (n, k, t) for n, (k, t) in enumerate(grup))
        veri = urllib.parse.urlencode({"action": "parse", "contentmodel": "wikitext", "prop": "text", "format": "json",
                                       "formatversion": "2", "disablelimitreport": "1", "text": metin}).encode()
        ham = getir(url, "enwikt", 0.6, 4, veri)
        try:
            sayfa = json.loads(ham)["parse"]["text"]
        except (ValueError, KeyError, TypeError):
            print("acilim hatasi:", ham[:200], flush=True)
            continue
        parcalar = re.split(r"@@(\d+)@@", sayfa)
        for n, parca in zip(parcalar[1::2], parcalar[2::2]):
            m = re.search(r'class="[^"]*\bmention-tr\b[^"]*"[^>]*>(.*?)</span>', parca, re.S)
            if m:
                out[grup[int(n)]] = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    return out


HARF = "a-zA-ZÀ-ɏḀ-ỿʰ-˿̀-ͯ'’*"
ESKI = re.compile(r"(?<![" + HARF + r"-])([" + HARF + r"-]{2,24})"
                  r"(?:\s+[Ͱ-ۿݐ-ݿ]+)*\s*(?:\[[^\]]*\]\s*)?(?:“[^”]*”\s*)?"
                  r"(?:sözcüğünden|fiilinden|deyiminden|biçiminden)")


def eski_bicim(metin, dil):
    i = metin.find(dil)
    if i < 0:
        return ""
    e = ESKI.search(metin, i + len(dil))
    if not e:
        return ""
    soz = e.group(1).strip("-*")
    return soz if latin_mi(soz) else ""


def aciklamadan_dil(sayfa, w):
    m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', sayfa) or re.search(r'<meta\s+content="([^"]*)"\s+name="description"', sayfa)
    if not m:
        return {"durum": "belirsiz"}
    metin = html.unescape(m.group(1))
    bas = re.search(r"<title>(.*?)</title>", sayfa, re.S)
    bas = norm(html.unescape(bas.group(1))) if bas else ""
    if not re.match(r"^" + re.escape(norm(w)) + r"(\b|\s|-|\()", bas):
        return {"durum": "yok"}
    en_erken, dil = 10 ** 9, None
    for ad in DILLER + TURK_ADLARI:
        for mm in re.finditer(re.escape(ad), metin):
            if mm.start() < en_erken or (mm.start() == en_erken and dil and len(ad) > len(dil)):
                en_erken, dil = mm.start(), ad
    if dil is None:
        return {"durum": "belirsiz"}
    ek = eski_bicim(metin, dil)
    if dil in TURK_ADLARI:
        dil = "Türkçe"
    return {"durum": "var", "dil": dil, "eski": ek}


class Site:
    """Tek tek sorulan sözlük; üst üste hata verirse bir süre susar."""

    def __init__(self, adres, host, aralik):
        self.adres, self.host, self.aralik = adres, host, aralik
        self.hata = 0
        self.toplam_hata = 0
        self.ara = 0.0

    def __call__(self, w):
        if time.time() < self.ara:
            return {"durum": "hata"}
        ham = getir(self.adres + urllib.parse.quote(w), self.host, self.aralik, 2)
        if ham.startswith("HATA:"):
            self.hata += 1
            self.toplam_hata += 1
            if self.hata >= 5:
                print(self.host, "art arda hata, 10 dakika ara:", ham[:150], flush=True)
                self.hata, self.ara = 0, time.time() + 600
            return {"durum": "hata"}
        self.hata = 0
        return aciklamadan_dil(ham, w)


nisanyan = Site("https://www.nisanyansozluk.com/kelime/", "nisanyan", 2.0)
etimoloji = Site("https://www.etimolojiturkce.com/kelime/", "etimoloji", 1.2)
