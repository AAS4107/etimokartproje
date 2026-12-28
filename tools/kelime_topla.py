#!/usr/bin/env python3
import json
import os
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import kelime_dogrula as d

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SONUC = os.path.join(KOK, "server", "kelime_sonuc.json")
SIKLIK = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/tr/tr_50k.txt"
TR_HARF = re.compile(r"^[abcçdefgğhıijklmnoöprsştuüvyzâîû]{3,14}$")
YASAK_ETIKET = ("kaba", "argo", "hakaret", "eskimiş", "küfür", "teklifsiz", "alay")
YASAK_ANLAM = ("cinsel", "cinsî", "sövgü", "uyuşturucu", "intihar", "fahiş", "genelev", "şehvet", "esrar",
               "eroin", "kokain", "tecavüz", "çıplak", "penis", "vajina", "meme başı", "sarhoş", "kumar",
               "alkollü içki", "içkili", "işkence", "idam", "katliam", "pezevenk", "orospu")
YASAK_SOZ = set("seks porno fahişe genelev viski votka rakı şarap bira kumar esrar eroin kokain tecavüz intihar "
                "sütyen penis meni zina piç kahpe puşt ibne orospu pezevenk kerhane kumarbaz ayyaş şehvet "
                "erotik striptiz bikini jartiyer prezervatif kürtaj idam infaz katliam işkence".split())


def kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def tdk_kaydi(w):
    ham = d.getir("https://sozluk.gov.tr/gts?ara=" + urllib.parse.quote(w), "tdk", 0.3, 5)
    if ham.startswith("HATA:"):
        return None
    try:
        veri = json.loads(ham)
    except ValueError:
        return None
    if not isinstance(veri, list):
        return None
    for m in veri:
        if str(m.get("madde", "")) != w or str(m.get("ozel_mi", "0")) == "1":
            continue
        lisan = " ".join(str(m.get("lisan") or "").split())
        anlamlar = m.get("anlamlarListe") or []
        if not lisan or not anlamlar:
            return None
        ilk = anlamlar[0]
        etiket = " ".join(str(o.get("tam_adi", "")) for o in ilk.get("ozelliklerListe") or []).lower()
        anlam = str(ilk.get("anlam", "")).strip()
        hepsi = " ".join(str(a.get("anlam", "")) for a in anlamlar).lower()
        if any(e in etiket for e in YASAK_ETIKET) or any(y in hepsi for y in YASAK_ANLAM):
            return None
        parca = lisan.split(" ", 1)
        dil = d.DIL_ESLE.get(d.norm(parca[0]))
        if not dil or len(parca) < 2:
            return None
        koken = parca[1].strip()
        if re.search(r"[+,;/()]", koken) or len(koken.split()) > 2:
            return None
        if kucuk(koken) == w or w in kucuk(anlam).split():
            return None
        if len(anlam) > 110:
            anlam = anlam[:107].rsplit(" ", 1)[0] + "..."
        return {"w": w, "c": [koken, w], "d": dil, "m": anlam}
    return None


def sik_kelimeler():
    ham = d.getir(SIKLIK, "github", 0.1, 5)
    if ham.startswith("HATA:"):
        sys.exit("Sıklık listesi alınamadı: " + ham)
    sozler = [s.split()[0] for s in ham.splitlines() if s.strip()]
    oto = d.getir("https://sozluk.gov.tr/autocomplete.json", "tdk", 0.3, 5)
    try:
        maddeler = {x["madde"] for x in json.loads(oto)}
    except (ValueError, KeyError, TypeError):
        maddeler = None
    print("sıklık:", len(sozler), "TDK madde listesi:", len(maddeler or ()))
    return [s for s in sozler if TR_HARF.match(s) and s not in YASAK_SOZ and (maddeler is None or s in maddeler)]


def oku_jsonl(ad):
    yol = os.path.join(KOK, "tools", ad)
    return [json.loads(s) for s in open(yol, encoding="utf-8") if s.strip()]


def eski_liste():
    sys.path.insert(0, os.path.join(KOK, "server"))
    import data
    out = []
    for ham in data.EASY_LIST + data.MEDIUM_LIST + data.HARD_LIST:
        z = [p.strip() for p in ham.split("->") if p.strip()]
        if len(z) >= 2 and z[0] != z[-1]:
            out.append({"w": kucuk(z[-1]), "c": z, "d": "", "m": ""})
    return out


def main():
    hedef = int(sys.argv[1]) if len(sys.argv) > 1 else 4200
    try:
        onceki = json.load(open(SONUC, encoding="utf-8"))["kelimeler"]
    except (OSError, ValueError, KeyError):
        onceki = []
    tamam = {k["w"]: k for k in onceki if k.get("dogrulandi")}
    aday = {}
    for a in oku_jsonl("kelime_adaylari.jsonl") + oku_jsonl("kelime_adaylari_2.jsonl") + eski_liste():
        if a["w"] not in tamam and a["w"] not in YASAK_SOZ:
            aday.setdefault(a["w"], a)
    eksik = max(0, hedef - len(tamam) - len(aday))
    sira = [s for s in sik_kelimeler() if s not in tamam and s not in aday]
    yeni = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        for i in range(0, len(sira), 300):
            yeni += [k for k in ex.map(tdk_kaydi, sira[i:i + 300]) if k]
            print("tarandı:", i + 300, "aday:", len(yeni), flush=True)
            if len(yeni) >= eksik:
                break
    for a in yeni[:eksik]:
        aday[a["w"]] = a
    print("doğrulanacak:", len(aday), flush=True)
    for k in d.dogrula(list(aday.values())):
        if k["dogrulandi"]:
            tamam[k["w"]] = k
    alanlar = ("w", "c", "d", "m", "uyan", "dogrulandi")
    kayit = [{a: k[a] for a in alanlar} for _, k in sorted(tamam.items())]
    with open(SONUC, "w", encoding="utf-8") as f:
        f.write('{"kelimeler": [\n' + ",\n".join(json.dumps(k, ensure_ascii=False, separators=(",", ":")) for k in kayit) + "\n]}\n")
    print("toplam doğrulanmış:", len(kayit))


if __name__ == "__main__":
    main()
