# -*- coding: utf-8 -*-
"""Ders 39 — donuste arka aksin iceri kestigi mesafe. BAGIMSIZ HESAP.

Sahneden hicbir sey import etmiyor. Sahnedeki sayilar bu betigin
sonuclariyla birebir tutmazsa biri yanlistir.

IKI YONTEM, BIRBIRINI DENETLIYOR
  1) KAPALI FORMUL - "tam gelismis" kesme. Arac SONSUZA KADAR ayni
     yaricapta donuyor varsayimi:
         r = sqrt(R^2 - L^2)        kesme = R - r
     Birden cok dingilde her birim kendi kadar kesiyor, kesmeler
     kareden toplaniyor:  L_etkin = sqrt(L1^2 + L2^2 + ...)
  2) BENZETIM (tractrix) - romork kurali: oncu her adimda ilerlerken
     ardindaki nokta ondan L uzakta, kendi ESKI yerine dogru kaliyor.
     Gercek yolu bu veriyor: duz giristen baslayip yay boyunca.

  NEDEN IKISI BIRDEN: kapali formul bir SINIR degeri. 90 derecelik bir
  kosede dorse o sinira YETISEMIYOR - olculen kesme 2,30 m, kapali
  formulun verdigi 3,90 m degil. Ders 90 derecelik kose anlattigi icin
  ekrandaki sayi benzetimden geliyor. Yontemler 360 derecede bulusuyor
  (3,893 / 3,903) - ikisinin de dogrulamasi bu.

  OLCUM NEREDE BITIYOR: kose bitince is bitmiyor. Dorse DUZE
  CIKTIKTAN SONRA da iceri kesmeye devam ediyor; olcumu yayin sonunda
  kesersen R=12, 90 derecede 2,30 m cikiyor, oysa gercek deger
  2,91 m - %21 eksik. Bu yuzden her olcumde 25 m duz cikis var
  (kesme 6 m'de duruyor; 6/12/25/50 m hepsi 2,908 m).

OLCU VE VARSAYIMLAR
  motosiklet dingil mesafesi 1,470 m  <- OLCUM DEGIL, DOGRUDAN VERI:
      assets/adv_motor/adv_motor_ucgen.npz icindeki
      teker_on_aks[2] - teker_arka_aks[2] = 0,740 - (-0,730)
      AAE'nin kendi onayli modelinin kayitli aks konumlari.
  cekici dingil mesafesi      3,80 m  <- VARSAYIM (ekranda yaziyor)
  dorse kral boynu-aks arasi  8,00 m  <- VARSAYIM (ekranda yaziyor)
  rijit kamyon                6,00 m  <- VARSAYIM (ekranda yaziyor)
  serit genisligi             3,50 m
  Dusuk hiz geometrisi: lastik kaymasi ve dorse salinimi OLCULMEDI.
"""
import math
import sys

MOTO = (0.740 - (-0.730),)     # (1,470 m,)
RIJIT = (6.00,)
TIR = (3.80, 8.00)
SERIT = 3.50
ADIM = 0.005                   # benzetim adimi (m) - yakinsama asagida


def etkin(dingiller):
    return math.sqrt(sum(x * x for x in dingiller))


def kapali_kesme(R, dingiller):
    """Tam gelismis (sinir) kesme. R <= L_etkin ise donus tek hamlede yok."""
    L = etkin(dingiller)
    return None if R <= L else R - math.sqrt(R * R - L * L)


def on_yolu(R, don_aci, duz=40.0, cikis=25.0, adim=ADIM):
    """On aksin yolu: duz giris, R yaricapli yay, sonra duz cikis.

    CIKIS DUZLUGU NEDEN SART: dorse kosenin bittigi yerde durmuyor,
    DUZE CIKTIKTAN SONRA da iceri kesmeye devam ediyor. Olcumu yayin
    sonunda kesersen R=12, 90 derecede 2,30 m cikiyor; duz cikis
    eklenince gercek deger 2,91 m. Ilk surumde cikis yoktu ve sayi
    %21 eksikti. Kesme 6 m cikistan sonra duruyor (6/12/25/50 m
    icin 2,908 m) - 25 m fazlasiyla yetiyor.
    """
    yol = [(-R, -duz + i * adim) for i in range(int(duz / adim) + 1)]
    for i in range(1, int(math.radians(don_aci) * R / adim) + 1):
        a = math.pi - i * adim / R
        yol.append((R * math.cos(a), R * math.sin(a)))
    bx, bz = yol[-1]
    # Baslangic yonu +z; saga don_aci kadar donunce yon (sin, cos).
    # Ilk yazimda z bileseni eksiydi: 90 derecede tesadufen dogruydu
    # (cos90 = 0) ama 45 derecede cikis GERI dogru gidiyordu ve kesme
    # 9,35 m gibi sacma bir deger veriyordu. 45 derece denenmeseydi
    # hata gorunmeyecekti.
    yon = (math.sin(math.radians(don_aci)), math.cos(math.radians(don_aci)))
    for i in range(1, int(cikis / adim) + 1):
        yol.append((bx + i * adim * yon[0], bz + i * adim * yon[1]))
    return yol


def izle(yol, L):
    """Tractrix: ardindaki nokta onculden L uzakta, kendi eski yerine dogru."""
    bx, bz = yol[0][0], yol[0][1] - L
    iz = [(bx, bz)]
    for ax, az in yol[1:]:
        dx, dz = ax - bx, az - bz
        n = math.hypot(dx, dz) or 1.0
        bx, bz = ax - L * dx / n, az - L * dz / n
        iz.append((bx, bz))
    return iz


def izler(R, dingiller, don_aci, adim=ADIM, cikis=25.0):
    """On aks + her dingilin izi. Ilk eleman on aksin yolu."""
    hepsi = [on_yolu(R, don_aci, adim=adim, cikis=cikis)]
    for L in dingiller:
        hepsi.append(izle(hepsi[-1], L))
    return hepsi


def olculen_kesme(R, dingiller, don_aci, adim=ADIM, cikis=25.0):
    """Son dingilin merkeze EN COK yaklastigi yerdeki kesme (m)."""
    son = izler(R, dingiller, don_aci, adim, cikis)[-1]
    return R - min(math.hypot(x, z) for x, z in son)


def main():
    print("DERS 39 - DONUSTE ARKA AKS ICERI KESER\n")
    print("dingil mesafeleri:")
    print("  motosiklet   %.3f m  (modelin kayitli aks konumlarindan)" % MOTO[0])
    print("  rijit kamyon %.2f m  (varsayim)" % RIJIT[0])
    print("  TIR etkin    %.3f m  = sqrt(%.2f^2 + %.2f^2)  (varsayim)"
          % (etkin(TIR), TIR[0], TIR[1]))

    print("\n90 DERECELIK KOSE + DUZ CIKIS - OLCULEN (dersin kullandigi)")
    print("  R (m)   motosiklet   rijit kamyon      TIR")
    for R in (16.0, 12.0, 10.0):
        print("  %5.1f     %6.3f      %7.3f      %7.3f"
              % (R, olculen_kesme(R, MOTO, 90), olculen_kesme(R, RIJIT, 90),
                 olculen_kesme(R, TIR, 90)))
    print("  (kose daraldikca kesme BUYUYOR - cikis duzlugu sayilinca)")

    print("\nNE KADAR DONERSEN O KADAR BUYUR (TIR, R = 12 m)")
    kap = kapali_kesme(12.0, TIR)
    for aci in (45, 90, 135, 180, 270, 360):
        k = olculen_kesme(12.0, TIR, aci)
        print("  %3d°  %.3f m   (sinirin %%%3.0f'i)" % (aci, k, 100 * k / kap))
    print("  sinir (kapali formul) %.3f m" % kap)

    k90 = olculen_kesme(12.0, TIR, 90)
    print("\n  12 m'lik 90 derecelik bir kosede TIR %.2f m iceri kesiyor:" % k90)
    print("  3,50 m'lik seridin %%%.0f'i. Motosiklet ayni kosede %.0f cm"
          % (100 * k90 / SERIT, olculen_kesme(12.0, MOTO, 90) * 100))
    print("  - %.0f kat fark. Donus 270 dereceye cikarsa (ada) %.2f m,"
          % (k90 / olculen_kesme(12.0, MOTO, 90), olculen_kesme(12.0, TIR, 270)))
    print("  yani seritten GENIS.")

    # --- dogrulama ---------------------------------------------------------
    # 1. Pisagor, kapali formulde
    for R, D in ((12.0, TIR), (12.0, MOTO), (25.0, RIJIT)):
        L, r = etkin(D), R - kapali_kesme(R, D)
        assert abs(r * r + L * L - R * R) < 1e-9
    # 2. IKI YONTEM 360 DERECEDE BULUSUYOR - ikisinin de denetimi bu
    assert abs(olculen_kesme(12.0, TIR, 360) - kap) < 0.015
    assert abs(olculen_kesme(12.0, MOTO, 360) - kapali_kesme(12.0, MOTO)) < 0.002
    # 3. Benzetim adimda yakinsamis (0,005 ile 0,0025 arasi < 1 mm)
    assert abs(olculen_kesme(12.0, TIR, 90, 0.0025)
               - olculen_kesme(12.0, TIR, 90, 0.005)) < 0.001
    # 4. Dersin ekrana yazdigi sayilar
    assert abs(olculen_kesme(12.0, TIR, 90) - 2.906) < 0.003
    assert abs(olculen_kesme(12.0, MOTO, 90) - 0.091) < 0.003
    assert abs(olculen_kesme(12.0, RIJIT, 90) - 1.454) < 0.003
    assert abs(olculen_kesme(12.0, TIR, 180) - 3.668) < 0.003
    assert abs(olculen_kesme(12.0, TIR, 270) - 3.852) < 0.003
    assert abs(kap - 3.903087) < 1e-5
    # 4b. Cikis duzlugu yeterince uzun (6 m'den sonra deger oturuyor)
    for c in (12.0, 25.0, 50.0):
        assert abs(olculen_kesme(12.0, TIR, 90, cikis=c)
                   - olculen_kesme(12.0, TIR, 90, cikis=25.0)) < 0.001
    # 4c. Olcumu yayin sonunda kesmek sayiyi DUSURUYOR - ilk surumun hatasi
    assert olculen_kesme(12.0, TIR, 90, cikis=0.0) < 0.80 * k90
    # 4d. Kose daraldikca kesme buyuyor (cikis duzlugu sayilinca)
    assert (olculen_kesme(10.0, TIR, 90) > olculen_kesme(12.0, TIR, 90)
            > olculen_kesme(16.0, TIR, 90))
    # 5. Donus acisiyla TEKDUZE buyuyor, siniri hic asmiyor
    onceki = 0.0
    for aci in (45, 90, 135, 180, 270, 359):
        k = olculen_kesme(12.0, TIR, aci)
        assert k > onceki and k < kap + 1e-6
        onceki = k
    # 6. Uzun dingil her zaman daha cok kesiyor
    assert (olculen_kesme(12.0, TIR, 90) > olculen_kesme(12.0, RIJIT, 90)
            > olculen_kesme(12.0, MOTO, 90))
    # 7. Sinir: yaricap etkin dingile esit ya da kucukse donus yok
    assert kapali_kesme(etkin(TIR), TIR) is None
    assert kapali_kesme(8.0, TIR) is None
    assert kapali_kesme(etkin(TIR) + 0.01, TIR) is not None
    # 8. Cok dingil kareden toplaniyor
    assert abs(etkin((3.0, 4.0)) - 5.0) < 1e-12
    # 9. Cok buyuk yaricapta kesme sifira gider
    assert kapali_kesme(1e6, TIR) < 1e-4
    print("\nbutun dogrulamalar gecti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
