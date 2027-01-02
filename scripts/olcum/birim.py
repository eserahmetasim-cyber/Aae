# -*- coding: utf-8 -*-
"""Birim tarayicisi: DERECE degerinin RADYAN alan fonksiyona gitmesi.

NEDEN: Bu hata iki ayri derste birden cikti ve ikisi de GOZDEN KACTI.
Ders 42'de donus([0,1,0], 180.0) yazilmisti - 180 derece degil 180
RADYAN, gercek yon -126,8 derece; plakanin "AE" okunmasinin sebebi
buydu. Ders 40'ta ise yon = math.degrees(math.atan2(...)) hesaplanip
hem golge(aci=yon) hem donus([0,1,0], yon) cagrilmisti; olculdu:
motor ders boyunca 26,6 derece, 50. saniyede 137,7 derece yanlis
yone bakiyordu. Ders 40 bu hatayla YAYINLANDI (1 Ocak, P-2rBgu7qFs).

Goz bu hatayi yakalayamiyor cunku kare makul gorunuyor - yanlis
yon de bir yondur. O yuzden makine tarasin.

RADYAN ALANLAR: uc_boyut.donus(eksen, aci), sahne3b.golge(..., aci=).
"""
import ast
import io
import os
import sys

RADYAN_ALAN = {"donus": 1, "golge": "aci"}     # konum ya da anahtar ad
DERECE_URETEN = ("degrees",)


class _Tarayici(ast.NodeVisitor):
    def __init__(self, dosya):
        self.dosya = dosya
        self.bayrak = []
        self.derece_degiskeni = {}     # ad -> satir

    # --- math.degrees(...) sonucunu tutan degiskenleri topla ---------
    def visit_Assign(self, d):
        if (isinstance(d.value, ast.Call)
                and isinstance(d.value.func, ast.Attribute)
                and d.value.func.attr in DERECE_URETEN):
            for h in d.targets:
                if isinstance(h, ast.Name):
                    self.derece_degiskeni[h.id] = d.lineno
        self.generic_visit(d)

    def _derece_mi(self, dugum):
        """Dugum derece tasiyor mu? Iki hal: degisken ya da buyuk sabit."""
        if isinstance(dugum, ast.Name) and dugum.id in self.derece_degiskeni:
            return "math.degrees ile hesaplanan '%s' (satir %d)" % (
                dugum.id, self.derece_degiskeni[dugum.id])
        if (isinstance(dugum, ast.Call)
                and isinstance(dugum.func, ast.Attribute)
                and dugum.func.attr in DERECE_URETEN):
            return "dogrudan math.degrees(...) cagrisi"
        # Ciplak buyuk sabit: 2*pi = 6,28'den buyuk sabit aci suphelidir.
        if isinstance(dugum, ast.Constant) and isinstance(
                dugum.value, (int, float)) and abs(dugum.value) > 6.2832:
            return "ciplak sabit %g (radyanda 2*pi'yi asiyor)" % dugum.value
        # -180.0 gibi tek terimli eksi
        if (isinstance(dugum, ast.UnaryOp) and isinstance(dugum.op, ast.USub)
                and isinstance(dugum.operand, ast.Constant)
                and isinstance(dugum.operand.value, (int, float))
                and abs(dugum.operand.value) > 6.2832):
            return "ciplak sabit -%g (radyanda 2*pi'yi asiyor)" % \
                dugum.operand.value
        return None

    def visit_Call(self, d):
        ad = None
        if isinstance(d.func, ast.Name):
            ad = d.func.id
        elif isinstance(d.func, ast.Attribute):
            ad = d.func.attr
        if ad in RADYAN_ALAN:
            nerede = RADYAN_ALAN[ad]
            hedef = None
            if isinstance(nerede, int) and len(d.args) > nerede:
                hedef = d.args[nerede]
            for kw in d.keywords:
                if kw.arg == nerede:
                    hedef = kw.value
            if hedef is not None:
                sebep = self._derece_mi(hedef)
                if sebep:
                    self.bayrak.append((d.lineno, ad, sebep))
        self.generic_visit(d)


def tara(yol):
    """Her fonksiyonu AYRI kapsamda tarar.

    Ilk surumde degisken haritasi dosya genelindeydi ve YANLIS ALARM
    verdi: kare_offtrack3b icindeki 'aci' dogru sekilde math.atan2
    ile hesaplanmisti, ama 10 bin satir oteki kare_ruzgar3b icinde
    math.degrees ile atanmis bir 'aci' vardi ve tarayici ikisini
    karistirdi. Bagirip duran bir tarayiciya kimse bakmaz, o yuzden
    kapsam duzeltildi.
    """
    agac = ast.parse(io.open(yol, encoding="utf-8").read())
    bayrak = []
    kapsamlar = [d for d in ast.walk(agac)
                 if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for d in kapsamlar:
        t = _Tarayici(yol)
        for alt in d.body:
            t.visit(alt)
        bayrak.extend(t.bayrak)
    # Modul duzeyindeki (fonksiyon disi) kod da taransin
    govde = [d for d in agac.body
             if not isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef,
                                   ast.ClassDef))]
    t = _Tarayici(yol)
    for alt in govde:
        t.visit(alt)
    bayrak.extend(t.bayrak)
    return sorted(set(bayrak))


def _oz_sinama():
    """Tarayici GERCEKTEN atesliyor mu? Bilerek bozup bakiyoruz."""
    hata = 0
    ornek = (
        "import math\n"
        "def iyi(ta):\n"
        "    yon = math.atan2(1.0, 2.0)\n"
        "    donus([0,1,0], yon)\n"
        "    golge(s, 1, 2, aci=math.pi)\n"
        "def kotu_degisken(ta):\n"
        "    yon = math.degrees(math.atan2(1.0, 2.0))\n"
        "    donus([0,1,0], yon)\n"
        "    golge(s, 1, 2, aci=yon)\n"
        "def kotu_sabit():\n"
        "    donus([0,1,0], 180.0)\n"
        "    golge(s, 1, 2, aci=-90.0)\n"
    )
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "_birim_deneme.py")
    io.open(yol, "w", encoding="utf-8").write(ornek)
    try:
        b = tara(yol)
    finally:
        os.remove(yol)
    satirlar = sorted(x[0] for x in b)
    for ad, kosul, bilgi in (
            ("dogru kullanimi bayraklamiyor", 4 not in satirlar and
             5 not in satirlar, ""),
            ("math.degrees degiskenini yakaliyor", 8 in satirlar, ""),
            ("golge(aci=) icin de yakaliyor", 9 in satirlar, ""),
            ("ciplak 180.0 sabitini yakaliyor", 11 in satirlar, ""),
            ("ciplak -90.0 sabitini yakaliyor", 12 in satirlar, ""),
            ("toplam 4 bayrak", len(b) == 4, "(%d)" % len(b)),
            ("kapsam ayri: baska fonksiyonun degiskenini karistirmiyor",
             _kapsam_sinamasi(), "")):
        if kosul:
            print("  tamam: %s %s" % (ad, bilgi))
        else:
            print("  DUSTU: %s %s (bayraklar: %s)" % (ad, bilgi, satirlar))
            hata += 1
    return hata


def _kapsam_sinamasi():
    """Ayri fonksiyonlardaki ayni adli degiskenler karismamali."""
    ornek = (
        "import math\n"
        "def a():\n"
        "    aci = math.degrees(1.0)\n"
        "    return aci\n"
        "def b():\n"
        "    aci = math.atan2(1.0, 2.0)\n"
        "    donus([0,1,0], aci)\n"
    )
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "_birim_kapsam.py")
    io.open(yol, "w", encoding="utf-8").write(ornek)
    try:
        return len(tara(yol)) == 0
    finally:
        os.remove(yol)


def main():
    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print("BIRIM TARAYICISI - derece degeri radyan alan fonksiyona gidiyor mu")
    print()
    print("Once tarayicinin kendi sinamasi:")
    if _oz_sinama():
        print("\nTARAYICI BOZUK - sonucuna guvenilmez.")
        return 2
    print()
    toplam = 0
    for ad in sorted(os.listdir(kok)):
        if not ad.endswith(".py"):
            continue
        yol = os.path.join(kok, ad)
        try:
            b = tara(yol)
        except SyntaxError as e:
            print("  %s okunamadi: %s" % (ad, e))
            continue
        for satir, fn, sebep in b:
            print("  BAYRAK %s:%d  %s(...) <- %s" % (ad, satir, fn, sebep))
            toplam += 1
    print()
    print("TOPLAM BAYRAK: %d" % toplam)
    return 1 if toplam else 0


if __name__ == "__main__":
    sys.exit(main())
