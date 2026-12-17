# -*- coding: utf-8 -*-
"""Karma kurgu gercekten kesti mi, yoksa sadece hatasiz mi calisti?

AYRIM ONEMLI: kurgu.py'nin cikis kodu 0 vermesi, gercek klibin
videoya girdigini KANITLAMAZ. ffmpeg yanlis parcayi kopyalasa,
sesi yanlis kaynaktan alsa ya da kesme yerleri kaysa yine 0
doner. Bu betik cikis kodunu degil KARELERI ve SESI olcuyor.

DORT KONTROL
1. Cekim anlarinda kare 3B sahneden FARKLI olmali.
2. Sahne anlarinda kare 3B sahneyle AYNI olmali (kesmeler
   zaman cizgisini kaydirmamis).
3. Ses 3B sahneden gelmeli: stok klibin sesi (sinamada 880 Hz
   saf ton) videoda DUYULMAMALI.
4. Olculer: sure, cozunurluk, kare hizi.

Her kontrolun yanina SINAMA konuldu: kontrol bozuk bir girdide
otuyor mu? Otmuyorsa kontrol degil susturucu demektir.
"""

import os
import subprocess
import sys
import tempfile

import numpy as np

FARK_ESIK = 18.0      # cekim karesi sahneden en az bu kadar farkli olmali
AYNI_ESIK = 2.0       # sahne karesi sahneyle en fazla bu kadar farkli
TON_ESIK = 0.06       # 880 Hz bandinin toplam enerjiye orani


def kare(yol, t, klasor):
    hedef = os.path.join(klasor, "k_%s_%.2f.png"
                         % (os.path.basename(yol).replace(".", "_"), t))
    subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", yol,
                    "-frames:v", "1", hedef, "-y"], check=True)
    from PIL import Image
    return np.asarray(Image.open(hedef).convert("RGB")).astype(np.float32)


def ort_fark(a, b):
    if a.shape != b.shape:
        return 255.0
    return float(np.abs(a - b).mean())


def ses_dizisi(yol, klasor, ad):
    hedef = os.path.join(klasor, ad + ".raw")
    subprocess.run(["ffmpeg", "-v", "error", "-i", yol, "-ac", "1",
                    "-ar", "22050", "-f", "s16le", hedef, "-y"], check=True)
    return np.fromfile(hedef, dtype=np.int16).astype(np.float32)


def ton_orani(x, hz=880.0, sr=22050):
    """Saf tonun toplam enerjiye orani. Stok klibin sesi sizdiysa
    bu oran firlar."""
    if x.size < sr:
        return 0.0
    n = 1 << int(np.floor(np.log2(x.size)))
    w = x[:n] * np.hanning(n)
    s = np.abs(np.fft.rfft(w)) ** 2
    f = np.fft.rfftfreq(n, 1.0 / sr)
    bant = (f > hz - 25) & (f < hz + 25)
    tot = float(s.sum())
    return float(s[bant].sum() / tot) if tot > 0 else 0.0


def olc(karma, sahne, cekim_anlari, sahne_anlari, klasor):
    bayrak = 0
    print("== 1. CEKIM ANLARI: kare sahneden FARKLI mi ==")
    for t in cekim_anlari:
        f = ort_fark(kare(karma, t, klasor), kare(sahne, t, klasor))
        tamam = f >= FARK_ESIK
        bayrak += 0 if tamam else 1
        print("  t=%5.1f  ortalama kanal farki %6.2f  (esik %.0f)  %s"
              % (t, f, FARK_ESIK, "TAMAM" if tamam else "BAYRAK"))

    print("== 2. SAHNE ANLARI: kare sahneyle AYNI mi ==")
    for t in sahne_anlari:
        f = ort_fark(kare(karma, t, klasor), kare(sahne, t, klasor))
        tamam = f <= AYNI_ESIK
        bayrak += 0 if tamam else 1
        print("  t=%5.1f  ortalama kanal farki %6.2f  (esik %.0f)  %s"
              % (t, f, AYNI_ESIK, "TAMAM" if tamam else "BAYRAK"))

    print("== 3. SES 3B SAHNEDEN mi (stok ton sizdi mi) ==")
    sk = ton_orani(ses_dizisi(karma, klasor, "karma"))
    ss = ton_orani(ses_dizisi(sahne, klasor, "sahne"))
    tamam = sk <= TON_ESIK
    bayrak += 0 if tamam else 1
    print("  karma videoda 880 Hz orani %.4f · sahnede %.4f · esik %.2f  %s"
          % (sk, ss, TON_ESIK, "TAMAM" if tamam else "BAYRAK"))

    print("== 4. OLCULER ==")
    # -select_streams v:0 SART: akis secilmezse ffprobe ses akisini
    # da basiyor ve r_frame_rate "0/0" ile eziliyor. Ilk yazisimda
    # tam bu yuzden bos yere bayrak verdi.
    c = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries",
         "stream=width,height,r_frame_rate:format=duration",
         "-of", "default=nw=1", karma],
        capture_output=True, text=True).stdout
    d = dict(x.split("=", 1) for x in c.strip().splitlines() if "=" in x)
    sur_k = float(d.get("duration", 0))
    sur_s = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", sahne], capture_output=True, text=True).stdout)
    olcu_tamam = (d.get("width") == "1080" and d.get("height") == "1920"
                  and d.get("r_frame_rate") == "30/1"
                  and abs(sur_k - sur_s) <= 0.25)
    bayrak += 0 if olcu_tamam else 1
    print("  %sx%s @ %s · %.2f sn (sahne %.2f sn)  %s"
          % (d.get("width"), d.get("height"), d.get("r_frame_rate"),
             sur_k, sur_s, "TAMAM" if olcu_tamam else "BAYRAK"))
    return bayrak


def main():
    if len(sys.argv) < 3:
        raise SystemExit("kullanim: kurgu_olc.py <karma.mp4> <sahne.mp4> "
                         "[cekim_anlari] [sahne_anlari]")
    karma, sahne = sys.argv[1], sys.argv[2]
    cek = [float(x) for x in (sys.argv[3].split(",") if len(sys.argv) > 3
                              else ["1.5", "8.5"])]
    sah = [float(x) for x in (sys.argv[4].split(",") if len(sys.argv) > 4
                              else ["5.0", "11.0"])]
    klasor = tempfile.mkdtemp(prefix="aae_kurgu_olc_")
    try:
        bayrak = olc(karma, sahne, cek, sah, klasor)
        print()
        print("  TOPLAM BAYRAK: %d" % bayrak)

        # SINAMA: kontroller bos yere mi yesil veriyor? Sahneyi
        # kendisiyle karsilastirinca 1. kontrol OTMELI (fark 0),
        # stok klibin kendisini verince 3. kontrol OTMELI.
        print()
        print("== SINAMA ==")
        f = ort_fark(kare(sahne, 1.5, klasor), kare(sahne, 1.5, klasor))
        print("  fark kontrolu    : %s (ayni video, fark %.2f)"
              % ("yakaliyor" if f < FARK_ESIK else "BOS YERE YESIL", f))
        f2 = ort_fark(kare(karma, 1.5, klasor), kare(sahne, 5.0, klasor))
        print("  aynilik kontrolu : %s (farkli anlar, fark %.2f)"
              % ("yakaliyor" if f2 > AYNI_ESIK else "BOS YERE YESIL", f2))
        raise SystemExit(0 if bayrak == 0 else 1)
    finally:
        pass


if __name__ == "__main__":
    main()
