"""Ders 34 kadraj denetimi: donuk kare, faz farki, rozet payi, yerlesim.

BU SAHNE BILEREK DURGUN. Ders 34'te motosiklet DURUYOR ve yol akmiyor:
ilk iki fazda kadrajda yalniz araba kimildiyor. Oteki derslerin "donuk
kare" esigi (400 px) burada yanlis alarm verir. O yuzden kontrol iki
parcaya ayrildi:
  1. HIC degismeyen ardisik kare var mi (gercek donma)
  2. Arabanin ekrandaki yeri sahne boyunca GERCEKTEN degisiyor mu
Ikisi de bilinen bir hatayi yakaladigi her kosuda SINANIYOR.

python3 scripts/olcum/tam34.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",))
import numpy as np
import sahne3b as s3

# GUNDUZ ZORUNLU: modul varsayilani False, gunduzu yalniz CLI kuruyor.
# Bunu yazmayan olcum GECE paletinde kosar, yani yayinlanan kareyi degil
# baskasini olcer.
s3.GUNDUZ = True

FAZLAR = "4:durana, 12:dikkat, 20:kor, 28:kacis, 36:hiz, 45:kural"
s3.bek_faz_ayarla(FAZLAR)
BEKLENEN_FAZ = len([x for x in FAZLAR.split(",") if x.strip()])
# FAZ SAYISI ONCE DOGRULANIYOR. Ders 33'te buyuk harfli faz listesi adi
# kopyalanirken kacmisti ve tarama hic faz kurmadan kosuyordu.
if len(s3.BEK_FAZ) != BEKLENEN_FAZ:
    raise SystemExit("faz listesi kurulmadi: %r" % (s3.BEK_FAZ,))

BANT = (850, 1290)          # 3B'nin okunur bandi


def kare(t):
    return np.asarray(s3.kare_bekleme3b(t), dtype=np.int16)


def fark(a, b, y0=0, y1=s3.Y):
    return int((np.abs(a[y0:y1] - b[y0:y1]).sum(axis=2) > 24).sum())


ADIM = 0.29
print("== ARDISIK KARE FARKI (%.2f sn adim, 3B bandi) ==" % ADIM)
onceki, en_dusuk, en_dusuk_t, ayni = None, None, None, []
t = 4.0
while t <= 54.0:
    k = kare(t)
    if onceki is not None:
        f = fark(onceki, k, *BANT)
        if f == 0:
            ayni.append(round(t, 2))
        if en_dusuk is None or f < en_dusuk:
            en_dusuk, en_dusuk_t = f, t
    onceki = k
    t += ADIM
print(f"  en dusuk ardisik fark: {en_dusuk} piksel (t={en_dusuk_t:.2f})")
print("  BIREBIR AYNI KARELER: %r" % (ayni,) if ayni
      else "  birebir ayni ardisik kare yok")
print("  (dusuk fark burada BEKLENIYOR: motosiklet duruyor, yol akmiyor)")

print("\n== ARABA GERCEKTEN YAKLASIYOR MU ==")
# Arabanin EKRANDAKI yeri olculuyor, kodundaki z'si degil.
#
# ILK SURUM RENGE BAKIYORDU: (150,62,58) tonunu ariyordu ve PANELIN
# KIRMIZI YAZILARINI, ust etiketin kirmizi cercevesini de yakaliyordu.
# "araba x 91-885 y 338-1123" diye olcuyordu - yani ekranin yarisini.
# Sinama bunu acik etti: arabayi hic cizdirmeden olcunce de bir kutu
# buluyordu. Dogrusu arabayi CIZDIRMEDEN bir kare daha alip FARKI
# bakmak; o zaman olculen sey arabanin kendisi oluyor.
# IKINCI HATA (bugun bulundu): "s3._araba = lambda: None" BUTUN
# arabalari susturuyordu - ARKADAKI kirmizi araci da, KARSI SERITTE
# akan uc araci da. Fark bu yuzden ekranin tamamini kapsiyordu
# (x 410-1079) ve genislik 5 sn'de 653, 20 sn'de 667 px cikiyordu:
# "araba yaklasmiyor" diyordu, oysa olculen sey araba degildi.
# Simdi YALNIZ bizim seritteki (x > 0) araba susturuluyor; karsi
# seritteki trafik iki karede de ciziliyor, yani farkta yok.
def araba_kutusu(t):
    tam = kare(t)
    _orj = s3._araba

    def _yalniz_karsi(s, x, *a, **k):
        if x > 0:            # bizim serit = arkadaki kirmizi araba
            return None
        return _orj(s, x, *a, **k)

    s3._araba = _yalniz_karsi
    try:
        bos = kare(t)
    finally:
        s3._araba = _orj
    m = np.abs(tam - bos).sum(axis=2) > 24
    if not m.any():
        return None
    sy = np.nonzero(m.any(axis=1))[0]
    sx = np.nonzero(m.any(axis=0))[0]
    return int(sx.min()), int(sx.max()), int(sy.min()), int(sy.max())

olcum = {}
for t in (5.0, 10.0, 16.0, 20.0, 26.0, 40.0, 52.0):
    kb = araba_kutusu(t)
    if kb is None:
        print(f"  t={t:4.1f}  ARABA KADRAJDA YOK")
        continue
    olcum[t] = kb
    print(f"  t={t:4.1f}  araba x {kb[0]}-{kb[1]} y {kb[2]}-{kb[3]} "
          f"· genislik {kb[1]-kb[0]} px")
if len(olcum) < 7:
    print("  BAZI ANLARDA ARABA GORUNMUYOR")
else:
    g0 = olcum[5.0][1] - olcum[5.0][0]
    g1 = olcum[20.0][1] - olcum[20.0][0]
    g2 = olcum[52.0][1] - olcum[52.0][0]
    print(f"  genislik 5 sn: {g0} px -> 20 sn: {g1} px  (yaklasma, x{g1/g0:.2f})")
    print(f"  genislik 20 sn: {g1} px -> 52 sn: {g2} px (kacis sonrasi, x{g2/g1:.2f})")
    if g1 <= g0 * 1.15:
        print("  ARABA YAKLASMIYOR GIBI (buyume %15'in altinda)")
    elif g2 >= g1:
        print("  KACIS BOSLUK ACMIYOR (araba kuculmemis)")
    else:
        print("  araba once yaklasiyor, kacis sonrasi bosluk aciliyor")

print("\n== FAZ FARKI (tum kare) ==")
ornek = {ad: kare(z + 3.0) for z, ad in s3.BEK_FAZ}
if len(ornek) != BEKLENEN_FAZ:
    raise SystemExit("faz ornegi eksik: %d" % len(ornek))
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
print("  FAZLAR AYRISMIYOR" if 100 * en_az[0] / toplam < 3.0
      else "  fazlar ayrisiyor")

# ---------------------------------------------------------------------------
# ADIM YAZISI KUTUSUNUN USTU SABIT DEGIL: satir sayisina gore kayiyor
# (iki satirda 1313-1326, uc satirda 1235). Esik plandan okunuyor.
import tempfile
import lesson as _lesson

_d = _lesson.yukle("content/dersler/34-bekleme.yml")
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

print("\n== KAMERA ROZETI ==")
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

print("\n== CIKIS SAYACI (yalniz kacis/hiz fazinda) ==")
# Sayac cercevesi (236,198,70). Rozetin HEMEN USTUNDE duruyor; ikisinin
# cakismamasi da burada olculuyor.
# BEKLENTI FAZ CIZELGESINDEN TURETILIYOR, ELLE YAZILMIYOR. Onceki surumde
# (15, False), (22, True)... diye sabitti; faz sirasi degisince olcum
# "YANLIS" dedi, oysa yanlis olan olcumun kendisiydi. Bugun ucuncu kez
# ayni kalip: sabite gomulu beklenti, degisen duzende yalan soyluyor.
_SAYACLI = ("kacis", "hiz")
_ornekler = []
for _z, _ad in s3.BEK_FAZ:
    _ornekler.append((_z + 3.0, s3.BEK_NOKTA[_ad] in _SAYACLI))
assert any(o for _, o in _ornekler), "sayacli faz yok: cizelge bozuk"
assert not all(o for _, o in _ornekler), "her faz sayacli: kontrol bos"
for t, olmali in _ornekler:
    k = kare(t)
    m = (np.abs(k - np.array([236, 198, 70])).sum(axis=2) < 10)
    m[:, 700:] = False
    m[:1000] = False
    m[1250:] = False
    var = bool(m.any())
    durum = "var" if var else "yok"
    uygun = "OK" if var == olmali else "YANLIS"
    ek = ""
    if var:
        sy = np.nonzero(m.any(axis=1))[0]
        ek = f" (y {sy.min()}-{sy.max()}, rozete pay {1150 - int(sy.max())} px)"
    print(f"  t={t:4.1f}  sayac {durum}{ek}  [{uygun}]")

print("\n== YERLESIM BANDI (motosiklet) ==")
ekle_orj, golge_orj = s3.Sahne.ekle, s3.golge
for t in (6.0, 14.0, 22.0, 30.0, 38.0, 48.0):
    tam = kare(t)
    s3.Sahne.ekle = lambda self, *a, **k: None
    s3.golge = lambda *a, **k: None
    bos = kare(t)
    s3.Sahne.ekle, s3.golge = ekle_orj, golge_orj
    f = np.abs(tam - bos).sum(axis=2) > 24
    if not f.any():
        print(f"  t={t:4.1f}  SAHNE NESNESI CIZILMEMIS")
        continue
    sat = np.nonzero(f.any(axis=1))[0]
    sut = np.nonzero(f.any(axis=0))[0]
    pay = EN_UST - int(sat.max())
    print(f"  t={t:4.1f}  nesneler y {sat.min()}-{sat.max()} "
          f"x {sut.min()}-{sut.max()} · kutuya pay {pay} px"
          + ("" if pay > 0 else "  (alt uc kutunun arkasinda - kabul)"))

# --- SINAMA: kontroller gercekten olcuyor mu ------------------------------
print("\n== SINAMA ==")
# 1. birebir ayni kare kontrolu: ayni kareyi iki kez verip 0 bekliyoruz
_a = kare(30.0)
print("  ayni-kare kontrolu  :",
      "yakaliyor" if fark(_a, _a, *BANT) == 0 else "DUSTU")
# 2. araba kutusu kontrolu: arabayi CIZDIRMEDEN olcersek bulunmamali
_ar_orj = s3._araba
s3._araba = lambda *a, **k: None
_yok = araba_kutusu(20.0)
s3._araba = _ar_orj
print("  araba kutusu        :",
      "yakaliyor" if _yok is None else "DUSTU (arabasiz karede %r buldu)" % (_yok,))
# 3. faz farki: ayni fazdan iki ornek al, fark kucuk olmali
_f = fark(kare(22.0), kare(22.2))
print("  faz farki olcusu    :",
      "yakaliyor" if _f < 0.03 * toplam else "DUSTU (%d px)" % _f)
