"""Etimoyol, başarımlar ve seri ödülleri (yalnızca veri/kural; veritabanı işleri sunucudadır)."""
import katalog

TIERS = 50
JETON_PER_TIER = 100
PREMIUM_COST = 500
DAILY_JETON_CAP = 500
MONTHLY_WINNER_GOLD = 1000
MONTH_NAMES = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

# jeton kaynakları
JETON_PER_CORRECT = 2
JETON_GAME_BONUS = 10
JETON_DUEL = {"win": 30, "draw": 15, "lose": 10}
JETON_DAILY = 25

DAILY_GOLD = [10, 15, 20, 25, 30, 40, 75]
DAILY_JETON_BONUS = [0, 0, 0, 0, 0, 0, 75]
STREAK_MILESTONES = {7: {"gold": 100}, 14: {"gold": 200}, 30: {"gold": 500, "jeton": 200},
                     60: {"gold": 1000}, 100: {"gold": 2000, "item": "ba_yuzuncu_gun"}}


def season_theme(month):
    return katalog.SEASON_THEMES[month][0]


def tier_rewards(month, tier):
    """{'free': {...}|None, 'premium': {...}|None} - ödül: {'gold': n, 'item': id}."""
    free = {"gold": 25 + 5 * (tier // 10)}
    free_items = {10: "rf", 20: "wf", 30: "af", 40: "ff", 50: "xf"}
    if tier in free_items:
        free["item"] = "px%02d_%s" % (month, free_items[tier])
    prem_items = {5: "rz", 10: "ws", 15: "fr", 20: "fx", 25: "a2", 30: "bg", 35: "f2", 40: "un", 45: "r2", 50: "av"}
    prem = {"gold": 40}
    if tier in prem_items:
        prem = {"gold": 100, "item": "px%02d_%s" % (month, prem_items[tier])}
    return {"free": free, "premium": prem}


def _fam(prefix, name, desc, icon, stat, targets, golds, jetons, items=None):
    out = []
    roman = ["I", "II", "III", "IV", "V", "VI"]
    for i, t in enumerate(targets):
        out.append({"key": "%s%d" % (prefix, i + 1), "name": "%s %s" % (name, roman[i]), "desc": desc.format(n=t), "icon": icon,
                    "stat": stat, "target": t, "gold": golds[i], "jeton": jetons[i], "item": (items or {}).get(i)})
    return out


ACHIEVEMENTS = (
    _fam("kelime", "Kelime Avcısı", "Toplam {n} kelimeyi doğru bil", "🏹", "correct_total", [10, 100, 500, 2000, 10000],
         [20, 50, 150, 400, 1500], [20, 40, 80, 150, 300], {3: "ba_kelime_avcisi"}) +
    _fam("oyun", "Oyun Kurdu", "{n} oyun bitir", "🎮", "games_total", [1, 10, 50, 200, 1000],
         [10, 40, 120, 350, 1000], [10, 30, 80, 150, 300], {0: "ba_ilk_adim", 4: "ba_kristal_yazi"}) +
    _fam("seri", "Seri Yakalayıcı", "Bir oyunda üst üste {n} doğru yap", "🔥", "best_correct_streak", [5, 10, 20, 35, 50],
         [15, 40, 100, 300, 800], [10, 25, 60, 120, 250], {4: "ba_seri_kral"}) +
    _fam("kapisma", "Kapışma Savaşçısı", "{n} kapışma kazan", "⚔️", "wins", [1, 5, 25, 100, 500],
         [20, 60, 200, 600, 2000], [20, 40, 100, 200, 400], {3: "ba_kapisma_sampiyon"}) +
    _fam("gun", "Sadık Oyuncu", "{n} gün üst üste giriş serisi yap", "📅", "best_login_streak", [3, 7, 14, 30, 100],
         [20, 60, 150, 400, 1500], [20, 50, 100, 200, 500], {3: "ba_sadik_oyuncu"}) +
    _fam("kusursuz", "Kusursuz Oyun", "Hiç yanlış yapmadan {n} oyun bitir (en az 10 doğru)", "💎", "perfect_games", [1, 5, 25, 100],
         [30, 100, 400, 1200], [30, 60, 150, 300], {1: "ba_mukemmel", 3: "ba_altin_tugra"}) +
    _fam("puan", "Puan Ustası", "Toplam {n} puana ulaş", "⭐", "total_score", [1000, 5000, 20000, 100000],
         [30, 120, 500, 2000], [30, 60, 150, 400], {3: "ba_bozkurt_ruhu"}) +
    _fam("koleksiyon", "Koleksiyoncu", "Mağazadan {n} ürüne sahip ol", "🗃️", "owned_count", [10, 30, 75, 150, 300],
         [30, 100, 300, 800, 2500], [20, 50, 100, 200, 400], {2: "ba_koleksiyoncu"}) +
    _fam("alisveris", "Gösterişli Alıcı", "{n} ürün satın al", "🛍️", "purchases", [1, 10, 50, 100],
         [10, 80, 300, 800], [10, 40, 100, 200], {3: "ba_havai_sultan"}) +
    _fam("zor", "Zor Seviye Ustası", "Zor seviyede {n} kelime bil", "🧗", "correct_zor", [50, 250, 1000],
         [60, 300, 1200], [40, 100, 250], {2: "ba_kizil_elma"}) +
    _fam("dost", "Can Dost", "{n} arkadaş edin", "🤝", "friends", [1, 5, 20],
         [15, 80, 300], [10, 50, 120], {0: "ba_dost"}) +
    _fam("galip", "Yenilmez", "Üst üste {n} kapışma kazan", "🛡️", "best_win_streak", [3, 5, 10],
         [50, 150, 500], [30, 60, 150], {}) +
    _fam("gecis", "Etimoyol Ustası", "Etimoyol'da {n}. kademeye ulaş (tek sezonda)", "🎫", "best_pass_tier", [10, 25, 50],
         [50, 200, 800], [0, 0, 0], {2: "ba_pass_ustasi"}) +
    _fam("ay", "Ayın Yıldızı", "Bir ayın puan birincisi ol", "🥇", "month_wins", [1, 3],
         [500, 2000], [200, 500], {1: "ba_efsane_tac"})
)
ACH_BY_KEY = {a["key"]: a for a in ACHIEVEMENTS}


# --- Günlük görevler: her gün havuzdan 3 görev seçilir (herkes için aynı), tamamlanınca ödül alınır.
# stat: dogru (doğru cevap), zor_dogru (zor seviyede doğru), oyun (biten oyun), kombo (tek oyunda üst üste doğru),
#       kapisma (biten kapışma), galibiyet (kazanılan kapışma)
GOREV_HAVUZU = (
    {"key": "g_dogru10", "name": "Kelime Avcısı", "desc": "Bugün 10 doğru cevap ver.", "stat": "dogru", "target": 10, "gold": 20, "jeton": 20},
    {"key": "g_dogru25", "name": "Etimoloji Kaşifi", "desc": "Bugün 25 doğru cevap ver.", "stat": "dogru", "target": 25, "gold": 45, "jeton": 40},
    {"key": "g_dogru5", "name": "Isınma Turu", "desc": "Bugün 5 doğru cevap ver.", "stat": "dogru", "target": 5, "gold": 10, "jeton": 10},
    {"key": "g_zor5", "name": "Zorlu Yol", "desc": "Zor seviyede 5 doğru cevap ver.", "stat": "zor_dogru", "target": 5, "gold": 40, "jeton": 40},
    {"key": "g_zor10", "name": "Dağ Tırmanışı", "desc": "Zor seviyede 10 doğru cevap ver.", "stat": "zor_dogru", "target": 10, "gold": 70, "jeton": 60},
    {"key": "g_oyun3", "name": "Üç Tur Birden", "desc": "Bugün 3 oyun bitir.", "stat": "oyun", "target": 3, "gold": 25, "jeton": 25},
    {"key": "g_oyun1", "name": "Günün İlk Oyunu", "desc": "Bugün 1 oyun bitir.", "stat": "oyun", "target": 1, "gold": 10, "jeton": 10},
    {"key": "g_kombo5", "name": "Ateş Hattı", "desc": "Tek oyunda üst üste 5 doğru yap.", "stat": "kombo", "target": 5, "gold": 30, "jeton": 30},
    {"key": "g_kombo8", "name": "Durdurulamaz", "desc": "Tek oyunda üst üste 8 doğru yap.", "stat": "kombo", "target": 8, "gold": 55, "jeton": 50},
    {"key": "g_kapisma1", "name": "Meydan Okuma", "desc": "Bugün 1 kapışma oyna.", "stat": "kapisma", "target": 1, "gold": 25, "jeton": 25},
    {"key": "g_galibiyet1", "name": "Kapışma Şampiyonu", "desc": "Bugün 1 kapışma kazan.", "stat": "galibiyet", "target": 1, "gold": 50, "jeton": 50},
)
GOREV_BY_KEY = {g["key"]: g for g in GOREV_HAVUZU}
GOREV_SAYISI = 3
GOREV_SANDIK = {"gold": 60, "jeton": 60}   # üç görevi de tamamlayınca


def bugunun_gorevleri(gun):
    """Gün anahtarına (YYYY-MM-DD) göre 3 farklı türden görev seçer; aynı gün herkes için aynıdır."""
    import random
    rnd = random.Random("etimokart-" + gun)
    havuz = list(GOREV_HAVUZU)
    rnd.shuffle(havuz)
    secilen, turler = [], set()
    for g in havuz:
        if g["stat"] in turler:
            continue
        secilen.append(g)
        turler.add(g["stat"])
        if len(secilen) == GOREV_SAYISI:
            break
    return secilen
