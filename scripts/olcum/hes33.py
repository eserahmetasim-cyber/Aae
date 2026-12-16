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
    ("siradan frenli motosiklet (0,62±0,15 g)", 0.62 * G, "Rose 2021 derleme"),
    ("ABS'i az kullanan grup",                5.20,     "acil fren olcumu"),
    ("deneyimli, kendi motoru (0,67 g)",      0.67 * G, "Vavryn & Winkelbauer 2004"),
    ("SERININ VARSAYIMI (olcum degil)",       A_SERI,   "ders 08/18/19/20/30"),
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
# ±0,15 bir YAYILIM, kapali bir aralik degil: "4,6 ile 7,6 arasi" demek
# dagilimi kutu gibi gosterir. Ayrica 7,0 bandin UST UCUNDA degil, %81'inde.
print("  Rose 2021: 0,62 +- 0,15 g = %.2f - %.2f m/s2 (yayilim, sinir degil)"
      % (0.47 * G, 0.77 * G))
print("  serinin 7,0'i bandin %%%.0f'inde (ust yarisi), %.2f g"
      % (100 * (A_SERI - 0.47 * G) / (0.77 * G - 0.47 * G), A_SERI / G))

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

print("\n== TEPKI MI, FREN MI: hangisinin aralığı genis ==")
# DIKKAT - ILK SURUM BURADA YANLIS CIKARIM YAPIYORDU.
# Ders 30 yoldaki 1,0 saniyeyi OLCMEDI, VARSAYDI (30-tepki.yml:8:
# "tepki suresi T = 1,0 sn (olculmedi, seri boyunca sabit)"). Cetveldeki
# 0,20 ise olcum ama ders 30 onun icin "BU TABANDIR, YOL DEGIL" diyor.
# Yani asagidaki 5,00 iki OLCUMUN orani degil, bir olcumle bir varsayimin.
#
# Ikinci uyari: 2,36'nin ust ucu (7,8) ABS'li motorda olculdu. Pratik
# ABS'siz bir motoru ABS'li yapmiyor; aralik ikiye ayrilmali.
print("  tepki: 1,00 sn (VARSAYIM) -> 0,20 sn (cetvel olcumu)   oran %.2f"
      % (1.00 / 0.20))
print("  fren : 3,30 -> 7,80 m/s2, ama 7,80 ABS'li motorda      oran %.2f"
      % (7.80 / 3.30))
print("    pratikle kapanan kisim  3,30 -> 6,57 (kendi motoru)  oran %.2f"
      % (6.57 / 3.30))
print("    donanimla kapanan kisim 6,57 -> 7,80 (ABS)           oran %.2f"
      % (7.80 / 6.57))
print("  -> 'degistirebildigin TEK sayi fren' demek YANLIS olur: hiz da")
print("     surucunun secimi (ders 18'in 6. adimi, ders 19'un tamami) ve")
print("     formulde v hem dogrusal hem kareli giriyor.")

print("\n== 90 km/h'TE PAYLARIN DAGILIMI ==")
kmh = 90
t7, f7 = dur(kmh, A_SERI)
t3, f3 = dur(kmh, A_DUSUK)
print("  7,0 ile: tepki %%%.0f, fren %%%.0f" % (100 * t7 / (t7 + f7), 100 * f7 / (t7 + f7)))
print("  3,3 ile: tepki %%%.0f, fren %%%.0f" % (100 * t3 / (t3 + f3), 100 * f3 / (t3 + f3)))
print("  -> yavaslama dusunce TEPKININ PAYI kuculuyor; mesafeyi fren yiyor.")
