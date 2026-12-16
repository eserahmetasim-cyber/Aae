# -*- coding: utf-8 -*-
"""ONAY SURUKLENMESI kontrolu gercekten yakaliyor mu.

NEDEN BAGIMSIZ: bugun dort kez kontrolun kendisi olcmek istedigim seyi
olcmedi ve dordu de yesil verdi. Bu yuzden buradaki sinama, kontrolun
kendi koduna DOKUNMUYOR:

  - beklenen ozet `sha256sum` kabuk komutuyla uretiliyor, onayla.py'nin
    _yml_ozeti'yle degil,
  - kontrol ayri bir surec olarak, gecici bir depo kopyasinda
    calistiriliyor,
  - yalniz ciktisinin METNINE bakiliyor.

Ayni yoldan kurulan bir sinama, kontrolle birlikte yanilirdi.

Uc durum sinaniyor:
  A) ozet var, YML degismemis   -> suruklenme BILDIRILMEMELI
  B) ozet var, YML bir bayt degismis -> suruklenme BILDIRILMELI
  C) ozet hic yok               -> "olculemiyor" denmeli, uydurulmamali
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DERS = "34-bekleme"


def kabuk_ozeti(yol):
    """Beklenen ozet - KONTROLUN KODUNA DOKUNMADAN, kabuktan."""
    cik = subprocess.run(["sha256sum", yol], capture_output=True, text=True,
                         check=True)
    return cik.stdout.split()[0]


def depo_kur(hedef):
    """Kontrolun ihtiyac duydugu en kucuk depo kopyasi."""
    for alt in ("content", "library", "scripts"):
        shutil.copytree(os.path.join(KOK, alt), os.path.join(hedef, alt))


def kontrolu_calistir(kok, kisa=False):
    """kisa=True: gunluk yayin akisinin cagirdigi mod (gunluk-yayin.yml).
    Kontrol tam modda calisip kisa modda calismazsa, yayin hattinda yok
    demektir - ilk yazdigimda tam oyleydi."""
    komut = [sys.executable, "scripts/sistem_kontrol.py"]
    if kisa:
        komut.append("--kisa")
    cik = subprocess.run(komut, cwd=kok, capture_output=True, text=True)
    return cik.stdout + cik.stderr


def meta_yaz(kok, ders, ozet):
    yol = os.path.join(kok, "library", "approved", ders, "meta.json")
    with io.open(yol, encoding="utf-8") as f:
        m = json.load(f)
    if ozet is None:
        m.pop("yml_sha256", None)
    else:
        m["yml_sha256"] = ozet
    with io.open(yol, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
        f.write("\n")


def bolum(ciktı):
    """Ciktinin yalniz ONAY SURUKLENMESI bolumu."""
    bas = ciktı.find("ONAY SURUKLENMESI")
    if bas < 0:
        return ""
    son = ciktı.find("━━", bas + 10)
    return ciktı[bas:son if son > 0 else len(ciktı)]


def main():
    bayrak = 0
    for ad, nasil, beklenen in (
            ("A) ozet dogru, YML ayni", "dogru", False),
            ("B) ozet var, YML bir bayt farkli", "bozuk", True),
            ("C) ozet hic yok", "yok", False)):
        gecici = tempfile.mkdtemp(prefix="suruklenme_")
        try:
            kok = os.path.join(gecici, "depo")
            os.makedirs(kok)
            depo_kur(kok)
            yml = os.path.join(kok, "content", "dersler", DERS + ".yml")

            if nasil == "yok":
                meta_yaz(kok, DERS, None)
            else:
                meta_yaz(kok, DERS, kabuk_ozeti(yml))
                if nasil == "bozuk":
                    # YML'i bir bayt degistir: yayinlanacak metin artik
                    # onaylanan metin degil.
                    with io.open(yml, "a", encoding="utf-8") as f:
                        f.write("\n# onaydan sonra eklenmis tek satir\n")

            for mod, kisa in (("tam", False), ("--kisa (yayin hatti)", True)):
                metin = bolum(kontrolu_calistir(kok, kisa))
                bildirdi = ("SURUKLENME  " + DERS) in metin
                olculemiyor = "olculemiyor" in metin
                tamam = (bildirdi == beklenen)
                if nasil == "yok":
                    tamam = tamam and olculemiyor
                if not tamam:
                    bayrak += 1
                print("  %-34s %-20s bildirdi=%-5s beklenen=%-5s %s"
                      % (ad, mod, bildirdi, beklenen,
                         "tamam" if tamam else "<- SINAMA BASARISIZ"))
        finally:
            shutil.rmtree(gecici, ignore_errors=True)

    print("\n  TOPLAM BAYRAK: %d" % bayrak)
    if bayrak:
        print("  Kontrol guvenilir DEGIL: duzeltilmeden kullanilmamali.")
    else:
        print("  Kontrol hem yakaliyor hem de bos yere otmuyor.")
    return 1 if bayrak else 0


if __name__ == "__main__":
    print("== ONAY SURUKLENMESI KONTROLUNUN SINAMASI ==")
    sys.exit(main())
