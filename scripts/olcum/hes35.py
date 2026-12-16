# -*- coding: utf-8 -*-
"""Ders 35'in aritmetigi - SAHNE KODUNDAN BAGIMSIZ.

Neden ayri dosya: sahne kodu sayilari da ciziyor da. Ayni dosyadan
dogrulamak, kontrolu kontrolun kendisiyle kurmak olurdu; bugun tam bu
yuzden dort kez yanildim. Buradaki her sayi sifirdan, serinin ilan
edilmis sabitlerinden yeniden hesaplaniyor; sahne3b ile karsilastirmayi
tam35.py yapiyor.

SERININ YERLESIK SABITLERI (ders 08, 18, 19, 30, 31 ile AYNI):
    tepki suresi  t = 1,0 s
    fren ivmesi   a = 7,0 m/s²      (kuru asfalt, yetkin surucu)
    durma yolu    d = v·t + v²/(2a)

CELISKI, EKRANDA DA YAZILI: ders 23-29 ayni fren icin 8,23 m/s²
kullaniyor. Ders 30 bu celiskiyi ekranda soyluyor; ders 35 de soyluyor.
Her iki deger de varsayim; hangisi alinirsa alinsin dersin sonucu
degismiyor, cunku sonuc "mesafe senin elinde degil" - asagida 8,23 ile
de hesaplanip gosteriliyor.

DIS KAYNAK RAKAMI YOK. Gorus mesafesi sayilari ders 26'nin kendi
varsayimindan geliyor (ic kenar 20 m, serit 3,5 m) ve orada turetilmisti.
"""
import math

T_TEPKI = 1.0
A_FREN = 7.0
A_ALT = 8.23          # ders 23-29'un kullandigi deger

# Ders 26'nin turettigi gorus mesafeleri (kor virajda, uc cizgi secimi)
GORUS_IC, GORUS_ORTA, GORUS_DIS = 9.0, 17.6, 23.8

HIZLAR = (50, 70, 90, 110)


def ms(kmh):
    return kmh / 3.6


def durma(kmh, a=A_FREN, t=T_TEPKI):
    v = ms(kmh)
    return v * t + v * v / (2.0 * a)


def tepki_yolu(kmh, t=T_TEPKI):
    return ms(kmh) * t


def fren_yolu(kmh, a=A_FREN):
    v = ms(kmh)
    return v * v / (2.0 * a)


print("== 1. DURMA YOLU (t=1,0 s · a=7,0 m/s²) ==")
for h in HIZLAR:
    d = durma(h)
    print("  %3d km/h  tepki %5.1f m + fren %5.1f m = %5.1f m"
          % (h, tepki_yolu(h), fren_yolu(h), d))

print("\n== 2. TEPKININ PAYI ==")
for h in HIZLAR:
    p = 100.0 * tepki_yolu(h) / durma(h)
    print("  %3d km/h  durma %5.1f m · tepki payi %%%.0f" % (h, durma(h), p))

print("\n== 3. GORUS YETIYOR MU (ders 26'nin kor viraj gorusleri) ==")
for ad, g in (("ic kenar", GORUS_IC), ("serit ortasi", GORUS_ORTA),
              ("dis kenar", GORUS_DIS)):
    print("  %-13s %4.1f m goruyor:" % (ad, g))
    for h in HIZLAR:
        d = durma(h)
        print("      %3d km/h ister %5.1f m -> %s (eksik %5.1f m)"
              % (h, d, "YETMIYOR" if d > g else "yetiyor", max(0.0, d - g)))

print("\n== 4. EN IYI HALDE BILE: dis kenar 23,8 m ==")
for h in HIZLAR:
    d = durma(h)
    kat = d / GORUS_DIS
    print("  %3d km/h  ihtiyac %5.1f m = goruse gore %.1f kati" % (h, d, kat))

print("\n== 5. HANGI HIZ 23,8 METREYE SIGAR ==")
# v·t + v²/(2a) = G  ->  v² + 2a·t·v - 2a·G = 0
for ad, g in (("ic kenar", GORUS_IC), ("serit ortasi", GORUS_ORTA),
              ("dis kenar", GORUS_DIS)):
    disk = (2 * A_FREN * T_TEPKI) ** 2 + 4 * 2 * A_FREN * g
    v = (-2 * A_FREN * T_TEPKI + math.sqrt(disk)) / 2.0
    print("  %-13s %4.1f m -> en cok %.1f km/h (%.2f m/s)"
          % (ad, g, v * 3.6, v))

print("\n== 6. OBUR VARSAYIMLA (a=8,23) SONUC DEGISIYOR MU ==")
for h in HIZLAR:
    d7, d8 = durma(h), durma(h, a=A_ALT)
    print("  %3d km/h  a=7,0 -> %5.1f m   a=8,23 -> %5.1f m   fark %4.1f m"
          % (h, d7, d8, d7 - d8))
print("  dis kenarda (23,8 m) a=8,23 ile bile yetmiyor mu:")
for h in HIZLAR:
    print("      %3d km/h: %s" % (h, "YETMIYOR" if durma(h, a=A_ALT) > GORUS_DIS
                                  else "yetiyor"))

print("\n== 7. EKRANA CIKACAK SAYILAR ==")
print("  50 km/h durma            %.1f m" % durma(50))
print("  90 km/h durma            %.1f m" % durma(90))
print("  110 km/h durma           %.1f m" % durma(110))
print("  90'da tepki payi         %%%.0f" % (100 * tepki_yolu(90) / durma(90)))
print("  dis kenar gorusu         %.1f m" % GORUS_DIS)
print("  90'da gorusun kati       %.1f" % (durma(90) / GORUS_DIS))
disk = (2 * A_FREN * T_TEPKI) ** 2 + 4 * 2 * A_FREN * GORUS_DIS
print("  23,8 m'ye sigan hiz      %.1f km/h"
      % ((-2 * A_FREN * T_TEPKI + math.sqrt(disk)) / 2.0 * 3.6))
