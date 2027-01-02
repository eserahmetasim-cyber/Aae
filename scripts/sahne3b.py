#!/usr/bin/env python3
"""
sahne3b.py
-------------------------------------------------------------------
Eğitim videolarının arka plan sahnelerini 3 BOYUTLU üretir.
Perspektif kamera, ışıklı yüzeyler, derinlik sisi — hepsi
scripts/uc_boyut.py içindeki yazılımsal motorla çizilir.

  fren   · Motosikletin 3/4 görünümü. Frende çatal çöker, motosiklet
           burun aşağı yatar, sürücü öne yüklenir. Yol ve binalar akar.
  viraj  · Sürücü gözünden gerçek 3B yol. Viraj döner, kayboluş noktası
           uzaklaşıp yaklaşır; iç taraftaki tepe uzağı kapatır.

Kullanım:
  python3 scripts/sahne3b.py --sahne fren --sure 60 --cikti /tmp/a.mp4
  python3 scripts/sahne3b.py --sahne viraj --fazlar "0:sabit,19:acilir"
-------------------------------------------------------------------
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uc_boyut
from uc_boyut import Kamera, Sahne, birim, donus, isik_ayarla   # noqa: E402
import sahne_uret as s2                              # ses + 2B yardimcilar  # noqa: E402
import adv_motor                                  # AAE'nin onayli motoru  # noqa: E402
from sahne_uret import yumusak                       # noqa: E402

G, Y, FPS = s2.G, s2.Y, s2.FPS
GOK = (13, 18, 26)
ASFALT3 = (68, 72, 78)
CIM = (30, 40, 32)
TURUNCU, KREM, MAVI, KIRMIZI, YESIL = s2.TURUNCU, s2.KREM, s2.MAVI, s2.KIRMIZI, s2.YESIL
LASTIK = (26, 26, 28)
JANT = (205, 170, 85)
GOVDE = (58, 70, 84)
KAMERA_MODU = "yan"       # yan | kask | takip | degisken
FREN_SERIT = 2.0          # fren sahnesinde motosikletin serit ici konumu (m)
# 3B KATMANININ KENAR YUMUSATMA KATI (1 = kapali).
# Poligonlar bu kat kadar buyuk, saydam bir yuzeye cizilip LANCZOS ile
# kuculuyor (uc_boyut.ciz_yumusak). Panel ve yazilar TAM cozunurlukte
# kaliyor: kareyi butunuyle kucultmek PIL'in kendi yumusattigi metni
# ikinci kez yumusatip okunakligi dusuruyordu.
#
# 1-29 ARASI DERSLERDE KULLANILMIYOR. Onlar yayinlandi ve gunluk akis
# yalniz kuyruktaki dersi yeniden render ediyor; bitmis bir dersin
# kodunu kozmetik icin degistirmek hicbir ciktiyi iyilestirmez, yalnizca
# dogrulayamadigim bir degisiklik birakir (no-backfill).
KENAR_KAT = 3

GUNDUZ = False

# Gunduz paleti: gokyuzu acik, sis cok daha geride baslar ki UZAK secilir kalsin.
GOK_GUNDUZ = (150, 188, 222)
CIM_GUNDUZ = (94, 130, 78)
ASFALT_GUNDUZ = (124, 128, 134)


def _palet():
    """Sahne renklerini ve isigi gunduz/gece durumuna gore ayarlar."""
    if GUNDUZ:
        isik_ayarla(yon=[0.30, 0.94, -0.16], ortam=0.64, sis=(120, 520))
        return GOK_GUNDUZ, CIM_GUNDUZ, ASFALT_GUNDUZ
    isik_ayarla(yon=[0.45, 0.82, -0.35], ortam=0.42, sis=(22, 95))
    return GOK, CIM, ASFALT3
MONT = (96, 112, 130)


# ---------------------------------------------------------------------------
#  Motosiklet modeli (yerel: X yan, Y yukari, Z ileri; orijin yerde, aks arasi)
# ---------------------------------------------------------------------------
DISK = (104, 112, 120)
KROM = (196, 206, 214)


def _pahli(s, merkez, boyut, renk, pah=0.26, on_olcek=1.0, arka_olcek=1.0,
           R=None, katman=3):
    """Kose yontulmus (pahli) ve ucu daralabilen govde parcasi.

    Motor, depo, sele ve kuyruk duz kutulardan kuruluydu; dik koseler
    motosikleti oyuncak gibi gosteriyordu. Kesit dikdortgen yerine sekizgen:
    dort kose kesiliyor. on_olcek/arka_olcek ile parca one ya da arkaya
    dogru daralabiliyor (depo one dogru incelir, kuyruk arkaya)."""
    merkez = np.asarray(merkez, dtype=float)
    sx, sy, sz = np.asarray(boyut, dtype=float) / 2.0
    c = pah * min(sx, sy)
    kesit = [(sx - c, sy), (sx, sy - c), (sx, -(sy - c)), (sx - c, -sy),
             (-(sx - c), -sy), (-sx, -(sy - c)), (-sx, sy - c), (-(sx - c), sy)]

    def halka(z, olcek):
        p = [np.array([x * olcek, y * olcek, z]) for x, y in kesit]
        if R is not None:
            p = [np.asarray(R) @ q for q in p]
        return [merkez + q for q in p]

    on, arka = halka(sz, on_olcek), halka(-sz, arka_olcek)
    n = len(kesit)
    for i in range(n):
        j = (i + 1) % n
        s.yuzey([arka[i], arka[j], on[j], on[i]], renk, katman=katman)
    koyu = tuple(int(k * 0.88) for k in renk)
    s.yuzey(on, koyu, katman=katman)
    s.yuzey(arka[::-1], koyu, katman=katman)


def _tekerlek(s, z, aci, yaricap=0.31, disk=True, on=True):
    """aci: tekerlegin donme acisi (radyan). Daha once sabit 0 geciliyordu,
    bu yuzden tekerlekler hic donmuyordu.

    Lastik tek silindirdi ve yandan duz bir disk gibi duruyordu. Motosiklet
    lastiginin sirti YUVARLAKTIR (arabanınki gibi duz degil): profil ust uste
    binen uc silindirle veriliyor, uzerine de dis blogu geciyor."""
    R = donus([1, 0, 0], aci)

    # --- lastik: yuvarlak sirt profili -----------------------------------
    for yari_g, r_k in ((0.082, 1.000), (0.062, 0.998), (0.030, 0.993)):
        s.silindir([-yari_g, yaricap, z], [yari_g, yaricap, z],
                   yaricap * r_k, LASTIK, segment=22)
    # Yanak 0.80 yaricaptaydi ve janti tamamen orluyordu.
    s.silindir([-0.086, yaricap, z], [0.086, yaricap, z], yaricap * 0.68,
               (30, 30, 32), segment=20)                          # yanak

    # --- dis blogu: cevrede, sirta hafif cikintili ------------------------
    # Dis: ince kanal izleri. Ilk denemede bloklar 3.5 cm yuksekti ve lastik
    # traktor lastigi gibi duruyordu; yol lastiginin disi neredeyse duzdur.
    N = 26
    for i in range(N):
        a = 2 * math.pi * i / N
        yon = np.array([0.0, math.cos(a), math.sin(a)])
        s.kutu([0, yaricap, z] + (R @ yon) * yaricap * 0.995,
               [0.090 if i % 2 else 0.052, 0.010, 0.018], (22, 22, 24),
               R=R @ donus([1, 0, 0], -a))

    # --- jant: tabani, bilezik dudaklari ve kollari -----------------------
    s.silindir([-0.062, yaricap, z], [0.062, yaricap, z], yaricap * 0.52,
               (46, 46, 50), segment=18)
    for yan in (-1, 1):                                           # bilezik dudagi
        s.silindir([yan * 0.070, yaricap, z], [yan * 0.082, yaricap, z],
                   yaricap * 0.74, JANT, segment=20)
    for i in range(5):                                            # kollar
        a = 2 * math.pi * i / 5
        yon = np.array([0.0, math.cos(a), math.sin(a)])
        s.kutu([0, yaricap, z] + (R @ yon) * yaricap * 0.36,
               [0.062, yaricap * 0.60, 0.042], JANT,
               R=R @ donus([1, 0, 0], -a))
    sup = np.array([0.0, math.cos(aci + 1.1), math.sin(aci + 1.1)])
    s.kutu([0, yaricap, z] + sup * yaricap * 0.60, [0.030, 0.055, 0.030],
           (28, 28, 30))                                          # sibop

    if disk:
        # Disk daha KUCUK ve KOYU; ayrica arka tekerlekte tek disk var ve o da
        # kameranin ters tarafinda. Onceki parlak buyuk disk janti kapatiyor,
        # tekerlege bir sey saplanmis gibi gorunuyordu.
        yanlar = (-1, 1) if on else (-1,)
        for yan in yanlar:
            s.silindir([yan * 0.098, yaricap, z], [yan * 0.112, yaricap, z],
                       yaricap * (0.54 if on else 0.44), DISK, segment=18)
            s.kutu([yan * 0.125, yaricap + 0.17, z - 0.03], [0.055, 0.12, 0.09], TURUNCU)
    s.silindir([-0.05, yaricap, z], [0.05, yaricap, z], 0.062, KROM, segment=10)  # gobek
    s.silindir([-0.125, yaricap, z], [0.125, yaricap, z], 0.018, (170, 172, 176),
               segment=8)                                         # aks


def _camurluk(s, z, yaricap=0.31, renk=TURUNCU):
    """Tekerlegin yayini izleyen kavisli camurluk. Duz bir kutu olarak
    konulunca tekerlegin uzerinde duran bir tahta gibi duruyordu.

    Camurluk catal ayagina baglidir, ayak da aksi tasir: bu yuzden tekerlekle
    birlikte durur, suspansiyon cokmesiyle asagi inmez."""
    # Ilk denemede R1 = yaricap + 0.085 ve yay -0.35..1.75 idi: camurluk
    # tekerlekten kopuk, kalin bir kemer gibi duruyordu.
    R0, R1 = yaricap + 0.020, yaricap + 0.042
    A0, A1, N = -0.10, 1.45, 10                # radyan: on-alttan arka-uste
    def p(a, r, x):
        return [x, yaricap + r * math.sin(a), z + r * math.cos(a)]
    for i in range(N):
        a0 = A0 + (A1 - A0) * i / N
        a1 = A0 + (A1 - A0) * (i + 1) / N
        s.yuzey([p(a0, R1, -0.074), p(a0, R1, 0.074),
                 p(a1, R1, 0.074), p(a1, R1, -0.074)], renk)       # ust yuz
        for yan in (-1, 1):                                        # yan etek
            s.yuzey([p(a0, R1, yan * 0.074), p(a0, R0, yan * 0.074),
                     p(a1, R0, yan * 0.074), p(a1, R1, yan * 0.074)],
                    tuple(int(k * 0.80) for k in renk))


# ---------------------------------------------------------------------------
#  KASK YAZISI  (marka: AAE)
# ---------------------------------------------------------------------------
# Her harf, birim kutuda (0..1 genislik, 0..1 yukseklik) cizgi parcalarindan
# kurulur. Motor dokuyu desteklemiyor, yazi da kalin dortgenlerle ciziliyor.
_HARF = {
    "A": [((0.50, 1.00), (0.06, 0.00)), ((0.50, 1.00), (0.94, 0.00)),
          ((0.22, 0.38), (0.78, 0.38))],
    "E": [((0.10, 1.00), (0.10, 0.00)), ((0.06, 1.00), (0.92, 1.00)),
          ((0.06, 0.52), (0.74, 0.52)), ((0.06, 0.00), (0.92, 0.00))],
}


def _kask_sar(merkez, yaricap, bakis, yukari, pay=0.015):
    """Kaskin uzerine oturan yerel 2B duzlem: (u, v) -> 3B nokta dondurur.
    Hem yazi hem bayrak bunu kullanir."""
    # Duzleme BAKAN gozun sagi: cross(bakis, yukari). Ters sirada yazilinca
    # metin aynalaniyor ve "AAE" ekranda "EAA" olarak okunuyordu.
    bakis = birim(np.asarray(bakis, dtype=float))
    sag = birim(np.cross(bakis, np.asarray(yukari, dtype=float)))
    ust = np.cross(sag, bakis)
    merkez = np.asarray(merkez, dtype=float)

    def nokta(u, v):
        """Duz duzlem yerine kabugun UZERINE sarar. Duz birakilinca cizimin
        kenarlari kaskin siluetinden tasip lekeler biraktiriyordu."""
        if yaricap <= 0.0:
            return list(merkez + bakis * pay + sag * u + ust * v)
        # Pay belirgin: ressam algoritmasi yuzleri derinlige gore siraliyor,
        # kucuk pay verilince komsu kabuk yuzleri cizimin uzerine biniyordu.
        d = birim(bakis * yaricap + sag * u + ust * v)
        return list(merkez + d * (yaricap + pay))

    return nokta


def _cember(merkez, yaricap, aci0, aci1, adim=26):
    """Yay uzerinde 2B nokta listesi."""
    return [(merkez[0] + yaricap * math.cos(a), merkez[1] + yaricap * math.sin(a))
            for a in np.linspace(aci0, aci1, adim)]


def _kask_bayrak(s, merkez, yaricap, bakis, yukari, yuk=0.050, pay=0.014):
    """Turk bayragi: kirmizi zemin + ay + bes koseli yildiz.

    Hilal iki cemberin farki; motorda boolean yok, bu yuzden kesisim
    noktalarindan gecen tek bir icbukey cokgen olarak kuruluyor."""
    KIRMIZI_B, BEYAZ = (227, 10, 23), (248, 248, 246)
    gen = yuk * 1.5
    zemin = _kask_sar(merkez, yaricap, bakis, yukari, pay)
    uzeri = _kask_sar(merkez, yaricap, bakis, yukari, pay + 0.005)

    s.yuzey([zemin(u, v) for u, v in ((-gen / 2, -yuk / 2), (gen / 2, -yuk / 2),
                                      (gen / 2, yuk / 2), (-gen / 2, yuk / 2))],
            KIRMIZI_B, katman=3)

    # --- hilal: dis cember Ro, ic cember Ri, merkezleri d kadar ayrik ------
    Ro, Ri, d = 0.26 * yuk, 0.215 * yuk, 0.075 * yuk
    Co = (-0.16 * gen, 0.0)
    Ci = (Co[0] + d, 0.0)
    x = (d * d + Ro * Ro - Ri * Ri) / (2 * d)          # kesisim, Co merkezli
    y = math.sqrt(max(0.0, Ro * Ro - x * x))
    t_dis = math.atan2(y, x)
    t_ic = math.atan2(y, x - d)
    hilal = _cember(Co, Ro, t_dis, 2 * math.pi - t_dis) \
        + _cember(Ci, Ri, 2 * math.pi - t_ic, t_ic)
    s.yuzey([uzeri(u, v) for u, v in hilal], BEYAZ, katman=3)

    # --- yildiz: bir ucu sancak tarafina (saga) bakar ----------------------
    Ry, Ciz = 0.115 * yuk, (0.02 * gen, 0.0)
    yildiz = []
    for i in range(10):
        r = Ry if i % 2 == 0 else Ry * 0.42
        a = i * math.pi / 5
        yildiz.append((Ciz[0] + r * math.cos(a), Ciz[1] + r * math.sin(a)))
    s.yuzey([uzeri(u, v) for u, v in yildiz], BEYAZ, katman=3)


def _kask_yazi(s, merkez, yaricap, bakis, yukari, metin="AAE",
               yuk=0.066, kalin=0.012, renk=(24, 28, 36)):
    """Kaska tegetlik bir duzlemde metni yazar. Harfler kucuk oldugu icin
    duzlem yaklasimi kavis bozulmasi yaratmiyor."""
    nokta = _kask_sar(merkez, yaricap, bakis, yukari)
    harf_g, bosluk = yuk * 0.74, yuk * 0.22
    genislik = len(metin) * harf_g + (len(metin) - 1) * bosluk
    x = -genislik / 2.0
    for ch in metin:
        for (ax, ay), (bx, by) in _HARF[ch]:
            a = np.array([x + ax * harf_g, (ay - 0.5) * yuk])
            b = np.array([x + bx * harf_g, (by - 0.5) * yuk])
            yon = b - a
            boy = float(np.hypot(*yon))
            if boy < 1e-9:
                continue
            yon /= boy
            dik = np.array([-yon[1], yon[0]]) * (kalin / 2.0)
            kose = (a - dik, a + dik, b + dik, b - dik)
            s.yuzey([nokta(u[0], u[1]) for u in kose], renk, katman=3)
        x += harf_g + bosluk


# Gercek kask olculeri. Kafa kaliplari "ara oval" (en yaygin), "uzun oval" ve
# "yuvarlak oval"; ara oval onden arkaya yanlardan uzundur - kure degil yumurta.
# Kapali kaskin arkadan gorunusunde dort sey okunur: yukari dogru daralan
# kabuk, tepeye yakin duran spoiler, onun altinda egzoz delikleri ve en altta
# ense rulosu. Onde cene bari one tasar; kure bunlarin hicbirini vermiyordu.
# Arkadan bakista kask daireden daha dar ve uzundur; esit yarıcap verince
# top gibi duruyordu.
KASK_R = (0.131, 0.159, 0.163)          # (yan, yukseklik, on-arka)
KASK_KOYU, KASK_METAL = (38, 41, 47), (62, 66, 74)
VIZ_A, VIZ_T0, VIZ_T1 = 1.20, -0.32, 0.21     # vizor acikligi


def _kask_olcu(t, a):
    """Cene bari one tasar, agiz hizasinda kabuk yanlardan hafif daralir."""
    rx, ry, rz = KASK_R
    on = max(0.0, math.cos(a)) ** 1.5
    alt = min(1.0, max(0.0, (VIZ_T0 + 0.14 - t) / 0.80))
    return (rx * (1.0 - 0.10 * alt * on), ry, rz * (1.0 + 0.36 * alt * on))


def _kask_p(merkez, t, a, pay=1.0):
    r = _kask_olcu(t, a)
    return [merkez[0] + math.cos(t) * math.sin(a) * r[0] * pay,
            merkez[1] + math.sin(t) * r[1] * pay,
            merkez[2] + math.cos(t) * math.cos(a) * r[2] * pay]


def _kask_alt(a):
    """Kabugun alt kenari: onde cene barina iner, yanlarda kulagi orter,
    arkada ense hareket edebilsin diye yukari kivrilir."""
    return -0.80 - 0.26 * math.cos(a)


def _kask_yama(s, merkez, t0, t1, a0, a1, renk, pay=1.0, na=4, nt=3):
    """Kabuga oturan dikdortgen yama (havalandirma agzi, vizor, cerceve)."""
    for j in range(na):
        aa0 = a0 + (a1 - a0) * j / na
        aa1 = a0 + (a1 - a0) * (j + 1) / na
        for i in range(nt):
            tt0 = t0 + (t1 - t0) * i / nt
            tt1 = t0 + (t1 - t0) * (i + 1) / nt
            c = renk(i / max(1, nt - 1)) if callable(renk) else renk
            s.yuzey([_kask_p(merkez, tt0, aa0, pay), _kask_p(merkez, tt0, aa1, pay),
                     _kask_p(merkez, tt1, aa1, pay), _kask_p(merkez, tt1, aa0, pay)], c)


def _kask(s, merkez, kabuk=KREM, aksan=TURUNCU):
    """Kapali (full face) kask."""
    merkez = np.asarray(merkez, dtype=float)
    NA, NT = 28, 9

    for j in range(NA):                                   # --- kabuk ---
        a0, a1 = 2 * math.pi * j / NA, 2 * math.pi * (j + 1) / NA
        b0, b1 = _kask_alt(a0), _kask_alt(a1)
        for i in range(NT):
            u0, u1 = i / NT, (i + 1) / NT
            s.yuzey([_kask_p(merkez, b0 + (math.pi / 2 - b0) * u0, a0),
                     _kask_p(merkez, b1 + (math.pi / 2 - b1) * u0, a1),
                     _kask_p(merkez, b1 + (math.pi / 2 - b1) * u1, a1),
                     _kask_p(merkez, b0 + (math.pi / 2 - b0) * u1, a0)], kabuk)

    for j in range(NA):                                   # --- ense rulosu ---
        a0, a1 = 2 * math.pi * j / NA, 2 * math.pi * (j + 1) / NA
        b0, b1 = _kask_alt(a0), _kask_alt(a1)
        s.yuzey([_kask_p(merkez, b0, a0), _kask_p(merkez, b1, a1),
                 _kask_p(merkez, b1 - 0.13, a1, 0.90),
                 _kask_p(merkez, b0 - 0.13, a0, 0.90)], KASK_KOYU)

    # --- vizor: koyu cerceve + icine oturan camlar (ustte gok yansimasi) ---
    _kask_yama(s, merkez, VIZ_T0 - 0.05, VIZ_T1 + 0.05, -VIZ_A - 0.05, VIZ_A + 0.05,
               KASK_KOYU, pay=1.004, na=14, nt=2)
    _kask_yama(s, merkez, VIZ_T0, VIZ_T1, -VIZ_A, VIZ_A,
               lambda u: tuple(min(255, int(v * (0.78 + 1.25 * u * u)))
                               for v in (47, 59, 77)), pay=1.016, na=14, nt=5)

    # --- tepe seridi: on-arka, kutupta genisleyerek tam kapanir ------------
    # Sabit azimut genisligi verilince serit kutupta sivri bir uca donusuyordu.
    def _da(t):
        return math.asin(min(1.0, 0.032 / max(0.012, _kask_olcu(t, 0.0)[0] * math.cos(t))))

    for sektor, t_bas in ((0.0, VIZ_T1 + 0.09), (math.pi, -0.10)):
        for i in range(8):
            u0 = t_bas + (math.pi / 2 - t_bas) * i / 8
            u1 = t_bas + (math.pi / 2 - t_bas) * (i + 1) / 8
            d0, d1 = _da(u0), _da(u1)
            for j in range(4):
                a00 = sektor - d0 + 2 * d0 * j / 4
                a01 = sektor - d0 + 2 * d0 * (j + 1) / 4
                a10 = sektor - d1 + 2 * d1 * j / 4
                a11 = sektor - d1 + 2 * d1 * (j + 1) / 4
                s.yuzey([_kask_p(merkez, u0, a00, 1.006),
                         _kask_p(merkez, u0, a01, 1.006),
                         _kask_p(merkez, u1, a11, 1.006),
                         _kask_p(merkez, u1, a10, 1.006)], aksan)

    # --- arka spoiler: ortada kalinlasip kenarlarda kabuga karisan ordek
    #     kuyrugu. Kutu olarak konunca arkadan "T" gibi cikinti yapiyordu.
    SP, ST0, ST1 = 0.50, -0.02, 0.30
    def _sp(a):
        return 1.0 + 0.085 * math.cos((a - math.pi) / SP * (math.pi / 2))
    for j in range(10):
        a0 = math.pi - SP + 2 * SP * j / 10
        a1 = math.pi - SP + 2 * SP * (j + 1) / 10
        p0, p1 = _sp(a0), _sp(a1)
        for i in range(3):
            t0 = ST0 + (ST1 - ST0) * i / 3
            t1 = ST0 + (ST1 - ST0) * (i + 1) / 3
            s.yuzey([_kask_p(merkez, t0, a0, p0), _kask_p(merkez, t0, a1, p1),
                     _kask_p(merkez, t1, a1, p1), _kask_p(merkez, t1, a0, p0)], kabuk)
        s.yuzey([_kask_p(merkez, ST0, a0, p0), _kask_p(merkez, ST0, a1, p1),
                 _kask_p(merkez, ST0 - 0.13, a1), _kask_p(merkez, ST0 - 0.13, a0)],
                KASK_KOYU)

    # --- havalandirma agizlari: kabuga gomulu koyu yamalar ------------------
    _kask_yama(s, merkez, -0.46, -0.30, -0.26, 0.26, KASK_KOYU, 1.004, na=5, nt=2)
    for yan in (-1, 1):                                   # arka egzozlar
        _kask_yama(s, merkez, -0.17, -0.03, yan * (math.pi - 0.52),
                   yan * (math.pi - 0.26), KASK_KOYU, 1.004, na=3, nt=2)
    for yan in (-1, 1):                                   # tepe girisleri
        _kask_yama(s, merkez, 0.52, 0.80, yan * 0.16, yan * 0.42,
                   KASK_KOYU, 1.004, na=3, nt=2)
    for yan in (-1, 1):                                   # vizor mentesesi
        s.kutu(merkez + [yan * 0.126, -0.034, 0.056], [0.016, 0.040, 0.042],
               KASK_METAL)

    _kask_yazi(s, merkez, 0.158, [0, -0.46, -1], [0, 1, 0], yuk=0.042)
    for yan in (-1, 1):
        _kask_yazi(s, merkez, 0.140, [yan, 0.30, -0.42], [0, 1, 0], yuk=0.036)
        # Bayrak sakakta: onde vizor cercevesi, arkada AAE var, arasi bos.
        _kask_bayrak(s, merkez, 0.140, [yan, 0.45, 0.25], [0, 1, 0], yuk=0.046)



def motosiklet(fren, tekerlek_aci=0.0, direksiyon=0.0, surucu=True):
    """AAE'nin KENDI motoru: Blender'da kurulup 14 Kas'ta onaylanan adventure
    model (assets/adv_motor/). Asagidaki _motosiklet_yaklasik() o model elime
    ulasmadan once elle kurulmus yaklasiktir; artik hicbir sahne kullanmiyor,
    sadece referans icin duruyor."""
    return adv_motor.motosiklet(fren, tekerlek_aci, direksiyon, surucu)


def _motosiklet_yaklasik(fren, tekerlek_aci=0.0, direksiyon=0.0, surucu=True):
    """fren 0-1: catal cokmesi + surucunun one yuklenmesi."""
    s = Sahne()
    cokme = 0.085 * fren
    # ADVENTURE olculer: aks arasi uzun, ON TEKER BUYUK (19-21 inc), uzun
    # suspansiyon yuzunden yuksek durus. Onceki olculer naked motosiklete
    # aitti ve AAE'nin adventure motoruna benzemiyordu.
    arka_z, on_z = -0.76, 0.80
    ON_R, ARKA_R = 0.385, 0.330

    # --- sasi / motor -----------------------------------------------------
    s.kutu([0.095, 0.44, arka_z + 0.36], [0.05, 0.10, 0.86], (62, 72, 84))      # salincak
    s.kutu([-0.095, 0.44, arka_z + 0.36], [0.05, 0.10, 0.86], (62, 72, 84))
    s.silindir([0.0, 0.48, -0.56], [0.0, 0.98, -0.26], 0.045, (190, 70, 60))     # amortisor
    s.silindir([0.11, 0.33, arka_z], [0.11, 0.33, arka_z], 0.12, (60, 60, 64))   # disli
    for yan in (0.105, -0.105):                                                  # zincir
        s.kutu([yan, 0.40, arka_z + 0.36], [0.02, 0.025, 0.78], (96, 100, 104))
    # Govde parcalari pahli: duz kutularin dik koseleri motosikleti oyuncak
    # gibi gosteriyordu. Depo one dogru incelir, kuyruk arkaya dogru daralir.
    # Blok daha dar ve kisa: eskisi govdenin ortasinda kalin bir levha
    # gibi duruyordu, sasi hic gorunmuyordu.
    _pahli(s, [0, 0.66, -0.02], [0.27, 0.40, 0.50], (72, 82, 94),
           on_olcek=0.86, arka_olcek=0.92)                                       # motor
    _pahli(s, [0, 0.72, 0.26], [0.30, 0.34, 0.10], (108, 116, 124), pah=0.20)    # radyator
    _pahli(s, [0, 0.42, 0.02], [0.30, 0.14, 0.46], (58, 64, 72),
           on_olcek=0.82, arka_olcek=0.88)                                       # karter
    for yan in (-1, 1):                                                          # koruma demiri
        s.silindir([yan * 0.17, 0.80, 0.30], [yan * 0.26, 0.52, 0.12], 0.022, (190, 70, 60))
        s.silindir([yan * 0.26, 0.52, 0.12], [yan * 0.22, 0.38, -0.20], 0.022, (190, 70, 60))
    # Depo iki parcali: ust kabuk genis, alt etek dizlerin degdigi yerde dar.
    _pahli(s, [0, 0.99, 0.12], [0.31, 0.21, 0.70], TURUNCU,
           pah=0.34, on_olcek=0.78)                                              # depo
    _pahli(s, [0, 0.84, 0.16], [0.22, 0.14, 0.54], (228, 112, 68),
           pah=0.30, on_olcek=0.84)                                              # depo etegi
    _pahli(s, [0, 1.08, 0.10], [0.21, 0.05, 0.52], (255, 142, 96),
           pah=0.40, on_olcek=0.76)                                              # depo ustu
    _pahli(s, [0, 0.95, -0.46], [0.25, 0.09, 0.56], (28, 28, 30),
           pah=0.36, on_olcek=0.84, arka_olcek=0.92)                             # sele
    _pahli(s, [0, 1.00, -0.80], [0.22, 0.13, 0.32], (28, 28, 30),
           pah=0.32, arka_olcek=0.68)                                            # kuyruk
    # Bagaj tasiyici: adventure motorun ikinci isareti.
    for yan in (-1, 1):
        s.silindir([yan * 0.17, 1.06, -0.62], [yan * 0.17, 1.06, -0.96], 0.016, KROM)
    s.silindir([-0.17, 1.06, -0.96], [0.17, 1.06, -0.96], 0.016, KROM)
    s.kutu([0, 0.89, -0.91], [0.15, 0.07, 0.05], KIRMIZI)                        # stop
    s.kutu([0, 0.74, -0.95], [0.16, 0.11, 0.02], (222, 222, 216))                # plaka
    # Egzoz arka tekerlegin YANINDAN gecer. Onceki guzergah tekerlek duzlemine
    # cok yakindi (x~0.17) ve aks hizasindaydi; lastige saplanmis gibi duruyordu.
    s.silindir([0.10, 0.40, 0.02], [0.19, 0.46, -0.30], 0.032, (150, 158, 164))  # egzoz borusu
    s.silindir([0.19, 0.46, -0.30], [0.26, 0.58, -0.58], 0.034, (150, 158, 164))
    # Susturucu 0.065 yaricaptaydi ve top gibi duruyordu.
    s.silindir([0.25, 0.56, -0.58], [0.27, 0.60, -0.98], 0.048,
               (124, 132, 140))                                                 # susturucu
    s.silindir([0.27, 0.60, -0.98], [0.275, 0.60, -1.01], 0.040, (40, 40, 44))   # cikis

    # --- on takim (direksiyonla birlikte doner) ---------------------------
    # Kontra dersi icin on takim AYRI bir sahnede kurulur: catal, teker,
    # camurluk, far, cam, gosterge, gidon ve aynalar birlikte donmeli.
    onk = Sahne()
    ucgen_y = 1.09 - cokme
    # Catal tek silindirdi, duz bir cubuk gibi duruyordu. Gercek catal iki
    # kademeli: ustte ince ic boru, altta kalin ayak, arasinda toz kecesi.
    for yan in (-1, 1):
        ust = np.array([yan * 0.095, ucgen_y, on_z - 0.11])
        alt = np.array([yan * 0.105, ON_R, on_z])
        orta = alt + (ust - alt) * 0.46
        onk.silindir(list(orta), list(ust), 0.030, KROM)               # ic boru
        onk.silindir(list(alt), list(orta + (ust - alt) * 0.04), 0.042,
                     (52, 56, 64))                                     # ayak
        onk.silindir(list(orta), list(orta + (ust - alt) * 0.05), 0.047,
                     (28, 30, 34))                                     # toz kecesi
        onk.kutu(list(alt + np.array([yan * 0.022, 0.085, -0.055])),
                 [0.045, 0.13, 0.10], (64, 70, 80))                    # kaliper kulagi
    onk.kutu([0, ucgen_y + 0.03, on_z - 0.13], [0.24, 0.08, 0.13], (62, 72, 84))   # ucgen
    onk.kutu([0, ucgen_y + 0.12, on_z - 0.22], [0.17, 0.09, 0.05], (24, 26, 30),
           R=donus([1, 0, 0], 0.5))                                              # gosterge govdesi
    onk.kutu([0, ucgen_y + 0.133, on_z - 0.195], [0.14, 0.06, 0.015], (30, 150, 180),
           R=donus([1, 0, 0], 0.5))                                              # ekran
    _camurluk(onk, on_z, yaricap=ON_R)                                           # camurluk
    # GAGA: adventure motorun en belirgin isareti, one uzanan burun. Once
    # elle yay kurulmaya calisildi ve ters yone bakan bozuk bir kanat cikti;
    # one dogru daralan pahli bir takoz hem dogru hem temiz duruyor.
    _pahli(onk, [0, 0.80 - cokme, on_z + 0.32], [0.27, 0.10, 0.52], TURUNCU,
           pah=0.42, on_olcek=0.52, arka_olcek=1.0,
           R=donus([1, 0, 0], -0.22))
    onk.kutu([0, 0.98 - cokme, on_z + 0.12], [0.26, 0.24, 0.14], (46, 50, 56))    # far govdesi
    onk.kutu([0, 0.98 - cokme, on_z + 0.195], [0.22, 0.19, 0.02], KREM)           # far cami
    onk.kutu([0, 1.09 - cokme, on_z + 0.02], [0.19, 0.10, 0.03], (146, 176, 196),
           R=donus([1, 0, 0], 0.45))                                             # on cam
    # Gidon: daha UZUN ve disa dogru — kask kamerasindan gorulebilsin
    gid_y, gid_z = 1.22 - cokme, on_z - 0.20
    onk.silindir([-0.42, gid_y, gid_z], [0.42, gid_y, gid_z], 0.022, KROM)
    for yan in (-1, 1):
        onk.silindir([yan * 0.26, gid_y, gid_z], [yan * 0.42, gid_y, gid_z + 0.03],
                   0.032, (32, 32, 34))                                          # tutamak
        onk.kutu([yan * 0.455, gid_y, gid_z + 0.03], [0.05, 0.05, 0.05], KROM)     # agirlik
        onk.kutu([yan * 0.385, gid_y + 0.05, gid_z + 0.13], [0.04, 0.20, 0.27],
                 TURUNCU, R=donus([0, 0, 1], yan * 0.26))                          # el korumasi
        onk.silindir([yan * 0.30, gid_y, gid_z + 0.02],
                   [yan * 0.40, gid_y - 0.01, gid_z + 0.14], 0.012, (190, 190, 190))
        onk.silindir([yan * 0.34, gid_y + 0.02, gid_z],                             # ayna kolu
                   [yan * 0.46, gid_y + 0.30, gid_z - 0.02], 0.016, (40, 40, 44))
        onk.kutu([yan * 0.47, gid_y + 0.33, gid_z - 0.02], [0.05, 0.13, 0.17],
               (70, 86, 104), R=donus([0, 1, 0], yan * 0.35))                    # ayna

    # On kontrol dersinde motosiklet surucusuz cizilir: kontrol
    # motordan inmis halde yapilir.
    kask_n = np.array([0.0, 1.0, 0.0])
    if surucu:
        # --- surucu -----------------------------------------------------------
        # Sasi adventure olculerine yukselince surucu eski yukseklikte kaldi
        # ve selenin icinde duruyordu: kalca, omuz ve bacaklar sele/basamak
        # hizasina tasindi. Kollar zaten gidonun degiskenine bagli.
        one = 0.12 * fren
        omuz_y, omuz_z = 1.63 - 0.10 * fren, -0.14 + one
        kalca_n = np.array([0.0, 1.15, -0.44])
        omuz_n = np.array([0.0, omuz_y, omuz_z])
        s.kure(kalca_n, 0.19, MONT, dilim=12, halka=7)
        s.silindir(kalca_n, omuz_n, 0.185, MONT, segment=14)
        s.kure(omuz_n, 0.19, MONT, dilim=12, halka=7)
        for yan in (-1, 1):
            s.silindir([yan * 0.19, omuz_y, omuz_z], [yan * 0.30, gid_y + 0.03, gid_z],
                       0.055, MONT)                                                  # kol
            s.kure([yan * 0.32, gid_y + 0.02, gid_z + 0.01], 0.055, (34, 34, 36))    # eldiven
            s.silindir([yan * 0.17, 1.11, -0.38], [yan * 0.26, 0.76, 0.08], 0.075, MONT)
            s.silindir([yan * 0.26, 0.76, 0.08], [yan * 0.24, 0.50, -0.04], 0.065, MONT)
            s.kutu([yan * 0.24, 0.44, 0.00], [0.10, 0.09, 0.26], (26, 26, 28))       # bot
            s.kutu([yan * 0.215, 0.39, 0.00], [0.09, 0.03, 0.14], KROM)              # basamak
        boyun = omuz_n + np.array([0.0, 0.13, 0.05])
        s.silindir(omuz_n, boyun, 0.085, (70, 80, 92), segment=10)
        kask_n = np.array([0.0, omuz_y + 0.27, omuz_z + 0.07])
        _kask(s, kask_n)

    _tekerlek(s, arka_z, tekerlek_aci, yaricap=ARKA_R, on=False)
    _tekerlek(onk, on_z, tekerlek_aci, yaricap=ON_R, on=True)

    # Direksiyon ekseni ucgen klempten gecer; kucuk acilarda Y ekseni etrafinda
    # dondurmek yeterli dogrulukta.
    if abs(direksiyon) > 1e-4:
        eksen = np.array([0.0, 0.0, on_z - 0.13])
        R = donus([0, 1, 0], direksiyon)
        s.ekle(onk, R=R, t=eksen - R @ eksen)
    else:
        s.ekle(onk)
    return s, cokme, kask_n


def _fren_kamera(t, fren, kask_n, yat, pivot):
    """kamera modu: yan (3/4) | kask (kask kamerasi) | degisken (donusumlu)."""
    mod = KAMERA_MODU
    if mod == "degisken":
        mod = "kask" if int(max(0.0, t - 4.0) // 7.5) % 2 == 1 else "yan"
    if mod == "kask":
        # Gercek kask kamerasi gibi: biraz asagi bakar, genis acilidir. Daha
        # dar aci ve yatay bakisla gidon kadrajin disinda kaliyordu.
        kask_d = yat @ kask_n + (pivot - yat @ pivot) + np.array([FREN_SERIT, 0.0, 0.0])
        goz = kask_d + np.array([0.0, 0.05, 0.06])
        ileri = yat @ np.array([0.0, -0.28, 1.0])
        return Kamera(goz, goz + ileri * 12.0, G, Y, fov=76), mod
    # Motosiklet sag seritte (x = FREN_SERIT); kamera da onunla kayar, yoksa
    # motosiklet kadrajin disinda kaliyor.
    return Kamera([FREN_SERIT + 2.72 + 0.18 * math.sin(t * 0.21),
                   1.94 + 0.08 * math.sin(t * 0.13),
                   -3.45 + 0.24 * math.cos(t * 0.17)],
                  [FREN_SERIT + 0.02, 0.78, 0.10], G, Y, fov=53), mod


def kare_fren3b(t):
    hiz, fren = s2.fren_evre(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _yol_s, _tek_aci
    _yol_s = (globals().get("_yol_s", 0.0) + hiz * 0.62) % 8.0
    _tek_aci = (globals().get("_tek_aci", 0.0) + hiz * 0.45) % (2 * math.pi)

    z = -30.0
    while z < 150:
        z2 = z + 6.0
        s.yuzey([[-60, 0, z], [60, 0, z], [60, 0, z2], [-60, 0, z2]], cim, katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, 0.02, z], [yan * 3.86, 0.02, z],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-3, 22):
        z = i * 8.0 - _yol_s
        s.yuzey([[-0.11, 0.02, z], [0.11, 0.02, z], [0.11, 0.02, z + 3.6],
                 [-0.11, 0.02, z + 3.6]], (210, 210, 205), katman=2)
    for i in range(-2, 16):
        z = i * 11.0 - _yol_s * 0.92
        for yan in (-1, 1):
            h = 5 + ((i * 7 + (yan + 1) * 3) % 9) * 1.7
            s.kutu([yan * (7.5 + (i % 3) * 1.6), h / 2, z + 4], [5.0, h, 6.5],
                   (26, 32, 42) if not GUNDUZ else (86, 96, 112), katman=3)

    model, _, kask_n = motosiklet(fren, _tek_aci)
    yat = donus([1, 0, 0], 0.085 * fren)
    pivot = np.array([0, 0.31, 0.70])
    s.ekle(model, R=yat,
           t=pivot - yat @ pivot + np.array([FREN_SERIT, 0.0, 0.0]))

    kamera, mod = _fren_kamera(t, fren, kask_n, yat, pivot)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler ---------------------------------------------------
    on_yuk = 0.5 + 0.32 * fren
    for i, (etiket, deger, renk) in enumerate(
            (("ÖN", on_yuk, TURUNCU), ("ARKA", 1 - on_yuk, MAVI))):
        x0 = 72 + i * 190
        yuk = int(290 * deger)
        d.rounded_rectangle([x0, 470, x0 + 118, 760], 8, fill=(255, 255, 255, 20))
        d.rounded_rectangle([x0, 760 - yuk, x0 + 118, 760], 8, fill=renk)
        s2.yazi(d, (x0 + 59, 772), etiket, 34, KREM, ortala=True)
        s2.yazi(d, (x0 + 59, 812), f"%{int(deger * 100)}", 42, renk, ortala=True)
    s2.yazi(d, (72, 418), "AĞIRLIK", 30, (150, 155, 162))
    d.rounded_rectangle([G - 320, 470, G - 72, 612], 18, fill=(0, 0, 0, 160),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 196, 482), f"{int(hiz * 52)}", 82,
            KREM if hiz > 0.02 else YESIL, ortala=True)
    s2.yazi(d, (G - 196, 572), "km/h", 28, (150, 155, 160), ortala=True)
    if mod == "kask":
        s2.yazi(d, (G - 320, 636), "KASK KAMERASI", 26, TURUNCU)
    return im



# ---------------------------------------------------------------------------
#  ISLAK ZEMIN  (yagmurda surus)
# ---------------------------------------------------------------------------
# Kaynaklar: Pirelli ve Honda HART yagmur rehberleri, RideApart, Ontario MTO
# motosiklet el kitabi. Tutunma kaybi icin kaynaklar %30 ile %50 arasinda
# ayrisiyor, bu yuzden sahne SAYI vermez: kuru ve islak fren mesafesini
# goreli olarak karsilastirir. Uzerinde hepsi hemfikir.
ISLAK_DONGU = 13.0


def _islak_palet():
    """Islak asfalt koyu ve yansiticidir, gok kursuni."""
    # Yagmurlu gunduz: kursuni ama okunur. Daha koyu degerlerde sahne gece
    # gibi duruyordu.
    return (152, 160, 170), (76, 98, 72), (78, 82, 90)


def _yagmur(d, t, adet=150):
    """Egik yagmur cizgileri. Her damla kendi hizinda duser."""
    rng = np.random.default_rng(17)
    for x0, y0, h in rng.random((adet, 3)):
        x = (x0 * (G + 220) - 110 + t * 70) % (G + 220) - 110
        y = (y0 * Y + t * (820 + h * 760)) % Y
        uz = 40 + h * 54
        d.line([(x, y), (x - 10, y + uz)], fill=(208, 222, 238, 64), width=2)


def _sprey(d, kamera, konum, guc):
    """Arka tekerin savurdugu su. Kameraya gore ekrana yansitilir."""
    if guc <= 0.02:
        return
    rng = np.random.default_rng(29)
    for dx, dy, dz, bb in rng.random((22, 4)):
        p = np.array([[konum[0] + (dx - 0.5) * 0.5,
                       0.05 + dy * 0.55 * guc,
                       konum[2] - 0.5 - dz * 2.2 * guc]])
        kn = kamera.kameraya(p)
        if kn[0, 2] <= 0.3:
            continue
        ex, ey = kamera.ekrana(kn)[0]
        r = (3 + bb * 7) * guc
        d.ellipse([ex - r, ey - r, ex + r, ey + r],
                  fill=(200, 212, 226, int(70 * guc)))


def kare_islak3b(t):
    """Islak zeminde fren: ayni hiz, cok daha uzun mesafe."""
    hiz, fren = s2.fren_evre(t)
    gok, cim, asfalt = _islak_palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _islak_s, _islak_tek
    _islak_s = (globals().get("_islak_s", 0.0) + hiz * 0.62) % 8.0
    _islak_tek = (globals().get("_islak_tek", 0.0) + hiz * 0.45) % (2 * math.pi)

    z = -30.0
    while z < 150:
        z2 = z + 6.0
        s.yuzey([[-60, 0, z], [60, 0, z], [60, 0, z2], [-60, 0, z2]], cim, katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        # Islak asfalt gogu yansitir: tekerlek izleri disinda parlak seritler.
        for x0, x1 in ((-3.9, -2.6), (-0.6, 0.6), (2.6, 3.9)):
            s.yuzey([[x0, 0.012, z], [x1, 0.012, z], [x1, 0.012, z2], [x0, 0.012, z2]],
                    (108, 118, 130), katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, 0.02, z], [yan * 3.86, 0.02, z],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (188, 190, 190), katman=2)
        z = z2
    for i in range(-3, 22):                      # kesikli orta cizgi
        z = i * 8.0 - _islak_s
        s.yuzey([[-0.11, 0.02, z], [0.11, 0.02, z], [0.11, 0.02, z + 3.6],
                 [-0.11, 0.02, z + 3.6]], (198, 200, 198), katman=2)

    # --- kaygan yuzeyler: rogar kapagi ve yol boyasi ----------------------
    for i in range(-1, 8):
        zr = i * 26.0 - _islak_s * 0.98
        s.yuzey([[FREN_SERIT - 0.45, 0.025, zr], [FREN_SERIT + 0.45, 0.025, zr],
                 [FREN_SERIT + 0.45, 0.025, zr + 0.9],
                 [FREN_SERIT - 0.45, 0.025, zr + 0.9]], (122, 126, 132), katman=2)
    for i in range(-1, 6):                       # yaya gecidi benzeri boya
        zb = i * 38.0 - _islak_s * 0.98 + 14.0
        for k in range(4):
            s.yuzey([[-3.6 + k * 2.0, 0.024, zb], [-2.8 + k * 2.0, 0.024, zb],
                     [-2.8 + k * 2.0, 0.024, zb + 2.6],
                     [-3.6 + k * 2.0, 0.024, zb + 2.6]], (216, 218, 214), katman=2)

    # Bina kutleleri yoldan uzakta ve alcak: genis kamerada yakin ve yuksek
    # birakilinca kadrajin onune gecip motosikleti kapatiyorlardi.
    for i in range(-2, 18):
        z = i * 13.0 - _islak_s * 0.92
        for yan in (-1, 1):
            h = 3.4 + ((i * 7 + (yan + 1) * 3) % 9) * 1.1
            s.kutu([yan * (13.5 + (i % 3) * 2.6), h / 2, z + 4], [4.4, h, 5.4],
                   (92, 100, 114), katman=3)

    model, _, kask_n = motosiklet(fren, _islak_tek)
    yat = donus([1, 0, 0], 0.085 * fren)
    pivot = np.array([0, 0.31, 0.70])
    s.ekle(model, R=yat,
           t=pivot - yat @ pivot + np.array([FREN_SERIT, 0.0, 0.0]))

    # Fren sahnesinin kamerasi cok yakin: islak derste ileriyi, yani fren
    # mesafesini de gormek gerekiyor. Kask modu aynen korunur.
    if KAMERA_MODU == "kask":
        kamera, mod = _fren_kamera(t, fren, kask_n, yat, pivot)
    else:
        mod = "yan"
        kamera = Kamera([FREN_SERIT + 2.85 + 0.14 * math.sin(t * 0.21),
                         2.48 + 0.07 * math.sin(t * 0.13),
                         -6.1 + 0.20 * math.cos(t * 0.17)],
                        [FREN_SERIT + 0.15, 0.88, 3.1], G, Y, fov=50)
    s.ciz(d, kamera, gok)
    _sprey(d, kamera, np.array([FREN_SERIT, 0.0, 0.0]), hiz)
    _yagmur(d, t)

    # --- 2B gostergeler ----------------------------------------------------
    d.rounded_rectangle([G - 320, 470, G - 72, 612], 18, fill=(0, 0, 0, 170),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 196, 482), f"{int(hiz * 52)}", 82,
            KREM if hiz > 0.02 else YESIL, ortala=True)
    s2.yazi(d, (G - 196, 572), "km/h", 28, (150, 155, 160), ortala=True)

    # Fren mesafesi: kuru ve islak yan yana. Kaynaklar tutunma kaybini %30 ile
    # %50 arasinda verdigi icin sayi yazilmaz, oran gosterilir.
    # Blok saga yaslanir: ortada birakilinca motosikletin uzerine biniyordu.
    x0, yb = 430, 1150
    tam = G - x0 - 70
    s2.yazi(d, (x0, yb - 52), "FREN MESAFESİ", 34, (160, 168, 178))
    for i, (etiket, oran, renk) in enumerate(
            (("KURU", 0.54, YESIL), ("ISLAK", 1.00, KIRMIZI))):
        yy = yb + i * 76
        d.rounded_rectangle([x0, yy, x0 + tam, yy + 46], 10, fill=(255, 255, 255, 18))
        dolu = tam * oran * min(1.0, fren * 1.25 + 0.12)
        d.rounded_rectangle([x0, yy, x0 + dolu, yy + 46], 10, fill=renk)
        s2.yazi(d, (x0 + 14, yy + 6), etiket, 34, (16, 18, 20))
    if mod == "kask":
        s2.yazi(d, (G - 320, 636), "KASK KAMERASI", 26, TURUNCU)
    return im


# ---------------------------------------------------------------------------
#  KOR NOKTA  (SMIDSY: "pardon, seni gormedim")
# ---------------------------------------------------------------------------
# Kaynaklar: Motorcycle Safety CA, Bennetts BikeSocial, Motorcycle.com serit
# konumu rehberi, RideApart, webBikeWorld SMIDSY yazilari.
# Olcut: "surucunun gozlerini aynasinda goremiyorsan muhtemelen kor
# noktadasin." Kor nokta bir aracin YANINDA ve biraz ARKASINDA, komsu
# seritte olusur; kamyon ve SUV'de daha buyuktur.
KOR_DONGU = 14.0
KOR_ARABA_X = -2.0            # araba sol seritte
# Kor nokta kamasi, arabanin kendi cercevesinde (x, z) kose noktalari.
# Arabanin tam arkasi ic aynadan gorunur, o yuzden kama x=0.2'den baslar.
KOR_KAMA = [(0.2, 0.4), (0.2, -3.2), (4.5, -4.4), (4.5, 1.2)]


def kor_evre(t):
    """(bagil_z, durum) dondurur. Bagil z: motorun arabaya gore boyuna yeri."""
    u = (t % KOR_DONGU) / KOR_DONGU
    if u < 0.25:                       # arkadan yaklasir
        z = -12.0 + 7.0 * s2.yumusak(u / 0.25)
    elif u < 0.54:                     # kor noktada oyalanir
        z = -5.0 + 3.5 * s2.yumusak((u - 0.25) / 0.29)
    elif u < 0.72:                     # gecip gider
        z = -1.5 + 7.5 * s2.yumusak((u - 0.54) / 0.18)
    else:                              # onde, aynada net
        z = 6.0 + 7.0 * s2.yumusak((u - 0.72) / 0.28)
    return z, "gorunur" if not _kor_nokta_mi(z) else "kor"


def _kor_nokta_mi(bagil_z, bagil_x=None):
    """Motor kor nokta kamasinin icinde mi? Kamanin x=bagil_x kesitinde
    z araligi dogrusal aradegerlemeyle bulunur."""
    if bagil_x is None:
        bagil_x = FREN_SERIT - KOR_ARABA_X
    (x0, z_on0), (_, z_ar0), (x1, z_ar1), (_, z_on1) = KOR_KAMA
    if not x0 <= bagil_x <= x1:
        return False
    p = (bagil_x - x0) / (x1 - x0)
    return (z_ar0 + (z_ar1 - z_ar0) * p) <= bagil_z <= (z_on0 + (z_on1 - z_on0) * p)


def _araba(s, x, z, renk=(58, 92, 150), yon=1):
    """Basit binek arac: govde, kabin, camlar, tekerlekler, aynalar.

    yon=+1 aracin onu +z'ye bakar (bizden UZAKLASIR), yon=-1 ise -z'ye
    (BIZE DOGRU gelir). Ters cevirmeden kullanilinca bize dogru gelen
    arabanin farlari arkada, stoplari onde kaliyordu."""
    s.kutu([x, 0.62, z], [1.82, 0.74, 4.40], renk)
    s.kutu([x, 1.22, z - 0.25 * yon], [1.66, 0.52, 2.30],
           tuple(int(k * 0.82) for k in renk))
    for dz, boy in ((1.00, 1.58), (-1.45, 1.52)):            # on ve arka cam
        s.kutu([x, 1.24, z + dz * yon], [boy, 0.44, 0.10], (36, 46, 60))
    for yan in (-1, 1):                                      # yan camlar
        s.kutu([x + yan * 0.84, 1.26, z - 0.25 * yon], [0.06, 0.40, 2.10],
               (36, 46, 60))
        s.kutu([x + yan * 1.02, 1.08, z + 0.95 * yon], [0.26, 0.14, 0.12],
               (30, 34, 40))                                 # dis ayna
        for dz in (1.35, -1.45):                             # tekerlekler
            s.kutu([x + yan * 0.86, 0.32, z + dz * yon], [0.22, 0.60, 0.68],
                   (26, 26, 28))
    s.kutu([x, 0.74, z + 2.22 * yon], [1.60, 0.26, 0.10], (236, 236, 228))  # far
    s.kutu([x, 0.78, z - 2.22 * yon], [1.56, 0.24, 0.10], (198, 52, 44))  # stop


def kare_kornokta3b(t):
    """Kusbakisi: motor arabanin kor noktasina girer ve cikar."""
    bagil_z, durum = kor_evre(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _kor_s, _kor_tek
    _kor_s = (globals().get("_kor_s", 0.0) + 0.58) % 8.0
    _kor_tek = (globals().get("_kor_tek", 0.0) + 0.45) % (2 * math.pi)

    # Araba sabit sayilir, yol ve motor ona gore hareket eder.
    araba_z = 0.0
    motor_z = araba_z + bagil_z

    z = motor_z - 40.0
    while z < motor_z + 70:
        z2 = z + 5.0
        s.yuzey([[-90, 0, z], [90, 0, z], [90, 0, z2], [-90, 0, z2]], cim, katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, 0.02, z], [yan * 3.86, 0.02, z],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(int((motor_z - 40) / 8), int((motor_z + 70) / 8) + 1):
        zc = i * 8.0 - _kor_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # --- kor nokta kamasi: yola boyanir, durum rengini alir ---------------
    kama_renk = (226, 59, 46) if durum == "kor" else (46, 204, 113)
    s.yuzey([[KOR_ARABA_X + kx, 0.03, araba_z + kz] for kx, kz in KOR_KAMA],
            kama_renk, isiksiz=True, katman=2)

    _araba(s, KOR_ARABA_X, araba_z)
    model, _, _ = motosiklet(0.0, _kor_tek, 0.0)
    s.ekle(model, t=[FREN_SERIT, 0.0, motor_z])

    # --- kusbakisi takip kamerasi -----------------------------------------
    kamera = Kamera([FREN_SERIT - 1.4, 16.5, motor_z - 12.0],
                    [FREN_SERIT - 1.6, 0.0, motor_z + 2.0], G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler ----------------------------------------------------
    etiket = "KÖR NOKTADA" if durum == "kor" else "AYNADA GÖRÜNÜYOR"
    renk = KIRMIZI if durum == "kor" else YESIL
    f = s2.font(44)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 32, 320, (G + tw) / 2 + 32, 404], 16,
                        fill=(0, 0, 0, 185), outline=renk, width=5)
    s2.yazi(d, (G / 2, 332), etiket, 44, renk, ortala=True)

    # Surucunun aynasi: motor ancak gorunurken ayna icinde belirir. Olcut
    # "gozlerini aynasinda goremiyorsan kor noktadasin" bunun gorsel karsiligi.
    # Panel SAGDA: araba sol seritte, solda birakilinca uzerine biniyordu.
    aw, ah = 300, 182
    ax, ay = G - 72 - aw, 470
    d.rounded_rectangle([ax, ay, ax + aw, ay + ah], 14, fill=(22, 26, 32, 210),
                        outline=(96, 106, 118), width=4)
    s2.yazi(d, (ax + 14, ay + 10), "SÜRÜCÜNÜN AYNASI", 26, (158, 166, 176))
    if durum == "gorunur":
        mx, my = ax + aw / 2, ay + 108
        d.ellipse([mx - 13, my - 42, mx + 13, my - 16], fill=KREM)      # kask
        d.rounded_rectangle([mx - 19, my - 18, mx + 19, my + 26], 8, fill=(108, 122, 140))
        d.rounded_rectangle([mx - 7, my + 22, mx + 7, my + 46], 5, fill=(32, 32, 36))
        s2.yazi(d, (mx, my + 52), "görünüyorsun", 24, YESIL, ortala=True)
    else:
        s2.yazi(d, (ax + aw / 2, ay + 76), "BOŞ", 52, KIRMIZI, ortala=True)
        s2.yazi(d, (ax + aw / 2, ay + 132), "seni göremiyor", 24, KIRMIZI, ortala=True)
    return im


# ---------------------------------------------------------------------------
#  DUSUK HIZDA MANEVRA  (U donusu)
# ---------------------------------------------------------------------------
# Kaynaklar: Team Arizona (motorcycletraining.com) dusuk hiz serisi, Rider
# Magazine (Quinn Redeker arka fren yazisi), Riding in the Zone, Women
# Riders Now. Hepsi ayni uc seyi soyluyor: bas ve gozler cikis noktasinda,
# debriyaj surtunme bolgesinde, arka fren hafif basili - on frene DOKUNMA.
MAN_DONGU = 13.0
MAN_R = 3.4                   # U donusu yaricapi (m) - yol genisligine sigar


def man_evre(t):
    """(konum, sapma, yatis, bakis_noktasi, durum) dondurur."""
    u = (t % MAN_DONGU) / MAN_DONGU
    if u < 0.23:                                   # duz giris
        p = u / 0.23
        konum = np.array([MAN_R, 0.0, -10.0 + 10.0 * s2.yumusak(p)])
        sapma, yatis = 0.0, 0.0
        hedef = np.array([MAN_R, 0.0, konum[2] + 9.0])
        durum = "bak" if p > 0.45 else "giris"
        if durum == "bak":                         # bas once doner
            hedef = np.array([-MAN_R, 0.0, 1.2])
    elif u < 0.69:                                 # U donusu
        p = s2.yumusak((u - 0.23) / 0.46)
        th = math.pi * p
        konum = np.array([MAN_R * math.cos(th), 0.0, MAN_R * math.sin(th)])
        sapma = -th
        yatis = 0.34 * min(1.0, p * 4.0) * min(1.0, (1 - p) * 4.0)
        ileri = min(math.pi, th + 1.25)            # bakis donusun ilerisinde
        hedef = np.array([MAN_R * math.cos(ileri) * 1.25, 0.0,
                          MAN_R * math.sin(ileri) * 1.25 - 1.5])
        durum = "donus"
    else:                                          # duz cikis
        p = s2.yumusak((u - 0.69) / 0.31)
        # Cikis kisa tutulur: 9.5 m gidince hem motosiklet hem bakis halkasi
        # kadrajin altindan cikiyordu.
        konum = np.array([-MAN_R, 0.0, -6.2 * p])
        sapma, yatis = -math.pi, 0.0
        hedef = np.array([-MAN_R, 0.0, max(konum[2] - 6.5, -10.4)])
        durum = "cikis"
    return konum, sapma, yatis, hedef, durum


MAN_DURUM = {
    "giris": ("YAVAŞLA, DEBRİYAJI AYIR", MAVI),
    "bak":   ("ÖNCE BAŞINI ÇEVİR", TURUNCU),
    "donus": ("SÜRTÜNME BÖLGESİ + ARKA FREN", YESIL),
    "cikis": ("BAKIŞ ÇIKIŞTA", MAVI),
}


def _bakis_oku(d, kamera, bas, uc, renk):
    """Yoldaki bakis cizgisi ve ucundaki halka."""
    n = 14
    nokta = np.array([bas + (uc - bas) * (i / n) + np.array([0, 0.05, 0])
                      for i in range(n + 1)])
    kn = kamera.kameraya(nokta)
    if kn[:, 2].min() <= 0.3:
        return
    ek = kamera.ekrana(kn)
    for i in range(0, n, 2):                       # kesikli
        d.line([tuple(ek[i]), tuple(ek[i + 1])], fill=(*renk, 150), width=7)
    ux, uy = ek[-1]
    d.ellipse([ux - 26, uy - 26, ux + 26, uy + 26], outline=(*renk, 235), width=7)


def kare_manevra3b(t):
    """Kusbakisi U donusu: bakis, surtunme bolgesi, arka fren."""
    konum, sapma, yatis, hedef, durum = man_evre(t)
    etiket, renk = MAN_DURUM[durum]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _man_tek
    _man_tek = (globals().get("_man_tek", 0.0) + 0.16) % (2 * math.pi)

    s.yuzey([[-70, 0, -70], [70, 0, -70], [70, 0, 70], [-70, 0, 70]], cim, katman=0)
    z = -26.0
    while z < 26:
        z2 = z + 4.0
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, 0.02, z], [yan * 3.86, 0.02, z],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2

    # --- donus cemberi: manevranin yol genisligine sigdigini gosterir ------
    N = 56
    for i in range(N):
        a0, a1 = math.pi * i / N, math.pi * (i + 1) / N
        for r0, r1 in ((MAN_R - 0.07, MAN_R + 0.07),):
            s.yuzey([[r0 * math.cos(a0), 0.022, r0 * math.sin(a0)],
                     [r1 * math.cos(a0), 0.022, r1 * math.sin(a0)],
                     [r1 * math.cos(a1), 0.022, r1 * math.sin(a1)],
                     [r0 * math.cos(a1), 0.022, r0 * math.sin(a1)]],
                    (156, 164, 174), katman=2)

    model, _, _ = motosiklet(0.0, _man_tek, 0.0)
    R = donus([0, 1, 0], sapma) @ donus([0, 0, 1], yatis)
    s.ekle(model, R=R, t=konum)

    kamera = Kamera([0.0, 19.5, -13.5], [0.0, 0.0, 0.6], G, Y, fov=47)
    s.ciz(d, kamera, gok)
    _bakis_oku(d, kamera, konum + np.array([0, 1.4, 0]),
               hedef + np.array([0, 0.1, 0]), TURUNCU)

    # --- 2B gostergeler ----------------------------------------------------
    f = s2.font(42)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 30, 318, (G + tw) / 2 + 30, 398], 16,
                        fill=(0, 0, 0, 185), outline=renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 42, renk, ortala=True)

    # Uc kumanda: donuste debriyaj surtunme bolgesinde, arka fren hafif,
    # on fren hic. Kaynaklarin uzerinde birlestigi tek sey bu.
    aktif = durum == "donus"
    satirlar = (("DEBRİYAJ", "sürtünme bölgesi" if aktif else "ayrık", YESIL if aktif else (120, 128, 138)),
                ("ARKA FREN", "hafif basılı" if aktif else "serbest", YESIL if aktif else (120, 128, 138)),
                ("ÖN FREN", "DOKUNMA", KIRMIZI))
    px, py, pw = 70, 470, 420
    d.rounded_rectangle([px, py, px + pw, py + 266], 16, fill=(18, 22, 28, 205),
                        outline=(92, 102, 112), width=4)
    for i, (ad, deger, c) in enumerate(satirlar):
        yy = py + 22 + i * 80
        d.rounded_rectangle([px + 18, yy + 6, px + 28, yy + 54], 5, fill=c)
        s2.yazi(d, (px + 46, yy), ad, 36, KREM)
        s2.yazi(d, (px + 46, yy + 42), deger, 28, c)
    return im


# ---------------------------------------------------------------------------
#  GECE SURUSU  (farini asma)
# ---------------------------------------------------------------------------
# Kaynaklar: webBikeWorld "10 tips better night rider", RideApart gece
# surusu, Foremost, Dairyland, Brixton. Hepsinin ortak kurali: FARINI ASMA -
# farin gosterdigi mesafe icinde durabilmelisin.
# Sahnedeki durma mesafesi fizikten: tepki yolu + fren yolu,
# d = v*t_tepki + v^2 / (2a). Varsayimlar ekranda yaziyor cunku ikisi de
# surucuye ve zemine gore degisir.
GECE_DONGU = 14.0
FAR_MENZIL = 55.0             # kisa huzme yaklasik menzili (m)
GECE_TEPKI = 1.0              # saniye
GECE_YAVASLAMA = 7.0          # m/s^2, kuru asfalt


def gece_evre(t):
    """(hiz_kmh, durma_mesafesi_m) dondurur."""
    u = (t % GECE_DONGU) / GECE_DONGU
    if u < 0.46:                                   # hizlanir
        hiz = 50.0 + 45.0 * s2.yumusak(u / 0.46)
    elif u < 0.60:                                 # tepe hizda kalir
        hiz = 95.0
    else:                                          # yavaslar
        hiz = 95.0 - 45.0 * s2.yumusak((u - 0.60) / 0.40)
    v = hiz / 3.6
    return hiz, v * GECE_TEPKI + v * v / (2 * GECE_YAVASLAMA)


def golge(s, x, z, uzun=2.3, genis=0.52, zemin=None, aci=0.0, yuk=0.004):
    """Motosikletin yere dusen golgesi.

    Bu cizicide golge haritasi YOK: yuzeyler sadece Lambert + sis ile
    boyaniyor. Golgesiz motosiklet yerin USTUNDE duruyormus gibi
    gorunuyordu - 3B'de "yere basma" hissini veren tek sey golge.
    Burada yapilan sey gercek bir izdusum degil, isik yonune gore
    kaydirilmis ve uzatilmis bir elips; ucuz ve yeterli.

    Kaydirma isigin kendisinden hesaplaniyor: golge isigin TERS yonune,
    cismin yuksekliginin yatay bilesen/dikey bilesen orani kadar duser.
    """
    isik = uc_boyut.ISIK
    dy = max(0.2, float(isik[1]))
    kx = -float(isik[0]) / dy * (uzun * 0.22)
    kz = -float(isik[2]) / dy * (uzun * 0.22)
    taban = zemin if zemin is not None else _palet()[2]
    renk = tuple(int(k * 0.58) for k in taban)
    n = 18
    noktalar = []
    for i in range(n):
        th = 2 * math.pi * i / n
        ex, ez = math.cos(th) * genis / 2, math.sin(th) * uzun / 2
        noktalar.append([x + kx + ex * math.cos(aci) - ez * math.sin(aci),
                         yuk,
                         z + kz + ex * math.sin(aci) + ez * math.cos(aci)])
    s.yuzey(noktalar, renk, katman=2)


def ufuk_silueti(d, gok, cim, y_ufuk, derinlik=52, tohum=19, sis=0.80,
                 olcek=1):
    """Ufuk cizgisine oturan uzak agac/tepe silueti. s.ciz'den ONCE.

    3B AGAC DENENDI VE BIRAKILDI. Bu kadrajin odagi 2363 px: 10 m'lik
    bir agac 100 m'de ekranda 236 px ediyor, yani ufuk silueti degil ON
    PLAN agaci oluyor (biri gidon hizasina dusmustu). 30-40 px'e inmesi
    icin agacin ~600 m'de olmasi gerekirdi; orada da sis (22-95 m) onu
    tamamen goge karistirir, yani hicbir ayarda istenen sey cikmiyor.
    Sis araligini genisletmek ise ZEMINI de aciyor - bedeli sahnenin
    geri kalani oduyordu.

    Bu yuzden siluet 2B: dogrudan ufuk y'sine cizilen testere disi bir
    serit. s.ciz'den once cizildigi icin cimen alt kismini kendiliginden
    ortuyor; maske yok.

    KAMERA SABIT OLDUGU ICIN gecerli. Salinan kamerali bir sahnede ufuk
    y'si kare kare degisir, o zaman bu fonksiyon degil 3B geometri lazim.
    """
    import random as _r
    rg = _r.Random(tohum)
    # Renk: cim ile gok arasinda, sis oraninda. Duz koyu yesil denendi,
    # ufukta kesilmis karton gibi duruyordu - uzak sey DOYGUN OLMAZ.
    c = tuple(int(k * (1 - sis) + g * sis) for k, g in zip(cim, gok))
    k = float(olcek)
    yu = y_ufuk * k
    x = -40.0 * k
    while x < (G + 40) * k:
        en = rg.randint(34, 96) * k
        h = rg.randint(13, derinlik) * k
        tur = rg.random()
        if tur < 0.42:                       # sivri (igne yaprakli)
            d.polygon([(x, yu + 6 * k), (x + en / 2, yu - h),
                       (x + en, yu + 6 * k)], fill=c)
        else:                                # yuvarlak (genis yaprakli/tepe)
            d.ellipse([x, yu - h, x + en, yu + h * 0.72], fill=c)
        x += en * rg.uniform(0.44, 0.86)


def alan_derinligi(im, odak_ust, odak_alt, gecis=150, en_cok=3.4):
    """Odak bandinin disini kademeli bulaniklastirir (dikey DOF).

    NEDEN DIKEY: bu cizicide derinlik haritasi yok, yani piksel basina
    mesafe bilinmiyor. Ama yatay bakan bir kamerada zemin ekranda
    dogrudan derinlik tasiyor - ufka yakin piksel uzak, kameranin dibi
    yakin. Yani dikey bir maske, bu kadrajda gercek DOF'un yaptigi seyi
    yapiyor.

    SAHNE3B'DE, SINEMA.PY'DE DEGIL. sinema.son_islem her derste
    calisiyor ve gunluk yayin kuyruktaki dersleri yayin aninda YENIDEN
    RENDER EDIYOR: oraya konan her sey onaylanmis videolari da
    degistirirdi. Bu katman yalnizca onu cagiran sahneye ait.

    Panel ve etiketler bundan SONRA ciziliyor, yani yazi hic bulanmaz.
    """
    from PIL import ImageFilter
    import numpy as _np
    g, y = im.size
    ust = max(0, int(odak_ust - gecis))
    alt = min(y, int(odak_alt + gecis))
    # Tek bir buyuk bulanik kopya + dikey agirlik maskesi. Bant bant
    # ayri filtre denendi: her bandin kenarinda gorunur bir dikis kaldi.
    bul = im.filter(ImageFilter.GaussianBlur(en_cok))
    a = _np.asarray(im, dtype=_np.float32)
    b = _np.asarray(bul, dtype=_np.float32)
    m = _np.zeros(y, dtype=_np.float32)
    if ust > 0:
        m[:ust] = 1.0
        m[ust:int(odak_ust)] = _np.linspace(1.0, 0.0, int(odak_ust) - ust)
    if alt < y:
        m[alt:] = 1.0
        m[int(odak_alt):alt] = _np.linspace(0.0, 1.0, alt - int(odak_alt))
    m = m[:, None, None]
    return Image.fromarray((a * (1 - m) + b * m).astype(_np.uint8))


def bulut_ciz(d, gok, ufuk=960, yogunluk=1.0, tohum=7, olcek=1):
    """Gokyuzune bulut. s.ciz'den ONCE cagrilacak.

    NEDEN ONCE: uc_boyut.Sahne.ciz arka plani DOLDURMUYOR, yalnizca
    poligon ciziyor. Buluttan sonra cizilen zemin ve motosiklet onlari
    dogal olarak ortuyor, yani bulutun ufkun altina tasan kismi
    kendiliginden kayboluyor - maske gerekmiyor.

    Bulutlar KARE KARE SABIT (tohum sabit, t almiyor). Suruklenme
    denenmedi cunku bu sahnelerde kamera da motosiklet de duruyor:
    kayan bulut, duran her seyin yaninda yanlis okunur - ve H.264'e
    bedava degil.
    """
    import random as _r
    rg = _r.Random(tohum)
    # Bulut rengi gok renginden turetiliyor. Duz beyaz denendi: gokyuzu
    # mavisinin uzerinde kesik kesik duruyordu, bulut degil leke gibi.
    ak = tuple(min(255, int(k + (255 - k) * 0.80)) for k in gok)
    for _ in range(int(14 * yogunluk)):
        # ufka yaklastikca basiklasip soluyorlar - perspektifin yaptigi sey
        k = float(olcek)
        cy = rg.randint(40, ufuk - 30)
        yakinlik = (cy - 40) / float(max(1, ufuk - 70))     # 0 tepe, 1 ufuk
        cy *= k
        cx = rg.randint(-180, G + 180) * k
        en = rg.randint(170, 430) * (1.0 + 0.5 * yakinlik) * k
        boy = rg.randint(26, 58) * (1.0 - 0.55 * yakinlik) * k
        alfa = int((48 + rg.randint(0, 46)) * (1.0 - 0.45 * yakinlik))
        # her bulut ust uste binen bir kac elips: tek elips balon gibiydi
        for i in range(rg.randint(3, 6)):
            ox = rg.uniform(-0.34, 0.34) * en
            oy = rg.uniform(-0.30, 0.30) * boy
            ee = en * rg.uniform(0.34, 0.62)
            eb = boy * rg.uniform(0.62, 1.15)
            d.ellipse([cx + ox - ee / 2, cy + oy - eb / 2,
                       cx + ox + ee / 2, cy + oy + eb / 2],
                      fill=ak + (alfa,))


def _ton(i, j, genlik):
    """Karo (i, j) icin DETERMINISTIK ton sapmasi, -genlik..+genlik.

    NEDEN random.Random DEGIL: sinema.py'deki asfalt_doku modul duzeyinde
    tek bir ureteci sirayla tuketiyor. Sahne her karede bastan kuruluyor
    ama ureteci sifirlanmiyor, yani ayni karo her karede BASKA ton
    aliyor. Doku titriyor, H.264'un zamansal tahmini cokuyor: olculmus
    maliyet 55 saniyeye +7 ila +10,5 MB.

    Bu hash karo indisinden turetiyor: ayni karo her karede ayni ton.
    Kamera sabitken doku da tamamen sabit kaliyor, kodlayici onu bir kez
    kodlayip geciyor.
    """
    h = (i * 73856093) ^ (j * 19349663)
    h = (h * 2654435761) & 0xFFFFFFFF
    return ((h >> 13) % (2 * genlik + 1)) - genlik


def zemin_zengin(s, cim, asfalt, z0=-30.0, z1=120.0, yari=4.2,
                 karo_z=3.0, karo_x=1.4, oynama_asfalt=9, oynama_cim=11,
                 banket=0.42, cizgi=(205, 205, 200), islak=False, gok=None):
    """Cim + asfalt + banket + kenar cizgisi, hepsi dokulu.

    Oncesinde zemin uc duz yuzeydi: tek yesil, tek gri, tek beyaz serit.
    Plastik gibi duruyordu ve yol KAYMIYOR gibi gorunuyordu - uzaklikta
    hicbir desen yok ki hareket okunsun.

    Karolar perspektifte doludizgin kuculuyor, yani doku uzakta kendiligiden
    sikisiyor. Tonlar _ton() ile karo indisinden geliyor: kare kare sabit.

    BANKET asfalt ile cim arasina giriyor. Gercek yolda o gecis keskin
    degildir; keskin oldugunda asfalt yesilin uzerine yapistirilmis gibi
    duruyordu.
    """
    # BANKET RENGI. Ilk deneme (cim * 0,78 + 46) ekranin altinda dev bir
    # HARDAL bant birakiyordu: kameraya 4 m mesafede 0,9 m genislik
    # perspektifte 180 px ediyor. Hem inceldi (0,42 m) hem de asfalt ile
    # cim arasinda bir ara tona cekildi - gecis olmali, uclu bir renk degil.
    toprak = tuple(int(0.46 * a_ + 0.40 * c_ + 22)
                   for a_, c_ in zip(asfalt, cim))
    j = 0
    z = z0
    while z < z1:
        z2 = z + karo_z
        # cim: iki yan ayri karolaniyor, yoksa 190 m genisliginde tek
        # yuzey kaliyor ve doku gorunmuyor
        for yan, i0 in ((-1, 0), (1, 40)):
            xa = yari + banket
            k = 0
            while xa < 95:
                # KARO GENISLIGI MESAFEYE GORE. Sabit 9 m iken kameraya
                # yakin karolar ekrani dolduruyor (dokusu gorunmuyor),
                # uzaktakiler bir piksele siginiyordu (dokusu titriyor).
                xb = min(95.0, xa + max(1.8, 0.42 * xa))
                c = tuple(max(0, min(255, v + _ton(i0 + k, j, oynama_cim)))
                          for v in cim)
                s.yuzey([[yan * xa, 0, z], [yan * xb, 0, z],
                         [yan * xb, 0, z2], [yan * xa, 0, z2]], c, katman=0)
                xa = xb
                k += 1
        # banket
        for yan in (-1, 1):
            c = tuple(max(0, min(255, v + _ton(yan * 7, j, 5)))
                      for v in toprak)
            s.yuzey([[yan * yari, 0.005, z], [yan * (yari + banket), 0.005, z],
                     [yan * (yari + banket), 0.005, z2], [yan * yari, 0.005, z2]],
                    c, katman=0)
        # ASFALT. Yalnizca karo tonu yetmedi: oynama 9'da bile ekranda
        # duz gri kaliyordu, cunku komsu karolarin farki asfaltin kendi
        # koyulugunda kayboluyor. Ucuncu bir katman geldi: TAMIR YAMASI.
        # Gercek asfalti "kullanilmis" gosteren sey ton gurultusu degil,
        # farkli yaslardaki yamalar.
        i = 0
        x = -yari
        while x < yari:
            x2 = min(yari, x + karo_x)
            o = _ton(i, j, oynama_asfalt)
            # yama: karolarin ~%9'u belirgin daha koyu/acik bir blok
            y_ = _ton(i * 5 + 11, j * 3 + 7, 50)
            if y_ > 41:
                o += 16          # yeni dokulmus, acik
            elif y_ < -41:
                o -= 13          # eski tamir, koyu
            c = tuple(max(0, min(255, v + o)) for v in asfalt)
            if islak and gok is not None:
                # ISLAK ASFALT YANSITIR. Once yalnizca koyulastiriyordum
                # (asfalt * 0,72) ve islak faz "karanlik" goruluyordu,
                # ISLAK degil - gece karesiyle karistirilabilirdi.
                #
                # Yansima acisi mesafeyle artiyor: ayaginin dibindeki
                # asfalta tepeden bakarsin, oraya gok yansimaz; uzaga
                # ise siyirarak bakarsin ve orasi aynalasir. Kamera +x'te
                # oldugu icin "uzak" = x'in kuculmesi.
                yans = 0.46 * (1.0 - (x + yari) / (2.0 * yari)) ** 1.6
                # birikinti: bazi karolar dolu su, daha cok yansitir
                if _ton(i * 7 + 3, j * 11 + 5, 50) > 36:
                    yans = min(0.72, yans + 0.30)
                c = tuple(int(v * (1 - yans) + g * yans)
                          for v, g in zip(c, gok))
            s.yuzey([[x, 0.01, z], [x2, 0.01, z], [x2, 0.01, z2], [x, 0.01, z2]],
                    c, katman=1)
            x = x2
            i += 1
        # KENAR KIRI. Asfaltin kenarinda toz, kum ve kopmus taneler
        # birikir; temiz kenar yolu cizim gibi gosteriyordu.
        for yan in (-1, 1):
            c = tuple(max(0, min(255, int(v * 0.88) + 26 + _ton(yan * 3, j, 7)))
                      for v in asfalt)
            s.yuzey([[yan * yari, 0.012, z], [yan * (yari - 0.5), 0.012, z],
                     [yan * (yari - 0.5), 0.012, z2], [yan * yari, 0.012, z2]],
                    c, katman=1)
        j += 1
        z = z2
    # KENAR CIZGISI. Oncesinde tek duz beyazdi; gercek yolda cizgi
    # asinir, yer yer silinir. Asinma da _ton ile, yani kare kare sabit.
    for yan in (-1, 1):
        n = 0
        zz = z0
        while zz < z1 - 30:
            z2 = zz + 4.0
            as_ = _ton(yan * 31, n, 26) - 10
            c = tuple(max(0, min(255, v + as_)) for v in cizgi)
            s.yuzey([[yan * yari, 0.02, zz], [yan * (yari - 0.16), 0.02, zz],
                     [yan * (yari - 0.16), 0.02, z2], [yan * yari, 0.02, z2]],
                    c, katman=2)
            zz = z2
            n += 1


def _yol_cubugu(s, z, renk, yari=4.2, kalin=1.3):
    """Yola enlemesine isaret cubugu."""
    s.yuzey([[-yari, 0.04, z], [yari, 0.04, z],
             [yari, 0.04, z + kalin], [-yari, 0.04, z + kalin]],
            renk, isiksiz=True, katman=2)


def kare_gece3b(t):
    """Gece: far menzili ile durma mesafesi yan yana."""
    hiz, durma = gece_evre(t)
    asiyor = durma > FAR_MENZIL
    gok, cim, asfalt = (10, 13, 20), (18, 26, 20), (30, 32, 37)
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _gece_s, _gece_tek
    _gece_s = (globals().get("_gece_s", 0.0) + hiz / 3.6 / FPS) % 8.0
    _gece_tek = (globals().get("_gece_tek", 0.0) + 0.45) % (2 * math.pi)

    z = -14.0
    while z < 130:
        z2 = z + 5.0
        s.yuzey([[-70, 0, z], [70, 0, z], [70, 0, z2], [-70, 0, z2]], cim, katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        z = z2

    # --- far huzmesi: motordan baslar, menzilde biter ---------------------
    # Isiksiz cizilir, yoksa sahne isigiyla sonuyor ve "aydinlatma" hissi
    # kayboluyordu. Yakin uc parlak, uzak uc sonuk: huzme dagiliyor.
    DILIM = 10
    for i in range(DILIM):
        z0 = 1.2 + (FAR_MENZIL - 1.2) * i / DILIM
        z1 = 1.2 + (FAR_MENZIL - 1.2) * (i + 1) / DILIM
        # Far yaklasik 12 derece yayilir: 55 m'de yaklasik +-6 m.
        # 0.055 katsayisi cok dardi, huzme yolda seritten dar bir hali
        # gibi duruyordu.
        g0, g1 = 0.65 + z0 * 0.105, 0.65 + z1 * 0.105
        k = 1.0 - i / DILIM
        c = (int(46 + 150 * k), int(45 + 144 * k), int(36 + 112 * k))
        s.yuzey([[FREN_SERIT - g0, 0.03, z0], [FREN_SERIT + g0, 0.03, z0],
                 [FREN_SERIT + g1, 0.03, z1], [FREN_SERIT - g1, 0.03, z1]],
                c, isiksiz=True, katman=2)

    for i in range(-2, 24):                        # kesikli orta cizgi
        zc = i * 8.0 - _gece_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (120, 120, 116), katman=2)

    # Mesafe karsilastirmasi 3B isaret cubuklariyla denendi: 55 ve 76 m'de
    # cubuklar ufka yakin, ince birer cizgi olarak kaliyor ve okunmuyordu.
    # Karsilastirma 2B cubuk grafige tasindi (ders 05'teki duzen).
    _yol_cubugu(s, FAR_MENZIL, (240, 236, 212), yari=5.6, kalin=1.6)

    model, _, _ = motosiklet(0.0, _gece_tek, 0.0)
    s.ekle(model, t=[FREN_SERIT, 0.0, 0.0])

    # Kamera motorun TAM ARKASINDA ve yuksekte: yandan bakinca motosiklet
    # kendi huzmesinin disinda kaliyor gibi duruyordu, uzaktaki isaret
    # cubuklari da goze carpmiyordu.
    # Kamera huzme EKSENINDE: yanal kayma huzmeyi carpik bir paralelkenar
    # gibi gosteriyordu.
    kamera = Kamera([FREN_SERIT, 5.2, -10.6],
                    [FREN_SERIT, 0.4, 26.0], G, Y, fov=47)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler ----------------------------------------------------
    d.rounded_rectangle([G - 320, 470, G - 72, 612], 18, fill=(0, 0, 0, 180),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 196, 482), f"{int(hiz)}", 82, KREM, ortala=True)
    s2.yazi(d, (G - 196, 572), "km/h", 28, (150, 155, 160), ortala=True)

    # Iki mesafe yan yana cubuk olarak. Olcek ikisinin buyugune gore,
    # boylece durma mesafesi farin otesine gectiginde bu gozle goruluyor.
    olcek = max(FAR_MENZIL, durma) * 1.08
    px, pw, yb = 70, G - 140, 1010
    s2.yazi(d, (px, yb - 48), "FAR MENZİLİ / DURMA MESAFESİ", 30, (158, 166, 176))
    for i, (ad, deger, c) in enumerate(
            ((f"FAR  {FAR_MENZIL:.0f} m", FAR_MENZIL, (240, 236, 212)),
             (f"DURMA  {durma:.0f} m", durma, KIRMIZI if asiyor else YESIL))):
        yy = yb + i * 78
        d.rounded_rectangle([px, yy, px + pw, yy + 56], 10, fill=(255, 255, 255, 20))
        d.rounded_rectangle([px, yy, px + pw * min(1.0, deger / olcek), yy + 56],
                            10, fill=c)
        s2.yazi(d, (px + 16, yy + 10), ad, 36, (16, 18, 20))
    s2.yazi(d, (px, yb + 166), f"{GECE_TEPKI:.0f} sn tepki + "
            f"{GECE_YAVASLAMA:.0f} m/s² fren varsayildi", 24, (120, 128, 138))

    if asiyor:
        uyari = "FARINI AŞIYORSUN"
        f = s2.font(46)
        tw = d.textlength(uyari, font=f)
        d.rounded_rectangle([(G - tw) / 2 - 32, 318, (G + tw) / 2 + 32, 404], 16,
                            fill=(118, 20, 16, 215), outline=KIRMIZI, width=5)
        s2.yazi(d, (G / 2, 330), uyari, 46, (255, 220, 215), ortala=True)
    return im


# ---------------------------------------------------------------------------
#  ON KONTROL ve LASTIK BASINCI  (MSF T-CLOCS)
# ---------------------------------------------------------------------------
# Kaynaklar: MSF T-CLOCS kontrol listesi, US Tire Manufacturers / MIC
# Motorcycle Tire Guide, Harley-Davidson T-CLOCS rehberi, Haynes.
# T-CLOCS: Tires, Controls, Lights, Oil, Chassis, Stands.
# Kritik nokta: yan duvardaki sayi lastigin AZAMI basincidir, motorun
# onerilen basinci degil. Onerilen deger el kitabinda ve sasi/salincak
# etiketindedir; basinc SOGUKKEN olculur.
# Isaret noktalari. Anahtar ders dosyasindaki sahne_fazlari ile eslesir.
KONTROL_NOKTA = {
    "lastik":  ("LASTİK ve JANT", (0.0, 0.33, 0.70), "diş, çatlak, cisim"),
    "kumanda": ("KUMANDALAR", (0.30, 1.07, 0.54), "kol, pedal, kablo, gaz"),
    "isik":    ("IŞIKLAR", (0.0, 0.98, 0.82), "far, stop, sinyal, korna"),
    "yag":     ("YAĞ ve SIVILAR", (0.0, 0.40, 0.02), "seviye ve kaçak"),
    "zincir":  ("ŞASİ ve ZİNCİR", (0.11, 0.31, -0.62), "gerginlik ve yağ"),
    "sehpa":   ("SEHPA", (0.14, 0.20, -0.26), "yay ve kilit"),
}
KONTROL_SIRA = list(KONTROL_NOKTA)
# Isaretin hangi saniyede hangi noktaya gectigi. Sabit dongu kullanilinca
# sahne ile ekrandaki adim kayiyordu: 6. saniyede yazi "basinci olc" derken
# halka IŞIKLAR'daydi. Zamanlar ders dosyasindan geliyor. Ders 09 v2'de
# adimlar T-CLOCS'un alti harfi oldugu icin eslesme artik 1:1.
KONTROL_FAZ = [(4.0, "lastik")]


def kontrol_zaman_ayarla(metin):
    """sahne_fazlari: "4:lastik, 35:kumanda, 37:isik, ..." """
    global KONTROL_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in KONTROL_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen kontrol noktasi '{ad}'")
        try:
            f.append((float(t_str), ad))
        except ValueError:
            raise SystemExit(f"HATA: kontrol fazi zamani sayi olmali: '{t_str}'")
    KONTROL_FAZ = sorted(f)


def kontrol_evre(t):
    """(anahtar, gecis) dondurur. gecis: halkanin yerlesme carpani."""
    ad, bas = KONTROL_FAZ[0][1], KONTROL_FAZ[0][0]
    for z, a in KONTROL_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, s2.yumusak((t - bas) / 0.5)


def kare_kontrol3b(t):
    """On kontrol: motosikletin etrafinda T-CLOCS turu, sirayla alti nokta."""
    anahtar, gecis = kontrol_evre(t)
    ad, nokta, aciklama = KONTROL_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    s.yuzey([[-40, 0, -40], [40, 0, -40], [40, 0, 40], [-40, 0, 40]], asfalt,
            katman=1)
    for k in range(-6, 7):                         # zemin dokusu: park cizgileri
        s.yuzey([[k * 3.0 - 0.06, 0.01, -14], [k * 3.0 + 0.06, 0.01, -14],
                 [k * 3.0 + 0.06, 0.01, 14], [k * 3.0 - 0.06, 0.01, 14]],
                (92, 96, 102), katman=2)

    model, _, _ = motosiklet(0.0, 0.0, 0.0, surucu=False)   # motordan inilmis
    s.ekle(model)

    # Alti nokta da AYNI genis cercevede: bu bir tur dersi, isaret halkasi
    # motosikletin etrafinda dolasiyor. v1'de lastik fazinda kamera one
    # yaklasiyordu (ders lastik basinci dersiydi ve gostergeye yer gerekiyordu);
    # v2'de lastik alti maddeden biri, tek basina yakinlasmasi hata gibi
    # duruyordu.
    kamera = Kamera([5.15, 2.30, 3.95], [0.0, 0.72, 0.0], G, Y, fov=48)
    s.ciz(d, kamera, gok)

    # --- isaret halkasi: 3B noktanin ekrandaki yeri -----------------------
    kn = kamera.kameraya(np.array([nokta]))
    if kn[0, 2] > 0.3:
        hx, hy = kamera.ekrana(kn)[0]
        r = (46 + 10 * math.sin(t * 5)) * (0.4 + 0.6 * gecis)
        d.ellipse([hx - r, hy - r, hx + r, hy + r], outline=TURUNCU, width=8)
        d.ellipse([hx - r * 0.3, hy - r * 0.3, hx + r * 0.3, hy + r * 0.3],
                  fill=(*TURUNCU, 120))

    # --- 2B gostergeler ----------------------------------------------------
    f = s2.font(46)
    tw = d.textlength(ad, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 32, 318, (G + tw) / 2 + 32, 404], 16,
                        fill=(0, 0, 0, 190), outline=TURUNCU, width=5)
    s2.yazi(d, (G / 2, 330), ad, 46, TURUNCU, ortala=True)
    s2.yazi(d, (G / 2, 416), aciklama, 34, (190, 198, 208), ortala=True)

    # Sol sutun: alti baslik, sirasi gelen vurgulanir. Arkasinda panel var,
    # yoksa motosikletin uzerine dustugunde okunmuyor.
    d.rounded_rectangle([56, 470, 392, 486 + len(KONTROL_NOKTA) * 52], 14,
                        fill=(14, 18, 24, 190), outline=(78, 86, 96), width=3)
    for k, nk in enumerate(KONTROL_SIRA):
        kad = KONTROL_NOKTA[nk][0]
        yy = 486 + k * 52
        aktif = nk == anahtar
        d.rounded_rectangle([64, yy, 76, yy + 34], 4,
                            fill=TURUNCU if aktif else (72, 80, 90))
        s2.yazi(d, (92, yy), kad, 30,
                KREM if aktif else (124, 132, 142))

    # Basinc gostergesi (DUSUK/DOGRU/AZAMI cubugu) v1'den kalmaydi ve dersi
    # hala bir lastik basinci videosu gibi gosteriyordu; v2'de kaldirildi.
    # Basincla ilgili ayrinti ders dosyasinin aciklamasinda duruyor.
    return im


# ---------------------------------------------------------------------------
#  KACINMA MANEVRASI  (swerve)
# ---------------------------------------------------------------------------
# Kaynaklar: TEAM Arizona kacinma yazilari, Women Riders Now "Avoiding
# Hazards", BC/Oregon motosiklet el kitaplari, MSF tabanli alistirma notlari.
# Uzerinde hepsinin birlestigi uc sey:
#   1. Kacinma IKI ayri gidon itisidir: biri yatirir, otekisi dogrultur.
#      Ikinci itis olmazsa motosiklet donmeye devam eder ve karsi seride cikar.
#   2. Kacinirken FREN YAPILMAZ. Once biri, sonra oteki.
#   3. Bakis engele degil, kacis bosluguna.
# NOT: Kaynaklarda gecen "su hizin ustunde kacinma frenden kisa surer" turu
# rakamlar ikincil kaynaklara dayaniyor, dogrulanamadigi icin kullanilmiyor.
KACINMA_DONGU = 13.0
KACINMA_HIZ = 50.0 / 3.6          # m/s
# Kacis SERIT ICINDE: engel seridin solunda, motosiklet saga kaciyor.
# Ilk kurulumda engel serit ortasindaydi ve motosiklet 2.5 m sola kacip
# orta cizgiyi geciyordu - KURALLAR.md bunu yasakliyor.
KACINMA_KAYMA = 1.55              # yanal kacis mesafesi (m, saga)
KACINMA_ENGEL_X = FREN_SERIT - 1.05


def kacinma_evre(t):
    """(engel_z, yanal, yatis, durum) dondurur."""
    u = t % KACINMA_DONGU
    engel_z = 56.0 - KACINMA_HIZ * u
    if u < 2.6:
        return engel_z, 0.0, 0.0, "karar"
    if u < 4.3:                                    # 1. itis: yatir
        p = s2.yumusak((u - 2.6) / 1.7)
        return engel_z, KACINMA_KAYMA * p, -0.34 * math.sin(math.pi * p), "itis1"
    if u < 5.6:                                    # 2. itis: dogrult
        p = s2.yumusak((u - 4.3) / 1.3)
        return engel_z, KACINMA_KAYMA, 0.26 * math.sin(math.pi * p), "itis2"
    if u < 9.0:
        return engel_z, KACINMA_KAYMA, 0.0, "duz"
    return engel_z, KACINMA_KAYMA, 0.0, "fren"


KACINMA_DURUM = {
    "karar": ("FREN YA DA KAÇIN — İKİSİ BİRDEN DEĞİL", TURUNCU),
    "itis1": ("1. İTİŞ · YATIR", MAVI),
    "itis2": ("2. İTİŞ · DOĞRULT", YESIL),
    "duz":   ("ENGEL GEÇİLDİ", YESIL),
    "fren":  ("ŞİMDİ FREN — DÜZ ÇİZGİDE", MAVI),
}


def _engel(s, x, z):
    """Yolda duran engel: koyu govde, uzerinde uyari seritleri."""
    s.kutu([x, 0.22, z], [1.30, 0.44, 0.90], (46, 46, 50))
    for i in range(3):
        s.kutu([x - 0.45 + i * 0.45, 0.45, z], [0.22, 0.04, 0.92], TURUNCU)


def kare_kacinma3b(t):
    """Kusbakisi: engel, iki itis ve ayri fren."""
    engel_z, yanal, yatis, durum = kacinma_evre(t)
    etiket, renk = KACINMA_DURUM[durum]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _kac_s, _kac_tek
    _kac_s = (globals().get("_kac_s", 0.0) + KACINMA_HIZ / FPS) % 8.0
    _kac_tek = (globals().get("_kac_tek", 0.0) + 0.45) % (2 * math.pi)

    z = -16.0
    while z < 74:
        z2 = z + 5.0
        s.yuzey([[-80, 0, z], [80, 0, z], [80, 0, z2], [-80, 0, z2]], cim, katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, 0.02, z], [yan * 3.86, 0.02, z],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-2, 12):
        zc = i * 8.0 - _kac_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    if -3.0 < engel_z < 70.0:
        _engel(s, KACINMA_ENGEL_X, engel_z)

    motor_x = FREN_SERIT + yanal
    model, _, _ = motosiklet(0.0, _kac_tek, 0.0)
    s.ekle(model, R=donus([0, 0, 1], yatis), t=[motor_x, 0.0, 0.0])

    kamera = Kamera([FREN_SERIT + 0.5, 11.0, -13.0],
                    [FREN_SERIT + 0.35, 0.0, 10.0], G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # Bakis engele degil kacis bosluguna: hedef, engelin YANINDAKI bosluk.
    if -3.0 < engel_z < 60.0 and durum in ("karar", "itis1", "itis2"):
        _bakis_oku(d, kamera, np.array([motor_x, 1.4, 0.4]),
                   np.array([FREN_SERIT + KACINMA_KAYMA, 0.1,
                             max(engel_z + 6.0, 8.0)]), TURUNCU)

    # --- 2B gostergeler ----------------------------------------------------
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, renk, ortala=True)

    # Iki kumanda asla ayni anda yanmaz: dersin butun mesaji bu.
    kacin = durum in ("itis1", "itis2")
    frende = durum == "fren"
    px, py, pw = 70, 466, 440
    d.rounded_rectangle([px, py, px + pw, py + 196], 16, fill=(16, 20, 26, 205),
                        outline=(92, 102, 112), width=4)
    for i, (ad, acik, c) in enumerate((("KAÇINMA", kacin, YESIL),
                                       ("FREN", frende, MAVI))):
        yy = py + 24 + i * 84
        d.rounded_rectangle([px + 20, yy, px + 34, yy + 52], 6,
                            fill=c if acik else (64, 70, 80))
        s2.yazi(d, (px + 52, yy), ad, 36, KREM if acik else (118, 126, 136))
        s2.yazi(d, (px + 52, yy + 40), "AÇIK" if acik else "kapalı", 26,
                c if acik else (104, 112, 122))
    return im


# ---------------------------------------------------------------------------
#  YOLCU ILE SURUS  (cift kisilik)
# ---------------------------------------------------------------------------
# Kaynaklar: Rider Magazine "Riding With A Passenger", Bennetts BikeSocial
# pillion rehberi, RevZilla, SGI (Saskatchewan) ve WA Road Safety el
# kitaplari, uretici kullanim kilavuzlari (on yuk ayari ve azami yuk).
# Uzerinde birlestikleri noktalar: on yuk artirilir, durma mesafesi uzar,
# yolcu ONCEDEN bilgilendirilir, ayaklar durakta bile basamakta kalir,
# yolcu motosikletle birlikte yatar, surucunun her hareketi yumusar.
# NOT: "tanka yaslanma" gibi tavsiyeler tek tek surucu gorusu; kullanilmadi.
YOLCU_DONGU = 13.2
YOLCU_NOKTA = {
    "onyuk":  ("ARKA ÖN YÜK", (0.0, 0.70, -0.42), "yolcu için artır"),
    "eller":  ("YOLCUNUN ELLERİ", (0.17, 1.16, -0.44), "bel ya da tutamak"),
    "ayak":   ("AYAKLAR BASAMAKTA", (0.23, 0.52, -0.52), "durakta bile inmez"),
    "yatis":  ("BİRLİKTE YATAR", (0.0, 1.66, -0.56), "kendi başına kaymaz"),
    "fren":   ("ERKEN VE YUMUŞAK", (0.0, 0.33, 0.70), "mesafe uzar"),
}
YOLCU_SIRA = list(YOLCU_NOKTA)
YOLCU_FAZ = [(4.0, "onyuk")]


def yolcu_faz_ayarla(metin):
    """sahne_fazlari: "4:onyuk, 11:eller, ..." """
    global YOLCU_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in YOLCU_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen yolcu noktasi '{ad}'")
        f.append((float(t_str), ad))
    YOLCU_FAZ = sorted(f)


def yolcu_evre(t):
    ad, bas = YOLCU_FAZ[0][1], YOLCU_FAZ[0][0]
    for z, a in YOLCU_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, s2.yumusak((t - bas) / 0.5)


def _yolcu(s, mont=(96, 110, 128)):
    """Sele arkasinda oturan yolcu: kalca, govde, kask, kollar ve bacaklar."""
    # AAE'nin onayli ADV modeline gore olculdu (adv_motor):
    #   arka sele yuzeyi  y = 1.00, z = -0.85..-0.55
    #   surucunun govdesi z = -0.49..0.29, kaski y = 1.83
    #   arka bagaj/canta  z = -1.10..-0.70, y = 1.34'e kadar
    # Eski degerler (kalca z=-0.84) yaklasik motora aitti; yolcu bagajin
    # icinde oturuyor, bacaklari da bosluga sarkiyordu.
    kalca = np.array([0.0, 1.15, -0.70])
    omuz = np.array([0.0, 1.53, -0.60])
    s.kure(kalca, 0.18, mont, dilim=12, halka=7)
    s.silindir(kalca, omuz, 0.175, mont, segment=14)
    s.kure(omuz, 0.18, mont, dilim=12, halka=7)
    _kask(s, omuz + np.array([0.0, 0.27, 0.06]), kabuk=(216, 220, 226),
          aksan=(58, 150, 196))
    for yan in (-1, 1):
        # eller surucunun belinde (surucunun govdesi z = -0.40 civarinda)
        s.silindir([yan * 0.17, 1.51, -0.58], [yan * 0.20, 1.22, -0.33],
                   0.052, mont)                                   # kol
        s.kure([yan * 0.20, 1.21, -0.31], 0.052, (34, 34, 36))    # eldiven
        # Kalca (1.08, -0.66) ile basamak (0.48, -0.38) arasi 66 cm; 45+43 cm'lik
        # iki uzuv bu araligi ancak diz ONE cikarak kapatir. Diz duz hat uzerinde
        # birakilinca bacak tek bir boru gibi gorunuyordu.
        s.silindir([yan * 0.17, 1.08, -0.66], [yan * 0.30, 0.91, -0.25],
                   0.072, mont)                                   # ust bacak
        s.silindir([yan * 0.30, 0.91, -0.25], [yan * 0.28, 0.54, -0.36],
                   0.060, mont)                                   # alt bacak
        s.kure([yan * 0.30, 0.91, -0.25], 0.072, mont, dilim=10, halka=6)  # diz
        s.kutu([yan * 0.28, 0.48, -0.33], [0.10, 0.09, 0.24], (26, 26, 28))
        s.kutu([yan * 0.255, 0.43, -0.36], [0.09, 0.03, 0.12], KROM)  # basamak


def kare_yolcu3b(t):
    """Yan gorunum: yolcuyla birlikte duran motosiklet, sirayla kurallar."""
    anahtar, gecis = yolcu_evre(t)
    ad, nokta, aciklama = YOLCU_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _yol_tek
    _yol_tek = (globals().get("_yol_tek", 0.0) + 0.42) % (2 * math.pi)

    z = -24.0
    while z < 90:
        z2 = z + 5.0
        s.yuzey([[-60, 0, z], [60, 0, z], [60, 0, z2], [-60, 0, z2]], cim, katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2], [-4.2, 0.01, z2]],
                asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, 0.02, z], [yan * 3.86, 0.02, z],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2

    # Yolcu yuku arkayi cokertir: suspansiyon farki gozle gorulsun.
    cokme = 0.055
    model, _, _ = motosiklet(0.0, _yol_tek, 0.0)
    _yolcu(model)
    s.ekle(model, R=donus([1, 0, 0], -0.030), t=[FREN_SERIT, -cokme, 0.0])

    # 4.35 m'de motosiklet kadraja sigmiyor, kasklar ustten tekerlekler
    # alttan kesiliyordu. Iki kisi birden gorunmeli.
    kamera = Kamera([FREN_SERIT + 6.9, 2.15, 1.30],
                    [FREN_SERIT - 0.05, 0.95, -0.35], G, Y, fov=45)
    s.ciz(d, kamera, gok)

    kn = kamera.kameraya(np.array([[FREN_SERIT + nokta[0], nokta[1] - cokme,
                                    nokta[2]]]))
    if kn[0, 2] > 0.3:
        hx, hy = kamera.ekrana(kn)[0]
        r = (44 + 9 * math.sin(t * 5)) * (0.4 + 0.6 * gecis)
        d.ellipse([hx - r, hy - r, hx + r, hy + r], outline=TURUNCU, width=8)

    # --- 2B gostergeler ----------------------------------------------------
    f = s2.font(44)
    tw = d.textlength(ad, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 30, 318, (G + tw) / 2 + 30, 400], 16,
                        fill=(0, 0, 0, 190), outline=TURUNCU, width=5)
    s2.yazi(d, (G / 2, 330), ad, 44, TURUNCU, ortala=True)
    s2.yazi(d, (G / 2, 414), aciklama, 32, (190, 198, 208), ortala=True)

    d.rounded_rectangle([56, 480, 408, 496 + len(YOLCU_SIRA) * 52], 14,
                        fill=(14, 18, 24, 190), outline=(78, 86, 96), width=3)
    for k, nk in enumerate(YOLCU_SIRA):
        yy = 496 + k * 52
        aktif = nk == anahtar
        d.rounded_rectangle([64, yy, 76, yy + 34], 4,
                            fill=TURUNCU if aktif else (72, 80, 90))
        s2.yazi(d, (92, yy), YOLCU_NOKTA[nk][0], 28,
                KREM if aktif else (124, 132, 142))
    return im


# ---------------------------------------------------------------------------
#  MOTOSIKLETI YUKLEMEK
# ---------------------------------------------------------------------------
# Rakamlar KENDI MOTORUMUZDAN olculdu (assets/adv_motor):
#   aks arasi L = 1,470 m   (on aks z=+0,74 · arka aks z=-0,73)
#   ust bagajin merkezi z=-1,06, yani ARKA AKSIN 0,33 m ARKASINDA, y=1,20
#
# STATIK AKS YUKU: on akstan d uzakliga m kutle eklenirse
#     on tekere binen  = m * (L - d) / L
#     arka tekere binen= m - yukaridaki
# d > L ise (yani arka aksin ARKASI) on teker yuku EKSILIR.
#
# 10 kg icin:
#   depo ustu   d=0,54 -> on +6,33 kg   arka +3,67
#   sele        d=1,14 -> on +2,24      arka +7,76
#   yan canta   d=1,47 -> on  0,00      arka +10,00   (tam aks hizasi)
#   ust bagaj   d=1,80 -> on -2,24      arka +12,24
# Ayni 10 kilo: depoda on tekere +6,3 kg BINER, ust bagajda 2,2 kg ALIR.
# Aradaki fark 8,6 kg ve tek degisken yukun YERI.
#
# VARSAYIM (ekranda yazili): yuksuz dagilim 50/50, motosiklet+surucu 250 kg,
# yani 125/125 kg. Bu tek varsayim; geri kalan her sey turev.
#
# YUKSEKLIK: ust bagaj y=1,20'de, yani yuk yuksege biniyor. Agirlik
# merkezinin ne kadar yukseldigini hesaplamak icin motorun kendi agirlik
# merkezi yuksekligini VARSAYMAK gerekirdi; o yuzden yukseklik derste
# NITEL veriliyor, rakam verilmiyor.
YUK_L = 1.470
YUK_ON_AKS = 0.74
YUK_KUTLE = 250.0
YUK_TABAN = 125.0                 # yuksuz on aks yuku (50/50 varsayimi)
YUK_EK = 10.0                     # eklenen yuk (kg)

# y degerleri kutunun OTURDUGU yer; cagride ayrica ofset VERILMIYOR.
# Ilk surumde +0,30 ekleniyordu ve kutu 30 cm havada duruyordu.
# bagaj 1,45: modelin kendi ust bagaji 1,01-1,33 arasinda, yuk onun ustune.
# (ad, etiket, z, y). z HESABA girer, y yalnizca cizime: y kutunun MERKEZI.
# y'ler motorun KENDI yuzeyinden olculdu (sele ustu 0,96 - ust bagajin
# tepesi 1,34) ve kutu oraya oturacak sekilde secildi. En yuksegi (ust
# bagaj) kadrajda gosterge seridinin ALTINDA kalmak zorunda:
#   kutunun tepesi = y + 0,21 <= 1,63 m  ->  y <= 1,42
# (sinir 1,63; cunku kutu x=+0,52'de, yani kameraya 0,52 m daha yakin ve
#  ekranda 350 degil 373 piksel/metre olcekle buyuyor.)
YUK_YERLERI = (
    ("depo",  "DEPO ÜSTÜ",   0.20, 1.22),
    ("sele",  "SELE ÜSTÜ",  -0.40, 1.15),
    ("canta", "YAN ÇANTA",  -0.73, 0.64),
    ("bagaj", "ÜST BAGAJ",  -1.06, 1.42),
)

YUK_NOKTA = {
    "nerede": ("AYNI KİLO, FARKLI YER", "ön teker yükünü izle", None),
    "depo":   ("DEPO ÜSTÜ", "ön tekere +6,3 kg biner", "depo"),
    "canta":  ("YAN ÇANTA", "aks hizası: öne hiç binmez", "canta"),
    "bagaj":  ("ÜST BAGAJ", "ön tekerden 2,2 kg ALIR", "bagaj"),
    "yuksek": ("YÜKSEK YÜK AYRI DERT", "ağırlık merkezi yukarı çıkar", "bagaj"),
    "kural":  ("AĞIR OLAN AŞAĞI VE ÖNE", "hafif olan arkaya", "canta"),
}
YUK_SIRA = list(YUK_NOKTA)
YUK_FAZ = [(4.0, "nerede")]


def yuk_faz_ayarla(metin):
    """sahne_fazlari: "4:nerede, 11:depo, ..." """
    global YUK_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in YUK_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen yuk noktasi '{ad}'")
        f.append((float(t_str), ad))
    YUK_FAZ = sorted(f)


def yuk_evre(t):
    ad, bas = YUK_FAZ[0][1], YUK_FAZ[0][0]
    for z, a in YUK_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def yuk_on_aks(z_yuk, m=YUK_EK):
    """On aksa binen EK yuk (kg). z_yuk motosiklet koordinatinda."""
    d = YUK_ON_AKS - z_yuk
    return m * (YUK_L - d) / YUK_L


def _yuk_konum(anahtar, gecen):
    """(z, y, etiket). 'nerede' adiminda yuk motosiklet boyunca geziyor."""
    if anahtar == "nerede":
        p = (gecen / 7.0) % 1.0
        n = len(YUK_YERLERI)
        i = min(n - 2, int(p * (n - 1)))
        u = yumusak((p * (n - 1)) - i)
        _, _, z0, y0 = YUK_YERLERI[i]
        ad1, et1, z1, y1 = YUK_YERLERI[i + 1]
        return z0 + (z1 - z0) * u, y0 + (y1 - y0) * u, (et1 if u > 0.5
                                                        else YUK_YERLERI[i][1])
    hedef = YUK_NOKTA[anahtar][2]
    for ad, et, z, y in YUK_YERLERI:
        if ad == hedef:
            return z, y, et
    return 0.0, 1.0, ""


def _yuk_kutusu(s, x, z, y, renk):
    """Yuku temsil eden kutu + ustunde 10 kg etiketi icin isaret."""
    s.kutu([x, y, z], [0.46, 0.34, 0.40], renk)
    s.kutu([x, y + 0.19, z], [0.40, 0.04, 0.34],
           tuple(min(255, int(k * 1.3)) for k in renk))


def kare_yuk3b(t):
    """Yan gorus: yuk motosiklet boyunca gezerken aks yukleri degisiyor."""
    anahtar, faz_bas = yuk_evre(t)
    etiket, aciklama, _ = YUK_NOKTA[anahtar]
    z_yuk, y_yuk, yer_adi = _yuk_konum(anahtar, max(0.0, t - faz_bas))
    on_ek = yuk_on_aks(z_yuk)
    arka_ek = YUK_EK - on_ek
    on = YUK_TABAN + on_ek
    arka = YUK_TABAN + arka_ek
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _yuk_tek
    _yuk_tek = (globals().get("_yuk_tek", 0.0) + 0.22) % (2 * math.pi)

    z = -30.0
    while z < 120:
        z2 = z + 6.0
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -30.0
        while zz < 90:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2

    model, _, _ = motosiklet(0.0, _yuk_tek, 0.0, surucu=False)
    s.ekle(model, t=[0.0, 0.0, 0.0])
    # Yuk kutusu: on tekere BINIYORSA yesil, ALIYORSA kirmizi.
    # x=0'da iken kutu motosikletin ICINDE kaliyordu: yakin taraftaki
    # kaportalar ustune ciziliyor ve yuk gorunmez oluyordu. x=+0,52 ile
    # her zaman motorun ONUNDE, "baglanmis" gibi duruyor.
    _yuk_kutusu(s, 0.52, z_yuk, y_yuk,
                (86, 170, 104) if on_ek > 0.5 else
                ((198, 70, 58) if on_ek < -0.2 else (214, 170, 70)))

    # Aks isaretleri: yukun aks arasinda mi disinda mi oldugu okunmali.
    # Once yola enine uzanan seritlerdi ve serit cizgisi gibi okunuyordu;
    # artik motosikletin altinda kisa yer tirnaklari + kucuk dikme.
    for zz, c in ((YUK_ON_AKS, (120, 190, 240)), (YUK_ON_AKS - YUK_L, (240, 160, 120))):
        s.yuzey([[-0.62, 0.03, zz - 0.05], [0.62, 0.03, zz - 0.05],
                 [0.62, 0.03, zz + 0.05], [-0.62, 0.03, zz + 0.05]], c, katman=2)
        s.kutu([-0.56, 0.17, zz], [0.05, 0.34, 0.05], c)

    # TAM DIK YAN GORUS, sayisal olarak kuruldu. Onceki egik kameralarda
    # motosikletin ONU kadrajdan tasiyor, ON AKS tirnagi hic gorunmuyordu -
    # oysa bu dersin can alici noktasi yukun aksa gore NEREDE durdugu.
    #   k  = F/D = piksel/metre olcegi
    #   ekran_x = 540 + (z - cz) * k      ekran_y = 960 - (y - cy) * k
    # Motosiklet z'de [-1,45 .. +1,15] (2,60 m), y'de [0 .. 1,80].
    # k=350, goz yuksekligi 0,95 secildi: genislik 910 px (85-995 arasi),
    # yer cizgisi 960 + 0,95*350 = 1292 px, yani adim yazisi bandinin
    # (1324) ustunde; yukun tepesi 960 - (1,71-0,95)*350 = 694 px, yani
    # gosterge seridinin (690) altinda. Ikisi de OLCULDU, tahmin degil.
    #   F = k*D = 350*8,4 = 2940 -> fov = 2*atan(960/2940) = 36,2 derece
    YUK_K, YUK_D = 350.0, 8.4
    kamera = Kamera([YUK_D, 0.95, -0.15], [0.0, 0.95, -0.15], G, Y,
                    fov=2 * math.degrees(math.atan(960.0 / (YUK_K * YUK_D))))
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if on_ek < -0.2 else (YESIL if on_ek > 0.5 else TURUNCU)
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    # Gosterge artik SOL USTTE DEGIL: dar dikey panel motosikletin arkasini
    # (ust bagaji!) ortuyordu. Simdi kadraj boyunca uzanan bir serit ve
    # motosiklet onun ALTINDA, tamamen serbest duruyor.
    px, py, pw, ph = 62, 450, G - 124, 240
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 24, py + 14), f"{YUK_EK:.0f} KİLO NEREYE?", 26,
            (150, 155, 162))
    varsayim = "yüksüz 125/125 varsayıldı · aks arası 1,47 m"
    s2.yazi(d, (px + pw - 24 - d.textlength(varsayim, font=s2.font(22)),
                py + 18), varsayim, 22, (124, 132, 142))
    s2.yazi(d, (px + 24, py + 46), yer_adi, 38, KREM)

    bx, bw, olcek = px + 24, 476, 150.0
    for i, (ad, deger, ek, c) in enumerate(
            (("ÖN TEKER", on, on_ek, (120, 190, 240)),
             ("ARKA TEKER", arka, arka_ek, (240, 160, 120)))):
        yy = py + 96 + i * 74
        s2.yazi(d, (bx, yy), ad, 26, (190, 196, 204))
        m1 = f"{deger:.1f} kg".replace(".", ",")
        g1 = d.textlength(m1, font=s2.font(28))
        s2.yazi(d, (bx + bw - g1, yy), m1, 28, c)
        # Cubuk 34 px asagidayken 28 puntoluk deger yazisinin icine
        # giriyordu (yazi ~36 px yer kapliyor); 42'ye indi.
        d.rounded_rectangle([bx, yy + 42, bx + bw * YUK_TABAN / olcek, yy + 60],
                            5, fill=(66, 74, 84))
        if ek >= 0:
            d.rounded_rectangle([bx + bw * YUK_TABAN / olcek, yy + 42,
                                 bx + bw * deger / olcek, yy + 60], 5, fill=c)
        else:
            d.rounded_rectangle([bx + bw * deger / olcek, yy + 42,
                                 bx + bw * YUK_TABAN / olcek, yy + 60], 5,
                                fill=KIRMIZI)

    # Sagdaki blok: dersin tek cumlesi. Her sey OLCULEN genislige gore
    # ortalaniyor; sabit x ile yazilar birbirine giriyordu.
    sx, sg = px + pw - 24, 400
    som = sx - sg
    s2.yazi(d, (som + sg / 2, py + 82), "ÖN TEKERE", 24, (150, 155, 162),
            ortala=True)
    isaret = f"{on_ek:+.2f} kg".replace(".", ",")
    s2.yazi(d, (som + sg / 2, py + 108), isaret, 58, ust_renk, ortala=True)
    son = ("BİNER" if on_ek > 0.5 else ("ALIR" if on_ek < -0.2 else "ETKİ YOK"))
    s2.yazi(d, (som + sg / 2, py + 184), son, 28, (176, 182, 190), ortala=True)
    return im




# ---------------------------------------------------------------------------
#  YAN RUZGAR VE TIR
# ---------------------------------------------------------------------------
# Dis kaynak rakami YOK. Tek varsayim sahnedeki temel yatis (10 derece) ve
# TIR'in uzunlugu (16,6 m - _tir() ile ayni). Gerisi tureviyor.
#
# YAN RUZGARDA MOTOSIKLET RUZGARA DOGRU YATARAK DUZ GIDER.
# Yatisi ayakta tutan sey ruzgarin yan kuvvetidir; denge icin
#     yan kuvvet = agirlik * tan(yatis)
# yani YATIS, RUZGARIN OLCUSUDUR:
#     5 deg -> %9   8 -> %14   10 -> %18   15 -> %27   20 -> %36
#
# RUZGAR KESILIRSE yatisi dengeleyen kuvvet kaybolur ve motosiklet yatisin
# gosterdigi yone kayar. Ders 16/17/20'deki ayni formul:
#     a = g * tan(yatis)        -> HIZDAN BAGIMSIZ
#     10 derece -> 1,73 m/s^2 -> 1 sn 0,86 m, 1,5 sn 1,95 m
# Serit 4 m. Yani bir TIR'in ruzgar golgesinde 1,5 saniye, sen hicbir sey
# yapmadan seridin yarisini yer.
#
# TIR'I GECERKEN UC BOLGE:
#   1. Burun dalgasi  - TIR'in onu havayi iter, seni TIR'dan UZAGA atar
#   2. Golge          - TIR yan ruzgari keser, yatisin seni TIR'a CEKER
#   3. Kuyruk         - TIR bitince ruzgar bir anda geri doner, seni iter
# Sahnede bunlar "w" (etkin ruzgar carpani) ile modelleniyor.
#
# KURAL ISTISNASI: KURALLAR.md "yatan motosikletin yolu da bukulur" der.
# Burasi tek istisna - yatis donus uretmiyor, yan kuvveti dengeliyor.
# Motosiklet YATIK halde DUZ gidiyor ve bu dogru.
RUZGAR_YATIS = math.radians(10.0)       # temel yan ruzgarda yatis
RUZGAR_K = math.tan(RUZGAR_YATIS)       # yan kuvvet / agirlik
RUZGAR_HIZ = 80.0 / 3.6
RUZGAR_GECIKME = 0.45                   # surucunun yatisi duzeltme gecikmesi (sn)
RUZGAR_TIR_SERIT = -FREN_SERIT          # TIR karsi seritte

RUZGAR_NOKTA = {
    "yatar":   ("RÜZGÂRDA YATARAK DÜZ GİDERSİN", "yatış dönüş değil, denge"),
    "olcu":    ("YATIŞ RÜZGÂRIN ÖLÇÜSÜDÜR", "10° = ağırlığının %18'i"),
    "kesilme": ("RÜZGÂR KESİLİRSE", "1 saniyede 0,86 m yana"),
    "uc":      ("TIR'I GEÇERKEN ÜÇ BÖLGE", "iter · çeker · iter"),
    "geri":    ("KUYRUKTA RÜZGÂR GERİ DÖNER", "en sert vuruş burada"),
    "hazir":   ("GEVŞEK TUT, DİZLERİ SIK", "hızı düşür, gidonu kasma"),
}
RUZGAR_SIRA = list(RUZGAR_NOKTA)
RUZGAR_FAZ = [(4.0, "yatar")]


def ruzgar_faz_ayarla(metin):
    """sahne_fazlari: "4:yatar, 11:olcu, ..." """
    global RUZGAR_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in RUZGAR_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen ruzgar noktasi '{ad}'")
        f.append((float(t_str), ad))
    RUZGAR_FAZ = sorted(f)


def ruzgar_evre(t):
    ad, bas = RUZGAR_FAZ[0][1], RUZGAR_FAZ[0][0]
    for z, a in RUZGAR_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _ruzgar_carpan(tir_z):
    """Etkin yan ruzgar carpani. TIR'in neresindeysen ruzgar oyle."""
    if tir_z > 15.0:
        return 1.0, "acik"
    if tir_z > 6.0:
        return 1.28, "burun"              # burun dalgasi: TIR'dan uzaga iter
    if tir_z > -19.0:
        return 0.12, "golge"              # TIR ruzgari kesti
    if tir_z > -34.0:
        return 1.30, "kuyruk"             # ruzgar bir anda geri doner
    return 1.0, "acik"


def _ruzgar_an(anahtar, gecen):
    """(tir_z, yatis, kayma, bolge). Adim hangi ani anlatiyorsa oraya kilitli."""
    # Her adimda TIR ayni yolculugu yapiyor; adim sadece NEREDE duracagini
    # secip oraya kilitliyor ki mesaj her seferinde ekranda olsun.
    # 3,0'da golgenin daha basiydi ve sapma 0,08 m gorunuyordu - mesaji
    # tasimiyordu. 3,4 golgenin ortasi (sapma 0,28), 3,95 kuyruk.
    durak = {"yatar": None, "olcu": None, "kesilme": 4.5,
             "uc": None, "geri": 5.6, "hazir": None}.get(anahtar)
    sure = min(gecen, 4.2) if durak is None else min(gecen, durak)
    dt, t = 0.02, 0.0
    yat, h, y = RUZGAR_YATIS, 0.0, 0.0
    tir_z, bolge = 70.0, "acik"
    while t < sure:
        # 26 m/sn'de TIR yanimizdayken golge daha yeni basliyor ve sapma
        # birikmeden gecip gidiyordu; 17 m/sn ile golge ~1,5 sn suruyor.
        tir_z = 70.0 - 17.0 * t
        w, bolge = _ruzgar_carpan(tir_z)
        hedef = math.atan(RUZGAR_K * w)
        yat += (hedef - yat) * min(1.0, dt / RUZGAR_GECIKME)
        a = 9.81 * (math.tan(yat) - RUZGAR_K * w)
        h += a * dt
        y += h * dt
        t += dt
    if anahtar in ("yatar", "olcu", "hazir"):      # TIR yok, sakin ruzgar
        return 95.0, RUZGAR_YATIS, 0.0, "acik"
    return tir_z, yat, y, bolge


def _ruzgar_cizgi(d, kamera, yon, siddet=1.0):
    """Yandan gelen ruzgar: kesikli cizgiler + etiketli ok.

    Ilk surumde cizgiler panelin arkasinda kaliyor, sonra da asfaltin
    uzerinde soluk kaliyordu. Artik kalin, parlak ve ETIKETLI - rüzgarin
    nereden geldigi tahmine birakilmiyor."""
    c = (236, 246, 255)
    for i in range(5):
        yy = 900 + i * 86
        boy = 120 + 26 * i
        x0 = 24 if yon > 0 else G - 24
        for k in range(3):
            a = x0 + yon * k * (boy + 34)
            d.line([(a, yy), (a + yon * boy, yy + 11)], fill=(*c, 215), width=8)
    oy = 900 + 2 * 86
    ux = 24 + yon * 430
    d.polygon([(ux, oy - 22), (ux, oy + 36), (ux + yon * 46, oy + 7)],
              fill=(*c, 235))
    s2.yazi(d, (28 if yon > 0 else G - 210, oy - 74), "RÜZGÂR", 30, c)


def kare_ruzgar3b(t):
    """Yan ruzgarda YATIK ama DUZ giden motosiklet, ve TIR'in uc bolgesi."""
    anahtar, faz_bas = ruzgar_evre(t)
    etiket, aciklama = RUZGAR_NOKTA[anahtar]
    tir_z, yatis, kayma, bolge = _ruzgar_an(anahtar, max(0.0, t - faz_bas))
    aci = math.degrees(yatis)
    kuvvet = math.tan(abs(yatis))
    kesilme = 0.5 * 9.81 * math.tan(abs(yatis))        # 1 sn'de kac metre
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # Ruzgar SOLDAN geliyor, motosikleti saga itiyor; motosiklet SOLA yatiyor
    # (yatis > 0 = sola). Ruzgar kesilince o yatis onu SOLA, yani TIR'a ceker.
    x0 = FREN_SERIT - kayma

    global _ruz_s, _ruz_tek
    _ruz_s = (globals().get("_ruz_s", 0.0) + RUZGAR_HIZ / FPS) % 8.0
    _ruz_tek = (globals().get("_ruz_tek", 0.0)
                + RUZGAR_HIZ / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -20.0
    while z < 220:
        z2 = z + (6.0 if z < 90 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -20.0
        while zz < 120:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(-3, 18):
        zc = i * 8.0 - _ruz_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # Baslangic cizgisi: kaymanin ne kadar oldugu ancak referansla okunur
    zz = 2.0
    while zz < 46.0:
        s.yuzey([[FREN_SERIT - 0.12, 0.03, zz], [FREN_SERIT + 0.12, 0.03, zz],
                 [FREN_SERIT + 0.12, 0.03, zz + 1.6],
                 [FREN_SERIT - 0.12, 0.03, zz + 1.6]], (96, 170, 110), katman=2)
        zz += 3.4

    if -34.0 < tir_z < 110.0:
        _tir(s, RUZGAR_TIR_SERIT, tir_z)

    model, _, _ = motosiklet(0.0, _ruz_tek, 0.0)
    s.ekle(model, R=donus([0, 0, 1], yatis), t=[x0, 0.0, 0.0])

    kamera = Kamera([FREN_SERIT + 0.9, 5.6, -15.0],
                    [FREN_SERIT - 0.9, 1.0, 14.0], G, Y, fov=47)
    s.ciz(d, kamera, gok)

    # Ruzgar cizgileri: golgede neredeyse yok
    if bolge != "golge":
        _ruzgar_cizgi(d, kamera, +1)

    # --- 2B gostergeler -----------------------------------------------------
    bolge_renk = {"acik": TURUNCU, "burun": TURUNCU,
                  "golge": KIRMIZI, "kuyruk": KIRMIZI}[bolge]
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=bolge_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, bolge_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    d.rounded_rectangle([G - 336, 470, G - 72, 662], 18, fill=(0, 0, 0, 178),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 204, 478), "YATIŞ", 26, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 204, 506), f"{aci:.0f}°", 60, KREM, ortala=True)
    s2.yazi(d, (G - 204, 578), "yan kuvvet", 24, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 204, 604), f"ağırlığın %{kuvvet * 100:.0f}'i", 30,
            bolge_renk, ortala=True)

    px, py, pw = 62, 470, 468
    d.rounded_rectangle([px, py, px + pw, py + 318], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 12), "TIR'IN NERESİNDESİN", 26, (150, 155, 162))
    adlar = (("acik", "AÇIK YOL", "tam rüzgâr"),
             ("burun", "BURUN DALGASI", "TIR'dan uzağa iter"),
             ("golge", "RÜZGÂR GÖLGESİ", "yatışın TIR'a çeker"),
             ("kuyruk", "KUYRUK", "rüzgâr bir anda döner"))
    for i, (anh, ad, aciklama2) in enumerate(adlar):
        acik = anh == bolge
        yy = py + 50 + i * 50
        c = KIRMIZI if anh in ("golge", "kuyruk") else TURUNCU
        d.rounded_rectangle([px + 22, yy + 4, px + 34, yy + 34], 5,
                            fill=c if acik else (58, 64, 72))
        s2.yazi(d, (px + 50, yy), ad, 28, KREM if acik else (112, 120, 130))
        if acik:
            # sabit x'te "RÜZGÂR GÖLGESİ" ile ust uste biniyordu
            ax = px + 50 + d.textlength(ad, font=s2.font(28)) + 20
            s2.yazi(d, (ax, yy + 4), aciklama2, 23, (176, 182, 190))

    s2.yazi(d, (px + 22, py + 258), "rüzgâr şimdi kesilse 1 sn'de", 23,
            (140, 148, 158))
    s2.yazi(d, (px + 22, py + 282), f"{kesilme:.2f} m".replace(".", ","), 34,
            KIRMIZI if kesilme > 0.5 else TURUNCU)
    sap = f"{kayma:+.2f} m".replace(".", ",")
    g2 = d.textlength(sap, font=s2.font(34))
    s2.yazi(d, (px + pw - 24 - g2, py + 282), sap, 34,
            KIRMIZI if abs(kayma) > 0.35 else (176, 182, 190))
    s2.yazi(d, (px + pw - 24 - g2 - 120, py + 290), "sapma", 23, (140, 148, 158))
    return im




# ---------------------------------------------------------------------------
#  EGIM: YOKUS ASAGI, YOKUS YUKARI
# ---------------------------------------------------------------------------
# Dis kaynak rakami YOK. Varsayimlar ekranda ve ders 08/18/19 ile ayni:
# 1 sn tepki, duz yolda 7 m/s^2 fren, 250 kg motosiklet+surucu.
#
# Egim yercekiminin bir bilesenini yola katar: a_egim = g*sin(theta).
#   Fren ivmesi INISTE  a - g*sin(theta)   (azalir)
#              CIKISTA  a + g*sin(theta)   (artar)
#
# 70 km/h'de (duzde durma 46,5 m):
#   %6  egim: g*sin=0,59 -> inis 48,9 m (+2,5)  cikis 44,4 m (-2,1)
#   %10 egim: g*sin=0,98 -> inis 50,8 m (+4,4)  cikis 43,1 m (-3,3)
#   %15 egim: g*sin=1,46 -> inis 53,5 m (+7,1)  cikis 41,8 m (-4,6)
#   %20 egim: g*sin=1,92 -> inis 56,7 m (+10,2) cikis 40,6 m (-5,8)
# ASIMETRI: ayni egim inviste kaybettirdigi kadarini cikista kazandirmaz,
# cunku 1/(a-x) buyurken 1/(a+x) o kadar kuculmuyor. Yani egim her zaman
# aleyhine calisir.
#
# RAMPADA DURAN MOTOSIKLET: F = m*g*sin(theta)
#   250 kg -> %10: 244 N = 25 kgf | %15: 364 N = 37 kgf | %20: 481 N = 49 kgf
#
# SAHNE: yol gercekten egimli ciziliyor (zemin ve asfalt z ile alcalip
# yukseliyor), motosiklet egim acisi kadar one/arkaya yatiyor, kamera da
# egimi takip ediyor. Yola iki isaret dusuyor: kirmizi bant O EGIMDEKI
# durma mesafesi, beyaz cizgi DUZDE DURACAGIN yer. Aradaki fark okunuyor.
EGIM_TEPKI = 1.0
EGIM_IVME = 7.0
EGIM_KUTLE = 250.0
EGIM_HIZ = 70.0
EGIM_ORAN = 0.15                        # %15 - dag yolunda siradan

EGIM_NOKTA = {
    "nedir":  ("EĞİM YERÇEKİMİNİ KATAR", "a = g · sin(eğim)", -1),
    "ivme":   ("%15 İNİŞTE 1,46 m/s²", "frenin beşte biri gider", -1),
    "mesafe": ("46,5 → 53,5 METRE", "aynı hız, aynı fren, +7,1 m", -1),
    "vites":  ("UZUN İNİŞTE VİTES KÜÇÜLT", "fren dinlensin, ısınmasın", -1),
    "cikis":  ("YOKUŞ YUKARI KISALIR", "ama sadece 4,6 m", +1),
    "rampa":  ("RAMPADA 37 KİLO", "250 kg'ın %15'i seni geri iter", +1),
}
EGIM_SIRA = list(EGIM_NOKTA)
EGIM_FAZ = [(4.0, "nedir")]


def egim_faz_ayarla(metin):
    """sahne_fazlari: "4:nedir, 11:ivme, ..." """
    global EGIM_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in EGIM_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen egim noktasi '{ad}'")
        f.append((float(t_str), ad))
    EGIM_FAZ = sorted(f)


def egim_evre(t):
    ad, bas = EGIM_FAZ[0][1], EGIM_FAZ[0][0]
    for z, a in EGIM_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def egim_durma(kmh, isaret, oran=EGIM_ORAN):
    """isaret -1 inis (fren zayiflar), +1 cikis (guclenir), 0 duz."""
    v = kmh / 3.6
    ivme = EGIM_IVME + isaret * 9.81 * math.sin(math.atan(oran))
    return v * EGIM_TEPKI + v * v / (2 * ivme), ivme


def kare_egim3b(t):
    """Gercekten egimli yol: inis durma mesafesini uzatir, cikis kisaltir."""
    anahtar, _ = egim_evre(t)
    etiket, aciklama, isaret = EGIM_NOKTA[anahtar]
    th = math.atan(EGIM_ORAN)
    egim_a = 9.81 * math.sin(th)
    durma, ivme = egim_durma(EGIM_HIZ, isaret)
    duz, _ = egim_durma(EGIM_HIZ, 0)
    fark = durma - duz
    v = EGIM_HIZ / 3.6
    # isaret -1 inis: yol z arttikca ALCALIR, +1 cikis: yukselir.
    # Ilk surumde isaret ters konmustu, inis yokus yukari ciziliyordu.
    egy = isaret * math.tan(th)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    def yy(z):
        """Yol yuzeyinin z'deki yuksekligi."""
        return egy * z

    def nokta(mes):
        """Yol boyunca mes metre ilerideki (z, y)."""
        return mes * math.cos(th), yy(mes * math.cos(th))

    global _eg_s, _eg_tek
    _eg_s = (globals().get("_eg_s", 0.0) + v / FPS) % 8.0
    _eg_tek = (globals().get("_eg_tek", 0.0)
               + v / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    # Zemin 130 m'de biter: inişte otesinde vadi, cikista tepe ustu gokyuzu.
    z = -24.0
    while z < 130:
        z2 = z + 4.0
        a0, b0 = yy(z), yy(z2)
        s.yuzey([[-95, a0, z], [95, a0, z], [95, b0, z2], [-95, b0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, a0 + 0.01, z], [4.2, a0 + 0.01, z],
                 [4.2, b0 + 0.01, z2], [-4.2, b0 + 0.01, z2]], asfalt,
                katman=1)
        for yan in (-1, 1):
            s.yuzey([[yan * 4.0, a0 + 0.02, z], [yan * 3.86, a0 + 0.02, z],
                     [yan * 3.86, b0 + 0.02, z2], [yan * 4.0, b0 + 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    # UFUKTAKI TEPELER: dunya yuksekligi SABIT, egimle birlikte donmezler.
    # Sahnede duz bir referans olmadan egim hic okunmuyordu - cimen de yolla
    # birlikte egildigi icin her sey duz gorunuyordu.
    for hx, hz, hg, hd, hy in ((-62, 186, 118, 46, 15.0), (58, 198, 132, 50, 17.5),
                               (-6, 212, 150, 44, 11.0), (124, 176, 96, 40, 12.5)):
        _tepe(s, hx, hz, hg, hd, hy, (86, 104, 92))

    # YOL KENARI DIREKLERI: dunyaya DIK duruyorlar, yolla birlikte egilmiyorlar.
    # Egimi en net gosteren sey bu - direkle yol arasindaki aci okunuyor.
    # Tepeler tek basina zayif kaliyordu.
    for i in range(0, 11):
        zc = i * 11.0 - (_eg_s % 11.0)
        if zc < -2.0:
            continue
        s.kutu([4.85, yy(zc) + 0.60, zc], [0.11, 1.20, 0.11], (238, 238, 232))
        s.kutu([4.85, yy(zc) + 1.02, zc], [0.12, 0.17, 0.12], (196, 56, 46))

    for i in range(-3, 20):
        zc = i * 8.0 - _eg_s
        a0, b0 = yy(zc), yy(zc + 3.6)
        s.yuzey([[-0.11, a0 + 0.02, zc], [0.11, a0 + 0.02, zc],
                 [0.11, b0 + 0.02, zc + 3.6], [-0.11, b0 + 0.02, zc + 3.6]],
                (210, 210, 205), katman=2)

    # O egimdeki durma mesafesi: kirmizi kesikli bant
    m = 1.5
    while m < durma:
        m2 = min(m + 1.3, durma)
        z1, y1 = nokta(m)
        z2_, y2 = nokta(m2)
        s.yuzey([[FREN_SERIT - 0.95, y1 + 0.03, z1],
                 [FREN_SERIT + 0.95, y1 + 0.03, z1],
                 [FREN_SERIT + 0.95, y2 + 0.03, z2_],
                 [FREN_SERIT - 0.95, y2 + 0.03, z2_]], (178, 54, 46), katman=2)
        m += 2.6
    for mes, renk, en in ((durma, (226, 86, 74), 1.9), (duz, (238, 238, 232), 1.5)):
        z1, y1 = nokta(mes)
        z2_, y2 = nokta(mes + 0.45)
        s.yuzey([[FREN_SERIT - en, y1 + 0.032, z1], [FREN_SERIT + en, y1 + 0.032, z1],
                 [FREN_SERIT + en, y2 + 0.032, z2_], [FREN_SERIT - en, y2 + 0.032, z2_]],
                renk, katman=2)

    model, _, _ = motosiklet(0.0, _eg_tek, 0.0)
    s.ekle(model, R=donus([1, 0, 0], -isaret * th), t=[FREN_SERIT, 0.0, 0.0])

    # Kamera YANDAN. Arkadan bakinca kamera da egimle birlikte donuyor ve
    # yol dumduz okunuyordu - egim ancak disaridan bir referansla gorunur.
    # Yandan bakista yol kadraji capraz kesiyor, inis/cikis aninda belli.
    # Konum sayisal arandi: motosiklet kadrajda (~920, 1120) kalirken yolun
    # 55 m ilerisi de goruluyor. Ilk denemede motosiklet kadrajin 150 px
    # saginda kaliyordu.
    kamera = Kamera([FREN_SERIT - 6.0, yy(-14.0) + 3.4, -14.0],
                    [FREN_SERIT + 0.8, yy(16.0) + 0.9, 16.0], G, Y, fov=48)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    inis = isaret < 0
    ust_renk = KIRMIZI if inis else YESIL
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    d.rounded_rectangle([G - 330, 470, G - 72, 654], 18, fill=(0, 0, 0, 178),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 201, 478), "İNİŞ" if inis else "ÇIKIŞ", 28, ust_renk,
            ortala=True)
    s2.yazi(d, (G - 201, 512), f"%{EGIM_ORAN * 100:.0f}", 62, KREM, ortala=True)
    s2.yazi(d, (G - 201, 584), "fren ivmesi", 24, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 201, 610), f"{ivme:.2f}".replace(".", ",") + " m/s²", 32,
            ust_renk, ortala=True)

    px, py, pw = 62, 470, 470
    d.rounded_rectangle([px, py, px + pw, py + 330], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 12), f"70 km/h · DURMA MESAFESİ", 26,
            (150, 155, 162))
    s2.yazi(d, (px + 22, py + 42), "1 sn tepki · düzde 7 m/s² fren", 22,
            (124, 132, 142))
    bx, bw = px + 22, pw - 44
    olcek = max(durma, duz) * 1.1
    for i, (ad, deger, c) in enumerate(
            (("DÜZ YOL", duz, (218, 218, 212)),
             ("%15 " + ("İNİŞ" if inis else "ÇIKIŞ"), durma,
              (200, 70, 60) if inis else (96, 190, 120)))):
        y0 = py + 84 + i * 70
        s2.yazi(d, (bx, y0), ad, 26, (190, 196, 204))
        g = d.textlength(f"{deger:.1f} m".replace(".", ","), font=s2.font(26))
        s2.yazi(d, (bx + bw - g, y0), f"{deger:.1f} m".replace(".", ","), 26, c)
        d.rounded_rectangle([bx, y0 + 32, bx + bw * deger / olcek, y0 + 54], 5,
                            fill=c)
    # Etiket once sabit x'teydi ve "+7,1 m" ile bitisik yaziliyordu;
    # genislik olculup arkasina konuyor.
    fark_m = f"{fark:+.1f} m".replace(".", ",")
    s2.yazi(d, (bx, py + 232), fark_m, 42, KIRMIZI if inis else YESIL)
    s2.yazi(d, (bx + d.textlength(fark_m, font=s2.font(42)) + 20, py + 244),
            "daha geç durursun" if inis else "daha erken durursun", 26,
            (176, 182, 190))
    s2.yazi(d, (bx, py + 288),
            f"rampada tutma kuvveti: {EGIM_KUTLE * egim_a / 9.81:.0f} kgf "
            f"({EGIM_KUTLE:.0f} kg)", 24, (150, 158, 168))
    return im




# ---------------------------------------------------------------------------
#  NE KADAR ILERI BAKIYORSUN
# ---------------------------------------------------------------------------
# Dis kaynak rakami YOK. Varsayimlar ekranda ve ders 08/18 ile ayni:
# 1 sn tepki, 7 m/s^2 fren (kuru asfalt).
#
# BAKIS MESAFESI (n saniye ileri bakmak)  = n * v
# DURMA MESAFESI (ders 18)                = v*t_tepki + v^2/(2a)
# Bakis hizla DOGRUSAL buyur, durma hizin KARESIYLE. Yani sabit bir
# "x saniye ileri bak" aliskanligi hiz arttikca yetersizlesir.
#
# Esik noktasi kapali formulle cikiyor:
#   n*v = v*t_tepki + v^2/(2a)  ->  v = 2a*(n - t_tepki) = 14*(n-1)
#     2 saniye -> 14,0 m/s =  50,4 km/h'ye kadar yeter
#     3 saniye -> 28,0 m/s = 100,8 km/h'ye kadar
#     4 saniye -> 42,0 m/s = 151,2 km/h'ye kadar
#   Tersi: gereken saniye = 1 + v/14
#
# 90 km/h'de durma 69,6 m. Iki saniyelik bakis 50 m: 19,6 m EKSIK, yani
# gordugun yere duramiyorsun. Uc saniye 75 m, payin yalnizca 5,4 m.
#
# Sahne: yola iki sey ciziliyor - kirmizi kesikli bant DURMA mesafesi,
# parlak kapi ise NEREYE BAKTIGIN. Kapi bandin icinde kaliyorsa
# gordugun yere duramiyorsun demektir.
BAKIS_TEPKI = 1.0
BAKIS_IVME = 7.0
BAKIS_ESIK = ((2, 50.4), (3, 100.8), (4, 151.2))

BAKIS_NOKTA = {
    "metre":  ("SANİYEDE 25 METRE", "90 km/h böyle bir şey", 90.0, 2.0),
    "durma":  ("DURMAN 69,6 METRE", "1 sn tepki + 7 m/s² fren", 90.0, 2.0),
    "eksik":  ("2 SANİYE YETMİYOR", "50 m bakış, 69,6 m durma", 90.0, 2.0),
    "elli":   ("2 SANİYE 50 km/h'YE KADAR", "tam tamına yeter", 50.0, 2.0),
    "uc":     ("3 SANİYE 100'E KADAR", "90'da payın 5,4 m", 90.0, 3.0),
    "tara":   ("4 SANİYE VE TARAMA", "uzak → yakın → ayna → uzak", 90.0, 4.0),
}
BAKIS_SIRA = list(BAKIS_NOKTA)
BAKIS_FAZ = [(4.0, "metre")]


def bakis_faz_ayarla(metin):
    """sahne_fazlari: "4:metre, 11:durma, ..." """
    global BAKIS_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in BAKIS_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen bakis noktasi '{ad}'")
        f.append((float(t_str), ad))
    BAKIS_FAZ = sorted(f)


def bakis_evre(t):
    ad, bas = BAKIS_FAZ[0][1], BAKIS_FAZ[0][0]
    for z, a in BAKIS_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def bakis_durma(kmh):
    v = kmh / 3.6
    return v * BAKIS_TEPKI + v * v / (2 * BAKIS_IVME)


def _bakis_kapi(s, x, z, renk):
    """Yolun uzerine kurulan parlak kapi: suan NEREYE baktigin.

    Ilk surum ince ve alcakti; 50-100 m'de ufka karisip hic okunmuyordu.
    Direkler kalinlasti, yukseldi ve yola enine parlak bir bant eklendi -
    uzakta kapiyi degil banti goruyorsun."""
    for yan in (-1, 1):
        s.kutu([x + yan * 1.90, 1.30, z], [0.26, 2.60, 0.26], renk)
    s.kutu([x, 2.52, z], [4.06, 0.26, 0.22], renk)
    s.yuzey([[x - 1.95, 0.032, z - 0.35], [x + 1.95, 0.032, z - 0.35],
             [x + 1.95, 0.032, z + 0.35], [x - 1.95, 0.032, z + 0.35]],
            renk, katman=2)


def kare_bakis3b(t):
    """Yolda iki olcu: kirmizi bant DURMA mesafesi, parlak kapi BAKIS mesafesi."""
    anahtar, _ = bakis_evre(t)
    etiket, aciklama, kmh, saniye = BAKIS_NOKTA[anahtar]
    v = kmh / 3.6
    durma = bakis_durma(kmh)
    bakis = v * saniye
    pay = bakis - durma
    yeterli = pay >= 0.0
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _bak_s, _bak_tek
    _bak_s = (globals().get("_bak_s", 0.0) + v / FPS) % 8.0
    _bak_tek = (globals().get("_bak_tek", 0.0)
                + v / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -20.0
    while z < 400:
        z2 = z + (6.0 if z < 90 else 30.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -20.0
        while zz < 160:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(-3, 26):
        zc = i * 8.0 - _bak_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # DURMA mesafesi: serit ortasinda kirmizi kesikli bant.
    # Duz boyarsak yolu yeniden boyamis gibi oluyor; kesikli olunca olcu
    # oldugu okunuyor.
    zz = 1.5
    while zz < durma:
        z2 = min(zz + 1.3, durma)
        s.yuzey([[FREN_SERIT - 0.95, 0.03, zz], [FREN_SERIT + 0.95, 0.03, zz],
                 [FREN_SERIT + 0.95, 0.03, z2], [FREN_SERIT - 0.95, 0.03, z2]],
                (178, 54, 46), katman=2)
        zz += 2.6
    # Bandin bittigi yer: enine cizgi
    s.yuzey([[FREN_SERIT - 1.9, 0.031, durma],
             [FREN_SERIT + 1.9, 0.031, durma],
             [FREN_SERIT + 1.9, 0.031, durma + 0.40],
             [FREN_SERIT - 1.9, 0.031, durma + 0.40]], (226, 86, 74), katman=2)

    if bakis < 320.0:
        _bakis_kapi(s, FREN_SERIT, bakis, YESIL if yeterli else KIRMIZI)

    model, _, _ = motosiklet(0.0, _bak_tek, 0.0)
    s.ekle(model, t=[FREN_SERIT, 0.0, 0.0])

    # Kamera yuksek: bu dersin butun olayi 50-100 m'deki kapinin kirmizi
    # bandin icinde mi disinda mi oldugunu GORMEK. Alcak kamerada o mesafe
    # ufka sikisip okunmuyordu.
    # 12,5 m'ye cikarilinca kapi okundu ama motosiklet alt yazi bandinin
    # altina dustu. Kapi zaten buyutuldugu icin o kadar yuksege gerek yok:
    # 6,4 m hem motosikleti bandin ustunde tutuyor hem 100 m'yi gosteriyor.
    kamera = Kamera([FREN_SERIT + 0.7, 6.4, -18.5], [FREN_SERIT - 0.4, 0.7, 36.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if not yeterli else (
        TURUNCU if pay < 10.0 else YESIL)
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    d.rounded_rectangle([G - 330, 470, G - 72, 612], 18, fill=(0, 0, 0, 178),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 201, 482), f"{kmh:.0f}", 76, KREM, ortala=True)
    s2.yazi(d, (G - 201, 572), "km/h", 26, (150, 155, 160), ortala=True)

    px, py, pw = 62, 470, 480
    d.rounded_rectangle([px, py, px + pw, py + 352], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 12), "BAKIŞ ↔ DURMA", 26, (150, 155, 162))
    s2.yazi(d, (px + 22, py + 42), "1 sn tepki · 7 m/s² fren varsayıldı", 22,
            (124, 132, 142))

    bx, bw = px + 22, pw - 44
    olcek = max(durma, bakis) * 1.12
    for i, (ad, deger, c) in enumerate(
            ((f"DURMA", durma, (200, 70, 60)),
             (f"BAKIŞ  {saniye:.0f} sn", bakis, YESIL if yeterli else KIRMIZI))):
        yy = py + 84 + i * 72
        s2.yazi(d, (bx, yy), ad, 26, (190, 196, 204))
        g = d.textlength(f"{deger:.1f} m".replace(".", ","), font=s2.font(26))
        s2.yazi(d, (bx + bw - g, yy), f"{deger:.1f} m".replace(".", ","), 26, c)
        d.rounded_rectangle([bx, yy + 32, bx + bw * deger / olcek, yy + 56], 5,
                            fill=c)

    etik = (f"PAY +{pay:.1f} m" if yeterli else f"EKSİK {-pay:.1f} m")
    s2.yazi(d, (bx, py + 234), etik.replace(".", ","), 36,
            YESIL if yeterli else KIRMIZI)
    if not yeterli:
        uyari = "GÖRDÜĞÜNE DURAMAZSIN"
        ux = bx + d.textlength(etik.replace(".", ","), font=s2.font(36)) + 22
        ug = d.textlength(uyari, font=s2.font(24))
        d.rounded_rectangle([ux, py + 238, ux + ug + 22, py + 274], 8,
                            fill=(120, 26, 22, 235), outline=KIRMIZI, width=3)
        s2.yazi(d, (ux + 11, py + 243), uyari, 24, (255, 214, 210))

    s2.yazi(d, (bx, py + 288), "kaç saniye, hangi hıza kadar yeter:", 23,
            (140, 148, 158))
    pars = []
    for sn, lim in BAKIS_ESIK:
        pars.append(f"{sn} sn → {lim:.0f}".replace(".", ","))
    s2.yazi(d, (bx, py + 314), "   ·   ".join(pars) + " km/h", 24, KREM)
    return im




# ---------------------------------------------------------------------------
#  DURMA MESAFESI: HIZ IKIYE KATLANINCA
# ---------------------------------------------------------------------------
# Varsayimlar EKRANDA yazili ve ders 08 ile ayni: 1 sn tepki suresi,
# 7 m/s^2 fren ivmesi (kuru asfalt, yetkin surucu).
#
#   d = v*t_tepki + v^2/(2a)
#   Tepki parcasi hizla ORANTILI, fren parcasi hizin KARESIYLE buyur.
#     50 km/h -> 13,89 + 13,78 = 27,67 m
#     70 km/h -> 19,44 + 27,01 = 46,45 m
#     90 km/h -> 25,00 + 44,64 = 69,64 m
#
# DERSIN VURUCU RAKAMI:
#   50 ile giden tam 27,67 m'de duruyor. Ayni noktada 70 ile giden:
#     tepkide 19,44 m harcamis, frende 8,22 m kalmis
#     v = sqrt(19,44^2 - 2*7*8,22) = 16,22 m/s = 58,4 km/h
#   Yani 50'nin TAM DURDUGU yerde 70 hala 58 km/h yapiyor. Hiz %40 artti,
#   ama o noktadaki hiz sifirdan 58'e cikti.
#
# Sahne engeli tam 27,67 m'ye koyuyor: 50 ile giden burnu degdirmeden
# duruyor, 70 ile giden 58 km/h ile variyor.
DURMA_TEPKI = 1.0
DURMA_IVME = 7.0
DURMA_HEDEF = 27.67                     # 50 km/h'nin durma mesafesi (m)
DURMA_DONGU = 7.0

DURMA_NOKTA = {
    "iki":    ("İKİ PARÇA", "tepki + fren", 50.0),
    "kare":   ("FREN HIZIN KARESİYLE", "tepki ise orantılı", 50.0),
    "elli":   ("50 km/h → 27,7 m", "13,9 tepki + 13,8 fren", 50.0),
    "yetmis": ("70 km/h → 46,5 m", "19,4 tepki + 27,0 fren", 70.0),
    "carpma": ("50'NİN DURDUĞU YERDE", "70 hâlâ 58 km/h", 70.0),
    "secim":  ("HIZI GÖRÜŞÜNE GÖRE SEÇ", "göremediğin yere hız yok", 50.0),
}
DURMA_SIRA = list(DURMA_NOKTA)
DURMA_FAZ = [(4.0, "iki")]


def durma_faz_ayarla(metin):
    """sahne_fazlari: "4:iki, 11:kare, ..." """
    global DURMA_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in DURMA_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen durma noktasi '{ad}'")
        f.append((float(t_str), ad))
    DURMA_FAZ = sorted(f)


def durma_evre(t):
    ad, bas = DURMA_FAZ[0][1], DURMA_FAZ[0][0]
    for z, a in DURMA_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def durma_mesafe(kmh):
    """(tepki yolu, fren yolu, toplam) - varsayimlar ekranda yazili."""
    v = kmh / 3.6
    return v * DURMA_TEPKI, v * v / (2 * DURMA_IVME), \
        v * DURMA_TEPKI + v * v / (2 * DURMA_IVME)


def _durma_an(kmh, u):
    """(engele kalan mesafe, hiz m/s, evre). Engel tam DURMA_HEDEF'te."""
    v0 = kmh / 3.6
    if u < 1.2:                                   # yaklasma
        return DURMA_HEDEF + v0 * (1.2 - u), v0, "seyir"
    if u < 1.2 + DURMA_TEPKI:                     # tepki: hiz dusmuyor
        return DURMA_HEDEF - v0 * (u - 1.2), v0, "tepki"
    s = u - 1.2 - DURMA_TEPKI                     # fren
    dur_s = v0 / DURMA_IVME
    s = min(s, dur_s)
    v = v0 - DURMA_IVME * s
    kalan = DURMA_HEDEF - v0 * DURMA_TEPKI - (v0 * s - DURMA_IVME * s * s / 2)
    if kalan <= 0.0:                              # engele vardi
        carp = math.sqrt(max(0.0, v0 * v0 - 2 * DURMA_IVME
                             * (DURMA_HEDEF - v0 * DURMA_TEPKI)))
        return 0.0, carp, "carpma"
    return kalan, v, "fren"


def kare_durma3b(t):
    """Engel 27,7 m'de: 50 ile giden duruyor, 70 ile giden 58 km/h ile variyor."""
    anahtar, faz_bas = durma_evre(t)
    etiket, aciklama, kmh = DURMA_NOKTA[anahtar]
    u = (t - faz_bas) % DURMA_DONGU
    kalan, v, evre = _durma_an(kmh, u)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _dur_s, _dur_tek
    _dur_s = (globals().get("_dur_s", 0.0) + v / FPS) % 8.0
    _dur_tek = (globals().get("_dur_tek", 0.0)
                + v / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -20.0
    while z < 200:
        z2 = z + (6.0 if z < 90 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -20.0
        while zz < 110:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(-3, 16):
        zc = i * 8.0 - _dur_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # 50'nin durma noktasi yola isaretli: karsilastirmanin capasi bu
    isaret_z = kalan + 2.6
    if 0.0 < isaret_z < 90.0:
        for yan in (-1, 1):
            s.yuzey([[yan * 1.6, 0.03, isaret_z], [yan * 3.9, 0.03, isaret_z],
                     [yan * 3.9, 0.03, isaret_z + 0.45],
                     [yan * 1.6, 0.03, isaret_z + 0.45]], (96, 170, 110),
                    katman=2)

    # 4.4'te duran motosiklet, kamera acisindan aracin icine girmis gibi
    # goruluyordu ve "burnunu degdirmeden durur" mesajini zayiflatiyordu.
    arac_z = kalan + 5.6                       # engelin arkasi burnumuzdan
    if arac_z < 95.0:
        a = Sahne()
        _araba(a, 0.0, 0.0, (150, 56, 48))
        s.ekle(a, t=[FREN_SERIT, 0.0, arac_z])

    fren_g = 0.0 if evre in ("seyir", "tepki") else 1.0
    model, _, _ = motosiklet(fren_g, _dur_tek, 0.0)
    s.ekle(model, t=[FREN_SERIT, 0.0, 0.0])

    kamera = Kamera([FREN_SERIT + 0.6, 5.6, -15.5], [FREN_SERIT - 0.5, 0.8, 13.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    carpti = evre == "carpma"
    ust_renk = KIRMIZI if (carpti or anahtar in ("yetmis", "carpma")) else TURUNCU
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    h_renk = KIRMIZI if carpti else (YESIL if v < 0.3 else KREM)
    d.rounded_rectangle([G - 330, 470, G - 72, 648], 18, fill=(0, 0, 0, 178),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 201, 478), "HIZ", 26, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 201, 506), f"{v * 3.6:.0f}", 62, h_renk, ortala=True)
    s2.yazi(d, (G - 201, 578), "engele kalan", 24, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 201, 604), f"{kalan:.1f} m".replace(".", ","), 38,
            h_renk, ortala=True)

    px, py, pw = 62, 470, 470
    d.rounded_rectangle([px, py, px + pw, py + 326], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 12), "DURMA MESAFESİ", 26, (150, 155, 162))
    s2.yazi(d, (px + 22, py + 42), "1 sn tepki · 7 m/s² fren varsayıldı", 22,
            (124, 132, 142))

    bx, bw, olcek = px + 22, pw - 44, 50.0
    for i, hh in enumerate((50.0, 70.0)):
        tep, fre, top = durma_mesafe(hh)
        yy = py + 86 + i * 78
        aktif = abs(hh - kmh) < 1.0
        s2.yazi(d, (bx, yy), f"{hh:.0f} km/h", 27,
                KREM if aktif else (138, 146, 156))
        s2.yazi(d, (bx + 150, yy), f"{top:.1f} m".replace(".", ","), 27,
                TURUNCU if aktif else (138, 146, 156))
        yb = yy + 34
        d.rounded_rectangle([bx, yb, bx + bw * tep / olcek, yb + 26], 5,
                            fill=(92, 110, 132) if not aktif else (120, 146, 176))
        d.rounded_rectangle([bx + bw * tep / olcek, yb,
                             bx + bw * top / olcek, yb + 26], 5,
                            fill=(140, 60, 52) if not aktif else TURUNCU)
    # 50'nin durdugu nokta: iki cubugun uzerinden gecen dikey cizgi
    cx = bx + bw * DURMA_HEDEF / olcek
    d.line([(cx, py + 110), (cx, py + 230)], fill=(120, 220, 150, 245), width=4)
    s2.yazi(d, (bx, py + 250), "tepki", 23, (150, 170, 196))
    s2.yazi(d, (bx + 90, py + 250), "fren", 23, (214, 132, 120))
    if carpti:
        uyari = f"{v * 3.6:.0f} km/h ile ÇARPAR"
        ug = d.textlength(uyari, font=s2.font(27))
        d.rounded_rectangle([bx, py + 282, bx + ug + 26, py + 320], 8,
                            fill=(120, 26, 22, 235), outline=KIRMIZI, width=3)
        s2.yazi(d, (bx + 13, py + 287), uyari, 27, (255, 214, 210))
    elif v < 0.3:
        s2.yazi(d, (bx, py + 286), "DURDU", 30, YESIL)
    return im




# ---------------------------------------------------------------------------
#  VIRAJA FAZLA HIZLI GIRDIN
# ---------------------------------------------------------------------------
# Butun rakamlar turevdir, varsayimlar ekranda yazili (60 km/h, viraj 30
# derecelik yatisa gore kurulmus: R = v^2/(g*tan30) = 49 m).
#
# 1) YARICAP:  R = v^2 / (g * tan(yatis))
#      10 -> 160,6 m   20 -> 77,8 m   30 -> 49,0 m   40 -> 33,7 m
#    30'dan 10'a DOGRULMAK yaricapi 3,3 KATINA cikarir (49 -> 161 m).
#    30'dan 40'a YATMAK viraji %31 DARALTIR (49 -> 34 m).
#    Yani motosiklet hala donebilir - surucu birakmazsa.
#
# 2) PANIKTE DISARI KAYMA (ders 16'daki ayni formul):
#    a = g * (tan(tasarim) - tan(suanki)),  y = a*t^2/2,  HIZDAN BAGIMSIZ.
#      30 -> 20 : a=2,09  -> 1 sn 1,05 m
#      30 -> 10 : a=3,93  -> 1 sn 1,97 m, 1,5 sn 4,43 m
#    Serit 4 m, motosiklet orta cizgiden 2 m icerde: 10 dereceye dusmek
#    BIR SANIYEDE karsi seride tasirir. Panik zincirinin tamami bu.
#
# SAGA DONEN VIRAJ. Saga donende DISARI = SOLA, yani karsi serit tarafi -
# bu yuzden "disari kacmak" burada en tehlikeli yondur.
# Yatis isareti uc_boyut kuralina uyar: yatis > 0 SOLA. Saga yatista eksi.
HIZLI_V = 60.0 / 3.6
HIZLI_TASARIM = math.radians(30.0)      # virajin kuruldugu yatis
HIZLI_KAPPA = math.tan(HIZLI_TASARIM) * 9.81 / (HIZLI_V ** 2)
HIZLI_R = 1.0 / HIZLI_KAPPA             # ~49 m
HIZLI_ACI = {10: 160.6, 20: 77.8, 30: 49.0, 40: 33.7}

HIZLI_NOKTA = {
    "panik":  ("PANİK ZİNCİRİ", "gazı kes → doğrulur → dışarı"),
    "uc":     ("DOĞRULMAK VİRAJI AÇAR", "30°→10°: yarıçap 3,3 katı"),
    "daralt": ("YATMAK VİRAJI DARALTIR", "30°→40°: %31 daha dar"),
    "bakis":  ("BAKIŞINI ÇIKIŞA TAK", "oraya gidersin"),
    "fren":   ("YATIKKEN ÖN FREN YOK", "tutuşun 0,58'i zaten virajda"),
    "giris":  ("ASIL ÇÖZÜM GİRİŞTE", "yavaş gir, hızlı çık"),
}
HIZLI_SIRA = list(HIZLI_NOKTA)
HIZLI_FAZ = [(4.0, "panik")]


def hizli_faz_ayarla(metin):
    """sahne_fazlari: "4:panik, 11:uc, ..." """
    global HIZLI_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in HIZLI_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen hizli noktasi '{ad}'")
        f.append((float(t_str), ad))
    HIZLI_FAZ = sorted(f)


def hizli_evre(t):
    ad, bas = HIZLI_FAZ[0][1], HIZLI_FAZ[0][0]
    for z, a in HIZLI_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _hizli_aci(anahtar, gecen):
    """O anki yatis (derece). Adim ne anlatiyorsa motosiklet onu yapar."""
    if anahtar == "panik":                  # gazi kesti, motor dogruluyor
        return 30.0 + (10.0 - 30.0) * yumusak(min(1.0, (gecen - 1.2) / 1.3))
    if anahtar == "daralt":                 # daha cok yatiyor
        return 30.0 + (40.0 - 30.0) * yumusak(min(1.0, (gecen - 1.2) / 1.3))
    return 30.0


def _hizli_kayma(anahtar, gecen):
    """Tasarim cizgisinden yanal sapma (m). + = DISARI (karsi serit yonu).

    a = g*(tan(tasarim) - tan(suanki)) sayisal olarak iki kez integre
    ediliyor; yatis zamanla degistigi icin kapali formul yok."""
    if anahtar not in ("panik", "daralt"):
        return 0.0
    # Sapma gercekten boyle buyuyor ama adim 7 saniye surdugu icin
    # motosiklet kadrajdan cikiyordu (7,8 m). Gosterim suresi sinirli:
    # panik 3,2 sn'de 3,9 m (karsi seridin icinde), daralt 2,6 sn'de
    # 0,9 m (ice dogru). Sonrasi donuyor - mesaj zaten dusmus oluyor.
    gecen = min(gecen, 3.2 if anahtar == "panik" else 2.6)
    dt, t, h, y = 0.02, 0.0, 0.0, 0.0
    tan0 = math.tan(HIZLI_TASARIM)
    while t < gecen:
        a = 9.81 * (tan0 - math.tan(math.radians(_hizli_aci(anahtar, t))))
        h += a * dt
        y += h * dt
        t += dt
    return y


def kare_hizli3b(t):
    """Saga donen viraj: panik zinciri ve motosikletin hala donebildigi."""
    anahtar, faz_bas = hizli_evre(t)
    etiket, aciklama = HIZLI_NOKTA[anahtar]
    gecen = max(0.0, t - faz_bas)
    aci = _hizli_aci(anahtar, gecen)
    kayma = _hizli_kayma(anahtar, gecen)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    x0 = FREN_SERIT - kayma            # disari = sola = karsi serit yonu
    tasti = x0 < 0.0
    yaricap = HIZLI_V ** 2 / (9.81 * math.tan(math.radians(max(2.0, aci))))

    global _hiz_s, _hiz_tek
    _hiz_s = (globals().get("_hiz_s", 0.0) + HIZLI_V / FPS) % 8.0
    _hiz_tek = (globals().get("_hiz_tek", 0.0)
                + HIZLI_V / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    def kx(z):
        return 0.0 if z <= 0 else HIZLI_KAPPA * z * z / 2.0

    z = -14.0
    while z < 66:
        z2 = z + 3.0
        a, b = kx(z), kx(z2)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[a - 4.2, 0.01, z], [a + 4.2, 0.01, z],
                 [b + 4.2, 0.01, z2], [b - 4.2, 0.01, z2]], asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[a + yan * 4.0, 0.02, z], [a + yan * 3.86, 0.02, z],
                     [b + yan * 3.86, 0.02, z2], [b + yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-2, 14):
        zc = i * 8.0 - _hiz_s
        a, b = kx(zc), kx(zc + 3.6)
        s.yuzey([[a - 0.11, 0.02, zc], [a + 0.11, 0.02, zc],
                 [b + 0.11, 0.02, zc + 3.6], [b - 0.11, 0.02, zc + 3.6]],
                (210, 210, 205), katman=2)

    # Tasarim cizgisi: sapma ancak bir referansa gore okunur
    zz = 2.0
    while zz < 58.0:
        z2 = zz + 1.8
        s.yuzey([[kx(zz) + FREN_SERIT - 0.13, 0.03, zz],
                 [kx(zz) + FREN_SERIT + 0.13, 0.03, zz],
                 [kx(z2) + FREN_SERIT + 0.13, 0.03, z2],
                 [kx(z2) + FREN_SERIT - 0.13, 0.03, z2]],
                (86, 150, 96), katman=2)
        zz += 3.6

    model, _, _ = motosiklet(0.0, _hiz_tek, 0.0)
    s.ekle(model, R=donus([0, 0, 1], -math.radians(aci)), t=[x0, 0.0, 0.0])

    # Kamera motosikletin yanal kaymasini kismen takip eder. Sabit hedefle
    # bakilinca panikte motosiklet kadrajin sol kenarina yapisiyordu; tamamen
    # takip edilse bu sefer kayma hic okunmuyor.
    kamera = Kamera([0.6 + 0.6 * x0, 7.4, -20.0],
                    [kx(15.0) + 1.3 - 0.45 * kayma, 1.3, 15.0], G, Y, fov=46)
    s.ciz(d, kamera, gok)

    if anahtar == "bakis":                 # bakis virajin CIKISINA
        _bakis_oku(d, kamera, np.array([x0, 1.5, 1.2]),
                   np.array([kx(34.0) + 1.6, 0.1, 34.0]), YESIL)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if anahtar in ("panik", "uc", "fren") else YESIL
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    # Sag: yatis ve o yatisin cizdigi yaricap
    d.rounded_rectangle([G - 340, 470, G - 72, 658], 18, fill=(0, 0, 0, 178),
                        outline=(92, 102, 112), width=4)
    a_renk = YESIL if aci >= 28 else (TURUNCU if aci >= 18 else KIRMIZI)
    s2.yazi(d, (G - 206, 478), "YATIŞ", 26, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 206, 508), f"{aci:.0f}°", 60, a_renk, ortala=True)
    s2.yazi(d, (G - 206, 580), "çizdiği yarıçap", 24, (150, 155, 162),
            ortala=True)
    s2.yazi(d, (G - 206, 608), f"{yaricap:.0f} m", 42, a_renk, ortala=True)

    # Sol: yatis -> yaricap tablosu ve cizgiden sapma
    # Panel 404 genisti: "ÇİZGİDEN SAPMA" ile "KARŞI ŞERİT" ayni satira
    # sigmiyordu, uyariyi nereye koysam bir seyin ustune biniyordu.
    px, py, pw = 62, 470, 470
    d.rounded_rectangle([px, py, px + pw, py + 336], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 12), "YATIŞ → YARIÇAP", 26, (150, 155, 162))
    s2.yazi(d, (px + 22, py + 40), "60 km/h · viraj 30° için kurulmuş", 22,
            (124, 132, 142))
    for i, (a_deg, rr) in enumerate(sorted(HIZLI_ACI.items())):
        yy = py + 78 + i * 40
        c = KIRMIZI if a_deg < 20 else (YESIL if a_deg >= 30 else TURUNCU)
        vurgu = abs(aci - a_deg) < 5
        s2.yazi(d, (px + 22, yy), f"{a_deg}°", 27,
                KREM if vurgu else (150, 158, 168))
        d.rounded_rectangle([px + 78, yy + 5, px + 78 + 150 * (33.7 / rr),
                             yy + 27], 5, fill=c if vurgu else (62, 68, 76))
        s2.yazi(d, (px + 240, yy), f"{rr:.0f} m".replace(".0", ""), 27,
                c if vurgu else (150, 158, 168))

    sapma_renk = KIRMIZI if (tasti or kayma > 1.2) else (
        TURUNCU if kayma > 0.4 else YESIL)
    s2.yazi(d, (px + 22, py + 252), "ÇİZGİDEN SAPMA", 24, (150, 155, 162))
    deger = f"{kayma:+.2f} m".replace(".", ",")
    s2.yazi(d, (px + 22, py + 280), deger, 36, sapma_renk)
    if tasti:
        # Uyariyi once sabit x'e, sonra saga dayali koydum; ikisinde de bir
        # seyin ustune bindi. Artik DEGERIN genisligi olculup hemen
        # arkasina konuyor - cakismasi mumkun degil.
        uyari = "KARŞI ŞERİT"
        ux = px + 22 + d.textlength(deger, font=s2.font(36)) + 24
        ug = d.textlength(uyari, font=s2.font(26))
        d.rounded_rectangle([ux, py + 282, ux + ug + 24, py + 320], 8,
                            fill=(120, 26, 22, 235), outline=KIRMIZI, width=3)
        s2.yazi(d, (ux + 12, py + 287), uyari, 26, (255, 214, 210))
    return im




# ---------------------------------------------------------------------------
#  KAYGAN YAMALAR (yol yuzeyi tuzaklari)
# ---------------------------------------------------------------------------
# DERSTE YUZEYLER ICIN SURTUNME RAKAMI YOK - bilerek.
# Kaynaklar (FEMA yol guvenligi bolumu, Tayvan rogar kapagi calismalari,
# pavement marking skid resistance derlemeleri) ayni NITEL seyde birlesiyor:
# ince boya cizgileri ve dokme/pik demir rogar kapaklari ISLAKKEN cevre
# asfalttan daha az tutar. Ama olcu birimleri tutmuyor (kimi BPN, kimi DFT,
# kimi mu) ve ayni yuzey icin kaynaktan kaynaga cok degisiyor; "islak boyada
# mu=0,3" gibi bir sayi KULLANILMIYOR.
#
# KULLANILAN RAKAMLARIN HEPSI TUREVDIR:
# 1) Sabit virajda yanal kuvvet W*tan(yatis), dusey yuk W. Yolun vermesi
#    gereken tutunma katsayisi tam tan(yatis)'tir - agirliktan, lastikten,
#    hizdan BAGIMSIZ.  0->0,00  10->0,18  20->0,36  30->0,58  40->0,84
# 2) "Virajda motoru dikleştir" tavsiyesinin bedeli. Yatista kappa =
#    tan(L)*g/v^2 oldugu icin diklesince kaybolan yanal ivme
#        a = kappa*v^2 = g*tan(L)
#    yani HIZDAN BAGIMSIZ. y = a*t^2/2:
#        15 derece -> 1,31 m   20 -> 1,79 m   25 -> 2,29 m   30 -> 2,83 m
#    Hangi hizda olursan ol, 20 dereceden dik durusa gecmek bir saniyede
#    1,8 m disari atar. Bu yuzden dogru cevap "virajin ortasinda dikleş"
#    degil, "cizgini virajdan ONCE sec"tir.
#
# SAHNE KURALA UYAR: motosiklet DUZ yolda DIK gider (KURALLAR.md: yatan
# motosikletin yolu da bukulur - duz yolda yatirmak yanlis olurdu).
# Yerel yamalardan serit icinde kayarak kacinir, serit boyu uzanan
# yamalardan (yaya cizgisi, cakil) dik gecer. Yatis-mu iliskisi HUD'daki
# cubuk grafiginde duruyor.
# Hiz 60'tan 45'e indirildi: 60 km/h'de yama yakin kadrajda saniyede bir
# gecip gidiyor, okunacak zaman kalmiyordu.
ZEMIN_DONGU = 3.6                       # yamalar arasi sure (sn)
ZEMIN_HIZ = 45.0 / 3.6
ZEMIN_ARA = ZEMIN_DONGU * ZEMIN_HIZ     # iki yama arasi mesafe (m)
ZEMIN_KAYMA = 1.15                      # serit ici kacinma mesafesi (m)
ZEMIN_MU = ((0, 0.00), (10, 0.18), (20, 0.36), (30, 0.58), (40, 0.84))

ZEMIN_TUZAK = ("rogar", "boya", "mazot", "cakil", "plaka")
ZEMIN_AD = {
    "rogar": ("RÖGAR KAPAĞI", True),
    "boya":  ("YOL ÇİZGİSİ", False),
    "mazot": ("MAZOT / YAĞ", True),
    "cakil": ("ÇAKIL", False),
    "plaka": ("DEMİR PLAKA", True),
}

ZEMIN_NOKTA = {
    "gor":   ("ERKEN GÖR", "rögar · boya · plaka · mazot · çakıl"),
    "cizgi": ("ÇİZGİNİ ÖNCEDEN SEÇ", "üstünde düzeltme yapma"),
    "ister": ("YATIŞ TUTUŞ İSTER", "gereken μ = tan(yatış)"),
    "dik":   ("DİK DURUŞTA 0,00", "20°'de 0,36 ister"),
    "bedel": ("DİKLEŞMENİN BEDELİ", "20°'den: 1 saniye = 1,8 m dışarı"),
    "sabit": ("ÜSTÜNDE SABİT KAL", "gaz sabit · fren yok · kavrama gevşek"),
}
ZEMIN_SIRA = list(ZEMIN_NOKTA)
ZEMIN_FAZ = [(4.0, "gor")]


def zemin_faz_ayarla(metin):
    """sahne_fazlari: "4:gor, 11:cizgi, ..." """
    global ZEMIN_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in ZEMIN_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen zemin noktasi '{ad}'")
        f.append((float(t_str), ad))
    ZEMIN_FAZ = sorted(f)


def zemin_evre(t):
    ad, bas = ZEMIN_FAZ[0][1], ZEMIN_FAZ[0][0]
    for z, a in ZEMIN_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _disk(s, x, z, r, renk, n=16, y=0.021):
    p = [[x + r * math.cos(2 * math.pi * i / n), y,
          z + r * math.sin(2 * math.pi * i / n)] for i in range(n)]
    s.yuzey(p, renk, katman=2)


def _tuzak(s, tur, x, z):
    """Seride dusen kaygan yama. Hepsi asfaltin ustune cizilir (katman 2)."""
    if tur == "rogar":
        _disk(s, x, z, 0.42, (70, 66, 62))
        _disk(s, x, z, 0.34, (98, 94, 88), y=0.022)
        for i in range(6):
            a = 2 * math.pi * i / 6
            _disk(s, x + 0.20 * math.cos(a), z + 0.20 * math.sin(a), 0.045,
                  (60, 56, 52), n=8, y=0.023)
    elif tur == "boya":                     # yaya gecidi: serit boyu uzanir
        for i in range(5):
            zz = z - 1.8 + i * 0.95
            s.yuzey([[x - 2.1, 0.021, zz], [x + 2.1, 0.021, zz],
                     [x + 2.1, 0.021, zz + 0.50], [x - 2.1, 0.021, zz + 0.50]],
                    (230, 230, 224), katman=2)
    elif tur == "mazot":
        p = [(0.0, 1.9), (0.9, 1.0), (1.1, -0.5), (0.4, -1.8), (-0.6, -1.4),
             (-1.0, 0.1), (-0.8, 1.3)]
        s.yuzey([[x + a, 0.021, z + b] for a, b in p], (42, 42, 46), katman=2)
        p2 = [(0.0, 1.1), (0.5, 0.4), (0.36, -0.8), (-0.4, -0.6), (-0.5, 0.5)]
        s.yuzey([[x + a, 0.022, z + b] for a, b in p2], (58, 50, 66), katman=2)
    elif tur == "cakil":                    # serit boyu serpilmis
        rnd = 12345
        for i in range(130):
            rnd = (rnd * 1103515245 + 12345) % 2147483648
            ax = ((rnd >> 7) % 1000) / 1000.0 * 3.8 - 1.9
            rnd = (rnd * 1103515245 + 12345) % 2147483648
            az = ((rnd >> 7) % 1000) / 1000.0 * 4.4 - 2.2
            _disk(s, x + ax, z + az, 0.055, (152, 146, 134), n=6)
    else:                                   # plaka
        s.yuzey([[x - 1.25, 0.021, z - 1.5], [x + 1.25, 0.021, z - 1.5],
                 [x + 1.25, 0.021, z + 1.5], [x - 1.25, 0.021, z + 1.5]],
                (130, 132, 136), katman=2)
        for ax in (-1.05, 1.05):
            for az in (-1.28, 1.28):
                _disk(s, x + ax, z + az, 0.08, (90, 92, 96), n=8, y=0.022)


def _zemin_kayma(z, kacinilir):
    """Yerel yamaya yaklasirken serit ici yanal kacinma (0..1)."""
    if not kacinilir:
        return 0.0
    if z > 26.0 or z < -7.0:
        return 0.0
    if z > 16.0:
        return yumusak((26.0 - z) / 10.0)
    if z > -2.0:
        return 1.0
    return yumusak((z + 7.0) / 5.0)


def kare_zemin3b(t):
    """Serit uzerine dusen kaygan yamalar: kacinilabilen ve kacinilamayan."""
    anahtar, _ = zemin_evre(t)
    etiket, aciklama = ZEMIN_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    dongu = int(t // ZEMIN_DONGU)
    u = t % ZEMIN_DONGU
    tur = ZEMIN_TUZAK[dongu % len(ZEMIN_TUZAK)]
    onceki = ZEMIN_TUZAK[(dongu - 1) % len(ZEMIN_TUZAK)]
    yama_z = ZEMIN_ARA - ZEMIN_HIZ * u
    onceki_z = yama_z - ZEMIN_ARA

    kacinilir = ZEMIN_AD[tur][1]
    kayma = ZEMIN_KAYMA * _zemin_kayma(yama_z, kacinilir)
    x0 = FREN_SERIT + kayma

    global _zem_s, _zem_tek
    _zem_s = (globals().get("_zem_s", 0.0) + ZEMIN_HIZ / FPS) % 8.0
    _zem_tek = (globals().get("_zem_tek", 0.0)
                + ZEMIN_HIZ / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -20.0
    while z < 200:
        z2 = z + (6.0 if z < 90 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -20.0
        while zz < 110:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(-3, 16):
        zc = i * 8.0 - _zem_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # Iki yama birden: biri yaklasirken oteki arkada kaliyor, kadraj bosalmiyor
    if -9.0 < onceki_z < 95.0:
        _tuzak(s, onceki, FREN_SERIT, onceki_z)
    if -9.0 < yama_z < 95.0:
        _tuzak(s, tur, FREN_SERIT, yama_z)

    model, _, _ = motosiklet(0.0, _zem_tek, 0.0)
    s.ekle(model, t=[x0, 0.0, 0.0])

    kamera = Kamera([FREN_SERIT + 0.6, 5.4, -16.0], [FREN_SERIT - 0.5, 0.6, 13.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = YESIL if anahtar in ("dik", "sabit") else (
        KIRMIZI if anahtar == "bedel" else TURUNCU)
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    # Yatis -> gereken tutus cubuklari. Dersin tek rakam kaynagi bu grafik.
    gx, gy, gw = G - 372, 470, 300
    d.rounded_rectangle([gx, gy, gx + gw, gy + 286], 16, fill=(0, 0, 0, 180),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (gx + 20, gy + 12), "GEREKEN TUTUŞ μ", 24, (150, 155, 162))
    s2.yazi(d, (gx + 20, gy + 40), "μ = tan(yatış)", 23, (124, 132, 142))
    for i, (aci, mu) in enumerate(ZEMIN_MU):
        yy = gy + 78 + i * 40
        c = YESIL if mu < 0.10 else (TURUNCU if mu < 0.50 else KIRMIZI)
        s2.yazi(d, (gx + 20, yy), f"{aci}°", 26, (190, 196, 204))
        d.rounded_rectangle([gx + 74, yy + 4, gx + 74 + 150 * mu, yy + 26], 5,
                            fill=c)
        s2.yazi(d, (gx + 232, yy), f"{mu:.2f}".replace(".", ","), 26, c)

    px, py, pw = 62, 470, 418
    d.rounded_rectangle([px, py, px + pw, py + 392], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 14), "KAYGAN YAMA", 26, (150, 155, 162))
    for i, k in enumerate(ZEMIN_TUZAK):
        acik = k == tur
        yy = py + 54 + i * 52
        d.rounded_rectangle([px + 22, yy + 4, px + 34, yy + 34], 5,
                            fill=TURUNCU if acik else (58, 64, 72))
        s2.yazi(d, (px + 50, yy), ZEMIN_AD[k][0], 29,
                KREM if acik else (112, 120, 130))
    durum, dr = (("ŞERİT İÇİNDE KAÇIN", YESIL) if kacinilir
                 else ("KAÇINILMAZ — DİK GEÇ", TURUNCU))
    s2.yazi(d, (px + 22, py + 330), durum, 28, dr)
    return im


# ---------------------------------------------------------------------------
# Kaynak: Indiana DOT metrik geometrik tasarim boluму (AASHTO Green Book
# tablosundan): 90 km/h tasarim hizi icin GECIS GORUS MESAFESI 615 m,
# 100 km/h icin 670 m. Ayni belge gecilen araci 73, gecen araci 88 km/h
# alir. MUTCD'nin "sollama yasak" seridi cizme esigi daha dusuktur
# (90 km/h icin 280 m) ve tasarim degeriyle ayni sey DEGILDIR.
#
# SAHNEDEKI HESAP (varsayimlar ekranda yazili):
#   gecilecek bagil yol = 20 m geri bosluk + 16 m TIR + 20 m on bosluk = 56 m
#   sure = 56 / (hiz farki)
#   gereken bos yol = (bizim hiz + karsi hiz) * sure
#     90 ile 70'i gecerken, karsidan 90: dv=20 -> 10.1 sn -> 504 m
#     90 ile 80'i gecerken, karsidan 90: dv=10 -> 20.2 sn -> 1008 m
# Kendi hesabimiz 504 m, standart 615 m: ayni mertebe, bizimki daha cimri
# varsayimlarla. Derste ikisi birlikte veriliyor, biri otekinin yerine
# gecmiyor.
SOLLAMA_DONGU = 14.0
SOLLAMA_GERI, SOLLAMA_TIR, SOLLAMA_ON = 20.0, 16.0, 20.0
SOLLAMA_STANDART = 615.0        # 90 km/h icin yol tasarim degeri (m)

SOLLAMA_NOKTA = {
    "geri":     ("ÖNCE GERİ ÇEKİL", "hem görürsün hem hız alırsın", (90, 70, 90)),
    "hesap":    ("90 İLE 70'İ GEÇMEK", "10 saniye · 504 metre", (90, 70, 90)),
    "az":       ("HIZ FARKI 10 İSE", "20 saniye · 1 kilometre", (90, 80, 90)),
    "standart": ("YOL STANDARDI 615 m", "90 km/h için gereken görüş", (90, 70, 90)),
    "kor":      ("DÜZ ÇİZGİ VARSA YOK", "viraj · tepe · kavşak", (90, 70, 90)),
    "donus":    ("İKİ FARINI AYNADA GÖR", "sonra şeride gir", (90, 70, 90)),
}
SOLLAMA_SIRA = list(SOLLAMA_NOKTA)
SOLLAMA_FAZ = [(4.0, "geri")]


def sollama_faz_ayarla(metin):
    """sahne_fazlari: "4:geri, 11:hesap, ..." """
    global SOLLAMA_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in SOLLAMA_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen sollama noktasi '{ad}'")
        f.append((float(t_str), ad))
    SOLLAMA_FAZ = sorted(f)


def sollama_evre(t):
    ad, bas = SOLLAMA_FAZ[0][1], SOLLAMA_FAZ[0][0]
    for z, a in SOLLAMA_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _sollama_hesap(bizim, onun, karsi):
    """(hiz_farki, sure, bizim_yol, karsi_yol, gereken). Varsayimlar yukarida."""
    dv = (bizim - onun) / 3.6
    yol = SOLLAMA_GERI + SOLLAMA_TIR + SOLLAMA_ON
    sure = yol / dv
    biz = bizim / 3.6 * sure
    kars = karsi / 3.6 * sure
    return (bizim - onun), sure, biz, kars, biz + kars


def _sollama_hareket(u):
    """(tirin bagil z'si, bizim yanal konum). Biz z=0'da duruyoruz, TIR akiyor."""
    def ara(a, b, p):
        return a + (b - a) * yumusak(min(1.0, max(0.0, p)))

    if u < 2.5:
        tz = 12.0
    elif u < 4.5:
        tz = ara(12.0, 28.0, (u - 2.5) / 2.0)
    elif u < 6.0:
        tz = 28.0
    elif u < 10.0:
        tz = ara(28.0, -22.0, (u - 6.0) / 4.0)
    elif u < 12.0:
        tz = ara(-22.0, -44.0, (u - 10.0) / 2.0)
    else:
        tz = ara(-44.0, -72.0, (u - 12.0) / 2.0)

    if u < 4.6:
        x = FREN_SERIT
    elif u < 6.0:
        x = ara(FREN_SERIT, -FREN_SERIT, (u - 4.6) / 1.4)
    elif u < 10.6:
        x = -FREN_SERIT
    elif u < 12.0:
        x = ara(-FREN_SERIT, FREN_SERIT, (u - 10.6) / 1.4)
    else:
        x = FREN_SERIT
    return tz, x


def _tir(s, x, z, renk=(206, 207, 210)):
    """16 m'lik cekici + dorse. Sollama hesabinin '16 m'si bu."""
    s.kutu([x, 1.65, z + 6.2], [2.45, 2.30, 3.40], renk)            # cekici
    s.kutu([x, 2.70, z + 6.9], [2.30, 0.60, 1.90], (40, 44, 50))    # ust spoyler
    s.kutu([x, 1.40, z + 7.9], [2.36, 0.90, 0.10], (36, 46, 60))    # on cam
    s.kutu([x, 2.30, z - 2.2], [2.50, 2.90, 13.0], (232, 232, 228))  # dorse
    s.kutu([x, 0.72, z - 2.2], [2.30, 0.46, 12.6], (52, 54, 58))
    # Arka kapak: en cok gorulen yuz bu, duz beyaz levha gibi kaliyordu
    s.kutu([x, 2.30, z - 8.72], [0.06, 2.70, 0.06], (176, 178, 180))
    for yan in (-1, 1):
        s.kutu([x + yan * 1.14, 2.30, z - 8.72], [0.06, 2.70, 0.06],
               (176, 178, 180))
    s.kutu([x, 3.55, z - 8.72], [2.44, 0.08, 0.06], (176, 178, 180))
    s.kutu([x, 0.78, z - 8.6], [2.40, 0.40, 0.12], (198, 52, 44))   # arka stop
    # Tekerlekler once x +-1.10'daydi; dorse 2.50 genis oldugu icin yandan
    # bakista govdenin arkasinda kaliyor ve TIR tekerleksiz gorunuyordu.
    for yan in (-1, 1):
        for dz in (6.6, -0.6, -2.4, -7.4):
            s.kutu([x + yan * 1.24, 0.54, z + dz], [0.34, 1.08, 1.08],
                   (26, 26, 28))
            s.kutu([x + yan * 1.26, 0.54, z + dz], [0.04, 0.52, 0.52],
                   (148, 150, 154))                      # jant


def kare_sollama3b(t):
    """Alcak takip gorusu: TIR'i sollama ve bunun gercekten istedigi bos yol."""
    anahtar, faz_bas = sollama_evre(t)
    etiket, aciklama, hizlar = SOLLAMA_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    kor = anahtar == "kor"
    u = t % SOLLAMA_DONGU
    tir_z, x0 = _sollama_hareket(u)
    if kor:                       # duz cizgi varken sollama YOK: seritte kal
        tir_z, x0 = 26.0, FREN_SERIT

    dv, sure, biz_yol, kars_yol, gereken = _sollama_hesap(*hizlar)

    global _sol_s, _sol_tek
    _sol_s = (globals().get("_sol_s", 0.0) + 25.0 / FPS) % 8.0
    _sol_tek = (globals().get("_sol_tek", 0.0)
                + 25.0 / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -24.0
    while z < 220:
        z2 = z + (6.0 if z < 100 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -24.0
        while zz < 120:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2

    # Orta cizgi: normalde kesik, "kor" adiminda DUZ - gercek dunyadaki isaret
    if kor:
        zz = -24.0
        while zz < 130:
            z2 = zz + 6.0
            s.yuzey([[-0.13, 0.02, zz], [0.13, 0.02, zz], [0.13, 0.02, z2],
                     [-0.13, 0.02, z2]], (236, 232, 206), katman=2)
            zz = z2
    else:
        for i in range(-3, 18):
            zc = i * 8.0 - _sol_s
            s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                     [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                    (210, 210, 205), katman=2)

    if -30.0 < tir_z < 120.0:
        _tir(s, FREN_SERIT, tir_z)

    model, _, _ = motosiklet(0.0, _sol_tek, 0.0)
    s.ekle(model, t=[x0, 0.0, 0.0])

    kamera = Kamera([0.9 + 0.5 * x0, 5.4, -16.0], [x0 * 0.35, 0.8, 15.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if anahtar in ("az", "kor") else TURUNCU
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    px, py, pw = 62, 470, 560
    d.rounded_rectangle([px, py, px + pw, py + 346], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    sag = px + pw - 24

    def _sagda(metin, punto, y, c):
        g = d.textlength(metin, font=s2.font(punto))
        s2.yazi(d, (sag - g, y), metin, punto, c)

    # Hiz cifti once buyuk rakamin saginda duruyordu; "1008 m" genisleyince
    # ust uste biniyordu. Artik kendi satirinda.
    s2.yazi(d, (px + 24, py + 14), "GEREKEN BOŞ YOL", 26, (150, 155, 162))
    s2.yazi(d, (px + 24, py + 44), f"{gereken:.0f} m", 76,
            KIRMIZI if gereken > 700 else TURUNCU)
    s2.yazi(d, (px + 24, py + 124),
            f"{hizlar[0]} ile {hizlar[1]} · fark {dv:.0f} km/h · "
            f"{sure:.1f} sn".replace(".", ","), 27, KREM)

    # Semayla: gereken yolun ne kadari bizim, ne kadari karsidan gelenin
    bx, by, bw, bh = px + 24, py + 166, pw - 48, 38
    olcek = max(gereken, SOLLAMA_STANDART)
    w1 = bw * biz_yol / olcek
    w2 = bw * kars_yol / olcek
    d.rounded_rectangle([bx, by, bx + bw, by + bh], 8, fill=(30, 34, 40, 230),
                        outline=(78, 86, 96), width=3)
    d.rectangle([bx + 3, by + 3, bx + w1, by + bh - 3], fill=TURUNCU)
    d.rectangle([bx + w1, by + 3, bx + w1 + w2 - 3, by + bh - 3], fill=MAVI)
    s2.yazi(d, (bx, by + 46), f"BİZ {biz_yol:.0f} m", 26, TURUNCU)
    _sagda(f"KARŞI {kars_yol:.0f} m", 26, by + 46, MAVI)

    sy = by + 92
    d.line([(bx + bw * SOLLAMA_STANDART / olcek, by - 10),
            (bx + bw * SOLLAMA_STANDART / olcek, by + bh + 10)],
           fill=(236, 232, 206, 240), width=4)
    s2.yazi(d, (bx, sy), "yol standardı 90 km/h", 26, (190, 196, 204))
    _sagda(f"{SOLLAMA_STANDART:.0f} m", 26, sy, (236, 232, 206))
    s2.yazi(d, (bx, sy + 34),
            "20 m geri + 16 m TIR + 20 m ön", 23, (124, 132, 142))
    return im




# ---------------------------------------------------------------------------
#  SERIT ICI KONUM
# ---------------------------------------------------------------------------
# Kaynaklar: MSF surucu el kitabi (seridi uc esit parcaya bol), Florida ve
# Idaho motosiklet el kitaplari, Motorcycle Riders Hub (UK).
# Uzerinde birlestikleri:
#   1. Serit uc parcaya bolunur: sol - orta - sag.
#   2. Konumu degistirmenin sebeplerinden biri GORUS HATTINI UZATMAK'tir.
#   3. Viraja yaklasirken virajin DISINA gecilir; Florida el kitabi bunu
#      saga donen viraj icin acikca soyluyor, UK kaynagi sola donen viraj
#      icin ayna goruntusunu veriyor. Ikisi ayni ilke.
# ONEMLI DUZELTME: "seridin ortasi yaglidir, ortadan kacin" yaygin bir
# inanis ama Idaho el kitabi acikca "seridin hicbir kismindan kacinmak
# gerekmez - orta dahil" diyor. Derste kural degil, ZEMINE BAK deniyor.
#
# GEOMETRI (sahnede gosterilen rakamlar buradan):
# Yol saga R = 140 m ile kiviriliyor, gorusu kapatan ic yamac yol
# kenarinda (4.2 m). Surucunun yanal konumu x0 ise bakis cizgisi ic kenara
# TEGET oldugu yerde biter:
#     kappa*z^2/2 - m*z + (4.2 - x0) = 0  -> cift kok -> z = sqrt(2*(4.2-x0)*R)
#   sol ucte bir (x=1.0) -> 29.9 m
#   orta         (x=2.0) -> 24.8 m
#   sag ucte bir (x=3.1) -> 17.5 m
# Yani ayni virajda sol ucte bir, sag ucte birin 1.7 katini gosteriyor.
KONUM_R = 140.0                 # viraj yaricapi (m) - saga kiviriliyor
KONUM_KENAR = 4.2               # ic yamacin yol eksenine uzakligi (m)
KONUM_DONGU = 10.0              # yanal kayma dongusu (sn)
KONUM_SOL, KONUM_ORTA, KONUM_SAG = 1.0, 2.0, 3.1
KONUM_ARAC_Z = 22.0

KONUM_NOKTA = {
    "ucte":  ("ŞERİDİ ÜÇE BÖL", "sol · orta · sağ"),
    "disa":  ("VİRAJIN DIŞINA GEÇ", "görüş uzar"),
    "olcu":  ("AYNI VİRAJ, İKİ KONUM", "17 m ↔ 30 m"),
    "bedel": ("BEDELİ VAR", "karşı şeride fazla yanaşma"),
    "arka":  ("TAM ARKASINA OTURMA", "ne görürsün ne görünürsün"),
    "orta":  ("'ORTA KİRLİDİR' KURALI YOK", "zemine bak, kurala değil"),
}
KONUM_SIRA = list(KONUM_NOKTA)
KONUM_FAZ = [(4.0, "ucte")]


def konum_faz_ayarla(metin):
    """sahne_fazlari: "4:ucte, 11:disa, ..." """
    global KONUM_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in KONUM_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen konum noktasi '{ad}'")
        f.append((float(t_str), ad))
    KONUM_FAZ = sorted(f)


def konum_evre(t):
    """(ad, fazin basladigi an). Yanal konum ADIMA bagli oldugu icin
    fazin basi lazim: kendi dongusunde kaldiginda "tam arkasina oturma"
    denirken motosiklet arkada olmayabiliyordu."""
    ad, bas = KONUM_FAZ[0][1], KONUM_FAZ[0][0]
    for z, a in KONUM_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _konum_kx(z):
    """Yolun z metre ileride saga kaymasi."""
    return z * z / (2.0 * KONUM_R)


def _konum_gorus(x0):
    """Bakis cizgisinin ic yamaca teget oldugu uzaklik (m)."""
    pay = max(0.25, KONUM_KENAR - x0)
    return math.sqrt(2.0 * pay * KONUM_R)


def _konum_x(anahtar, gecen):
    """Yanal konum: her adim kendi konumunu gosterir."""
    def ara(a, b, p):
        return a + (b - a) * yumusak(min(1.0, max(0.0, p)))

    if anahtar == "ucte":                      # uc parca tanitiliyor
        return KONUM_ORTA
    if anahtar == "disa":                      # sagdan sola yuru
        return ara(KONUM_SAG, KONUM_SOL, (gecen - 0.6) / 3.2)
    if anahtar == "olcu":                      # iki konum arasinda git gel
        p = (gecen % 5.0) / 5.0
        return (ara(KONUM_SAG, KONUM_SOL, p / 0.5) if p < 0.5
                else ara(KONUM_SOL, KONUM_SAG, (p - 0.5) / 0.5))
    if anahtar == "bedel":                     # karsi serit dibinde kal
        return ara(KONUM_ORTA, KONUM_SOL, gecen / 1.6)
    if anahtar == "arka":                      # once tam arkasinda, sonra kay
        return (KONUM_ORTA if gecen < 3.6
                else ara(KONUM_ORTA, KONUM_SOL, (gecen - 3.6) / 1.8))
    p = (gecen % 6.0) / 6.0                    # orta: uc parcayi tara
    return (ara(KONUM_SOL, KONUM_SAG, p / 0.5) if p < 0.5
            else ara(KONUM_SAG, KONUM_SOL, (p - 0.5) / 0.5))


def _konum_ad(x0):
    if x0 < 1.45:
        return 0
    return 1 if x0 < 2.65 else 2


def _konum_yamac(s, z0, z1, renk):
    """Virajin IC tarafindaki yamac: gorusu kapatan sey bu.

    Ad "_yamac" degil: dosyada baska imzayla bir _yamac zaten var ve
    sonra tanimlandigi icin bunu golgeliyordu."""
    z = z0
    while z < z1:
        z2 = min(z + 4.0, z1)
        a, b = _konum_kx(z) + KONUM_KENAR, _konum_kx(z2) + KONUM_KENAR
        s.yuzey([[a, 0.0, z], [a + 1.5, 2.3, z], [b + 1.5, 2.3, z2],
                 [b, 0.0, z2]], renk, katman=3)
        s.yuzey([[a + 1.5, 2.3, z], [a + 7.0, 2.6, z], [b + 7.0, 2.6, z2],
                 [b + 1.5, 2.3, z2]], tuple(int(k * 0.86) for k in renk),
                katman=3)
        z = z2


def kare_konum3b(t):
    """Saga donen viraj: serit ici konum degistikce gorus hatti uzayip kisalir."""
    anahtar, faz_bas = konum_evre(t)
    etiket, aciklama = KONUM_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    x0 = _konum_x(anahtar, max(0.0, t - faz_bas))
    hangi = _konum_ad(x0)
    arac_var = anahtar == "arka"
    gorus = _konum_gorus(x0)
    # Onundeki arac bakisi keser: serit ortasindaysan yoldan once onu gorursun.
    if arac_var and abs(x0 - KONUM_ORTA) < 0.62:
        gorus = min(gorus, KONUM_ARAC_Z - 4.0)

    global _kon_s, _kon_tek
    _kon_s = (globals().get("_kon_s", 0.0) + 16.0 / FPS) % 8.0
    _kon_tek = (globals().get("_kon_tek", 0.0)
                + 16.0 / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -16.0
    while z < 150:
        z2 = z + 4.0
        a, b = _konum_kx(z), _konum_kx(z2)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[a - 4.2, 0.01, z], [a + 4.2, 0.01, z],
                 [b + 4.2, 0.01, z2], [b - 4.2, 0.01, z2]], asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[a + yan * 4.0, 0.02, z], [a + yan * 3.86, 0.02, z],
                     [b + yan * 3.86, 0.02, z2], [b + yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-2, 22):
        zc = i * 8.0 - _kon_s
        a, b = _konum_kx(zc), _konum_kx(zc + 3.6)
        s.yuzey([[a - 0.11, 0.02, zc], [a + 0.11, 0.02, zc],
                 [b + 0.11, 0.02, zc + 3.6], [b - 0.11, 0.02, zc + 3.6]],
                (210, 210, 205), katman=2)

    # Seridi uce bolen soluk kilavuz cizgileri
    for pay in (4.0 / 3.0, 8.0 / 3.0):
        for i in range(0, 24):
            zc = i * 4.0 - (_kon_s % 4.0)
            if zc < -4.0:
                continue
            a, b = _konum_kx(zc) + pay, _konum_kx(zc + 1.3) + pay
            s.yuzey([[a - 0.06, 0.025, zc], [a + 0.06, 0.025, zc],
                     [b + 0.06, 0.025, zc + 1.3], [b - 0.06, 0.025, zc + 1.3]],
                    (150, 152, 148), katman=2)

    _konum_yamac(s, 0.0, 150.0, (72, 86, 62))
    if anahtar == "bedel":                 # karsi seridin dibi: uyari bandi
        zz = 2.0
        while zz < 60.0:
            z2 = zz + 2.2
            a0, b0 = _konum_kx(zz), _konum_kx(z2)
            s.yuzey([[a0 + 0.18, 0.03, zz], [a0 + 0.62, 0.03, zz],
                     [b0 + 0.62, 0.03, z2], [b0 + 0.18, 0.03, z2]],
                    KIRMIZI, katman=2)
            zz += 4.4

    if arac_var:
        a = Sahne()
        _araba(a, 0.0, 0.0, (52, 86, 142))
        s.ekle(a, t=[_konum_kx(KONUM_ARAC_Z) + KONUM_ORTA, 0.0, KONUM_ARAC_Z])

    model, _, _ = motosiklet(0.0, _kon_tek, 0.0)
    s.ekle(model, t=[x0, 0.0, 0.0])

    kam_x = 0.9 + 0.5 * x0
    kamera = Kamera([kam_x, 5.4, -16.0], [_konum_kx(13.0) + 1.4, 0.6, 13.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- bakis cizgisi: ic yamaca teget bittigi yere kadar ------------------
    uc_x = (_konum_kx(gorus) + KONUM_KENAR) if not (
        arac_var and gorus < KONUM_ARAC_Z - 3.0) else (
        _konum_kx(gorus) + KONUM_ORTA)
    _bakis_oku(d, kamera, np.array([x0, 0.9, 1.2]),
               np.array([uc_x, 0.1, gorus]),
               KIRMIZI if gorus < 20.0 else YESIL)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if anahtar in ("bedel", "arka") else TURUNCU
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    g_renk = KIRMIZI if gorus < 20.0 else YESIL
    d.rounded_rectangle([G - 340, 470, G - 72, 612], 18, fill=(0, 0, 0, 175),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 206, 478), "GÖRÜŞ", 26, (150, 155, 162), ortala=True)
    s2.yazi(d, (G - 206, 512), f"{gorus:.0f}", 72, g_renk, ortala=True)
    s2.yazi(d, (G - 206, 578), "metre", 26, (150, 155, 160), ortala=True)

    px, py, pw = 62, 470, 420
    d.rounded_rectangle([px, py, px + pw, py + 196], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 22, py + 14), "ŞERİT İÇİ KONUM", 26, (150, 155, 162))
    hx, hy, hw, hh = px + 22, py + 58, pw - 44, 62
    for i, ad in enumerate(("SOL", "ORTA", "SAĞ")):
        x1 = hx + hw * i / 3.0
        acik = i == hangi
        d.rounded_rectangle([x1 + 4, hy, x1 + hw / 3.0 - 4, hy + hh], 8,
                            fill=(TURUNCU if acik else (40, 46, 54)),
                            outline=(92, 102, 112), width=2)
        s2.yazi(d, (x1 + hw / 6.0, hy + 16), ad, 30,
                (12, 12, 14) if acik else (128, 136, 146), ortala=True)
    s2.yazi(d, (px + 22, py + 138),
            "iç yamaç yol kenarında · R=140 m", 24, (130, 138, 148))
    return im




# ---------------------------------------------------------------------------
#  TAKIP MESAFESI: IKI SANIYE
# ---------------------------------------------------------------------------
# Iki ayri kural var ve ikisi de dogrulandi:
#   1. Turkiye'de Karayollari Trafik Yonetmeligi takip mesafesini "kendi
#      aracinin km/saat cinsinden hizinin en az yarisi kadar metre" diye
#      tanimliyor (90 km/h -> 45 m). Kaynaklar surucu kursu ve sigorta
#      siteleri; hepsi ayni metni veriyor, madde numarasi tek kaynakta
#      geciyor, bu yuzden derste madde numarasi YAZILMIYOR.
#   2. Resmi motosiklet el kitaplari (NY DMV, Indiana surucu el kitabi)
#      en az IKI SANIYE diyor.
# Ikisi ayni seyi soyluyor: (v/2) metre / (v/3.6) m/sn = 1.8 saniye - HIZDAN
# BAGIMSIZ. Yani yonetmelik her hizda 1.8 sn'dir, iki saniye onu paylarla
# karsilar. Bu aritmetik dersin belkemigi ve ekranda gosteriliyor.
# "Islakta ikiye katla" egitim pratigi olarak yaygin ama resmi el
# kitaplarinda rakamla gecmiyor; derste kural degil TAVSIYE diye veriliyor.
TAKIP_DONGU = 12.0
TAKIP_V = 90.0 / 3.6            # m/sn - sahnedeki sabit hiz (90 km/h)
TAKIP_YAKIN, TAKIP_GUVENLI = 16.0, 50.0
TAKIP_YONETMELIK_SN = 1.8       # hizin yarisi kadar metre, her hizda bu eder
TAKIP_HEDEF_SN = 2.0
TAKIP_ISLAK_SN = 4.0

TAKIP_NOKTA = {
    "yonetmelik": ("HIZIN YARISI KADAR METRE", "90 km/h → 45 m"),
    "saniye":     ("HER HIZDA 1,8 SANİYE", "45 ÷ 25 = 1,8"),
    "say":        ("SEN 2 SANİYE SAY", "metre tahmin edilmez"),
    "isaret":     ("BİR İŞARET SEÇ", "bin bir, bin iki"),
    "katla":      ("ISLAK · GECE · YOLCU", "ikiye katla"),
    "gorus":      ("MESAFE = GÖRÜŞ", "sadece fren değil"),
}
TAKIP_SIRA = list(TAKIP_NOKTA)
TAKIP_FAZ = [(4.0, "yonetmelik")]


def takip_faz_ayarla(metin):
    """sahne_fazlari: "4:yonetmelik, 11:saniye, ..." """
    global TAKIP_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in TAKIP_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen takip noktasi '{ad}'")
        f.append((float(t_str), ad))
    TAKIP_FAZ = sorted(f)


def takip_evre(t):
    ad, bas = TAKIP_FAZ[0][1], TAKIP_FAZ[0][0]
    for z, a in TAKIP_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, yumusak((t - bas) / 0.5)


def _takip_mesafe(u):
    """Dongu cok yakin baslar, surucu gazi birakir, mesafe guvenliye acilir."""
    if u < 2.5:
        return TAKIP_YAKIN
    if u < 7.0:
        return TAKIP_YAKIN + (TAKIP_GUVENLI - TAKIP_YAKIN) * yumusak(
            (u - 2.5) / 4.5)
    return TAKIP_GUVENLI


def _delinator(s, x, z, isaretli=False):
    """Yol kenari dikmesi: sayarken gozun takildigi sabit nokta."""
    s.kutu([x, 0.42, z], [0.10, 0.84, 0.10], (238, 238, 232))
    s.kutu([x, 0.66, z], [0.11, 0.14, 0.11],
           TURUNCU if isaretli else (196, 56, 46))
    if isaretli:
        # Sayimin basladigi dikme uzaktan da secilmeli: kucuk bayrak
        # kadrajda kayboluyordu.
        s.kutu([x, 0.95, z], [0.11, 0.46, 0.11], TURUNCU)
        s.kutu([x - 0.22, 1.28, z], [0.46, 0.34, 0.04], TURUNCU)


def _mesafe_seridi(s, x, z0, z1, renk):
    """Serit ortasinda kesikli olcu bandi: biz ile onumuzdeki arasi."""
    z = z0
    while z < z1:
        z2 = min(z + 1.7, z1)
        s.yuzey([[x - 0.17, 0.03, z], [x + 0.17, 0.03, z],
                 [x + 0.17, 0.03, z2], [x - 0.17, 0.03, z2]], renk, katman=2)
        z += 3.4


def kare_takip3b(t):
    """Alcak takip gorusu: onumuzdeki araca mesafe saniyeye cevrilir."""
    anahtar, _ = takip_evre(t)
    etiket, aciklama = TAKIP_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    u = t % TAKIP_DONGU
    mesafe = _takip_mesafe(u)
    saniye = mesafe / TAKIP_V
    guvenli = saniye >= TAKIP_HEDEF_SN
    renk = YESIL if guvenli else KIRMIZI

    global _tak_s, _tak_tek
    _tak_s = (globals().get("_tak_s", 0.0) + TAKIP_V / FPS) % 8.0
    _tak_d = (globals().get("_tak_s", 0.0)) % 25.0
    _tak_tek = (globals().get("_tak_tek", 0.0)
                + TAKIP_V / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -16.0
    while z < 220:
        z2 = z + (6.0 if z < 100 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -16.0
        while zz < 110:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(-2, 16):
        zc = i * 8.0 - _tak_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # Yol kenari dikmeleri 25 m'de bir. Bizimle onumuzdeki aracin ARASINDA
    # kalan ilki isaretli: sayim o dikmeden baslar.
    sayim_z = None
    for i in range(0, 9):
        zc = i * 25.0 - _tak_d
        if zc < -6.0:
            continue
        arada = 1.0 < zc < mesafe
        if arada and sayim_z is None:
            sayim_z = zc
        _delinator(s, 4.7, zc, isaretli=arada and sayim_z == zc)

    _mesafe_seridi(s, FREN_SERIT, 2.4, max(3.0, mesafe - 2.6), renk)

    a = Sahne()
    _araba(a, 0.0, 0.0, (52, 86, 142))
    s.ekle(a, t=[FREN_SERIT, 0.0, mesafe])

    model, _, _ = motosiklet(0.0, _tak_tek, 0.0)
    s.ekle(model, t=[FREN_SERIT, 0.0, 0.0])

    kamera = Kamera([FREN_SERIT + 0.6, 5.4, -16.0], [FREN_SERIT - 0.7, 0.6, 13.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = YESIL if anahtar in ("say", "gorus") else TURUNCU
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    d.rounded_rectangle([G - 320, 470, G - 72, 612], 18, fill=(0, 0, 0, 170),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 196, 482), f"{int(round(TAKIP_V * 3.6))}", 82, KREM,
            ortala=True)
    s2.yazi(d, (G - 196, 572), "km/h", 28, (150, 155, 160), ortala=True)

    # Panel: degerler SAGA dayali. Ilk surumde sabit x ile yazilmislardi ve
    # "1,4 sn" ile "36 m", "ISLAK..." ile "4,0 sn" ust uste biniyordu.
    px, py, pw = 62, 470, 468
    d.rounded_rectangle([px, py, px + pw, py + 338], 16, fill=(16, 20, 26, 210),
                        outline=(92, 102, 112), width=4)
    sag = px + pw - 24

    def _sagda(metin, punto, y, c):
        g = d.textlength(metin, font=s2.font(punto))
        s2.yazi(d, (sag - g, y), metin, punto, c)

    s2.yazi(d, (px + 24, py + 14), "TAKİP", 26, (150, 155, 162))
    s2.yazi(d, (px + 24, py + 46), f"{saniye:.1f}".replace(".", ",") + " sn",
            72, renk)
    _sagda(f"{mesafe:.0f} m", 44, py + 70, KREM)
    s2.yazi(d, (px + 24, py + 128), "ÇOK YAKIN" if not guvenli else "TAMAM",
            32, renk)

    bx, by, bw, bh = px + 24, py + 180, pw - 48, 30
    d.rounded_rectangle([bx, by, bx + bw, by + bh], 8, fill=(30, 34, 40, 230),
                        outline=(78, 86, 96), width=3)
    d.rounded_rectangle([bx + 3, by + 3,
                         bx + 3 + (bw - 6) * min(1.0, saniye / TAKIP_ISLAK_SN),
                         by + bh - 3], 6, fill=renk)
    for deger, c in ((TAKIP_YONETMELIK_SN, (184, 190, 198)),
                     (TAKIP_HEDEF_SN, YESIL), (TAKIP_ISLAK_SN, MAVI)):
        xx = bx + bw * deger / TAKIP_ISLAK_SN
        d.line([(xx, by - 9), (xx, by + bh + 9)], fill=(*c, 240), width=4)
    for i, (ad, deger, c) in enumerate(
            (("YÖNETMELİK", "1,8 sn", (184, 190, 198)),
             ("HEDEF", "2,0 sn", YESIL),
             ("ISLAKTA", "4,0 sn", MAVI))):
        yy = by + 52 + i * 32
        d.rounded_rectangle([bx, yy + 3, bx + 9, yy + 25], 4, fill=c)
        s2.yazi(d, (bx + 24, yy), ad, 26, (190, 196, 204))
        _sagda(deger, 26, yy, c)
    return im


# GERI YUKLENDI (02.12). Bu blok 19 Kasim'da ders 12 ile eklendi
# (6d75f1a), ders 13 yazilirken KAZARA silindi (f650b62) ve 13 gun
# sessizce bekledi: kuyruk ders 12'ye gelene kadar hic calistirilmadi.
# 01.12 22:52 UTC'de zamanlanmis kosu "NameError: kavsak_faz_ayarla"
# ile dustu. Blogun TAMAMI 6d75f1a'dan oldugu gibi geri alindi; o
# surumle uretilen video kutuphanede zaten onayli, yani dogru surum bu.
# ---------------------------------------------------------------------------
#  KAVSAK: KARSIDAN GELIP SOLA DONEN ARAC
# ---------------------------------------------------------------------------
# Kaynaklar ikincil: NHTSA ve IIHS verisini ozetleyen guvenlik/hukuk siteleri,
# Hurt Report (1981) ve MAIDS (1999-2000) ozetleri, "looked but failed to see"
# yazini (SMARTER/Science of Being Seen derlemeleri).
# Hepsi ayni DESENDE birlesiyor: cok araclili motosiklet kazalarinin en
# yaygin tipi, karsidan gelen aracin motosikletin onunden sola donmesidir ve
# surucu sonra "gormedim" der. Ama ORAN kaynaktan kaynaga degisiyor (%36,
# %42, %46, %53 - hepsi farkli paydayla). Birincil belgelere bu ortamdan
# erisilemedi; bu yuzden derste RAKAM YOK, yalnizca davranis ogretiliyor.
KAVSAK_DONGU = 11.0
KAVSAK_R = 7.0              # arabanin donus yaricapi (m)
KAVSAK_SERIT = -2.1         # karsi seridin ortasi
KAVSAK_BAS = 82.0           # dongu basinda kavsagin uzakligi (m)
KAVSAK_YAY0, KAVSAK_YAY1 = 6.4, 8.6    # donusun basi ve sonu (sn)

KAVSAK_NOKTA = {
    "yavasla": ("GAZI KES", "kavşağa girmeden"),
    "onteker": ("ÖN TEKERE BAK", "ilk kıpırdayan o"),
    "goz":     ("GÖZ TEMASI SÖZ DEĞİL", "bakmak görmek değil"),
    "fren":    ("PARMAKLAR FRENDE", "basma, hazır bekle"),
    "bosluk":  ("KAÇIŞ BOŞLUĞU", "önceden seç"),
    "duz":     ("FREN DÜZ ÇİZGİDE", "yatıkken değil"),
}
KAVSAK_SIRA = list(KAVSAK_NOKTA)
KAVSAK_FAZ = [(4.0, "yavasla")]


def kavsak_faz_ayarla(metin):
    """sahne_fazlari: "4:yavasla, 11:onteker, ..." """
    global KAVSAK_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in KAVSAK_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen kavsak noktasi '{ad}'")
        f.append((float(t_str), ad))
    KAVSAK_FAZ = sorted(f)


def kavsak_evre(t):
    ad, bas = KAVSAK_FAZ[0][1], KAVSAK_FAZ[0][0]
    for z, a in KAVSAK_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, yumusak((t - bas) / 0.5)


def _kavsak_yol(u):
    """(alinan_yol, hiz). Kavsaga yaklasirken yavasla, gectikten sonra ac."""
    if u < 3.0:
        return 12.0 * u, 12.0
    if u < 5.5:
        k = u - 3.0
        return 36.0 + 12.0 * k - 1.0 * k * k, 12.0 - 2.0 * k
    if u < 8.0:
        k = u - 5.5
        return 59.75 + 7.0 * k - 0.8 * k * k, 7.0 - 1.6 * k
    k = u - 8.0
    return 72.25 + 3.0 * k + (4.0 / 3.0) * k * k, 3.0 + (8.0 / 3.0) * k


def _kavsak_araba(u, kz):
    """(x, z, sapma). Karsi seritte yaklasir, sonra onumuzden SOLA doner.

    Bizim yonumuz +z ve sag seritte gidiyoruz, yani +z'ye bakanin sagi +x.
    Karsidan gelen arac -z'ye bakar; onun SOLU +x'tir - yani sola donusu
    tam bizim seridimizin ustunden gecer. Dersin butun olayi bu."""
    if u < KAVSAK_YAY0:
        p = u / KAVSAK_YAY0
        return KAVSAK_SERIT, kz + KAVSAK_R + 40.0 * (1.0 - p) ** 1.6, math.pi
    if u < KAVSAK_YAY1:
        p = yumusak((u - KAVSAK_YAY0) / (KAVSAK_YAY1 - KAVSAK_YAY0))
        th = math.pi + 0.5 * math.pi * p
        cx, cz = KAVSAK_SERIT + KAVSAK_R, kz + KAVSAK_R
        return cx + KAVSAK_R * math.cos(th), cz + KAVSAK_R * math.sin(th), -th
    return (KAVSAK_SERIT + KAVSAK_R + 9.0 * (u - KAVSAK_YAY1), kz,
            -1.5 * math.pi)


def _halka(d, kamera, nokta, renk, kalinlik=7):
    """3B noktanin ustune ekranda halka. Yaricap uzakliga gore kuculur."""
    kn = kamera.kameraya(np.array([nokta], dtype=float))
    if kn[0, 2] <= 0.4:
        return None
    r = max(20.0, min(95.0, 760.0 / kn[0, 2]))
    x, y = kamera.ekrana(kn)[0]
    d.ellipse([x - r, y - r, x + r, y + r], outline=(*renk, 235), width=kalinlik)
    return x, y, r


def _yol_kutusu(s, x0, x1, z0, z1, renk, kalin=0.16):
    """Asfaltin ustune cizilen dikdortgen cerceve (kacis boslugu)."""
    for a, b, c, e in ((x0, x1, z0, z0 + kalin), (x0, x1, z1 - kalin, z1),
                       (x0, x0 + kalin, z0, z1), (x1 - kalin, x1, z0, z1)):
        s.yuzey([[a, 0.03, c], [b, 0.03, c], [b, 0.03, e], [a, 0.03, e]],
                renk, katman=2)


def kare_kavsak3b(t):
    """Yuksek 3/4 gorus: karsidan gelen arac kavsakta onumuze doner."""
    anahtar, _ = kavsak_evre(t)
    etiket, aciklama = KAVSAK_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    u = t % KAVSAK_DONGU
    yol, hiz = _kavsak_yol(u)
    kz = KAVSAK_BAS - yol

    global _kav_s, _kav_tek
    _kav_s = (globals().get("_kav_s", 0.0) + hiz / FPS) % 8.0
    _kav_tek = (globals().get("_kav_tek", 0.0)
                + hiz / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    # --- zemin ve ana yol ---------------------------------------------------
    # Zemin 100 m'de bitince alcak kamerada ufukta sert bir kenar kaliyordu;
    # 100 m'den sonra kaba dilimlerle 220 m'ye kadar uzatiliyor.
    z = -16.0
    while z < 220:
        z2 = z + (6.0 if z < 100 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2

    # --- yan yol: kavsak SAGDA, arac bizim onumuzden ona doner --------------
    if -12.0 < kz < 100.0:
        # 16 m yeter: ilk denemede 32 m uzuyordu ve uzaktan bir meydan
        # gibi okunuyordu, sokak gibi degil.
        s.yuzey([[4.2, 0.012, kz - 4.2], [20.5, 0.012, kz - 4.2],
                 [20.5, 0.012, kz + 4.2], [4.2, 0.012, kz + 4.2]], asfalt,
                katman=1)

    # kenar cizgileri; sag kenar kavsak agzinda kesilir
    for yan in (-1, 1):
        zz = -16.0
        while zz < 100:
            z2 = zz + 4.0
            if not (yan > 0 and zz < kz + 4.2 and z2 > kz - 4.2):
                s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                         [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                        (205, 205, 200), katman=2)
            zz = z2
    for i in range(-2, 15):
        zc = i * 8.0 - _kav_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    # --- kacis boslugu ------------------------------------------------------
    if anahtar == "bosluk":
        _yol_kutusu(s, FREN_SERIT - 1.4, FREN_SERIT + 1.7, 3.0, 10.5, YESIL)

    # --- arac ---------------------------------------------------------------
    ax, az, asap = _kavsak_araba(u, kz)
    R_a = donus([0, 1, 0], asap)
    if -14.0 < az < 115.0 and ax < 42.0:
        a = Sahne()
        _araba(a, 0.0, 0.0, (152, 58, 50))
        s.ekle(a, R=R_a, t=[ax, 0.0, az])

    # --- motosiklet: kavsaga yaklasirken yavaslar, catal coker --------------
    fren = 0.55 if 3.0 <= u < 5.5 else (0.42 if 5.5 <= u < 8.0 else 0.0)
    model, _, _ = motosiklet(fren, _kav_tek, 0.0)
    s.ekle(model, t=[FREN_SERIT, 0.0, 0.0])

    # Kamera alcak ve yakin: yuksekten bakinca motosiklet kadrajin dibinde
    # kuculuyor ve kare bos asfaltla doluyordu.
    kamera = Kamera([FREN_SERIT + 0.6, 5.4, -16.0], [FREN_SERIT - 0.7, 0.6, 13.0],
                    G, Y, fov=46)
    s.ciz(d, kamera, gok)

    # --- 3B ustune isaretler ------------------------------------------------
    if anahtar == "onteker":
        _halka(d, kamera, np.array([ax, 0.0, az]) + R_a @ np.array([0, 0.40, 1.35]),
               TURUNCU)
    elif anahtar == "goz":
        g = _halka(d, kamera,
                   np.array([ax, 0.0, az]) + R_a @ np.array([0, 1.30, 1.00]),
                   KIRMIZI)
        if g:                                      # uzeri cizili goz
            gx, gy, gr = g
            d.line([(gx - gr * 0.78, gy + gr * 0.78),
                    (gx + gr * 0.78, gy - gr * 0.78)], fill=(*KIRMIZI, 235),
                   width=9)

    # --- 2B gostergeler -----------------------------------------------------
    renk = KIRMIZI if anahtar in ("goz", "duz") else TURUNCU
    f = s2.font(40)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    d.rounded_rectangle([G - 320, 470, G - 72, 612], 18, fill=(0, 0, 0, 170),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 196, 482), f"{int(round(hiz * 3.6))}", 82, KREM, ortala=True)
    s2.yazi(d, (G - 196, 572), "km/h", 28, (150, 155, 160), ortala=True)

    px, py, pw = 62, 690, 452
    d.rounded_rectangle([px, py, px + pw, py + 368], 16, fill=(16, 20, 26, 205),
                        outline=(92, 102, 112), width=4)
    for i, ad in enumerate(KAVSAK_SIRA):
        acik = ad == anahtar
        yy = py + 22 + i * 56
        c = KIRMIZI if (acik and ad in ("goz", "duz")) else TURUNCU
        d.rounded_rectangle([px + 20, yy + 4, px + 32, yy + 40], 5,
                            fill=c if acik else (60, 66, 74))
        s2.yazi(d, (px + 48, yy), KAVSAK_NOKTA[ad][0], 30,
                KREM if acik else (112, 120, 130))
    return im




# ---------------------------------------------------------------------------
#  KONTRA (counter-steering) - onden gorunum
# ---------------------------------------------------------------------------
KONTRA_HIZ = 70.0 / 3.6     # m/s - yatistan donus yaricapi bundan cikar
KONTRA_DONGU = 8.0          # ders adimlarinin ritmi (3. sn'den itibaren)
KONTRA_OFSET = 3.0


def kontra_evre(t):
    """(direksiyon, yatis, itis, yon) dondurur.
    yon: -1 sola, +1 saga. direksiyon + ise on teker SAGA bakar.
    Sola gitmek icin SOL gidon ileri itilir -> teker bir an SAGA doner."""
    gecen = max(0.0, t - KONTRA_OFSET)
    dongu = int(gecen // KONTRA_DONGU)
    u = (gecen % KONTRA_DONGU) / KONTRA_DONGU
    # Parite, 11. sn'de baslayan dongu SOLA olacak sekilde secildi:
    # 2. adim metni ("Sola gitmek icin SOL gidonu ileri it") o aralikta.
    yon = -1.0 if dongu % 2 == 1 else 1.0

    if u < 0.12:                                   # duz git
        return 0.0, 0.0, 0.0, yon
    if u < 0.26:                                   # ITIS: teker ters yone
        p = yumusak((u - 0.12) / 0.14)
        return -yon * 0.17 * p, -yon * 0.40 * (p ** 2), p, yon
    if u < 0.58:                                   # yatik seyir
        p = yumusak((u - 0.26) / 0.32)
        return (-yon * 0.17 * (1 - p) + yon * 0.05 * p), -yon * 0.40, 1.0 - p, yon
    if u < 0.76:                                   # duzeltme itisi
        p = yumusak((u - 0.58) / 0.18)
        return yon * (0.05 + 0.12 * p), -yon * 0.40 * (1 - p), -p, yon
    p = yumusak((u - 0.76) / 0.24)                 # duzeldi
    return yon * 0.17 * (1 - p), 0.0, 0.0, yon


def kare_kontra3b(t):
    gok, cim, asfalt = _palet()
    direksiyon, yatis, itis, yon = kontra_evre(t)
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _yol_k, _tek_k, _agac_k
    _yol_k = (globals().get("_yol_k", 0.0) + 0.58) % 8.0
    _agac_k = (globals().get("_agac_k", 0.0) + 0.58) % 12.0
    _tek_k = (globals().get("_tek_k", 0.0) + 0.42) % (2 * math.pi)

    # --- yatis yolu buker ---------------------------------------------------
    # Motosiklet yatarak doner, o yuzden yol da yatisla ayni yone kivrilmali.
    # Donus yaricapi fizikten geliyor: R = v^2 / (g * tan(yatis)).
    # 70 km/h ve 22 derecede R ~ 93 m; daha dusuk hizda viraj o kadar sert
    # oluyor ki yol birkac metrede kadrajdan cikiyordu.
    kappa = math.tan(yatis) * 9.81 / (KONTRA_HIZ ** 2)

    def kx(z):
        """z metre ileride yolun yanal kaymasi (yatis>0 = sola = -x)."""
        return 0.0 if z <= 0.0 else -kappa * z * z / 2.0

    z = -16.0
    while z < 115:
        z2 = z + 5.0
        x1, x2 = kx(z), kx(z2)
        s.yuzey([[-240, 0, z], [240, 0, z], [240, 0, z2], [-240, 0, z2]],
                cim, katman=0)
        s.yuzey([[x1 - 4.2, 0.01, z], [x1 + 4.2, 0.01, z],
                 [x2 + 4.2, 0.01, z2], [x2 - 4.2, 0.01, z2]], asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[x1 + yan * 4.0, 0.02, z], [x1 + yan * 3.86, 0.02, z],
                     [x2 + yan * 3.86, 0.02, z2], [x2 + yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-2, 16):                              # kesikli orta cizgi
        z = i * 8.0 - _yol_k
        z2 = z + 3.6
        x1, x2 = kx(z), kx(z2)
        s.yuzey([[x1 - 0.11, 0.02, z], [x1 + 0.11, 0.02, z],
                 [x2 + 0.11, 0.02, z2], [x2 - 0.11, 0.02, z2]],
                (210, 210, 205), katman=2)
    for i in range(-1, 11):                              # agaclar yolu takip eder
        za = i * 12.0 - _agac_k
        xa = kx(za)
        for yan in (-1, 1):
            _agac(s, xa + yan * (8.5 + (i % 3) * 2.0), za,
                  5.0 + ((i * 5 + yan) % 4) * 1.3,
                  (84, 66, 48) if GUNDUZ else (34, 30, 26),
                  (54, 104, 52) if GUNDUZ else (24, 38, 26))
    if GUNDUZ:
        for i in range(6):                               # tepeler ileride (+z)
            _tepe(s, -220 + i * 92, 320 + (i % 3) * 40, 150, 90, 32 + (i % 4) * 10,
                  (104, 132, 140))

    gx = FREN_SERIT + yatis * 0.55                      # golge yatisla kayar
    golge = [[gx + 0.40 * math.cos(a), 0.012, 1.15 * math.sin(a)]
             for a in (math.pi * 2 * i / 10 for i in range(10))]
    s.yuzey(golge, (64, 74, 62) if GUNDUZ else (20, 25, 22), isiksiz=True, katman=2)

    model, _, _ = motosiklet(0.0, _tek_k, direksiyon)
    s.ekle(model, R=donus([0, 0, 1], yatis), t=[FREN_SERIT, 0.0, 0.0])

    # Motosiklet karenin ~%42'sini kaplasin: 1.85 m boy, 46 derece dikey aci
    # -> hedefe yaklasik 5.2 m mesafe. 7.4 m'de kucuk kaliyordu.
    # Kamera ARKADA: onden bakinca motosikletin solu ekranin sagina dusuyor,
    # "MOTOSIKLET SOLA" yazarken goruntu saga yatiyormus gibi okunuyordu.
    kamera = Kamera([FREN_SERIT + 0.95, 1.98, -4.9],
                    [FREN_SERIT + 0.05, 1.10, 0.6], G, Y, fov=44)
    s.ciz(d, kamera, gok)

    # --- 2B anlatim: itisin yonu ile yatisin yonu ayni karede --------------
    sol_itiliyor = (itis > 0.05 and yon < 0) or (itis < -0.05 and yon > 0)
    sag_itiliyor = (itis > 0.05 and yon > 0) or (itis < -0.05 and yon < 0)
    # Paneller ust banda toplanir (300-520), motosiklet 560'tan asagida kalir
    for etiket, aktif, x0 in (("SOL GİDON", sol_itiliyor, 62),
                              ("SAĞ GİDON", sag_itiliyor, G - 62 - 330)):
        renk = TURUNCU if aktif else (86, 92, 100)
        d.rounded_rectangle([x0, 300, x0 + 330, 392], 14,
                            fill=(0, 0, 0, 175 if aktif else 95),
                            outline=renk, width=5 if aktif else 3)
        s2.yazi(d, (x0 + 165, 310), etiket, 36, renk, ortala=True)
        s2.yazi(d, (x0 + 165, 350), "İTİLİYOR" if aktif else "—", 28, renk, ortala=True)

    kutular = []
    if abs(itis) > 0.05 and abs(direksiyon) > 0.03:
        kutular.append((f"ÖN TEKER {'SAĞA' if direksiyon > 0 else 'SOLA'}", TURUNCU))
    if abs(yatis) > 0.02:
        yon_ad = "SOLA" if yatis > 0 else "SAĞA"
        kutular.append((f"MOTOSİKLET {yon_ad} {int(abs(math.degrees(yatis)))}°", MAVI))
    for i, (metin, renk) in enumerate(kutular):
        gen = 470
        x0 = G / 2 - (len(kutular) * gen + (len(kutular) - 1) * 18) / 2 + i * (gen + 18)
        d.rounded_rectangle([x0, 418, x0 + gen, 500], 14,
                            fill=(0, 0, 0, 180), outline=renk, width=4)
        s2.yazi(d, (x0 + gen / 2, 432), metin, 34, renk, ortala=True)

    return im



# ---------------------------------------------------------------------------
#  GAZ (virajda gaz kontrolu) - havadan takip
# ---------------------------------------------------------------------------
GAZ_R = 42.0                 # viraj orta cizgi yaricapi (m)
GAZ_YARIM = 3.9              # yol yari genisligi
# Viraj bu yay uzunlugundan sonra biter, yol tegete oturup duzlesir.
# Motosiklet buraya ~44.5. sn'de variyor, yani "gazi kademeli ac"
# adiminin (42. sn) hemen ardindan; duzluk kadraja birkac saniye once
# giriyor, viraj goz onunde aciliyor.
GAZ_CIKIS_S = 455.0

# Her faz: (gaz, serit_ofseti, yatis_carpani, etiket, renk)
# serit_ofseti: orta cizgiden disa dogru metre. Sag serit 0..3.9 arasi,
# 3.9'u gecmek seritten TASMAK demek.
GAZ_DURUM = {
    "fren":    (0.00, 1.9, 0.00, "FREN · DÜZ ÇİZGİDE", MAVI),
    "yatis":   (0.18, 2.7, 1.00, "YATIŞ", MAVI),
    "sabit":   (0.32, 1.9, 1.00, "SABİT GAZ", YESIL),
    # Taşıma serit ICINDE kalir: 3.5 m, kenar cizgisi 3.74-3.9 arasinda.
    # Oncesinde 5.3 verilip motosiklet yoldan cikiyordu.
    "kesik":   (0.00, 3.50, 0.40, "GAZ KESİLDİ · DIŞARI TAŞIYOR", KIRMIZI),
    "duzelt":  (0.30, 2.2, 1.18, "İÇ GİDONA BAS", TURUNCU),
    "cikis":   (0.92, 3.0, 0.50, "GAZ AÇILIYOR", YESIL),
}
GAZ_FAZLAR = None


def gaz_fazlari_ayarla(metin):
    global GAZ_FAZLAR
    if not metin:
        GAZ_FAZLAR = [(0.0, "sabit")]
        return
    f = []
    for parca in metin.split(","):
        t_str, _, durum = parca.strip().partition(":")
        durum = durum.strip()
        if durum not in GAZ_DURUM:
            raise SystemExit(f"HATA: bilinmeyen gaz fazi '{durum}'")
        f.append((float(t_str), durum))
    GAZ_FAZLAR = sorted(f)


def gaz_evre(t, toplam):
    """Deger onceki fazin biraktigi yerden bu fazin hedefine suruklenir."""
    i, bas, bitis = 0, GAZ_FAZLAR[0][0], toplam
    for j, (b, _) in enumerate(GAZ_FAZLAR):
        if t >= b:
            i, bas = j, b
            bitis = GAZ_FAZLAR[j + 1][0] if j + 1 < len(GAZ_FAZLAR) else toplam
    durum = GAZ_FAZLAR[i][1]
    g1, o1, y1, etiket, renk = GAZ_DURUM[durum]
    g0, o0, y0 = GAZ_DURUM[GAZ_FAZLAR[i - 1][1]][:3] if i > 0 else (g1, o1, y1)
    p = yumusak((t - bas) / max(0.5, bitis - bas))
    return (g0 + (g1 - g0) * p, o0 + (o1 - o0) * p, y0 + (y1 - y0) * p,
            etiket, renk, durum)


def _gaz_cerceve(th):
    """Sapma acisinda (disa_birim, teget) verir."""
    return (np.array([math.cos(th), 0.0, math.sin(th)]),
            np.array([-math.sin(th), 0.0, math.cos(th)]))


def _gaz_konum(s, ofset):
    """Yol uc parcali: duz giris (s<0), yay, duz cikis (s>GAZ_CIKIS_S).
    (konum, teget, disa_birim, sapma) verir; parcalar tegette suruyor."""
    if s < 0:
        return (np.array([GAZ_R + ofset, 0.0, s]), np.array([0.0, 0.0, 1.0]),
                np.array([1.0, 0.0, 0.0]), 0.0)
    if s <= GAZ_CIKIS_S:
        th = s / GAZ_R
        disa, teget = _gaz_cerceve(th)
        return (GAZ_R + ofset) * disa, teget, disa, th
    th = GAZ_CIKIS_S / GAZ_R
    disa, teget = _gaz_cerceve(th)
    return ((GAZ_R + ofset) * disa + teget * (s - GAZ_CIKIS_S),
            teget, disa, th)


def _gaz_nokta(s, ofset, y):
    k, _, _, _ = _gaz_konum(s, ofset)
    return [float(k[0]), y, float(k[2])]


def kare_gaz3b(t, toplam=55.0):
    gok, cim, asfalt = _palet()
    gaz, ofset, yatis_k, etiket, renk, durum = gaz_evre(t, toplam)
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # Gaz-hiz kazanci yuksek tutuldu: cikista hizlanma goze carpmaliydi,
    # 30 km/h bandinda gaz acilsa da motosiklet ayni hizda gidiyor gibiydi.
    hiz_kmh = 42.0 + 46.0 * gaz
    global _gaz_s, _gaz_tek
    # Tur sarmasi kaldirildi: yol artik kapali daire degil, cikisi duz.
    _gaz_s = globals().get("_gaz_s", -140.0) + (hiz_kmh / 3.6) / FPS
    _gaz_tek = (globals().get("_gaz_tek", 0.0) + 0.5) % (2 * math.pi)

    # --- zemin ve yol -----------------------------------------------------
    # Yol artik tam daire olarak degil, _gaz_konum boyunca yuruyerek ciziliyor.
    # Boylece giris duzlugu, yay ve cikis duzlugu kendiliginden birbirine
    # oturuyor; ayri ayri cizilince cikis duzlugu eklenemiyordu.
    konum, teget, disa, th = _gaz_konum(_gaz_s, ofset)
    s.yuzey([list(konum + teget * a + disa * b + np.array([0, -konum[1], 0]))
             for a, b in ((-150, -150), (210, -150), (210, 150), (-150, 150))],
            cim, katman=0)

    ADIM = 3.0
    sx = _gaz_s - 24.0
    while sx < _gaz_s + 165.0:
        sx2 = sx + ADIM
        s.yuzey([_gaz_nokta(sx, -GAZ_YARIM, 0.01), _gaz_nokta(sx, GAZ_YARIM, 0.01),
                 _gaz_nokta(sx2, GAZ_YARIM, 0.01), _gaz_nokta(sx2, -GAZ_YARIM, 0.01)],
                asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([_gaz_nokta(sx, yan * GAZ_YARIM, 0.02),
                     _gaz_nokta(sx, yan * (GAZ_YARIM - 0.16), 0.02),
                     _gaz_nokta(sx2, yan * (GAZ_YARIM - 0.16), 0.02),
                     _gaz_nokta(sx2, yan * GAZ_YARIM, 0.02)],
                    (208, 208, 202), katman=2)
        sx = sx2
    for i in range(int((_gaz_s - 24.0) / 8.0), int((_gaz_s + 165.0) / 8.0) + 1):
        sa, sb = i * 8.0, i * 8.0 + 3.6          # kesikli orta cizgi
        s.yuzey([_gaz_nokta(sa, -0.11, 0.02), _gaz_nokta(sa, 0.11, 0.02),
                 _gaz_nokta(sb, 0.11, 0.02), _gaz_nokta(sb, -0.11, 0.02)],
                (212, 212, 206), katman=2)
    for i in range(int((_gaz_s - 24.0) / 14.0), int((_gaz_s + 165.0) / 14.0) + 1):
        for yan in (-1, 1):                      # agaclar yolu takip eder
            a = _gaz_nokta(i * 14.0, yan * 11.0, 0.0)
            _agac(s, a[0], a[2], 5.0 + (i % 4) * 1.2,
                  (84, 66, 48) if GUNDUZ else (34, 30, 26),
                  (54, 104, 52) if GUNDUZ else (24, 38, 26))

    # --- motosiklet --------------------------------------------------------
    # YATIS ISARETI: lambda > 0 = SOLA yatis (gorsel testle dogrulandi).
    # Daha once negatif veriliyordu: sol virajda motosiklet SAGA yatiyordu.
    # Duz cikista yatis sifirlanir: yol duzken motosiklet yatik duramaz.
    # Dogrulma tegete varmadan 12 m once basliyor, gercek surusteki gibi.
    dik = min(1.0, max(0.0, (_gaz_s - (GAZ_CIKIS_S - 12.0)) / 30.0))
    yatis = 0.42 * yatis_k * (1.0 - dik)
    golge = [konum + np.array([0.40 * math.cos(a), -konum[1] + 0.012, 1.15 * math.sin(a)])
             for a in (math.pi * 2 * i / 10 for i in range(10))]
    s.yuzey(golge, (64, 74, 62) if GUNDUZ else (20, 25, 22), isiksiz=True, katman=2)
    model, _, _ = motosiklet(0.0, _gaz_tek, 0.0)
    R = donus([0, 1, 0], -th) @ donus([0, 0, 1], yatis)
    s.ekle(model, R=R, t=konum)

    # --- havadan takip kamerasi -------------------------------------------
    # Daha alcak ve yakin: 21 m yukseklikte motosiklet pul kadar kaliyordu.
    goz = konum + np.array([0.0, 11.5, 0.0]) - teget * 10.5 + disa * 1.5
    kamera = Kamera(goz, konum + teget * 2.5, G, Y, fov=44)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler ----------------------------------------------------
    d.rounded_rectangle([70, 470, 188, 790], 10, fill=(255, 255, 255, 22))
    yuk = int(316 * gaz)
    d.rounded_rectangle([70, 786 - yuk, 188, 786], 10,
                        fill=KIRMIZI if gaz < 0.03 else TURUNCU)
    s2.yazi(d, (129, 418), "GAZ", 32, (160, 165, 172), ortala=True)
    s2.yazi(d, (129, 800), f"%{int(gaz * 100)}", 40,
            KIRMIZI if gaz < 0.03 else TURUNCU, ortala=True)
    d.rounded_rectangle([G - 320, 470, G - 72, 612], 18, fill=(0, 0, 0, 160),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (G - 196, 482), f"{int(hiz_kmh)}", 82, KREM, ortala=True)
    s2.yazi(d, (G - 196, 572), "km/h", 28, (150, 155, 160), ortala=True)

    f = s2.font(36)
    tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([(G - tw) / 2 - 28, 300, (G + tw) / 2 + 28, 376], 14,
                        fill=(0, 0, 0, 180), outline=renk, width=5)
    s2.yazi(d, (G / 2, 312), etiket, 36, renk, ortala=True)

    if ofset > GAZ_YARIM - 0.3:                           # seritten tasti
        uyari = "ŞERİDİN DIŞINDA"
        f2 = s2.font(40)
        tw2 = d.textlength(uyari, font=f2)
        d.rounded_rectangle([(G - tw2) / 2 - 30, 392, (G + tw2) / 2 + 30, 474], 14,
                            fill=(120, 20, 16, 210), outline=KIRMIZI, width=5)
        s2.yazi(d, (G / 2, 404), uyari, 40, (255, 220, 215), ortala=True)
    return im


# ---------------------------------------------------------------------------
#  VIRAJ (surucu gozunden, gercek 3B yol)
# ---------------------------------------------------------------------------
# Orta cizgi parabolik: x = k*z^2, k = egri*0.006. Virajin yaricapi R = 1/(2k):
# egri 0.35 -> R ~ 240 m (genis kavis), egri 2.0 -> R ~ 42 m (keskin viraj).
# Eski katsayi (0.0019) her virajı otoyol kavisine cevirir, keskin viraj cikmazdi.
VIRAJ_K = 0.006


def _merkez_x(z, egri):
    """Yolun orta cizgisinin mesafeye gore yanal kaymasi."""
    return egri * (z ** 2) * VIRAJ_K


def _egim(z, egri):
    """Orta cizginin o noktadaki yonu (radyan)."""
    return math.atan(egri * 2 * z * VIRAJ_K)


def _limit_mesafe(goz_x, egri, ic, azami=150.0):
    """Gercek limit noktasi: yolun hala gorunen EN UZAK noktasi. Bakis cizgisi
    virajin IC tarafindaki yamaci kesiyorsa oradan otesi gorunmez.
    Onceki surumde bu bir parametreyle elle kaydiriliyordu — bu yuzden tepe
    sahnede ileri geri yuruyordu."""
    d, son = 6.0, 6.0
    while d < azami:
        px = _merkez_x(d, egri)
        kapali = False
        for z in np.linspace(1.0, d * 0.97, 26):
            x_cizgi = goz_x + (px - goz_x) * (z / d)
            if (x_cizgi - (_merkez_x(z, egri) + ic * 4.3)) * ic > 0:
                kapali = True
                break
        if kapali:
            break
        son = d
        d += 2.0
    return son


def _yamac(s, egri, ic, kayma, renk, ust_renk):
    """Virajin ic tarafini izleyen SUREKLI sed. Sahneye sabit cakili durur,
    yolla birlikte akar; kaybolus noktasini yaratan sey budur."""
    z = -12.0
    while z < 150:
        z2 = z + 7.0
        for zz, zn in ((z, z2),):
            x1 = _merkez_x(zz, egri) + ic * 4.5
            x2 = _merkez_x(zn, egri) + ic * 4.5
            h = 9.5
            w = ic * 13.0
            s.yuzey([[x1, 0, zz], [x1 + w, h, zz], [x2 + w, h, zn], [x2, 0, zn]],
                    renk, katman=3)                                  # egim
            s.yuzey([[x1 + w, h, zz], [x1 + w * 2.4, h + 1.5, zz],
                     [x2 + w * 2.4, h + 1.5, zn], [x2 + w, h, zn]],
                    ust_renk, katman=3)                              # tepe duzlugu
        z = z2


def _tepe(s, x, z, genislik, derinlik, yukseklik, renk):
    """Sirt seklinde tepe: kutu kullaninca gunduzde dumduz bir pano gibi
    goruluyordu, gercek bir tepe gibi egimli olmali."""
    x0, x1 = x - genislik / 2, x + genislik / 2
    z0, z1 = z - derinlik / 2, z + derinlik / 2
    xm = x
    s.yuzey([[x0, 0, z0], [xm, yukseklik, z0], [xm, yukseklik, z1], [x0, 0, z1]], renk)
    s.yuzey([[x1, 0, z0], [x1, 0, z1], [xm, yukseklik, z1], [xm, yukseklik, z0]], renk)
    s.yuzey([[x0, 0, z0], [x1, 0, z0], [xm, yukseklik, z0]], renk)
    s.yuzey([[x0, 0, z1], [xm, yukseklik, z1], [x1, 0, z1]], renk)


def _agac(s, x, z, h, govde, yaprak):
    s.kutu([x, h * 0.22, z], [0.26, h * 0.44, 0.26], govde)
    tepe_y = h * 0.42
    for i in range(4):                       # dort yuzlu basit tac
        a0 = math.pi / 2 * i
        a1 = a0 + math.pi / 2
        s.yuzey([[x + math.cos(a0) * 0.95, tepe_y, z + math.sin(a0) * 0.95],
                 [x + math.cos(a1) * 0.95, tepe_y, z + math.sin(a1) * 0.95],
                 [x, h, z]], yaprak)


def kare_viraj3b(t, toplam=55.0, gosterge=True):
    """gosterge=False: HUD'suz temiz kare (Story arka plani icin)."""
    if s2.VIRAJ_FAZLAR:
        derinlik, bukum, (etiket, renk) = s2.viraj_evre_fazli(t, toplam)
        engel = etiket.startswith("ENGELE")
    else:
        derinlik, bukum, (etiket, renk) = s2.viraj_evre(t)
        engel = (t % s2.VIRAJ_DONGU) >= 11.0

    # derinlik -> EGRILIK. Viraj keskinlestikce kaybolus noktasi kendiliginden
    # yaklasir; artik elle kaydirilan bir "gorus mesafesi" yok.
    # derinlik -> egrilik. Araligi genislettik: 0.02 ~ dumduz (R~500 m),
    # 0.36 ~ keskin viraj (R~28 m). Eskisi en acik halde bile kavisli kaliyordu.
    egri = -(0.08 + derinlik * 8.0)
    ic = -1 if egri < 0 else 1

    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    zc = -10.0                      # cim de seritlere bolunur (sis dogru calissin)
    while zc < 240:
        s.yuzey([[-200, 0, zc], [200, 0, zc], [200, 0, zc + 12], [-200, 0, zc + 12]],
                cim, katman=0)
        zc += 12.0
    global _vy
    _vy = (globals().get("_vy", 0.0) + 0.60) % 9.0

    adim = 2.6
    z = -40.0
    while z < 185:
        z2 = z + adim
        x1, x2 = _merkez_x(z, egri), _merkez_x(z2, egri)
        s.yuzey([[x1 - 3.9, 0.01, z], [x1 + 3.9, 0.01, z],
                 [x2 + 3.9, 0.01, z2], [x2 - 3.9, 0.01, z2]], asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[x1 + yan * 3.9, 0.02, z], [x1 + yan * 3.74, 0.02, z],
                     [x2 + yan * 3.74, 0.02, z2], [x2 + yan * 3.9, 0.02, z2]],
                    (208, 208, 202), katman=2)
        z = z2
    for i in range(-5, 24):                               # kesikli orta cizgi
        z0 = i * 9.0 - _vy
        if z0 < -38:
            continue
        z1 = z0 + 4.0
        x1, x2 = _merkez_x(z0, egri), _merkez_x(z1, egri)
        s.yuzey([[x1 - 0.11, 0.02, z0], [x1 + 0.11, 0.02, z0],
                 [x2 + 0.11, 0.02, z1], [x2 - 0.11, 0.02, z1]], (212, 212, 206), katman=2)
    for i in range(-4, 22):                               # kenar dubalari
        z0 = i * 9.0 - _vy
        if z0 < -36:
            continue
        for yan in (-1, 1):
            x = _merkez_x(z0, egri) + yan * 4.6
            s.kutu([x, 0.45, z0], [0.10, 0.90, 0.10],
                   (225, 228, 225) if GUNDUZ else (150, 155, 150), katman=3)
            s.kutu([x, 0.80, z0], [0.13, 0.16, 0.12],
                   TURUNCU if yan > 0 else KREM, katman=3)

    _yamac(s, egri, ic, _vy,
           (72, 104, 62) if GUNDUZ else (24, 34, 26),
           (96, 128, 80) if GUNDUZ else (28, 40, 30))

    # Motosiklet sahnede: viraja giren surucuyu ARKADAN gormek konuyu
    # seviye POV'dan cok daha iyi anlatiyor. Seviye kamerada yakin asfalt
    # karenin %60'ini yutuyordu.
    # SERIT ICI KONUM: yol +-3.9 m, orta cizgi 0'da -> sag serit 0..3.9.
    # Orta cizginin uzerinde gitmek yanlisti. Konum ayrica viraja gore degisir:
    # sola donen virajda sagda durmak gorusu acar, saga donende tersi.
    # 1.0 = seridin solu, 1.95 = ortasi, 2.9 = sagi.
    mz = 7.0
    # Serit ici konum virajin KESKINLIGINE gore: viraj ne kadar keskinse
    # o kadar disa (sola donen virajda seridin sagina) cikilir, duzlukte
    # seridin soluna donulur. Seridin solu 1.78, ortasi ~2.3, sagi 2.90.
    k = min(1.0, abs(egri) / 2.4)
    hedef_serit = 1.78 + 1.12 * k
    global _serit
    _serit = globals().get("_serit", 1.95)
    _serit += (hedef_serit - _serit) * 0.022          # yumusak gecis
    mx = _merkez_x(mz, egri) + _serit
    yon = _egim(mz, egri)
    yatis = -yon * 1.5                       # viraja yatis
    R = donus([0, 1, 0], yon) @ donus([0, 0, 1], yatis)
    global _vtek
    _vtek = (globals().get("_vtek", 0.0) + 0.42) % (2 * math.pi)
    model, _, _ = motosiklet(0.0, _vtek)
    s.ekle(model, R=R, t=[mx, 0.0, mz])

    for i in range(-2, 16):                               # yol kenari agaclari
        za = i * 13.0 - _vy * 0.8
        if za < -20:
            continue
        for yan in (-1, 1):
            xa = _merkez_x(za, egri) + yan * (9.0 + (i % 3) * 2.5)
            _agac(s, xa, za, 5.0 + ((i * 5 + yan) % 4) * 1.4,
                  (84, 66, 48) if GUNDUZ else (34, 30, 26),
                  (54, 104, 52) if GUNDUZ else (24, 38, 26))
    if GUNDUZ:                                            # ufuktaki daglar
        for i in range(7):
            mx2 = -220 + i * 78
            _tepe(s, mx2, 330 + (i % 3) * 40, 150, 90, 34 + (i % 4) * 11,
                  (104, 132, 140))

    # Kamera motosikleti kadrajda tutmali: cok ileriye nisan alinca keskin
    # virajda bakis yana savruluyor ve motosiklet kareden cikiyordu. Hedef,
    # motosiklet ile yolun ilerisi arasinda harmanlanir.
    bx = _merkez_x(mz, egri) + _serit
    ax = _merkez_x(22, egri) + _serit * 0.8
    goz = np.array([_merkez_x(-6, egri) + _serit + 0.4, 3.05, -6.0])
    bak = np.array([0.62 * bx + 0.38 * ax, 1.05, 18.0])
    kamera = Kamera(goz, bak, G, Y, fov=52)
    s.ciz(d, kamera, gok)

    if not gosterge:          # Story gibi kullanimlar icin temiz kare
        return im

    # --- kaybolus noktasi isareti (3B noktanin ekrandaki yeri) ------------
    limit = _limit_mesafe(_serit, egri, ic)
    nk = np.array([[_merkez_x(limit, egri), 0.9, limit]])
    kn = kamera.kameraya(nk)
    if kn[0, 2] > 0.3:
        mx, my = kamera.ekrana(kn)[0]
        mx, my = float(np.clip(mx, 90, G - 90)), float(np.clip(my, 260, 1300))
        rr = int(34 * (1.0 + 0.12 * math.sin(t * 5)))
        d.ellipse([mx - rr, my - rr, mx + rr, my + rr], outline=renk, width=7)
        for dx, dy in ((-1, 0), (1, 0), (0, -1)):
            d.line([mx + dx * (rr + 20), my + dy * (rr + 20),
                    mx + dx * (rr - 6), my + dy * (rr - 6)], fill=renk, width=5)
        f = s2.font(40)
        tw = d.textlength(etiket, font=f)
        if engel:
            # Engel ve kacis oku kaybolus noktasinin hemen altinda beliriyor;
            # etiket orada kalirsa kirmizi carpi yaziyi kesiyordu.
            ex, ey = (G - tw - 52) / 2, 268
        else:
            ex = min(max(mx - tw / 2 - 26, 40), G - tw - 66)
            ey = my + 56
        d.rounded_rectangle([ex, ey, ex + tw + 52, ey + 64], 14,
                            fill=(0, 0, 0, 175), outline=renk, width=4)
        s2.yazi(d, (ex + 26, ey + 11), etiket, 40, renk)
        d.line([(G / 2, Y - 90), (mx, my)], fill=(255, 255, 255, 40), width=5)

    if engel:                                              # hedef sabitlemesi
        for nokta, cizim in (([_merkez_x(34, egri) + 3.0, 0.05, 34.0], "engel"),
                             ([_merkez_x(34, egri) + 0.9, 1.2, 34.0], "bosluk")):
            kn = kamera.kameraya(np.array([nokta]))
            if kn[0, 2] <= 0.3:
                continue
            px, py = kamera.ekrana(kn)[0]
            if cizim == "engel":
                d.ellipse([px - 110, py - 34, px + 110, py + 34], fill=(74, 66, 56))
                d.line([px - 86, py - 62, px + 86, py + 56], fill=KIRMIZI, width=13)
                d.line([px + 86, py - 62, px - 86, py + 56], fill=KIRMIZI, width=13)
            else:
                d.line([(px, py + 150), (px, py - 20)], fill=YESIL, width=11)
                d.polygon([(px - 30, py - 16), (px + 30, py - 16), (px, py - 76)], fill=YESIL)
    return im




# ---------------------------------------------------------------------------
#  TUTUS DAIRESI: FREN VE VIRAJ AYNI KASADAN HARCAR
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Tek varsayim ekranda yazili: tutusun bittigi yatis
# acisi (TUTUS_LIMIT). Geri kalan her sey ondan tureviyor.
#
# LASTIGIN VEREBILECEGI YATAY KUVVET TEKTIR. Viraj icin kullanilan kuvvetle
# fren icin kullanilan kuvvet AYNI butceden cikar ve VEKTOREL toplanir:
#     (viraj)^2 + (fren)^2  <=  (toplam tutus)^2
# Bu yuzden gosterge bir DAIREDIR: ucu dairenin disina cikamazsin.
#
# Diger derslerle ayni temel: duzgun virajda yanal ivme = g*tan(yatis)
# (ders 17, 20, 21). Tutusun bittigi yatis L ise toplam tutus mu = tan(L).
# O zaman yatis a'da:
#     viraj payi      u = tan(a) / tan(L)             (butcenin ne kadari)
#     frene kalan     f = sqrt(1 - u^2)               (tam frenin orani)
#     durma mesafesi  1/f  kat                        (ayni hizdan)
#
# L = 40 derece icin (olculdu, yuvarlanmadi):
#     10 -> u %21,0   f %97,8   x1,02
#     20 -> u %43,4   f %90,1   x1,11
#     30 -> u %68,8   f %72,6   x1,38
#     36 -> u %86,6   f %50,0   x2,00      <- frenin YARISI
#     38 -> u %93,1   f %36,5   x2,74
#
# f = 1/2 olan yatis TAM 36,0 derece cikiyor, yani limitin YALNIZCA 4 DERECE
# altinda frenin yarisi gitmis oluyor. Dersin can alici noktasi bu.
TUTUS_LIMIT = 40.0                 # VARSAYIM (ekranda yazili)
TUTUS_V = 60.0 / 3.6
TUTUS_KAPPA = math.tan(math.radians(26.0)) * 9.81 / (TUTUS_V ** 2)

TUTUS_NOKTA = {
    "butce":    ("TEK BİR BÜTÇE", "viraj ve fren aynı kasadan harcar", None),
    "yirmi":    ("20 DERECE", "bütçenin %43'ü viraja gitti", 20.0),
    "otuz":     ("30 DERECE", "fren gücünün %27'si yok", 30.0),
    "otuzalti": ("36 DERECE", "frenin YARISI gitti", 36.0),
    # "mesafe" fazinda aci SABIT DEGIL: 34 ile 38,5 arasinda gidip geliyor.
    # Sabit 36'da sahne "otuzalti" ile birebir ayni kaliyordu, yani adim
    # degisiyor ama ekranda hicbir sey degismiyordu. Salinim limite
    # yaklasmanin ne kadar PAHALI oldugunu gosteriyor:
    #   34,0 -> u %80,4  fren %59,5  mesafe x1,68
    #   38,5 -> u %94,8  fren %31,9  mesafe x3,14
    # 4,5 derece, mesafe neredeyse iki kati.
    "mesafe":   ("SON DERECELER PAHALI", "4 derece, mesafe 1,7'den 3,1'e", None),
    "kural":    ("ÖNCE DOĞRULT, SONRA FREN", "doğruldukça fren geri gelir", None),
}
TUTUS_FAZ = [(4.0, "butce")]


def tutus_faz_ayarla(metin):
    """sahne_fazlari: "4:butce, 12:yirmi, ..." """
    global TUTUS_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in TUTUS_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen tutus noktasi '{ad}'")
        f.append((float(t_str), ad))
    TUTUS_FAZ = sorted(f)


def tutus_evre(t):
    ad, bas = TUTUS_FAZ[0][1], TUTUS_FAZ[0][0]
    for z, a in TUTUS_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def tutus_pay(aci):
    """Yatis acisinda tutus butcesinin VIRAJA giden orani (0..1)."""
    u = math.tan(math.radians(aci)) / math.tan(math.radians(TUTUS_LIMIT))
    return min(1.0, max(0.0, u))


def tutus_fren(aci):
    """Ayni anda kullanilabilecek frenin, tam frene orani (0..1)."""
    return math.sqrt(max(0.0, 1.0 - tutus_pay(aci) ** 2))


def _tutus_aci(anahtar, gecen):
    """Fazin o anindaki yatis acisi."""
    sabit = TUTUS_NOKTA[anahtar][2]
    if sabit is not None:
        return sabit
    if anahtar == "butce":
        # 0'dan limite yaklasip geri donen suspus: butcenin dolusu izlenir
        p = (gecen / 6.0) % 1.0
        return 38.0 * math.sin(math.pi * p)
    if anahtar == "mesafe":
        p = (gecen / 4.0) % 1.0
        return 34.0 + 4.5 * (1.0 - math.cos(2 * math.pi * p)) / 2.0
    # "kural": 36'dan dogrulma. Fren cubugu dolarken izlenir.
    return 36.0 * (1.0 - yumusak(min(1.0, gecen / 3.5)))


def _tutus_dairesi(d, cx, cy, R, aci, yon=1):
    """Tutus dairesi: yatay kol viraja giden pay, dikey kol frene kalan.

    Dairenin YARICAPI toplam tutus. Uc nokta daireNIN USTUNDE durur, cunku
    (viraj)^2 + (fren)^2 = (toplam)^2. Daire disina cikmak = kaymak."""
    u, f = tutus_pay(aci), tutus_fren(aci)
    ax, ay = cx + yon * u * R, cy
    bx, by = ax, cy - f * R

    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(10, 14, 20, 200),
              outline=(126, 136, 148), width=4)
    # Eksenler
    d.line([(cx - R, cy), (cx + R, cy)], fill=(70, 78, 88), width=2)
    d.line([(cx, cy - R), (cx, cy + R)], fill=(70, 78, 88), width=2)
    # Viraja giden pay (yatay). Yon virajin yonu: saga donuyoruz, yanal
    # kuvvet de saga, yani kol motosikletin yattigi tarafa uzaniyor.
    d.line([(cx, cy), (ax, ay)], fill=TURUNCU, width=11)
    # Frene kalan (dikey) - uc nokta tam dairenin uzerinde
    fren_renk = KIRMIZI if f < 0.55 else (TURUNCU if f < 0.8 else YESIL)
    d.line([(ax, ay), (bx, by)], fill=fren_renk, width=11)
    d.ellipse([bx - 11, by - 11, bx + 11, by + 11], fill=KREM)
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(150, 158, 168))
    return fren_renk


def kare_tutus3b(t):
    """Saga donen viraj + tutus dairesi gostergesi."""
    anahtar, faz_bas = tutus_evre(t)
    etiket, aciklama, _ = TUTUS_NOKTA[anahtar]
    aci = _tutus_aci(anahtar, max(0.0, t - faz_bas))
    u, f = tutus_pay(aci), tutus_fren(aci)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _tut_s, _tut_tek
    _tut_s = (globals().get("_tut_s", 0.0) + TUTUS_V / FPS) % 8.0
    _tut_tek = (globals().get("_tut_tek", 0.0)
                + TUTUS_V / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    def kx(z):
        return 0.0 if z <= 0 else TUTUS_KAPPA * z * z / 2.0

    z = -14.0
    while z < 66:
        z2 = z + 3.0
        a, b = kx(z), kx(z2)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[a - 4.2, 0.01, z], [a + 4.2, 0.01, z],
                 [b + 4.2, 0.01, z2], [b - 4.2, 0.01, z2]], asfalt, katman=1)
        for yan in (-1, 1):
            s.yuzey([[a + yan * 4.0, 0.02, z], [a + yan * 3.86, 0.02, z],
                     [b + yan * 3.86, 0.02, z2], [b + yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-2, 14):
        zc = i * 8.0 - _tut_s
        a, b = kx(zc), kx(zc + 3.6)
        s.yuzey([[a - 0.11, 0.02, zc], [a + 0.11, 0.02, zc],
                 [b + 0.11, 0.02, zc + 3.6], [b - 0.11, 0.02, zc + 3.6]],
                (210, 210, 205), katman=2)

    x0 = FREN_SERIT
    model, _, _ = motosiklet(0.0, _tut_tek, 0.0)
    # Saga donuyoruz: yatis > 0 SOLA yatirir, o yuzden isaret ters.
    s.ekle(model, R=donus([0, 0, 1], -math.radians(aci)), t=[x0, 0.0, 0.0])

    # KADRAJ SAYIYLA KURULDU (KURALLAR.md). Tam arkadan, YATAY eksen:
    # boyle bakinca yatis en iyi okunuyor ve hesap basit kaliyor.
    #   ekran_y = 960 - (y - goz) * F/mesafe
    # Motosikletin EN ALCAK gorunen noktasi ARKA lastigin temasi (y=0) ve o
    # kameraya en yakin olan: mesafe D-0,73. En YUKSEK nokta kaskin tepesi
    # (y=1,83), mesafe D-0,30. Ilk denemede bu fark hesaba katilmadigi icin
    # arka lastik 1291'e, yani adim yazisi bandinin (1302) 11 piksel dibine
    # dusmustu. Iki denklem, iki bilinmeyen (F ve goz):
    #   goz*F/(D-0,73)        = 1270-960 = 310
    #   (1,83-goz)*F/(D-0,30) =  960-850 = 110
    # D=11,2 icin toplayinca 1,83*F = 310*10,47 + 110*10,90 = 4445,
    #   F = 2429  ->  goz = 1,336 m  ->  fov = 2*atan(960/2429) = 43,1 derece
    TUT_D = 11.2
    _f = (310.0 * (TUT_D - 0.73) + 110.0 * (TUT_D - 0.30)) / 1.83
    TUT_GOZ = 310.0 * (TUT_D - 0.73) / _f
    kamera = Kamera([x0 + 0.35, TUT_GOZ, -TUT_D], [x0 + 0.35, TUT_GOZ, 14.0],
                    G, Y, fov=2 * math.degrees(math.atan(960.0 / _f)))
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if f < 0.55 else (TURUNCU if f < 0.8 else YESIL)
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    # ph 366 iken seridin alti 816'ya geliyordu, motosikletin tepesi ise
    # 36 derece yatista 827'ye cikiyor: 11 piksel pay. 356 ile 21 oldu.
    px, py, pw, ph = 62, 450, G - 124, 356
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    _tutus_dairesi(d, px + 190, py + 180, 128, aci)
    s2.yazi(d, (px + 190, py + 322), "TUTUŞ DAİRESİ", 22, (150, 155, 162),
            ortala=True)

    sx = px + 372
    s2.yazi(d, (sx, py + 18), "YATIŞ", 24, (150, 155, 162))
    s2.yazi(d, (sx + 136, py + 4), f"{aci:.0f}°", 52, KREM)
    for i, (ad, metin, renk) in enumerate((
            ("VİRAJA GİDEN", f"%{u * 100:.0f}", TURUNCU),
            ("FRENE KALAN", f"%{f * 100:.0f}", ust_renk),
            ("DURMA MESAFESİ",
             ("—" if f <= 0.02 else f"×{1 / f:.2f}".replace(".", ",")),
             ust_renk))):
        yy = py + 84 + i * 76
        s2.yazi(d, (sx, yy + 14), ad, 26, (150, 155, 162))
        # Deger OLCULEN etiket genisliginden sonra, sabit x ile degil.
        gx = sx + max(268.0, d.textlength(ad, font=s2.font(26)) + 28)
        s2.yazi(d, (gx, yy), metin, 46, renk)
    s2.yazi(d, (sx, py + 306),
            f"varsayım: tutuş {TUTUS_LIMIT:.0f}°'de biter · gerisi türev",
            20, (124, 132, 142))
    return im




# ---------------------------------------------------------------------------
#  LASTIK BASINCI: TUTUSU TASIYAN YER KREDI KARTI KADAR
# ---------------------------------------------------------------------------
# BU SAHNEYI HICBIR DERS KULLANMIYOR — ve bu bilincli.
# 21.11.2026'da ders 24 olarak hazirlandi, sonra scripts/cakisma.py
# content/dis_yayinlar.yml'de 07.10.2026 tarihli, YAYINDA olan bir
# "Lastik Basinci" buldu. Ayni konuyu iki kez yayinlamama kurali geregi
# ders yapilmadi; ders 24 "kamber" oldu. Sahne silinmedi cunku hesaplari
# ve olculeri hazir: AAE o yayindan yeterince farkli oldugunu soylerse
# tek yapilacak is bir ders dosyasi yazmak (sahne: basinc).
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Lastik genislikleri KENDI MODELIMIZDEN olculdu
# (assets/adv_motor): on 11,3 cm, arka 17,0 cm. Varsayimlar ekranda yazili:
# motosiklet+surucu 250 kg, yuksuz dagilim 50/50 (ders 22 ile ayni), ve
# atmosfer basinci 1,0 bar.
#
# 1) TEMAS ALANI.  Lastik esnek bir zarf; icerideki hava basinci yuku
#    tasiyor. Ilk mertebede:
#        alan = yuk / basinc
#    (Karkasin kendisi de bir miktar yuk tasir, yani gercek alan bundan bir
#    parca kucuktur. Bu yuzden derste "yaklasik" deniyor ve karsilastirma
#    ORAN uzerinden yapiliyor; oranlar karkas payindan etkilenmez.)
#        125 kg = 1226 N
#        1,5 bar -> 81,8 cm2     2,0 -> 61,3     2,2 -> 55,7
#        2,5 bar -> 49,0 cm2     2,9 -> 42,3
#    Kredi karti 8,56 x 5,40 = 46,2 cm2. Yani 2,5 barda HER lastigin yere
#    degdigi yer asagi yukari BIR KREDI KARTI.
#    2,5'tan 2,0'a dusunce alan tam %25 buyuyor (alan ~ 1/basinc).
#
# 2) SICAKLIK.  Lastikteki hava icin P_mutlak ~ T (hacim kabaca sabit):
#        P2 = (P1 + 1,0) * T2/T1 - 1,0        T mutlak (Kelvin)
#        5 C'de 2,5 bar  -> 45 C'de 3,00 bar   (+0,50)
#        45 C'de 2,5 bar -> 5 C'de  2,06 bar   (-0,44)  <- TUZAK
#        25 C'de 2,5 bar -> 0 C'de  2,21 bar   (-0,29)  mevsim etkisi
#    Sicakken olcup 2,5'a indirirsen sogukta 2,06 ile gidiyorsun: temas
#    alani hedeflenenin %21 ustunde, lastik her turda fazladan eziliyor.
#
# NE SOYLENMIYOR: buyuk temas alani "daha cok tutus" DEMEK DEGIL, ve
# dusuk basincin isinma/asinma etkisi rakamla verilmiyor — ikisi de
# lastigin kendi olculeri olmadan hesaplanamaz. Derste nitel birakildi.
BAS_KUTLE = 250.0                 # motosiklet + surucu (varsayim, ekranda)
BAS_AKS = 125.0                   # aks basina (50/50 varsayimi, ders 22)
BAS_ON_EN = 0.113                 # m - KENDI modelimizden olculdu
BAS_ARKA_EN = 0.170               # m - KENDI modelimizden olculdu
BAS_ATM = 1.0                     # bar, atmosfer (varsayim)
BAS_KART = (8.56, 5.398)          # cm - kredi karti
BAS_HEDEF = 2.5                   # bar - dersin referans basinci


def bas_alan(bar, kg=BAS_AKS):
    """Temas alani, cm2.  alan = yuk / basinc (ilk mertebe)."""
    return kg * 9.81 / (max(0.2, bar) * 1e5) * 1e4


def bas_uzunluk(bar, en_m):
    """Temas izinin UZUNLUGU, m. Genislik lastigin kendi genisligi."""
    return (bas_alan(bar) / 1e4) / en_m


def bas_donustur(bar, t1, t2):
    """t1'de bar olan basinc t2'de kac bar gosterir (mutlak uzerinden)."""
    return (bar + BAS_ATM) * (t2 + 273.15) / (t1 + 273.15) - BAS_ATM


BAS_NOKTA = {
    # "iki avuc kadar" diye yazmistim: avuc ici alanini HIC OLCMEDIM,
    # yani kaynagi olmayan bir sayiydi. Kredi karti zaten ekranda
    # cizili ve olculu: 2,5 barda on+arka 98,1 cm2 = 2,12 kart.
    "avuc":  ("İKİ KREDİ KARTI KADAR YER", "alan = yük / basınç", None,
              # "2,5 barda" SART: bu fazda basinc 1,65 ile 2,88 arasinda
              # salinarak alanin nasil buyuyup kuculdugunu gosteriyor,
              # yani ekrandaki anlik toplam 85 ile 148 cm2 arasi. Sabit
              # "98 cm2" notu hangi basinca ait oldugunu soylemeden
              # yazilinca ekrandaki sayiyla celisiyordu.
              "2,5 barda ön + arka 98 cm² · kart 46 cm²"),
    "dusuk": ("2,5 YERİNE 2,0 BAR", "alan tam %25 büyüyor", 2.0,
              "basınç %20 düştü · alan %25 büyüdü"),
    "sicak": ("SICAK LASTİK YÜKSEK GÖSTERİR", "5°C'de 2,5 → 45°C'de 3,00",
              None, "aynı hava, sadece ısındı"),
    "tuzak": ("SICAKKEN AYARLAMA", "soğuyunca 2,06 bar kalırsın", None,
              "hedefin 0,44 bar altı · alan %21 fazla"),
    "kis":   ("KIŞ SABAHI 0,29 BAR ALIR", "25°C'de 2,5 → 0°C'de 2,21",
              None, "sen hiçbir şey yapmadan"),
    "kural": ("SOĞUKKEN ÖLÇ", "el kitabındaki değere ayarla", BAS_HEDEF,
              "yüklüyken arkayı artır · ders 22"),
}
BAS_FAZ = [(4.0, "avuc")]


def bas_faz_ayarla(metin):
    """sahne_fazlari: "4:avuc, 12:dusuk, ..." """
    global BAS_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in BAS_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen basinc noktasi '{ad}'")
        f.append((float(t_str), ad))
    BAS_FAZ = sorted(f)


def bas_evre(t):
    ad, bas = BAS_FAZ[0][1], BAS_FAZ[0][0]
    for z, a in BAS_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _bas_deger(anahtar, gecen):
    """O andaki basinc (bar)."""
    sabit = BAS_NOKTA[anahtar][2]
    if sabit is not None:
        return sabit
    if anahtar == "avuc":
        # 1,5 ile 2,9 arasinda gidip gelir: alanin basincla nasil
        # soludugu tek bakista gorulsun.
        p = (gecen / 7.0) % 1.0
        return 2.2 + 0.7 * math.sin(2 * math.pi * p)
    if anahtar == "sicak":
        return bas_donustur(BAS_HEDEF, 5.0, 45.0)      # 3,00
    if anahtar == "tuzak":
        return bas_donustur(BAS_HEDEF, 45.0, 5.0)      # 2,06
    return bas_donustur(BAS_HEDEF, 25.0, 0.0)          # kis: 2,21


def _bas_iz(d, x0, y0, olcek, bar):
    """Temas izini ve kredi kartini AYNI olcekte, yan yana cizer.

    Kart bir sus degil: alanin ne kadar kucuk oldugu ancak bilinen bir
    seye gore okunuyor. 2,5 barda ikisi neredeyse ayni."""
    ren = YESIL if abs(bar - BAS_HEDEF) < 0.12 else (
        KIRMIZI if bar < BAS_HEDEF - 0.12 else TURUNCU)
    cizimler = (("ÖN", BAS_ON_EN, ren), ("ARKA", BAS_ARKA_EN, ren),
                ("KREDİ KARTI", None, (150, 158, 168)))
    x = x0
    for ad, en_m, renk in cizimler:
        if en_m is None:
            g, u = BAS_KART
            d.rectangle([x, y0 - u * olcek, x + g * olcek, y0], outline=renk,
                        width=3)
            s2.yazi(d, (x + g * olcek / 2, y0 + 10), ad, 20, renk, ortala=True)
            s2.yazi(d, (x + g * olcek / 2, y0 - u * olcek - 28),
                    f"{g * BAS_KART[1]:.0f} cm²".replace(".", ","), 20, renk,
                    ortala=True)
            x += g * olcek + 34
            continue
        g = en_m * 100.0
        u = bas_uzunluk(bar, en_m) * 100.0
        d.rectangle([x, y0 - u * olcek, x + g * olcek, y0],
                    fill=renk + (120,), outline=renk, width=3)
        s2.yazi(d, (x + g * olcek / 2, y0 + 10), ad, 20, (190, 196, 204),
                ortala=True)
        s2.yazi(d, (x + g * olcek / 2, y0 - u * olcek - 28),
                f"{bas_alan(bar):.0f} cm²", 20, renk, ortala=True)
        x += g * olcek + 34
    return x


def kare_basinc3b(t):
    """Yan gorus: temas izleri isaretli, ustte gercek olcekli karsilastirma."""
    anahtar, faz_bas = bas_evre(t)
    etiket, aciklama, _, notu = BAS_NOKTA[anahtar]
    bar = _bas_deger(anahtar, max(0.0, t - faz_bas))
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _bas_tek
    _bas_tek = (globals().get("_bas_tek", 0.0) + 0.16) % (2 * math.pi)

    z = -30.0
    while z < 120:
        z2 = z + 6.0
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -30.0
        while zz < 90:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2

    model, _, _ = motosiklet(0.0, _bas_tek, 0.0, surucu=False)
    s.ekle(model, t=[0.0, 0.0, 0.0])

    # Temas izleri: basinc dustukce UZUYORLAR. 3B'de degisim birkac
    # piksel, o yuzden asil anlatim yukaridaki gercek olcekli cizimde;
    # buradakiler izin NEREDE oldugunu gosteriyor.
    iz_renk = YESIL if abs(bar - BAS_HEDEF) < 0.12 else (
        KIRMIZI if bar < BAS_HEDEF - 0.12 else TURUNCU)
    for zc, en_m in ((0.74, BAS_ON_EN), (-0.73, BAS_ARKA_EN)):
        yari = bas_uzunluk(bar, en_m) / 2.0
        s.yuzey([[-en_m / 2, 0.03, zc - yari], [en_m / 2, 0.03, zc - yari],
                 [en_m / 2, 0.03, zc + yari], [-en_m / 2, 0.03, zc + yari]],
                iz_renk, katman=2)

    # KADRAJ SAYIYLA KURULDU (KURALLAR.md). Tam dik yan gorus.
    # En alcak gorunen nokta ARKA lastigin temasi (kameraya en yakin,
    # mesafe D-0,73); en yuksek nokta motorun tepesi y=1,579 (mesafe
    # D-0,30). Istenen: yer 1285 px (adim bandinin ustunde), tepe 840 px
    # (gosterge seridinin altinda). Iki denklem, iki bilinmeyen:
    #   goz*F/(D-0,73) = 325   ve   (1,579-goz)*F/(D-0,30) = 120
    BAS_D = 9.0
    _f = (325.0 * (BAS_D - 0.73) + 120.0 * (BAS_D - 0.30)) / 1.579
    BAS_GOZ = 325.0 * (BAS_D - 0.73) / _f
    kamera = Kamera([BAS_D, BAS_GOZ, -0.15], [0.0, BAS_GOZ, -0.15], G, Y,
                    fov=2 * math.degrees(math.atan(960.0 / _f)))
    s.ciz(d, kamera, gok)

    # Izin 3B kopyasi lastigin ALTINDA kaliyor. Dahasi, OLCTUM: bu
    # kameradan gercek iz ekranda 14 x 4 piksel cikiyor - lastigin
    # genisligi kamera eksenine paralel oldugu icin neredeyse tamamen
    # kisaliyor. Yani izi "gercek boyutunda" gostermenin anlami yok.
    # Cozum: izin gercek dortgeni yine kendi olcusunde ciziliyor ama
    # etrafina bir ISARET HALKASI konuyor. Halka bir olcu degil, isaret:
    # "yere burasi degiyor" diyor. NE KADAR oldugu panelde, gercek
    # olcekte. Buyutulmus sahte bir iz cizmek yaniltici olurdu.
    for zc, en_m in ((0.74, BAS_ON_EN), (-0.73, BAS_ARKA_EN)):
        yari = bas_uzunluk(bar, en_m) / 2.0
        kose = np.array([[-en_m / 2, 0.012, zc - yari],
                         [en_m / 2, 0.012, zc - yari],
                         [en_m / 2, 0.012, zc + yari],
                         [-en_m / 2, 0.012, zc + yari]])
        ek = kamera.ekrana(kamera.kameraya(kose))
        mx, my = float(ek[:, 0].mean()), float(ek[:, 1].mean())
        d.ellipse([mx - 30, my - 30, mx + 30, my + 30], outline=iz_renk,
                  width=5)
        d.polygon([tuple(q) for q in ek], fill=iz_renk + (230,),
                  outline=KREM, width=2)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = iz_renk
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    # KAYNAK BILGISI PANEL BASLIGINDA, ROZET BANDINDA DEGIL.
    # Once ders 35/36 gibi rozet bandina (y 1150-1196) koydum ve
    # kareye bakinca gordum: o bant bu sahnede BOS DEGIL, motosiklet
    # tam oradan geciyor, rozet govdenin ustunu kesiyordu. Olctum,
    # baska temiz yer de yok: panel 806'da bitiyor, motor 840-1300
    # arasini dolduruyor, 1300 sonrasi alt serit.
    # Cozum: bilgiyi panel basligina aldim. "· HEPSİ HESAP" ile
    # baslik 697 px'te bitiyor, bar sayisi 762'de basliyor - 65 px
    # bosluk kaliyor, cakismiyor.
    # Yerlesim: sayilar USTTE iki satir, cizim ALTTA kadraj boyu. Ilk
    # denemede baslik ile varsayim satiri ayni satirdaydi ve ust uste
    # biniyordu; cizim de dar bir kutuya sikisip okunmuyordu.
    px, py, pw, ph = 62, 450, G - 124, 356
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    # 992 idi: saga dayali iki yazi panelin ic sag kenarini (ev
    # standardi 990) asiyordu ve tasma37.py bunu 200 ornekte yakaladi.
    # Bu sahne hic yayinlanmadigi icin hic olculmemisti.
    # 28 de yetmedi: textlength ADVANCE olcer, textbbox ise son glifin
    # gercek sag kenarini — aradaki fark bu yazi tipinde 0,406 px, yani
    # saga textlength ile dayanan her yazi yarim piksel tasiyor. 30 ile
    # 2 px pay birakildi; gozle fark edilmiyor, kontrol temiz geciyor.
    sag = px + pw - 30
    s2.yazi(d, (px + 26, py + 14),
            "YERE DEĞEN YER · GERÇEK ÖLÇEK · HEPSİ HESAP", 22,
            (150, 155, 162))
    metin = f"{bar:.2f}".replace(".", ",") + " bar"
    s2.yazi(d, (sag - d.textlength(metin, font=s2.font(48)), py + 6), metin,
            48, ust_renk)
    s2.yazi(d, (px + 26, py + 46),
            "varsayım: 250 kg · 50/50 · atmosfer 1,0 bar", 19, (124, 132, 142))
    olcu = (f"ön iz {bas_alan(bar):.0f} cm² · "
            f"{bas_uzunluk(bar, BAS_ON_EN) * 100:.1f} cm".replace(".", ","))
    s2.yazi(d, (sag - d.textlength(olcu, font=s2.font(24)), py + 64), olcu,
            24, (190, 196, 204))
    if notu:
        s2.yazi(d, (px + 26, py + 78), notu, 22, ust_renk)
    _bas_iz(d, px + 40, py + 322, 20.0, bar)
    return im




# ---------------------------------------------------------------------------
#  KAMBER: VIRAJIN YANA EGIMI
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Tek varsayim ders 23 ile AYNI: tutusun bittigi
# yatis 40 derece. Geri kalan turev.
#
# Lastigin istedigi tutus, motosikletin YOLA GORE ne kadar yatik oldugudur
# - dikeye gore degil. Yol yana beta kadar egimliyse:
#       yola gore yatis = lambda - beta
#       gereken tutus   = tan(lambda - beta)
# beta > 0: viraja ICE egimli (devletin yaptigi dever) - yol sana yardim eder
# beta < 0: DISA egimli ("ters kamber") - yol senden calar
#
# AYNI HIZ, AYNI YARICAP, lambda = 30 derece icin (40 derece limitle):
#   ice  +5  -> yola gore 25  tutus payi %55,6  frene kalan %83,1
#   duz   0  -> yola gore 30  tutus payi %68,8  frene kalan %72,6
#   disa -3  -> yola gore 33  tutus payi %77,4  frene kalan %63,3
#   disa -5  -> yola gore 35  tutus payi %83,4  frene kalan %55,1
#   disa -8  -> yola gore 38  tutus payi %93,1  frene kalan %36,5
#
# TUTUS ARTISI (duze gore, ayni hizda):
#   -3 -> tan33/tan30 = 1,125   %12 daha fazla tutus
#   -5 -> tan35/tan30 = 1,213   %21
#   -8 -> tan38/tan30 = 1,353   %35
#
# AZAMI HIZ (limitte, ayni yaricap): v ~ sqrt(tan(40 + beta))
#   -5 derece -> v x0,913: duzde 60 km/h girilen viraj 54,8 km/h
#
# DERSIN CAN ALICI YERI: 5 derecelik egimi GOZLE neredeyse secemezsin ama
# tutus butcenin %69'undan %83'une ciksin diye yeter; frene kalan %73'ten
# %55'e duser. Bu yuzden sahnedeki egim BUYUTULMEDEN, gercek acisiyla
# ciziliyor - ne kadar az gorundugu dersin kendisi.
KAM_LIMIT = 40.0                  # VARSAYIM (ekranda), ders 23 ile ayni
KAM_YATIS = 30.0                  # sahnedeki sabit yatis (dikeye gore)
KAM_V = 60.0 / 3.6
KAM_KAPPA = math.tan(math.radians(KAM_YATIS)) * 9.81 / (KAM_V ** 2)

KAM_NOKTA = {
    "duz":  ("DÜZ YOL", "yola göre yatış 30°", 0.0),
    "disa": ("DIŞA EĞİMLİ · 5°", "yola göre 35° oldu", -5.0),
    "cok":  ("DIŞA EĞİMLİ · 8°", "frenin %63'ü gitti", -8.0),
    "ice":  ("İÇE EĞİMLİ · 5°", "yol sana yardım ediyor", 5.0),
    "hiz":  ("AYNI VİRAJ, DAHA YAVAŞ", "60 km/h yerine 54,8", -5.0),
    "kural": ("KAMBERI GİRİŞTE OKU", "dışa eğimliyse yavaş gir", None),
}
KAM_FAZ = [(4.0, "duz")]


def kam_faz_ayarla(metin):
    """sahne_fazlari: "4:duz, 12:disa, ..." """
    global KAM_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in KAM_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen kamber noktasi '{ad}'")
        f.append((float(t_str), ad))
    KAM_FAZ = sorted(f)


def kam_evre(t):
    ad, bas = KAM_FAZ[0][1], KAM_FAZ[0][0]
    for z, a in KAM_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def kam_beta(anahtar, gecen):
    sabit = KAM_NOKTA[anahtar][2]
    if sabit is not None:
        return sabit
    # "kural": ice egimliden disa egimliye salinir, yolun degistigi gorulsun
    p = (gecen / 6.0) % 1.0
    return 5.0 * math.cos(2 * math.pi * p) - 1.5


def kam_pay(beta, yatis=KAM_YATIS):
    """Tutus butcesinin viraja giden orani (ders 23'teki u)."""
    u = (math.tan(math.radians(yatis - beta))
         / math.tan(math.radians(KAM_LIMIT)))
    return min(1.0, max(0.0, u))


def kam_fren(beta):
    return math.sqrt(max(0.0, 1.0 - kam_pay(beta) ** 2))


def kam_hiz(beta, v0=KAM_V * 3.6):
    """Ayni yaricapta AZAMI hiz (km/h). Limitte yola gore yatis = KAM_LIMIT,
    yani dikeye gore yatis KAM_LIMIT + beta:
        tan(lambda) = v^2/(g*R)  ->  v ~ sqrt(tan(KAM_LIMIT + beta))
    v0 duz yolun azami hizi olarak aliniyor (60 km/h)."""
    oran = math.sqrt(math.tan(math.radians(KAM_LIMIT + beta))
                     / math.tan(math.radians(KAM_LIMIT)))
    return v0 * oran


def _kam_kesit(d, cx, cy, R, beta, yatis=KAM_YATIS):
    """Yoldan kesit: yol cizgisi, yol dikmesi, motosiklet, aradaki aci.

    Egim GERCEK acisiyla ciziliyor, buyutulmeden: 5 derecenin ne kadar az
    goründügü dersin kendisi."""
    br = math.radians(beta)
    # Yol cizgisi: saga dogru beta kadar alcalir (ice egim) ya da yukselir
    dx, dy = math.cos(br) * R, -math.sin(br) * R
    d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=(176, 182, 190),
           width=7)
    # Yolun dikmesi (kesik): yatisin kime gore olculdugu bu
    nx, ny = math.sin(br) * R * 0.86, -math.cos(br) * R * 0.86
    adim = 13
    n = max(2, int(R * 0.86 / adim))
    for i in range(0, n, 2):
        a0, a1 = i / n, min(1.0, (i + 1) / n)
        d.line([(cx + nx * a0, cy + ny * a0), (cx + nx * a1, cy + ny * a1)],
               fill=(120, 128, 138), width=3)
    # Motosiklet: DIKEYE gore yatis kadar egik
    yr = math.radians(yatis)
    mx, my = math.sin(yr) * R * 0.95, -math.cos(yr) * R * 0.95
    renk = KIRMIZI if kam_fren(beta) < 0.55 else (
        TURUNCU if kam_fren(beta) < 0.8 else YESIL)
    d.line([(cx, cy), (cx + mx, cy + my)], fill=renk, width=11)
    d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=KREM)
    # Aradaki aci: YOLA GORE yatis
    yay = R * 0.46
    d.arc([cx - yay, cy - yay, cx + yay, cy + yay],
          start=-90 - yatis, end=-90 + beta, fill=renk, width=5)
    orta = math.radians((beta - yatis) / 2.0)
    s2.yazi(d, (cx + math.sin(orta) * yay * 1.32,
                cy - math.cos(orta) * yay * 1.32 - 16),
            f"{yatis - beta:.0f}°", 32, renk, ortala=True)
    return renk


def kare_kamber3b(t):
    """Saga donen viraj; yol yana egimli. Kesit gostergesi ustte."""
    anahtar, faz_bas = kam_evre(t)
    etiket, aciklama, _ = KAM_NOKTA[anahtar]
    beta = kam_beta(anahtar, max(0.0, t - faz_bas))
    pay, fren = kam_pay(beta), kam_fren(beta)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _kam_s, _kam_tek
    _kam_s = (globals().get("_kam_s", 0.0) + KAM_V / FPS) % 8.0
    _kam_tek = (globals().get("_kam_tek", 0.0)
                + KAM_V / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    tb = math.tan(math.radians(beta))

    def kx(z):
        return 0.0 if z <= 0 else KAM_KAPPA * z * z / 2.0

    def ky(x, z):
        """Yol yuzeyinin yuksekligi. beta>0 ice egim: sag taraf ALCAK."""
        return -(x - kx(z)) * tb

    z = -14.0
    while z < 66:
        z2 = z + 3.0
        a, b = kx(z), kx(z2)
        s.yuzey([[-95, ky(-95, z), z], [95, ky(95, z), z],
                 [95, ky(95, z2), z2], [-95, ky(-95, z2), z2]], cim, katman=0)
        s.yuzey([[a - 4.2, ky(a - 4.2, z) + 0.01, z],
                 [a + 4.2, ky(a + 4.2, z) + 0.01, z],
                 [b + 4.2, ky(b + 4.2, z2) + 0.01, z2],
                 [b - 4.2, ky(b - 4.2, z2) + 0.01, z2]], asfalt, katman=1)
        for yan in (-1, 1):
            x1, x2 = a + yan * 4.0, a + yan * 3.86
            x3, x4 = b + yan * 3.86, b + yan * 4.0
            s.yuzey([[x1, ky(x1, z) + 0.02, z], [x2, ky(x2, z) + 0.02, z],
                     [x3, ky(x3, z2) + 0.02, z2], [x4, ky(x4, z2) + 0.02, z2]],
                    (205, 205, 200), katman=2)
        z = z2
    for i in range(-2, 14):
        zc = i * 8.0 - _kam_s
        a, b = kx(zc), kx(zc + 3.6)
        s.yuzey([[a - 0.11, ky(a, zc) + 0.02, zc],
                 [a + 0.11, ky(a, zc) + 0.02, zc],
                 [b + 0.11, ky(b, zc + 3.6) + 0.02, zc + 3.6],
                 [b - 0.11, ky(b, zc + 3.6) + 0.02, zc + 3.6]],
                (210, 210, 205), katman=2)

    x0 = FREN_SERIT
    model, _, _ = motosiklet(0.0, _kam_tek, 0.0)
    golge(s, x0, 0.0, zemin=asfalt, yuk=ky(x0, 0.0) + 0.004)
    # Motosiklet DIKEYE gore yatik; yol egimli oldugu icin temas noktasi
    # da yolun o noktadaki yuksekliginde.
    s.ekle(model, R=donus([0, 0, 1], -math.radians(KAM_YATIS)),
           t=[x0, ky(x0, 0.0), 0.0])

    # KADRAJ SAYIYLA KURULDU (KURALLAR.md), ders 23 ile ayni yontem:
    #   goz*F/(D-0,73) = 1285-960 = 325   (arka lastik, kameraya en yakin)
    #   (1,83-goz)*F/(D-0,30) = 960-845 = 115   (kaskin tepesi)
    KAM_D = 11.2
    _f = (325.0 * (KAM_D - 0.73) + 115.0 * (KAM_D - 0.30)) / 1.83
    KAM_GOZ = 325.0 * (KAM_D - 0.73) / _f
    kamera = Kamera([x0 + 0.35, KAM_GOZ, -KAM_D], [x0 + 0.35, KAM_GOZ, 14.0],
                    G, Y, fov=2 * math.degrees(math.atan(960.0 / _f)))
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if fren < 0.55 else (TURUNCU if fren < 0.8 else YESIL)
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    s2.yazi(d, (G / 2, 404), aciklama, 28, (176, 182, 190), ortala=True)

    px, py, pw, ph = 62, 450, G - 124, 370
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    # Varsayim satiri BASLIK SATIRINDA, saga dayali. Once panelin altina
    # konmustu ve "AZAMI HIZ" satiriyla ust uste biniyordu; sag sutun
    # px+470'te basliyor, varsayim ise olculmeden 466'ya kadar uzuyordu.
    # Baslik kisa tutuldu: OLCTUM, "YOLDAN KESİT · GERÇEK AÇI" 351 px,
    # varsayim satiri 626 px, panel ici 904 px - ikisi 977 edip ust uste
    # biniyordu. "GERÇEK AÇI" vurgusu cizimin altina indi.
    s2.yazi(d, (px + 26, py + 14), "YOLDAN KESİT", 22, (150, 155, 162))
    varsayim = (f"varsayım: tutuş {KAM_LIMIT:.0f}°'de biter · yatış "
                f"{KAM_YATIS:.0f}° sabit · aynı yarıçap")
    s2.yazi(d, (px + pw - 26 - d.textlength(varsayim, font=s2.font(19)),
                py + 16), varsayim, 19, (124, 132, 142))
    _kam_kesit(d, px + 220, py + 310, 180, beta)
    s2.yazi(d, (px + 220, py + 332), "gerçek açı · büyütülmedi", 19,
            (124, 132, 142), ortala=True)

    # AZAMI HIZ satiri her fazda var: "hiz" fazinda panel yoksa o adim
    # "disa" ile birebir ayni kareyi veriyordu, yani adim degisiyor ama
    # ekranda hicbir sey degismiyordu (ders 22'de ayni tuzaga dusmustum).
    sx = px + 470
    satirlar = (
        ("KAMBER", (f"{beta:+.0f}°" if abs(beta) >= 0.5 else "0°"),
         (YESIL if beta > 0.5 else (KIRMIZI if beta < -0.5 else KREM))),
        ("YOLA GÖRE YATIŞ", f"{KAM_YATIS - beta:.0f}°", ust_renk),
        ("TUTUŞ PAYI", f"%{pay * 100:.0f}", TURUNCU),
        ("FRENE KALAN", f"%{fren * 100:.0f}", ust_renk),
        ("AZAMİ HIZ", f"{kam_hiz(beta):.1f}".replace(".", ",") + " km/h",
         ust_renk),
    )
    for i, (ad, deger, renk) in enumerate(satirlar):
        yy = py + 46 + i * 64
        s2.yazi(d, (sx, yy + 12), ad, 24, (150, 155, 162))
        gx = sx + max(300.0, d.textlength(ad, font=s2.font(24)) + 28)
        s2.yazi(d, (gx, yy), deger, 40, renk)
    return im




# ---------------------------------------------------------------------------
#  VIRAJIN CIZGISI: YARICAPI SEN SECERSIN
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Hepsi geometriden cozuldu; cozum ikiye bolme ile
# bu dosyada yapiliyor (CIZGI_COZ), yani rakamlar sabit yazilmis degil.
# Varsayimlar ekranda: ic kenar yaricapi 20 m, serit 3,5 m, tutus 40
# derecede biter (ders 23 ile ayni).
#
# 1) SAPMA (sagitta).  teta'lik bir viraji duz bir cizgiyle kesersen
#    yoldan en fazla
#        sapma = R * (1 - cos(teta/2))
#    kadar ayrilirsin. Bu sapma SERIT GENISLIGINDEN kucukse viraji
#    neredeyse duz gecebilirsin.
#        60 derece, R=21,75 -> sapma 2,91 m  <  3,5 m serit  -> neredeyse duz
#        90 derece, R=21,75 -> sapma 6,37 m  >  3,5 m serit  -> duzelmez
#
# 2) EN BUYUK YARICAP.  Serit icinde kalan, ic kenara apekste teget ve
#    giris/cikista dis kenara degen daire. 90 derece, ic kenar 20 m,
#    serit 3,5 m icin cozuldu:
#        serit ortasi (sabit)       21,75 m
#        disaridan gir, icerden gec 42,50 m      -> x1,95
#    Yarıcap neredeyse IKIYE katlaniyor ve tek degisen cizgi.
#
# 3) SONUC.  v ~ sqrt(R):  x1,95 yaricap -> x1,40 hiz, yani %40.
#    Ya da ayni hizda cok daha az yatis. 50 km/h'de:
#        serit ortasi  : yatis 42,1 deg -> tutus butcesinin %108'i. 40
#                        derece limitle bu MUMKUN DEGIL, kayarsin.
#        apeks cizgisi : yatis 24,8 deg -> butcenin %55'i, frene %83 kalir.
#    Ayni hiz, ayni viraj, ayni lastik: biri imkansiz, oburu rahat.
#
# NE SOYLENMIYOR: "ne kadar gec apeks" sorusunun rakami YOK. Gec apeks
# bir miktar yaricaptan vazgecip gorus ve cikis aliyor; ne kadar vazgecmek
# gerektigi virajin gorusunu NEYIN kapattigina bagli ve bu olculmeden
# bilinmez. Derste bu acikca soyleniyor, rakam uydurulmuyor.
CIZGI_IC = 20.0                   # m, ic kenar yaricapi (varsayim)
CIZGI_SERIT = 3.5                 # m, serit genisligi (varsayim)
CIZGI_LIMIT = 40.0                # derece, tutus limiti (ders 23 ile ayni)
CIZGI_V = 50.0                    # km/h, karsilastirma hizi


def _bisekt(f, a, b, n=120):
    fa = f(a)
    for _ in range(n):
        m = 0.5 * (a + b)
        fm = f(m)
        if (fa < 0) == (fm < 0):
            a, fa = m, fm
        else:
            b = m
    return 0.5 * (a + b)


def cizgi_coz(teta_deg, r_i=CIZGI_IC, w=CIZGI_SERIT):
    """Serit icine sigan EN BUYUK yaricap (apeks cizgisi).

    O merkez, apeks (r_i, 0), yol dairesinin merkezi C=(r_i-Rp, 0).
    P(a) = C + Rp*(cos a, sin a). Aranan Rp: O'dan teta/2 acisiyla
    gorulen nokta tam dis kenarda (r_i + w) olsun."""
    # Duz cizgi serite siginca cozum SONSUZ. Eskiden cozucu ust sinira
    # dayanip 1200 m gibi bir sayi veriyordu ve ekranda oyle yaziyordu.
    if cizgi_duz_sigar(teta_deg):
        return float("inf")
    r_o, t2 = r_i + w, math.radians(teta_deg) / 2.0

    def hata(Rp):
        def aci(a):
            x, y = r_i - Rp + Rp * math.cos(a), Rp * math.sin(a)
            return math.atan2(y, x) - t2
        a = _bisekt(aci, 1e-7, math.pi - 1e-7)
        x, y = r_i - Rp + Rp * math.cos(a), Rp * math.sin(a)
        return math.hypot(x, y) - r_o
    return _bisekt(hata, r_i + 1e-7, r_i * 60.0)


def cizgi_sapma(teta_deg, R=CIZGI_IC + CIZGI_SERIT):
    """Dis kenardan dis kenara DUZ gidersen ice en fazla ne kadar sapar.

    Olcu DIS kenardan aliniyor (R = ic kenar + serit), cunku duz cizgi
    oradan baslayip oraya bitiyor; serite sigmasi icin sapmanin SERIT
    GENISLIGINDEN kucuk olmasi gerekir. Orta cizgiden olcmek yaniltirdi."""
    return R * (1.0 - math.cos(math.radians(teta_deg) / 2.0))


def cizgi_duz_sigar(teta_deg):
    """Duz cizgi serite sigiyor mu? Sigiyorsa 'en buyuk yaricap' sonsuz."""
    return cizgi_sapma(teta_deg) <= CIZGI_SERIT


def cizgi_yatis(R, v_kmh=CIZGI_V):
    v = v_kmh / 3.6
    return math.degrees(math.atan(v * v / (9.81 * R)))


def cizgi_pay(R, v_kmh=CIZGI_V):
    return (math.tan(math.radians(cizgi_yatis(R, v_kmh)))
            / math.tan(math.radians(CIZGI_LIMIT)))


CIZGI_NOKTA = {
    # (etiket, aciklama, teta, vurgulanan cizgi)
    "sapma":  ("YARIÇAPI SEN SEÇERSİN", "sapma = R × (1 − cos(θ/2))", 90.0, None),
    "altmis": ("60 DERECE: SAPMA 3,15 m", "şerit 3,5 m — düz çizgi sığıyor", 60.0, "apeks"),
    "doksan": ("90 DERECE: SAPMA 6,88 m", "sığmaz, ama yarıçap katlanır", 90.0, "apeks"),
    "hiz":    ("21,75 → 42,50 METRE", "aynı tutuşla %40 daha hızlı", 90.0, "apeks"),
    "butce":  ("50 km/h, AYNI VİRAJ", "şerit ortası: 42° — mümkün değil", 90.0, "orta"),
    "kural":  ("GEÇ APEKS", "biraz yarıçaptan ver, görüş al", 90.0, "apeks"),
}
CIZGI_FAZ = [(4.0, "sapma")]


def cizgi_faz_ayarla(metin):
    global CIZGI_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in CIZGI_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen cizgi noktasi '{ad}'")
        f.append((float(t_str), ad))
    CIZGI_FAZ = sorted(f)


def cizgi_evre(t):
    ad, bas = CIZGI_FAZ[0][1], CIZGI_FAZ[0][0]
    for z, a in CIZGI_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


# --- Tepeden gorus yardimcilari --------------------------------------------
# Bir cizgi lesson'i YANDAN anlatilamaz: yaricap farki ancak kus bakisi
# okunuyor. O yuzden bu tek sahne TEPEDEN cekiliyor.
#   O = donus merkezi (orijin). Viraj fi = 180'den 180-teta'ya suzuluyor.
#   merkez cizgi yaricapi Rc = ic kenar + serit/2
CIZGI_RC = CIZGI_IC + CIZGI_SERIT / 2.0
CIZGI_DUZ = 6.0                   # m, giris ve cikistaki duz parcalar


def _cz_nokta(fi, R):
    return np.array([R * math.cos(fi), 0.0, R * math.sin(fi)])


def _cz_merkez_yol(teta_deg, n=90):
    """Yolun orta cizgisi: duz giris + yay + duz cikis. [(nokta, teget)]"""
    t = math.radians(teta_deg)
    fi0, fi1 = math.pi, math.pi - t
    nk = []
    g0 = _cz_nokta(fi0, CIZGI_RC)
    tg0 = np.array([math.sin(fi0), 0.0, -math.cos(fi0)])
    for i in range(12, 0, -1):
        nk.append((g0 - tg0 * (CIZGI_DUZ * i / 12.0), tg0))
    for i in range(n + 1):
        fi = fi0 + (fi1 - fi0) * i / n
        nk.append((_cz_nokta(fi, CIZGI_RC),
                   np.array([math.sin(fi), 0.0, -math.cos(fi)])))
    g1 = _cz_nokta(fi1, CIZGI_RC)
    tg1 = np.array([math.sin(fi1), 0.0, -math.cos(fi1)])
    for i in range(1, 13):
        nk.append((g1 + tg1 * (CIZGI_DUZ * i / 12.0), tg1))
    return nk


def _cz_apeks_yol(teta_deg, n=90):
    """Apeks cizgisi: ic kenara apekste teget, uclari dis kenarda.

    Teget UZANTI YOK: ucuna duz parca eklendiginde cizgi yolun disina,
    kadrajin kosesine dogru firliyordu (apeks dairesinin ucundaki teget
    giris duzuyle ayni yonde degil)."""
    t = math.radians(teta_deg)
    fim = math.pi - t / 2.0                    # apeks yonu (aci ortay)
    u = np.array([math.cos(fim), 0.0, math.sin(fim)])
    ud = np.array([-math.sin(fim), 0.0, math.cos(fim)])   # u'ya dik
    Rp = cizgi_coz(teta_deg)
    if math.isinf(Rp):
        # Duz cizgi sigiyor: dis kenarin iki ucunu DOGRU ile birlestir
        r_o = CIZGI_IC + CIZGI_SERIT
        p0 = _cz_nokta(math.pi, r_o)
        p1 = _cz_nokta(math.pi - t, r_o)
        tg = (p1 - p0) / np.linalg.norm(p1 - p0)
        return [(p0 + (p1 - p0) * i / n, tg) for i in range(n + 1)], Rp
    C = -(Rp - CIZGI_IC) * u
    # Uc acisi: O'dan teta/2 ile gorulen nokta
    def aci_hatasi(a):
        p = C + Rp * (math.cos(a) * u + math.sin(a) * ud)
        return (abs(math.atan2(p[2], p[0]) - fim) - t / 2.0)
    amax = _bisekt(aci_hatasi, 1e-6, math.pi / 2)
    nk = []
    for i in range(n + 1):
        a = -amax + 2 * amax * i / n
        p = C + Rp * (math.cos(a) * u + math.sin(a) * ud)
        tg = Rp * (-math.sin(a) * u + math.cos(a) * ud)
        tg = tg / np.linalg.norm(tg)
        nk.append((p, tg))
    return nk, Rp


def _cz_serit(s, nk, yari, renk, katman, yuk=0.0):
    """Nokta dizisinden serit yuzeyi uretir."""
    for i in range(len(nk) - 1):
        p0, t0 = nk[i]
        p1, t1 = nk[i + 1]
        n0 = np.array([t0[2], 0.0, -t0[0]]) * yari
        n1 = np.array([t1[2], 0.0, -t1[0]]) * yari
        a, b = p0 - n0, p0 + n0
        c, e = p1 + n1, p1 - n1
        for q in (a, b, c, e):
            q[1] = yuk
        s.yuzey([a.tolist(), b.tolist(), c.tolist(), e.tolist()], renk,
                katman=katman)


def kare_cizgi3b(t):
    """TEPEDEN gorus: ayni virajda iki cizgi, iki ayri yaricap."""
    anahtar, faz_bas = cizgi_evre(t)
    etiket, aciklama, teta, vurgu = CIZGI_NOKTA[anahtar]
    gecen = max(0.0, t - faz_bas)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), cim)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    orta = _cz_merkez_yol(teta)
    apeks, Rp = _cz_apeks_yol(teta)
    sapma = cizgi_sapma(teta)

    # Yol yuzeyi ve kenar cizgileri
    _cz_serit(s, orta, CIZGI_SERIT / 2 + 0.9, (116, 128, 104), katman=0)
    _cz_serit(s, orta, CIZGI_SERIT / 2, asfalt, katman=1)
    for yan in (-1, 1):
        kenar = [(p + np.array([tg[2], 0.0, -tg[0]]) * yan
                  * (CIZGI_SERIT / 2 - 0.07), tg) for p, tg in orta]
        _cz_serit(s, kenar, 0.07, (205, 205, 200), katman=2)

    # Iki aday cizgi. Vurgulanan parlak, oburu sonuk.
    renkler = {"orta": ((120, 190, 240), (70, 92, 112)),
               "apeks": ((86, 200, 120), (62, 96, 74))}
    for ad, nk in (("orta", orta), ("apeks", apeks)):
        parlak, sonuk = renkler[ad]
        _cz_serit(s, nk, 0.16, parlak if vurgu in (ad, None) else sonuk,
                  katman=3, yuk=0.01)

    # Apeks noktasi: ic kenara degdigi yer
    fim = math.pi - math.radians(teta) / 2.0
    ap = _cz_nokta(fim, CIZGI_IC)
    r = 0.55
    s.yuzey([[ap[0] - r, 0.02, ap[2]], [ap[0], 0.02, ap[2] - r],
             [ap[0] + r, 0.02, ap[2]], [ap[0], 0.02, ap[2] + r]],
            (240, 210, 90), katman=4)

    # Motosiklet: vurgulanan cizgi uzerinde ilerliyor
    yol = apeks if vurgu != "orta" else orta
    p = (gecen / 7.0) % 1.0
    i = min(len(yol) - 2, int(p * (len(yol) - 1)))
    nokta, teget = yol[i]
    yon = math.atan2(teget[0], teget[2])
    model, _, _ = motosiklet(0.0, (gecen * 6.0) % (2 * math.pi), 0.0)
    s.ekle(model, R=donus([0, 1, 0], yon),
           t=[float(nokta[0]), 0.02, float(nokta[2])])

    # KADRAJ SAYIYLA: tepeden bakis, ekran-sag = +X, ekran-yukari = +Z.
    #   ekran_x = 540 + (x - xh)*k     ekran_y = 960 - (z - zh)*k
    # Icerik kutusu x -23,5..+6 ve z -6..+23,5 (29,5 m). k = 33 px/m ile
    # 974 piksel: hem 1080 genislige hem 300-1300 bandina sigiyor.
    # Icerigin merkezi ekranda 800'e gelsin diye hedef z, merkezden
    # 160/33 = 4,85 m asagi aliniyor. OLCULDU: yol 313 ile 1287 arasinda.
    CZ_K, CZ_H = 33.0, 60.0
    xh, zh = -8.75, 8.75 - 160.0 / CZ_K
    kamera = Kamera([xh, CZ_H, zh], [xh, 0.0, zh], G, Y,
                    fov=2 * math.degrees(math.atan(960.0 / (CZ_K * CZ_H))),
                    yukari=(0, 0, 1))
    s.ciz(d, kamera, cim)

    # --- 2B gostergeler -----------------------------------------------------
    Rorta = CIZGI_RC
    pay_orta, pay_ap = cizgi_pay(Rorta), cizgi_pay(Rp)
    ust_renk = KIRMIZI if anahtar == "butce" else (
        YESIL if vurgu == "apeks" else TURUNCU)
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, (206, 212, 220), ortala=True)

    # Kompakt kutu SAG ALTTA: viraj L biciminde, sol kenarda giris duzu
    # ve ust sagda cikis duzu var; bos kalan tek yer sag alt.
    kw, kh = 480, 330
    kx, ky = G - 62 - kw, 940
    d.rounded_rectangle([kx, ky, kx + kw, ky + kh], 16, fill=(10, 14, 20, 216),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (kx + 20, ky + 12), f"{teta:.0f}° VİRAJ · SAPMA "
            + f"{sapma:.2f} m".replace(".", ","), 24, (150, 155, 162))
    satirlar = (
        ("ŞERİT ORTASI", f"{Rorta:.2f} m".replace(".", ","),
         (120, 190, 240)),
        ("APEKS ÇİZGİSİ",
         ("düz sığar" if math.isinf(Rp) else f"{Rp:.2f} m".replace(".", ",")),
         (86, 200, 120)),
        (f"{CIZGI_V:.0f} km/h YATIŞ",
         f"{cizgi_yatis(Rorta):.0f}° → "
         + ("0°" if math.isinf(Rp) else f"{cizgi_yatis(Rp):.0f}°"), KREM),
        ("TUTUŞ PAYI",
         f"%{pay_orta * 100:.0f} → "
         + ("%0" if math.isinf(Rp) else f"%{pay_ap * 100:.0f}"),
         KIRMIZI if pay_orta > 1.0 else TURUNCU),
    )
    # Degerler SAGA DAYALI: sabit x ile "%108 → %55" kutudan 23 piksel
    # tasiyordu (olctum).
    for i, (ad, deger, renk) in enumerate(satirlar):
        yy = ky + 54 + i * 66
        s2.yazi(d, (kx + 20, yy + 8), ad, 22, (150, 155, 162))
        s2.yazi(d, (kx + kw - 20 - d.textlength(deger, font=s2.font(32)), yy),
                deger, 32, renk)
    s2.yazi(d, (kx + 20, ky + 300),
            f"varsayım: iç kenar {CIZGI_IC:.0f} m · şerit {CIZGI_SERIT} m",
            18, (124, 132, 142))
    return im




# ---------------------------------------------------------------------------
#  KOR VIRAJDA GORUS: CIZGI, GOREBILDIGIN YERI BELIRLER
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Ders 25 "ne kadar gec apeks?" sorusuna rakam
# vermemisti, cunku cevap "gorusu NEYIN kapattigina bagli" demisti. Bu ders
# o sarti koyuyor ve soruyu cevapliyor.
#
# GEOMETRI. Gorusu kapatan sey ic kenarda (yarma, duvar, cit): a yaricapli
# bir daire. Surucu r yaricapinda (a < r). Bakisi engel dairesine TEGET
# gidiyor; teget cizgisi surucunun yolunu yeniden kestigi yere kadar
# gorebiliyor. Merkezde gorulen aci 2*arccos(a/r), yani:
#       gorus mesafesi S = r * 2 * arccos(a/r)
#
# DURMA. Ders 23'un tek varsayimiyla tutarli: tutus 40 derecede bitiyorsa
# azami yavaslama a_fren = g*tan(40) = 8,23 m/s2. Tepki 1 s varsayildi.
#       durma = v*1 + v^2/(2*8,23)
#
# GUVENLI HIZ: durma = gorus olan hiz. v^2 + 2*a_f*T*v - 2*a_f*S = 0.
#
# IC KENAR 20 m, SERIT 3,5 m ICIN (hepsi hesaplandi, yazilmadi):
#   ic kenarda   r=20,50  gorus  9,07 m  guvenli 23,4 km/h
#   serit ortasi r=21,75  gorus 17,57 m  guvenli 38,4 km/h
#   dis kenarda  r=23,00  gorus 23,76 m  guvenli 47,5 km/h
#   50 km/h'in durma mesafesi 25,61 m -> UCUNDE DE YETMIYOR
#   gorus orani x2,62 · guvenli hiz orani x2,03
#
# DERSIN CAN ALICI YERI: serit icinde 2,5 metre yana kaymak gorusu 2,6
# kat, guvenli hizi 2 kat buyutuyor. Motor ayni, lastik ayni, viraj ayni.
#
# NE SOYLENMIYOR: gercek bir virajda engelin nerede durdugu olculmeden
# bilinmez; "su viraj su kadar gorus verir" denmiyor. Hepsi verilen
# varsayimla, ORAN olarak. Tepki suresi de varsayim ve ekranda yazili.
GOR_IC = 20.0                     # m, ic kenar = engelin yaricapi
GOR_SERIT = 3.5                   # m
GOR_LIMIT = 40.0                  # derece (ders 23)
GOR_TEPKI = 1.0                   # s (varsayim, ekranda)
GOR_V = 50.0                      # km/h, karsilastirma hizi
GOR_TETA = 90.0                   # derece, virajin donusu
GOR_FI = math.pi - 0.35           # surucunun virajdaki yeri (giriseyakin)


def gor_fren():
    """Azami yavaslama, m/s2. Ders 23'un limitinden turev."""
    return 9.81 * math.tan(math.radians(GOR_LIMIT))


def gor_mesafe(r, engel=GOR_IC):
    """Gorus mesafesi: S = r * 2 * arccos(a/r)."""
    return r * 2.0 * math.acos(min(1.0, engel / r))


def gor_durma(v_kmh):
    v = v_kmh / 3.6
    return GOR_TEPKI * v + v * v / (2.0 * gor_fren())


def gor_guvenli(S):
    """durma(v) = S olan hiz, km/h."""
    af = gor_fren()
    disk = (2 * af * GOR_TEPKI) ** 2 + 8 * af * S
    return (-(2 * af * GOR_TEPKI) + math.sqrt(disk)) / 2 * 3.6


GOR_NOKTA = {
    # (etiket, aciklama, yaricap ya da None)
    "icerden":  ("İÇ KENARA YAPIŞIK", "9 metre görüyorsun", GOR_IC + 0.5),
    "ortadan":  ("ŞERİT ORTASI", "17,6 metre", GOR_IC + GOR_SERIT / 2),
    "disardan": ("DIŞ KENARDA", "23,8 metre — 2,6 katı", GOR_IC + GOR_SERIT - 0.5),
    "durma":    ("50 km/h 25,6 METRE İSTER", "üçünde de yetmiyor",
                 GOR_IC + GOR_SERIT - 0.5),
    "guvenli":  ("GÜVENLİ HIZ: 23 → 48", "2,5 metre yana kaydın", None),
    "kural":    ("GÖRÜŞ YARIÇAPTAN ÖNCE GELİR", "göremiyorsan dışarıda kal",
                 GOR_IC + GOR_SERIT - 0.5),
}
GOR_FAZ = [(4.0, "icerden")]


def gor_faz_ayarla(metin):
    global GOR_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in GOR_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen gorus noktasi '{ad}'")
        f.append((float(t_str), ad))
    GOR_FAZ = sorted(f)


def gor_evre(t):
    ad, bas = GOR_FAZ[0][1], GOR_FAZ[0][0]
    for z, a in GOR_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _gor_yaricap(anahtar, gecen):
    sabit = GOR_NOKTA[anahtar][2]
    if sabit is not None:
        return sabit
    # "guvenli": ic kenardan dis kenara suzulur, iki rakam da degisir
    p = (gecen / 6.0) % 1.0
    u = (1.0 - math.cos(2 * math.pi * p)) / 2.0
    return (GOR_IC + 0.5) + (GOR_SERIT - 1.0) * u


def kare_gorus3b(t):
    """TEPEDEN: ic kenardaki engel, bakis tegeti ve gorulebilen yay."""
    anahtar, faz_bas = gor_evre(t)
    etiket, aciklama, _ = GOR_NOKTA[anahtar]
    gecen = max(0.0, t - faz_bas)
    r = _gor_yaricap(anahtar, gecen)
    S = gor_mesafe(r)
    guvenli = gor_guvenli(S)
    durma50 = gor_durma(GOR_V)
    yeter = S >= durma50
    # RENK: "50 km/h icin yeter mi" diye baglarsam UCU DE kirmizi cikiyor
    # (en iyisi 23,8 m, gereken 25,6 m) ve cizgiler arasindaki fark
    # ekranda kayboluyor - oysa dersin anlattigi sey tam o fark. Renk
    # guvenli hizin hedefe ORANINI gosteriyor; "50 yetmiyor" uyarisini
    # ise DURMA satiri tasiyor, o her zaman dogruyu soyluyor.
    oran = guvenli / GOR_V
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), cim)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    orta = _cz_merkez_yol(GOR_TETA)
    _cz_serit(s, orta, GOR_SERIT / 2 + 0.9, (116, 128, 104), katman=0)
    _cz_serit(s, orta, GOR_SERIT / 2, asfalt, katman=1)
    for yan in (-1, 1):
        kenar = [(p + np.array([tg[2], 0.0, -tg[0]]) * yan
                  * (GOR_SERIT / 2 - 0.07), tg) for p, tg in orta]
        _cz_serit(s, kenar, 0.07, (205, 205, 200), katman=2)

    # GORUSU KAPATAN SEY: ic kenarda yarma/duvar. Yaricapi GOR_IC, yani
    # gorus hesabindaki "a" ile birebir ayni - cizim ile hesap ayrismasin.
    tta = math.radians(GOR_TETA)
    n = 60
    for i in range(n):
        f0 = math.pi - tta * i / n
        f1 = math.pi - tta * (i + 1) / n
        ic = GOR_IC - 2.6
        s.yuzey([[GOR_IC * math.cos(f0), 0.0, GOR_IC * math.sin(f0)],
                 [ic * math.cos(f0), 0.0, ic * math.sin(f0)],
                 [ic * math.cos(f1), 0.0, ic * math.sin(f1)],
                 [GOR_IC * math.cos(f1), 0.0, GOR_IC * math.sin(f1)]],
                (84, 74, 62), katman=3)

    # Gorulebilen yay: surucuden 2*arccos(a/r) kadar ileri
    delta = math.acos(min(1.0, GOR_IC / r))
    gor_renk = (YESIL if oran >= 0.95 else
                (TURUNCU if oran >= 0.6 else KIRMIZI))
    m = 40
    for i in range(m):
        f0 = GOR_FI - 2 * delta * i / m
        f1 = GOR_FI - 2 * delta * (i + 1) / m
        for (ra, rb) in ((r - 0.18, r + 0.18),):
            s.yuzey([[ra * math.cos(f0), 0.02, ra * math.sin(f0)],
                     [rb * math.cos(f0), 0.02, rb * math.sin(f0)],
                     [rb * math.cos(f1), 0.02, rb * math.sin(f1)],
                     [ra * math.cos(f1), 0.02, ra * math.sin(f1)]],
                    gor_renk, katman=4)

    P = np.array([r * math.cos(GOR_FI), 0.0, r * math.sin(GOR_FI)])
    teget = np.array([math.sin(GOR_FI), 0.0, -math.cos(GOR_FI)])
    global _gor_tek
    _gor_tek = (globals().get("_gor_tek", 0.0) + 0.22) % (2 * math.pi)
    model, _, _ = motosiklet(0.0, _gor_tek, 0.0)
    s.ekle(model, R=donus([0, 1, 0], math.atan2(teget[0], teget[2])),
           t=[float(P[0]), 0.02, float(P[2])])

    CZ_K, CZ_H = 33.0, 60.0
    xh, zh = -8.75, 8.75 - 160.0 / CZ_K
    kamera = Kamera([xh, CZ_H, zh], [xh, 0.0, zh], G, Y,
                    fov=2 * math.degrees(math.atan(960.0 / (CZ_K * CZ_H))),
                    yukari=(0, 0, 1))
    s.ciz(d, kamera, cim)

    # BAKIS TEGETI 2B cizilir: yerde bir serit olsaydi engelin ustune
    # binerdi; oysa bu bir GORUS cizgisi, fiziksel bir sey degil.
    Q = np.array([r * math.cos(GOR_FI - 2 * delta), 0.0,
                  r * math.sin(GOR_FI - 2 * delta)])
    ek = kamera.ekrana(kamera.kameraya(np.array([P + [0, 1.4, 0],
                                                 Q + [0, 0.1, 0]])))
    # Kesikli ve krem: bu bir YOL degil, bakis cizgisi. Duz ve renkliyken
    # alttaki yayla karisiyordu.
    x0, y0 = float(ek[0][0]), float(ek[0][1])
    x1, y1 = float(ek[1][0]), float(ek[1][1])
    boy = math.hypot(x1 - x0, y1 - y0)
    adim = 16.0
    say = max(2, int(boy / adim))
    for i in range(0, say, 2):
        a0, a1 = i / say, min(1.0, (i + 1) / say)
        d.line([(x0 + (x1 - x0) * a0, y0 + (y1 - y0) * a0),
                (x0 + (x1 - x0) * a1, y0 + (y1 - y0) * a1)],
               fill=KREM, width=4)
    d.ellipse([x1 - 14, y1 - 14, x1 + 14, y1 + 14], outline=KREM, width=5)
    d.ellipse([x1 - 5, y1 - 5, x1 + 5, y1 + 5], fill=gor_renk)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = gor_renk if anahtar != "guvenli" else TURUNCU
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, (206, 212, 220), ortala=True)

    kw, kh = 480, 330
    kx, ky = G - 62 - kw, 940
    d.rounded_rectangle([kx, ky, kx + kw, ky + kh], 16, fill=(10, 14, 20, 216),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (kx + 20, ky + 12), "İÇ KENARDA GÖRÜŞ ENGELİ", 24,
            (150, 155, 162))
    satirlar = (
        ("ÇİZGİ", f"iç kenar +{r - GOR_IC:.1f} m".replace(".", ","),
         (206, 212, 220)),
        ("GÖREBİLDİĞİN", f"{S:.1f} m".replace(".", ","), gor_renk),
        (f"{GOR_V:.0f} km/h DURMA", f"{durma50:.1f} m".replace(".", ","),
         KIRMIZI if not yeter else (206, 212, 220)),
        ("GÜVENLİ HIZ", f"{guvenli:.0f} km/h", gor_renk),
    )
    for i, (ad, deger, renk) in enumerate(satirlar):
        yy = ky + 54 + i * 66
        s2.yazi(d, (kx + 20, yy + 8), ad, 22, (150, 155, 162))
        s2.yazi(d, (kx + kw - 20 - d.textlength(deger, font=s2.font(32)), yy),
                deger, 32, renk)
    s2.yazi(d, (kx + 20, ky + 300),
            f"varsayım: tepki {GOR_TEPKI:.0f} s · tutuş {GOR_LIMIT:.0f}°",
            18, (124, 132, 142))
    return im




# ---------------------------------------------------------------------------
#  GRUPTA KAYDIRILMIS DUZEN
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Varsayimlar ekranda: hiz 50 km/h, 8 surucu,
# sollayan arac +20 km/h, onde ve arkada 50'ser metre pay.
#
# TEMEL: takip mesafesi SANIYE ile olculur (ders 13). Kaydirilmis duzende
# iki surucu arasindaki BOYLAMASINA aralik 1 saniye, ama kendi IZINDEKI
# surucu bir sonraki degil BIR SONRAKININ SONRAKISI, yani aralik yine
# 2 saniye. Yani guvenlik ayni kaliyor, grup YARIYA iniyor.
#
# 50 km/h = 13,89 m/s icin:
#     1 saniye 13,89 m · 2 saniye 27,78 m
#     tek sira      grup boyu (8-1)*27,78 = 194,4 m
#     kaydirilmis   grup boyu (8-1)*13,89 =  97,2 m     TAM YARISI
#     AYNI IZ boslugu ikisinde de 27,8 m = 2,0 saniye
#
# SOLLAMA. +20 km/h farkla, grup boyu + 100 m pay kapatilacak:
#     tek sira    : 53 s · gereken bos yol 1031 m
#     kaydirilmis : 36 s · gereken bos yol  690 m
# Ders 15 tek motosiklet icin "yarim kilometre bos yol" diyordu; sekiz
# kisilik tek sira bir grubu sollamak bir kilometreyi asiyor.
#
# DURUST OLALIM: kaydirilmis duzen bedava degil. CAPRAZINDAKI surucu
# yalnizca 1 saniye onunde - ve 50 km/h'de 1 saniye 13,89 m, yani TAM
# OLARAK 1 saniyelik tepki yolu kadar. Caprazindaki duserse payinin
# tamami tepkiye gidiyor, frene sifir metre kaliyor. (Bu esitlik
# tanimdan geliyor: aralik da tepki de 1 saniye.) Yanal kayma bunu kabul edilebilir kiliyor
# (onun izinde degilsin), ama o dusup yana savrulursa payin 1 saniye.
# Bu yuzden duzen DUZ ve ACIK yol icindir; virajli yolda tek sira,
# cunku orada herkesin kendi cizgisi ve gorusu icin SERIDIN TAMAMI
# gerekiyor (ders 25 ve 26).
GRUP_V = 50.0 / 3.6               # m/s
GRUP_N = 8                        # surucu sayisi
GRUP_FARK = 20.0 / 3.6            # sollayan aracin hiz farki
GRUP_PAY = 100.0                  # m, onde + arkada toplam pay
GRUP_YAN = 0.8                    # m, kaydirilmis duzende yanal kayma


def grup_boy(kaydirilmis):
    """Grubun bastan sona uzunlugu, m."""
    return (GRUP_N - 1) * GRUP_V * (1.0 if kaydirilmis else 2.0)


def grup_sollama(kaydirilmis):
    """(sure s, gereken bos yol m)."""
    t = (grup_boy(kaydirilmis) + GRUP_PAY) / GRUP_FARK
    return t, (GRUP_V + GRUP_FARK) * t


GRUP_NOKTA = {
    # (etiket, aciklama, kaydirilmis mi)
    "tek":    ("TEK SIRA · 2 SANİYE", "8 kişi 194 metre", False),
    "kaydir": ("KAYDIRILMIŞ DÜZEN", "aralık 1 saniye oldu", True),
    "ayni":   ("KENDİ İZİNDE YİNE 2 SANİYE", "önündeki değil, onun önündeki", True),
    "boy":    ("GRUP YARIYA İNDİ", "194 metre → 97 metre", True),
    "sollama": ("SENİ SOLLAYAN ARAÇ", "1031 m yerine 690 m yol kat eder", True),
    "viraj":  ("VİRAJA GİRMEDEN TEK SIRAYA", "düzen düz yol içindir", False),
}
GRUP_FAZ = [(4.0, "tek")]


def grup_faz_ayarla(metin):
    global GRUP_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in GRUP_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen grup noktasi '{ad}'")
        f.append((float(t_str), ad))
    GRUP_FAZ = sorted(f)


def grup_evre(t):
    ad, bas = GRUP_FAZ[0][1], GRUP_FAZ[0][0]
    for z, a in GRUP_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _grup_sema(d, px, py, pw, vurgu):
    """Iki duzenin PLAN semasi, AYNI olcekte, ayni x'ten baslayarak.

    Ikisi ayni yerden baslamazsa boy farki okunmuyor; asil anlatilan sey
    o fark oldugu icin hizalama onemli."""
    tek, kay = grup_boy(False), grup_boy(True)
    olcek = (pw - 150) / tek                       # px/m, uzun olana gore
    for sira, (ad, L, kaydirilmis) in enumerate(
            (("TEK SIRA", tek, False), ("KAYDIRILMIŞ", kay, True))):
        # Satir araligi 116 -> 128, etiket yy-42 -> yy-58. OLCTUM: 24
        # puntoluk etiket 28 px yuksek (yy-42 ile yy-14 arasi), ust sira
        # noktalarin tepesi yy-20,2'de: 6,2 piksel cakisiyordu ve
        # kaydirilmis satirda noktalar "97 m" yazisinin uzerine biniyordu,
        # yani dersin ana sayisi okunmuyordu. Kadraj denetcisi buldu.
        yy = py + 110 + sira * 128
        secili = (vurgu == kaydirilmis)
        renk = (TURUNCU if not kaydirilmis else YESIL) if secili else (84, 92, 102)
        s2.yazi(d, (px + 24, yy - 58), f"{ad} · {GRUP_N} kişi · {L:.0f} m", 24,
                renk if secili else (120, 128, 138))
        x0 = px + 24
        d.line([(x0, yy + 34), (x0 + L * olcek, yy + 34)], fill=renk, width=4)
        for i in range(GRUP_N):
            ax = x0 + (L / (GRUP_N - 1)) * i * olcek
            ay = yy + (GRUP_YAN * 14 if kaydirilmis and i % 2 else 0) \
                - (GRUP_YAN * 14 if kaydirilmis and not i % 2 else 0)
            d.ellipse([ax - 9, ay - 9, ax + 9, ay + 9], fill=renk)
        # Boy koseli parantezi
        d.line([(x0, yy + 44), (x0, yy + 56)], fill=renk, width=3)
        d.line([(x0 + L * olcek, yy + 44), (x0 + L * olcek, yy + 56)],
               fill=renk, width=3)


def kare_grup3b(t):
    """Arkadan: onundeki iki surucu, duzene gore yerlesiyor."""
    anahtar, faz_bas = grup_evre(t)
    etiket, aciklama, kaydirilmis = GRUP_NOKTA[anahtar]
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _grup_s, _grup_tek
    _grup_s = (globals().get("_grup_s", 0.0) + GRUP_V / FPS) % 8.0
    _grup_tek = (globals().get("_grup_tek", 0.0)
                 + GRUP_V / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    z = -20.0
    while z < 160:
        z2 = z + (6.0 if z < 60 else 20.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -20.0
        while zz < 120:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(-2, 18):
        zc = i * 8.0 - _grup_s
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)

    x0 = FREN_SERIT
    # Model BIR KEZ uretilip uc kez yerlestiriliyor: her surucu icin
    # yeniden uretmek kareyi uc katina cikariyordu.
    model, _, _ = motosiklet(0.0, _grup_tek, 0.0)
    aralik = GRUP_V * (1.0 if kaydirilmis else 2.0)
    golge(s, x0, 0.0, zemin=asfalt)
    s.ekle(model, t=[x0, 0.0, 0.0])
    for i in (1, 2):
        yan = (GRUP_YAN if i % 2 else -GRUP_YAN) if kaydirilmis else 0.0
        golge(s, x0 + yan, aralik * i, zemin=asfalt)
        s.ekle(model, t=[x0 + yan, 0.0, aralik * i])

    # KADRAJ SAYIYLA: yatay eksen, goz 1,36 m, D=12 m.
    #   goz*F/D = 1280-960 = 320   ve   (1,83-goz)*F/D = 960-850 = 110
    #   -> F/D = 430/1,83 = 234,97 -> goz 1,362 m, F = 2820, fov 37,6 deg
    GRP_D = 12.0
    _fd = 430.0 / 1.83
    GRP_GOZ = 320.0 / _fd
    # Kamera serit icinde 0,9 m yana kaydirildi. Tam arkadan bakinca tek
    # sira duzeninde ondeki iki surucu kendi motorumuzun TAM arkasinda
    # kaliyor ve hic gorunmuyordu. Yan kayma onlari ortaya cikariyor -
    # ve ortaya cikardigi sey dersin kendisi: kaydirilmis duzende
    # ondekileri GORURSUN, tek sirada ondeki seni kapatir.
    kamera = Kamera([x0 + 0.90, GRP_GOZ, -GRP_D], [x0 + 0.10, GRP_GOZ, 40.0],
                    G, Y, fov=2 * math.degrees(math.atan(960.0 / (_fd * GRP_D))))
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = YESIL if kaydirilmis else TURUNCU
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    # Alt baslik ACIK MAVI gok uzerinde kutusuzdu, kontrasti dusuktu;
    # ders 25 ve 26'da koyu kutu var, burada unutulmus. Denetci bulgusu.
    _tw = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - _tw) / 2 - 16, 400, (G + _tw) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, (206, 212, 220), ortala=True)

    px, py, pw, ph = 62, 450, G - 124, 360
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    # Baslik kisa: OLCTUM, "8 SÜRÜCÜ · PLAN · AYNI ÖLÇEK" 384 px, varsayim
    # 575 px, panel ici 908 px - ikisi 959 edip ust uste biniyordu. Surucu
    # sayisi satir etiketlerine tasindi.
    s2.yazi(d, (px + 24, py + 14), "PLAN · AYNI ÖLÇEK", 22, (150, 155, 162))
    varsayim = f"varsayım: {GRUP_V * 3.6:.0f} km/h · sollayan +20 km/h · 50+50 m pay"
    s2.yazi(d, (px + pw - 24 - d.textlength(varsayim, font=s2.font(19)),
                py + 16), varsayim, 19, (124, 132, 142))
    _grup_sema(d, px, py, pw, kaydirilmis)

    # "bos yol ister" YANLIS ADLANDIRMAYDI (turev denetcisinin bulgusu).
    # 1031 m, sollayan aracin KAT ETTIGI yol. Cift yonlu tek seritli yolda
    # gereken GORUS mesafesi bundan cok daha buyuk, cunku karsidan gelen
    # de ayni surede yol aliyor. O hesap ders metninde; ekranda yalnizca
    # dogrudan olculen sey yaziyor.
    sure, yol = grup_sollama(kaydirilmis)
    alt = ("boy ilk sürücüden sonuncuya · aynı izde 2,0 sn · "
           f"sollayan {yol:.0f} m yol kat eder")
    s2.yazi(d, (px + 24, py + 316), alt, 20, (176, 182, 190))
    return im




# ---------------------------------------------------------------------------
#  SOLA DONERKEN BOSLUK SECMEK
# ---------------------------------------------------------------------------
# Ders 12 KARSIDAN GELIP SOLA DONEN ARABAYI anlatiyordu. Bu ders onun
# aynasi: SEN donerken bosluk nasil secilir.
#
# DIS KAYNAK RAKAMI YOK. Iki varsayim ekranda yazili:
#   gecis suresi 4 sn (kendi motosikletinle OLC, benimkini kullanma)
#   emniyet payi 2 sn  -> gereken bosluk 6 sn
#
# TEMEL: mesafe aldatir, SURE aldatmaz. Yaklasan aracin ne kadar uzakta
# oldugu gorunuste ayni kalirken, sana ulasma suresi hizla degisiyor:
#       sure = mesafe / hiz
#
# AYNI 100 METRE:
#    50 km/h -> 7,20 sn   (6 sn'den buyuk  -> GEC)
#    70 km/h -> 5,14 sn   (yetmez -> GECME)
#    90 km/h -> 4,00 sn   (yetmez)
#   110 km/h -> 3,27 sn   (yetmez)
# Yani ayni resim, 50'de yeterli, 110'da yarisindan az sure veriyor
# (orani 0,45).
#
# AYNI 6 SANIYE, FARKLI METRE:
#    50 km/h ->  83,3 m     70 km/h -> 116,7 m
#    90 km/h -> 150,0 m    110 km/h -> 183,3 m
# Gereken bosluk 50 ile 110 arasinda 2,2 KAT buyuyor; saniye ise hic
# degismiyor. Insan metreyi kotu, saniyeyi iyi olcer - o yuzden ders
# saniye uzerinden anlatiliyor (ders 13 ile ayni mantik).
#
# NE SOYLENMIYOR: gecis suresi motosiklete, yuke, egime ve yol
# genisligine gore degisir; 4 sn bir varsayim, olcum degil. Yaklasan
# aracin hizi da bilinmiyor - zaten dersin butun noktasi bu, o yuzden
# "bilmiyorsan en kotusunu varsay" deniyor.
DON_GECIS = 4.0                   # sn, varsayim (ekranda)
DON_PAY = 2.0                     # sn, emniyet payi (ekranda)
DON_HIZLAR = (50, 70, 90, 110)    # km/h, tablo icin
DON_SERIT = -2.1                  # m, gecilecek seridin ortasi
DON_BEKLE = 5.4                   # m, bizim bekledigimiz yer (yan yol)


def don_gereken():
    return DON_GECIS + DON_PAY


def don_sure(mesafe, kmh):
    return mesafe / (kmh / 3.6)


def don_bosluk(kmh):
    """Gereken bosluk, metre."""
    return kmh / 3.6 * don_gereken()


DON_NOKTA = {
    # (etiket, aciklama, hiz, donuk mu)
    # Basliklar once "100 METRE" diyordu ama panelde CANLI mesafe
    # yaziyordu (114 m, 70 m...); ikisi celisiyordu. Baslik artik
    # mesafe vaat etmiyor, sayiyi panel veriyor.
    "elli":   ("YAKLAŞAN ARAÇ · 50 km/h", "boşluk saniyeyle ölçülür", 50, False),
    # Alt baslik once "ayni mesafe, yari sure" diyordu ama mesafe CANLI
    # degisiyor, yani ekranda ayni mesafe gorunmuyordu. Gercek
    # karsilastirma "ayni" fazinda, orada arac 100 m'de donuk duruyor.
    # "iki kati hiz" YANLISTI: 50 -> 90 = 1,8 kat. Ekranda iki sayi da
    # duruyorken alt yazinin "iki kati" demesi celisiyordu. (Kadraj
    # denetcisinin bulgusu.)
    "doksan": ("AYNI YOL · 90 km/h", "aynı yol, 1,8 katı hız", 90, False),
    # Basliklar turev denetiminden sonra keskinlestirildi:
    #  - "100 metre yeter mi" sorusunun TAM cevabi var: 100/v >= 6
    #    cozulunce v <= 16,667 m/s = tam 60,0 km/h. Ezberlenecek tek sayi.
    #  - "metre" fazi tek formulu veriyor: bosluk ~ 1,7 x hiz.
    #  - "say" fazinin asil degeri hizi BILMEDEN olcebilmek; eski alt
    #    baslik bunu soylemiyordu.
    #  - "kural" fazi artik "son araca gore karar ver" diyor: kriter ilk
    #    aracin varisina degil, senin isgal edecegin bosluga uygulanir.
    "ayni":   ("100 METRE 60 km/h'E KADAR YETER", "ondan sonrası az gelir",
               90, True),
    "metre":  ("GEREKEN BOŞLUK ≈ 1,7 × HIZ", "83 metre ile 183 metre arası",
               90, True),
    "say":    ("SANİYEYİ SAY", "hızı bilmene gerek yok", 90, False),
    "kural":  ("SON ARACA GÖRE KARAR VER", "ilkine göre değil", 110, False),
}
DON_FAZ = [(4.0, "elli")]


def don_faz_ayarla(metin):
    global DON_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in DON_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen donus noktasi '{ad}'")
        f.append((float(t_str), ad))
    DON_FAZ = sorted(f)


def don_evre(t):
    ad, bas = DON_FAZ[0][1], DON_FAZ[0][0]
    for z, a in DON_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def kare_donus3b(t):
    """Bekleyen surucunun gozunden: yaklasan arac ve sana ulasma suresi."""
    anahtar, faz_bas = don_evre(t)
    etiket, aciklama, kmh, donuk = DON_NOKTA[anahtar]
    gecen = max(0.0, t - faz_bas)
    v = kmh / 3.6
    # Arac 170 m'den gelir; donuk fazlarda tam 100 m'de durur ki
    # "ayni resim" karsilastirmasi yapilabilsin.
    # Menzil 170 -> 55 m. Daha yakina gelirse arac kadrajin SOLUNDAN
    # cikiyor (6,2 m yandan bakiyoruz, 20 m'de aci cok buyuyor) - ve
    # zaten dersin anlattigi an UZAKTAKI araci degerlendirme ani.
    mesafe = 100.0 if donuk else 170.0 - 115.0 * ((gecen * v / 115.0) % 1.0)
    sure = don_sure(mesafe, kmh)
    yeter = sure >= don_gereken()
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    z = -30.0
    while z < 230:
        z2 = z + (6.0 if z < 80 else 24.0)
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    # Bizim bekledigimiz yan yol
    s.yuzey([[4.2, 0.012, -3.4], [12.0, 0.012, -3.4], [12.0, 0.012, 3.4],
             [4.2, 0.012, 3.4]], asfalt, katman=1)
    for yan in (-1, 1):
        zz = -30.0
        while zz < 200:
            z2 = zz + 4.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                     [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (205, 205, 200), katman=2)
            zz = z2
    for i in range(0, 26):
        zc = i * 8.0 + 6.0
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc], [0.11, 0.02, zc + 3.6],
                 [-0.11, 0.02, zc + 3.6]], (210, 210, 205), katman=2)
    # Durma cizgisi: bizim beklediğimiz yer
    s.yuzey([[4.3, 0.03, -2.6], [4.3, 0.03, 2.6], [4.9, 0.03, 2.6],
             [4.9, 0.03, -2.6]], (226, 226, 220), katman=2)

    # "say" fazinda yol kenarinda sabit bir isaret: saniyeyi ondan say
    if anahtar == "say":
        for yuk in (0.0, 1.0, 2.0):
            s.kutu([4.9, 0.6 + yuk * 0.6, 100.0], [0.16, 0.55, 0.16],
                   (240, 210, 90) if yuk == 1 else (62, 66, 72))

    golge(s, DON_SERIT, mesafe, uzun=4.6, genis=1.9, zemin=asfalt)
    _araba(s, DON_SERIT, mesafe, renk=(176, 62, 54), yon=-1)

    # KENDI MOTOSIKLETIMIZ CIZILMIYOR. Kamera zaten bekleyen surucunun
    # gozu; motoru da cizince kask kadrajin alt yarisini kapliyordu
    # (kamera ona 0,8 m uzaktaydi). Birinci sahis bakista kendini
    # gormezsin. Kavsak baglami durma cizgisi ve yan yoldan geliyor.

    # KADRAJ SAYIYLA KURULDU. Uc sey ayni anda kadraja SIGMIYOR: 100
    # metredeki arac, durma cizgisi ve kendi motorumuz. 5400 kamera
    # denedim, hicbiri ucunu birden tutmadi - geometri cok yayvan.
    # Kendi motorumuz kadraj disinda birakildi (sahnede duruyor), cunku
    # dersin konusu YAKLASAN ARAC.
    # Hedef yer seviyesinin 1,5 m ALTINDA: bu kamerayi asagi egiyor,
    # ufuk 589'a cikiyor ve arac 627 (170 m) ile 705 (55 m) arasinda,
    # yani kadrajin ust-ortasinda kaliyor. Hedef yolun uzerindeyken
    # arac 837-939'a dusuyor ve panele giriyordu.
    # fov 22: 100 metredeki arac 87 piksel genis. Daha genis fov ile
    # 38 piksele kadar kuculuyor ve ders okunmaz hale geliyor.
    kamera = Kamera([DON_BEKLE + 0.8, 2.4, -3.0], [DON_SERIT, -2.4, 60.0],
                    G, Y, fov=22)
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = YESIL if yeter else KIRMIZI
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, (206, 212, 220), ortala=True)

    # Panel ALTA alindi: ustteyken kadrajin alt yarisi bombos
    # kaliyordu ve arac da panelin hemen altinda sikisiyordu.
    # ph 340 iken tablonun son satiri (110 km/h, py+260..py+300) ile
    # esik satiri (py+298) dibine kadar yaklasiyordu. 356 ile arada
    # 16 piksel var; panelin alti 1296, adim yazisi bandi 1300.
    px, py, pw, ph = 62, 940, G - 124, 356
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    varsayim = (f"varsayım: geçiş {DON_GECIS:.0f} sn (KENDİ motorunla ölç) + "
                f"pay {DON_PAY:.0f} sn = {don_gereken():.0f} sn")
    # 20 punto telefonda okunmuyordu ve bu satir butun hesabin dayandigi
    # varsayimi tasiyor - okunmayan bir aciklama aciklama degildir.
    # 24 puntoda 828 px, panel ici 908: siğiyor. (Iki ayri kadraj
    # denetcisi de ayni seyi soyledi; ders 27'de "bilerek kucuk" diye
    # kapatmistim, yanlis karardi.)
    s2.yazi(d, (px + 24, py + 12), varsayim, 24, (142, 150, 160))

    if anahtar in ("ayni", "metre"):
        # Tablo: dort hiz yan yana. Tek satirda dort sutun.
        # Sutunlar panele YAYILDI: oncesinde icerik x 88-556 arasindaydi
        # ve panelin sag %42'si bombostu. Ayrica ucuncu sutunun basligi
        # yoktu: "metre" fazinda 83/117/150/183 GEREKEN mesafeyi
        # gosteriyor, yeter/yetmez ise 100 metreye gore - okuyucu bunu
        # ancak onceki kareden hatirlarsa anliyordu. Artik yazili.
        s0, s1, s2x = px + 30, px + 330, px + 650
        basliklar = ("HIZ", "100 m KAÇ SANİYE" if anahtar == "ayni"
                     else f"{don_gereken():.0f} SANİYE KAÇ METRE",
                     "100 METRE YETER Mİ")
        for sx_, bas in ((s0, basliklar[0]), (s1, basliklar[1]),
                         (s2x, basliklar[2])):
            s2.yazi(d, (sx_, py + 56), bas, 22, (150, 155, 162))
        for i, h in enumerate(DON_HIZLAR):
            yy = py + 92 + i * 56
            sr = don_sure(100.0, h)
            iyi = sr >= don_gereken()
            s2.yazi(d, (s0, yy), f"{h} km/h", 32, (206, 212, 220))
            if anahtar == "ayni":
                metin = f"{sr:.2f} sn".replace(".", ",")
            else:
                metin = f"{don_bosluk(h):.0f} m"
            s2.yazi(d, (s1, yy), metin, 32, YESIL if iyi else KIRMIZI)
            s2.yazi(d, (s2x, yy + 6), "yeter" if iyi else "yetmez", 28,
                    YESIL if iyi else KIRMIZI)
        # Esik: 100/v = 6 -> v = 16,667 m/s = TAM 60,0 km/h.
        # Tablo dort hiz gosteriyor ama sinirin tam nerede oldugunu
        # soylemiyordu; turev denetcisi bunu istedi, haklıydı.
        esik = 100.0 / don_gereken() * 3.6
        s2.yazi(d, (px + 24, py + ph - 40),
                ("sınır: 100 metre tam "
                 + f"{esik:.1f} km/h'e kadar {don_gereken():.0f} saniyedir"
                 .replace(".", ",")
                 if anahtar == "ayni"
                 else f"formül: boşluk ≈ {don_gereken() / 3.6:.1f} × hız"
                 .replace(".", ",")), 22, (176, 182, 190))
    else:
        satirlar = (("YAKLAŞAN HIZ", f"{kmh} km/h", (206, 212, 220)),
                    ("MESAFE", f"{mesafe:.0f} m", (206, 212, 220)),
                    ("SANA ULAŞMA", f"{sure:.1f} sn".replace(".", ","),
                     ust_renk),
                    ("GEREKEN", f"{don_gereken():.0f} sn", (150, 155, 162)))
        # Degerler SOLA dayali: ortalaninca sutun tirtikli duruyordu ve
        # "110 km/h" gibi uc haneli deger etikete 20 piksele kadar
        # yaklasiyordu.
        for i, (ad, deger, renk) in enumerate(satirlar):
            yy = py + 60 + i * 64
            s2.yazi(d, (px + 30, yy + 10), ad, 24, (150, 155, 162))
            s2.yazi(d, (px + 330, yy), deger, 34, renk)
        # Karar kutusu "GEÇ" olcusune gore kurulmustu; "GEÇME" 72 puntoda
        # 282 px ve kutuya 10 piksel kala giriyordu. Kutu 300 -> 390,
        # yazi 72 -> 64 (250 px) ve kutu dikeyde panelin ortasina alindi.
        karar = "GEÇ" if yeter else "GEÇME"
        kw2, kh2 = 390, 150
        ky2 = py + (ph - kh2) / 2
        d.rounded_rectangle([px + pw - 24 - kw2, ky2, px + pw - 24,
                             ky2 + kh2], 16, fill=ust_renk + (46,),
                            outline=ust_renk, width=5)
        s2.yazi(d, (px + pw - 24 - kw2 / 2, ky2 + 40), karar, 64, ust_renk,
                ortala=True)
    return im


# ---------------------------------------------------------------------------
#  ASFALT BITINCE: TUTUS BUTCESI KUCULUR, HER SEY AYNI ORANLA OLCEKLENIR
# ---------------------------------------------------------------------------
# DIS KAYNAK RAKAMI YOK. Iki varsayim ekranda yazili: tutusun bittigi
# yatis asfaltta 40 derece (ders 23, 24, 25, 26 ile ayni), stabilizede
# 25 derece. Geri kalan her sey bu ikisinden turetiliyor, mu = tan(limit).
#
#   mu asfalt    = tan 40 = 0,839
#   mu stabilize = tan 25 = 0,466        oran 0,556
#
# 1) FREN: sadece fren kismi 1/mu ile buyur, TEPKI PAYI BUYUMEZ.
#    Bunu ayirmak onemli: toplam mesafe 1,37 kat artiyor ama frenin
#    kendisi 1,80 kat. Tek sayi verseydim ders yanlis olurdu.
#      50 km/h, 1 sn tepki = 13,9 m sabit
#        asfalt    13,9 + 11,7 = 25,6 m
#        stabilize 13,9 + 21,1 = 35,0 m
# 2) AZAMI VIRAJ HIZI ~ sqrt(mu) -> oran 0,745
# 3) ALISKIN OLDUGUN YATIS, BUTCENIN YUZDESI OLARAK
#      20 derece: %43 -> %78 · 25: %56 -> %100 · 30: %69 -> %124 YOK
#    Dersin can alici yeri bu: asfaltta RAHAT ettigin 30 derece,
#    stabilizede var olmayan bir butceyi istiyor.
#
# NE SOYLENMIYOR: 25 derece bir VARSAYIM. Stabilize yolun tutusu
# cakilin boyuna, kalinligina, nemine ve altindaki sert zemine gore
# degisir; olculmeden bilinmez. Gevsek kum ya da camur cok daha
# dusuktur. Ders oran ogretiyor, rakam degil.
STAB_ASFALT = 40.0                # derece, VARSAYIM (ekranda)
STAB_CAKIL = 25.0                 # derece, VARSAYIM (ekranda)
STAB_V = 50.0                     # km/h, fren karsilastirmasi
STAB_TEPKI = 1.0                  # s
STAB_HIZLAR = (40, 60, 80)        # km/h, viraj tablosu
STAB_YATISLAR = (20, 25, 30)      # derece, alisilmis yatislar
STAB_VY = 55.0 / 3.6              # m/s, sahnedeki hiz
STAB_GECIS_T = 14.0               # sn, asfaltin bittigi yerden GECTIGIMIZ an
STAB_GORUS = 23.76                # m, ders 26'daki kor viraj gorusu
STAB_R = 23.0                     # m, o virajin yaricapi (ders 26)


def stab_mu(limit):
    return math.tan(math.radians(limit))


def stab_fren(limit, v_kmh=STAB_V):
    """Sadece frenleme mesafesi; tepki payi DAHIL DEGIL."""
    v = v_kmh / 3.6
    return v * v / (2 * 9.81 * stab_mu(limit))


def stab_tepki_m(v_kmh=STAB_V):
    return STAB_TEPKI * v_kmh / 3.6


def stab_esdeger_hiz(limit=STAB_CAKIL, v_kmh=STAB_V):
    """Asfalttaki TOPLAM durma mesafesini korumak icin gereken hiz.
    'Ne kadar yavaslayayim' sorusunun dogrudan cevabi."""
    hedef = stab_tepki_m(v_kmh) + stab_fren(STAB_ASFALT, v_kmh)
    mu = stab_mu(limit)
    # v*T + v^2/(2*mu*g) = hedef  ->  ikinci derece
    a = 1.0 / (2 * mu * 9.81)
    kok = math.sqrt(STAB_TEPKI ** 2 + 4 * a * hedef)
    return (-STAB_TEPKI + kok) / (2 * a) * 3.6


def stab_viraj_hizi(v0, limit=STAB_CAKIL):
    """Ayni virajda ayni PAYLA gidilebilen hiz. Yatis da degisir."""
    return v0 * math.sqrt(stab_mu(limit) / stab_mu(STAB_ASFALT))


def stab_esdeger_yatis(yatis, limit=STAB_CAKIL):
    """Asfaltta bu yatis neyse, stabilizede ayni PAYI veren yatis."""
    oran = stab_mu(limit) / stab_mu(STAB_ASFALT)
    return math.degrees(math.atan(oran * math.tan(math.radians(yatis))))


def stab_pay(yatis, limit):
    """Bu yatis, o zeminin butcesinin kacta kaci."""
    return math.tan(math.radians(yatis)) / stab_mu(limit)


_STAB_KOR = {}


def stab_kor_viraj(limit):
    """R yaricapli kor virajda, S kadar gorus varken guvenli hiz.

    DERS 29'UN ILK TASLAGI BURADA YANILIYORDU. Ders 26'dan 47,5 / 39,1
    km/h'i aynen almistim. Ama o sayilar SALT FRENLEME varsayiyor:
    virajin kendisi de butce yiyor. 39,1 km/h'te yanal ivme 5,13 m/s2,
    stabilize butcesi 4,57 - yani %112, o viraji TUTAMIYORSUN bile.
    Turev denetcisi yakaladi, hesapla dogruladim.

    Dogrusu surtunme cemberi (ders 23): yanal ivme v^2/R once ayriliyor,
    frene kalan sqrt((mu*g)^2 - yanal^2) oluyor, durma mesafesi de
    v*T + v^2/(2*kalan). Bunu S'ye esitleyip v'yi ariyoruz.
      asfalt 42,1 km/h (yanal %72) · stabilize 32,8 km/h (%79) · oran 0,78
    Oran 0,745 degil, cunku tepki mesafesi olceklenmiyor - dersin
    anlatisi bozulmuyor, sadece sayilar dogru hale geliyor."""
    if limit in _STAB_KOR:
        return _STAB_KOR[limit]
    butce = stab_mu(limit) * 9.81
    alt, ust = 0.1, 40.0
    for _ in range(90):
        v = (alt + ust) / 2
        yan = v * v / STAB_R
        if yan >= butce:
            ust = v
            continue
        kalan = math.sqrt(butce * butce - yan * yan)
        if v * STAB_TEPKI + v * v / (2 * kalan) > STAB_GORUS:
            ust = v
        else:
            alt = v
    _STAB_KOR[limit] = (alt + ust) / 2 * 3.6
    return _STAB_KOR[limit]


# Besinci alan: SAHNEDEKI yatis (derece). Sinir artik burada degil,
# stab_sinir(t) ile zamana bagli: asfaltin bitisi bir FAZ degil, bir AN.
STAB_NOKTA = {
    #            etiket, aciklama, yatis, panel
    "asfalt": ("ASFALT · LİMİT 40°", "bildiğin bütçe bu", 0.0, "butce"),
    "gecis":  ("ASFALT BİTİYOR", "bütçe aynı kalmıyor", 0.0, "butce"),
    "fren":   ("FRENİN 1,80 KATI", "tepki payı büyümez, fren büyür",
               0.0, "fren"),
    # "AYNI YATIS" YANLISTI ve ekranda duruyordu. v = sqrt(g*R*tan(yatis)):
    # yatis AYNIYSA hiz da aynidir, mu hic girmez. x0,745 ancak YATIS DA
    # degisirken cikiyor (30 derece -> 17,8). Turev denetcisi yakaladi.
    "viraj":  ("VİRAJ HIZI 0,75 KATI", "aynı pay, daha az hız: 30° → 18°",
               18.0, "viraj"),
    "yatis":  ("30 DERECE ARTIK YOK", "bütçenin %124'ü — kararlı dönüşte yok",
               30.0, "yatis"),
    # "hepsi ayni oranla olceklenir" DERSIN KENDI GOVDESIYLE CELISIYORDU:
    # tepki x1,00 · hiz x0,75 · fren x1,80 · toplam x1,37. Hicbiri ayni
    # oran degil. Sloganin kendisi izleyiciyi yanlis hesaba cagiriyordu.
    "kural":  ("HEPSİ DEĞİŞİR, AYNI ORANDA DEĞİL",
               "fren 1/μ · hız √μ · tepki hiç", 0.0, "kural"),
}
STAB_FAZ = [(4.0, "asfalt")]


def stab_faz_ayarla(metin):
    global STAB_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in STAB_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen stabilize noktasi '{ad}'")
        f.append((float(t_str), ad))
    STAB_FAZ = sorted(f)


def stab_evre(t):
    ad, bas = STAB_FAZ[0][1], STAB_FAZ[0][0]
    for z, a in STAB_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def stab_sinir(t):
    """Asfaltin bittigi yerin ONUMUZDEKI mesafesi (m), negatif = gecildi.

    ONCE faz basina SABITTI: 40 m (0-12 sn), 8 m (12-28), -1 m (28-55).
    Uc sorun birden cikariyordu ve kadraj denetcisi ucunu de olctu:
      · t=12'de cakil tek karede 32 metre yaklasiyordu;
      · 12-28 arasi yol akarken asfaltin sonu 16 saniye kipirdamiyordu,
        yani 'fren' karesi 'gecis' karesiyle neredeyse ayni kareydi
        (15.779 piksel fark) - videonun %29'u donmus tek goruntu;
      · t=28'de sinir motorun onunden arkasina 160 piksel zipliyordu.
    Ustelik videonun ADINI tasiyan an - asfaltin bitisi - hic
    gosterilmiyordu, iki kesmeyle gecistiriliyordu.

    Artik sinir dunyada SABIT, biz hareket ediyoruz: yolun akis hiziyla
    ayni, 55 km/h. STAB_GECIS_T aninda tam altimizdan geciyor."""
    return min(600.0, (STAB_GECIS_T - t) * STAB_VY)


def stab_sahne_yatis(t):
    """Sahnedeki yatis; faz hedefine 0,8 saniyede yumusakca gider.

    Faz basina sabitken motor kadrajda tek karede 70-90 piksel yana
    zipliyordu (dort sert sicrama). Kamera yatisi takip etmiyor."""
    ad, bas = stab_evre(t)
    hedef = STAB_NOKTA[ad][2]
    onceki = None
    for z, a in STAB_FAZ:
        if z < bas:
            onceki = a
    eski = STAB_NOKTA[onceki][2] if onceki else hedef
    k = min(1.0, max(0.0, (t - bas) / 0.8))
    return eski + (hedef - eski) * (k * k * (3 - 2 * k))


def stab_savrulma(t):
    """0..1: arka tekerlegin disari savrulma miktari (yumusatilmis).

    Izin kendisi yetmedi: iz motorun ARKASINDA, takip kamerasinda bu
    kadrajin ALTI demek - ve orasi adim yazisi kutusunun altinda
    kaliyor. Karede gorunmeyen duzeltme duzeltme degil. Bu yuzden
    motosiklet ayrica virajin DISINA kayiyor: yol saga donerken govde
    sola gidiyor, burun iceride kaliyor. Gorunur bantta okunan sey bu."""
    ad, bas = stab_evre(t)
    hedef = 1.0 if ad == "yatis" else 0.0
    onceki = None
    for z, a in STAB_FAZ:
        if z < bas:
            onceki = a
    eski = 1.0 if onceki == "yatis" else 0.0
    k = min(1.0, max(0.0, (t - bas) / 0.8))
    return eski + (hedef - eski) * (k * k * (3 - 2 * k))


def _stab_cakil(s, z0, z1, kaydir=0.0, yari=4.2, egri=None):
    """Stabilize yuzey: taban renk + tane deseni.

    Taneler rastgele DEGIL, konumdan tureyen bir karma ile uretiliyor.
    random kullandigimda her karede ziplayip titriyorlardi; desenin yolla
    birlikte akmasi gerekiyor, kamerayla degil."""
    kx = egri or (lambda z: 0.0)
    # Taban parcali: 600 metrelik tek dortgenin agirlik merkezi 300
    # metrede kaliyor ve yakin cim seritlerinin ARKASINA siralaniyordu.
    zt = z0
    while zt < z1:
        zt2 = min(zt + (4.0 if zt < 40 else (20.0 if zt < 160 else 110.0)), z1)
        a, b = kx(zt), kx(zt2)
        # Her seride hafif ton oynamasi: tek duz renk "boyanmis zemin"
        # gibi duruyordu, stabilize yol lekelidir.
        o = ((int(zt * 7.3) * 2654435761) % 9) - 4
        s.yuzey([[a - yari, 0.012, zt], [a + yari, 0.012, zt],
                 [b + yari, 0.012, zt2], [b - yari, 0.012, zt2]],
                (152 + o, 138 + o, 114 + o), katman=1)
        zt = zt2
    # Ilk denemede taneler i*adim satirlarina dizilmisti ve ekranda
    # parke tasi gibi duruyordu - duzenli bir izgara cakil degildir.
    # Simdi hem x hem z karmadan tam serbest kayiyor. 32 metreden sonra
    # tane cizilmiyor: orada bir tane ekranda yarim pikselden kucuk.
    adim = 1.0
    menzil = min(z1, 32.0)
    i0 = int(z0 / adim) - 2
    i1 = int(menzil / adim) + 2
    for i in range(i0, i1):
        for j in range(34):
            h = (i * 7349 + j * 1597 + j * j * 83) % 1000
            h2 = (h * 523 + i * 97) % 1000
            z = i * adim + (h / 1000.0) * adim * 2.0 - kaydir
            if z < z0 or z > menzil:
                continue
            x = kx(z) - yari + 0.2 + (h2 / 1000.0) * (2 * yari - 0.4)
            # ONCE yaricap 0,04-0,13 ve tonlar tabanin (152,138,114)
            # USTUNE de cikiyordu: ekranda dagilmis acik PARKE LEVHALARI
            # gibi duruyordu, cakil gibi degil. Taneler kuculdu, sayisi
            # artti ve ton araligi tabanin ALTINA cekildi - cakil, acik
            # zemin uzerinde koyu benek demek.
            # Perspektif yakindaki taneyi devlestiriyor: 1 metredeki
            # 6 cm'lik bir tane ekranda 25 piksel, 20 metredeki ayni
            # tane 2 piksel. Sabit DUNYA boyutu, degisken EKRAN boyutu
            # demek - yakin plan fayans gibi cikiyordu. Yaricap mesafeye
            # gore kuculuyor ki ekrandaki boyu kabaca sabit kalsin.
            olcek = min(1.0, max(0.3, (z + 1.5) / 7.0))
            r = (0.03 + (h2 % 7) * 0.007) * olcek
            # Genis ton araligi (104-162) tabanin cok altina inince
            # taneler ayri ayri FAYANS gibi okunuyordu. Cakil ince
            # benektir: dar aralik, tabanin biraz altinda.
            ton = 122 + ((h * 13) % 38)
            s.yuzey([[x - r, 0.015, z - r], [x + r, 0.015, z - r],
                     [x + r, 0.015, z + r], [x - r, 0.015, z + r]],
                    (ton, ton - 11, ton - 26), katman=2)


def _stab_kayma_izi(s, x, z, aci_deg, n=10):
    """Arka tekerlegin cakilda savrulurken biraktigi iz.

    30 derece karesi PANELIN TERSINI gosteriyordu: panel 'butcenin
    %124'u, kararli donuste yok' derken motor cakilin ustunde 30
    derecede dimdik, sapasaglam duruyordu. Izleyicinin gordugu sey
    'imkansiz denen sey yapiliyor iste' oluyordu. Kadraj denetcisi
    ONEMLI isaretledi, haklıydı. Artik arka tekerlek disari kayiyor ve
    arkasinda iz birakiyor."""
    # Ilk denemede 0,62 m adimlarla ayri ayri dortgenler koymustum ve
    # ekranda MERDIVEN gibi duruyordu, iz gibi degil. Ustelik yanlis
    # yone gidiyordu: yol saga donuyorsa arka tekerlek DISARI, yani
    # SOLA savrulur. Simdi adimlar ustuste bindigi icin tek bir smear
    # cikiyor ve yon ters cevrildi.
    a = math.radians(aci_deg)
    adim = 0.3
    for i in range(n):
        k = i / float(n - 1)
        uz = 0.34 + k * 0.26
        gen = 0.15 + k * 0.17
        zz = z - 0.3 - i * adim
        xx = x - math.sin(a) * (i * adim) * 1.15
        # Taze iz koyu, geride kalani zeminle karisir.
        karis = 0.32 + 0.4 * k
        taban = (152, 138, 114)
        renk = tuple(int(c * (0.42 + 0.58 * karis)) for c in taban)
        s.yuzey([[xx - gen, 0.016, zz - uz], [xx + gen, 0.016, zz - uz],
                 [xx + gen, 0.016, zz + uz], [xx - gen, 0.016, zz + uz]],
                renk, katman=2)


def _stab_cubuk(d, x, y, w, h, dolu, renk, zemin=(44, 50, 58)):
    """Panel icinde yatay olcek cubugu. Perspektif uzunluk hakkinda
    yalan soyluyor (takip kamerasinda 11,7 m ile 21,1 m arasi ekranda
    70 piksel), cubuk soylemiyor - mesafe karsilastirmasi bu yuzden
    3B'de degil panelde."""
    d.rounded_rectangle([x, y, x + w, y + h], 6, fill=zemin)
    if dolu > 0:
        d.rounded_rectangle([x, y, x + max(8.0, w * dolu), y + h], 6,
                            fill=renk)


KREM = (232, 236, 242)


def kare_stabilize3b(t):
    """Takip kamerasi: asfalt bitiyor, butce kuculuyor, hepsi olcekleniyor."""
    anahtar, faz_bas = stab_evre(t)
    etiket, aciklama, _, gosterge = STAB_NOKTA[anahtar]
    yatis = stab_sahne_yatis(t)
    sinir = stab_sinir(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _stab_s, _stab_tek
    _stab_s = (globals().get("_stab_s", 0.0) + STAB_VY / FPS) % 8.0
    _stab_tek = (globals().get("_stab_tek", 0.0)
                 + STAB_VY / (FPS * adv_motor.ON_R)) % (2 * math.pi)

    # VIRAJ. "VIRAJ HIZI 0,75 KATI" karesinde yol DUMDUZDU; duz yolda
    # yatmis motosiklet viraj degil sallanma gibi okunuyordu (kadraj
    # denetcisi olctu: yolun sag kenari uc karede birebir ayni pikselde).
    # Artik egrilik yatistan turetiliyor: kappa = g*tan(yatis)/v^2, yani
    # motor yattigi icin yol donuyor, ikisi tutarli. Ders 24 ile ayni.
    kap = stab_mu(yatis) * 9.81 / (STAB_VY ** 2) if yatis > 0.05 else 0.0

    def kx(z):
        return 0.0 if z <= 0 else kap * z * z / 2.0

    # --- yol: sinira kadar asfalt, sonrasi stabilize ------------------------
    # Kamera z=-11,2'de. Zemin ONUNDEN baslamali: poligonun bir kosesi
    # kameranin arkasinda kalirsa projeksiyon tersine donup ekrani
    # sariyor (ilk surumde cakilin uzerini boyuyordu).
    z = -10.4
    while z < 600:
        z2 = z + (3.0 if z < 40 else (14.0 if z < 140 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        z = z2
    if sinir > -10.4:
        z = -10.4
        while z < sinir:
            z2 = min(z + 3.0, sinir)
            s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z],
                     [4.2, 0.01, z2], [-4.2, 0.01, z2]], asfalt, katman=1)
            z = z2
        # Serit cizgileri SADECE asfaltta. Stabilize yolda cizgi olmaz;
        # cizmek "ayni yol devam ediyor" yanilgisi veriyordu, dersin tersi.
        for yan in (-1, 1):
            zz = -10.4
            while zz < sinir:
                z2 = min(zz + 4.0, sinir)
                s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.86, 0.02, zz],
                         [yan * 3.86, 0.02, z2], [yan * 4.0, 0.02, z2]],
                        (205, 205, 200), katman=2)
                zz += 4.0
        for i in range(-2, 30):
            zc = i * 8.0 - _stab_s
            if zc < -10.4 or zc + 3.6 > sinir:
                continue
            s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                     [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                    (210, 210, 205), katman=2)
        _yol_cubugu(s, sinir - 0.35, (232, 196, 86), kalin=0.35)
    _stab_cakil(s, max(sinir, -10.4), 600.0, kaydir=_stab_s, egri=kx)

    sav = stab_savrulma(t)
    # Yol saga donuyor; disari SOLA dogru. Govde 1,15 m disari kayiyor.
    x0 = FREN_SERIT - 1.15 * sav
    cakilda = sinir < 0.0
    if sav > 0.02:
        _stab_kayma_izi(s, x0, 0.0, 20.0 * sav)
    model, _, _ = motosiklet(0.0, _stab_tek, 0.0)
    # Motor cakildayken golge de cakil renginden turetilir; asfalt renkli
    # golge cakilin uzerinde yamali duruyordu.
    golge(s, x0, 0.0, zemin=(asfalt if not cakilda else (152, 138, 114)),
          aci=0.0)
    R = donus([0, 0, 1], -math.radians(yatis))
    if sav > 0.02:
        # Burun viraja donuk kaliyor, govde disari kayiyor.
        R = donus([0, 1, 0], math.radians(20.0 * sav)) @ R
    s.ekle(model, R=R, t=[x0, 0.0, 0.0])

    # KADRAJ SAYIYLA KURULDU (KURALLAR.md). Ilk surumde modelin boyunu
    # 1,83 m varsaymistim; kadraj denetcisi kaskin tepesini pikselde
    # OLCTU ve y=820 cikti, hedefledigim 845 degil. Geriye cozunce model
    # 1,937 m: kask panelin altindan hayalet gibi sizmis. Dogru boyla
    # yeniden kuruldu:
    #   goz*F/(D-0,73) = 1290-960 = 330        (arka lastik, en yakin)
    #   (1,937-goz)*F/(D-0,30) = 960-860 = 100   (kaskin tepesi)
    STAB_D = 11.2
    STAB_BOY = 1.937
    _f = (330.0 * (STAB_D - 0.73) + 100.0 * (STAB_D - 0.30)) / STAB_BOY
    _goz = 330.0 * (STAB_D - 0.73) / _f
    kamera = Kamera([x0 + 0.35, _goz, -STAB_D], [x0 + 0.35, _goz, 14.0],
                    G, Y, fov=2 * math.degrees(math.atan(960.0 / _f)))
    s.ciz(d, kamera, gok)

    # --- 2B gostergeler -----------------------------------------------------
    # "gecis" dersin uyari vurusu ama acilis karesiyle ayni yesildeydi.
    ust_renk = (KIRMIZI if anahtar == "yatis" else
                (TURUNCU if anahtar in ("gecis", "fren", "viraj") else YESIL))
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    # Varsayim satiri 24 puntoda (ders 27'de 20 punto denendi, iki denetci
    # "telefonda okunmuyor" dedi). AMA uzun hali 928 px tutuyordu ve panel
    # ici 908: satir kenarligin USTUNE biniyordu. "tutusun bittigi yatis"
    # -> "limit yatis" ile 794 px'e indi, 114 px pay kaldi.
    varsayim = (f"varsayım: limit yatış — asfalt {STAB_ASFALT:.0f}°, "
                f"stabilize {STAB_CAKIL:.0f}° (ölçülmedi)")
    s2.yazi(d, (px + 24, py + 14), varsayim, 24, (142, 150, 160))
    ic = px + 28
    genis = pw - 56
    orn_mu = stab_mu(STAB_CAKIL) / stab_mu(STAB_ASFALT)
    # Panelde "μ 0,84 → 0,47" elle yazilmisti: sabitler degisirse satir
    # sessizce yalan soylerdi. Artik turetiliyor.
    mu_metin = (f"μ {stab_mu(STAB_ASFALT):.2f} → {stab_mu(STAB_CAKIL):.2f}"
                .replace(".", ","))

    if gosterge == "butce":
        s2.yazi(d, (ic, py + 58), "TUTUŞ BÜTÇESİ  (μ = tan limit yatış)", 24,
                (150, 155, 162))
        cw = genis - 320
        for i, (ad, lim, renk) in enumerate(
                (("ASFALT", STAB_ASFALT, YESIL),
                 ("STABİLİZE", STAB_CAKIL, TURUNCU))):
            yy = py + 108 + i * 96
            s2.yazi(d, (ic, yy), ad, 30, KREM)
            _stab_cubuk(d, ic + 230, yy + 4, cw, 38,
                        stab_mu(lim) / stab_mu(STAB_ASFALT), renk)
            # Sayi cubukla AYNI renkteydi ve 18 px yanindaydi: telefonda
            # cubugun devami gibi okunuyordu. 32 px ve krem.
            s2.yazi(d, (ic + 230 + cw + 32, yy + 2), f"{lim:.0f}°", 30, KREM)
        s2.yazi(d, (ic, py + 306),
                f"bütçe %{orn_mu * 100:.0f}'ya düştü  ·  {mu_metin}", 28, KREM)
    elif gosterge == "fren":
        s2.yazi(d, (ic, py + 58),
                f"{STAB_V:.0f} km/h'TEN DURMA  ({STAB_TEPKI:.0f} sn tepki"
                " dahil)", 24, (150, 155, 162))
        tep = stab_tepki_m()
        en_uzun = tep + stab_fren(STAB_CAKIL)
        cw = genis - 390
        for i, (ad, lim, renk) in enumerate(
                (("ASFALT", STAB_ASFALT, YESIL),
                 ("STABİLİZE", STAB_CAKIL, TURUNCU))):
            yy = py + 104 + i * 92
            fr = stab_fren(lim)
            s2.yazi(d, (ic, yy), ad, 30, KREM)
            # Tepki payi gri, fren kismi renkli: AYRI cizilmesi dersin
            # kendisi. Tek renk cubuk "hepsi 1,37 kat" diyordu.
            _stab_cubuk(d, ic + 230, yy + 4, cw, 38, (tep + fr) / en_uzun,
                        renk)
            _stab_cubuk(d, ic + 230, yy + 4, cw * tep / en_uzun, 38, 1.0,
                        (110, 116, 124), zemin=(110, 116, 124))
            s2.yazi(d, (ic + 230 + cw + 32, yy + 2),
                    f"{tep + fr:.1f} m".replace(".", ","), 30, KREM)
        s2.yazi(d, (ic, py + 288),
                f"gri = tepki {tep:.1f} m, değişmiyor".replace(".", ","),
                24, (150, 155, 162))
        # ONCE sadece 1,80 duruyordu. Yorumumda "tek sayi verseydim ders
        # yanlis olurdu" yazip panelde tek sayi birakmisim: izleyici
        # 1,37'yi kendi bolmek zorundaydi. Ikisi de yazili artik.
        s2.yazi(d, (ic, py + 320),
                f"fren {stab_fren(STAB_ASFALT):.1f}→"
                f"{stab_fren(STAB_CAKIL):.1f} = "
                f"{stab_fren(STAB_CAKIL) / stab_fren(STAB_ASFALT):.2f} KAT"
                .replace(".", ","), 26, KIRMIZI)
        s2.yazi(d, (ic + 430, py + 320),
                f"toplam {tep + stab_fren(STAB_ASFALT):.1f}→"
                f"{en_uzun:.1f} = {en_uzun / (tep + stab_fren(STAB_ASFALT)):.2f}"
                " KAT".replace(".", ","), 26, TURUNCU)
    elif gosterge == "viraj":
        s2.yazi(d, (ic, py + 58), "AYNI VİRAJ, AYNI PAY — HIZ", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 94), "ASFALTTA", 24, (150, 155, 162))
        s2.yazi(d, (ic + 300, py + 94), "STABİLİZEDE", 24, (150, 155, 162))
        for i, h in enumerate(STAB_HIZLAR):
            yy = py + 132 + i * 56
            # Asfalt sutunu renksizdi; diger uc panelde asfalt hep yesil.
            s2.yazi(d, (ic, yy), f"{h} km/h", 32, YESIL)
            s2.yazi(d, (ic + 232, yy), "→", 32, (120, 126, 134))
            s2.yazi(d, (ic + 300, yy),
                    f"{stab_viraj_hizi(h):.1f} km/h".replace(".", ","), 32,
                    TURUNCU)
        s2.yazi(d, (ic, py + 312),
                f"hız √μ ile: × {math.sqrt(orn_mu):.2f}".replace(".", ",")
                + f"   ·   yatış 30° → {stab_esdeger_yatis(30):.0f}°", 26,
                KREM)
        # Panelin sag %40'i bombostu; ders 26 bagi hicbir karede yoktu.
        kx0 = ic + 560
        d.rounded_rectangle([kx0, py + 86, px + pw - 24, py + 290], 12,
                            fill=(28, 34, 44, 220), outline=(92, 102, 112),
                            width=2)
        s2.yazi(d, (kx0 + 18, py + 98), "KÖR VİRAJDA", 24, (150, 155, 162))
        s2.yazi(d, (kx0 + 18, py + 126),
                f"görüş {STAB_GORUS:.1f} m".replace(".", ","), 24, KREM)
        s2.yazi(d, (kx0 + 18, py + 166),
                f"{stab_kor_viraj(STAB_ASFALT):.1f} km/h".replace(".", ","),
                32, YESIL)
        s2.yazi(d, (kx0 + 18, py + 206),
                f"{stab_kor_viraj(STAB_CAKIL):.1f} km/h".replace(".", ","),
                32, TURUNCU)
        s2.yazi(d, (kx0 + 18, py + 250),
                f"× {stab_kor_viraj(STAB_CAKIL) / stab_kor_viraj(STAB_ASFALT):.2f}"
                .replace(".", ","), 26, KREM)
        s2.yazi(d, (ic, py + 344),
                "0,75 değil: durma mesafesinin tepki kısmı ölçeklenmiyor",
                24, (150, 155, 162))
    elif gosterge == "yatis":
        s2.yazi(d, (ic, py + 58),
                "ALIŞKIN OLDUĞUN YATIŞ, BÜTÇENİN YÜZDESİ", 24,
                (150, 155, 162))
        s2.yazi(d, (ic + 250, py + 94), "ASFALT", 24, (150, 155, 162))
        s2.yazi(d, (ic + 440, py + 94), "STABİLİZE", 24, (150, 155, 162))
        for i, ya in enumerate(STAB_YATISLAR):
            yy = py + 132 + i * 56
            pa = stab_pay(ya, STAB_ASFALT)
            pc = stab_pay(ya, STAB_CAKIL)
            s2.yazi(d, (ic, yy), f"{ya}°", 32, KREM)
            s2.yazi(d, (ic + 250, yy), f"%{pa * 100:.0f}", 32, YESIL)
            # Esik > idi: 25 derece tam 1,0 verdigi icin TURUNCU
            # kaliyordu, yani "pay sifir" ile "%78 guvenli" ayni renkteydi.
            s2.yazi(d, (ic + 440, yy), f"%{pc * 100:.0f}", 32,
                    KIRMIZI if pc >= 1.0 else (TURUNCU if pc > 0.75
                                               else YESIL))
            if pc > 1.0:
                s2.yazi(d, (ic + 610, yy + 4), "YOK", 28, KIRMIZI)
        s2.yazi(d, (ic, py + 312),
                "%100 = pay sıfır; ötesi tutuş değil şans.", 26, KREM)
        s2.yazi(d, (ic, py + 344),
                f"asfalttaki 30° burada {stab_esdeger_yatis(30):.0f}° eder "
                "— eşit pay bu", 24, (150, 155, 162))
    else:  # kural
        # Kapanis paneli ACILIS paneliyle BIREBIR AYNIYDI (0 piksel fark):
        # son 10 saniye, videonun %18'i, yeni hicbir sey soylemiyordu.
        # Simdi dersin butun sonucu tek tabloda: mu'nun farkli kuvvetleri.
        s2.yazi(d, (ic, py + 58), f"TEK ŞEY DEĞİŞTİ:  {mu_metin}", 24,
                (150, 155, 162))
        tep = stab_tepki_m()
        topA = tep + stab_fren(STAB_ASFALT)
        satirlar = (
            ("tepki mesafesi", 1.0, "μ⁰", (150, 155, 162)),
            ("taşınabilen hız", math.sqrt(orn_mu), "√μ", TURUNCU),
            ("fren mesafesi",
             stab_fren(STAB_CAKIL) / stab_fren(STAB_ASFALT), "1/μ", KIRMIZI),
            ("toplam durma mesafesi",
             (tep + stab_fren(STAB_CAKIL)) / topA, "karışım", TURUNCU),
        )
        for i, (ad, kat, us, renk) in enumerate(satirlar):
            yy = py + 104 + i * 58
            s2.yazi(d, (ic, yy), ad, 28, KREM)
            s2.yazi(d, (ic + 460, yy), f"× {kat:.2f}".replace(".", ","), 30,
                    renk)
            s2.yazi(d, (ic + 640, yy + 4), us, 26, (150, 155, 162))
        s2.yazi(d, (ic, py + 344),
                "Tek oran bul, her şeyi kendi gücüyle ölçekle.", 24, KREM)
    return im

# =============================================================================
# DERS 30 · TEPKI SURESI
# -----------------------------------------------------------------------------
# Serinin EN COK KULLANILAN, hic INCELENMEMIS varsayimi. "tepki" ders 08,
# 18, 19, 20, 21, 26, 27 ve 29'da geciyor; sekizinde de 1 saniye
# varsayiliyor, hicbirinde o saniyenin ne oldugu sorulmuyor. Bu ders onu
# soruyor ve izleyicinin KENDI UZERINDE olcebilecegi bir sayiya bagliyor.
# ('seride ilk olculebilir sayi' demistim, YANLIS: ders 13 zaten izleyiciye
#  saniye saydiriyor. Fark, olculen seyin yolda degil sende olmasi.)
#
# IKI VARSAYIM, IKISI DE EKRANDA:
#   tepki suresi T = 1,0 sn       (olculmedi, seri boyunca sabit)
#   fren ivmesi  a = 7,0 m/s^2    (ders 08, 18, 19 ile AYNI)
#
# NEDEN 7,0 VE 8,23 DEGIL: ders 23-29 limit yatis 40 dereceden
# a = g*tan40 = 8,23 cikariyor. Burada 7,0 kullaniliyor cunku TEZ ICIN
# MUHAFAZAKAR olan odur - fren ivmesi buyudukce fren mesafesi kisalir,
# tepki payinin agirligi ARTAR. 8,23 ile her tepki yuzdesi daha da
# buyurdu, yani 7,0 iddianin zayif halini savunuyor.
TEPKI_A = 7.0
TEPKI_T = 1.0
TEPKI_DT = 0.3          # esik 2: kisaltilan tepki suresi (sn)
TEPKI_K = 0.25          # esik 2: kisaltilan fren mesafesi orani (dortte bir)
TEPKI_HIZLAR = (30, 50, 70, 90, 110)
TEPKI_CETVEL = (15, 20, 25, 30, 35, 40)


def tep_mesafe(kmh, T=None):
    """(tepki mesafesi, fren mesafesi) metre."""
    v = kmh / 3.6
    T = TEPKI_T if T is None else T
    return v * T, v * v / (2.0 * TEPKI_A)


def tep_pay(kmh, T=None):
    """Toplam durma mesafesinin ne kadari TEPKI (0-1)."""
    tp, fr = tep_mesafe(kmh, T)
    return tp / (tp + fr)


def tep_esdeger(d, T=None):
    """d metrede durabilen hiz (m/s). v*T + v^2/(2a) = d cozumu."""
    T = TEPKI_T if T is None else T
    return TEPKI_A * (-T + math.sqrt(T * T + 2.0 * d / TEPKI_A))


def tep_esik1():
    """Tepki mesafesi fren mesafesine ESIT olan hiz (km/h).

    v*T = v^2/(2a)  ->  v = 2aT. Altinda tepki agir, ustunde fren agir."""
    return 2.0 * TEPKI_A * TEPKI_T * 3.6


def tep_esik2():
    """TEPKI_DT saniye daha hizli tepki mi, fren mesafesini TEPKI_K kadar
    kisaltmak mi? Kazanclar esitlenen hiz (km/h):
        dT*v = k*v^2/(2a)  ->  v = dT*2a/k"""
    return TEPKI_DT * 2.0 * TEPKI_A / TEPKI_K * 3.6


def tep_cetvel(cm):
    """Serbest dusen cetveli cm sonra yakalamak kac saniye: t = sqrt(2d/g).

    Saf kinematik - hicbir dis kaynak gerekmiyor, izleyici mutfakta
    dogrulayabilir. OLCTUGU SEY TABANDIR: eli hazir, uyaran belli, karar
    yok. Yoldaki tepki bunun uzerine algilamayi, tanimayi ve karari
    ekler; o yuzden seride 1,0 saniye varsayiliyor."""
    return math.sqrt(2.0 * cm / 100.0 / 9.81)


def tep_gecikme_tavan():
    """Yarim saniye gecikmenin esdeger hiz artisinin TAVANI (km/h).

    d(v) = vT + v^2/2a ise gecikmenin maliyeti dv = delta*v/(T+v/a);
    v buyurken delta*a'ya yaklasir. 0,5 sn icin 0,5*7 = 3,5 m/s."""
    return 0.5 * TEPKI_A * 3.6


# KADRAJIN NEDEN BOYLE OLDUGU (olcum, tahmin degil)
# Ilk surumde kamera H=7, D=17, fov=32 idi ve kontak sayfasi sunu
# gosterdi: panel y 462-846 bandini kapatiyor, 27,67 m isareti y=488'e,
# 13,89 m isareti y=717'ye dusuyor - YANI TEHLIKE DE, ISARETLER DE
# PANELIN ARKASINDA KALIYOR. Kamerayi yukseltip 47 metreyi panelin
# altina sigdirmayi denedim (kam30b.py): gecen 6 kombinasyonun en
# iyisinde motor 167 piksel boyunda kaliyor, yani serinin kimligi olan
# motosiklet nokta kadar oluyor. Ikisi birden olmuyor.
#
# KARAR: 3B UZAK MESAFEYI ANLATMAYA CALISMIYOR. Uzunluk karsilastirmasi
# panelde, GERCEK OLCEKLI cubukta duruyor (ders 29'un dersi: perspektif
# uzunluk hakkinda yalan soyler, cubuk soylemez). 3B'nin isi tek bir
# sey: SANIYENIN GECTIGINI GOSTERMEK. Bunun icin gereken her sey
# gorunur bantta (y 850-1290): altimizdan akan yol, yaklasan isaret
# cubugu, fren lambasi, duran arac.

# FAZLARIN GORSEL OLARAK AYRILMASI OLCUMLE ZORUNLU KILINDI.
# Ilk surumde hiz/esik/kural kareleri 3B bandinda birbirinden yalnizca
# %0,4-0,8 farkliydi (fark30.py) - yani videonun 27 saniyesi tek donmus
# goruntuydu. Ders 29'da ayni hata "fren karesi gecis karesiyle ayni"
# diye cikmisti. Cozum kozmetik degil: her fazin KENDI yol geometrisi
# var - viraj egriligi, bariyer, karsi seritte arac - ve egrilik
# motorun yatisindan turetiliyor, yani yol dondugu icin motor yatiyor.
#
# etiket, aciklama, gosterge, hiz(km/h), yatis(derece, + SOLA), bariyer
# Aciklama satirlarindaki sayilar ELLE yazilmiyor: TEPKI_A ya da TEPKI_T
# degisirse sessizce yalan soylerlerdi (ders 29'da panelde "mu 0,84" elle
# yazilmisti, ayni sebeple turetilmeye cevrilmisti). Burada da oyle.
def _tep_aciklama(ad):
    tp, fr = tep_mesafe(50)
    if ad == "yarisi":
        return (f"{tp:.1f} m tepki + {fr:.1f} m fren".replace(".", ","))
    if ad == "hiz":
        return ("tepki payı %" + f"{100 * tep_pay(min(TEPKI_HIZLAR)):.0f}"
                + "'ten %" + f"{100 * tep_pay(max(TEPKI_HIZLAR)):.0f}" + "'e")
    if ad == "kural":
        return ("yarım saniye en çok " +
                f"{tep_gecikme_tavan():.1f}".replace(".", ",") +
                " km/h fazla hız")
    return ""


TEPKI_NOKTA = {
    "gorundu": ("TEHLİKE GÖRÜNDÜ", "frene dokunmadın, saniye işliyor",
                "kronometre", 50, 0.0, False),
    "yarisi":  ("YARISI SEN", None, "cubuk", 50, 0.0, False),
    "hiz":     ("HIZ ARTINCA PAYIN ERİR", None, "tablo", 90, 0.0, True),
    "esik":    ("İKİ EŞİK", "biri tepki lehine, biri fren lehine",
                "esik", 50.4, -10.0, False),
    # Hiz 0 idi: tep_yol sabit kaliyor, 8,2 SANIYE birebir ayni kare
    # uretiliyordu (videonun %15'i). Artik yavasca kenara suzuluyoruz -
    # hem kare yasiyor hem "durup kendini olc" anlatisi 3B'de oluyor.
    "cetvel":  ("KENDİNİ ÖLÇ", "cetvel tabanı verir, yolu vermez",
                "cetvel", 1.8, 0.0, False),
    "kural":   ("KURAL", None, "kural", 70, 9.0, True),
}

TEPKI_FAZ = [(4.0, "gorundu")]


def tepki_faz_ayarla(metin):
    """sahne_fazlari: "4:gorundu, 12:yarisi, ..." """
    global TEPKI_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in TEPKI_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen tepki noktasi '{ad}'")
        f.append((float(t_str), ad))
    if f:
        TEPKI_FAZ = sorted(f)


def tep_evre(t):
    ad, bas = TEPKI_FAZ[0][1], TEPKI_FAZ[0][0]
    for z, a in TEPKI_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def tep_faz_sonu(bas):
    for z, _ in TEPKI_FAZ:
        if z > bas + 1e-6:
            return z
    return 55.0


# Kadraj gercek Kamera sinifina karsi arandi (kam30.py), goz kararina
# degil: motorun temas noktasi bandin dibinde (y=1280), motor kadrajda
# bir kimlik olacak kadar buyuk (354 piksel), objektif olabildigince
# uzun (fov 32) cunku fov buyudukce kenarlarda sekil bozuluyor.
TEP_X, TEP_H, TEP_D, TEP_HZ, TEP_FOV = 2.0, 7.0, 17.0, 6.0, 32.0
# ONCE 0,75 idi: fazin son %25'inde kare DONUYOR, stop lambasi yaniyor ve
# panel hala "FRENE DOKUNMADIN" diyordu - kadraj denetcisi hem donuk blogu
# (2 sn) hem celiskiyi olctu. Artik agir cekim saniye fazin TAMAMI: motor
# hic durmuyor, fren hic yanmiyor, panelin dedigi birebir oynaniyor.
# Fren 'yarisi' fazinda, tam saniye dolunca basliyor.
TEP_AGIR = 1.0

# 'yarisi' fazinda 3B, PANELIN SAYISINI BIREBIR OYNUYOR.
# Ilk surumde bu faz boyunca (8 sn) stop lambasi yaniyor, catal %90
# cokmus duruyor ve motosiklet 111 metreyi degismeyen 50 km/h ile
# aliyordu - yanindaki panel ise "fren 13,8 m" yaziyordu. Fizik
# denetcisi olctu: 3B'nin fiziksel bir iddiada bulunup panelin onu
# curuttugu tek yer. Artik faz gercek frenlemeyi oynuyor:
#   v0 = 13,889 m/s · a = 7 m/s^2 -> 1,984 saniyede 13,78 metrede durus
# Gercek 1,98 saniye ekranda 5 saniyede gosteriliyor (ayni 'gorundu'
# gibi agir cekim), kalan 3 saniye motor durmus bekliyor.
TEPKI_V0 = 50.0 / 3.6
TEP_FREN_SURE = TEPKI_V0 / TEPKI_A        # 1,984 sn — gercek
# 5,0 iken frenleme fazin ilk 5 saniyesinde bitiyor ve kalan 3 saniye
# BIREBIR AYNI kare uretiliyordu (donuk kare taramasi: 0 piksel fark).
# 6,6'da durus payi 1,4 saniyeye indi ama tarama hala yakaladi: t=19,0
# ile 19,5 arasinda yalnizca 152 piksel degisiyordu (duran aracin
# dortlu flasoru). 7,6 ile pay 0,4 saniye: taramanin 0,5 sn adimindan
# KISA, yani iki ardisik ornek birden olu bolgeye dusemiyor. Durusun
# kendisi hala gorunuyor (motor duruyor, panel 13,8 metreyi yaziyor).
TEP_FREN_EKRAN = 7.6                      # ekranda kac saniyede gosteriliyor
TEP_ARABA_PAY = 6.0                       # durdugunda onde kalan bosluk (m)
# MOTORUN Z KAYDIRMASI. Kadrajı z=0'daki "temas noktasina" gore cozmustum
# (y=1280), ama arka lastik z=-1,05'te, yani kameraya 1 metre DAHA YAKIN:
# gercek dip y=1338, golge dibi 1346. Adim yazisi kutusu 1305'te basladigi
# icin arka tekerin yere bastigi yer ve golgenin arka ucu kutunun altinda
# kayboluyordu - golgenin varlik sebebi tam da bu. Model 0,9 m ileri
# alindi: dip 1272, kask 901, boy 371 px (kimlik korunuyor).
TEP_ILERI = 0.9
# cetvel fazinda serit ici konum: kenar cizgisine YANASIR, gecmez.
# bx=3,6'da modelin dis kenari 4,07 m'ye ciktigindan yan canta ve ayna
# 3,84-4,00 m'deki kenar cizgisinin USTUNE biniyordu.
TEP_CETVEL_X = 3.25


def tep_tau(t):
    """'yarisi' fazinda GECEN GERCEK fren zamani (sn), yoksa None."""
    ad, bas = tep_evre(t)
    if ad != "yarisi":
        return None
    return min(TEP_FREN_SURE,
               max(0.0, (t - bas) * TEP_FREN_SURE / TEP_FREN_EKRAN))


def tep_fren_yolu(tau):
    """Frene bastiktan tau saniye sonra alinan yol (m)."""
    return TEPKI_V0 * tau - 0.5 * TEPKI_A * tau * tau


def tep_kronometre(t):
    """'gorundu': agir cekim saniye (0-TEPKI_T) ve o ana kadar giden yol."""
    ad, bas = tep_evre(t)
    if ad != "gorundu":
        return TEPKI_T, tep_mesafe(50)[0]
    son = tep_faz_sonu(bas)
    p = max(0.0, min(1.0, (t - bas) / max(0.1, (son - bas) * TEP_AGIR)))
    return p * TEPKI_T, p * tep_mesafe(50)[0]


def tep_hiz(t):
    """Yolun EKRANDAKI akis hizi (m/s).

    Agir cekim iki fazda var ve ikisinde de ustte "AGIR CEKIM" etiketi
    duruyor - izleyici yavasligi hiz saniyor diye degil, saniyeyi GORSUN
    diye. 'gorundu'da 13,89 metre 6 saniyeye yayiliyor; 'yarisi'da 1,98
    saniyelik frenleme 5 saniyeye."""
    ad, bas = tep_evre(t)
    if ad == "gorundu":
        son = tep_faz_sonu(bas)
        if t <= bas + (son - bas) * TEP_AGIR:
            return tep_mesafe(50)[0] / max(0.1, (son - bas) * TEP_AGIR)
        return 0.0            # saniye doldu, kare donuyor, el frene gidiyor
    if ad == "yarisi":
        tau = tep_tau(t)
        return (TEPKI_V0 - TEPKI_A * tau) * TEP_FREN_SURE / TEP_FREN_EKRAN
    return TEPKI_NOKTA[ad][3] / 3.6


def tep_yol(t):
    """t aninda alinmis toplam yol (m) - KAPALI FORMUL.

    Ders 29'da yol birikimli bir global'di (_stab_s her cagrida artiyordu)
    ve bu olcumu kirletmisti: geo.py iki kareyi kiyaslarken dokusun
    kaymasi motorun farki gibi okunuyordu, kontak sayfasinda da fazlar
    birbirinin ayni cikiyordu cunku 6 cagri yalnizca 6 kare ilerletiyordu.
    Burada kare fonksiyonu SAF: her an tek basina uretilebiliyor, olcum
    ne sizdiriyor ne de yaniltiyor."""
    bas0 = TEPKI_FAZ[0][0]
    toplam = 0.0
    for i, (bas, ad) in enumerate(TEPKI_FAZ):
        son = TEPKI_FAZ[i + 1][0] if i + 1 < len(TEPKI_FAZ) else 55.0
        if i == 0:
            bas = 0.0                   # jenerik suresi de yol aliyor
        if t <= bas:
            break
        ust = min(t, son)
        if ad == "gorundu":
            pencere = max(0.1, (son - bas0) * TEP_AGIR)
            v = tep_mesafe(50)[0] / pencere
            toplam += max(0.0, min(ust, bas0 + pencere) - bas) * v
        elif ad == "yarisi":
            tau = min(TEP_FREN_SURE,
                      max(0.0, (ust - bas) * TEP_FREN_SURE / TEP_FREN_EKRAN))
            toplam += tep_fren_yolu(tau)
        else:
            toplam += (ust - bas) * (TEPKI_NOKTA[ad][3] / 3.6)
    return toplam


def tep_gidilen(t):
    """Tehlikenin GORUNDUGU andan beri alinan yol (m).

    tep_yol ile karistirilmamali: o dokuyu kaydirmak icin, jenerik
    suresini de sayiyor. Ilk surumde arac tep_yol ile konumlanmisti ve
    jenerigin 6,94 metresi yuzunden 'yarisi' sonunda araba_z -0,94'e
    dusuyordu - yani motosiklet arabanin ICINDEN geciyordu. Bu fonksiyon
    kronometreyle AYNI kaynaktan turuyor."""
    ad, _ = tep_evre(t)
    tp, fr = tep_mesafe(50)
    if ad == "gorundu":
        return tep_kronometre(t)[1]
    if ad == "yarisi":
        return tp + tep_fren_yolu(tep_tau(t))
    return tp + tep_fren_yolu(TEP_FREN_SURE)


def tep_araba_z(t):
    """Duran aracin ONUMUZDEKI mesafesi (m); gorunmuyorsa 0.

    Arac dunyada SABIT: tehlike 'gorundu' aninda 27,67 + 6,0 metre
    ileride duruyor ve biz ona yaklasiyoruz. 'gorundu' boyunca 33,7'den
    19,8 metreye geliyor (panelin arkasinda), 'yarisi' boyunca 19,8'den
    6,0 metreye. Panelin "13,9 + 13,8 = 27,7 m" cubugu ile 3B'deki arac
    AYNI olayin iki anlatimi; 6,0 metrelik pay OLCUM DEGIL, kadraj
    tercihi - 1,6 metrede kask arabanin arka paneline biniyor ve kare
    "carpmis" gibi okunuyordu."""
    ad, _ = tep_evre(t)
    if ad not in ("gorundu", "yarisi"):
        return 0.0
    tp, fr = tep_mesafe(50)
    return tp + fr + TEP_ARABA_PAY - tep_gidilen(t)


def tep_yatis(t):
    """Fazin hedef yatisina 0,8 saniyede yumusak gecis (derece)."""
    ad, bas = tep_evre(t)
    hedef = TEPKI_NOKTA[ad][4]
    i = [a for _, a in TEPKI_FAZ].index(ad) if ad in [a for _, a in TEPKI_FAZ] else 0
    onceki = TEPKI_NOKTA[TEPKI_FAZ[i - 1][1]][4] if i > 0 else hedef
    p = yumusak(max(0.0, min(1.0, (t - bas) / 0.8)))
    return onceki + (hedef - onceki) * p


def tep_egrilik(t):
    """Yatistan turetilen yol egriligi (1/m). Yol dondugu icin motor
    yatiyor, ikisi tutarli: |kappa| = g*tan(yatis)/v^2 (ders 24, 29).

    ISARET: donus([0,0,1], +aci) modelin tepesini -x'e goturuyor, yani
    POZITIF YATIS SOLA yatistir. Yol da sola kivrilmali, yani kx(z)
    negatif olmali. Ilk surumde kappa'nin isareti pozitifti: motor sola
    yatarken yol SAGA doniyordu - motosiklet virajin DISINA yatiyordu.
    Bir motosiklet dersinde bu, icerikten daha yuksek sesle okunur."""
    yat = tep_yatis(t)
    v = max(4.0, TEPKI_NOKTA[tep_evre(t)[0]][3] / 3.6)
    return -math.tan(math.radians(yat)) * 9.81 / (v * v)


def tep_fren_orani(t):
    """0-1 catal cokmesi. 'gorundu'nun sonunda el frene gidiyor, 'yarisi'
    boyunca basili; durduktan sonra kuvvet aziciyor ama catal cokuk
    kaliyor (duran motosiklette fren hala tutuluyor)."""
    ad, bas = tep_evre(t)
    son = tep_faz_sonu(bas)
    if ad == "yarisi":
        tau = tep_tau(t)
        return 0.9 if tau < TEP_FREN_SURE - 1e-6 else 0.55
    if ad == "cetvel":
        return 0.45          # kenara suzuluyor, fren tutuluyor
    return 0.0


def tep_isaret_z(t):
    """'gorundu': 1 saniye sonra bulunacagin noktanin ONUMUZDEKI mesafesi.

    Dunyada SABIT bir cubuk; biz ona yaklasiyoruz. Ders 29'da faz basina
    sabit tutulan bir sinir, videonun %29'unu donmus tek kareye
    cevirmisti; burada mesafe t'nin surekli fonksiyonu."""
    ad, bas = tep_evre(t)
    if ad != "gorundu":
        return None
    _, yol = tep_kronometre(t)
    return tep_mesafe(50)[0] - yol


def _tep_bariyer(s, yan, z0, z1, kx):
    """Sag omuzda oto korkulugu: 'hiz' ve 'kural' fazlarini sehir ici
    fazlardan ayiran yol tipi isareti. 90 ve 70 km/h sehirler arasi
    hizdir; ayni yolda anlatmak hem yanlis hem de ayni kare olurdu."""
    # Korkuluk ONCE tek bir yuzey (dusey dortgen) olarak cizilmisti: kadrajda
    # yalniz direkler gorunuyordu, kusak yoktu - yuzeyin normali kameraya
    # donuk olmadigi icin. Kutu iki yuzlu, her acidan gorunur.
    z = z0
    while z < z1:
        # Adim 2,4 m iken virajda kusak merdiven gibi kiriliyordu (her
        # kutu kendi orta noktasinin kx'inde, uclar birlesmiyor). 1,1 m.
        z2 = min(z + 1.1, z1)
        xo = yan * 4.9 + kx((z + z2) / 2.0)
        s.kutu([xo, 0.68, (z + z2) / 2.0], [0.09, 0.30, z2 - z],
               (184, 188, 192))
        if int(round(z / 1.1)) % 2 == 0:
            s.kutu([xo, 0.26, z], [0.07, 0.52, 0.09], (116, 120, 124))
        z = z2


def _tep_ekran_y(z, x=None):
    """Yoldaki z metresinin ekran y'si (yoksa None). Kamera sabit oldugu
    icin kare basina yeniden kurulmasi ucuz."""
    k = Kamera([TEP_X, TEP_H, -TEP_D], [TEP_X, 0.0, TEP_HZ], G, Y, fov=TEP_FOV)
    kn = k.kameraya(np.array([[TEP_X if x is None else x, 0.05, z]]))
    if kn[0, 2] <= 0.4:
        return None
    return float(k.ekrana(kn)[0][1])


def kare_tepki3b(t):
    """Takip kamerasi: tehlike gorundu, saniye isliyor, sen henuz yoksun."""
    anahtar, faz_bas = tep_evre(t)
    etiket, aciklama, gosterge, hiz_kmh, _, bariyer = TEPKI_NOKTA[anahtar]
    aciklama = aciklama if aciklama is not None else _tep_aciklama(anahtar)
    araba_z = tep_araba_z(t)
    def _sy(x, n=1):
        """Turkce ondalik: 13.9 -> "13,9". Yalniz SAYIYA uygulaniyor ki
        cumle sonundaki nokta virgule donmesin (ders 29'da donmustu)."""
        return f"{x:.{n}f}".replace(".", ",")

    fren = tep_fren_orani(t)
    yatis = tep_yatis(t)
    kap = tep_egrilik(t)
    yol = tep_yol(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # SAF: hicbir global birikmiyor, her sey t'den turuyor.
    kay = yol % 8.0
    tek_aci = (yol / adv_motor.ON_R) % (2 * math.pi)
    # Karsi seritte gelen arac 16 m/s yaklasiyor; 176 metrede bir yeniden
    # giriyor. Yalnizca 'esik' fazinda var.
    karsi_z = 150.0 - ((yol + 16.0 * t) % 176.0)

    def kx(z):
        """Virajin z metre ileride yolun eksenini kac metre kaydirdigi."""
        return 0.0 if z <= 0 else kap * z * z / 2.0

    # --- zemin -------------------------------------------------------------
    # Kamera z=-17'de. Zemin ONUNDEN baslamali: poligonun bir kosesi
    # kameranin arkasinda kalirsa projeksiyon tersine donup ekrani sariyor
    # (ders 29'da olculdu, cakilin uzerini boyuyordu).
    z = -16.2
    while z < 600:
        z2 = z + (4.0 if z < 60 else (18.0 if z < 160 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2 + kx(z), 0.01, z], [4.2 + kx(z), 0.01, z],
                 [4.2 + kx(z2), 0.01, z2], [-4.2 + kx(z2), 0.01, z2]],
                asfalt, katman=1)
        z = z2
    for yan in (-1, 1):                                  # kenar cizgileri
        zz = -16.2
        while zz < 260:
            z2 = zz + 6.0
            s.yuzey([[yan * 4.0 + kx(zz), 0.02, zz],
                     [yan * 3.84 + kx(zz), 0.02, zz],
                     [yan * 3.84 + kx(z2), 0.02, z2],
                     [yan * 4.0 + kx(z2), 0.02, z2]],
                    (206, 206, 200), katman=2)
            zz = z2
    for i in range(-3, 44):                              # orta kesikli cizgi
        zc = i * 8.0 - kay
        if zc < -16.2:
            continue
        s.yuzey([[-0.11 + kx(zc), 0.02, zc], [0.11 + kx(zc), 0.02, zc],
                 [0.11 + kx(zc + 3.6), 0.02, zc + 3.6],
                 [-0.11 + kx(zc + 3.6), 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)
    if bariyer:
        _tep_bariyer(s, 1, -16.0, 150.0, kx)
    for i in range(-2, 22):                              # kenar agaclari
        za = i * 26.0 - (yol % 26.0)
        if za < -14.0:
            continue
        _agac(s, -11.5 + kx(za), za, 5.4, (62, 50, 40), (52, 78, 48))
        if not bariyer:
            _agac(s, 12.2 + kx(za + 13.0), za + 13.0, 4.8,
                  (62, 50, 40), (58, 84, 52))

    # --- 1 saniye sonra bulunacagin nokta -----------------------------------
    # Cubuk PANELIN ARKASINA dustugu surece cizilmiyor: panel yari saydam
    # oldugu icin oradan "camur rengi bant" olarak siziyor, render hatasi
    # gibi duruyordu (kadraj denetimi). Gorunur bantta (y>880) beliriyor.
    # Ayrica kamera x=2'de oldugu icin yoldan simetrik kesiliyor, yoksa
    # "soldan giren sari serit" gibi duruyordu; ve golgenin (y=0,004)
    # ustune binmemesi icin yukseklik 0,05.
    isz = tep_isaret_z(t)
    isaret_y = None
    if isz is not None and isz > -1.2:
        kn = kamera_on = None
        isaret_y = _tep_ekran_y(isz)
        if isaret_y is not None and isaret_y > 876:
            s.yuzey([[TEP_X - 4.2, 0.05, isz], [TEP_X + 4.2, 0.05, isz],
                     [TEP_X + 4.2, 0.05, isz + 0.55],
                     [TEP_X - 4.2, 0.05, isz + 0.55]],
                    (236, 198, 70), isiksiz=True, katman=2)
        else:
            isaret_y = None

    # --- araclar ------------------------------------------------------------
    if araba_z > 0.1:
        _araba(s, FREN_SERIT + kx(araba_z), araba_z + TEP_ILERI,
               renk=(150, 62, 58), yon=1)
    # Karsi seritteki arac ONCE yola bagliydi ve 8 saniyelik fazin ancak
    # 1,5 saniyesinde okunuyordu, ornek karede hic yoktu. Artik faza
    # bagli tek gecis: fazin ortasinda yanimizdan geciyor.
    if anahtar == "esik":
        karsi_z = 128.0 - (t - faz_bas) * 17.0
        if -4.0 < karsi_z < 150.0:
            _araba(s, -FREN_SERIT + kx(max(0.0, karsi_z)), karsi_z,
                   renk=(72, 86, 112), yon=-1)

    # --- motosiklet ---------------------------------------------------------
    # 'cetvel' fazinda yavasca kenara suzuluyor: olcum yolda yapilmaz.
    bx = FREN_SERIT
    if anahtar == "cetvel":
        # Kayma 4,5 saniyede bitince kalan 4,5 saniye neredeyse donuk
        # kaliyordu; artik fazin tamamina yayiliyor.
        p = yumusak(max(0.0, min(1.0, (t - faz_bas)
                                 / max(0.1, tep_faz_sonu(faz_bas) - faz_bas))))
        bx = FREN_SERIT + (TEP_CETVEL_X - FREN_SERIT) * p
    model, _, _ = motosiklet(fren, tek_aci, 0.0)
    _yolcu(model)
    # genis 0,52 -> 0,90: isik yonu golgeyi 0,28 m sola kaydiriyor, dar
    # elips siluetin disina cikip temas yamasini aciktA birakiyordu.
    golge(s, bx, TEP_ILERI, zemin=asfalt, aci=0.0, genis=0.90)
    R = donus([0, 0, 1], math.radians(yatis))
    R = donus([1, 0, 0], -0.030 * fren) @ R
    s.ekle(model, R=R, t=[bx, 0.0, TEP_ILERI])

    kamera = Kamera([TEP_X, TEP_H, -TEP_D], [TEP_X, 0.0, TEP_HZ], G, Y,
                    fov=TEP_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # HIZ ROZETI. Panelden ONCE ve sari cubugun etiketinden once ciziliyor:
    # rozet en sonda iken cubuk motorun hizasina geldiginde "BURADASIN"
    # yazisinin ustunu kapatiyordu.
    # HIZ ROZETI ayrinti. Fazlarin hizi 50 / 50 / 90 / 50,4 / ~0 / 70 km/h ama
    # kareler bunu soylemiyordu: panelde "90 km/h" satiri vurguluyken 3B
    # 50'lik kareyle ayniydi (kadraj denetimi, merkez seritte fark %5,7).
    rozet = ("KENARA ÇEKİLİYOR" if anahtar == "cetvel"
             else _sy(hiz_kmh, 0 if float(hiz_kmh).is_integer() else 1)
             + " km/h")
    fo = s2.font(28)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1206, 54 + rw + 36, 1258], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (72, 1210), rozet, 28, KREM)

    # Stop lambasi 2B: kutu olarak eklenince Lambert'ten sonuk cikiyordu.
    if fren > 0.05:
        kn = kamera.kameraya(np.array([[bx, 0.82, TEP_ILERI - 1.02]]))
        if kn[0, 2] > 0.3:
            sx, sy = kamera.ekrana(kn)[0]
            r = 12 + 5 * fren
            d.ellipse([sx - r * 2.6, sy - r * 1.6, sx + r * 2.6, sy + r * 1.6],
                      fill=(246, 64, 48, 70))
            d.ellipse([sx - r * 1.7, sy - r, sx + r * 1.7, sy + r],
                      fill=(246, 64, 48, 236))

    # 'cetvel' fazinda sag sinyal: kenara cekilirken yanar. Hem dogru
    # surus davranisi hem de karenin donmasini engelleyen hareket.
    if anahtar == "cetvel" and (t * 1.3) % 1.0 < 0.5:
        kn = kamera.kameraya(np.array([[bx + 0.30, 0.86, TEP_ILERI - 0.98]]))
        if kn[0, 2] > 0.3:
            sx, sy = kamera.ekrana(kn)[0]
            d.ellipse([sx - 15, sy - 10, sx + 15, sy + 10],
                      fill=(255, 176, 48, 245))

    # Isaret etiketi. Ilk surumde cipa karsi seritteydi (-2,2) ve
    # projeksiyonu kadraj disina cikinca kelepce onu her karede sol kenara
    # yapistiriyordu: yazi neyi gosterdigini soylemiyordu. Artik cipa
    # motorun SOLUNDA, kelepce yok, ve cubuk motora vardiginda yazi
    # degisiyor - fazin can alici ani artik yazisiz degil.
    # Dunya cipasi denendi ve calismadi: cubuk yaklastikca yolun sol ucu
    # kadrajin cok disina kayiyor (t=9'da etiket x=-5, t=11,9'da -91), yani
    # etiket cizilemiyordu. Cubuk ekranin ENINI bastan sona kestigi icin
    # etiketin dogru yeri sabit: cubugun SOL UCU, cubugun KENDI y'sinde.
    # Boylece hem yapisik duruyor hem motorun (x 457-623) soluna sigiyor.
    if isaret_y is not None and isz is not None and isaret_y < 1286:
        yazi_m = "BURADASIN" if isz < 0.9 else "1 SANİYE SONRA BURADASIN"
        fo = s2.font(26)
        tw = d.textlength(yazi_m, font=fo)
        # Rozet cubukla birlikte asagi iniyor (t=7,5'te y=849, t=11,9'da
        # y=1216) ve en altta sol alttaki "50 km/h" rozetine biniyordu:
        # x 54-216, y 1206-1258. Tasma taramasi 127x18 px ortusme buldu.
        # ONCE GORUNMUYORDU, cunku tarama bu sahneyi tek fazda koşuyordu -
        # evre oneki "tep", ayarlayici "tepki_faz_ayarla", tutmuyordu.
        #
        # Etiketi o anda SAKLAMAK yanlis olurdu: cubugun motora vardigi an
        # fazin can alici ani ve yazi tam orada "BURADASIN"a donuyor.
        # Onun yerine catisma yuksekligine inince saga, rozetin yanina
        # kayiyor. Uzun metin ("1 SANIYE SONRA...") bu yukseklige hic
        # inmiyor (en alt y=1121), yani saga kayan hep kisa metin;
        # 232 + 140 + 24 = 396, motosikletin soluna (x 457) siginiyor.
        ex = 232 if isaret_y > 1180 else 16
        d.rounded_rectangle([ex, isaret_y - 42, ex + tw + 24, isaret_y - 2],
                            8, fill=(0, 0, 0, 206))
        s2.yazi(d, (ex + 12, isaret_y - 39), yazi_m, 26, (236, 198, 70))

    # O10: duran aracin stop lambalari. _araba stop seridini govdeyle
    # neredeyse ayni kirmiziya boyuyor, "duran arac" oldugunu soyleyen tek
    # isaret sonuk kaliyordu.
    if araba_z > 0.1:
        kn = kamera.kameraya(np.array([
            [FREN_SERIT + kx(araba_z) - 0.62, 0.80, araba_z + TEP_ILERI - 2.3],
            [FREN_SERIT + kx(araba_z) + 0.62, 0.80, araba_z + TEP_ILERI - 2.3]]))
        for i in range(2):
            if kn[i, 2] <= 0.4:
                continue
            lx, ly = kamera.ekrana(kn[i:i + 1])[0]
            if not (300 < ly < 1290):
                continue
            r = max(5.0, 150.0 / max(3.0, kn[i, 2]))
            d.ellipse([lx - r * 1.5, ly - r * 0.8, lx + r * 1.5,
                       ly + r * 0.8], fill=(252, 70, 52, 240))
            # Dortlu flasor: duran aracin duruyor oldugunu soyleyen isaret
            # ve kare basina piksel degistiren tek sey (donuk kare).
            if (t * 1.4) % 1.0 < 0.5:
                d.ellipse([lx - r * 0.9, ly - r * 0.5, lx + r * 0.9,
                           ly + r * 0.5], fill=(255, 196, 64, 250))

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = (KIRMIZI if anahtar in ("gorundu", "yarisi") else
                (TURUNCU if anahtar in ("hiz", "esik") else YESIL))
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    px, py, pw, ph = 62, 462, G - 124, 384
    # Dolgu 212 -> 238. Yari saydam panelde arkadaki yol cizgileri
    # rakamlarin arasindan hayalet gibi geciyordu (kadraj denetimi:
    # yazisiz panel pikselleri 20-89 arasi dalgalaniyor). Tablo okunacaksa
    # arkasi sakin olmali.
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    # Varsayim satiri 24 puntoda. Ders 29'da uzun hali panelin kenarligina
    # biniyordu (928 px / 908 ic genislik); bu satir olculdu: 692 px.
    varsayim = (f"varsayım: tepki {TEPKI_T:.1f} sn · fren {TEPKI_A:.0f} m/s² "
                f"(ölçülmedi)".replace(".", ","))
    s2.yazi(d, (px + 24, py + 12), varsayim, 24, (142, 150, 160))
    ic = px + 28
    genis = pw - 56

    if gosterge == "kronometre":
        sn, yol = tep_kronometre(t)
        s2.yazi(d, (ic, py + 52), "GEÇEN SÜRE", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 84), _sy(sn, 2) + " sn", 86,
                KIRMIZI if sn > 0.45 else TURUNCU)
        s2.yazi(d, (ic + 470, py + 52), "FRENE DOKUNMADIN", 24,
                (150, 155, 162))
        s2.yazi(d, (ic + 470, py + 84), _sy(yol) + " m", 86, KREM)
        d.rounded_rectangle([ic, py + 192, ic + genis, py + 226], 8,
                            fill=(40, 46, 54, 240))
        d.rounded_rectangle([ic, py + 192,
                             ic + genis * max(0.005, sn / TEPKI_T),
                             py + 226], 8, fill=KIRMIZI)
        s2.yazi(d, (ic, py + 238),
                "50 km/h saniyede " + _sy(tep_mesafe(50)[0])
                + " metre. Bu çubuk dolarken", 24, (176, 182, 190))
        s2.yazi(d, (ic, py + 270),
                "motosiklet hiçbir şey yapmadı: hız aynı, yol gidiyor.", 24,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 312),
                "AĞIR ÇEKİM — gerçeği " + _sy(TEPKI_T) + " saniye", 24,
                (236, 198, 70))

    elif gosterge == "cubuk":
        tp, fr = tep_mesafe(50)
        s2.yazi(d, (ic, py + 50), "50 KM/H · ÇUBUKLAR GERÇEK ÖLÇEKLİ", 24,
                (150, 155, 162))
        # Olcek TOPLAMA gore hesaplaniyordu; iki cubuk ayni x'ten ciktigi
        # icin panelin %44'u bos kaliyor, dersin en guclu gorseli yarim
        # boyda duruyordu. Artik olcek UZUN cubuga gore.
        olcek = (genis - 190) / max(tp, fr)
        for i, (ad, uz, renk) in enumerate(
                (("TEPKİ", tp, (170, 176, 184)), ("FREN", fr, TURUNCU))):
            yy = py + 84 + i * 62
            s2.yazi(d, (ic, yy + 2), ad, 28, renk)
            d.rounded_rectangle([ic + 130, yy, ic + 130 + uz * olcek,
                                 yy + 42], 8, fill=renk)
            s2.yazi(d, (ic + 146, yy + 5), _sy(uz) + " m", 28, (16, 20, 26))
        yy = py + 212
        d.line([ic + 130, yy, ic + 130 + max(tp, fr) * olcek, yy],
               fill=(120, 128, 138), width=3)
        s2.yazi(d, (ic, yy + 12), "TOPLAM", 28, KREM)
        # "TOPLAM" 28 puntoda x 90-221 tutuyordu, ikinci yazi 220'den
        # basliyordu: "TOPLAM27,7 m" diye tek kelime okunuyordu.
        s2.yazi(d, (ic + 210, yy + 12), _sy(tp + fr) + " m", 28, KREM)
        # KAHRAMAN SAYI. Dersin mansedi 28 puntoda bir satirin icinde
        # kayboluyordu; 1/3 kucultmede goz nereye bakacagini bilmiyordu.
        s2.yazi(d, (ic, yy + 56), "%" + f"{100 * tep_pay(50):.0f}" + "'si",
                64, KIRMIZI)
        s2.yazi(d, (ic + 268, yy + 74), "TEPKİ — frene basmadan", 28, KREM)
        s2.yazi(d, (ic, yy + 136),
                "İki çubuk aynı uzunlukta. Kısaltılacak yer fren değil.",
                24, (176, 182, 190))

    elif gosterge == "tablo":
        kol = (0, 108, 226, 344, 486)
        for xo, bas_m in zip(kol, ("km/h", "tepki", "fren", "toplam", "pay")):
            s2.yazi(d, (ic + xo, py + 48), bas_m, 24, (150, 155, 162))
        en_uzun = sum(tep_mesafe(max(TEPKI_HIZLAR)))
        bar_x, bar_g = ic + 588, genis - 588
        for i, kmh in enumerate(TEPKI_HIZLAR):
            tp, fr = tep_mesafe(kmh)
            yy = py + 82 + i * 42
            onemli = kmh in (50, 90)
            if onemli:
                # Krem/gri punto farki 1/3 kucultmede kayboluyordu.
                d.rounded_rectangle([ic - 10, yy - 4, ic + genis + 6, yy + 34],
                                    6, fill=(38, 46, 56, 235))
            vurgu = KREM if onemli else (184, 190, 198)
            for xo, m in zip(kol, (f"{kmh}", _sy(tp), _sy(fr), _sy(tp + fr),
                                   f"%{100 * tp / (tp + fr):.0f}")):
                s2.yazi(d, (ic + xo, yy), m, 26, vurgu)
            o = bar_g / en_uzun
            d.rectangle([bar_x, yy + 5, bar_x + tp * o, yy + 25],
                        fill=(170, 176, 184))
            d.rectangle([bar_x + tp * o, yy + 5, bar_x + (tp + fr) * o,
                         yy + 25], fill=TURUNCU)
        t0 = tep_mesafe(min(TEPKI_HIZLAR))[0]
        t1 = tep_mesafe(max(TEPKI_HIZLAR))[0]
        s2.yazi(d, (ic, py + 294), _sy(t0) + " → " + _sy(t1) + " m", 52,
                (236, 198, 70))
        s2.yazi(d, (ic + 396, py + 312),
                "payın erir, METREN " + _sy(t1 / t0) + " kat büyür", 26,
                (236, 198, 70))

    elif gosterge == "esik":
        e1, e2 = tep_esik1(), tep_esik2()
        tp50, fr50 = tep_mesafe(50)
        kutular = (
            ("EŞİK 1 — tepki mesafesi = fren mesafesi", _sy(e1) + " km/h",
             TURUNCU, 164,
             ("v = 2aT. Altında tepki ağır basar, üstünde fren.",
              "Sonsuz iyi fren kapatamaz: " + _sy(tp50, 2) + " m > "
              + _sy(fr50, 2) + " m tepkisiz durma."),
             "Şehir hızlarının çoğu altında."),
            ("EŞİK 2 — hangi iyileştirme daha çok metre getirir",
             _sy(e2) + " km/h", YESIL, 146,
             ("0,3 sn hızlı tepki mi, dörtte bir kısa fren mi?",),
             "Altında tepki, üstünde fren."),
        )
        yy = py + 46
        for bas_m, deger, renk, yuk, altlar, sag in kutular:
            d.rounded_rectangle([ic - 10, yy - 6, ic + genis + 10, yy + yuk],
                                12, fill=(26, 32, 40, 215))
            s2.yazi(d, (ic + 4, yy), bas_m, 24, (150, 155, 162))
            s2.yazi(d, (ic + 4, yy + 30), deger, 52, renk)
            for j, alt in enumerate(altlar):
                s2.yazi(d, (ic + 4, yy + 96 + j * 32), alt, 24,
                        (178, 184, 192))
            s2.yazi(d, (ic + 400, yy + 44), sag, 24, (178, 184, 192))
            yy += yuk + 10

    elif gosterge == "cetvel":
        s2.yazi(d, (ic, py + 48), "CETVEL TESTİ    t = √(2d/g)", 24,
                (150, 155, 162))
        for i, cm in enumerate(TEPKI_CETVEL):
            xx = ic + (i % 3) * 302
            yy = py + 82 + (i // 3) * 46
            s2.yazi(d, (xx, yy), f"{cm} cm", 26, (184, 190, 198))
            s2.yazi(d, (xx + 110, yy), _sy(tep_cetvel(cm), 2) + " sn", 26,
                    KREM)
        s2.yazi(d, (ic, py + 178), _sy(tep_cetvel(20), 2) + " sn", 52, YESIL)
        s2.yazi(d, (ic + 234, py + 192), "→", 40, (150, 155, 162))
        s2.yazi(d, (ic + 286, py + 178), _sy(TEPKI_T, 2) + " sn", 52, KIRMIZI)
        s2.yazi(d, (ic + 504, py + 180), "ölçtüğün taban", 24, (178, 184, 192))
        s2.yazi(d, (ic + 504, py + 210), "→ varsaydığım", 24,
                (178, 184, 192))
        s2.yazi(d, (ic, py + 252),
                "Cetveli biri haber vermeden bıraksın, kaç santim geçtiğine",
                24, (178, 184, 192))
        s2.yazi(d, (ic, py + 284),
                "bak. AMA BU TABAN: elin hazır, uyaran belli, karar yok.",
                24, (178, 184, 192))
        s2.yazi(d, (ic, py + 322),
                "Aradaki " + _sy(TEPKI_T - tep_cetvel(20), 1)
                + " saniye 50 km/h'te "
                + _sy((TEPKI_T - tep_cetvel(20)) * 50 / 3.6) + " metre.", 24,
                (236, 198, 70))

    elif gosterge == "kural":
        tp50, fr50 = tep_mesafe(50)
        g50 = tep_esdeger(50 / 3.6 * 1.5 + (50 / 3.6) ** 2 / (2 * TEPKI_A)) * 3.6 - 50
        g90 = tep_esdeger(90 / 3.6 * 1.5 + (90 / 3.6) ** 2 / (2 * TEPKI_A)) * 3.6 - 90
        satirlar = (
            ("Durma mesafesinin bir parçası makine, bir parçası sen.", KREM),
            ("50 km/h'te tepki " + _sy(tp50) + " m — frenin tamamı kadar.",
             (184, 190, 198)),
            ("Yarım saniye geç: 50'de +" + _sy(g50) + ", 90'da +" + _sy(g90)
             + " km/h gibi.", (184, 190, 198)),
            ("Tavanı " + _sy(tep_gecikme_tavan()) + " km/h — yol hızlarında "
             + _sy(g50, 0) + "-" + _sy(g90 + 0.5, 0) + " arası.",
             (184, 190, 198)),
            ("Hız arttıkça payın yüzdesi erir, metresi büyür.",
             (184, 190, 198)),
            # "Kisaltabilecegin TEK parca" dersin kendi tablosuyla
            # celisiyordu: hiz iki terimi birden kisaltiyor. Donanimla
            # kisaltilamayan parca demek dogrusu.
            ("Donanımla kısaltamadığın parça: bakışının nerede olduğu.",
             (236, 198, 70)),
        )
        for i, (satir, renk) in enumerate(satirlar):
            yy = py + 52 + i * 52
            d.ellipse([ic, yy + 12, ic + 13, yy + 25], fill=renk)
            s2.yazi(d, (ic + 28, yy), satir, 26, renk)

    return im

# -----------------------------------------------------------------------------
# DERS 31 - EKIPMAN.  "Kaza bir an degil, bir suredir."
#
# NEDEN BU DERS: 30 dersin 30'u surus teknigi. Hicbiri ne giydigine
# degmiyor. cakisma.py dis listeyle de temiz cikti.
#
# DIS KAYNAK RAKAMI YOK. Tek varsayim ekranda yazili: ekipman ile asfalt
# arasindaki KINETIK surtunme katsayisi mu_k = 0,6. Gerisi turev:
#     yavaslama  a = mu_k * g
#     kayma yolu d = v^2 / (2a)        (ders 18, 29, 30 ile AYNI formul)
#     kayma suresi t = v / a           <- YENI OLAN SATIR
#
# "SERIDE ILK KEZ SURE" DEMIYORUZ - YANLIS OLURDU. Bagimsiz denetim
# yakaladi: ders 13 (v/2 metre / (v/3,6) = 1,8 saniye, hizdan bagimsiz)
# ve ders 15 (56/5,6 = 10,1 sn) zaten sure turetiyor. Dogrusu: seride
# ilk kez YAVASLAYAN bir olayin suresi olculuyor; 13 ve 15 sabit hizda
# calisiyordu.
#
# DERS 18'DEN FARKI. Ders 18 "mesafe hizin karesiyle buyur" diyor ve iki
# hizi bir NOKTADA karsilastiriyor. Bu ders olayin KENDI UZUNLUGUNU
# olcuyor ve iki olcegi yan yana koyuyor:
#     50 -> 90 km/h:  hiz x1,80 · MESAFE x3,24 · SURE x1,80
# Mesafe karesiyle, sure DOGRUDAN hizla. Serideki hicbir ders sureyi
# olcmemisti.
#
# MU'YE BAGIMLILIK DURUSTCE VERILIYOR. Mutlak sayilar varsayima bagli:
# 50 km/h'ten kayma mu 0,4'te 3,54 sn / 24,6 m, mu 0,8'de 1,77 sn / 12,3 m.
# Yani rakam degil BANT. Ama dersin omurgasi (x3,24 ve x1,80) mu'den
# BAGIMSIZ - oranlarda mu sadelesiyor. Panel ikisini de gosteriyor:
# bant fazinda alt ve ust sinir birlikte.
#
# DERS 29'A YANLIS ATIF YAPILMIYOR (bagimsiz denetim yakaladi). Ilk
# yazdigimda "ders 29'daki 'oranlar karkas payindan etkilenmez' ile ayni
# mantik" demistim; iki kere yanlisti. (1) O cumle ders 29'da degil,
# yukaridaki basinc sahnesinde (hicbir ders kullanmiyor). (2) Ders 29
# bunun TERSINI savunuyor: "her sey ayni oranla degisir demek kolay ve
# yanlis olurdu" - orada mutlak sayilar mu'nun FARKLI GUCLERIYLE
# olcekleniyor (tepki mu^0, hiz sqrt(mu), fren 1/mu). Burada sadelesen
# sey mutlak sayilar degil, YALNIZCA IKI HIZIN ORANI.
#
# KANCANIN SINIRI EKRANDA (bagimsiz denetim yakaladi). "Motosiklet
# senden once durur" iddiasi mu'ye bagli ve esik mu = 7,0/9,81 = 0,714,
# yani dersin KENDI ilan ettigi bandin (0,4-0,8) icinde isaret
# degistiriyor: mu 0,8'de motosiklet 13,78 m, sen 12,29 m. Ayrica 13,78
# ders 18'in DURMA mesafesi degil, yalniz FREN parcasi - ders 18'in tam
# modeli (1 sn tepki) 50 km/h'te 27,67 m der. Ikisi de 'cubuk' fazinda
# yazili; kanca saklanmiyor ama sinirsiz de sunulmuyor.
#
# NE SOYLENMIYOR:
#  - Hicbir malzeme iddiasi yok. "Kot su kadar saniye dayanir" demiyoruz;
#    kaynak olmadan soylenemez. Panelde yalnizca MANTIKSAL sonuc var:
#    uzerindeki sey bu surenin TAMAMI boyunca yerinde durmak zorunda.
#  - Takla yok. Sayilar DUZ KAYMA varsayiyor, yani en iyi hal. Ekranda
#    yazili.
#  - Kaza GORUNTUSU yok. 3B'de yalnizca yolun uzerinde olculmus bir
#    SERIT var; seride "cubuk yalan soylemez" kurali boyle korunuyor.
EKP_G = 9.81
EKP_MU = 0.6                      # VARSAYIM - ekranda yazili
EKP_MU_ALT, EKP_MU_UST = 0.4, 0.8  # bant fazinin alt/ust siniri
EKP_V1, EKP_V2 = 50.0, 90.0        # karsilastirilan iki hiz (km/h)
EKP_X, EKP_H, EKP_D = 2.0, 7.0, 17.0   # kamera - tepki sahnesiyle ayni kadraj
EKP_HZ, EKP_FOV = 6.0, 32.0
EKP_ILERI = 0.9                    # motosikletin z'si
EKP_SERIT = FREN_SERIT             # sag seritte; orta cizgide ASLA gitmez


def ekp_kayma(kmh, mu=EKP_MU):
    """(v m/s, kayma yolu m, kayma suresi sn). Duz kayma varsayimi."""
    v = kmh / 3.6
    a = mu * EKP_G
    return v, v * v / (2.0 * a), v / a


def ekp_oran():
    """(hiz, mesafe, sure) oranlari - EKP_V1'den EKP_V2'ye. mu'den bagimsiz."""
    v1, d1, t1 = ekp_kayma(EKP_V1)
    v2, d2, t2 = ekp_kayma(EKP_V2)
    return v2 / v1, d2 / d1, t2 / t1


def ekp_bant(kmh):
    """mu EKP_MU_ALT..EKP_MU_UST arasinda iken (sure, mesafe) sinirlari.
    Dusuk mu UZUN kayma demek, yani alt sinir UST mu'den geliyor."""
    _, d_uzun, t_uzun = ekp_kayma(kmh, EKP_MU_ALT)
    _, d_kisa, t_kisa = ekp_kayma(kmh, EKP_MU_UST)
    return (t_kisa, t_uzun), (d_kisa, d_uzun)


EKP_NOKTA = {
    # ad: (gosterge, hiz km/h, serit var mi, kac serit)
    "an":     ("kronometre", EKP_V1, False, 0),
    "sure":   ("cubuk",      EKP_V1, True,  1),
    "doksan": ("iki",        EKP_V2, True,  1),
    "oran":   ("tablo",      EKP_V2, True,  1),
    "bant":   ("bant",       EKP_V1, True,  2),
    "kural":  ("kural",      EKP_V1, False, 0),
}
EKP_SIRA = list(EKP_NOKTA)
EKP_FAZ = [(4.0, "an")]


def ekp_faz_ayarla(metin):
    """sahne_fazlari: "4:an, 12:sure, 20:doksan, 28:oran, 36:bant, 45:kural" """
    global EKP_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in EKP_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen ekipman noktasi '{ad}'")
        f.append((float(t_str), ad))
    EKP_FAZ = sorted(f)


def ekp_evre(t):
    ad, bas = EKP_FAZ[0][1], EKP_FAZ[0][0]
    for z, a in EKP_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def ekp_faz_sonu(bas):
    for z, _ in EKP_FAZ:
        if z > bas:
            return z
    return 1e9


def ekp_yol(t):
    """Gidilen yol (m). SAF: hicbir global birikmiyor, t'den turuyor.
    Her fazin kendi hizi var, yani kayma hizi fazdan faza DEGISIYOR -
    ders 30'da iki fazin birebir ayni kare uretmesi boyle yakalanmisti."""
    yol = 0.0
    onceki_t, onceki_v = 0.0, EKP_NOKTA[EKP_FAZ[0][1]][1] / 3.6
    for z, ad in EKP_FAZ:
        if t <= z:
            break
        yol += onceki_v * (z - onceki_t)
        onceki_t, onceki_v = z, EKP_NOKTA[ad][1] / 3.6
    return yol + onceki_v * max(0.0, t - onceki_t)


def _ekp_etiket(ad):
    """Etiketler model fonksiyonlarindan turuyor, sabit string DEGIL:
    mu'yu degistirirsen ekrandaki rakam da degisir, cunku ayni yerden
    geliyor. Ders 30'da bu kural konuldu."""
    def sy(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")
    if ad == "an":
        return "KAZA BİR AN DEĞİL"
    if ad == "sure":
        _, mesafe, sure = ekp_kayma(EKP_V1)
        return f"{EKP_V1:.0f} KM/H → {sy(sure)} SANİYE"
    if ad == "doksan":
        _, mesafe, sure = ekp_kayma(EKP_V2)
        return f"{EKP_V2:.0f} KM/H → {sy(sure)} SANİYE"
    if ad == "oran":
        _, do, to = ekp_oran()
        return f"MESAFE ×{sy(do, 2)} · SÜRE ×{sy(to, 2)}"
    if ad == "bant":
        (t1, t2), _ = ekp_bant(EKP_V1)
        return f"{sy(t1)}–{sy(t2)} SANİYE"
    return "O SÜRE BOYUNCA"


def _ekp_aciklama(ad):
    def sy(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")
    if ad == "an":
        return "bir süredir — ve süre boyunca yerdesin"
    if ad == "sure":
        _, mesafe, _ = ekp_kayma(EKP_V1)
        return f"{sy(mesafe)} metre kayma · düz kayma varsayımı"
    if ad == "doksan":
        _, mesafe, _ = ekp_kayma(EKP_V2)
        ho, do, _ = ekp_oran()
        return f"{sy(mesafe)} metre · hız ×{sy(ho, 2)}, mesafe ×{sy(do, 2)}"
    if ad == "oran":
        return "mesafe hızın karesiyle, süre doğrudan hızla"
    if ad == "bant":
        return f"μ {sy(EKP_MU_ALT)} ile {sy(EKP_MU_UST)} arası — rakam değil bant"
    return "üzerindekinin yerinde durması gereken süre"


def _ekp_serit(s, x0, x1, z0, z1, renk):
    """Asfaltin uzerine olculmus bir serit. Kameranin ARKASINDA kose
    birakmiyor: z0 kelepcelendi, yoksa projeksiyon tersine donup ekrani
    boyuyor (ders 29 ve 30'da olculdu)."""
    z0 = max(z0, -15.8)
    if z1 <= z0:
        return
    s.yuzey([[x0, 0.05, z0], [x1, 0.05, z0], [x1, 0.05, z1], [x0, 0.05, z1]],
            renk, isiksiz=True, katman=2)


def kare_ekipman3b(t):
    """Yolun uzerinde olculmus kayma seridi; kaza goruntusu YOK."""
    anahtar, faz_bas = ekp_evre(t)
    gosterge, hiz_kmh, serit_var, serit_sayi = EKP_NOKTA[anahtar]
    etiket = _ekp_etiket(anahtar)
    aciklama = _ekp_aciklama(anahtar)

    def _sy(x, n=1):
        """Turkce ondalik. Yalniz SAYIYA uygulaniyor ki cumle sonundaki
        nokta virgule donmesin (ders 29'da donmustu)."""
        return f"{x:.{n}f}".replace(".", ",")

    yol = ekp_yol(t)
    _, kay_m, kay_s = ekp_kayma(hiz_kmh)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    kay = yol % 8.0
    tek_aci = (yol / adv_motor.ON_R) % (2 * math.pi)

    # --- zemin --------------------------------------------------------------
    # Yol DUZ: bu derste viraj yok, yani kx(z) = 0. Zemin kameranin
    # ONUNDEN basliyor (z=-16,2); kosesi arkada kalan poligon ters yansir.
    z = -16.2
    while z < 600:
        z2 = z + (4.0 if z < 60 else (18.0 if z < 160 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -16.2
        while zz < 260:
            z2 = zz + 6.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.84, 0.02, zz],
                     [yan * 3.84, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (206, 206, 200), katman=2)
            zz = z2
    for i in range(-3, 44):
        zc = i * 8.0 - kay
        if zc < -16.2:
            continue
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)
    for i in range(-2, 22):
        za = i * 26.0 - (yol % 26.0)
        if za < -14.0:
            continue
        _agac(s, -11.5, za, 5.4, (62, 50, 40), (52, 78, 48))
        _agac(s, 12.2, za + 13.0, 4.8, (62, 50, 40), (58, 84, 52))

    # --- kayma seridi -------------------------------------------------------
    # ILK SURUM DUNYAYA BAGLIYDI: donem = kay_m + 26 ve
    # z0 = 150 - ((yol+150) % donem) ifadesi z0'i 107-150 METRE arasinda
    # tutuyordu, yani serit ufukta birkac piksellik bir benekti. Dersin
    # BUTUN 3B icerigi gorunmez haldeydi. Sayisal denetimler (donuk kare,
    # faz farki, tasma) bunu yakalamaz - KONTAK SAYFASI yakaladi. Donemi
    # duzeltince bu sefer serit fazin ucte ikisinde kadraj disinda kaldi.
    #
    # UCUNCU SURUM: serit MOTORUN ONUNDEN basliyor ve hep orada duruyor,
    # cunku soyledigi sey zaten "buradan su kadar kayarsin". Kareyi donmaktan
    # kurtaran sey serit degil, ICINDEN AKAN isaretler: her 10 metrede bir
    # cizik DUNYAYA bagli (m = 10 - yol % 10), yani serit dururken onlar
    # geriye akiyor. Bitis cubugu seridin nerede bittigini soyluyor.
    serit_bas = EKP_ILERI + 1.2
    if serit_var:
        if serit_sayi == 1:
            _ekp_serit(s, EKP_SERIT - 0.95, EKP_SERIT + 0.95,
                       serit_bas, serit_bas + kay_m, (196, 158, 48))
            _ekp_serit(s, EKP_SERIT - 1.35, EKP_SERIT + 1.35,
                       serit_bas + kay_m, serit_bas + kay_m + 0.5,
                       (236, 198, 70))
            m = 10.0 - (yol % 10.0)
            while m < kay_m:
                zm = serit_bas + m
                _ekp_serit(s, EKP_SERIT - 0.95, EKP_SERIT + 0.95,
                           zm, zm + 0.25, (108, 86, 22))
                m += 10.0
        else:
            # BANT fazi: iki serit AYNI seritte, yan yana, ikisi de motorun
            # onunden basliyor. Karsi serite hicbir sey konmuyor.
            (_, _), (d_kisa, d_uzun) = ekp_bant(hiz_kmh)
            _ekp_serit(s, EKP_SERIT + 0.10, EKP_SERIT + 1.00,
                       serit_bas, serit_bas + d_uzun, (206, 132, 52))
            _ekp_serit(s, EKP_SERIT - 1.00, EKP_SERIT - 0.10,
                       serit_bas, serit_bas + d_kisa, (196, 158, 48))
            for uz, x0, x1 in ((d_uzun, EKP_SERIT + 0.05, EKP_SERIT + 1.05),
                               (d_kisa, EKP_SERIT - 1.05, EKP_SERIT - 0.05)):
                _ekp_serit(s, x0, x1, serit_bas + uz,
                           serit_bas + uz + 0.5, (236, 198, 70))
            m = 10.0 - (yol % 10.0)
            while m < d_uzun:
                zm = serit_bas + m
                _ekp_serit(s, EKP_SERIT + 0.10, EKP_SERIT + 1.00,
                           zm, zm + 0.25, (108, 86, 22))
                if m < d_kisa:
                    _ekp_serit(s, EKP_SERIT - 1.00, EKP_SERIT - 0.10,
                               zm, zm + 0.25, (108, 86, 22))
                m += 10.0

    # --- motosiklet ---------------------------------------------------------
    # 'kural' fazinda hafifce serit ortasina yerlesiyor: anlatinin sakin
    # oldugu yerde kadraj da sakinliyor. Sag seritten CIKMIYOR.
    bx = EKP_SERIT
    if anahtar == "kural":
        p = yumusak(max(0.0, min(1.0, (t - faz_bas)
                                 / max(0.1, ekp_faz_sonu(faz_bas) - faz_bas))))
        bx = EKP_SERIT + 0.35 * p
    model, _, _ = motosiklet(0.0, tek_aci, 0.0)
    _yolcu(model)
    golge(s, bx, EKP_ILERI, zemin=asfalt, aci=0.0, genis=0.90)
    s.ekle(model, t=[bx, 0.0, EKP_ILERI])

    kamera = Kamera([EKP_X, EKP_H, -EKP_D], [EKP_X, 0.0, EKP_HZ], G, Y,
                    fov=EKP_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # SERIT ETIKETI. Seridin BITISI panelin arkasina dusuyor (olculdu:
    # 16,4 m icin y=616, 53,1 m icin y=283; panelin alti 846). Yani serit
    # "su kadar metre" demiyor, yalnizca "olculmus bir yol" diyor -
    # uzunlugu panel CUBUKLARI soyluyor, cunku perspektif uzunluk hakkinda
    # yalan soyler. O yuzden serit ne oldugunu YAZIYLA soyluyor; etiket
    # seridin sol kenarina cipalanmis (x~397, motorun x 414-622 bandinin
    # solu) ve saga dayali, yani yaziyla serit yapisik duruyor.
    if serit_var:
        if serit_sayi == 1:
            etiketler = [(f"KAYMA {_sy(kay_m)} m", EKP_SERIT - 0.95, 2.0,
                          (236, 198, 70))]
        else:
            (_, _), (d_kisa, d_uzun) = ekp_bant(hiz_kmh)
            etiketler = [
                (f"μ {_sy(EKP_MU_UST)} → {_sy(d_kisa)} m",
                 EKP_SERIT - 1.00, 2.0, (236, 198, 70)),
                (f"μ {_sy(EKP_MU_ALT)} → {_sy(d_uzun)} m",
                 EKP_SERIT - 1.00, 2.0, (236, 150, 60))]
        for i, (metin, ex, ez, renk) in enumerate(etiketler):
            kn = kamera.kameraya(np.array([[ex, 0.06, serit_bas + ez]]))
            if kn[0, 2] <= 0.3:
                continue
            sx, sy = kamera.ekrana(kn)[0]
            sy += i * 46
            if not (880 < sy < 1240):
                continue
            fo = s2.font(26)
            tw = d.textlength(metin, font=fo)
            x1 = max(16.0, sx - 10)
            d.rounded_rectangle([x1 - tw - 24, sy - 20, x1, sy + 20], 8,
                                fill=(0, 0, 0, 206))
            s2.yazi(d, (x1 - tw - 12, sy - 17), metin, 26, renk)

    # HIZ ROZETI. Fazlarin hizi 50/50/90/90/50/50: 3B'de bunu soyleyen tek
    # sey kaydirma hizi, rozet onu yaziyla da soyluyor (ders 30'da panel
    # "90 km/h" derken 3B kare 50'lik kareyle ayniydi).
    rozet = f"{hiz_kmh:.0f} km/h"
    fo = s2.font(28)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1206, 54 + rw + 36, 1258], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (72, 1210), rozet, 28, KREM)

    # --- ust etiket ---------------------------------------------------------
    ust_renk = TURUNCU if anahtar in ("an", "bant") else KIRMIZI
    if anahtar == "kural":
        ust_renk = YESIL
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # --- panel --------------------------------------------------------------
    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    # "carpmada enerji kaybi yok" bagimsiz denetimin bulgusu: "50 km/h'ten
    # kayma" demek, yere degdigin andaki hizin tam 50 oldugunu varsaymak.
    # Dusus oncesi frenleme ve carpmanin kendisi sifir kabul ediliyor, yani
    # butun sayilar UST SINIR. Ekranda yazmiyordu, artik yaziyor.
    varsayim = (f"varsayım: μ {EKP_MU:.1f} (ölçülmedi) · düz kayma · "
                f"çarpmada kayıp yok".replace(".", ","))
    s2.yazi(d, (px + 24, py + 12), varsayim, 24, (142, 150, 160))
    ic = px + 28
    genis = pw - 56

    if gosterge == "kronometre":
        # Kronometre kayma SURESINI isliyor: faz boyunca bir kez doluyor.
        sure = kay_s
        gecen = min(sure, max(0.0, (t - faz_bas) * 0.42))     # agir cekim
        v = hiz_kmh / 3.6
        a = EKP_MU * EKP_G
        gidilen = max(0.0, v * gecen - a * gecen * gecen / 2.0)
        s2.yazi(d, (ic, py + 52), "KAYMA SÜRESİ", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 84), _sy(gecen, 2) + " sn", 86,
                KIRMIZI if gecen > sure * 0.45 else TURUNCU)
        s2.yazi(d, (ic + 470, py + 52), "KAYDIĞIN YOL", 24, (150, 155, 162))
        s2.yazi(d, (ic + 470, py + 84), _sy(gidilen) + " m", 86, KREM)
        d.rounded_rectangle([ic, py + 192, ic + genis, py + 226], 8,
                            fill=(40, 46, 54, 240))
        d.rounded_rectangle([ic, py + 192,
                             ic + genis * max(0.005, gecen / sure),
                             py + 226], 8, fill=KIRMIZI)
        s2.yazi(d, (ic, py + 238),
                f"{EKP_V1:.0f} km/h'ten kayma {_sy(sure, 2)} saniye sürüyor."
                " Bu çubuk", 24, (176, 182, 190))
        s2.yazi(d, (ic, py + 270),
                "dolarken üzerindeki her şey yerinde durmak zorunda.", 24,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 312), "AĞIR ÇEKİM — gerçeği "
                + _sy(sure, 2) + " saniye", 24, (236, 198, 70))

    elif gosterge == "cubuk":
        # DERSIN KANCASI: ayni hizdan motosiklet SENDEN ONCE duruyor.
        # Lastigin asfalta tutusu (ders 18: 7 m/s2) kumasinkinden yuksek.
        _, kayma, _ = ekp_kayma(EKP_V1)
        v = EKP_V1 / 3.6
        fren = v * v / (2.0 * DURMA_IVME)
        s2.yazi(d, (ic, py + 50),
                f"{EKP_V1:.0f} KM/H · ÇUBUKLAR GERÇEK ÖLÇEKLİ", 24,
                (150, 155, 162))
        olcek = (genis - 320) / max(fren, kayma)
        for i, (ad, uz, renk) in enumerate(
                (("MOTOSİKLET FRENLE", fren, (170, 176, 184)),
                 ("SEN KAYARAK", kayma, TURUNCU))):
            yy = py + 84 + i * 62
            s2.yazi(d, (ic, yy + 2), ad, 24, renk)
            d.rounded_rectangle([ic + 300, yy, ic + 300 + uz * olcek,
                                 yy + 42], 8, fill=renk)
            s2.yazi(d, (ic + 316, yy + 5), _sy(uz) + " m", 28, (16, 20, 26))
        # KANCA SINIRLARIYLA BIRLIKTE. Bagimsiz denetim iki seyi yakaladi:
        # (1) 13,78 ders 18'in DURMA mesafesi degil, yalniz FREN parcasi -
        # tam modeli (1 sn tepki) 27,67 m. (2) Karsilastirma mu'ye bagli ve
        # esik dersin KENDI bandinin icinde: mu > 7,0/9,81 = 0,714 olursa
        # motosiklet senden SONRA duruyor. Ikisi de ekranda.
        esik = DURMA_IVME / EKP_G
        s2.yazi(d, (ic, py + 216),
                f"Fren mesafesi TEPKİ HARİÇ. Ders 18'in tam modeli "
                f"{_sy(EKP_V1 / 3.6 * 1.0 + fren)} m der.", 24,
                (142, 150, 160))
        s2.yazi(d, (ic, py + 252),
                f"μ {_sy(EKP_MU)} ile sen {_sy(kayma - fren)} metre daha "
                "uzun gidiyorsun. Ama bu", 24, (176, 182, 190))
        s2.yazi(d, (ic, py + 284),
                f"karşılaştırma μ {_sy(esik, 2)}'te ters dönüyor: "
                f"μ {_sy(EKP_MU_UST)} olsa o senden", 24, (176, 182, 190))
        s2.yazi(d, (ic, py + 316),
                "sonra dururdu. İki sayı aynı mertebede — kesin olan bu.",
                24, (236, 198, 70))

    elif gosterge == "iki":
        _, d1, t1 = ekp_kayma(EKP_V1)
        _, d2, t2 = ekp_kayma(EKP_V2)
        s2.yazi(d, (ic, py + 50), "AYNI ÖLÇEK · İKİ HIZ", 24, (150, 155, 162))
        olcek = (genis - 300) / d2
        for i, (ad, uz, sn, renk) in enumerate(
                ((f"{EKP_V1:.0f} km/h", d1, t1, (170, 176, 184)),
                 (f"{EKP_V2:.0f} km/h", d2, t2, KIRMIZI))):
            yy = py + 84 + i * 62
            s2.yazi(d, (ic, yy + 2), ad, 28, renk)
            cubuk_sag = ic + 250 + uz * olcek
            d.rounded_rectangle([ic + 250, yy, cubuk_sag, yy + 42], 8,
                                fill=renk)
            metin = _sy(uz) + " m · " + _sy(sn) + " sn"
            tw = d.textlength(metin, font=s2.font(28))
            if ic + 266 + tw + 10 <= cubuk_sag:
                s2.yazi(d, (ic + 266, yy + 5), metin, 28, (16, 20, 26))
            else:
                s2.yazi(d, (cubuk_sag + 14, yy + 5), metin, 28, renk)
        _, do, to = ekp_oran()
        s2.yazi(d, (ic, py + 216),
                f"Hız {_sy(EKP_V2 / EKP_V1, 2)} kat. Mesafe {_sy(do, 2)} kat, "
                f"süre {_sy(to, 2)} kat.", 24, (176, 182, 190))
        # "buyuyen asil sey sure" diyordu; bir satir yukarida mesafenin
        # x3,24, surenin x1,80 buyudugu yaziyor. Daha cok buyuyen sey
        # MESAFE - cumle kendi sayisini curutuyordu (bagimsiz denetim).
        s2.yazi(d, (ic, py + 248),
                "Mesafe daha hızlı büyüyor. Ama ekipmanın sınavı süre.",
                24, (176, 182, 190))
        s2.yazi(d, (ic, py + 292),
                f"{EKP_V2:.0f} km/h'te {_sy(t2)} saniye yerde kalıyorsun.",
                24, (236, 198, 70))

    elif gosterge == "tablo":
        s2.yazi(d, (ic, py + 46), "HIZ · MESAFE · SÜRE", 24, (150, 155, 162))
        kol = (ic, ic + 250, ic + 500, ic + 730)
        for xo, bas_m in zip(kol, ("km/h", "mesafe", "süre", "ölçek")):
            s2.yazi(d, (xo, py + 80), bas_m, 24, (150, 155, 162))
        _, d1, t1 = ekp_kayma(EKP_V1)
        for i, h in enumerate((30.0, EKP_V1, 70.0, EKP_V2)):
            _, dd, tt = ekp_kayma(h)
            yy = py + 114 + i * 46
            vurgu = KREM if h in (EKP_V1, EKP_V2) else (170, 176, 184)
            s2.yazi(d, (kol[0], yy), f"{h:.0f}", 30, vurgu)
            s2.yazi(d, (kol[1], yy), _sy(dd) + " m", 30, vurgu)
            s2.yazi(d, (kol[2], yy), _sy(tt) + " sn", 30, vurgu)
            s2.yazi(d, (kol[3], yy), "×" + _sy(dd / d1, 2), 30,
                    TURUNCU if h == EKP_V2 else (142, 150, 160))
        s2.yazi(d, (ic, py + 306),
                "Mesafe sütunu hızın KARESİYLE, süre sütunu hızla büyüyor.",
                24, (176, 182, 190))
        s2.yazi(d, (ic, py + 338),
                "Bu iki oran μ'den bağımsız: varsayımı değiştirsen de kalır.",
                24, (236, 198, 70))

    elif gosterge == "bant":
        (t_kisa, t_uzun), (d_kisa, d_uzun) = ekp_bant(EKP_V1)
        s2.yazi(d, (ic, py + 46),
                f"{EKP_V1:.0f} KM/H · μ BİLİNMİYOR, BANT BİLİNİYOR", 24,
                (150, 155, 162))
        olcek = (genis - 330) / d_uzun
        for i, (ad, uz, sn, renk) in enumerate(
                # "iyi hal / kotu hal" degil: modelden tureyen sey sure,
                # iyilik degil. Yuksek mu kisa kayma ama sert asinma
                # demek, ve o tercih bu dersin modelinde yok. Ayrica ayni
                # panelde "EN IYI HAL" baska anlamda geciyor.
                ((f"μ {_sy(EKP_MU_UST)} · kısa kayma", d_kisa, t_kisa,
                  (236, 198, 70)),
                 (f"μ {_sy(EKP_MU_ALT)} · uzun kayma", d_uzun, t_uzun,
                  (236, 150, 60)))):
            yy = py + 80 + i * 62
            s2.yazi(d, (ic, yy + 4), ad, 24, renk)
            d.rounded_rectangle([ic + 280, yy, ic + 280 + uz * olcek,
                                 yy + 42], 8, fill=renk)
            s2.yazi(d, (ic + 296, yy + 5),
                    _sy(uz) + " m · " + _sy(sn) + " sn", 28, (16, 20, 26))
        s2.yazi(d, (ic, py + 212),
                f"Hangi sayıyı koyarsan koy {_sy(t_kisa)} ile {_sy(t_uzun)} "
                "saniye arasında", 24, (176, 182, 190))
        s2.yazi(d, (ic, py + 244),
                "yerdesin. Dersin dayandığı şey rakam değil, bu bant.", 24,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 288),
                "Takla hesabın DIŞINDA: bunlar düz kaymanın sayıları.", 24,
                (142, 150, 160))
        s2.yazi(d, (ic, py + 320),
                "Yani buradaki her şey EN İYİ HAL.", 24, (236, 198, 70))

    else:                                              # kural
        _, d1, t1 = ekp_kayma(EKP_V1)
        _, d2, t2 = ekp_kayma(EKP_V2)
        (tk, tu), _ = ekp_bant(EKP_V1)
        # "BES SATIR" diyordu: dongu bes satir ciziyor ama kapanis
        # satirlari 44 px asagida, satir araligi 42 px - yani izleyici
        # kesintisiz YEDI satir goruyor, etiket yanlis sayiyordu. Serinin
        # diger etiketleri de sayi degil, icerik tarif ediyor.
        s2.yazi(d, (ic, py + 46), "KURAL · VE NE SÖYLEMEDİĞİ", 24,
                (150, 155, 162))
        fren823 = (EKP_V1 / 3.6) ** 2 / (2 * EKP_G * math.tan(math.radians(40)))
        satirlar = (
            f"Kayma {_sy(tk)}–{_sy(tu)} saniye sürüyor: o süre boyunca",
            "yerinde durmayan şey korumuyor. Toka, fermuar, bileklik.",
            f"Hız {_sy(EKP_V2 / EKP_V1, 2)} kat olunca süre de "
            f"{_sy(t2 / t1, 2)} kat: {_sy(t1)} sn → {_sy(t2)} sn.",
            "Bu sayılar DÜZ KAYMA. Takla bu hesabın dışında kalıyor.",
            # Ders 30 "7 m/s2 seride 8,23 ile celisiyor" diye ilan
            # ediyordu; ders 31 de etmeli (bagimsiz denetim).
            f"Fren {DURMA_IVME:.0f} m/s² varsayımı; ders 23-29'un "
            f"{_sy(EKP_G * math.tan(math.radians(40)), 2)}'üyle "
            f"{_sy(fren823)} m.",
        )
        for i, satir in enumerate(satirlar):
            s2.yazi(d, (ic, py + 84 + i * 42), satir, 26,
                    KREM if i < 2 else (176, 182, 190))
        s2.yazi(d, (ic, py + 296),
                "Mesafeyi yol yutuyor. Süreyi ekipmanın yutuyor.", 28, YESIL)
        s2.yazi(d, (ic, py + 336),
                f"{EKP_V1:.0f} km/h bile {_sy(t1)} saniye: kısa bir süre değil.",
                24, (236, 198, 70))

    return im


# -----------------------------------------------------------------------------
# DERS 32 - SILUET: "Seni gordu, uzak sandi"
# -----------------------------------------------------------------------------
# 31 dersin 31'i SENIN ne yaptigini anlatiyordu. Bu ders ilk kez
# KARSIDAKININ seni nasil gordugunu olcuyor.
#
# TEK ARAC: kucuk aci yaklasimi.    aci = genislik / mesafe
# Iki varsayim, ikisi de ekranda: gorunen genislik moto 0,8 m, araba 1,8 m.
#
# KAMERA UYARISI - BU DERSTE KRITIK. Serinin kamerasi 7 metre yukarida,
# takip goruntusu. SURUCUNUN GOZU DEGIL (~1,2 m, yol seviyesinde). O yuzden
# bu kareden acisal mesafe iddiasi OKUNAMAZ ve okunmasin diye rozet var.
#
# AMA AYNI MESAFEDEKI IKI GENISLIK PERSPEKTIFTE DURUSTTUR: ikisi de ayni
# derinlikte oldugu icin ekran oranlari tam 1,8/0,8 = 2,25 cikiyor, hem de
# kameradan bagimsiz (olculdu: z = 3, 4, 5, 6, 7,5 m'de oran 2,2500).
# O yuzden YOLA yalnizca iki GENISLIK cubugu boyaniyor, mesafe cubugu degil.
#
# MESAFE KARSILASTIRMALARI PANELE AIT. Panel y 462-846'yi kapatiyor, yani
# yolda gorunur bant z ~2-9 m; 40 ve 90 metre oraya hic sigmiyor. Serinin
# kendi kurali da zaten bunu soyluyor (ders 18, 29, 30, 31): perspektif
# uzunluk hakkinda yalan soyler, cubuk soylemez.
SIL_W_MOTO, SIL_W_ARABA = 0.8, 1.8          # m - VARSAYIM, ekranda yazili
SIL_W_MOTO_ALT, SIL_W_MOTO_UST = 0.7, 0.9
SIL_W_AR_ALT, SIL_W_AR_UST = 1.7, 1.9
SIL_BOSLUK_SN = 6.0                          # ders 28'in varsayimi
SIL_V = 90.0                                 # bosluk fazinin ornek hizi
SIL_X, SIL_H, SIL_D = 2.0, 7.0, 17.0         # ekipman sahnesiyle ayni kadraj
SIL_HZ, SIL_FOV = 6.0, 32.0
SIL_ILERI = 0.9
SIL_SERIT = FREN_SERIT                       # sag seritte; orta cizgide ASLA


def sil_k():
    """Acisal buyukluk carpani: esit aci icin d_araba = k x d_moto."""
    return SIL_W_ARABA / SIL_W_MOTO


def sil_k_bant():
    """Genislikler bantta gezerken carpanin alt/ust siniri."""
    return (SIL_W_AR_ALT / SIL_W_MOTO_UST, SIL_W_AR_UST / SIL_W_MOTO_ALT)


def sil_kalan_sn():
    """Surucunun BIRAKTIGINI SANDIGI 6 saniyeden geriye kalan.

    HIZ SADELESIYOR: gercek esik = 6 x v / k, kalan sure = (6 x v / k) / v.
    Yani her hizda ayni sayi. Bu dersin mu'den bagimsiz orani budur."""
    return SIL_BOSLUK_SN / sil_k()


def sil_kalan_bant():
    alt, ust = sil_k_bant()
    return (SIL_BOSLUK_SN / ust, SIL_BOSLUK_SN / alt)


def sil_bosluk(kmh):
    """(niyet_m, gercek_m, kalan_sn) - surucunun niyeti ve gercegi."""
    v = kmh / 3.6
    niyet = SIL_BOSLUK_SN * v
    gercek = niyet / sil_k()
    return niyet, gercek, gercek / v


def sil_buyume_orani():
    """Yaklasmanin fark edildigi mesafenin orani - ESIKTEN BAGIMSIZ.

    d(aci)/dt = genislik x hiz / mesafe^2. Fark edilmek icin bu buyume
    hizinin bir k esigini gecmesi gerekiyor; esigi BILMIYORUM. Gerek de
    yok, cunku cozunce sadelesiyor:
        d_farkedis = sqrt(genislik x hiz / k)
        oran = sqrt(0,8 / 1,8) = 2/3
    Bu, 2,25'ten AYRI bir mekanizma (duragan buyukluk degil, buyume hizi).
    Carpilmazlar; ekranda da ayri fazdalar."""
    return math.sqrt(SIL_W_MOTO / SIL_W_ARABA)


def sil_buyume_bant():
    return (math.sqrt(SIL_W_MOTO_ALT / SIL_W_AR_UST),
            math.sqrt(SIL_W_MOTO_UST / SIL_W_AR_ALT))


# (gosterge, yoldaki genislik cubuklari var mi)
SIL_NOKTA = {
    "goruyor": ("aci",      False),
    "oran":    ("genislik", True),
    "mesafe":  ("tablo",    True),
    "bosluk":  ("bosluk",   False),
    "buyume":  ("buyume",   False),
    "kural":   ("kural",    False),
}
SIL_FAZ = [(4.0, "goruyor")]


def sil_faz_ayarla(metin):
    """'4:goruyor, 12:oran, ...' -> SIL_FAZ"""
    global SIL_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        parca = parca.strip()
        if not parca:
            continue
        z, _, ad = parca.partition(":")
        ad = ad.strip()
        if ad not in SIL_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen siluet noktasi '{ad}'")
        f.append((float(z), ad))
    if f:
        SIL_FAZ = sorted(f)


def sil_evre(t):
    ad, bas = SIL_FAZ[0][1], SIL_FAZ[0][0]
    for z, a in SIL_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def sil_faz_sonu(bas):
    for z, _ in SIL_FAZ:
        if z > bas:
            return z
    return bas + 10.0


def sil_yol(t):
    """t aninda alinmis yol (m) - SAF, birikimli global yok.

    Ders 29'da yol birikimli bir global'di ve olcumu kirletmisti: kare
    fonksiyonu saf olmayinca iki kareyi kiyaslayan denetimler yaniliyordu.
    Burada hiz sabit (sahne boyunca SIL_V_YOL), yani kapali formul."""
    return (SIL_V_YOL / 3.6) * t


SIL_V_YOL = 60.0        # yolun akis hizi (km/h) - sahne boyunca sabit


def _sil_etiket(ad):
    def sy(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")
    if ad == "goruyor":
        return "SENİ GÖRDÜ"
    if ad == "oran":
        return f"GENİŞLİK ORANI ×{sy(sil_k(), 2)}"
    if ad == "mesafe":
        return "40 m → 90 m GİBİ"
    if ad == "bosluk":
        return f"6 SANİYE → {sy(sil_kalan_sn(), 1)} SANİYE"
    if ad == "buyume":
        return "ÜÇTE İKİSİNDE"
    return "GÖRDÜ, UZAK SANDI"


def _sil_aciklama(ad):
    def sy(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")
    if ad == "goruyor":
        return "sorun görmemesi değil — ne kadar uzak sanması"
    if ad == "oran":
        return f"{sy(SIL_W_MOTO)} m ve {sy(SIL_W_ARABA)} m · aynı mesafede"
    if ad == "mesafe":
        return "açı = genişlik / mesafe"
    if ad == "bosluk":
        return "her hızda aynı — hız sadeleşiyor"
    if ad == "buyume":
        return "yaklaştığın da geç anlaşılır"
    return "dar olmanı değiştiremezsin"


def _sil_cubuk(s, x0, x1, z0, z1, renk):
    """Asfaltin uzerine olculmus genislik cubugu. z0 kelepcelendi:
    kameranin ARKASINDA kose birakan poligon ters yansiyip ekrani boyar
    (ders 29, 30 ve 31'de olculdu)."""
    z0 = max(z0, -15.8)
    if z1 <= z0:
        return
    s.yuzey([[x0, 0.05, z0], [x1, 0.05, z0], [x1, 0.05, z1], [x0, 0.05, z1]],
            renk, isiksiz=True, katman=2)


def kare_siluet3b(t):
    """Yola boyanmis iki GENISLIK cubugu; mesafe iddiasi panelde."""
    anahtar, faz_bas = sil_evre(t)
    gosterge, cubuk_var = SIL_NOKTA[anahtar]
    etiket = _sil_etiket(anahtar)
    aciklama = _sil_aciklama(anahtar)

    def _sy(x, n=1):
        """Turkce ondalik. Yalniz SAYIYA uygulaniyor ki cumle sonundaki
        nokta virgule donmesin (ders 29'da donmustu)."""
        return f"{x:.{n}f}".replace(".", ",")

    yol = sil_yol(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    kay = yol % 8.0
    tek_aci = (yol / adv_motor.ON_R) % (2 * math.pi)

    # --- zemin --------------------------------------------------------------
    # Yol DUZ: bu derste viraj yok. Zemin kameranin ONUNDEN basliyor
    # (z=-16,2); kosesi arkada kalan poligon ters yansir.
    z = -16.2
    while z < 600:
        z2 = z + (4.0 if z < 60 else (18.0 if z < 160 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -16.2
        while zz < 260:
            z2 = zz + 6.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.84, 0.02, zz],
                     [yan * 3.84, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (206, 206, 200), katman=2)
            zz = z2
    for i in range(-3, 44):
        zc = i * 8.0 - kay
        if zc < -16.2:
            continue
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)
    for i in range(-2, 22):
        za = i * 26.0 - (yol % 26.0)
        if za < -14.0:
            continue
        _agac(s, -11.5, za, 5.4, (62, 50, 40), (52, 78, 48))
        _agac(s, 12.2, za + 13.0, 4.8, (62, 50, 40), (58, 84, 52))

    # --- genislik cubuklari -------------------------------------------------
    # ISIN BUTUN DURUSTLUGU BURADA: iki cubuk AYNI z'de duruyor. Ayni
    # derinlikte olduklari icin ekran genisliklerinin orani tam
    # 1,8/0,8 = 2,25 cikiyor ve bu KAMERADAN BAGIMSIZ (z = 3, 4, 5, 6,
    # 7,5 m'de olculdu: hepsinde 2,2500). Farkli z'ye koysaydim oran
    # perspektife teslim olurdu ve kare dersin iddiasini bozardi.
    #
    # Yola MESAFE cubugu koymuyorum: panel y 462-846'yi kapattigi icin
    # gorunur bant z ~2-9 m, 40 ve 90 metre oraya sigmiyor. Serinin
    # kurali da bu: mesafe karsilastirmalari panele ait.
    #
    # CUBUKLARIN z'SI OLCUMLE SECILDI, goz karariyla degil. Ilk denemede
    # z = 3,0-3,52 idi; orada motosikletin KENDISI iki cubugun uclarini
    # FARKLI oranlarda kapatiyordu (araba sagdan 37 px, moto soldan 5 px)
    # ve ekran orani 2,25 yerine 2,05 olcturuyordu - yani kare dersin
    # iddiasini curutuyordu. Piksel olcumu yakaladi (olcum/cubuk32.py).
    # z = 3,0-8,8: seritler UZUN. Kisa tutunca (7,8-8,8) ekranda yalnizca
    # 38 piksellik bir dilim kaliyordu, panelin 6 piksel altinda, ve
    # kontak sayfasinda yol boyasi gibi degil PANELIN PARCASI gibi
    # okunuyordu. Uzatinca motosikletin yanindan asagi akiyorlar, yani ne
    # olduklari belli oluyor. OLCUM yine ust ucta yapiliyor (y 848-896):
    # orasi panelin altiyla motosikletin ustu arasindaki temiz bant, tek
    # kapatan yok. Asagisini motosiklet kismen kapatiyor - zararsiz,
    # cunku oran orada olculmuyor.
    cz0, cz1 = 3.0, 8.8
    mx0, mx1 = SIL_SERIT + 0.25, SIL_SERIT + 0.25 + SIL_W_MOTO
    ax0, ax1 = SIL_SERIT - 1.85, SIL_SERIT - 1.85 + SIL_W_ARABA
    if cubuk_var:
        _sil_cubuk(s, ax0, ax1, cz0, cz1, (150, 158, 168))     # araba
        _sil_cubuk(s, mx0, mx1, cz0, cz1, (236, 198, 70))      # motosiklet

    # --- motosiklet ---------------------------------------------------------
    # 'kural' fazinda hafifce kayiyor: anlatinin sakin oldugu yerde kadraj
    # da sakinliyor. Sag seritten CIKMIYOR.
    bx = SIL_SERIT
    if anahtar == "kural":
        p = yumusak(max(0.0, min(1.0, (t - faz_bas)
                                 / max(0.1, sil_faz_sonu(faz_bas) - faz_bas))))
        bx = SIL_SERIT + 0.35 * p
    model, _, _ = motosiklet(0.0, tek_aci, 0.0)
    _yolcu(model)
    golge(s, bx, SIL_ILERI, zemin=asfalt, aci=0.0, genis=0.90)
    s.ekle(model, t=[bx, 0.0, SIL_ILERI])

    kamera = Kamera([SIL_X, SIL_H, -SIL_D], [SIL_X, 0.0, SIL_HZ], G, Y,
                    fov=SIL_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # CUBUK ETIKETLERI. Cubuklar ne oldugunu yaziyla soyluyor; ekipman
    # dersinde ogrenildi ki boyali bir sekil tek basina hicbir sey
    # anlatmiyor. Etiketler cubugun kendi x'ine cipalanmis.
    # CUBUK ETIKETLERI. Cubuklarin kendi bandi yalnizca 48 piksel yuksek
    # (panel 846, motosiklet 900), yani etiket ALTINA ya da USTUNE
    # sigmiyor; YANLARINA konuyor. Araba cubugu ekranda x 301-534, moto
    # cubugu x 572-676; etiketler bu araliklarin disinda duruyor.
    if cubuk_var:
        ko = kamera.kameraya(np.array([[ax0, 0.05, (cz0 + cz1) / 2],
                                       [mx1, 0.05, (cz0 + cz1) / 2]]))
        if (ko[:, 2] > 0.3).all():
            ek = kamera.ekrana(ko)
            ey = float(ek[0, 1])
            for metin, sag_dayali, kenar, renk in (
                    (f"ARABA {_sy(SIL_W_ARABA)} m", True, float(ek[0, 0]),
                     (206, 212, 220)),
                    (f"SEN {_sy(SIL_W_MOTO)} m", False, float(ek[1, 0]),
                     (236, 198, 70))):
                fo = s2.font(24)
                tw = d.textlength(metin, font=fo)
                if sag_dayali:
                    x0 = max(14.0, kenar - 10 - tw - 20)
                else:
                    x0 = min(float(G) - tw - 34, kenar + 10)
                d.rounded_rectangle([x0, ey - 17, x0 + tw + 20, ey + 17], 8,
                                    fill=(0, 0, 0, 212))
                s2.yazi(d, (x0 + 10, ey - 14), metin, 24, renk)

    # KAMERA ROZETI - BU DERSTE ZORUNLU. Serinin kamerasi 7 metre
    # yukarida; surucunun gozu ~1,2 m, yol seviyesinde. Bu kareden
    # acisal mesafe iddiasi OKUNMAZ, okunmasin diye yaziyor.
    # Y=1150: adim yazisi kutusunun ustu SABIT DEGIL. make_training_video.sh
    # kutuyu 1920-140-320-satir*punto*1,3 noktasina koyuyor; iki satirda
    # ust kenar 1313-1326, UC SATIRDA 1235. Bu derste 4. ve 5. adim uc
    # satir, yani rozet 1212'de dursaydi 17 saniye boyunca kutunun altinda
    # kalirdi (ilk surumde kaldi da). 1196 + 39 px pay = 1235.
    rozet = "takip kamerası — sürücünün gözü değil"
    fo = s2.font(24)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1150, 54 + rw + 32, 1196], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (70, 1154), rozet, 24, (176, 182, 190))

    # --- ust etiket ---------------------------------------------------------
    ust_renk = TURUNCU if anahtar in ("goruyor", "buyume") else KIRMIZI
    if anahtar == "kural":
        ust_renk = YESIL
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # --- panel --------------------------------------------------------------
    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    varsayim = (f"varsayım: görünen genişlik {_sy(SIL_W_MOTO)} m / "
                f"{_sy(SIL_W_ARABA)} m (ölçülmedi)")
    s2.yazi(d, (px + 24, py + 12), varsayim, 24, (142, 150, 160))
    ic = px + 28
    genis = pw - 56
    k = sil_k()
    k_alt, k_ust = sil_k_bant()

    if gosterge == "aci":
        s2.yazi(d, (ic, py + 46), "AÇI = GENİŞLİK / MESAFE", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 84), "GÖRDÜ", 72, KREM)
        s2.yazi(d, (ic + 330, py + 84), "UZAK SANDI", 72, TURUNCU)
        # "Bu ders ILK KEZ karsidakinin seni nasil gordugunu olcuyor"
        # yaziyordu: YANLIS. Ders 06 bastan sona karsidakinin gozunu
        # anlatiyor ("Aynada gozlerini goremiyorsan, gorunmuyorsun",
        # "Gormedi say"). Ders 31'de iki kez yakalanan hatanin aynisi:
        # "seride ilk kez" demeden once seriye bakmak gerekiyor.
        s2.yazi(d, (ic, py + 186),
                "Ders 06 görülmemeyi anlatıyor; ders 12 'dar siluet' diye",
                26, KREM)
        s2.yazi(d, (ic, py + 220),
                "bir cümle geçiyor. Bu ders o cümlenin hesabı.", 26, KREM)
        s2.yazi(d, (ic, py + 262),
                "Yeni olan: GÖRÜLDÜĞÜNDE ne kadar uzak sanıldığın.", 26,
                (236, 198, 70))
        s2.yazi(d, (ic, py + 300),
                "Görünen büyüklük tek şeye bağlı: genişlik / mesafe.", 26,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 340),
                "Hiçbir algı deneyinden rakam almıyorum — bu ders geometri.",
                24, (236, 198, 70))

    elif gosterge == "genislik":
        # PANELDE CUBUK YOK - BILEREK. Ilk surumde buraya da iki cubuk
        # koymustum; kontak sayfasinda panelin cubuklari ile yoldakiler
        # alt alta dusuyor, ayni karsilastirma ayni karede IKI KEZ
        # yapiliyordu. Karsilastirmayi YOL yapiyor (perspektifte durust,
        # olculdu: oran 2,2381, model 2,2500, sapma %0,53), panel sayiyi
        # ve sinirlari soyluyor.
        s2.yazi(d, (ic, py + 46), "YOLA BOYANDI · AYNI MESAFEDE", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 78), f"×{_sy(k, 2)}", 76, TURUNCU)
        # ic+240 ile yaziyordum: "×2,25" 76 puntoda 251 px, yani iki yazi
        # 11 piksel UST USTE biniyordu. Tasma taramasi yakalamadi cunku o
        # yalnizca sag kenara (990) bakiyor, yazilarin BIRBIRINE girmesine
        # bakmiyordu; kontak sayfasi yakaladi. Tarama da duzeltildi.
        s2.yazi(d, (ic + 300, py + 102),
                f"{_sy(SIL_W_ARABA)} m / {_sy(SIL_W_MOTO)} m", 36, KREM)
        s2.yazi(d, (ic, py + 182),
                "Aşağıdaki iki şerit AYNI mesafede duruyor; ikisi de aynı",
                26, KREM)
        s2.yazi(d, (ic, py + 216),
                f"derinlikte olduğu için ekrandaki oranları tam ×{_sy(k, 2)}.",
                26, KREM)
        s2.yazi(d, (ic, py + 258),
                f"Genişlikler {_sy(SIL_W_MOTO_ALT)}-{_sy(SIL_W_MOTO_UST)} ve "
                f"{_sy(SIL_W_AR_ALT)}-{_sy(SIL_W_AR_UST)} bandında gezince",
                26, (176, 182, 190))
        s2.yazi(d, (ic, py + 292),
                f"×{_sy(k_alt, 2)} ile ×{_sy(k_ust, 2)} arası. Rakam değil bant.",
                26, (236, 198, 70))
        s2.yazi(d, (ic, py + 334),
                "Kamera 7 metre yukarıda; sürücünün gözü yol seviyesinde.",
                24, (176, 182, 190))

    elif gosterge == "tablo":
        s2.yazi(d, (ic, py + 46), "SEN KAÇ METREDESİN · NE KADAR GÖRÜNÜYOR",
                24, (150, 155, 162))
        s2.yazi(d, (ic, py + 82), "gerçek", 24, (150, 155, 162))
        s2.yazi(d, (ic + 250, py + 82), "araba gibi", 24, (150, 155, 162))
        s2.yazi(d, (ic + 560, py + 82), "fark", 24, (150, 155, 162))
        for i, dm in enumerate((20, 40, 60, 100)):
            yy = py + 116 + i * 38
            vurgu = (dm == 40)
            renk = KREM if vurgu else (176, 182, 190)
            s2.yazi(d, (ic, yy), f"{dm} m", 26, renk)
            s2.yazi(d, (ic + 250, yy), f"{_sy(dm * k)} m", 26,
                    TURUNCU if vurgu else renk)
            s2.yazi(d, (ic + 560, yy), f"+{_sy(dm * k - dm)} m", 26, renk)
        s2.yazi(d, (ic, py + 282),
                "Perspektif uzunluk hakkında yalan söyler; bu yüzden",
                26, (176, 182, 190))
        s2.yazi(d, (ic, py + 316),
                "mesafe karşılaştırması yolda değil, bu tabloda.", 26,
                (236, 198, 70))

    elif gosterge == "bosluk":
        s2.yazi(d, (ic, py + 46), "DERS 28'İN 6 SANİYESİ · 90 KM/H", 24,
                (150, 155, 162))
        niyet, gercek, kalan = sil_bosluk(SIL_V)
        tam = genis - 230.0
        for i, (ad, m, renk) in enumerate(
                (("NİYET", niyet, (150, 158, 168)),
                 ("GERÇEK", gercek, KIRMIZI))):
            yy = py + 80 + i * 52
            s2.yazi(d, (ic, yy + 2), ad, 26, (176, 182, 190))
            uz = max(8.0, tam * (m / niyet))
            d.rounded_rectangle([ic + 150, yy, ic + 150 + uz, yy + 36], 6,
                                fill=renk)
            s2.yazi(d, (ic + 162, yy + 2),
                    f"{_sy(m)} m · {_sy(m / (SIL_V / 3.6), 1)} sn", 26,
                    (16, 20, 26))
        s2.yazi(d, (ic, py + 196),
                f"Sürücü ALGILADIĞI mesafeye bakarak çıkıyor: algılanan =",
                26, KREM)
        s2.yazi(d, (ic, py + 230),
                f"×{_sy(k, 2)} gerçek. 6 saniye bırakmaya niyetlenen sana",
                26, KREM)
        s2.yazi(d, (ic, py + 264),
                f"{_sy(kalan, 2)} saniye bırakıyor.", 26, KIRMIZI)
        s2.yazi(d, (ic, py + 302),
                f"HIZ SADELEŞİYOR: 6 / {_sy(k, 2)} = {_sy(kalan, 2)} sn — "
                f"50'de de 110'da da.", 26, (236, 198, 70))
        b_alt, b_ust = sil_kalan_bant()
        s2.yazi(d, (ic, py + 338),
                f"Bant {_sy(b_alt)}-{_sy(b_ust)} sn. 6 saniye ders 28'in "
                f"varsayımı.", 24, (176, 182, 190))

    elif gosterge == "buyume":
        s2.yazi(d, (ic, py + 46), "BÜYÜME HIZI · AYRI MEKANİZMA", 24,
                (150, 155, 162))
        r = sil_buyume_orani()
        tam = genis - 230.0
        for i, (ad, p, renk) in enumerate(
                (("ARABA", 1.0, (150, 158, 168)),
                 ("SEN", r, TURUNCU))):
            yy = py + 80 + i * 52
            s2.yazi(d, (ic, yy + 2), ad, 26, (176, 182, 190))
            d.rounded_rectangle([ic + 150, yy, ic + 150 + tam * p, yy + 36], 6,
                                fill=renk)
            s2.yazi(d, (ic + 162, yy + 2), f"%{100 * p:.0f}", 26, (16, 20, 26))
        s2.yazi(d, (ic, py + 196),
                "Yaklaştığını görmek için görünenin BÜYÜMESİ gerekir:",
                26, KREM)
        s2.yazi(d, (ic, py + 230),
                "d(açı)/dt = genişlik × hız / mesafe²", 26, (236, 198, 70))
        s2.yazi(d, (ic, py + 268),
                "Eşiği bilmiyorum — gerek de yok, sadeleşiyor:", 26,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 302),
                f"√({_sy(SIL_W_MOTO)}/{_sy(SIL_W_ARABA)}) = 2/3. Arabanın fark "
                f"edildiği mesafenin üçte", 26, KREM)
        g_alt, g_ust = sil_buyume_bant()
        s2.yazi(d, (ic, py + 336),
                f"ikisinde fark ediliyorsun. Bant %{100 * g_alt:.0f}-"
                f"%{100 * g_ust:.0f}. ×{_sy(k, 2)} ile ÇARPILMAZ.", 24,
                (236, 198, 70))

    else:   # kural
        s2.yazi(d, (ic, py + 46), "KURAL · VE NE SÖYLEMEDİĞİ", 24,
                (150, 155, 162))
        satirlar = (
            "Dar olmanı değiştiremezsin; nerede durduğunu değiştirirsin.",
            "Göz teması söz değil (ders 12) — mesafe tahmini de değil.",
            f'"Beni gördü" ile "beni doğru yerde gördü" aynı şey değil.',
            f"×{_sy(k, 2)} bir ÜST SINIR: sürücünün mesafeyi YALNIZ görünen",
            "büyüklükten kestirdiğini varsaydım. Konum da ipucu veriyor.",
        )
        for i, satir in enumerate(satirlar):
            s2.yazi(d, (ic, py + 84 + i * 42), satir, 26,
                    KREM if i < 3 else (176, 182, 190))
        s2.yazi(d, (ic, py + 296),
                "Görmedi değil — gördü, uzak sandı.", 28, YESIL)
        s2.yazi(d, (ic, py + 336),
                "Hiçbir algı deneyinden rakam almadım: baştan sona geometri.",
                24, (236, 198, 70))

    return im


# ===========================================================================
# DERS 33 · BECERI SAHNESI
# ---------------------------------------------------------------------------
# Bu ders serinin BIR varsayimini denetliyor. Durma mesafesi veren
# derslerin - 08, 18, 19, 20, 30 - butun metreleri tek sayidan cikiyor:
# a = 7,0 m/s2. O sayi nereden geliyor ve gercekte ne olculuyor.
#
# ILK SURUMDE "18, 20, 30 ve 31" yaziyordu: 31 YANLIS. Ders 31 mu = 0,6
# kullaniyor (a = 5,886) ve tepki suresi hic yok. Ayrica "serinin BUTUN
# metreleri" de yanlisti - ders 23-29 8,23 kullaniyor - ve bu celiskiyi
# DERS 30 ZATEN ISARETLEMIS (30-tepki.yml:267). Bu ders o denetimi
# olcumle karsilastirarak surduruyor, sifirdan baslatmiyor.
#
# KADRAJ KARARI: mesafe YOLA CIZILMIYOR. 50 km/h'in durma mesafeleri bile
# (27,7 ve 43,1 m) bu kamerada ekran y 486 ve 351'e dusuyor, yani panelin
# (462-846) ARKASINA ve ust etiketin (318-444) icine. Daha yuksek bir
# kamera arandi: H 20-120, D 2-30, hedef 10-80, fov 24-40 tarandi (toplam
# 1200 kombinasyon) - motosikletin kendisi kadrajda kalirken 43 metreyi
# temiz banda (850-1290) dusuren TEK bir kamera yok. Yani bu derste
# mesafe karsilastirmasi panele ait; ders 32'de konan kural burada da
# geciyor.
BEC_TEPKI = 1.0          # sn - serinin varsayimi (ders 18, 30)
BEC_A_SERI = 7.0         # m/s2 - serinin varsayimi (ders 18, 20, 30, 31)
BEC_A_TABAN = 3.30       # m/s2 - hazirliksiz surucu, 10. YUZDELIK
BEC_A_ISLAK = 2.75       # m/s2 - ayni calisma, islak
BEC_YERCEKIMI = 9.81

# MERDIVEN. Bir satiri disinda hepsi OLCUM ve hepsi kaynakli; bir satiri
# (SERININ VARSAYIMI) benim koydugum sayi ve ekranda da boyle yaziyor.
# "Hicbiri benim degil" yaziyordu - ayni listede 7,0 dururken yanlisti.
#
# 5,2 ILK SURUMDE LISTEDE YOKTU. Kaynak listesinde vardi ama metne hic
# girmemisti - ve tam da 3,3 ile 6,6 arasini dolduran, yani dersin
# kontrastini yumusatan sayiydi. Secici kullanim olur; eklendi.
#
# ATIF DUZELTILDI: "ders 18 · 20 · 30 · 31" yaziyordu, 31 YANLIS.
# Ders 31 mu = 0,6 kullaniyor (a = 5,886 m/s2) ve tepki suresi hic yok;
# 7,0 orada yalnizca bir yan karsilastirmada, ders 18'in rakami olarak
# geciyor. 7,0 + 1,0 sn kullanan dersler: 08, 18, 19, 20, 30.
BEC_MERDIVEN = (
    ("hazırlıksız · alt onda bir", BEC_A_TABAN, "16 sürücü, beklenmedik engel"),
    ("ABS'i az kullanan grup",     5.20, "acil fren ölçümü"),
    ("acemi, ABS'siz",             0.57 * BEC_YERCEKIMI, "saha ölçümü"),
    ("deneyimli, kendi motoru",    0.67 * BEC_YERCEKIMI, "saha ölçümü"),
    ("SERİNİN VARSAYIMI",          BEC_A_SERI, "ders 08·18·19·20·30 — ölçüm değil"),
    ("deneyimli, ABS'li motor",    7.80, "saha ölçümü"),
)
BEC_ROSE_ORTA, BEC_ROSE_PAY = 0.62, 0.15      # g - derleme bandi
BEC_V = 90.0                                   # ornek hiz (km/h)
BEC_X, BEC_H, BEC_D = 2.0, 7.0, 17.0           # siluet/ekipman ile ayni kadraj
BEC_HZ, BEC_FOV = 6.0, 32.0
BEC_ILERI = 0.9
BEC_SERIT = FREN_SERIT                         # sag seritte; orta cizgide ASLA
BEC_V_YOL = 70.0                               # yolun akis hizi (km/h)


def bec_dur(kmh, a, t=BEC_TEPKI):
    """Durma mesafesi, iki parca: (tepki_m, fren_m). SAF fonksiyon."""
    v = kmh / 3.6
    return v * t, v * v / (2.0 * a)


def bec_carpma(kmh, mesafe, a, t=BEC_TEPKI):
    """Elindeki mesafede a ile frene basarsan sonunda kalan hiz (km/h).
    Durabiliyorsan 0; tepki mesafesi zaten yetmiyorsa hiz hic dusmemis."""
    v = kmh / 3.6
    pay = mesafe - v * t
    if pay <= 0.0:
        return kmh
    kare = v * v - 2.0 * a * pay
    return 0.0 if kare <= 0.0 else math.sqrt(kare) * 3.6


def bec_rose_bant():
    """Derlemenin verdigi bandi m/s2'ye cevirir."""
    return ((BEC_ROSE_ORTA - BEC_ROSE_PAY) * BEC_YERCEKIMI,
            (BEC_ROSE_ORTA + BEC_ROSE_PAY) * BEC_YERCEKIMI)


def _bec_cubuk(d, x0, y0, x1, y1, renk):
    """Panel cubugu. TEK KAPI: olcum/tasma33.py bu fonksiyonu sararak
    cubuklarin kutusunu ogreniyor ve yazilarla kesisip kesismedigine
    bakiyor. Ders 33'un ilk surumunde merdiven etiketleri (330 px)
    cubuk baslangicinin (300 px) ALTINDA kaliyordu; yazi-yazi taramasi
    bunu goremezdi, cunku cubuk yazi degil.
    """
    d.rounded_rectangle([x0, y0, x1, y1], 6, fill=renk)


def bec_yol(t):
    """Yolun kaydigi mesafe. SAF: hiz sahne boyunca sabit."""
    return (BEC_V_YOL / 3.6) * t


# gosterge adi, stop lambasi yaniyor mu
BEC_NOKTA = {
    "varsayim":    ("varsayim", False),
    "hazir":       ("merdiven", False),
    "hazirliksiz": ("taban",    False),
    "mesafe":      ("tablo",    True),
    "carpma":      ("carpma",   True),
    "kural":       ("kural",    False),
}

BEC_FAZ = [(4.0, "varsayim")]


def bec_faz_ayarla(metin):
    """'4:varsayim, 12:hazir, ...' metnini faz listesine cevirir."""
    global BEC_FAZ
    yeni = []
    for parca in (metin or "").split(","):
        parca = parca.strip()
        if not parca:
            continue
        t_s, _, ad = parca.partition(":")
        ad = ad.strip()
        if ad not in BEC_NOKTA:
            raise SystemExit(f"beceri: bilinmeyen faz '{ad}'")
        yeni.append((float(t_s), ad))
    if yeni:
        BEC_FAZ = sorted(yeni)


def bec_evre(t):
    anahtar, bas = BEC_FAZ[0][1], BEC_FAZ[0][0]
    for ts, ad in BEC_FAZ:
        if t >= ts:
            anahtar, bas = ad, ts
    return anahtar, bas


def bec_faz_sonu(bas):
    for ts, _ in BEC_FAZ:
        if ts > bas:
            return ts
    return bas + 10.0


def _bec_etiket(ad):
    return {
        "varsayim":    "7,0 NEREDEN GELİYOR",
        "hazir":       "ÖLÇÜLEN YAVAŞLAMALAR",
        "hazirliksiz": "HAZIRLIKSIZKEN: 3,3",
        "mesafe":      "90'DA 50 METRE FARK",
        "carpma":      "65 KM/H İLE ORADASIN",
        "kural":       "BU DERSİN SORDUĞU SAYI",
    }[ad]


def _bec_aciklama(ad):
    return {
        "varsayim":    "ders 08·18·19·20·30 bu sayıdan çıkıyor",
        "hazir":       "kuru asfalt · küçük örneklemler",
        "hazirliksiz": "onda dokuzunun geçtiği eşik",
        "mesafe":      "aynı hız, aynı mesafe, başka yavaşlama",
        "carpma":      "7,0'a göre bıraktığın mesafede",
        "kural":       "bir kısmı sende, bir kısmı donanımda",
    }[ad]


def kare_beceri3b(t):
    """Serinin 7,0 m/s2 varsayimini olculmus degerlerle karsilastirir."""
    anahtar, faz_bas = bec_evre(t)
    gosterge, fren_lambasi = BEC_NOKTA[anahtar]
    etiket = _bec_etiket(anahtar)
    aciklama = _bec_aciklama(anahtar)

    def _sy(x, n=1):
        """Turkce ondalik. YALNIZ sayiya uygulaniyor ki cumle sonundaki
        nokta virgule donmesin (ders 29'da donmustu)."""
        return f"{x:.{n}f}".replace(".", ",")

    yol = bec_yol(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    kay = yol % 8.0
    tek_aci = (yol / adv_motor.ON_R) % (2 * math.pi)

    # --- zemin --------------------------------------------------------------
    # Zemin kameranin ONUNDEN basliyor (z=-16,2): kosesi arkada kalan
    # poligon ters yansir.
    z = -16.2
    while z < 600:
        z2 = z + (4.0 if z < 60 else (18.0 if z < 160 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -16.2
        while zz < 260:
            z2 = zz + 6.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.84, 0.02, zz],
                     [yan * 3.84, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (206, 206, 200), katman=2)
            zz = z2
    for i in range(-3, 44):
        zc = i * 8.0 - kay
        if zc < -16.2:
            continue
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)
    for i in range(-2, 22):
        za = i * 26.0 - (yol % 26.0)
        if za < -14.0:
            continue
        _agac(s, -11.5, za, 5.4, (62, 50, 40), (52, 78, 48))
        _agac(s, 12.2, za + 13.0, 4.8, (62, 50, 40), (58, 84, 52))

    # --- motosiklet ---------------------------------------------------------
    bx = BEC_SERIT
    if anahtar == "kural":
        p = yumusak(max(0.0, min(1.0, (t - faz_bas)
                                 / max(0.1, bec_faz_sonu(faz_bas) - faz_bas))))
        bx = BEC_SERIT + 0.35 * p
    model, _, _ = motosiklet(0.0, tek_aci, 0.0)
    _yolcu(model)
    golge(s, bx, BEC_ILERI, zemin=asfalt, aci=0.0, genis=0.90)
    s.ekle(model, t=[bx, 0.0, BEC_ILERI])

    kamera = Kamera([BEC_X, BEC_H, -BEC_D], [BEC_X, 0.0, BEC_HZ], G, Y,
                    fov=BEC_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # STOP LAMBASI. Fren fazlarinda yaniyor. Kutu olarak eklenince
    # Lambert'ten sonuk cikiyor, o yuzden 2B (ders 30'da da boyle).
    if fren_lambasi:
        kn = kamera.kameraya(np.array([[bx, 0.82, BEC_ILERI - 1.02]]))
        if kn[0, 2] > 0.3:
            sx, sy = kamera.ekrana(kn)[0]
            d.ellipse([sx - 34, sy - 21, sx + 34, sy + 21],
                      fill=(246, 64, 48, 70))
            d.ellipse([sx - 22, sy - 13, sx + 22, sy + 13],
                      fill=(246, 64, 48, 236))

    # ROZET. Ders 32'de olculdu: adim yazisi kutusunun ustu SABIT DEGIL,
    # satir sayisina gore 1235 ile 1326 arasinda geziyor. 1150-1196 her
    # ihtimalde temiz kaliyor.
    rozet = "sahne canlandırma — 7,0 ve 1,0 sn varsayım"
    fo = s2.font(24)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1150, 54 + rw + 32, 1196], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (70, 1154), rozet, 24, (176, 182, 190))

    # --- ust etiket ---------------------------------------------------------
    ust_renk = KIRMIZI if anahtar in ("hazirliksiz", "mesafe", "carpma") \
        else TURUNCU
    if anahtar == "kural":
        ust_renk = YESIL
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # --- panel --------------------------------------------------------------
    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    # "hepsi olcum" yaziyordu - ALTI FAZIN ALTISINDA. Ayni karede panel
    # "7,0'i ben koydum, olcmedim" diyordu. Dogrudan ic celiski: 7,0 ve
    # 1,0 sn benim varsayimlarim, oteki butun sayilar olcum.
    s2.yazi(d, (px + 24, py + 12),
            f"ölçümler kaynaklı · {_sy(BEC_A_SERI, 1)} ve "
            f"{_sy(BEC_TEPKI, 1)} sn varsayım · kuru asfalt", 24,
            (142, 150, 160))
    ic = px + 28
    genis = pw - 56
    r_alt, r_ust = bec_rose_bant()

    if gosterge == "varsayim":
        s2.yazi(d, (ic, py + 46), "SERİNİN TEK SAYISI", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 78), f"{_sy(BEC_A_SERI, 1)}", 76, TURUNCU)
        s2.yazi(d, (ic + 170, py + 102), "m/s² · "
                f"{_sy(BEC_A_SERI / BEC_YERCEKIMI, 2)} g", 36, KREM)
        s2.yazi(d, (ic, py + 176),
                "Ders 18'in 27,7 metresi, ders 20'nin 7,1 metresi, ders",
                26, KREM)
        s2.yazi(d, (ic, py + 208),
                "30'un bütün payı buradan. Ben koydum, ölçmedim.", 26, KREM)
        s2.yazi(d, (ic, py + 244),
                f"Derleme sıradan frenli motosiklet için {_sy(BEC_ROSE_ORTA, 2)}"
                f" ± {_sy(BEC_ROSE_PAY, 2)} g veriyor;", 26, (176, 182, 190))
        s2.yazi(d, (ic, py + 276),
                f"{_sy(BEC_A_SERI, 1)} o bandın üst yarısında — yani iyimser.",
                26, (236, 198, 70))
        s2.yazi(d, (ic, py + 310),
                "Seride tek varsayım da değil: ders 23-29 8,23 kullanıyor;",
                24, (176, 182, 190))
        s2.yazi(d, (ic, py + 342),
                "ders 30 bu çelişkiyi zaten işaretlemişti.", 24,
                (176, 182, 190))

    elif gosterge == "merdiven":
        s2.yazi(d, (ic, py + 44), "KURU ASFALT · m/s²", 24, (150, 155, 162))
        # CUBUK ic+350'DE BASLIYOR, 300'de degil: 24 puntoda en uzun
        # etiket ("deneyimli, kendi motoru") 330 px, yani 300'de basayan
        # cubuk onu ortuyordu. Olculdu, goz karariyla secilmedi.
        tam = genis - 380.0
        en_buyuk = max(a for _, a, _ in BEC_MERDIVEN)
        for i, (ad, a, _k) in enumerate(BEC_MERDIVEN):
            yy = py + 74 + i * 42
            seri = ad.startswith("SERİ")
            renk = TURUNCU if seri else (
                KIRMIZI if a <= BEC_A_TABAN else (150, 158, 168))
            s2.yazi(d, (ic, yy + 2), ad, 24,
                    KREM if seri else (176, 182, 190))
            uz = max(8.0, tam * (a / en_buyuk))
            _bec_cubuk(d, ic + 350, yy, ic + 350 + uz, yy + 30, renk)
            s2.yazi(d, (ic + 362, yy + 2), f"{_sy(a)}", 24, (16, 20, 26))
        s2.yazi(d, (ic, py + 330),
                f"ABS'li motorda {_sy(BEC_A_SERI, 1)}'i geçiyor; kendi "
                f"motorunda 6,6'da kalıyor.", 24, (236, 198, 70))

    elif gosterge == "taban":
        s2.yazi(d, (ic, py + 46), "BEKLENMEDİK ENGEL · 16 SÜRÜCÜ", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 78), f"{_sy(BEC_A_TABAN)}", 76, KIRMIZI)
        s2.yazi(d, (ic + 170, py + 102),
                f"m/s² · {_sy(BEC_A_TABAN / BEC_YERCEKIMI, 2)} g", 36, KREM)
        s2.yazi(d, (ic, py + 178),
                "Bu ortalama DEĞİL: sürücülerin onda dokuzu EN AZ",
                26, (236, 198, 70))
        s2.yazi(d, (ic, py + 212),
                f"{_sy(BEC_A_TABAN)} yaptı. Yani onda biri bunun da ALTINDA "
                f"kaldı —", 26, KREM)
        s2.yazi(d, (ic, py + 246),
                f"{_sy(BEC_A_TABAN)} en kötüsü değil, kötünün eşiği.", 26,
                KREM)
        s2.yazi(d, (ic, py + 286),
                f"Islakta aynı eşik {_sy(BEC_A_ISLAK, 2)} m/s². Örneklem "
                f"küçük: 16 sürücü.", 26, (176, 182, 190))
        s2.yazi(d, (ic, py + 324),
                f"{_sy(BEC_A_SERI, 1)} varsayım, {_sy(BEC_A_TABAN)} bir "
                f"yüzdelik: AYNI CİNSTEN İKİ SAYI DEĞİL.", 24,
                (236, 198, 70))

    elif gosterge == "tablo":
        s2.yazi(d, (ic, py + 46), "DURMA MESAFESİ · TEPKİ + FREN", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 82), "hız", 24, (150, 155, 162))
        s2.yazi(d, (ic + 150, py + 82), f"{_sy(BEC_A_SERI, 1)} ile", 24,
                (150, 155, 162))
        s2.yazi(d, (ic + 400, py + 82), f"{_sy(BEC_A_TABAN)} ile", 24,
                (150, 155, 162))
        s2.yazi(d, (ic + 660, py + 82), "fark", 24, (150, 155, 162))
        for i, kmh in enumerate((50, 70, 90, 110)):
            yy = py + 116 + i * 38
            vurgu = (kmh == 90)
            renk = KREM if vurgu else (176, 182, 190)
            t7, f7 = bec_dur(kmh, BEC_A_SERI)
            t3, f3 = bec_dur(kmh, BEC_A_TABAN)
            s2.yazi(d, (ic, yy), f"{kmh}", 26, renk)
            s2.yazi(d, (ic + 150, yy), f"{_sy(t7 + f7)} m", 26, renk)
            s2.yazi(d, (ic + 400, yy), f"{_sy(t3 + f3)} m", 26,
                    KIRMIZI if vurgu else renk)
            s2.yazi(d, (ic + 660, yy), f"+{_sy(t3 + f3 - t7 - f7)} m", 26,
                    renk)
        s2.yazi(d, (ic, py + 282),
                "Tepki ikisinde de aynı; büyüyen şey yalnız fren mesafesi.",
                26, (176, 182, 190))
        s2.yazi(d, (ic, py + 320),
                "90'da tepkinin payı %36'dan %21'e düşüyor.", 26,
                (236, 198, 70))

    elif gosterge == "carpma":
        t7, f7 = bec_dur(BEC_V, BEC_A_SERI)
        mes = t7 + f7
        vc = bec_carpma(BEC_V, mes, BEC_A_TABAN)
        s2.yazi(d, (ic, py + 46),
                f"{BEC_V:.0f} KM/H · {_sy(BEC_A_SERI, 1)}'A GÖRE BIRAKILAN "
                f"{_sy(mes)} METRE", 24, (150, 155, 162))
        # TAM = 420, 670 degil: cubuk ic+170'te basliyor ve yazisi
        # cubugun SAGINDA duruyor. 670'te 65,4'luk cubuk 747'de bitiyor,
        # 326 px'lik yazi 1087'ye uzaniyordu - panelin sag ic kenari 990,
        # yani 97 px tasma. Olculdu (olcum/tasma33.py).
        tam = 420.0
        for i, (ad, deger, renk, yazi) in enumerate(
                ((f"{_sy(BEC_A_SERI, 1)} ile", 0.0, (90, 170, 110),
                  "0 km/h · tam durdun"),
                 (f"{_sy(BEC_A_TABAN)} ile", vc, KIRMIZI,
                  f"{_sy(vc)} km/h ile oradasın"))):
            yy = py + 84 + i * 52
            s2.yazi(d, (ic, yy + 2), ad, 26, (176, 182, 190))
            uz = max(8.0, tam * (deger / BEC_V)) if deger > 0 else 10.0
            _bec_cubuk(d, ic + 170, yy, ic + 170 + uz, yy + 36, renk)
            s2.yazi(d, (ic + 170 + uz + 14, yy + 2), yazi, 26, renk)
        s2.yazi(d, (ic, py + 204),
                "Aynı noktaya aynı hızla geldin, aynı anda frene bastın.",
                26, KREM)
        s2.yazi(d, (ic, py + 238),
                f"{_sy(mes)} metre {_sy(BEC_V, 0)} için yeterliydi — "
                f"{_sy(BEC_A_SERI, 1)} ile.", 26, KREM)
        s2.yazi(d, (ic, py + 272),
                f"{_sy(BEC_A_TABAN)} ile aynı metrede {_sy(vc)} km/h "
                f"kalıyor.", 26, KIRMIZI)
        s2.yazi(d, (ic, py + 308),
                "Farkı yiyen fren ivmesi: bir kısmı kolunda, bir kısmı ABS'te,",
                24, (176, 182, 190))
        s2.yazi(d, (ic, py + 340),
                "lastikte, yükte. Bu ders kolundaki kısmı soruyor.", 24,
                (176, 182, 190))

    else:   # kural
        s2.yazi(d, (ic, py + 46), "KURAL · VE NE SÖYLEMEDİĞİ", 24,
                (150, 155, 162))
        satirlar = (
            "Ders 30 cetvelde 0,20 ölçtü; yoldaki 1,0 hâlâ varsayım.",
            "Tavanın var ve sen onun altındasın — pratik yaklaştırır.",
            f"3,3 → 6,6 kısmı pratikle; 6,6 → {_sy(7.8)} kısmı ABS'le kapanıyor.",
            "Ölçene kadar küçüğüyle hesapla: daha çok mesafe bırak.",
            "Nasıl yapılacağı ders 01'de: sık, kapma; yük öne otursun.",
        )
        for i, satir in enumerate(satirlar):
            s2.yazi(d, (ic, py + 80 + i * 42), satir, 26,
                    KREM if i < 4 else (176, 182, 190))
        s2.yazi(d, (ic, py + 296),
                "Metreleri fizik verir, o sayıyı sen verirsin.", 28, YESIL)
        s2.yazi(d, (ic, py + 336),
                f"Ölçülen rakamların hiçbiri benim değil; "
                f"{_sy(BEC_A_SERI, 1)} ve {_sy(BEC_TEPKI, 1)} sn benim.",
                24, (236, 198, 70))

    return im



# ===========================================================================
# DERS 34 · BEKLEME SAHNESI
# ---------------------------------------------------------------------------
# Seride 33 ders var ve hicbiri DURDUGUNDA ne oldugunu anlatmiyor. Ders 13
# gecerken "arkandan yapisan varsa kendi onundeki mesafeni ac" diyor, ama o
# da HAREKET HALINDE. Bu ders motosiklet dururken arkadan gelen araci
# anlatiyor.
#
# KAMERA GERIYE BAKIYOR. Serinin alisilmis takip kamerasi motosikletin
# ARKASINDA durup ONE bakar; bu derste tehdit arkada oldugu icin o kamera
# arabayi kendi arkasinda birakirdi. Bu yuzden kamera motosikletin ONUNE
# (+z) koyulup GERIYE (-z) bakiyor: motosikleti onden, arkasindan gelen
# arabayi da ustunde goruyoruz.
#
# PORTRE KADRAJ YAN GORUSE IZIN VERMIYOR: 1080x1920'de dar olan eksen YATAY.
# Yola dik bir yan gorus 16 metreden ancak ~10 metrelik bir z dilimi
# gosteriyor, yani yaklasan araba kadraja hic girmiyordu. Derinligin ekranda
# DIKEY eksene dustugu, yani yol boyu bakan bir kamera gerekiyor.
#
# MESAFE KARSILASTIRMASI YINE PANELDE (ders 32 ve 33'te konan kural). Tek
# istisna 5 metrelik CIKIS BANDI: o mesafe motosiklet ile kameranin ARASINDA
# kaliyor, yani kadrajin on planinda, panelin alti. Bu kameranin durustce
# gosterebildigi tek mesafe o.
#
# CARPISMA GOSTERILMIYOR. Araba yaklasip kisa bir boslukta duruyor ve orada
# kaliyor; bek_araba_z saf fonksiyon (ders 29'da birikimli global olcumu
# kirletmisti).

# --- olculen degerler (BIRINCIL KAYNAKTAN DOGRULANDI) ----------------------
# 100-Car Study, NHTSA DOT HS 810 593. Lead-vehicle (arkadan carpma)
# kazalari: 15 adet. s. 6718-6720'de yazili - 7'sinde carpilan arac 2
# saniyeden UZUN, 8'inde 2 saniyeden KISA suredir duruyordu. Yani 15'inde
# de carpilan arac DURUYORDU; hicbiri hareket halinde degildi. Dersin
# omurgasi bu.
BEK_DURAN_TOP = 15       # lead-vehicle kazasi
BEK_DURAN_2SN = 7        # carpilan arac >2 sn duruyordu
BEK_DURAN_KISA = 8       # carpilan arac <2 sn duruyordu
BEK_ARKADAN = 14         # 15'in 14'u arkadan carpma, 1'i yoldan cikma
# RAPOR KENDI ICINDE BIR VAKA TUTARSIZ. Ayni paragraf (s. 6718-6722) once
# 7 + 8 = 15 diyor, sonra "The final crash was precipitated by a lane
# change" diye ekliyor - yani 15'i dolduran sayimdan sonra bir vaka daha
# sayiyor. Bu yuzden "15'inin 15'inde de duruyordu" DENMIYOR; guvenli
# okuma EN AZ 14. Ayrica "Of the 15 lead-vehicle crashes, 14 were a
# rear-end strike, and 1 was a road departure" (lead vehicle yine duruyor,
# surucu direksiyon kirip diregi vuruyor).
BEK_DURAN_EN_AZ = 14     # guvenli alt sinir
BEK_DAGINIK_N = 14       # 14/15 = %93 - "inattention to the forward road"
BEK_TEPKISIZ_N = 7       # 7/15 = %47 - hic kacinma hareketi yok
# ONCEKI SURUMDE %47 "kaza yapan surucunun" diye yazilmisti: YANLIS PAYDA.
# Tablo 5.10 BUTUN kazalar icin 19/69 = %27,5 veriyor. %47 yalniz o 15
# arkadan carpma kazasinin orani. Bu ders arkadan carpmayi anlattigi icin
# dogru alt kume o, ama ifade kapsami soylemek zorunda.
BEK_TUM_N, BEK_TUM_TEPKISIZ = 69, 19    # butun kazalar · Tablo 5.10
# %87 ONCEKI SURUMDE KULLANILMISTI ve birincil kaynaktan dogrulanamadi.
# Dogrulanan rakam %93 (14/15), s. 6724: "Ninety-three percent of these
# crashes were categorized as having inattention to the forward road as a
# contributing factor".
BEK_T_KOR = 4.6          # sn - 6 SANIYELIK ARALIKTA TOPLAM (kesintisiz DEGIL)
BEK_T_PENCERE = 6.0      # sn - olcumun aralig
# Olson, Hanowski, Hickman, Bocanegra 2009, FMCSA-RRR-09-042, s. 1060:
# "texting ... had the longest duration of eyes off forward roadway (4.6 s
# over a 6-s interval)". 203 AGIR ARAC (kamyon) surucusu. Onceki surum
# bunu kesintisiz tek bakis gibi kullaniyordu; degil. Bu yuzden "pay 1,64
# saniye" iddiasi KALDIRILDI: kesintisiz 4,6 saniyelik bir pencere garanti
# degil.
BEK_A_ARABA = 8.50       # m/s2 - ABS'li binek, kuru asfalt
BEK_AR_ALT, BEK_AR_UST = 7.00, 10.00
# Slepanek 2018, European Scientific Journal 14(9), Honda CBR 1000 F.
# 1. olcum 1. vites 2,6 m/s2 (s. 236); 4. olcumde 2,8. Makalenin kendi
# bulgusu TOPLAM ortalama 1,8-2,2 m/s2. Onceki surum yazari Walus diye
# anmisti: YANLIS.
BEK_A_KACIS = 2.60       # m/s2 - 1. olcum, 1. vites
BEK_A_TOPLAM = 1.80      # m/s2 - ayni olcumun toplam ortalamasi
# 1,7 ve 6,5 Slepanek'in OLCUMU DEGIL: Kasanicky & Kohut 2000'den alinti
# (s. 55-56, 71). Etiketleri bunu yaziyor.
BEK_KAC_ALT, BEK_KAC_UST = 1.70, 6.50   # alinti: yavas - hizli kalkis

# --- serinin varsayimlari (OLCUM DEGIL) ------------------------------------
BEK_TEPKI = 1.0          # sn - ders 18/30/33'un varsayimi
BEK_S_HEDEF = 5.0        # m - BENIM sectigim cikis mesafesi

# --- kadraj ----------------------------------------------------------------
BEK_SERIT = FREN_SERIT   # sag seritte; orta cizgide ASLA
BEK_X, BEK_H, BEK_D = BEK_SERIT + 1.15, 6.2, 13.5   # kamera: motorun ONUNDE
BEK_HZ, BEK_FOV = -14.0, 34.0                       # hedef: GERIYE
BEK_ILERI = 0.0          # motosiklet z = 0'da DURUYOR
BEK_AR_BAS, BEK_AR_SON = -18.0, -9.5   # arabanin yaklasma araligi
# Son bosluk -7,2 idi: bu kamerada araba motosikletin tam uzerine
# oturuyor ve carpmis gibi duruyordu. 9,5 metrede arada gorunur bir
# bosluk kaliyor.
BEK_KARSI_V = 50.0       # km/h - karsi seritte akan trafigin hizi
# ONCE -62, SONRA -30 DENENDI; IKISINDE DE ARABA ILK FAZLARDA YOKTU.
# Sebep geometrik: ufuk cizgisi ekran y 532'de, yani PANELIN ICINDE
# (462-846). Kameranin asagi bakis acisi ne olursa olsun ufuk ya panelin
# icinde ya ustunde kaliyor - yani uzak yol bu kadrajda gorunmuyor.
# Panelin ALTINDA kalan temiz bant OLCULDU (olcum/tasma34.py): zemin
# noktalari z = -5,9 ile -19,6 arasinda gorunuyor, yani motosikletin
# arkasinda YALNIZCA 13,7 METRE yol. Dersin konustugu 64 metre bu
# kadraja SIGMIYOR ve sigdirilamaz; panel bunu yaziyor.
BEK_GORUNUR_YOL = 13.7   # m - olculdu, goz karariyla degil


def bek_durma(kmh, a=BEK_A_ARABA, t=BEK_TEPKI):
    """(tepki yolu, fren yolu) - metre."""
    v = kmh / 3.6
    return v * t, v * v / (2.0 * a)


def bek_kor_yol(kmh):
    """4,6 saniyede alinan yol (m). DIKKAT: o 4,6 saniye 6 saniyelik
    aralikta TOPLAM, kesintisiz degil - yol da parca parca aliniyor."""
    return (kmh / 3.6) * BEK_T_KOR


def bek_kacis_sn(s=BEK_S_HEDEF, a=BEK_A_KACIS):
    """Duragan motosikletin s metre ileri gitmesi kac saniye surer."""
    return BEK_TEPKI + math.sqrt(2.0 * s / a)


def bek_kacis_hizi(s=BEK_S_HEDEF, a=BEK_A_KACIS):
    """s metre sonunda ulasilan hiz (km/h)."""
    return math.sqrt(2.0 * a * s) * 3.6


def bek_carpma_hizi(kmh, s=BEK_S_HEDEF, a=BEK_A_KACIS):
    """Kapanma hizi: arabanin hizi eksi senin ulastigin hiz."""
    return max(0.0, kmh - bek_kacis_hizi(s, a))


# bek_pay() KALDIRILDI. "4,6 - 2,96 = 1,64 saniye pay" iddiasi, 4,6'nin
# kesintisiz bir pencere oldugunu varsayiyordu; birincil kaynak bunun 6
# saniyelik aralikta TOPLAM oldugunu yaziyor. Boyle bir cikarma yapilamaz.

BEK_NOKTA = {
    "durana":  "durana",
    "dikkat":  "dikkat",
    "kor":     "korleme",
    "kacis":   "kacis",
    "hiz":     "hiz",
    "kural":   "kural",
}
BEK_FAZ = [(4.0, "durana")]


def bek_faz_ayarla(metin):
    """'4:tepki, 12:kor, ...' -> BEK_FAZ"""
    global BEK_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        parca = parca.strip()
        if not parca:
            continue
        z, _, ad = parca.partition(":")
        ad = ad.strip()
        if ad not in BEK_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen bekleme noktasi '{ad}'")
        f.append((float(z), ad))
    if f:
        BEK_FAZ = sorted(f)


def bek_evre(t):
    ad, bas = BEK_FAZ[0][1], BEK_FAZ[0][0]
    for z, a in BEK_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def bek_faz_sonu(bas):
    for z, _ in BEK_FAZ:
        if z > bas:
            return z
    return bas + 10.0


def bek_araba_z(t, sure=55.0):
    """Arabanin z'si - SAF fonksiyon, birikimli global yok.

    Yaklasma 'kacis' fazina kadar surer, sonra arabanin yeri sabitlenir:
    bundan sonra acilan boslugu MOTOSIKLET aciyor, araba degil. Oran
    0,62 idi - araba butun video boyunca yavasca yaklasiyordu ve kontak
    sayfasinda sekiz karede de ayni buyuklukte duruyordu, yani kapanma
    HIC GORUNMUYORDU. Carpisma gosterilmiyor."""
    p = max(0.0, min(1.0, t / (0.38 * sure)))
    return BEK_AR_BAS + (BEK_AR_SON - BEK_AR_BAS) * yumusak(p)


def _bek_etiket(ad):
    return {
        "durana":  "ÇARPILAN ARAÇ DURUYORDU",
        "dikkat":  "ARKANDAKİ FREN YAPMAYABİLİR",
        "kor":     "6 SANİYENİN 4,6'SI YOLDA DEĞİL",
        "kacis":   "ÇIKIŞ 3 SANİYE SÜRÜYOR",
        "hiz":     "5 METRE NE KAZANDIRIYOR",
        "kural":   "BU DERSİN KURALI",
    }[ad]


def _bek_aciklama(ad):
    return {
        "durana":  "15 kazanın en az 14'ünde · 100-Car, NHTSA",
        "dikkat":  "aynı 15 kaza · dikkat ve tepki",
        "kor":     "6 saniyelik aralıkta TOPLAM, kesintisiz değil",
        "kacis":   "ölçülen 1. vites ivmesi · 2,6 m/s²",
        "hiz":     "kapanma hızı düşüyor, tehlike bitmiyor",
        "kural":   "durduğunda da sürüyorsun",
    }[ad]


def _bek_cubuk(d, x0, y0, x1, y1, renk):
    """Panel cubugu. TEK KAPI: olcum/tasma34.py bu fonksiyonu sararak
    cubuklarin kutusunu ogreniyor. Ders 33'te ogrenildi ki yazi-yazi
    taramasi cubugun altinda kalan etiketi GOREMIYOR."""
    d.rounded_rectangle([x0, y0, x1, y1], 6, fill=renk)


def bek_kacis_bas():
    """'kacis' fazi kacinci saniyede basliyor (yoksa None)."""
    for z, ad in BEK_FAZ:
        if ad == "kacis":
            return z
    return None


def bek_moto_z(t):
    """Motosikletin z'si - SAF fonksiyon.

    YOLA BOYALI BANT DENENDI VE BIRAKILDI. Cikis mesafesi motosikletin
    ONUNDE, yani kamera ile motosikletin ARASINDA kaliyor; bu kamerada o
    bolge ekran y 1415-1852'ye dusuyor, yani ADIM YAZISI KUTUSUNUN altina.
    Kontak sayfasinda bandin yalnizca kesik bir sarI kosesi gorunuyordu.
    Kameranin onune dusen her mesafe ayni yere duser, yani bu kadrajda
    ileri mesafe YOLA CIZILEMEZ.

    Bunun yerine mesafeyi motosikletin KENDISI gosteriyor: 'kacis' fazi
    baslayinca once BEK_TEPKI kadar hic kimildamiyor (varsayilan tepki
    suresi), sonra OLCULEN ivmeyle (2,6 m/s2) hizlanip 5 metrede duruyor.
    Yani ekranda akan sey dersin hesabinin ta kendisi."""
    bas = bek_kacis_bas()
    if bas is None or t <= bas + BEK_TEPKI:
        return 0.0
    dt = t - bas - BEK_TEPKI
    return min(BEK_S_HEDEF, 0.5 * BEK_A_KACIS * dt * dt)


def kare_bekleme3b(t):
    """Duran motosiklet, arkadan yaklasan araba; sayilar panelde."""
    anahtar, faz_bas = bek_evre(t)
    gosterge = BEK_NOKTA[anahtar]
    etiket = _bek_etiket(anahtar)
    aciklama = _bek_aciklama(anahtar)

    def _sy(x, n=1):
        """Turkce ondalik. Yalniz SAYIYA uygulaniyor ki cumle sonundaki
        nokta virgule donmesin (ders 29'da donmustu)."""
        return f"{x:.{n}f}".replace(".", ",")

    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # --- zemin --------------------------------------------------------------
    # Kamera +z'de ve GERIYE bakiyor, yani zemin z = +20'den -260'a kadar
    # gerekiyor. Yol DUZ: bu derste viraj yok.
    z = 20.0
    while z > -260.0:
        z2 = z - (4.0 if z > -60 else (18.0 if z > -160 else 50.0))
        s.yuzey([[-95, 0, z2], [95, 0, z2], [95, 0, z], [-95, 0, z]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z2], [4.2, 0.01, z2], [4.2, 0.01, z],
                 [-4.2, 0.01, z]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = 20.0
        while zz > -170.0:
            z2 = zz - 6.0
            s.yuzey([[yan * 4.0, 0.02, z2], [yan * 3.84, 0.02, z2],
                     [yan * 3.84, 0.02, zz], [yan * 4.0, 0.02, zz]],
                    (206, 206, 200), katman=2)
            zz = z2
    # Orta cizgi kesikleri SABIT: motosiklet duruyor, yol akmiyor. Serinin
    # oteki sahnelerinde kayan kesikler hiz duygusu veriyor; burada tam
    # tersi gerekiyor - durdugumuz okunmali.
    for i in range(-30, 4):
        zc = i * 8.0
        if zc > 20.0:
            continue
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)
    for i in range(-9, 2):
        za = i * 26.0
        _agac(s, -11.5, za, 5.4, (62, 50, 40), (52, 78, 48))
        _agac(s, 12.2, za - 13.0, 4.8, (62, 50, 40), (58, 84, 52))

    # --- karsi seritte akan trafik ------------------------------------------
    # SAHNE BILEREK DURGUN: motosiklet duruyor, yol akmiyor, araba da 21.
    # saniyede duruyor. Yalniz kamera salinimiyla olcum 23,4 saniyeden
    # sonra ardisik karelerde 425 piksel fark buluyordu - 1080x440'lik
    # bandin binde birinden azi, yani pratikte donmus goruntu. Karsi
    # seritte akan trafik hem gercekci (kuyrukta beklerken karsi yon
    # akiyor) hem de hareketi UYDURMUYOR: bizim durdugumuz bilgisi
    # bozulmuyor, cunku akan araclar oteki seritte.
    for i in range(3):
        kz = 18.0 - ((BEK_KARSI_V / 3.6 * t + i * 21.0) % 63.0)
        _araba(s, -BEK_SERIT, kz, (62, 78, 112), yon=-1)

    # --- yaklasan araba -----------------------------------------------------
    # yon=+1: arabanin onu +z'ye, yani motosiklete bakiyor.
    arz = bek_araba_z(t)
    _araba(s, BEK_SERIT, arz, (150, 62, 58), yon=1)

    # --- motosiklet ---------------------------------------------------------
    # Duruyorken tekerlek acisi SABIT ve fren = 1 (fren tutuluyor).
    # Stop lambasi modelin ARKASINDA, yani bu kadrajda GORUNMUYOR -
    # kamera onden bakiyor. Yine de dogru durum: fren tutan bir
    # motosikletin on catali cokuk durur. 'kacis' fazinda fren
    # birakiliyor ve tekerlek ALDIGI YOLA gore donuyor.
    mz = bek_moto_z(t)
    kacti = mz > 1e-6
    tek_aci = (mz / adv_motor.ON_R) % (2 * math.pi) if kacti else 0.0
    model, _, _ = motosiklet(0.0 if kacti else 1.0, tek_aci, 0.0)
    golge(s, BEK_SERIT, BEK_ILERI + mz, zemin=asfalt, aci=0.0, genis=0.90)
    s.ekle(model, t=[BEK_SERIT, 0.0, BEK_ILERI + mz])

    # KAMERA MOTOSIKLETLE BIRLIKTE ILERLIYOR. Sabit kamerada motosiklet
    # 5 metre yaklasinca (13,5 -> 8,5 m) kadraji dolduruyor ve alttan
    # kirpiliyordu: videonun yarisinda ekranda yalniz kask kaliyordu.
    # Kamera takip edince motosikletin boyu sabit kaliyor ve arabanin
    # KUCULMESI aciliyor - yani acilan bosluk goruluyor.
    # HAFIF SALINIM. Bu sahnede motosiklet duruyor, yol akmiyor, araba da
    # 21. saniyede duruyor: olcum (olcum/tam34.py) 23,4 saniyeden sonra
    # 104 ARDISIK KAREYI BIREBIR AYNI buldu, yani videonun son 31 saniyesi
    # donmus bir fotograf. Serinin oteki sahnelerinde de kullanilan
    # salinim kadraji canli tutuyor; hareket uydurmuyor, yalnizca kamera
    # elde tutulmus gibi duruyor.
    sal_x = 0.20 * math.sin(t * 0.47)
    sal_y = 0.10 * math.sin(t * 0.31 + 1.1)
    kamera = Kamera([BEK_X + sal_x, BEK_H + sal_y, BEK_D + mz],
                    [BEK_SERIT, 0.0, BEK_HZ + mz], G, Y, fov=BEK_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # --- kacis sayaci -------------------------------------------------------
    # Motosiklet kimildarken kac metre aldigini yaziyor; yoksa ileri
    # hareket ekranda "biraz buyudu" diye okunuyor, metre olarak degil.
    if kacti and anahtar in ("kacis", "hiz"):
        metin = f"çıkış {_sy(mz)} / {_sy(BEK_S_HEDEF)} m"
        fo = s2.font(26)
        tw = d.textlength(metin, font=fo)
        d.rounded_rectangle([54, 1092, 54 + tw + 32, 1138], 10,
                            fill=(0, 0, 0, 216), outline=(236, 198, 70),
                            width=2)
        s2.yazi(d, (70, 1096), metin, 26, (236, 198, 70))

    # --- kamera rozeti ------------------------------------------------------
    # BU DERSTE ZORUNLU: kamera motosikletin ONUNDE, 6 metre yukarida ve
    # geriye bakiyor. Surucu arkayi boyle gormuyor - aynadan, dar bir
    # pencereden goruyor. Dersin butun iddiasi "aynaya bakmak" uzerine
    # kurulu oldugu icin kameranin ayna OLMADIGI yazmali.
    # ROZET YONU DE SOYLUYOR. Ilk surumde yalniz "aynadan gorunen bu
    # degil" yaziyordu; kontak sayfasinda kamera geriye baktigi icin
    # ARKADAKI araba ekranda motosikletin USTUNDE, yani "onunde" gibi
    # okunuyordu - izleyici kirmizi araca carpmak uzere oldugumuzu
    # sanabilir. Yon artik yazili.
    rozet = "kamera geriye bakıyor — kırmızı araç ARKANDA"
    fo = s2.font(24)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1150, 54 + rw + 32, 1196], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (70, 1154), rozet, 24, (176, 182, 190))

    # --- ust etiket ---------------------------------------------------------
    ust_renk = KIRMIZI if anahtar in ("durana", "dikkat", "kor") else TURUNCU
    if anahtar == "kural":
        ust_renk = YESIL
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # --- panel --------------------------------------------------------------
    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 24, py + 12),
            f"varsayım: tepki {_sy(BEK_TEPKI, 1)} sn · çıkış "
            f"{_sy(BEK_S_HEDEF)} m (ikisi de ölçüm değil)", 24,
            (142, 150, 160))
    ic = px + 28
    genis = pw - 56
    kacis = bek_kacis_sn()

    if gosterge == "durana":
        s2.yazi(d, (ic, py + 46),
                "15 KAZADA ÇARPILAN ARAÇ NE YAPIYORDU", 24,
                (150, 155, 162))
        tam = genis - 430.0
        for i, (ad, n, renk) in enumerate(
                (("2 sn'den UZUN durdu", BEK_DURAN_2SN, KIRMIZI),
                 ("2 sn'den KISA durdu", BEK_DURAN_KISA, TURUNCU))):
            yy = py + 80 + i * 46
            s2.yazi(d, (ic, yy + 2), ad, 26, (176, 182, 190))
            uz = tam * (n / float(BEK_DURAN_TOP))
            _bek_cubuk(d, ic + 360, yy, ic + 360 + uz, yy + 34, renk)
            s2.yazi(d, (ic + 372, yy + 1), f"{n} / {BEK_DURAN_TOP}", 26,
                    (16, 20, 26))
        s2.yazi(d, (ic, py + 178),
                f"Hiçbirinde hareket halinde olduğu yazmıyor: en az "
                f"{BEK_DURAN_EN_AZ}'ünde", 26, KREM)
        s2.yazi(d, (ic, py + 212),
                "çarpılan araç DURUYORDU. Durmak kazanın koşulu.", 26, KREM)
        s2.yazi(d, (ic, py + 252),
                "RAPOR BİR VAKADA KENDİYLE ÇELİŞİYOR: 7+8=15 diyor, sonra",
                24, (236, 198, 70))
        s2.yazi(d, (ic, py + 282),
                "\"sonuncusu şerit değişiminden\" diye ekliyor. O yüzden", 24,
                (236, 198, 70))
        s2.yazi(d, (ic, py + 312),
                "\"15'inin 15'i\" demiyorum; güvenli okuma en az 14.", 24,
                (236, 198, 70))
        s2.yazi(d, (ic, py + 348),
                "100-Car · NHTSA, DOT HS 810 593, s. 74 · 15 kaza, ABD.",
                24, (176, 182, 190))

    elif gosterge == "dikkat":
        s2.yazi(d, (ic, py + 46), "O 15 KAZADA SÜRÜCÜ NE YAPTI", 24,
                (150, 155, 162))
        tam = genis - 380.0
        for i, (ad, pay_, payda, renk) in enumerate(
                (("DİKKAT YOLDA DEĞİL", BEK_DAGINIK_N, BEK_DURAN_TOP,
                  TURUNCU),
                 ("HİÇ TEPKİ YOK", BEK_TEPKISIZ_N, BEK_DURAN_TOP, KIRMIZI))):
            yy = py + 84 + i * 52
            p = pay_ / float(payda)
            s2.yazi(d, (ic, yy + 2), ad, 26, (176, 182, 190))
            _bek_cubuk(d, ic + 330, yy, ic + 330 + tam * p, yy + 36, renk)
            s2.yazi(d, (ic + 342, yy + 2), f"{pay_}/{payda} · %{100 * p:.0f}",
                    26, (16, 20, 26))
        s2.yazi(d, (ic, py + 200),
                "Dikkati yolda olmayan 14, hiçbir kaçınma hareketi", 26, KREM)
        s2.yazi(d, (ic, py + 234),
                "yapmayan 7 sürücü. Fren yok, direksiyon yok.", 26, KREM)
        s2.yazi(d, (ic, py + 272),
                f"Bu oranlar o 15 kazanın; BÜTÜN kazalarda tepkisizlik "
                f"%{_sy(100.0 * BEK_TUM_TEPKISIZ / BEK_TUM_N)}", 24,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 302),
                f"({BEK_TUM_TEPKISIZ}/{BEK_TUM_N}, Tablo 5.10). Payda aynı "
                f"değil.", 24, (176, 182, 190))
        s2.yazi(d, (ic, py + 338),
                "100 araç, 3,2 milyon km (2 milyon mil), ABD.", 24,
                (236, 198, 70))

    elif gosterge == "korleme":
        s2.yazi(d, (ic, py + 46),
                "6 SANİYENİN 4,6'SINDA GÖZ YOLDA DEĞİL", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 84), "hız", 24, (150, 155, 162))
        s2.yazi(d, (ic + 230, py + 84), "4,6 sn'de yol", 24, (150, 155, 162))
        s2.yazi(d, (ic + 560, py + 84), "durma (dikkatli)", 24,
                (150, 155, 162))
        for i, V in enumerate((30, 50, 70, 90)):
            yy = py + 118 + i * 38
            vurgu = (V == 50)
            renk = KREM if vurgu else (176, 182, 190)
            tr, fr = bek_durma(float(V))
            s2.yazi(d, (ic, yy), f"{V} km/h", 26, renk)
            s2.yazi(d, (ic + 230, yy), f"{_sy(bek_kor_yol(float(V)))} m", 26,
                    KIRMIZI if vurgu else renk)
            s2.yazi(d, (ic + 560, yy), f"{_sy(tr + fr)} m", 26, renk)
        s2.yazi(d, (ic, py + 284),
                "DİKKAT: 4,6 sn 6 saniyelik aralıkta TOPLAM — kesintisiz",
                26, (236, 198, 70))
        s2.yazi(d, (ic, py + 316),
                "değil. Yol da parça parça alınıyor, tek seferde değil.",
                26, (236, 198, 70))
        s2.yazi(d, (ic, py + 352),
                "Mesaj yazan AĞIR ARAÇ sürücüsü · Olson ve ark. 2009.", 24,
                (176, 182, 190))

    elif gosterge == "kacis":
        s2.yazi(d, (ic, py + 46),
                f"DURAĞANDAN {_sy(BEK_S_HEDEF)} METRE · KAÇ SANİYE", 24,
                (150, 155, 162))
        tam = genis - 380.0
        en_yavas = bek_kacis_sn(a=BEK_KAC_ALT)
        for i, (ad, a, renk) in enumerate(
                (("yavaş kalkış (alıntı)", BEK_KAC_ALT, (150, 158, 168)),
                 ("ölçülen toplam", BEK_A_TOPLAM, (176, 182, 190)),
                 ("ölçülen 1. vites", BEK_A_KACIS, TURUNCU),
                 ("hızlı kalkış (alıntı)", BEK_KAC_UST, (150, 158, 168)))):
            yy = py + 80 + i * 40
            sn = bek_kacis_sn(a=a)
            s2.yazi(d, (ic, yy + 2), ad, 24, (176, 182, 190))
            uz = max(8.0, tam * (sn / en_yavas))
            _bek_cubuk(d, ic + 300, yy, ic + 300 + uz, yy + 30, renk)
            s2.yazi(d, (ic + 310, yy + 1),
                    f"{_sy(sn, 2)} sn · {_sy(a, 1)} m/s²", 24, (16, 20, 26))
        s2.yazi(d, (ic, py + 248),
                f"Tepki {_sy(BEK_TEPKI, 1)} sn + hareket "
                f"{_sy(kacis - BEK_TEPKI, 2)} sn = {_sy(kacis, 2)} sn.",
                26, KREM)
        s2.yazi(d, (ic, py + 284),
                "Önündeki boşluk yoksa bu satırların hiçbiri geçerli değil.",
                26, KIRMIZI)
        s2.yazi(d, (ic, py + 322),
                "1. vites tek ölçümün değeri; makalenin bulgusu toplam 1,8.",
                24, (236, 198, 70))
        s2.yazi(d, (ic, py + 352),
                "Slepanek 2018, Honda CBR 1000 F · 5 m benim seçimim.", 24,
                (176, 182, 190))

    elif gosterge == "hiz":
        s2.yazi(d, (ic, py + 46), "5 METRE SONUNDA KAPANMA HIZI", 24,
                (150, 155, 162))
        vs = bek_kacis_hizi()
        s2.yazi(d, (ic, py + 80), f"{_sy(vs)}", 72, TURUNCU)
        s2.yazi(d, (ic + 210, py + 104), "km/h'e çıkmış olursun", 32, KREM)
        s2.yazi(d, (ic, py + 178), "arabanın hızı", 24, (150, 155, 162))
        s2.yazi(d, (ic + 300, py + 178), "kapanma", 24, (150, 155, 162))
        s2.yazi(d, (ic + 560, py + 178), "enerji", 24, (150, 155, 162))
        for i, V in enumerate((30.0, 50.0, 70.0)):
            yy = py + 212 + i * 36
            c = bek_carpma_hizi(V)
            oran = (c / V) ** 2
            vurgu = (V == 50.0)
            renk = KREM if vurgu else (176, 182, 190)
            s2.yazi(d, (ic, yy), f"{V:.0f} km/h", 26, renk)
            s2.yazi(d, (ic + 300, yy), f"{_sy(c)} km/h", 26,
                    TURUNCU if vurgu else renk)
            s2.yazi(d, (ic + 560, yy), f"%{100 * oran:.0f}", 26, renk)
        s2.yazi(d, (ic, py + 330),
                "Kapanma hızı düşüyor, çarpma bitmiyor. 5 metre kurtulmak "
                "değil.", 24, (236, 198, 70))

    else:   # kural
        s2.yazi(d, (ic, py + 46), "KURAL · VE NE SÖYLEMEDİĞİ", 24,
                (150, 155, 162))
        satirlar = (
            "Durduğunda sürüş bitmiyor: viteste kal, aynaya bak.",
            "Arkanda biri durana kadar motor hazır beklesin.",
            "Önünde boşluk bırak — kaçacak yerin o boşluk.",
            "Kuyruğun ortasında boşluk yok; o yüzden en arkada kalma.",
            "Garanti pay yok: 4,6 sn kesintisiz değil, parça parça.",
        )
        for i, satir in enumerate(satirlar):
            s2.yazi(d, (ic, py + 84 + i * 42), satir, 26,
                    KREM if i < 3 else (176, 182, 190))
        s2.yazi(d, (ic, py + 300),
                "Bu ders olasılık değil, duruşun kendisini ölçtü.", 26, YESIL)
        s2.yazi(d, (ic, py + 338),
                "en az 14/15, 14/15, 7/15 ABD verisi; 4,6 sn ağır araç.",
                24, (236, 198, 70))

    return im


# ---------------------------------------------------------------------------
# ===========================================================================
# DERS 35 · ANILIK  (sahne: anilik)
# ===========================================================================
# KAYNAK (birincil, tam metin okundu):
#   Terranova, McCall, Perez, "Data-Driven Characterization of Motorcycle
#   Riders' Kinematics and Crash Risk", VTTI/NSTSCE rapor #25-UT-171,
#   5 Agustos 2025.
#   https://vtechworks.lib.vt.edu/items/44bb5538-de12-41b2-bdcb-2428caa7f01f
#
# BULGU, RAPORUN KENDI CUMLESIYLE: "...highlighting longitudinal jerk
# during the initial phase of braking maneuvers as a key indicator of
# risky trips..." ve "...peak values of acceleration and deceleration
# were never significantly different."
#
# Yani ayiran sey frenin SERTLIGI degil, BASLANGICINDAKI ANILIK.
#
# CEKINCE, YINE RAPORUN KENDI CUMLESI: "the current study did not
# directly investigate the possible causes of higher jerk values in CNC
# trips". Yani anilik SEBEP degil, ISARET olabilir: belki gec fark
# ettigin icin ani cekiyorsun. Bu ekranda yaziyor.
#
# SAYI UYDURULMADI. Anilik degerleri raporda yalniz GRAFIKTE (Figure 8,
# 13) var, metinde sayi yok; o yuzden burada da anilik icin m/s³ degeri
# YOK. Ekrana cikan her sayi raporun metninden.
ANI_N = 155                    # katilimci
ANI_AY = 11                    # ortalama ay (1,6 - 18)
ANI_MIL = 400000               # yaklasik mil
ANI_GEZI = 51000               # gezi sayisi (uzeri)
ANI_OLAY, ANI_KAZA, ANI_YAKIN = 101, 23, 78
ANI_OLAY_SUR = 58              # olaya karisan surucu

ANI_TEKRAR = 100               # bootstrap tekrar sayisi
ANI_ILK = 100                  # ilk ceyrekteki anilik: 100 tekrarda 100
ANI_TEPE_IVME = 0              # tepe ivme/yavaslama: HICBIRINDE
ANI_TEPE_ANI = 29              # tepe anilik: 100'de 29
ANI_YATIS = 55                 # en iyi yatis gostergesi: 100'de 55

# Kume merkezleri (122 surucu kumelendi) ve milyon mil basina olay orani
ANI_KUME = (
    ("sportif",  24, 0.12, 0.20, 617, 769),
    ("orta",     40, 0.09, 0.14, 203, 341),
    ("sakin",    58, 0.05, 0.08, 285, 629),
)
ANI_GUNLUK_ORT, ANI_GUNLUK_TEPE = 0.1, 0.2     # g - siradan surusteki fren

ANI_NOKTA = {
    "calisma": "calisma",
    "tepe": "egri",
    "ilk": "egri",
    "yatis": "cubuk",
    "kume": "kume",
    "kural": "kural",
}
ANI_FAZ = [(4.0, "calisma")]

ANI_X, ANI_H, ANI_D = 2.0, 7.0, 17.0
ANI_HZ, ANI_FOV = 6.0, 32.0
ANI_ILERI = 0.9
ANI_SERIT = FREN_SERIT
ANI_V_YOL = 70.0


def ani_faz_ayarla(metin):
    global ANI_FAZ
    yeni = []
    for parca in (metin or "").split(","):
        parca = parca.strip()
        if not parca:
            continue
        t_s, _, ad = parca.partition(":")
        ad = ad.strip()
        if ad not in ANI_NOKTA:
            raise SystemExit(f"anilik: bilinmeyen faz '{ad}'")
        yeni.append((float(t_s), ad))
    if yeni:
        ANI_FAZ = sorted(yeni)


def ani_evre(t):
    anahtar, bas = ANI_FAZ[0][1], ANI_FAZ[0][0]
    for ts, ad in ANI_FAZ:
        if t >= ts:
            anahtar, bas = ad, ts
    return anahtar, bas


def ani_faz_sonu(bas):
    for ts, _ in ANI_FAZ:
        if ts > bas:
            return ts
    return bas + 10.0


def ani_yol(t):
    """Yol sabit hizla akiyor: bu ders bir fren canlandirmasi DEGIL,
    bir olcum dersi. Fren gosterilseydi 'iste boyle fren yap' gibi
    okunurdu; oysa raporun soyledigi sey bir korelasyon."""
    return ANI_V_YOL / 3.6 * t


def _ani_etiket(ad):
    return {
        "calisma": "155 SÜRÜCÜ · 400 BİN MİL",
        "tepe": "SERTLİK AYIRMADI",
        "ilk": "İLK AN AYIRDI",
        "yatis": "YATIŞ ÇOK DAHA ZAYIF",
        "kume": "SAKİN GRUP EN İYİSİ ÇIKMADI",
        "kural": "ANİ ÇEKİYORSAN BU BİR İŞARET",
    }[ad]


def _ani_aciklama(ad):
    return {
        "calisma": "101 olay: 23 kaza, 78 kazaya yakın · VTTI 2025",
        "tepe": "tepe fren değeri 100 denemenin hiçbirinde ayırmadı",
        "ilk": "frenin ilk çeyreği 100 denemenin 100'ünde ayırdı",
        "yatis": "en iyi yatış göstergesi 100'de 55",
        # OLCULDU: uzun hali 28pt'de 1010 px ediyordu, sinir 990.
        "kume": "sakin grup 285, orta grup 203 — saçılma büyük",
        "kural": "çalışma aniliğin SEBEP olduğunu göstermiyor",
    }[ad]


def _ani_egri(d, x0, y0, w, h, keskin, renk, kalin=4):
    """Yavaslama-zaman egrisi. ikisinin TEPESI AYNI, farki baslangicta.

    SEMATIK: raporda anilik yalnizca grafikte var, sayi yok. Bu egri de
    sayi iddia etmiyor; yalniz 'ayni tepe, farkli baslangic' gosteriyor.
    keskin: kucuk = ani basliyor, buyuk = yumusak basliyor.
    """
    nk = []
    adim = 60
    for i in range(adim + 1):
        u = i / float(adim)
        if u < 0.35:
            a = (u / 0.35) ** keskin
        else:
            a = 1.0 - (u - 0.35) / 0.65 * 0.88
        nk.append((x0 + u * w, y0 + h - a * h))
    d.line(nk, fill=renk, width=kalin, joint="curve")
    return nk


def kare_anilik3b(t):
    """Kazaya yakin gezileri ayiran sey: frenin sertligi degil, ilk ani."""
    anahtar, faz_bas = ani_evre(t)
    gosterge = ANI_NOKTA[anahtar]
    etiket = _ani_etiket(anahtar)
    aciklama = _ani_aciklama(anahtar)

    def _sy(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")

    def _bin(n):
        return f"{n:,}".replace(",", ".")

    yol = ani_yol(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    kay = yol % 8.0
    tek_aci = (yol / adv_motor.ON_R) % (2 * math.pi)

    z = -16.2
    while z < 600:
        z2 = z + (4.0 if z < 60 else (18.0 if z < 160 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -16.2
        while zz < 260:
            z2 = zz + 6.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.84, 0.02, zz],
                     [yan * 3.84, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (206, 206, 200), katman=2)
            zz = z2
    for i in range(-3, 44):
        zc = i * 8.0 - kay
        if zc < -16.2:
            continue
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)
    for i in range(-2, 22):
        za = i * 26.0 - (yol % 26.0)
        if za < -14.0:
            continue
        _agac(s, -11.5, za, 5.4, (62, 50, 40), (52, 78, 48))
        _agac(s, 12.2, za + 13.0, 4.8, (62, 50, 40), (58, 84, 52))

    bx = ANI_SERIT
    if anahtar == "kural":
        p = yumusak(max(0.0, min(1.0, (t - faz_bas)
                                 / max(0.1, ani_faz_sonu(faz_bas) - faz_bas))))
        bx = ANI_SERIT + 0.35 * p
    model, _, _ = motosiklet(0.0, tek_aci, 0.0)
    _yolcu(model)
    golge(s, bx, ANI_ILERI, zemin=asfalt, aci=0.0, genis=0.90)
    s.ekle(model, t=[bx, 0.0, ANI_ILERI])

    kamera = Kamera([ANI_X, ANI_H, -ANI_D], [ANI_X, 0.0, ANI_HZ], G, Y,
                    fov=ANI_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # ROZET. Bu derste fren CANLANDIRILMIYOR: rapor bir korelasyon
    # buldu, teknik tarif etmedi. Rozet bunu soyluyor.
    rozet = "sahne canlandırma — ekrandaki sayılar VTTI 2025 raporundan"
    fo = s2.font(24)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1150, 54 + rw + 32, 1196], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (70, 1154), rozet, 24, (176, 182, 190))

    ust_renk = TURUNCU if anahtar in ("calisma", "yatis", "kume") else KIRMIZI
    if anahtar == "ilk":
        ust_renk = KIRMIZI
    if anahtar == "kural":
        ust_renk = YESIL
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    s2.yazi(d, (px + 24, py + 12),
            "hepsi ölçüm · Terranova, McCall, Perez · VTTI #25-UT-171 · 2025",
            24, (142, 150, 160))
    ic = px + 28
    genis = pw - 56

    if gosterge == "calisma":
        s2.yazi(d, (ic, py + 46), "DOĞAL SÜRÜŞ VERİSİ", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 76), f"{ANI_N}", 76, TURUNCU)
        s2.yazi(d, (ic + 182, py + 100), "sürücü · ortalama 11 ay", 34, KREM)
        s2.yazi(d, (ic, py + 176),
                f"{_bin(ANI_MIL)} mil · {_bin(ANI_GEZI)}'den çok gezi", 28, KREM)
        s2.yazi(d, (ic, py + 212),
                f"{ANI_OLAY} olay: {ANI_KAZA} kaza + {ANI_YAKIN} kazaya yakın,"
                f" {ANI_OLAY_SUR} sürücüde", 28, KREM)
        s2.yazi(d, (ic, py + 256),
                "Soru: kazaya yakın gezilerle normal gezileri ayıran",
                26, (176, 182, 190))
        s2.yazi(d, (ic, py + 288),
                "ölçülebilir bir şey var mı?", 26, (176, 182, 190))
        s2.yazi(d, (ic, py + 328),
                "Veri ağırlıkla güney Kaliforniya — Türkiye değil.", 24,
                (236, 198, 70))

    elif gosterge == "egri":
        vurgu = (anahtar == "ilk")
        s2.yazi(d, (ic, py + 44), "YAVAŞLAMA — ZAMAN (şematik)", 24,
                (150, 155, 162))
        # OLCULDU: gw 520 iken aciklama (gx+gw+14 = 630) buyuk sayinin
        # (ic+584 = 674) ustune biniyordu. Grafik daraldi, aciklama ve
        # sayi ayni sutunda alt alta.
        gx, gy, gw, gh = ic + 6, py + 84, 430, 196
        d.line([(gx, gy), (gx, gy + gh), (gx + gw, gy + gh)],
               fill=(120, 130, 140), width=3)
        if vurgu:
            d.rectangle([gx, gy, gx + gw * 0.25, gy + gh],
                        fill=(246, 64, 48, 46))
            d.line([(gx + gw * 0.25, gy), (gx + gw * 0.25, gy + gh)],
                   fill=(246, 64, 48), width=3)
        _ani_egri(d, gx, gy, gw, gh, 2.2, (120, 200, 255))
        _ani_egri(d, gx, gy, gw, gh, 0.42, (246, 110, 90))
        d.line([(gx, gy), (gx + gw, gy)], fill=(140, 150, 162), width=2)
        sag = gx + gw + 20
        s2.yazi(d, (sag, gy - 18), "iki fren · AYNI TEPE", 24, (176, 182, 190))
        d.line([(sag, gy + 18), (sag + 30, gy + 18)], fill=(246, 110, 90),
               width=4)
        s2.yazi(d, (sag + 40, gy + 6), "ani başlıyor", 24, (246, 110, 90))
        d.line([(sag, gy + 54), (sag + 30, gy + 54)], fill=(120, 200, 255),
               width=4)
        s2.yazi(d, (sag + 40, gy + 42), "yumuşak", 24, (120, 200, 255))
        if vurgu:
            s2.yazi(d, (gx + 8, gy + gh + 8), "ilk çeyrek", 24, (246, 110, 90))
        sayi = ANI_ILK if vurgu else ANI_TEPE_IVME
        s2.yazi(d, (sag, gy + 86), f"{sayi}", 92,
                KIRMIZI if vurgu else (150, 155, 162))
        s2.yazi(d, (sag, gy + 192), f"/ {ANI_TEKRAR} denemede", 28, KREM)
        if vurgu:
            s2.yazi(d, (ic, py + 322),
                    "Ayıran şey tepe değil, başlangıçtaki anilik.", 26, KREM)
        else:
            s2.yazi(d, (ic, py + 322),
                    "Ne kadar sert frenlediğin hiç ayırmadı.", 26, KREM)

    elif gosterge == "cubuk":
        s2.yazi(d, (ic, py + 44),
                "100 DENEMEDE KAÇ KEZ AYIRDI", 24, (150, 155, 162))
        satirlar = (
            ("frenin ilk çeyreği", ANI_ILK, KIRMIZI),
            ("yatış (en iyi gösterge)", ANI_YATIS, TURUNCU),
            ("frenin tepe aniliği", ANI_TEPE_ANI, (176, 182, 190)),
            ("tepe fren değeri", ANI_TEPE_IVME, (150, 155, 162)),
        )
        yy = py + 86
        cub_x = ic + 352
        # OLCULDU: tam = genis-402 iken deger yazisi (cub_x+tam+12 = 952)
        # + "100" genisligi 1006 px ediyordu, panel ic sag kenari 990.
        tam = genis - 462
        for ad, deger, renk in satirlar:
            s2.yazi(d, (ic, yy + 4), ad, 26, KREM)
            d.rounded_rectangle([cub_x, yy, cub_x + tam, yy + 34], 6,
                                fill=(38, 44, 52))
            if deger:
                d.rounded_rectangle(
                    [cub_x, yy, cub_x + tam * deger / 100.0, yy + 34], 6,
                    fill=renk)
            s2.yazi(d, (cub_x + tam + 12, yy + 4), f"{deger}", 26, renk)
            yy += 54
        s2.yazi(d, (ic, py + 316),
                "Yatış tarafı risk ayırmada çok daha zayıf çıktı.", 26,
                (176, 182, 190))

    elif gosterge == "kume":
        s2.yazi(d, (ic, py + 44),
                "ÜÇ SÜRÜŞ PROFİLİ · milyon mil başına olay", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 82), "grup", 24, (150, 155, 162))
        s2.yazi(d, (ic + 210, py + 82), "sürücü", 24, (150, 155, 162))
        s2.yazi(d, (ic + 360, py + 82), "ort. fren", 24, (150, 155, 162))
        s2.yazi(d, (ic + 560, py + 82), "olay / milyon mil", 24, (150, 155, 162))
        yy = py + 122
        for ad, n, ort, tepe, oran, pay in ANI_KUME:
            renk = KIRMIZI if oran > 400 else KREM
            s2.yazi(d, (ic, yy), ad, 28, renk)
            s2.yazi(d, (ic + 210, yy), f"{n}", 28, KREM)
            s2.yazi(d, (ic + 360, yy), f"{_sy(ort, 2)} g", 28, KREM)
            s2.yazi(d, (ic + 560, yy), f"{oran} ± {pay}", 28, renk)
            yy += 44
        # OLCULDU: 28pt'lik uzun hali 1010 px ediyordu (tasma +20).
        s2.yazi(d, (ic, py + 268),
                "Sakin grup 285, orta grup 203: sakin daha iyi değil.",
                26, (236, 198, 70))
        s2.yazi(d, (ic, py + 302),
                "Saçılma ortalamadan büyük (± 769, ± 341, ± 629) —", 24,
                (176, 182, 190))
        s2.yazi(d, (ic, py + 332),
                "bu oranlar sıralama yapacak kadar kesin değil.", 24,
                (176, 182, 190))

    else:  # kural
        s2.yazi(d, (ic, py + 44), "NE ÇIKARIYORUZ", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 80),
                "Kendini kola yapışırken yakalıyorsan, o gezi zaten", 28, KREM)
        s2.yazi(d, (ic, py + 116),
                "kötü gidiyor demektir. Sorun frenin sertliği değil,", 28, KREM)
        s2.yazi(d, (ic, py + 152),
                "frene geç kalıp ilk anı ani yapman.", 28, KREM)
        d.rounded_rectangle([ic, py + 198, ic + genis, py + 352], 10,
                            fill=(28, 24, 18, 230), outline=(236, 198, 70),
                            width=3)
        s2.yazi(d, (ic + 18, py + 212),
                "ÇALIŞMA BUNUN SEBEP OLDUĞUNU GÖSTERMİYOR.", 26,
                (236, 198, 70))
        s2.yazi(d, (ic + 18, py + 248),
                "Raporun kendi cümlesi: aniliğin NEDENİ araştırılmadı.", 26,
                KREM)
        s2.yazi(d, (ic + 18, py + 282),
                "Belki geç fark ettiğin için ani çekiyorsun; yani anilik", 26,
                KREM)
        s2.yazi(d, (ic + 18, py + 316),
                "sebep değil işaret olabilir. Raporun önerisi: eğitim.", 26,
                KREM)

    return im


# ===================== DERS 36 · YOLUN KENARI =====================
# Kaynak: Daniello, Allison L. "Injury Mechanisms in Roadside Motorcycle
# Collisions" — Virginia Tech doktora tezi, 25 Mart 2013. Danisman:
# Hampton C. Gabler.
#
# Tablo 4.1 (FARS + GES, 2004-2008). Paydalariyla birlikte, cunku bu
# seride payda ekranda gosterilir:
#   agac            1.178 /   4.001 = %29,4
#   tabela/direk    1.191 /   5.424 = %22,0
#   bariyer         1.078 /   7.448 = %14,5
#   beton bariyer     246 /   2.978 =  %8,3
#   devrilme (yer)  4.219 / 209.415 =  %2,0
# Sekil 4.1, yere gore kac kat: agac 14,6 · tabela/direk 10,9 ·
# bariyer 7,2 · beton bariyer 4,1. Bes oranin besini de bolup
# dogruladim, tutuyor.
#
# ONEMLI, DERS BUNU SAKLAMIYOR: bariyer kotu adam DEGIL. Tezin kendi
# cumlesi: bariyer ya da beton bariyere carpmanin olum riski, onlarin
# koruyor olabilecegi seye (agac, direk) carpmaktan "significantly
# lower". Bariyeri kaldirsan arkasindaki agac seni iki kat daha cok
# olduruyor.
#
# New Jersey 2007-2011, 361 bariyer kazasi (Tablo 6.4): %16,6 bariyere
# KAYARAK girmis. Bariyere firlatilan surucude ciddi yaralanma oranlari
# dik carpana gore 4,73 kat (95% GA 1,14-19,74) — AMA o hucrede 12 vaka
# var ve guven araligi 1'in hemen ustunden 20'ye kadar gidiyor. Ekran
# bu belirsizligi yaziyor.
#
# NE IDDIA EDILMIYOR:
#   1. Bu "kaza olursa" kosullu risk. Yoldan cikma OLASILIGI degil.
#   2. ABD verisi, 2004-2008. Turkiye yol kenari degil.
#   3. GES bir orneklem; "en zararli olay" (MHE) polis raporundan.
#   4. Firlama cogu zaman surucunun sectigi bir sey degil.
BNK_YIL = "2004-2008"
BNK_NJ_YIL = "2007-2011"
BNK_NJ_N = 361
BNK_KAYAN = 16.6
BNK_FIRLA, BNK_FIRLA_ALT, BNK_FIRLA_UST, BNK_FIRLA_N = 4.73, 1.14, 19.74, 12

# (anahtar, ekran adi, olumlu, toplam, yere gore kat)
BNK_SATIR = (
    ("agac",   "ağaç",           1178,   4001, 14.6),
    ("direk",  "tabela / direk", 1191,   5424, 10.9),
    ("bariyer", "bariyer",       1078,   7448,  7.2),
    ("beton",  "beton bariyer",   246,   2978,  4.1),
    ("yer",    "yere düşme",     4219, 209415,  1.0),
)

BNK_NOKTA = {"yer": "tablo", "bariyer": "tablo", "agac": "tablo",
             "korur": "tablo", "firla": "firla", "kural": "kural"}
BNK_FAZ = [(4.0, "yer")]

BNK_X, BNK_H, BNK_D = 2.0, 7.0, 17.0
BNK_HZ, BNK_FOV = 6.0, 32.0
BNK_ILERI = 0.9
BNK_SERIT = FREN_SERIT
BNK_V_YOL = 70.0


def bnk_faz_ayarla(metin):
    """'4:yer, 12:bariyer, ...' metnini faz listesine cevirir."""
    global BNK_FAZ
    fazlar = []
    for parca in (metin or "").split(","):
        parca = parca.strip()
        if not parca:
            continue
        an, _, ad = parca.partition(":")
        ad = ad.strip()
        if ad not in BNK_NOKTA:
            raise ValueError("bilinmeyen banket fazi: %r" % ad)
        fazlar.append((float(an.replace(",", ".")), ad))
    if fazlar:
        BNK_FAZ = sorted(fazlar)


def bnk_evre(t):
    anahtar, bas = BNK_FAZ[0][1], BNK_FAZ[0][0]
    for an, ad in BNK_FAZ:
        if t >= an:
            anahtar, bas = ad, an
    return anahtar, bas


def bnk_faz_sonu(bas):
    for an, _ in BNK_FAZ:
        if an > bas:
            return an
    return 55.0


def bnk_yol(t):
    return BNK_V_YOL / 3.6 * t


def _bnk_etiket(ad):
    return {
        "yer": "YERE DÜŞMEK EN HAFİFİ",
        "bariyer": "BARİYER: 7,2 KAT",
        "agac": "AĞAÇ: 14,6 KAT",
        "korur": "BARİYER KÖTÜ ADAM DEĞİL",
        "firla": "FIRLARSAN DAHA KÖTÜ",
        "kural": "DIŞARISI KAÇIŞ DEĞİL",
    }[ad]


def _bnk_aciklama(ad):
    return {
        "yer": "ölümlü oran 4.219 / 209.415 — karşılaştırma tabanı bu",
        "bariyer": "1.078 / 7.448 ölümlü · yere düşmenin 7,2 katı",
        "agac": "1.178 / 4.001 ölümlü · yere düşmenin 14,6 katı",
        "korur": "bariyer, koruduğu ağaçtan iki kat az ölümcül",
        "firla": "12 vakalık hücre — aralık 1,14 ile 19,74 arası",
        "kural": "bütçeni asfaltta harca, kenarda değil",
    }[ad]


def _bariyer(s, x, z0, z1, yan=1, adim=2.0):
    """W profilli otokorkuluk: direkler + tek parca korkuluk bandi.

    z-tamponu yok, o yuzden korkuluk tek uzun kutu degil kisa
    parcalar halinde: derinlik siralamasi boyle dogru calisiyor.
    """
    z = z0
    while z < z1:
        z2 = min(z1, z + adim)
        s.kutu([x, 0.42, z], [0.16, 0.84, 0.16], (98, 102, 108))
        s.kutu([x - yan * 0.07, 0.78, (z + z2) / 2.0],
               [0.09, 0.46, z2 - z], (168, 173, 180))
        z = z2


def _direk(s, x, z, h=8.5):
    s.kutu([x, h / 2.0, z], [0.30, h, 0.30], (138, 134, 126))
    s.kutu([x, h - 0.5, z], [1.5, 0.16, 0.16], (128, 124, 118))


def kare_banket3b(t):
    """Yoldan cikinca ne oluyor: yol kenari nesnelerinin olum riski."""
    anahtar, faz_bas = bnk_evre(t)
    etiket = _bnk_etiket(anahtar)
    aciklama = _bnk_aciklama(anahtar)

    def _sy(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")

    def _bin(n):
        return f"{n:,}".replace(",", ".")

    yol = bnk_yol(t)
    gok, cim, asfalt = _palet()
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    kay = yol % 8.0
    tek_aci = (yol / adv_motor.ON_R) % (2 * math.pi)

    z = -16.2
    while z < 600:
        z2 = z + (4.0 if z < 60 else (18.0 if z < 160 else 70.0))
        s.yuzey([[-95, 0, z], [95, 0, z], [95, 0, z2], [-95, 0, z2]], cim,
                katman=0)
        s.yuzey([[-4.2, 0.01, z], [4.2, 0.01, z], [4.2, 0.01, z2],
                 [-4.2, 0.01, z2]], asfalt, katman=1)
        z = z2
    for yan in (-1, 1):
        zz = -16.2
        while zz < 260:
            z2 = zz + 6.0
            s.yuzey([[yan * 4.0, 0.02, zz], [yan * 3.84, 0.02, zz],
                     [yan * 3.84, 0.02, z2], [yan * 4.0, 0.02, z2]],
                    (206, 206, 200), katman=2)
            zz = z2
    for i in range(-3, 44):
        zc = i * 8.0 - kay
        if zc < -16.2:
            continue
        s.yuzey([[-0.11, 0.02, zc], [0.11, 0.02, zc],
                 [0.11, 0.02, zc + 3.6], [-0.11, 0.02, zc + 3.6]],
                (212, 212, 206), katman=2)

    # YOL KENARI. Sagda korkuluk, arkasinda agac ve direk: dersin
    # tamami bu sirada. Korkulugu kaldirirsan arkadaki agac kaliyor.
    _bariyer(s, 5.1, -16.2 - (yol % 2.0), 170.0, yan=1, adim=2.0)
    for i in range(-2, 24):
        za = i * 22.0 - (yol % 22.0)
        if za < -14.0:
            continue
        _agac(s, -11.5, za, 5.4, (62, 50, 40), (52, 78, 48))
        _agac(s, 7.4, za + 11.0, 5.6, (62, 50, 40), (58, 84, 52))
        _agac(s, 10.8, za + 4.0, 6.2, (58, 46, 38), (48, 72, 46))
    for i in range(-1, 12):
        zd = i * 34.0 - (yol % 34.0)
        if zd < -12.0:
            continue
        _direk(s, 6.5, zd)

    model, _, _ = motosiklet(0.0, tek_aci, 0.0)
    _yolcu(model)
    golge(s, BNK_SERIT, BNK_ILERI, zemin=asfalt, aci=0.0, genis=0.90)
    s.ekle(model, t=[BNK_SERIT, 0.0, BNK_ILERI])

    kamera = Kamera([BNK_X, BNK_H, -BNK_D], [BNK_X, 0.0, BNK_HZ], G, Y,
                    fov=BNK_FOV)
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, gok,
                         yarikure=(gok, _yer, 0.22), kat=KENAR_KAT)

    # ROZET. Bu derste hicbir sey canlandirilmiyor: tablo kaza
    # sonrasi olum riski, sahne yalniz yol kenarini gosteriyor.
    rozet = "sahne canlandırma — ekrandaki sayılar Daniello 2013 tezinden"
    fo = s2.font(24)
    rw = d.textlength(rozet, font=fo)
    d.rounded_rectangle([54, 1150, 54 + rw + 32, 1196], 10,
                        fill=(0, 0, 0, 206), outline=(120, 130, 140), width=2)
    s2.yazi(d, (70, 1154), rozet, 24, (176, 182, 190))

    ust_renk = KIRMIZI
    if anahtar in ("yer", "korur"):
        ust_renk = TURUNCU
    if anahtar == "kural":
        ust_renk = YESIL
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 200), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    tw2 = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - tw2) / 2 - 16, 400, (G + tw2) / 2 + 16, 444], 10,
                        fill=(0, 0, 0, 170))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    px, py, pw, ph = 62, 462, G - 124, 384
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 238),
                        outline=(92, 102, 112), width=4)
    ic = px + 28
    genis = pw - 56
    gosterge = BNK_NOKTA[anahtar]
    kaynak_satiri = {
        "tablo": "hepsi ölçüm · Daniello 2013 · FARS+GES " + BNK_YIL,
        "firla": "hepsi ölçüm · Daniello 2013 · New Jersey " + BNK_NJ_YIL,
        "kural": "hepsi ölçüm · Daniello 2013 · Virginia Tech tezi",
    }[gosterge]
    s2.yazi(d, (px + 24, py + 12), kaynak_satiri, 24, (142, 150, 160))

    if gosterge == "tablo":
        s2.yazi(d, (ic, py + 44),
                "KAZA OLDUYSA ÖLÜM RİSKİ · yere düşme = 1 kat", 24,
                (150, 155, 162))
        s2.yazi(d, (ic, py + 78), "neye çarptın", 24, (150, 155, 162))
        s2.yazi(d, (ic + 330, py + 78), "ölümlü / toplam", 24, (150, 155, 162))
        s2.yazi(d, (ic + 700, py + 78), "kat", 24, (150, 155, 162))
        vurgu = {"yer": "yer", "bariyer": "bariyer", "agac": "agac"}.get(
            anahtar)
        yy = py + 112
        for an, ad, olu, top, kat in BNK_SATIR:
            renk = KREM
            if an == vurgu:
                renk = KIRMIZI if an != "yer" else TURUNCU
            elif anahtar == "korur" and an in ("bariyer", "beton"):
                renk = TURUNCU
            s2.yazi(d, (ic, yy), ad, 26, renk)
            s2.yazi(d, (ic + 330, yy),
                    "%s / %s" % (_bin(olu), _bin(top)), 26, renk)
            s2.yazi(d, (ic + 700, yy),
                    ("1" if kat == 1.0 else _sy(kat)), 26, renk)
            yy += 36
        if anahtar == "korur":
            s2.yazi(d, (ic, py + 302),
                    "Bariyeri kaldırsan arkasındaki ağaç kalır:", 26,
                    (240, 196, 92))
            s2.yazi(d, (ic, py + 334),
                    "7,2 yerine 14,6. Bariyer koruduğu şeyden hafif.", 26,
                    KREM)
        else:
            s2.yazi(d, (ic, py + 302),
                    "Kaza OLMA olasılığı değil — kaza olduysa ölme riski.",
                    26, (240, 196, 92))
            s2.yazi(d, (ic, py + 334),
                    "ABD verisi. Payda ekranda, kendin bölebilirsin.", 26,
                    (176, 182, 190))

    elif gosterge == "firla":
        s2.yazi(d, (ic, py + 44),
                "%d BARİYER KAZASI · %%%s'i bariyere KAYARAK girmiş"
                % (BNK_NJ_N, _sy(BNK_KAYAN)), 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 84),
                "Bariyere FIRLATILAN sürücüde ciddi yaralanma,", 28, KREM)
        s2.yazi(d, (ic, py + 120), "dik çarpana göre:", 28, KREM)
        s2.yazi(d, (ic + 250, py + 150), _sy(BNK_FIRLA, 2) + " kat", 64,
                KIRMIZI)
        d.rounded_rectangle([ic - 6, py + 232, ic + genis + 6, py + 356], 10,
                            fill=(26, 20, 10, 210), outline=(240, 196, 92),
                            width=3)
        s2.yazi(d, (ic + 10, py + 242),
                "AMA BU SAYIYA FAZLA YASLANMA.", 26, (240, 196, 92))
        s2.yazi(d, (ic + 10, py + 274),
                "O hücrede %d vaka var; aralık %s - %s."
                % (BNK_FIRLA_N, _sy(BNK_FIRLA_ALT, 2),
                   _sy(BNK_FIRLA_UST, 2)), 26, KREM)
        s2.yazi(d, (ic + 10, py + 306),
                "Kesin olan tek şey: 1'in üstünde. Kaç kat belirsiz.", 26,
                KREM)

    else:
        s2.yazi(d, (ic, py + 44), "NE ÇIKARIYORUZ", 24, (150, 155, 162))
        s2.yazi(d, (ic, py + 84),
                "Viraj dışına taşmak kazayı bitirmiyor, başlatıyor.", 28,
                KREM)
        s2.yazi(d, (ic, py + 120),
                "Kenarda seni bekleyen şey yerden 4 ila 15 kat", 28, KREM)
        s2.yazi(d, (ic, py + 156), "daha ölümcül.", 28, KREM)
        d.rounded_rectangle([ic - 6, py + 198, ic + genis + 6, py + 356], 10,
                            fill=(26, 20, 10, 210), outline=(240, 196, 92),
                            width=3)
        s2.yazi(d, (ic + 10, py + 208),
                "BU BİR KORELASYON TABLOSU DEĞİL, SONUÇ TABLOSU.", 26,
                (240, 196, 92))
        s2.yazi(d, (ic + 10, py + 240),
                "Kazadan sonrasını ölçüyor. Önlemi öncesinde:", 26, KREM)
        s2.yazi(d, (ic + 10, py + 272),
                "giriş hızı, çizgi ve bakış. Ders 17, 24, 25.", 26, KREM)
        s2.yazi(d, (ic + 10, py + 304),
                "Dışarısı kaçış alanı değil — oraya hiç çıkma.", 26, KREM)

    return im


# ---------------------------------------------------------------------------
# DERS 37 - MOTOR FRENI
#
# DERSIN CEKIRDEGI: motor freni zincirden gecer, yani yola YALNIZ ARKA
# TEKERDEN dokunur. Yavaslarken agirlik one gittigi icin arka teker tam
# da en hafif oldugu anda butun motor frenini tasimak zorunda kaliyor.
# Vites kucultmek o yuku bir anda buyutuyor.
#
# OLCULEBILIR KISIM, tek varsayimla: komsu vitesler arasi oran k. Yol
# hizi v iken bir vites kucultursen, ayni motor devri yeni viteste v/k
# yol hizina denk gelir. Aktarma organlari arka tekerden o hizi ISTER;
# aradaki fark tekerin kaymasi gereken miktardir.
#
#     uyumsuzluk_orani = 1 - 1/k          (hizdan BAGIMSIZ)
#     uyumsuzluk_hizi  = v * (1 - 1/k)
#
# k = 1,20 ve v = 80 km/h ile: 80/1,20 = 66,667 -> 13,333 km/h (%16,67).
# Iki vites birden: k^2 = 1,44 -> 80/1,44 = 55,556 -> 24,444 km/h (%30,56),
# tek vitesin 1,83 kati. Hepsi scripts/olcum/hes37.py'de sahneden bagimsiz
# yeniden hesaplandi ve capraz kontrol edildi.
#
# NE HESAPLAMIYORUZ - VE NEDEN: arka tekerin uzerindeki YUK. Onun icin
# agirlik merkezi YUKSEKLIGI gerekir. Ders 22 o yuksekligi varsaymayi
# acikca reddetmisti ("yukseklik derste NITEL veriliyor, rakam
# verilmiyor"), cunku modelin kendi agirlik merkezi olculmedi. Ayni cizgi
# burada da duruyor: arka tekerin bosaldigi NITEL soyleniyor, kac kilo
# bosaldigi soylenmiyor. Dolayisiyla "su kadar uyumsuzluk tekeri
# KILITLER" de DEMIYORUZ - kilitlenme esigi tutus butcesine bagli ve o
# butceyi olcmedik. Soylenen sey: istek buyuyor, butce ayni.
#
# K NEDEN VARSAYIM: gercek sanziman oranlarini yayinlanmis bir kaynaktan
# cekemedim (uretici siteleri ag listesinde yok, NHTSA 403 verdi,
# ResearchGate indirmeyi reddetti). Okumadigim makaleyi kaynak
# gostermektense k'yi EKRANDA varsayim diye yazip formulu de ekrana
# koyuyorum: kendi motosikletinin oranlariyla ayni hesabi yapabilsin.
# hes37.py k'yi 1,15-1,35 arasinda tarayip gosteriyor: uyumsuzluk %13,0
# ile %25,9 arasinda kaliyor, yani SAYI varsayima bagli, YON degil.
MFR_KAT = 3          # supersampling kati (1 = kapali), olcum sahnenin icinde
MFR_K = 1.20                      # komsu vites orani (VARSAYIM, ekranda)
MFR_HIZ = 80.0                    # yol hizi, km/h (dersin referansi)


def mfr_uyumsuzluk(v, k):
    """Arka tekerin kaymasi istenen hiz farki, km/h."""
    return v * (1.0 - 1.0 / k)


MFR_NOKTA = {
    # (etiket, aciklama, vites_adedi, not)
    # vites_adedi None ise o fazda uyumsuzluk hesabi gosterilmiyor.
    "tekteker": ("MOTOR FRENİ TEK TEKERDEN", "zincir yalnız arkayı çevirir",
                 None, "ön tekerde motor freni YOK"),
    "bosalir":  ("YAVAŞLARKEN ARKA BOŞALIR", "ağırlık öne gider · ders 01",
                 None, "ne kadar boşaldığı ÖLÇÜLMEDİ: ağırlık merkezi yüksekliği"),
    "birvites": ("BİR VİTES: 13,3 km/h", "80 → 66,7 km/h", 1,
                 "uyumsuzluk = 1 − 1/1,20 = %16,7"),
    "ikivites": ("İKİ VİTES BİRDEN: 24,4 km/h", "80 → 55,6 km/h", 2,
                 "tek vitesin 1,83 katı · %30,6"),
    "islak":    ("ISLAKTA İSTEK AYNI", "tutuş bütçesi küçüldü · ders 05",
                 1, "aynı hareket, aynı 13,3 km/h"),
    "kural":    ("ERKEN · TEK TEK · GAZLA EŞLE", "devri sen ver, teker vermesin",
                 1, "yavaşlamaya frenle başla, vitesle bitir"),
}
MFR_SIRA = list(MFR_NOKTA)
MFR_FAZ = [(4.0, "tekteker")]


def mfr_faz_ayarla(metin):
    """sahne_fazlari: "4:tekteker, 12:bosalir, ..." """
    global MFR_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in MFR_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen motor freni noktasi '{ad}'")
        f.append((float(t_str), ad))
    MFR_FAZ = sorted(f)


def mfr_evre(t):
    ad, bas = MFR_FAZ[0][1], MFR_FAZ[0][0]
    for z, a in MFR_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def _mfr_serit(d, x0, y0, genislik, v, k, islak):
    """Iki hizi AYNI olcekte yan yana cizer: yol hizi ve aktarmanin istedigi.

    Aradaki bosluk uyumsuzlugun KENDISI. Sayiyi yazmak yetmiyordu; ayni
    olcekte iki cubuk gorununce fark okunuyor. Olcek: genislik piksel =
    v km/h, yani 1 km/h = genislik/v piksel.
    """
    olcek = genislik / v
    istenen = v / k
    fark = v - istenen
    ren = KIRMIZI if islak else (TURUNCU if fark > 20.0 else YESIL)

    # ust cubuk: yol hizi
    d.rounded_rectangle([x0, y0, x0 + v * olcek, y0 + 40], 8,
                        fill=(48, 56, 66, 230), outline=(140, 148, 158),
                        width=3)
    s2.yazi(d, (x0 + 12, y0 + 7), "YOL HIZI", 22, (190, 196, 204))
    # SABIT 96 PX PAY YAZMISTIM: "80 km/h" 24 punto ile 96'dan genis,
    # yazi cubugun sag ucunu asip panelin ic sag kenarini (990) 11 px
    # geciyordu. tasma.py 100 ornekte 64 kez yakaladi. Genisligi OLCUP
    # saga dayiyorum; 12 px ic pay kaliyor.
    hiz_metin = f"{v:.0f} km/h"
    hiz_tw = d.textlength(hiz_metin, font=s2.font(24))
    s2.yazi(d, (x0 + v * olcek - hiz_tw - 12, y0 + 6), hiz_metin, 24, KREM)

    # alt cubuk: aktarmanin istedigi hiz, kendi sayisi icinde saga dayali
    d.rounded_rectangle([x0, y0 + 52, x0 + istenen * olcek, y0 + 92], 8,
                        fill=(48, 56, 66, 230), outline=ren, width=3)
    s2.yazi(d, (x0 + 12, y0 + 59), "AKTARMANIN İSTEDİĞİ", 22, (190, 196, 204))
    ist_metin = f"{istenen:.1f} km/h".replace(".", ",")
    ist_tw = d.textlength(ist_metin, font=s2.font(24))
    s2.yazi(d, (x0 + istenen * olcek - ist_tw - 12, y0 + 58), ist_metin, 24,
            KREM)

    # fark bandi: iki cubugun ucu arasindaki bosluk
    d.rounded_rectangle([x0 + istenen * olcek, y0 + 52, x0 + v * olcek,
                         y0 + 92], 8, fill=ren + (110,), outline=ren, width=3)

    # FARK ETIKETI KENDI SATIRINDA. Ilk surumde etiket ya dar banda
    # sikisiyor ya da bandin USTUNE cikiyordu - ustune cikinca da ust
    # cubugun "80 km/h" yazisinin hemen altina dusuyor, ikisi goz icin
    # tek blok haline geliyordu. Simdi cubuklarin ALTINDA, bandin
    # ortasina hizali ve panel icine kenetli.
    etiket = f"fark {fark:.1f} km/h".replace(".", ",")
    fo = s2.font(26)
    tw = d.textlength(etiket, font=fo)
    orta = x0 + (istenen + v) * olcek / 2
    ex = max(x0, min(orta - tw / 2, x0 + genislik - tw))
    # bandin ortasindan etikete inen kisa kilavuz cizgi
    d.line([(orta, y0 + 92), (orta, y0 + 104)], fill=ren, width=3)
    s2.yazi(d, (ex, y0 + 106), etiket, 26, ren)
    return fark


def kare_motorfreni3b(t):
    """Yan gorus: arka teker isaretli, panelde iki hiz ayni olcekte."""
    anahtar, faz_bas = mfr_evre(t)
    etiket, aciklama, vites, notu = MFR_NOKTA[anahtar]
    islak = (anahtar == "islak")
    k = MFR_K ** vites if vites else MFR_K
    gok, cim, asfalt = _palet()
    # SUPERSAMPLING. Bu cizicide anti-aliasing YOK: her poligon kenari
    # basamakli cikiyor ve "ucuz cizim" hissinin en buyuk kaynagi buydu.
    # 3B katman MFR_KAT katinda cizilip LANCZOS ile kuculuyor.
    #
    # OLCULDU (kare basina): 1x 0,30 sn · 2x 0,39 · 3x 0,50. Cizim
    # suresi 2x'te bile AYNI (0,30): darbogaz piksel doldurma degil,
    # Python'daki poligon dongusu. Artan tek sey kucultme.
    # 1650 kare icin 8 / 11 / 14 dk.
    KAT = MFR_KAT
    gg, yy = G * KAT, Y * KAT
    im = Image.new("RGB", (gg, yy), gok)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    global _mfr_tek
    _mfr_tek = (globals().get("_mfr_tek", 0.0) + 0.16) % (2 * math.pi)

    # Islak fazda asfalt koyulasiyor: ayni sahne, degisen tek sey zemin.
    # GOK DE GRILESIYOR: parlak mavi gok altinda islak yol tutarsiz
    # goruluyordu - yagmur yagmis ama hava acik demek oluyordu. Gok
    # hafifce doygunlugunu kaybediyor, bulut ve ufuk silueti o renkten
    # turedigi icin onlar da kendiliginden uyuyor.
    if islak:
        asfalt = tuple(int(c * 0.72) for c in asfalt)
        ort = sum(gok) / 3.0
        gok = tuple(int(c * 0.72 + ort * 0.22) for c in gok)

    # ZEMIN. Oncesinde uc duz yuzeydi (tek yesil, tek gri, tek beyaz
    # serit) ve plastik gibi duruyordu. zemin_zengin karolu doku, banket
    # ve asinmis kenar cizgisi veriyor; tonlar karo indisinden turedigi
    # icin kare kare SABIT, yani kodlayici onlari bir kez kodluyor.
    zemin_zengin(s, cim, asfalt, islak=islak, gok=gok)

    # GOLGE. Bu cizicide golge haritasi yok; golgesiz motosiklet yerin
    # USTUNDE duruyor gibiydi. golge() 13 sahnede vardi, bu sahne onu
    # cagirmiyordu - motorun havada durma hissinin sebebi buydu.
    golge(s, 0.0, 0.0, zemin=asfalt)

    model, _, _ = motosiklet(0.0, _mfr_tek, 0.0, surucu=False)
    s.ekle(model, t=[0.0, 0.0, 0.0])

    # KADRAJ: ders 37'nin (basinc) kadraji ile ayni denklemler. Tam dik
    # yan gorus, yer 1285 px, motorun tepesi 840 px. Arka teker temasi
    # z=-0,73, on teker z=+0,74.
    # KAMERA HAREKETI. Sabit kamera sahneyi fotograf gibi gosteriyordu.
    # Sinematik hissin kaynagi hareketin kendisi degil PARALLAX: on plan
    # arka plandan hizli kayinca goz derinligi okuyor.
    #
    # Cok hafif tutuldu ve yumusak girip yumusak cikiyor (kosinus).
    # Kadrajin olculen degerleri (yer 1285 px, motor tepesi 840 px)
    # kamera mesafesine bagli; 0,32 m'lik push-in onlari birkac piksel
    # oynatiyor, panel ve etiket bantlarina dokunmuyor. Daha genis bir
    # hareket denenmedi: bu seride kadraj OLCU tasiyor, gosteri degil.
    #
    # Odak ve goz yuksekligi SABIT 9,0'a gore hesaplaniyor; kamerayla
    # birlikte degisselerdi push-in zoom'a donerdi ve perspektif
    # degismezdi - parallax tam da perspektifin degismesi demek.
    ilerle = min(1.0, max(0.0, t / 55.0))
    MFR_D = 9.0 - 0.32 * (1.0 - math.cos(math.pi * ilerle)) / 2.0
    _f = (325.0 * (9.0 - 0.73) + 120.0 * (9.0 - 0.30)) / 1.579
    MFR_GOZ = 325.0 * (9.0 - 0.73) / _f
    kamera = Kamera([MFR_D, MFR_GOZ, -0.15], [0.0, MFR_GOZ, -0.15], gg, yy,
                    fov=2 * math.degrees(math.atan(960.0 / _f)))
    # BULUT VE UFUK SILUETI s.ciz'DEN ONCE: zemin ve motosiklet uzerine
    # cizilince ikisinin de ufkun altina tasan kismi kendiliginden
    # ortuluyor, maske gerekmiyor.
    bulut_ciz(d, gok, olcek=KAT)
    # Cim x=-95'te bitiyor, kameraya 95 + MFR_D m. Ufuk y'si oradan:
    # yatay bakista merkez Y/2, cim sinirinin dustugu yer merkez + f*goz/u.
    _u = 95.0 + MFR_D
    ufuk_silueti(d, gok, cim, Y / 2 + _f * MFR_GOZ / _u, olcek=KAT)
    # YARIKURE ISIGI. Duz ortam isigi yukari bakan yuzeyle asagi bakani
    # ayni aydinlatiyordu; depo ustu ile motor altinin ayni tonda olmasi
    # modeli yassi gosteriyordu. Ustten gok mavisi, alttan asfalttan
    # donen sicak yansima. Varsayilani KAPALI (uc_boyut ortak dosya,
    # kuyruktaki dersler yayin aninda yeniden render ediliyor).
    _yer = tuple(int(v * 0.42) for v in asfalt)
    s.ciz(d, kamera, gok, yarikure=(gok, _yer, 0.30))

    # 3B BITTI: kucult, 2B gostergeleri TAM cozunurlukte ciz. Panelleri
    # de buyutup kucultmek metni ikinci kez yumusatip okunakligi
    # dusururdu - PIL yaziyi zaten kendi yumusatmasiyla basiyor.
    if KAT != 1:
        im = im.resize((G, Y), Image.LANCZOS)
    # ALAN DERINLIGI. Odak bandi motosikletin durdugu yer: tepesi 840,
    # tekerin yere dokundugu yer 1285. Ufuk ve kameranin dibi yumusuyor.
    im = alan_derinligi(im, 840, 1300)
    d = ImageDraw.Draw(im, "RGBA")

    # ARKA TEKERI ISARETLE. Halka bir OLCU DEGIL, isaret: "motor freni
    # yola buradan dokunuyor" diyor. On tekere de soluk bir halka
    # koyuluyor ve ustune "motor freni YOK" yaziliyor - iki halkanin
    # farki dersin birinci cumlesi.
    for zc, arka in ((-0.73, True), (0.74, False)):
        kose = np.array([[-0.09, 0.012, zc - 0.07], [0.09, 0.012, zc - 0.07],
                         [0.09, 0.012, zc + 0.07], [-0.09, 0.012, zc + 0.07]])
        ek = kamera.ekrana(kamera.kameraya(kose))
        # kamera buyutulmus kareye gore cizdi: tam cozunurluge indir
        mx = float(ek[:, 0].mean()) / KAT
        my = float(ek[:, 1].mean()) / KAT
        # ETIKETLER ZEMIN UZERINDE OKUNMUYORDU: gri asfaltin uzerine gri
        # yazi dusuyordu ve "YOK" tek basina ne demek oldugu belirsizdi.
        # Simdi ikisi de kendi koyu kutusunda ve tam cumle.
        if arka:
            ren = KIRMIZI if islak else TURUNCU
            d.ellipse([mx - 34, my - 34, mx + 34, my + 34], outline=ren,
                      width=6)
            satir, renk, punto = ("MOTOR FRENİ", "BURADAN"), ren, 24
        else:
            d.ellipse([mx - 26, my - 26, mx + 26, my + 26],
                      outline=(120, 128, 138), width=3)
            satir, renk, punto = ("BURADA", "YOK"), (190, 196, 204), 24
        # ETIKET YERI. ONCE TEKERIN ALTINDAYDI (my + 40 ~ y 1290) ve
        # ALTYAZI ONU TAMAMEN ORTUYORDU: adim metni tabandan yukari
        # buyuyor, bu derste 1257'ye kadar cikiyor. Dersin birinci
        # cumlesini tasiyan iki etiket videoda hic gorunmuyordu - kare
        # tek basina dogru, VIDEO yanlisti, o yuzden tasma.py sessizdi.
        #
        # Guvenli tavan: altyazi tabani 1920-140-320 = 1460 sabit, yukari
        # dogru buyuyor. 4 satir x 56 punto x 1,3 = 291 -> en kotu 1169.
        # Etiket alt kenari 1150'de bitiyor, 19 px pay kaliyor.
        fo = s2.font(punto)
        tw = max(d.textlength(m, font=fo) for m in satir)
        yuk = punto * len(satir) + 8 * (len(satir) - 1) + 16
        alt = 1150.0
        ust = alt - yuk
        sol = mx < G / 2
        ex = 24.0 if sol else G - 24 - tw - 24
        kutu = [ex - 12, ust, ex + tw + 12, alt]
        # KILAVUZ CIZGI: etiket tekerden uzaklasinca bag koptu. Kutunun
        # ic alt kosesinden halkanin kenarina ince bir cizgi, hangi
        # tekerden soz ettigini tekrar baglıyor.
        ux = kutu[2] if sol else kutu[0]
        d.line([ux, alt - 10, mx + (-40 if sol else 40), my - 26], fill=renk,
               width=3)
        d.rounded_rectangle(kutu, 8, fill=(0, 0, 0, 205), outline=renk, width=3)
        for i, m in enumerate(satir):
            s2.yazi(d, (ex, ust + 8 + i * (punto + 8)), m, punto, renk)

    # --- 2B gostergeler -----------------------------------------------------
    ust_renk = KIRMIZI if islak else TURUNCU
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ust_renk, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ust_renk, ortala=True)
    # ALT BASLIK GOKYUZUNUN UZERINDE DURUYOR: (176,182,190) acik mavi
    # zeminde okunmuyordu. Kendi koyu seridine alindi.
    fo2 = s2.font(28)
    aw = d.textlength(aciklama, font=fo2)
    d.rounded_rectangle([(G - aw) / 2 - 18, 400, (G + aw) / 2 + 18, 442], 10,
                        fill=(0, 0, 0, 150))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # PANEL. Ev standardi: px=62, pw=G-124 -> ic sag kenar 990.
    # Baslik bandi kaynak bilgisini tasiyor (rozet bandi y 1150-1196 bu
    # sahnede de BOS DEGIL - motosiklet oradan geciyor, ders 37-basinc'ta
    # olculmustu).
    # PANEL YUKSEKLIGI FAZA GORE. 356 SABITTI: ilk iki fazda cubuk blogu
    # yok ama metin cubuklarin altindaki yerinde duruyordu, araya 110 px
    # bos panel giriyordu. tasma.py bunu goremez - bosluk bir kusur
    # degil, olcusu yok; kareye bakinca goruldu. Simdi cubuksuz fazlar
    # kendi icerigi kadar panel aliyor.
    ph = 356 if vites else (244 if anahtar == "tekteker" else 276)
    px, py, pw = 62, 450, G - 124
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    # 30 px pay: textlength ADVANCE olcer, textbbox son glifin gercek sag
    # kenarini; fark bu yazi tipinde 0,406 px.
    sag = px + pw - 30
    ic = px + 26
    # BASLIK BANDI FAZA GORE. Ilk yazimda her fazda "VITES ORANINDAN ·
    # HEPSI HESAP" yaziyordu ve formul de her fazda duruyordu - oysa ilk
    # iki fazda ortada vites orani da hesap da YOK. Kareye bakinca
    # goruldu: panel, gosterdiginden fazlasini vaat ediyordu.
    s2.yazi(d, (ic, py + 14),
            "VİTES ORANINDAN · HEPSİ HESAP" if vites else "MOTOR FRENİ NEREDEN GEÇER",
            22, (150, 155, 162))

    if vites:
        metin = f"%{100 * (1.0 - 1.0 / k):.1f}".replace(".", ",")
        s2.yazi(d, (sag - d.textlength(metin, font=s2.font(48)), py + 6),
                metin, 48, ust_renk)
        s2.yazi(d, (ic, py + 46),
                f"varsayım: komşu vites oranı k = {MFR_K:.2f}".replace(".", ",")
                + ("  ·  iki vites: k²" if vites == 2 else ""),
                19, (124, 132, 142))
        s2.yazi(d, (ic, py + 74), "uyumsuzluk = v · (1 − 1/k)", 24,
                (190, 196, 204))
        if notu:
            s2.yazi(d, (ic, py + 106), notu, 22, ust_renk)
        _mfr_serit(d, ic, py + 146, pw - 56, MFR_HIZ, k, islak)
        # 268/302 IDI: "fark ... km/h" etiketi py+252-278 arasinda
        # duruyor, aciklamanin ilk satiri py+268'de basliyordu. Kutu
        # kesismiyordu (x araliklari ayri, o yuzden tasma.py sessiz
        # kaldi) ama GOZ ikisini ayni satirda goruyordu. 286'ya indirdim:
        # son satir py+340'ta bitiyor, panel py+356'da - 16 px pay.
        s2.yazi(d, (ic, py + 286),
                "Farkı ya gazla sen verirsin ya arka teker verir.",
                24, KREM)
        s2.yazi(d, (ic, py + 318),
                "Kilitlenme eşiği DEĞİL: tutuş bütçesi ölçülmedi.",
                22, (150, 158, 168))
    else:
        # IKI FAZ AYNI PANELI GOSTERIYORDU. Ilk surumde her iki faz da
        # dort satirin hepsini basiyordu, yani "bosalir" fazi ekrana
        # hicbir yeni sey eklemiyordu - yalnizca rozet degisiyordu.
        # Simdi her faz kendi iki cumlesini gosteriyor.
        # OFSETLER 150'DEN BASLIYORDU: cubuklarin birakacagi yeri
        # atliyorlardi, ama bu fazlarda cubuk yok. Basligin hemen altina
        # cekildi; panel de yukaridaki ph ile birlikte kisaldi.
        if anahtar == "tekteker":
            satirlar = [
                (66, "Zincir arka tekeri çevirir. Gaz kapanınca", 26, KREM),
                (102, "motor onu yavaşlatır.", 26, KREM),
                (148, "Ön tekerde böyle bir bağ YOK: motor freni", 26, ust_renk),
                (184, "oraya hiç gitmez.", 26, ust_renk),
            ]
        else:
            satirlar = [
                (66, "Yavaşlarken ağırlık öne gider (ders 01).", 26, KREM),
                (112, "Yani motor freni tam da en hafif tekerden", 26, ust_renk),
                (148, "geçmek zorunda kalıyor.", 26, ust_renk),
                (196, "Kaç kilo boşaldığını söylemiyoruz: ağırlık", 22,
                 (150, 158, 168)),
                (222, "merkezi yüksekliğini ölçmedik (ders 22).", 22,
                 (150, 158, 168)),
            ]
        for dy, metin, punto, renk in satirlar:
            s2.yazi(d, (ic, py + dy), metin, punto, renk)

    return im


# ===================== DERS 38: HEMZEMIN GECITTE RAY ACISI ==================
# TEPEDEN PLAN GORUNUMU. Bu dersin anlattigi sey bir ACI ve onun YAN
# BEDELI; ikisi de yatay duzlemde olculuyor. Yan gorus bunu gosteremez,
# surucu gorusu hic gosteremez - ders 25 ve 26 ayni sebeple tepeden.
#
# GEOMETRI (scripts/olcum/hes38.py ile birebir ayni denklemler):
#   yol dogrultusu +z, yanal eksen x.
#   ray yolla RAY_A acisi yapiyor: ray yonu = (sin a, 0, cos a)
#     a=90 -> ray yola dik (x ekseni boyunca), duz gidince 90'da kesersin
#     a=0  -> ray yola paralel
#   ray normali (yerde, raya dik) = (cos a, 0, -sin a)
#   raya DIK kesmek icin rota degisimi fi = 90 - a
#   90 derecenin YAN BEDELI = (raylar arasi dik mesafe) * sin(fi)
RAY_G = 1.435        # standart ekartman (m)
RAY_S = 4.00         # cift hatta hat eksenleri arasi (m) - VARSAYIM.
                     # En DAR tipik deger secildi: en bagislayici durumda
                     # bile yetmiyorsa sonuc saglamdir.
RAY_W = 3.50         # serit genisligi (m)
RAY_C = 0.55         # serit cizgisine birakilan pay (m)
RAY_ODA = RAY_W - 2 * RAY_C          # 2,40 m kullanilabilir yan koridor
RAY_CIFT = RAY_S + RAY_G             # cift hatta dis raydan dis raya 5,435 m
RAY_A = 60.0         # sahnedeki gecidin ray acisi (derece)
RAY_KAT = 3          # supersampling kati (1 = kapali)

# (etiket, aciklama, hat_sayisi, notu)
RAY_NOKTA = {
    "aci":    ("RAY YOLU DİK KESMİYOR", "bu geçit 60°'de · düz gidersen 60°'de kesersin",
               1, "kaygan metal ders 16'da: burada AÇI var"),
    "donus":  ("90° İÇİN 30° DÖNMEN GEREK", "rota değişimi = 90° − ray açısı",
               1, "dönüşü geçide GİRMEDEN bitirmiş olman gerek"),
    "bedel":  ("TEK HAT 60°: 0,72 m YANA", "her 1 m ileri = 0,58 m yana",
               1, "ekartman 1,435 m · sin(30°) = 0,500"),
    "oda":    ("ŞERİTTE 2,40 m ODA VAR", "tek hat en kötüde 1,44 m ister",
               1, "yani tek hatta 90° HER açıda sığıyor"),
    "cift":   ("ÇİFT HAT 60°: 2,72 m İSTER", "odanın %113'ü · şerit YETMİYOR",
               2, "dış raydan dış raya 5,44 m (varsayım: hat arası 4,00 m)"),
    "kural":  ("AÇIYI KOVALAMA, DİKLİĞİ KORU", "gaz sabit, fren yok, kavrama gevşek",
               1, "dik duruşta yoldan hiçbir şey istemezsin (ders 16)"),
}

RAY_FAZ = [(4.0, "aci")]


def ray_faz_ayarla(metin):
    """sahne_fazlari: "4:aci, 12:donus, 20:bedel, 28:oda, 36:cift, 45:kural" """
    global RAY_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in RAY_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen ray noktasi '{ad}'")
        f.append((float(t_str), ad))
    RAY_FAZ = sorted(f)


def ray_evre(t):
    ad, bas = RAY_FAZ[0][1], RAY_FAZ[0][0]
    for z, a in RAY_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def ray_fi(alfa=RAY_A):
    """Raya dik kesmek icin gereken rota degisimi (derece)."""
    return 90.0 - alfa


def ray_bedel(hat, alfa=RAY_A):
    """90 derecede kesmenin yan bedeli (m). hat: 1 tek, 2 cift."""
    dik = RAY_G if hat == 1 else RAY_CIFT
    return dik * math.sin(math.radians(ray_fi(alfa)))


def _ray_serit(s, x0, x1, renk, katman, z0=-26.0, z1=34.0, yuk=0.0,
               karo_z=2.3, karo_x=1.6, genlik=7):
    """Yola paralel, IKI EKSENDE karolu bir serit.

    Ilk surum yalniz z boyunca karoluyordu, yani her karo seridin tam
    genisliginde bir banttı; cimde bu 3,4 m x 2,6 m'lik dev kareler
    halinde okunuyordu. Tonlar karo indisinden turedigi icin kare kare
    SABIT - kodlayici dokuyu bir kez kodluyor (ders 37'de olculdu:
    hareketsiz kamerada dokunun dosya maliyeti +0,0 MB).
    """
    j = 0
    x = x0
    while x < x1 - 1e-9:
        xb = min(x1, x + karo_x)
        i = 0
        z = z0
        while z < z1 - 1e-9:
            zb = min(z1, z + karo_z)
            o = _ton(i * 3 + 7, j * 5 + int(x0 * 10), genlik)
            c = tuple(max(0, min(255, v + o)) for v in renk)
            s.yuzey([[x, yuk, z], [xb, yuk, z], [xb, yuk, zb], [x, yuk, zb]],
                    c, katman=katman)
            z = zb
            i += 1
        x = xb
        j += 1


def _ray_hat(s, kayma, alfa, renk_ray, renk_dosem, katman_dosem, katman_ray):
    """Tek bir ray cifti + altindaki dosem bandi.

    kayma: hat merkezinin ray NORMALI yonundeki konumu (m).
    """
    a = math.radians(alfa)
    yon = np.array([math.sin(a), 0.0, math.cos(a)])     # ray dogrultusu
    nor = np.array([math.cos(a), 0.0, -math.sin(a)])    # raya dik
    orta = nor * kayma

    # Dosem bandi: ray ciftinin disina her yandan 0,70 m tasiyor.
    yari = RAY_G / 2 + 0.70
    for i in range(14):
        u0 = -21.0 + 42.0 * i / 14
        u1 = -21.0 + 42.0 * (i + 1) / 14
        o = _ton(i * 5 + 3, int(kayma * 10) + 41, 11)
        c = tuple(max(0, min(255, v + o)) for v in renk_dosem)
        s.yuzey([(orta + yon * u0 + nor * yari).tolist(),
                 (orta + yon * u1 + nor * yari).tolist(),
                 (orta + yon * u1 - nor * yari).tolist(),
                 (orta + yon * u0 - nor * yari).tolist()],
                c, katman=katman_dosem)

    # Iki ray: ekartman kadar ayri, 0,14 m genisliginde parlak metal.
    for yan in (-1, 1):
        mer = orta + nor * (yan * RAY_G / 2)
        s.yuzey([(mer + yon * -21.0 + nor * 0.07).tolist(),
                 (mer + yon * 21.0 + nor * 0.07).tolist(),
                 (mer + yon * 21.0 - nor * 0.07).tolist(),
                 (mer + yon * -21.0 - nor * 0.07).tolist()],
                renk_ray, isiksiz=True, katman=katman_ray)
        # oluk: rayin ic yaninda tekeri yakalayabilen bosluk
        ic = mer - nor * (yan * 0.13)
        s.yuzey([(ic + yon * -21.0 + nor * 0.035).tolist(),
                 (ic + yon * 21.0 + nor * 0.035).tolist(),
                 (ic + yon * 21.0 - nor * 0.035).tolist(),
                 (ic + yon * -21.0 - nor * 0.035).tolist()],
                (28, 26, 24), isiksiz=True, katman=katman_ray)


def _ray_cubuk(d, x0, y0, genislik, bedel, ren, hat):
    """Iki uzunlugu AYNI olcekte yan yana cizer: seridin yan odasi ve
    90 derecenin istedigi yan bedel. Olcek en uzuna gore.

    IKI KUSUR KAREYE BAKINCA GORULDU, olcum araci ikisini de goremezdi:

    1. Sayi cubugun ICINE saga dayaliydi. Tek hatta cubuk 0,72/2,40 =
       genisligin %30'u; "90° ICIN GEREKEN" etiketi cubuktan genis
       oldugu icin sayi etiketin uzerine biniyordu. Kutular panelin
       icinde kaliyor, hicbir seye TASMIYOR - o yuzden tasma.py sessiz.
       Simdi sayi cubuga sigmiyorsa DISINA, hemen sagina yaziliyor.

    2. Fark bandi her iki durumda da ALARM RENGIYLE DOLU ciziliyordu.
       Tek hatta bedel odadan KUCUK, yani o bant "artan oda" demek -
       ama ekranda uzun turuncu dolu bir blok olarak duruyor ve goz onu
       "gereken" cubugu saniyor. Anlam tersine donuyordu. Artik artan
       oda YESIL ve ici bos (tarama cizgili), tasan miktar kirmizi ve
       dolu: iki durum birbirine benzemiyor.
    """
    en = max(RAY_ODA, bedel)
    olcek = genislik / en
    u_oda, u_bed = x0 + RAY_ODA * olcek, x0 + bedel * olcek
    YES = (120, 214, 140)

    def cubuk(y, uc, etiket, deger, cerceve, etiket_renk):
        d.rounded_rectangle([x0, y, uc, y + 44], 8, fill=(48, 56, 66, 230),
                            outline=cerceve, width=3)
        s2.yazi(d, (x0 + 12, y + 9), etiket, 22, etiket_renk)
        dw = d.textlength(deger, font=s2.font(24))
        ew = d.textlength(etiket, font=s2.font(22))
        if uc - x0 >= ew + dw + 36:
            s2.yazi(d, (uc - dw - 12, y + 8), deger, 24, KREM)
        else:
            # Cubuk disina yazilan sayi tarama cizgilerinin UZERINE
            # dusuyordu; kendi koyu zeminini aliyor.
            vx = min(uc + 14, x0 + genislik - dw)
            d.rounded_rectangle([vx - 8, y + 4, vx + dw + 8, y + 40], 6,
                                fill=(16, 20, 26, 235))
            s2.yazi(d, (vx, y + 8), deger, 24, cerceve)

    cubuk(y0, u_oda, "ŞERİTTEKİ ODA", "2,40 m", YES, (150, 224, 168))
    cubuk(y0 + 56, u_bed, "90° İÇİN GEREKEN",
          f"{bedel:.2f} m".replace(".", ","), ren, (190, 196, 204))

    # Fark bandi
    sol, sag_ = min(u_oda, u_bed), max(u_oda, u_bed)
    tasiyor = bedel > RAY_ODA
    bren = ren if tasiyor else YES
    if sag_ - sol > 2:
        if tasiyor:
            d.rounded_rectangle([sol, y0 + 56, sag_, y0 + 100], 8,
                                fill=bren + (110,), outline=bren, width=3)
        else:
            # ICI BOS + TARAMA: dolu bir cubukla karistirilamaz.
            d.rounded_rectangle([sol, y0 + 56, sag_, y0 + 100], 8,
                                outline=bren + (190,), width=3)
            x = sol + 10
            while x < sag_ - 4:
                d.line([(x, y0 + 97), (min(x + 13, sag_ - 3), y0 + 59)],
                       fill=bren + (90,), width=2)
                x += 15

    fark = bedel - RAY_ODA
    fm = (f"{-fark:.2f} m oda artıyor" if fark < 0
          else f"{fark:.2f} m TAŞIYOR").replace(".", ",")
    fo = s2.font(26)
    tw = d.textlength(fm, font=fo)
    orta = (sol + sag_) / 2
    # ETIKET KENDI SATIRINDA ve panel icine kenetli: ders 37'de bu etiket
    # once dar banda sikisiyor, sonra ust cubugun sayisinin hemen altina
    # dusuyordu - kutular kesismese de goz ikisini tek blok goruyordu.
    ex = max(x0, min(orta - tw / 2, x0 + genislik - tw))
    d.line([(orta, y0 + 100), (orta, y0 + 112)], fill=bren, width=3)
    s2.yazi(d, (ex, y0 + 114), fm, 26, bren)


def kare_ray3b(t):
    """TEPEDEN: ray acisi, gereken rota degisimi ve onun yan bedeli."""
    anahtar, faz_bas = ray_evre(t)
    etiket, aciklama, hat, notu = RAY_NOKTA[anahtar]
    fi = ray_fi()
    bedel = ray_bedel(hat)
    sigiyor = bedel <= RAY_ODA
    ren = YESIL if anahtar == "oda" else (KIRMIZI if not sigiyor else TURUNCU)
    gok, cim, asfalt = _palet()

    KAT = RAY_KAT
    gg, yy = G * KAT, Y * KAT
    im = Image.new("RGB", (gg, yy), cim)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # --- zemin: cim, karsi serit, bizim serit, banket ---------------------
    _ray_serit(s, -8.6, -5.25, cim, 0, karo_z=1.7, karo_x=1.3, genlik=5)
    _ray_serit(s, 2.95, 8.6, cim, 0, karo_z=1.7, karo_x=1.3, genlik=5)
    _ray_serit(s, -5.25, -1.75, tuple(int(c * 0.94) for c in asfalt), 1)
    _ray_serit(s, -1.75, 1.75, asfalt, 1)
    _ray_serit(s, 1.75, 2.95,
               tuple(int(0.46 * a + 0.40 * c + 22) for a, c in zip(asfalt, cim)), 1)
    # cizgiler: orta (kesikli) ve kenar (surekli, asinmis)
    for z in np.arange(-26.0, 34.0, 6.0):
        s.yuzey([[-1.82, 0.004, z], [-1.68, 0.004, z],
                 [-1.68, 0.004, z + 3.2], [-1.82, 0.004, z + 3.2]],
                (205, 205, 200), katman=2)
    _ray_serit(s, 1.68, 1.82, (198, 198, 193), 2, yuk=0.004)

    # --- gecit ------------------------------------------------------------
    RAY_METAL = (176, 180, 186)
    RAY_DOSEM = (96, 88, 78)
    _ray_hat(s, 0.0, RAY_A, RAY_METAL, RAY_DOSEM, 2, 3)
    if hat == 2:
        _ray_hat(s, -RAY_S, RAY_A, RAY_METAL, RAY_DOSEM, 2, 3)

    # --- motosiklet -------------------------------------------------------
    # Rota: ilk fazda ve kural fazinda yol boyunca duz; arada fi kadar
    # cevrilmis. Konum da rotayla tutarli: cevrilmisse gecide yanal
    # kaymis olarak girer.
    # KONUM EKRAN YERLESIMINE GORE SECILDI. Ders 37'de altyazi teker
    # etiketlerini TAMAMEN ortuyordu ve kare tek basina dogru oldugu icin
    # olcum araci sessiz kalmisti. Burada motorun ekran bandini bastan
    # hesapladim: 3 satirlik altyazinin tepesi 1242 px, motor en asagi
    # 1168'de bitiyor.
    duz = anahtar in ("aci", "kural")
    # DONDURME YONU. Once +fi yazmistim ve kare "90°" yerine "30°"
    # gosterdi - hesap dogruydu, cizim yanlisti. Dogrusu:
    #   duz giderken rota (0,0,1), ray yonu (sin a, 0, cos a)
    #   rota'yi p kadar cevirince aradaki aci = |p - a|
    #   90 derece istiyorsak p = a - 90 = -(90 - a) = -fi
    # Yani raya dik durmak icin rayin UZAKLASTIGI yone degil, GELDIGI
    # yone donmek gerekiyor. Yanal kayma da bu yuzden -x yonunde.
    rota = 0.0 if duz else -math.radians(fi)
    mz = -1.0 if duz else 0.0
    mx = 0.0 if duz else bedel / 2
    global _ray_tek
    _ray_tek = (globals().get("_ray_tek", 0.0) + 0.20) % (2 * math.pi)
    golge(s, mx, mz, zemin=asfalt, aci=rota)
    model, _, _ = motosiklet(0.0, _ray_tek, 0.0)
    s.ekle(model, R=donus([0, 1, 0], rota), t=[mx, 0.02, mz])

    # --- kamera: tam tepeden ----------------------------------------------
    # K px/m yer olceginde: fov = 2*atan(960/(K*H)). Gecit merkezi z=0,
    # ekranda panelin ALTINDAKI pencerenin ortasina dusmesi icin kamera
    # hedefi z=RAY_ZC.
    # K px/m yer olcegi. 64'te yol kadrajin ucte birini dolduruyordu ve
    # alt yari bos asfalttı; 80'de yol + banket 752 px tutuyor.
    RAY_K, RAY_H, RAY_ZC = 80.0, 60.0, 1.2
    kamera = Kamera([0.0, RAY_H, RAY_ZC], [0.0, 0.0, RAY_ZC], gg, yy,
                    fov=2 * math.degrees(math.atan(960.0 / (RAY_K * RAY_H))),
                    yukari=(0, 0, 1))
    # YARIKURE ISIGI: varsayilani kapali, burada acik. Tepeden bakista
    # her sey yukari bakan yuzey oldugu icin etkisi az; rayin metal
    # parlakligini bozmamasi icin raylar isiksiz cizildi.
    _yer = tuple(int(v * 0.42) for v in asfalt)
    s.ciz(d, kamera, cim, yarikure=(gok, _yer, 0.22))

    if KAT != 1:
        im = im.resize((G, Y), Image.LANCZOS)
    d = ImageDraw.Draw(im, "RGBA")

    def ekr(x, z):
        """Yer noktasi -> TAM cozunurlukte ekran koordinati."""
        e = kamera.ekrana(kamera.kameraya(np.array([[x, 0.0, z]])))
        return float(e[0][0]) / KAT, float(e[0][1]) / KAT

    a = math.radians(RAY_A)
    nor = np.array([math.cos(a), 0.0, -math.sin(a)])
    yakin = nor * (RAY_G / 2)          # surucunun ilk gordugu ray

    # --- ROTA CIZGISI: kesikli, krem. Fiziksel bir sey degil, bir niyet.
    # ROTA CIZGISI KISA TUTULDU. 7 m'de cizgi gecidin otesine, cimin
    # icine kadar uzaniyordu ve "tarlaya giriyor" gibi okunuyordu.
    # Bu cizgi bir GUZERGAH degil, gecit boyunca tutulan rota.
    r0 = ekr(mx - math.sin(rota) * 3.6, mz - math.cos(rota) * 3.6)
    r1 = ekr(mx + math.sin(rota) * 3.6, mz + math.cos(rota) * 3.6)
    boy = math.hypot(r1[0] - r0[0], r1[1] - r0[1])
    say = max(2, int(boy / 15.0))
    for i in range(0, say, 2):
        q0, q1 = i / say, min(1.0, (i + 1) / say)
        d.line([(r0[0] + (r1[0] - r0[0]) * q0, r0[1] + (r1[1] - r0[1]) * q0),
                (r0[0] + (r1[0] - r0[0]) * q1, r0[1] + (r1[1] - r0[1]) * q1)],
               fill=KREM, width=4)

    # --- KESME ACISI: rota ile ray arasindaki aci, kesisme noktasinda.
    # Ekran cizgileri duz (kamera tam tepeden bakiyor), o yuzden aci
    # dogrudan ekran vektorlerinden olculebiliyor - yaklasiklik yok.
    kyon = np.array([math.sin(a), 0.0, math.cos(a)])
    k0 = ekr(*(yakin + kyon * -9.0)[[0, 2]])
    k1 = ekr(*(yakin + kyon * 9.0)[[0, 2]])
    # iki ekran dogrusunun kesisimi
    p, r_ = np.array(r0), np.array(r1) - np.array(r0)
    q, sv = np.array(k0), np.array(k1) - np.array(k0)
    payda = r_[0] * sv[1] - r_[1] * sv[0]
    if abs(payda) > 1e-6:
        u = ((q[0] - p[0]) * sv[1] - (q[1] - p[1]) * sv[0]) / payda
        kes = p + r_ * u
        ar = math.degrees(math.atan2(r_[1], r_[0]))
        ak = math.degrees(math.atan2(sv[1], sv[0]))
        fark = (ak - ar) % 180.0
        kesme = fark if fark <= 90.0 else 180.0 - fark
        yari = 86.0
        b0, b1 = sorted(((ar + 180) % 360, ak % 360))
        if b1 - b0 > 180:
            b0, b1 = b1, b0 + 360
        d.arc([kes[0] - yari, kes[1] - yari, kes[0] + yari, kes[1] + yari],
              b0, b1, fill=ren, width=6)
        am = f"{kesme:.0f}°"
        fo = s2.font(34)
        tw = d.textlength(am, font=fo)
        ox = kes[0] + yari * math.cos(math.radians((b0 + b1) / 2)) * 1.42
        oy = kes[1] + yari * math.sin(math.radians((b0 + b1) / 2)) * 1.42
        ox = max(22, min(ox - tw / 2, G - 22 - tw))
        oy = max(880, min(oy - 20, 1040))
        d.rounded_rectangle([ox - 12, oy - 6, ox + tw + 12, oy + 42], 8,
                            fill=(0, 0, 0, 205), outline=ren, width=3)
        s2.yazi(d, (ox, oy), am, 34, ren)

    # --- YAN BEDEL: giris ve cikis yanal konumlari arasindaki ok.
    if anahtar in ("bedel", "oda", "cift"):
        gx, gy = ekr(mx, 0.0)
        cx, _ = ekr(mx - bedel, 0.0)
        oy = 1160.0
        for xx in (gx, cx):
            d.line([(min(xx, G - 3), gy), (min(xx, G - 3), oy)],
                   fill=ren + (150,), width=3)
        d.line([(gx, oy), (cx, oy)], fill=ren, width=5)
        # Ok uclari: aciklik iki ucu almiyorsa (tek hatta 57 px) uclar
        # DISA doner, yoksa ok basi okun kendisini yiyor.
        ice = abs(gx - cx) > 56
        for xx, yon in ((gx, -1 if ice else 1), (cx, 1 if ice else -1)):
            d.polygon([(xx, oy), (xx + 16 * yon, oy - 9),
                       (xx + 16 * yon, oy + 9)], fill=ren)
        bm = f"{bedel:.2f} m yana".replace(".", ",")
        fo = s2.font(30)
        tw = d.textlength(bm, font=fo)
        bx = max(22, min((gx + cx) / 2 - tw / 2, G - 22 - tw))
        d.rounded_rectangle([bx - 12, oy + 12, bx + tw + 12, oy + 58], 8,
                            fill=(0, 0, 0, 205), outline=ren, width=3)
        s2.yazi(d, (bx, oy + 16), bm, 30, ren)

    # --- SERIDIN YAN ODASI: 2,40 m'lik koridorun kenarlari.
    if anahtar in ("oda", "cift"):
        for yan in (-1, 1):
            ox, _ = ekr(yan * RAY_ODA / 2, 0.0)
            d.line([(ox, 790), (ox, 1200)], fill=(120, 214, 140, 210), width=4)
        om = "oda 2,40 m"
        fo = s2.font(24)
        tw = d.textlength(om, font=fo)
        lx, _ = ekr(-RAY_ODA / 2, 0.0)
        lx = max(14, min(lx - 10, G - 28 - tw))
        d.rounded_rectangle([lx, 790, lx + tw + 24, 830], 8,
                            fill=(0, 0, 0, 190), outline=(120, 214, 140), width=2)
        s2.yazi(d, (lx + 12, 794), om, 24, (150, 224, 168))

    # --- 2B gostergeler -----------------------------------------------------
    fo = s2.font(40)
    tw = d.textlength(etiket, font=fo)
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ren, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ren, ortala=True)
    fo2 = s2.font(28)
    aw = d.textlength(aciklama, font=fo2)
    d.rounded_rectangle([(G - aw) / 2 - 18, 400, (G + aw) / 2 + 18, 442], 10,
                        fill=(0, 0, 0, 150))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # PANEL. Ev standardi: px=62, pw=G-124 -> ic sag kenar 990.
    # Yukseklik faza gore: cubuklu fazlarda 300, yalin fazlarda 236.
    cubuklu = anahtar in ("bedel", "oda", "cift")
    ph = 300 if cubuklu else 236
    px, py, pw = 62, 450, G - 124
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    sag = px + pw - 30
    ic = px + 26
    s2.yazi(d, (ic, py + 14),
            "GEOMETRİ · HEPSİ HESAP" if cubuklu else "RAYIN İSTEDİĞİ AÇI",
            22, (150, 155, 162))

    if cubuklu:
        yuzde = f"%{100.0 * bedel / RAY_ODA:.0f}"
        s2.yazi(d, (sag - d.textlength(yuzde, font=s2.font(48)), py + 6),
                yuzde, 48, ren)
        s2.yazi(d, (ic, py + 46),
                "yan bedel = raylar arası dik mesafe × sin(90° − ray açısı)",
                19, (124, 132, 142))
        _ray_cubuk(d, ic, py + 82, pw - 56, bedel, ren, hat)
        s2.yazi(d, (ic, py + 222), notu, 21, (150, 158, 168))
        s2.yazi(d, (ic, py + 254),
                "Dönüşe ayıracağın mesafe ÖLÇÜLMEDİ: viraj yarıçapı yok.",
                21, (150, 158, 168))
    else:
        if anahtar == "aci":
            satirlar = [
                (62, "Ray yolu dik kesseydi düz gitmen yeterdi.", 26, KREM),
                (98, "Kesmiyor: bu geçit 60° duruyor.", 26, KREM),
                (146, "Düz gidersen tekerin raya 60°'de giriyor —", 26, ren),
                (182, "oluk onu yanına çekebilir.", 26, ren),
            ]
        else:
            satirlar = [
                (62, "90°'yi kovalarken şeritten taşarsan kazandığın", 26, KREM),
                (98, "açının bedelini başka yerden ödersin.", 26, KREM),
                (146, "Dikliği koru: yatışta gereken tutuş = tan(yatış),", 26, ren),
                (182, "dik duruşta sıfır (ders 16).", 26, ren),
            ]
        for dy, metin, punto, renk in satirlar:
            s2.yazi(d, (ic, py + dy), metin, punto, renk)

    return im




# ================= DERS 39: DONUSTE ARKA AKSIN ICERI KESMESI ===============
# TEPEDEN PLAN GORUNUMU. Dersin olctugu sey iki IZ arasindaki yanal
# mesafe; ne yan gorus ne surucu gorusu bunu gosterebiliyor.
#
# IKI YONTEM, BIRBIRINI DENETLIYOR (ayrintisi scripts/olcum/hes39.py)
#   KAPALI FORMUL  kesme = R - sqrt(R^2 - L_etkin^2),  L_etkin =
#       sqrt(L1^2 + L2^2 + ...). Bu bir SINIR degeri: arac sonsuza
#       kadar ayni yaricapta donuyor varsayiyor.
#   BENZETIM (tractrix)  oncu her adimda ilerlerken ardindaki nokta
#       ondan L uzakta, kendi ESKI yerine dogru kaliyor.
#
# EKRANDAKI SAYI BENZETIMDEN GELIYOR. Cunku 90 derecelik bir kosede
# dorse sinira YETISEMIYOR: olculen 2,30 m, kapali formulun verdigi
# 3,90 m degil - %59'u. Formulu oldugu gibi yazsaydik kose dersinde
# sayiyi %70 sisirmis olurduk. Iki yontem 360 derecede bulusuyor
# (3,893 / 3,903); ikisinin de dogrulamasi bu.
#
# CIZIM HESABA UYDURULMUYOR, HESAPTAN TURUYOR: cekicinin ve dorsenin
# govdeleri benzetimin verdigi uc noktaya (on aks, kral boynu, dorse
# aksi) oturtuluyor.
OT_R = 12.0          # on aksin donus yaricapi (serit ekseni)
OT_ACI = 90.0        # kosenin donus acisi (derece)
OT_L1 = 3.80         # cekici dingil mesafesi (VARSAYIM, ekranda)
OT_L2 = 8.00         # dorse kral boynu - aks (VARSAYIM, ekranda)
OT_MOTO_L = 1.470    # modelin KAYITLI aks konumlarindan (varsayim degil)
OT_SERIT = 3.50
OT_ADIM = 0.005      # benzetim adimi (m); 0,0025'e kadar sonuc 1 mm icinde
OT_KAT = 3           # supersampling kati
OT_IC, OT_DIS = 7.60, OT_R + 1.5 * OT_SERIT      # yol kaplamasinin sinirlari
OT_SER_IC = OT_R - OT_SERIT / 2                  # 10,25 - seridin ic kenari

# (etiket, aciklama, arac, notu)
OT_NOKTA = {
    "iz":     ("ARKA AKS AYNI İZDEN GELMEZ", "içerideki daha kısa yolu keser",
               "tir", "r = √(R² − L²) · saf geometri, dış kaynak yok"),
    "moto":   ("SENİNKİ DOKUZ SANTİM", "1,47 m dingil · 90° köşede 0,09 m",
               "moto", "dingil mesafesi modelin kayıtlı aks konumlarından"),
    "tir":    ("TIR 2,91 m KESİYOR", "aynı köşe, aynı hesap · 32 kat fark",
               "tir", "etkin dingil √(3,80² + 8,00²) = 8,86 m (varsayım)"),
    "ada":    ("DÖNDÜKÇE BÜYÜYOR", "90° köşede 2,91 m · adada 3,85 m",
               "tir", "dorse ancak dönmeye devam ettikçe sınıra yaklaşıyor"),
    "bosluk": ("İÇ TARAF ONUN YOLU", "şerit 10,25'te başlıyor, dorse 9,09'dan geçiyor",
               "ikisi", "şeritte kalsan dorse senin içinden geçmezdi"),
    "kural":  ("UZUN ARACIN ARKASINDA KAL", "dönüşü bitsin, sonra geç",
               "arkada", "iç tarafı hiç seçme: kesme hep oraya doğru"),
}

OT_FAZ = [(4.0, "iz")]
_OT_IZ = {}          # benzetim onbellegi: her karede bastan kosmasin


def ot_faz_ayarla(metin):
    """sahne_fazlari: "4:iz, 12:moto, 20:tir, 28:ada, 36:bosluk, 45:kural" """
    global OT_FAZ
    if not metin:
        return
    f = []
    for parca in metin.split(","):
        t_str, _, ad = parca.strip().partition(":")
        ad = ad.strip()
        if ad not in OT_NOKTA:
            raise SystemExit(f"HATA: bilinmeyen off-track noktasi '{ad}'")
        f.append((float(t_str), ad))
    OT_FAZ = sorted(f)


def ot_evre(t):
    ad, bas = OT_FAZ[0][1], OT_FAZ[0][0]
    for z, a in OT_FAZ:
        if t >= z:
            ad, bas = a, z
    return ad, bas


def ot_etkin(dingiller):
    return math.sqrt(sum(x * x for x in dingiller))


def ot_kapali(R, dingiller):
    """Tam gelismis (sinir) kesme. R <= L_etkin ise donus tek hamlede yok."""
    L = ot_etkin(dingiller)
    return None if R <= L else R - math.sqrt(R * R - L * L)


def _ot_on_yolu(R, don_aci, duz=40.0, cikis=25.0, adim=OT_ADIM):
    """Duz giris, R yaricapli yay, DUZ CIKIS.

    CIKIS DUZLUGU NEDEN SART: dorse kosenin bittigi yerde durmuyor,
    duze ciktiktan sonra da iceri kesmeye devam ediyor. Olcum yayin
    sonunda kesilirse 2,30 m cikiyor; gercek deger 2,91 m. Ilk surumde
    cikis yoktu ve ekrandaki sayi %21 eksikti.
    """
    yol = [(-R, -duz + i * adim) for i in range(int(duz / adim) + 1)]
    for i in range(1, int(math.radians(don_aci) * R / adim) + 1):
        a = math.pi - i * adim / R
        yol.append((R * math.cos(a), R * math.sin(a)))
    bx, bz = yol[-1]
    ux = math.sin(math.radians(don_aci))
    uz = math.cos(math.radians(don_aci))
    for i in range(1, int(cikis / adim) + 1):
        yol.append((bx + i * adim * ux, bz + i * adim * uz))
    return yol


def _ot_izle(yol, L):
    """Tractrix: ardindaki nokta onculden L uzakta, kendi eski yerine dogru."""
    bx, bz = yol[0][0], yol[0][1] - L
    iz = [(bx, bz)]
    for ax, az in yol[1:]:
        dx, dz = ax - bx, az - bz
        n = math.hypot(dx, dz) or 1.0
        bx, bz = ax - L * dx / n, az - L * dz / n
        iz.append((bx, bz))
    return iz


def ot_izler(R, dingiller, don_aci=OT_ACI):
    """On aks + her dingilin izi; ilk eleman on aksin yolu. Onbellekli."""
    k = (R, dingiller, don_aci)
    if k not in _OT_IZ:
        hepsi = [_ot_on_yolu(R, don_aci)]
        for L in dingiller:
            hepsi.append(_ot_izle(hepsi[-1], L))
        _OT_IZ[k] = hepsi
    return _OT_IZ[k]


def ot_kesme(R, dingiller, don_aci=OT_ACI):
    """Son dingilin merkeze EN COK yaklastigi yerdeki kesme (m)."""
    son = ot_izler(R, dingiller, don_aci)[-1]
    return R - min(math.hypot(x, z) for x, z in son)


def _ot_nokta(yaricap, teta_derece):
    a = math.radians(teta_derece)
    return np.array([yaricap * math.cos(a), 0.0, yaricap * math.sin(a)])


def _ot_duzlem(p):
    """Benzetimin (x, z) ikilisini sahne noktasina cevirir."""
    return np.array([p[0], 0.0, p[1]])


def _ot_yay(s, ic, dis, renk, katman, t0=88.0, t1=182.0, adim=3.0,
            oynama=0, tohum=0):
    """Viraj merkezli halka dilimi. Tonlar karo indisinden turedigi icin
    kare kare SABIT (ders 37'de olculdu: hareketsiz kamerada dokunun
    dosya maliyeti +0,0 MB)."""
    i, t = 0, t0
    while t < t1 - 1e-9:
        tb = min(t1, t + adim)
        c = renk
        if oynama:
            o = _ton(i * 3 + 7, tohum, oynama)
            c = tuple(max(0, min(255, v + o)) for v in renk)
        s.yuzey([_ot_nokta(ic, t).tolist(), _ot_nokta(dis, t).tolist(),
                 _ot_nokta(dis, tb).tolist(), _ot_nokta(ic, tb).tolist()],
                c, katman=katman)
        t, i = tb, i + 1


def _ot_duz(s, x0, x1, z0, z1, renk, katman, karo=3.0, oynama=0, tohum=0):
    j, x = 0, x0
    while x < x1 - 1e-9:
        xb = min(x1, x + karo)
        i, z = 0, z0
        while z < z1 - 1e-9:
            zb = min(z1, z + karo)
            c = renk
            if oynama:
                o = _ton(i * 3 + 7, j * 5 + tohum, oynama)
                c = tuple(max(0, min(255, v + o)) for v in renk)
            s.yuzey([[x, 0.0, z], [xb, 0.0, z], [xb, 0.0, zb], [x, 0.0, zb]],
                    c, katman=katman)
            z, i = zb, i + 1
        x, j = xb, j + 1


def _ot_serit_izi(s, iz, yaricap_en_az, renk, katman, kalin=0.11,
                  en_alt=-0.5):
    """Benzetimin verdigi izi serit serit cizer (yay degil: gercek yol).

    en_alt: bundan geride cizilmiyor. Duz kuyruk kadrajin altina kadar
    iniyor ve ekranda bir SERIT CIZGISI gibi okunuyordu.
    """
    for i in range(0, len(iz) - 1, 6):
        a, b = iz[i], iz[min(i + 6, len(iz) - 1)]
        if a[1] < en_alt or a[0] > 11.0:
            continue
        dx, dz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dz)
        if n < 1e-9:
            continue
        nx, nz = -dz / n * kalin, dx / n * kalin
        s.yuzey([[a[0] + nx, 0.0, a[1] + nz], [b[0] + nx, 0.0, b[1] + nz],
                 [b[0] - nx, 0.0, b[1] - nz], [a[0] - nx, 0.0, a[1] - nz]],
                renk, katman=katman)


def _ot_kutu(s, p0, p1, genis, renk, katman, on=0.0, arka=0.0):
    """Plan gorunumunde arac govdesi: p0 (arka) - p1 (on) ekseni boyunca."""
    eks = p1 - p0
    boy = float(np.linalg.norm(eks))
    if boy < 1e-9:
        return
    u = eks / boy
    n = np.array([u[2], 0.0, -u[0]])
    a, b = p0 - u * arka, p1 + u * on
    s.yuzey([(a + n * genis / 2).tolist(), (b + n * genis / 2).tolist(),
             (b - n * genis / 2).tolist(), (a - n * genis / 2).tolist()],
            renk, katman=katman)
    s.yuzey([(a + n * genis * 0.30).tolist(), (b + n * genis * 0.30).tolist(),
             (b + n * genis * 0.14).tolist(), (a + n * genis * 0.14).tolist()],
            tuple(int(v * 0.84) for v in renk), katman=katman + 1)


def _ot_teker(s, merkez, yon, yan=1.08):
    u = yon / float(np.linalg.norm(yon))
    n = np.array([u[2], 0.0, -u[0]])
    for s_ in (-1, 1):
        m = merkez + n * (s_ * yan)
        s.yuzey([(m + u * 0.48 + n * 0.17).tolist(),
                 (m - u * 0.48 + n * 0.17).tolist(),
                 (m - u * 0.48 - n * 0.17).tolist(),
                 (m + u * 0.48 - n * 0.17).tolist()], (26, 26, 28), katman=5)


def _ot_cubuk(d, x0, y0, genislik, kesme, ren):
    """Seridin genisligi ile arka aksin kestigi mesafeyi AYNI olcekte
    yan yana koyar.

    Ders 38'den gelen iki ders burada bastan uygulandi, ucuncusu
    ders 39'un ilk karesinde cikti:
      - sayi cubuga sigmiyorsa cubugun DISINA, kendi koyu zeminiyle.
      - fark bandi iki durumda AYNI renkte dolu cizilirse anlam
        tersine donuyor.
      - fark bandi ikinci cubugun USTUNE biniyor; sayi bandin basladigi
        yerin SOLUNDA kalmali, yoksa bandin altinda okunmuyor.
    """
    en = max(OT_SERIT, kesme)
    olcek = genislik / en
    u_ser, u_kes = x0 + OT_SERIT * olcek, x0 + kesme * olcek
    YES = (120, 214, 140)
    bant_bas = min(u_ser, u_kes)

    def cubuk(y, uc, etiket, deger, cerceve, etiket_renk, sinir):
        d.rounded_rectangle([x0, y, max(uc, x0 + 6), y + 44], 8,
                            fill=(48, 56, 66, 230), outline=cerceve, width=3)
        dw = d.textlength(deger, font=s2.font(24))
        ew = d.textlength(etiket, font=s2.font(22))
        ic_sag = min(uc, sinir) - 12
        if uc - x0 < ew + 36:
            # Cubuk etiketi bile almiyor (motosiklette %3): once sayi,
            # sonra etiket, ikisi de cubugun DISINDA. Ilk surumde etiket
            # cubuga sigmadigi halde iceri yaziliyordu ve sayi kutusu
            # tam onun ustune biniyordu.
            vx = uc + 14
            d.rounded_rectangle([vx - 8, y + 4, vx + dw + 8, y + 40], 6,
                                fill=(16, 20, 26, 235))
            s2.yazi(d, (vx, y + 8), deger, 24, cerceve)
            s2.yazi(d, (vx + dw + 20, y + 9), etiket, 22, etiket_renk)
        elif ic_sag - (x0 + 12 + ew) >= dw + 14:
            s2.yazi(d, (x0 + 12, y + 9), etiket, 22, etiket_renk)
            s2.yazi(d, (ic_sag - dw, y + 8), deger, 24, KREM)
        else:
            s2.yazi(d, (x0 + 12, y + 9), etiket, 22, etiket_renk)
            vx = min(uc + 14, x0 + genislik - dw)
            d.rounded_rectangle([vx - 8, y + 4, vx + dw + 8, y + 40], 6,
                                fill=(16, 20, 26, 235))
            s2.yazi(d, (vx, y + 8), deger, 24, cerceve)

    cubuk(y0, u_ser, "ŞERİT GENİŞLİĞİ", "3,50 m", YES, (150, 224, 168),
          x0 + genislik)
    cubuk(y0 + 56, u_kes, "ARKA AKS BU KADAR KESİYOR",
          f"{kesme:.2f} m".replace(".", ","), ren, (190, 196, 204), bant_bas)

    sag_ = max(u_ser, u_kes)
    asiyor = kesme > OT_SERIT
    bren = ren if asiyor else YES
    if sag_ - bant_bas > 2:
        if asiyor:
            d.rounded_rectangle([bant_bas, y0 + 56, sag_, y0 + 100], 8,
                                fill=bren + (110,), outline=bren, width=3)
        else:
            d.rounded_rectangle([bant_bas, y0 + 56, sag_, y0 + 100], 8,
                                outline=bren + (190,), width=3)
            x = bant_bas + 10
            while x < sag_ - 4:
                d.line([(x, y0 + 97), (min(x + 13, sag_ - 3), y0 + 59)],
                       fill=bren + (90,), width=2)
                x += 15

    fm = (f"şeridin %{100.0 * kesme / OT_SERIT:.0f}'ini yutuyor" if not asiyor
          else f"ŞERİTTEN {kesme - OT_SERIT:.2f} m GENİŞ".replace(".", ","))
    tw = d.textlength(fm, font=s2.font(26))
    o = (bant_bas + sag_) / 2
    ex = max(x0, min(o - tw / 2, x0 + genislik - tw))
    d.line([(o, y0 + 100), (o, y0 + 112)], fill=bren, width=3)
    s2.yazi(d, (ex, y0 + 114), fm, 26, bren)


def _ot_buyume(d, x0, y0, genislik, ren):
    """Donus acisi arttikca kesmenin sinira yaklasmasi. Dort degerin
    dordu de benzetimden; sinir kapali formulden."""
    sinir = ot_kapali(OT_R, (OT_L1, OT_L2))
    satir = [("90° köşe", ot_kesme(OT_R, (OT_L1, OT_L2), 90.0), ren),
             ("180° dönüş", ot_kesme(OT_R, (OT_L1, OT_L2), 180.0), TURUNCU),
             ("ada (270°)", ot_kesme(OT_R, (OT_L1, OT_L2), 270.0), KIRMIZI),
             ("sınır · formül", sinir, (150, 158, 168))]
    # Etiket sutunu 150 px'ti ve "sinir (formul)" 14 px tasiyordu
    # (tasma.py yakaladi). 178 px en uzun etiketi de aliyor.
    ETI = 178
    olcek = (genislik - ETI - 110) / sinir      # 110 px sagdaki sayiya
    for i, (ad, v, c) in enumerate(satir):
        y = y0 + i * 34
        s2.yazi(d, (x0, y + 3), ad, 22, (170, 176, 184))
        bx = x0 + ETI
        kesik = (i == 3)
        if kesik:
            d.rounded_rectangle([bx, y, bx + v * olcek, y + 26], 5,
                                outline=c + (200,), width=3)
        else:
            d.rounded_rectangle([bx, y, bx + v * olcek, y + 26], 5,
                                fill=c + (150,), outline=c, width=2)
        s2.yazi(d, (bx + v * olcek + 12, y + 1),
                f"{v:.2f} m".replace(".", ","), 22, c)
    # serit genisliginin nerede oldugunu gosteren dikey cizgi
    sx = x0 + ETI + OT_SERIT * olcek
    d.line([(sx, y0 - 6), (sx, y0 + 4 * 34 - 2)], fill=(150, 224, 168), width=3)
    s2.yazi(d, (sx + 8, y0 + 4 * 34 - 2), "şerit 3,50 m", 20, (150, 224, 168))


def kare_offtrack3b(t):
    """TEPEDEN: on aksin izi, arka aksin izi ve aradaki fark."""
    anahtar, faz_bas = ot_evre(t)
    etiket, aciklama, arac, notu = OT_NOKTA[anahtar]
    dingil = (OT_MOTO_L,) if arac == "moto" else (OT_L1, OT_L2)
    izler = ot_izler(OT_R, dingil)
    kesme = ot_kesme(OT_R, dingil)
    r_arka = OT_R - kesme
    ren = YESIL if arac == "moto" else (KIRMIZI if kesme > OT_SERIT else TURUNCU)
    gok, cim, asfalt = _palet()

    KAT = OT_KAT
    gg, yy = G * KAT, Y * KAT
    im = Image.new("RGB", (gg, yy), cim)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # --- zemin -------------------------------------------------------------
    # Ic kenar 7,60 m: seridin ic kenari 10,25 m, arada KAPLI BANKET var.
    # Boyle bir virajda banketin genis olmasinin sebebi zaten bu ders:
    # dorse seride sigmiyor. Banket olmasaydi dorse cime basardi ve kare
    # "cizim bozuk" gibi okunurdu - oysa geometri dogruydu.
    karsi = tuple(int(c * 0.94) for c in asfalt)
    bank = tuple(int(c * 0.88) for c in asfalt)
    orta = OT_R + OT_SERIT / 2
    _ot_duz(s, -26.0, 17.0, -16.0, 26.0, cim, 0, karo=2.4, oynama=5, tohum=3)
    _ot_yay(s, OT_IC - 1.2, OT_DIS + 1.2, cim, 0, oynama=5, tohum=11)
    _ot_yay(s, OT_IC, OT_SER_IC, bank, 1, oynama=6, tohum=29)
    _ot_yay(s, OT_SER_IC, orta, asfalt, 1, oynama=7, tohum=23)
    _ot_yay(s, orta, OT_DIS, karsi, 1, oynama=7, tohum=19)
    for a, b, c in ((-OT_DIS, -orta, karsi), (-orta, -OT_SER_IC, asfalt),
                    (-OT_SER_IC, -OT_IC, bank)):
        _ot_duz(s, a, b, -16.0, 0.0, c, 1, karo=2.2, oynama=7, tohum=19)
    for a, b, c in ((OT_IC, OT_SER_IC, bank), (OT_SER_IC, orta, asfalt),
                    (orta, OT_DIS, karsi)):
        _ot_duz(s, 0.0, 15.0, a, b, c, 1, karo=2.2, oynama=7, tohum=23)
    for yar in (OT_SER_IC, OT_DIS):
        _ot_yay(s, yar - 0.07, yar + 0.07, (198, 198, 193), 2)
        _ot_duz(s, -yar - 0.07, -yar + 0.07, -16.0, 0.0, (198, 198, 193), 2)
        _ot_duz(s, 0.0, 15.0, yar - 0.07, yar + 0.07, (198, 198, 193), 2)
    for k in range(14):
        t0 = 90.0 + k * 6.6
        _ot_yay(s, orta - 0.07, orta + 0.07, (205, 205, 200), 2,
                t0=t0, t1=min(182.0, t0 + 3.4), adim=3.4)
    for k in range(6):
        z0 = -1.6 - k * 2.8
        _ot_duz(s, -orta - 0.07, -orta + 0.07, z0 - 1.4, z0, (205, 205, 200),
                2, karo=1.4)
        x0 = 1.6 + k * 2.8
        _ot_duz(s, x0, x0 + 1.4, orta - 0.07, orta + 0.07, (205, 205, 200),
                2, karo=1.4)

    # --- IZLER: benzetimin verdigi gercek yollar ---------------------------
    # LUN NEDEN HALKA DEGIL: ilk denemede r_arka ile R arasini duz bir
    # halka dilimi olarak boyamistim. O, dorsenin HIC GECMEDIGI yeri de
    # supurulmus gosteriyordu - donusun basinda dorse hala disarida.
    # Dogrusu: her acida ic yaricap, dorsenin O ACIDAN gecerken sahip
    # oldugu yaricap. Benzetim zaten onu veriyor.
    lun = tuple(int(k * 0.42 + z_ * 0.58) for k, z_ in zip(ren, asfalt))
    son_iz = izler[-1]
    adm = max(1, len(son_iz) // 420)
    onc = None
    for i in range(0, len(son_iz), adm):
        x_, z_ = son_iz[i]
        yar = math.hypot(x_, z_)
        tt = math.degrees(math.atan2(z_, x_))
        if (onc is not None and abs(tt - onc[1]) < 24.0
                and OT_R - yar > 0.04 and z_ > -0.5 and x_ < 11.0):
            s.yuzey([_ot_nokta(onc[0], onc[1]).tolist(),
                     _ot_nokta(OT_R, onc[1]).tolist(),
                     _ot_nokta(OT_R, tt).tolist(),
                     _ot_nokta(yar, tt).tolist()], lun, katman=2)
        onc = (yar, tt)
    _ot_serit_izi(s, izler[0], OT_R, MAVI, 2, kalin=0.13)
    _ot_serit_izi(s, izler[-1], OT_R, ren, 2, kalin=0.13)
    if anahtar == "ada":
        # sinir degerinin nereye dustugunu kesikli yayla goster
        sin_r = OT_R - ot_kapali(OT_R, dingil)
        for k in range(16):
            t0 = 90.0 + k * 5.0
            _ot_yay(s, sin_r - 0.09, sin_r + 0.09, KIRMIZI, 2,
                    t0=t0, t1=t0 + 2.6, adim=2.6)

    # --- araclar: govdeler benzetimin UC NOKTASINA oturuyor ----------------
    global _ot_tek
    _ot_tek = (globals().get("_ot_tek", 0.0) + 0.20) % (2 * math.pi)
    # "bosluk" fazinda TIR donusun SONUNDA degil, %90'inda duruyor:
    # cekici motosikleti gecmis (teta 118°), dorse daha varmamis
    # (teta 179°, yaricap 10,85 m). Sonda cizilince motosiklet dorsenin
    # USTUNE dusuyordu ve kare "bisiklet dorsenin damında" gibi
    # okunuyordu - oysa anlatilmak istenen tam tersi: HENUZ gelmedi.
    # DURUS ANI: yolun sonu degil, kesmenin EN COK oldugu an - cizilen
    # bosluk ile yazilan sayi o zaman ayni seyi gosteriyor.
    # "bosluk" fazinda yolun %66'si: cekici motosikleti gecmis
    # (teta 107° < 118°), dorsenin govdesi 1,13 m otede ve KAPANIYOR.
    # Daha gec bir anda motosiklet dorsenin govdesinin icinde kaliyor,
    # daha erken anda cekici henuz gecmemis oluyor; aralik dar, cunku
    # gercekte de dar.
    son_i = izler[-1]
    i_son = min(range(len(son_i)), key=lambda k: math.hypot(*son_i[k]))
    # TIR sabit durmuyor: faz boyunca 7 saniyede yolun bir parcasini
    # yavasca aliyor, sonra duruyor. Bitis durusu kesmenin EN COK
    # oldugu an - cizilen bosluk ile yazilan sayi orada ayni sey.
    # "bosluk" fazinda dorse motosiklete VARMADAN duruyor (%62): daha
    # ileride govde motosikletin uzerine biniyor ve kare "cizim bozuk"
    # gibi okunuyor, oysa anlatilan sey yaklasmasi.
    N_iz = len(son_i) - 1
    u = min(1.0, max(0.0, (t - faz_bas) / 7.0))
    u = u * u * (3.0 - 2.0 * u)                     # yumusak giris-cikis
    bas_pay = 0.50 if anahtar == "bosluk" else 0.62
    bit = int(N_iz * 0.645) if anahtar == "bosluk" else i_son
    i_arac = int(N_iz * bas_pay + (bit - N_iz * bas_pay) * u)
    if arac in ("tir", "ikisi", "arkada"):
        F, K, T = (_ot_duzlem(izler[0][i_arac]), _ot_duzlem(izler[1][i_arac]),
                   _ot_duzlem(izler[2][i_arac]))
        _ot_kutu(s, T, K, 2.55, (188, 190, 196), 3, on=1.40, arka=1.60)
        _ot_kutu(s, K, F, 2.50, (196, 86, 58), 3, on=1.25, arka=0.45)
        _ot_teker(s, T, K - T)
        _ot_teker(s, K, F - K, yan=0.98)
        _ot_teker(s, F, F - K, yan=0.98)
    if arac in ("moto", "ikisi", "arkada"):
        if arac == "moto":
            P = _ot_duzlem(izler[0][i_son])
            ileri = np.array([1.0, 0.0, 0.0])
        elif arac == "ikisi":
            # Motosiklet SERITTE DEGIL, bankette: ic tarafa suzulmus.
            # Serit 10,25 m'de basliyor, dorse 9,09 m'den geciyor - yani
            # seritte kalan bir surucuyu dorse ALMIYOR. Tehlike tam
            # olarak ic tarafa gecmekte; kare de onu gostermeli.
            P = _ot_nokta(9.30, 100.0)
            ileri = _ot_nokta(9.30, 99.0) - P
        else:
            P, ileri = _ot_nokta(OT_R, 175.0), _ot_nokta(OT_R, 174.0) - _ot_nokta(OT_R, 175.0)
        aci = math.atan2(float(ileri[0]), float(ileri[2]))
        golge(s, float(P[0]), float(P[2]), zemin=asfalt, aci=aci)
        model, _, _ = motosiklet(0.0, _ot_tek, 0.0)
        s.ekle(model, R=donus([0, 1, 0], aci),
               t=[float(P[0]), 0.02, float(P[2])])

    # --- kamera: tam tepeden -----------------------------------------------
    # Olcek faza gore: motosiklet 1,47 m, TIR 13,6 m. Ayni olcekte biri
    # okunmuyor; faz kesmesi zaten var, kamera da orada degisiyor.
    OLCEK, HEDEF = ((100.0, (0.0, 12.70)) if arac == "moto"
                    else (34.0, (-4.7, 8.11)))
    kamera = Kamera([HEDEF[0], 60.0, HEDEF[1]], [HEDEF[0], 0.0, HEDEF[1]],
                    gg, yy,
                    fov=2 * math.degrees(math.atan(960.0 / (OLCEK * 60.0))),
                    yukari=(0, 0, 1))
    _yer = tuple(int(v * 0.42) for v in asfalt)
    s.ciz(d, kamera, cim, yarikure=(gok, _yer, 0.22))

    if KAT != 1:
        im = im.resize((G, Y), Image.LANCZOS)
    d = ImageDraw.Draw(im, "RGBA")

    def ekr(p):
        e = kamera.ekrana(kamera.kameraya(np.array([p])))
        return float(e[0][0]) / KAT, float(e[0][1]) / KAT

    # --- kesme olcusu: arka aksin merkeze EN COK yaklastigi yerde ----------
    # Iki uc da AYNI yaricap dogrultusunda; aradaki mesafe tam olarak
    # (R - r). Ekranda egri bir sey olculmuyor.
    son = izler[-1]
    i_yakin = min(range(len(son)), key=lambda i: math.hypot(*son[i]))
    t_yakin = math.degrees(math.atan2(son[i_yakin][1], son[i_yakin][0]))
    if kesme * OLCEK > 26:
        a = ekr(_ot_nokta(OT_R, t_yakin).tolist())
        b = ekr(_ot_nokta(r_arka, t_yakin).tolist())
        d.line([a, b], fill=ren, width=5)
        for q, yon in ((a, 1), (b, -1)):
            ux, uy = b[0] - a[0], b[1] - a[1]
            nn = math.hypot(ux, uy) or 1.0
            ux, uy = ux / nn * yon, uy / nn * yon
            d.polygon([(q[0], q[1]),
                       (q[0] + 16 * ux - 8 * uy, q[1] + 16 * uy + 8 * ux),
                       (q[0] + 16 * ux + 8 * uy, q[1] + 16 * uy - 8 * ux)],
                      fill=ren)
        m = f"{kesme:.2f} m içeri".replace(".", ",")
        tw = d.textlength(m, font=s2.font(28))
        mx = max(22, min((a[0] + b[0]) / 2 - tw - 34, G - 22 - tw))
        my = max(812, min((a[1] + b[1]) / 2 - 56, 1176))
        d.line([(mx + tw + 10, my + 18), ((a[0] + b[0]) / 2 - 4,
                                          (a[1] + b[1]) / 2 - 4)],
               fill=ren + (170,), width=3)
        d.rounded_rectangle([mx - 12, my - 6, mx + tw + 12, my + 38], 8,
                            fill=(0, 0, 0, 212), outline=ren, width=3)
        s2.yazi(d, (mx, my), m, 28, ren)

    # --- 2B gostergeler -----------------------------------------------------
    tw = d.textlength(etiket, font=s2.font(40))
    d.rounded_rectangle([(G - tw) / 2 - 28, 318, (G + tw) / 2 + 28, 396], 16,
                        fill=(0, 0, 0, 190), outline=ren, width=5)
    s2.yazi(d, (G / 2, 330), etiket, 40, ren, ortala=True)
    aw = d.textlength(aciklama, font=s2.font(28))
    d.rounded_rectangle([(G - aw) / 2 - 18, 400, (G + aw) / 2 + 18, 442], 10,
                        fill=(0, 0, 0, 150))
    s2.yazi(d, (G / 2, 404), aciklama, 28, KREM, ortala=True)

    # PANEL. Ev standardi: px=62, pw=G-124 -> ic sag kenar 990.
    cubuklu, buyume = anahtar in ("moto", "tir"), anahtar == "ada"
    ph = 300 if (cubuklu or buyume) else 236
    px, py, pw = 62, 450, G - 124
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    sag, ic = px + pw - 30, px + 26
    s2.yazi(d, (ic, py + 14),
            "GEOMETRİ · BENZETİMLE ÖLÇÜLDÜ" if (cubuklu or buyume)
            else "ARKA AKSIN İZİ", 22, (150, 155, 162))

    if cubuklu:
        yuzde = f"%{100.0 * kesme / OT_SERIT:.0f}"
        s2.yazi(d, (sag - d.textlength(yuzde, font=s2.font(48)), py + 6),
                yuzde, 48, ren)
        s2.yazi(d, (ic, py + 46),
                f"R = {OT_R:.0f} m · 90° köşe + düz çıkış · dingil "
                f"{ot_etkin(dingil):.2f} m".replace(".", ","),
                19, (124, 132, 142))
        _ot_cubuk(d, ic, py + 82, pw - 56, kesme, ren)
        s2.yazi(d, (ic, py + 222), notu, 21, (150, 158, 168))
        s2.yazi(d, (ic, py + 254),
                "Düşük hız geometrisi: lastik kayması ÖLÇÜLMEDİ.",
                21, (150, 158, 168))
    elif buyume:
        s2.yazi(d, (ic, py + 44), "Dorse sınıra ancak dönmeye devam ettikçe "
                "yaklaşıyor:", 24, KREM)
        _ot_buyume(d, ic, py + 84, pw - 56, ren)
        s2.yazi(d, (ic, py + 254),
                "Sınır: R − √(R² − L²). Benzetim 360°'de ona oturuyor.",
                21, (150, 158, 168))
    else:
        if anahtar == "iz":
            satirlar = [("Gövde arka tekerin dairesine teğettir; o yüzden", KREM),
                        ("arka aks daha küçük bir daire çizer.", KREM),
                        ("Aradaki fark senin durduğun yere düşer —", ren),
                        ("hep virajın İÇ tarafına doğru.", ren)]
        elif anahtar == "bosluk":
            satirlar = [("Şeritte kalsan dorse senin içinden geçmezdi.", KREM),
                        ("Burası şerit değil, banket — onun yolu.", KREM),
                        ("Şeridin iç kenarı 10,25 m; dorse 9,09 m'den", ren),
                        ("geçiyor. İç tarafa geçen onun yoluna girer.", ren)]
        else:
            satirlar = [("Uzun aracın yanında durma. Arkasında kal,", KREM),
                        ("dönüşü bitsin, sonra geç.", KREM),
                        ("İç tarafı hiç seçme: kesme hep oraya doğru", ren),
                        ("ve ne kadar olacağını sen bilmiyorsun.", ren)]
        for i, (metin, renk) in enumerate(satirlar):
            s2.yazi(d, (ic, py + 62 + i * 36 + (12 if i >= 2 else 0)),
                    metin, 26, renk)

    return im

# ---------------------------------------------------------------------------
# DERS 40 - U DONUSU ICIN GEREKEN ALAN
# ---------------------------------------------------------------------------
UD_L = 1.470        # dingil mesafesi; modelin KAYITLI aks konumlari, varsayim degil
UD_SERIT = 3.50     # tek serit genisligi
UD_KAT = 3          # supersampling kati
UD_ACILAR = (30.0, 35.0, 40.0, 45.0)
UD_ANA = 35.0       # dersin ana ornegi

UD_FAZ = [(4.0, "cap"), (12.0, "acik"), (20.0, "aralik"),
          (28.0, "karsi"), (36.0, "hamle"), (45.0, "kural")]


def ud_faz_ayarla(metin):
    """YAML'dan faz cizelgesini kurar (tasma taramasi bunu cagiriyor)."""
    global UD_FAZ
    f = []
    for parca in metin.split(","):
        parca = parca.strip()
        if not parca:
            continue
        zaman, _, ad = parca.partition(":")
        f.append((float(zaman), ad.strip()))
    if f:
        UD_FAZ = sorted(f)


def ud_evre(t):
    """Zamandan faz anahtari ve fazin baslangic ani."""
    anahtar, bas = UD_FAZ[0][1], UD_FAZ[0][0]
    for zaman, ad in UD_FAZ:
        if t >= zaman:
            anahtar, bas = ad, zaman
    return anahtar, bas


def ud_yaricaplar(derece):
    """Arka ve on tekerin donus yaricaplari. R_o^2 = R_a^2 + L^2."""
    r = math.radians(derece)
    return UD_L / math.tan(r), UD_L / math.sin(r)


def _ud_yay(s, cx, cz, ic, dis, renk, katman, t0=0.0, t1=360.0, adim=6.0,
            oynama=0, tohum=0):
    """(cx, cz) merkezli halka dilimi. _ot_yay'in merkezi sabit, bu degil.

    Tonlar karo indisinden turedigi icin kare kare SABIT: ayni karo her
    karede ayni ton, yoksa doku titrer ve H.264'un zamansal tahmini
    coker (ders 37'de olculdu).
    """
    i, a = 0, t0
    while a < t1 - 1e-9:
        ab = min(t1, a + adim)
        c = renk
        if oynama:
            o = _ton(i * 3 + 7, tohum, oynama)
            c = tuple(max(0, min(255, v + o)) for v in renk)
        ra, rb = math.radians(a), math.radians(ab)
        s.yuzey([[cx + ic * math.cos(ra), 0.0, cz + ic * math.sin(ra)],
                 [cx + dis * math.cos(ra), 0.0, cz + dis * math.sin(ra)],
                 [cx + dis * math.cos(rb), 0.0, cz + dis * math.sin(rb)],
                 [cx + ic * math.cos(rb), 0.0, cz + ic * math.sin(rb)]],
                c, katman=katman)
        a, i = ab, i + 1


def kare_udonusu3b(t):
    """TEPEDEN: U donusunun cizdigi daire, seridin genisligine karsi."""
    anahtar, faz_bas = ud_evre(t)
    yerel = t - faz_bas
    gok, cim, asfalt = _palet()

    # Ana ornek 35 derece; "aralik" fazinda aci suruyor.
    if anahtar == "aralik":
        # 30'dan 45'e ve geri: izleyici dairenin kuculdugunu gorsun.
        dongu = (yerel % 8.0) / 8.0
        aci = 30.0 + 15.0 * (2 * dongu if dongu < 0.5 else 2 * (1 - dongu))
    else:
        aci = UD_ANA
    Ra, Ro = ud_yaricaplar(aci)
    cap = 2 * Ro

    # Donus merkezi: sag kenardan basliyorsun, merkez R_o kadar solda.
    cx, cz = UD_SERIT - Ro, 0.0
    uc_x = UD_SERIT - cap          # dairenin en sol noktasi
    iki_serit = anahtar in ("karsi", "hamle", "kural")

    KAT = UD_KAT
    # Resim ve kamera SON cozunurlukte: kenar yumusatmayi
    # uc_boyut.ciz_yumusak kendi yapiyor (3B katmanini KAT kat
    # buyuk, saydam bir yuzeye cizip kucultuyor). Eski sahneler
    # kareyi butunuyle buyuk kurup sonunda resize ediyordu; o yol
    # panel yazilarini ikinci kez yumusatiyor.
    im = Image.new("RGB", (G, Y), cim)
    d = ImageDraw.Draw(im, "RGBA")
    s = Sahne()

    # --- zemin -------------------------------------------------------------
    karsi_ren = tuple(int(c * 0.94) for c in asfalt)
    cizgi = (205, 205, 200)
    _ot_duz(s, -11.0, 11.0, -11.0, 11.0, cim, 0, karo=2.2, oynama=5, tohum=3)
    # Kendi seridin 0..3,50; karsi serit -3,50..0.
    _ot_duz(s, 0.0, UD_SERIT, -11.0, 11.0, asfalt, 1, karo=2.0, oynama=7,
            tohum=23)
    # Karsi serit faza gore: tek serit fazlarinda kirmiziya, iki serit
    # fazlarinda kehribara caliyor. Boylece "iki serit yetiyor" fazi
    # oncekilerden yalnizca yaziyla degil, KAREYLE de ayriliyor.
    vurgu = (196, 128, 44) if iki_serit else (168, 66, 58)
    karsi_ren = tuple(int(a_ * 0.76 + b_ * 0.24)
                      for a_, b_ in zip(karsi_ren, vurgu))
    _ot_duz(s, -UD_SERIT, 0.0, -11.0, 11.0, karsi_ren, 1, karo=2.0, oynama=7,
            tohum=19)
    # Kenar cizgileri ve orta cizgi (kesikli).
    for x in (UD_SERIT, -UD_SERIT):
        _ot_duz(s, x - 0.07, x + 0.07, -11.0, 11.0, (198, 198, 193), 2)
    for k in range(8):
        z0 = -10.0 + k * 2.8
        _ot_duz(s, -0.07, 0.07, z0, z0 + 1.6, cizgi, 2, karo=1.6)

    # --- GEREKEN DAIRE -----------------------------------------------------
    # On tekerin izi daireyi CEVRELIYOR, arka teker icinde kaliyor. Gereken
    # alan cevreleyen dairenin capidir: manevra bittiginde ters yonde
    # durman gerekiyor ve butun govde o dairenin icinden geciyor.
    # "kural" da hamleli: once yesil tam daire cizip yaninda "tek yayla
    # sigmiyor" yazmak ayni karede iki ters isaretti. Kapanis karesi
    # yapilmasi GEREKENI gostersin.
    hamleli = anahtar in ("hamle", "kural")
    sigar = hamleli or cap <= (2 * UD_SERIT if iki_serit else UD_SERIT)
    ren = YESIL if sigar else KIRMIZI
    halka = tuple(int(k * 0.40 + z_ * 0.60) for k, z_ in zip(ren, asfalt))

    if hamleli:
        # IKI HAMLELI DONUS - hesaplanarak cizildi, "uc hamle" sozu
        # tekrarlanmadi. Hamle basina kazanilan aci arccos(1 - serit/R):
        # 35 derecede 111,4. Iki hamle 223 veriyor, 180 icin ikisi
        # yetiyor ve yol seridin disina HIC cikmiyor (hes40.py bunu
        # nokta nokta dogruluyor: x 0,00 .. 3,50).
        # Iki yayli yol z=0'dan z=4,8'e uzaniyor; ekranda 4,8 m yukari
        # demek ve orayi panel kapatiyordu - ikinci yay gorunmuyordu.
        # Yolun tamami panelin altinda kalsin diye asagi kaydiriliyor.
        cz = -4.9
        t1 = math.acos(1 - UD_SERIT / Ro)
        p1 = (cx + Ro * math.cos(t1), cz + Ro * math.sin(t1))
        c2 = (2 * p1[0] - cx, 2 * p1[1] - cz)
        f0 = math.degrees(math.atan2(p1[1] - c2[1], p1[0] - c2[0]))
        kalan = 180.0 - math.degrees(t1)
        yaylar = [(cx, cz, 0.0, math.degrees(t1)),
                  (c2[0], c2[1], f0, f0 + kalan)]
        for ox, oz, a0, a1 in yaylar:
            _ud_yay(s, ox, oz, Ra, Ro, halka, 2, t0=a0, t1=a1, adim=4.0)
            for yar, kalin in ((Ro, 0.09), (Ra, 0.07)):
                _ud_yay(s, ox, oz, yar - kalin, yar + kalin, ren, 3,
                        t0=a0, t1=a1, adim=4.0)
    else:
        _ud_yay(s, cx, cz, Ra, Ro, halka, 2, adim=5.0)
        # Izin kendisi: on teker disarida, arka iceride.
        for yar, kalin in ((Ro, 0.09), (Ra, 0.07)):
            _ud_yay(s, cx, cz, yar - kalin, yar + kalin, ren, 3, adim=5.0)

    # --- MOTOSIKLET: dairenin uzerinde ilerliyor ---------------------------
    # Faz basindan itibaren 0'dan 180 dereceye: U donusunun tamami.
    ilerleme = min(1.0, max(0.0, yerel / 6.0))
    if hamleli:
        # Ilk hamle yolun 111,4/180'i, ikincisi kalani. Geri hamlede
        # motosiklet GERI gidiyor ama yolu ayni; govde yonu degismiyor,
        # degisen gidis yonu - tepeden bakarken bu gorunmez, o yuzden
        # ayrica cizilmiyor. Yaniltmamak icin panelde yaziyor.
        pay = math.degrees(t1) / 180.0
        if ilerleme <= pay:
            ta = math.radians(math.degrees(t1) * (ilerleme / pay))
            ox, oz = cx, cz
        else:
            ta = math.radians(f0 + kalan * (ilerleme - pay) / (1 - pay))
            ox, oz = c2
        mx, mz = ox + Ro * math.cos(ta), oz + Ro * math.sin(ta)
    else:
        ta = math.radians(180.0 * ilerleme)
        mx, mz = cx + Ro * math.cos(ta), cz + Ro * math.sin(ta)
    # Gidis yonu dairenin tegeti; tepeden bakarken govde aciyi izliyor.
    # BIRIM: RADYAN. Burada math.degrees() vardi ve hem golge() hem
    # donus() RADYAN aldigi icin motor yanlis yone bakiyordu.
    # Olculdu: gecilen deger 90,0 iken AMAClanan yon 90 derece ama
    # GERCEK yon 116,6 derece (26,6 derece sapma); 50. saniyede
    # gecilen deger 60,0 iken gercek yon -162,3 derece, yani 137,7
    # derece sapma - motor neredeyse ters donuyordu. Golge de ayni
    # yanlis aciyi aliyordu. Kok sebep ders 42'de de vardi (180
    # yerine 180 radyan) ve plakanin "AE" okunmasinin sebebiydi.
    yon = math.atan2(math.cos(ta), -math.sin(ta))
    golge(s, mx, mz, zemin=asfalt, aci=yon)
    # Direksiyon gercekten kilitte: tepeden bakarken on tekerin kirilmis
    # olmasi dersin kendisi. Tam kilit cizilirse model icinde teker
    # govdeye giriyor, o yuzden gorsel olarak 0,6 kati.
    model, _, _ = motosiklet(0.0, 0.0, math.radians(aci) * 0.6)
    s.ekle(model, R=donus([0, 1, 0], yon), t=[mx, 0.02, mz])

    # --- kamera ------------------------------------------------------------
    # 92 piksel/m: gorunen genislik 11,7 m, yol (7,0 m) karenin
    # %60'i. 62 ile yol %40 kaliyordu ve daire ile serit
    # arasindaki iliski gozle secilmiyordu - olcum dogruydu
    # ama kare onu anlatmiyordu.
    OLCEK, HEDEF = 92.0, (0.0, 0.6)
    kamera = Kamera([HEDEF[0], 60.0, HEDEF[1]], [HEDEF[0], 0.0, HEDEF[1]],
                    G, Y,
                    fov=2 * math.degrees(math.atan(960.0 / (OLCEK * 60.0))),
                    yukari=(0, 0, 1))
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, cim, yarikure=(gok, _yer, 0.22),
                         kat=KAT)
    d = ImageDraw.Draw(im, "RGBA")

    def ekr(px_, pz_):
        e = kamera.ekrana(kamera.kameraya(np.array([[px_, 0.0, pz_]])))
        return float(e[0][0]), float(e[0][1])

    # --- KARSI SERIT: senin olmayan alan ----------------------------------
    # Daire her fazda ayni yere cizildigi icin "iki serit yetiyor" fazi
    # oncekilerden yalnizca RENKLE ayriliyordu; kare degismiyordu. Burada
    # karsi serit boyaniyor: tek serit fazlarinda kirmizi (senin degil),
    # "karsi" fazinda kehribar (senin degil ama kullanacaksin, once bak).
    # Kaplama 2B DEGIL, karsi seridin ZEMIN RENGI (yukarida, _ot_duz ile).
    # Ilk denemede tam yukseklikte saydam bir dikdortgen cizmistim;
    # tasma taramasi 800 bayrak verdi, cunku o dikdortgen panelin butun
    # metinlerinin ustunden geciyordu. Panel sonra cizildigi icin GOZLE
    # sorun yoktu, ama "metnin uzerinde kutu var" dogru bir tespit ve
    # kontrolu susturmak yerine cizimi duzelttim. Zemine boyamak ayrica
    # daha dogru: isik ve doku onu da etkiliyor.
    s_sol, s_orta = ekr(-UD_SERIT, 0.0)[0], ekr(0.0, 0.0)[0]
    ket = ("KARŞI ŞERİT — boş olduğunu bilmelisin" if iki_serit
           else "KARŞI ŞERİT — senin değil")
    kf = s2.font(24)
    kw = d.textlength(ket, font=kf)
    kx = (s_sol + s_orta) / 2 - kw / 2
    d.rounded_rectangle([kx - 14, 300, kx + kw + 14, 342], 8,
                        fill=(0, 0, 0, 200))
    s2.yazi(d, (kx, 304), ket, 24,
            (226, 176, 74) if iki_serit else (232, 120, 110))

    # --- olcu oklari -------------------------------------------------------
    if anahtar in ("acik", "aralik", "karsi"):
        # Dairenin seritten TASAN kismi: 3,50'den uc_x'e kadar.
        a1 = ekr(0.0, -7.4)
        a2 = ekr(uc_x, -7.4)
        if uc_x < 0:
            # Okun rengi faza uyuyor. "karsi" fazinda cember YESIL
            # (siginiyor) ama ok KIRMIZI kaliyordu: ayni karede iki ters
            # isaret. Orada mesaj "yasak" degil, "bedeli karsi serit" -
            # kehribar o yuzden.
            ok_ren = (226, 150, 52) if iki_serit else KIRMIZI
            d.line([a1, a2], fill=ok_ren, width=6)
            for q in (a1, a2):
                d.line([(q[0], q[1] - 16), (q[0], q[1] + 16)], fill=ok_ren,
                       width=6)
            etk = "%.2f m karşı şeritte" % abs(uc_x)
            fo = s2.font(30)
            tw = d.textlength(etk.replace(".", ","), font=fo)
            ox = (a1[0] + a2[0]) / 2 - tw / 2
            d.rounded_rectangle([ox - 14, a1[1] - 62, ox + tw + 14, a1[1] - 22],
                                8, fill=(0, 0, 0, 206))
            s2.yazi(d, (ox, a1[1] - 58), etk.replace(".", ","), 30, ok_ren)

    # --- panel -------------------------------------------------------------
    ph = 300
    px, py, pw = 62, 450, G - 124
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    sag, ic = px + pw - 30, px + 26
    s2.yazi(d, (ic, py + 14), "GEOMETRİ · ÖLÇÜLDÜ", 22, (150, 155, 162))

    sayi = ("%.2f m" % cap).replace(".", ",")
    s2.yazi(d, (sag - d.textlength(sayi, font=s2.font(48)), py + 6), sayi, 48,
            ren)
    s2.yazi(d, (ic, py + 46),
            ("dönüş çapı = 2 × dingil / sin(kilit) · dingil %.2f m · "
             "kilit %.0f°" % (UD_L, aci)).replace(".", ","),
            19, (124, 132, 142))

    if anahtar == "cap":
        satirlar = [("Düşük hızda iki teker de aynı merkez etrafında döner.", KREM),
                    ("Ön teker daha geniş iz çizer: R² = arka² + dingil².", KREM),
                    ("35° kilitte gereken çap 5,13 metre.", ren),
                    ("Şeridin genişliği 3,50.", ren)]
    elif anahtar == "acik":
        satirlar = [("Sağ kenardan başlıyorsun, daire sola doğru açılıyor.", KREM),
                    ("3,50 bitiyor, daire bitmiyor.", KREM),
                    ("1,63 metre karşı şeride taşıyorsun —", ren),
                    ("ayağını basarsan ya da kaldırıma çıkarsan o yüzden.", ren)]
    elif anahtar == "aralik":
        satirlar = [("Kilit açısını bilmiyorum: varsayım.", (150, 158, 168)),
                    ("O yüzden 30°'den 45°'ye hepsini deniyorum.", KREM),
                    ("30° 5,88 m · 35° 5,13 · 40° 4,57 · 45° 4,16", ren),
                    ("Hiçbiri 3,50'ye sığmıyor. Sonuç varsayıma bağlı değil.", ren)]
    elif anahtar == "karsi":
        satirlar = [("İki şerit 7,00 m: daire sığıyor.", KREM),
                    ("Ama sığdığı yer karşı şerit.", KREM),
                    ("Yani bu manevra karşı şeridi KULLANIYOR —", ren),
                    ("boş olduğunu bilmiyorsan yapma.", ren)]
    elif anahtar == "hamle":
        satirlar = [("\"Üç hamle\" diyorlar; hesapladım, İKİSİ yetiyor.", KREM),
                    ("Hamle başına arccos(1−şerit/R) = 111° kazanıyorsun.", KREM),
                    ("İleri 111° + geri 69° = 180. Hem de şeridin", ren),
                    ("dışına hiç çıkmadan. Üçüncüsü düzgün durmak için.", ren)]
    else:
        satirlar = [("Tek yayla dönmek şeride sığmıyor: 5,13 > 3,50.", KREM),
                    ("İki hamleyle sığıyor ve karşı şeride girmiyorsun.", KREM),
                    ("Yani soru \"dönebilir miyim\" değil,", ren),
                    ("\"kaç hamlede\". Tek hamlede ısrar: karşı şerit.", ren)]
    for i, (metin, renk) in enumerate(satirlar):
        s2.yazi(d, (ic, py + 62 + i * 36 + (12 if i >= 2 else 0)), metin, 26,
                renk)
    s2.yazi(d, (ic, py + 254),
            "Düşük hız geometrisi: lastik kayması ÖLÇÜLMEDİ.", 21,
            (150, 158, 168))
    return im


# ---------------------------------------------------------------------------
# DERS 41 - SARI ISIKTA IKILEM BANDI
# ---------------------------------------------------------------------------
# Hesabin tamami scripts/olcum/hes41.py'de BAGIMSIZ olarak dogrulaniyor
# (8 dogrulama). Buradaki sayilar oradan geliyor; sahne yanlis cizerse
# o dosya yine dogruyu soyler.
SI_T_TEPKI = 1.0      # sn   - ders 30'un kaynakli tepki suresi
SI_A = 5.0            # m/s2 - ders 01 / 18'in yavaslamasi
SI_KAVSAK = 12.0      # m    - VARSAYIM, ekranda yaziyor
SI_BOY = 2.092        # m    - OLCULDU: npz'deki ucgenlerin z yayilimi
SI_SERIT = 3.50
SI_ANA_HIZ = 50.0     # km/h - dersin ana ornegi
SI_ANA_SARI = 3.0     # sn   - dersin ana ornegi
SI_KAT = 3
SI_D = 130.0         # m - kameranin yola dik uzakligi (gunduz sisi 120'de basliyor)
SI_H = 1.8           # m - kamera yuksekligi (surucu goz hizasi)

SI_FAZ = [(4.0, "sari"), (12.0, "durmak"), (20.0, "gecmek"),
          (28.0, "bant"), (36.0, "hiz"), (45.0, "sure")]


def si_faz_ayarla(metin):
    """YAML'dan faz cizelgesini kurar (tasma taramasi bunu cagiriyor)."""
    global SI_FAZ
    f = []
    for parca in metin.split(","):
        parca = parca.strip()
        if not parca:
            continue
        zaman, _, ad = parca.partition(":")
        f.append((float(zaman), ad.strip()))
    if f:
        SI_FAZ = sorted(f)


def si_evre(t):
    anahtar, bas = SI_FAZ[0][1], SI_FAZ[0][0]
    for zaman, ad in SI_FAZ:
        if t >= zaman:
            anahtar, bas = ad, zaman
    return anahtar, bas


def si_durma(v):
    """Durabilmek icin gereken en kisa mesafe (m). v m/s."""
    return v * SI_T_TEPKI + v * v / (2.0 * SI_A)


def si_gecme(v, sari):
    """Gecebilmek icin kalinabilecek EN UZAK mesafe (m)."""
    return v * sari - (SI_KAVSAK + SI_BOY)


def si_bant(v, sari):
    """Ne durulabilen ne gecilebilen araligin genisligi (m)."""
    return max(0.0, si_durma(v) - max(0.0, si_gecme(v, sari)))


def kare_sariisik3b(t):
    """YANDAN: sari yanarken durabilme ve gecebilme mesafeleri.

    NEDEN TEPEDEN DEGIL (AAE 24 Aralik: "olmamis, degistir"):
    Bu dersin butun olculeri YOL BOYUNCA tek bir eksende duruyor -
    33,2 m, 27,6 m, aradaki 5,60 m. Tepeden bakinca o eksen DIKEY
    oluyordu ve uc sey birden bozuluyordu:
      1) 33 metre karenin yuksekligine sigmiyordu; panel (y450-750)
         tam kavsagin oldugu yeri ortuyordu,
      2) karenin genisligi bosa gidiyordu - yol %14'u, gerisi cim,
      3) adim yazisi (y1313-1470) bandin ve etiketlerin ustune
         biniyordu; olculen cakismaydi, gorus meselesi degil.
    Yandan bakinca eksen YATAY oluyor: mesafe karenin genisligine
    aciliyor, yukseklik panele ve yazilara kaliyor.

    MESAFE OLCEGI NEDEN DOGRUSAL KALIYOR: kamera yolun yanindan,
    yola DIK bakiyor. Yol ekseni uzerindeki her noktanin kameraya
    uzakligi ayni (SI_D), bu yuzden ekran x'i mesafeyle tam
    orantili: x = SI_X0 - d*SI_PXM. Perspektif yalnizca motosikletin
    kendi derinligini etkiliyor (+-0,4 m, binde 3).

    OLCULDU: motosiklet ekranda 49 px cikiyor = 2,23 m; hesaptaki
    SI_BOY 2,092 m. Fark kenar yumusatmasinin yakaladigi soluk uc
    pikseller (46 px bekleniyordu). Resim ile hesap celismiyor.

    KAMERA NEDEN 130 m: gunduz sisi 120 m'de basliyor (isik_ayarla).
    200 m'de denedim, sahnenin TAMAMI arka plana karisti - bos kare.
    130'da sis %2,5.
    """
    anahtar, faz_bas = si_evre(t)
    yerel = t - faz_bas
    gok, cim, asfalt = _palet()
    KAT = SI_KAT

    # Hiz ve sari suresi: iki faz bunlari suruyor, digerlerinde sabit.
    kmh, sari = SI_ANA_HIZ, SI_ANA_SARI
    if anahtar == "hiz":
        kmh = 50.0 + 30.0 * min(1.0, yerel / 7.0)
    elif anahtar == "sure":
        # 2,5'ten 3,6'ya. AAE'nin ikinci notu: son fazin ilk
        # saniyelerinde ekranda hala ACIK bant duruyordu, yazi ise
        # "kapatan sey sure" diyordu. Artik sure 3,2'den basliyor:
        # bant 6 saniye degil, ~2 saniye sonra kapaniyor.
        sari = 3.2 + 0.45 * min(1.0, yerel / 5.0)
    v = kmh / 3.6
    d_dur, d_gec = si_durma(v), si_gecme(v, sari)
    genislik = si_bant(v, sari)
    acik = genislik < 0.05          # bant kapandi mi

    goster_dur = anahtar in ("durmak", "bant", "hiz", "sure")
    goster_gec = anahtar in ("gecmek", "bant", "hiz", "sure")

    # --- olcek -------------------------------------------------------------
    PXM, X0 = 20.0, 760.0
    UFUK = Y / 2.0                       # 960, goz hizasi
    YER = UFUK + SI_H * PXM              # 996, yol yuzeyi
    GORUNUR = (X0 - 30.0) / PXM          # kareye sigan en uzak mesafe

    def sx(d):
        """d metre GERIDEN ekran x'i. d>0 durak cizgisinin berisi."""
        return X0 - d * PXM

    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im, "RGBA")

    # --- gokyuzu -----------------------------------------------------------
    ust_gok = tuple(max(0, int(c * 0.74)) for c in gok)
    for yy in range(0, int(UFUK) + 1):
        p = yy / UFUK
        p = p * p                        # ufka dogru hizla acilsin
        d.line([(0, yy), (G, yy)],
               fill=tuple(int(a + (b - a) * p) for a, b in zip(ust_gok, gok)))
    ufuk_silueti(d, gok, cim, UFUK, derinlik=38, tohum=23, sis=0.90)

    # --- zemin -------------------------------------------------------------
    alt_cim = tuple(max(0, int(c * 0.72)) for c in cim)
    for yy in range(int(UFUK), Y):
        p = min(1.0, (yy - UFUK) / 640.0)
        d.line([(0, yy), (G, yy)],
               fill=tuple(int(a + (b - a) * p) for a, b in zip(cim, alt_cim)))

    # --- kavsagin uzaklasan kolu ------------------------------------------
    # Yandan bakinca enine yol kameradan UZAGA gidiyor: tabani yol
    # bandi, tepesi ufukta daralan bir yamuk. Kavsagin orada oldugunu
    # tek basina bu anlatiyor.
    k_sol, k_sag = sx(0.0), sx(-SI_KAVSAK)
    d.polygon([(k_sol, YER), (k_sag, YER),
               (k_sag - (k_sag - k_sol) * 0.30, UFUK + 2),
               (k_sol + (k_sag - k_sol) * 0.30, UFUK + 2)],
              fill=tuple(int(c * 0.92) for c in asfalt))

    # --- yol yuzeyi (kenardan) --------------------------------------------
    yuk = 18.0
    d.rectangle([0, YER - yuk / 2, G, YER + yuk / 2], fill=asfalt)
    d.line([(0, YER - yuk / 2), (G, YER - yuk / 2)],
           fill=tuple(min(255, int(c * 1.22)) for c in asfalt), width=2)
    d.line([(0, YER + yuk / 2), (G, YER + yuk / 2)],
           fill=tuple(int(c * 0.52) for c in asfalt), width=3)
    # kavsak agzi biraz daha acik
    d.rectangle([k_sol, YER - yuk / 2, k_sag, YER + yuk / 2],
                fill=tuple(min(255, int(c * 1.10)) for c in asfalt))
    # durak cizgisi
    d.rectangle([sx(0.0) - 4, YER - yuk / 2 - 1, sx(0.0) + 4, YER + yuk / 2 + 1],
                fill=(238, 238, 232))
    # kavsagin karsi kenari
    for yy in range(int(YER - yuk / 2), int(YER + yuk / 2), 8):
        d.line([(k_sag, yy), (k_sag, yy + 4)], fill=(224, 224, 218), width=3)

    # --- motosiklet (tek 3B nesne) ----------------------------------------
    if anahtar == "sari":
        md = 30.0 - 5.0 * min(1.0, yerel / 7.0)
    elif anahtar == "hiz":
        # Bu fazda motosikletin YERI bir iddia degil, konu bandin boyu.
        md = 16.0
    elif acik:
        md = d_dur + 3.0                 # bant kapandi: durabilecegi yerde
    else:
        md = (d_dur + max(0.0, d_gec)) / 2.0
    md = min(md, GORUNUR - 1.0)
    ZC = -(X0 - G / 2.0) / PXM
    kamera = Kamera([SI_D, SI_H, ZC], [0.0, SI_H, ZC], G, Y,
                    fov=2 * math.degrees(math.atan((Y / 2.0) / (PXM * SI_D))),
                    yukari=(0, 1, 0))
    s = Sahne()
    model, _, _ = motosiklet(0.0, 0.0, 0.0)
    s.ekle(model, R=donus([0, 1, 0], 0.0), t=[0.0, 0.02, -md])
    uc_boyut.ciz_yumusak(s, im, kamera, gok, yarikure=None, kat=KAT)
    d = ImageDraw.Draw(im, "RGBA")

    # --- mesafe cetveli ----------------------------------------------------
    EKS = YER + 20
    d.line([(sx(GORUNUR), EKS), (sx(0.0), EKS)], fill=(236, 236, 230, 170),
           width=3)
    for mt in range(0, int(GORUNUR) + 1, 5):
        x = sx(mt)
        buyuk = (mt % 10 == 0)
        d.line([(x, EKS - (12 if buyuk else 6)), (x, EKS + (12 if buyuk else 6))],
               fill=(236, 236, 230, 210 if buyuk else 130), width=3)
        if buyuk and mt > 0:
            et = "%d" % mt
            tw = d.textlength(et, font=s2.font(22))
            s2.yazi(d, (x - tw / 2, EKS + 10), et, 22, (222, 224, 218))
    s2.yazi(d, (sx(0.0) + 16, EKS - 30), "0 · durak çizgisi", 22,
            (222, 224, 218))

    dur_ren = YESIL if (not goster_gec or acik) else KIRMIZI

    def esik_cizgi(dm, ren):
        x = sx(dm)
        if x < -30 or x > G + 30:
            return None
        d.line([(x, YER - 56), (x, EKS + 34)], fill=ren, width=4)
        d.polygon([(x, YER - 64), (x - 9, YER - 48), (x + 9, YER - 48)],
                  fill=ren)
        return x

    if goster_dur:
        esik_cizgi(d_dur, dur_ren)
    if goster_gec and d_gec > 0:
        esik_cizgi(d_gec, YESIL)

    # --- ALT KUTU: her fazin kendi hesabi ---------------------------------
    # NEDEN VAR: dersin konusu olan aralik ana yolda 5,60 m = 112 piksel,
    # yani karenin yuzde onu; esas olcu okunmuyordu ve karenin alt yarisi
    # bombostu. Bu kutu her fazda o fazin HESABINI gosteriyor: ilk
    # fazlarda mesafenin neden o kadar oldugunu, sonra araligin kendi
    # olcegiyle buyutulmusunu. Buyutme orani kutunun ustunde yaziyor.
    kx0, kx1, ky0, ky1 = 62.0, float(G - 62), 1058.0, 1296.0
    d.rounded_rectangle([kx0, ky0, kx1, ky1], 14, fill=(14, 17, 22, 216),
                        outline=(92, 102, 112), width=3)
    ic_sol, ic_sag = kx0 + 24, kx1 - 24

    def yatay_bar(y, uzunluk_m, olcek, parcalar):
        """parcalar: [(metre, renk, etiket)] soldan saga yigilir."""
        x = ic_sol
        for met, ren, et in parcalar:
            w = met * olcek
            if w > 2:
                d.rectangle([x, y, x + w, y + 34], fill=ren)
                d.rectangle([x, y, x + w, y + 34], outline=(16, 18, 22),
                            width=2)
                tw = d.textlength(et, font=s2.font(21))
                if tw + 14 < w:
                    s2.yazi(d, (x + (w - tw) / 2, y + 6), et, 21, (22, 24, 28))
                else:
                    # Parcaya sigmayan etiket cubugun USTUNE yaziliyor;
                    # saga yazarken "boy 2," diye kenardan kirpiliyordu.
                    s2.yazi(d, (min(x, ic_sag - tw), y - 26), et, 21, ren)
            x += w
        return x

    if anahtar == "durmak":
        s2.yazi(d, (ic_sol, ky0 + 12), "DURMA MESAFESİ İKİ PARÇA", 22,
                (150, 155, 162))
        tepki, fren = v * SI_T_TEPKI, v * v / (2.0 * SI_A)
        ol = (ic_sag - ic_sol) / d_dur
        yatay_bar(ky0 + 54, d_dur, ol,
                  [(tepki, (236, 186, 46), ("tepki %.1f m" % tepki).replace(".", ",")),
                   (fren, (226, 120, 60), ("fren %.1f m" % fren).replace(".", ","))])
        s2.yazi(d, (ic_sol, ky0 + 104),
                ("1,0 sn × %.1f m/s = %.1f m   ·   %.1f² / (2×5,0) = %.1f m"
                 % (v, tepki, v, fren)).replace(".", ","), 23, (214, 216, 210))
        s2.yazi(d, (ic_sol, ky0 + 144),
                ("TOPLAM %.1f m — bundan UZAKSAN durabilirsin" % d_dur
                 ).replace(".", ","), 30, YESIL)
        s2.yazi(d, (ic_sol, ky0 + 192),
                "Tepki süresi ders 30'da ölçüldü; yavaşlama ders 01'de.", 20,
                (132, 138, 146))
    elif anahtar == "gecmek":
        s2.yazi(d, (ic_sol, ky0 + 12), "SARI BİTENE KADAR ALABİLECEĞİN YOL",
                22, (150, 155, 162))
        tam = v * sari
        ol = (ic_sag - ic_sol) / tam
        yatay_bar(ky0 + 54, tam, ol,
                  [(max(0.0, d_gec), (90, 170, 110),
                    ("kalan %.1f m" % max(0.0, d_gec)).replace(".", ",")),
                   (SI_KAVSAK, (120, 126, 134), "kavşak 12 m"),
                   (SI_BOY, (196, 196, 190), "boy 2,09")])
        s2.yazi(d, (ic_sol, ky0 + 104),
                ("%.1f m/s × %.1f sn = %.1f m   −   (12 + 2,09) = %.1f m"
                 % (v, sari, tam, d_gec)).replace(".", ","), 23,
                (214, 216, 210))
        s2.yazi(d, (ic_sol, ky0 + 144),
                ("%.1f m — bundan YAKINSAN geçebilirsin" % d_gec
                 ).replace(".", ","), 30, YESIL)
        s2.yazi(d, (ic_sol, ky0 + 192),
                "Kavşak 12 m VARSAYIM; motosiklet boyu 2,09 m ÖLÇÜLDÜ.", 20,
                (132, 138, 146))
    elif anahtar == "sari":
        s2.yazi(d, (ic_sol, ky0 + 12), "İKİ SORU", 22, (150, 155, 162))
        for i, (q, c) in enumerate((("Durabilir miyim?", (236, 186, 46)),
                                    ("Geçebilir miyim?", (236, 186, 46)))):
            yy = ky0 + 56 + i * 76
            d.rounded_rectangle([ic_sol, yy, ic_sol + 420, yy + 54], 10,
                                fill=(30, 34, 40, 220), outline=(90, 96, 104),
                                width=2)
            s2.yazi(d, (ic_sol + 20, yy + 10), q, 28, c)
            s2.yazi(d, (ic_sol + 456, yy + 10), "? metre", 28, (120, 126, 134))
        s2.yazi(d, (ic_sol, ky0 + 206),
                "İkisinin cevabı da mesafeye bağlı. Ölçelim.", 22,
                (132, 138, 146))
    else:
        # bant / hiz / sure: araligin kendi olcegiyle buyutulmusu
        g_alt, g_ust = max(0.0, d_gec), d_dur
        # Bant kapaninca esikler YER DEGISTIRIYOR (gecebilme mesafesi
        # durabilmeyi asiyor). min/max olmadan aralik sifira iniyor ve
        # buyutme orani 46x gibi anlamsiz cikiyordu.
        lo, hi = min(g_alt, g_ust), max(g_alt, g_ust)
        pay = max(2.6, (hi - lo) * 0.85)
        a0, a1 = lo - pay, hi + pay
        kpx = (ic_sag - ic_sol) / (a1 - a0)
        buyutme = kpx / PXM

        def kx(dm):
            return ic_sag - (dm - a0) * kpx

        s2.yazi(d, (ic_sol, ky0 + 12),
                ("ARALIK" if buyutme < 1.25
                 else ("BÜYÜTÜLMÜŞ %.1f×" % buyutme).replace(".", ",")), 22,
                (150, 155, 162))
        ky_yol = ky1 - 74
        d.rectangle([ic_sol, ky_yol - 13, ic_sag, ky_yol + 13], fill=asfalt)
        if not acik:
            d.rectangle([kx(g_ust), ky0 + 110, kx(g_alt), ky1 - 44],
                        fill=(188, 56, 48, 125))
            d.rectangle([kx(g_ust), ky0 + 110, kx(g_alt), ky1 - 44],
                        outline=KIRMIZI, width=3)
        if acik and d_gec > 0:
            # Esikler ortustu: 33,2 ile 36,6 arasinda HEM durabilir HEM
            # gecebilirsin. Bos bir kutu yerine kazanci gosteriyor.
            d.rectangle([kx(hi), ky0 + 110, kx(lo), ky1 - 92],
                        fill=(46, 150, 92, 120))
            d.rectangle([kx(hi), ky0 + 110, kx(lo), ky1 - 92],
                        outline=YESIL, width=3)
            ov = ("ikisi de olur: %.1f m" % (hi - lo)).replace(".", ",")
            tw = d.textlength(ov, font=s2.font(24))
            # Ortusme daraldiginda etiket kendi dikdortgeninden genis
            # kaliyor ve tasma taramasi hakli olarak bayrakliyordu;
            # kendi cipiyle cizilince sorun kalkiyor.
            ox = max(ic_sol, min(ic_sag - tw,
                                 (kx(hi) + kx(lo)) / 2 - tw / 2))
            d.rounded_rectangle([ox - 12, ky1 - 86, ox + tw + 12, ky1 - 48],
                                8, fill=(12, 40, 24, 236), outline=YESIL,
                                width=2)
            s2.yazi(d, (ox, ky1 - 80), ov, 24, YESIL)
        for dm, ren in ((g_ust, dur_ren), (g_alt, YESIL)):
            if d_gec <= 0 and dm == g_alt:
                continue
            d.line([(kx(dm), ky0 + 104), (kx(dm), ky1 - 40)], fill=ren,
                   width=5)
        if not acik:
            mb = (g_alt + g_ust) / 2.0
            bw = SI_BOY * kpx
            d.rounded_rectangle([kx(mb) - bw / 2, ky_yol - 20,
                                 kx(mb) + bw / 2, ky_yol + 8], 6,
                                fill=(226, 226, 220, 235))
            et = ("motosiklet %.2f m" % SI_BOY).replace(".", ",")
            tw = d.textlength(et, font=s2.font(18))
            # Bant motosikletten DAR oldugunda blok bandin disina
            # tasiyor ve etiket kendi bloguyla hizasini kaybediyordu.
            # Etiket yalnizca blogun icine TAM sigdiginda yaziliyor.
            bant_px = abs(kx(g_alt) - kx(g_ust))
            if tw + 20 < bw and bw + 8 <= bant_px:
                d.rounded_rectangle([kx(mb) - tw / 2 - 7, ky_yol - 19,
                                     kx(mb) + tw / 2 + 7, ky_yol + 7], 5,
                                    fill=(226, 226, 220, 255))
                s2.yazi(d, (kx(mb) - tw / 2, ky_yol - 17), et, 18,
                        (28, 30, 34))
        f34 = s2.font(34)
        if acik:
            yz = "BANT KAPANDI"
            tw = d.textlength(yz, font=f34)
            d.rounded_rectangle([(kx0 + kx1) / 2 - tw / 2 - 20, ky0 + 44,
                                 (kx0 + kx1) / 2 + tw / 2 + 20, ky0 + 106], 12,
                                fill=(14, 46, 26, 238), outline=YESIL, width=3)
            s2.yazi(d, ((kx0 + kx1) / 2 - tw / 2, ky0 + 50), yz, 34, YESIL)
        else:
            yz = ("BANT %.2f m" % genislik).replace(".", ",")
            tw = d.textlength(yz, font=f34)
            mx = (kx(g_ust) + kx(g_alt)) / 2.0 - tw / 2.0
            mx = max(ic_sol, min(ic_sag - tw, mx))
            d.rounded_rectangle([mx - 16, ky0 + 44, mx + tw + 16, ky0 + 106],
                                12, fill=(52, 16, 14, 238), outline=KIRMIZI,
                                width=3)
            s2.yazi(d, (mx, ky0 + 50), yz, 34, KIRMIZI)
        f24 = s2.font(24)
        e1 = ("durabilirsin: %.1f m" % d_dur).replace(".", ",")
        e2 = (("geçebilirsin: %.1f m" % d_gec).replace(".", ",")
              if d_gec > 0 else "geçemezsin: süre yetmiyor")
        t1, t2 = d.textlength(e1, font=f24), d.textlength(e2, font=f24)
        x1 = max(ic_sol, min(ic_sag - t1, kx(g_ust) - t1 - 12))
        x2 = max(ic_sol, min(ic_sag - t2, kx(g_alt) + 12))
        # Bant kapaninca iki esik birbirine cok yaklasiyor ve etiketler
        # ust uste biniyordu ("gecebilirsin:86,63n? m" diye okunuyordu).
        # Cakisma varsa ikisi de kutunun ucuna cekiliyor.
        if x2 + t2 + 18 > x1:
            x2, x1 = ic_sol, ic_sag - t1
        s2.yazi(d, (x1, ky1 - 34), e1, 24, dur_ren)
        s2.yazi(d, (x2, ky1 - 34), e2, 24, YESIL if d_gec > 0 else KIRMIZI)

    # --- EN ALT BANT: zaman ekseni / hiz karsilastirmasi -------------------
    # Adim yazisinin altindaki 1490-1780 bandi bostu.
    if anahtar == "hiz":
        bx0, by0 = 72.0, 1500.0
        s2.yazi(d, (bx0, by0), "3 sn sarıda bandın genişliği:", 24,
                (214, 216, 210))
        for i, hz2 in enumerate((50, 60, 70, 80)):
            gb = si_bant(hz2 / 3.6, SI_ANA_SARI)
            yy = by0 + 42 + i * 46
            s2.yazi(d, (bx0, yy), "%d" % hz2, 24, (214, 216, 210))
            uz = 560.0 * gb / 19.03
            secili = abs(kmh - hz2) < 5.0
            d.rectangle([bx0 + 62, yy + 4, bx0 + 62 + uz, yy + 28],
                        fill=KIRMIZI if secili else (150, 62, 56, 200))
            s2.yazi(d, (bx0 + 74 + uz, yy),
                    ("%.2f m" % gb).replace(".", ","), 22,
                    KIRMIZI if secili else (190, 150, 146))
    else:
        # Sari suresi: dersin ikinci ekseni. "Sure" fazinda bu bar uzuyor
        # ve bant tam burada kapaniyor.
        bx0, by0, bw2 = 72.0, 1520.0, 880.0
        TAM = 4.0
        s2.yazi(d, (bx0, by0), "sarının süresi", 24, (214, 216, 210))
        d.rounded_rectangle([bx0, by0 + 40, bx0 + bw2, by0 + 86], 8,
                            fill=(30, 34, 40, 220), outline=(90, 96, 104),
                            width=2)
        d.rounded_rectangle([bx0, by0 + 40, bx0 + bw2 * min(1.0, sari / TAM),
                             by0 + 86], 8, fill=(236, 186, 46, 225))
        xt = bx0 + bw2 * (SI_T_TEPKI / TAM)
        d.line([(xt, by0 + 34), (xt, by0 + 92)], fill=(40, 42, 46), width=3)
        s2.yazi(d, (xt + 8, by0 + 50), "tepki 1,0 sn", 20, (40, 42, 46))
        for k in range(1, int(TAM) + 1):
            xk = bx0 + bw2 * (k / TAM)
            s2.yazi(d, (xk - 8, by0 + 94), "%d" % k, 20, (150, 155, 162))
        s2.yazi(d, (bx0, by0 + 130),
                ("%.1f saniye · bu sürede %.1f metre yol alırsın"
                 % (sari, v * sari)).replace(".", ","), 24, (214, 216, 210))

    # --- sari isik ---------------------------------------------------------
    ix = sx(0.0)
    d.line([(ix, YER - 10), (ix, 876)], fill=(62, 64, 62), width=7)
    d.rounded_rectangle([ix - 32, 776, ix + 32, 876], 11,
                        fill=(26, 26, 24, 240), outline=(88, 88, 84), width=3)
    for k, ren in enumerate(((70, 28, 24), (236, 186, 46), (28, 62, 34))):
        d.ellipse([ix - 21, 784 + k * 30, ix + 21, 784 + k * 30 + 25], fill=ren)
    sy = ("%.1f sn" % sari).replace(".", ",")
    sf = s2.font(26)
    sw = d.textlength(sy, font=sf)
    d.rounded_rectangle([ix - sw / 2 - 14, 890, ix + sw / 2 + 14, 930], 8,
                        fill=(0, 0, 0, 210))
    s2.yazi(d, (ix - sw / 2, 894), sy, 26, (236, 186, 46))

    # --- hiz rozeti --------------------------------------------------------
    hz = "%.0f km/h" % kmh
    hf = s2.font(30)
    hw = d.textlength(hz, font=hf)
    d.rounded_rectangle([G - 62 - hw - 24, 352, G - 62, 400], 8,
                        fill=(0, 0, 0, 205))
    s2.yazi(d, (G - 62 - hw - 12, 356), hz, 30, (226, 226, 220))

    # --- panel -------------------------------------------------------------
    ph = 300
    px, py, pw = 62, 450, G - 124
    d.rounded_rectangle([px, py, px + pw, py + ph], 16, fill=(16, 20, 26, 212),
                        outline=(92, 102, 112), width=4)
    sag, ic = px + pw - 30, px + 26
    s2.yazi(d, (ic, py + 14), "KİNEMATİK · ÖLÇÜLDÜ", 22, (150, 155, 162))

    bas_ren = YESIL if acik else KIRMIZI
    sayi = "0 m" if acik else ("%.2f m" % genislik).replace(".", ",")
    s2.yazi(d, (sag - d.textlength(sayi, font=s2.font(48)), py + 6), sayi, 48,
            bas_ren)
    s2.yazi(d, (ic, py + 46),
            "durmak = v·t + v²/2a · geçmek = v·sarı − (kavşak+boy)",
            19, (138, 144, 152))

    KREM = (236, 236, 230)
    if anahtar == "sari":
        satirlar = [("Sarı yandı. İki seçeneğin var sanıyorsun:", KREM),
                    ("dur ya da geç.", KREM),
                    ("Bazı mesafelerde ikisi de yok.", bas_ren),
                    ("Hangi mesafelerde olduğunu ölçelim.", bas_ren)]
    elif anahtar == "durmak":
        satirlar = [("Durabilmek için önce tepki, sonra fren:", KREM),
                    ("1,0 sn × 13,9 + 13,9² / 10 = 33,2 metre.", KREM),
                    ("33,2'den UZAKSAN durabilirsin.", bas_ren),
                    ("Tepki süresi ders 30'dan, yavaşlama ders 01'den.", bas_ren)]
    elif anahtar == "gecmek":
        satirlar = [("Geçebilmek için sarı bitene kadar kavşağı ve", KREM),
                    ("kendi boyunu da geçmelisin: 13,9×3 − 14,1 = 27,6.", KREM),
                    ("27,6'dan YAKINSAN geçebilirsin.", bas_ren),
                    ("Kavşak 12 m varsayım; boy 2,09 m ölçüldü.", bas_ren)]
    elif anahtar == "bant":
        satirlar = [("33,2 ile 27,6 arası: 5,60 metre.", KREM),
                    ("Durmaya çok yakın, geçmeye çok uzak.", KREM),
                    ("Bu bandı sen yaratmıyorsun — sinyal yaratıyor.", bas_ren),
                    ("Ve sarının kaç saniye olduğunu bilmiyorsun.", bas_ren)]
    elif anahtar == "hiz":
        satirlar = [("Hız bandı kapatmıyor, PATLATIYOR.", KREM),
                    ("50 → 5,60 m · 60 → 8,54 · 70 → 13,0 · 80 → 19,0", KREM),
                    ("80'de durma mesafesi 71,6 m: kareye sığmıyor.", bas_ren),
                    ("Yavaşlamak daraltıyor: 36 km/h'ta 4,09 m. Ama...", bas_ren)]
    else:
        satirlar = [("...kapatmıyor. 3 sn sarıda bandı kapatan hiç", KREM),
                    ("bir hız YOK. Kapatan şey sarının süresi:", KREM),
                    ("50 km/h'ta 3,5 sn yetiyor. En iyi hızda bile", bas_ren),
                    ("3,37 sn gerekiyor. Karar sarıdan ÖNCE verilir.", bas_ren)]
    for i, (metin, renk) in enumerate(satirlar):
        s2.yazi(d, (ic, py + 62 + i * 36 + (12 if i >= 2 else 0)), metin, 26,
                renk)
    s2.yazi(d, (ic, py + 254),
            ("Kavşak 12 m ve sarı süresi VARSAYIM; boy %.2f m ÖLÇÜLDÜ."
             % SI_BOY).replace(".", ","), 20, (132, 138, 146))
    return im


def main():
    ap = argparse.ArgumentParser(description="AAE 3 boyutlu sahne uretici")
    ap.add_argument("--sahne",
                    choices=("fren", "viraj", "kontra", "gaz", "islak",
                             "kornokta", "manevra", "gece", "kontrol",
                             "kacinma", "yolcu", "kavsak", "takip", "konum",
                             "sollama", "zemin", "hizli", "durma", "bakis", "egim", "ruzgar", "yuk",
                             "tutus", "basinc", "kamber", "cizgi", "gorus", "grup", "donus",
                             "stabilize", "tepki", "ekipman", "siluet",
                             "beceri", "bekleme", "anilik",
                             "banket", "motorfreni", "ray", "offtrack",
                             "udonusu", "sariisik", "otobus",
                             "arkandaki"),
                    required=True)
    ap.add_argument("--sure", type=float, default=60.0)
    ap.add_argument("--fazlar", default="")
    ap.add_argument("--cikti", default=None)
    ap.add_argument("--sessiz", action="store_true")
    ap.add_argument("--kamera", default="yan",
                    choices=("yan", "kask", "takip", "degisken", "onden", "tepeden"))
    ap.add_argument("--gunduz", default="")
    args = ap.parse_args()

    global KAMERA_MODU, GUNDUZ
    KAMERA_MODU = args.kamera
    GUNDUZ = str(args.gunduz).lower() in ("1", "true", "evet", "yes")
    # Faz adlari sahneye gore farkli; viraj disindaki sahnelerde viraj
    # dogrulayicisina gondermek "bilinmeyen faz" hatasi veriyordu.
    if args.sahne == "viraj":
        s2.fazlari_ayarla(args.fazlar)
    cikti = args.cikti or f"videos/sahne3b_{args.sahne}.mp4"
    os.makedirs(os.path.dirname(cikti) or ".", exist_ok=True)
    if args.sahne == "fren":
        cizer = kare_fren3b
    elif args.sahne == "islak":
        cizer = kare_islak3b
    elif args.sahne == "kornokta":
        cizer = kare_kornokta3b
    elif args.sahne == "manevra":
        cizer = kare_manevra3b
    elif args.sahne == "gece":
        cizer = kare_gece3b
    elif args.sahne == "kontrol":
        kontrol_zaman_ayarla(args.fazlar)
        cizer = kare_kontrol3b
    elif args.sahne == "kacinma":
        cizer = kare_kacinma3b
    elif args.sahne == "yolcu":
        yolcu_faz_ayarla(args.fazlar)
        cizer = kare_yolcu3b
    elif args.sahne == "yuk":
        yuk_faz_ayarla(args.fazlar)
        cizer = kare_yuk3b
    elif args.sahne == "tutus":
        tutus_faz_ayarla(args.fazlar)
        cizer = kare_tutus3b
    elif args.sahne == "basinc":
        bas_faz_ayarla(args.fazlar)
        cizer = kare_basinc3b
    elif args.sahne == "kamber":
        kam_faz_ayarla(args.fazlar)
        cizer = kare_kamber3b
    elif args.sahne == "cizgi":
        cizgi_faz_ayarla(args.fazlar)
        cizer = kare_cizgi3b
    elif args.sahne == "gorus":
        gor_faz_ayarla(args.fazlar)
        cizer = kare_gorus3b
    elif args.sahne == "grup":
        grup_faz_ayarla(args.fazlar)
        cizer = kare_grup3b
    elif args.sahne == "donus":
        don_faz_ayarla(args.fazlar)
        cizer = kare_donus3b
    elif args.sahne == "stabilize":
        stab_faz_ayarla(args.fazlar)
        cizer = kare_stabilize3b
    elif args.sahne == "tepki":
        tepki_faz_ayarla(args.fazlar)
        cizer = kare_tepki3b
    elif args.sahne == "ekipman":
        ekp_faz_ayarla(args.fazlar)
        cizer = kare_ekipman3b
    elif args.sahne == "siluet":
        sil_faz_ayarla(args.fazlar)
        cizer = kare_siluet3b
    elif args.sahne == "beceri":
        bec_faz_ayarla(args.fazlar)
        cizer = kare_beceri3b
    elif args.sahne == "bekleme":
        bek_faz_ayarla(args.fazlar)
        cizer = kare_bekleme3b
    elif args.sahne == "anilik":
        ani_faz_ayarla(args.fazlar)
        cizer = kare_anilik3b
    elif args.sahne == "banket":
        bnk_faz_ayarla(args.fazlar)
        cizer = kare_banket3b
    elif args.sahne == "motorfreni":
        mfr_faz_ayarla(args.fazlar)
        cizer = kare_motorfreni3b
    elif args.sahne == "ray":
        ray_faz_ayarla(args.fazlar)
        cizer = kare_ray3b
    elif args.sahne == "offtrack":
        ot_faz_ayarla(args.fazlar)
        cizer = kare_offtrack3b
    elif args.sahne == "udonusu":
        ud_faz_ayarla(args.fazlar)
        cizer = kare_udonusu3b
    elif args.sahne == "sariisik":
        si_faz_ayarla(args.fazlar)
        cizer = kare_sariisik3b
    elif args.sahne == "arkandaki":
        ar_faz_ayarla(args.fazlar)
        cizer = kare_arkandaki3b
    elif args.sahne == "otobus":
        ob_faz_ayarla(args.fazlar)
        cizer = kare_otobus3b
    elif args.sahne == "ruzgar":
        ruzgar_faz_ayarla(args.fazlar)
        cizer = kare_ruzgar3b
    elif args.sahne == "egim":
        egim_faz_ayarla(args.fazlar)
        cizer = kare_egim3b
    elif args.sahne == "bakis":
        bakis_faz_ayarla(args.fazlar)
        cizer = kare_bakis3b
    elif args.sahne == "durma":
        durma_faz_ayarla(args.fazlar)
        cizer = kare_durma3b
    elif args.sahne == "hizli":
        hizli_faz_ayarla(args.fazlar)
        cizer = kare_hizli3b
    elif args.sahne == "zemin":
        zemin_faz_ayarla(args.fazlar)
        cizer = kare_zemin3b
    elif args.sahne == "sollama":
        sollama_faz_ayarla(args.fazlar)
        cizer = kare_sollama3b
    elif args.sahne == "konum":
        konum_faz_ayarla(args.fazlar)
        cizer = kare_konum3b
    elif args.sahne == "takip":
        takip_faz_ayarla(args.fazlar)
        cizer = kare_takip3b
    elif args.sahne == "kavsak":
        kavsak_faz_ayarla(args.fazlar)
        cizer = kare_kavsak3b
    elif args.sahne == "kontra":
        cizer = kare_kontra3b
    elif args.sahne == "gaz":
        gaz_fazlari_ayarla(args.fazlar)

        def cizer(t):
            return kare_gaz3b(t, args.sure)
    else:
        def cizer(t):
            return kare_viraj3b(t, args.sure)
    toplam = int(args.sure * FPS)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        ses_yolu = tmp.name
    try:
        if not args.sessiz:
            print(">> Motor sesi sentezleniyor")
            s2.wav_yaz(ses_yolu, s2.motor_sesi(args.sure, args.sahne))
        komut = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                 "-s", f"{G}x{Y}", "-r", str(FPS), "-i", "-"]
        if not args.sessiz:
            komut += ["-i", ses_yolu]
        komut += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]
        if not args.sessiz:
            komut += ["-c:a", "aac", "-b:a", "160k", "-ac", "2", "-shortest"]
        komut += ["-movflags", "+faststart", cikti]

        print(f">> {args.sahne} sahnesi (3B): {toplam} kare")
        # --- SINEMA KATMANI ---------------------------------------------
        # 35 sahnenin hepsi bu dongunun icinden geciyor; gorunus
        # degisikligi buraya konunca butun seriye birden uygulaniyor ve
        # hicbir sahne fonksiyonuna dokunulmuyor - yani panel yerlesimi,
        # faz geometrisi ve olcum betikleri oldugu gibi kaliyor.
        # (AAE 16.12: "gorunus iyilessin ama panel kalsin".)
        # Kapanmasi icin: SINEMA=0
        _sinema = None
        if os.environ.get("SINEMA", "1") not in ("0", "hayir", "kapali"):
            # KORUMA: gunluk yayin akisi kutuphanedeki mp4'u YUKLEMIYOR,
            # yayin dalinda bu betikleri calistirip videoyu YENIDEN RENDER
            # EDIYOR. Yani sahne3b.py yayin daline gectiginde sinema.py
            # de gecmis olmali. Gecmemisse burasi ImportError atardi ve
            # o gunun yayini comezdi - kozmetik bir katman yuzunden.
            # Artik comuyor: sinema yoksa ders duz gorunumde cikiyor.
            try:
                import sinema as _sinema
            except ImportError as _e:
                print("   ! sinema katmani yok (%s) - duz gorunumde devam" % _e)
        if _sinema is not None:
            sinema = _sinema
            _gok, _, _asfalt = _palet()
            _ham = cizer
            _yol = []          # ilk kareden SONRA dolduruluyor, asagiya bak

            def cizer(t, _h=_ham, _g=_gok, _a=_asfalt, _y=_yol):
                im = _h(t)
                if not _y:
                    # sinema.yol_rengi ORTAM'i okuyor ve ORTAM sahne
                    # kurulurken ayarlaniyor, yani ancak ilk kare cizildikten
                    # sonra dogru. Bu yuzden burada, cagri icinde.
                    _y.append(sinema.yol_rengi(_a))
                return sinema.son_islem(im, gok=_g, yol=_y[0])

        p = subprocess.Popen(komut, stdin=subprocess.PIPE)
        for k in range(toplam):
            p.stdin.write(cizer(k / FPS).tobytes())
            if k % (FPS * 10) == 0 and k:
                print(f"   ... {k // FPS} sn")
        p.stdin.close()
        if p.wait() != 0:
            raise SystemExit("ffmpeg hata verdi")
    finally:
        if os.path.exists(ses_yolu):
            os.unlink(ses_yolu)
    print(f"TAMAM ✓  {cikti} ({os.path.getsize(cikti) / 1e6:.1f} MB)")



# ---------------------------------------------------------------------------
# DERS 42 - DURAN OTOBUSUN ONUNDEN CIKAN
# ---------------------------------------------------------------------------
# Hesabin tamami scripts/olcum/hes42.py'de BAGIMSIZ olarak dogrulaniyor
# (11 dogrulama). Buradaki sayilar oradan geliyor; sahne yanlis cizerse
# o dosya yine dogruyu soyler.
OB_OTOBUS_EN = 2.55     # m - AB azami otobus govde genisligi
OB_OTOBUS_BOY = 12.0    # m - sehir otobusu, VARSAYIM (yalniz cizim icin)
OB_SERIT = 3.50         # m
OB_T_TEPKI = 1.0        # sn   - ders 30'un kaynakli tepki suresi
OB_A = 5.0              # m/s2 - ders 01 / 18'in yavaslamasi
OB_YAYA_ONDE = 1.0      # m - VARSAYIM, ekranda yaziyor
OB_ANA_D = 20.0         # m - dersin ana ornegi
OB_KAT = 3

# Ekran yerlesimi OLCULDU, goz karariyla konmadi. Tepeden bakista
# yanal eksen DIKEY, boyuna eksen YATAY dusuyor (yukari=(1,0,0)).
#   yol bandi  ekran y  714..980  (266 px, 7 m)
#   surucu     ekran x  150       (z=24)
#   otobus onu ekran x  910       (z=4)
#   yaya       ekran x  948       (z=3)
# Ilk denemede olcek 42 px/m idi ve yaya karenin sag kenarina 58
# piksel kaliyordu - otobusun onu kirpik goruluyordu. 38'e inince
# kenar payi 132 piksel.
# Panel bu bandin USTUNDE kaliyor. Ders 41'de AAE'nin bildirdigi kusur
# tam buydu: panel (y450-750) kavsagin oldugu yeri ortuyordu. Burada
# geometri 700-994 arasinda, panel 120-540 arasinda; kesismiyorlar.
OB_OLCEK = 38.0
OB_HX, OB_HZ = 0.53, 13.74
OB_H = 60.0

OB_FAZ = [(4.0, "otobus"), (12.0, "refleks"), (21.0, "kazanc"),
          (30.0, "neden"), (38.0, "hiz"), (46.0, "karar")]


def ob_faz_ayarla(metin):
    """YAML'dan faz cizelgesini kurar (tasma taramasi bunu cagiriyor)."""
    global OB_FAZ
    f = []
    for parca in metin.split(","):
        parca = parca.strip()
        if not parca:
            continue
        zaman, _, ad = parca.partition(":")
        f.append((float(zaman), ad.strip()))
    if f:
        OB_FAZ = sorted(f)


def ob_evre(t):
    anahtar, bas = OB_FAZ[0][1], OB_FAZ[0][0]
    for zaman, ad in OB_FAZ:
        if t >= zaman:
            anahtar, bas = ad, zaman
    return anahtar, bas


def ob_kazanc(y, D, a=OB_YAYA_ONDE):
    """Otobusun sol kenarinin OTESINDE gorulebilen mesafe (m).

    Benzer ucgenler: bakis cizgisi (y, 0) noktasindan otobusun on sol
    kosesi (OB_OTOBUS_EN ; D) uzerinden geciyor. Yaya t = D + a
    hizasinda. O hizada bakis cizgisinin otobus kenarini gecme miktari:
        (y - 2,55) * a / D
    """
    if D <= 0:
        return 0.0
    return (y - OB_OTOBUS_EN) * a / D


def ob_durma(v):
    """Tepki + fren mesafesi (m). v m/s."""
    return v * OB_T_TEPKI + v * v / (2.0 * OB_A)


def ob_azami_hiz(s):
    """s metrede durabilmek icin azami hiz (km/h)."""
    if s <= 0:
        return 0.0
    B = 2.0 * OB_A * OB_T_TEPKI
    return ((-B + math.sqrt(B * B + 8.0 * OB_A * s)) / 2.0) * 3.6


def _ob_perspektif(anahtar, yerel):
    """Ders 42'nin GERCEKCI fazlari: surucunun arkasindan perspektif.

    NEDEN IKI AYRI GORUNUM: AAE "3b gercek gibi olsun" dedi, ama
    perspektif kamera OLCUMU bozuyor - ekranda bir mesafe artik
    piksele orantili degil. Bu serinin degeri olculebilir olmasinda.
    Cozum, AAE'nin gercek cekim icin zaten onayladigi kural: GIRIS ve
    KAPANIS gercekci, olcum yapan fazlar olculebilir.
      otobus (4-12)  -> perspektif, hicbir sayi yok, yalniz durum
      karar  (46-55) -> perspektif, 33,2 m YOLA cizilerek
      aradaki dort faz -> tepeden, olcekli
    """
    gok, cim, asfalt = _palet()
    isik_ayarla(yon=[0.38, 0.80, -0.46], ortam=0.58, sis=(85, 420))
    s = Sahne()

    # ZEMIN ARTIK DORTGENLE CIZILMIYOR, BOYANIYOR.
    # AAE 1 Ocak: "3b goruntu cok kotu". En buyuk kusur yoldu - dev bir
    # dama tahtasi gibi duruyordu, cunku zemin 0,9 m'lik dortgenlere
    # bolunuyor ve her dortgen TEK DUZ renk aliyordu; on plandaki karo
    # ekranda 300 pikseli asiyordu. Karoyu kucultmek yuz binlerce ucgen
    # demekti. zemin_doku.py yolu y=0 duzlemi olarak ele alip her
    # PIKSEL icin isin/duzlem kesisimini cozuyor: perspektif olarak
    # dogru doku eslemesi, yuzey sayisi hic artmadan. Mici, leke, yama,
    # teker asinmasi, derz ve cizgiler orada.
    try:
        import gercekci_dunya as _gd
        # Agac yok: sokak artik binalarla dolu, agaclar
        # kaldirimin uzerinde duruyordu.
        pass
    except Exception:
        _gd = None

    # SOKAK: AAE "cok kotu" dedikten sonra goruldu ki asil kusur dunyanin
    # BOMBOS olmasiydi - sehir otobusu yesil bir ovada duruyordu. Ayrica
    # kaldirim SOLA konmustu; otobus SAG bordura yanasir, durak da orada.
    try:
        import sokak as _sk
        # Kadraj dikey 52 derece, 9:16'da YATAY yalniz 30 derece.
        # Ilk denemede binalar x=10,4 ve x=-15'teydi ve hic
        # gorunmediler - olculdu: 30 m ileride kadrajin sol kenari
        # x=-6, yani yol kenarindan oteye bakmiyoruz. Bu yuzden
        # kaldirimlar daraltildi ve binalar yola yaklastirildi.
        # DIKKAT - ILERI YON -z. Kamera z=32,9'da, hedef z=10,0.
        # Ilk denemede sokak +z'ye dizilmisti, yani buyuk bolumu
        # kameranin ARKASINDA kaldi; sokak z=-4'te bitiyor ve onun
        # otesinde yesil ova goruluyordu. Olculdu: karenin %0,81'i
        # yesildi ve tam kacis noktasindaydi. Artik butun dolgu
        # -z yonunde, yani surucunun ONUNDE uzaniyor.
        # OTOBUSUN YANASTIGI BORDUR x=0 (otobus x=0..2,55), surucu
        # x=4,30'da. Durak bu yuzden x<0 tarafina kuruluyor. Ilk
        # denemede x=7,3'e, yani KARSI kaldirima konmustu.
        _sk.durak(s, x=-0.30, z=1.2, boy=4.3, yone=-1.0)
        _sk.korkuluk(s, -0.25, -44.0, -12.0)
        for zl in (24.0, 2.0, -22.0, -54.0, -92.0):
            _sk.direk(s, -0.95, zl, yuk=7.4, kol=1.70, yone=1.0)
        for zl in (12.0, -12.0, -40.0, -76.0):
            _sk.direk(s, 7.95, zl, yuk=7.4, kol=1.70, yone=-1.0)
        _sk.levha(s, -0.55, -8.0)
        _sk.sira_bina(s, 9.70, 12.0, -168.0, 40.0, tohum=5, yon=1)
        # SOL taraf: tek yonlu iki seritli sokak, solda da kaldirim
        # ve bina. Olculen hicbir sey degismiyor (otobus, yaya ve
        # surucunun yanal konumu aynen duruyor), yalniz sahne bir
        # SOKAK gibi okunuyor.
        _sk.sira_bina(s, -14.6, 12.0, -168.0, 40.0, tohum=2, yon=-1)
        # Sokagin ucunu kapatan blok: yoksa kacis noktasinda yesil
        # bir ova goruluyor ve sokak hissi bozuluyor.
        _sk.bina(s, -16.0, 14.0, -196.0, -172.0, kat=6,
                 renk=(170, 164, 156), tohum=4, yon=1)
    except Exception:
        pass

    # Bordurun DIKEY yuzu: duzlem boyamasi yalniz y=0'i boyayabiliyor,
    # yukseklik geometriyle geliyor.
    bord = tuple(int(c * 0.80) for c in asfalt)
    s.yuzey([[7.0, 0.0, -6.0], [7.0, 0.155, -6.0],
             [7.0, 0.155, 92.0], [7.0, 0.0, 92.0]], bord, katman=1)
    s.yuzey([[0.0, 0.0, -6.0], [0.0, 0.155, -6.0],
             [0.0, 0.155, 92.0], [0.0, 0.0, 92.0]], bord, katman=1)

    # Otobus: on ucu z=8, yani surucunun 20 m onunde duruyor.
    import otobus_model as _om
    ot = _om.govde(0.0, 8.0)
    if _gd is not None:
        _gd.duzlem_golgesi(s, ot, asfalt, koyu=0.44)
    s.ekle(ot)

    # Yaya: otobusun 1 m onunde, govdenin ARKASINDA kaliyor - zaten
    # dersin soyledigi sey bu.
    yaya = Sahne()
    yaya.kutu([1.15, 0.88, 6.8], [0.42, 1.76, 0.30], (196, 86, 72))
    yaya.kure([1.15, 1.84, 6.8], 0.13, (226, 196, 172), dilim=8, halka=6)
    if _gd is not None:
        _gd.duzlem_golgesi(s, yaya, asfalt, koyu=0.40)
    s.ekle(yaya)

    # Motosiklet: 28 m'den 27 m'ye yaklasiyor (hareket hissi).
    mz = 28.0 - 1.4 * min(1.0, yerel / 7.0)
    model, _, _ = motosiklet(0.0, 0.0, 0.0)
    try:
        import aae_renk as _ar
        _ar.boya(model)
        _ar.sari_grafik(model)
        _ar.yan_grenaj(model)
    except Exception:
        pass
    try:
        import aae_marka as _am
        _am.isaretle(model, "AAE")
    except Exception:
        pass
    # donus() ve golge() RADYAN aliyor.
    golge(s, 4.30, mz, zemin=asfalt, aci=math.pi)
    s.ekle(model, R=donus([0, 1, 0], math.pi), t=[4.30, 0.02, mz])

    # KAPANIS FAZINDA YOLA SERIT CIZILMIYOR - OLCULDU.
    # Once 20 m ve 33,2 m yolun ustune sari/kirmizi serit olarak
    # cizildi. Olcunce goruldu ki panel ve olcu kutusu disinda kalan
    # yol bandinda yalnizca 6 SARI PIKSEL kaliyor: seritler otobusun
    # ve kutunun arkasinda kayboluyor. Panel ise "yoldaki sari ve
    # kirmizi serit o iki yer" diyordu - yani yazi, karenin
    # GOSTERMEDIGI bir seyi gosteriyordu. AAE'nin ders 41'de
    # yakaladigi kusurun aynisi. Gorunmeyen seridi cizmektense
    # kaldirdim; olcu zaten olcekli kutuda ve panel de artik
    # seritten soz etmiyor.

    kam = Kamera([4.62, 2.30, mz + 4.9], [2.05, 1.10, 10.0], G, Y, fov=54.0)
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im)
    UF = 980
    for yy in range(0, UF):
        p = yy / float(UF)
        d.line([(0, yy), (G, yy)],
               fill=tuple(int(a + (b - a) * p) for a, b in
                          zip(tuple(min(255, int(c * 1.10)) for c in gok), gok)))
    try:
        import zemin_doku as _zd
        im = _zd.boya(im, kam, asfalt, cim, gok,
                      yol=(0.0, 7.0), serit=3.50,
                      kaldirim_sag=9.7, kaldirim=-2.6,
                      teker_yolu=(1.05, 2.45, 4.55, 5.95),
                      sis=(70.0, 300.0))
    except Exception:
        pass
    uc_boyut.ciz_yumusak(s, im, kam, gok,
                         yarikure=(gok, tuple(int(v * 0.40) for v in asfalt),
                                   0.26), kat=OB_KAT)
    try:
        import sinema as _sn
        im = _sn.son_islem(im, grain=1.0, vinyet=0.20, parlama=0.20,
                           gok=gok, yol=asfalt)
    except Exception:
        pass
    d = ImageDraw.Draw(im, "RGBA")

    KREM, GRI = (238, 238, 232), (150, 158, 168)
    KIRMIZI, YESIL = (226, 92, 78), (118, 198, 132)
    px0, px1, py0, py1 = 56.0, float(G - 56), 400.0, 646.0
    d.rounded_rectangle([px0, py0, px1, py1], 14, fill=(14, 17, 22, 208),
                        outline=(92, 102, 112), width=3)
    ic = px0 + 26
    if anahtar == "otobus":
        s2.yazi(d, (ic, py0 + 16), "DURUM", 22, GRI)
        for i, (m, c) in enumerate(
                (("Duran otobüs. 2,55 m geniş.", KREM),
                 ("Önünden çıkacak birini göremezsin.", KREM),
                 ("Refleksin ne olacak?", KIRMIZI))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 27, c)
    else:
        s2.yazi(d, (ic, py0 + 16), "KARAR", 22, GRI)
        for i, (m, c) in enumerate(
                ((u"Otobüsün önü 20 m. Durmak 33,2 m ister.", KREM),
                 (u"Aradaki farkı yana kaymak kapatmaz.", GRI),
                 (u"Ölçü aşağıdaki kutuda.", YESIL))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 27, c)

        # OLCU NEDEN KUTUDA, YOLDA DEGIL: olculdu. Perspektifte 13,2
        # metrelik fark ekranda 81 piksel; tepeden ayni fark 501
        # piksel, yani ALTI KAT. Ustelik perspektifte mesafe ile
        # piksel orantili degil, izleyici okuyamaz. Kare gercekci
        # gorunsun diye olcumu bozmak bu serinin tam tersi olurdu:
        # gorunum perspektiften, OLCU olcekli kutudan geliyor.
        kx0, kx1, ky0, ky1 = 56.0, float(G - 56), 1010.0, 1300.0
        d.rounded_rectangle([kx0, ky0, kx1, ky1], 14, fill=(14, 17, 22, 222),
                            outline=(92, 102, 112), width=3)
        ics, icsag = kx0 + 26, kx1 - 26
        s2.yazi(d, (ics, ky0 + 12), "50 km/h İLE GELİRSEN (ölçekli)", 22, GRI)
        ol = (icsag - ics) / 36.0
        d.rectangle([ics, ky0 + 62, ics + 20.0 * ol, ky0 + 104],
                    fill=(232, 206, 84))
        s2.yazi(d, (ics + 8, ky0 + 68), "elindeki 20 m", 24, (22, 24, 28))
        d.rectangle([ics, ky0 + 126, ics + 33.2 * ol, ky0 + 168],
                    fill=KIRMIZI)
        s2.yazi(d, (ics + 8, ky0 + 132), "durmak 33,2 m ister", 24,
                (22, 24, 28))
        s2.yazi(d, (ics, ky0 + 192),
                "Fark 13,2 metre. O farkı hız kapatır, yana kaymak değil.",
                24, KREM)

    d.rounded_rectangle([56, 1478, G - 56, 1590], 12, fill=(14, 17, 22, 200))
    s2.yazi(d, (76, 1490), "Varsayım: otobüs 2,55 m · yaya otobüsün 1 m "
            "önünde · şerit 3,50 m", 21, GRI)
    s2.yazi(d, (76, 1522), "Tepki 1,0 sn ve yavaşlama 5,0 m/s² bu seride "
            "daha önce kaynaklandı.", 21, GRI)
    # Uyari satiri faza gore: acilis karesinde hicbir olcu yok,
    # kapanista olcu KUTUDA. Ilk yazimda ikisinde de "mesafeler yola
    # cizili" diyordu ve kapanista panel "olcuyu kutudan oku" derken
    # bu satir baska sey soyluyordu - kendi sozunu yalanliyordu.
    if anahtar == "otobus":
        s2.yazi(d, (76, 1554), "Bu kare PERSPEKTİF: ölçü yok, yalnız "
                "durum. Sayılar sonraki karelerde.", 21, (168, 150, 140))
    else:
        s2.yazi(d, (76, 1554), "Bu kare PERSPEKTİF. Ölçü yukarıdaki "
                "ÖLÇEKLİ kutudan okunur, yoldan değil.", 21, (168, 150, 140))
    return im


def kare_otobus3b(t):
    """TEPEDEN: duran otobusun onunden cikan yaya, gorus kazanci.

    NEDEN TEPEDEN (ders 41 yandandi, burada gerekce tersine dondu):
    Bu dersin IKI ekseni var ve ikisi de olculuyor.
      · yanal   - surucunun otobus kenarindan ne kadar solda oldugu
                  (0,95 m serit icinde, 1,96 m komsu seritte)
      · boyuna  - otobusun onune olan mesafe (20 m) ve durma
                  mesafesi (33,2 m)
    Yandan bakinca yanal eksen tamamen kayboluyor; oysa dersin
    cekirdegi o iki eksenin ORANI (a/D). Ucgeni gormeden iddia
    anlasilmiyor. Ders 41 tek eksenliydi ve tepeden bakmak karenin
    genisligini bosa harciyordu - orada yandan dogruydu, burada degil.

    41'IN OLCULEN KUSURU TEKRARLANMIYOR: orada panel (y450-750)
    kavsagin oldugu yeri ortuyordu. Ekran bantlari OLCULDU ve
    bolusturuldu:
        0-400     ffmpeg ust bandi (ders basligi)  - bos birakiliyor
        400-690   bu sahnenin paneli
        700-994   yol bandi, butun geometri burada
        1010-1300 buyutulmus kutu / hesap
        1313-1470 ffmpeg adim yazisi              - bos birakiliyor
        1480-1760 varsayim satiri
    Kesisme yok; ust bant, adim yazisi ve kunye ffmpeg tarafindan
    bindiriliyor, o yuzden sahne oralara hicbir sey koymuyor.

    10 SANTIM NEDEN BUYUTULEREK GOSTERILIYOR: 42 px/m olcekte 0,098 m
    = 4,1 piksel. Yani gercek olcekte kazanc GORUNMUYOR - dersin
    soyledigi sey zaten bu. Buyutulmus kutu onu 34 kat buyutuyor ve
    buyutme orani kutunun ustunde YAZIYOR. Ders 41'de ayni yol
    izlenmisti; olcegi gizleyip buyutmek yaniltici olurdu.
    """
    anahtar, faz_bas = ob_evre(t)
    yerel = t - faz_bas
    # GIRIS ve KAPANIS gercekci perspektif; olcum yapan dort faz
    # tepeden ve olcekli. Gerekce _ob_perspektif'in basinda.
    if anahtar in ("otobus", "karar"):
        return _ob_perspektif(anahtar, yerel)
    gok, cim, asfalt = _palet()
    KAT = OB_KAT

    # --- surucunun yanal konumu: fazlara gore --------------------------
    # x = kaldirimdan olculen yanal mesafe. Otobus 0..2,55 arasini
    # kapliyor, kendi seridin 0..3,50, komsu serit 3,50..7,00.
    SERIT_ICI, KOMSU = 3.50, 4.51
    if anahtar == "otobus":
        sx_rider = 3.05
    elif anahtar == "refleks":
        # Refleksin kendisi: sola kayiyorsun. 3,05'ten komsu seride.
        p = min(1.0, yerel / 6.0)
        sx_rider = 3.05 + (KOMSU - 3.05) * p
    elif anahtar in ("kazanc", "neden"):
        sx_rider = KOMSU
    else:
        sx_rider = SERIT_ICI

    D = OB_ANA_D
    kaz_serit = ob_kazanc(SERIT_ICI, D)
    kaz_komsu = ob_kazanc(KOMSU, D)
    kaz_simdi = ob_kazanc(sx_rider, D)

    # Boyuna yerlesim: surucu z=24, otobus arkasi z=16, onu z=4,
    # yaya otobusun 1 m onunde z=3.
    Z_RIDER = 24.0
    Z_ON = Z_RIDER - D            # 4.0
    Z_ARKA = Z_ON + OB_OTOBUS_BOY  # 16.0
    Z_YAYA = Z_ON - OB_YAYA_ONDE   # 3.0

    im = Image.new("RGB", (G, Y), cim)
    s = Sahne()

    # --- zemin ---------------------------------------------------------
    _ot_duz(s, -4.0, 11.0, -2.0, 30.0, cim, 0, karo=2.4, oynama=5, tohum=7)
    _ot_duz(s, 0.0, 7.0, -2.0, 30.0, asfalt, 1, karo=2.0, oynama=7, tohum=31)
    # Kaldirim: otobus ona yanasmis.
    kald = tuple(min(255, int(c * 1.18)) for c in asfalt)
    s.yuzey([[-1.4, 0.012, -2.0], [0.0, 0.012, -2.0],
             [0.0, 0.012, 30.0], [-1.4, 0.012, 30.0]], kald, katman=1)

    # --- otobus ---------------------------------------------------------
    OT_YUK = 3.20
    ot_merkez = [OB_OTOBUS_EN / 2.0, OT_YUK / 2.0, (Z_ON + Z_ARKA) / 2.0]
    otobus = Sahne()
    otobus.kutu(ot_merkez, [OB_OTOBUS_EN, OT_YUK, OB_OTOBUS_BOY],
                (214, 216, 220), katman=3)
    # Cati seridi ve cam bandi: tepeden bakinca otobusu bir kutudan
    # ayiran tek sey bunlar.
    otobus.kutu([OB_OTOBUS_EN / 2.0, OT_YUK + 0.02, (Z_ON + Z_ARKA) / 2.0],
                [OB_OTOBUS_EN * 0.62, 0.06, OB_OTOBUS_BOY * 0.84],
                (176, 180, 188), katman=3)
    otobus.kutu([OB_OTOBUS_EN / 2.0, OT_YUK * 0.62, Z_ON + 0.08],
                [OB_OTOBUS_EN * 0.90, 1.10, 0.10], (46, 52, 62), katman=3)
    # Otobusun zemine dusen golgesi: bu sahnenin en buyuk cismi, golgesi
    # de oyle. gercekci_dunya.duzlem_golgesi tam izdusum hesapliyor.
    try:
        import gercekci_dunya
        gercekci_dunya.duzlem_golgesi(s, otobus, asfalt, koyu=0.42)
        gercekci_dunya.temas_karartmasi(s, ot_merkez[0], ot_merkez[2],
                                        OB_OTOBUS_EN, OB_OTOBUS_BOY, asfalt)
    except Exception:
        pass
    s.ekle(otobus)

    # --- yaya -----------------------------------------------------------
    # Yaya otobusun onunden cikiyor: govdesi otobus kenarinin ICINDE
    # basliyor, yani surucu onu goremiyor. Gorunurluk iddiasi cizimle
    # degil OLCUMLE anlatiliyor (asagidaki bakis cizgisi).
    yaya_x = 1.05
    yaya = Sahne()
    yaya.kutu([yaya_x, 0.88, Z_YAYA], [0.42, 1.76, 0.30], (196, 86, 72),
              katman=3)
    yaya.kure([yaya_x, 1.84, Z_YAYA], 0.12, (226, 196, 172), dilim=8, halka=6)
    try:
        import gercekci_dunya
        gercekci_dunya.duzlem_golgesi(s, yaya, asfalt, koyu=0.38)
    except Exception:
        pass
    s.ekle(yaya)

    # --- motosiklet -------------------------------------------------------
    # Gidis yonu -z (z=24'ten z=4'e dogru), tepeden bakista govde o yone
    # bakiyor.
    # donus() ve golge() RADYAN aliyor. Ilk yazimda 180.0 gecmistim,
    # yani 180 RADYAN: gercek yon -126,8 derece cikiyordu, motor ~53
    # derece yanlis yone bakiyordu. Olculerek bulundu.
    golge(s, sx_rider, Z_RIDER, zemin=asfalt, aci=math.pi)
    model, _, _ = motosiklet(0.0, 0.0, 0.0)
    try:
        import aae_renk
        aae_renk.boya(model)
        aae_renk.sari_grafik(model)
        aae_renk.yan_grenaj(model)
    except Exception:
        pass
    s.ekle(model, R=donus([0, 1, 0], math.pi), t=[sx_rider, 0.02, Z_RIDER])

    # --- kamera -----------------------------------------------------------
    kamera = Kamera([OB_HX, OB_H, OB_HZ], [OB_HX, 0.0, OB_HZ], G, Y,
                    fov=2 * math.degrees(math.atan(960.0 / (OB_OLCEK * OB_H))),
                    yukari=(1, 0, 0))
    _yer = tuple(int(v * 0.42) for v in asfalt)
    uc_boyut.ciz_yumusak(s, im, kamera, cim, yarikure=(gok, _yer, 0.22),
                         kat=KAT)
    d = ImageDraw.Draw(im, "RGBA")

    def ekr(px_, pz_):
        e = kamera.ekrana(kamera.kameraya(np.array([[px_, 0.0, pz_]])))
        return float(e[0][0]), float(e[0][1])

    # ======================================================================
    # 2B KAPLAMA
    # ======================================================================
    KREM = (238, 238, 232)
    GRI = (150, 158, 168)
    SARI = (232, 206, 84)
    KIRMIZI = (226, 92, 78)
    YESIL = (118, 198, 132)

    rx, ry = ekr(sx_rider, Z_RIDER)
    kx_, ky_ = ekr(OB_OTOBUS_EN, Z_ON)          # otobusun on SOL kosesi
    yx, yy_ = ekr(yaya_x, Z_YAYA)

    def uzat(x0, y0, x1, y1, boy=420.0):
        """(x0,y0)->(x1,y1) dogrusunu otesine uzatir."""
        dx, dy = x1 - x0, y1 - y0
        n = math.hypot(dx, dy) or 1.0
        return x1 + dx / n * boy, y1 + dy / n * boy

    # --- KOR ALAN: otobusun arkasinda kalan koni ---------------------------
    # Surucunun goremedigi bolge. Cizim bir iddia degil, bakis
    # cizgisinin kendisinden turetiliyor.
    if anahtar in ("otobus", "refleks", "kazanc"):
        ax, ay = uzat(rx, ry, kx_, ky_, 260.0)
        kald_x, kald_y = ekr(0.0, Z_ON)
        bx, by = uzat(rx, ry, kald_x, kald_y, 260.0)
        d.polygon([(kx_, ky_), (ax, ay), (bx, by), (kald_x, kald_y)],
                  fill=(226, 92, 78, 54))

    # --- BAKIS CIZGISI ----------------------------------------------------
    if anahtar != "otobus":
        ux, uy = uzat(rx, ry, kx_, ky_, 150.0)
        d.line([(rx, ry), (ux, uy)], fill=SARI, width=3)
        d.ellipse([kx_ - 6, ky_ - 6, kx_ + 6, ky_ + 6], fill=SARI)
        s2.yazi(d, (min(kx_ - 150, G - 260), 742), "otobüsün ön köşesi",
                20, SARI)

    # --- YAYA ISARETI -----------------------------------------------------
    d.ellipse([yx - 15, yy_ - 15, yx + 15, yy_ + 15], outline=KIRMIZI, width=3)

    # --- MESAFE OKU: surucu -> otobus onu ---------------------------------
    # OLCULDU: alt kutu y=1010'da basliyor. Ok 1000'de ve etiketi
    # 1014'te idi - etiket kutunun ALTINDA kaliyordu. Ok 700'e, yani
    # yol bandinin ustune alindi; etiket okun ustune yaziliyor.
    # IKI KERE YANLIS KONDU, IKISI DE OLCULEREK BULUNDU:
    #   y=1000 -> etiket alt kutunun (1010) ALTINDA kaliyordu
    #   y=700  -> etiket panelin (400-690) icine giriyordu
    # Yol bandi 714-980, alt kutu 1010'da basliyor: arada 30 piksel
    # var. Ok 996'ya, etiketi de koyu bir hapin icine aliniyor.
    oy = 996.0
    d.line([(rx, oy), (kx_, oy)], fill=KREM, width=3)
    for ox_ in (rx, kx_):
        d.line([(ox_, oy - 9), (ox_, oy + 9)], fill=KREM, width=3)
    et = "D = %.0f m" % D
    tw = d.textlength(et, font=s2.font(20))
    ex = (rx + kx_) / 2 - tw / 2
    d.rounded_rectangle([ex - 10, oy - 16, ex + tw + 10, oy + 12], 8,
                        fill=(14, 17, 22, 226))
    s2.yazi(d, (ex, oy - 13), et, 20, KREM)

    # ======================================================================
    # PANEL (ekran 400-690) - ust bant 0-400 ffmpeg'in, dokunulmuyor
    # ======================================================================
    px0, px1, py0, py1 = 56.0, float(G - 56), 400.0, 690.0
    d.rounded_rectangle([px0, py0, px1, py1], 14, fill=(14, 17, 22, 214),
                        outline=(92, 102, 112), width=3)
    ic = px0 + 26

    def pyaz(satirlar, bas=None):
        y0 = py0 + 16
        if bas:
            s2.yazi(d, (ic, y0), bas, 22, GRI)
            y0 += 38
        for i, (m, c) in enumerate(satirlar):
            s2.yazi(d, (ic, y0 + i * 40), m, 27, c)

    if anahtar == "otobus":
        pyaz([("Otobüs 2,55 m geniş ve duruyor.", KREM),
              ("Önünden çıkacak birini göremezsin:", KREM),
              ("kırmızı alan senin kör alanın.", KIRMIZI)],
             "DURUM")
    elif anahtar == "refleks":
        pyaz([("Ders 26: kör virajda şeridin dışına", KREM),
              ("kaymak görüşü 9 m'den 23,8 m'ye çıkarıyordu.", KREM),
              ("2,6 KAT. Aynı refleksi burada deniyorsun.", SARI)],
             "REFLEKS — VE NEREDEN GELDİĞİ")
    elif anahtar == "kazanc":
        pyaz([("Şeridin solunda  (0,95 m yana)  → 0,048 m", KREM),
              ("Komşu şeritte    (1,96 m yana)  → 0,098 m", KREM),
              ("Taradım: en iyi ihtimalde bile 0,29 m.", KIRMIZI)],
             "KAZANDIĞIN GÖRÜŞ")
    elif anahtar == "neden":
        pyaz([("kazanç = (yana kayma) × a / D", KREM),
              ("Kör virajda a/D büyüktü: onlarca metre.", KREM),
              ("Burada yaya otobüsün 1 m önünde: 1/20.", SARI)],
             "NEDEN BU KADAR KÜÇÜK")
    elif anahtar == "hiz":
        pyaz([("Yaya otobüsün ön hizasında beliriyor.", KREM),
              ("Elindeki mesafe o kadar. Durabilmek için:", KREM),
              ("s = v·t + v² / (2a)", SARI)],
             "GERİYE TEK KALDIRAÇ: HIZ")
    else:
        pyaz([("50 km/h ile geçiyorsan durmak 33,2 m ister.", KREM),
              ("Otobüsün önü 20 m ötendeyse duramıyorsun.", KIRMIZI),
              ("Görüşünü açamazsın; hızını düşürürsün.", YESIL)],
             "KARAR")

    # ======================================================================
    # ALT KUTU (ekran 1010-1300) - adim yazisi 1313-1470 ffmpeg'in
    # ======================================================================
    kx0, kx1, ky0, ky1 = 56.0, float(G - 56), 1010.0, 1300.0
    d.rounded_rectangle([kx0, ky0, kx1, ky1], 14, fill=(14, 17, 22, 214),
                        outline=(92, 102, 112), width=3)
    ics, icsag = kx0 + 26, kx1 - 26

    if anahtar in ("otobus", "refleks", "kazanc", "neden"):
        # BUYUTULMUS KAZANC. Gercek olcekte 0,098 m = 3,7 piksel, yani
        # GORUNMUYOR - dersin soyledigi sey zaten bu. Buyutme orani
        # burada YAZIYOR; gizlenmiyor.
        BUYUTME = 3400.0 / 1000.0 * 10.0      # 34 kat
        s2.yazi(d, (ics, ky0 + 12),
                "KAZANÇ, %d KAT BÜYÜTÜLMÜŞ (gerçek ölçekte 4 piksel)"
                % int(BUYUTME), 22, GRI)
        taban = ky0 + 150
        d.line([(ics, taban), (icsag, taban)], fill=(92, 102, 112), width=2)
        # otobus kenari
        d.line([(ics + 90, ky0 + 70), (ics + 90, taban + 30)],
               fill=(196, 200, 206), width=4)
        s2.yazi(d, (ics + 100, ky0 + 62), "otobüsün kenarı", 20, GRI)
        for i, (deger, ad, ren) in enumerate(
                ((kaz_serit, "şeridin solunda", SARI),
                 (kaz_komsu, "komşu şeritte", YESIL),
                 (0.29, "en iyi ihtimal", KIRMIZI))):
            yy0 = taban + 16 + i * 40
            w = deger * 38.0 * BUYUTME
            d.rectangle([ics + 90, yy0, ics + 90 + w, yy0 + 26], fill=ren)
            s2.yazi(d, (ics + 100 + w, yy0 + 1),
                    ("%.3f m  %s" % (deger, ad)).replace(".", ","), 22, ren)
    elif anahtar == "hiz":
        s2.yazi(d, (ics, ky0 + 12),
                "ELİNDEKİ MESAFE → DURABİLECEĞİN EN YÜKSEK HIZ", 22, GRI)
        for i, m in enumerate((10.0, 15.0, 20.0, 25.0)):
            h = ob_azami_hiz(m)
            yy0 = ky0 + 56 + i * 56
            w = (icsag - ics - 250) * (h / 50.0)
            ren = YESIL if m >= 20 else SARI
            d.rectangle([ics + 130, yy0, ics + 130 + w, yy0 + 38], fill=ren)
            s2.yazi(d, (ics, yy0 + 4), "%2.0f m" % m, 26, KREM)
            s2.yazi(d, (ics + 142 + w, yy0 + 4),
                    ("%.1f km/h" % h).replace(".", ","), 26, ren)
    else:
        s2.yazi(d, (ics, ky0 + 12), "50 km/h İLE GELİRSEN", 22, GRI)
        ol = (icsag - ics) / 36.0
        d.rectangle([ics, ky0 + 62, ics + 20.0 * ol, ky0 + 104],
                    fill=(196, 200, 206))
        s2.yazi(d, (ics + 8, ky0 + 68), "elindeki 20 m", 24, (22, 24, 28))
        d.rectangle([ics, ky0 + 126, ics + 33.2 * ol, ky0 + 168],
                    fill=KIRMIZI)
        s2.yazi(d, (ics + 8, ky0 + 132), "durmak 33,2 m ister", 24,
                (22, 24, 28))
        s2.yazi(d, (ics, ky0 + 192),
                "Fark 13,2 metre. O farkı hız kapatır, yana kaymak değil.",
                24, KREM)

    # ======================================================================
    # VARSAYIM SATIRI (ekran 1480-1760) - kunye 1780+ ffmpeg'in
    # ======================================================================
    # Cim uzerinde gri yazi okunmuyordu; koyu bir zemin serildi.
    d.rounded_rectangle([56, 1478, G - 56, 1590], 12,
                        fill=(14, 17, 22, 200))
    s2.yazi(d, (76, 1490),
            "Varsayım: otobüs 2,55 m · yaya otobüsün 1 m önünde · şerit "
            "3,50 m", 21, GRI)
    s2.yazi(d, (76, 1522),
            "Tepki 1,0 sn ve yavaşlama 5,0 m/s² bu seride daha önce "
            "kaynaklandı.", 21, GRI)
    s2.yazi(d, (76, 1554),
            "ÖLÇÜLMEDİ: yayanın koşması, ıslak zemin, yolun eğimi.", 21,
            (168, 150, 140))
    return im


# ===========================================================================
#  DERS 43 - ARKANDAKI BOSLUK
#  Yandan gorunus. Sayilar hes43.py'de BAGIMSIZ dogrulandi (17 dogrulama).
#  Olcu yola cizilmiyor, OLCEKLI kutuda: ders 42'de olculdu ki yola cizilen
#  serit otobusun ve kutunun arkasinda kayboluyor, panel karede olmayan
#  seyi gosteriyordu. Burada da 36 metreyi 1080 piksele sigdirmak araclari
#  nokta yapardi.
# ===========================================================================
AR_V = 50.0 / 3.6          # m/s
AR_T = 1.0                 # s, ders 30
AR_A = 5.0                 # m/s^2, ders 18
AR_FAZ = [(4.0, "durum"), (12.0, "esit"), (21.0, "tepki"),
          (30.0, "ikisaniye"), (38.0, "takas"), (46.0, "karar")]


def ar_faz_ayarla(metin):
    global AR_FAZ
    if not metin:
        return
    yeni = []
    for par in str(metin).split(","):
        par = par.strip()
        if ":" in par:
            a, b = par.split(":", 1)
            yeni.append((float(a), b.strip()))
    if yeni:
        AR_FAZ = sorted(yeni)


def ar_evre(t):
    anahtar, bas = AR_FAZ[0][1], AR_FAZ[0][0]
    for zaman, ad in AR_FAZ:
        if t >= zaman:
            anahtar, bas = ad, zaman
    return anahtar, bas


def ar_fren_yolu(v, a):
    return v * v / (2.0 * a)


def ar_bosluk(v=AR_V, t_tepki=AR_T, a_sen=AR_A, a_arka=AR_A):
    """hes43.py ile AYNI formul; sayilar orada bagimsiz dogrulandi."""
    return v * t_tepki + ar_fren_yolu(v, a_arka) - ar_fren_yolu(v, a_sen)


def kare_arkandaki3b(t):
    """YANDAN: sen ve arkandaki arac; olcu olcekli kutuda."""
    anahtar, faz_bas = ar_evre(t)
    yerel = t - faz_bas
    gok, cim, asfalt = _palet()
    isik_ayarla(yon=[0.42, 0.78, -0.46], ortam=0.58, sis=(90, 460))
    s = Sahne()

    # Arac konumlari: ileri +z. Motor z=0, arac ARKADA (daha kucuk z).
    # Gosterim boslugu gercek olcu DEGIL - olcu kutuda. Kare yalnizca
    # durumu gosteriyor, bu da varsayim satirinda yaziyor.
    mz = 2.2
    az = mz - 6.0

    try:
        import sokak as _sk
        _sk.sira_bina(s, 9.4, 12.0, -42.0, 40.0, tohum=7, yon=1)
    except Exception:
        pass
    bord = tuple(int(c * 0.80) for c in asfalt)
    for bx in (0.0, 7.0):
        s.yuzey([[bx, 0.0, -44.0], [bx, 0.155, -44.0],
                 [bx, 0.155, 42.0], [bx, 0.0, 42.0]], bord, katman=1)

    # Arkadaki arac: onu +z'ye bakiyor (motoru takip ediyor).
    try:
        import gercekci_dunya as _gd
    except Exception:
        _gd = None
    # Yeni model: sahne3b icindeki _araba() kutu gibi duruyordu ve
    # yandan cekimde siluet her sey. _araba'ya DOKUNULMADI - baska
    # dersler onu kullaniyor ve degistirseydim yayinlanmis videolar
    # sessizce degisirdi (kod_sha256 sahne3b'nin tamamini kapsamiyor).
    try:
        import araba_model as _abm
        arac = _abm.govde(x0=5.25, z0=az, yon=1.0, renk=(62, 86, 138))
    except Exception:
        arac = Sahne()
        _araba(arac, 5.25, az, renk=(64, 88, 140), yon=1)
    if _gd:
        _gd.duzlem_golgesi(s, arac, asfalt, koyu=0.42)
    s.ekle(arac)

    # Motosiklet
    model, _, _ = motosiklet(0.0, 0.0, 0.0)
    try:
        import adv_rig as _ar
        _ar.yan_grenaj(model)
    except Exception:
        pass
    try:
        import aae_marka as _am
        _am.isaretle(model, "AAE")
    except Exception:
        pass
    golge(s, 5.25, mz, zemin=asfalt, aci=0.0)
    s.ekle(model, t=[5.25, 0.02, mz])

    # Kamera: yoldan UZAKTA, yani neredeyse dik izdusum. Yakin bir yan
    # kamerada z ekseni perspektifle buzuluyor ve esit metreler ekranda
    # esit durmuyordu.
    G, Y = 1080, 1920
    # KAMERA OLCULEREK KONDU, goz karariyla degil. Istenen: yol yuzeyi
    # ekran y=990'da (olcu kutusu 1010'da basliyor), arac tepesi y=845
    # civarinda (panel 690'da bitiyor). 11 m yol 1080 piksele sigsin ->
    # 98 px/m -> 51,2 m mesafede F=5027 -> fov 21,6 derece. Ilk
    # denemede fov 30 ve hedef z yanlisti: araclar kutunun arkasina
    # dusuyor, arka arac da sagdan 127 piksel tasiyordu.
    orta_z = (az - 2.2 + mz + 1.1) / 2.0
    kam = Kamera([-46.0, 2.2, orta_z], [5.25, 0.306, orta_z], G, Y,
                 fov=21.6)
    im = Image.new("RGB", (G, Y), gok)
    d = ImageDraw.Draw(im)
    UF = 1020
    for yy in range(0, UF):
        pr = yy / float(UF)
        d.line([(0, yy), (G, yy)],
               fill=tuple(int(a + (b - a) * pr) for a, b in
                          zip(tuple(min(255, int(c * 1.10)) for c in gok),
                              gok)))
    try:
        import zemin_doku as _zd
        im = _zd.boya(im, kam, asfalt, cim, gok,
                      yol=(0.0, 7.0), serit=3.50,
                      # Kaldirim kameranin OTESINE uzatiliyor (kamera x=-46).
                      # Olculdu: -2,4'te karenin %27,4'u yesildi ve
                      # yesilin tamami on plandaydi - sehir sokaginda
                      # kameranin dibinde ova olmaz.
                      kaldirim_sag=9.4, kaldirim=-64.0,
                      teker_yolu=(1.05, 2.45, 4.55, 5.95),
                      sis=(80.0, 340.0))
    except Exception:
        pass
    uc_boyut.ciz_yumusak(s, im, kam, gok,
                         yarikure=(gok, asfalt, 0.24))
    try:
        import sinema as _sn
        im = _sn.son_islem(im, grain=1.0, vinyet=0.20, parlama=0.20,
                           gok=gok, yol=asfalt)
    except Exception:
        pass

    d = ImageDraw.Draw(im, "RGBA")
    KREM, GRI = (238, 238, 232), (150, 158, 168)
    KIRMIZI, YESIL = (226, 92, 78), (118, 198, 132)

    # ---------------- panel ----------------
    py0, py1 = 400, 690
    d.rounded_rectangle([56, py0, G - 56, py1], 16, fill=(16, 19, 24, 226),
                        outline=(94, 104, 116), width=3)
    ic = 82
    ana = ar_bosluk()
    if anahtar == "durum":
        s2.yazi(d, (ic, py0 + 16), "DURUM", 22, GRI)
        for i, (m, c) in enumerate(
                ((u"Önündeki boşluğu sen seçiyorsun.", KREM),
                 (u"Arkandakini o sürücü seçiyor.", KREM),
                 (u"Peki sen frene bastığında ne oluyor?", YESIL))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 28, c)
    elif anahtar == "esit":
        s2.yazi(d, (ic, py0 + 16), "İKİNİZ DE AYNI SERTLİKTE FRENLERSENİZ",
                22, GRI)
        for i, (m, c) in enumerate(
                ((u"Senin fren yolun ile onunki EŞİT.", KREM),
                 (u"İkisi birbirini götürüyor.", KREM),
                 (u"Geriye yalnız onun TEPKİ mesafesi kalıyor.", YESIL))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 28, c)
    elif anahtar == "tepki":
        s2.yazi(d, (ic, py0 + 16), "TEPKİ MESAFESİ", 22, GRI)
        for i, (m, c) in enumerate(
                ((u"50 km/h'ta saniye başına 13,9 metre.", KREM),
                 (u"Bu sayı yavaşlamadan BAĞIMSIZ —", GRI),
                 (u"3, 5, 7, 9 m/s²: dördünde de aynı.", YESIL))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 28, c)
    elif anahtar == "ikisaniye":
        s2.yazi(d, (ic, py0 + 16), "DERS 13'ÜN İKİ SANİYESİ", 22, GRI)
        for i, (m, c) in enumerate(
                ((u"İki saniye = 27,8 m. Dikkatli sürücüye yeter.", KREM),
                 (u"Dalgın sürücü 2 saniyede tepki verirse", GRI),
                 (u"gereken 32,6 m — iki saniye YETMİYOR.", KIRMIZI))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 28, c)
    elif anahtar == "takas":
        s2.yazi(d, (ic, py0 + 16), "ELİNDEKİ TEK KALDIRAÇ", 22, GRI)
        for i, (m, c) in enumerate(
                ((u"Daha yumuşak frenlersen ona yer açıyorsun.", KREM),
                 (u"5,0 → 3,0 m/s²: ona 12,9 metre.", YESIL),
                 (u"Ama o metreler bir yerden geliyor.", KIRMIZI))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 28, c)
    else:
        s2.yazi(d, (ic, py0 + 16), "KARAR", 22, GRI)
        for i, (m, c) in enumerate(
                ((u"Kazanç 12,9 m. Bedel 12,9 m.", KREM),
                 (u"Takas tam bire bir.", GRI),
                 (u"Arkanı aynadan gör, kararı ona göre ver.", YESIL))):
            s2.yazi(d, (ic, py0 + 54 + i * 40), m, 28, c)

    # ---------------- olcekli kutu ----------------
    kx0, kx1, ky0, ky1 = 56.0, float(G - 56), 1010.0, 1300.0
    d.rounded_rectangle([kx0, ky0, kx1, ky1], 14, fill=(14, 17, 22, 222),
                        outline=(92, 102, 112), width=3)
    ics, icsag = kx0 + 26, kx1 - 26
    ol = (icsag - ics) / 38.0          # 38 metre tam genislik

    def cubuk(sira, uzunluk, renk, etiket, yazi_renk=(22, 24, 28)):
        yy = ky0 + 58 + sira * 62
        d.rectangle([ics, yy, ics + max(6.0, uzunluk * ol), yy + 44],
                    fill=renk)
        s2.yazi(d, (ics + 9, yy + 7), etiket, 24, yazi_renk)

    if anahtar in ("durum", "esit"):
        s2.yazi(d, (ics, ky0 + 14), "50 km/h · İKİSİ DE 5,0 m/s² (ölçekli)",
                22, GRI)
        cubuk(0, ar_fren_yolu(AR_V, AR_A), (232, 206, 84),
              "senin fren yolun 19,3 m")
        cubuk(1, ar_fren_yolu(AR_V, AR_A), (232, 206, 84),
              "onun fren yolu 19,3 m — eşit")
        cubuk(2, AR_V * AR_T, (226, 92, 78), "kalan: tepki 13,9 m",
              (252, 248, 242))
    elif anahtar == "tepki":
        s2.yazi(d, (ics, ky0 + 14), "GEREKEN BOŞLUK (ölçekli)", 22, GRI)
        for i, tt in enumerate((1.0, 1.5, 2.0)):
            g = ar_bosluk(t_tepki=tt)
            cubuk(i, g, (226, 92, 78) if tt >= 2.0 else (232, 206, 84),
                  u"tepki %.1f sn → %.1f m" % (tt, g),
                  (252, 248, 242) if tt >= 2.0 else (22, 24, 28))
    elif anahtar == "ikisaniye":
        s2.yazi(d, (ics, ky0 + 14), "İKİ SANİYE YETİYOR MU (ölçekli)",
                22, GRI)
        cubuk(0, AR_V * 2.0, (120, 196, 128), "iki saniye = 27,8 m")
        cubuk(1, ar_bosluk(t_tepki=1.5, a_arka=4.0), (232, 206, 84),
              u"zayıf frenleyen kamyonet 25,7 m")
        cubuk(2, ar_bosluk(t_tepki=2.0, a_arka=4.0), (226, 92, 78),
              u"dalgın sürücü 32,6 m", (252, 248, 242))
    else:
        s2.yazi(d, (ics, ky0 + 14), "TAKAS (ölçekli)", 22, GRI)
        cubuk(0, ar_bosluk(t_tepki=1.5, a_sen=5.0, a_arka=4.0),
              (226, 92, 78), u"sert frende o 25,7 m ister",
              (252, 248, 242))
        cubuk(1, ar_bosluk(t_tepki=1.5, a_sen=3.0, a_arka=4.0),
              (120, 196, 128), u"yumuşak frende 12,8 m ister")
        cubuk(2, ar_fren_yolu(AR_V, 3.0), (232, 206, 84),
              u"ama senin yolun 32,2 m oluyor")

    # ---------------- varsayim seridi ----------------
    d.rectangle([0, 1478, G, 1596], fill=(18, 20, 24))
    s2.yazi(d, (76, 1490), u"Varsayım: 50 km/h · yavaşlaman 5,0 m/s² "
            u"· tepki 1,0 sn · kuru asfalt", 21, (186, 178, 170))
    s2.yazi(d, (76, 1522), u"\u201cMotosiklet arabadan kısa durur\u201d "
            u"DEMİYORUZ. Ölçü ÖLÇEKLİ kutuda.", 21, (186, 178, 170))
    s2.yazi(d, (76, 1554), u"Arkadaki 8,0 m/s² ile frenlerse gereken "
            u"boşluk 6,7 m'ye iner.", 21, (168, 150, 140))
    return im


if __name__ == "__main__":
    main()
