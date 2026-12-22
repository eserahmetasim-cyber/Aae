# -*- coding: utf-8 -*-
"""Panel tasma + ust uste binme taramasi - BUTUN DERSLER icin tek arac.

    python3 scripts/olcum/tasma.py content/dersler/36-banket.yml
    python3 scripts/olcum/tasma.py 36

NEDEN TEK DOSYA: bu tarama ders 31'den beri her ders icin tasma<N>.py diye
kopyalaniyordu. Yedi kopya, aralarinda yalnizca sahne adi, faz cizelgesi ve
dosya adi farkli. Kopyalama bir kez isirdi: ders 37'nin dosyasinda sed'den
BNK_FAZ kalmisti (ders 36'nin degiskeni) ve assert patlayinca farkedildi.
Assert olmasa tarama "0 bayrak" diyecekti - hic olcmeden.

KOPYALAMANIN IKINCI BEDELI, bugun olculdu: tasma35/36/37 cubuk yakalamak
icin s3._bek_cubuk'u sarmaliyordu, cunku o satir ders 34'ten sed ile
gelmisti. Oysa kare_anilik3b, kare_banket3b ve kare_basinc3b o fonksiyonu
HIC CAGIRMIYOR - dikdortgenlerini dogrudan d.rounded_rectangle ile
ciziyorlar. Yani ucunde de "yazi cubugun altinda" kontrolu sifir cubukla
kosmus, "0 bayrak" demis ve SINAMA bolumu de "yakaliyor" demis - cunku
sinama sahte cubuk besliyor. Kontrol fonksiyonu calisiyordu; yakalama
calismiyordu. Olculen: ders 37'de 1300 yazi, 0 cubuk.

BU YUZDEN UC SEY DEGISTI:
  1. Dikdortgenler ImageDraw SINIFI uzerinden yakalaniyor (rectangle ve
     rounded_rectangle), adi bilinen yardimci fonksiyonlar uzerinden
     degil. Sahne hangi yolla cizerse cizsin yakalanir.
  2. Faz cizelgesi dersin YAML'indaki sahne_fazlari alanindan okunuyor,
     dosyaya elle yazilmiyor. Render de ayni alani kullaniyor, yani arac
     ile yayinlanan kare artik tanim geregi ayni fazlari gosteriyor.
  3. GIRDISI BOS OLAN KONTROL "0 BAYRAK" DEMIYOR, "OLCMEDI" DIYOR ve
     betik 2 ile cikiyor. Sifir sonuc ancak kontrol gercekten olcuyorsa
     bir sey ifade eder; olcmeyen kontrol temiz rapor vermemeli.

Dort kontrol:
  1. yazi panelin sag ic kenarini (990) asiyor mu
  2. yazi panelin ALT kenarini (846) asiyor mu
  3. yazi yaziya biniyor mu (kutu kesisimi)
  4. yazi bir dikdortgenin soluna tasiyor mu (kutu kesisimi)
Dordunun de bilinen bir hatayi yakaladigi her kosuda SINANIYOR.

Cikis kodu: 0 temiz · 1 bayrak var · 2 bir kontrol hic olcmedi / kurulum bozuk
"""
import sys, os, re, ast, glob, io

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(KOK, "scripts"))
import yaml
import sahne_uret as s2
import sahne3b as s3
from PIL import Image, ImageDraw

SAG = 990                  # panel ic sag kenari: px=62, pw=956, ic=90, genis=900
G = 1080                   # kare genisligi (panel DISI yazi buna gore olculuyor)
PANEL_ALT = 462 + 384      # panel alt kenari
ORN = 100
IC_PAY_X, IC_PAY_Y = 2.0, 6.0


def ders_yolu(arg):
    """Ders numarasi ya da YAML yolu kabul eder; raftakileri de bulur."""
    if os.path.exists(arg):
        return arg
    if re.fullmatch(r"\d{1,2}", arg):
        for kalip in ("content/dersler/%02d-*.yml", "content/rafta/%02d-*.yml"):
            bulunan = sorted(glob.glob(os.path.join(KOK, kalip % int(arg))))
            if bulunan:
                return bulunan[0]
    raise SystemExit("ders bulunamadi: %r" % arg)


def sahne_oneki(sahne):
    """Sahnenin faz cizelgesini kuran <onek>_faz_ayarla'nin onekini bulur.

    ast ile, grep ile degil: modul duzeyindeki XXX_FAZ tanimlari iki kare
    fonksiyonunun ARASINDA duruyor, yani duz regex fonksiyon govdesini bir
    sonraki tanima kadar yutup oneki bir ders KAYDIRIYOR (olculdu: basinc
    icin KAM, tutus icin BAS veriyordu). ast govde sinirini kesin verir.

    ONEK IKI ADIMDA BULUNUYOR, cunku kare fonksiyonunun cagirdigi evre
    fonksiyonunun oneki ile ayarlayicinin oneki HER ZAMAN AYNI DEGIL:
    ders 30'da evre "tep_evre", ayarlayici "tepki_faz_ayarla". Once
    <evre_onek>_faz_ayarla deneniyor; yoksa evre fonksiyonunun okudugu
    <AD>_FAZ global'inden <ad>_faz_ayarla cikariliyor. Tek adimda
    birakilsaydi ders 30 sessizce tek fazda taranip "0 bayrak" derdi -
    ders 39'da yakalanan arizanin aynisi.

    Hicbiri tutmazsa None doner: sahnenin kurulabilir bir faz cizelgesi
    yoktur (yayinlanmis bazi eski derslerde durum bu). Cagiran, YAML faz
    veriyorsa bunu hata saymali.
    """
    kaynak = io.open(os.path.join(KOK, "scripts", "sahne3b.py"),
                     encoding="utf-8").read()
    satirlar = kaynak.splitlines()
    agac = ast.parse(kaynak)
    govdeler, ayarlayicilar = {}, set()
    for d in agac.body:
        if not isinstance(d, ast.FunctionDef):
            continue
        govdeler[d.name] = "\n".join(satirlar[d.lineno - 1:d.end_lineno])
        if d.name.endswith("_faz_ayarla"):
            ayarlayicilar.add(d.name[:-len("_faz_ayarla")])
    hedef = "kare_%s3b" % sahne
    if hedef not in govdeler:
        raise SystemExit("sahne fonksiyonu yok: %s" % hedef)
    # {2,5}: ders 39'un oneki "ot" idi ve {3,4} onu GORMEDI.
    onekler = sorted(set(re.findall(r"\b([a-z]{2,5})_evre\(", govdeler[hedef])))
    if not onekler:
        return None
    onek = onekler[0]
    if onek in ayarlayicilar:
        return onek
    for ad in sorted(set(re.findall(r"\b([A-Z][A-Z0-9_]*)_FAZ\b",
                                   govdeler.get("%s_evre" % onek, "")))):
        if ad.lower() in ayarlayicilar:
            return ad.lower()
    return None


def kur(yol):
    """Dersi okur, sahneyi gunduz paletinde ve dogru fazlarla hazirlar."""
    ders = yaml.safe_load(io.open(yol, encoding="utf-8"))
    sahne = ders.get("sahne")
    fazlar = (ders.get("sahne_fazlari") or "").strip()
    if not sahne:
        raise SystemExit("%s: 'sahne' alani yok" % yol)
    kare = getattr(s3, "kare_%s3b" % sahne, None)
    if kare is None:
        raise SystemExit("sahne3b'de kare_%s3b yok" % sahne)

    # GUNDUZ ZORUNLU: modul varsayilani False, gunduzu yalniz CLI kuruyor.
    # Bunu yazmayan olcum GECE paletinde kosar, yani yayinlanan kareyi
    # degil baskasini olcer. (Ders 31'de dusurulmustu, 32'de yakalandi.)
    s3.GUNDUZ = True

    onek = sahne_oneki(sahne)
    kurulan = None
    if fazlar:
        # YAML FAZ VERIYORSA KURULMASI SART. Onceden bu blok "onek varsa"
        # diye kosulluydu; onek bulunamayinca sessizce atlaniyor ve
        # tarama butun ornekleri AYNI fazda cizip "0 bayrak" diyordu.
        # Olcmeyen kontrol temiz rapor vermemeli - dosyanin kendi kurali.
        if not onek:
            raise SystemExit(
                "%s sahnesinin kurulabilir faz cizelgesi yok (ne <onek>_"
                "faz_ayarla ne de evre fonksiyonunda <AD>_FAZ): YAML %d faz "
                "veriyor ama kurulamaz, tarama anlamsiz olurdu"
                % (sahne, len([q for q in fazlar.split(",") if q.strip()])))
        ayarla = getattr(s3, "%s_faz_ayarla" % onek, None)
        if ayarla is None:
            raise SystemExit("%s_faz_ayarla yok: faz cizelgesi kurulamiyor"
                             % onek)
        if True:
            ayarla(fazlar)
            kurulan = getattr(s3, "%s_FAZ" % onek.upper(), None)
            # FAZ CIZELGESI SART: kare fonksiyonu fazi modul durumundan
            # okuyor. Kurulmazsa butun ornekler ayni fazi cizer ve tarama
            # "0 bayrak" der - altinin besi hic olculmemis olur.
            bekl = len([p for p in fazlar.split(",") if p.strip()])
            if kurulan is None or len(kurulan) != bekl:
                raise SystemExit(
                    "faz listesi kurulmadi: %s_FAZ=%r (YAML'da %d faz var)"
                    % (onek.upper(), kurulan, bekl))
    return ders, sahne, kare, fazlar, onek, kurulan


# --- yakalama -------------------------------------------------------------
yazilar, kutular = [], []
KARE = [0]
asil_yazi = s2.yazi
asil_rect = ImageDraw.ImageDraw.rectangle
asil_yuvarlak = ImageDraw.ImageDraw.rounded_rectangle
olcer = ImageDraw.Draw(Image.new("RGB", (1080, 1920)))


def yazi_sarmal(d, xy, metin, punto, renk, ortala=False, golge=True):
    # 's2.fontu' diye bir fonksiyon YOK, dogru ad 's2.font'. Ders 31'de
    # fontu yazmistim: her cagri AttributeError veriyor, except yutuyor,
    # tarama hicbir sey olcmeden "0 bayrak" diyordu.
    fo = s2.font(punto)
    kutu = olcer.textbbox((0, 0), str(metin), font=fo)
    w = kutu[2]
    x0 = xy[0] - w / 2 if ortala else xy[0]
    yazilar.append((x0, x0 + w, xy[1] + kutu[1], xy[1] + kutu[3],
                    str(metin), punto, KARE[0]))
    return asil_yazi(d, xy, metin, punto, renk, ortala, golge)


def _kutu_kaydet(xy):
    """PIL dikdortgen argumanini ((x0,y0),(x1,y1)) ya da (x0,y0,x1,y1) alir."""
    try:
        if len(xy) == 2:
            (x0, y0), (x1, y1) = xy
        else:
            x0, y0, x1, y1 = xy
    except Exception:
        return
    kutular.append((min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), KARE[0]))


def rect_sarmal(self, xy, *a, **k):
    _kutu_kaydet(xy)
    return asil_rect(self, xy, *a, **k)


def yuvarlak_sarmal(self, xy, *a, **k):
    _kutu_kaydet(xy)
    return asil_yuvarlak(self, xy, *a, **k)


# --- kontroller -----------------------------------------------------------
def binen_yazilar(kay):
    g = {}
    for x0, x1, y0, y1, m, p, kare in kay:
        g.setdefault(kare, []).append((x0, x1, y0, y1, m))
    out = []
    for _kare, liste in g.items():
        for i in range(len(liste)):
            for j in range(i + 1, len(liste)):
                ax0, ax1, ay0, ay1, am = liste[i]
                bx0, bx1, by0, by1, bm = liste[j]
                ox = min(ax1, bx1) - max(ax0, bx0)
                oy = min(ay1, by1) - max(ay0, by0)
                if ox > IC_PAY_X and oy > IC_PAY_Y:
                    out.append((am, bm, ox, oy))
    return out


def yazi_kutu(kay_y, kay_k):
    gk = {}
    for x0, x1, y0, y1, kare in kay_k:
        gk.setdefault(kare, []).append((x0, x1, y0, y1))
    out = []
    for x0, x1, y0, y1, m, p, kare in kay_y:
        for cx0, cx1, cy0, cy1 in gk.get(kare, ()):
            ox = min(x1, cx1) - max(x0, cx0)
            oy = min(y1, cy1) - max(y0, cy0)
            # Kutunun ICINDEKI yazi kasitli (deger kutunun uzerinde yaziyor);
            # o yuzden yalniz yazinin SOLU kutunun soluna tasiyorsa bayrak.
            if ox > IC_PAY_X and oy > IC_PAY_Y and x0 < cx0 - IC_PAY_X:
                out.append((m, ox, oy, x0, cx0))
    return out


def sag_tasan(kay, paneller=None):
    """Panel ICINDEKI yazi panelin ic sag kenarini (990) gecmis mi.

    ESKI HALI PANELI SORMUYORDU: x0 >= 62 olan her yaziyi 990'a karsi
    olcuyordu. Ders 37'de teker etiketleri panelin 270 px ALTINA,
    ekranin sag kenarina tasinince kontrol onlari bayrakladi - oysa
    990 "panelin ic kenari" demek, panelin disindaki bir etiket icin
    hicbir anlami yok. Ekran kenarina gore olculmeleri gerekiyordu.
    Yani bayrak gercek degildi; kural dogru yere uygulanmiyordu.

    Kontrol gevsetilmedi, IKIYE AYRILDI: panel disi yazi artik
    ekran_tasan() ile olculuyor.
    """
    out = []
    for k in kay:
        if k[0] < 62:
            continue
        if paneller is not None:
            p = paneller.get(k[6])
            # panel disindaysa bu kuralin konusu degil
            if p is None or not (p[0] <= k[2] < p[1]):
                continue
        if k[1] > SAG:
            out.append(k)
    return out


def ekran_tasan(kay, paneller=None, pay=16):
    """Panel DISINDAKI yazi ekran kenarina cok yaklasmis mi.

    Panel disinda 990 gecerli degil ama kenar payi gecerli: kare 1080 px
    ve etiketin kirpilmamasi gerekiyor. Pay 16 px.
    """
    out = []
    for k in kay:
        if paneller is not None:
            p = paneller.get(k[6])
            if p is not None and p[0] <= k[2] < p[1]:
                continue          # panel ici: sag_tasan'in isi
        if k[0] < pay or k[1] > G - pay:
            out.append(k)
    return out


def panel_bul(kay_k):
    """Her kare icin panel dikdortgenini SAHNEDEN bulur: {kare: (ust, alt)}.

    PANEL_ALT eskiden 462+384=846 diye SABIT yaziliydi. Ders 37 (motor
    freni) bunu ortaya cikardi: o sahnenin paneli py=450, ph=356, yani
    806'da bitiyor. Panelin dibine tasan son satir 800 civarindaydi -
    846'nin altinda, yani kontrol onu GORMEDI ve "0 bayrak" dedi. Kareye
    bakinca tasma gozle goruluyordu. Ders 37-basinc da ayni geometriyi
    kullaniyor (450/356), yani o ders de yanlis cizgiye karsi olculmustu.

    Dogrusu: panel her karede zaten ciziliyor ve biz artik butun
    dikdortgenleri yakaliyoruz. Panel, ev standardina gore x0~62 ve
    x1~G-62=1018 olan, 200 pikselden yuksek dikdortgen. Onu bulup KENDI
    alt kenarini olcuyoruz; sabit sayiya guvenmiyoruz.
    """
    out = {}
    for x0, x1, y0, y1, kare in kay_k:
        if 55 <= x0 <= 70 and 1008 <= x1 <= 1028 and (y1 - y0) > 200:
            onceki = out.get(kare)
            # Birden fazla aday varsa EN BUYUGUNU al.
            if onceki is None or (y1 - y0) > (onceki[1] - onceki[0]):
                out[kare] = (y0, y1)
    return out


def alt_tasan(kay, paneller):
    """Panel ICINDE baslayip panelin ALTINA tasan yazi.

    Eski olcut "470 < y1 <= 1000" idi, yani yalnizca yazinin BITTIGI yere
    bakiyordu. Ders 32'ye ilk kez uygulandiginda iki bayrak verdi: "ARABA
    1,8 m" ve "SEN 0,8 m", y0=948,4 · y1=969,4. Panel 462-846 arasinda,
    yani bu iki yazi panelin 100 px ALTINDA basliyor - yolun uzerine
    cizilen sahne etiketleri, panel icerigi degil. Yanlis alarmdi.
    (Eski tasma32.py bu kontrolu hic tasimadigi icin gorulmemisti;
    kontrol ders 33'te eklenmis, geriye uygulanmamisti.)

    Dogru olcut: yazi O KARENIN panelinin icinde BASLAYACAK ve ayni
    panelin altinda BITECEK. Panel sinirlari artik sahneden okunuyor
    (panel_bul), sabit degil.
    """
    out = []
    for k in kay:
        p = paneller.get(k[6])
        if p is None:
            continue
        ust, alt = p
        if ust <= k[2] < alt and k[3] > alt and k[0] >= 62:
            out.append(k)
    return out


# --- rapor ----------------------------------------------------------------
DURUM = {"bayrak": 0, "olcmedi": 0}


def bolum(baslik, bayraklar, girdi_sayisi, yaz):
    """Bir kontrolu raporlar. GIRDISI BOS OLAN 'OLCMEDI' der, '0 bayrak' demez."""
    print("== %s ==" % baslik)
    if girdi_sayisi == 0:
        print("  OLCMEDI: girdi kumesi bos, bu kontrol hic kosmadi.")
        DURUM["olcmedi"] += 1
        return
    if not bayraklar:
        print("  TOPLAM BAYRAK: 0  (%d girdi uzerinde)" % girdi_sayisi)
        return
    yaz(bayraklar)
    DURUM["bayrak"] += len(bayraklar)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__.strip().splitlines()[2].strip())
    yol = ders_yolu(sys.argv[1])
    ders, sahne, kare, fazlar, onek, kurulan = kur(yol)

    print("== DERS %s · sahne=%s · onek=%s ==" % (
        ders.get("ders_no"), sahne, onek))
    print("   YAML: %s" % os.path.relpath(yol, KOK))
    print("   fazlar (YAML'dan): %s" % (fazlar or "(yok)"))
    print("   kurulan faz sayisi: %s" % (len(kurulan) if kurulan else "-"))

    s2.yazi = yazi_sarmal
    ImageDraw.ImageDraw.rectangle = rect_sarmal
    ImageDraw.ImageDraw.rounded_rectangle = yuvarlak_sarmal
    try:
        for i in range(ORN):
            KARE[0] = i
            kare(1.0 + i * 0.54)
    finally:
        s2.yazi = asil_yazi
        ImageDraw.ImageDraw.rectangle = asil_rect
        ImageDraw.ImageDraw.rounded_rectangle = asil_yuvarlak

    print("== YAKALAMA (%d zaman ornegi) ==" % ORN)
    print("   yazi: %d · dikdortgen: %d" % (len(yazilar), len(kutular)))

    def yaz_sag(bayraklar):
        gor = {}
        for x0, x1, y0, y1, m, p, kare in bayraklar:
            gor.setdefault(m[:52], (x1, p))
        for m, (x1, p) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
            print("  %4.0f px (tasma %+.0f) · %2dpt · %s" % (x1, x1 - SAG, p, m))
        print("  TOPLAM BAYRAK:", len(bayraklar), "·", len(gor), "ayri metin")

    def yaz_alt(bayraklar):
        gor = {}
        for x0, x1, y0, y1, m, p, kare in bayraklar:
            alt = paneller.get(kare, (0, 0))[1]
            gor.setdefault(m[:50], (y1, p, alt))
        for m, (y1, p, alt) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
            print("  %4.0f px (panel alti %.0f · tasma %+.0f) · %2dpt · %s"
                  % (y1, alt, y1 - alt, p, m))
        print("  TOPLAM BAYRAK:", len(bayraklar), "·", len(gor), "ayri metin")

    def yaz_binen(bayraklar):
        gor = {}
        for a, b, ox, oy in bayraklar:
            gor[(a[:34], b[:34])] = (ox, oy)
        for (a, b), (ox, oy) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
            print("  %.0fx%.0f px · %r + %r" % (ox, oy, a, b))
        print("  TOPLAM BAYRAK:", len(bayraklar), "·", len(gor), "ayri cift")

    def yaz_kutu(bayraklar):
        gor = {}
        for m, ox, oy, x0, cx0 in bayraklar:
            gor[m[:46]] = (ox, x0, cx0)
        for m, (ox, x0, cx0) in sorted(gor.items(), key=lambda kv: -kv[1][0]):
            print("  %.0f px · yazi x0=%.0f, kutu x0=%.0f · %s" % (ox, x0, cx0, m))
        print("  TOPLAM BAYRAK:", len(bayraklar), "·", len(gor), "ayri metin")

    paneller = panel_bul(kutular)
    alt_bayrak = alt_tasan(yazilar, paneller)
    if paneller:
        # ILK SURUM TEK PANEL YAZIYORDU (sorted(...)[0]). Ders 37'de panel
        # yuksekligi faza gore degisiyor; arac uc ayri panele karsi olcup
        # ekrana bir tanesini yaziyordu. Olcum dogruydu, RAPOR yaniltiyordu.
        # Simdi hepsi, kac karede gorulduguyle birlikte yaziliyor.
        sayim = {}
        for pnl in paneller.values():
            sayim[pnl] = sayim.get(pnl, 0) + 1
        print("   panel (sahneden okundu), %d ayri yukseklik:" % len(sayim))
        for (ust, alt), adet in sorted(sayim.items()):
            print("     y %4.0f - %4.0f  (%3.0f px) · %d karede" %
                  (ust, alt, alt - ust, adet))
    # Iki kontrol: panel ICI 990'a, panel DISI ekran kenarina gore.
    # (Daha once tek kontrol vardi ve panel disi etiketleri 990'a karsi
    # olcuyordu - ders 37'de gercek olmayan 100 bayrak uretti.)
    p_ici = sag_tasan(yazilar, paneller)
    p_disi = ekran_tasan(yazilar, paneller)
    n_ici = sum(1 for k in yazilar
                if k[0] >= 62 and paneller.get(k[6])
                and paneller[k[6]][0] <= k[2] < paneller[k[6]][1])
    bolum("PANEL SAG IC KENARI (%d)" % SAG, p_ici, n_ici, yaz_sag)
    bolum("EKRAN KENARI (panel disi yazi, pay 16)", p_disi,
          len(yazilar) - n_ici, yaz_sag)
    # Girdi sayisi: panel BULUNAMADIYSA kontrol hic kosmamistir, 0 ver.
    bolum("PANEL ALT KENARI (sahneden)", alt_bayrak,
          len(yazilar) if paneller else 0, yaz_alt)
    bolum("YAZI USTUNE YAZI", binen_yazilar(yazilar), len(yazilar), yaz_binen)
    bolum("YAZI DIKDORTGENIN SOLUNDA", yazi_kutu(yazilar, kutular),
          min(len(yazilar), len(kutular)), yaz_kutu)

    # --- SINAMA: dort kontrolun de yakaladigini kanitla -------------------
    # "0 bayrak" ancak kontrol gercekten olcuyorsa bir sey ifade eder.
    # Ders 31 ve 32'de iki kez, kuyruk saymada bir kez daha, sifir sonuc
    # sifir sorun degil SIFIR OLCUM demekti. Dikkat: bu bolum SAHTE veri
    # besliyor, yani kontrol FONKSIYONUNUN calistigini kanitliyor -
    # yakalamanin calistigini DEGIL. Onu yukaridaki YAKALAMA satiri ve
    # OLCMEDI kurali gosteriyor.
    print("== SINAMA (sahte veriyle, kontrol fonksiyonlari) ==")
    s_yazi = [(90.0, 341.0, 540.0, 627.0, "SAHTE-BUYUK", 76, 0),
              (330.0, 586.0, 564.0, 606.0, "SAHTE-KUCUK", 36, 0),
              (90.0, 400.0, 800.0, 830.0, "SAHTE-UZAK", 26, 0),
              (900.0, 1040.0, 900.0, 930.0, "SAHTE-TASAN", 26, 0)]
    s_kutu = [(380.0, 700.0, 795.0, 827.0, 0)]
    # Alt kenar sinamasi IKI ornekli: biri yakalanmali (panel icinde
    # baslayip altina tasan), biri YAKALANMAMALI (panelin altinda
    # baslayan sahne etiketi - ders 32'nin yanlis alarmi). Tek ornekli
    # sinama daraltmanin dogru yerden daralttigini gostermiyordu.
    s_alt_yakala = [(90.0, 400.0, 820.0, 860.0, "SAHTE-ALT-TASAN", 24, 0)]
    s_alt_gecme = [(90.0, 400.0, 948.0, 969.0, "SAHTE-SAHNE-ETIKETI", 24, 0)]
    # Sinama paneli: ev standardi 462-846, sahte kareye (0) baglandi.
    s_panel = {0: (462.0, 846.0)}
    # Sag kenar sinamasi da IKI ornekli oldu: panel ICINDE 990'i gecen
    # yakalanmali, panel DISINDA ayni x'te duran (ders 37'nin teker
    # etiketi) YAKALANMAMALI. Tek ornekli sinama, kontrolun paneli
    # sordugunu gostermiyordu - nitekim sormuyordu.
    s_sag_yakala = [(900.0, 1040.0, 500.0, 530.0, "SAHTE-PANEL-ICI", 26, 0)]
    s_sag_gecme = [(900.0, 1040.0, 1100.0, 1130.0, "SAHTE-PANEL-DISI", 26, 0)]
    # ... ama panel disi yazi EKRAN kenarindan tasarsa yakalanmali
    s_ekran_yakala = [(960.0, 1072.0, 1100.0, 1130.0, "SAHTE-KENAR", 26, 0)]
    k = [len(sag_tasan(s_sag_yakala, s_panel)),
         len(alt_tasan(s_alt_yakala, s_panel)),
         len(binen_yazilar(s_yazi)),
         len(yazi_kutu(s_yazi, s_kutu)),
         len(ekran_tasan(s_ekran_yakala, s_panel))]
    yanlis_alarm = (len(alt_tasan(s_alt_gecme, s_panel))
                    + len(sag_tasan(s_sag_gecme, s_panel))
                    + len(ekran_tasan(s_sag_gecme, s_panel)))
    adlar = ["sag kenar", "alt kenar", "yazi-yazi", "yazi-dikdortgen",
             "ekran kenari"]
    dusen = 0
    for ad, n in zip(adlar, k):
        print("  %-18s: %s" % (ad, "yakaliyor" if n == 1 else "DUSTU (%d)" % n))
        if n != 1:
            dusen += 1
    print("  %-18s: %s" % ("yanlis alarm vermiyor mu (3 ornek)",
                           "temiz" if yanlis_alarm == 0
                           else "YANLIS ALARM (%d)" % yanlis_alarm))
    if yanlis_alarm:
        dusen += 1

    print("== SONUC ==")
    print("  bayrak: %d · olcmeyen kontrol: %d · sinamada dusen: %d"
          % (DURUM["bayrak"], DURUM["olcmedi"], dusen))
    if DURUM["olcmedi"] or dusen:
        return 2
    return 1 if DURUM["bayrak"] else 0


if __name__ == "__main__":
    sys.exit(main())
