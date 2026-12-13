# -*- coding: utf-8 -*-
"""Muzik parcasini AAE olcutlerine gore olcer. Depo kokunden:
   python3 scripts/olcum/olcmuzik.py <mp3> [<mp3> ...]"""
import subprocess, sys, tempfile, os
import numpy as np
SR = 22050
HEDEF = {"orta_tikaniklik": ("<", 25.0), "parlaklik": (">", 6.0), "rms_std": (">", 4.0)}

def yukle(yol):
    t = tempfile.NamedTemporaryFile(suffix=".raw", delete=False); t.close()
    subprocess.run(["ffmpeg","-nostdin","-v","error","-i",yol,"-ac","1",
                    "-ar",str(SR),"-f","f32le",t.name,"-y"], check=True)
    x = np.fromfile(t.name, dtype=np.float32); os.unlink(t.name); return x

def olc(yol):
    x = yukle(yol)
    w = SR
    r = np.array([np.sqrt(np.mean(x[i:i+w]**2)) for i in range(0, len(x)-w, w)])
    db = 20*np.log10(np.maximum(r, 1e-9))
    F = np.fft.rfft(x*np.hanning(len(x))); f = np.fft.rfftfreq(len(x), 1/SR)
    P = np.abs(F)**2; tot = P.sum()
    b = lambda a_, b_: 100*P[(f >= a_) & (f < b_)].sum()/tot
    return {"sure": len(x)/SR, "alt_bas": b(20,120), "bas": b(120,400),
            "orta_tikaniklik": b(400,1200), "parlaklik": b(1200,11000),
            "rms_std": db.std(), "rms_aralik": db.max()-db.min(), "db": db}

if __name__ == "__main__":
    for yol in sys.argv[1:]:
        m = olc(yol)
        print("\n== %s  (%.1f sn) ==" % (yol, m["sure"]))
        print("  alt bas 20-120      %%%.1f" % m["alt_bas"])
        print("  bas 120-400         %%%.1f" % m["bas"])
        for ad, etiket in (("orta_tikaniklik","orta 400-1200 (TIKANIKLIK)"),
                           ("parlaklik","1,2-11k (PARLAKLIK)"),
                           ("rms_std","RMS std dB (DINAMIK)")):
            yon, esik = HEDEF[ad]; v = m[ad]
            ok = v < esik if yon == "<" else v > esik
            birim = "" if ad == "rms_std" else "%"
            print("  %-26s %s%.1f   hedef %s%.0f  %s"
                  % (etiket, birim, v, yon, esik, "GECTI" if ok else "KALDI"))
        print("  RMS araligi         %.1f dB" % m["rms_aralik"])
        print("  saniye saniye:", " ".join("%.0f" % v for v in m["db"]))
