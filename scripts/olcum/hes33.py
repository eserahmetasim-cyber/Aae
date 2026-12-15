# -*- coding: utf-8 -*-
"""Ders 33'un sayilarini SAHNE KODUNDAN BAGIMSIZ hesaplar.

Amac: sahne3b.py'deki model fonksiyonlari ile bu dosya ayni sayiyi
vermeli. Ayni formulu iki kez yazmak degil - burada formul en bas
haliyle, orada cizim icin duzenlenmis haliyle duruyor.

python3 scripts/olcum/hes33.py
"""

TEPKI = 1.0          # sn - serinin varsayimi (ders 18, 30)
A_SERI = 7.0         # m/s2 - serinin varsayimi (ders 18, 20, 30)
G = 9.81

# OLCULMUS DEGERLER (hepsi kuru asfalt, hepsi kaynakli)
OLCUM = [
    ("hazirliksiz, 16 surucu · 10. yuzdelik", 3.30, "Davoodi & Hamid 2013"),
    ("acemi, ABS'siz (0,57 g)",               0.57 * G, "Vavryn & Winkelbauer 2004"),
    ("hazir surucu bandi (0,62±0,15 g)",      0.62 * G, "Rose 2021 derleme"),
    ("deneyimli, kendi motoru (0,67 g)",      0.67 * G, "Vavryn & Winkelbauer 2004"),
    ("SERININ VARSAYIMI",                     A_SERI,   "ders 18/20/30"),
    ("deneyimli, ABS'li motor",               7.80,     "Vavryn & Winkelbauer 2004"),
]
A_DUSUK = 3.30
ISLAK_DUSUK = 2.75   # 90% >= 2,75 m/s2 islakta, ayni calisma


def dur(kmh, a, t=TEPKI):
    """Durma mesafesi: tepki + fren. Metre."""
    v = kmh / 3.6
    return v * t, v * v / (2.0 * a)


def carpma_hizi(kmh, mesafe, a, t=TEPKI):
    """Verilen mesafede verilen yavaslamayla frene basarsan, mesafenin
    sonunda kalan hiz (km/h). Durabiliyorsan 0."""
    v = kmh / 3.6
    fren_payi = mesafe - v * t
    if fren_payi <= 0:
        return kmh
    kare = v * v - 2.0 * a * fren_payi
    return 0.0 if kare <= 0 else (kare ** 0.5) * 3.6


print("== OLCULEN YAVASLAMALAR (kuru asfalt) ==")
for ad, a, kaynak in OLCUM:
    print("  %-42s %4.2f m/s2  (%.2f g)   %s" % (ad, a, a / G, kaynak))
print("  %-42s %4.2f m/s2  (%.2f g)   %s"
      % ("hazirliksiz, ISLAK · 10. yuzdelik", ISLAK_DUSUK, ISLAK_DUSUK / G,
         "Davoodi & Hamid 2013"))

print("\n== BANTLAR ==")
print("  Rose 2021: 0,62 +- 0,15 g = %.2f - %.2f m/s2"
      % (0.47 * G, 0.77 * G))
print("  serinin 7,0'i Rose bandinin ust ucunda: %.2f g" % (A_SERI / G))

print("\n== DURMA MESAFESI: 7,0 ile 3,3 ==")
print("  %5s %22s %22s %10s %8s" % ("km/h", "7,0 (tepki+fren)", "3,3 (tepki+fren)",
                                    "fark", "kat"))
for kmh in (50, 70, 90, 110):
    t7, f7 = dur(kmh, A_SERI)
    t3, f3 = dur(kmh, A_DUSUK)
    d7, d3 = t7 + f7, t3 + f3
    print("  %5d %8.1f = %4.1f+%4.1f %8.1f = %4.1f+%4.1f %10.1f %8.2f"
          % (kmh, d7, t7, f7, d3, t3, f3, d3 - d7, d3 / d7))

print("\n== 7,0'A GORE BIRAKILAN MESAFEDE 3,3 ILE FRENLEMEK ==")
for kmh in (50, 70, 90, 110):
    t7, f7 = dur(kmh, A_SERI)
    mes = t7 + f7
    vc = carpma_hizi(kmh, mes, A_DUSUK)
    print("  %3d km/h · 7,0'in mesafesi %5.1f m · 3,3 ile o noktada %5.1f km/h"
          % (kmh, mes, vc))

print("\n== TEPKI SURESI MI, FREN MI: hangisi degisiyor ==")
# Ders 30: tepki 1,0 sn, tabani cetvel testinde 0,20. Oran 5.
# Fren: 3,3 -> 7,8 arasi oran 2,36. Ikisi de degisir, ama tepkinin
# tabani fizyolojik, frenin tavani teknik.
print("  tepki: 1,00 sn -> taban 0,20 sn (ders 30, cetvel testi)  oran %.2f"
      % (1.00 / 0.20))
print("  fren : 3,30 m/s2 -> 7,80 m/s2 (olculmus en dusuk/en yuksek) oran %.2f"
      % (7.80 / 3.30))

print("\n== 90 km/h'TE PAYLARIN DAGILIMI ==")
kmh = 90
t7, f7 = dur(kmh, A_SERI)
t3, f3 = dur(kmh, A_DUSUK)
print("  7,0 ile: tepki %%%.0f, fren %%%.0f" % (100 * t7 / (t7 + f7), 100 * f7 / (t7 + f7)))
print("  3,3 ile: tepki %%%.0f, fren %%%.0f" % (100 * t3 / (t3 + f3), 100 * f3 / (t3 + f3)))
print("  -> yavaslama dusunce TEPKININ PAYI kuculuyor; mesafeyi fren yiyor.")
