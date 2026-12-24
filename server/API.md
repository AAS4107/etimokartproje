# Etimokart API (sürüm 6.0)

Python sunucusu (`etimokart_server.py`) ve C# sunucusu (`EtimokartServer/`) **aynı API'yi** konuşur; tüm istemciler
(Kivy Android/PC, Tkinter, web sitesi, C# PC, C# Android) bu belgeye göre yazılmıştır.

* Taban adres: `https://api.etimokart.com.tr` (kendi adresin)
* İstek/yanıt: `application/json; charset=utf-8`. Gövde en çok **4096 bayt**, `Content-Length` zorunlu (chunked yok).
* Kimlik: giriş/kayıt sonrası gelen `token`, her istekte `Authorization: Bearer <token>` başlığıyla gönderilir. (365 gün geçerli, kullandıkça uzar, kullanıcı başına en çok 10 oturum.)
* Hata biçimi: HTTP durum kodu + `{"error": "Türkçe açıklama", "code": "kod"}`.
  Sık kodlar: `bad_request`(400) `bad_username`(400) `bad_password`(400) `unauthorized`(401) `bad_credentials`(401/403)
  `not_owned`(403) `not_friends`(403) `no_game`/`no_user`/`no_duel`/`no_item`/`no_request`(404) `name_taken`(409)
  `already_owned`(409) `no_hint`(409) `busy`/`opp_busy`/`invalid_invite`(409) `no_gold`(402) `too_fast`(429)
  `locked`(429) `rate_limited`(429) `too_large`(413) `server_error`(500). `unauthorized` gelirse istemci giriş ekranına döner.
* Tüm zaman değerleri saniyedir (ondalıklı olabilir). `expires_in`, `time_left`, `starts_in`, `next_in` **kalan süre**dir.

## Kullanıcı nesnesi (`user`)
```json
{"username":"Ali","total_score":300,"best_score":200,"title":"Çırak Dilbilimci",
 "next_title":{"need":500,"name":"Kelime Meraklısı"},          // en üst ünvanda null
 "rank":3,"total_players":42,"wins":1,"losses":0,"draws":0,
 "gold":50,"owned":{"avatar":["av_free"],"bg":["bg_free"],"frame":["fr_free"],"wstyle":["ws_free"],"fx":["fx_none"]},
 "active":{"avatar":"av_free","bg":"bg_free","frame":"fr_free","wstyle":"ws_free","fx":"fx_none"},
 "pending_friend_requests":0,"pending_duel_invites":0}
```
`gold`, `owned`, `active`, `pending_*` yalnızca kendi kullanıcın için gelir (`/api/me`, giriş, kayıt, mağaza).

## Hesap
| İstek | Gövde | Yanıt |
|---|---|---|
| `POST /api/register` | `{username,password}` | `{token,user}` - kullanıcı adı 2-20 karakter (a-z, Türkçe harfler, rakam, boşluk, `_ - . @`), şifre 6-72 karakter. 409 `name_taken` |
| `POST /api/login` | `{username,password}` | `{token,user}` - 401 `bad_credentials`; çok hata > 429 `locked` |
| `POST /api/logout` | – | `{ok:true}` |
| `GET /api/me` | – | `{user}` |
| `POST /api/delete_account` | `{password}` | `{ok:true}` - hesap ve tüm verileri kalıcı silinir |

Kullanıcı adı büyük/küçük harf (Türkçe kurallarıyla: `I>ı`, `İ>i`) ve fazla boşluk gözetmeden aranır.

## Tek kişilik oyun (kelimeyi, cevabı ve puanı SUNUCU hesaplar)
`word` nesnesi: `{"id":12,"shown":["alma"],"can_hint":true,"remaining":98}` (`shown`: gösterilecek evrim basamakları; ipucu alınınca `son hal` hariç hepsi gelir).

| İstek | Gövde | Yanıt |
|---|---|---|
| `POST /api/game/start` | `{level:"kolay"\|"orta"\|"zor", lives:true\|false}` | `{game_id,level,lives_enabled,lives,score:0,gold:0,word}` |
| `POST /api/game/guess` | `{game_id,guess}` | aşağıya bak |
| `POST /api/game/hint` | `{game_id}` | `{score,word}` (−25 puan; kelime başına 1 kez; 409 `no_hint`) |
| `POST /api/game/reveal` | `{game_id}` | `{result:"revealed",answer,score,lives,finished,word}` (−50 puan, −1 can) ya da `{result:"gameover",answer,score,lives:0,finished:true,summary}`; son kelimeyse `finished:true,summary,word:null` |
| `POST /api/game/finish` | `{game_id}` | `{summary}` (tekrar çağrılırsa aynı özet, puan bir daha eklenmez) |

`guess` yanıtları:
* `{result:"empty"}`
* `{result:"correct",gold,score,lives,finished:false,word}` (+100 puan; son kelimeyse `finished:true,summary,word:null`)
* `{result:"wrong",penalty,score,lives,finished:false}`
* `{result:"gameover",penalty,score,lives:0,answer,finished:true,summary}`

Kurallar: doğru +100; yanlış cezası Kolay 0 / Orta 5 / Zor 10 puan ve −1 can; canlar Kolay 10 / Orta 5 / Zor 3 (`lives:false` ise sınırsız);
altın: Kolay her 2. doğruda +10, Orta +10, Zor +20. Kelime görününce ilk tahmin en erken **1,2 sn** sonra, tahminler arası en az **0,4 sn** (`429 too_fast`).
Toplam puana yalnızca oyun BİTİNCE `max(0, oyun_puanı)` eklenir; 24 saatte en çok 20000 puan eklenir (`capped`).

`summary`: `{score,gold,correct,wrong,best,total,record,rank_up,reason,gain,capped,note?,answer?}`
(`rank_up`: yeni ünvan adı ya da `null`; `gain`: toplama gerçekten eklenen puan).

## Sıralama tablosu (herkese açık, giriş gerekmez)
`GET /api/leaderboard` > `[{username,total_score,best_score,wins,look:{avatar,frame,title,badge}}, ...]` (en çok 100, sunucuda 10 sn önbellek). `look` kuşanılan kozmetiklerin kısa özetidir.

## Mağaza (1000'den fazla kozmetik)
* Kategoriler: `avatar` (Resim) `bg` (Arka Resim) `frame` (Çerçeve) `wstyle` (Yazı) `fx` (Etki) `title` (Ünvan) `badge` (Rozet). Ürün: `{id,name,price,desc,tint,tint2,icon,rarity,src,owned,active,locked}`.
  `rarity`: Sıradan · Seyrek · Destansı · Ulu · Söylencesel. `src`: `shop` (satılık) | `pass` (Etimoyol ödülü) | `basarim` | `sezon` (aylık birinci). `src != shop` olanlar satın alınamaz (403 `not_for_sale`). `tint`: `#rrggbb` | `"rainbow"` | `null`.
* `GET /api/shop` (parametresiz, eski istemciler için) > `{gold, categories:[{key,title,items:[...]}]}` yalnızca temel ürünler + sahip olunanlar.
* `GET /api/shop?cat=avatar&page=1&per=24&q=sultan&rarity=Söylencesel&only=satilik|sahip|ozel&sort=fiyat|nadirlik|ad` > `{gold,tabs,cat,title,total,page,pages,items}` (sayfalı, süzgeçli tam katalog).
* `POST /api/shop/buy {item_id}` > `{message,user}` (satın alır ve kuşanır; 402 `no_gold`, 409 `already_owned`, 404 `no_item`, 403 `not_for_sale`)
* `POST /api/shop/equip {item_id}` > `{message,user}` (sahip olunan ürünü kuşanır; 403 `not_owned`)
* `user.look` kuşanılan ürünlerin özeti, `user.claimable` alınmayı bekleyen ödül sayısıdır.

## Etimoyol, başarımlar, seriler, aylık birincilik
Sezon = takvim ayı (Türkiye saati). Her ay Etimoyol sıfırlanır (kazanılan ürünler kalır). 50 kademe, kademe başına 100 jeton; ücretsiz yol + "Artı" yol (500 altın). Her ayın kendine özel ürünleri vardır.
Jeton: doğru kelime +2 (oyun başına en çok 100) · en az 5 doğrulu oyun +10 · kapışma galibiyeti +30 / beraberlik +15 / yenilgi +10 · günlük giriş ödülü +25 · günlük sınır 500 (giriş ödülü hariç).
* `GET /api/pass` > `{season,title,ends_in,jeton,tier,premium,premium_cost,rewards:[{tier,reached,free:{gold,jeton,item,claimed},premium:{...}}]}`
* `POST /api/pass/premium` (402 `no_gold`, 409 `already_premium`) · `POST /api/pass/claim {track:"free"|"premium",tier}` (403 `tier_locked` / `need_premium`, 409 `already_claimed`) · `POST /api/pass/claim_all`
* `GET /api/achievements` > `{achievements:[{key,name,desc,icon,target,value,done,claimed,reward}],done,total}` · `POST /api/achievements/claim {key | "hepsi"}`
* `GET /api/streaks` > giriş serisi, 7 günlük döngü, dönüm noktaları (7/14/30/60/100 gün), en uzun doğru serisi, kapışma galibiyet serisi · `POST /api/streaks/claim` (günde bir; 409 `already_claimed`)
* `GET /api/season` > bu ayın ilk 10'u, senin puanın/sıran, geçmiş birincilar. Her ayın sonunda **o ayın puan birincisine 1000 altın** + "Ayın Birincisi Rozeti" otomatik verilir (her ay bir kez; sunucu kapalı kalsa bile sonradan tamamlanır).
* Yönetici: `POST /api/admin/pass {username, jeton?, premium?}`

## Arkadaşlar
`entry` = `{username,total_score,title,online,wins,losses}`
* `GET /api/friends` > `{friends:[entry], incoming:[entry], outgoing:[entry]}`
* `POST /api/friends/request {username}` > `{status:"pending"|"accepted",message}` (karşı taraf zaten istek göndermişse otomatik kabul)
* `POST /api/friends/accept {username}` / `decline` / `remove` > `{message}`

## Canlı kapışma (istemci ~0,8 sn'de bir durumu yoklar)
Kurallar: sadece arkadaşlar; 10 tur; her tur 20 sn; tur arası 3 sn; başlamadan 3 sn geri sayım; bir turu ilk doğru bilen 1 puan alır;
yanlış tahminde 1,5 sn beklenir; 45 sn haber vermeyen taraf çekilmiş sayılır. Ödül: galibiyet +30, beraberlik +10, yenilgi +5 altın
(günde en çok 10 ödüllü kapışma; en az 3 tur oynanmamışsa çekilmede ödül/galibiyet yok).

* `POST /api/duel/invite {username,level}` > `{duel_id,message}`
* `GET /api/duels` > `{incoming:[{id,from,level,expires_in}], active:<id|null>, history:[{opponent,level,my_score,opp_score,result}]}` (`result`: win|lose|draw)
* `POST /api/duel/accept {duel_id}` > `{duel_id}` · `POST /api/duel/decline {duel_id}` > `{message}` · `POST /api/duel/cancel {duel_id}` > `{message}` (bekleyen daveti iptal eder / aktif kapışmayı bırakan yenik sayılır)
* `GET /api/duel/state?duel_id=N` > görünüm:
```json
{"id":7,"status":"active","phase":"round","level":"kolay","total":10,"round":3,"me":"Ali","opponent":"Veli",
 "my_score":1,"opp_score":2,"server_time":1764000000.5,"log":[{"answer":"su","winner":"a"}],
 "word":{"id":5,"shown":["suv"]},"time_left":14.2,"locked_for":0.0}
```
`phase` değerleri ve ek alanlar:
  * `pending` > `invited_by_me`, `expires_in`
  * `countdown` > `starts_in`
  * `round` > `word{id,shown}`, `time_left`, `locked_for`
  * `between` > `next_in`, `last:{answer,winner:"me"|"opp"|null}`
  * `finished` > `result:"win"|"lose"|"draw"`, `gold`
  * `declined` | `expired` | `cancelled` > kapışma başlamadan bitti
* `POST /api/duel/guess {duel_id,guess}` > `{result:"correct"|"wrong"|"locked"|"late"|"empty", locked_for?}`

## Sistem
`GET /api/health` > `{ok:true,version:"6.0"}`

## Güvenlik özeti (sunucu tarafı)
Puan/altın yalnızca sunucuda hesaplanır · scrypt (Python) / PBKDF2-SHA256 (C#) şifre özeti · rastgele oturum anahtarı, veritabanında yalnızca SHA-256 özeti ·
yanlış girişte kilit (5 hata/IP+kullanıcı > 5 dk, 30 hata/kullanıcı > 15 dk) · IP başına hız sınırları · 4 KB istek sınırı ·
parametreli SQL · tek aktif oyun · tahmin hız sınırı · günlük puan sınırı · kapışma ödül sınırı · CORS yalnızca izinli adreslere.

## İndirmeler
Dosyalar sunucudaki indirme klasöründedir (`ETIMOKART_DOWNLOAD_DIR`, varsayılan `/var/lib/etimokart/indir/`). Klasöre dosya atmak yeterlidir, yeniden başlatma gerekmez.
**`.aab` dosyaları yalnızca Yönetici modunda** görünür ve indirilir; klasördeki diğer tüm dosyalar (nokta ile başlayanlar hariç) herkese açıktır.
| Yöntem | Yol | Açıklama |
|---|---|---|
| GET | `/api/downloads` | `{files:[{name,size,admin_only}]}` (AAB listede görünmez) |
| GET | `/api/download/<dosya>` | dosyayı gönderir (Range destekli; IP başına saatte 60). `.aab` için `?t=<bilet>` şart |

## Yönetici modu
Giriş: `POST /api/admin/login {password}` > `{token, expires_in}` (şifre `ETIMOKART_ADMIN_PASSWORD`, varsayılan `Etimokart-Admin-2026`; 5 hatada 5 dk kilit; belirteç 12 saat geçerli, bellekte tutulur).
Tüm yönetici uçlarına `Authorization: Bearer <yönetici belirteci>` gönderilir. Yetkisiz isteğe `401/403` döner. (`ETIMOKART_ADMINS` listesindeki hesapların normal oturumu da kabul edilir.)

| Yöntem | Yol | Gövde / sorgu | Açıklama |
|---|---|---|---|
| POST | `/api/admin/login` | `{password}` | yönetici belirteci alır |
| POST | `/api/admin/logout` | - | belirteci kapatır |
| GET | `/api/admin/stats` | - | oyuncu, 24 saat aktif, oyun, kapışma, engelli sayıları |
| GET | `/api/admin/users?q=ad` | - | en son görülen 100 oyuncu |
| GET | `/api/admin/user?username=ad` | - | oyuncu ayrıntısı (eşyalar, kuşanılanlar, oturum sayısı) + eşya kataloğu |
| POST | `/api/admin/gold` | `{username, amount}` | altın ekler/düşürür (−100000...100000, 0'ın altına inmez) |
| POST | `/api/admin/score` | `{username, amount}` ya da `{username, set}` | toplam puanı artırır/kırar ya da kesin değer verir (0'ın altına inmez) |
| POST | `/api/admin/item` | `{username, item_id, action:"give"\|"take"}` | eşya verir/alır (ücretsiz varsayılan eşya alınamaz; kuşanılan eşya alınırsa varsayılana döner) |
| POST | `/api/admin/ban` | `{username, banned:true\|false}` | hesabı engeller (oturumları kapanır, giriş 403 `banned`) / engeli kaldırır |
| POST | `/api/admin/reset_password` | `{username, new_password}` | şifreyi değiştirir, eski oturumlar kapanır |
| POST | `/api/admin/delete_user` | `{username}` | oyuncuyu siler |
| GET | `/api/admin/logs` | `?kind=hepsi\|olay\|yonetici\|erisim\|hata&n=300&q=süzgeç` | sunucu günlüğü (son kayıtlar) + `error_log_tail` (hata.log sonu) |
| GET | `/api/admin/downloads` | - | indirme klasörünün tamamı (AAB dahil) + `slots` (bilinen 16 dosya yuvası: var/yok, boyut, tarih) + `max_upload` |
| GET | `/api/admin/upload_check?target=ad` | - | **1. adım (önce sorar):** hedef dosya var mı (boyut/tarih), yuvası hangisi; 10 dk'lık tek kullanımlık `ticket` verir. Hiçbir şey değişmez |
| PUT | `/api/admin/upload?target=ad&ticket=...` | ham dosya gövdesi (`Content-Length` şart) | **2. adım:** dosyayı yükler; aynı adlı dosya varsa atomik olarak yerini alır. Biletsiz istek 403 `confirm_required` |
| POST | `/api/admin/download_ticket` | `{name}` | 60 sn geçerli, tek kullanımlık indirme adresi (`{url}`) |

Dosya adları sunucuda tek yerde, `DOSYA_YUVALARI` listesinde (`SURUM` değişkeninden üretilir; `ETIMOKART_SURUM` ile değiştirilir). Site görünen adı, simgeyi ve sırayı `/api/downloads` yanıtından alır. Yükleme sınırı `ETIMOKART_MAX_UPLOAD_MB` (varsayılan 600). Dosyalar tek bir klasörde (`ETIMOKART_DOWNLOAD_DIR`) durur; sunucu her istekte klasörü listeler (`ls` gibi), kodda sabit dosya listesi yoktur.

Günlük dosyaları: olaylar ve yönetici işlemleri `olay.log` (2 MB'ta döner), hatalar `hata.log`; HTTP erişim kayıtları bellekte ve `journalctl -u etimokart` içinde.

## Etimozeka

Yalnızca etimoloji ve site kullanımı sorularını yanıtlayan yardımcı. Konu dışı sorular reddedilir.

- `POST /api/etimozeka` (giriş gerekir, dakikada 15 istek): `{"message": "..."}` döner `{"answer": "...", "source": "model|kilavuz|konu_disi|tanitim"}`.
- `GET /api/etimozeka/durum`: `{"enabled", "model_ready", "model"}`.

Etimoloji yanıtları yerel Ollama modelinden (varsayılan `qwen2.5:0.5b`, yaklaşık 1 GB RAM) gelir. Model yoksa hazır yanıtlar kullanılır. Ayarlar: `ETIMOKART_AI`, `ETIMOKART_AI_URL`, `ETIMOKART_AI_MODEL`.

## Kelime doğrulama ve kaynaklar

- `GET /api/sources` — Kaynakça ekranının verisi: kullanılan sözlükler (ad + adres), seviye başına kelime sayısı (`word_count`), doğrulanmış kelime sayısı (`verified_count`) ve Nişanyan ile Etimoloji Türkçe arasındaki örtüşmeye dair not.
- Oyun yanıtlarında (`/api/game/guess` doğru/oyun sonu, `/api/game/reveal`) `info` alanı bulunur: `{dil, anlam, kaynaklar:[{ad,url}], bagimsiz}`. Kelime yalnızca elle yazılmış eski listeden geliyorsa `info` boş olabilir.
- Doğrulanmış kelimeler `server/kelime_sonuc.json` içindedir; `tools/kelime_dogrula.py` betiği ve `.github/workflows/kelime-dogrula.yml` iş akışı bunu üretir. Bir kelime, aday listedeki köken diliyle en az **üç** sözlük eşleşirse sayılır (TDK, Nişanyan, Etimoloji Türkçe, Türkçe ve İngilizce Vikisözlük). Zincirin ara biçimleri öğretici amaçlıdır; doğrulanan şey köken dilidir.
- Seviye ataması: zincirdeki ilk biçim güncel kelimeye ne kadar benziyorsa o kadar kolay sayılır (en az benzeyen %30 zor, sonraki %32 orta, kalanı kolay).

## Rastgele rakip (kapışma)

- `POST /api/duel/random` `{level}` — aynı seviyede sırada bekleyen biri varsa hemen eşleşir ve kapışma başlar: `{matched:true, duel_id, opponent}`. Yoksa sıraya girer: `{matched:false, waiting:true}`. Sıra yalnızca bellektedir, 90 sn sonra kendiliğinden düşer.
- `POST /api/duel/random_cancel` — sıradan çıkar.
- `GET /api/duels` yanıtında `searching` alanı (`{level}` ya da `null`) arama sürerken dolu gelir; eşleşme olunca `active` dolar.

## Hesap güvenliği

- `POST /api/register` yanıtı artık tek seferlik `recovery_code` içerir (16 karakter, `ABCD-EFGH-JKLM-NPQR`). Sunucuda yalnızca özeti saklanır.
- `POST /api/recover` `{username, recovery_code, new_password}` — şifreyi unutanlar için. Başarılıysa tüm oturumlar kapanır, yeni oturum ve yeni kurtarma kodu döner. Hatalı denemeler kilitlenir.
- `POST /api/recovery/new` `{password}` — yeni kurtarma kodu üretir (eskisi geçersiz olur).
- `POST /api/change_password` `{old_password,new_password}` — şifre değişince bu oturum dışındaki oturumlar kapanır.
- `POST /api/logout_all` — tüm cihazlardaki oturumları kapatır.
- `GET /api/security` — son güvenlik hareketleri (IP'nin yalnızca ilk iki bölümü saklanır), açık oturum sayısı, kurtarma kodu var mı.
- Çok bilinen şifreler (`123456`, `password`, `qwerty`…), kullanıcı adıyla aynı şifreler ve en çok iki farklı karakterden oluşan şifreler reddedilir (`weak_password`).
