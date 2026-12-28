import gorseller


RARITIES = ["Sıradan", "Seyrek", "Görkemli", "Gizemli", "Ulu"]
BASE_PRICE = {0: 100, 1: 350, 2: 900, 3: 2500, 4: 8000}

MATERIALS = [
    ("Bakır", "#b87333", "#e0a070", 0), ("Bronz", "#cd7f32", "#e8b27a", 0), ("Demir", "#8a8d91", "#b9bcc0", 0),
    ("Kömür", "#36454f", "#5d7280", 0), ("Çelik", "#71797e", "#a3acb2", 0), ("Kil", "#b5651d", "#d89a5b", 0),
    ("Mercan", "#ff6f61", "#ffa396", 0), ("Yeşim", "#00a86b", "#5fd8a5", 0), ("Sedef", "#e8ddd0", "#fff5ea", 0),
    ("Fildişi", "#f5efe0", "#ffffff", 0),
    ("Gümüş", "#c0c0c0", "#f2f2f2", 1), ("Akik", "#c0392b", "#f1948a", 1), ("Lapis", "#26619c", "#6fa3d8", 1),
    ("Turkuaz", "#30d5c8", "#9af0e8", 1), ("Kehribar", "#ffbf00", "#ffe27a", 1), ("Oniks", "#1c1c1c", "#575757", 1),
    ("Opal", "#a8c3bc", "#e3f4f0", 1), ("Kuvars", "#d9b3c9", "#f7e1ee", 1), ("Peridot", "#9acd32", "#d2f27a", 1),
    ("Granat", "#7b1e3a", "#c25a78", 1),
    ("Altın", "#d4a017", "#ffe066", 2), ("Safir", "#0f52ba", "#6c9bf0", 2), ("Yakut", "#e0115f", "#ff7aa8", 2),
    ("Zümrüt", "#0b8a4a", "#58d68d", 2), ("Ametist", "#9966cc", "#d2b4f0", 2), ("Topaz", "#ffa500", "#ffd27f", 2),
    ("Sitrin", "#e4a010", "#ffe08a", 2), ("Turmalin", "#d6336c", "#4dd0a0", 2),
    ("Elmas", "#8fe3ff", "#ffffff", 3), ("Platin", "#d8dde3", "#ffffff", 3), ("Paladyum", "#aab4be", "#e9eef3", 3),
    ("Aleksandrit", "#3d8f7a", "#c2549b", 3), ("Tanzanit", "#4b3fa6", "#9d8cff", 3), ("Beril", "#7fffd4", "#d0fff0", 3),
    ("Obsidyen", "#0b0b14", "#4a3f6b", 3),
    ("Gök Elması", "#00c6ff", "#e0faff", 4), ("Güneş Altını", "#ff9f00", "#fff1a8", 4), ("Ay Gümüşü", "#aebfe0", "#ffffff", 4),
    ("Kızıl Elma", "#ff1744", "#ffb199", 4), ("Tuğra Altını", "#c99700", "#fff2a0", 4),
]

AVATAR_OBJECTS = [
    ("👑", "Taç"), ("🦅", "Kartal"), ("🌙", "Hilal"), ("☀️", "Güneş"), ("⭐", "Yıldız"), ("🐉", "Ejder"), ("⚔️", "Kılıç"),
    ("🛡️", "Kalkan"), ("🏰", "Kale"), ("🕌", "Kubbe"), ("🌷", "Lale"), ("🐎", "Atlı"), ("🐺", "Bozkurt"), ("🦉", "Baykuş"),
    ("🦁", "Aslan"), ("🐅", "Kaplan"), ("🦌", "Geyik"), ("🔱", "Mızrak"), ("📜", "Tomar"), ("🏹", "Yay"), ("🪶", "Tüy"),
    ("🔮", "Küre"), ("🪔", "Kandil"), ("🗝️", "Anahtar"),
]
FRAME_STYLES = ["Çerçeve", "Kuşak", "Hale", "Mühür", "Kenar", "Pervaz", "Kemer", "Halka", "Tuğra Çerçeve", "Oymalı Çerçeve",
                "Işıltılı Çerçeve", "Çift Çerçeve", "Kabartma Çerçeve", "Dantel Çerçeve", "Saray Çerçevesi", "Ejder Çerçevesi"]
BG_THEMES = ["Topkapı Bahçesi", "Boğaz Alacası", "Kapadokya Günbatımı", "Pamukkale Terasları", "Efes Sütunları", "Nemrut Zirvesi",
             "Ağrı Karları", "Van Gölü Şafağı", "Kervansaray Gecesi", "Selçuklu Yıldızı", "İznik Çinisi", "Ebru Dalgaları",
             "Hat Sanatı", "Bozkır Rüzgârı", "Altay Dağları", "Orhun Vadisi", "Hazar Kıyısı", "Ege Koyu", "Akdeniz Limanı",
             "Karadeniz Yaylası", "Kaçkar Zirveleri", "Kızıl Elma Ufku", "Ay Yıldız Gecesi", "Samanyolu", "Kuzey Işıkları",
             "Ateş Böceği Ormanı", "Kiraz Çiçekleri", "Çöl Vahası", "Derin Okyanus", "Elmas Mağarası"]
BG_PALETTE_IDX = [20, 21, 22, 23, 24, 28, 29]
BG_PALETTE_IDX2 = [25, 26, 27, 30, 31, 32, 33]
WSTYLES2 = [("Gölgeli ", {"bold": True, "glow": True}), ("Antik ", {"italic": True, "bold": True}), ("Sayısal ", {"mono": True}),
            ("Işıklı ", {"glow": True, "italic": True})]
WSTYLES = [("", {}), ("Zarif ", {"italic": True}), ("Kalın ", {"bold": True}), ("Parıltılı ", {"glow": True})]
FX_KINDS = [("🎉", "Konfeti"), ("🌟", "Yıldız"), ("❤️", "Kalp"), ("🪙", "Altın"), ("🎆", "Havai Fişek"), ("💎", "Elmas"),
            ("🔥", "Alev"), ("❄️", "Kar"), ("🌸", "Çiçek"), ("🍂", "Yaprak"), ("⚡", "Şimşek"), ("👑", "Taç"),
            ("🦋", "Kelebek"), ("🌷", "Lale"), ("🌙", "Hilal"), ("🕊️", "Güvercin"), ("🐉", "Ejder"), ("⚔️", "Kılıç")]
FX_ADJ2 = [("Altın", 2), ("Gümüş", 1), ("Elmas", 3), ("Gizemli", 4), ("Gece", 1), ("Zafer", 2)]
FX_ADJ = [("Gösterişli", 0), ("Saray", 1), ("Sultan", 2), ("Yıldızlı", 3), ("Efsun", 3), ("Kadim", 4)]
TITLE_BASES = ["Köken Hakanı", "Kelime Sultanı", "Söz Ustası", "Dil Bilgesi", "Anlam Avcısı", "Harf Şövalyesi", "Sözlük Beyi",
               "Kökler Paşası", "Kelime Kâşifi", "Köken Âlimi", "Etimoloji Hocası", "Bilmece Ustası", "Dilin Efendisi",
               "Kelime Muhafızı", "Tomar Bekçisi", "Söz Mimarı", "Hece Sultanı", "Kök Bilgini", "Anlam Kâhini", "Kelime Kralı",
               "Harf Büyücüsü", "Köken Şahı", "Ses Hakanı", "Dil Kahramanı"]
TITLE_PREFIX2 = [("Gümüş ", 1), ("Safir ", 2), ("Yakut ", 2), ("Gizemli ", 4), ("Şanlı ", 1), ("Bilge ", 2)]
TITLE_PREFIX = [("", 0), ("Altın ", 2), ("Elmas ", 3), ("Kadim ", 3), ("Ulu ", 3), ("Yüce ", 4)]
BADGE_SYMBOLS = [("🌷", "Lale"), ("🦅", "Kartal"), ("🐺", "Bozkurt"), ("🌙", "Hilal"), ("⭐", "Yıldız"), ("🔥", "Alev"),
                 ("💎", "Elmas"), ("🏆", "Kupa"), ("🎯", "Hedef"), ("🧠", "Zihin"), ("📚", "Kitap"), ("🪔", "Kandil"),
                 ("🏹", "Ok"), ("⚡", "Şimşek"), ("🐉", "Ejder"), ("🦁", "Aslan"), ("🌟", "Parıltı"), ("🍀", "Yonca"),
                 ("🔮", "Küre"), ("🗝️", "Anahtar"), ("⚓", "Çıpa"), ("🛡️", "Kalkan"), ("⚔️", "Kılıç"), ("🕌", "Kubbe"),
                 ("🎻", "Kemençe"), ("🥁", "Davul"), ("🌹", "Gül"), ("🦋", "Kelebek"), ("🪁", "Uçurtma"), ("☕", "Kahve")]
BADGE_MATS = [1, 10, 20, 28, 35]
BADGE_MATS2 = [2, 13, 23, 30, 36, 38]

CAT_TITLES = {"avatar": "Resim", "bg": "Arka Resim", "frame": "Çerçeve", "wstyle": "Yazı", "fx": "Etki",
              "title": "Ünvan", "badge": "Rozet"}
CAT_MULT = {"avatar": 1.0, "bg": 1.2, "frame": 1.0, "wstyle": 0.7, "fx": 0.9, "title": 1.0, "badge": 0.6}
CAT_ORDER = ["avatar", "bg", "frame", "wstyle", "fx", "title", "badge"]


def _price(cat, rarity, i):
    v = BASE_PRICE[rarity] * CAT_MULT[cat] * (0.8 + ((i * 37) % 50) / 100.0)
    return max(50, int(round(v / 5.0)) * 5)


def _item(cat, n, name, rarity, desc, tint, tint2, icon, **extra):
    d = {"id": "%s%03d" % ({"avatar": "av", "bg": "bg", "frame": "fr", "wstyle": "ws", "fx": "fx", "title": "un", "badge": "rz"}[cat], n),
         "name": name, "price": _price(cat, rarity, n), "desc": desc, "tint": tint, "tint2": tint2, "icon": icon,
         "rarity": RARITIES[rarity], "src": "shop"}
    d.update(extra)
    return d


def _shade(hexc, f):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))


def build_shop_extra():
    out = {k: [] for k in CAT_ORDER}
    M = MATERIALS
    n = 0
    for oi, (emo, obj) in enumerate(AVATAR_OBJECTS):
        for mi, (mn, c1, c2, r) in enumerate(M):
            if (mi + oi) % 4:
                continue
            n += 1
            rar = min(4, max(r, 2 if obj in ("Taç", "Ejder") and r < 2 else r))
            out["avatar"].append(_item("avatar", n, "%s %s" % (mn, obj), rar, "%s işlemeli %s simgesi" % (mn, obj.lower()), c1, c2, emo))
    for oi, (emo, obj) in enumerate(AVATAR_OBJECTS):
        for mi, (mn, c1, c2, r) in enumerate(M):
            if (mi + oi) % 4 != 2:
                continue
            n += 1
            out["avatar"].append(_item("avatar", n, "%s %s" % (mn, obj), r, "%s işlemeli %s simgesi" % (mn, obj.lower()), c1, c2, emo))
    n = 0
    for si, st in enumerate(FRAME_STYLES):
        for mi, (mn, c1, c2, r) in enumerate(M):
            if (mi + si) % 4:
                continue
            n += 1
            out["frame"].append(_item("frame", n, "%s %s" % (mn, st), r, "%s ışıltılı kenarlık" % mn, c1, c2, "🖼️"))
    for si, st in enumerate(FRAME_STYLES):
        for mi, (mn, c1, c2, r) in enumerate(M):
            if (mi + si) % 4 != 2:
                continue
            n += 1
            out["frame"].append(_item("frame", n, "%s %s" % (mn, st), r, "%s ışıltılı kenarlık" % mn, c1, c2, "🖼️"))
    n = 0
    for ti, th in enumerate(BG_THEMES):
        for pi in BG_PALETTE_IDX:
            mn, c1, c2, r = M[pi]
            n += 1
            out["bg"].append(_item("bg", n, "%s %s" % (mn, th), max(1, r), "%s tonlarında %s manzarası" % (mn.lower(), th), _shade(c1, 0.22 + (ti % 5) * 0.03), _shade(c2, 0.38), "🌄"))
    for ti, th in enumerate(BG_THEMES):
        for pi in BG_PALETTE_IDX2:
            mn, c1, c2, r = M[pi]
            n += 1
            out["bg"].append(_item("bg", n, "%s %s" % (mn, th), max(1, r), "%s tonlarında %s manzarası" % (mn.lower(), th), _shade(c1, 0.22 + (ti % 5) * 0.03), _shade(c2, 0.38), "🌄"))
    n = 0
    for styles in (WSTYLES, WSTYLES2):
        for mi, (mn, c1, c2, r) in enumerate(M):
            for pre, extra in styles:
                n += 1
                out["wstyle"].append(_item("wstyle", n, "%s%s Yazı" % (pre, mn), min(4, r + (1 if extra and r < 4 and pre in ("Parıltılı ", "Gölgeli ") else 0)),
                                           "%s renkli kelime yazısı" % mn, c1, c2, "🔤", **extra))
    n = 0
    for adjs, mats in ((FX_ADJ, [0, 10, 20, 28, 34, 38]), (FX_ADJ2, [20, 10, 28, 36, 15, 23])):
        for ki, (emo, kn) in enumerate(FX_KINDS):
            for ai, (an, r) in enumerate(adjs):
                n += 1
                mn, c1, c2, _ = M[mats[ai]]
                out["fx"].append(_item("fx", n, "%s %s Yağmuru" % (an, kn), r, "Doğru bilince %s yağar" % kn.lower(), c1, c2, emo))
    n = 0
    for prefixes, mats in ((TITLE_PREFIX, [0, 20, 28, 31, 24, 36]), (TITLE_PREFIX2, [10, 21, 22, 35, 24, 23])):
        for bi, base in enumerate(TITLE_BASES):
            for pi, (pre, r) in enumerate(prefixes):
                n += 1
                c1, c2 = M[mats[pi]][1:3]
                out["title"].append(_item("title", n, pre + base, r, "Adının yanında görünen unvan", c1, c2, "🎖️"))
    n = 0
    for mats in (BADGE_MATS, BADGE_MATS2):
        for si, (emo, sn) in enumerate(BADGE_SYMBOLS):
            for mi in mats:
                mn, c1, c2, r = M[mi]
                n += 1
                out["badge"].append(_item("badge", n, "%s %s Rozeti" % (mn, sn), r, "%s kaplamalı %s rozeti" % (mn.lower(), sn.lower()), c1, c2, emo))
    return out

SEASON_THEMES = {
    1: ("Kış Masalı", "#6ec6ff", "#e8f7ff", "❄️"), 2: ("Gönül Bahçesi", "#ff4d8d", "#ffc2d9", "💖"),
    3: ("Nevruz", "#43c06b", "#d9ffc2", "🔥"), 4: ("Lale Devri", "#e0115f", "#ffd0e0", "🌷"),
    5: ("Bahar Şenliği", "#ffb300", "#fff0b3", "🌼"), 6: ("Yaz Güneşi", "#ff8f00", "#ffe0a3", "☀️"),
    7: ("Bozkır Ateşi", "#ff5722", "#ffc7a8", "🐎"), 8: ("Zafer Bayrağı", "#d50000", "#ffffff", "🚩"),
    9: ("Hasat Zamanı", "#c68a00", "#ffe69a", "🌾"), 10: ("Altın Sonbahar", "#b8541a", "#ffd2a8", "🍁"),
    11: ("Sis ve Sır", "#5c6bc0", "#d1d7ff", "🌫️"), 12: ("Kar Sarayı", "#4fc3f7", "#ffffff", "🏰"),
}
PASS_SLOTS = [("avatar", "av", "Muhafızı", 3, "premium"), ("frame", "fr", "Çerçevesi", 3, "premium"),
              ("bg", "bg", "Manzarası", 3, "premium"), ("wstyle", "ws", "Yazısı", 2, "premium"),
              ("fx", "fx", "Gösterisi", 3, "premium"), ("title", "un", "Ustası", 4, "premium"),
              ("badge", "rz", "Rozeti", 2, "premium"), ("avatar", "a2", "Nöbetçisi", 3, "premium"), ("frame", "f2", "Halesi", 3, "premium"),
              ("badge", "r2", "Zafer Rozeti", 3, "premium"), ("badge", "rf", "Hatıra Rozeti", 1, "free"),
              ("wstyle", "wf", "Hatıra Yazısı", 1, "free"),
              ("avatar", "af", "Gönüllüsü", 1, "free"), ("frame", "ff", "Kenarı", 1, "free"), ("fx", "xf", "Şenliği", 1, "free")]


def pass_items():
    out = []
    for mo, (tn, c1, c2, emo) in SEASON_THEMES.items():
        for cat, code, suffix, r, track in PASS_SLOTS:
            extra = {"italic": True} if code in ("ws", "wf") else {}
            out.append((cat, {"id": "px%02d_%s" % (mo, code), "name": "%s %s" % (tn, suffix), "price": 0,
                              "desc": "Etimoyol %s ödülü (%s)" % (tn, "Artı yol" if track == "premium" else "Ücretsiz yol"),
                              "tint": c1, "tint2": c2, "icon": emo, "rarity": RARITIES[r], "src": "pass", "track": track, **extra}))
    return out

ACH_ITEMS = [
    ("title", "ba_kelime_avcisi", "Kelime Avcısı Ünvanı", "#ff9f00", "#fff1a8", "🏹", 2),
    ("title", "ba_seri_kral", "Seri Kralı", "#ff1744", "#ffb199", "🔥", 3),
    ("title", "ba_kapisma_sampiyon", "Kapışma Şampiyonu", "#0f52ba", "#6c9bf0", "⚔️", 3),
    ("title", "ba_sadik_oyuncu", "Sadık Oyuncu", "#0b8a4a", "#58d68d", "🌳", 3),
    ("title", "ba_yuzuncu_gun", "Yüz Günlük Efsane", "#c99700", "#fff2a0", "💯", 4),
    ("badge", "ba_ilk_adim", "İlk Adım Rozeti", "#cd7f32", "#e8b27a", "👣", 0),
    ("badge", "ba_mukemmel", "Kusursuz Rozeti", "#8fe3ff", "#ffffff", "💎", 3),
    ("badge", "ba_koleksiyoncu", "Koleksiyoncu Rozeti", "#9966cc", "#d2b4f0", "🗃️", 2),
    ("badge", "ba_pass_ustasi", "Etimoyol Ustası Rozeti", "#d4a017", "#ffe066", "🎫", 3),
    ("badge", "ba_dost", "Can Dost Rozeti", "#e0115f", "#ff7aa8", "🤝", 1),
    ("avatar", "ba_efsane_tac", "Efsane Hakan Tacı", "#c99700", "#fff2a0", "👑", 4),
    ("avatar", "ba_bozkurt_ruhu", "Bozkurt Ruhu", "#aebfe0", "#ffffff", "🐺", 4),
    ("frame", "ba_altin_tuğra".replace("ğ", "g"), "Altın Tuğra Çerçevesi", "#d4a017", "#fff2a0", "🖼️", 4),
    ("fx", "ba_havai_sultan", "Sultan Havai Fişeği", "#ff9f00", "#fff1a8", "🎆", 4),
    ("wstyle", "ba_kristal_yazi", "Kristal Yazı", "#8fe3ff", "#ffffff", "🔤", 3),
    ("bg", "ba_kizil_elma", "Kızıl Elma Ufku (Efsane)", "#3d0a0a", "#7a1a1a", "🍎", 4),
]
SEASON_ITEM = ("badge", {"id": "sz_ayin_birincisi", "name": "Ayın Birincisi Rozeti", "price": 0, "desc": "Bir ayın puan birincisine verilir",
                         "tint": "#ffd700", "tint2": "#fff8c4", "icon": "🥇", "rarity": "Ulu", "src": "sezon"})


def gorsel(ad):
    return "/kozmetik/%s.png" % ad


PLUS_DIZI = ("avatar", "badge", "avatar", "title", "avatar", "badge", "avatar", "title", "avatar", "title")
PLUS_UNVAN = ("Bilgesi", "Hükümdarı", "Efsanesi")


def plus_id(month, k):
    return "pz%02d_%d" % (month, k)


def plus_items():
    out = []
    for mo, (tema, c1, c2, emo) in SEASON_THEMES.items():
        unvan = 0
        for k, cat in enumerate(PLUS_DIZI):
            dosya, ad, r = gorseller.GORSELLER[(mo * 7 + k) % len(gorseller.GORSELLER)]
            item = {"id": plus_id(mo, k), "price": 0, "desc": "Etimoyol %s ödülü (Artı Artı yol)" % tema,
                    "tint": c1, "tint2": c2, "src": "pass", "track": "plus", "rarity": RARITIES[max(2, r)]}
            if cat == "title":
                item.update(name="%s %s" % (tema, PLUS_UNVAN[unvan]), icon=emo)
                unvan += 1
            else:
                item.update(name="%s%s (%s)" % (ad, " Rozeti" if cat == "badge" else "", tema), icon=None, img=gorsel(dosya))
            out.append((cat, item))
    return out


def ach_gorsel_items(keys):
    out = []
    for i, (key, ad) in enumerate(keys):
        dosya, isim, r = gorseller.GORSELLER[i % len(gorseller.GORSELLER)]
        c1, c2 = MATERIALS[20 + i % 14][1:3]
        out.append(("avatar", {"id": "bi_" + key, "name": "%s (%s)" % (isim, ad), "price": 0, "desc": "Başarımdan kazanılır",
                               "tint": c1, "tint2": c2, "icon": None, "img": gorsel(dosya), "rarity": RARITIES[r],
                               "src": "basarim"}))
    return out


def ach_items():
    return [(cat, {"id": i, "name": nm, "price": 0, "desc": "Başarımdan kazanılır", "tint": a, "tint2": b, "icon": ic,
                   "rarity": RARITIES[r], "src": "basarim"}) for cat, i, nm, a, b, ic, r in ACH_ITEMS]


BASE_ICONS = {"av_free": "🧑‍🎓", "av_pulse": "⭕", "av_heart": "❤️", "av_gear": "⚙️", "av_moon": "🌙", "av_orbit": "🪐", "av_wave": "🌊",
              "av_flame": "🔥", "av_galaxy": "🌌", "av_crown": "👑", "fx_confetti": "🎉", "fx_stars": "⭐", "fx_hearts": "❤️",
              "fx_coins": "🪙", "fx_fireworks": "🎆"}


def extend_shop(base, basarim_gorselleri=()):
    shop = []
    extra = build_shop_extra()
    special = {k: [] for k in CAT_ORDER}
    for cat, it in pass_items() + plus_items() + ach_items() + ach_gorsel_items(basarim_gorselleri) + [SEASON_ITEM]:
        special[cat].append(it)
    seen = set()
    for key, title, items in base:
        lst = []
        for it in items:
            d = dict(it)
            d.setdefault("tint2", None)
            d.setdefault("icon", BASE_ICONS.get(d["id"]))
            d.setdefault("rarity", "Sıradan")
            d.setdefault("src", "shop")
            lst.append(d)
        have = {d["name"] for d in lst}
        lst += [d for d in extra.get(key, []) if d["name"] not in have] + special.get(key, [])
        shop.append((key, title, lst))
        seen.add(key)
    for key in CAT_ORDER:
        if key in seen:
            continue
        free = {"title": ("un_free", "Çaylak", "#7f8c8d"), "badge": ("rz_free", "Rozetsiz", "#7f8c8d")}[key]
        first = {"id": free[0], "name": free[1], "price": 0, "desc": "Başlangıç", "tint": free[2], "tint2": None, "icon": None,
                 "rarity": "Sıradan", "src": "shop"}
        shop.append((key, CAT_TITLES[key], [first] + extra[key] + special[key]))
    return shop
