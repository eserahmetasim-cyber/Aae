"""Ders 32 kadraj denetimi: donuk kare, faz farki, yerlesim bandi.

python3 scripts/olcum/tam32.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",))
import numpy as np
import sahne3b as s3

# GUNDUZ ZORUNLU. Modul varsayilani False; gunduzu yalnizca CLI
# (--gunduz true) kuruyor. Bunu yazmayan bir olcum GECE paletinde
# kosuyor - yani yayinlanan videoyu degil, baska bir kareyi olcuyor.
# Palet yalniz rengi degil SISI de degistiriyor (gece 22-95, gunduz
# 120-520), yani uzaktaki nesnelerin tonunu da. tam30.py bunu bastan
# yapiyordu; ders 31'in olcumlerinde dusurmusum, 32'ye de kopyalandi.
s3.GUNDUZ = True


FAZLAR = "4:goruyor, 12:oran, 20:mesafe, 28:bosluk, 36:buyume, 45:kural"
s3.sil_faz_ayarla(FAZLAR)
BANT = (850, 1290)          # 3B'nin okunur bandi


def kare(t):
    return np.asarray(s3.kare_siluet3b(t), dtype=np.int16)


def fark(a, b, y0=0, y1=s3.Y):
    return int((np.abs(a[y0:y1] - b[y0:y1]).sum(axis=2) > 24).sum())


# ADIM 0,29 sn - KEYFI DEGIL. 0,5 sn ile tararken en dusuk fark 929 px
# cikiyordu (ders 31'de 3171'di) ve sebebi sahne degil TARAMAYDI: yol
# 60 km/h akiyor, 0,5 saniyede 8,33 metre gidiyor, kesik cizgi periyodu
# ise 8,0 metre. Iki ornek arasinda desen neredeyse tekrar ediyordu, yani
# tarama hareketi olcemiyordu. 0,29 sn'de ayni tarama 10067 px buluyor.
# Ders 31'in dersi: "gecti" diyen bir kontrolun bir sey olctugunu da
# olcmek gerekiyor.
ADIM = 0.29
print("== DONUK KARE TARAMASI (%.2f sn adim, 3B bandi) ==" % ADIM)
onceki, en_dusuk, en_dusuk_t = None, None, None
t = 4.0
while t <= 54.0:
    k = kare(t)
    if onceki is not None:
        f = fark(onceki, k, *BANT)
        if en_dusuk is None or f < en_dusuk:
            en_dusuk, en_dusuk_t = f, t
    onceki = k
    t += ADIM
print(f"  en dusuk ardisik fark: {en_dusuk} piksel (t={en_dusuk_t})")
print("  DONUK KARE" if en_dusuk < 400 else "  donuk kare yok")

print("\n== FAZ FARKI (tum kare) ==")
ornek = {ad: kare(z + 3.0) for z, ad in s3.SIL_FAZ}
adlar = list(ornek)
toplam = s3.G * s3.Y
en_az = None
for i in range(len(adlar)):
    for j in range(i + 1, len(adlar)):
        f = fark(ornek[adlar[i]], ornek[adlar[j]])
        if en_az is None or f < en_az[0]:
            en_az = (f, adlar[i], adlar[j])
print(f"  en dusuk faz farki: {en_az[0]} piksel (%{100*en_az[0]/toplam:.1f}) "
      f"— {en_az[1]} / {en_az[2]}")
print("  FAZLAR AYRISMIYOR" if 100 * en_az[0] / toplam < 3.0 else "  fazlar ayrisiyor")

print("\n== YERLESIM BANDI (icerik y 300-1300) ==")
# Ilk surum "satir 300 ile ayni mi" diye bakiyordu ve yolun kendisini de
# sayiyordu: her t icin dizinin son satirini basiyor, yani hicbir sey
# olcmuyordu. Dogrusu motosikleti ve golgeyi KALDIRIP farki almak.
ekle_orj, golge_orj = s3.Sahne.ekle, s3.golge
for t in (6.0, 14.0, 22.0, 30.0, 38.0, 48.0):
    tam = kare(t)
    s3.Sahne.ekle = lambda self, *a, **k: None
    s3.golge = lambda *a, **k: None
    bos = kare(t)
    s3.Sahne.ekle, s3.golge = ekle_orj, golge_orj
    f = np.abs(tam - bos).sum(axis=2) > 24
    if not f.any():
        print(f"  t={t:4.1f}  motosiklet CIZILMEMIS")
        continue
    sat = np.nonzero(f.any(axis=1))[0]
    sut = np.nonzero(f.any(axis=0))[0]
    pay = 1302 - int(sat.max())
    print(f"  t={t:4.1f}  motosiklet+golge y {sat.min()}-{sat.max()} "
          f"x {sut.min()}-{sut.max()} · adim yazisina pay {pay} px"
          + ("" if pay > 0 else "  <- CAKISIYOR"))
