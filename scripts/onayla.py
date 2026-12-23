#!/usr/bin/env python3
"""Render edilmis bir dersi ONAYLI KUTUPHANE'ye alir.

Kutuphane iki oturum arasindaki devir noktasidir: bu oturum ders uretir ve
buraya koyar, sosyal medya oturumu buradan okuyup paylasir. Devir deponun
icinden yapilir cunku iki oturum ayri makinelerde calisiyor; birinin yerel
diski (ornegin D:\\IcerikFabrikasi) digerinden gorunmuyor.

Yapi:
  library/approved/<ders-adi>/<ders-adi>.mp4
  library/approved/<ders-adi>/meta.json      tek dersin tum bilgisi
  library/approved/index.json                onayli derslerin listesi

Kullanim:
  python3 scripts/onayla.py content/dersler/01-acil-fren.yml
  python3 scripts/onayla.py --hepsi
  python3 scripts/onayla.py --liste
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lesson  # noqa: E402

KUTUPHANE = "library/approved"
DIZIN = "index.json"


def _ad(ders: dict) -> str:
    """Klasor adi: ders dosyasinin adiyla ayni (01-acil-fren)."""
    return os.path.splitext(os.path.basename(ders["dosya"]))[0]


def _son_video(ders: dict) -> str | None:
    """Bu derse ait en yeni render. cikti alani tarihi bugunden urettigi icin
    dunku render'i da bulabilmek gerekiyor.

    IKI KALIP ARANIYOR. Olagan ad tarih onekli (2026-12-03_ders30_tepki_v1),
    ama ders 29'un render'i elle verilen bir yolla 'ders29_stabilize_v1.mp4'
    olarak kaydedilmisti: onek olmadigi icin '*_ders29_' kalibi dosyayi HIC
    gormedi ve ders onaylandigi halde kutuphaneye girmedi. Hata, baska bir
    oturum "29 ve 30 icin giris yok" diye sorana kadar sessiz kaldi. Oneksiz
    ad da artik kabul ediliyor."""
    adlar = (f"output/*_ders{ders['no']:02d}_{ders['slug']}_v*.mp4",
             f"output/ders{ders['no']:02d}_{ders['slug']}_v*.mp4")
    adaylar = []
    for kalip in adlar:
        adaylar.extend(glob.glob(kalip))
    adaylar = sorted(set(adaylar), key=os.path.getmtime)
    return adaylar[-1] if adaylar else None


def _video_bilgisi(yol: str) -> dict:
    """ffprobe ile sure, boyut, KARE SAYISI ve SES YUKSEKLIGI.

    Kare sayisi ve LUFS 23 Aralik'ta eklendi. Sebebi: kod_sha256 onayin
    KODUNU koruyor, ama yayin anindaki render'in ciktisini kimse
    olcmuyordu. Ders 31 ilk kez yeni motorla yayinlandiginda CI'daki
    dosya 9.631.470 bayt, onaylanan kopya 9.667.091 bayt cikti - %0,37
    fark. Arastirildi: resmi belirleyen Pillow iki yerde de 13.0.0, fark
    ffmpeg surumunden (burada 6.1.1, CI'da 8.0.1), yani kodlayici
    belirsizligi. Ama bu SORUSTURMAYLA anlasildi, OLCUMLE degil - cunku
    karsilastirilacak bir sayi yoktu. Simdi var.

    Bayt boyutu bilerek kaydedilmiyor: iki ffmpeg surumu ayni kareden
    farkli bitstream uretir, yani boyut esitligi beklenemez. Kare
    sayisi, sure, cozunurluk ve LUFS ise kodlayicidan bagimsiz
    olmalidir; sapiyorlarsa resim ya da ses gercekten degismistir.
    """
    bilgi = {}
    try:
        c = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-count_frames", "-show_entries",
             "stream=width,height,duration,nb_read_frames",
             "-of", "json", yol],
            capture_output=True, text=True, check=True)
        a = json.loads(c.stdout)["streams"][0]
        bilgi = {"genislik": a.get("width"), "yukseklik": a.get("height"),
                 "sure_sn": round(float(a.get("duration", 0)), 1)}
        kare = a.get("nb_read_frames")
        if kare not in (None, "N/A"):
            bilgi["kare_sayisi"] = int(kare)
    except Exception:
        return bilgi
    try:
        c = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "info", "-i", yol,
             "-af", "ebur128", "-f", "null", "-"],
            capture_output=True, text=True)
        # Son "I:  -18.5 LUFS" satiri ozetin integrated degeri.
        for satir in reversed(c.stderr.splitlines()):
            s = satir.strip()
            if s.startswith("I:") and "LUFS" in s:
                bilgi["lufs"] = round(float(s.split()[1]), 1)
                break
    except Exception:
        pass
    return bilgi


def _yml_ozeti(yol: str) -> str:
    """Ders dosyasinin sha256'si - onay ANINDAKI hali."""
    import hashlib
    with open(yol, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


BETIK_DIZINI = os.path.dirname(os.path.abspath(__file__))
KOD_DOSYALARI = ("uc_boyut.py", "sinema.py", "sahne_uret.py", "adv_motor.py")


def _kod_ozeti(sahne: str) -> str:
    """Dersin GORUNTUSUNU belirleyen kodun ozeti - onay ANINDAKI hali.

    NEDEN: yml_sha256 onayi METNE bagliyor, resme degil. 22 Aralik'ta
    3B motorun isik hesabi duzeltilip kenar yumusatma eklendi; kuyrukta
    bekleyen dokuz dersin kutuphane kopyasi o anda sessizce yanlis oldu.
    Yayinlanacak video artik onaylanan videoya benzemiyordu ve hicbir
    kontrol bunu soyleyemiyordu - yml_sha256 tertemizdi, cunku metin
    degismemisti. Bu ozet onu soyluyor.

    HANGI DOSYALAR: motor (uc_boyut), son islem (sinema), 2B yardimcilar
    ve ses (sahne_uret), motosiklet modeli (adv_motor) butunuyle; artı
    sahne3b'den YALNIZ bu dersin kendi kare fonksiyonunun govdesi.

    NEDEN sahne3b BUTUNUYLE DEGIL: bu depoya neredeyse her gun yeni bir
    ders ekleniyor ve her ekleme sahne3b'yi degistiriyor. Butun dosyayi
    ozetleseydim her gun butun dersler "kod degismis" derdi; surekli
    calan alarm hic calmayandan beterdir. Olculdu: yeni bir kare
    fonksiyonu eklenince mevcut 39 dersin 39'unun ozeti aynen kaliyor,
    uc_boyut'ta tek satir degisince 39'unun 39'u degisiyor, tek bir
    sahne degisince yalnizca o ders degisiyor.

    BILINEN BOSLUK: sahne3b icindeki ORTAK yardimcilar (motosiklet,
    golge, _palet gibi) bu ozetin disinda - onlar degisirse resim
    degisir ama ozet degismez. Ortak yardimciya dokunan, kuyruktaki
    dersleri elle gozden gecirmeli.
    """
    import ast
    import hashlib
    h = hashlib.sha256()
    for ad in KOD_DOSYALARI:
        yol = os.path.join(BETIK_DIZINI, ad)
        h.update(ad.encode("utf-8"))
        if os.path.exists(yol):
            with open(yol, "rb") as f:
                h.update(f.read())
    govde = ""
    if sahne:
        s3 = os.path.join(BETIK_DIZINI, "sahne3b.py")
        if os.path.exists(s3):
            with open(s3, encoding="utf-8") as f:
                kaynak = f.read()
            satirlar = kaynak.splitlines()
            hedef = "kare_%s3b" % sahne
            for d in ast.parse(kaynak).body:
                if isinstance(d, ast.FunctionDef) and d.name == hedef:
                    govde = "\n".join(satirlar[d.lineno - 1:d.end_lineno])
                    break
    h.update(("|%s|" % (sahne or "")).encode("utf-8"))
    h.update(govde.encode("utf-8"))
    return h.hexdigest()


def onayla(ders_yolu: str, video: str = "") -> dict:
    ders = lesson.yukle(ders_yolu)
    ad = _ad(ders)
    video = video or _son_video(ders) or ""
    if not video or not os.path.exists(video):
        raise SystemExit(f"HATA: {ad} icin render bulunamadi. Once uret.")

    klasor = os.path.join(KUTUPHANE, ad)
    os.makedirs(klasor, exist_ok=True)
    hedef = os.path.join(klasor, f"{ad}.mp4")
    shutil.copy2(video, hedef)

    meta = {
        "klasor": ad,
        "ders_no": ders["no"],
        "slug": ders["slug"],
        "seri": ders["seri"],
        "baslik": ders["baslik"],
        "alt_baslik": ders["alt_baslik"],
        "handle": ders["handle"],
        "video": f"{ad}.mp4",
        "kaynak_render": video,
        # Ders 30'a kadar 30 dersin 30'u ayni muzigi kullaniyordu, bu yuzden
        # kaydetmeye gerek yoktu. 13 Aralik'ta ders 30 aae_yol.mp3'e gecti ve
        # 22-29 bilerek eski muzikte birakildi (AAE'nin karari), yani artik
        # kutuphanede iki farkli ses var. Hangi videonun hangi muzikle
        # onaylandigi meta'da yazmazsa bunu yalnizca sesi dinleyerek
        # anlayabiliyoruz. kaynak_ses de burada: ders 30'da 0,012 (motor
        # ugultusu muzigin nefesini dolduruyordu), oncekilerde 0,035.
        "muzik": ders["muzik"],
        "muzik_ses": ders["muzik_ses"],
        "kaynak_ses": ders["kaynak_ses"],
        "onay_tarihi": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        # YML'in onay ANINDAKI icerik ozeti. Yayinlanan video kutuphanedeki
        # mp4 DEGIL - gunluk akis YML'den yeniden render ediyor - yani YML
        # onaydan sonra degisirse yayinlanan sey onaylanan sey olmaz.
        # 16 Aralik'ta ders 24 ve 25'te tam bu oldu ve hicbir kontrol
        # yakalamadi. sistem_kontrol.py bu ozeti bugunku dosyayla
        # karsilastiriyor. Tarih karsilastirmak ise yaramiyor: dosyalar bu
        # dala bir merge ile geldigi icin git 23 dersi "degismis" gosteriyor.
        "yml_sha256": _yml_ozeti(ders_yolu),
        # Videoyu ureten kodun ozeti. yml_sha256 metni, bu RESMI korur.
        "kod_sha256": _kod_ozeti(ders.get("sahne") or ""),
        "kod_dosyalari": list(KOD_DOSYALARI) + ["sahne3b.py:kare_<sahne>3b"],
        "durum": "onaylandi",
        "adimlar": ders["adimlar"],
        "youtube": ders["youtube"],
        "instagram": ders["instagram"],
    }
    meta.update(_video_bilgisi(hedef))
    with open(os.path.join(klasor, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return meta


def dizini_yaz() -> list:
    """Tek dosyadan tum kutuphane okunabilsin: sosyal medya oturumu bunu
    yoklayarak yeni onay var mi anlar."""
    kayitlar = []
    for yol in sorted(glob.glob(os.path.join(KUTUPHANE, "*", "meta.json"))):
        with open(yol, encoding="utf-8") as f:
            m = json.load(f)
        kayitlar.append({
            "klasor": m["klasor"],
            "ders_no": m["ders_no"],
            "baslik": m["baslik"],
            "video": os.path.join(KUTUPHANE, m["klasor"], m["video"]),
            "meta": os.path.join(KUTUPHANE, m["klasor"], "meta.json"),
            "onay_tarihi": m["onay_tarihi"],
            "durum": m.get("durum", "onaylandi"),
        })
    kayitlar.sort(key=lambda k: k["ders_no"])
    os.makedirs(KUTUPHANE, exist_ok=True)
    with open(os.path.join(KUTUPHANE, DIZIN), "w", encoding="utf-8") as f:
        json.dump({"guncelleme": dt.datetime.now(dt.timezone.utc)
                                   .isoformat(timespec="seconds"),
                   "dersler": kayitlar}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return kayitlar


def main() -> None:
    ap = argparse.ArgumentParser(description="Dersi onayli kutuphaneye al")
    ap.add_argument("ders", nargs="?", help="content/dersler/*.yml")
    ap.add_argument("--video", default="", help="belirli bir mp4 (bos = en yeni render)")
    ap.add_argument("--hepsi", action="store_true", help="render'i olan tum dersler")
    ap.add_argument("--liste", action="store_true", help="kutuphaneyi listele")
    args = ap.parse_args()

    if args.liste:
        for k in dizini_yaz():
            print(f"  {k['ders_no']:>2}  {k['klasor']:<24} {k['onay_tarihi'][:10]}  {k['baslik']}")
        return

    if args.hepsi:
        for yol in lesson.dersleri_bul():
            try:
                ders = lesson.yukle(yol)
            except SystemExit:
                continue
            if _son_video(ders):
                m = onayla(yol)
                print(f"onaylandi: {m['klasor']}")
    elif args.ders:
        m = onayla(args.ders, args.video)
        print(f"onaylandi: {m['klasor']}")
    else:
        ap.print_help()
        return

    dizini_yaz()
    print(f"dizin guncellendi: {os.path.join(KUTUPHANE, DIZIN)}")


if __name__ == "__main__":
    main()
