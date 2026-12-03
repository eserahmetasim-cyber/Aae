# Ölçüm betikleri

Ders yorumlarının kanıt olarak gösterdiği betikler. Hepsi **depo
kökünden** çalıştırılır (`sys.path`'e `scripts` ekliyorlar):

```
python3 scripts/olcum/hes30.py
python3 scripts/olcum/tam30.py
python3 scripts/olcum/olc31.py <cikis-dizini>
```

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
