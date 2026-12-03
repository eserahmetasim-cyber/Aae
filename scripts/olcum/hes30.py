# -*- coding: utf-8 -*-
import math
A = 7.0      # m/s^2  — ders 08/18/19 ile AYNI varsayim
T = 1.0      # s      — tepki suresi varsayimi
g = 9.81
print("a = %.2f m/s2 · T = %.2f s" % (A, T))
print("\nHIZ    tepki     fren   toplam   tepki%")
for kmh in (30, 50, 70, 90, 110):
    v = kmh / 3.6
    tp = v * T
    fr = v * v / (2 * A)
    print("%3d  %7.2f  %7.2f  %7.2f    %4.1f%%" % (kmh, tp, fr, tp + fr, 100 * tp / (tp + fr)))

print("\nESIK 1 - tepki mesafesi = fren mesafesi")
v1 = 2 * A * T
print("  v = 2aT = %.3f m/s = %.2f km/h" % (v1, v1 * 3.6))
print("  dogrulama: tepki %.3f  fren %.3f" % (v1 * T, v1 * v1 / (2 * A)))

print("\nESIK 2 - 0,3 sn daha hizli tepki MI, %25 daha kisa fren MI")
dT = 0.3
k = 0.25
v2 = dT * 2 * A / k
print("  v = dT*2a/k = %.3f m/s = %.2f km/h" % (v2, v2 * 3.6))
for kmh in (30, 50, 60.5, 70, 90, 110):
    v = kmh / 3.6
    kaz_t = dT * v
    kaz_f = k * v * v / (2 * A)
    print("  %5.1f km/h: tepki kazanci %5.2f m · fren kazanci %5.2f m -> %s" % (
        kmh, kaz_t, kaz_f, "TEPKI" if kaz_t > kaz_f else ("FREN" if kaz_f > kaz_t else "ESIT")))

print("\nCETVEL TESTI  t = sqrt(2d/g)  (saf kinematik)")
for cm in (10, 15, 20, 25, 30, 35, 40):
    print("  %2d cm -> %.3f s" % (cm, math.sqrt(2 * cm / 100.0 / g)))

print("\nHER 0,1 SANIYE kac metre")
for kmh in (30, 50, 70, 90, 110):
    print("  %3d km/h -> %.2f m" % (kmh, 0.1 * kmh / 3.6))

print("\nGEC TEPKI: 1,0 -> 1,5 sn")
for kmh in (50, 90):
    v = kmh / 3.6
    d1 = v * 1.0 + v * v / (2 * A)
    d2 = v * 1.5 + v * v / (2 * A)
    # ayni d2'yi 1,0 sn tepkiyle veren hiz
    # v*1 + v^2/14 = d2  ->  v^2 + 14v - 14*d2 = 0
    ve = (-1 * A * T + math.sqrt((A * T) ** 2 + 4 * A * d2 / 2 * 2)) if False else \
         (-A * T + math.sqrt((A * T) ** 2 + 4 * A * d2)) / 2.0 * 1.0
    ve = (-A * T + math.sqrt((A * T) ** 2 + 4 * A * d2)) / 2.0
    print("  %3d km/h: %.2f -> %.2f m (+%.2f) · esdeger hiz %.2f km/h" % (kmh, d1, d2, d2 - d1, ve * 3.6))

print("\nTEPKI SURESI ESNERSE (50 km/h, a=7)")
v = 50 / 3.6
for T2 in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
    print("  T=%.2f sn -> tepki %5.2f + fren %5.2f = %6.2f m" % (T2, v * T2, v * v / (2 * A), v * T2 + v * v / (2 * A)))

print("\nCETVEL 0,2 sn ile YOL 1,0 sn arasindaki fark @ 50 km/h")
print("  %.2f m (%.0f motosiklet boyu, 2,2 m)" % (0.8 * v, 0.8 * v / 2.2))
