# -*- coding: utf-8 -*-
"""Ders 33 panel tasma + ust uste binme taramasi.

Ders 32'nin tasma32.py'si yalnizca YAZI-YAZI bakiyordu. Ders 33'un paneli
CUBUK da ciziyor ve ilk surumde merdiven etiketleri (24pt'de 330 px)
cubuk baslangicinin (ic+300) altinda kaliyordu. Yazi-yazi taramasi bunu
goremez: cubuk yazi degil. O yuzden burada UC kontrol var:
  1. yazi panelin sag ic kenarini (990) asiyor mu
  2. yazi yaziya biniyor mu (kutu kesisimi)
  3. yazi CUBUGA biniyor mu (kutu kesisimi)
Ucunun de bilinen bir hatayi yakaladigi her kosuda SINANIYOR.

python3 scripts/olcum/tasma33.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sahne_uret as s2
import sahne3b as s3
from PIL import Image, ImageDraw

# GUNDUZ ZORUNLU: modul varsayilani False, gunduzu yalniz CLI kuruyor.
# Bunu yazmayan olcum GECE paletinde kosar, yani yayinlanan kareyi degil
# baskasini olcer. (Ders 31'de dusurulmustu, 32'de yakalandi.)
s3.GUNDUZ = True

# FAZ CIZELGESI SART: kare_beceri3b fazi modul durumundan okuyor. Bunu
# atlayinca butun ornekler ayni fazi cizer ve tarama "0 bayrak" der -
# altinin besi hic olculmemis olur.
FAZLAR = "4:varsayim, 12:hazir, 20:hazirliksiz, 28:mesafe, 36:carpma, 45:kural"
s3.bec_faz_ayarla(FAZLAR)

SAG = 990           # panel ic sag kenari: px=62, pw=956, ic=90, genis=900
ORN = 100
IC_PAY_X, IC_PAY_Y = 2.0, 6.0

olcer = ImageDraw.Draw(Image.new("RGB", (1080, 1920)))
KARE = [0]
yazilar, cubuklar = [], []
asil_yazi, asil_cubuk = s2.yazi, s3._bec_cubuk


def yazi_sarmal(d, xy, metin, punto, renk, ortala=False, golge=True):
    # 's2.fontu' diye bir fonksiyon YOK, dogru ad 's2.font'. Ders 31'de
    # fontu yazmistim: her cagri AttributeError veriyor, except yutuyor,
    # tarama hicbir sey olcmeden "0 bayrak" diyordu.
    fo = s2.font(punto)
    w = olcer.textbbox((0, 0), str(metin), font=fo)[2]
    kutu = olcer.textbbox((0, 0), str(metin), font=fo)
    x0 = xy[0] - w / 2 if ortala else xy[0]
    yazilar.append((x0, x0 + w, xy[1] + kutu[1], xy[1] + kutu[3],
                    str(metin), punto, KARE[0]))
    return asil_yazi(d, xy, metin, punto, renk, ortala, golge)


def cubuk_sarmal(d, x0, y0, x1, y1, renk):
    cubuklar.append((x0, x1, y0, y1, KARE[0]))
    return asil_cubuk(d, x0, y0, x1, y1, renk)


s2.yazi = yazi_sarmal
s3._bec_cubuk = cubuk_sarmal
try:
    for i in range(ORN):
        KARE[0] = i
        s3.kare_beceri3b(1.0 + i * 0.54)
finally:
    s2.yazi = asil_yazi
    s3._bec_cubuk = asil_cubuk


def binen_yazilar(kay):
    g = {}
    for x0, x1, y0, y1, m, p, kare in kay:
        g.setdefault(kare, []).append((x0, x1, y0, y1, m))
    out = []
    for _kare, liste in g.items():
        for i in range(len(liste)):
            for j in range(i + 1, len(liste)):
                ax0, ax1, ay0, ay1, am = liste[i]
                bx0, bx1, by0, by1, bm = liste[j]
                ox = min(ax1, bx1) - max(ax0, bx0)
                oy = min(ay1, by1) - max(ay0, by0)
                if ox > IC_PAY_X and oy > IC_PAY_Y:
                    out.append((am, bm, ox, oy))
    return out


def yazi_cubuk(kay_y, kay_c):
    gc = {}
    for x0, x1, y0, y1, kare in kay_c:
        gc.setdefault(kare, []).append((x0, x1, y0, y1))
    out = []
    for x0, x1, y0, y1, m, p, kare in kay_y:
        for cx0, cx1, cy0, cy1 in gc.get(kare, ()):
            ox = min(x1, cx1) - max(x0, cx0)
            oy = min(y1, cy1) - max(y0, cy0)
            # Cubugun ICINDEKI yazi kasitli (deger cubugun uzerinde yaziyor);
            # o yuzden yalniz yazinin SOLU cubugun soluna tasiyorsa bayrak.
            if ox > IC_PAY_X and oy > IC_PAY_Y and x0 < cx0 - IC_PAY_X:
                out.append((m, ox, oy, x0, cx0))
    return out


tasan = [k for k in yazilar if k[0] >= 62 and k[1] > SAG]
binen = binen_yazilar(yazilar)
altta = yazi_cubuk(yazilar, cubuklar)

print("== PANEL TASMA (%d zaman ornegi, %d yazi, %d cubuk) =="
      % (ORN, len(yazilar), len(cubuklar)))
if not tasan:
    print("  TOPLAM BAYRAK: 0")
else:
    gor = {}
    for x0, x1, y0, y1, m, p, kare in tasan:
        gor.setdefault(m[:52], (x1, p))
    for m, (x1, p) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
        print("  %4d px (tasma %+d) · %2dpt · %s" % (x1, x1 - SAG, p, m))
    print("  TOPLAM BAYRAK:", len(tasan), "·", len(gor), "ayri metin")

# PANEL ALT KENARI. Tasma kontrolu yalniz SAG kenara (990) bakiyordu;
# panelin ALT kenarini (462+384 = 846) hic olcmuyordu. Ders 33'un varsayim
# fazinda alti satir var ve sonuncusu tam sinirda duruyordu.
PANEL_ALT = 462 + 384
alt_tasan = [k for k in yazilar
             if 470 < k[3] <= 1000 and k[3] > PANEL_ALT and k[0] >= 62]
print("== PANEL ALT KENARI (%d) ==" % PANEL_ALT)
if not alt_tasan:
    print("  TOPLAM BAYRAK: 0")
else:
    gor = {}
    for x0, x1, y0, y1, m, p, kare in alt_tasan:
        gor.setdefault(m[:50], (y1, p))
    for m, (y1, p) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
        print("  %4.0f px (tasma %+.0f) · %2dpt · %s" % (y1, y1 - PANEL_ALT, p, m))
    print("  TOPLAM BAYRAK:", len(alt_tasan), "·", len(gor), "ayri metin")

print("== YAZI USTUNE YAZI (kutu kesisimi) ==")
if not binen:
    print("  TOPLAM BAYRAK: 0")
else:
    gor = {}
    for a, b, ox, oy in binen:
        gor[(a[:34], b[:34])] = (ox, oy)
    for (a, b), (ox, oy) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
        print("  %.0fx%.0f px · %r + %r" % (ox, oy, a, b))
    print("  TOPLAM BAYRAK:", len(binen), "·", len(gor), "ayri cift")

print("== YAZI CUBUGUN ALTINDA (kutu kesisimi) ==")
if not altta:
    print("  TOPLAM BAYRAK: 0")
else:
    gor = {}
    for m, ox, oy, x0, cx0 in altta:
        gor[m[:46]] = (ox, x0, cx0)
    for m, (ox, x0, cx0) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
        print("  %.0f px · yazi x0=%.0f, cubuk x0=%.0f · %s" % (ox, x0, cx0, m))
    print("  TOPLAM BAYRAK:", len(altta), "·", len(gor), "ayri metin")

# --- SINAMA: uc kontrolun de yakaladigini kanitla -------------------------
# "0 bayrak" ancak kontrol gercekten olcuyorsa bir sey ifade eder.
# Ders 31 ve 32'de iki kez, bugun kuyruk saymada bir kez daha, sifir
# sonuc sifir sorun degil SIFIR OLCUM demekti.
print("== SINAMA ==")
s_yazi = [(90.0, 341.0, 540.0, 627.0, "SAHTE-BUYUK", 76, 0),
          (330.0, 586.0, 564.0, 606.0, "SAHTE-KUCUK", 36, 0),
          (90.0, 400.0, 800.0, 830.0, "SAHTE-UZAK", 26, 0),
          (900.0, 1040.0, 900.0, 930.0, "SAHTE-TASAN", 26, 0)]
s_cubuk = [(380.0, 700.0, 795.0, 827.0, 0)]
k1 = len([k for k in s_yazi if k[0] >= 62 and k[1] > SAG])
k2 = len(binen_yazilar(s_yazi))
k3 = len(yazi_cubuk(s_yazi, s_cubuk))
k4 = len([k for k in [(90.0, 400.0, 830.0, 860.0, "SAHTE-ALT", 24, 0)]
          if 470 < k[3] <= 1000 and k[3] > PANEL_ALT and k[0] >= 62])
print("  tasma kontrolu       :", "yakaliyor" if k1 == 1 else "DUSTU (%d)" % k1)
print("  yazi-yazi kontrolu   :", "yakaliyor" if k2 == 1 else "DUSTU (%d)" % k2)
print("  yazi-cubuk kontrolu  :", "yakaliyor" if k3 == 1 else "DUSTU (%d)" % k3)
print("  alt kenar kontrolu   :", "yakaliyor" if k4 == 1 else "DUSTU (%d)" % k4)
