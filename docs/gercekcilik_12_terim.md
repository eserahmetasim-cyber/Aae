# 12 terim — bizdeki karşılığı

AAE 28 Aralık'ta bir Instagram reel'i gönderdi (**@cizirt**, 46 sn):
*"'gerçekçi yap' yazıp geçme, şu 12 şeyi iste."* Video düz bir
low-poly gölü adım adım foto-gerçekçi hale getiriyor ve her adımda
bir terim sayıyor.

Videoyu indirip 24 karesini okudum; 12 terimin hepsi aşağıda. Ama
önemli olan şu: **o video bir AI görüntü üreticisine verilecek
komutlardan bahsediyor.** Biz kendi yazdığımız yazılım çiziciyle
render ediyoruz. Yani terimleri "isteyemiyoruz" — karşılığını
*yazmamız* gerekiyor. Her birinin bizdeki durumu:

| # | Terim | Bizde | Not |
|---|---|---|---|
| 1 | Displacement | **yok** | Yol dümdüz bir düzlem. Dever ve dalgalanma eklenebilir — ucuz, geometri. |
| 2 | Blender | **yok, geçersiz** | Blender bir program, teknik değil. Çiziciyi değiştirmek bambaşka bir iş. |
| 3 | Instancing | **var** | Ağaç, dikme, bariyer direği zaten tek modelden çoğaltılıyor. Görünüm değil hız tekniği. |
| 4 | Normal Map | **yapılamaz** | Piksel başına gölgeleme ister; bu çizici yüzey başına tek normal kullanıyor. |
| 5 | PBR | **denendi, reddedildi** | 22.12'de Blinn-Phong eklendi ve ölçülerek geri alındı. Sebep aşağıda. |
| 6 | Shadow Map | **eklendi (28.12)** | Düzlem gölgesi. Aşağıda. |
| 7 | Ambient Occlusion | **eklendi (28.12)** | Temas karartması — ucuz karşılığı. |
| 8 | HDRI | **var ama kapalı** | Yarıküre ortam ışığı motorda yazılı, varsayılanı kapalı. Sebep aşağıda. |
| 9 | Atmospheric Scattering | **var** | `SIS_BASLANGIC/BITIS`. Uzak yüzeyler arka plana karışıyor. |
| 10 | Particle System | **yok** | Yol serpintisi, toz, egzoz. Eklenebilir. |
| 11 | Bloom | **var** | `sinema.PARLAMA = 0.22`, eşik 182. |
| 12 | Color Grading | **kısmen var** | `SICAKLIK`, `POZ`, `VINYET`. Tam bir ton eğrisi yok. |

Yani 12 terimin **beşi zaten vardı**, **ikisi bu çalışmada eklendi**,
biri geçersiz, biri bu çiziciyle yapılamaz, biri ölçülerek
reddedilmişti, ikisi (Displacement, Particle) sırada.

## 6/12 Shadow Map — ne yapıldı

Gerçek gölge haritası ışıktan derinlik render'i ister; bu çizicide
z-buffer yok. Ama yol **düz** bir düzlem, ve düz zemine düşen gölge
kapalı formülle hesaplanır:

    P' = P - IŞIK * (P.y - y) / IŞIK.y

Yaklaşıklık değil, tam izdüşüm. Öncesinde yalnız motosikletin altında
tek bir elips leke vardı; ağacın, bariyerin, direğin gölgesi **hiç
yoktu**.

`IŞIK.y <= 0` ise gölge üretilmiyor — bölme patlayıp sahneyi sonsuza
taşırdı.

Öz sınama üç şeyi ölçüyor ve üçü de sabote edilerek doğrulandı:
tam tepedeki ışıkta gölge cismin tam altına düşüyor; 45 derecede
kayma yükseklikle orantılı; yatay ışıkta gölge üretilmiyor.

## 8/12 HDRI — neden kapalı duruyor

Motorun kendi notu: *"Yarıküre verilirse ortam ışığı yöne bağlı olur:
yukarı bakan yüzey gökyüzünün mavisini, aşağı bakan yerin sıcak
yansımasını alır. Gerçek render motorlarının ambient yerine
kullandığı şey budur ve tek başına en büyük fark yaratan adımdır."*

Varsayılanı kapalı, çünkü bu çizici **bütün derslerde ortak** ve
günlük yayın kuyruktaki dersleri yayın anında yeniden render ediyor.
Varsayılanı değiştirmek onaylanmış videoları da değiştirirdi
(no-backfill). Yeni sahneler açıkça açabilir.

## 5/12 PBR — neden reddedildi

22 Aralık'ta denendi, iki ölçülmüş sebeple geri alındı:

1. Düz yüzlerde parlama yüz **başına** sabit çıkıyor; güçlü ayarda
   omuzda patlak beyaz bir leke oluyor — ışık değil, hata gibi.
2. Daha önemlisi **ölçüm grafiklerini de parlatıyor.** Bu seride sarı
   bandın, turuncu okun, kırmızı şeridin tonu ANLAM taşıyor; ışığa
   göre değişmesi izleyiciye yanlış şey söyler.

İkinci sebep çözülebilir (parlama yalnız dünya yüzeylerine
uygulanır, kaplama geometrisine uygulanmaz) ama birincisi düz
gölgelemenin doğasında. Açılacaksa alt bölünmüş yüzeylerde denenmeli.

## Maliyet

| | sn/kare | kB/sn |
|---|---|---|
| dokusuz, leke gölge | 1,10 | 46 |
| doku | 1,31 | 85 |
| doku + düzlem gölgesi | 1,43 | ölçülmedi |
| doku + gölge + yarıküre | 1,45 | ölçülmedi |

Doku katmanının dosya maliyeti ölçüldü: **%86**. Gölgenin dosya
maliyeti henüz ölçülmedi; benimsemeden önce ölçülmeli.

## Durum

Hiçbiri yayındaki bir sahneye bağlı değil. `scripts/gercekci_dunya.py`
tek başına duruyor, hiçbir `kare_*3b` onu çağırmıyor. Benimsemek ayrı
bir karar.
