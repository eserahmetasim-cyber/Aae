import sys
sys.path.insert(0, "scripts")
import sahne3b as s3
s3.GUNDUZ = True
from PIL import Image
s3.tepki_faz_ayarla("4:gorundu,12:yarisi,20:hiz,28:esik,36:cetvel,45:kural")
anlar = [(7.0,"gorundu"),(11.0,"gorundu2"),(14.0,"yarisi"),(18.0,"yarisi2"),
         (23.0,"hiz"),(31.0,"esik"),(42.0,"cetvel"),(48.0,"kural")]
kareler = []
for t, ad in anlar:
    im = s3.kare_tepki3b(t); im.save(f"{sys.argv[1]}/tep_{ad}.png"); kareler.append(im)
w, h = 1080 // 4, 1920 // 4
sheet = Image.new("RGB", (w * 4, h * 2), (30, 30, 34))
for i, im in enumerate(kareler):
    sheet.paste(im.resize((w, h), Image.LANCZOS), ((i % 4) * w, (i // 4) * h))
sheet.save(f"{sys.argv[1]}/tep_kontak.png")
print("tamam")
