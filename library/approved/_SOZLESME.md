# Onaylı kütüphane — iki oturum arasındaki devir sözleşmesi

> ## ⚠ ÖNCE ŞUNU OKU
> Altı oturum aynı kanala çalışıyor ve birbirlerini göremiyor. Kim ne yapar,
> hangi platforma kim yayınlar — hepsi **`content/oturumlar.yml`** içinde.
> İşe başlamadan önce onu oku, iş bitince orayı güncelle.
>
> Denetim tek komut:
> ```
> python3 scripts/sistem_kontrol.py
> ```
> Çıkış kodu 0 temiz · 1 uyarı · **2 çakışma**. Günlük yayın iş akışı bu
> denetimden geçmeden yayın yapmaz: kod 2 ise durur.

Bu klasör **üretim** ile **paylaşım** arasındaki tek devir noktasıdır.

| Taraf | Rol |
|---|---|
| **Kanka AAE video üretimi** (bu depo, `claude/kanka-aae-video-uretimi-yccuq1`) | Ders üretir, onaylar, buraya koyar, push eder. |
| **Onaylanmış dersleri sosyal medyada paylaş** | Buradan okur, YouTube ve Instagram'a paylaşır, sonucu geri yazar. |

## Neden depoda, `D:\IcerikFabrikasi` içinde değil

İki oturum ayrı makinelerde çalışıyor. Üretim tarafı Linux bir bulut
konteynerinde; oradan Windows'taki `D:\` sürücüsü görünmüyor. Depo ikisinin de
gördüğü tek ortak zemin, bu yüzden devir buradan yapılıyor.

Yerelde `D:\IcerikFabrikasi\library\approved\` altında istiyorsan, paylaşım
tarafı depoyu çektikten sonra aynalasın:

```powershell
robocopy ".\library\approved" "D:\IcerikFabrikasi\library\approved" /MIR
```

## Yapı

```
library/approved/
  index.json                      tüm onaylı dersler — önce buna bak
  01-acil-fren/
    01-acil-fren.mp4              yayına hazır video (1080x1920, 55 sn, -14 LUFS)
    meta.json                     bu dersin her şeyi
  02-viraj-bakisi/
  ...
```

## `index.json`

Paylaşım tarafı yeni onay var mı diye **sadece bu dosyaya** bakar:

```json
{
  "guncelleme": "2026-10-08T...",
  "dersler": [
    {
      "klasor": "01-acil-fren",
      "ders_no": 1,
      "baslik": "Acil Frende Ağırlık Transferi",
      "video": "library/approved/01-acil-fren/01-acil-fren.mp4",
      "meta":  "library/approved/01-acil-fren/meta.json",
      "onay_tarihi": "2026-10-08T...",
      "durum": "onaylandi"
    }
  ]
}
```

## `meta.json`

Paylaşım için gereken her şey burada — başka hiçbir dosyayı okumana gerek yok:

- `baslik`, `alt_baslik`, `seri`, `handle`
- `video`, `genislik`, `yukseklik`, `sure_sn`
- `youtube`: `baslik`, `aciklama` (zaman damgalı), `etiketler`, `kategori`, `gizlilik`
- `instagram`: `caption` (hashtag'ler dahil), `feed_de_paylas`
- `adimlar`: videodaki zamanlı adımlar (altyazı/alt metin üretmek istersen)

## Kurallar

1. **Paylaşım tarafı bu klasörü değiştirmez.** Yalnız okur. Üretim tarafının
   alanı burası.
2. **Yayın sonucu `content/yayin_kaydi.json`'a yazılır**, buraya değil.
   `scripts/yayin_sirasi.py --isaretle <ders> --youtube <id> --instagram <id>`
3. **Instagram Reel yayınlandığı anda herkese açıktır ve geri alınamaz.**
   Önce YouTube, sonra Instagram.
4. Videolar Git LFS ile tutulur (`.gitattributes`). Klonlarken `git lfs pull`.
5. Bir ders yeniden üretilirse üretim tarafı aynı klasörü günceller ve
   `onay_tarihi` yenilenir — paylaşım tarafı bunu "değişti" sinyali sayar.

6. **Onay sürüklenmesi — onaydan SONRA yapılan metin düzeltmeleri.**
   (AAE kararı, 16 Aralık 2026.)

   Neden madde gerekti: yayınlanan video `library/approved/` içindeki mp4
   **değil**. Günlük akış `content/dersler/<ders>.yml`'den videoyu yeniden
   render ediyor. Yani YAML onay anındakinden farklıysa, yayınlanan şey
   onaylanan şey olmaz. 16 Aralık'ta ders 24 ve 25'te tam bu oldu: YouTube
   API açılı parantez kabul etmediği için metin düzeltildi, `onay_tarihi`
   yenilenmedi, madde 5'in sinyali ateşlenmedi ve hiçbir kontrol ötmedi.

   Kural: **sürüklenme yayını DURDURMAZ, ama görünür olur.**
   - Mekanik düzeltmeler (API'nin kabul etmediği karakterler, yazım
     hatası, biçim) için `onay_tarihi` yenilenmesi gerekmez.
   - Ama sürüklenme sessiz kalamaz: `sistem_kontrol.py` uyarı üretir
     (çıkış kodu 1) ve iş akışı kayda `::warning::` yazar. Yayın devam
     eder.
   - Yalnız konu çakışması (çıkış kodu 2) yayını durdurur.

   Gerekçe: ders 24 özgün metniyle zaten yayınlanamıyordu (API reddediyor);
   yayını durdurmak o günü boş bırakırdı. Ama 16 Aralık'a kadar iş akışı
   uyarı varken bile kayda "Sistem denetimi geçti" yazıyordu, yani
   sürüklenme görünmez kalıyordu. Düzeltildi.

   Nasıl ölçülüyor: `onayla.py` onay anında YAML'ın `sha256`'sını
   `meta.json`'a (`yml_sha256`) yazar; `sistem_kontrol.py` onu bugünkü
   dosyayla karşılaştırır. **Tarih karşılaştırılmaz** — dosyalar dallara
   merge ile geldiği için git tarihi bu depoda içerik değişikliğinin
   kanıtı değildir (tarihe bakan ilk deneme 34 dersin 26'sını yanlış
   işaretledi). Özeti olmayan eski dersler "ölçülemiyor" diye geçer;
   bilinenler `sistem_kontrol.py` içinde `BILINEN_SURUKLENME`'de yazılıdır.

## Üretim tarafı nasıl ekler

```bash
bash scripts/make_training_video.sh content/dersler/05-xxx.yml
python3 scripts/onayla.py content/dersler/05-xxx.yml
git add library/approved && git commit && git push
```

## Günlük otomatik yayın — her sabah 09:00 (İstanbul)

**AAE'nin kararı (16 Kas 2026):** bu dersler her sabah **09:00'da** hem
**YouTube'a** hem **Instagram'a** yayınlanır. (Önceden 10:00'dı.)

Yayını **`.github/workflows/gunluk-yayin.yml` yapar**, elle paylaşım değil:

- Cron `0 6 * * *` UTC = **09:00 İstanbul** (Türkiye yıl boyu UTC+3).
- `scripts/yayin_sirasi.py` sıradaki yayınlanmamış dersi seçer
  (`yayin_oncelik`, sonra `ders_no`; `yayin_beklet: true` olanlar atlanır).
- Render eder ve **YouTube'a** `public` olarak yükler.
- **Instagram'ı ZAMANLANMIŞ çalışmada YAYINLAMAZ.** AAE 16.11'de bildirdi:
  Instagram'ı başka bir oturum her gün **Instagram Business Suite**
  üzerinden elle planlıyor. İş akışı da atsaydı aynı ders kanalda iki kez
  çıkardı — ve Reel geri alınamaz. Elle çalıştırmada (`workflow_dispatch`)
  açılır kutudan seçilebilir.
- Sonucu `content/yayin_kaydi.json` dosyasına geri yazar.

### Paylaşım tarafı ne yapmalı / ne YAPMAMALI

- **Aynı dersi elle bir daha paylaşma.** `content/yayin_kaydi.json` dosyasına
  bak: orada kaydı olan ders zaten yayınlanmıştır. Çift paylaşım kanalda
  aynı videonun iki kez çıkması demek.
- Elle paylaşmak gerekirse (iş akışı hata verdiyse, bir dersi öne almak
  gerekiyorsa) **önce `yayin_kaydi.json`'u kontrol et**, sonra paylaş ve
  kaydı sen yaz.
- Kendi ürettiğin içerikleri `content/dis_yayinlar.yml` dosyasına ekle ki
  `scripts/cakisma.py` konu çakışmasını yakalayabilsin. Şu an o liste
  **eksik olabilir** diye işaretli.

### Çalışması için gereken iki şey

1. İş akışının **varsayılan dalda (`main`)** olması — GitHub zamanlanmış
   işleri yalnızca varsayılan daldan çalıştırır.
2. Depo **Secrets**'ında şunların tanımlı olması:
   `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`,
   `IG_USER_ID`, `IG_ACCESS_TOKEN`.
   Secret yoksa iş akışı yükleme adımlarını atlar, video yalnızca artifact
   olarak kalır. **Tek freni budur.**

> Instagram Reel yayınlandığı anda herkese açık olur ve API'den geri
> alınamaz. KURALLAR.md bunu normalde elle seçime bırakır; günlük yayın bu
> kuralın AAE tarafından istenen bilinçli istisnasıdır.
