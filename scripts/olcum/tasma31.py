# -*- coding: utf-8 -*-
"""Ders 31 panel tasma taramasi.

Piksel taramasi panelin kendi kenarini metin saniyor. Dogrusu cizim
cagrisini yakalamak: s2.yazi'yi sarip her yazinin sag kenarini olcmek.
Panel ic sag kenari 990 (px=62, pw=1080-124, ic=px+28, genis=pw-56).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import sahne_uret as s2
import sahne3b as s3
from PIL import Image, ImageDraw

# FAZ CIZELGESI SART: kare_ekipman3b faz bilgisini modul durumundan okuyor,
# cagriyla almiyor. Bunu atlayinca 100 ornegin 100'u ayni fazi ciziyordu ve
# tarama "0 bayrak" diyordu - besinin alti hic olculmemis oluyordu.
FAZLAR = "4:an, 12:sure, 20:doksan, 28:oran, 36:bant, 45:kural"
s3.ekp_faz_ayarla(FAZLAR)

SAG = 990
ORN = 100

olcer = ImageDraw.Draw(Image.new('RGB', (1080, 1920)))
asil = s2.yazi
kayit = []


def sarmal(d, xy, metin, punto, renk, ortala=False, golge=True):
    # NOT: 'fontu' diye bir fonksiyon yok, dogru ad 'font'. Ilk yazdigimda
    # fontu cagirmistim: her cagri AttributeError veriyordu, except onu
    # yutuyordu ve tarama "0 bayrak" diyordu - hicbir sey olcmeden.
    w = olcer.textbbox((0, 0), str(metin), font=s2.font(punto))[2]
    x0 = xy[0] - w / 2 if ortala else xy[0]
    kayit.append((x0, x0 + w, str(metin), punto))
    return asil(d, xy, metin, punto, renk, ortala, golge)


s2.yazi = sarmal
try:
    for i in range(ORN):
        s3.kare_ekipman3b(1.0 + i * 0.54)
finally:
    s2.yazi = asil

tasan = [k for k in kayit if k[0] >= 62 and k[1] > SAG]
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
