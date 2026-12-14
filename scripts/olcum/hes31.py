"""Ders 31 sayilari - sahne kodundan BAGIMSIZ yeniden hesap."""
import math
G = 9.81
MU = 0.6            # VARSAYIM (ekranda yazili): ekipman-asfalt kinetik surtunme


def kay(v_kmh, mu=MU):
    v = v_kmh / 3.6
    a = mu * G
    return v, v * v / (2 * a), v / a          # m/s, metre, saniye


print(f"varsayim: mu = {MU} -> yavaslama a = {MU*G:.3f} m/s2\n")
print(f"{'hiz':>6} {'v (m/s)':>9} {'mesafe (m)':>11} {'sure (s)':>9}")
for h in (30, 50, 70, 90, 110):
    v, d, t = kay(h)
    print(f"{h:>4} km/h {v:>8.3f} {d:>11.2f} {t:>9.3f}")

v50, d50, t50 = kay(50)
v90, d90, t90 = kay(90)
print(f"\n50 -> 90 km/h: hiz x{v90/v50:.3f} · mesafe x{d90/d50:.3f} · sure x{t90/t50:.3f}")
print(f"  (hiz orani kare = {(v90/v50)**2:.3f}  -> mesafe orani ile ayni mi:",
      abs((v90/v50)**2 - d90/d50) < 1e-9, ")")
print(f"  (sure orani hiz orani ile ayni mi:", abs(v90/v50 - t90/t50) < 1e-9, ")")

print("\nmu duyarliligi (50 km/h):")
for mu in (0.4, 0.5, 0.6, 0.7, 0.8):
    _, d, t = kay(50, mu)
    print(f"  mu={mu}: {d:5.1f} m · {t:4.2f} s")

print("\nders 18/29/30 ile ayni formul ailesi mi:")
print("  fren mesafesi  v^2/(2a) ·  kayma mesafesi v^2/(2a)  -> AYNI")
print("  fark: a = mu_k*g ve mu_k lastik-asfalt degil, KUMAS-asfalt")
