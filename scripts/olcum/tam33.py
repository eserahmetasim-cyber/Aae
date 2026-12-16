"""Ders 33 kadraj denetimi: donuk kare, faz farki, yerlesim bandi.

python3 scripts/olcum/tam33.py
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


FAZLAR = "4:varsayim, 12:hazir, 20:hazirliksiz, 28:mesafe, 36:carpma, 45:kural"
s3.bec_faz_ayarla(FAZLAR)
BANT = (850, 1290)          # 3B'nin okunur bandi


def kare(t):
    return np.asarray(s3.kare_beceri3b(t), dtype=np.int16)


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
# s3.SIL_FAZ yaziyordu (ders 32'den kopyalanirken buyuk harfli ad sed'den
# kacti). SIL_FAZ bu betikte hic kurulmadigi icin tek elemanli kaliyordu:
# ciftler bos, en_az None, tarama coktu. Cokmeseydi "faz farki yok" diye
# sessizce yanlis sonuc verecekti. Faz sayisi artik ONCE dogrulaniyor.
ornek = {ad: kare(z + 3.0) for z, ad in s3.BEC_FAZ}
BEKLENEN_FAZ = len([x for x in FAZLAR.split(",") if x.strip()])
if len(s3.BEC_FAZ) != BEKLENEN_FAZ or len(ornek) != BEKLENEN_FAZ:
    raise SystemExit("faz listesi kurulmamis: %d faz bekleniyordu, %d var"
                     % (BEKLENEN_FAZ, len(s3.BEC_FAZ)))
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

# ---------------------------------------------------------------------------
# ADIM YAZISI KUTUSUNUN USTU SABIT DEGIL.
# Ilk surum burada 1302 yaziyordu. make_training_video.sh kutuyu
#   A_Y = 1920 - ALT_H(140) - 320 - satir * punto * 1,3   ·   ust = A_Y - 22
# noktasina koyuyor, yani SATIR SAYISINA gore kayiyor: iki satirda 1313-1326,
# UC SATIRDA 1235. Ders 33'nin 4. ve 5. adimi uc satir. 1302'ye gore olcen
# kontrol "pay 13 px" diyordu, gercekte kutu 1235'ten basliyor ve rozeti
# (1212-1258) 17 saniye boyunca ortuyordu. Artik esik plandan okunuyor.
import tempfile
import lesson as _lesson

_d = _lesson.yukle("content/dersler/33-beceri.yml")
_plan = _lesson.metinleri_yaz(_d, tempfile.mkdtemp())
KUTU_UST = {}
for _a in _plan["adimlar"]:
    _ust = int(1920 - 140 - 320 - _a["satir"] * _a["punto"] * 1.3) - 22
    KUTU_UST[float(_a["t"])] = _ust
EN_UST = min(KUTU_UST.values())
print("\n== ADIM YAZISI KUTUSU ==")
for _t in sorted(KUTU_UST):
    print(f"  t={_t:4.1f}  kutu ust kenar y={KUTU_UST[_t]}")
print(f"  EN YUKARI CIKAN KUTU: y={EN_UST}")

print("\n== KAMERA ROZETI (ciziliyor mu, kutunun altinda mi) ==")
# Rozetin cercevesi (120,130,140); plakasi koyu. Kodda nerede yazdigina
# degil, karede nerede CIKTIGINA bakiyoruz.
_k = kare(30.0)
_cer = (np.abs(_k - np.array([120, 130, 140])).sum(axis=2) < 8)
_cer[:, 700:] = False
_cer[:900] = False
if not _cer.any():
    print("  ROZET BULUNAMADI")
else:
    _sy = np.nonzero(_cer.any(axis=1))[0]
    _sx = np.nonzero(_cer.any(axis=0))[0]
    _pay = EN_UST - int(_sy.max())
    print(f"  rozet y {_sy.min()}-{_sy.max()} x {_sx.min()}-{_sx.max()} "
          f"· en yukari cikan kutuya pay {_pay} px"
          + ("" if _pay > 0 else "  <- ADIM KUTUSU ROZETI ORTUYOR"))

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
    pay = EN_UST - int(sat.max())
    # Golgenin alt ucu kutunun arkasinda kalabilir - bilgi kaybi yok,
    # kutu zaten dolu. Yazi ve panel icin ayni sey gecerli DEGIL; onlar
    # icin rozet kontrolu ve tasma32.py bakiyor.
    print(f"  t={t:4.1f}  motosiklet+golge y {sat.min()}-{sat.max()} "
          f"x {sut.min()}-{sut.max()} · en yukari cikan kutuya pay {pay} px"
          + ("" if pay > 0 else "  (golge kutunun arkasinda - kabul)"))
