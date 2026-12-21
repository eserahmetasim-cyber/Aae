# -*- coding: utf-8 -*-
"""Ders 38 — hemzemin gecitte ray acisi. BAGIMSIZ HESAP.

Sahneden hicbir sey import etmiyor. Sahnedeki sayilar bu betigin
sonuclariyla birebir tutmazsa biri yanlistir.

GEOMETRI
  Yol dogrultusu x. Ray cizgisi yolla alfa acisi yapiyor (alfa=90 ise
  ray yola dik, duz gidince zaten 90 derecede kesiyorsun).
  Duz giderken rayi kesme acin = alfa.
  Raya DIK kesmek icin rotani (90 - alfa) kadar cevirmen gerek: fi.

  Ray cifti arasindaki DIK mesafe = ekartman g. Raya dik ilerlerken
  bandi gecmek icin kat edilen yol = g. Bunun yol eksenindeki
  bilesenleri: ileri g*cos(fi), YANA g*sin(fi).
  Yani 90 derecenin yan bedeli:  L = g * sin(fi)

VARSAYIMLAR (hepsi ekranda yaziyor)
  g = 1,435 m   standart ekartman (TCDD dahil yaygin standart)
  s = 4,00 m    cift hatta hat eksenleri arasi - EN DAR tipik deger
                secildi: en bagislayici durumda bile yetmiyorsa
                sonuc saglamdir
  W = 3,50 m    serit genisligi
  c = 0,55 m    serit cizgisine birakilan pay (motor merkez hattindan)
  oda = W - 2c = 2,40 m   kullanilabilir yan koridor
"""
import math
import sys

G = 1.435        # ekartman (m)
S = 4.00         # cift hat eksen arasi (m) - VARSAYIM, en dar tipik
W = 3.50         # serit (m)
C = 0.55         # cizgiye pay (m)
ODA = W - 2 * C  # 2,40 m

D_CIFT = S + G   # cift hatta dis raydan dis raya dik mesafe


def fi(alfa):
    """Raya dik kesmek icin gereken rota degisimi (derece)."""
    return 90.0 - alfa


def yan_bedel(dik_mesafe, fi_derece):
    """90 derecede kesmenin yan bedeli (m)."""
    return dik_mesafe * math.sin(math.radians(fi_derece))


def esik_alfa(dik_mesafe, oda=ODA):
    """Yan oda bitmeden kesilebilen EN KUCUK alfa (derece).
    oda >= dik_mesafe ise her aci sigar -> None."""
    if oda >= dik_mesafe:
        return None
    return 90.0 - math.degrees(math.asin(oda / dik_mesafe))


def main():
    print("DERS 38 - HEMZEMIN GECITTE RAY ACISI")
    print("varsayimlar: g=%.3f m · s=%.2f m · serit=%.2f m · pay=%.2f m"
          " -> yan oda=%.2f m\n" % (G, S, W, C, ODA))

    print("TEK HAT (dik mesafe %.3f m)" % G)
    print("  alfa    fi     1 m ileri    yan bedel   odanin")
    print("  (ray)  (donus)  = yana         (m)       yuzdesi")
    for a in (75, 60, 45, 30, 20):
        f = fi(a)
        print("  %3d°    %3d°    %.3f m      %.3f      %%%2.0f"
              % (a, f, math.tan(math.radians(f)), yan_bedel(G, f),
                 100.0 * yan_bedel(G, f) / ODA))
    print("  en kotu (fi=90): %.3f m = odanin %%%.0f'i"
          % (G, 100.0 * G / ODA))
    e1 = esik_alfa(G)
    print("  esik: %s\n" % ("YOK - tek hat her acida sigiyor" if e1 is None
                            else "alfa < %.1f° sigmiyor" % e1))

    print("CIFT HAT (dis raydan dis raya %.3f m)" % D_CIFT)
    print("  alfa    fi     yan bedel   odanin")
    for a in (80, 75, 70, 64, 60, 45):
        f = fi(a)
        y = yan_bedel(D_CIFT, f)
        print("  %3d°    %3d°    %.3f m     %%%3.0f%s"
              % (a, f, y, 100.0 * y / ODA, "   <- YETMIYOR" if y > ODA else ""))
    e2 = esik_alfa(D_CIFT)
    print("  esik: alfa < %.2f° ise tek diyagonalde 90° IMKANSIZ" % e2)
    print("        (fi > %.2f°)" % (90.0 - e2))

    print("\nIKI HAT ARASINDAKI BOSLUK: %.3f m dik mesafe" % (S - G))
    print("  -> cift hat tek diyagonal yerine IKI ayri gecise bolunebilir;")
    print("     bu betik o bolunmeyi OLCMUYOR, yalnizca tek diyagonali.")

    # --- dogrulama ---
    assert abs(yan_bedel(G, 30) - 0.7175) < 5e-4
    assert abs(yan_bedel(G, 45) - 1.0147) < 5e-4
    assert abs(yan_bedel(G, 60) - 1.2428) < 5e-4
    assert abs(yan_bedel(D_CIFT, 30) - 2.7175) < 5e-4
    assert esik_alfa(G) is None, "tek hat sigmali"
    assert abs(esik_alfa(D_CIFT) - 63.79) < 0.01
    assert yan_bedel(D_CIFT, 30) > ODA, "cift hat 60°'de yetmemeli"
    assert yan_bedel(G, 90) < ODA, "tek hat en kotude bile sigmali"
    print("\nbutun dogrulamalar gecti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
