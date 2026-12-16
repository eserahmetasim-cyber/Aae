#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ders 34 aritmetigi - SAHNE KODUNDAN BAGIMSIZ.

sahne3b.py'deki bek_* fonksiyonlarina hic bakmadan, tanimlardan yeniden
hesaplar. Iki taraf birbirini tutmuyorsa biri yanlis.
"""
import math

# --- olculen degerler (kaynakli) -------------------------------------------
T_KOR = 4.6          # sn - goz yoldan ayri (VTTI; AGIR ARAC ornegi, 2009)
A_ARABA = 8.50       # m/s2 - ABS'li binek, kuru asfalt (bant 7,0-10,0)
A_AR_ALT, A_AR_UST = 7.00, 10.00
A_KACIS = 2.60       # m/s2 - CBR 1000 F, 1. vites, normal surus (olcum)
A_KAC_ALT, A_KAC_UST = 1.70, 6.50   # yavas kalkis - hizli kalkis bandi

# --- serinin varsayimlari (OLCUM DEGIL) ------------------------------------
T_TEPKI = 1.0        # sn - ders 18/30/33'un varsayimi
S_HEDEF = 5.0        # m - BENIM sectigim cikis mesafesi, olcum degil


def durma(kmh, a=A_ARABA, t=T_TEPKI):
    v = kmh / 3.6
    return v * t, v * v / (2.0 * a)


def kor_yol(kmh, t=T_KOR):
    return (kmh / 3.6) * t


def kacis_sn(s=S_HEDEF, a=A_KACIS, t=T_TEPKI):
    """Duragan motosikletin s metre ileri gitmesi kac saniye surer."""
    return t + math.sqrt(2.0 * s / a)


def kacis_hizi(s=S_HEDEF, a=A_KACIS):
    """s metre sonunda ulasilan hiz (km/h)."""
    return math.sqrt(2.0 * a * s) * 3.6


def carpma_hizi(kmh, s=S_HEDEF, a=A_KACIS):
    """Arka arkaya kapanma hizi: arabanin hizi eksi senin ulastigin hiz."""
    return max(0.0, kmh - kacis_hizi(s, a))


def _sy(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


print("=== 1. ARABANIN DURMA MESAFESI (a = %s m/s2) ===" % _sy(A_ARABA, 2))
for V in (30.0, 50.0, 70.0, 90.0):
    tr, fr = durma(V)
    kor = kor_yol(V)
    print("  %5.0f km/h  dikkatli %6s m   korleme yolu %6s m   "
          "dagilmis toplam %6s m"
          % (V, _sy(tr + fr), _sy(kor), _sy(kor + fr)))

print()
print("=== 2. SENIN CIKIS SUREN (%s m ileri) ===" % _sy(S_HEDEF))
for ad, a in (("yavas kalkis", A_KAC_ALT), ("olculen 1. vites", A_KACIS),
              ("hizli kalkis", A_KAC_UST)):
    t = kacis_sn(a=a)
    print("  %-18s a = %-5s m/s2  ->  %s sn   (tepki %s + hareket %s)"
          % (ad, _sy(a, 1), _sy(t, 2), _sy(T_TEPKI, 1),
             _sy(t - T_TEPKI, 2)))

print()
print("=== 3. PENCERE: KORLEME SURESI vs CIKIS SURESI ===")
t_kacis = kacis_sn()
print("  goz kapali        : %s sn" % _sy(T_KOR, 1))
print("  cikis (olculen)   : %s sn" % _sy(t_kacis, 2))
print("  PAY               : %s sn  (oran %s)"
      % (_sy(T_KOR - t_kacis, 2), _sy(T_KOR / t_kacis, 2)))
print("  en kotu kalkista  : %s sn -> pay %s sn"
      % (_sy(kacis_sn(a=A_KAC_ALT), 2),
         _sy(T_KOR - kacis_sn(a=A_KAC_ALT), 2)))
print("  NOT: ikisi de SURE, yani arabanin hizindan bagimsiz.")

print()
print("=== 4. CARPMA HIZI: 5 METRE NE KAZANDIRIYOR ===")
vs = kacis_hizi()
print("  %s m sonunda senin hizin: %s km/h" % (_sy(S_HEDEF), _sy(vs)))
for V in (30.0, 50.0, 70.0):
    c = carpma_hizi(V)
    oran = (c / V) ** 2 if V else 0.0
    print("  %5.0f km/h carpma -> %5s km/h   enerji %%%.0f'e duser "
          "(%%%.0f azalma)" % (V, _sy(c), 100 * oran, 100 * (1 - oran)))

print()
print("=== 5. CIKIS MESAFESI BANDI (a = %s) ===" % _sy(A_KACIS, 2))
for s in (3.0, 5.0, 8.0):
    print("  %s m -> %s sn, sonunda %s km/h"
          % (_sy(s), _sy(kacis_sn(s=s), 2), _sy(kacis_hizi(s=s))))

print()
print("=== 6. DUYARLILIK: ARABA IVMESI BANDI (50 km/h) ===")
for a in (A_AR_ALT, A_ARABA, A_AR_UST):
    tr, fr = durma(50.0, a=a)
    print("  a = %-5s -> dikkatli %s m, dagilmis %s m"
          % (_sy(a, 1), _sy(tr + fr), _sy(kor_yol(50.0) + fr)))
