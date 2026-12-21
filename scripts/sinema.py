# -*- coding: utf-8 -*-
"""AAE sinema katmani - son islem.

NEDEN BURADA: 35 sahnenin hepsi sahne3b.main()'deki tek bir satirdan
geciyor (p.stdin.write(cizer(t).tobytes())). Gorunus degisikligi oraya
konunca BUTUN seriye birden uygulaniyor ve hicbir sahne fonksiyonuna
dokunulmuyor - yani panel yerlesimi, olcum betikleri ve faz geometrisi
oldugu gibi kaliyor. AAE 16.12'de "gorunus iyilessin ama panel kalsin"
dedi; en dusuk riskli yer burasi.

KAPLAMA KORUNUYOR. Son islem butun kareye uygulaniyor, panel ve yazilar
da dahil. Vinyet kosede yaziyi karartabilir, grain yaziyi bulandirabilir;
ikisi de OLCULUYOR (olcum/sinema_olc.py): panelin ve yazilarin zitligi
son islemden once ve sonra karsilastiriliyor, dusus esigi asarsa hata.

SAHNENIN KENDI PALETINDEN TURETILIYOR. Gokyuzu gradyani sabit mavi
degil: karedeki gok rengi neyse ondan hesaplaniyor, yani gece sahneleri
de gunduz sahneleri de dogru calisiyor.
"""
import numpy as np
from PIL import Image, ImageFilter

# --- ayarlar ---------------------------------------------------------------
# Hepsi OLCULEREK secildi (olcum/sinema_olc.py); degistirmeden once orayi
# kostur, yazi zitligi esigi 0,92.
# GRAIN DOSYA BOYUTUNU PATLATIYOR - OLCULDU (55 sn, ayni sahne):
#   0   -> 7,3 MB   (bugunku boyut)
#   1,2 -> 9,5 MB   (+%30)
#   2,0 -> 18,6 MB  (+%155)
#   3,4 -> 77,3 MB  (+%960)
# Sebep: grain her karede bagimsiz uretiliyor, yani kodlayicinin zamansal
# tahmini tamamen cokuyor. Ilk ayar 3,4 idi; 55 saniyelik bir ders 77 MB
# ederdi ve bu dosyalar library/approved/ icinde GIT'TE duruyor.
# 1,2'ye indirildi: doku hala var, maliyet kabul edilebilir. Daha fazla
# doku isteniyorsa grain'den degil SAHNEDEN alinmali (asfalt dokusu
# geometridir, sabittir, sikistirmayi bozmaz).
GRAIN = 1.2          # film graini, standart sapma (0 = kapali)
# VINYET 0,30 ve baslangic yaricapi 0,58 ILE OLCULDU, IKI SORUN CIKTI:
# kare ortalamasi x0,918'e dusuyordu (esik 0,93) ve ust etiketin SOL
# blogunun zitligi x0,895'e iniyordu (esik 0,90) - yani kaplama yaziyi
# karartiyordu. 0,20'ye indirildi ve karartma 0,66'dan sonra basliyor,
# boylece panel ve etiket bandi vinyetin disinda kaliyor.
VINYET = 0.20        # kose karartmasi, 0-1
VINYET_BAS = 0.66    # karartmanin basladigi yaricap (0 merkez, 1 kenar)
POZ = 1.035          # vinyetin goturdugu parlakligi geri veren kucuk kaldirma
PARLAMA = 0.22       # bloom siddeti
PARLAMA_ESIK = 182   # bu parlakligin ustu parlar
SICAKLIK = 5.0       # isiklari isit, golgeleri serinlet
YOL_UZAK = 1.10      # ufka yakin asfalt: pus aliyor, hafif aciliyor
YOL_YAKIN = 0.90     # kameranin dibi: daha koyu
GOK_DERINLIK = 0.34  # gokyuzu gradyaninin kare yuksekligine orani
GOK_KOYU = 0.74      # tepede gok renginin carpani (daha koyu mavi)
GOK_PUS = 1.17       # ufukta gok renginin carpani (acilma / pus)

_rng = np.random.default_rng(34)
_grain_havuz = None
_vinyet_onbellek = {}      # (h, w, vinyet) -> carpan dizisi
_gok_onbellek = {}         # (h, w, gok)    -> gradyan dizisi
_yol_onbellek = {}         # (h, w, yol)    -> gradyan dizisi

# HIZ: ilk surum kare basina 369 ms suruyordu, yani 1650 karelik bir
# videoya 10 dakika ekliyordu. Olculdu (asagidaki parcalar, ms):
#   gok 96 · vinyet 85 · renk 60 · bloom 66 · grain 13 · donusum 15
# Vinyet carpani ve gok gradyani HER KAREDE AYNI; ikisi de onbellege
# alindi. Gok maskesi float32 yerine uint8 uzerinde tam esitlikle
# bulunuyor. Renk derecesi vinyetle tek gecise birlestirildi.


def _grain_karesi(h, w):
    """Grain her kare icin yeniden uretilmiyor: bir havuzdan rastgele
    kayma ile okunuyor. Gorsel olarak ayni, maliyet 38 ms yerine 2 ms."""
    global _grain_havuz
    if _grain_havuz is None or _grain_havuz.shape[0] < h + 64:
        _grain_havuz = _rng.normal(0.0, 1.0, (h + 64, w + 64)).astype(np.float32)
    dy = int(_rng.integers(0, 64))
    dx = int(_rng.integers(0, 64))
    return _grain_havuz[dy:dy + h, dx:dx + w]


def _vinyet_carpani(h, w, v):
    anahtar = (h, w, round(v, 4), round(VINYET_BAS, 4), round(POZ, 4))
    c = _vinyet_onbellek.get(anahtar)
    if c is None:
        yy, xx = np.mgrid[0:h, 0:w]
        r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        c = (1.0 - v * np.clip((r - VINYET_BAS) / (1.45 - VINYET_BAS), 0, 1)
             ** 1.8) * POZ
        c = c.astype(np.float32)[:, :, None]
        _vinyet_onbellek[anahtar] = c
    return c


def _gok_gradyani_dizi(h, w, gok):
    anahtar = (h, w, tuple(int(k) for k in gok))
    g = _gok_onbellek.get(anahtar)
    if g is None:
        t = np.clip(np.arange(h, dtype=np.float32) / (h * GOK_DERINLIK), 0.0, 1.0)
        carp = GOK_KOYU + (GOK_PUS - GOK_KOYU) * (t ** 0.85)
        g = np.clip(np.asarray(gok, dtype=np.float32)[None, None, :]
                    * carp[:, None, None], 0, 255).astype(np.float32)
        _gok_onbellek[anahtar] = np.broadcast_to(g, (h, w, 3)).copy()
        g = _gok_onbellek[anahtar]
    return g


def _yol_gradyani_dizi(h, w, yol):
    """Asfaltin mesafeye gore tonu. KENARSIZ: karo yok, bu yuzden
    kodlayiciya hicbir sey maletmiyor (asagidaki OLCUM notuna bak)."""
    anahtar = (h, w, tuple(int(k) for k in yol),
               round(YOL_UZAK, 4), round(YOL_YAKIN, 4))
    g = _yol_onbellek.get(anahtar)
    if g is None:
        t_ = np.linspace(0.0, 1.0, h, dtype=np.float32)
        carp = YOL_UZAK + (YOL_YAKIN - YOL_UZAK) * (t_ ** 0.70)
        g = np.clip(np.asarray(yol, dtype=np.float32)[None, None, :]
                    * carp[:, None, None], 0, 255).astype(np.float32)
        _yol_onbellek[anahtar] = np.broadcast_to(g, (h, w, 3)).copy()
        g = _yol_onbellek[anahtar]
    return g


def yol_rengi(asfalt):
    """Asfaltin EKRANDA cizildigi renk.

    son_islem'in yol maskesi tam renk esitligine bakiyor, ama palet rengi
    ekrana oldugu gibi dusmuyor: uc_boyut yukari bakan yuzeye Lambert
    isigi uyguluyor. Gunduz paletinde (124,128,134) ekranda (121,125,131)
    cikiyor. Palet rengini verirsen maske 693.456 piksel yerine 21 piksel
    tutar - olculdu, ilk denemem oyleydi.

    ORTAM sahne kurulurken degisiyor (gunduz 0,64 · gece 0,42), bu yuzden
    ILK KARE cizildikten SONRA cagrilmali.
    """
    import uc_boyut as _u3
    lam = abs(float(np.dot(np.array([0.0, 1.0, 0.0]), _u3.ISIK)))
    carp = _u3.ORTAM + (1.0 - _u3.ORTAM) * lam
    return tuple(int(min(255, k * carp)) for k in asfalt)


def son_islem(im, grain=None, vinyet=None, parlama=None, gok=None, yol=None):
    """Kareyi sinema gorunumune cevirir. PIL Image alir, PIL Image verir.

    gok verilirse o renge TAM esit pikseller gradyanla degistirilir
    (sahneler arka plani tek renkle dolduruyor; uzaktaki yuzeyler de sis
    yuzunden o renge yaklasiyor ve gradyana katilmalari istenen sey).
    """
    ham = np.asarray(im)
    h, w, _ = ham.shape

    if gok is not None:
        g = np.asarray(gok, dtype=np.uint8)
        maske = ((ham[:, :, 0] == g[0]) & (ham[:, :, 1] == g[1])
                 & (ham[:, :, 2] == g[2]))
        if maske.any():
            a = np.where(maske[:, :, None], _gok_gradyani_dizi(h, w, gok),
                         ham.astype(np.float32))
        else:
            a = ham.astype(np.float32)
    else:
        a = ham.astype(np.float32)

    if yol is not None:
        y = np.asarray(yol, dtype=np.uint8)
        maske = ((ham[:, :, 0] == y[0]) & (ham[:, :, 1] == y[1])
                 & (ham[:, :, 2] == y[2]))
        if maske.any():
            a = np.where(maske[:, :, None], _yol_gradyani_dizi(h, w, yol), a)

    p = PARLAMA if parlama is None else parlama
    if p > 0:
        # Bloom tam cozunurlukte 1,1 sn suruyordu; 1/4 olcekte
        # bulaniklastirip geri buyutmek gorsel olarak ayni, 66 ms.
        kh, kw = h // 4, w // 4
        kucuk = np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
                           .resize((kw, kh), Image.BILINEAR)).astype(np.float32)
        isik = np.clip((kucuk.mean(axis=2) - PARLAMA_ESIK) / 73.0, 0.0, 1.0)
        bul = Image.fromarray((kucuk * isik[:, :, None]).astype(np.uint8)) \
            .filter(ImageFilter.GaussianBlur(5))
        a += np.asarray(bul.resize((w, h), Image.BILINEAR)).astype(np.float32) * p

    # renk derecesi + vinyet TEK GECISTE
    v = VINYET if vinyet is None else vinyet
    if SICAKLIK:
        l = (a[:, :, 0] + a[:, :, 1] + a[:, :, 2]) * (1.0 / 765.0)
        a[:, :, 0] += SICAKLIK * l
        a[:, :, 2] += SICAKLIK * (1.0 - l)
    if v > 0:
        a *= _vinyet_carpani(h, w, v)

    g = GRAIN if grain is None else grain
    if g > 0:
        a += _grain_karesi(h, w)[:, :, None] * g

    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ===========================================================================
# SAHNE YARDIMCILARI
# ===========================================================================
# Yukarisi son islem (kare uzerinde). Asagisi SAHNE kurulurken cagriliyor,
# yani geometri uretiyor.
#
# DOSYA BOYUTU - OLCULDU (ayni sahne, 3 sn, crf 20, 55 saniyeye oranlandi):
#
#     duz (doku yok, golge yok)              10,1 MB
#     + arac golgeleri                       10,3 MB   (+0,2)
#     + yol gradyani (son islem, kenarsiz)   10,0 MB   (-0,1)
#     + golge + yol gradyani                 10,7 MB   (+0,6)
#     asfalt_doku karo 1,3 oynama 0          12,8 MB   (+2,7)
#     asfalt_doku karo 1,3 oynama 1          17,1 MB   (+7,0)
#     asfalt_doku karo 2,6 oynama 2          18,1 MB   (+8,0)
#     asfalt_doku karo 1,3 oynama 3          20,6 MB  (+10,5)
#
# Yani "geometri sabit, bedava" DOGRU DEGIL. Bu cizicide anti-aliasing
# YOK: komsu karolar arasinda piksellik dikis kaliyor ve kamera salindigi
# icin o dikis her karede kayiyor. Kodlayicinin zamansal tahmini coküyor,
# tipki grain'de oldugu gibi. Oynama 0'da bile +2,7 MB - ve oynama 0'da
# karolar zaten GORUNMUYOR, yani o 2,7 MB hicbir sey satin almiyor.
#
# (Ilk "yol gradyani 9,8 MB" olcumu GECERSIZDI: maskeye palet rengini
# vermistim, ekranda cizilen rengi degil, ve maske 693 bin piksel yerine
# 21 piksel tutuyordu - yani olculen sey hicbir sey yapmayan bir gecisti.
# yol_rengi() tam o hatayi engellemek icin var.)
#
# OLCUM YENILENDI (21.12, ders 37 motor-freni, ayni yontem: 6 sn ornek,
# crf 20, 55 saniyeye oranlandi):
#
#     duz zemin                               9,1 MB
#     karolu zemin + banket + asinmis cizgi   9,2 MB   (+0,0)
#     + bulut + ufuk silueti                  9,2 MB   (+0,1)
#
# Yani yukaridaki +7/+10,5 MB SAHNEYE BAGLIYMIS, dokuya degil. Sebep
# zaten yukarida yaziyor ama sonuc yanlis genellestirilmisti: maliyet
# "karo dikisi"nden degil, dikisin HER KAREDE KAYMASINDAN geliyor. Iki
# sebebi vardi ve ikisi de kaldirilabilirmis:
#   1. kamera salinimi -> sabit kamerali sahnede yok
#   2. _dok'un modul duzeyinde sirayla tuketilmesi: sahne her karede
#      bastan kuruluyor ama ureteci sifirlanmiyor, yani ayni karo her
#      karede BASKA ton aliyordu. sahne3b._ton() bunu karo indisinden
#      turetiyor - ayni karo, her karede ayni ton.
#
# Dolayisiyla asagidaki "KULLANMA" SABIT KAMERALI SAHNELER ICIN
# GECERSIZ. Salinan kamerali bir sahnede olcum yeniden yapilmali.
#
# Asfalt tonunun SON ISLEMDE yapilmasi yine de duruyor (ucuz ve kenarsiz);
# karolu doku onun yerine degil, USTUNE geliyor.
#
# Bu yuzden asfalt tonu artik geometride degil, SON ISLEMDE yapiliyor
# (son_islem'in yol parametresi): tek bir duz yuzeyin rengi dikey
# gradyanla degistiriliyor, hic kenar uretilmiyor, maliyeti eksi.
#
# Kutuphane dosyalari git'te duruyor; 55 ders x 20 MB = 1,1 GB olurdu.
#
# Bu yardimcilar YENI sahnelerde kullanilmak uzere. Onaylanmis dersler
# kozmetik degisiklik icin yeniden render EDILMIYOR (no-backfill).
#
# DUZELTME (bir onceki commit'in mesajinda yanlis yazdim): kutuphanedeki
# HICBIR derste sinema katmani YOK. 34'u "gok gradyanli ama yol
# gradyansiz" diye yazmistim; kanit tersini soyluyor:
#   sinema.py olusturma  2026-12-16 10:02:21
#   ders 34 v2 render    2026-12-16 07:27:47   (2,5 saat ONCE)
#   kutuphanedeki 34'un ust bandinda tek renk %76,5 -> gradyan yok
# Yanilmamin sebebi: ilk bakista gokyuzu bandini y20-80 ile y260-320
# arasinda olctum, o bantlara agac ve ufuk da giriyor; olctugum sey
# gradyan degil sahne iceriginin farkiydi. Kapali/acik ayrimini
# yalnizca GOK RENGINE TAM ESIT piksellerden olcmek gerekiyor -
# sinema_olc.py zaten oyle yapiyor, ben elle bakarken atladim.
#
# Sonuc: kuyruktaki 24-34 eski gorunumde yayinlanacak, sinema katmani
# ilk kez ders 35'te gorunecek (~28 Aralik). Dikiste uslup kirilmasi
# olacak; kuyrugu yeniden render etmek 11 ders demek, onerilmiyor.

import random as _random

_dok = _random.Random(34)


def asfalt_doku(s, z0, z1, renk, yari_en=4.2, karo=1.3, oynama=3, katman=1):
    """Yolu kucuk karolara bolup her karoya hafif farkli ton verir.

    Tek buyuk duz yuzey asfalti plastik gibi gosteriyordu. Karolar
    perspektifte dogru kuculuyor, yani doku uzakta sikisiyor - gercek
    asfaltin yaptigi sey.

    OYNAMA 7 ILE DENENDI: karolar kirli yama gibi okundu, yol lekeli
    gorundu. 3'te doku var ama yama yok.

    KULLANMA. Yukaridaki olcum tablosuna bak: en ucuz ayarinda bile
    (oynama 0, karolar gorunmezken) 55 saniyeye +2,7 MB, gorulebilir
    ayarinda +7 ila +10,5 MB ekliyor. Sebep karo sayisi degil, karolar
    arasindaki dikisin her karede kaymasi. Asfalt tonu icin bunun yerine
    son_islem(..., yol=asfalt) kullan.

    Burada duruyor cunku olcumu belgeliyor ve tek karelik bir gorsel
    icin (kapak resmi gibi, zamansal maliyet yokken) hala ise yarar.
    """
    z = z0
    while z > z1:
        z2 = z - karo
        x = -yari_en
        while x < yari_en:
            x2 = min(yari_en, x + karo)
            j = _dok.randint(-oynama, oynama)
            c = tuple(max(0, min(255, k + j)) for k in renk)
            s.yuzey([[x, 0.01, z2], [x2, 0.01, z2], [x2, 0.01, z],
                     [x, 0.01, z]], c, katman=katman)
            x = x2
        z = z2


def cizgi_asinmasi(renk, en_az=-30, en_cok=6):
    """Serit cizgisi rengine asinma katar. Her kesige ayri cagir."""
    j = _dok.randint(en_az, en_cok)
    return tuple(max(0, min(255, k + j)) for k in renk)


def arac_golgesi(s, x, z, gen, boy, zemin, koyu=0.72, basamak=3, aci=0.0):
    """Aracin zemine dusen golgesi.

    Bu cizicide golge haritasi YOK. Ilk deneme duz siyah dikdortgendi ve
    yolda DELIK gibi duruyordu. Golge artik zemin renginden turetiliyor
    (siyah degil, asfaltin koyusu) ve ic ice bir kac basamakla
    yumusatiliyor: disi acik, ici koyu.

    Gercek bir izdusum degil; "yere basiyor" hissini vermek icin yeterli.
    Motosiklet icin sahne3b.golge() kullanilsin - o isik yonunden
    hesapliyor ve elips cikariyor.
    """
    import math as _m
    kx, kz = 0.30, 0.22
    c_, s_ = _m.cos(aci), _m.sin(aci)
    for i in range(basamak):
        p = 1.0 - i / float(basamak)
        g, b = gen * (0.80 + 0.30 * p), boy * (0.80 + 0.30 * p)
        c = tuple(int(v * (koyu + (1 - koyu) * (1 - p) * 0.5)) for v in zemin)
        kose = []
        for dx, dz in ((-g / 2, -b / 2), (g / 2, -b / 2),
                       (g / 2, b / 2), (-g / 2, b / 2)):
            rx = dx * c_ - dz * s_
            rz = dx * s_ + dz * c_
            kose.append([x + rx + kx, 0.015 + i * 0.001, z + rz + kz])
        s.yuzey(kose, c, katman=2)
