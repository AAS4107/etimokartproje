#!/usr/bin/env python3
import json
import os
import re
import sys
import subprocess
import time
import urllib.parse

import kelime_dogrula as d

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SONUC = os.path.join(KOK, "server", "kelime_sonuc.json")
RED = os.path.join(KOK, "tools", "kelime_red.txt")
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


KATEGORI_DILI = {"Arabic": "ar", "French": "fr", "Persian": "fa", "Italian": "it", "Greek": "el",
                 "Byzantine_Greek": "gkm", "Ancient_Greek": "grc", "English": "en", "Armenian": "hy",
                 "German": "de", "Latin": "la", "Russian": "ru", "Spanish": "es"}
SABLON = re.compile(r"\{\{\s*(?:bor\+?|lbor|ubor|der\+?|uder|inh\+?|learned borrowing)\s*\|\s*tr\s*\|([^{}]*)\}\}")
LATIN = re.compile(r"^[^\W\d_][\w'’ʾʿ\-̀-ͯ ]{0,30}$")


def api(url, host):
    ham = d.getir(url, host, 0.6, 5)
    try:
        return json.loads(ham)
    except ValueError:
        return {}


def kategori(ad):
    temel = ("https://en.wiktionary.org/w/api.php?action=query&list=categorymembers&cmnamespace=0&cmlimit=500"
             "&format=json&cmtitle=" + urllib.parse.quote("Category:" + ad))
    devam = ""
    while True:
        veri = api(temel + devam, "wikt")
        for x in veri.get("query", {}).get("categorymembers", []):
            yield x["title"]
        c = veri.get("continue", {}).get("cmcontinue")
        if not c:
            return
        devam = "&cmcontinue=" + urllib.parse.quote(c)


def vikitekst(host, adres, basliklar):
    for i in range(0, len(basliklar), 40):
        url = (adres + "?action=query&prop=revisions&rvprop=content&rvslots=main&format=json&formatversion=2&titles="
               + urllib.parse.quote("|".join(basliklar[i:i + 40])))
        for s in api(url, host).get("query", {}).get("pages", []):
            try:
                yield s["title"], s["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError):
                pass


def bolum(viki, dil):
    m = re.search(r"(?m)^==\s*" + dil + r"\s*==\s*$", viki)
    if not m:
        return ""
    b = viki[m.end():]
    s = re.search(r"(?m)^==[^=]", b)
    return b[:s.start()] if s else b


def koken(viki):
    b = bolum(viki, "Turkish")
    if re.search(r"\{\{(?:lb|label)\|tr\|[^}]*(vulgar|slang|offensive|derogatory|obsolete)", b):
        return None
    for m in SABLON.finditer(b):
        alan = m.group(1).split("|")
        adli = dict(x.split("=", 1) for x in alan if "=" in x)
        sirali = [x.strip() for x in alan if "=" not in x]
        if len(sirali) < 2:
            continue
        dil = d.kod_dil(sirali[0])
        if dil in (None, "~tr"):
            continue
        yazim = adli.get("tr", "").strip() or (sirali[2] if len(sirali) > 2 and sirali[2] else sirali[1])
        yazim = re.sub(r"\[\[|\]\]", "", yazim).strip()
        if yazim and yazim != "-" and LATIN.match(yazim):
            return dil, yazim
    return None


def anlam(viki):
    for satir in bolum(viki, "Türkçe").splitlines():
        m = re.match(r"^(?:#(?![:*#])|:\[1\])\s*(.+)", satir)
        if not m:
            continue
        t = re.sub(r"<ref.*?(</ref>|/>)|<[^>]+>", "", m.group(1))
        t = re.sub(r"\{\{[^{}]*\}\}", "", t)
        t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t).replace("'" * 2, "").strip(" :;,")
        if 3 < len(t) <= 110 and "{" not in t and "[" not in t:
            return t
    return ""


def sik_kelimeler():
    ham = d.getir(SIKLIK, "github", 0.1, 5)
    if ham.startswith("HATA:"):
        sys.exit("Sıklık listesi alınamadı: " + ham)
    return {s.split()[0]: i for i, s in enumerate(ham.splitlines()) if s.strip()}


def tdk_basliklari():
    try:
        veri = json.loads(d.getir("https://sozluk.gov.tr/autocomplete.json", "tdk", 1.0, 5))
    except ValueError:
        print("TDK baslik listesi alinamadi", flush=True)
        return []
    return [str(x.get("madde", "")) for x in veri]


def harmanla(haric, sinir):
    sira = sik_kelimeler()
    havuz = set(kategori("Turkish_lemmas"))
    for dil in KATEGORI_DILI:
        havuz.update(kategori("Turkish_terms_borrowed_from_" + dil))
        havuz.update(kategori("Turkish_terms_derived_from_" + dil))
    bilinen = set(havuz)
    havuz.update(tdk_basliklari())
    uygunlar = [w for w in havuz if TR_HARF.match(w) and w not in YASAK_SOZ and w not in haric]
    uygunlar.sort(key=lambda w: (sira.get(w, len(sira)), w not in bilinen, w))
    secilen = uygunlar[:sinir]
    print("aday havuzu:", len(uygunlar), "secilen:", len(secilen), flush=True)
    ipuclari = {w: viki for w, viki in vikitekst("wikt", "https://en.wiktionary.org/w/api.php", secilen)}
    out = []
    for w in secilen:
        viki = ipuclari.get(w, "")
        if re.search(r"\{\{(?:lb|label)\|tr\|[^}]*(vulgar|slang|offensive|derogatory|obsolete)", bolum(viki, "Turkish")):
            continue
        out.append({"w": w, "c": [], "d": "", "m": "", "ipucu": koken(viki)})
    return out


def zincir_kur(k):
    if k["c"]:
        return True
    ipucu = k.get("ipucu")
    eski = ipucu[1] if ipucu and ipucu[0] == k["d"] else ""
    for ad in ("nisanyan", "etimoloji"):
        eski = eski or k["kaynaklar"].get(ad, {}).get("eski", "")
    if not eski or kucuk(eski) == k["w"]:
        return False
    k["c"] = [eski, k["w"]]
    return True


def anlamlari_ekle(adaylar):
    eksik = {a["w"]: a for a in adaylar if not a.get("m")}
    for w, viki in vikitekst("wiktr", "https://tr.wiktionary.org/w/api.php", list(eksik)):
        if w in eksik:
            eksik[w]["m"] = anlam(viki)


def uygun(a):
    return not any(y in a.get("m", "").lower() for y in YASAK_ANLAM)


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


def yaz(tamam):
    alanlar = ("w", "c", "d", "m", "uyan", "dogrulandi")
    kayit = [{a: k[a] for a in alanlar} for _, k in sorted(tamam.items())]
    with open(SONUC, "w", encoding="utf-8") as f:
        f.write('{"kelimeler": [\n' + ",\n".join(json.dumps(k, ensure_ascii=False, separators=(",", ":")) for k in kayit) + "\n]}\n")
    print("toplam doğrulanmış:", len(kayit), flush=True)


def kaydet():
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    for komut in (["git", "add", "server/kelime_sonuc.json", "tools/kelime_red.txt"],
                  ["git", "commit", "-qm", "Kelime dogrulama sonuclari"], ["git", "pull", "-q", "--rebase"], ["git", "push", "-q"]):
        if subprocess.run(komut, cwd=KOK).returncode:
            break


def main():
    hedef = int(sys.argv[1]) if len(sys.argv) > 1 else 30000
    dakika = int(sys.argv[2]) if len(sys.argv) > 2 else 320
    son = time.time() + dakika * 60
    try:
        onceki = json.load(open(SONUC, encoding="utf-8"))["kelimeler"]
    except (OSError, ValueError, KeyError):
        onceki = []
    tamam = {k["w"]: k for k in onceki if k.get("dogrulandi")}
    try:
        red = set(open(RED, encoding="utf-8").read().split())
    except OSError:
        red = set()
    haric = set(tamam) | red
    aday = {}
    for a in harmanla(haric, hedef):
        aday[a["w"]] = a
    for a in oku_jsonl("kelime_adaylari.jsonl") + oku_jsonl("kelime_adaylari_2.jsonl") + eski_liste():
        if a["w"] not in haric and a["w"] not in YASAK_SOZ:
            aday[a["w"]] = a
    liste = list(aday.values())
    print("doğrulanacak:", len(liste), flush=True)
    son_kayit = time.time()
    for i in range(0, len(liste), 200):
        if time.time() > son:
            print("süre doldu, kalan:", len(liste) - i, flush=True)
            break
        grup = d.dogrula(liste[i:i + 200])
        kabul = []
        for k in grup:
            tdk = k["kaynaklar"]["tdk"]
            k["m"] = k.get("m") or tdk.get("anlam", "")[:110]
            if k["dogrulandi"] and not tdk.get("kaba") and zincir_kur(k):
                kabul.append(k)
            elif len(k["uyan"]) + sum(v.get("durum") == "hata" for v in k["kaynaklar"].values()) < 3:
                red.add(k["w"])
        anlamlari_ekle(kabul)
        for k in kabul:
            if uygun(k):
                tamam[k["w"]] = k
            else:
                red.add(k["w"])
        yaz(tamam)
        with open(RED, "w", encoding="utf-8") as f:
            f.write("\n".join(sorted(red)) + "\n")
        print("islenen:", i + len(grup), "kabul:", len(kabul), "hatali:", sum(any(v.get("durum") == "hata" for v in k["kaynaklar"].values()) for k in grup), flush=True)
        if time.time() - son_kayit > 600:
            kaydet()
            son_kayit = time.time()
    kaydet()


if __name__ == "__main__":
    main()
