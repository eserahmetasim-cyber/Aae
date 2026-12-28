# -*- coding: utf-8 -*-
"""Bir derste EKRANDA NE KADAR YAZI oldugunu olcer.

NEDEN VAR: AAE "boyle cok yazi var" dedi. "Cok" goz karariyla
kesilmez - once sayilir, sonra kesilir, sonra tekrar sayilir.

NE OLCER (kare basina)
  parca      : kac ayri yazi cizildi
  karakter   : toplam kac harf
  alan       : yazi kutularinin kapladigi piksel, karenin yuzdesi
  bolge      : o yazi karenin neresinde (ust bant, panel, orta,
               adim yazisi, alt serit, kunye)

NE OLCMEZ: yazinin GEREKLI olup olmadigini. Bir sayi "cok" demez;
neyin kesilecegine insan karar verir. Bu betik yalniz nerede
yigildigini gosterir.

KULLANIM
  python3 scripts/olcum/yazi_olc.py 41
  python3 scripts/olcum/yazi_olc.py 41 --kare 12
"""

import argparse
import io
import os
import sys

from PIL import Image, ImageDraw

BURADA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BURADA))

import tasma  # noqa: E402  ayni yakalama altyapisi
import sahne_uret as s2  # noqa: E402

G, Y = 1080, 1920

# Kare yerlesimi - daha once olculdu, varsayim degil.
BOLGE = [
    (0, 400, "ust bant"),
    (400, 1040, "panel"),
    (1040, 1313, "orta kutu"),
    (1313, 1470, "adim yazisi"),
    (1470, 1780, "alt serit"),
    (1780, 1920, "kunye"),
]


def bolge_adi(y0, y1):
    orta = (y0 + y1) / 2.0
    for a, b, ad in BOLGE:
        if a <= orta < b:
            return ad
    return "disarda"


def main():
    ap = argparse.ArgumentParser(description="Ekrandaki yazi miktarini olcer.")
    ap.add_argument("ders")
    ap.add_argument("--kare", type=int, default=11,
                    help="kac ornek kare (varsayilan 11)")
    ap.add_argument("--dokum", action="store_true",
                    help="en yazili karenin butun yazilarini listele")
    a = ap.parse_args()

    yol = tasma.ders_yolu(a.ders)
    ders, sahne, kare, fazlar, onek, kurulan = tasma.kur(yol)
    sure = float(ders.get("sure") or 55)

    tasma.yazilar[:] = []
    tasma.kutular[:] = []
    asil = s2.yazi
    s2.yazi = tasma.yazi_sarmal
    try:
        zamanlar = [sure * i / (a.kare - 1.0) for i in range(a.kare)]
        for i, t in enumerate(zamanlar):
            tasma.KARE[0] = i
            kare(min(t, sure - 0.001))
    finally:
        s2.yazi = asil

    if not tasma.yazilar:
        print("HIC YAZI YAKALANMADI - olcum anlamsiz, kontrol et.")
        return 2

    per = {}
    for x0, x1, y0, y1, m, p, k in tasma.yazilar:
        d = per.setdefault(k, {"n": 0, "harf": 0, "alan": 0.0, "bolge": {}})
        d["n"] += 1
        d["harf"] += len(m.strip())
        al = max(0.0, x1 - x0) * max(0.0, y1 - y0)
        d["alan"] += al
        b = bolge_adi(y0, y1)
        d["bolge"][b] = d["bolge"].get(b, 0) + len(m.strip())

    print("\n%s · sahne %s · %d ornek kare" % (os.path.basename(yol),
                                               sahne, len(per)))
    print("  %-7s %6s %8s %8s" % ("kare", "parca", "karakter", "alan%"))
    tn = th = 0
    ta = 0.0
    for k in sorted(per):
        d = per[k]
        yuzde = 100.0 * d["alan"] / (G * Y)
        print("  t=%4.1fs %6d %8d %7.1f%%"
              % (zamanlar[k], d["n"], d["harf"], yuzde))
        tn += d["n"]
        th += d["harf"]
        ta += yuzde
    n = len(per)
    print("  %-7s %6.1f %8.1f %7.1f%%   <- ORTALAMA"
          % ("", tn / n, th / n, ta / n))

    print("\n  Karakterin bolgelere dagilimi (ortalama):")
    tb = {}
    for d in per.values():
        for b, h in d["bolge"].items():
            tb[b] = tb.get(b, 0) + h
    top = sum(tb.values()) or 1
    for _a, _b, ad in BOLGE:
        h = tb.get(ad, 0)
        print("    %-14s %6.0f harf  %%%2.0f  %s"
              % (ad, h / n, 100.0 * h / top, "#" * int(40.0 * h / top)))

    if a.dokum:
        enc = max(per, key=lambda k: per[k]["harf"])
        print("\n  EN YAZILI KARE (t=%.1f s, %d harf):"
              % (zamanlar[enc], per[enc]["harf"]))
        for x0, x1, y0, y1, m, p, k in tasma.yazilar:
            if k == enc:
                print("    y%4d p%2d  %s" % (y0, p, m.strip()[:66]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
