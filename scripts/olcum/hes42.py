# -*- coding: utf-8 -*-
"""Ders 42 — duran otobusun onunden cikan yaya. BAGIMSIZ HESAP.

Sahneden ve ders YAML'indan hicbir sey import etmiyor. Amac: ekranda
cikacak her sayiyi burada sifirdan turetmek, sonra YAML ile
karsilastirmak. Onerideki sayilara GUVENMIYORUM; onlar da burada
yeniden hesaplanip dogrulaniyor.

KOORDINAT: x = kaldirimdan olculen yanal mesafe (m), t = boyuna
mesafe (m). Otobus kaldirima yanasmis, x 0..2,55 arasini kapliyor
(2,55 m AB'de izin verilen en genis otobus govdesi). Otobusun on
hizasi t = D.

GORUS GEOMETRISI: surucu (y, 0) noktasindan otobusun on sol kosesi
(2,55 ; D) uzerinden bakis cizgisi. Yaya otobusun a metre onunde,
yani t = D + a hizasinda. Bakis cizgisinin o hizada ulastigi nokta:

    x(D+a) = y + (2,55 - y)·(D+a)/D = 2,55 - (y - 2,55)·a/D

Yani otobusun sol kenarinin OTESINDE gorebildigin mesafe:

    kazanc = (y - 2,55) · a / D

Bu benzer ucgenlerden cikiyor, disaridan hicbir rakam almiyor.

NEDEN KAZANC BU KADAR KUCUK: ders 26'da (kor viraj) engel ile hedef
arasinda ONLARCA metre vardi, a/D orani buyuktu. Burada yaya
otobusun BIR metre onunde: a = 1, D = 20 ise oran 1/20. Yana bir
metre kaymak, bir metrenin yirmide birini kazandiriyor.
"""
import math
import sys

OTOBUS_EN = 2.55        # m, AB azami otobus govde genisligi
SERIT = 3.50            # m, sehir ici serit
TEPKI = 1.0             # s  — bu seride ders 30'da kaynaklanmis
YAVASLAMA = 5.0         # m/s² — ders 01/18'de kaynaklanmis
YAYA_ONDE = 1.0         # m, VARSAYIM: yaya otobusun bu kadar onunde


def kazanc(y, D, a=YAYA_ONDE):
    """Otobusun sol kenarinin otesinde gorulebilen mesafe (m)."""
    if D <= 0:
        raise ValueError("D pozitif olmali")
    return (y - OTOBUS_EN) * a / D


def durma_mesafesi(v_kmh, tepki=TEPKI, yavaslama=YAVASLAMA):
    """Tepki + fren mesafesi (m)."""
    v = v_kmh / 3.6
    return v * tepki + v * v / (2.0 * yavaslama)


def azami_hiz(s, tepki=TEPKI, yavaslama=YAVASLAMA):
    """s metrede durabilmek icin azami hiz (km/h).

    s = v·t + v²/(2a)  ->  v² + 2a·t·v - 2a·s = 0
    """
    if s <= 0:
        return 0.0
    A = 1.0
    B = 2.0 * yavaslama * tepki
    C = -2.0 * yavaslama * s
    v = (-B + math.sqrt(B * B - 4 * A * C)) / (2 * A)
    return v * 3.6


def main():
    hata = 0

    def esit(ad, bulunan, beklenen, tolerans):
        nonlocal hata
        if abs(bulunan - beklenen) > tolerans:
            print("  DUSTU: %s = %.4f, beklenen %.4f (tolerans %.4f)"
                  % (ad, bulunan, beklenen, tolerans))
            hata += 1
        else:
            print("  tamam: %-34s %8.3f" % (ad, bulunan))

    print("GORUS KAZANCI (yaya otobusun %.1f m onunde)" % YAYA_ONDE)
    # Seridin solunda: surucu kendi seridinin sol kenarinda, x = 3,50
    y_serit = SERIT
    # Komsu seritte: bir metre daha solda
    y_komsu = SERIT + 1.01
    esit("serit solu, otobus onu 20 m", kazanc(y_serit, 20.0), 0.048, 0.002)
    esit("komsu serit, otobus onu 20 m", kazanc(y_komsu, 20.0), 0.098, 0.002)

    # Kazanc her makul degerde SANTIM mertebesinde kalmali - dersin
    # iddiasi bu. 10-40 m arasi her D, 0,5-1,5 m arasi her a denenir.
    en_buyuk = 0.0
    for D10 in range(100, 401, 10):
        for a10 in range(5, 16):
            en_buyuk = max(en_buyuk, kazanc(y_komsu, D10 / 10.0, a10 / 10.0))
    print("  en buyuk kazanc (D 10-40 m, a 0,5-1,5 m): %.3f m" % en_buyuk)
    if en_buyuk >= 0.30:
        print("  DUSTU: kazanc santim mertebesinde degil (%.3f m)" % en_buyuk)
        hata += 1

    print()
    print("HIZ (yaya otobusun on hizasinda beliriyor)")
    for s, bek in ((10.0, 22.2), (15.0, 29.6), (20.0, 36.0), (25.0, 41.7)):
        esit("%2.0f m -> azami hiz km/h" % s, azami_hiz(s), bek, 0.12)

    esit("50 km/h -> durma mesafesi m", durma_mesafesi(50.0), 33.2, 0.05)

    print()
    print("TUTARLILIK")
    # Iki formul birbirinin tersi olmali
    for v in (20.0, 36.0, 50.0, 70.0):
        geri = azami_hiz(durma_mesafesi(v))
        if abs(geri - v) > 0.01:
            print("  DUSTU: %.1f km/h -> %.2f m -> %.3f km/h"
                  % (v, durma_mesafesi(v), geri))
            hata += 1
    print("  tamam: azami_hiz ve durma_mesafesi birbirinin tersi")

    # Ders 18'in durma mesafesiyle birebir tutmali (ayni tepki/yavaslama)
    esit("ders 18 denetimi: 33,2 m -> km/h", azami_hiz(33.2), 50.0, 0.05)

    print()
    if hata:
        print("%d DOGRULAMA DUSTU." % hata)
        return 1
    print("Butun dogrulamalar gecti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
