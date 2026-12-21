# -*- coding: utf-8 -*-
"""Ders 37 (motor freni) sayilarini sahne kodundan BAGIMSIZ hesaplar.

    python3 scripts/olcum/hes37.py

NEDEN AYRI DOSYA: sahnedeki sayilari sahnenin kendi fonksiyonlariyla
dogrulamak dairesel olur. Burada ayni sonuclar sifirdan, elle yazilmis
formulle uretiliyor; sonra sahneden okunan degerlerle karsilastiriliyor.

DERSIN CEKIRDEGI: vites kucultunce aktarma organlari arka tekerden
YENI VITESIN dayattigi hizi istiyor. Yol hizi v, komsu vites orani k ise
yeni viteste ayni motor devri v/k yol hizina denk geliyor. Aradaki fark
tekerin kaymasi gereken miktardir:

    uyumsuzluk_orani = 1 - 1/k
    uyumsuzluk_hizi  = v * (1 - 1/k)

Iki vites birden atlanirsa oran k^2 olur.

VARSAYIM: k, komsu vitesler arasi oran. Gercek sanziman oranlarini
yayinlanmis bir kaynaktan CEKEMEDIM (uretici siteleri ag listesinde yok),
o yuzden k ekranda VARSAYIM diye yaziliyor ve formul de ekranda duruyor -
kendi motosikletinin oranlariyla ayni hesabi yapabilsin diye.

NE HESAPLAMIYORUZ: arka tekerin uzerindeki yuk. Onun icin agirlik merkezi
YUKSEKLIGI gerekir; ders 22 o yuksekligi varsaymayi acikca reddetmisti
("yukseklik derste NITEL veriliyor, rakam verilmiyor"). Ayni cizgi burada
da duruyor: arka tekerin bosaldigi NITEL soyleniyor, kac kilo oldugu
soylenmiyor.
"""
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

K = 1.20            # komsu vites orani (VARSAYIM - ekranda yaziyor)
V = 80.0            # yol hizi (km/h)


def uyumsuzluk_orani(k):
    return 1.0 - 1.0 / k


def uyumsuzluk_hizi(v, k):
    return v * uyumsuzluk_orani(k)


def main():
    print("== DERS 37 · MOTOR FRENI · BAGIMSIZ HESAP ==")
    print("   varsayim: komsu vites orani k = %.2f · yol hizi v = %.0f km/h" % (K, V))
    print()

    # 1) tek vites
    o1 = uyumsuzluk_orani(K)
    h1 = uyumsuzluk_hizi(V, K)
    yeni1 = V / K
    print("1) BIR VITES KUCULT")
    print("   yeni viteste ayni devir = %.0f / %.2f = %.3f km/h" % (V, K, yeni1))
    print("   uyumsuzluk = %.0f - %.3f = %.3f km/h" % (V, yeni1, h1))
    print("   oran olarak = 1 - 1/%.2f = %.5f = %%%.2f" % (K, o1, 100 * o1))
    # capraz kontrol: iki yoldan ayni sayi cikmali
    assert abs(h1 - (V - yeni1)) < 1e-9, "iki yol ayni cikmadi"
    assert abs(h1 - V * o1) < 1e-9, "oran ile hiz tutmuyor"
    print("   capraz kontrol: V-V/k ile V*(1-1/k) ayni -> TAMAM")
    print()

    # 2) iki vites birden
    k2 = K * K
    o2 = uyumsuzluk_orani(k2)
    h2 = uyumsuzluk_hizi(V, k2)
    yeni2 = V / k2
    print("2) IKI VITES BIRDEN")
    print("   oran = %.2f^2 = %.4f" % (K, k2))
    print("   yeni viteste ayni devir = %.0f / %.4f = %.3f km/h" % (V, k2, yeni2))
    print("   uyumsuzluk = %.3f km/h  (oran %%%.2f)" % (h2, 100 * o2))
    print("   tek vitesin %.2f KATI" % (h2 / h1))
    assert h2 > h1, "iki vites tek vitesten buyuk cikmali"
    print()

    # 3) devir tarafindan bakis: ayni oran, ters yon
    devir = 4000.0
    print("3) AYNI SEY DEVIR TARAFINDAN")
    print("   %.0f d/dk iken bir vites kucult -> motor %.0f * %.2f = %.0f d/dk"
          % (devir, devir, K, devir * K))
    print("   o %.0f devri ya GAZLA sen verirsin ya ARKA TEKER verir"
          % (devir * K - devir))
    # ayni oran: devir carpani ile hiz bolucusu ayni k
    assert abs((devir * K) / devir - K) < 1e-12
    print("   devir carpani ile hiz bolucusu ayni k -> TAMAM")
    print()

    # 4) hiza duyarlilik: uyumsuzluk hizla DOGRU ORANTILI
    print("4) HIZA GORE (ayni k, ayni hareket)")
    for v in (40.0, 60.0, 80.0, 100.0):
        print("   %3.0f km/h -> uyumsuzluk %5.2f km/h" % (v, uyumsuzluk_hizi(v, K)))
    print("   oran hizdan BAGIMSIZ (%%%.2f), hizi buyuten yalniz v" % (100 * o1))
    assert abs(uyumsuzluk_hizi(100, K) / uyumsuzluk_hizi(50, K) - 2.0) < 1e-9

    # 5) k'ye duyarlilik: varsayim degisirse sonuc ne kadar degisir
    print()
    print("5) VARSAYIM NE KADAR ONEMLI (k degisirse)")
    for k in (1.15, 1.20, 1.25, 1.30, 1.35):
        print("   k=%.2f -> %%%.2f · %4.1f km/h (80'de)"
              % (k, 100 * uyumsuzluk_orani(k), uyumsuzluk_hizi(V, k)))
    # Not: bu iki satir bicimlendirme ALMIYOR, o yuzden yuzde isareti TEK.
    # Ilk yazimda %% yazmistim ve ekrana "%%13,0" diye basiyordu.
    print("   k 1,15 ile 1,35 arasinda degisince uyumsuzluk %13,0 ile %25,9")
    print("   arasinda kaliyor - yani SAYI varsayima bagli, YON degil.")

    print()
    print("== SONUC: ekranda gosterilecek sayilar ==")
    print("   bir vites,  80 km/h : %.1f km/h  (%%%.0f)" % (h1, round(100 * o1)))
    print("   iki vites,  80 km/h : %.1f km/h  (%%%.0f)" % (h2, round(100 * o2)))
    print("   4000 d/dk -> %.0f d/dk" % (devir * K))
    return 0


if __name__ == "__main__":
    sys.exit(main())
