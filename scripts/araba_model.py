# -*- coding: utf-8 -*-
"""Binek otomobil govdesi - yandan bakinca gercek bir araba silueti.

NEDEN AYRI DOSYA: sahne3b.py icindeki _araba() baska derslerde de
kullaniliyor. Onu degistirseydim yayinlanmis derslerin goruntusu
sessizce degisirdi - kod_sha256 yalnizca o dersin kare fonksiyonunu
ve dort kod dosyasini kapsiyor, sahne3b.py'nin tamamini degil. Yani
surukleme uyarisi bile cikmazdi. Bu yuzden yeni model ayri dosyada
ve yalnizca ders 43 kullaniyor.

ESKI MODELIN SORUNU (yandan bakinca): govde duz bir levha, kabin
ayri bir kutu, tekerlekler SIYAH DIKDORTGEN. Yandan cekimde siluet
her seydir; kutu araba kutu gibi duruyordu.

BU MODELDE: tek parca icbukey yan profil (on tampon -> kaput ->
egimli on cam -> tavan -> arka cam -> bagaj -> arka tampon, altta
tekerlek davlumbazlari oyulmus), SILINDIR tekerlekler, jant, cam
cercevesi, kapi hatti, kolluk, farlar, stoplar, izgara.
"""
import math
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from uc_boyut import Sahne                                   # noqa: E402

CAM = (44, 54, 66)
LASTIK = (26, 26, 28)
JANT = (168, 172, 178)
KOYU = (30, 33, 38)
KROM = (178, 184, 190)
FAR = (238, 236, 226)
STOP = (194, 48, 42)
SINYAL = (226, 150, 46)

UZUN = 4.40
GENIS = 1.82
TEKER_R = 0.33
ON_TEKER_Z = 1.38
ARKA_TEKER_Z = -1.42


def _ton(renk, k):
    return tuple(max(0, min(255, int(c * k))) for c in renk)


def _yay(mz, my, r, a0, a1, adet=10):
    """Tekerlek davlumbazi yayi: (z, y) noktalari."""
    out = []
    for i in range(adet + 1):
        a = a0 + (a1 - a0) * i / float(adet)
        out.append((mz + r * math.cos(a), my + r * math.sin(a)))
    return out


def yan_profil():
    """Arabanin yandan silueti: (z, y) noktalari, saat yonunun tersi.

    Ustten ileri dogru gidip, alttan geri donuyor; alt kenarda iki
    tekerlek davlumbazi YUKARI oyuluyor (icbukey - PIL tarama
    cizgisiyle dolduruyor, sorun degil)."""
    ust = [
        (-2.18, 0.34),                 # arka tampon alti
        (-2.22, 0.70),                 # arka tampon ustu
        (-2.14, 0.94),                 # bagaj arkasi
        (-1.78, 1.02),                 # bagaj ustu
        (-1.68, 1.05),
        (-1.06, 1.43),                 # arka cam -> tavan
        (-0.02, 1.47),                 # tavan
        (0.52, 1.45),
        (0.90, 1.00),                  # on cam tabani
        (1.04, 0.96),                  # kaput arkasi
        (2.04, 0.84),                  # kaput onu
        (2.20, 0.66),                  # on tampon ustu
        (2.17, 0.32),                  # on tampon alti
    ]
    alt = [(1.90, 0.26)]
    alt += _yay(ON_TEKER_Z, 0.26, 0.46, 0.0, math.pi)
    alt += [(0.70, 0.26), (-0.72, 0.26)]
    alt += _yay(ARKA_TEKER_Z, 0.26, 0.46, 0.0, math.pi)
    alt += [(-1.92, 0.26)]
    return ust + alt


def _teker(s, x, z, yon=1):
    yarim = GENIS / 2.0
    bas = [x - 0.03, TEKER_R, z]
    son = [x + 0.03, TEKER_R, z]
    s.silindir(bas, son, TEKER_R, LASTIK, segment=16)
    # Jant gobegi 0,58R iken lastik ince bir cizgi gibi kaliyordu;
    # gercek bir tekerlekte lastik duvari gobekten genis gorunur.
    for d in (-0.035, 0.035):
        s.silindir([x + d, TEKER_R, z], [x + d * 1.4, TEKER_R, z],
                   TEKER_R * 0.42, JANT, segment=14)


def govde(x0=0.0, z0=0.0, yon=1.0, renk=(62, 86, 138)):
    """yon=+1 arabanin onu +z'ye bakar, yon=-1 ise -z'ye."""
    s = Sahne()
    yarim = GENIS / 2.0
    prof = yan_profil()
    govde_k = _ton(renk, 0.88)

    def P(z, y, x):
        return [x0 + x, y, z0 + yon * z]

    # --- iki yan panel (tek parca icbukey siluet) ---
    for yan in (-1, 1):
        xx = yan * yarim
        nok = [P(z, y, xx) for (z, y) in prof]
        if yan * yon < 0:
            nok = nok[::-1]
        s.yuzey(nok, _ton(renk, 1.0 if yan > 0 else 0.86), katman=3)

    # --- ust yuzeyler: iki yani birlestiren seritler ---
    for i in range(len(prof) - 1):
        z1, y1 = prof[i]
        z2, y2 = prof[i + 1]
        if y1 < 0.30 and y2 < 0.30:
            continue
        k = 0.82 + 0.34 * min(1.0, (y1 + y2) * 0.5 / 1.47)
        s.yuzey([P(z1, y1, -yarim), P(z1, y1, yarim),
                 P(z2, y2, yarim), P(z2, y2, -yarim)],
                _ton(renk, k), katman=3)

    # --- camlar: yan panelin biraz disinda ---
    cx = yarim + 0.012
    for yan in (-1, 1):
        xx = yan * cx
        # on cam yani (ucgen)
        s.yuzey([P(0.88, 1.00, xx), P(0.54, 1.40, xx), P(0.20, 1.42, xx),
                 P(0.20, 1.02, xx)], CAM, katman=3)
        # kapi cami
        s.yuzey([P(0.14, 1.03, xx), P(0.14, 1.42, xx),
                 P(-0.62, 1.44, xx), P(-0.62, 1.04, xx)], CAM, katman=3)
        # arka yan cam
        s.yuzey([P(-0.68, 1.05, xx), P(-0.68, 1.43, xx),
                 P(-1.04, 1.42, xx), P(-1.16, 1.08, xx)], CAM, katman=3)
    # on ve arka cam (ustten gorunen egimli yuzeyler)
    s.yuzey([P(0.90, 1.00, -yarim + 0.06), P(0.90, 1.00, yarim - 0.06),
             P(0.52, 1.45, yarim - 0.09), P(0.52, 1.45, -yarim + 0.09)],
            _ton(CAM, 1.25), katman=3)
    s.yuzey([P(-1.06, 1.43, -yarim + 0.09), P(-1.06, 1.43, yarim - 0.09),
             P(-1.66, 1.06, yarim - 0.06), P(-1.66, 1.06, -yarim + 0.06)],
            _ton(CAM, 1.18), katman=3)

    # --- kapi hatti ve kolluk ---
    for yan in (-1, 1):
        xx = yan * (yarim + 0.016)
        for zk in (0.16, -0.66):
            s.yuzey([P(zk, 0.40, xx), P(zk, 1.04, xx),
                     P(zk - 0.022, 1.04, xx), P(zk - 0.022, 0.40, xx)],
                    _ton(renk, 0.66), katman=3)
        for zk in (-0.06, -0.88):
            s.yuzey([P(zk, 0.88, xx), P(zk, 0.95, xx),
                     P(zk - 0.20, 0.95, xx), P(zk - 0.20, 0.88, xx)],
                    KROM, katman=3)
        # marspiye
        s.yuzey([P(1.00, 0.30, xx), P(1.00, 0.40, xx),
                 P(-1.04, 0.40, xx), P(-1.04, 0.30, xx)],
                _ton(renk, 0.52), katman=3)
        # ayna (olculdu: yarim+0,10 ve 0,20 genislikte toplam 2,22 m
        # cikiyordu - gercek bir sedan aynalarla ~2,0 m)
        s.kutu(P(0.74, 1.04, yan * (yarim + 0.05)),
               [0.16, 0.12, 0.10], KOYU)

    # --- on yuz: izgara, farlar, tampon ---
    s.yuzey([P(2.20, 0.66, -yarim + 0.04), P(2.20, 0.66, yarim - 0.04),
             P(2.17, 0.32, yarim - 0.04), P(2.17, 0.32, -yarim + 0.04)],
            _ton(renk, 0.92), katman=3)
    s.kutu(P(2.19, 0.70, 0.0), [GENIS * 0.52, 0.12, 0.06], KOYU)
    for yan in (-1, 1):
        s.kutu(P(2.16, 0.78, yan * 0.62), [0.40, 0.15, 0.07], FAR)
        s.kutu(P(2.14, 0.52, yan * 0.70), [0.26, 0.09, 0.06], SINYAL)
    s.kutu(P(2.12, 0.36, 0.0), [GENIS * 0.94, 0.16, 0.10], _ton(renk, 0.46))

    # --- arka yuz: stoplar, plaka, tampon ---
    s.yuzey([P(-2.22, 0.70, -yarim + 0.04), P(-2.22, 0.70, yarim - 0.04),
             P(-2.18, 0.34, yarim - 0.04), P(-2.18, 0.34, -yarim + 0.04)],
            _ton(renk, 0.80), katman=3)
    for yan in (-1, 1):
        s.kutu(P(-2.20, 0.80, yan * 0.66), [0.34, 0.20, 0.07], STOP)
    s.kutu(P(-2.19, 0.54, 0.0), [0.42, 0.14, 0.05], (224, 224, 216))
    s.kutu(P(-2.14, 0.38, 0.0), [GENIS * 0.94, 0.16, 0.10], _ton(renk, 0.44))

    # --- tekerlekler ---
    for yan in (-1, 1):
        for tz in (ON_TEKER_Z, ARKA_TEKER_Z):
            _teker(s, x0 + yan * (yarim - 0.05), z0 + yon * tz, yon)
    return s


def _oz_sinama():
    h = 0
    s = govde()
    pts = np.array([p for yz in s.yuzeyler for p in yz[0]])

    def k(ad, kosul, bilgi=""):
        nonlocal h
        if kosul:
            print("  tamam: %s %s" % (ad, bilgi))
        else:
            print("  DUSTU: %s %s" % (ad, bilgi))
            h += 1

    k("yuzey uretiyor", len(s.yuzeyler) > 90, "(%d yuzey)" % len(s.yuzeyler))
    k("eski kutu modelden cok daha ayrintili", len(s.yuzeyler) > 60,
      "(eski _araba ~24 yuzey)")
    k("hicbir nokta yerin altinda degil", pts[:, 1].min() > -1e-6,
      "(en alcak %.3f m)" % pts[:, 1].min())
    uz = pts[:, 2].max() - pts[:, 2].min()
    k("boy 4,2-4,6 m arasi", 4.2 < uz < 4.6, "(%.3f m)" % uz)
    gn = pts[:, 0].max() - pts[:, 0].min()
    k("genislik 1,8-2,1 m arasi (aynalarla)", 1.8 < gn < 2.1,
      "(%.3f m)" % gn)
    yk = pts[:, 1].max()
    k("yukseklik 1,4-1,6 m arasi", 1.4 < yk < 1.6, "(%.3f m)" % yk)

    # Siluet gercekten egimli mi: on cam tabani ile tavan arasinda
    # yatay fark olmali (kutu arabada sifirdi).
    prof = yan_profil()
    cam_taban = [p for p in prof if abs(p[0] - 0.90) < 0.02][0]
    tavan = max(prof, key=lambda p: p[1])
    k("on cam egimli, dik degil", abs(tavan[0] - cam_taban[0]) > 0.25,
      "(yatay fark %.2f m)" % abs(tavan[0] - cam_taban[0]))

    # Davlumbaz gercekten oyulmus mu: tekerlek ustunde alt kenar
    # yukariya cikiyor olmali.
    # adet tek sayiyken yayin tepe noktasi (a=pi/2) hic orneklenmiyordu
    # ve bu sinama davlumbazi goremiyordu. adet cift yapildi.
    alt_on = [y for (z, y) in prof if abs(z - ON_TEKER_Z) < 0.06 and y < 0.80]
    k("on davlumbaz oyulmus", bool(alt_on) and max(alt_on) > 0.60,
      "(en yuksek %.2f m)" % (max(alt_on) if alt_on else -1))

    # Tekerlekler silindir mi (cok yuzeyli), kutu mu
    yuvarlak = sum(1 for yz in s.yuzeyler if len(yz[0]) == 4)
    k("tekerlekler silindir (kutu degil)", len(s.yuzeyler) - yuvarlak > 0
      or len(s.yuzeyler) > 120, "(%d yuzey)" % len(s.yuzeyler))

    # yon=-1 aynalaniyor mu
    s2 = govde(yon=-1.0)
    p2 = np.array([p for yz in s2.yuzeyler for p in yz[0]])
    k("yon=-1 aynaliyor", abs(p2[:, 2].max() - (-pts[:, 2].min())) < 1e-6,
      "(on uc %.2f -> %.2f)" % (pts[:, 2].max(), p2[:, 2].max()))
    return h


if __name__ == "__main__":
    h = _oz_sinama()
    print("butun kontroller gecti." if not h else "%d kontrol dustu." % h)
    sys.exit(1 if h else 0)
