#!/usr/bin/env python3
"""Kelimeleri toplar, en az üç sözlükte denetler, server/kelime_sonuc.json yazar."""
import argparse
import collections
import json
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import kelime_dogrula as d

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SONUC = os.path.join(KOK, "server", "kelime_sonuc.json")
SIRA = ("tdk", "vikisozluk_tr", "vikisozluk", "vikisozluk_fr", "nisanyan", "etimoloji")
YASAK_ANLAM = ("cinsel", "cinsî", "sövgü", "uyuşturucu", "intihar", "fahiş", "genelev", "şehvet", "esrar",
               "eroin", "kokain", "tecavüz", "çıplak", "penis", "vajina", "meme başı", "sarhoş", "kumar",
               "alkollü içki", "içkili", "işkence", "idam", "katliam", "pezevenk", "orospu")
YASAK_SOZ = set("seks porno fahişe genelev viski votka rakı şarap bira kumar esrar eroin kokain tecavüz intihar "
                "sütyen penis meni zina piç kahpe puşt ibne orospu pezevenk kerhane kumarbaz ayyaş şehvet "
                "erotik striptiz bikini jartiyer prezervatif kürtaj idam infaz katliam işkence".split())


def oku_json(yol):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def frekans(yol):
    out = {}
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            p = satir.split()
            if len(p) == 2 and p[1].isdigit():
                out.setdefault(p[0], int(p[1]))
    return out


def eski_adaylar():
    sys.path.insert(0, os.path.join(KOK, "server"))
    import data
    out = [d.kucuk(h.split("->")[-1].strip()) for h in data.EASY_LIST + data.MEDIUM_LIST + data.HARD_LIST]
    for ad in ("kelime_adaylari.jsonl", "kelime_adaylari_2.jsonl"):
        with open(os.path.join(KOK, "tools", ad), encoding="utf-8") as f:
            out += [json.loads(s)["w"] for s in f if s.strip()]
    return out


def adaylari_sec(tdk, frek, onceki):
    secilen = set(onceki) | set(eski_adaylar())
    turkce = []
    for w, k in tdk.items():
        if k.get("kaba") or k["durum"] != "var":
            continue
        if k["dil"] != "Türkçe":
            if frek.get(w, 0) >= 3:
                secilen.add(w)
        elif frek.get(w, 0) >= 30:
            turkce.append(w)
    turkce.sort(key=lambda w: -frek[w])
    secilen.update(turkce[:6000])
    uygun = [w for w in secilen if d.TR_HARF.match(w) and w not in YASAK_SOZ]
    return sorted(uygun, key=lambda w: (-frek.get(w, 0), w))


def oyla(k):
    """Köken dili ve onu söyleyen sözlükler."""
    tdk = k.get("tdk", {})
    if tdk.get("durum") == "var":
        dil, diller = tdk["dil"], tdk["diller"]
    else:
        sayim = collections.Counter(v["dil"] for v in k.values() if v.get("durum") == "var")
        if not sayim:
            return "", []
        dil = sayim.most_common(1)[0][0]
        diller = [dil]
    return dil, [a for a in SIRA if k.get(a, {}).get("durum") == "var" and k[a].get("dil") in diller]


def adimlar(k, latin):
    """İngilizce Vikisözlük'teki atalar, yakından uzağa: [(dil, biçim)]."""
    out = []
    for kod, terim, tr in k.get("vikisozluk", {}).get("atalar", []):
        bicim = tr or (terim if d.latin_mi(terim) else latin.get((kod, terim), ""))
        bicim = bicim.split(",")[0].split("/")[0].strip()
        if bicim and not bicim.startswith("*") and d.latin_mi(bicim):
            out.append((d.kod_dil(kod), bicim))
    return out


def zincir(w, dil, k, latin):
    yol = adimlar(k, latin)
    ek = [k.get(a, {}).get("eski", "") for a in ("nisanyan", "etimoloji")]
    if dil == "Türkçe":
        eskiler = [b for dd, b in yol if dd == "~tr"] or [x for x in ek if x][:1]
        cikan = []
        for x in reversed(eskiler):
            if not cikan or d.iskelet(cikan[-1]) != d.iskelet(x):
                cikan.append(x)
        cikan = [x for x in cikan if d.iskelet(x) != d.iskelet(w)]
    else:
        ayni = [n for n, (dd, _) in enumerate(yol) if dd == dil]
        yakin = k.get("tdk", {}).get("eski") or (yol[ayni[0]][1] if ayni else "") or ek[0] or ek[1]
        if not yakin:
            return None
        derin = []
        if ayni:
            for dd, b in yol[ayni[-1] + 1:]:
                if dd and dd != "~tr" and dd != dil and all(d.iskelet(b) != d.iskelet(x) for x in derin + [yakin]):
                    derin.append(b)
        cikan = list(reversed(derin[:2])) + [yakin]
    cikan = cikan[-3:] + [w]
    if len(cikan) < 2 or d.iskelet(cikan[0]) == d.iskelet(w) or not all(d.latin_mi(x) for x in cikan):
        return None
    return cikan


def benzerlik(a, b):
    a, b = d.iskelet(a), d.iskelet(b)
    if not a or not b:
        return 0.0
    onceki = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, onceki[j] + 1, onceki[j - 1] + (x != y)))
        onceki = cur
    return 1 - onceki[-1] / max(len(a), len(b))


def seviyele(kayitlar, frek):
    def zorluk(k):
        tanidik = min(1.0, math.log10(frek.get(k["w"], 0) + 1) / 4.0)
        return (1 - benzerlik(k["c"][0], k["w"])) * 0.65 + (1 - tanidik) * 0.35

    sirali = sorted(kayitlar, key=lambda k: (zorluk(k), k["w"]))
    n = len(sirali)
    for i, k in enumerate(sirali):
        k["s"] = "kolay" if i < n // 3 else ("orta" if i < n * 2 // 3 else "zor")
        if k["s"] == "kolay" and frek.get(k["w"], 0) < 20:
            k["s"] = "orta"


def saglam(k, tdk):
    """Önceki turdan kalan kayıt hâlâ kabul edilebilir mi."""
    c, w = k.get("c") or [], k.get("w", "")
    if len(c) < 2 or w in YASAK_SOZ or not all(d.latin_mi(x) for x in c) or d.iskelet(c[0]) == d.iskelet(w):
        return False
    t = tdk.get(w, {})
    if t.get("durum") == "var" and k.get("d") not in t["diller"]:
        return False
    return len(k.get("uyan", [])) >= 3


def sonuc_listesi(yeni, onceki, tdk, denenen_red, frek):
    out = dict(yeni)
    for w, k in onceki.items():
        if w not in out and w not in denenen_red and saglam(k, tdk):
            eski = tdk.get(w, {}).get("eski")
            c = list(k["c"])
            if eski and k["d"] != "Türkçe" and d.iskelet(eski) != d.iskelet(w):
                c = c[:-2] + [eski, w]
            out[w] = {**k, "c": c}
    liste = [out[w] for w in sorted(out)]
    seviyele(liste, frek)
    return liste


def yaz(liste):
    alanlar = ("w", "c", "d", "m", "uyan", "dogrulandi", "s")
    with open(SONUC, "w", encoding="utf-8") as f:
        f.write('{"kelimeler": [\n' + ",\n".join(
            json.dumps({a: k[a] for a in alanlar}, ensure_ascii=False, separators=(",", ":")) for k in liste) + "\n]}\n")
    say = collections.Counter(k["s"] for k in liste)
    print("yazıldı:", len(liste), dict(say), flush=True)


def kaydet(deneme):
    if deneme or not os.environ.get("GITHUB_ACTIONS"):
        return
    with open(SONUC, "rb") as f:
        icerik = f.read()

    def git(*a):
        return subprocess.run(["git", *a], cwd=KOK).returncode

    for _ in range(3):
        if git("fetch", "-q", "origin", "main") or git("reset", "-q", "--hard", "origin/main"):
            time.sleep(10)
            continue
        with open(SONUC, "wb") as f:
            f.write(icerik)
        subprocess.run([sys.executable, os.path.join(KOK, "tools", "paket.py")], cwd=KOK, check=True)
        git("add", "server/kelime_sonuc.json", "install.sh")
        if git("diff", "--cached", "--quiet") == 0:
            return
        git("commit", "-qm", "Kelime dogrulama sonuclari")
        if git("push", "-q", "origin", "HEAD:main") == 0:
            return
        time.sleep(10)
    print("sonuçlar gönderilemedi", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tdk", required=True)
    ap.add_argument("--frekans", required=True)
    ap.add_argument("--dakika", type=int, default=300)
    ap.add_argument("--sinir", type=int, default=0)
    ap.add_argument("--deneme", action="store_true")
    ap.add_argument("--ornek", default="")
    a = ap.parse_args()
    bitis = time.time() + a.dakika * 60
    if a.ornek:
        soz = a.ornek.split(",")
        for wiki, coz, ad in (("en", d.en_coz, "Turkish"), ("tr", d.tr_coz, "Türkçe")):
            for w, viki in d.viki_metinleri(wiki, soz).items():
                bol = d._dil_bolumu(viki, ad)
                print("=====", wiki, w, coz(viki).get("durum"), coz(viki).get("dil"))
                print((bol if bol is not None else viki)[:700])
        return
    tdk = d.tdk_oku(a.tdk)
    frek = frekans(a.frekans)
    onceki = {k["w"]: k for k in oku_json(SONUC).get("kelimeler", []) if k.get("dogrulandi")}
    adaylar = adaylari_sec(tdk, frek, onceki)
    if a.sinir:
        adaylar = adaylar[:a.sinir]
    print("tdk:", len(tdk), "sıklık:", len(frek), "önceki:", len(onceki), "aday:", len(adaylar), flush=True)

    en = d.viki_metinleri("en", adaylar)
    tr = d.viki_metinleri("tr", adaylar)
    fr = d.viki_metinleri("fr", adaylar)
    kaynak = {}
    for w in adaylar:
        k = {"tdk": tdk.get(w, {"durum": "yok"}), "vikisozluk": d.en_coz(en.get(w)),
             "vikisozluk_tr": d.tr_coz(tr.get(w)), "vikisozluk_fr": d.fr_coz(fr.get(w))}
        if not (k["vikisozluk"].get("kaba") or k["tdk"].get("kaba")):
            kaynak[w] = k
    for ad in ("vikisozluk", "vikisozluk_tr", "vikisozluk_fr"):
        print(ad, dict(collections.Counter(k[ad]["durum"] for k in kaynak.values())), flush=True)

    eksik = sorted({(kod, terim) for k in kaynak.values() for kod, terim, okunus in k["vikisozluk"].get("atalar", [])
                    if terim and not okunus and not d.latin_mi(terim) and d.kod_dil(kod) != "~tr"})
    print("okunuşu istenecek biçim:", len(eksik), flush=True)
    latin = d.acilim(eksik)
    print("okunuşu gelen:", len(latin), flush=True)

    kabul, red = {}, set()

    def dene(w):
        """Üç sözlük tamamsa kaydı kurar."""
        k = kaynak[w]
        dil, uyan = oyla(k)
        if len(uyan) < 3 or dil.startswith("?"):
            return False
        c = zincir(w, dil, k, latin)
        anlam = k["tdk"].get("anlam") or onceki.get(w, {}).get("m", "")
        if not c or any(y in anlam.lower() for y in YASAK_ANLAM):
            red.add(w)
            return True
        kabul[w] = {"w": w, "c": c, "d": dil, "m": anlam, "uyan": uyan, "dogrulandi": True}
        return True

    bekleyen = []
    for w in kaynak:
        if dene(w):
            continue
        dil, uyan = oyla(kaynak[w])
        if len(uyan) >= 1 and not dil.startswith("?"):
            yakin = zincir(w, dil, kaynak[w], latin)
            if yakin or dil == "Türkçe":
                bekleyen.append(w)
    bekleyen.sort(key=lambda w: (-len(oyla(kaynak[w])[1]), -frek.get(w, 0)))
    print("hemen doğrulanan:", len(kabul), "ek sözlük bekleyen:", len(bekleyen), flush=True)
    yaz(sonuc_listesi(kabul, onceki, tdk, red, frek))
    kaydet(a.deneme)
    if a.deneme:
        for w in list(kabul)[:60]:
            print("  ", " -> ".join(kabul[w]["c"]), "|", kabul[w]["d"], "|", ",".join(kabul[w]["uyan"]), "|", kabul[w]["m"][:50])

    def sor(w):
        if time.time() > bitis:
            return
        k = kaynak[w]
        dil, uyan = oyla(k)
        if len(uyan) + 2 < 3:
            return
        k["nisanyan"] = d.nisanyan(w)
        if len(oyla(k)[1]) < 3 and len(oyla(k)[1]) + 1 >= 3:
            k["etimoloji"] = d.etimoloji(w)
        elif dil != "Türkçe" and not k["tdk"].get("eski"):
            k["etimoloji"] = d.etimoloji(w)
        dene(w)

    son, sorulan = time.time(), 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        for _ in ex.map(sor, bekleyen):
            sorulan += 1
            if time.time() - son > 900:
                print("sorulan:", sorulan, "/", len(bekleyen), "doğrulanan:", len(kabul),
                      "site hataları:", d.nisanyan.toplam_hata, d.etimoloji.toplam_hata, flush=True)
                yaz(sonuc_listesi(kabul, onceki, tdk, red, frek))
                kaydet(a.deneme)
                son = time.time()
    print("bitti. doğrulanan:", len(kabul), "site hataları:", d.nisanyan.toplam_hata, d.etimoloji.toplam_hata, flush=True)
    yaz(sonuc_listesi(kabul, onceki, tdk, red, frek))
    kaydet(a.deneme)


if __name__ == "__main__":
    main()
