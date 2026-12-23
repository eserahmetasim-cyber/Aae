# -*- coding: utf-8 -*-
"""Yayin aninda render edilen video, onaylanan videoyla ayni mi.

NEDEN VAR. Gunluk akis kutuphanedeki mp4'u YUKLEMIYOR; yayin aninda
content/dersler/<ders>.yml'den yeniden render ediyor. Yani "onaylanan"
ile "yayinlanan" ayni dosya degil, ayni tariften iki ayri pisirme.

Uc koruma vardi ve ucu de DOLAYLI:
  yml_sha256  - metin onaydan sonra degisti mi
  kod_sha256  - kodu onaydan sonra degisti mi
  onay kapisi - ders onayli kutuphanede var mi
Ucu de GIRDIYI kontrol ediyor. CIKTIYI kimse olcmuyordu.

23 Aralik'ta ders 31 ilk kez yeni 3B motorla yayinlandi. CI'in urettigi
dosya 9.631.470 bayt, onaylanan kopya 9.667.091 bayt: %0,37 fark.
Sonunda sorun cikmadi - resmi belirleyen Pillow iki yerde de 13.0.0,
fark ffmpeg surumunden (onay 6.1.1, CI 8.0.1) - ama bunu SORUSTURARAK
anladim, OLCEREK degil. Karsilastirilacak bir sayi yoktu. Bu betik o
sayiyi koyuyor.

BAYT BOYUTU KARSILASTIRILMIYOR, bilerek: iki ffmpeg surumu ayni
kareden farkli bitstream uretir. Kodlayicidan BAGIMSIZ olmasi gereken
dort sey karsilastiriliyor - cozunurluk, kare sayisi, sure, LUFS.
Bunlar sapiyorsa resim ya da ses gercekten degismistir.

BILINEN BOSLUK - sinanarak bulundu, gizlenmiyor. Bu betik TEKNIK
OZELLIKLERI karsilastiriyor, RESMIN KENDISINI degil. Ders 32'nin
videosunu ders 31 diye verdim: sapma bildirmedi, cunku ikisi de 1080x1920,
1650 kare, 55,0 sn, -18,5 LUFS. Yani "yanlis dersin videosu
yayinlanacak" durumunu bu betik YAKALAYAMAZ. Onu onay kapisi ile dosya
adi zinciri koruyor (akis dersi kuyruktan seciyor, adiyla render ediyor).
Piksel karsilastirmasi eklenmedi: iki ffmpeg surumu ayni kareden farkli
piksel uretir, yani birebir ozet calismaz; algisal uzaklik ise bu
asamada tasinmasi gereken makineden fazlasi. Kapatilirsa buraya yazilsin.

Sinandi (23 Aralik, dordu de yakalandi): 50 saniyeye kisaltilmis video
-> kare ve sure sapmasi; 720x1280'e kucultulmus -> cozunurluk sapmasi;
sesi 6 dB yukseltilmis -> LUFS sapmasi; olcumu olmayan ders (1-30) ->
"olculemiyor", sahte temiz rapor DEGIL.

UYARIR, DURDURMAZ (varsayilan). AAE'nin kurali: "uyariyla devam etsin".
Sapma yayini durdurmaz, gorunur olur. --kati ile cikis kodu 1 verir;
yerel kullanim ve sinama icin.
"""
import argparse
import json
import os
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Tolerans: kodlayici ve ffprobe yuvarlamasi kadar pay, daha fazlasi degil.
TOLERANS = {
    "genislik": 0,       # cozunurluk birebir olmali
    "yukseklik": 0,
    "kare_sayisi": 1,    # +-1 kare: ffprobe sayma farki
    "sure_sn": 0.1,      # +-0,1 sn: yuvarlama
    "lufs": 0.5,         # +-0,5 LUFS: loudnorm surum farki
}


def olc(yol):
    """Dosyanin cozunurluk, kare, sure ve LUFS'unu olcer."""
    b = {}
    c = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
         "-show_entries", "stream=width,height,duration,nb_read_frames",
         "-of", "json", yol],
        capture_output=True, text=True, check=True)
    a = json.loads(c.stdout)["streams"][0]
    b["genislik"] = a.get("width")
    b["yukseklik"] = a.get("height")
    b["sure_sn"] = round(float(a.get("duration", 0)), 1)
    kare = a.get("nb_read_frames")
    if kare not in (None, "N/A"):
        b["kare_sayisi"] = int(kare)
    c = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "info", "-i", yol,
         "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True)
    for satir in reversed(c.stderr.splitlines()):
        s = satir.strip()
        if s.startswith("I:") and "LUFS" in s:
            b["lufs"] = round(float(s.split()[1]), 1)
            break
    return b


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video", help="yayin aninda render edilen dosya")
    ap.add_argument("--ders", required=True, help="ornek: 31-ekipman")
    ap.add_argument("--kati", action="store_true",
                    help="sapmada cikis kodu 1 ver (varsayilan: yalniz uyar)")
    a = ap.parse_args()

    meta_yolu = os.path.join(KOK, "library", "approved", a.ders, "meta.json")
    if not os.path.exists(meta_yolu):
        print("olculemiyor: %s icin meta.json yok" % a.ders)
        return 0
    if not os.path.exists(a.video):
        print("HATA: render edilen dosya yok: %s" % a.video)
        return 1
    with open(meta_yolu, encoding="utf-8") as f:
        meta = json.load(f)

    yeni = olc(a.video)
    sapma, olculemeyen, esit = [], [], []
    for alan, tol in TOLERANS.items():
        onay, simdi = meta.get(alan), yeni.get(alan)
        if onay is None:
            # 1-30 arasi derslerde kare_sayisi ve lufs YOK: onlar bu
            # olcum eklenmeden once onaylandi. Bilmemek, yanlis
            # bilmekten iyidir - uydurma bir beklenti koymuyoruz.
            olculemeyen.append(alan)
            continue
        if simdi is None:
            olculemeyen.append(alan)
            continue
        fark = abs(float(simdi) - float(onay))
        if fark > tol:
            sapma.append((alan, onay, simdi, fark))
        else:
            esit.append(alan)

    print("ders %s · onaylanan ile yayinlanacak karsilastirildi" % a.ders)
    for alan in esit:
        print("  uyusuyor     %-12s %s" % (alan, yeni.get(alan)))
    for alan, onay, simdi, fark in sapma:
        msg = ("%s: onaylanan %s, yayinlanacak %s (fark %.2f, tolerans %s)"
               % (alan, onay, simdi, fark, TOLERANS[alan]))
        print("  SAPMA        %s" % msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print("::warning title=Yayin sapmasi::%s · %s" % (a.ders, msg))
    if olculemeyen:
        print("  olculemiyor  %s (onay bu olcumden onceydi)"
              % ", ".join(olculemeyen))

    if not sapma:
        print("SONUC: sapma yok.")
        return 0
    print("SONUC: %d alanda sapma. Yayin DURMUYOR (AAE'nin kurali: uyariyla "
          "devam etsin), ama kutuphane kopyasi yenilenmeli." % len(sapma))
    return 1 if a.kati else 0


if __name__ == "__main__":
    sys.exit(main())
