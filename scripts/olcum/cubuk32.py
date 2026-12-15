# -*- coding: utf-8 -*-
"""Ders 32 - yoldaki iki genislik cubugunun EKRAN oranini olcer.

Dersin gorsel iddiasi: AYNI MESAFEDEKI iki genislik perspektifte
durusttur; ekran oranlari tam 1,8/0,8 = 2,25 cikar ve bu KAMERADAN
BAGIMSIZDIR. Burada o iddia renderin kendisinden, piksel sayarak
olculuyor - modeli yeniden hesaplayarak degil.

RENK ARAMIYORUZ, FARK OLCUYORUZ. Ilk surum cubuklari kaynak RGB'siyle
ariyordu ve hic bulamiyordu: 'isiksiz=True' olmasina ragmen render
mesafeye gore soluklastiriyor (236,198,70 -> 223,187,67). Ayrica
xs.max()-xs.min() kullandigi icin cubuksuz fazlarda panelin gri
tonlarini 486 px'lik "cubuk" sanmisti. Iki hata da olcum aracinindi.
Simdi cubuklu kare ile cubuksuz kare farki alaniyor: renk varsayimi yok.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
import sahne3b as s3

# GUNDUZ ZORUNLU. Modul varsayilani False; gunduzu yalnizca CLI
# (--gunduz true) kuruyor. Bunu yazmayan bir olcum GECE paletinde
# kosuyor - yani yayinlanan videoyu degil, baska bir kareyi olcuyor.
# Palet yalniz rengi degil SISI de degistiriyor (gece 22-95, gunduz
# 120-520), yani uzaktaki nesnelerin tonunu da. tam30.py bunu bastan
# yapiyordu; ders 31'in olcumlerinde dusurmusum, 32'ye de kopyalandi.
s3.GUNDUZ = True


s3.sil_faz_ayarla("4:goruyor, 12:oran, 20:mesafe, 28:bosluk, 36:buyume, 45:kural")
MODEL = s3.SIL_W_ARABA / s3.SIL_W_MOTO
BANT = (848, 896)          # panel alti 846 · motosiklet ustu 900
# Seritler z 3,0-8,8 boyunca uzaniyor; asagi ucunu motosiklet kismen
# kapatiyor. Oran bu TEMIZ bantta olculuyor: panelin altiyla
# motosikletin ustu arasi, tek kapatan yok.


def kosular(t):
    """Cubuklarin ekranda birakti�i kesintisiz yatay kosular."""
    asil = s3._sil_cubuk
    tam = np.asarray(s3.kare_siluet3b(t), dtype=np.int16)
    s3._sil_cubuk = lambda *a, **k: None
    try:
        bos = np.asarray(s3.kare_siluet3b(t), dtype=np.int16)
    finally:
        s3._sil_cubuk = asil
    m = (np.abs(tam - bos).sum(axis=2) > 24)[BANT[0]:BANT[1]]
    sat = m.sum(axis=1)
    if not sat.any():
        return []
    i = int(sat.argmax())                     # en dolu satir
    xs = np.where(m[i])[0]
    out, bas = [], 0
    for son in list(np.where(np.diff(xs) > 1)[0]) + [xs.size - 1]:
        out.append((int(xs[bas]), int(xs[son])))
        bas = son + 1
    return [(a, b) for a, b in out if b - a >= 8]


print("== YOLDAKI GENISLIK CUBUKLARI (render farkindan piksel olcumu) ==")
print("   model: %.1f / %.1f = %.4f" % (s3.SIL_W_ARABA, s3.SIL_W_MOTO, MODEL))
tamam = 0
for t, faz in ((14.0, "oran"), (22.0, "mesafe")):
    k = kosular(t)
    if len(k) != 2:
        print("   t=%-5.1f %-8s BEKLENEN 2 CUBUK, BULUNAN %d: %s"
              % (t, faz, len(k), k))
        continue
    (a0, a1), (m0, m1) = k            # soldaki araba, sagdaki moto
    wa, wm = a1 - a0 + 1, m1 - m0 + 1
    oran = wa / wm
    sapma = abs(oran - MODEL) / MODEL * 100
    iyi = sapma < 1.0
    tamam += iyi
    print("   t=%-5.1f %-8s araba %3d px (x %d-%d) · moto %3d px (x %d-%d) · "
          "oran %.4f · sapma %%%.2f %s"
          % (t, faz, wa, a0, a1, wm, m0, m1, oran, sapma,
             "GECTI" if iyi else "<<< SAPMA"))

for t, faz in ((6.0, "goruyor"), (30.0, "bosluk"), (40.0, "buyume"),
               (50.0, "kural")):
    k = kosular(t)
    print("   t=%-5.1f %-8s cubuk yok mu: %s" % (t, faz,
          "evet" if not k else "HAYIR %s" % (k,)))
print("   oran dogrulanan faz: %d / 2" % tamam)
