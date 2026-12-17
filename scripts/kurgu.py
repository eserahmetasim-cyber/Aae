# -*- coding: utf-8 -*-
"""AAE karma kurgu - gercek cekim + 3B sahne tek videoda.

NEDEN BU DOSYA VAR: make_training_video.sh tek bir "kaynak video"nun
ustune kaplama basiyor. O kaynak ya bastan sona gercek cekim, ya
bastan sona cizim olabiliyordu; ikisini kesmeli kullanmanin yolu
yoktu. Bu betik o kaynagi KENDISI kuruyor: 3B sahneyi uretiyor,
ders dosyasindaki 'cekimler' listesindeki gercek klipleri araya
yerlestiriyor, tek mp4 cikariyor. Sonra make_training_video.sh'i
KAYNAK=<o mp4> ile cagiriyor, boylece kaplama hatti hic degismiyor.

UC KARAR, SEBEPLERIYLE

1. SES HER ZAMAN 3B SAHNEDEN GELIR.
   Gercek klibin kendi sesi kullanilmaz. Iki sebep: (a) kesme
   anlarinda motor sesi kesilir, kulak bunu hemen yakalar;
   (b) stok klibin ses pistinin lisansi ayri bir mesele. Goruntu
   kesiliyor, ses kesintisiz akiyor.

2. GERCEK KLIBIN USTUNE KUNYE BASILIR.
   Bu seri kaynagini gosteriyor. Goruntunun kaynagi da kaynaktir.
   Kunye, 3B sahnenin rozetiyle AYNI banda (y 1150-1196) yazilir:
   o bantta zaten sahne rozeti duruyor, gercek klipte rozet yok,
   yani iki yazi hicbir zaman ust uste gelmiyor.

3. GERCEK KLIBE DE SINEMA KATMANI UYGULANIR.
   Grain, vinyet ve hafif renk sicakligi. Uygulanmazsa kesme
   yerinde iki ayri film izliyormus gibi oluyor. Burada ffmpeg
   ile yapiliyor (sinema.py kare kare calisiyor, bir klip icin
   gereksiz pahali).

NE YAPMAZ: kaynak klibi kendisi indirmez, secmez, kirpma noktasini
kendisi bulmaz. Ders dosyasinda ne yaziyorsa onu uygular.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BURADA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURADA)

G, Y, FPS = 1080, 1920, 30

# Sinema katmaninin ffmpeg karsiligi. sinema.py'deki degerlerle ayni
# fikri tasiyor; birebir ayni sayi degil, cunku biri numpy biri
# ffmpeg. Amac kesme yerinde goz takilmasin.
SINEMA_SUZGEC = (
    "eq=brightness=0.012:saturation=0.94:contrast=1.03,"
    "colortemperature=temperature=5600,"
    "vignette=angle=PI/5,"
    "noise=alls=5:allf=t+u"
)


def kos(argv, sessiz=True):
    """ffmpeg/ffprobe calistirir, hata cikarsa ciktisiyla birlikte durur."""
    s = subprocess.run(argv, capture_output=True, text=True)
    if s.returncode != 0:
        sys.stderr.write("\nKOMUT BASARISIZ: %s\n" % " ".join(argv[:6]))
        sys.stderr.write((s.stderr or "")[-2500:] + "\n")
        raise SystemExit(1)
    return s.stdout.strip()


def sure_olc(yol):
    c = kos(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", yol])
    return float(c)


def font_bul():
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
        if os.path.isfile(f):
            return f
    raise SystemExit("HATA: Turkce destekli font bulunamadi.")


def kacis(metin):
    """drawtext icin kacis. Sira onemli: once ters bolu."""
    for a, b in (("\\", "\\\\"), (":", "\\:"), ("'", "\u2019"),
                 ("%", "\\%"), (",", "\\,")):
        metin = metin.replace(a, b)
    return metin


def en_boy(yol):
    """Klibin GOSTERILEN en ve boyu (donme etiketi uygulanmis hali).

    ffprobe'un width/height'i saklanan olcu; donme etiketi varsa
    gosterilen olcu bunun tersi oluyor. Kirpma kaybini saklanan
    olcuyle hesaplamak yanlis sonuc verir.
    """
    c = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:side_data=rotation",
         "-of", "default=nw=1", yol],
        capture_output=True, text=True).stdout
    d = {}
    for satir in c.strip().splitlines():
        if "=" in satir:
            k, v = satir.split("=", 1)
            d.setdefault(k, v)
    try:
        w, h = int(d["width"]), int(d["height"])
    except (KeyError, ValueError):
        return 0, 0
    try:
        don = abs(int(float(d.get("rotation", 0)))) % 180
    except ValueError:
        don = 0
    return (h, w) if don == 90 else (w, h)


def klip_hazirla(cekim, hedef, font):
    """Bir gercek klibi dersin bicimine getirir.

    Olculer: 1080x1920, 30 fps, h264 yuv420p, SESSIZ (ses 3B
    sahneden gelecek). Kirpma 16:9 bir cekimi 9:16'ya indirirken
    kenarlari atiyor; 'kirp' alani neresinin kalacagini soyluyor.
    """
    dosya = cekim["dosya"]
    if not os.path.isfile(dosya):
        raise SystemExit("HATA: cekim dosyasi yok: %s" % dosya)
    basla = float(cekim.get("basla", 0.0))
    sur = float(cekim["sure"])
    if sure_olc(dosya) < basla + sur:
        raise SystemExit(
            "HATA: %s klibi %.1f sn, ama %.1f + %.1f isteniyor."
            % (dosya, sure_olc(dosya), basla, sur))

    # DONDURME: telefon ve aksiyon kamerasi kayitlari cogu zaman
    # yatay saklanip 90 derece donme etiketiyle dikey gosteriliyor.
    # ffmpeg bunu kendisi uyguluyor (olculdu: 1920x1080 + rotation=90
    # kaynak, ciktida icerik donmus ve HIC kirpilmamis). Elle duzeltme
    # eklemek bu dosyalari TERS cevirirdi, o yuzden eklenmiyor.
    #
    # KIRPMA KAYBI: hedef 9:16. Yatay bir cekimde kaybedilen alan
    # kucuk degil, olculdu: 16:9 kaynakta %68, 4:3'te %58, karede %44
    # gidiyor. Dikey kaynakta kayip yok. Esigi gecince uyariyor,
    # cunku bu sessizce yutulacak bir sey degil.
    ew, eh = en_boy(dosya)
    if ew and eh:
        olcek = max(G / float(ew), Y / float(eh))
        kalan = (G / (ew * olcek)) * (Y / (eh * olcek))
        if kalan < 0.75:
            print("   ! %s: %dx%d -> 9:16 kirpmasinda karenin %%%.0f'i "
                  "atiliyor (kirp: %s)"
                  % (os.path.basename(dosya), ew, eh,
                     100 * (1 - kalan), cekim.get("kirp", "merkez")))

    kirp = str(cekim.get("kirp", "merkez"))
    y_kaydir = {"merkez": "(ih-oh)/2", "ust": "0", "alt": "ih-oh"}.get(kirp)
    if y_kaydir is None:
        raise SystemExit("HATA: 'kirp' merkez|ust|alt olmali: %r" % kirp)

    suz = [
        "scale=%d:%d:force_original_aspect_ratio=increase" % (G, Y),
        "crop=%d:%d:(iw-ow)/2:%s" % (G, Y, y_kaydir),
        "fps=%d" % FPS,
        SINEMA_SUZGEC,
    ]

    # KUNYE: goruntunun kaynagi. Sahne rozetiyle ayni bant.
    kunye = cekim.get("kunye") or cekim.get("kaynak")
    if kunye:
        suz.append(
            "drawtext=fontfile=%s:text='%s':fontsize=24:fontcolor=0xB0B6BE:"
            "x=70:y=1154:box=1:boxcolor=0x000000@0.81:boxborderw=16"
            % (font, kacis("gerçek çekim — " + str(kunye))))

    kos(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % basla,
         "-i", dosya, "-t", "%.3f" % sur,
         "-vf", ",".join(suz), "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-r", str(FPS), hedef])


def parca_kes(kaynak, bas, sur, hedef):
    """3B sahneden bir parca. Yeniden kodlaniyor ki concat'te
    bicimler birebir ayni olsun."""
    kos(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % bas,
         "-i", kaynak, "-t", "%.3f" % sur,
         "-vf", "fps=%d,scale=%d:%d" % (FPS, G, Y), "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-r", str(FPS), hedef])


def zaman_cizgisi(cekimler, toplam):
    """Gercek klipler ve aralarinda kalan 3B parcalar.

    Cakisma ve tasma burada yakalanir: iki klip ayni ana
    denk gelemez, klip videonun disina sarkamaz.
    """
    c = sorted(cekimler, key=lambda x: float(x["t"]))
    parcalar, imlec = [], 0.0
    for i, ck in enumerate(c):
        t = float(ck["t"])
        sur = float(ck["sure"])
        if t < imlec - 1e-6:
            raise SystemExit(
                "HATA: %d. cekim (t=%.1f) bir oncekiyle cakisiyor "
                "(onceki %.1f sn'de bitiyor)." % (i + 1, t, imlec))
        if t + sur > toplam + 1e-6:
            raise SystemExit(
                "HATA: %d. cekim %.1f sn'de bitiyor, video %.1f sn."
                % (i + 1, t + sur, toplam))
        if sur < 0.5:
            raise SystemExit("HATA: %d. cekim 0,5 sn'den kisa." % (i + 1))
        if t > imlec + 1e-6:
            parcalar.append(("sahne", imlec, t - imlec, None))
        parcalar.append(("cekim", t, sur, ck))
        imlec = t + sur
    if imlec < toplam - 1e-6:
        parcalar.append(("sahne", imlec, toplam - imlec, None))
    return parcalar


def main():
    ap = argparse.ArgumentParser(
        description="Gercek cekim + 3B sahneyi tek kaynak videoda birlestirir.")
    ap.add_argument("ders")
    ap.add_argument("--sahne-video", required=True,
                    help="Uretilmis 3B sahne mp4'u (ses bu dosyadan alinir).")
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--plan", help="lesson.py plan.json (yoksa ders okunur).")
    a = ap.parse_args()

    # Ders dosyasi ONCE dogrulanir: bozuk bir derste dakikalarca
    # klip kodlayip sonra kaplama asamasinda patlamak israf.
    # Donen sozluk kullanilmiyor, cagri dogrulama icin.
    if not a.plan:
        import lesson
        lesson.yukle(a.ders)

    import yaml
    with open(a.ders, encoding="utf-8") as f:
        ham_yaml = yaml.safe_load(f)

    cekimler = ham_yaml.get("cekimler") or []
    if not cekimler:
        # Cekim yoksa isimiz yok: sahne videosu zaten kaynak.
        shutil.copyfile(a.sahne_video, a.cikti)
        print(">> cekim listesi bos — 3B sahne oldugu gibi kaynak oldu")
        return

    if float(ham_yaml.get("baslangic", 0) or 0) != 0:
        raise SystemExit(
            "HATA: 'cekimler' kullanilirken 'baslangic' 0 olmali "
            "(cekim zamanlari sahnenin zaman cizgisine gore).")

    toplam = sure_olc(a.sahne_video)
    font = font_bul()
    parcalar = zaman_cizgisi(cekimler, toplam)

    gercek = sum(p[2] for p in parcalar if p[0] == "cekim")
    print(">> karma kurgu: %d parca · gercek %.1f sn / %.1f sn (%%%.0f)"
          % (len(parcalar), gercek, toplam, 100.0 * gercek / toplam))

    tmp = tempfile.mkdtemp(prefix="aae_kurgu_")
    try:
        yollar = []
        for i, (tur, bas, sur, ck) in enumerate(parcalar):
            hedef = os.path.join(tmp, "p%03d.mp4" % i)
            if tur == "cekim":
                print("   %2d. gercek çekim  %5.1f-%5.1f  %s"
                      % (i + 1, bas, bas + sur, os.path.basename(ck["dosya"])))
                klip_hazirla(ck, hedef, font)
            else:
                print("   %2d. 3B sahne      %5.1f-%5.1f" % (i + 1, bas, bas + sur))
                parca_kes(a.sahne_video, bas, sur, hedef)
            yollar.append(hedef)

        liste = os.path.join(tmp, "liste.txt")
        with open(liste, "w", encoding="utf-8") as f:
            for y in yollar:
                f.write("file '%s'\n" % y)

        sessiz = os.path.join(tmp, "video.mp4")
        kos(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
             "-i", liste, "-c", "copy", sessiz])

        # SES: bastan sona 3B sahneden. Goruntu kesiliyor, ses akiyor.
        kos(["ffmpeg", "-y", "-v", "error", "-i", sessiz, "-i", a.sahne_video,
             "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "160k", "-shortest", a.cikti])

        yeni = sure_olc(a.cikti)
        if abs(yeni - toplam) > 0.25:
            raise SystemExit(
                "HATA: birlesmis video %.2f sn, sahne %.2f sn — kesmeler "
                "sureyi kaydirdi." % (yeni, toplam))
        print(">> kaynak hazir: %s (%.2f sn)" % (a.cikti, yeni))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
