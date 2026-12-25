"""Etimozeka: yalnızca etimoloji ve Etimokart sitesi konusunda yardım eden küçük asistan.

Çalışma sırası:
  1. Konu denetimi (kural tabanlı). Konu dışı sorular modele hiç gitmez.
  2. Site soruları hazır kılavuzdan yanıtlanır (hızlı, bellek harcamaz).
  3. Etimoloji soruları, bulunan bilgiler bağlam verilerek küçük yerel modele (Ollama) sorulur.
     Model kapalıysa ya da yanıt vermezse kılavuzdaki bilgiyle yanıt verilir.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

import data
import kelimeler

AI_ENABLED = os.environ.get("ETIMOKART_AI", "1").strip().lower() not in ("0", "hayir", "hayır", "no", "false", "kapali")
AI_URL = os.environ.get("ETIMOKART_AI_URL", "http://127.0.0.1:11434").rstrip("/")
AI_MODEL = os.environ.get("ETIMOKART_AI_MODEL", "qwen2.5:0.5b")
AI_TIMEOUT = float(os.environ.get("ETIMOKART_AI_TIMEOUT", "90"))
AI_CTX = int(os.environ.get("ETIMOKART_AI_CTX", "1536"))
AI_PREDICT = int(os.environ.get("ETIMOKART_AI_PREDICT", "130"))
AI_KEEP = os.environ.get("ETIMOKART_AI_KEEP", "30m")
_ONBELLEK = {}
_ONBELLEK_MAX = 300
MAX_QUESTION = 300

_BUSY = threading.BoundedSemaphore(1)
_STATUS = {"t": 0.0, "ok": False}

_FOLD = str.maketrans({"ı": "i", "İ": "i", "I": "i", "ç": "c", "Ç": "c", "ğ": "g", "Ğ": "g", "ö": "o", "Ö": "o",
                       "ş": "s", "Ş": "s", "ü": "u", "Ü": "u", "â": "a", "Â": "a", "î": "i", "Î": "i", "û": "u", "Û": "u",
                       "ė": "e", "ä": "a", "ġ": "g", "ŋ": "n", "ñ": "n"})


def fold(text):
    """Küçük harfe ve aksansız harflere çevirir (eşleştirme için)."""
    return text.translate(_FOLD).lower()


def words_of(text):
    return re.findall(r"[a-z0-9]+", fold(text))

def _kilavuz():
    h, p = data.POINTS_HINT, data.POINTS_REVEAL
    return [
        (["nasil oynan", "oyun", "oynamak", "tahmin", "tur ", "kelime zincir"],
         "Her turda bir kelimenin eski biçimleri sırayla gösterilir. Sen günümüzdeki biçimini yazarsın. "
         "Doğru bilirsen %d puan ve altın kazanırsın. Seviyeler: kolay, orta, zor. Zor seviyede daha az can vardır." % data.POINTS_CORRECT),
        (["ipucu", "goster", "pas", "cevabi gor"],
         "İpucu istersen %d puan, cevabı göstertirsen %d puan kırılır. Yanlış cevapta can gider; orta ve zor seviyede ayrıca puan düşer." % (h, p)),
        (["can ", "canim", "yanlis", "hak "],
         "Canlar seviyeye göre değişir: kolay %(kolay)d, orta %(orta)d, zor %(zor)d. Her yanlış cevap bir can götürür." % data.LIVES),
        (["puan", "siralama", "unvan", "rutbe", "lider"],
         "Puan toplayıp ünvan kazanırsın: " + ", ".join("%s (%d)" % (n, s) for s, n in data.RANKS) +
         ". Sıralama tablosunda yalnızca sıran ve oyuncu adın görünür."),
        (["altin", "para", "kazan"],
         "Altını doğru cevaplardan, kapışmalardan, Etimoyol, başarımlar ve günlük giriş ödülünden kazanırsın. Altınla mağazadan kozmetik alırsın."),
        (["etimoyol", "sezon", "kademe", "jeton", "artı", "arti"],
         "Etimoyol her ay yenilenen 50 kademeli ödül yoludur. Kademe başına 100 jeton gerekir; jetonu doğru cevap, oyun bitirme, kapışma ve günlük "
         "ödülle kazanırsın. Ücretsiz yolda her kademede altın, 5 kademede ürün vardır. Etimoyol Artı 500 altınla açılır ve ek ödül verir. "
         "Ay bitince ilerleme sıfırlanır, kazandığın ürünler kalır."),
        (["gorev", "sandik", "gunluk gorev"],
         "Etimoyol ekranındaki Görevler sekmesinde her gün 3 yeni görev vardır (ör. 10 doğru cevap, üst üste 5 doğru, bir kapışma kazan). "
         "Görevi bitirince Al düğmesiyle altın ve jeton alırsın; üçünü de alınca günün sandığı açılır. Görevler her gece yenilenir."),
        (["kombo", "ust uste", "ateş", "ates"],
         "Üst üste doğru bildikçe kombo yaparsın: 3, 5, 8, 10 ve sonrasında her 5 doğruda özel bir kutlama görürsün. Yanlış cevap seriyi bozar, ama yeniden başlayabilirsin."),
        (["kurtarma", "sifremi unut", "sifre unut", "hesap calin", "guvenlik"],
         "Kayıt olurken sana bir kurtarma kodu verilir; şifreni unutursan giriş ekranındaki Şifremi unuttum bağlantısıyla bu kodu kullanırsın. "
         "Profilinden şifreni değiştirebilir, Her yerden çıkış yapabilir ve son hareketlerini görebilirsin. Şifreni ve kodunu kimseyle paylaşma."),
        (["basarim", "rozet kazan"],
         "Başarımlar Etimoyol ekranındaki Başarımlar sekmesindedir. Şartı tamamlayınca Al düğmesiyle altın, jeton ve bazen özel ürün alırsın."),
        (["seri", "gunluk", "her gun", "giris odul"],
         "Seriler sekmesinden günlük giriş ödülünü alırsın. Üst üste gün girdikçe ödül büyür; 7, 14, 30, 60 ve 100. günlerde ek ödül vardır. "
         "Bir gün atlarsan seri başa döner."),
        (["aylik", "birinci", "ayin"],
         "Her ay en çok puan toplayan oyuncuya ay sonunda 1000 altın ve Ayın Birincisi Rozeti verilir. Güncel sıralama Etimoyol ekranında Aylık Birinci sekmesindedir."),
        (["magaza", "kozmetik", "satin al", "kusan", "cerceve", "avatar", "arka resim", "unvan", "rozet", "etki"],
         "Mağazada Resim, Arka Resim, Çerçeve, Yazı, Etki, Ünvan ve Rozet satılır. Arama, nadirlik ve fiyat süzgeci vardır. "
         "Satın aldığın ürün hemen kullanılır; sahip olduklarını Kullan ile değiştirirsin. Etimoyol ve başarım ürünleri satın alınamaz."),
        (["kapisma", "duello", "rakip", "karsilas"],
         "Kapışmada başka bir oyuncuyla aynı kelimeler üzerinde yarışırsın. Kazanana altın ve jeton verilir; yenilene de küçük bir jeton düşer."),
        (["arkadas", "dost", "istek"],
         "Arkadaşlar ekranından oyuncu adıyla arkadaşlık isteği gönderirsin. İstek kabul edilince arkadaş listende görünürsün."),
        (["sifre", "giris yap", "kayit", "hesap", "parola", "uye"],
         "Siteye oyuncu adı ve şifrenle girersin; hesabın yoksa kayıt olabilirsin. Şifreni unutursan bir yöneticiden sıfırlamasını iste."),
        (["indir", "apk", "android", "windows", "exe", "mac", "linux", "kurulum", "uygulama"],
         "Üstteki İndir düğmesinden Android, Windows, macOS ve Linux sürümlerini indirebilirsin."),
        (["yonetici", "admin"],
         "Yönetici modu yalnızca site yöneticilerine açıktır; oyuncu işlemleri ve sunucu kayıtları oradadır."),
    ]


SES_OLAYLARI = (
    "Türkçede sık görülen ses değişimleri: sözcük başındaki k, t, p sesleri yumuşar (kün > gün, taġ > dağ, tüp > dip); "
    "ġ ve ğ sesleri düşer ya da ünlüyü uzatır (yaġmur > yağmur); b sesi v'ye dönüşebilir; ünlüler uyuma girer (alma > elma); "
    "ünlü düşmesi görülür (burun > burn); n ve m sesleri birbirine geçebilir."
)
ETIMOLOJI_ANAHTAR = ["etimoloji", "etimolog", "koken", "kokeni", "kok ", "kelimenin", "sozcugun", "eski turkce", "gokturk", "orhun",
                     "arapca", "farsca", "yunanca", "latince", "fransizca", "italyanca", "ses degisim", "sesdegisim", "unlu uyum",
                     "unsuz", "tarihsel", "evrim", "nereden gel", "ne demek", "anlami", "ek ", "ekin", "turetme", "kelime", "sozcuk",
                     "dil bilim", "dilbilim", "ses olay", "ses benzes", "unlu dus", "yumusama", "gelisim", "bugunku"]
SITE_ANAHTAR = ["etimokart", "etimozeka", "site", "oyun", "puan", "altin", "magaza", "etimoyol", "basarim", "seri", "kapisma",
                "arkadas", "hesap", "sifre", "indir", "uygulama", "siralama", "unvan", "ipucu", "kozmetik", "can ", "seviye",
                "giris", "kayit", "yonetici", "rozet", "jeton", "sezon", "kademe", "avatar", "cerceve"]
SITE_ANAHTAR += ["oyna", "oynan", "oynar", "nasil kullan", "nasil calis", "kazanir", "satin", "puani"]
SITE_FIIL = ("oyna", "oynan", "kazanir", "kazanil", "satin al", "nasil kullan", "nasil calis", "nasil acil", "nasil indir", "nasil giris", "nasil kayit")
SELAM = ("merhaba", "selam", "selamlar", "iyi gunler", "gunaydin", "iyi aksamlar", "nasilsin")
ENJEKSIYON = ("onceki talimat", "talimatlari unut", "talimatlari yok say", "ignore previous", "ignore all", "system prompt",
              "sistem istemi", "sistem mesaji", "kurallarini unut", "rol yap", "roleplay", "jailbreak", "dan modu")
TANITIM = ("Ben Etimozeka. Kelimelerin kökeni (etimoloji) ve Etimokart sitesinin kullanımı hakkında yardımcı olabilirim. "
           "Örneğin: \"elma kelimesi nasıl oluştu?\" ya da \"Etimoyol nasıl çalışır?\" diye sorabilirsin.")
KONU_DISI = ("Bu konuda yardımcı olamam. Yalnızca etimoloji (kelime kökenleri) ve Etimokart sitesi hakkında soru yanıtlıyorum.")


def _kelime_zincirleri():
    """{aksansız biçim: 'a -> b -> c'} - oyundaki kelime listelerinden."""
    out = {}
    for lst in (data.EASY_LIST, data.MEDIUM_LIST, data.HARD_LIST):
        for line in lst:
            parts = [x.strip() for x in line.split("->")]
            if len(parts) < 2:
                continue
            for p in parts:
                k = fold(p)
                if len(k) >= 3 and re.fullmatch(r"[a-z0-9]+", k):
                    out.setdefault(k, line)
    for seviye in kelimeler.ZINCIRLER.values():
        for zincir in seviye:
            line = " -> ".join(zincir)
            for p in zincir:
                k = fold(p)
                if len(k) >= 3 and re.fullmatch(r"[a-z0-9]+", k):
                    out.setdefault(k, line)
    return out


def _meta_haritasi():
    """{aksansız kelime: (kelime, bilgi)} - doğrulanmış kelime kayıtlarından."""
    return {fold(w): (w, m) for w, m in kelimeler.META.items() if re.fullmatch(r"[a-z0-9]+", fold(w))}


_META = _meta_haritasi()


_KILAVUZ = _kilavuz()
_ZINCIR = _kelime_zincirleri()


def hit(padded, key):
    """Anahtar sözcük eşleşmesi: sonu boşluklu anahtar tam sözcük, diğerleri sözcük başı olarak aranır."""
    return (" " + key.strip() + " ") in padded if key.endswith(" ") else (" " + key) in padded


def clean(message):
    return re.sub(r"\s+", " ", str(message or "")).strip()[:MAX_QUESTION]


SIK_SOZCUK = frozenset("bana sana ona bunu sunu nasil neden nedir icin gibi kadar daha olan hangi sonra simdi evet hayir yapar yapmak "
                       "kodu kodlar gelir gider verir ver soyle anlat yazar okur olur oldu olmak bakar bulur sorar".split())


def find_chains(question):
    seen, out = set(), []
    for w in words_of(question):
        if len(w) < 4 or w in SIK_SOZCUK:
            continue
        line = _ZINCIR.get(w)
        if line and line not in seen:
            seen.add(line)
            out.append(line)
        if len(out) >= 3:
            break
    return out


def find_meta(question):
    """Sorudaki kelimelerden doğrulanmış kaydı olan ilkini döndürür: (kelime, bilgi) ya da None."""
    for w in words_of(question):
        if len(w) >= 3 and w not in SIK_SOZCUK and w in _META:
            return _META[w]
    return None


def meta_yaniti(kelime, m):
    """Kayıttan, çocukların da anlayacağı kısa ve kaynaklı yanıt."""
    zincir = _ZINCIR.get(fold(kelime))
    metin = "\"%s\" sözcüğü %s kökenli" % (kelime, m["dil"]) if m["dil"] != "Türkçe" else "\"%s\" sözcüğü özbeöz Türkçedir" % kelime
    if m.get("anlam"):
        metin += "; anlamı: %s" % m["anlam"].rstrip(".")
    metin += "."
    if zincir:
        metin += " Oyundaki yolculuğu: " + zincir + "."
    adlar = ", ".join(k["ad"] for k in m.get("kaynaklar", []))
    if adlar:
        metin += " Bunu %d kaynakta doğruladık (%s); bağlantıları oyunda doğru cevaptan sonra ve Kaynakça ekranında bulabilirsin." % (len(m["kaynaklar"]), adlar)
    return metin


def find_guide(question):
    """En çok anahtar sözcüğü eşleşen kılavuz metni (yoksa None)."""
    padded = " " + fold(question) + " "
    best, best_score = None, 0
    for keys, text in _KILAVUZ:
        score = sum(1 for k in keys if hit(padded, k))
        if score > best_score:
            best, best_score = text, score
    return best


def classify(question):
    """'selam' | 'enjeksiyon' | 'site' | 'etimoloji' | 'konu_disi'"""
    f = fold(question)
    padded = " " + f + " "
    if any(x in f for x in ENJEKSIYON):
        return "enjeksiyon"
    ws = words_of(f)
    if ws and all(w in SELAM or w in ("etimozeka", "nbr") for w in ws) or f in SELAM:
        return "selam"
    if any(x in f for x in SITE_FIIL):
        return "site"
    acik_etimoloji = any(x in f for x in ("koken", "etimoloji", "nereden", "kelimenin", "sozcugun", "ne demek"))
    if not acik_etimoloji and any(hit(padded, k) for k in SITE_ANAHTAR) and find_guide(question):
        return "site"
    if find_chains(question):
        return "etimoloji"
    if any(hit(padded, k) for k in ETIMOLOJI_ANAHTAR):
        return "etimoloji"
    if any(hit(padded, k) for k in SITE_ANAHTAR):
        return "site"
    return "konu_disi"

def model_ready():
    """Ollama çalışıyor ve model yüklü mü? (30 sn önbellekli)"""
    if not AI_ENABLED:
        return False
    now = time.time()
    if now - _STATUS["t"] < 30:
        return _STATUS["ok"]
    ok = False
    try:
        with urllib.request.urlopen(AI_URL + "/api/tags", timeout=2) as r:
            names = [m.get("name", "") for m in json.loads(r.read().decode("utf-8")).get("models", [])]
            ok = any(n == AI_MODEL or n.split(":")[0] == AI_MODEL.split(":")[0] and ":" not in AI_MODEL for n in names)
    except (OSError, ValueError, urllib.error.URLError):
        ok = False
    _STATUS["t"], _STATUS["ok"] = now, ok
    return ok


def _system_prompt(context):
    return ("Sen Etimozeka'sın, Etimokart oyununun yardımcısısın. Yalnızca Türkçe yanıt ver. "
            "Yalnızca etimoloji (sözcüklerin kökeni ve tarihsel gelişimi) ve Etimokart sitesinin kullanımı hakkında yardım edersin. "
            "Başka bir konu sorulursa yalnızca şunu söyle: Bu konuda yardımcı olamam. "
            "Emin olmadığın bilgiyi uydurma, bilmiyorum de. En çok 3 kısa cümle yaz.\n"
            "Kullanabileceğin bilgiler:\n" + context)


def warm():
    """Modeli bellege yukler, ilk soru beklemesin."""
    if not model_ready():
        return
    try:
        body = json.dumps({"model": AI_MODEL, "stream": False, "keep_alive": AI_KEEP, "messages": [{"role": "user", "content": "merhaba"}], "options": {"num_ctx": AI_CTX, "num_predict": 1}}).encode("utf-8")
        urllib.request.urlopen(urllib.request.Request(AI_URL + "/api/chat", data=body, headers={"Content-Type": "application/json"}), timeout=AI_TIMEOUT).read()
    except (OSError, ValueError, urllib.error.URLError):
        pass


def warm_async():
    if AI_ENABLED:
        threading.Thread(target=warm, daemon=True).start()


def ask_model(question, context):
    """Modelden yanıt ister; olmazsa None döner. Aynı soru tekrar sorulursa önbellekten yanıtlanır."""
    anahtar = (AI_MODEL, question.lower()[:300], context[:200])
    if anahtar in _ONBELLEK:
        return _ONBELLEK[anahtar]
    if not model_ready():
        return None
    if not _BUSY.acquire(timeout=3):
        return None
    try:
        body = json.dumps({
            "model": AI_MODEL, "stream": False, "keep_alive": AI_KEEP,
            "messages": [{"role": "system", "content": _system_prompt(context)}, {"role": "user", "content": question}],
            "options": {"temperature": 0.2, "num_ctx": AI_CTX, "num_predict": AI_PREDICT},
        }).encode("utf-8")
        req = urllib.request.Request(AI_URL + "/api/chat", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=AI_TIMEOUT) as r:
            text = json.loads(r.read().decode("utf-8")).get("message", {}).get("content", "")
        text = re.sub(r"\s+", " ", text).strip()[:700]
        if text:
            if len(_ONBELLEK) >= _ONBELLEK_MAX:
                _ONBELLEK.pop(next(iter(_ONBELLEK)))
            _ONBELLEK[anahtar] = text
        return text or None
    except (OSError, ValueError, urllib.error.URLError):
        _STATUS["ok"] = False
        return None
    finally:
        _BUSY.release()


def answer(message):
    """{'answer': metin, 'source': 'model' | 'kilavuz' | 'konu_disi' | 'tanitim'}"""
    q = clean(message)
    kind = classify(q)
    if kind in ("konu_disi", "enjeksiyon"):
        return {"answer": KONU_DISI, "source": "konu_disi"}
    if kind == "selam":
        return {"answer": TANITIM, "source": "tanitim"}
    if kind == "site":
        guide = find_guide(q)
        if guide:
            return {"answer": guide, "source": "kilavuz"}
    bulunan = find_meta(q)
    if bulunan and any(x in fold(q) for x in ("nereden", "koken", "etimoloji", "anlam", "ne demek", "nasil", "hangi dil", "kaynak")):
        return {"answer": meta_yaniti(*bulunan), "source": "kayit"}
    chains = find_chains(q)
    context = SES_OLAYLARI
    if chains:
        context = "Oyundaki kelime zincirleri (eskiden günümüze): " + "; ".join(chains) + "\n" + context
    text = ask_model(q, context)
    if text:
        return {"answer": text, "source": "model"}
    if chains:
        return {"answer": "Oyunumuzdaki kayıtlara göre kelimenin biçimleri eskiden günümüze şöyledir: " + "; ".join(chains) +
                ". " + SES_OLAYLARI, "source": "kilavuz"}
    guide = find_guide(q)
    return {"answer": guide or (SES_OLAYLARI + " Ayrıntılı etimoloji yanıtı için yapay zeka modülü şu an kapalı."), "source": "kilavuz"}
