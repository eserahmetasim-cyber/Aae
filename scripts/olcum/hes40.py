# -*- coding: utf-8 -*-
"""Ders 40 - tek seritte U donusu sigiyor mu. BAGIMSIZ HESAP.

Sahneden hicbir sey import etmiyor. Sahnedeki sayilar bu betikten
dogrulanir; ikisi ayrismissa biri yanlistir ve hangisi oldugu burada
belli olur.

GEOMETRI. Dusuk hizda, kayma yokken, iki tekerin de merkezleri ayni
donus merkezi etrafinda doner. Dingil mesafesi L, direksiyon kilit
acisi d iken:
    arka teker yaricapi  R_a = L / tan(d)
    on teker yaricapi    R_o = L / sin(d)
R_o > R_a: on teker daha genis iz cizer, cunku donus merkezine olan
uzakligi hipotenustur.

U donusu icin gereken en dar seritin genisligi, on tekerin cizdigi
dairenin CAPIDIR: 2 * R_o. Baslangicta sag kenardasin, donusun en
genis noktasinda sol kenara ulasirsin ve donus merkezi ikisinin
ortasindadir.

NEDEN ON TEKER CAPI VE "R_o + R_a" DEGIL: U donusunu tamamladiginda
geldigin seride ters yonde durman gerekiyor. On tekerin cizdigi daire
butun manevrayi cevreliyor; arka teker onun ICINDE kaliyor. Gereken
alan, cevreleyen dairenin capidir.

VARSAYIMLAR ve neden sonucu degistirmiyorlar:
  L = 1,470 m  - VARSAYIM DEGIL. AAE'nin onayli motor modelinin kayitli
                 aks konumlarindan olculdu, ders 39'da da kullanildi.
  d            - VARSAYIM. Gercek kilit acisini yayinlanmis bir
                 kaynaktan cekemedim. O yuzden tek bir deger
                 secilmiyor: 30-45 derecenin TAMAMI hesaplaniyor ve
                 sonuc her yerinde ayni cikiyor. Bir varsayimi
                 gizlemenin en durust yolu, sonucun ona bagli
                 olmadigini gostermektir.
IKINCI IDDIA - "UC HAMLE" FOLKLOR CIKTI. Tek daire sigmiyorsa kac
hamle gerekir diye hesaplayinca, hamle basina arccos(1 - serit/R) kadar
aci kazanildigi goruluyor: 35 derecede 111,4. Iki hamle 223 derece
veriyor, yani 180 icin IKISI YETIYOR ve yol seridin disina hic
cikmiyor. Ucuncu hamle donus icin degil, seritte duzgun durmak icin.
Ders bunu soyluyor, yaygin "uc hamleli donus" sozunu tekrarlamiyor.

  serit 3,50 m - Turkiye'de sehir ici serit genisligi icin yaygin
                 deger; ders 39'da da 3,50 kullanildi. Daha genis bir
                 serit (3,75) bile yetmiyor, asagida gosteriliyor.
"""
import math
import sys

L = 1.470          # dingil mesafesi, m (modelin kayitli aks konumlari)
SERIT = 3.50       # tek serit genisligi, m
IKI_SERIT = 7.00   # iki serit
ACILAR = (30.0, 35.0, 40.0, 45.0)


def yaricaplar(L_, derece):
    r = math.radians(derece)
    return L_ / math.tan(r), L_ / math.sin(r)


def main():
    print("DERS 40 - U DONUSU ICIN GEREKEN ALAN")
    print("dingil mesafesi L = %.3f m (modelin kayitli aks konumlari)" % L)
    print()
    print("  kilit     arka R    on R     gereken cap   3,50 m serit")
    satirlar = []
    for d in ACILAR:
        Ra, Ro = yaricaplar(L, d)
        cap = 2 * Ro
        yeter = cap <= SERIT
        satirlar.append((d, Ra, Ro, cap, yeter))
        print("   %4.1f°   %6.3f m  %6.3f m   %7.3f m     %s"
              % (d, Ra, Ro, cap, "yeter" if yeter else "YETMIYOR"))
    print()

    # --- dogrulamalar ----------------------------------------------------
    h = 0

    # 1) on teker her zaman disarida olmali
    for d, Ra, Ro, cap, _ in satirlar:
        if not Ro > Ra:
            print("HATA: %.1f derecede on teker arkadan genis degil" % d)
            h += 1

    # 2) kilit acisi buyudukce cap kuculmeli (tekdüze)
    caplar = [c for _, _, _, c, _ in satirlar]
    if caplar != sorted(caplar, reverse=True):
        print("HATA: cap kilit acisiyla tekduze kuculmuyor: %s" % caplar)
        h += 1

    # 3) DERSIN IDDIASI: tek serit HICBIR acida yetmiyor
    if any(y for _, _, _, _, y in satirlar):
        print("HATA: bir acida tek serit yetiyor - dersin iddiasi coker")
        h += 1
    else:
        print("dogrulama: 30-45 derece araliginin TAMAMINDA tek serit yetmiyor")

    # 4) iki serit her acida yetmeli
    if all(c <= IKI_SERIT for c in caplar):
        print("dogrulama: iki serit (%.2f m) her acida yetiyor" % IKI_SERIT)
    else:
        print("HATA: iki serit bir acida yetmiyor")
        h += 1

    # 5) ekranda gecen sayilar
    _, Ro35 = yaricaplar(L, 35.0)
    cap35 = 2 * Ro35
    acik = cap35 - SERIT
    print("dogrulama: 35 derecede cap %.2f m, serit %.2f m, acik %.2f m"
          % (cap35, SERIT, acik))
    for ad, deger, beklenen in (("35 derece capi", cap35, 5.13),
                                ("35 derece acigi", acik, 1.63)):
        if abs(deger - beklenen) > 0.005:
            print("HATA: %s %.3f, ekranda %.2f yaziyor" % (ad, deger, beklenen))
            h += 1

    # 6) daha genis serit (3,75) de yetmiyor - varsayim savunmasi
    if 2 * yaricaplar(L, 45.0)[1] > 3.75:
        print("dogrulama: 3,75 m'lik genis serit bile en iyi acida yetmiyor")
    else:
        print("NOT: 3,75 m serit 45 derecede yetiyor - ekranda soylenmeli")

    # 7) bagimsiz kontrol: Pisagor. R_o^2 = R_a^2 + L^2 olmali.
    for d, Ra, Ro, _, _ in satirlar:
        if abs(Ro * Ro - (Ra * Ra + L * L)) > 1e-9:
            print("HATA: %.1f derecede Pisagor tutmuyor" % d)
            h += 1
    if not h:
        print("dogrulama: R_o^2 = R_a^2 + L^2 dort acida da tutuyor")

    # --- HAMLELI DONUS: tek daire sigmiyorsa kac hamle gerekir ----------
    # Sag kenardan tam kilitle donerken on teker x = SERIT - R(1-cos a).
    # Seritte kalma sarti x >= 0, yani hamle basina en cok
    # a_max = arccos(1 - SERIT/R) derece kazanilir.
    print()
    print("  kilit   hamle basina   180 derece icin")
    hamleler = []
    for d in ACILAR:
        _, Ro = yaricaplar(L, d)
        oran = 1 - SERIT / Ro
        a_max = 180.0 if oran < -1 else math.degrees(math.acos(oran))
        n = int(math.ceil(180.0 / a_max))
        hamleler.append(n)
        print("   %4.1f°      %6.1f°          %d hamle" % (d, a_max, n))

    # DERSIN IKINCI IDDIASI: iki hamle yetiyor, "uc hamle" folklor.
    if set(hamleler) != {2}:
        print("HATA: hamle sayisi acilara gore degisiyor: %s" % hamleler)
        h += 1
    else:
        print("dogrulama: 30-45 derecenin TAMAMINDA iki hamle yetiyor")

    # Iki hamleli yol gercekten seritte kaliyor mu - noktadan noktaya.
    Ro35 = yaricaplar(L, 35.0)[1]
    C1 = (SERIT - Ro35, 0.0)
    t1 = math.acos(1 - SERIT / Ro35)
    P1 = (C1[0] + Ro35 * math.cos(t1), C1[1] + Ro35 * math.sin(t1))
    C2 = (2 * P1[0] - C1[0], 2 * P1[1] - C1[1])
    f0 = math.atan2(P1[1] - C2[1], P1[0] - C2[0])
    kalan = math.radians(180.0) - t1
    xler = []
    for k in range(201):
        a1 = t1 * k / 200.0
        xler.append(C1[0] + Ro35 * math.cos(a1))
        f = f0 + kalan * k / 200.0
        xler.append(C2[0] + Ro35 * math.cos(f))
    if min(xler) < -0.01 or max(xler) > SERIT + 0.01:
        print("HATA: iki hamleli yol seritten tasiyor: %.2f .. %.2f"
              % (min(xler), max(xler)))
        h += 1
    else:
        print("dogrulama: iki hamleli yol seritte kaliyor (x %.2f .. %.2f)"
              % (min(xler), max(xler)))

    # Hamle acilari ekranda yaziyor.
    for ad, deger, beklenen in (("1. hamle", math.degrees(t1), 111.4),
                                ("2. hamle", math.degrees(kalan), 68.6)):
        if abs(deger - beklenen) > 0.1:
            print("HATA: %s %.1f derece, ekranda %.1f yaziyor"
                  % (ad, deger, beklenen))
            h += 1

    print()
    if h:
        print("%d DOGRULAMA BASARISIZ" % h)
        return 1
    print("butun dogrulamalar gecti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
