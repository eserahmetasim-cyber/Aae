#!/usr/bin/env python3
"""Her sahneden BIR kare uretmeyi dener. Sessiz bozulmayi erken yakalar.

NEDEN VAR
19 Kasim'da ders 12 ile eklenen kavsak faz blogu, ders 13 yazilirken
kazara silindi. Hata 13 GUN sessizce bekledi: kuyruk ders 12'ye gelene
kadar o sahne hic calistirilmadi. 1 Aralik'ta zamanlanmis yayin
"NameError: kavsak_faz_ayarla" ile dustu ve o gunun yayini kayboldu.

Tek kare uretmek bu sinifin tamamini yakaliyor: eksik ad, bozuk imza,
kirik veri. Sahne basina ~1 saniye.

Kullanim:
  python3 scripts/sahne_denetim.py            # hepsi
  python3 scripts/sahne_denetim.py --sahne kavsak
Cikis: 0 temiz · 1 en az bir sahne bozuk
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def sahneleri_bul(kaynak: str) -> list:
    """--sahne seceneklerindeki adlari dosyadan okur; elle liste tutmak
    yeni sahne eklendiginde unutuluyor."""
    i = kaynak.index('ap.add_argument("--sahne"')
    j = kaynak.index("choices=", i)
    k = kaynak.index(")", j)
    return re.findall(r'"([a-z]+)"', kaynak[j:k])


def cizeri_bul(s3b, ad: str):
    """main()'in yaptigi eslemeyi tekrarlar: kare_<ad>3b + ayarlayicilar.

    Ayarlayici adlari DUZENSIZ: *_faz_ayarla, *_fazlari_ayarla,
    *_zaman_ayarla. Ilk surumde yalnizca ilk ikisi aranmisti ve 'gaz'
    sahnesi bu yuzden YANLIS YERE bozuk gorundu - sahne saglamdi, benim
    kalibim dardi. Artik main()'deki ilgili dalin icindeki HER
    '*_ayarla(' cagrisi bulunuyor."""
    cizer = getattr(s3b, f"kare_{ad}3b", None)
    if cizer is None:
        return None, []
    kaynak = open(s3b.__file__, encoding="utf-8").read()
    im = re.search(rf'args\.sahne == "{ad}":\n', kaynak)
    if not im:
        return cizer, []
    # Daldan sonraki satirlari bir sonraki elif/else'e kadar al
    kuyruk = kaynak[im.end():]
    kes = re.search(r"\n    (?:elif|else)\b", kuyruk)
    dal = kuyruk[:kes.start()] if kes else kuyruk[:600]
    # Cagri baska bir modulun uzerinde de olabilir (viraj: s2.fazlari_ayarla),
    # o yuzden noktali onek de yakalaniyor.
    ayarlayicilar = []
    for onek, cagri in re.findall(r"\b(?:([a-z_0-9]+)\.)?([a-z_]+_ayarla)\(", dal):
        kok = getattr(s3b, onek, None) if onek else s3b
        if onek and kok is None:
            raise NameError(f"{onek} modulu yok ({onek}.{cagri} cagriliyor)")
        f = getattr(kok, cagri, None)
        if f is None:
            ad_tam = f"{onek}.{cagri}" if onek else cagri
            raise NameError(f"{ad_tam} cagriliyor ama TANIMLI DEGIL")
        ayarlayicilar.append(f)
    return cizer, ayarlayicilar


def main() -> None:
    ap = argparse.ArgumentParser(description="Sahne saglik denetimi")
    ap.add_argument("--sahne", help="yalniz bu sahne")
    ap.add_argument("--t", type=float, default=15.0, help="hangi an")
    args = ap.parse_args()

    import sahne3b as s3b
    s3b.GUNDUZ = True
    adlar = ([args.sahne] if args.sahne
             else sahneleri_bul(open(s3b.__file__, encoding="utf-8").read()))

    bozuk = []
    for ad in adlar:
        try:
            cizer, ayarlayicilar = cizeri_bul(s3b, ad)
            if cizer is None:
                raise NameError(f"kare_{ad}3b yok")
            for f in ayarlayicilar:
                f("")                           # bos = varsayilan fazlar
            im = cizer(args.t)
            if im.size != (s3b.G, s3b.Y):
                raise ValueError(f"kare boyutu {im.size}, beklenen "
                                 f"{(s3b.G, s3b.Y)}")
            print(f"  {ad:10} OK")
        except Exception as exc:                # noqa: BLE001
            bozuk.append(ad)
            print(f"  {ad:10} BOZUK: {type(exc).__name__}: {exc}")
            if os.getenv("SAHNE_DENETIM_IZ"):
                traceback.print_exc()

    print()
    if bozuk:
        print(f"  {len(bozuk)} sahne bozuk: {', '.join(bozuk)}")
        sys.exit(1)
    print(f"  {len(adlar)} sahnenin hepsi kare uretti.")


if __name__ == "__main__":
    main()
