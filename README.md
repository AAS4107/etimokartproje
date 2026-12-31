# Etimokart

## Sunucuyu kurmak (Ubuntu ya da Debian)
```bash
unzip Etimokart_Tam.zip && cd Etimokart
sudo bash install.sh
```
`install.sh` tek başına yeter: sunucu, site, nginx, yedek, Supabase, yönetici hesabı, HTTPS içinde gömülüdür.
Otomatik yaptıkları: e-posta `etimokart@gmail.com` (HTTPS sertifikası dahil) · Supabase adresi + anahtar girilir ve denenir · `etimokart@gmail.com` yönetici hesabı rastgele şifreyle açılır (şifre ekrana yazılır, `/root/etimokart_yonetici.txt`) · dolu port/apache2/apt kilidi/CRLF sorunları çözülür.
Değiştirmek için (hepsi isteğe bağlı): `ALAN_ADI=alanadin.com YONETICI=ad EPOSTA=mail SUPABASE_ANAHTAR=sb_secret_... sudo -E bash install.sh`
Diğer komutlar: `sudo bash install.sh tani` · `sudo bash install.sh supabase` · `sudo bash install.sh kaldir`.
Hata olursa kurulum durur ve rapor otomatik `/root/etimokart_hata.txt` dosyasına yazılır (içeriğini gönder).

## Supabase (bir kez elle: SQL)
Supabase > SQL Editor'de `tools/supabase_yedek.sql` içeriğini çalıştır (install.sh tablo yoksa SQL'i ekrana basar). Publishable anahtar yalnızca-ekleme modunda çalışır (yedek eklenir, o anahtarla okunamaz/silinemez); eski yedekleri Supabase'deki pg_cron işi 2 gün sonra siler.

## Yedek klasörü

Sunucu her girişte, kayıtta ve oyun sonunda veritabanını `/var/lib/etimokart/yedek/son.db` dosyasına yazar. `install.sh` bu klasörü ya da kendi yanında bir `yedek/` klasörünü bulursa yüklenip yüklenmeyeceğini sorar. Başka sunucuya taşımak için `son.db` dosyasını yeni sunucuda `install.sh` yanındaki `yedek/` klasörüne koyman yeter.

## Uygulamalar
Android, Windows, Linux ve macOS uygulamaları ayrı depoda (`etimokartderletam`) derlenir. Uygulamalar varsayılan olarak `https://api.etimokart.com.tr` adresine bağlanır.

## Dosya indirme ve Yönetici modu
* Sitedeki İndir sayfası, sunucunun indirme klasöründeki dosyaları listeler (`/var/lib/etimokart/indir/`). `Etimokart-1.0-Android.apk` en üstte öne çıkar.
  Dosyaları (APK, AAB, EXE, DMG, DEB, RPM...) `install.sh`'ın yanındaki `indir/` klasörüne koyup (klasör boş gelir) `sudo bash install.sh` çalıştırabilir ya da doğrudan o klasöre kopyalayabilirsin (yeniden başlatma gerekmez).
* `Etimokart-1.0-Android.aab` herkese açık listede görünmez ve indirilemez; yalnızca Yönetici modunda (Dosyalar sekmesi) indirilir.
* Yönetici modu: sitenin en altındaki bağlantı. Şifre `Etimokart-Admin-2026` (değiştirmek için `/etc/etimokart.env` içinde `ETIMOKART_ADMIN_PASSWORD=...` yaz, `sudo systemctl restart etimokart`).
  Dosyalar sekmesi: 16 dosya yuvası (APK, AAB, Windows, macOS, Linux, Chromebook, Raspberry Pi) için Yükle / Değiştir. Önce sorar (dosya var mı, boyutu/tarihi), onaylarsan aynı adlı dosyanın yerini alır; ya da listeden hangi dosya olduğunu seçip yüklersin.
  Oyuncular: altın/puan ver-kır, eşya ver-al, şifre sıfırla, engelle, sil · Sunucu logları (olaylar, yönetici işlemleri, hatalar, HTTP erişimi) · Dosyalar.

## Etimoyol, başarımlar, seriler ve mağaza
* Etimoyol (üst menü): her ay yenilenen 50 kademeli ödül yolu (ücretsiz, Artı ve Artı Artı), Başarımlar (56 başarım), Seriler (günlük giriş ödülü, 7/14/30/60/100 gün bonusları, doğru ve galibiyet serileri) ve Aylık Birinci: her ay en çok puan toplayana 1000 altın + rozet otomatik verilir. Hesabınla siteye girip ödülleri alırsın.
* Etimozeka (üst menü): yalnızca etimoloji ve site kullanımı sorularını yanıtlayan yardımcı. Kurulum RAM'e göre küçük bir yerel model (Ollama) seçer: 400 MB altı için smollm2:135m (92 MB), 1 GB altı için smollm2:360m (q4), daha fazlası için qwen2.5:0.5b. Kurmamak için `sudo ETIMOZEKA=hayir bash install.sh`, sonradan kurmak için `sudo bash install.sh etimozeka`.
* Mağaza: çok sayıda satılık kozmetik (Resim, Arka Resim, Çerçeve, Yazı, Etki, Ünvan, Rozet), nadirlik: Sıradan'dan Ulu'ya; arama, süzgeç ve sayfalama var. Kozmetikler profilde, sıralama tablosunda ve oyunda görünür.
* Kataloğu değiştirmek: `server/katalog.py` (ürün üretimi), `server/gecis.py` (Pass ödülleri, başarımlar, seri ödülleri). Testler: `cd server/tests && PYTHONPATH=.. python3 test_server.py`.

## DNS (A / AAAA kaydı)
Alan adını doğrudan sunucuya yönlendir: DNS panelinde `@`, `www`, `api` için A (IPv4) ve/veya AAAA (IPv6) kaydı ekle. Cloudflare kullanıyorsan bulutu gri (yalnızca DNS) yap; HTTPS sertifikasını `install.sh` kendisi alır. Router/güvenlik duvarında 80 ve 443 portları sunucuya yönlendirilmiş olmalı.

## Klasörler
`server/` API · `site/` web sitesi + nginx · `tools/` yedek, SQL, tanı · `install.sh` hepsini kuran tek dosya.
Testler: `python3 -I server/tests/test_server.py`
