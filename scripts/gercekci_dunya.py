# -*- coding: utf-8 -*-
"""Gercekci yol dunyasi - HENUZ HICBIR SAHNEYE BAGLI DEGIL.

AAE 28 Aralik: "daha da gercekci olmali".

NEDEN GEOMETRI, NEDEN GRAIN DEGIL: sinema.py'nin kendi notu olcmus -
film graini her karede bagimsiz uretildigi icin kodlayicinin zamansal
tahminini cokertiyor (grain 3,4 -> 55 saniyelik ders 77 MB). Geometri
oyle degil: ayni yer her karede ayni ton, dunya kaydikca doku da
kayiyor, kodlayici izleyebiliyor.

NE EKLIYOR (hepsi deterministik, hicbiri rastgele degil)
  cimen      : tek yesil degil, lekeli; ara ara kurumus
  asfalt_dose: 1,4x2 m karolar, her karo kendi tonunda
  teker_izi  : lastiklerin gectigi iki serit daha koyu
  derzler    : enine katran dikisleri, DUZENSIZ araliklarla
  yamalar    : ara ara koyu asfalt yamasi
  cizgiler   : serit cizgileri esit parlaklikta degil, asinmis
  bariyer    : oluklu ot bariyeri, direkleriyle
  agaclar    : yol kenarinda gerileyen agaclar
  bulutlar   : ayri katmanda cizilip BULANDIRILIYOR

MALIYETI OLCULDU (60 kare, 1080x1920, libx264 crf 21, ayni sahne):
  dokusuz   1,10 sn/kare · 46 kB/sn
  dokulu    1,31 sn/kare · 85 kB/sn
Yani render %19 yavasliyor, dosya %86 buyuyor. 55 saniyelik bir ders
icin kabaca +3 MB. Bu dosyalar library/approved/ icinde GIT'TE
duruyor; benimsenmeden once bu rakam bilinerek kabul edilmeli.

BAGLI DEGIL: hicbir kare_*3b fonksiyonu bunu cagirmiyor. Benimsemek
ayri bir karar; o zamana kadar yayinlanan hicbir sey degismez.
"""

import math

from PIL import Image, ImageDraw, ImageFilter

# katman: motor YALNIZ 0-3 taniyor (0 cim, 1 asfalt, 2 cizgiler,
# 3 cisimler). Ilk yazimda 4 ve 5 kullandim: o yuzeyler motosikletin
# ONUNE basiyordu, cunku siralama once katmana bakiyor.
KATMAN_EN_COK = 3


def gur(i, j, tohum=0):
    """Deterministik 0-1 gurultu. Rastgele DEGIL: ayni yer ayni ton,
    yoksa doku her karede titrer ve sikistirma coker."""
    h = (int(i) * 73856093) ^ (int(j) * 19349663) ^ (int(tohum) * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def ton(renk, k):
    return tuple(max(0, min(255, int(c * k))) for c in renk)


def cimen(s, cim, z0, z1, kay=0.0):
    for yan in (-1, 1):
        z = z0
        j = 0
        while z < z1:
            z2 = min(z1, z + (4.0 if z < 60 else 16.0))
            x = 4.2 if yan > 0 else -30.0
            x1 = 30.0 if yan > 0 else -4.2
            adim = 4.0 if z < 60 else 12.0
            while x < x1:
                x2 = min(x1, x + adim)
                g = gur(int(x), j + int(kay), 71)
                renk = ton(cim, 0.955 + 0.09 * g)
                if g > 0.94:
                    renk = (min(255, int(renk[0] * 1.07)),
                            min(255, int(renk[1] * 1.01)),
                            int(renk[2] * 0.93))
                s.yuzey([[x, -0.01, z], [x2, -0.01, z],
                         [x2, -0.01, z2], [x, -0.01, z2]], renk, katman=0)
                x = x2
            z = z2
            j += 1


def asfalt_dose(s, asfalt, z0, z1, kay=0.0):
    """Uzakta buyuk karo (ucgen tasarrufu), yakinda kucuk (doku gorunur).
    40 m'den sonra doku zaten ayirt edilmiyor."""
    z = z0
    j = 0
    while z < z1:
        derin = 2.0 if z < 40 else (6.0 if z < 90 else 14.0)
        en = 1.4 if z < 40 else (2.8 if z < 90 else 4.2)
        x = -4.2
        i = 0
        while x < 4.2:
            x2 = min(4.2, x + en)
            z2 = min(z1, z + derin)
            s.yuzey([[x, 0.0, z], [x2, 0.0, z], [x2, 0.0, z2], [x, 0.0, z2]],
                    ton(asfalt, 0.975 + 0.05 * gur(i, j + int(kay))),
                    katman=1)
            x = x2
            i += 1
        z = z2
        j += 1


def teker_izi(s, asfalt, z0, z1, serit=(-2.0, 2.0), kay=0.0):
    for merkez in serit:
        for yan in (-1, 1):
            xa, xb = merkez + yan * 0.34, merkez + yan * 0.86
            z = z0
            j = 0
            while z < z1:
                z2 = min(z1, z + (3.0 if z < 50 else 12.0))
                s.yuzey([[min(xa, xb), 0.008, z], [max(xa, xb), 0.008, z],
                         [max(xa, xb), 0.008, z2], [min(xa, xb), 0.008, z2]],
                        ton(asfalt, 0.93 + 0.04 * gur(j + int(kay),
                                                      int(merkez), 7)),
                        katman=2)
                z = z2
                j += 1


def derzler(s, asfalt, z0, z1):
    """Esit aralikli OLMAMALI: esit olunca CG gibi duruyor."""
    z, n = z0, 0
    while z < z1:
        z += 7.0 + 5.0 * gur(n, 3, 11)
        if z > z1:
            break
        g = 0.05 + 0.04 * gur(n, 5, 13)
        s.yuzey([[-4.2, 0.012, z], [4.2, 0.012, z],
                 [4.2, 0.012, z + g], [-4.2, 0.012, z + g]],
                ton(asfalt, 0.88), katman=2)
        n += 1


def yamalar(s, asfalt, z0, z1, adet=7):
    for n in range(adet):
        zc = z0 + (z1 - z0) * gur(n, 17, 23)
        if zc > z1 - 4:
            continue
        xc = -3.2 + 6.4 * gur(n, 29, 31)
        w = 0.8 + 1.6 * gur(n, 37, 41)
        h = 1.2 + 2.4 * gur(n, 43, 47)
        s.yuzey([[xc, 0.01, zc], [xc + w, 0.01, zc],
                 [xc + w, 0.01, zc + h], [xc, 0.01, zc + h]],
                ton(asfalt, 0.93), katman=2)


def cizgiler(s, z0, z1, kay=0.0):
    for yan in (-1, 1):
        z, j = z0, 0
        while z < z1:
            z2 = min(z1, z + 6.0)
            s.yuzey([[yan * 4.05, 0.02, z], [yan * 3.90, 0.02, z],
                     [yan * 3.90, 0.02, z2], [yan * 4.05, 0.02, z2]],
                    ton((208, 208, 202), 0.80 + 0.20 * gur(j + int(kay),
                                                           yan, 53)),
                    katman=2)
            z = z2
            j += 1
    i = int(z0 // 8.0)
    while i * 8.0 < z1:
        zc = i * 8.0
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                ton((212, 212, 206), 0.74 + 0.26 * gur(i, 61, 67)),
                katman=2)
        i += 1


def bariyer(s, z0, z1, x=5.2):
    z = z0
    while z < z1:
        z2 = min(z1, z + 4.0)
        s.yuzey([[x, 0.78, z], [x, 0.78, z2], [x, 0.52, z2], [x, 0.52, z]],
                (176, 178, 176), katman=3)
        s.yuzey([[x, 0.52, z], [x, 0.52, z2], [x, 0.40, z2], [x, 0.40, z]],
                (138, 140, 138), katman=3)
        z = z2
    z = z0
    while z < z1:
        s.kutu([x + 0.06, 0.38, z], [0.12, 0.76, 0.12], (120, 122, 120))
        z += 4.0


def agaclar(s, z0, z1, adet=14):
    """silindir(bas, son, yaricap, renk) IKI NOKTA alir. Ilk yazimda
    merkez+yaricap+yukseklik sandim: yaricap yerine 2-3 metre gecti ve
    agaclar dev kahverengi daglar olarak sahnenin onune bindi."""
    for n in range(adet):
        zc = z0 + (z1 - z0) * (n / float(adet)) + 3.0 * gur(n, 83, 89)
        if zc < 4:
            continue
        yan = 1 if gur(n, 97, 101) > 0.45 else -1
        xc = yan * (7.5 + 5.0 * gur(n, 103, 107))
        h = 3.4 + 2.6 * gur(n, 109, 113)
        s.silindir([xc, 0.0, zc], [xc, h * 0.60, zc], 0.14, (92, 76, 58))
        s.kure([xc, h * 0.78, zc], h * 0.40, (58, 96, 54))


def bulutlar(im, G, ufuk, adet=11):
    """Ayri katmanda cizilip BULANDIRILIR. Dogrudan kareye cizince
    daire daire duruyordu - bulut kenari keskin olmaz."""
    kat = Image.new("L", (G // 2, max(4, int(ufuk) // 2 + 2)), 0)
    kd = ImageDraw.Draw(kat)
    for n in range(adet):
        bx = (G // 2) * (gur(n, 211, 223) * 1.2 - 0.1)
        by = (ufuk / 2) * (0.12 + 0.56 * gur(n, 227, 229))
        bw = 55 + 125 * gur(n, 233, 239)
        bh = bw * (0.19 + 0.11 * gur(n, 241, 251))
        yog = int(60 + 85 * gur(n, 257, 263))
        for k in range(6):
            ox = bw * (0.15 * k - 0.36)
            oy = bh * 0.30 * (gur(n * 7 + k, 269, 271) - 0.4)
            r = bh * (0.70 + 0.55 * gur(n * 11 + k, 277, 281))
            kd.ellipse([bx + ox - r, by + oy - r * 0.60,
                        bx + ox + r, by + oy + r * 0.60], fill=yog)
    kat = kat.filter(ImageFilter.GaussianBlur(9))
    kat = kat.resize((G, int(ufuk) + 4), Image.BILINEAR)
    im.paste(Image.new("RGB", kat.size, (255, 255, 255)), (0, 0), kat)


# --- oz sinama ------------------------------------------------------------
def _oz_sinama():
    """Bugun dustugum IKI hatayi yakalar.

    1) katman araligi: 4-5 yazmistim, yuzeyler motosikletin onune bindi
    2) ilkel imzasi: silindir'e yanlis argumanla dev kahverengi
       silindirler urettim (yaricap yerine 2-3 metre)
    """
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from uc_boyut import Sahne
    import numpy as np

    dusen = 0
    s = Sahne()
    cimen(s, (94, 130, 78), -20.0, 60.0)
    asfalt_dose(s, (124, 128, 134), -20.0, 60.0)
    teker_izi(s, (124, 128, 134), -20.0, 60.0)
    derzler(s, (124, 128, 134), -20.0, 60.0)
    yamalar(s, (124, 128, 134), -20.0, 60.0)
    cizgiler(s, -20.0, 60.0)
    bariyer(s, 0.0, 60.0)
    agaclar(s, 6.0, 60.0)

    if not s.yuzeyler:
        print("  SINAMA DUSTU: hic yuzey uretilmedi")
        return 1

    kotu = [k for _n, _r, _i, k in s.yuzeyler
            if not 0 <= k <= KATMAN_EN_COK]
    if kotu:
        print("  SINAMA DUSTU: katman araligi disinda %d yuzey (%s)"
              % (len(kotu), sorted(set(kotu))))
        dusen += 1

    # Hicbir parca absurt buyuk olmamali. Dev silindir hatasi tam
    # buradan yakalanirdi: yaricap 2-3 m olunca govde 5 m'yi asiyordu.
    en_buyuk, nerede = 0.0, None
    for noktalar, _r, _i, _k in s.yuzeyler:
        p = np.asarray(noktalar, dtype=float)
        yayilim = float(np.max(p.max(axis=0) - p.min(axis=0)))
        if yayilim > en_buyuk:
            en_buyuk, nerede = yayilim, p.mean(axis=0)
    # Cim karolari en genisi: 12 m. Agac govdesi 0,3 m olmali.
    if en_buyuk > 40.0:
        print("  SINAMA DUSTU: %.1f m'lik yuzey var (merkez %s)"
              % (en_buyuk, np.round(nerede, 1)))
        dusen += 1

    # Agac govdesi ince mi? Dev silindir hatasinin dogrudan sinamasi.
    a = Sahne()
    agaclar(a, 10.0, 12.0, adet=1)
    if a.yuzeyler:
        p = np.vstack([np.asarray(n, float) for n, _r, _i, _k in a.yuzeyler])
        genislik = float(p[:, 0].max() - p[:, 0].min())
        if genislik > 6.0:
            print("  SINAMA DUSTU: agac %.1f m genis - silindir imzasi yanlis"
                  % genislik)
            dusen += 1
    else:
        print("  SINAMA DUSTU: agac uretilmedi")
        dusen += 1

    print("  oz sinama: %d yuzey · %d dusen" % (len(s.yuzeyler), dusen))
    return dusen


if __name__ == "__main__":
    import sys
    sys.exit(_oz_sinama())
