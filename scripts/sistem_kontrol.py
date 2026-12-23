#!/usr/bin/env python3
"""
sistem_kontrol.py
-------------------------------------------------------------------
AAE oturum sisteminin tek denetim noktasi.

Alti oturum ayni kanala calisiyor ve birbirlerini goremiyorlar. Bu betik
depodaki kayitlara bakip "kim ne yapmis, nerede cakisma var" sorusunu tek
ekranda cevaplar.

  python3 scripts/sistem_kontrol.py            tam rapor
  python3 scripts/sistem_kontrol.py --kisa      yalniz uyarilar
  python3 scripts/sistem_kontrol.py --platform instagram

Cikis kodu: 0 temiz, 1 uyari var, 2 CAKISMA var.
-------------------------------------------------------------------
"""
from __future__ import annotations

import argparse
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cakisma  # noqa: E402
import lesson  # noqa: E402
import yayin_sirasi as ys  # noqa: E402

OTURUM_YOLU = "content/oturumlar.yml"

AG, SARI, KIRMIZI, YESIL, SON = "\033[90m", "\033[33m", "\033[31m", "\033[32m", "\033[0m"


def _renk(metin, kod):
    return f"{kod}{metin}{SON}" if sys.stdout.isatty() else metin


class Rapor:
    def __init__(self):
        self.uyari, self.cakisma = [], []

    def u(self, metin):
        self.uyari.append(metin)

    def c(self, metin):
        self.cakisma.append(metin)

    def kod(self):
        return 2 if self.cakisma else (1 if self.uyari else 0)


def oturumlari_oku(yol=OTURUM_YOLU):
    if not os.path.exists(yol):
        return None
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def baslik(metin):
    print(f"\n{_renk('━━ ' + metin, AG)}")


def platform_tablosu(veri, dersler, r):
    """Hangi ders hangi platformda yayinlanmis — ve iki kuyruk ne kadar ayrismis."""
    baslik("YAYIN DURUMU")
    yt = ys.yapilanlar(veri, "youtube")
    ig = ys.yapilanlar(veri, "instagram")
    print(f"  {'ders':<28} {'YOUTUBE':<13} INSTAGRAM")
    for d in dersler:
        a = ys._anahtar(d["dosya"])
        y = yt[a]["tarih"][:10] if a in yt else "-"
        g = ig[a]["tarih"][:10] if a in ig else "-"
        print(f"  {a:<28} {y:<13} {g}")
    print()
    for pl, tab in (("youtube", yt), ("instagram", ig)):
        kalan = [d for d in dersler if ys._anahtar(d["dosya"]) not in tab]
        print(f"  {pl:<10}: {len(tab)} yayinda, {len(kalan)} sirada")

    # Iki platform ne kadar ayrismis
    fark = set(yt) ^ set(ig)
    if fark:
        r.u(f"iki platform {len(fark)} derste ayrismis durumda "
            f"(birinde yayinda, otekinde degil) — bu normal olabilir, "
            f"ama kasitli mi diye bak")
    return yt, ig


def ayni_ders_iki_kez(veri, r):
    """Ayni derse ayni platformda birden fazla kayit."""
    baslik("CIFT YAYIN KONTROLU")
    sayac = {}
    for k in veri.get("yayinlananlar", []):
        for pl in ys.PLATFORMLAR:
            if k.get(pl):
                sayac.setdefault((k["ders"], pl), []).append(k.get("tarih", "?"))
    cift = {k: v for k, v in sayac.items() if len(v) > 1}
    if cift:
        for (ders, pl), tarihler in cift.items():
            r.c(f"{ders} {pl} platformunda {len(tarihler)} kez kayitli: "
                f"{', '.join(t[:10] for t in tarihler)}")
        print(f"  {_renk('CAKISMA', KIRMIZI)}: {len(cift)} ders iki kez yayinlanmis")
    else:
        print(f"  {_renk('temiz', YESIL)} — hicbir ders ayni platformda iki kez yok")


def platform_sahipligi(otr, r):
    """Her platformun tek sahibi var mi, yasaklar yerinde mi."""
    baslik("PLATFORM SAHIPLIGI")
    if not otr:
        r.u(f"{OTURUM_YOLU} yok — oturum kayit defteri olmadan sahiplik denetlenemez")
        print(f"  {_renk('kayit defteri yok', SARI)}")
        return
    for ad, p in (otr.get("platformlar") or {}).items():
        sahip = p.get("sahip", "?")
        dg = p.get("dogrulama", "?")
        im = _renk("dogrulandi", YESIL) if dg == "dogrulandi" else _renk(dg, SARI)
        print(f"  {ad:<12} sahip: {sahip}")
        print(f"  {'':<12} kayit: {p.get('kayit', '?')}   [{im}]")
        if p.get("yasak"):
            print(f"  {'':<12} {_renk('YASAK: ' + ' '.join(p['yasak'].split()), SARI)}")
        if dg != "dogrulandi":
            r.u(f"platform '{ad}' sahipligi dogrulanmamis ({dg})")


def oturum_listesi(otr, r):
    baslik("OTURUMLAR")
    if not otr:
        return
    for o in otr.get("oturumlar") or []:
        ul = "ulasilabilir" if o.get("ulasilabilir") else "ULASILAMAZ"
        dg = o.get("dogrulama", "?")
        im = _renk(ul, YESIL if o.get("ulasilabilir") else SARI)
        print(f"  {o['ad']:<42} {im}  [{dg}]")
        print(f"  {'':<42} {_renk(o.get('isi', ''), AG)}")
        if dg != "dogrulandi":
            r.u(f"oturum '{o['ad']}' tanimi dogrulanmamis — kendisi teyit etmeli")
    ulasilmaz = [o["ad"] for o in (otr.get("oturumlar") or [])
                 if not o.get("ulasilabilir")]
    if ulasilmaz:
        r.u(f"{len(ulasilmaz)} oturuma mesaj atilamiyor "
            f"({', '.join(ulasilmaz)}) — koordinasyon yalnizca bu depo uzerinden")


def konu_cakismasi(r):
    baslik("KONU CAKISMASI (dis yayinlarla)")
    veri = cakisma.dis_yayinlar()
    if veri.get("eksik_olabilir"):
        r.u(f"dis yayin listesi EKSIK OLABILIR (kaynak: {veri.get('kaynak','?')}) "
            f"— cakisma kontrolu ancak bu liste kadar guvenilir")
    sorun = 0
    for yol in sorted(lesson.dersleri_bul()):
        try:
            d = lesson.yukle(yol)
        except Exception:
            continue
        for y, konu, deginme in cakisma.tara(*cakisma._ders_metinleri(d), veri):
            if konu:
                sorun += 1
                r.c(f"ders {d['no']:02d} '{d['baslik']}' ile "
                    f"'{y['baslik']}' ({y['tarih']}) ayni konu: {', '.join(konu)}")
    print(f"  {_renk('temiz', YESIL) if not sorun else _renk(str(sorun) + ' CAKISMA', KIRMIZI)}")


KABUL_YOLU = "content/cakisma_kabul.yml"


def kabul_edilen_ciftler(yol=KABUL_YOLU):
    """{(kucuk_no, buyuk_no): sebep}. Sebebi olmayan satir kabul sayilmaz."""
    if not os.path.exists(yol):
        return {}, ["%s yok" % yol]
    with open(yol, encoding="utf-8") as f:
        veri = yaml.safe_load(f) or {}
    kabul, eksik = {}, []
    for c in veri.get("ciftler", []):
        d = c.get("dersler") or []
        if len(d) != 2:
            eksik.append("bozuk cift: %r" % (d,))
            continue
        if not (c.get("sebep") or "").strip():
            eksik.append("ders %s-%s kabulunde sebep yok" % tuple(d))
            continue
        kabul[tuple(sorted(int(x) for x in d))] = c["sebep"].strip()
    return kabul, eksik


def kendi_cakismasi(r):
    """Derslerimiz BIRBIRIYLE cakisiyor mu.

    NEDEN AYRI BIR KONTROL: konu_cakismasi yalnizca BASKA kanallarin
    videolarina bakiyor. Kendi serimize hic bakmiyordu ve bu, ders 40
    yazilirken ortaya cikti: ders 07'nin YouTube basligi "Dusuk Hizda
    Manevra: U Donusu Nasil Yapilir" ve yayinlanmis. Tarayiciyi yazmak
    yetmez, CAGIRMAK gerekiyor - yoksa bosluk bir sonraki derste yine
    acilir.

    Isaret UYARI, cakisma degil: ayni manevraya baska bir soruyla
    donmek mesru. Istenen sey bakilmis olmasi; karar content/
    cakisma_kabul.yml'de sebebiyle yaziliyor."""
    baslik("KONU CAKISMASI (kendi derslerimizle)")
    try:
        hepsi = cakisma.kendi_dersler()
    except Exception as hata:
        r.u("kendi ders taramasi yapilamadi: %s" % hata)
        return
    kabul, eksik = kabul_edilen_ciftler()
    for e in eksik:
        r.u("cakisma kabul defteri: %s" % e)

    adlar = {}
    gorulen, yeni = set(), 0
    for ad, d in hepsi:
        try:
            adlar[int(d["no"])] = d["baslik"]
            for b_ad, b, ikili, kel, nerede in cakisma.kendi_tara(d, hepsi):
                if nerede != "baslik":
                    continue
                adlar[int(b["no"])] = b["baslik"]
                cift = tuple(sorted((int(d["no"]), int(b["no"]))))
                if cift in gorulen:
                    continue
                gorulen.add(cift)
                if cift in kabul:
                    continue
                yeni += 1
                r.u("ders %02d '%s' ile ders %02d '%s' ayni konu "
                    "(ortak: %s) - bakilmadi. Karar verip %s'e yaz."
                    % (cift[0], adlar.get(cift[0], "?"),
                       cift[1], adlar.get(cift[1], "?"),
                       ", ".join(ikili or kel), KABUL_YOLU))
        except Exception as hata:
            r.u("ders %s taranamadi: %s" % (ad, hata))

    # "Artik cakismiyor" demek icin IKI dersin de burada olmasi lazim.
    # Yayin dalinda prova ederken cikti: ders 40 oraya henuz gitmemisti
    # ve kontrol "7-40 satiri silinebilir" diyordu. Silinseydi, ders 40
    # vardiginda karar kaybolmus olacakti. Eksik ders sessizlik sebebi.
    mevcut = {int(d["no"]) for _, d in hepsi if d.get("no") is not None}
    for c in sorted(set(kabul) - gorulen):
        if not set(c) <= mevcut:
            continue
        r.u("cakisma kabul defterinde artik cakismayan cift: %s-%s "
            "(satiri silinebilir)" % c)
    print("  %d cift isaretlendi · %d'i karara baglanmis · %s"
          % (len(gorulen), len(gorulen) - yeni,
             _renk("temiz", YESIL) if not yeni
             else _renk("%d BAKILMAMIS" % yeni, KIRMIZI)))


def kutuphane_tutarliligi(dersler, r):
    """Onaylanmis derslerle kutuphane ortusuyor mu."""
    baslik("KUTUPHANE TUTARLILIGI")
    idx = "library/approved/index.json"
    if not os.path.exists(idx):
        r.u(f"{idx} yok")
        print(f"  {_renk('dizin yok', SARI)}")
        return
    import json
    with open(idx, encoding="utf-8") as f:
        kayit = json.load(f)
    onayli = {k["klasor"] for k in kayit.get("dersler", [])}
    ders_ad = {ys._anahtar(d["dosya"]) for d in dersler}
    eksik = ders_ad - onayli
    fazla = onayli - ders_ad
    print(f"  ders dosyasi: {len(ders_ad)}   onayli video: {len(onayli)}")
    if eksik:
        r.u(f"onaylanmamis ders: {', '.join(sorted(eksik))}")
    if fazla:
        r.u(f"kutuphanede olup ders dosyasi olmayan: {', '.join(sorted(fazla))}")
    if not eksik and not fazla:
        print(f"  {_renk('temiz', YESIL)}")


# ONAY SURUKLENMESI
# =================
# Sozlesme (library/approved/_SOZLESME.md md.5) "ders yeniden uretilirse
# onay_tarihi yenilenir" diyor, ama onaydan SONRA yapilan mekanik
# duzeltmeleri hic konusmamis. 16 Aralik'ta tam bu bosluga dustuk:
# YouTube API acili parantez kabul etmedigi icin 24 ve 25'in metnini
# duzelttim, onay_tarihi yenilenmedi, kimse fark etmedi. Yarin
# yayinlanacak ders 24, onaylanandan farkli bir aciklamayla cikacakti -
# ve bunu bana paylasim tarafi soyledi, kendi kontrollerim degil.
#
# ILK DENEMEM YANLISTI: tarih karsilastirdim (YML'in son commit tarihi
# vs onay_tarihi). 26 ders isaretledi, 24'u YANLIS POZITIFTI. Sebep:
# 975a040 bir MERGE commit'i; dosyalar bu dala o merge ile geldigi icin
# git onlari "25 Kasim'da degismis" gosteriyor, oysa icerikleri
# degismemis. Bu depoda tarih, icerik degisikliginin kaniti degil.
#
# Dogrusu: ICERIGIN kendisini karsilastirmak. onayla.py artik onay
# aninda YML'in sha256'sini meta.json'a yaziyor; buradaki kontrol o
# ozeti bugunku dosyayla karsilastiriyor. Tarih yok, git yok, merge
# yanilgisi yok.
#
# Ozeti olmayan eski dersler "olculemiyor" diye gecer - uydurmak yerine
# bilmedigimizi soyluyoruz. Bilinen iki suruklenme asagida yazili.
BILINEN_SURUKLENME = {
    "24-kamber": "16 Ara: YouTube acili parantez kabul etmiyor, metin "
                 "duzeltildi (beta > 0 -> beta arti ise). Anlam ayni.",
    "25-cizgi": "16 Ara: ayni mekanik duzeltme. Anlam ayni.",
}


def yml_ozeti(yol):
    """YML dosyasinin sha256'si. Onay aninda kaydedilir, sonra karsilastirilir."""
    import hashlib
    with open(yol, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def onay_suruklenmesi(dersler, r):
    """YML onaydan SONRA degismis mi - ICERIK ozetiyle.

    Yayinlanan video kutuphanedeki mp4 DEGIL: gunluk akis
    content/dersler/<ders>.yml'den yeniden render ediyor. Yani YML onay
    anindakinden farkliysa, yayinlanacak sey onaylanan sey degildir.
    """
    baslik("ONAY SURUKLENMESI (YML onaydan sonra degisti mi)")
    import json
    idx = "library/approved/index.json"
    if not os.path.exists(idx):
        print(f"  {_renk('kutuphane yok - atlandi', SARI)}")
        return
    with open(idx, encoding="utf-8") as f:
        kayit = json.load(f)
    olculemeyen, suruklenen, temiz = [], [], 0
    for k in kayit.get("dersler", []):
        ad = k["klasor"]
        yml = os.path.join("content", "dersler", ad + ".yml")
        meta = os.path.join("library", "approved", ad, "meta.json")
        if not os.path.exists(yml) or not os.path.exists(meta):
            continue
        with open(meta, encoding="utf-8") as f:
            m = json.load(f)
        bekleyen = m.get("yml_sha256")
        if not bekleyen:
            olculemeyen.append(ad)
            continue
        if yml_ozeti(yml) != bekleyen:
            suruklenen.append(ad)
        else:
            temiz += 1
    print(f"  ozeti olan ve eslesen: {temiz}   ozeti olmayan: {len(olculemeyen)}")
    for ad in suruklenen:
        print(f"  {_renk('SURUKLENME', SARI)}  {ad}: YML onay anindakinden farkli")
        r.u(f"{ad}: YML onaydan sonra degismis - yayinlanacak metin onaylanan metin degil")
    if olculemeyen:
        print(f"  {_renk('olculemiyor', SARI)}  ozet yok (onay bu kontrolden onceydi): "
              f"{len(olculemeyen)} ders")
    if BILINEN_SURUKLENME:
        print("  bilinen ve kabul edilmis suruklenmeler:")
        for ad, neden in sorted(BILINEN_SURUKLENME.items()):
            print(f"    {ad:<12} {neden}")
    if not suruklenen:
        print(f"  {_renk('ozeti olan derslerde suruklenme yok', YESIL)}")


def kod_suruklenmesi(dersler, r):
    """Kutuphane kopyasi, onay anindaki KODLA mi uretilmis.

    onay_suruklenmesi YML'i, yani METNI koruyor. Bu RESMI koruyor.

    22 Aralik'ta ogrenildi: 3B motorun isik hesabi duzeltilip kenar
    yumusatma eklendi. Kuyrukta bekleyen dokuz dersin kutuphane kopyasi
    o anda sessizce yanlis oldu - yayinlanacak video artik onaylanan
    videoya benzemiyordu. Hicbir kontrol bunu soyleyemedi, cunku
    yml_sha256 tertemizdi: metin degismemisti ki.

    Gunluk akis kutuphanedeki mp4'u YUKLEMIYOR, yayin aninda yeniden
    render ediyor. O yuzden kodun degismesi, yayinlanacak seyin
    degismesi demek.

    1-30 arasi derslerde ozet YOK ve olmayacak: onlar eski kodla
    uretildi, bugunun ozetini yazmak yalan olurdu. Onlar "olculemiyor"
    sayiliyor - bilmemek, yanlis bilmekten iyidir.
    """
    baslik("KOD SURUKLENMESI (kutuphane kopyasi onay anindaki kodla mi)")
    import json
    import sys as _sys
    _sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
    try:
        import onayla
    except Exception as e:
        print(f"  {_renk('olculemiyor', SARI)}  onayla.py yuklenemedi: {e}")
        r.u("kod suruklenmesi olculemedi - onayla.py yuklenemedi")
        return
    if not hasattr(onayla, "_kod_ozeti"):
        print(f"  {_renk('olculemiyor', SARI)}  onayla.py'de _kod_ozeti yok")
        r.u("kod suruklenmesi olculemedi - onayla.py'de _kod_ozeti yok")
        return
    idx = "library/approved/index.json"
    if not os.path.exists(idx):
        print(f"  {_renk('kutuphane yok - atlandi', SARI)}")
        return
    with open(idx, encoding="utf-8") as f:
        kayit = json.load(f)
    olculemeyen, suruklenen, temiz = [], [], 0
    for k in kayit.get("dersler", []):
        ad = k["klasor"]
        meta = os.path.join("library", "approved", ad, "meta.json")
        yml = os.path.join("content", "dersler", ad + ".yml")
        if not os.path.exists(meta) or not os.path.exists(yml):
            continue
        with open(meta, encoding="utf-8") as f:
            m = json.load(f)
        bekleyen = m.get("kod_sha256")
        if not bekleyen:
            olculemeyen.append(ad)
            continue
        try:
            d = ys.yukle(yml) if hasattr(ys, "yukle") else None
            sahne = (d.get("sahne") if isinstance(d, dict) else None) or ""
        except Exception:
            sahne = ""
        if not sahne:
            import yaml as _y
            with open(yml, encoding="utf-8") as f:
                sahne = (_y.safe_load(f) or {}).get("sahne") or ""
        if onayla._kod_ozeti(sahne) != bekleyen:
            suruklenen.append(ad)
        else:
            temiz += 1
    print(f"  ozeti olan ve eslesen: {temiz}   ozeti olmayan: {len(olculemeyen)}")
    for ad in suruklenen:
        print(f"  {_renk('KOD DEGISMIS', SARI)}  {ad}: kutuphane kopyasi eski kodla uretilmis")
        r.u(f"{ad}: onaydan sonra kod degismis - yayinlanacak video onaylanan video degil, "
            f"yeniden render edilip onaylanmali")
    if olculemeyen:
        print(f"  {_renk('olculemiyor', SARI)}  kod ozeti yok (onay bu kontrolden onceydi): "
              f"{len(olculemeyen)} ders")
    if not suruklenen:
        print(f"  {_renk('ozeti olan derslerde kod suruklenmesi yok', YESIL)}")


def main():
    ap = argparse.ArgumentParser(description="AAE oturum sistemi denetimi")
    ap.add_argument("--kisa", action="store_true", help="yalniz uyari ve cakismalar")
    ap.add_argument("--platform", default="youtube", choices=ys.PLATFORMLAR)
    args = ap.parse_args()

    r = Rapor()
    otr = oturumlari_oku()
    veri = ys.kaydi_oku()
    dersler = ys.dersler()

    if not args.kisa:
        print(_renk("AAE SISTEM KONTROLU", AG))
        if otr:
            print(_renk(f"kayit defteri: {OTURUM_YOLU} ({otr.get('guncelleme','?')})", AG))
        platform_sahipligi(otr, r)
        oturum_listesi(otr, r)
        platform_tablosu(veri, dersler, r)
        ayni_ders_iki_kez(veri, r)
        kutuphane_tutarliligi(dersler, r)
        onay_suruklenmesi(dersler, r)
        kod_suruklenmesi(dersler, r)
        konu_cakismasi(r)
        kendi_cakismasi(r)
    else:
        platform_sahipligi(otr, Rapor())
        ayni_ders_iki_kez(veri, r)
        # --kisa'da DA calismali: gunluk yayin akisi bu betigi tam bu
        # modda cagiriyor (gunluk-yayin.yml, "Sistem denetimi" adimi,
        # `python3 scripts/sistem_kontrol.py --kisa`). Ilk yazdigimda
        # yalniz tam moda koymustum, yani kontrol tam olmasi gereken
        # yerde hic calismiyordu. Bugunun altinci vakasi: kontrol
        # vardi, dogru seyi olcuyordu, ama olcmesi gereken yerde
        # degildi.
        onay_suruklenmesi(dersler, r)
        kod_suruklenmesi(dersler, r)
        konu_cakismasi(r)
        kendi_cakismasi(r)

    baslik("SONUC")
    for c in r.cakisma:
        print(f"  {_renk('CAKISMA', KIRMIZI)}  {c}")
    for u in r.uyari:
        print(f"  {_renk('uyari  ', SARI)}  {u}")
    if not r.cakisma and not r.uyari:
        print(f"  {_renk('sistem temiz', YESIL)}")
    print()
    sys.exit(r.kod())


if __name__ == "__main__":
    main()
