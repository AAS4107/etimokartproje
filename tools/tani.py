import collections
import time
import urllib.parse
import urllib.request
import urllib.error

import kelime_dogrula as d
import kelime_topla as t


def ham(url):
    bas = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": d.UA}), timeout=25) as r:
            govde = r.read().decode("utf-8", "replace")
            return r.status, govde, time.time() - bas
    except urllib.error.HTTPError as e:
        return e.code, "", time.time() - bas
    except Exception as e:
        return repr(e)[:80], "", time.time() - bas


for dil in ("French", "Arabic", "Persian", "Italian", "Greek", "English"):
    n = sum(1 for w in t.kategori("Turkish_terms_borrowed_from_" + dil) if t.TR_HARF.match(w))
    m = sum(1 for w in t.kategori("Turkish_terms_derived_from_" + dil) if t.TR_HARF.match(w))
    print("kategori", dil, "alinti", n, "turemis", m, flush=True)

ornek = ["otobüs", "kitap", "pencere", "masa", "kalem", "doktor", "merdiven", "bahçe", "limon", "iskele", "tren", "hasta"] * 1
adresler = {
    "tdk": "https://sozluk.gov.tr/gts?ara={}",
    "nisanyan": "https://www.nisanyansozluk.com/kelime/{}",
    "etimoloji": "https://www.etimolojiturkce.com/kelime/{}",
    "lugatim": "https://lugatim.com/s/{}",
    "frwikt": "https://fr.wiktionary.org/w/index.php?title={}&action=raw",
}
for ad, adres in adresler.items():
    sayac = collections.Counter()
    for i, w in enumerate(ornek * 4):
        durum, govde, sure = ham(adres.format(urllib.parse.quote(w)))
        sayac[durum] += 1
        if i == 0:
            print(ad, durum, round(sure, 2), len(govde), " ".join(govde.split())[:700], flush=True)
            if ad in ("nisanyan", "etimoloji"):
                print(ad, "ayristirma", d.aciklamadan_dil(govde, w), flush=True)
        time.sleep(0.5)
    print(ad, "48 istek:", dict(sayac), flush=True)
