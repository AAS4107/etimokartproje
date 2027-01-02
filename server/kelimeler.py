import json
import os
import unicodedata

YOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kelime_sonuc.json")

KAYNAK_ADI = {
    "tdk": "TDK Güncel Türkçe Sözlük",
    "nisanyan": "Nişanyan Sözlük",
    "etimoloji": "Etimoloji Türkçe",
    "vikisozluk_tr": "Vikisözlük (Türkçe)",
    "vikisozluk": "Vikisözlük (İngilizce)",
    "vikisozluk_fr": "Vikisözlük (Fransızca)",
}
KAYNAK_ADRES = {
    "tdk": "https://sozluk.gov.tr/?ara=%s",
    "nisanyan": "https://www.nisanyansozluk.com/kelime/%s",
    "etimoloji": "https://www.etimolojiturkce.com/kelime/%s",
    "vikisozluk_tr": "https://tr.wiktionary.org/wiki/%s",
    "vikisozluk": "https://en.wiktionary.org/wiki/%s",
    "vikisozluk_fr": "https://fr.wiktionary.org/wiki/%s",
}
GRUP = {"tdk": "a", "nisanyan": "b", "etimoloji": "b", "vikisozluk_tr": "c", "vikisozluk": "c", "vikisozluk_fr": "c"}


def _iskelet(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.replace("ı", "i").replace("ġ", "g").replace("ŋ", "n").replace("q", "k")


def _benzerlik(a, b):
    a, b = _iskelet(a), _iskelet(b)
    if not a or not b:
        return 0.0
    onceki = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, onceki[j] + 1, onceki[j - 1] + (x != y)))
        onceki = cur
    return 1 - onceki[-1] / max(len(a), len(b))


def _tr_lower(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def yukle(yol=YOL):
    zincirler, meta = {"kolay": [], "orta": [], "zor": []}, {}
    if not os.path.isfile(yol):
        return zincirler, meta
    with open(yol, encoding="utf-8") as f:
        kayitlar = json.load(f).get("kelimeler", [])
    ok = [k for k in kayitlar if k.get("dogrulandi") and len(k.get("c", [])) >= 2 and _iskelet(k["c"][0]) != _iskelet(k["c"][-1])]
    skor = sorted(_benzerlik(k["c"][0], k["w"]) for k in ok)
    if not skor:
        return zincirler, meta
    alt, ust = skor[len(skor) // 3], skor[len(skor) * 2 // 3]
    for k in ok:
        s = _benzerlik(k["c"][0], k["w"])
        seviye = k.get("s") or ("zor" if s <= alt else ("orta" if s <= ust else "kolay"))
        zincirler[seviye].append(list(k["c"]))
        w = _tr_lower(k["w"])
        kay = []
        for ad in k.get("uyan", []):
            kay.append({"ad": KAYNAK_ADI.get(ad, ad), "url": KAYNAK_ADRES.get(ad, "%s") % k["w"]})
        meta[w] = {"dil": k["d"], "koken": k["c"][-2], "anlam": k.get("m", ""), "kaynaklar": kay,
                   "bagimsiz": len({GRUP.get(a, a) for a in k.get("uyan", [])})}
    return zincirler, meta


ZINCIRLER, META = yukle()
