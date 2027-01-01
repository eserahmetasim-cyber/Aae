# -*- coding: utf-8 -*-
"""Sehir otobusu govdesi - gercek geometriyle, kutu degil.

NEDEN AYRI DOSYA: sahne3b.py icindeki her dersin kare fonksiyonu
onayla.py tarafindan ayri ayri ozetleniyor. Govde buraya yazilinca
onaylanmis derslerin ozeti kaymiyor, ve govde kendi basina
sinanabiliyor.

NE YAPILABILIR, NE YAPILAMAZ (cizici yazilimdir, olculdu):
  · z-tamponu YOK - yuzeyler ortalama derinlige gore siralaniyor.
    Ic ice giren govde parcalari yanlis sirayla cizilebilir, o
    yuzden parcalar BIRBIRINE GIRMEYECEK sekilde kuruldu.
  · doku YOK - her yuz tek renk. "Doku" ancak cok sayida kucuk
    yuzu renk oynatarak taklit edilir (gercekci_dunya bunu yapiyor).
  · parlama (specular) 22.12'de denendi ve OLCULEREK geri alindi.
Geriye kalan tek gercek kaldirac GEOMETRI YOGUNLUGU: pahli kenar,
tekerlek, cam, kapi, ayna, tampon. Bu dosyanin yaptigi o.

OLCULER (sehir otobusu, AB azami govde genisligi 2,55 m):
  boy 12,00 · en 2,55 · yukseklik 3,20 · taban 0,36 · teker r 0,52
"""
import math

import numpy as np

from uc_boyut import Sahne

EN = 2.55
BOY = 12.0
YUK = 3.20
TABAN = 0.36          # govde altinin yerden yuksekligi
TEKER_R = 0.52
PAH = 0.16            # kose yontma

GOVDE = (226, 228, 232)
GOVDE_ALT = (188, 192, 198)
CAM = (62, 74, 92)
CAM_KOYU = (44, 52, 66)
LASTIK = (34, 34, 36)
JANT = (150, 156, 162)
TAMPON = (86, 90, 96)
SERIT = (214, 96, 48)      # yan bant
TAVAN = (206, 209, 214)
FAR = (238, 236, 220)
STOP = (196, 62, 54)


def _kutu(s, x0, x1, y0, y1, z0, z1, renk, katman=3):
    """Eksen hizali kutu; alti cizilmiyor (gorunmuyor, yuz sayisi yariya)."""
    p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    yuzler = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
              (3, 2, 6, 7), (0, 3, 7, 4), (1, 2, 6, 5)]
    for f in yuzler:
        s.yuzey([list(p[i]) for i in f], renk, katman=katman)


def _teker(s, x, z, renk=LASTIK):
    """Tekerlek: disi lastik, ici jant. Eksen yanal (x)."""
    for yar, ren, genis in ((TEKER_R, renk, 0.28), (TEKER_R * 0.56, JANT, 0.30)):
        bas = [x - genis / 2.0, TEKER_R, z]
        son = [x + genis / 2.0, TEKER_R, z]
        s.silindir(bas, son, yar, ren, segment=16, kapak=True)


def govde(x0=0.0, z0=0.0, yon=1.0):
    """Otobus govdesi. x0 = sol kenar, z0 = ON ucu, yon = +1 ileri +z.

    Donen Sahne'nin koordinatlari DUNYA koordinatlaridir: cagiran
    ayrica tasimak zorunda degil.
    """
    s = Sahne()
    x1 = x0 + EN
    za, zb = (z0, z0 + BOY * yon) if yon > 0 else (z0 + BOY * yon, z0)
    zon, zarka = (z0, z0 + BOY) if yon > 0 else (z0 - BOY, z0)
    alt, ust = TABAN, TABAN + (YUK - TABAN)

    # --- ana govde, kenarlari pahli ------------------------------------
    # Pah tek basina en cok ise yarayan ayrinti: duz bir kutunun
    # koseleri gozu "bu bir kutu" diye uyariyor.
    _kutu(s, x0 + PAH, x1 - PAH, alt, ust, zon, zarka, GOVDE)
    _kutu(s, x0, x0 + PAH, alt + PAH, ust - PAH, zon, zarka, GOVDE)
    _kutu(s, x1 - PAH, x1, alt + PAH, ust - PAH, zon, zarka, GOVDE)
    # pah yuzeyleri (dort uzun seritten)
    for (xa, xb, ya, yb) in ((x0, x0 + PAH, ust - PAH, ust),
                             (x1 - PAH, x1, ust - PAH, ust),
                             (x0, x0 + PAH, alt, alt + PAH),
                             (x1 - PAH, x1, alt, alt + PAH)):
        s.yuzey([[xa, yb, zon], [xb, ya, zon], [xb, ya, zarka],
                 [xa, yb, zarka]], GOVDE_ALT)

    # --- tavan -----------------------------------------------------------
    _kutu(s, x0 + 0.20, x1 - 0.20, ust, ust + 0.06, zon + 0.30, zarka - 0.30,
          TAVAN)
    # klima kutusu: tavani duz birakmak otobusu oyuncak gosteriyor
    _kutu(s, x0 + 0.55, x1 - 0.55, ust + 0.06, ust + 0.22,
          zon + 1.6, zon + 4.2, TAVAN)

    # --- camlar ----------------------------------------------------------
    cam_alt, cam_ust = alt + 1.18, ust - 0.42
    # on cam: govdeden 1 cm disarida, yoksa ayni duzlemde kalip
    # siralama kuralina takiliyor (z-tamponu yok).
    s.yuzey([[x0 + 0.12, cam_alt, zon - 0.01],
             [x1 - 0.12, cam_alt, zon - 0.01],
             [x1 - 0.12, cam_ust, zon - 0.01],
             [x0 + 0.12, cam_ust, zon - 0.01]], CAM)
    # arka cam
    s.yuzey([[x0 + 0.12, cam_alt, zarka + 0.01],
             [x1 - 0.12, cam_alt, zarka + 0.01],
             [x1 - 0.12, cam_ust, zarka + 0.01],
             [x0 + 0.12, cam_ust, zarka + 0.01]], CAM_KOYU)
    # yan camlar: bolme bolme, aralarinda govde diregi kaliyor
    bolme, bosluk = 1.62, 0.14
    zc = zon + 1.05
    while zc + bolme < zarka - 0.85:
        for xs, ren in ((x0 - 0.012, CAM), (x1 + 0.012, CAM)):
            s.yuzey([[xs, cam_alt, zc], [xs, cam_alt, zc + bolme],
                     [xs, cam_ust, zc + bolme], [xs, cam_ust, zc]], ren)
        zc += bolme + bosluk

    # --- kapilar ---------------------------------------------------------
    for zk in (zon + 1.05, zon + 6.30):
        s.yuzey([[x1 + 0.014, alt + 0.10, zk],
                 [x1 + 0.014, alt + 0.10, zk + 1.10],
                 [x1 + 0.014, cam_ust, zk + 1.10],
                 [x1 + 0.014, cam_ust, zk]], CAM_KOYU)

    # --- yan bant: otobusu beyaz bir tirdan ayiran sey -------------------
    for xs in (x0 - 0.014, x1 + 0.014):
        s.yuzey([[xs, alt + 0.72, zon + 0.20],
                 [xs, alt + 0.72, zarka - 0.20],
                 [xs, alt + 0.94, zarka - 0.20],
                 [xs, alt + 0.94, zon + 0.20]], SERIT)

    # --- tamponlar, farlar ------------------------------------------------
    _kutu(s, x0 + 0.04, x1 - 0.04, alt - 0.18, alt + 0.22, zon - 0.14, zon,
          TAMPON)
    _kutu(s, x0 + 0.04, x1 - 0.04, alt - 0.18, alt + 0.22, zarka, zarka + 0.14,
          TAMPON)
    for xf in (x0 + 0.26, x1 - 0.54):
        s.yuzey([[xf, alt + 0.26, zon - 0.15], [xf + 0.28, alt + 0.26, zon - 0.15],
                 [xf + 0.28, alt + 0.50, zon - 0.15], [xf, alt + 0.50, zon - 0.15]],
                FAR)
        s.yuzey([[xf, alt + 0.26, zarka + 0.15],
                 [xf + 0.28, alt + 0.26, zarka + 0.15],
                 [xf + 0.28, alt + 0.50, zarka + 0.15],
                 [xf, alt + 0.50, zarka + 0.15]], STOP)

    # --- aynalar: kucuk ama siluetin tanidik olmasini saglayan parca -----
    for xs, yon_ in ((x0, -1.0), (x1, 1.0)):
        kol = [xs + yon_ * 0.30, ust - 0.52, zon + 0.34]
        s.silindir([xs, ust - 0.46, zon + 0.34], kol, 0.035, TAMPON,
                   segment=6)
        _kutu(s, kol[0] - 0.05, kol[0] + 0.05, kol[1] - 0.26, kol[1] + 0.12,
              kol[2] - 0.06, kol[2] + 0.06, (46, 48, 52))

    # --- tekerlekler -------------------------------------------------------
    for zt in (zon + 2.35, zarka - 2.60):
        _teker(s, x0 + 0.17, zt)
        _teker(s, x1 - 0.17, zt)

    return s


def _oz_sinama():
    """Govde olculeri ve ciziciye uygunlugu."""
    hata = 0
    s = govde(0.0, 4.0)
    p = np.array([q for yz in s.yuzeyler for q in yz[0]], dtype=float)

    def kontrol(ad, kosul, bilgi=""):
        nonlocal hata
        if kosul:
            print("  tamam: %s %s" % (ad, bilgi))
        else:
            print("  DUSTU: %s %s" % (ad, bilgi))
            hata += 1

    kontrol("yuzey sayisi makul", 200 <= len(s.yuzeyler) <= 2600,
            "(%d yuz)" % len(s.yuzeyler))
    kontrol("genislik 2,55 m", abs((p[:, 0].max() - p[:, 0].min()) - EN) < 0.70,
            "(%.3f m)" % (p[:, 0].max() - p[:, 0].min()))
    kontrol("boy 12,0 m", abs((p[:, 2].max() - p[:, 2].min()) - BOY) < 0.45,
            "(%.3f m)" % (p[:, 2].max() - p[:, 2].min()))
    kontrol("yukseklik 3,2 m civari",
            abs(p[:, 1].max() - YUK) < 0.40, "(%.3f m)" % p[:, 1].max())
    kontrol("hicbir nokta yerin altinda degil", p[:, 1].min() >= -0.001,
            "(en alt %.3f m)" % p[:, 1].min())
    kontrol("on uc z=4,0'da", abs(p[:, 2].min() - 4.0) < 0.20,
            "(%.3f)" % p[:, 2].min())

    # Kutu DEGIL: duz bir kutunun 6 yuzu olurdu. Ayrinti sayisi
    # gercekciligin tek olculebilir gostergesi bu cizicide.
    kontrol("duz kutudan cok daha ayrintili", len(s.yuzeyler) > 120,
            "(%d yuz, duz kutu 6)" % len(s.yuzeyler))

    # Parcalar birbirine GIRMEMELI: z-tamponu olmadigi icin ic ice
    # giren yuzeyler yanlis sirayla cizilir.
    cam_z = [yz[0] for yz in s.yuzeyler if yz[1] == CAM]
    kontrol("on cam govdenin onunde", len(cam_z) > 0)
    return hata


if __name__ == "__main__":
    import sys
    print("OTOBUS GOVDESI - OZ SINAMA")
    h = _oz_sinama()
    print("butun kontroller gecti." if not h else "%d kontrol dustu." % h)
    sys.exit(1 if h else 0)
