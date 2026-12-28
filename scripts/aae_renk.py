# -*- coding: utf-8 -*-
"""Modeli AAE'nin GERCEK motoruna benzetir (Voge adventure).

NEDEN AYRI DOSYA: adv_motor.py onayla.py'nin KOD_DOSYALARI listesinde,
tek bayti degisse 41 onayli dersin kod_sha256'si kayar. Ag dosyasina
(adv_motor_ucgen.npz) da dokunmuyorum - ustelik O DOSYA HICBIR OZETE
GIRMIYOR, yani degistirilse butun derslerin goruntusu SESSIZCE degisir
ve surukleme kontrolu goremez. Burada yalniz sahnedeki yuzeylerin
RENGI degistiriliyor, model oldugu gibi duruyor.

KAYNAK: AAE'nin 28 Aralik'ta gonderdigi 6 fotograf. Renkler o
fotograflardan okundu, hayal edilmedi.

GERCEK MOTORDA NE VAR (fotograftan):
  - altin/bronz ters catal                (modelde koyu gri)
  - altin jant seridi                     (modelde ZATEN VAR, dogru)
  - gumus/acik gri yan panel + sari grafik (modelde koyu)
  - koyu dumanli yuksek on cam            (modelde acik gri, alcak)
  - SIYAH aluminyum arka canta, uzerinde BEYAZ kartal ve AAE
    (modelde zaten siyah - DOGRUYDU. Ilk denemede stüdyo fotografini
    yanlis okuyup gumuse cevirmistim; beyaz AAE yazisi gumus kutunun
    uzerinde okunmaz hale geldi. Kural kaldirildi.)
  - siyah yan cantalar                    (modelde lacivert)
  - titanyum Akrapovic egzoz              (modelde koyu metal)
  - acik gri/gumus mont                   (modelde bej)

NE YAPILAMAZ: siluet. Gercek motorun on cami cok daha yuksek ve
gagasi belirgin. Ag dosyasi degismeden siluet degismez; o is Blender
ister ve butun dersleri etkiler.
"""
import numpy as np

# Fotograftan okunan renkler
ALTIN = (198, 160, 62)        # ters catal borulari
CAM = (52, 50, 78)            # koyu dumanli on cam (mor-lacivert)
GUMUS = (176, 180, 186)       # yan panel / grafik gumusu
SARI = (226, 206, 54)         # sari aksan grafik
SIYAH = (32, 32, 34)          # yan cantalar
TITAN = (186, 184, 180)       # Akrapovic egzoz
MONT = (198, 200, 203)        # acik gri mont

# (ad, eski_renk, x araligi, y araligi, z araligi, yeni_renk)
# Aralik None ise o eksende sinir yok. Bolge SART: ayni renk modelin
# baska yerinde de var; sinirsiz degistirmek yanlis parcayi boyar.
KURALLAR = [
    ("on catal",     (48, 49, 53),   (-0.22, 0.22), (0.42, 1.05), (0.55, 0.95), ALTIN),
    ("on cam",       (179, 183, 186), None,          (1.10, 1.70), (0.25, 0.70), CAM),
    # Yan panel SOL ve SAG diye ayri: tek genis aralik orta bandi da
    # aliyor ve SELEYI gumus yapiyordu. Gercek motorda sele siyah.
    ("yan panel sol", (39, 42, 45), (-0.36, -0.17), (0.80, 1.16), (-0.20, 0.45), GUMUS),
    ("yan panel sag", (39, 42, 45), (0.17, 0.36),   (0.80, 1.16), (-0.20, 0.45), GUMUS),
    ("yan canta",    (52, 66, 92),    None,          None,         None,          SIYAH),
    ("egzoz",        (92, 92, 96),   (0.08, 0.30),  (0.40, 0.75), (-0.95, -0.35), TITAN),
    ("mont",         (196, 186, 166), None,          None,         None,          MONT),
    ("mont golge",   (177, 171, 160), None,          None,         None,
     tuple(int(c * 0.90) for c in MONT)),
]


def _icinde(m, aralik):
    return aralik is None or (aralik[0] <= m <= aralik[1])


def boya(s, kurallar=None):
    """Sahnedeki yuzeylerin rengini degistirir. Donus: {ad: yuzey sayisi}."""
    kurallar = KURALLAR if kurallar is None else kurallar
    sayac = {k[0]: 0 for k in kurallar}
    for i, (noktalar, renk, isiksiz, katman) in enumerate(s.yuzeyler):
        m = np.asarray(noktalar, float).mean(axis=0)
        for ad, eski, ax, ay, az, yeni in kurallar:
            if renk != eski:
                continue
            if _icinde(m[0], ax) and _icinde(m[1], ay) and _icinde(m[2], az):
                s.yuzeyler[i] = (noktalar, yeni, isiksiz, katman)
                sayac[ad] += 1
                break
    return sayac


def sari_grafik(s, yan=None):
    """Yan panele sari aksan serit ekler - gercek motorda belirgin.

    Modelde boyle bir yuzey YOK, bu yuzden renk degil GEOMETRI
    ekleniyor (plaka yazisiyla ayni mantik)."""
    n = 0
    for isaret in ((-1, -0.345), (1, 0.345)):
        y_, x = isaret
        if yan is not None and y_ != yan:
            continue
        for (z0, z1, ya, yb) in ((0.02, 0.30, 0.86, 0.92),
                                 (0.06, 0.34, 0.95, 1.00)):
            p = [[x * 1.0, ya, z0], [x * 1.0, yb, z0 + 0.04],
                 [x * 1.0, yb + 0.03, z1], [x * 1.0, ya + 0.03, z1 - 0.04]]
            s.yuzey(p if y_ > 0 else p[::-1], SARI)
            n += 1
    return n


# Gercek motorda selenin altiyla salincak arasi KAPALI: yan grenaj
# (side cover) o ucgeni ortuyor. Modelde o bolgede yalniz iskelet var
# (cerceve borulari, motor) ve aradan obur taraf goruluyor - AAE
# "bos gorunuyor" dedi, hakliydi. Olculdu: o pencerede arka plan
# pikselleri goruluyor.
#
# Panel ekleniyor, model dosyasina dokunulmuyor.
GRENAJ = (41, 44, 47)
GRENAJ_X = 0.228            # mevcut govde en fazla 0,236'ya kadar gidiyor

# Yan grenajin (z, y) ana hatti - gercek adventure yan kapagi gibi
# onde yuksek, altta dar, arkada yukselen bir dortgen.
# Ust kenar onden arkaya DUSUYOR. Ilk denemede duz ve yatayddi ve
# panel koca bir siyah levha gibi duruyordu.
GRENAJ_HAT = [(0.12, 0.99), (0.09, 0.62), (-0.16, 0.56),
              (-0.36, 0.63), (-0.38, 0.86), (-0.12, 0.94)]

# Kapagin uzerindeki gumus aksan - gercek motorda yan panel boyunca
# devam eden acik serit. Panel tek tonlu kalirsa yine levha gibi duruyor.
GRENAJ_AKSAN = [(0.10, 0.95), (0.03, 0.79), (-0.09, 0.82), (-0.01, 0.96)]


def yan_grenaj(s, renk=None):
    """Sele alti bosluguna yan grenaj ekler. Donus: eklenen yuzey sayisi."""
    renk = GRENAJ if renk is None else renk
    n = 0
    for yan in (-1, 1):
        x = yan * GRENAJ_X
        p = [[x, y, z] for z, y in GRENAJ_HAT]
        s.yuzey(p if yan > 0 else p[::-1], renk)
        n += 1
        # Ic bukum: panel duz bir karton gibi durmasin, kenari iceri
        # donsun. Altta ve arkada dar bir serit.
        ic = yan * (GRENAJ_X - 0.055)
        for a, b in ((1, 2), (2, 3), (3, 4)):
            z0, y0 = GRENAJ_HAT[a]
            z1, y1 = GRENAJ_HAT[b]
            q = [[x, y0, z0], [x, y1, z1], [ic, y1 - 0.02, z1], [ic, y0 - 0.02, z0]]
            s.yuzey(q if yan > 0 else q[::-1], tuple(int(c * 0.82) for c in renk))
            n += 1
        # Gumus aksan, panelin biraz disinda
        a = [[x + yan * 0.004, y, z] for z, y in GRENAJ_AKSAN]
        s.yuzey(a if yan > 0 else a[::-1], GUMUS)
        n += 1
    return n


# --- oz sinama ------------------------------------------------------------
def _oz_sinama():
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import adv_motor as am

    dusen = 0
    s, _, _ = am.motosiklet(0.0, 0.0, 0.0)
    toplam = len(s.yuzeyler)
    sayac = boya(s)

    # 1) HER kural bir seye uymali. Uymayan kural sessiz bir hicliktir:
    #    dosyada duruyor gibi gorunur, resimde hicbir sey yapmaz.
    for ad, n in sayac.items():
        if n == 0:
            print("  SINAMA DUSTU: '%s' kurali hicbir yuzeye uymadi" % ad)
            dusen += 1

    # 2) Hicbir kural modelin %8'inden fazlasini boyamamali. Cok genis
    #    bir kural yanlis parcayi boyar ve bunu gozle fark etmek zordur.
    #
    #    ESIK NEDEN %8: ilk denemede %25 yazmistim ve SABOTAJ GECTI -
    #    "yan canta" kuralini modelin ana koyu rengine (38,38,40)
    #    baglayinca 164 yerine 1578 yuzey boyandi (%20,8) ve sinama
    #    "0 dusen" dedi. Mesru kurallarin en buyugu 211 yuzey (%2,8);
    #    %8 hem ona rahat pay birakiyor hem o hatayi yakaliyor.
    for ad, n in sayac.items():
        if n > toplam * 0.08:
            print("  SINAMA DUSTU: '%s' kurali %d/%d yuzey boyadi (cok genis)"
                  % (ad, n, toplam))
            dusen += 1

    # 3) Boyama yuzey SAYISINI degistirmemeli - renk degisiyor, model degil.
    if len(s.yuzeyler) != toplam:
        print("  SINAMA DUSTU: boyama yuzey sayisini degistirdi %d -> %d"
              % (toplam, len(s.yuzeyler)))
        dusen += 1

    # 4) Altin jant seridi modelde ZATEN vardi; boyama onu bozmamali.
    jant = sum(1 for _q, r, _i, _k in s.yuzeyler if r == (235, 190, 27))
    if jant < 200:
        print("  SINAMA DUSTU: altin jant seridi kayboldu (%d yuzey)" % jant)
        dusen += 1

    # 5) Ikinci kez boyamak hicbir sey degistirmemeli (sabit nokta).
    ikinci = boya(s)
    if sum(ikinci.values()) != 0:
        print("  SINAMA DUSTU: ikinci boyama %d yuzey daha degistirdi"
              % sum(ikinci.values()))
        dusen += 1

    # 6) YAN GRENAJ GERCEKTEN BOSLUGU KAPATIYOR MU?
    #    Bu tarif degil OLCUM: sahne render edilip AAE'nin isaretledigi
    #    pencerede kac piksel ARKA PLAN gorundugu sayiliyor. Panel
    #    eklenince bu sayi belirgin dusmeli; dusmuyorsa panel yanlis
    #    yerde ya da yanlis boyutta demektir ve bunu gozle anlamak zor.
    from PIL import Image
    from uc_boyut import Kamera, ciz_yumusak, isik_ayarla
    isik_ayarla(sis=(60, 400))
    ARKA = (248, 249, 250)

    def _delik(grenajli):
        s2, _, _ = am.motosiklet(0.0, 0.0, 0.0, surucu=False)
        boya(s2)
        if grenajli:
            yan_grenaj(s2)
        im = Image.new("RGB", (1100, 700), ARKA)
        k = Kamera(np.array([-5.2, 1.35, -1.5], float),
                   np.array([0.0, 0.72, 0.05], float), 1100, 700, fov=24)
        ciz_yumusak(s2, im, k, ARKA, kat=1)
        a = np.asarray(im).astype(int)[230:520, 505:680]
        return int((np.abs(a - np.array(ARKA)).sum(axis=2) < 24).sum())

    yok, var = _delik(False), _delik(True)
    if var >= yok:
        print("  SINAMA DUSTU: yan grenaj boslugu kapatmadi "
              "(arka plan %d -> %d piksel)" % (yok, var))
        dusen += 1
    elif yok - var < 2500:
        print("  SINAMA DUSTU: yan grenajin kapattigi cok az "
              "(%d piksel, en az 2500 bekleniyor)" % (yok - var))
        dusen += 1

    print("  grenaj: pencerede arka plan %d -> %d piksel" % (yok, var))
    print("  oz sinama: %d yuzey · boyanan %s · %d dusen"
          % (toplam, dict(sayac), dusen))
    return 1 if dusen else 0


if __name__ == "__main__":
    import sys
    sys.exit(_oz_sinama())
