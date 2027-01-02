# -*- coding: utf-8 -*-
"""Ders 43 - arkandaki bosluk. BAGIMSIZ HESAP.

Sahneden ve YAML'dan hicbir sey import etmiyor: sayilar burada
sifirdan turetiliyor, sonra sahne onlari tekrar uretmek zorunda.

DIKKAT - BU DERS NE IDDIA ETMIYOR: "motosiklet otomobilden kisa
mesafede durur" DEMIYOR. Dort lastikli, ABS'li bir otomobil
genelde motosikletten SERT frenler; elimizde otomobil icin
dogrulanmis bir yavaslama sayisi yok ve o iddiayi kuramayiz.
Dersin cekirdegi zaten ona muhtac degil.

CEKIRDEK: sen frene bastiginda arkandaki surucunun ihtiyaci
  arkadakinin yolu = v * t_tepki + v^2 / (2 * a_arka)
  senin yolun       = v^2 / (2 * a_sen)
  gereken bosluk G  = arkadakinin yolu - senin yolun
a_arka = a_sen oldugunda fren mesafeleri BIRBIRINI GOTURUYOR ve
geriye yalniz TEPKI MESAFESI kaliyor: G = v * t_tepki. Bu sonuc
mutlak yavaslama degerinden BAGIMSIZ - dersin gucu burada.
"""
import math
import sys

# --- varsayimlar (ekranda da yaziyor) --------------------------------
A_SEN = 5.0          # m/s^2, ders 18 ve 30'da kaynaklanan deger
T_TEPKI = 1.0        # s, ders 30'da kaynaklanan deger
IKI_SANIYE = 2.0     # s, ders 13'un kurali


def ms(kmh):
    return kmh / 3.6


def fren_yolu(v, a):
    if a <= 0:
        raise ValueError("yavaslama pozitif olmali")
    return v * v / (2.0 * a)


def gereken_bosluk(v, t_tepki=T_TEPKI, a_sen=A_SEN, a_arka=A_SEN):
    """Arkadakinin sana carpmamasi icin gereken en az bosluk."""
    return v * t_tepki + fren_yolu(v, a_arka) - fren_yolu(v, a_sen)


def _kontrol(ad, kosul, bilgi=""):
    if kosul:
        print("  tamam: %s %s" % (ad, bilgi))
        return 0
    print("  DUSTU: %s %s" % (ad, bilgi))
    return 1


def main():
    h = 0
    v50 = ms(50.0)
    print("DERS 43 - ARKANDAKI BOSLUK - BAGIMSIZ HESAP")
    print()
    print("50 km/h = %.3f m/s" % v50)
    h += _kontrol("50 km/h dogru cevrildi", abs(v50 - 13.8889) < 1e-3,
                  "(%.4f m/s)" % v50)

    # --- 1) ESIT YAVASLAMA: fren mesafeleri goturuyor ----------------
    print()
    print("1) ESIT YAVASLAMA (ikisi de %.1f m/s^2)" % A_SEN)
    g = gereken_bosluk(v50)
    print("   gereken bosluk = %.2f m" % g)
    h += _kontrol("esit yavaslamada bosluk = tepki mesafesi",
                  abs(g - v50 * T_TEPKI) < 1e-9,
                  "(%.2f m = %.3f m/s x %.1f s)" % (g, v50, T_TEPKI))
    # SABOTAJ TARAMASI BIR DELIK BULDU: T_TEPKI'yi 1,0'dan 1,6'ya
    # cektigimde HICBIR dogrulama dusmedi. Sebep: ustteki ozdeslik
    # kontrolu iki tarafta da ayni sabiti kullaniyor, yani kendi
    # kendini dogruluyor; asagidaki ucu de t_tepki'yi acikca
    # veriyordu. Asagidaki iki kontrol sabitin KENDISINI civiliyor.
    h += _kontrol("varsayilan tepki suresi 1,0 sn (ders 30'un degeri)",
                  abs(T_TEPKI - 1.0) < 1e-9, "(%.2f sn)" % T_TEPKI)
    h += _kontrol("varsayilan cagri 13,9 m veriyor", abs(g - 13.89) < 0.02,
                  "(%.2f m)" % g)
    h += _kontrol("varsayilan senin yavaslaman 5,0 m/s^2 (ders 18)",
                  abs(A_SEN - 5.0) < 1e-9, "(%.2f m/s^2)" % A_SEN)
    # Bu OZDESLIK mutlak degerden bagimsiz olmali: baska a ile de tutsun
    for a in (3.0, 7.0, 9.0):
        gg = gereken_bosluk(v50, a_sen=a, a_arka=a)
        h += _kontrol("a=%.0f m/s^2 icin de ayni ozdeslik" % a,
                      abs(gg - v50 * T_TEPKI) < 1e-9, "(%.2f m)" % gg)

    # --- 2) TEPKI SURESI BUYUYUNCE -----------------------------------
    print()
    print("2) TEPKI SURESI (esit yavaslama)")
    for t in (1.0, 1.5, 2.0):
        gg = gereken_bosluk(v50, t_tepki=t)
        print("   t_tepki %.1f sn -> %.1f m" % (t, gg))
    h += _kontrol("1,5 sn'de 20,8 m",
                  abs(gereken_bosluk(v50, t_tepki=1.5) - 20.83) < 0.02)
    h += _kontrol("2,0 sn'de 27,8 m",
                  abs(gereken_bosluk(v50, t_tepki=2.0) - 27.78) < 0.02)

    # --- 3) IKI SANIYE KURALI YETIYOR MU -----------------------------
    print()
    iki = v50 * IKI_SANIYE
    print("3) DERS 13'UN IKI SANIYESI: %.1f m" % iki)
    durum = []
    for t, a_arka in ((1.0, 5.0), (1.5, 4.0), (2.0, 4.0)):
        gg = gereken_bosluk(v50, t_tepki=t, a_arka=a_arka)
        yeter = gg <= iki
        durum.append((t, a_arka, gg, yeter))
        print("   t=%.1f sn, arka a=%.1f -> %.1f m  %s"
              % (t, a_arka, gg, "yetiyor" if yeter else "YETMIYOR"))
    h += _kontrol("dikkatli surucude iki saniye yetiyor", durum[0][3])
    h += _kontrol("2,0 sn tepkide iki saniye YETMIYOR", not durum[2][3],
                  "(%.1f m > %.1f m)" % (durum[2][2], iki))

    # --- 4) SENIN ELINDEKI: DAHA YUMUSAK FREN ------------------------
    print()
    print("4) SEN DAHA YUMUSAK FRENLERSEN (arka: t=1,5 sn, a=4,0)")
    sert = gereken_bosluk(v50, t_tepki=1.5, a_sen=5.0, a_arka=4.0)
    yumusak = gereken_bosluk(v50, t_tepki=1.5, a_sen=3.0, a_arka=4.0)
    print("   sen 5,0 m/s^2 -> arkadaki %.1f m ister · senin yolun %.1f m"
          % (sert, fren_yolu(v50, 5.0)))
    print("   sen 3,0 m/s^2 -> arkadaki %.1f m ister · senin yolun %.1f m"
          % (yumusak, fren_yolu(v50, 3.0)))
    h += _kontrol("yumusak frende gereken bosluk yariya yakin iniyor",
                  yumusak < sert * 0.55,
                  "(%.1f m -> %.1f m)" % (sert, yumusak))
    h += _kontrol("ama senin yolun uzuyor",
                  fren_yolu(v50, 3.0) > fren_yolu(v50, 5.0),
                  "(%.1f m -> %.1f m)" % (fren_yolu(v50, 5.0),
                                          fren_yolu(v50, 3.0)))
    bedel = fren_yolu(v50, 3.0) - fren_yolu(v50, 5.0)
    kazanc = sert - yumusak
    print("   BEDEL senin yolunda +%.1f m · KAZANC arkadaki icin -%.1f m"
          % (bedel, kazanc))

    # --- 5) DURUSTLUK TARAMASI ---------------------------------------
    print()
    print("5) TARAMA: iddia hangi araliklarda ayakta kaliyor")
    kotu = 0
    en_buyuk = 0.0
    a = 3.5
    while a <= 9.01:
        t = 1.0
        while t <= 2.01:
            gg = gereken_bosluk(v50, t_tepki=t, a_arka=a)
            en_buyuk = max(en_buyuk, gg)
            if gg > iki:
                kotu += 1
            t += 0.25
        a += 0.5
    print("   arka yavaslama 3,5-9,0 m/s^2 ve tepki 1,0-2,0 sn taramasinda")
    print("   en buyuk gereken bosluk: %.1f m (iki saniye: %.1f m)"
          % (en_buyuk, iki))
    h += _kontrol("taramanin bir bolumunde iki saniye yetmiyor", kotu > 0,
                  "(%d kombinasyonda yetmiyor)" % kotu)
    h += _kontrol("arkadaki senden sert frenlerse bosluk tepkiden KUCUK",
                  gereken_bosluk(v50, a_arka=8.0) < v50 * T_TEPKI,
                  "(a_arka=8,0 -> %.1f m < %.1f m)"
                  % (gereken_bosluk(v50, a_arka=8.0), v50 * T_TEPKI))

    print()
    if h:
        print("%d DOGRULAMA DUSTU." % h)
    else:
        print("butun dogrulamalar gecti.")
    return 1 if h else 0


if __name__ == "__main__":
    sys.exit(main())
