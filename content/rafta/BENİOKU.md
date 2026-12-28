# Rafta bekleyen dersler

Buradaki YAML'lar **yazıldı, render edildi, ama yayınlanmayacak**.
`content/dersler/` dışında duruyorlar, yani:

- `lesson.py` onları görmüyor
- `cakisma.py` ve `sistem_kontrol.py` onları saymıyor
- günlük yayın akışı onlara hiç bakmıyor

Silmek yerine burada tutuluyorlar, çünkü içlerindeki ölçüm, kaynak
araştırması ve sahne düzeltmeleri bir sonraki derste işe yarayabilir.

## Nasıl geri alınır

Dosyayı `content/dersler/` altına taşımak yeterli — ama önce
`python3 scripts/cakisma.py` koş ve **çıkış kodunu değil, çıktının
kendisini** oku. Rafa kalkma sebebi genelde bir çakışmadır ve o sebep
hâlâ duruyor olabilir.

Ders numarası boşalır; yeni ders o numarayı alır. Geri alınan ders
yeni bir numarayla döner, eskisiyle değil.

---

## 37-basinc.yml · "İki Kredi Kartı" (lastik basıncı)

**Rafa kalkma tarihi:** 18 Aralık 2026
**Sebep:** dış kanalda 7 Ekim 2026'da yayınlanan **"Lastik Basıncı"**
ile aynı konu. AAE videoyu gördü ve "aynı" dedi; raf kararı onun.

Ders onaylanmış, kütüphaneye alınmış ve sonra geri çıkarılmıştı.
Yayın dalına hiç gitmedi.

**İçinde kalan değerli şeyler** (sahne kodu `scripts/sahne3b.py`
içinde duruyor, silinmedi):

- `kare_basinc3b` sahnesi ve altı fazı çalışır durumda
- Yedi sayının yedisi de kendi formülünden doğrulandı:
  `alan = yük / basınç` ve ideal gaz denklemi
- `scripts/olcum/tasma37.py` — dört kontrol, **üçü gerçek veri üzerinde**
  - 19.12'de ölçtüm: dördüncü kontrol ("yazı çubuğun altında") sıfır
    çubukla koşmuş. Sebebi: o satır ders 34'ten `sed` ile gelmişti ve
    `s3._bek_cubuk`'u sarmalıyor, oysa `kare_basinc3b` o fonksiyonu hiç
    çağırmıyor — dikdörtgenlerini doğrudan `d.rounded_rectangle` ile
    çiziyor. Ölçülen: 1300 yazı, **0 çubuk**. Yani o kontrol "0 bayrak"
    dedi ama hiç ölçmedi; SINAMA bölümü de "yakaliyor" dedi, çünkü o
    bölüm sahte çubuk besliyor — kontrol fonksiyonu çalışıyordu,
    yakalama çalışmıyordu.
  - Videoyu etkilemiyor: panelin sağ ve alt kenarı ile yazı-yazı
    çakışması gerçek veri üzerinde koştu, ders 37'nin dört render turunu
    gerektiren taşmayı da onlar yakaladı.
  - Yeni dersler `scripts/olcum/tasma.py` kullanıyor; orada dikdörtgenler
    `ImageDraw` sınıfı üzerinden yakalanıyor ve girdisi boş olan kontrol
    "0 bayrak" yerine **OLCMEDI** diyip çıkış kodu 2 veriyor.
- Üç sahne hatası bulundu ve düzeltildi:
  1. "iki avuç kadar" → ölçülmemiş iddiaydı, "2,12 kredi kartı" oldu
  2. panel sağ kenarı 992 → 988 (`textlength` advance ölçer,
     `textbbox` gerçek kenarı; fark 0,406 px)
  3. birinci fazın notu ekrandaki sayıyla çelişiyordu — o fazda
     basınç 1,65-2,88 arası salınıyor, not artık "2,5 barda" diyor

**Bir daha lastik konusuna girilecekse:** bu dosyadaki fizik ve
sahne hazır, ama konunun kendisi dış kanalda işlendi. Farklı bir
açı (diş derinliği, yaşlanma, yanak hasarı) ayrı bir çakışma
kontrolü ister — `content/dis_yayinlar.yml` anahtarlarında
`diş` de var.

## 41-sariisik — "Ne Durabilirsin Ne Geçebilirsin" (24 Aralık)

HESAP SAĞLAM, GÖRÜNTÜ TUTMADI. Rafa kalkma sebebi içerik değil,
görünüm: AAE iki kez baktı, ikisinde de "olmamış" dedi.

Ne yapıldı:
  · hes41.py — 8 doğrulama, hepsi geçiyor, bozma sınaması çalışıyor
  · sahne önce tepeden, sonra baştan yazılıp yandan görüşe çevrildi
  · taşma taraması 0 bayrak
  · YAML, YouTube açıklaması, IG metni hazır

Ne tutmadı: ikisi de ölçüm diyagramı gibi duruyor. AAE'nin istediği
gerçek sürüş görüntüsü. Bu sahne o gelince yeniden değerlendirilir;
hesap ve metin olduğu gibi kullanılabilir.

ÖNEMLİ BULGU (dersin kendisinden): öneri "bandın kapanacağı hızda
yaklaş" diyordu, hesap bunu YANLIŞLADI. 3 sn sarıda bandı kapatan
hiçbir hız yok. Bu bulgu konunun değerini koruyor.
