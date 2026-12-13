import sys, itertools
sys.path.insert(0, "scripts")
import sahne3b as s3
s3.GUNDUZ = True
import numpy as np
s3.tepki_faz_ayarla("4:gorundu,12:yarisi,20:hiz,28:esik,36:cetvel,45:kural")
anlar = [(8.0,"gorundu"),(15.0,"yarisi"),(23.0,"hiz"),
         (31.0,"esik"),(39.0,"cetvel"),(48.0,"kural")]
# Sadece 3B bandi: panelin altindan adim kutusunun ustune kadar
Y0, Y1 = 850, 1290
kar = {}
for t, ad in anlar:
    kar[ad] = np.asarray(s3.kare_tepki3b(t), dtype=np.int16)[Y0:Y1]
print("3B bandi (y %d-%d) kare farklari — degisen piksel sayisi / %d" % (Y0, Y1, (Y1-Y0)*1080))
en_az = None
for a, b in itertools.combinations(kar, 2):
    fark = int((np.abs(kar[a]-kar[b]).max(axis=2) > 12).sum())
    oran = 100.0*fark/((Y1-Y0)*1080)
    print("  %-9s %-9s %8d  %5.1f%%" % (a, b, fark, oran))
    if en_az is None or fark < en_az[0]: en_az = (fark, a, b)
print("\nEN AZ FARK:", en_az)
# cetvel fazinda motorun yanal kaymasi gercekten okunuyor mu
import numpy as np2
def motor_x(ad):
    im = kar[ad]
    # motor koyu: asfalt (124,128,134) disinda, cimen disinda
    m = (np.abs(im - np.array([124,128,134])).max(axis=2) > 40)
    m &= (np.abs(im - np.array([94,130,78])).max(axis=2) > 40)
    xs = np.where(m.any(axis=0))[0]
    return (xs.min(), xs.max()) if len(xs) else None
for ad in ("kural", "cetvel"):
    print(ad, "motor x araligi:", motor_x(ad))
