# -*- coding: utf-8 -*-
"""Gelen gercek cekimleri denetler ve kullanilabilir hale getirir.

NEDEN VAR: AAE kendi surus kaydini verecek. O dosya telefondan,
aksiyon kamerasindan ya da baska bir yerden gelebilir; cozunurlugu,
kare hizi, donme etiketi, kodegi ne olacagi belli degil. Kurgu
hatti (kurgu.py) bunlarin cogunu kendisi hallediyor ama bazilari
sessizce kotu sonuc veriyor - en onemlisi YATAY cekim: 9:16'ya
kirpilirken karenin yuzde 68'i gidiyor ve motosiklet kadrajin
disinda kalabiliyor. Bu betik dosyayi ACMADAN once soyluyor.

NE YAPAR
  denetle : her dosyanin olculerini ve kirpma kaybini yazar
  hazirla : 1080x1920 30 fps bir calisma kopyasi uretir

NE YAPMAZ: iceriye BAKMAZ. Hangi saniyede ne oldugunu bilemez,
kirpma noktasini secemez. "Bu klipte motosiklet var mi" sorusunun
cevabi bende yok; onu AAE soyler, ben kurgu.py'ye yazarim.
"""

import argparse
import json
import os
import subprocess
import sys

G, Y, FPS = 1080, 1920, 30
UZANTI = (".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".mts", ".3gp")


def probla(yol):
    """ffprobe cikisini sozluk olarak dondurur."""
    c = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_streams", "-show_format", yol],
        capture_output=True, text=True)
    if c.returncode != 0:
        return None
    try:
        return json.loads(c.stdout)
    except ValueError:
        return None


def donme(vs):
    """Donme etiketi (derece). Iki yerde saklanabiliyor."""
    for sd in vs.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                return abs(int(float(sd["rotation"]))) % 360
            except (TypeError, ValueError):
                pass
    try:
        return abs(int(float((vs.get("tags") or {}).get("rotate", 0)))) % 360
    except (TypeError, ValueError):
        return 0


def kesir(s, varsayilan=0.0):
    try:
        a, _, b = str(s).partition("/")
        return float(a) / float(b) if b else float(a)
    except (ValueError, ZeroDivisionError):
        return varsayilan


def incele(yol):
    """Bir dosyanin kullanilabilirligini olcer."""
    d = probla(yol)
    if not d:
        return {"yol": yol, "hata": "ffprobe okuyamadi (bozuk ya da video degil)"}
    vs = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"),
              None)
    if not vs:
        return {"yol": yol, "hata": "video izi yok"}
    asl = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"),
               None)
    w, h = int(vs.get("width") or 0), int(vs.get("height") or 0)
    don = donme(vs)
    # GOSTERILEN olcu: donme 90/270 ise en ve boy yer degistiriyor.
    ew, eh = (h, w) if don in (90, 270) else (w, h)
    sure = float((d.get("format") or {}).get("duration") or 0.0)
    fps = kesir(vs.get("r_frame_rate"), 0.0)

    kalan = 0.0
    if ew and eh:
        olcek = max(G / float(ew), Y / float(eh))
        kalan = (G / (ew * olcek)) * (Y / (eh * olcek))
    return {
        "yol": yol, "w": w, "h": h, "ew": ew, "eh": eh, "donme": don,
        "sure": sure, "fps": fps, "kodek": vs.get("codec_name"),
        "ses": (asl or {}).get("codec_name"),
        "kalan": kalan, "atilan": 1.0 - kalan,
        "dikey": eh > ew,
        "buyuk": min(ew, eh) >= 1080,
    }


def yargi(b):
    """Kullanilabilir mi, hangi sartla?"""
    if b.get("hata"):
        return "KULLANILAMAZ", [b["hata"]]
    notlar = []
    durum = "IYI"
    if b["sure"] < 4.5:
        notlar.append("yalnizca %.1f sn — en kisa cekim bile 4 sn "
                      "(giris); bir dersin tamami icin 10+ sn gerekiyor"
                      % b["sure"])
        durum = "KISA"
    elif b["sure"] < 10.0:
        notlar.append("%.1f sn — yalnizca girise (4 sn) ya da kapanisa "
                      "(6 sn) yeter, ikisine birden degil" % b["sure"])
    if not b["dikey"]:
        notlar.append("YATAY cekim: 9:16'ya kirpilinca karenin %%%.0f'i "
                      "atiliyor. Motosiklet kadrajin ortasinda degilse "
                      "disarda kalir; 'kirp' alaniyla ust/alt secilebilir"
                      % (100 * b["atilan"]))
        durum = "DIKKAT" if durum == "IYI" else durum
    if not b["buyuk"]:
        notlar.append("kisa kenar %d px, 1080 gerekiyor — buyutulurse "
                      "bulanik olur" % min(b["ew"], b["eh"]))
        durum = "DIKKAT" if durum == "IYI" else durum
    if b["donme"]:
        notlar.append("donme etiketi %d derece — ffmpeg uyguluyor, "
                      "olculdu, elle duzeltme GEREKMIYOR" % b["donme"])
    if b["fps"] and b["fps"] < 24:
        notlar.append("%.0f fps — 30'a cikarilinca takilma gorunur"
                      % b["fps"])
        durum = "DIKKAT" if durum == "IYI" else durum
    return durum, notlar


def hazirla(b, hedef):
    """1080x1920 30 fps calisma kopyasi. Sinema katmani YOK -
    onu kurgu.py kesme aninda uyguluyor."""
    suz = ("scale=%d:%d:force_original_aspect_ratio=increase,"
           "crop=%d:%d:(iw-ow)/2:(ih-oh)/2,fps=%d" % (G, Y, G, Y, FPS))
    c = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", b["yol"], "-vf", suz, "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-r", str(FPS), hedef],
        capture_output=True, text=True)
    return c.returncode == 0


def _oz_sinama():
    """Kendi kendini sinar: olcu hesaplari dogru mu."""
    vakalar = [
        # (w, h, donme, beklenen_gosterilen, beklenen_dikey, atilan ~)
        (1080, 1920, 0, (1080, 1920), True, 0.00),
        (1920, 1080, 0, (1920, 1080), False, 0.68),
        (1920, 1080, 90, (1080, 1920), True, 0.00),
        (3840, 2160, 0, (3840, 2160), False, 0.68),
        (1440, 1080, 0, (1440, 1080), False, 0.58),
    ]
    dusen = 0
    # Donme okumasi: yeni yan-veri, eski "rotate" etiketi, bozuk deger.
    # Eski etiket onemli, cunku eski telefon kayitlari onu kullaniyor ve
    # ffmpeg 6.1 onu artik YAZMIYOR - yani sahte dosyayla sinanamiyor.
    for giris, bek in (({"side_data_list": [{"rotation": -90}]}, 90),
                       ({"side_data_list": [{"rotation": 90}]}, 90),
                       ({"tags": {"rotate": "270"}}, 270),
                       ({"tags": {"rotate": "abc"}}, 0),
                       ({}, 0)):
        if donme(giris) != bek:
            print("  SINAMA DUSTU: donme(%r) = %s, %s bekleniyordu"
                  % (giris, donme(giris), bek))
            dusen += 1
    for w, h, don, bek_e, bek_d, bek_a in vakalar:
        ew, eh = (h, w) if don in (90, 270) else (w, h)
        olcek = max(G / float(ew), Y / float(eh))
        kalan = (G / (ew * olcek)) * (Y / (eh * olcek))
        if (ew, eh) != bek_e or (eh > ew) != bek_d or abs((1 - kalan) - bek_a) > 0.02:
            print("  SINAMA DUSTU: %dx%d don=%d -> %dx%d atilan %.2f"
                  % (w, h, don, ew, eh, 1 - kalan))
            dusen += 1
    print("  oz sinama: %d olcu + 5 donme vakasi, %d dusen"
          % (len(vakalar), dusen))
    return dusen


def main():
    ap = argparse.ArgumentParser(description="Gelen gercek cekimleri denetler.")
    ap.add_argument("yol", nargs="?", default="videos",
                    help="dosya ya da dizin (varsayilan: videos)")
    ap.add_argument("--hazirla", metavar="DIZIN",
                    help="1080x1920 calisma kopyalarini bu dizine yaz")
    a = ap.parse_args()

    if _oz_sinama():
        return 3

    if os.path.isdir(a.yol):
        dosyalar = sorted(
            os.path.join(a.yol, f) for f in os.listdir(a.yol)
            if f.lower().endswith(UZANTI))
    elif os.path.isfile(a.yol):
        dosyalar = [a.yol]
    else:
        print("yol yok: %s" % a.yol)
        return 2

    if not dosyalar:
        print("\n%s icinde video yok." % a.yol)
        print("Beklenen: kask ya da gidon kamerasi kaydi, dikey (9:16) en iyisi,")
        print("ders basina en az 10 saniye. videos/BENİOKU.md ayrintili anlatiyor.")
        return 1

    print("\n%d dosya:\n" % len(dosyalar))
    kotu = 0
    for yol in dosyalar:
        b = incele(yol)
        durum, notlar = yargi(b)
        if durum == "KULLANILAMAZ":
            kotu += 1
        print("%-9s %s" % (durum, os.path.basename(yol)))
        if not b.get("hata"):
            print("          %dx%d gosterilen · %.1f sn · %.0f fps · %s%s"
                  % (b["ew"], b["eh"], b["sure"], b["fps"], b["kodek"],
                     " · ses var" if b["ses"] else " · sessiz"))
        for n in notlar:
            print("          ! %s" % n)
        if a.hazirla and not b.get("hata"):
            os.makedirs(a.hazirla, exist_ok=True)
            h = os.path.join(a.hazirla,
                             os.path.splitext(os.path.basename(yol))[0] + ".mp4")
            print("          -> %s" % ("yazildi: " + h if hazirla(b, h)
                                       else "HAZIRLAMA BASARISIZ"))
        print()
    return 1 if kotu else 0


if __name__ == "__main__":
    sys.exit(main())
