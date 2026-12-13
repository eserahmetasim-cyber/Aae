# -*- coding: utf-8 -*-
"""Ders 30'un METINDEKI ikinci tur sayilarini bagimsiz dogrular.

Fizik denetiminin bulgulari (A1, B1, B2, B4, B7) buradan cikti; yorumun
dogru oldugunu iddia etmek yetmiyor, sayinin yeniden uretilmesi lazim.
Depo kokunden: python3 scripts/olcum/hes30b.py
"""
import math

T = 1.0
A7 = 7.0                       # ders 08/18/19
A_ASF = 9.81 * math.tan(math.radians(40))   # ders 23-29 asfalt
A_STB = 9.81 * math.tan(math.radians(25))   # ders 29 stabilize
V50 = 50 / 3.6

def dur(v, a, T=T):
    return v * T, v * v / (2 * a)

def pay(v, a, T=T):
    t, f = dur(v, a, T)
    return 100 * t / (t + f)

def esik1(a, T=T):            # v*T = v^2/(2a)
    return 2 * a * T * 3.6

def esik2(a, dT, k, T=T):     # dT*v = k*v^2/(2a)
    return dT * 2 * a / k * 3.6

print("a (ders 29 modeli):  asfalt %.3f  stabilize %.3f" % (A_ASF, A_STB))
print()
print("50 km/h, DERS 29 MODELI  (metindeki '25,6 / %54' ve '35,0 / %40')")
for ad, a in (("asfalt", A_ASF), ("stabilize", A_STB)):
    t, f = dur(V50, a)
    print("  %-10s tepki %5.2f + fren %5.2f = %5.2f m   pay %.1f%%"
          % (ad, t, f, t + f, pay(V50, a)))
print()
print("ESIK 1 = 2aT  (metin: 50,4 / 32,9 / 59,3)")
for ad, a in (("a=7,0", A7), ("stabilize", A_STB), ("asfalt 8,23", A_ASF)):
    print("  %-12s %.1f km/h" % (ad, esik1(a)))
print()
print("ESIK 2 = dT*2a/k  (metin: 60,5 / 40,3 / 75,6)")
for dT, k in ((0.3, 0.25), (0.2, 0.25), (0.3, 0.20)):
    print("  dT=%.1f k=%.2f  ->  %.1f km/h" % (dT, k, esik2(A7, dT, k)))
print()
t7, f7 = dur(V50, A7)
fa = dur(V50, A_ASF)[1]
print("FRENI 7,0 -> 8,23 YAPMAK  (metin: 13,78 -> 11,72, 2,06 m, %15)")
print("  fren %.2f -> %.2f m  kazanc %.2f m" % (f7, fa, f7 - fa))
print("  tepkinin maliyeti %.2f m  ->  kazanc onun %%%.1f'i"
      % (t7, 100 * (f7 - fa) / t7))
print()
print("TEPKI MESAFESI KAC KAT  (metin: 8,3 -> 30,6, 3,7 kat)")
t30 = 30 / 3.6 * T; t110 = 110 / 3.6 * T
print("  %.1f -> %.1f m  =  %.2f kat" % (t30, t110, t110 / t30))
print()
print("GECIKME TAVANI  (metin: 12,6 km/h ust sinir, 110'da %78)")
tavan = 0.5 * A7 * 3.6
def esdeger(d, a=A7):
    return a * (-T + math.sqrt(T * T + 2 * d / a)) * 3.6
for kmh in (50, 70, 90, 110):
    v = kmh / 3.6
    t, f = dur(v, A7)
    gec = v * (T + 0.5) + f
    print("  %3d km/h -> %5.1f  (+%.1f, tavanin %%%.0f'i)"
          % (kmh, esdeger(gec), esdeger(gec) - kmh,
             100 * (esdeger(gec) - kmh) / tavan))
print("  tavan 0,5*a = %.1f m/s = %.1f km/h" % (0.5 * A7, tavan))
