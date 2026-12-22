# Ders 40 önerisi — panel onayı bekliyor

> AAE'nin 22 Aralık kuralı: yeni ders konuları önce panelde onaylanır,
> video üretimi ondan sonra başlar. Bu dosya o öneridir. **Üretim
> BAŞLAMADI** — ne YAML, ne sahne, ne render.

## Başlık
**Bu Şeritte Dönemezsin**
Alt başlık: U dönüşü 5,1 metre ister, şerit 3,5

## İlk cümle (kanca)
Şeridin ortasında U dönüşüne başlıyorsun — ama şerit, motorunun
çizeceği daireden 1,6 metre dar.

## Kısa özet
Ders 07 düşük hızda manevranın **tekniğini** anlatıyor: baş çevir,
debriyajı sürtünme bölgesinde tut, arka frene hafif bas, ön frene
dokunma. Hiçbir yerde "bu alan yeter mi" demiyor. Bu ders onu söylüyor.

Dönüş çapı = 2 × dingil mesafesi / sin(kilit açısı)

| kilit açısı | arka teker R | ön teker R | dönüş çapı | 3,50 m şerit yeter mi |
|---|---|---|---|---|
| 30° | 2,55 m | 2,94 m | **5,88 m** | hayır |
| 35° | 2,10 m | 2,56 m | **5,13 m** | hayır |
| 40° | 1,75 m | 2,29 m | **4,57 m** | hayır |
| 45° | 1,47 m | 2,08 m | **4,16 m** | hayır |

Dersin asıl gücü: **sonuç varsayıma bağlı değil.** Kilit açısını 30-45°
arasında nereye koyarsan koy tek şerit yetmiyor; 45°'de bile 4,16 m
gerekiyor. İki şerit (7,00 m) her açıda yetiyor. 35°'de tek şeritte
açık 1,63 m.

Pratik sonuç: tek şeritte U dönüşü ayak basmadan ya da kaldırıma
çıkmadan olmuyor. Ya iki şeridi kullanacaksın, ya üç hamleli döneceksin,
ya da dönecek yeri başka yerde arayacaksın.

## Kaynak (kitap basılı sayfa)
**Veremiyorum.** Uydurmak yerine durumu olduğu gibi yazıyorum: bu dersin
hesabı kendi içinde kapalı, dış kaynağa ihtiyacı yok — ders 38 (ray
açısı) ve ders 39 (TIR'ın içeri kesmesi) gibi saf geometri.

- **Dingil mesafesi 1,470 m uydurma değil.** AAE'nin onaylı motor
  modelinin KAYITLI aks konumlarından ölçüldü
  (`assets/adv_motor/adv_motor_ucgen.npz`). Ders 39'da da aynı veri
  kullanıldı.
- **Direksiyon kilidi açısı varsayım.** Ekranda "varsayım" diye
  yazılacak ve 30-45° aralığının tamamı gösterilecek, çünkü sonuç
  aralığın her yerinde aynı. Tek bir sayı seçip onu gerçekmiş gibi
  sunmaktan daha dürüst.
- Hesap, sahneden hiçbir şey import etmeyen bağımsız bir ölçüm
  betiğiyle (`scripts/olcum/hes40.py`) doğrulanacak.

## Önerilen yayın tarihi
**1 Ocak 2027.** Kuyrukta 31-39 var, günde bir ile 31 Aralık'ta doluyor.

## Çakışma taraması
Dış yayınlara ve 39 dersin hepsine karşı tarandı: **temiz** (kod 0).

İlk adayım park halindeki aracın kapısıydı (açılan kapı / dooring).
**Tarama onu durdurdu:** dış yayın listesinde "Kapının Bekçisi"
14 Ekim'de planlı görünüyor (anahtarlar: kapı, park, duran araç,
şerit arası, dooring). O yüzden vazgeçildi.

Elenen diğer adaylar ve sebepleri:
- far menzili / "farını aşma" → ders 08 zaten kapsıyor (55 m kısa hüzme)
- kör virajda görüş → ders 26 (9 / 17,6 / 23,8 m)
- şerit içi konum ve görüş → ders 14
