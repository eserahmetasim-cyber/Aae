#!/usr/bin/env python3
"""Konu cakismasi kontrolu.

Iki icerik fabrikasi ayni kanala uretiyor: bu depo ve D:\\IcerikFabrikasi.
Otekinin kutuphanesi buradan gorunmedigi icin yayinladigi basliklar
content/dis_yayinlar.yml icinde elle tutuluyor. Bu betik dersleri hem
birbirine hem o listeye karsi tarar.

Eslesme anahtar kelime uzerinden, yani KESIN DEGIL: ipucu verir, karari
insan verir. Yanlis pozitif de yanlis negatif de mumkun.

Kullanim:
  python3 scripts/cakisma.py                     # tum dersleri tara
  python3 scripts/cakisma.py --metin "yokusta kalkis debriyaj"
"""

from __future__ import annotations

import argparse
import os
import sys
import unicodedata

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lesson  # noqa: E402

DIS_YOL = "content/dis_yayinlar.yml"


def _sade(metin: str) -> str:
    """Kucuk harfe indirir ve Turkce aksanlari duzler: 'BASINÇ' ile
    'basinc' eslesebilsin."""
    metin = metin.replace("ı", "i").replace("İ", "i").lower()
    ayri = unicodedata.normalize("NFKD", metin)
    return "".join(k for k in ayri if not unicodedata.combining(k))


def dis_yayinlar(yol: str = DIS_YOL) -> dict:
    if not os.path.exists(yol):
        return {"yayinlar": [], "eksik_olabilir": True}
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f) or {"yayinlar": []}


def _ders_metinleri(d: dict) -> tuple:
    """(baslik metni, govde metni).

    Anahtarin NEREDE gectigi onemli. Baslikta/alt baslikta gecen anahtar
    videonun KONUSUDUR; tek bir adim metninde gecen sadece DEGINMEDIR.
    Ders 09 bunu ortaya cikardi: T-CLOCS turunda lastik alti maddeden
    biridir, videonun konusu degildir - eski surum ikisini ayirt
    edemedigi icin dersi "Lastik Basinci" ile cakisiyor sayiyordu."""
    bas = [d["baslik"], d.get("alt_baslik", "")]
    yt = d.get("youtube") or {}
    bas.append(yt.get("baslik", ""))
    govde = [a["metin"] for a in d.get("adimlar", [])]
    return (_sade(" ".join(p for p in bas if p)),
            _sade(" ".join(p for p in govde if p)))


def _gecer(anahtar: str, metin: str, kelimeler: set) -> bool:
    """Tek kelimelik anahtar TAM KELIME eslesmeli. Alt dizi aramasi 'el'
    anahtarini 'elde', 'gelir', 'serit' icinde bulup her dersi isaretliyordu.
    Cok kelimeli anahtarlarda alt dizi aramasi yeterli."""
    a = _sade(anahtar)
    return (a in metin) if " " in a else (a in kelimeler)


def tara(bas_metin: str, govde_metin: str, veri: dict) -> list:
    """[(yayin, baslikta_eslesenler, sadece_govdede_eslesenler)]"""
    def kel(m):
        return {k.strip(".,:;!?·—-()") for k in m.split()}

    bas_kel, govde_kel = kel(bas_metin), kel(govde_metin)
    bulunan = []
    for y in veri.get("yayinlar", []):
        konu, deginme = [], []
        for a in y.get("anahtarlar", []):
            if _gecer(a, bas_metin, bas_kel):
                konu.append(a)
            elif _gecer(a, govde_metin, govde_kel):
                deginme.append(a)
        if konu or deginme:
            bulunan.append((y, konu, deginme))
    return bulunan


# Seride her derste gecen kelimeler. Bunlar ortak olunca cakisma degil;
# "motosiklet" iki baslikta geciyor diye iki ders ayni konu olmaz.
GECIS = {
    "ve", "ile", "bir", "bu", "o", "da", "de", "mi", "mu", "ne", "icin",
    "gibi", "ama", "yok", "var", "olur", "olmaz", "nasil", "neden",
    "kadar", "daha", "cok", "az", "en", "her", "hic", "sen", "seni",
    "senin", "sana", "yol", "okulu", "yolu", "shorts", "motosiklet",
    "motor", "surus", "surucu", "sur", "mu", "mi", "degil", "yapilir",
    # Sayi sozcukleri serinin baslik kalibinda cok geciyor ("Iki Itis,
    # Tek Karar" / "Iki Kisi, Tek Denge") ve tek baslarina konu
    # tasimiyorlar. Ikili olarak ("iki hamle") yine yakalaniyorlar.
    "iki", "tek", "uc", "dort", "bes", "ilk", "son",
}


def _konu_kelimeleri(metin: str) -> set:
    """Baslik metninden konu tasiyan kelimeler. Gecis kelimeleri ve
    iki harften kisa olanlar atilir."""
    kel = {k.strip(".,:;!?·—-()\"'#|") for k in _sade(metin).split()}
    return {k for k in kel if len(k) > 2 and k not in GECIS}


def _ikililer(metin: str) -> set:
    """Ardisik kelime ciftleri. 'u donusu' tek basina 'u' ve 'donusu'den
    cok daha guclu bir isaret; ders 07 ile 40 tam burada yakalaniyor."""
    kel = [k.strip(".,:;!?·—-()\"'#|") for k in _sade(metin).split()]
    kel = [k for k in kel if k]
    return {"%s %s" % (kel[i], kel[i + 1])
            for i in range(len(kel) - 1)
            # IKI kelimesi de anlamli olmali. "ister yol" ikilisi ders
            # 15 ile 40'i eslestirmisti; "yol" gecis kelimesi, rastlanti.
            if kel[i] not in GECIS and kel[i + 1] not in GECIS}


def kendi_dersler(klasor: str = "content/dersler") -> list:
    """(dosya adi, ders sozlugu) listesi."""
    cikti = []
    for ad in sorted(os.listdir(klasor)):
        if not ad.endswith(".yml") or not ad[0].isdigit():
            continue
        try:
            cikti.append((ad, lesson.yukle(os.path.join(klasor, ad))))
        except Exception as hata:              # bozuk dosya sessizce
            print("UYARI: %s okunamadi: %s" % (ad, hata))  # gecilmesin
    return cikti


def kendi_tara(aday: dict, hepsi: list) -> list:
    """Adayi KENDI derslerimizle karsilastirir.

    NEDEN VAR: cakisma.py uzun sure yalnizca content/dis_yayinlar.yml'a
    bakiyordu, yani baska kanallarin videolarina. Kendi 39 dersimize hic
    bakmiyordu. Ders 40 yazilirken ortaya cikti: ders 07'nin YouTube
    basligi "Dusuk Hizda Manevra: U Donusu Nasil Yapilir" ve 28 Kasim'da
    YAYINLANMIS. Tarayici onu gormedi, cunku kendi listemize bakmiyordu.

    Donen her satir: (dosya, ortak_ikililer, ortak_kelimeler, nerede)
    nerede "baslik" ise iki dersin KONUSU ortak; "govde" ise yalnizca
    deginme var."""
    a_bas, a_govde = _ders_metinleri(aday)
    a_bas_k, a_bas_i = _konu_kelimeleri(a_bas), _ikililer(a_bas)
    a_tum_k = a_bas_k | _konu_kelimeleri(a_govde)
    bulunan = []
    a_kimlik = aday.get("slug")
    if not a_kimlik:
        raise ValueError("adayin slug'i yok: kendini atlama yapilamaz")
    for ad, d in hepsi:
        if not d.get("slug"):
            raise ValueError("%s dosyasinin slug'i yok" % ad)
        if d["slug"] == a_kimlik:
            continue
        b_bas, b_govde = _ders_metinleri(d)
        b_bas_k, b_bas_i = _konu_kelimeleri(b_bas), _ikililer(b_bas)
        ortak_i = sorted(a_bas_i & b_bas_i)
        ortak_k = sorted(a_bas_k & b_bas_k)
        if ortak_i or len(ortak_k) >= 2:
            bulunan.append((ad, d, ortak_i, ortak_k, "baslik"))
            continue
        govde_k = sorted(a_tum_k & _konu_kelimeleri(b_govde))
        if len(govde_k) >= 3:
            bulunan.append((ad, d, [], govde_k, "govde"))
    return bulunan


def _oz_sinama() -> int:
    """Kontrol gercekten calisiyor mu? Sahte derslerle dogrular."""
    def sahte(no, slug, baslik, yt, adim):
        return {"no": no, "slug": slug, "baslik": baslik, "alt_baslik": "",
                "youtube": {"baslik": yt},
                "adimlar": [{"metin": m} for m in adim]}

    a = sahte(90, "a", "U Dönüşü Kaç Metre", "U Dönüşü Kaç Metre İster",
              ["dönüş yarıçapı"])
    ayni = sahte(91, "b", "Düşük Hızda Manevra",
                 "Düşük Hızda Manevra: U Dönüşü Nasıl Yapılır", ["debriyaj"])
    baska = sahte(92, "c", "Yan Rüzgâr ve TIR", "Yan Rüzgâr ve TIR | Yol Okulu",
                  ["rüzgâr"])
    dusen = 0
    if not kendi_tara(a, [("ayni.yml", ayni)]):
        print("  SINAMA DUSTU: ayni konuyu yakalamadi"); dusen += 1
    if kendi_tara(a, [("baska.yml", baska)]):
        print("  SINAMA DUSTU: alakasiz derse yanlis alarm"); dusen += 1
    if kendi_tara(a, [("kendi.yml", dict(a))]):
        print("  SINAMA DUSTU: dersi kendisiyle esledi"); dusen += 1
    try:
        kendi_tara(a, [("slugsuz.yml", {"baslik": "x", "adimlar": []})])
        print("  SINAMA DUSTU: slugsuz dosyada sessizce gecti"); dusen += 1
    except ValueError:
        pass
    print("  oz sinama: %s" % ("temiz" if not dusen else "%d dustu" % dusen))
    return dusen


def main() -> int:
    ap = argparse.ArgumentParser(description="Konu cakismasi kontrolu")
    ap.add_argument("--metin", default="", help="ders yerine serbest metin tara")
    ap.add_argument("--kendi", default="",
                    help="bir ders YAML'i: KENDI derslerimizle karsilastir")
    args = ap.parse_args()

    if args.kendi:
        aday = lesson.yukle(args.kendi)
        hepsi = kendi_dersler()
        bulunan = kendi_tara(aday, hepsi)
        print("KENDI DERSLERIMIZLE KARSILASTIRMA · %d ders tarandi\n"
              % len(hepsi))
        if _oz_sinama():
            print("\n  KONTROL BOZUK: sonuca guvenme.")
            return 3
        print()
        if not bulunan:
            print("  temiz: baslik duzeyinde ortak konu yok.")
            return 0
        kod = 0
        for ad, d, ikili, kel, nerede in bulunan:
            yt = (d.get("youtube") or {}).get("baslik", "")
            isaret = "KONU ORTAK" if nerede == "baslik" else "deginme"
            print("  [%s] %s — %s" % (isaret, ad, d["baslik"]))
            if yt:
                print("      YouTube: %s" % yt)
            if ikili:
                print("      ortak ikili: %s" % ", ".join(ikili))
            if kel:
                print("      ortak kelime: %s" % ", ".join(kel))
            print()
            if nerede == "baslik":
                kod = 2
        print("  Bu bir YASAK degil, bir UYARI: ayni konuya baska bir")
        print("  soruyla donmek mesru. Karari insan verir.")
        return kod

    veri = dis_yayinlar()
    if veri.get("eksik_olabilir"):
        print("UYARI: dis yayin listesi eksik olabilir "
              f"(kaynak: {veri.get('kaynak', 'bilinmiyor')}).\n")

    if args.metin:
        bulunan = tara(_sade(args.metin), "", veri)
        for y, konu, _ in bulunan:
            print(f"  ! '{y['baslik']}' ({y['tarih']}, {y['durum']}) "
                  f"— ortak: {', '.join(konu)}")
        if not bulunan:
            print("  temiz: dis yayinlarla ortak anahtar yok.")
        # BOS "return" IDI, yani sys.exit(None) -> kod 0. Dun ders
        # dosyasi yoluna cikis kodu eklerken bu YOLU saymamisim:
        # ayni baslik --metin ile 0, ders dosyasindan 2 donuyordu.
        # --metin tam da yeni ders yazmadan once aday basligi denemek
        # icin var, yani sessiz sifirin en pahaliya patlayacagi yer.
        # Burada "bulunan" doluysa hepsi KONU cakismasidir: govde
        # metni bos oldugu icin deginme listesi hep bos kaliyor
        # (olctum: uc ornekte de deginmesi dolu olan 0). Yine de
        # dogrudan konuya bakiyorum, varsayima degil.
        return 2 if any(konu for _, konu, _ in bulunan) else 0

    dersler = []
    for yol in sorted(lesson.dersleri_bul()):
        try:
            dersler.append(lesson.yukle(yol))
        except Exception:
            continue

    sorun = 0
    print("DIS YAYINLARLA KARSILASTIRMA")
    print("  !  baslikta ortak anahtar  -> konu cakismasi")
    print("  ~  yalnizca bir adimda     -> deginme, cakisma degil")
    for d in dersler:
        bulunan = tara(*_ders_metinleri(d), veri)
        if not bulunan:
            continue
        konulu = [b for b in bulunan if b[1]]
        if konulu:
            sorun += 1
        print(f"\n  Ders {d['no']:02d} · {d['baslik']}")
        for y, konu, deginme in bulunan:
            isaret = "!" if konu else "~"
            ortak = ", ".join(konu or deginme)
            print(f"    {isaret} '{y['baslik']}' ({y['tarih']}, {y['durum']}) "
                  f"— ortak: {ortak}")
    if not sorun:
        print("\n  KONU CAKISMASI YOK.")

    print("\nDERSLER ARASI TEKRAR")
    ikili = 0
    for i, a in enumerate(dersler):
        for b in dersler[i + 1:]:
            ortak = set(_sade(a["baslik"]).split()) & set(_sade(b["baslik"]).split())
            ortak = {k for k in ortak if len(k) > 4}
            if ortak:
                ikili += 1
                print(f"  ? {a['no']:02d} ve {b['no']:02d} — ortak: "
                      f"{', '.join(sorted(ortak))}")
    if not ikili:
        print("  temiz.")

    # CIKIS KODU. Bu satir yoktu: betik konu cakismasini bulup ekrana
    # "!" ile basiyor ama her zaman 0 donuyordu. Ders 37'de tam bu
    # yuzden yanildim - cikti uzundu, "tail" ile baktim, "!" satiri
    # gorunmedi, cikis koduna guvenip "cakisma yok" dedim. Oysa
    # sistem_kontrol.py ayni veriden kod 2 uretiyordu.
    # Yalniz KONU cakismasi (!) durduruyor; "~" deginme ve dersler
    # arasi "?" baslik benzerligi uyari olarak kaliyor.
    return 2 if sorun else 0


if __name__ == "__main__":
    sys.exit(main())
