import sys
sys.path.insert(0, "scripts")
import sahne3b as s3
s3.GUNDUZ = True
import sahne_uret as s2

PANEL_SOL, PANEL_SAG = 66, 1014
PANEL_UST, PANEL_ALT = 466, 842

kayit = []
_eski = s2.yazi
def yakala(d, konum, metin, punto, renk, ortala=False, **kw):
    kayit.append((konum[0], konum[1], metin, punto, ortala))
    return _eski(d, konum, metin, punto, renk, ortala=ortala, **kw)
s2.yazi = yakala; s3.s2.yazi = yakala

s3.tepki_faz_ayarla("4:gorundu,12:yarisi,20:hiz,28:esik,36:cetvel,45:kural")
anlar = [(5.0,"gorundu"),(8.0,"gorundu_b"),(11.5,"gorundu_c"),(13.0,"yarisi_a"),
         (15.0,"yarisi"),(18.0,"yarisi_b"),(23.0,"hiz"),(31.0,"esik"),
         (38.0,"cetvel"),(42.0,"cetvel_b"),(48.0,"kural"),(53.0,"kural_b")]
hata = 0
for t, ad in anlar:
    kayit.clear()
    s3.kare_tepki3b(t)
    kutular = []
    for x, y, metin, punto, ortala in kayit:
        w = s2.font(int(punto)).getlength(metin)
        sol = x - w/2 if ortala else x
        kutu = (sol, y, sol + w, y + punto*1.18, metin, punto)
        kutular.append(kutu)
        bayrak = []
        if PANEL_UST <= y <= PANEL_ALT:
            if kutu[2] > PANEL_SAG - 12: bayrak.append(f"SAG TASMA {kutu[2]:.0f}")
            if sol < PANEL_SOL + 12: bayrak.append(f"SOL TASMA {sol:.0f}")
            if kutu[3] > PANEL_ALT: bayrak.append(f"PANEL DISI {kutu[3]:.0f}")
        if y < 300: bayrak.append("BAND USTU")
        if kutu[3] > 1300: bayrak.append(f"BAND ALTI {kutu[3]:.0f}")
        if punto < 24: bayrak.append(f"KUCUK PUNTO {punto}")
        if bayrak:
            hata += 1
            print(f"  !! [{ad}] {' | '.join(bayrak)} @({x:.0f},{y:.0f}) {punto}pt {metin[:44]!r}")
    # ikili cakisma
    for i in range(len(kutular)):
        for j in range(i+1, len(kutular)):
            a, b = kutular[i], kutular[j]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 2 and oy > 4:
                hata += 1
                print(f"  !! [{ad}] CAKISMA {ox:.0f}x{oy:.0f}px  {a[4][:26]!r} <-> {b[4][:26]!r}")
print()
print("TOPLAM BAYRAK:", hata)
