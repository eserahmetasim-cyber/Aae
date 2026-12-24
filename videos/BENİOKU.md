# videos/ — gerçek çekim buraya

Bu dizine koyduğun her video, derslerde **gerçek çekim** olarak
kullanılabilir. İki yol var:

## 1. Dersin tamamı gerçek çekim
Ders dosyasına yaz:

```yaml
kaynak: videos/surus.mp4
baslangic: 12        # klibin kaçıncı saniyesinden başlasın
```

Bu zaten çalışıyordu, yeni bir şey değil.

## 2. Karma kurgu — gerçek çekim + 3B sahne kesmeli (YENİ)
Ders dosyasında `sahne:` kalır, yanına `cekimler:` eklenir:

```yaml
sahne: banket
baslangic: 0          # karma kurguda 0 olmak ZORUNDA
cekimler:
  - t: 0              # dersin zaman çizgisinde nerede başlıyor
    sure: 4           # kaç saniye sürüyor
    dosya: videos/viraj.mp4
    basla: 23.5       # klibin kaçıncı saniyesinden alınacak
    kirp: merkez      # merkez | ust | alt (16:9 → 9:16 kırpması)
    kunye: "Kendi çekimim · 2026"
  - t: 45
    sure: 6
    dosya: videos/kapanis.mp4
    basla: 4.0
    kunye: "Kendi çekimim · 2026"
```

Listede olmayan her an 3B sahneden gelir. `scripts/kurgu.py` bunu
tek bir kaynak videoda birleştirir, `make_training_video.sh`
kaplamaları onun üstüne basar.

## AAE'nin seçtiği düzen: giriş + kapanış (17 Aralık)

Gerçek çekim **yalnız girişte ve kapanışta**, ölçümlü kısım 3B
kalıyor. Sebep: hiçbir gerçek kare bir iddiaya kanıt gibi
durmasın. Atmosferi gerçek görüntü verir, sayıyı 3B taşır.

55 saniyelik bir derste fazlar 4, 12, 20, 28, 36, 45'te başlıyor.
Buna göre standart yerleşim:

```yaml
cekimler:
  - { t: 0,  sure: 4, dosya: videos/giris.mp4,   basla: 0,  kunye: "..." }
  - { t: 50, sure: 5, dosya: videos/kapanis.mp4, basla: 0,  kunye: "..." }
```

Neden tam bu iki aralık:

- **0-4 sn**: başlık kartının olduğu yer. Henüz hiçbir faz
  etiketi yok, yani hiçbir sayı gerçek görüntünün üstüne binmiyor.
- **50-55 sn**: son faz 45'te başlıyor, kural paneli 5 saniye
  okunuyor, sonra son 5 saniye gerçek yola çıkıyor. Adım yazısı
  kaplama aşamasında basıldığı için kural **gerçek görüntünün
  üstünde okunmaya devam ediyor**; kaybolan yalnız 3B panel.

Toplam 9 / 55 saniye, yani %16 gerçek çekim.

## DİKKAT: onaylanmış bir derse çekim eklemek

`cekimler` eklemek ders dosyasını değiştirir, dolayısıyla
`meta.json`'daki `yml_sha256` ile uyuşmaz ve **onay sürüklenmesi
kontrolü uyarı verir** (sözleşme madde 6). Bu doğru davranış:
onayladığın videodan farklı bir video yayına çıkıyor demektir.

Doğrusu: onaylanmış dersi değiştirmek yerine yeni sürüm olarak
üretip tekrar onaya sunmak, ya da çekimleri **yeni** derslerden
itibaren kullanmak.

## Değişmeyen üç kural

1. **Ses her zaman 3B sahneden gelir.** Klibin kendi sesi
   kullanılmaz: kesme anında motor sesi kesilirdi ve stok klibin
   ses pistinin lisansı ayrı bir mesele.
2. **Her gerçek klibin künyesi ekrana basılır** (`kunye:`), 3B
   sahnenin rozetiyle aynı banda. Bu seri kaynağını gösterir;
   görüntünün kaynağı da kaynaktır.
3. **Gerçek klibe de sinema katmanı uygulanır** (grain, vinyet,
   hafif renk sıcaklığı), yoksa kesme yerinde iki ayrı film
   izleniyormuş gibi oluyor.

## Ölçüm

```
python3 scripts/olcum/kurgu_olc.py <karma.mp4> <sahne.mp4>
```

Dört şeyi ölçer: çekim anlarında kare 3B'den farklı mı, sahne
anlarında aynı mı (kesmeler zaman çizgisini kaydırmamış), ses 3B
sahneden mi geliyor, ölçüler doğru mu. Her kontrolün yanında
"bu kontrol bozuk girdide ötüyor mu" sınaması var.

## Biçim — DİKEY ÇEK

Ne olursa olsun çalışır: kurgu.py her şeyi 1080x1920 / 30 fps'e
çevirir, 24 fps'i de düzeltir. **Döndürme etiketi sorun değil** —
telefon ve aksiyon kamerası kayıtları çoğu zaman yatay saklanıp
90° etiketiyle dikey gösterilir; ölçtüm, doğru çıkıyor ve hiç
kırpılmıyor.

Asıl mesele kırpma kaybı. Hedef 9:16 olduğu için yatay çekimin
büyük kısmı çöpe gidiyor (hesaplandı):

| kaynak | ölçek | atılan alan |
|---|---|---|
| dikey 9:16 (1080x1920) | 1,00 | **%0** |
| dikey 4:5 (1080x1350) | 1,42 | %30 |
| kare 1:1 | 1,78 | %44 |
| yatay 4:3 (1440x1080) | 1,78 | %58 |
| yatay 16:9 (1920x1080) | 1,78 | **%68** |

Yani 16:9 çektiysen karenin üçte ikisi gidiyor; motor kadrajın
ortasında değilse kaybolabilir. kurgu.py kayıp %25'i geçince
uyarı basıyor, sessizce yutmuyor.

**Öneri:** telefonu dik tut, ya da aksiyon kamerasını dikey moda
al. Kask kamerası ve gidon kamerası iyi sonuç veriyor. Yatay
çekmek zorundaysan `kirp: ust|merkez|alt` ile hangi şeridin
kalacağını seçebilirsin.

---

# ÇEKİM LİSTESİ — AAE'ye (24 Aralık)

AAE: "kendi çekimimi vereceğim". Hat hazır ve sınandı; eksik olan
tek şey dosya. Aşağısı ne çekilmesi gerektiğini söylüyor.

## Dosyayı nasıl ulaştırırsın

İki yol:
1. **Remote Control** — Claude masaüstü uygulamasında Ayarlar →
   Claude Code → Remote Control'den bir klasör paylaş. Ben oradan
   alırım.
2. **Depoya koy** — dosyayı `videos/` altına koyup it. 100 MB üstü
   dosyalar için git-lfs gerekir; 50 MB altında tutmak en kolayı
   (55 saniyelik 1080p bir klip ~8 MB).

Geldiğinde ilk iş: `python3 scripts/cekim_al.py` — dosyayı açmadan
ölçülerini, kırpma kaybını ve kullanılabilir olup olmadığını yazar.

## Nasıl çekilmeli

**Dikey tut (9:16).** En önemli madde. Yatay çekersen 9:16'ya
kırparken karenin **%68'i** gidiyor — ölçtüm. Motosiklet kadrajın
tam ortasında değilse dışarıda kalıyor.

- En az 1080 piksel kısa kenar. Telefonun varsayılanı yeter.
- 30 fps ya da üstü. 25'in altı takılmalı görünüyor.
- Telefonu dikey tutarsan dönme etiketi otomatik hallolur; sınadım,
  elle düzeltme gerekmiyor.
- Sesi önemsiz: ders sesi 3B sahneden geliyor, klibin sesi
  kullanılmıyor. Kesme anında motor sesi kesilmesin diye böyle.

## Ne çekilmeli

Her ders **10 saniye** gerçek çekim istiyor: giriş 4 sn, kapanış
6 sn. Ama aynı klipleri birden çok derste kullanabiliriz, yani
tek seferde çekilen 2-3 dakikalık malzeme uzun süre yeter.

Öncelik sırasıyla:

1. **Düz yolda sabit sürüş — 20-30 sn.** Gidon ya da kask kamerası,
   yol önde. Her dersin girişi bundan çıkar. Tek başına bile
   üretime başlamaya yeter.
2. **Kavşağa yaklaşma — 15 sn.** Işık görünsün. Ders 41 (rafta)
   tam bunu bekliyor.
3. **Viraja giriş — 15 sn.** Ders 03, 11, 20 kullanır.
4. **Şehir içi, araç arasında — 20 sn.** Ders 14, 15, 26.
5. **Duruş ve kalkış — 15 sn.** Ders 34, 39.
6. **Motosiklet dururken, yandan — 10 sn.** Açılış/kapanış kartı
   için; sürüş değil, duran plan.

**Çekme:** plaka okunacak kadar net başka araçlar, yaya yüzleri,
kendi ev/iş adresini belli eden tabelalar. Yayına çıkacak.

## Çekim gelene kadar

Üretim durmuyor ama görünüm tartışmalı kalıyor. Rafta iki ders
var (37-basinc, 41-sariisik); ikisinin de hesabı ve metni hazır,
yalnız görüntüsü bekliyor. Çekim gelir gelmez önce onlar çıkar.
