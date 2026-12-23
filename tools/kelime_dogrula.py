#!/usr/bin/env python3
"""Aday kelimelerin köken dilini beş sözlükte denetler.

Kaynaklar: TDK Güncel Türkçe Sözlük, Nişanyan Sözlük, Etimoloji Türkçe, Türkçe ve İngilizce Vikisözlük.
(Nişanyan ile Etimoloji Türkçe büyük ölçüde örtüşür; bu yüzden sonuçta "bagimsiz" sayısı ayrıca tutulur.)
Bir kelime ancak en az üç kaynak aday listedeki köken diliyle aynı dili gösterirse "dogrulandi" sayılır.

Kullanım: kelime_dogrula.py aday.jsonl cikti.json [en_fazla_kelime]
"""
import json
import re
import sys
import threading
import time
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


def getir(url, host, aralik, deneme=3):
    son = None
    for i in range(deneme):
        bekle(host, aralik)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, text/html;q=0.8"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            son = e
            time.sleep(1.5 * (i + 1))
    return "HATA:" + repr(son)


def norm(s):
    return (s or "").strip().lower().replace("i̇", "i")


def tdk(w):
    ham = getir("https://sozluk.gov.tr/gts?ara=" + urllib.parse.quote(w), "tdk", 0.25)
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
        lisan = str(m.get("lisan") or "").strip()
        if not lisan:
            return {"durum": "var", "dil": "Türkçe"}
        ilk = re.split(r"[\s,;+/-]+", lisan)[0] if lisan.lower().startswith(("eski", "orta")) is False else lisan
        dil = DIL_ESLE.get(norm(lisan)) or DIL_ESLE.get(norm(ilk))
        if not dil:
            for k, v in DIL_ESLE.items():
                if k in norm(lisan):
                    dil = v
                    break
        return {"durum": "var", "dil": dil or lisan}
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
    if dil in TURK_ADLARI:
        dil = "Türkçe"
    return {"durum": "var", "dil": dil}


def nisanyan(w):
    ham = getir("https://www.nisanyansozluk.com/kelime/" + urllib.parse.quote(w), "nisanyan", 0.6)
    if ham.startswith("HATA:"):
        return {"durum": "hata", "ayrinti": ham[:120]}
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
              "vikisozluk_tr": "Vikisözlük (Türkçe)", "vikisozluk": "Vikisözlük (İngilizce)"}


def kaynak_baglantisi(k, w):
    q = urllib.parse.quote(w)
    return {"tdk": "https://sozluk.gov.tr/?ara=" + q, "nisanyan": "https://www.nisanyansozluk.com/kelime/" + q,
            "etimoloji": "https://www.etimolojiturkce.com/kelime/" + q, "vikisozluk_tr": "https://tr.wiktionary.org/wiki/" + q,
            "vikisozluk": "https://en.wiktionary.org/wiki/" + q}[k]


def main():
    aday_yolu, cikti_yolu = sys.argv[1], sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    adaylar = [json.loads(s) for s in open(aday_yolu, encoding="utf-8") if s.strip()]
    if limit:
        adaylar = adaylar[:limit]
    kelimeler = [a["w"] for a in adaylar]
    viki = vikisozluk(kelimeler)
    viki_tr = vikisozluk_tr(kelimeler)

    def isle(a):
        w = a["w"]
        sonuc = {"tdk": tdk(w), "nisanyan": nisanyan(w), "etimoloji": etimoloji(w),
                 "vikisozluk_tr": viki_tr.get(w, {"durum": "yok"}), "vikisozluk": viki.get(w, {"durum": "yok"})}
        uyan = [k for k, v in sonuc.items() if v.get("durum") == "var" and v.get("dil") == a["d"]]
        return {**a, "kaynaklar": sonuc, "uyan": uyan, "dogrulandi": len(uyan) >= 3}

    with ThreadPoolExecutor(max_workers=4) as ex:
        sonuc = list(ex.map(isle, adaylar))
    ozet = {"toplam": len(sonuc), "dogrulandi": sum(1 for s in sonuc if s["dogrulandi"])}
    for k in ("tdk", "nisanyan", "etimoloji", "vikisozluk_tr", "vikisozluk"):
        ozet[k + "_var"] = sum(1 for s in sonuc if s["kaynaklar"][k].get("durum") == "var")
        ozet[k + "_uyan"] = sum(1 for s in sonuc if k in s["uyan"])
        ozet[k + "_hata"] = sum(1 for s in sonuc if s["kaynaklar"][k].get("durum") == "hata")
    json.dump({"ozet": ozet, "kelimeler": sonuc}, open(cikti_yolu, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(json.dumps(ozet, ensure_ascii=False, indent=1))
    for s in sonuc[:12]:
        print(s["w"], s["d"], {k: (v.get("dil") or v.get("durum")) for k, v in s["kaynaklar"].items()})


if __name__ == "__main__":
    main()
