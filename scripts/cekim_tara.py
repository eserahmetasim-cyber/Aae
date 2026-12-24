# -*- coding: utf-8 -*-
"""Uzun bir kayitta KULLANILABILIR saniyeleri bulur.

NEDEN VAR: cekim_al.py dosyanin olculerine bakiyor - cozunurluk,
kare hizi, donme. Ama AAE bir SSD dolusu kayit verdiginde asil
soru su: bu 40 dakikanin HANGI 10 saniyesi ise yarar? Onu elle
izleyerek bulmak saatler surer.

NE OLCER (hepsi ucuz ve dogrulanabilir)
  parlaklik : cok karanlik ya da patlamis kareler ise yaramaz
  hareket   : ardisik kareler arasindaki fark. Durmus bir kayitla
              suren bir kaydi ayirir; ani sicramalar kesme ya da
              sarsinti demek
  keskinlik : Laplace varyansi. Bulanik ve titremis yerler duser

NE OLCMEZ: "bu karede motosiklet var mi". Bunu kimse sayiyla
soyleyemez. Betik ADAY pencereler siraliyor ve bir kontak sayfasi
(zaman damgali kucuk kareler tablosu) uretiyor; karar o sayfaya
BAKARAK veriliyor. Yani betik aramayi daraltiyor, yerine gecmiyor.

KULLANIM
  python3 scripts/cekim_tara.py KAYIT.mp4
  python3 scripts/cekim_tara.py KAYIT.mp4 --aralik 2 --sayfa cs.png
  python3 scripts/cekim_tara.py SSD_DIZINI/ --ozet
"""

import argparse
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

BURADA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURADA)

UZANTI = (".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".mts", ".3gp")
ORNEK_EN = 320          # olcum kareleri bu genislikte, hizli olsun
SAYFA_SUTUN = 6
SAYFA_EN_COK = 36

# Esikler. Hepsi 0-255 gri olcegi uzerinden; asagida sinaniyor.
KARANLIK, PATLAK = 42.0, 225.0
EN_AZ_KESKIN = 26.0     # Laplace varyansi
EN_AZ_HAREKET = 1.6     # ortalama mutlak fark
EN_COK_HAREKET = 34.0   # ustu sarsinti ya da kesme


def sure_olc(yol):
    c = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", yol], capture_output=True, text=True)
    try:
        return float(c.stdout.strip())
    except ValueError:
        return 0.0


def kareler_cek(yol, aralik, dizin):
    """Tek ffmpeg gecisinde kucuk ornek kareler."""
    c = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", yol,
         "-vf", "fps=1/%g,scale=%d:-2" % (aralik, ORNEK_EN),
         "-q:v", "4", os.path.join(dizin, "k%05d.jpg")],
        capture_output=True, text=True)
    if c.returncode != 0:
        return []
    return sorted(os.path.join(dizin, f) for f in os.listdir(dizin)
                  if f.endswith(".jpg"))


def laplace_var(g):
    """Keskinlik: Laplace suzgecinin varyansi. Bulanik kare dusuk verir."""
    ic = g[1:-1, 1:-1]
    lap = (g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
           - 4.0 * ic)
    return float(lap.var())


def olc(yollar):
    """Her ornek kare icin parlaklik, keskinlik, onceki kareden fark."""
    cik, onceki = [], None
    for y in yollar:
        g = np.asarray(Image.open(y).convert("L"), dtype=np.float64)
        fark = 0.0 if onceki is None else float(np.abs(g - onceki).mean())
        cik.append({"yol": y, "parlaklik": float(g.mean()),
                    "keskinlik": laplace_var(g), "hareket": fark})
        onceki = g
    return cik


def kullanilabilir(o):
    """Tek bir ornek kare kullanilabilir mi, degilse neden?"""
    if o["parlaklik"] < KARANLIK:
        return False, "karanlik"
    if o["parlaklik"] > PATLAK:
        return False, "patlak"
    if o["keskinlik"] < EN_AZ_KESKIN:
        return False, "bulanik"
    if o["hareket"] > EN_COK_HAREKET:
        return False, "sicrama"
    return True, ""


def pencereler(olcumler, aralik, en_az_sn):
    """Ardisik kullanilabilir karelerden aday pencereler."""
    ps, bas = [], None
    for i, o in enumerate(olcumler):
        ok, _ = kullanilabilir(o)
        if ok and bas is None:
            bas = i
        elif not ok and bas is not None:
            ps.append((bas, i - 1))
            bas = None
    if bas is not None:
        ps.append((bas, len(olcumler) - 1))
    cik = []
    for a, b in ps:
        sn0, sn1 = a * aralik, (b + 1) * aralik
        if sn1 - sn0 < en_az_sn:
            continue
        dilim = olcumler[a:b + 1]
        cik.append({
            "bas": sn0, "bit": sn1, "sure": sn1 - sn0,
            "hareket": float(np.mean([x["hareket"] for x in dilim])),
            "keskinlik": float(np.mean([x["keskinlik"] for x in dilim])),
            "parlaklik": float(np.mean([x["parlaklik"] for x in dilim])),
        })
    # Suren bir cekim duran bir cekimden iyidir; once hareket, sonra sure.
    cik.sort(key=lambda p: (p["hareket"] >= EN_AZ_HAREKET, p["sure"]),
             reverse=True)
    return cik


def kontak_sayfasi(olcumler, aralik, hedef):
    """Zaman damgali kucuk kareler tablosu. Karar buna BAKARAK verilir."""
    if not olcumler:
        return False
    adim = max(1, len(olcumler) // SAYFA_EN_COK + (
        1 if len(olcumler) % SAYFA_EN_COK else 0))
    sec = olcumler[::adim][:SAYFA_EN_COK]
    ilk = Image.open(sec[0]["yol"])
    tw, th = ilk.size
    sut = SAYFA_SUTUN
    sat = (len(sec) + sut - 1) // sut
    sayfa = Image.new("RGB", (sut * (tw + 6) + 6, sat * (th + 28) + 6),
                      (16, 18, 22))
    d = ImageDraw.Draw(sayfa)
    for i, o in enumerate(sec):
        x = 6 + (i % sut) * (tw + 6)
        y = 6 + (i // sut) * (th + 28)
        sayfa.paste(Image.open(o["yol"]), (x, y))
        sn = olcumler.index(o) * aralik
        ok, sebep = kullanilabilir(o)
        d.text((x + 3, y + th + 5),
               "%d:%02d%s" % (int(sn) // 60, int(sn) % 60,
                              "" if ok else "  " + sebep),
               fill=(150, 220, 160) if ok else (220, 140, 130))
    sayfa.save(hedef)
    return True


def _oz_sinama():
    """Olculer gercekten ayirt ediyor mu? Bilinen dort klip uretilip
    olculuyor. Esikler buradan geliyor, gozden degil."""
    gecici = tempfile.mkdtemp(prefix="aae_tara_sinama_")
    try:
        kaynaklar = {
            "iyi": "testsrc2=size=640x360:rate=10:duration=4",
            "karanlik": "color=c=0x0A0A0A:size=640x360:rate=10:duration=4",
            "patlak": "color=c=0xFAFAFA:size=640x360:rate=10:duration=4",
            "durgun": "color=c=0x6E8E5A:size=640x360:rate=10:duration=4",
        }
        sonuc = {}
        for ad, lavfi in kaynaklar.items():
            yol = os.path.join(gecici, ad + ".mp4")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                            "-i", lavfi, "-c:v", "libx264", "-preset",
                            "ultrafast", "-pix_fmt", "yuv420p", yol],
                           capture_output=True)
            dz = os.path.join(gecici, ad + "_k")
            os.makedirs(dz, exist_ok=True)
            o = olc(kareler_cek(yol, 1.0, dz))
            sonuc[ad] = o
        dusen = 0
        # iyi: kullanilabilir olmali
        if not all(kullanilabilir(x)[0] for x in sonuc["iyi"][1:]):
            print("  SINAMA DUSTU: 'iyi' klip kullanilamaz sayildi")
            dusen += 1
        # karanlik: hepsi karanlik diye dusmeli
        if any(kullanilabilir(x)[0] for x in sonuc["karanlik"]):
            print("  SINAMA DUSTU: karanlik klip gecti")
            dusen += 1
        if any(kullanilabilir(x)[0] for x in sonuc["patlak"]):
            print("  SINAMA DUSTU: patlak klip gecti")
            dusen += 1
        # durgun: duz renk -> keskinlik sifira yakin, bulanik diye dusmeli
        if any(kullanilabilir(x)[0] for x in sonuc["durgun"]):
            print("  SINAMA DUSTU: duz renk klip gecti")
            dusen += 1
        print("  oz sinama: 4 klip, %d dusen" % dusen)
        return dusen
    finally:
        import shutil
        shutil.rmtree(gecici, ignore_errors=True)


def tek_dosya(yol, aralik, en_az, sayfa_yolu, ozet):
    sure = sure_olc(yol)
    if sure <= 0:
        print("%-28s okunamadi" % os.path.basename(yol))
        return None
    gecici = tempfile.mkdtemp(prefix="aae_tara_")
    try:
        yollar = kareler_cek(yol, aralik, gecici)
        if not yollar:
            print("%-28s kare cikarilamadi" % os.path.basename(yol))
            return None
        olcumler = olc(yollar)
        ps = pencereler(olcumler, aralik, en_az)
        iyi = sum(1 for o in olcumler if kullanilabilir(o)[0])
        print("\n%s" % os.path.basename(yol))
        print("  %.0f sn · %d ornek (%g sn arayla) · %d'i kullanilabilir"
              % (sure, len(olcumler), aralik, iyi))
        if not ozet:
            if not ps:
                print("  aday pencere YOK (en az %g sn)" % en_az)
            for p in ps[:8]:
                print("  %d:%02d - %d:%02d  (%4.0f sn)  hareket %5.1f · "
                      "keskinlik %6.0f · parlaklik %3.0f%s"
                      % (int(p["bas"]) // 60, int(p["bas"]) % 60,
                         int(p["bit"]) // 60, int(p["bit"]) % 60,
                         p["sure"], p["hareket"], p["keskinlik"],
                         p["parlaklik"],
                         "" if p["hareket"] >= EN_AZ_HAREKET
                         else "   (durgun — sürüş değil)"))
            if sayfa_yolu and kontak_sayfasi(olcumler, aralik, sayfa_yolu):
                print("  kontak sayfasi: %s" % sayfa_yolu)
        return {"yol": yol, "sure": sure, "pencere": ps}
    finally:
        import shutil
        shutil.rmtree(gecici, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(
        description="Uzun kayitta kullanilabilir saniyeleri bulur.")
    ap.add_argument("yol")
    ap.add_argument("--aralik", type=float, default=2.0,
                    help="kac saniyede bir ornek kare (varsayilan 2)")
    ap.add_argument("--en-az", type=float, default=4.0,
                    help="aday pencere en az kac saniye (varsayilan 4)")
    ap.add_argument("--sayfa", help="kontak sayfasi PNG yolu")
    ap.add_argument("--ozet", action="store_true",
                    help="dizin tararken yalniz ozet yaz")
    a = ap.parse_args()

    if _oz_sinama():
        return 3

    if os.path.isdir(a.yol):
        dosyalar = sorted(os.path.join(a.yol, f) for f in os.listdir(a.yol)
                          if f.lower().endswith(UZANTI))
        if not dosyalar:
            print("\n%s icinde video yok." % a.yol)
            return 1
        print("\n%d dosya taraniyor...\n" % len(dosyalar))
        toplam = 0.0
        for y in dosyalar:
            s = tek_dosya(y, a.aralik, a.en_az, None, a.ozet)
            if s:
                toplam += sum(p["sure"] for p in s["pencere"]
                              if p["hareket"] >= EN_AZ_HAREKET)
        print("\nTOPLAM aday (hareketli) sure: %.0f sn" % toplam)
        print("Bir ders 10 sn istiyor -> yaklasik %d derse yeter."
              % int(toplam // 10))
        return 0

    if not os.path.isfile(a.yol):
        print("yol yok: %s" % a.yol)
        return 2
    tek_dosya(a.yol, a.aralik, a.en_az, a.sayfa, False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
