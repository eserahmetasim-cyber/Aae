# -*- coding: utf-8 -*-
"""Sinema katmani kaplamayi bozuyor mu - OLCUM.

Son islem BUTUN kareye uygulaniyor, panel ve yazilar da dahil. Vinyet
kosede yaziyi karartabilir, grain yaziyi bulandirabilir, renk derecesi
zitligi dusurebilir. Bu betik tahmin etmiyor, olcuyor.

ILK SURUMDE IKI KONTROL BOZUKTU, IKISI DE "GECTI" DIYORDU:

  1. GOK GRADYANI y 250-460 bandinin ust ve alt ortalamasini
     karsilastiriyordu. O bandin ustu gok, ALTI CIM - yani olculen fark
     gradyan degil, gok ile cimin farkiydi. Gradyan hic uygulanmasa da
     "uygulandi" derdi. Simdi YALNIZ gok renkli pikseller olculuyor
     (son islem oncesi tam o renge esit olanlar).

  2. ZITLIK butun bandin %95-%5 araligiydi. Grain o araligi BUYUTUYOR,
     yani bilerek bozulmus ayarda (vinyet 0,95 + grain 40) oran 1,032
     cikiyordu: kontrol bir sey olcmuyordu. Simdi band BLOKLARA
     bolunuyor - okunurluk yerel bozulur, ortalamada kaybolur.

  3. (ikinci turda bulundu) Blok zitligi once ve sonra AYRI AYRI "en
     kotu blok" aliyordu. Esigin altina dusen blok elenince "en kotu"
     BASKA BIR BLOGA kayiyor, yani once ve sonra ayni yeri olcmuyordu;
     x0,35 gibi sahte dususler bu yuzden cikti. Simdi her blok KENDISIYLE
     karsilastiriliyor ve en kotu ORAN aliniyor.

  4. (ikinci turda bulundu) Gurultu "duz" diye secilen serit aslinda
     yazi iceriyordu (std 31). Gercekten duz bir serit secildi.

  5. (ikinci turda bulundu) Gok gradyani kontrolu vinyetten ayirt
     edemiyordu: vinyet de kareyi yukaridan asagi degistirdigi icin
     gradyan kapaliyken bile +9,2 fark cikiyordu. Kontrol artik vinyet
     ve parlama KAPALI olcuyor, yani tek degisken gradyan.

python3 scripts/olcum/sinema_olc.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
import sahne3b as s3
import sinema

ZITLIK_ESIK = 0.90        # en kotu blogun zitligi bu oranin altina DUSMEMELI
PARLAKLIK_ESIK = 0.93     # kare ortalamasi bu oranin altina DUSMEMELI
GURULTU_ESIK = 6.0        # duz bolgede eklenen gurultu std'si bu kadari gecmemeli

s3.GUNDUZ = True
s3.bek_faz_ayarla("4:durana, 12:dikkat, 20:kor, 28:kacis, 36:hiz, 45:kural")
GOK, _, _ = s3._palet()

# Panel ic bandi (sahne3b: px,py,pw,ph = 62,462,G-124,384) ve ust etiket.
BANTLAR = (("panel yazisi", 90, 990, 500, 840),
           ("ust etiket", 120, 960, 318, 444))
BLOK_W, BLOK_H = 150, 56


def _blok_zitliklari(a, x0, x1, y0, y1):
    """Banttaki her blogun zitligi, blok konumuyla birlikte."""
    b = a[y0:y1, x0:x1].mean(axis=2)
    cikti = {}
    for yy in range(0, b.shape[0] - BLOK_H + 1, BLOK_H):
        for xx in range(0, b.shape[1] - BLOK_W + 1, BLOK_W):
            blok = np.sort(b[yy:yy + BLOK_H, xx:xx + BLOK_W].ravel())
            n = max(1, blok.size // 20)
            cikti[(yy, xx)] = float(blok[-n:].mean() - blok[:n].mean())
    return cikti


def en_kotu_oran(a0, a1, x0, x1, y0, y1):
    """Her blogu KENDISIYLE karsilastirip en kotu orani dondurur.

    Once ve sonra ayri ayri "en kotu blok" almak yanlisti: esigin altina
    dusen blok elenince en kotu baska bir bloga kayiyor ve iki olcum
    ayni yeri olcmuyordu.
    """
    b0 = _blok_zitliklari(a0, x0, x1, y0, y1)
    b1 = _blok_zitliklari(a1, x0, x1, y0, y1)
    en, nere = None, None
    for k, z0 in b0.items():
        if z0 < 30.0:            # yazisiz duz blok - okunurluk sorusu yok
            continue
        o = b1[k] / z0
        if en is None or o < en:
            en, nere = o, k
    return (1.0, None) if en is None else (en, nere)


# Panelin GERCEKTEN duz bir seridi: ust yazi satirinin ustu, cubuklarin
# solu. Ilk secim (y 466-486) yazi iceriyordu, std 31 cikiyordu.
DUZ = (700, 880, 806, 836)


def gurultu(a, x0=DUZ[0], x1=DUZ[1], y0=DUZ[2], y1=DUZ[3]):
    """Panelin yazisiz bolgesinde yerel sapma. Grain buradan olculur."""
    b = a[y0:y1, x0:x1].mean(axis=2)
    return float(b.std())


_YOL = []


def yol_renk():
    """Asfaltin ekrandaki rengi. Bir kare cizilmis olmali (ORTAM sahne
    kurulurken ayarlaniyor), bu yuzden tembel."""
    if not _YOL:
        s3.kare_bekleme3b(15.0)
        _YOL.append(sinema.yol_rengi(s3._palet()[2]))
    return _YOL[0]


def olc(t, **kw):
    ham = s3.kare_bekleme3b(t)
    kw.setdefault("yol", yol_renk())
    a0 = np.asarray(ham).astype(np.float32)
    a1 = np.asarray(sinema.son_islem(ham, gok=GOK, **kw)).astype(np.float32)
    return a0, a1


print("== YAZI ZITLIGI - EN KOTU BLOK ORANI (her blok kendisiyle) ==")
kotu = 0
for t in (7.0, 15.0, 23.0, 31.0, 39.0, 48.0):
    a0, a1 = olc(t)
    for ad, x0, x1, y0, y1 in BANTLAR:
        oran, nere = en_kotu_oran(a0, a1, x0, x1, y0, y1)
        if oran < ZITLIK_ESIK:
            kotu += 1
        print("  t=%4.1f  %-14s en kotu blok %-12s x%.3f%s"
              % (t, ad, str(nere), oran, "" if oran >= ZITLIK_ESIK
                 else "  <- ZITLIK DUSTU"))
print("  TOPLAM BAYRAK: %d" % kotu)

a0, a1 = olc(15.0)

print("\n== PARLAKLIK ==")
p = a1.mean() / a0.mean()
print("  kare ortalamasi %.1f -> %.1f  (x%.3f)%s"
      % (a0.mean(), a1.mean(), p,
         "" if p >= PARLAKLIK_ESIK else "  <- KARE FAZLA KARARDI"))

print("\n== GURULTU (panelin yazisiz seridi) ==")
g0, g1 = gurultu(a0), gurultu(a1)
print("  std %.2f -> %.2f  (eklenen %.2f)%s"
      % (g0, g1, g1 - g0,
         "" if g1 - g0 <= GURULTU_ESIK else "  <- GRAIN FAZLA"))

print("\n== GOK GRADYANI (yalniz gok renkli pikseller, vinyet/parlama KAPALI) ==")
a1g = np.asarray(sinema.son_islem(s3.kare_bekleme3b(15.0), gok=GOK,
                                  vinyet=0.0, parlama=0.0, grain=0.0)
                 ).astype(np.float32)
ham = np.asarray(s3.kare_bekleme3b(15.0))
gm = ((ham[:, :, 0] == GOK[0]) & (ham[:, :, 1] == GOK[1])
      & (ham[:, :, 2] == GOK[2]))
sy = np.nonzero(gm.any(axis=1))[0]
if sy.size < 20:
    print("  bu karede gok bandi cok dar (%d satir) - olculemiyor" % sy.size)
else:
    ust_y, alt_y = sy.min(), sy.max()
    orta = (ust_y + alt_y) // 2
    def ort(a, y0, y1):
        m = gm[y0:y1]
        v = a[y0:y1].mean(axis=2)
        return float(v[m].mean()) if m.any() else float("nan")
    print("  gok bandi y %d-%d (%d satir)" % (ust_y, alt_y, sy.size))
    print("  ONCE : ust %.1f  alt %.1f  (fark %+.1f)"
          % (ort(a0, ust_y, orta), ort(a0, orta, alt_y + 1),
             ort(a0, orta, alt_y + 1) - ort(a0, ust_y, orta)))
    f1 = ort(a1g, orta, alt_y + 1) - ort(a1g, ust_y, orta)
    print("  SONRA: ust %.1f  alt %.1f  (fark %+.1f)"
          % (ort(a1g, ust_y, orta), ort(a1g, orta, alt_y + 1), f1))
    print("  gradyan uygulandi" if f1 > 3.0 else "  GRADYAN GORUNMUYOR")

print("\n== SINAMA ==")
# Zitligi KARARTARAK bozan ayar: vinyet cok yuksek, grain kapali.
# (Grain'li surum zitligi BUYUTUYOR, o yuzden sinama grainsiz.)
a0b, a1b = olc(15.0, vinyet=0.999, grain=0.0, parlama=0.0)
en = min(en_kotu_oran(a0b, a1b, *b[1:])[0] for b in BANTLAR)
print("  zitlik kontrolu   : %s (bozuk ayarda x%.3f)"
      % ("yakaliyor" if en < ZITLIK_ESIK else "BIR SEY OLCMUYOR", en))
print("  parlaklik kontrolu: %s (bozuk ayarda x%.3f)"
      % ("yakaliyor" if a1b.mean() / a0b.mean() < PARLAKLIK_ESIK
         else "BIR SEY OLCMUYOR", a1b.mean() / a0b.mean()))
a0c, a1c = olc(15.0, grain=30.0, vinyet=0.0, parlama=0.0)
gg = gurultu(a1c) - gurultu(a0c)
print("  gurultu kontrolu  : %s (bozuk ayarda +%.1f)"
      % ("yakaliyor" if gg > GURULTU_ESIK else "BIR SEY OLCMUYOR", gg))
# Gok kontrolu: gradyan kapatilinca GORUNMEMELI.
# VINYET VE PARLAMA DA KAPALI: ikisi de kareyi yukaridan asagi
# degistirdigi icin gradyan kapaliyken bile fark uretiyorlardi (+9,2).
# Tek degisken gradyan olsun diye ucu birden kapatiliyor.
if sy.size >= 20:
    a1d = np.asarray(sinema.son_islem(s3.kare_bekleme3b(15.0), gok=None,
                                      vinyet=0.0, parlama=0.0, grain=0.0)
                     ).astype(np.float32)
    fd = ort(a1d, orta, alt_y + 1) - ort(a1d, ust_y, orta)
    print("  gok kontrolu      : %s (gradyansiz fark %+.1f)"
          % ("yakaliyor" if abs(fd) <= 3.0 else "BIR SEY OLCMUYOR", fd))


print("\n== YOL GRADYANI (yalniz asfalt renkli pikseller) ==")
YOL = yol_renk()
_ham = np.asarray(s3.kare_bekleme3b(15.0))
ym = ((_ham[:, :, 0] == YOL[0]) & (_ham[:, :, 1] == YOL[1])
      & (_ham[:, :, 2] == YOL[2]))
print("  asfalt rengi %s · eslesen piksel %d (%%%.1f)"
      % (str(YOL), int(ym.sum()), 100.0 * ym.sum() / ym.size))
if ym.sum() < 50000:
    print("  <- MASKE TUTMUYOR: yol_rengi yanlis renk veriyor olabilir")
else:
    _sy = np.nonzero(ym.any(axis=1))[0]
    _ust, _alt = int(_sy.min()), int(_sy.max())
    for _ad, _yol_ in (("gradyanli", YOL), ("gradyansiz", None)):
        _a = np.asarray(sinema.son_islem(s3.kare_bekleme3b(15.0), gok=GOK,
                                         yol=_yol_, vinyet=0.0, parlama=0.0,
                                         grain=0.0)).astype(np.float32)
        _u = _a[_ust:_ust + 120][ym[_ust:_ust + 120]].mean()
        _l = _a[_alt - 119:_alt + 1][ym[_alt - 119:_alt + 1]].mean()
        print("  %-11s ufka yakin %.1f · dipte %.1f · fark %+.1f"
              % (_ad, _u, _l, _u - _l))

print("\n== YOL GRADYANI PANELE DOKUNUYOR MU ==")
_panel = ym[462:846]
print("  panel bandinda eslesen piksel: %d / %d (%%%.2f)"
      % (int(_panel.sum()), _panel.size, 100.0 * _panel.sum() / _panel.size))
_ay = np.asarray(sinema.son_islem(s3.kare_bekleme3b(15.0), gok=GOK, yol=YOL,
                                  vinyet=0.0, parlama=0.0, grain=0.0)
                 ).astype(np.float32)
_an = np.asarray(sinema.son_islem(s3.kare_bekleme3b(15.0), gok=GOK, yol=None,
                                  vinyet=0.0, parlama=0.0, grain=0.0)
                 ).astype(np.float32)
_fark = np.abs(_ay[462:846] - _an[462:846]).max()
print("  panel bandinda en buyuk piksel farki: %.1f%s"
      % (_fark, "" if _fark <= 30 else "  <- PANEL BOZULUYOR"))
