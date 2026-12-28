# -*- coding: utf-8 -*-
"""Ders 41 - sari isikta ikilem bandi. BAGIMSIZ HESAP.

Sahneden hicbir sey import etmiyor: sahne yanlis cizerse bu dosya
yine dogruyu soyler. Ders 39 ve 40'ta oldugu gibi.

KURULUS. Kavsaga d metre kala sari yaniyor. Iki sey sorulur:
  DURABILIR MIYIM?  Tepki mesafesi + fren mesafesi kadar yerin olmali:
      d_dur = v*t_tepki + v^2/(2a)
      d >= d_dur ise durabilirsin.
  GECEBILIR MIYIM?  Sari bitene kadar durak cizgisine, kavsaga ve
  kendi boyuna yetmeli (arkan da karsi kenari gecmeli):
      d_gec = v*T_sari - (kavsak + boy)
      d <= d_gec ise gecebilirsin.
Ikisi arasinda kalan d degerleri icin NE DURABILIRSIN NE GECEBILIRSIN.
Bandin genisligi d_dur - d_gec (d_gec negatifse hic gecemezsin, o
zaman bant 0'dan d_dur'a kadardir).

SAYILAR NEREDEN GELIYOR
  t_tepki 1,0 sn  - ders 30'un ekranda kaynagiyla gosterdigi sayi.
  a = 5,0 m/s^2   - ders 01 ve 18'in kullandigi yavaslama.
  boy 2,092 m     - OLCULDU, varsayim degil: adv_motor_ucgen.npz
                    icindeki butun ucgenlerin z ekseni yayilimi.
                    Ders 39 ve 40 ayni dosyadan dingili (1,470 m)
                    okumustu; bu ders boyu okuyor.
  kavsak 12 m     - VARSAYIM. Ekranda varsayim yaziyor.
  sari suresi     - VARSAYIM ve dersin konusu zaten bu: uc degeri
                    birden gosteriyoruz.

ONERIDEKI SONUC YANLIS CIKTI. Oneri "bandin kapanacagi hizda
yaklas, cozum erken yavaslamak" diyordu. Hesap bunu yanliliyor:
3 saniyelik sarida bandi kapatan HICBIR hiz yok. 50'den 36'ya
inmek bandi 5,60'tan 4,09 metreye indiriyor (%27), kapatmiyor.
Daha da yavaslarsan bant yeniden buyuyor, cunku artik hic
gecemiyorsun. Bandi kapatan sey sarinin suresi: 50 km/h'ta
3,5 saniye yetiyor. Ve hangi hizda olursa olsun 3,37 saniyeden
kisa bir sari bandi hicbir hizda kapatmiyor.
"""

from __future__ import annotations

import math
import sys

T_TEPKI = 1.0        # sn   - ders 30
A_FREN = 5.0         # m/s2 - ders 01 / 18
KAVSAK = 12.0        # m    - VARSAYIM
BOY = 2.092          # m    - olculdu (npz z yayilimi)
HIZLAR = (20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0)
SARILAR = (2.5, 3.0, 3.5, 4.0, 5.0)


def durma(v: float) -> float:
    """Durabilmek icin gereken en kisa mesafe."""
    return v * T_TEPKI + v * v / (2.0 * A_FREN)


def gecme(v: float, sari: float) -> float:
    """Gecebilmek icin kalinabilecek EN UZAK mesafe."""
    return v * sari - (KAVSAK + BOY)


def bant(v: float, sari: float) -> float:
    """Ne durulabilen ne gecilebilen araligin genisligi."""
    return max(0.0, durma(v) - max(0.0, gecme(v, sari)))


def kritik_sari(v: float) -> float:
    """Bandi tam kapatan sari suresi: d_gec = d_dur cozumu."""
    return T_TEPKI + v / (2.0 * A_FREN) + (KAVSAK + BOY) / v


def main() -> int:
    h = 0
    print("DERS 41 - SARI ISIKTA IKILEM BANDI")
    print("t_tepki %.1f sn · a %.1f m/s2 · kavsak %.1f m · boy %.3f m"
          % (T_TEPKI, A_FREN, KAVSAK, BOY))

    print("\n  SARI 3,0 SANIYE")
    print("  hiz      durmak   gecmek    BANT")
    for kmh in HIZLAR:
        v = kmh / 3.6
        print("  %3.0f km/h  %5.1f m  %5.1f m  %5.2f m"
              % (kmh, durma(v), gecme(v, 3.0), bant(v, 3.0)))

    # 1) Dersin ana sayisi.
    v50 = 50.0 / 3.6
    for ad, deger, beklenen in (("durmak", durma(v50), 33.2),
                                ("gecmek", gecme(v50, 3.0), 27.6),
                                ("bant", bant(v50, 3.0), 5.60)):
        if abs(deger - beklenen) > 0.05:
            print("HATA: 50 km/h %s %.2f, ekranda %.2f yaziyor"
                  % (ad, deger, beklenen))
            h += 1
    print("\ndogrulama: 50 km/h, 3 sn sari -> durmak 33,2 · gecmek 27,6 "
          "· bant 5,60 m")

    # 2) 3 saniyelik sarida bandi kapatan hiz VAR MI? Dersin can alici
    #    yeri bu: oneri "kapanacagi hizda yaklas" diyordu, yok oyle hiz.
    adim, v = 0.05, 1.0
    acik = []
    while v < 30.0:
        if bant(v, 3.0) < 0.01:
            acik.append(v)
        v += adim
    if acik:
        print("HATA: 3 sn saride bant %.1f km/h'ta kapaniyor"
              % (acik[0] * 3.6))
        h += 1
    else:
        print("dogrulama: 3 sn saride bandi kapatan hiz YOK (1-108 km/h)")

    # 3) Yavaslamak bandi daraltiyor ama kapatmiyor.
    b50, b36 = bant(v50, 3.0), bant(36.0 / 3.6, 3.0)
    if not (b36 < b50 and b36 > 0.5):
        print("HATA: 36 km/h bandi %.2f, 50 km/h bandi %.2f" % (b36, b50))
        h += 1
    else:
        print("dogrulama: 50->36 km/h bandi %.2f'den %.2f'ye indiriyor "
              "(%%%.0f), kapatmiyor" % (b50, b36, 100 * (b50 - b36) / b50))

    # 4) Hiz bandi patlatiyor.
    b80 = bant(80.0 / 3.6, 3.0)
    if abs(b80 - 19.03) > 0.05 or b80 / b50 < 3.0:
        print("HATA: 80 km/h bandi %.2f m (50'nin %.1f kati)"
              % (b80, b80 / b50))
        h += 1
    else:
        print("dogrulama: 80 km/h'ta bant %.2f m - 50 km/h'in %.1f kati"
              % (b80, b80 / b50))

    # 5) Bandi kapatan sey sarinin suresi.
    print("\n  50 KM/H - SARI SURESINE GORE")
    for s in SARILAR:
        print("  %.1f sn -> bant %5.2f m" % (s, bant(v50, s)))
    if bant(v50, 3.5) > 0.01 or bant(v50, 3.0) < 1.0:
        print("HATA: 3,5 sn sari 50 km/h'ta bandi kapatmiyor")
        h += 1
    else:
        print("dogrulama: 50 km/h'ta 3,5 sn sari bandi kapatiyor, 3,0 sn "
              "kapatmiyor")

    # 6) Hicbir hizin kurtaramadigi sari suresi.
    v_opt = math.sqrt(2.0 * A_FREN * (KAVSAK + BOY))
    t_min = kritik_sari(v_opt)
    print("\n  BANDI KAPATAN EN KISA SARI (hiza gore)")
    for kmh in HIZLAR:
        print("  %3.0f km/h -> %.2f sn" % (kmh, kritik_sari(kmh / 3.6)))
    kaba = min(kritik_sari(v / 100.0) for v in range(100, 3000))
    if abs(t_min - kaba) > 0.01 or abs(t_min - 3.37) > 0.02:
        print("HATA: en kisa sari %.3f sn (kaba taramada %.3f)"
              % (t_min, kaba))
        h += 1
    else:
        print("dogrulama: en iyi hizda (%.1f km/h) bile %.2f sn sari "
              "gerekiyor" % (v_opt * 3.6, t_min))

    # 7) Formulun kendisi: d_gec = d_dur noktasinda bant tam sifir.
    # for...else KULLANMA: dongu govdesi hata bulsa bile else calisir ve
    # "dogrulama gecti" yazar. Bu dosyada tam o tuzaga dusmustum.
    tutuyor = True
    for kmh in HIZLAR:
        v = kmh / 3.6
        if abs(bant(v, kritik_sari(v))) > 0.001:
            print("HATA: %d km/h kritik saride bant sifir degil" % kmh)
            h += 1
            tutuyor = False
    if tutuyor:
        print("dogrulama: kritik sari suresinde bant yedi hizda da sifir")

    # 8) Boy gercekten modelden okunuyor mu.
    try:
        import numpy as np
        d = np.load("assets/adv_motor/adv_motor_ucgen.npz")
        parca = ("govde", "surucu", "on_takim", "teker_arka", "teker_on")
        hepsi = np.concatenate([d[p + "_ucgen"].reshape(-1, 3) for p in parca])
        olculen = float(hepsi[:, 2].max() - hepsi[:, 2].min())
        if abs(olculen - BOY) > 0.001:
            print("HATA: modelin boyu %.3f, dosyada %.3f" % (olculen, BOY))
            h += 1
        else:
            print("dogrulama: boy %.3f m modelden okundu (varsayim degil)"
                  % olculen)
    except Exception as hata:
        print("HATA: model okunamadi, boy dogrulanamadi: %s" % hata)
        h += 1

    print()
    if h:
        print("%d DOGRULAMA DUSTU." % h)
        return 1
    print("butun dogrulamalar gecti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
