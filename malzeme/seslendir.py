#!/usr/bin/env python3
"""Anlatim metnini (ses/NN.txt: 'saniye|cumle') seslendirir, satirlari zamanina
oturtup tek wav yazar. Kullanim: seslendir.py <metin.txt> <piper_ses_klasoru> <cikti.wav> [sure] [hiz]"""
import sys, glob, numpy as np, soundfile as sf
from piper import PiperVoice, SynthesisConfig

metin, model, cikti = sys.argv[1:4]
sure = float(sys.argv[4]) if len(sys.argv) > 4 else 45.0
hiz = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
ses = PiperVoice.load(glob.glob(model + '/*.onnx')[0])
ayar = SynthesisConfig(length_scale=1.0 / hiz)


def uret(cumle):
    # espeak buyuk I'yi 'i' okuyor; Turkce kucuk harfe biz ceviririz
    cumle = cumle.replace('I', 'ı').replace('İ', 'i').lower()
    p = list(ses.synthesize(cumle, syn_config=ayar))
    return np.concatenate([c.audio_float_array for c in p]).astype(np.float32), p[0].sample_rate


satirlar = [(float(a), b) for a, b in (s.split('|', 1) for s in open(metin, encoding='utf-8').read().strip().splitlines())]
hat, sr, tasma = None, None, 0
for i, (t, cumle) in enumerate(satirlar):
    x, sr = uret(cumle)
    if hat is None:
        hat = np.zeros(int(sure * sr), dtype=np.float32)
    son = t + len(x) / sr
    sinir = satirlar[i + 1][0] if i + 1 < len(satirlar) else sure
    durum = 'TASIYOR' if son > sinir - 0.15 else 'tamam'
    tasma += durum == 'TASIYOR'
    print(f'{t:5.1f} -> {son:5.1f} (sinir {sinir:5.1f}) {durum}  {cumle}')
    b = int(t * sr)
    hat[b:b + len(x)] += x[:len(hat) - b]
sf.write(cikti, hat, sr)
sys.exit(1 if tasma else 0)
