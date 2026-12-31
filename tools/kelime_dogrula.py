#!/usr/bin/env python3
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "EtimokartKelimeDogrulama/6.0 (+https://etimokart.com.tr; etimokart@gmail.com)"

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
       "bg": "Bulgarca", "sr": "Sırpça", "ro": "Romence", "ku": "Kürtçe", "he": "İbranice", "syc": "Süryanice"}

TURK_KODLARI = ("ota", "tr", "otk", "oui", "trk", "tut", "chg", "ota-", "xqa", "kjh", "ky", "az", "tk", "crh", "uz", "kk", "tt")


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


_kilit = {}
_son = {}


def bekle(host, aralik):
    k = _kilit.setdefault(host, threading.Lock())
    with k:
        dt = time.time() - _son.get(host, 0)
        if dt < aralik:
            time.sleep(aralik - dt)
        _son[host] = time.time()


def getir(url, host, aralik, deneme=4):
    son = None
    for i in range(deneme):
        bekle(host, aralik)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, text/html;q=0.8"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ""
            son = e
            time.sleep(2.5 * (i + 1))
        except Exception as e:
            son = e
            time.sleep(2.5 * (i + 1))
    return "HATA:" + repr(son)


def norm(s):
    return (s or "").strip().lower().replace("i̇", "i")


TDK_HATA = [0]


def tdk(w):
    if TDK_HATA[0] >= 20:
        print("TDK yanit vermiyor, 10 dakika bekleniyor", flush=True)
        time.sleep(600)
        TDK_HATA[0] = 0
    ham = getir("https://sozluk.gov.tr/gts?ara=" + urllib.parse.quote(w), "tdk", 0.9, 2)
    TDK_HATA[0] = TDK_HATA[0] + 1 if ham.startswith("HATA:") else 0
    if ham.startswith("HATA:"):
        return {"durum": "hata", "ayrinti": ham[:120]}
    try:
        veri = json.loads(ham)
    except ValueError:
        return {"durum": "hata", "ayrinti": "json degil: " + ham[:80]}
    if not isinstance(veri, list) or not veri:
        return {"durum": "yok"}
    for m in veri:
        ad = re.sub(r"\s*\(\d+\)\s*$", "", str(m.get("madde", "")))
        if norm(ad) != norm(w):
            continue
        if str(m.get("ozel_mi")) == "1":
            return {"durum": "yok"}
        etiket = " ".join(str(o.get("tam_adi", "")) for x in m.get("anlamlarListe") or [] for o in x.get("ozelliklerListe") or [])
        anlam = str(((m.get("anlamlarListe") or [{}])[0]).get("anlam") or "").strip()
        ek = {"anlam": anlam, "kaba": any(y in etiket for y in ("kaba", "argo", "hakaret", "küfür"))}
        lisan = str(m.get("lisan") or "").strip()
        if not lisan:
            return {"durum": "var", "dil": "Türkçe", **ek}
        ilk = re.split(r"[\s,;+/-]+", lisan)[0] if lisan.lower().startswith(("eski", "orta")) is False else lisan
        dil = DIL_ESLE.get(norm(lisan)) or DIL_ESLE.get(norm(ilk))
        if not dil:
            for k, v in DIL_ESLE.items():
                if k in norm(lisan):
                    dil = v
                    break
        return {"durum": "var", "dil": dil or lisan, **ek}
    return {"durum": "yok"}


TURK_ADLARI = ["Eski Anadolu Türkçesi", "Eski Türkçe", "Orta Türkçe", "Karahanlıca", "Çağatayca", "Kıpçakça", "Osmanlıca", "Türkçe"]


def aciklamadan_dil(html, w):
    m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html) or re.search(r'<meta\s+content="([^"]*)"\s+name="description"', html)
    if not m:
        return {"durum": "belirsiz"}
    metin = m.group(1)
    bas = re.search(r"<title>(.*?)</title>", html, re.S)
    bas = norm(bas.group(1)) if bas else ""
    if not re.match(r"^" + re.escape(norm(w)) + r"(\b|\s|-|\()", bas):
        return {"durum": "yok"}
    en_erken, dil = 10 ** 9, None
    for ad in DILLER + TURK_ADLARI:
        for mm in re.finditer(re.escape(ad), metin):
            if mm.start() < en_erken or (mm.start() == en_erken and dil and len(ad) > len(dil)):
                en_erken, dil = mm.start(), ad
    if dil is None:
        return {"durum": "belirsiz", "ayrinti": metin[:100]}
    ek = eski_bicim(metin, dil)
    if dil in TURK_ADLARI:
        dil = "Türkçe"
    return {"durum": "var", "dil": dil, "eski": ek}


HARF = "a-zA-ZÀ-ɏḀ-ỿʰ-˿̀-ͯ'’*"
ESKI = re.compile(r"(?<![" + HARF + r"-])([" + HARF + r"-]{2,24})"
                  r"(?:\s+[\u0370-\u06ff\u0750-\u077f]+)*\s*(?:\[[^\]]*\]\s*)?(?:“[^”]*”\s*)?"
                  r"(?:sözcüğünden|fiilinden|deyiminden|biçiminden)")


def eski_bicim(metin, dil):
    i = metin.find(dil)
    if i < 0:
        return ""
    e = ESKI.search(metin, i + len(dil))
    return e.group(1).strip("-*") if e else ""


NISANYAN = {"hata": 0, "ara": 0.0}


def nisanyan(w):
    if time.time() < NISANYAN["ara"]:
        return {"durum": "hata", "ayrinti": "istek siniri, ara verildi"}
    ham = getir("https://www.nisanyansozluk.com/kelime/" + urllib.parse.quote(w), "nisanyan", 1.5, 1)
    if ham.startswith("HATA:"):
        NISANYAN["hata"] += 1
        if NISANYAN["hata"] >= 5:
            NISANYAN.update(hata=0, ara=time.time() + 900)
        return {"durum": "hata", "ayrinti": ham[:120]}
    NISANYAN["hata"] = 0
    return aciklamadan_dil(ham, w)


def etimoloji(w):
    ham = getir("https://www.etimolojiturkce.com/kelime/" + urllib.parse.quote(w), "etimoloji", 0.6)
    if ham.startswith("HATA:"):
        return {"durum": "hata", "ayrinti": ham[:120]}
    return aciklamadan_dil(ham, w)


def vikisozluk_tr(basliklar):
    sonuc = {}
    for i in range(0, len(basliklar), 40):
        grup = basliklar[i:i + 40]
        url = ("https://tr.wiktionary.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main"
               "&format=json&formatversion=2&titles=" + urllib.parse.quote("|".join(grup)))
        ham = getir(url, "wiktr", 0.6)
        try:
            veri = json.loads(ham)
        except ValueError:
            for w in grup:
                sonuc[w] = {"durum": "hata", "ayrinti": ham[:100]}
            continue
        for sayfa in veri.get("query", {}).get("pages", []):
            ad = sayfa.get("title", "")
            try:
                viki = sayfa["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError):
                sonuc[ad] = {"durum": "yok"}
                continue
            sonuc[ad] = _viki_tr_dil(viki)
    return sonuc


def _viki_tr_dil(viki):
    m = re.search(r"(?m)^==\s*Türkçe\s*==\s*$", viki)
    if not m:
        return {"durum": "yok"}
    bolum = viki[m.end():]
    s = re.search(r"(?m)^==[^=]", bolum)
    if s:
        bolum = bolum[:s.start()]
    e = re.search(r"(?m)^===+\s*Köken[^=]*===+\s*$", bolum)
    if not e:
        return {"durum": "belirsiz"}
    bolum = bolum[e.end():]
    s = re.search(r"(?m)^===+[^=]", bolum)
    if s:
        bolum = bolum[:s.start()]
    kodlar = re.findall(r"\{\{\s*(?:kökenli|devralınan|türetilmiş|alıntı|öğrenilmiş alıntı|bor\+?|inh\+?|der\+?)\s*\|\s*tr\s*\|\s*([A-Za-z-]+)", bolum)
    for k in kodlar:
        dil = kod_dil(k)
        if dil and dil != "~tr":
            return {"durum": "var", "dil": dil}
        if dil is None:
            return {"durum": "var", "dil": "?" + k}
    return {"durum": "var", "dil": "Türkçe"} if kodlar else {"durum": "belirsiz"}


def fr_vikisozluk(w):
    ham = getir("https://fr.wiktionary.org/w/index.php?action=raw&title=" + urllib.parse.quote(w), "frwikt", 0.5, 2)
    if ham.startswith("HATA:"):
        return {"durum": "hata", "ayrinti": ham[:120]}
    m = re.search(r"==\s*\{\{langue\|tr\}\}\s*==", ham)
    if not m:
        return {"durum": "yok"}
    bolum = re.split(r"\n==\s*\{\{langue\|", ham[m.end():])[0]
    for kod in re.findall(r"\{\{(?:étyl|emprunt|lien-ancêtre)\|([a-zA-Z-]+)\|tr\b", bolum):
        dil = kod_dil(kod)
        if dil and dil != "~tr":
            return {"durum": "var", "dil": dil}
    return {"durum": "belirsiz"}


def vikisozluk(basliklar):
    sonuc = {}
    for i in range(0, len(basliklar), 40):
        grup = basliklar[i:i + 40]
        url = ("https://en.wiktionary.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main"
               "&format=json&formatversion=2&titles=" + urllib.parse.quote("|".join(grup)))
        ham = getir(url, "wikt", 0.6)
        try:
            veri = json.loads(ham)
        except ValueError:
            for w in grup:
                sonuc[w] = {"durum": "hata", "ayrinti": ham[:100]}
            continue
        for sayfa in veri.get("query", {}).get("pages", []):
            ad = sayfa.get("title", "")
            try:
                viki = sayfa["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError):
                sonuc[ad] = {"durum": "yok"}
                continue
            sonuc[ad] = _viki_dil(viki)
    return sonuc


def _viki_dil(viki):
    m = re.search(r"(?m)^==\s*Turkish\s*==\s*$", viki)
    if not m:
        return {"durum": "yok"}
    bolum = viki[m.end():]
    s = re.search(r"(?m)^==[^=]", bolum)
    if s:
        bolum = bolum[:s.start()]
    e = re.search(r"(?m)^===+\s*Etymology[^=]*===+\s*$", bolum)
    if not e:
        return {"durum": "belirsiz"}
    bolum = bolum[e.end():]
    s = re.search(r"(?m)^===+[^=]", bolum)
    if s:
        bolum = bolum[:s.start()]
    kodlar = re.findall(r"\{\{\s*(?:bor\+?|lbor|der\+?|uder|inh\+?|learned borrowing|calque|clq|bor-lite)\s*\|\s*tr\s*\|\s*([A-Za-z-]+)", bolum)
    if not kodlar:
        kodlar = re.findall(r"\{\{\s*(?:m|l|cog)\s*\|\s*([a-z-]+)\s*\|", bolum)
    for k in kodlar:
        dil = kod_dil(k)
        if dil and dil != "~tr":
            return {"durum": "var", "dil": dil}
        if dil is None:
            return {"durum": "var", "dil": "?" + k}
    return {"durum": "var", "dil": "Türkçe"} if kodlar else {"durum": "belirsiz"}


KAYNAK_ADI = {"tdk": "TDK Güncel Türkçe Sözlük", "nisanyan": "Nişanyan Sözlük", "etimoloji": "Etimoloji Türkçe",
              "vikisozluk_tr": "Vikisözlük (Türkçe)", "vikisozluk": "Vikisözlük (İngilizce)",
              "vikisozluk_fr": "Vikisözlük (Fransızca)"}


def kaynak_baglantisi(k, w):
    q = urllib.parse.quote(w)
    return {"tdk": "https://sozluk.gov.tr/?ara=" + q, "nisanyan": "https://www.nisanyansozluk.com/kelime/" + q,
            "etimoloji": "https://www.etimolojiturkce.com/kelime/" + q, "vikisozluk_tr": "https://tr.wiktionary.org/wiki/" + q,
            "vikisozluk": "https://en.wiktionary.org/wiki/" + q,
            "vikisozluk_fr": "https://fr.wiktionary.org/wiki/" + q}[k]


def dogrula(adaylar):
    kelimeler = [a["w"] for a in adaylar]
    viki = vikisozluk(kelimeler)
    viki_tr = vikisozluk_tr(kelimeler)
    biten = [0]

    def isle(a):
        w = a["w"]
        bos = {"durum": "yok"}
        sonuc = {"tdk": tdk(w), "vikisozluk_tr": viki_tr.get(w, bos), "vikisozluk": viki.get(w, bos)}
        if any(v.get("durum") == "var" for v in sonuc.values()):
            sonuc["nisanyan"] = nisanyan(w)
            sonuc["etimoloji"] = etimoloji(w)
            sonuc["vikisozluk_fr"] = fr_vikisozluk(w)
        dil = a["d"]
        if not dil:
            diller = [v.get("dil") for v in sonuc.values() if v.get("durum") == "var"]
            dil = max(set(diller), key=diller.count) if diller else ""
        uyan = [k for k, v in sonuc.items() if v.get("durum") == "var" and v.get("dil") == dil]
        biten[0] += 1
        if biten[0] % 200 == 0:
            print("doğrulandı:", biten[0], "/", len(adaylar), flush=True)
        return {**a, "d": dil, "kaynaklar": sonuc, "uyan": uyan, "dogrulandi": len(uyan) >= 3}

    with ThreadPoolExecutor(max_workers=6) as ex:
        return list(ex.map(isle, adaylar))


if __name__ == "__main__":
    import kelime_topla
    kelime_topla.main()
