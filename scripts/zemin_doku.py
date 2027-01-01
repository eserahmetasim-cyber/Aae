# -*- coding: utf-8 -*-
"""Zemin dokusu: yol duzlemini PIKSEL PIKSEL isin atarak boyar.

NEDEN: AAE 1 Ocak'ta "3b goruntu cok kotu" dedi. Kareyi inceleyince
en buyuk kusur yoldu - dev bir DAMA TAHTASI gibi duruyordu. Sebebi
su: cizicide doku yok, zemin kucuk dortgenlere bolunup her dortgene
TEK DUZ renk veriliyor. Kamera 2,3 m yukaridayken on plandaki 0,9 m
karo ekranda 300 pikseli asiyor, yani karo GOZLE goruluyor.

Karoyu kucultmek cozum degil: ekranda sabit 26 piksel tutmak icin
3 m mesafede 3,6 cm karo gerekiyordu, bu da yuz binlerce ucgen.

GERCEK COZUM: yol DUZ BIR DUZLEM (y=0). Kameranin tabani ortonormal
oldugu icin her ekran pikselinin isin yonu kapali formulle
cozulebiliyor, isin duzlemi tam olarak nerede kesiyorsa oradaki
dokuyu hesapliyoruz. Bu bir yaklasiklik degil - perspektif olarak
DOGRU doku eslemesi, uc boyutlu yuzey sayisi hic artmadan.

AYRICA MIP ESLEMESI YAPILIYOR: uzaktaki bir pikselin kapsadigi
dunya alani buyuyor; dalga boyu o alandan kucuk olan gurultu
katmanlari sonumleniyor. Yapilmazsa uzak asfalt titriyor (aliasing).
"""
import math

import numpy as np


# ---------------------------------------------------------------------------
#  Gurultu: degerli (value) gurultu, numpy uzerinde vektorel
# ---------------------------------------------------------------------------
def _karis(a):
    """Hash: tam sayi izgarasindan 0..1 arasi tekrarlanabilir deger."""
    a = np.asarray(a, dtype=np.int64)
    a = (a ^ 61) ^ (a >> 16)
    a = a + (a << 3)
    a = a ^ (a >> 4)
    a = a * np.int64(0x27d4eb2d)
    a = a ^ (a >> 15)
    return a


def _izgara(ix, iz, tohum):
    h = _karis(ix * np.int64(374761393) + iz * np.int64(668265263)
               + np.int64(tohum) * np.int64(2654435761))
    return (h & 0xffffff).astype(np.float64) / float(0xffffff)


def gurultu(x, z, tohum=0):
    """Iki boyutlu degerli gurultu, yumusak aradegerleme. 0..1."""
    x0 = np.floor(x)
    z0 = np.floor(z)
    fx = x - x0
    fz = z - z0
    # smoothstep: kare izgara izleri gorunmesin
    ux = fx * fx * (3.0 - 2.0 * fx)
    uz = fz * fz * (3.0 - 2.0 * fz)
    i0 = x0.astype(np.int64)
    j0 = z0.astype(np.int64)
    a = _izgara(i0, j0, tohum)
    b = _izgara(i0 + 1, j0, tohum)
    c = _izgara(i0, j0 + 1, tohum)
    d = _izgara(i0 + 1, j0 + 1, tohum)
    return (a * (1 - ux) * (1 - uz) + b * ux * (1 - uz)
            + c * (1 - ux) * uz + d * ux * uz)


def _yumusak_esik(kenar0, kenar1, x):
    """kenar0/kenar1 skaler YA DA dizi olabilir (piksel genisligine
    gore degisen kenar yumusatma icin dizi gerekiyor)."""
    genis = np.maximum(np.asarray(kenar1, dtype=float)
                       - np.asarray(kenar0, dtype=float), 1e-9)
    t = np.clip((x - kenar0) / genis, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
#  Isin / duzlem kesisimi
# ---------------------------------------------------------------------------
def duzlem_noktalari(kamera, G, Y):
    """Her ekran pikseli icin y=0 duzlemindeki dunya noktasi.

    Donus: (X, Z, MESAFE, GECERLI) - hepsi (Y, G) dizisi.
    GECERLI: isin duzlemi kameranin ONUNDE kesiyorsa True.
    """
    py, px = np.mgrid[0:Y, 0:G].astype(np.float64)
    # Kamera uzayinda isin yonu
    dx = (px + 0.5 - kamera.cx) / kamera.F
    dy = -(py + 0.5 - kamera.cy) / kamera.F
    dz = np.ones_like(dx)
    # Dunyaya cevir: taban ortonormal, tersi devrigi.
    T = kamera.taban            # satirlar: sag, yukari, ileri
    wx = dx * T[0, 0] + dy * T[1, 0] + dz * T[2, 0]
    wy = dx * T[0, 1] + dy * T[1, 1] + dz * T[2, 1]
    wz = dx * T[0, 2] + dy * T[1, 2] + dz * T[2, 2]
    ky = float(kamera.konum[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(wy < -1e-9, -ky / wy, -1.0)
    gecerli = t > 0.0
    t = np.where(gecerli, t, 0.0)
    X = kamera.konum[0] + t * wx
    Z = kamera.konum[2] + t * wz
    mesafe = t * np.sqrt(wx * wx + wy * wy + wz * wz)
    return X, Z, mesafe, gecerli


# ---------------------------------------------------------------------------
#  Asfalt / cim / cizgiler
# ---------------------------------------------------------------------------
def boya(im, kamera, asfalt, cim, gok,
         yol=(0.0, 7.0), serit=3.50, kaldirim=None,
         kaldirim_sag=None,
         kesik=(2.40, 6.00), teker_yolu=(1.05, 2.45, 4.55, 5.95),
         sis=(70.0, 260.0), tohum=7):
    """im uzerine zemini boyar. Sadece y=0 duzlemi; 3B cisimler sonra.

    yol: asfaltin x araligi. serit: kesik orta cizginin x'i.
    teker_yolu: asinmis (parlak) seritlerin x merkezleri.
    """
    G, Y = im.size
    X, Z, mes, gec = duzlem_noktalari(kamera, G, Y)
    if not gec.any():
        return im

    # Bir pikselin kapsadigi dunya uzunlugu - mip esleme icin.
    px_dunya = np.where(gec, mes / kamera.F, 1e9)

    def oktav(dalga, genlik, th):
        """Dalga boyu px_dunya'nin altina dusen katman sonumlenir."""
        g = gurultu(X / dalga, Z / dalga, th) - 0.5
        # Nyquist: dalga boyu 2 pikselden kucukse tamamen sonumle
        zayif = 1.0 - _yumusak_esik(dalga * 0.6, dalga * 2.4, px_dunya)
        return g * genlik * zayif

    asf = np.asarray(asfalt, dtype=np.float64)
    cm = np.asarray(cim, dtype=np.float64)

    # --- asfalt --------------------------------------------------------
    # Uc oktav: 4 cm mici, 35 cm leke, 3 m yama.
    d = (oktav(0.045, 0.085, 11) + oktav(0.35, 0.055, 23)
         + oktav(3.20, 0.045, 31))
    # Teker yollari: cilalanmis, biraz daha acik ve duz
    asinma = np.zeros_like(X)
    for tx in teker_yolu:
        asinma += np.exp(-((X - tx) / 0.38) ** 2)
    asinma = np.clip(asinma, 0.0, 1.0)
    d = d * (1.0 - 0.55 * asinma) + 0.030 * asinma
    # Enine derzler: her 4,2 m, ince ve koyu
    derz = np.exp(-((np.abs(((Z + 2.1) % 4.2) - 2.1)) / 0.045) ** 2)
    derz *= 1.0 - _yumusak_esik(0.03, 0.10, px_dunya)   # uzakta kaybolsun
    d -= 0.085 * derz

    carpan = np.clip(1.0 + d, 0.55, 1.45)
    zemin = asf[None, None, :] * carpan[:, :, None]

    # --- cim ------------------------------------------------------------
    cd = oktav(0.12, 0.16, 53) + oktav(1.4, 0.10, 67)
    cim_r = cm[None, None, :] * np.clip(1.0 + cd, 0.55, 1.5)[:, :, None]

    yol_mu = _yumusak_esik(yol[0] - 0.04, yol[0] + 0.04, X) * \
        (1.0 - _yumusak_esik(yol[1] - 0.04, yol[1] + 0.04, X))
    zemin = cim_r * (1.0 - yol_mu[:, :, None]) + zemin * yol_mu[:, :, None]

    # --- kaldirim (yol ile cim arasinda, x<0) ---------------------------
    kald_renk = asf * 1.18
    kald_d = oktav(0.60, 0.05, 97)
    kald = kald_renk[None, None, :] * np.clip(1.0 + kald_d, 0.7, 1.3)[:, :, None]
    # karo deseni: 0,60 x 0,40 m
    kx = np.abs(((X + 0.30) % 0.60) - 0.30)
    kz = np.abs(((Z + 0.20) % 0.40) - 0.20)
    derz2 = np.maximum(np.exp(-(kx / 0.022) ** 2), np.exp(-(kz / 0.022) ** 2))
    derz2 *= 1.0 - _yumusak_esik(0.02, 0.07, px_dunya)
    kald = kald * (1.0 - 0.16 * derz2)[:, :, None]
    # Kaldirim SOLDA ve/veya SAGDA olabilir. Ilk surumde yalniz sol
    # vardi ve yanlisti: otobus SAG bordura yanasir, durak da sagdadir.
    for arali in (None if kaldirim is None else (kaldirim, yol[0]),
                  None if kaldirim_sag is None else (yol[1], kaldirim_sag)):
        if arali is None:
            continue
        a0, a1 = arali
        kald_mu = _yumusak_esik(a0 - 0.03, a0 + 0.03, X) * \
            (1.0 - _yumusak_esik(a1 - 0.03, a1 + 0.03, X))
        zemin = zemin * (1.0 - kald_mu[:, :, None]) + kald * kald_mu[:, :, None]

    # --- cizgiler -------------------------------------------------------
    # Kenar cizgisi (surekli) ve orta kesik cizgi. Kenar yumusatma
    # ANALITIK: piksel genisligine gore, yoksa uzakta titriyor.
    beyaz = np.array([236.0, 236.0, 228.0])

    def serit_maske(xc, kalin, kesikli=None):
        uz = np.abs(X - xc)
        yum = np.maximum(px_dunya * 0.8, 1e-4)
        m = 1.0 - _yumusak_esik(kalin - yum, kalin + yum, uz)
        if kesikli is not None:
            boy, aralik = kesikli
            faz = Z % aralik
            m = m * (1.0 - _yumusak_esik(boy - yum, boy + yum, faz))
        return m

    for xc, kalin, kes in ((yol[0] + 0.18, 0.06, None),
                           (yol[1] - 0.18, 0.06, None),
                           (serit, 0.06, kesik)):
        m = serit_maske(xc, kalin, kes)
        # cizgi de asinmis: gurultu ile biraz yeniyor
        yipranma = np.clip(0.82 + 0.26 * gurultu(X * 1.7, Z * 1.7, 131), 0, 1.1)
        zemin = zemin * (1.0 - m[:, :, None]) + \
            (beyaz * yipranma[:, :, None]) * m[:, :, None]

    # --- sis: uzak zemin gokyuzune karisir ------------------------------
    s0, s1 = sis
    f = np.clip((mes - s0) / max(1e-9, s1 - s0), 0.0, 1.0)[:, :, None]
    zemin = zemin * (1.0 - f) + np.asarray(gok, dtype=np.float64)[None, None, :] * f

    taban = np.asarray(im, dtype=np.float64)
    m3 = gec[:, :, None]
    sonuc = np.where(m3, np.clip(zemin, 0, 255), taban)
    from PIL import Image
    return Image.fromarray(sonuc.astype(np.uint8), "RGB")


def _oz_sinama():
    """Isin/duzlem cozumunun DOGRULUGU: ileri-geri tutarlilik."""
    import sys
    sys.path.insert(0, __file__.rsplit("/", 1)[0])
    from uc_boyut import Kamera
    hata = 0

    def kontrol(ad, kosul, bilgi=""):
        nonlocal hata
        if kosul:
            print("  tamam: %s %s" % (ad, bilgi))
        else:
            print("  DUSTU: %s %s" % (ad, bilgi))
            hata += 1

    G, Y = 270, 480
    kam = Kamera([4.62, 2.30, 32.4], [2.05, 1.10, 10.0], G, Y, fov=48.0)
    X, Z, mes, gec = duzlem_noktalari(kam, G, Y)

    kontrol("ufkun ustu gecersiz", not gec[:Y // 6, :].any())
    kontrol("alt yarisi gecerli", gec[Y // 2:, :].mean() > 0.98,
            "(%.2f)" % gec[Y // 2:, :].mean())

    # ILERI-GERI: duzlem noktasini geri yansitinca ayni piksele dusmeli.
    ys, xs = np.where(gec)
    sec = np.linspace(0, len(ys) - 1, 40).astype(int)
    en_kotu = 0.0
    for k in sec:
        j, i = int(ys[k]), int(xs[k])
        p = np.array([[X[j, i], 0.0, Z[j, i]]])
        e = kam.ekrana(kam.kameraya(p))[0]
        en_kotu = max(en_kotu, math.hypot(e[0] - (i + 0.5), e[1] - (j + 0.5)))
    kontrol("ileri-geri tutarli", en_kotu < 0.01,
            "(en buyuk sapma %.5f px)" % en_kotu)

    # Mesafe monoton: asagi indikce kamera yaklasiyor
    sutun = mes[:, G // 2]
    g = gec[:, G // 2]
    ms = sutun[g]
    kontrol("mesafe asagi dogru azaliyor", bool(np.all(np.diff(ms) <= 1e-6)),
            "(%.1f m -> %.1f m)" % (ms[0], ms[-1]))

    # Gurultu tekrarlanabilir ve 0..1
    a = gurultu(np.array([1.3, 7.9]), np.array([2.2, 0.4]), 5)
    b = gurultu(np.array([1.3, 7.9]), np.array([2.2, 0.4]), 5)
    kontrol("gurultu tekrarlanabilir", bool(np.allclose(a, b)))
    kontrol("gurultu 0..1 araliginda",
            bool(a.min() >= 0.0 and a.max() <= 1.0))

    # MIP, ONCE MEKANIZMA: uzak bir pikselde ince oktav sonumlenmeli.
    ince, kaba = 0.045, 3.20
    for px, beklenen in ((0.004, "acik"), (0.40, "kapali")):
        zayif = 1.0 - _yumusak_esik(ince * 0.6, ince * 2.4,
                                    np.array([px]))
        var = float(zayif[0])
        if beklenen == "acik":
            kontrol("yakin pikselde 4,5 cm oktav acik", var > 0.9,
                    "(%.2f)" % var)
        else:
            kontrol("uzak pikselde 4,5 cm oktav kapali", var < 0.02,
                    "(%.2f)" % var)
    zayif = 1.0 - _yumusak_esik(kaba * 0.6, kaba * 2.4, np.array([0.40]))
    kontrol("uzak pikselde 3,2 m oktav HALA acik", float(zayif[0]) > 0.9,
            "(%.2f)" % float(zayif[0]))

    # MIP, SONRA RESIM: yalniz SAF asfalt (cizgi ve cim disinda).
    # Ilk halinde bant cizgileri ve cim kenarini da oluyordu, yani
    # dokuyu degil YAPIYI olcuyordu ve yanlis alarm verdi.
    from PIL import Image
    im = Image.new("RGB", (G, Y), (120, 150, 190))
    im = boya(im, kam, (96, 98, 102), (92, 124, 72), (170, 196, 224))
    a = np.asarray(im, dtype=float).mean(axis=2)
    saf = gec & (X > 4.05) & (X < 5.35)
    dd = []
    for d0, d1 in ((4.0, 9.0), (26.0, 46.0)):
        m = saf & (mes >= d0) & (mes < d1)
        dd.append(float(a[m].std()) if m.sum() > 400 else float("nan"))
    kontrol("uzak asfalt yakindan daha duz (mip)", dd[1] < dd[0],
            "(uzak %.2f < yakin %.2f)" % (dd[1], dd[0]))
    return hata


if __name__ == "__main__":
    import sys
    print("ZEMIN DOKUSU - OZ SINAMA")
    h = _oz_sinama()
    print("butun kontroller gecti." if not h else "%d kontrol dustu." % h)
    sys.exit(1 if h else 0)
