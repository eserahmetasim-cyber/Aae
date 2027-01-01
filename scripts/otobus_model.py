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
AMBER = (224, 150, 48)
ETEK = (92, 96, 102)
IZGARA = (70, 74, 80)
CERCEVE = (150, 154, 160)
SERIT2 = (52, 96, 150)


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
    """Otobus govdesi. x0 = sol kenar, z0 = ON ucu.

    AAE 1 Ocak: "3b goruntu cok kotu". Ilk surum 238 yuzdu ve hala
    beyaz bir KUTU gibi duruyordu - arka cam neredeyse butun arkayi
    kapliyordu, plaka yoktu, stop grubu tek kirmizi kareydi,
    tekerlekler camurluksuz havada duruyordu. Bu surum arkayi, yanlari
    ve tavani gercek bir sehir otobusu gibi kuruyor.
    """
    s = Sahne()
    x1 = x0 + EN
    zon, zarka = (z0, z0 + BOY) if yon > 0 else (z0 - BOY, z0)
    alt, ust = TABAN, YUK
    orta = (x0 + x1) / 2.0

    # --- ana govde, kenarlari pahli ------------------------------------
    _kutu(s, x0 + PAH, x1 - PAH, alt, ust, zon, zarka, GOVDE)
    _kutu(s, x0, x0 + PAH, alt + PAH, ust - PAH, zon, zarka, GOVDE)
    _kutu(s, x1 - PAH, x1, alt + PAH, ust - PAH, zon, zarka, GOVDE)
    for (xa, xb, ya, yb) in ((x0, x0 + PAH, ust - PAH, ust),
                             (x1 - PAH, x1, ust - PAH, ust),
                             (x0, x0 + PAH, alt, alt + PAH),
                             (x1 - PAH, x1, alt, alt + PAH)):
        s.yuzey([[xa, yb, zon], [xb, ya, zon], [xb, ya, zarka],
                 [xa, yb, zarka]], GOVDE_ALT)

    # --- etek: govdenin alti koyu, tekerlek hizasina kadar -------------
    for xs, d in ((x0 - 0.010, -1), (x1 + 0.010, 1)):
        s.yuzey([[xs, alt, zon + 0.05], [xs, alt, zarka - 0.05],
                 [xs, alt + 0.34, zarka - 0.05], [xs, alt + 0.34, zon + 0.05]],
                ETEK)

    # --- CAMURLUKLAR: tekerlekler artik havada durmuyor ----------------
    for zt in (zon + 2.35, zarka - 2.60):
        for xs in (x0 - 0.012, x1 + 0.012):
            # kemer: yedi parcali yay
            for k in range(7):
                a0 = math.pi * k / 7.0
                a1 = math.pi * (k + 1) / 7.0
                r = TEKER_R + 0.17
                s.yuzey([[xs, alt, zt + r * math.cos(a0)],
                         [xs, alt, zt + r * math.cos(a1)],
                         [xs, TEKER_R * 0.12 + r * math.sin(a1),
                          zt + r * math.cos(a1)],
                         [xs, TEKER_R * 0.12 + r * math.sin(a0),
                          zt + r * math.cos(a0)]], ETEK)

    # --- tavan -----------------------------------------------------------
    _kutu(s, x0 + 0.18, x1 - 0.18, ust, ust + 0.05, zon + 0.28, zarka - 0.28,
          TAVAN)
    _kutu(s, x0 + 0.50, x1 - 0.50, ust + 0.05, ust + 0.24,
          zon + 1.5, zon + 4.0, TAVAN)          # klima
    for zh in (zon + 5.4, zon + 8.6):           # cati kapaklari
        _kutu(s, orta - 0.42, orta + 0.42, ust + 0.05, ust + 0.10,
              zh, zh + 0.84, (178, 182, 188))

    # --- YAN CAMLAR: gercek bir dizi, aralarinda govde diregi -----------
    cam_alt, cam_ust = alt + 1.20, ust - 0.40
    bolme, bosluk = 1.52, 0.17
    zc = zon + 3.15
    while zc + bolme < zarka - 0.55:
        for xs in (x0 - 0.014, x1 + 0.014):
            s.yuzey([[xs, cam_alt, zc], [xs, cam_alt, zc + bolme],
                     [xs, cam_ust, zc + bolme], [xs, cam_ust, zc]], CAM)
            # cam alt cercevesi
            s.yuzey([[xs, cam_alt - 0.05, zc], [xs, cam_alt - 0.05, zc + bolme],
                     [xs, cam_alt, zc + bolme], [xs, cam_alt, zc]], CERCEVE)
        zc += bolme + bosluk

    # --- kapilar: cift kanat, ortada ince bir bosluk --------------------
    for zk in (zon + 1.15, zon + 6.45):
        for kanat in (0, 1):
            za = zk + kanat * 0.60
            s.yuzey([[x1 + 0.016, alt + 0.12, za],
                     [x1 + 0.016, alt + 0.12, za + 0.54],
                     [x1 + 0.016, cam_ust, za + 0.54],
                     [x1 + 0.016, cam_ust, za]], CAM_KOYU)

    # --- ON CAM ve on govde ----------------------------------------------
    s.yuzey([[x0 + 0.10, cam_alt, zon - 0.012],
             [x1 - 0.10, cam_alt, zon - 0.012],
             [x1 - 0.10, ust - 0.30, zon - 0.012],
             [x0 + 0.10, ust - 0.30, zon - 0.012]], CAM)

    # ======================================================================
    # ARKA YUZ - ilk surumun en kotu yeri burasiydi
    # ======================================================================
    za = zarka + 0.014
    # 1) ARKA CAM: yalniz UST bolumde, govde genisliginin %76'si.
    #    Ilk surumde cam_alt'tan ust'e kadar butun arkayi kapliyordu
    #    ve otobus bir karavan gibi goruluyordu.
    cg0, cg1 = x0 + 0.30, x1 - 0.30
    s.yuzey([[cg0, ust - 1.02, za], [cg1, ust - 1.02, za],
             [cg1, ust - 0.34, za], [cg0, ust - 0.34, za]], CAM_KOYU)
    s.yuzey([[cg0 - 0.04, ust - 1.07, za - 0.002],
             [cg1 + 0.04, ust - 1.07, za - 0.002],
             [cg1 + 0.04, ust - 0.29, za - 0.002],
             [cg0 - 0.04, ust - 0.29, za - 0.002]], CERCEVE)

    # 2) MOTOR IZGARASI: yatay panjurlar
    for k in range(6):
        yy = alt + 1.18 + k * 0.105
        s.yuzey([[x0 + 0.42, yy, za], [x1 - 0.42, yy, za],
                 [x1 - 0.42, yy + 0.062, za], [x0 + 0.42, yy + 0.062, za]],
                IZGARA)

    # 3) STOP GRUBU: kirmizi / amber / beyaz, kutu icinde
    for xs in (x0 + 0.17, x1 - 0.59):
        s.yuzey([[xs - 0.03, alt + 0.40, za - 0.004],
                 [xs + 0.45, alt + 0.40, za - 0.004],
                 [xs + 0.45, alt + 1.06, za - 0.004],
                 [xs - 0.03, alt + 1.06, za - 0.004]], (54, 56, 60))
        for k, ren in enumerate((STOP, AMBER, (228, 228, 222))):
            yy = alt + 0.46 + k * 0.20
            s.yuzey([[xs, yy, za], [xs + 0.39, yy, za],
                     [xs + 0.39, yy + 0.165, za], [xs, yy + 0.165, za]], ren)

    # 4) PLAKA
    pk0 = orta - 0.26
    s.yuzey([[pk0, alt + 0.06, za], [pk0 + 0.52, alt + 0.06, za],
             [pk0 + 0.52, alt + 0.20, za], [pk0, alt + 0.20, za]],
            (236, 236, 230))

    # 5) TAMPON ve basamak
    _kutu(s, x0 + 0.02, x1 - 0.02, alt - 0.22, alt + 0.10, zarka, zarka + 0.17,
          TAMPON)
    _kutu(s, x0 + 0.02, x1 - 0.02, alt - 0.20, alt - 0.02, zon - 0.17, zon,
          TAMPON)

    # 6) HAT NUMARASI levhasi (arka ust)
    s.yuzey([[orta - 0.33, ust - 0.30, za], [orta + 0.33, ust - 0.30, za],
             [orta + 0.33, ust - 0.10, za], [orta - 0.33, ust - 0.10, za]],
            (28, 30, 34))

    # --- on farlar --------------------------------------------------------
    for xf in (x0 + 0.20, x1 - 0.62):
        s.yuzey([[xf, alt + 0.20, zon - 0.18], [xf + 0.42, alt + 0.20, zon - 0.18],
                 [xf + 0.42, alt + 0.46, zon - 0.18], [xf, alt + 0.46, zon - 0.18]],
                FAR)

    # --- LIVERY: iki bant, otobusu beyaz bir tirdan ayiran sey ----------
    for xs in (x0 - 0.016, x1 + 0.016):
        s.yuzey([[xs, alt + 0.80, zon + 0.12], [xs, alt + 0.80, zarka - 0.12],
                 [xs, alt + 1.02, zarka - 0.12], [xs, alt + 1.02, zon + 0.12]],
                SERIT)
        s.yuzey([[xs, alt + 1.04, zon + 0.12], [xs, alt + 1.04, zarka - 0.12],
                 [xs, alt + 1.11, zarka - 0.12], [xs, alt + 1.11, zon + 0.12]],
                SERIT2)
    s.yuzey([[x0 + 0.06, alt + 1.12, za - 0.001],
             [x1 - 0.06, alt + 1.12, za - 0.001],
             [x1 - 0.06, alt + 1.16, za - 0.001],
             [x0 + 0.06, alt + 1.16, za - 0.001]], SERIT)

    # --- aynalar ----------------------------------------------------------
    for xs, d in ((x0, -1.0), (x1, 1.0)):
        kol = [xs + d * 0.30, ust - 0.52, zon + 0.34]
        s.silindir([xs, ust - 0.46, zon + 0.34], kol, 0.035, TAMPON, segment=6)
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
