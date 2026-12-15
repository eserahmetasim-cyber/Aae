# -*- coding: utf-8 -*-
"""Ders 32 hesabi - sahne kodundan BAGIMSIZ.

Geometri: kucuk aci yaklasimi, aci = genislik / mesafe.
Tek varsayim cifti: gorunen genislikler. Oranlar bu varsayimdan
bagimsiz mi, onu olcuyoruz.
"""
import math

W_MOTO, W_ARABA = 0.8, 1.8            # m, tipik - OLCULMEDI
W_MOTO_ALT, W_MOTO_UST = 0.7, 0.9
W_AR_ALT, W_AR_UST = 1.7, 1.9
BOSLUK_SN = 6.0                        # ders 28'in varsayimi

K = W_ARABA / W_MOTO
print("== 1. ACISAL BUYUKLUK ==")
print("  aci = genislik / mesafe (kucuk aci)")
print("  esit aci: d_araba = d_moto x %.2f" % K)
for d in (20, 40, 60, 100):
    print("    moto %3d m  ->  araba %5.1f m gibi gorunur" % (d, d * K))
alt, ust = W_AR_ALT / W_MOTO_UST, W_AR_UST / W_MOTO_ALT
print("  BANT (genislikler 0,7-0,9 ve 1,7-1,9): x%.2f - x%.2f" % (alt, ust))

print()
print("== 2. BOSLUK KARARI (ders 28: 6 saniye) ==")
print("  surucu algiladigi mesafe >= 6sn x hiz olunca cikiyor")
print("  algilanan = %.2f x gercek  ->  gercek esik = 6sn x hiz / %.2f" % (K, K))
for kmh in (50, 70, 90, 110):
    v = kmh / 3.6
    ger_m = BOSLUK_SN * v / K
    print("    %3d km/h · niyet %5.1f m (%.1f sn) · gercek %5.1f m (%.2f sn)"
          % (kmh, BOSLUK_SN * v, BOSLUK_SN, ger_m, ger_m / v))
print("  HIZDAN BAGIMSIZ: kalan sure = %.1f / %.2f = %.2f sn (her hizda)"
      % (BOSLUK_SN, K, BOSLUK_SN / K))
print("  bant: %.2f - %.2f sn" % (BOSLUK_SN / ust, BOSLUK_SN / alt))

print()
print("== 3. BUYUME HIZI (looming) ==")
print("  d(aci)/dt = genislik x hiz / mesafe^2")
print("  esik k ne olursa olsun: d_farkedis = sqrt(genislik x hiz / k)")
r = math.sqrt(W_MOTO / W_ARABA)
print("  oran = sqrt(%.1f / %.1f) = %.4f" % (W_MOTO, W_ARABA, r))
print("  -> motosiklet, arabanin farkedildigi mesafenin %%%.0f'inde" % (100 * r))
print("  -> uyari suresi de ayni oranda: %%%.0f" % (100 * r))
print("  k SADELESIYOR: esigi bilmeye gerek yok")
print("  bant: %%%.0f - %%%.0f" % (100 * math.sqrt(W_MOTO_ALT / W_AR_UST),
                                   100 * math.sqrt(W_MOTO_UST / W_AR_ALT)))
