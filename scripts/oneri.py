# -*- coding: utf-8 -*-
"""Ders konusu onerilerini dogrular ve panelin okudugu dizini uretir.

NEDEN VAR: AAE'nin 22 Aralik kurali - yeni ders konulari once panelde
onaylanir, uretim ondan sonra baslar. Panel AAE'nin bilgisayarinda
calisiyor; bulut oturumu oraya YAZAMAZ. O yuzden oneriler depoda,
makine okunur bicimde tutuluyor ve panel burayi okuyor. Depo, bulut
oturumu ile AAE'nin bilgisayari arasindaki ortak kanaldir.

Bu betik iki is yapar:
  1. Her onerinin zorunlu alanlarini dogrular (eksik alan = hata).
  2. content/oneriler/index.json'u yeniden uretir - panel bunu okur.

Cikis kodu 0 temiz, 1 hata. Hatada dizin YENIDEN URETILMEZ: yarim bir
dizin, panele eksik oneri gostermekten iyidir.
"""
import io
import json
import os
import sys

import yaml

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIZIN = os.path.join(KOK, "content", "oneriler")
CIKTI = os.path.join(DIZIN, "index.json")

ZORUNLU = ("oneri_no", "slug", "baslik", "kanca", "ozet", "kaynak",
           "onerilen_tarih", "durum", "cakisma_taramasi")
# "rafta": yazildi, hesaplandi, hatta render edildi - ama yayina
# girmiyor. Reddedilmis DEGIL; sebebi ayri bir alanda duruyor ve
# ileride geri alinabilir. Ders 37 ve 41 boyle.
DURUMLAR = ("bekliyor", "onaylandi", "reddedildi", "rafta")


def oku(yol):
    return yaml.safe_load(io.open(yol, encoding="utf-8"))


def dogrula(o, yol):
    """Bir onerinin alanlarini denetler, hata listesi dondurur."""
    h = []
    ad = os.path.basename(yol)
    for alan in ZORUNLU:
        if alan not in o or o[alan] in (None, ""):
            h.append("%s: '%s' alani eksik" % (ad, alan))
    if o.get("durum") and o["durum"] not in DURUMLAR:
        h.append("%s: durum '%s' gecersiz, sunlardan biri olmali: %s"
                 % (ad, o["durum"], ", ".join(DURUMLAR)))
    k = o.get("kaynak") or {}
    if isinstance(k, dict):
        # Kitap sayfasi YOKSA bu acikca yazilmali. Sessizce bos birakmak
        # "kaynak vermeyi unuttum" ile "kaynak gerekmiyor"u ayirt
        # edilemez kilar; AAE panelde tam bu farki goruyor olmali.
        if not k.get("aciklama"):
            h.append("%s: kaynak.aciklama bos - kitap sayfasi yoksa SEBEBI "
                     "yazilmali" % ad)
    else:
        h.append("%s: kaynak bir sozluk olmali (tur, kitap_sayfa, aciklama)"
                 % ad)
    ct = o.get("cakisma_taramasi") or {}
    if isinstance(ct, dict):
        for alan in ("dis_yayin", "dersler", "tarih"):
            if not ct.get(alan):
                h.append("%s: cakisma_taramasi.%s eksik" % (ad, alan))
    else:
        h.append("%s: cakisma_taramasi bir sozluk olmali" % ad)
    return h


def main():
    if not os.path.isdir(DIZIN):
        print("oneri dizini yok: %s" % DIZIN)
        return 1
    yollar = sorted(os.path.join(DIZIN, f) for f in os.listdir(DIZIN)
                    if f.endswith(".yml"))
    if not yollar:
        print("hic oneri yok (content/oneriler/*.yml)")
        return 0

    oneriler, hatalar, numaralar = [], [], {}
    for y in yollar:
        try:
            o = oku(y)
        except Exception as e:
            hatalar.append("%s: okunamadi - %s" % (os.path.basename(y), e))
            continue
        hatalar.extend(dogrula(o, y))
        n = o.get("oneri_no")
        if n in numaralar:
            hatalar.append("oneri_no %s iki dosyada: %s ve %s"
                           % (n, numaralar[n], os.path.basename(y)))
        else:
            numaralar[n] = os.path.basename(y)
        oneriler.append(o)

    if hatalar:
        print("HATA (%d):" % len(hatalar))
        for h in hatalar:
            print("  - %s" % h)
        print("\nDizin yeniden URETILMEDI.")
        return 1

    oneriler.sort(key=lambda o: o["oneri_no"])
    cikti = {
        "aciklama": ("AAE'nin panelinin okudugu oneri akisi. Uretim, bir "
                     "oneri 'onaylandi' olmadan BASLAMAZ."),
        "uretildi": "scripts/oneri.py",
        "oneri_sayisi": len(oneriler),
        "bekleyen": sum(1 for o in oneriler if o["durum"] == "bekliyor"),
        "oneriler": [
            {
                "oneri_no": o["oneri_no"],
                "slug": o["slug"],
                "baslik": o["baslik"],
                "alt_baslik": o.get("alt_baslik", ""),
                "kanca": o["kanca"],
                "ozet": o["ozet"].strip(),
                "kaynak": o["kaynak"],
                "onerilen_tarih": str(o["onerilen_tarih"]),
                "durum": o["durum"],
                "cakisma_taramasi": o["cakisma_taramasi"],
                "dosya": "content/oneriler/%02d-%s.yml" % (o["oneri_no"],
                                                           o["slug"]),
            }
            for o in oneriler
        ],
    }
    io.open(CIKTI, "w", encoding="utf-8").write(
        json.dumps(cikti, ensure_ascii=False, indent=2) + "\n")

    print("%d oneri dogrulandi, %d tanesi onay bekliyor."
          % (len(oneriler), cikti["bekleyen"]))
    for o in oneriler:
        print("  %2d  %-11s %-34s %s" % (o["oneri_no"], o["durum"],
                                         o["baslik"][:34],
                                         o["onerilen_tarih"]))
    print("\nDizin: content/oneriler/index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
