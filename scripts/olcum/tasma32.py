# -*- coding: utf-8 -*-
"""Ders 32 panel tasma taramasi.

Piksel taramasi panelin kendi kenarini metin saniyor. Dogrusu cizim
cagrisini yakalamak: s2.yazi'yi sarip her yazinin sag kenarini olcmek.
Panel ic sag kenari 990 (px=62, pw=1080-124, ic=px+28, genis=pw-56).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import sahne_uret as s2
import sahne3b as s3

# GUNDUZ ZORUNLU. Modul varsayilani False; gunduzu yalnizca CLI
# (--gunduz true) kuruyor. Bunu yazmayan bir olcum GECE paletinde
# kosuyor - yani yayinlanan videoyu degil, baska bir kareyi olcuyor.
# Palet yalniz rengi degil SISI de degistiriyor (gece 22-95, gunduz
# 120-520), yani uzaktaki nesnelerin tonunu da. tam30.py bunu bastan
# yapiyordu; ders 31'in olcumlerinde dusurmusum, 32'ye de kopyalandi.
s3.GUNDUZ = True

from PIL import Image, ImageDraw

# FAZ CIZELGESI SART: kare_siluet3b faz bilgisini modul durumundan okuyor,
# cagriyla almiyor. Bunu atlayinca 100 ornegin 100'u ayni fazi ciziyordu ve
# tarama "0 bayrak" diyordu - besinin alti hic olculmemis oluyordu.
FAZLAR = "4:goruyor, 12:oran, 20:mesafe, 28:bosluk, 36:buyume, 45:kural"
s3.sil_faz_ayarla(FAZLAR)

SAG = 990
ORN = 100

olcer = ImageDraw.Draw(Image.new('RGB', (1080, 1920)))
KARE = [0]
asil = s2.yazi
kayit = []


def sarmal(d, xy, metin, punto, renk, ortala=False, golge=True):
    # NOT: 'fontu' diye bir fonksiyon yok, dogru ad 'font'. Ilk yazdigimda
    # fontu cagirmistim: her cagri AttributeError veriyordu, except onu
    # yutuyordu ve tarama "0 bayrak" diyordu - hicbir sey olcmeden.
    w = olcer.textbbox((0, 0), str(metin), font=s2.font(punto))[2]
    x0 = xy[0] - w / 2 if ortala else xy[0]
    kutu = olcer.textbbox((0, 0), str(metin), font=s2.font(punto))
    kayit.append((x0, x0 + w, str(metin), punto,
                  xy[1] + kutu[1], xy[1] + kutu[3], KARE[0]))
    return asil(d, xy, metin, punto, renk, ortala, golge)


s2.yazi = sarmal
try:
    for i in range(ORN):
        KARE[0] = i
        s3.kare_siluet3b(1.0 + i * 0.54)
finally:
    s2.yazi = asil

tasan = [k for k in kayit if k[0] >= 62 and k[1] > SAG]
# UST USTE BINME - KUTU KESISIMI, SATIR ESLESTIRMESI DEGIL.
# Tasma taramasi yalnizca sag kenara (990) bakiyordu; ders 32'de "×2,25"
# (76pt) ile "1,8 m / 0,8 m" (36pt) 11 piksel ust uste bindi ve tarama
# "0 bayrak" dedi, cunku ikisi de 990'in solundaydi. Kontak sayfasi
# yakaladi.
#
# IKI KEZ YANLIS YAZDIM, IKISINI DE SINAYARAK BULDUM:
#  1. Yalnizca y'ye gore grupladim: 100 AYRI KAREDEKI yazilar ayni
#     karedeymis gibi kiyaslandi, her metin kendisiyle cakisti (1413
#     yanlis bayrak).
#  2. (kare, y) ile grupladim: bu sefer HICBIR SEY bulmadi, cunku asil
#     cakisma AYNI SATIRDA DEGIL - iki yazi py+78 ve py+102'de, yani
#     farkli y'de; binen sey kutulari. Bilinen hatayi geri koyup
#     sinadim, yakalamadi.
# Dogrusu kutu kesisimi. Asagidaki SINAMA bunu her kosuda kanitliyor.
IC_PAY_X, IC_PAY_Y = 2.0, 6.0      # normal satir araligi 4-12 px bosluk birakir


def binenler(kay):
    gruplar = {}
    for x0, x1, m, p, y0, y1, kare in kay:
        gruplar.setdefault(kare, []).append((x0, x1, y0, y1, m))
    out = []
    for kare, g in gruplar.items():
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                ax0, ax1, ay0, ay1, am = g[i]
                bx0, bx1, by0, by1, bm = g[j]
                ox = min(ax1, bx1) - max(ax0, bx0)
                oy = min(ay1, by1) - max(ay0, by0)
                if ox > IC_PAY_X and oy > IC_PAY_Y:
                    out.append((am, bm, ox, oy))
    return out


binen = binenler(kayit)

print("== PANEL TASMA (%d zaman ornegi, %d yazi cagrisi) ==" % (ORN, len(kayit)))
if not tasan:
    print("  TOPLAM BAYRAK: 0")
else:
    gor = {}
    for x0, x1, m, p in tasan:
        gor.setdefault(m[:52], (x1, p))
    for m, (x1, p) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
        print("  %4d px (tasma %+d) · %2dpt · %s" % (x1, x1 - SAG, p, m))
    print("  TOPLAM BAYRAK:", len(tasan), "·", len(gor), "ayri metin")

print("== UST USTE BINME (kutu kesisimi) ==")
if not binen:
    print("  TOPLAM BAYRAK: 0")
else:
    gor = {}
    for a, b, ox, oy in binen:
        gor[(a[:36], b[:36])] = (ox, oy)
    for (a, b), (ox, oy) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
        print("  %.0fx%.0f px · %r + %r" % (ox, oy, a, b))
    print("  TOPLAM BAYRAK:", len(binen), "·", len(gor), "ayri cift")

# SINAMA: kontrolun gercekten yakaladigini her kosuda kanitla. Bilinen
# bir cakisma uydurup ayni fonksiyondan geciriyoruz. Bu satir olmazsa
# "0 bayrak" hicbir sey ifade etmez.
# (x0, x1, metin, punto, y0, y1, kare) - kayit ile ayni duzen
sahte = [(90.0, 341.0, "SAHTE-BUYUK", 76, 540.0, 627.0, 0),
         (330.0, 586.0, "SAHTE-KUCUK", 36, 564.0, 606.0, 0),
         (90.0, 400.0, "SAHTE-UZAK", 26, 800.0, 830.0, 0)]
if len(binenler(sahte)) == 1:
    print("  sinama: kontrol bilinen cakismayi yakaliyor")
else:
    print("  SINAMA DUSTU: kontrol cakismayi YAKALAMIYOR, sonuc anlamsiz")
