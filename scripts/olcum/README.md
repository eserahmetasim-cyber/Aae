# Ölçüm betikleri

Ders yorumlarının kanıt olarak gösterdiği betikler. Hepsi **depo
kökünden** çalıştırılır (`sys.path`'e `scripts` ekliyorlar):

```
python3 scripts/olcum/hes30.py
python3 scripts/olcum/tam30.py
python3 scripts/olcum/olc31.py <cikis-dizini>
python3 scripts/olcum/tasma.py 36          # ya da .../36-banket.yml
```

## Panel taşma taraması: `tasma.py` (bütün dersler)

Yeni derslerde **bu** kullanılır, `tasma<N>.py` kopyası açılmaz.
Dersi numarasından ya da YAML yolundan alır; sahneyi, faz çizelgesini
(`sahne_fazlari`) ve öneki dersin kendi YAML'ından okur.

Dört kontrol: panel sağ iç kenarı (990), panel alt kenarı (846),
yazı üstüne yazı, yazı bir dikdörtgenin solunda.

Çıkış kodu: **0** temiz · **1** bayrak var · **2** bir kontrol hiç
ölçmedi ya da kurulum bozuk.

### Neden tek dosya

Bu tarama ders 31'den 37'ye kadar her ders için kopyalanmıştı. Yedi
kopya, aralarında yalnızca sahne adı ve faz çizelgesi farklı.
Kopyalama iki kez ısırdı:

1. Ders 37'nin dosyasında `sed`'den `BNK_FAZ` kalmıştı (ders 36'nın
   değişkeni). `assert` patlayınca görüldü; assert olmasa tarama hiç
   ölçmeden "0 bayrak" diyecekti.
2. 19.12'de ölçüldü: `tasma35/36/37` çubuk yakalamak için
   `s3._bek_cubuk`'u sarmalıyordu, çünkü o satır ders 34'ten gelmişti.
   Oysa `kare_anilik3b`, `kare_banket3b` ve `kare_basinc3b` o
   fonksiyonu **hiç çağırmıyor**. Üçünde de dördüncü kontrol sıfır
   çubukla koştu (ders 37: 1300 yazı, **0 çubuk**) ve "0 bayrak" dedi.
   SINAMA bölümü yine de "yakaliyor" diyordu, çünkü o bölüm sahte
   çubuk besliyor: **kontrol fonksiyonu çalışıyordu, yakalama
   çalışmıyordu.**

`tasma.py` bu yüzden üç şeyi başka yapıyor:

- dikdörtgenler `ImageDraw` **sınıfı** üzerinden yakalanıyor
  (`rectangle` + `rounded_rectangle`), adı bilinen yardımcılar
  üzerinden değil — sahne hangi yolla çizerse çizsin yakalanır
  (ders 33/34'te 124/132 → 524/562; ders 35/36/37'de 0 → 537/435/500);
- faz çizelgesi YAML'dan okunuyor, dosyaya elle yazılmıyor;
- **girdisi boş olan kontrol "0 bayrak" demiyor, OLCMEDI diyor** ve
  betik 2 ile çıkıyor. Bu yol sınandı: yakalama kasten bozulduğunda
  kod 2 geliyor, SINAMA ise hâlâ "yakaliyor" diyor — eski aracı üç
  ders boyunca kandıran çelişki artık raporda görünüyor.

Alt kenar kontrolü de daraltıldı. Eski ölçüt yalnız yazının bittiği
yere bakıyordu; ders 32'ye ilk kez uygulandığında "ARABA 1,8 m" ve
"SEN 0,8 m" etiketlerini (y0=948,4) bayrakladı — oysa onlar panelin
100 px altında, yolun üstüne çizilen sahne etiketleri. Yeni ölçüt
yazının panel **içinde başlamasını** da arıyor. Sınamada iki örnek
var: biri yakalanmalı, biri yakalanmamalı.

### Eski `tasma<N>.py` dosyaları neden duruyor

Silinmedi: ders YAML'ları onları adıyla kanıt gösteriyor
(`content/dersler/36-banket.yml`, `content/rafta/37-basinc.yml`) ve bu
dosyanın kendi kuralı "betik kaybolursa o yorum doğrulanamayan iddiaya
dönüşür" diyor. Onaylanmış derslerin kanıtı yerinde kalır; büyüme
durur.

Niye depoda: ders YAML'larındaki yorumlar "kamera `kam30.py` ile
arandı", "fark `fark30.py` ile ölçüldü" diyor. Betikler geçici
dizinde kalırsa o yorumlar doğrulanamayan iddiaya dönüşüyor.

## Ders 30 (tepki)

| betik | ne ölçüyor | neyi yakaladı |
|---|---|---|
| `hes30.py` | ders 30'un bütün sayılarını `sahne3b`'den bağımsız yeniden hesaplar | tepki payının %55 değil %54 olduğunu |
| `kam30.py` | gerçek `Kamera` sınıfına karşı kadraj araması: temas noktası, motor boyu, fov | ilk sürümde 27,67 m ve 13,89 m işaretlerinin panelin arkasına düştüğünü |
| `kam30b.py` | kamerayı yükseltip 47 metreyi panelin altına sığdırma denemesi | geçen 6 kombinasyonun en iyisinde motorun 167 piksele düştüğünü |
| `kontak30.py` | 8 karelik kontak sayfası | faz ayrımının gözle görülmediğini |
| `olc31.py` | metin taşması + **ikili metin çarpışması** (12 zaman örneği) | gözle fark edilmeyen 4 metin çakışmasını |
| `fark30.py` | faz kareleri arasındaki piksel farkı (3B bandı y 850-1290) | hiz/esik/kural karelerinin yalnızca %0,4-0,8 farklı olduğunu |
| `tam30.py` | yatış/viraj tutarlılığı, motor + gölge dip pikseli, 0,5 sn'de bir donmuş kare taraması | yatışın virajın TERSİNE olduğunu, motor dibinin 1338'e (bant dışına) düştüğünü, t=17-20 arasının piksel piksel aynı olduğunu |

`olc31.py` tek argüman alır: PNG'leri yazacağı dizin.

## Müzik

| betik | ne ölçüyor | neyi yakaladı |
|---|---|---|
| `olcmuzik.py` | bir ses dosyasının üç şeyi: 400-1200 Hz'deki enerji payı (**tıkanıklık**), 1,2-11 kHz payı (**parlaklık**), saniyelik RMS'in standart sapması (**dinamik**) | `aae_okul.mp3`'ün %39 tıkanık, %0,4 parlak ve 2,4 dB'lik tek düze bir parça olduğunu — 30 dersin 30'u bunu kullanıyordu |

```
python3 scripts/olcum/olcmuzik.py <ses-dosyasi> [...]
```

Hedefler betiğin içinde yazılı: tıkanıklık < %25, parlaklık > %6,
RMS std > 4 dB. Hepsi ölçümle konuldu, kulakla değil — `aae_okul`
üçünde de kalıyor, `aae_yol` üçünü de geçiyor. Final mikse de
uygulanabilir: `make_training_video.sh`'deki `loudnorm` zinciri
dinamiği geri eziyorsa orada görünür (LRA=11 ile 3,7 dB, LRA=16
ile 4,2 dB — bu yüzden LRA 16'ya çıktı).

## Ders 31 (ekipman)

| betik | ne ölçüyor | neyi yakaladı |
|---|---|---|
| `hes31.py` | kayma yolu ve kayma **süresi**ni `sahne3b`'den bağımsız yeniden hesaplar; μ duyarlılığını da basar | oranların (×3,24 ve ×1,80) μ'den bağımsız olduğunu — dersin omurgası bu yüzden varsayıma bağlı değil |
| `tam31.py` | donuk kare taraması (0,5 sn adım, 3B bandı), fazlar arası piksel farkı, yerleşim bandı | — (ilk koşuda temiz: en düşük ardışık fark 3144 px, en düşük faz farkı %5,4) |

```
python3 scripts/olcum/hes31.py
python3 scripts/olcum/tam31.py
```

`hes31.py` dışarıdan hiçbir şey okumuyor: formülü sıfırdan kuruyor ki
`sahne3b`'deki bir hata buradan da geçmesin.
