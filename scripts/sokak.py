# -*- coding: utf-8 -*-
"""Sokak dolgusu: durak, bina, direk, korkuluk, park etmis arac.

NEDEN: AAE 1 Ocak'ta "3b goruntu cok kotu" dedi. Yol dokusu ve otobus
govdesi duzeldikten sonra geriye en buyuk kusur kaldi: DUNYA BOMBOSTU.
Bir sehir otobusu bombos yesil bir ovada duruyordu. Goz bunu hemen
sahte buluyor - gercek bir sokakta bina, durak, direk, levha var.

Ayrica bir yerlesim hatasi duzeltiliyor: kaldirim SOLA konmustu, oysa
otobus SAG seritte duruyor. Otobus sag bordura yanasir; durak da orada
olmali.

Bu dosya derse ozel degil. Butun derslerde kullanilabilsin diye ayri
duruyor ve her sey x/z parametreleriyle konumlaniyor.
"""
import math

from uc_boyut import Sahne

BETON = (176, 172, 166)
BETON_K = (148, 144, 138)
CELIK = (118, 124, 132)
CAM_D = (126, 150, 170)
KIRMIZI = (186, 64, 52)
SARI = (214, 170, 62)
KOYU = (58, 62, 68)


def _kutu(s, x0, x1, y0, y1, z0, z1, renk, katman=3):
    s.kutu([(x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0],
           [x1 - x0, y1 - y0, z1 - z0], renk, katman=katman)


# ---------------------------------------------------------------------------
def durak(s, x=7.35, z=14.0, boy=4.2, yone=1.0):
    """Otobus duragi: cam arkalik, cati, bank, levha direği.

    yone: +1 ise durak x'ten saga dogru kurulur, -1 ise sola.
    Otobusun yanastigi bordurun hangi tarafta oldugu sahneden
    sahneye degisiyor; ders 42'de otobus x=0..2,55'te, yani bordur
    x=0 ve durak x<0 tarafinda.
    """
    def X(d):
        return x + yone * d
    yuk = 2.45
    # dort direk
    for zz in (z, z + boy):
        for xx in (X(0.10), X(1.55)):
            s.silindir([xx, 0.0, zz], [xx, yuk, zz], 0.045, CELIK, segment=6)
    # cati
    _kutu(s, min(X(-0.05), X(1.72)), max(X(-0.05), X(1.72)),
          yuk, yuk + 0.09, z - 0.18, z + boy + 0.18, (92, 98, 106))
    # arka cam duvar
    s.yuzey([[X(1.58), 0.12, z], [X(1.58), 0.12, z + boy],
             [X(1.58), yuk - 0.10, z + boy], [X(1.58), yuk - 0.10, z]],
            CAM_D)
    # yan cam
    for zz in (z, z + boy):
        s.yuzey([[X(0.12), 0.12, zz], [X(1.58), 0.12, zz],
                 [X(1.58), yuk - 0.10, zz], [X(0.12), yuk - 0.10, zz]],
                CAM_D)
    # bank
    _kutu(s, min(X(0.55), X(1.50)), max(X(0.55), X(1.50)), 0.44, 0.50,
          z + 0.45, z + boy - 0.45, (150, 120, 86))
    for zz in (z + 0.55, z + boy - 0.60):
        _kutu(s, min(X(0.60), X(1.45)), max(X(0.60), X(1.45)), 0.0, 0.44,
              zz, zz + 0.06, CELIK)
    # durak levhasi
    dz = z - 0.95
    s.silindir([X(0.30), 0.0, dz], [X(0.30), 2.75, dz], 0.042, CELIK,
               segment=6)
    _kutu(s, min(X(0.30), X(0.33)), max(X(0.30), X(0.33)), 2.16, 2.72,
          dz - 0.26, dz + 0.26, (232, 232, 226))
    _kutu(s, min(X(0.28), X(0.31)), max(X(0.28), X(0.31)), 2.30, 2.58,
          dz - 0.19, dz + 0.19, KIRMIZI)
    return s


def direk(s, x, z, yuk=7.6, kol=1.5, yone=-1.0):
    """Sokak lambasi: govde + egik kol + armatur."""
    s.silindir([x, 0.0, z], [x, yuk, z], 0.075, CELIK, segment=7)
    uc = [x + yone * kol, yuk + 0.34, z]
    s.silindir([x, yuk - 0.10, z], uc, 0.055, CELIK, segment=6)
    _kutu(s, min(x + yone * kol, x + yone * kol + 0.52 * yone),
          max(x + yone * kol, x + yone * kol + 0.52 * yone),
          uc[1] - 0.14, uc[1], z - 0.12, z + 0.12, (168, 172, 178))
    return s


def bina(s, x0, x1, z0, z1, kat=4, renk=(178, 170, 158), tohum=0,
         yon=1):
    """Basit ama pencereli bina. Pencere dizisi cepheyi canlandiriyor.

    yon: cephenin hangi yuzde oldugu. +1 -> x0 yuzu (bina yolun
    SAGINDA), -1 -> x1 yuzu (bina yolun SOLUNDA). Ilk surumde bu
    parametre yoktu ve sol sıradaki binalar yola SIRTINI donuyordu:
    kadrajda iki yanda bos beton levhalar duruyordu.
    """
    kat_h = 3.05
    yuk = kat * kat_h + 0.6
    _kutu(s, x0, x1, 0.0, yuk, z0, z1, renk)
    # cati parapeti
    _kutu(s, x0 - 0.10, x1 + 0.10, yuk, yuk + 0.34, z0 - 0.10, z1 + 0.10,
          tuple(int(c * 0.88) for c in renk))
    # cephe yuzu: yon'e gore x0 ya da x1
    cx = (x0 - 0.015) if yon > 0 else (x1 + 0.015)
    # zemin kat vitrini
    s.yuzey([[cx, 0.25, z0 + 0.30], [cx, 0.25, z1 - 0.30],
             [cx, 2.70, z1 - 0.30], [cx, 2.70, z0 + 0.30]], CAM_D)
    # vitrin ustu tente
    s.yuzey([[cx, 2.86, z0 + 0.30], [cx, 2.86, z1 - 0.30],
             [cx + (-0.85 if yon > 0 else 0.85), 3.12, z1 - 0.30],
             [cx + (-0.85 if yon > 0 else 0.85), 3.12, z0 + 0.30]],
            (168, 78, 62) if (tohum % 2) else (62, 96, 140))
    # ust katlarin pencereleri
    n = max(1, int((z1 - z0) / 2.4))
    for k in range(1, kat):
        yy = 0.62 + k * kat_h
        for i in range(n):
            za = z0 + 0.55 + i * (z1 - z0 - 0.9) / max(1, n - 0.0)
            zb = min(z1 - 0.40, za + 1.15)
            if zb - za < 0.3:
                continue
            koyu = (54, 62, 74) if ((i + k + tohum) % 3) else (96, 112, 128)
            s.yuzey([[cx, yy, za], [cx, yy, zb],
                     [cx, yy + 1.42, zb], [cx, yy + 1.42, za]], koyu)
            # pencere denizligi: cephe duz bir levha gibi durmasin
            s.yuzey([[cx, yy - 0.09, za], [cx, yy - 0.09, zb],
                     [cx + (-0.10 if yon > 0 else 0.10), yy - 0.04, zb],
                     [cx + (-0.10 if yon > 0 else 0.10), yy - 0.04, za]],
                    tuple(int(c * 0.86) for c in renk))
    return s


def sira_bina(s, x0, derin, z0, z1, tohum=3, yon=1):
    """Kaldirim arkasina bina dizisi. Yukseklik ve renk degisiyor."""
    z = z0
    i = 0
    paleti = ((186, 176, 162), (168, 158, 150), (196, 182, 164),
              (158, 152, 148), (176, 164, 152))
    while z < z1:
        boy = 7.5 + ((i * 37 + tohum * 11) % 5) * 2.4
        kat = 3 + ((i * 17 + tohum * 7) % 4)
        bina(s, x0, x0 + derin, z, min(z1, z + boy), kat=kat,
             renk=paleti[(i + tohum) % len(paleti)], tohum=i, yon=yon)
        z += boy + 0.55
        i += 1
    return s


def korkuluk(s, x, z0, z1, yuk=1.05):
    """Yaya korkulugu: iki yatay boru + dikmeler."""
    for yy in (yuk, yuk * 0.55):
        s.silindir([x, yy, z0], [x, yy, z1], 0.028, CELIK, segment=5)
    z = z0
    while z <= z1 + 1e-6:
        s.silindir([x, 0.0, z], [x, yuk, z], 0.030, CELIK, segment=5)
        z += 1.45
    return s


def levha(s, x, z, yuk=2.25, renk=KIRMIZI, yuvarlak=True):
    """Trafik levhasi direği."""
    s.silindir([x, 0.0, z], [x, yuk + 0.34, z], 0.036, CELIK, segment=6)
    r = 0.29
    if yuvarlak:
        n = 10
        p = [[x - 0.004, yuk + r * math.sin(2 * math.pi * k / n),
              z + r * math.cos(2 * math.pi * k / n)] for k in range(n)]
        s.yuzey(p, renk)
        p2 = [[x - 0.010, yuk + r * 0.72 * math.sin(2 * math.pi * k / n),
               z + r * 0.72 * math.cos(2 * math.pi * k / n)] for k in range(n)]
        s.yuzey(p2, (236, 236, 230))
    return s


def _oz_sinama():
    hata = 0

    def kontrol(ad, kosul, bilgi=""):
        nonlocal hata
        if kosul:
            print("  tamam: %s %s" % (ad, bilgi))
        else:
            print("  DUSTU: %s %s" % (ad, bilgi))
            hata += 1

    import numpy as np
    for ad, f in (("durak", lambda s: durak(s, 7.35, 14.0)),
                  ("direk", lambda s: direk(s, 7.9, 22.0)),
                  ("bina", lambda s: bina(s, 10.0, 18.0, 5.0, 14.0)),
                  ("korkuluk", lambda s: korkuluk(s, 7.2, 4.0, 20.0)),
                  ("levha", lambda s: levha(s, 7.6, 9.0))):
        s = Sahne()
        f(s)
        p = np.concatenate([np.asarray(y[0]) for y in s.yuzeyler])
        kontrol("%s yuzey uretti" % ad, len(s.yuzeyler) > 3,
                "(%d yuz)" % len(s.yuzeyler))
        kontrol("%s yerin altina tasmiyor" % ad, p[:, 1].min() > -1e-6,
                "(en alt %.3f m)" % p[:, 1].min())
        if ad == "direk":
            # Sokak lambasinin KOLU yola tasar, dogrusu da budur.
            # Onemli olan tasan parcanin aracin ustunden gecmesi:
            # otobus 3,2 m, yani 5,0 m guvenli esik.
            yolda = p[p[:, 0] < 7.0]
            kontrol("direk yola tasan parcasi 5 m ustunde",
                    len(yolda) == 0 or yolda[:, 1].min() > 5.0,
                    "(en alcak %.2f m)" % (yolda[:, 1].min()
                                           if len(yolda) else 99.0))
        else:
            kontrol("%s yolun disinda (x>7,0)" % ad, p[:, 0].min() > 6.9,
                    "(en sol x=%.2f)" % p[:, 0].min())

    s = Sahne()
    sira_bina(s, 10.2, 9.0, 2.0, 60.0)
    kontrol("bina dizisi coklu bina kurdu", len(s.yuzeyler) > 120,
            "(%d yuz)" % len(s.yuzeyler))
    return hata


if __name__ == "__main__":
    import sys
    print("SOKAK DOLGUSU - OZ SINAMA")
    h = _oz_sinama()
    print("butun kontroller gecti." if not h else "%d kontrol dustu." % h)
    sys.exit(1 if h else 0)
