"""Ders 31 kadraj denetimi: donuk kare, faz farki, yerlesim bandi.

python3 scripts/olcum/tam31.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",))
import numpy as np
import sahne3b as s3

FAZLAR = "4:an, 12:sure, 20:doksan, 28:oran, 36:bant, 45:kural"
s3.ekp_faz_ayarla(FAZLAR)
BANT = (850, 1290)          # 3B'nin okunur bandi


def kare(t):
    return np.asarray(s3.kare_ekipman3b(t), dtype=np.int16)


def fark(a, b, y0=0, y1=s3.Y):
    return int((np.abs(a[y0:y1] - b[y0:y1]).sum(axis=2) > 24).sum())


print("== DONUK KARE TARAMASI (0,5 sn adim, 3B bandi) ==")
onceki, en_dusuk, en_dusuk_t = None, None, None
t = 4.0
while t <= 54.0:
    k = kare(t)
    if onceki is not None:
        f = fark(onceki, k, *BANT)
        if en_dusuk is None or f < en_dusuk:
            en_dusuk, en_dusuk_t = f, t
    onceki = k
    t += 0.5
print(f"  en dusuk ardisik fark: {en_dusuk} piksel (t={en_dusuk_t})")
print("  DONUK KARE" if en_dusuk < 400 else "  donuk kare yok")

print("\n== FAZ FARKI (tum kare) ==")
ornek = {ad: kare(z + 3.0) for z, ad in s3.EKP_FAZ}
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
for t in (6.0, 14.0, 22.0, 30.0, 38.0, 48.0):
    k = kare(t)
    gok = k[0, 0]
    # motorun/golgenin en alt pikseli: gokten ve cimden farkli, yol bandinda
    serit = k[:, 420:660]
    fark_sat = (np.abs(serit - serit[300:301]).sum(axis=2) > 40).sum(axis=1)
    alt = int(np.nonzero(fark_sat[900:1400])[0].max()) + 900 if fark_sat[900:1400].any() else -1
    print(f"  t={t:4.1f}  merkez seridin en alt dolu satiri: {alt}")
