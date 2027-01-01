# -*- coding: utf-8 -*-
"""Kutuphanedeki derslerin TikTok metin setini uretir.

NEDEN: videolar zaten 1080x1920 ve 55 saniye - TikTok'un formati.
Eksik olan tek sey metin. Bu betik her ders icin dort parca uretiyor:
kanca, kisa baslik, etiketler ve ILK YORUM.

NEDEN ILK YORUM AYRI: bu serinin degeri olculen sayilarda ve
bunlarin SINIRLARINDA. YouTube aciklamasi 2600-4700 karakter ve
kaynaklar orada duruyor. Bir TikTok basliginda o kadar metin
durmaz; duracagini varsayip sikistirsam cekinceler dusecekti.
Ayri bir ilk yorum olarak verilince kaynak ve "olculmeyen" notu
videoyla birlikte gidiyor.

BASLIK NEDEN 150 KARAKTER: TikTok'un guncel siniri bu oturumdan
DOGRULANAMIYOR - developers.tiktok.com dahil uc alan adi da ag
ayarinda kapali (403). Egitimden hatirladigim rakami gercekmis
gibi yazmak yanlis olur. 150, her platformda kesilmeden duran
muhafazakar bir sinir; dogru rakam ogrenilince buyutulebilir.

CIKTI: docs/tiktok-seti.md - elle yuklerken kopyalanacak.
"""
import io
import json
import os
import re
import sys
import unicodedata

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASLIK_SINIR = 150
EN_AZ_ETIKET = 4
CIKTI = os.path.join(KOK, "docs", "tiktok-seti.md")

# Her derste bulunacak sabit etiketler - kanal kimligi
SABIT = ["motosiklet", "yolokulu", "aae"]


def _ham_metin(klasor):
    """YAML'in HAM metni - kaynaklar basliktaki YORUM satirlarinda ve
    yaml.safe_load onlari atiyor."""
    yol = os.path.join(KOK, "content", "dersler", klasor + ".yml")
    if not os.path.exists(yol):
        return ""
    with io.open(yol, encoding="utf-8") as f:
        return f.read()


def _yml(klasor):
    import yaml
    yol = os.path.join(KOK, "content", "dersler", klasor + ".yml")
    if not os.path.exists(yol):
        return None
    with io.open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def etiket(s):
    """'u dönüşü' -> '#udonusu'. TikTok Turkce harfi kabul ediyor ama
    bosluk kabul etmiyor; ayrica aramada ASCII hali daha cok tutuyor."""
    s = s.strip().lower()
    s = (s.replace("ı", "i").replace("ğ", "g").replace("ü", "u")
          .replace("ş", "s").replace("ö", "o").replace("ç", "c"))
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "#" + re.sub(r"[^a-z0-9]", "", s)


def kanca(caption):
    """Instagram basliginin ilk CUMLESI.

    ILK DENEME YANLISTI: ilk SATIRI aliyordum. Instagram basligi
    sarmalanmis metin, yani ilk satir cogu zaman cumlenin ortasinda
    bitiyor. 41 dersin 3'unde baslik virgulle kesiliyordu:
    "Virajda ilk yonettigin sey gidon degil," gibi. Satir sonlari
    birlestirilip ilk cumle aliniyor."""
    metin = caption.strip().split("\n\n")[0]          # ilk paragraf
    metin = re.sub(r"\s*\n\s*", " ", metin).strip()    # satir sonlarini birlestir
    m = re.search(r"^(.+?[.!?])(\s|$)", metin)
    return (m.group(1) if m else metin).strip()


def kisa_baslik(d):
    """TikTok basligi: kanca, BASLIK_SINIR icinde."""
    c = str((d.get("instagram") or {}).get("caption") or "")
    k = kanca(c) or str(d.get("baslik") or "")
    if len(k) <= BASLIK_SINIR:
        return k
    kes = k[:BASLIK_SINIR].rsplit(" ", 1)[0]
    return kes.rstrip(" ,;—-") + "…"


def etiketler(d, en_cok=8):
    ham = list((d.get("youtube") or {}).get("etiketler") or [])
    cikti, gorulen = [], set()
    for t in SABIT + ham:
        e = etiket(t)
        if len(e) > 2 and e not in gorulen:
            gorulen.add(e)
            cikti.append(e)
        if len(cikti) >= en_cok:
            break
    return cikti


def ilk_yorum(d, ham=""):
    """Kaynaklar + 'olculmeyen' cekincesi. Bu seride cekince icerigin
    kendisi kadar onemli; basliga sigmadigi icin buraya aliniyor.

    KAYNAK NEREDE: ilk denememde yalniz aciklamadaki "Kaynaklar:"
    blogunu ariyordum ve 41 dersin yalniz 2'sinde o blok var -
    36 dersin ilk yorumu genel bir cumleye dusuyordu. Olcunce
    goruldu ki kaynaklar YAML'in BASLIK YORUMLARINDA duruyor
    (20 derste baglanti, 37 derste kaynak adi/yili).

    URL DEGIL ALAN ADI yaziliyor: TikTok yorumunda baglanti
    tiklanmiyor, uzun URL listesi de okunmuyor. Alan adi hem dogru
    hem kisa; tam liste YouTube aciklamasinda."""
    a = str((d.get("youtube") or {}).get("aciklama") or "")
    parcalar = []

    m = re.search(r"(Kaynaklar:.*?)(?:\n#|\Z)", a, re.S)
    if m:
        parcalar.append(re.sub(r"\s+", " ", m.group(1)).strip())
    else:
        alanlar, gorulen = [], set()
        for u in re.findall(r"^#\s*(https?://\S+)", ham, re.M):
            ad = re.sub(r"^https?://(www\.)?", "", u).split("/")[0].lower()
            if ad and ad not in gorulen:
                gorulen.add(ad)
                alanlar.append(ad)
        if alanlar:
            parcalar.append("Kaynaklar: " + " · ".join(alanlar[:6])
                            + " — tam liste YouTube açıklamasında.")
        elif re.search(r"dış kaynak rakamı KULLANILMIYOR|türetilmiştir",
                       ham):
            # Ders 17 gibi dersler: dis kaynak YOK, sayilar turetilmis.
            # Bunu SOYLEMEK bu serinin durustlugunun parcasi - kaynak
            # yoklugunu gizlemek, uydurma kaynak gostermek kadar kotu.
            parcalar.append("Bu derste dış kaynak rakamı yok: bütün sayılar "
                            "türetildi, varsayımlar ekranda yazılı.")

    m = re.search(r"(ÖLÇÜLMEYEN[^\n]*\n)(.*?)(?:\n\n[A-ZÇĞİÖŞÜ ]{6,}\n|\n#|\Z)",
                  a, re.S)
    if m:
        parcalar.append("Ölçülmeyen: " + re.sub(r"\s+", " ", m.group(2)).strip())

    if not parcalar:
        # 41 dersin 17'sinde kaynak adi YAML yorumunda serbest metin
        # olarak geciyor, baglanti yok. Otomatik cikarmayi denemedim:
        # yanlis atif, atif yoklugundan KOTUDUR. YouTube aciklamasinda
        # tam liste duruyor, oraya yonlendiriliyor.
        parcalar.append("Bu bir kurs değil, ölçüm defteri. Kaynakların "
                        "tamamı YouTube açıklamasında.")
    return "\n\n".join(parcalar)


def sayilar(metin):
    """Metindeki sayilar - uydurma rakam kontrolu icin."""
    return set(re.findall(r"\d+[.,]?\d*", metin))


def uret():
    yol = os.path.join(KOK, "library", "approved", "index.json")
    with io.open(yol, encoding="utf-8") as f:
        dersler = json.load(f)["dersler"]
    cikti = []
    for g in sorted(dersler, key=lambda a: a["ders_no"]):
        d = _yml(g["klasor"])
        if d is None:
            cikti.append({"klasor": g["klasor"], "hata": "yml bulunamadi"})
            continue
        cikti.append({
            "klasor": g["klasor"],
            "ders_no": g["ders_no"],
            "baslik": kisa_baslik(d),
            "etiketler": etiketler(d),
            "ilk_yorum": ilk_yorum(d, _ham_metin(g["klasor"])),
            "_ham": json.dumps(d, ensure_ascii=False) + _ham_metin(g["klasor"]),
        })
    return cikti


def yaz(kayitlar):
    s = ["# TikTok metin seti",
         "",
         "`scripts/tiktok_seti.py` uretti. Elle yuklerken buradan kopyala.",
         "",
         "**Neden ilk yorum ayri:** bu serinin degeri olculen sayilarda ve",
         "bunlarin sinirlarinda. Kaynak ve \"olculmeyen\" notu basliga sigmiyor;",
         "ayri verilince videoyla birlikte gidiyor. Ilk yorumu videoyu",
         "yukledikten HEMEN SONRA kendi hesabindan at.",
         "",
         "**Baslik siniri 150 karakter:** TikTok'un guncel siniri bu oturumdan",
         "dogrulanamiyor (developers.tiktok.com ag ayarinda kapali). 150 her",
         "platformda kesilmeden duran muhafazakar bir sinir.",
         "",
         "---",
         ""]
    for k in kayitlar:
        if k.get("hata"):
            s += ["## %s — HATA: %s" % (k["klasor"], k["hata"]), ""]
            continue
        s += ["## Ders %d — %s" % (k["ders_no"], k["klasor"]),
              "",
              "**Başlık** (%d karakter)" % len(k["baslik"]),
              "```",
              k["baslik"],
              "```",
              "",
              "**Etiketler**",
              "```",
              " ".join(k["etiketler"]),
              "```",
              "",
              "**İlk yorum**",
              "```",
              k["ilk_yorum"],
              "```",
              "",
              "---",
              ""]
    with io.open(CIKTI, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return CIKTI


# --- oz sinama ------------------------------------------------------------
def _oz_sinama(kayitlar):
    dusen = 0
    for k in kayitlar:
        ad = k["klasor"]
        if k.get("hata"):
            print("  SINAMA DUSTU: %s — %s" % (ad, k["hata"]))
            dusen += 1
            continue
        if not k["baslik"].strip():
            print("  SINAMA DUSTU: %s basligi bos" % ad)
            dusen += 1
        if len(k["baslik"]) > BASLIK_SINIR:
            print("  SINAMA DUSTU: %s basligi %d karakter (sinir %d)"
                  % (ad, len(k["baslik"]), BASLIK_SINIR))
            dusen += 1
        if len(k["etiketler"]) < EN_AZ_ETIKET:
            print("  SINAMA DUSTU: %s yalniz %d etiket uretti"
                  % (ad, len(k["etiketler"])))
            dusen += 1

        # EN ONEMLI KONTROL: baslikta, derste GECMEYEN bir sayi olmamali.
        # Bu seride sayilar olculdu; metin uretirken bir rakamin
        # degismesi ya da uydurulmasi en agir hata olur.
        ham = sayilar(k["_ham"])
        for s in sayilar(k["baslik"]):
            if s not in ham:
                print("  SINAMA DUSTU: %s basliginda derste gecmeyen sayi: %s"
                      % (ad, s))
                dusen += 1

        # Kaynak gosteren bir ders kaynagini KAYBETMEMELI.
        #
        # ILK HALI YANLIS ALARM VERDI: "Kaynaklar:" kelimesini ariyordu
        # ve ders 17'de o kelime "Kaynaklar: bu derste dis kaynak rakami
        # KULLANILMIYOR" cumlesinde geciyor - yani kaynak YOK demek.
        # Artik gercek bir baglanti ya da aciklamadaki kaynak blogu
        # araniyor.
        gercek_kaynak = bool(re.search(r"^#\s*https?://", k["_ham"], re.M)) \
            or bool(re.search(r"\nKaynaklar:\s*\n", k["_ham"]))
        if gercek_kaynak and "Kaynaklar:" not in k["ilk_yorum"]:
            print("  SINAMA DUSTU: %s kaynak gosteriyor ama ilk yoruma girmedi"
                  % ad)
            dusen += 1

        # Baslik cumle ORTASINDA kesilmemeli.
        son = k["baslik"].rstrip()
        if son.endswith((",", ":", ";")) or re.search(
                r"\s(ve|ama|ise|çünkü|yani|de|da|ki)$", son):
            print("  SINAMA DUSTU: %s basligi cumle ortasinda kesiliyor: ...%s"
                  % (ad, son[-34:]))
            dusen += 1

    print("  oz sinama: %d ders · %d dusen" % (len(kayitlar), dusen))
    return dusen


def main():
    kayitlar = uret()
    dusen = _oz_sinama(kayitlar)
    if dusen:
        return 1
    yol = yaz(kayitlar)
    print("  yazildi: %s" % os.path.relpath(yol, KOK))
    return 0


if __name__ == "__main__":
    sys.exit(main())
