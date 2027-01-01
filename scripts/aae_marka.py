# -*- coding: utf-8 -*-
"""Motosikletin plakasina ve arka cantasina AAE yazar.

NEDEN AYRI BIR DOSYA: bu is asil olarak adv_motor.py'ye ait gorunuyor,
ama adv_motor.py onayla.py'nin KOD_DOSYALARI listesinde. O dosyanin
TEK BIR BAYTI degisirse kutuphanedeki butun onayli derslerin
kod_sha256'si kayar ve gunluk yayin her ders icin surukleme uyarisi
basar. Model dosyasina hic dokunmuyorum; harfler sahneye SONRADAN,
olculmus koordinatlara ekleniyor.

OLCULEN KOORDINATLAR (adv_motor modelinden, goz karariyla degil):
  plaka : x -0.085..+0.085 (170 mm) · y 0.502..0.619 (117 mm) · z -1.077
  canta : x -0.201..+0.201 (403 mm) · y 1.013..1.327 (311 mm) · z -1.078
Gercek motosiklet plakasi 170x120 mm; model birebir tutuyor.

Motosiklet -z yonune bakan arkasiyla takip kamerasina doner, yani
harfler plakanin BIRAZ DAHA ARKASINDA (daha kucuk z) olmali ki onunde
cizilsinler.

Harfler isiksiz: plakadaki yazinin tonu isiga gore degismemeli,
okunakliligi sabit kalmali.
"""
import numpy as np

# --- olculen yuzeyler -----------------------------------------------------
PLAKA = {"x": (-0.085, 0.085), "y": (0.502, 0.619), "z": -1.077}
CANTA = {"x": (-0.201, 0.201), "y": (1.013, 1.327), "z": -1.078}

PLAKA_ZEMIN = (237, 237, 234)
PLAKA_YAZI = (24, 24, 28)
CANTA_ZEMIN = (38, 38, 40)
CANTA_YAZI = (228, 228, 224)

# Harfler yuzeyin ONUNDE duruyor, ama DUZ bir levha olarak degil: ortadan
# kenara dogru hafifce bombeleniyor (gercek bir rozet gibi).
#
# NEDEN BOMBE: bu cizicide z-tamponu YOK, yuzeyler poligonun ORTALAMA
# derinligine gore siralaniyor. Kamera motorun yaninda durdugunda kutunun
# uzak kenarindaki harfin ortalama derinligi, kutu yuzeyinin ortalama
# derinliginden BUYUK cikiyor ve kutu harfin ustune basiyor. Olculdu:
# kamera 0,55 m yanda, 5,5 m geride iken ilk 'A' kayboluyordu, duz
# kaciklik 0,006 m'de fark +0,0059 m.
#
# Duz kacikligi buyutmek cozum degil: her acida yetecek kadar buyutunce
# (4 cm) harfler yandan bakildiginda havada duruyor. Bombe, kacikligi
# yalniz ihtiyac olan yerde - kenarlarda - buyutuyor.
ONDE = 0.010          # ortadaki harfin yuzeyden kacikligi (m)
EGIM = 0.10           # merkezden uzaklastikca metre basina ek kaciklik


def _harf(ch, t):
    """Birim kutuda (0..1, 0..1) harfin dortgenleri. t = cizgi kalinligi.

    Yalniz A ve E var - marka 'AAE'. Bilinmeyen harf SESSIZCE BOS
    gecmez, hata verir: plakada eksik harf, hic yazi olmamasindan
    daha kotudur.
    """
    if ch == "E":
        return [
            [(0.0, 0.0), (t, 0.0), (t, 1.0), (0.0, 1.0)],            # dikey
            [(0.0, 0.0), (1.0, 0.0), (1.0, t), (0.0, t)],            # alt
            [(0.0, 0.5 - t / 2), (0.82, 0.5 - t / 2),
             (0.82, 0.5 + t / 2), (0.0, 0.5 + t / 2)],               # orta
            [(0.0, 1.0 - t), (1.0, 1.0 - t), (1.0, 1.0), (0.0, 1.0)],  # ust
        ]
    if ch == "A":
        h = 0.32
        k = h * (0.5 - t / 2)
        return [
            [(0.0, 0.0), (t, 0.0), (0.5 + t / 2, 1.0), (0.5 - t / 2, 1.0)],
            [(1.0, 0.0), (1.0 - t, 0.0), (0.5 - t / 2, 1.0), (0.5 + t / 2, 1.0)],
            [(k, h), (1.0 - k, h), (1.0 - k, h + t), (k, h + t)],
        ]
    raise ValueError("aae_marka: '%s' harfi tanimli degil (A ve E var)" % ch)


def yazi(s, metin, kutu, renk, doluluk=0.62, kalinlik=0.22, bosluk=0.26):
    """metni kutunun ortasina, yuzeyin onune yazar.

    kutu: PLAKA / CANTA sozlugu. doluluk: yazinin kutu yuksekliginin
    kacta kacini kapladigi. Donus: eklenen yuzey sayisi.
    """
    x0, x1 = kutu["x"]
    y0, y1 = kutu["y"]
    z = kutu["z"] - ONDE

    n = len(metin)
    if n == 0:
        return 0
    yuk = (y1 - y0) * doluluk
    # Harf genisligini kutuya sigdir: n harf + (n-1) bosluk
    en_kutu = (x1 - x0) * 0.86
    en = en_kutu / (n + (n - 1) * bosluk)
    toplam = n * en + (n - 1) * en * bosluk
    bas = (x0 + x1) / 2.0 - toplam / 2.0
    alt = (y0 + y1) / 2.0 - yuk / 2.0

    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    sayi = 0
    for i, ch in enumerate(metin):
        hx = bas + i * en * (1.0 + bosluk)
        for dortgen in _harf(ch, kalinlik):
            p = []
            for u, v in dortgen:
                wx = hx + u * en
                wy = alt + v * yuk
                p.append([wx, wy,
                          z - EGIM * abs(wx - cx) - EGIM_Y * abs(wy - cy)])
            s.yuzey(p, renk, isiksiz=True)
            sayi += 1
    return sayi


def isaretle(s, metin="AAE"):
    """Motosiklet sahnesine plaka ve canta yazisini ekler.

    s: adv_motor.motosiklet()'in dondurdugu sahne. Harfler model
    koordinatlarinda eklendigi icin sahne sonradan tasinip
    dondurulse de yaziyla birlikte gider.
    """
    a = yazi(s, metin, PLAKA, PLAKA_YAZI)
    b = yazi(s, metin, CANTA, CANTA_YAZI)
    return a + b


# --- oz sinama ------------------------------------------------------------
def _oz_sinama():
    import sys
    sys.path.insert(0, __file__.rsplit("/", 1)[0])
    from uc_boyut import Sahne

    from uc_boyut import Sahne
    dusen = 0

    # 1) Harfler plakanin SINIRLARI icinde mi
    s = Sahne()
    yazi(s, "AAE", PLAKA, PLAKA_YAZI)
    p = np.vstack([np.asarray(q, float) for q, _r, _i, _k in s.yuzeyler])
    if p[:, 0].min() < PLAKA["x"][0] or p[:, 0].max() > PLAKA["x"][1]:
        print("  SINAMA DUSTU: plaka yazisi x tasiyor %.4f..%.4f, sinir %.3f..%.3f"
              % (p[:, 0].min(), p[:, 0].max(), PLAKA["x"][0], PLAKA["x"][1]))
        dusen += 1
    if p[:, 1].min() < PLAKA["y"][0] or p[:, 1].max() > PLAKA["y"][1]:
        print("  SINAMA DUSTU: plaka yazisi y tasiyor %.4f..%.4f, sinir %.3f..%.3f"
              % (p[:, 1].min(), p[:, 1].max(), PLAKA["y"][0], PLAKA["y"][1]))
        dusen += 1

    # 2) Harfler plakanin ONUNDE mi (daha kucuk z = kameraya yakin)
    if p[:, 2].max() >= PLAKA["z"]:
        print("  SINAMA DUSTU: yazi plakanin arkasinda kaliyor, z=%.4f >= %.4f"
              % (p[:, 2].max(), PLAKA["z"]))
        dusen += 1

    # 3) Canta yazisi da kendi sinirinda mi
    s2 = Sahne()
    yazi(s2, "AAE", CANTA, CANTA_YAZI)
    q = np.vstack([np.asarray(r, float) for r, _a, _b, _c in s2.yuzeyler])
    if q[:, 0].min() < CANTA["x"][0] or q[:, 0].max() > CANTA["x"][1] \
            or q[:, 1].min() < CANTA["y"][0] or q[:, 1].max() > CANTA["y"][1]:
        print("  SINAMA DUSTU: canta yazisi kutu disina tasiyor")
        dusen += 1

    # 4) Bilinmeyen harf SESSIZCE gecmemeli
    try:
        _harf("Z", 0.22)
        print("  SINAMA DUSTU: bilinmeyen harf hata vermedi")
        dusen += 1
    except ValueError:
        pass

    # 5) Harf sayisi: A=3, A=3, E=4 -> 10 dortgen
    if len(s.yuzeyler) != 10:
        print("  SINAMA DUSTU: 'AAE' %d dortgen uretti, 10 olmaliydi"
              % len(s.yuzeyler))
        dusen += 1

    # 6) DERINLIK SIRALAMASI: harfler kutu yuzeyini gercekten yeniyor mu?
    #    Bu, 4-5 numarali geometri kontrollerinin yakalayamadigi hata:
    #    harf dogru yerde olabilir ama cizim sirasinda kutunun altinda
    #    kalabilir. Olculen sinir: kamera motorun 0,90 m yanina kadar
    #    kayabilir; daha asiri bir yan aci icin EGIM buyutulmeli.
    from uc_boyut import Kamera
    SRT = 2.0
    for yan, geri, yuk in ((0.0, 5.5, 2.3), (0.55, 5.5, 2.3),
                           (0.55, 13.5, 4.6), (0.90, 5.5, 2.3)):
        h = Sahne()
        yazi(h, "AAE", CANTA, CANTA_YAZI)
        k = Kamera(np.array([SRT + yan, yuk, -geri], float),
                   np.array([SRT - yan * 0.7, 0.75, geri * 1.1], float),
                   1080, 1920, fov=48)
        yuzey = np.array([[SRT - 0.201, 1.013, CANTA["z"]],
                          [SRT + 0.201, 1.013, CANTA["z"]],
                          [SRT + 0.201, 1.327, CANTA["z"]],
                          [SRT - 0.201, 1.327, CANTA["z"]]])
        dk = k.kameraya(yuzey)[:, 2].mean()
        en_kotu = max(k.kameraya(np.asarray(q, float) + np.array([SRT, 0, 0]))[:, 2].mean() - dk
                      for q, _a, _b, _c in h.yuzeyler)
        if en_kotu > 0:
            print("  SINAMA DUSTU: kamera %.2f m yanda / %.1f m geride iken "
                  "kutu harfi eziyor (fark %+.4f)" % (yan, geri, en_kotu))
            dusen += 1

    print("  oz sinama: plaka %d + canta %d dortgen · %d dusen"
          % (len(s.yuzeyler), len(s2.yuzeyler), dusen))
    return 1 if dusen else 0




# ---------------------------------------------------------------------------
# PERSPEKTIF KAMERA SINAMASI
# ---------------------------------------------------------------------------
# 1 Ocak'ta AAE "3B gercek gibi olsun" deyince sahneye perspektif bir
# kamera kondu ve plaka "AE" cikti - ilk A yine kayipti. Eski sinama
# bunu yakalamamisti cunku yalniz YANAL kaymayi deniyordu; perspektif
# kamera ayrica YUKARIDAN bakiyor.
#
# SEBEP (olculdu, tahmin degil): cizicide z-tamponu yok, yuzeyler
# ORTALAMA derinlige gore siralaniyor. Kutunun arka yuzu tek buyuk
# dortgen; kamera egik bakinca o yuzun ORTASI, kenardaki bir harften
# daha yakin cikiyor ve kutu harfin ustune basiyor. Yatay bombe
# (EGIM) bunu yanal kayma icin cozuyordu, dikey bilesen yoktu.
# OLCULEREK SECILDI: 0,10'da sert omuz acisinda canta yazisi hala
# eziliyordu (-0,0046 m). 0,20 uc zor kamerayi da geciyor ve harfin
# yuzeyden en uc cikintisi 46,8 mm oluyor - merkezdeki harf 10 mm'de,
# yani duz bir kaciklik degil KUBBE; gercek top-case rozetleri de
# boyle. Duz 40 mm kaciklik yandan bakinca havada duruyordu.
EGIM_Y = 0.20         # dikey merkezden uzaklastikca metre basina kaciklik


def _yuzey_derinligi(kamera, noktalar, R=None, t=None):
    """Bir yuzeyin kamera uzayindaki ORTALAMA derinligi."""
    p = np.asarray(noktalar, dtype=float)
    if R is not None:
        p = p @ np.asarray(R, dtype=float).T
    if t is not None:
        p = p + np.asarray(t, dtype=float)
    return float(kamera.kameraya(p)[:, 2].mean())


def derinlik_sinamasi(kameralar, R=None, t=None):
    """Her harf, arkasindaki kutu yuzunden ONDE mi?

    kameralar: [(ad, Kamera)]. Donus: dusen kontrol sayisi.
    """
    from uc_boyut import Sahne
    dusen = 0
    for ad, kam in kameralar:
        for kad, kutu in (("plaka", PLAKA), ("canta", CANTA)):
            x0, x1 = kutu["x"]
            y0, y1 = kutu["y"]
            arka = [[x0, y0, kutu["z"]], [x1, y0, kutu["z"]],
                    [x1, y1, kutu["z"]], [x0, y1, kutu["z"]]]
            d_arka = _yuzey_derinligi(kam, arka, R, t)
            # OKUNABILIRLIK ESIGI: goremedigin harf yanlis olamaz.
            # Tepeden bakista plaka 0,1 x 6,8 piksel cikiyor - dikey
            # bir yuzeye tam tepeden bakildigi icin. Orada derinlik
            # karsilastirmasi da dejenere oluyor. Ekranda 14 pikselden
            # kucuk bir plaka atlaniyor (26 px: harf kutunun
            # %62si, yani ~16 px - okuma tabani); harf cizilse de
            # okunmuyor.
            pa = np.asarray(arka, dtype=float)
            if R is not None:
                pa = pa @ np.asarray(R, dtype=float).T
            if t is not None:
                pa = pa + np.asarray(t, dtype=float)
            ek = kam.ekrana(kam.kameraya(pa))
            en_px = max(float(ek[:, 0].max() - ek[:, 0].min()),
                        float(ek[:, 1].max() - ek[:, 1].min()))
            if en_px < 26.0:
                print("  atlandi: %-34s %s ekranda %.1f px (okunmuyor)"
                      % (ad, kad, en_px))
                continue
            gecici = Sahne()
            yazi(gecici, "AAE", kutu, (0, 0, 0))
            en_kotu, kotu_i = None, -1
            for i, (nok, _r, _i, _k) in enumerate(gecici.yuzeyler):
                dh = _yuzey_derinligi(kam, nok, R, t)
                if en_kotu is None or dh > en_kotu:
                    en_kotu, kotu_i = dh, i
            pay = d_arka - en_kotu
            if pay <= 0:
                print("  DUSTU: %s · %s — kutu harfi eziyor (%+.4f m)"
                      % (ad, kad, pay))
                dusen += 1
            else:
                print("  tamam: %-34s %s pay %+.4f m" % (ad, kad, pay))
    return dusen


def _perspektif_sinamasi():
    """Perspektif kameralarda harfler kutunun onunde mi?

    1 Ocak'ta AAE "3B gercek gibi olsun" deyince perspektif kamera
    kondu ve plaka "AE" cikti. Kok sebep aslinda BASKAYDI (sahnede
    donus() fonksiyonuna derece verilmisti, radyan bekliyor), ama
    arastirirken bu sinirin hic sinanmadigi goruldu: eski sinama
    yalniz yanal kaymayi deniyordu, yukseklik acisini degil.
    """
    import math
    from uc_boyut import Kamera, donus
    R = donus([0, 1, 0], math.pi)
    t = [4.30, 0.02, 27.5]
    kams = [
        ("perspektif 5 m arkada", Kamera([4.62, 2.30, 32.4],
                                         [2.05, 1.10, 10.0], 1080, 1920, fov=48.0)),
        ("omuz ustu sag", Kamera([6.10, 2.00, 31.0],
                                 [3.20, 1.00, 14.0], 1080, 1920, fov=48.0)),
        ("omuz sert aci", Kamera([6.80, 2.60, 30.0],
                                 [2.80, 0.90, 12.0], 1080, 1920, fov=48.0)),
        ("cok yuksek", Kamera([4.60, 4.20, 31.0],
                              [3.00, 0.80, 14.0], 1080, 1920, fov=48.0)),
        ("sol omuz", Kamera([1.90, 2.30, 31.5],
                            [4.20, 1.00, 13.0], 1080, 1920, fov=48.0)),
        ("tepeden", Kamera([0.53, 60.0, 27.5], [0.53, 0.0, 27.5], 1080, 1920,
                           fov=2 * math.degrees(math.atan(960.0 / (38.0 * 60.0))),
                           yukari=(1, 0, 0))),
    ]
    return derinlik_sinamasi(kams, R=R, t=t)


if __name__ == "__main__":
    import sys
    h = _oz_sinama()
    print()
    print("PERSPEKTIF KAMERA SINAMASI")
    h += _perspektif_sinamasi()
    sys.exit(1 if h else 0)
