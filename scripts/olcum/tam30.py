import sys, math, numpy as np; sys.path.insert(0,"scripts")
import sahne3b as s3
s3.GUNDUZ = True
from uc_boyut import Kamera
import adv_motor
s3.tepki_faz_ayarla("4:gorundu,12:yarisi,20:hiz,28:esik,36:cetvel,45:kural")

print("1) YATIS ile VIRAJIN YONU")
for t, ad in ((31.0,"esik"), (48.0,"kural")):
    yat = s3.tep_yatis(t); kap = s3.tep_egrilik(t)
    kx40 = kap*40*40/2
    print("   %-6s yatis %+5.1f derece -> motor %s | kx(40 m) %+6.2f m -> yol %s  => %s"
          % (ad, yat, "SOLA" if yat>0 else "SAGA", kx40, "SOLA" if kx40<0 else "SAGA",
             "TUTARLI" if (yat>0) == (kx40<0) else "TERS!"))

print("\n2) MOTORUN EKRANDAKI DIBI (bant siniri 1300)")
kam = Kamera([s3.TEP_X, s3.TEP_H, -s3.TEP_D], [s3.TEP_X, 0.0, s3.TEP_HZ], 1080, 1920, fov=s3.TEP_FOV)
for t, ad in ((8.0,"gorundu"),(15.0,"yarisi"),(23.0,"hiz"),(31.0,"esik"),(42.0,"cetvel"),(48.0,"kural")):
    fren = s3.tep_fren_orani(t); yat = s3.tep_yatis(t)
    bx = s3.FREN_SERIT
    if ad == "cetvel":
        from sahne_uret import yumusak
        p = yumusak(max(0.0, min(1.0, (t - 36.0)/4.5)))
        bx = s3.FREN_SERIT + (s3.TEP_CETVEL_X - s3.FREN_SERIT)*p
    model,_,_ = adv_motor.motosiklet(fren, 0.0, 0.0); s3._yolcu(model)
    R = s3.donus([0,0,1], math.radians(yat)); R = s3.donus([1,0,0], -0.030*fren) @ R
    P = np.vstack([n for n,_,_,_ in model.yuzeyler]) @ np.asarray(R).T + np.array([bx,0.0,s3.TEP_ILERI])
    kn = kam.kameraya(P); e = kam.ekrana(kn[kn[:,2]>0.3])
    # golge
    g = []
    for i in range(18):
        th = 2*math.pi*i/18
        g.append([bx - 0.28 + math.cos(th)*0.45, 0.004, s3.TEP_ILERI + 0.11 + math.sin(th)*1.15])
    kg = kam.kameraya(np.array(g)); eg = kam.ekrana(kg[kg[:,2]>0.3])
    dip = max(e[:,1].max(), eg[:,1].max())
    print("   %-8s motor dibi %4.0f  golge dibi %4.0f  kask %4.0f  x %4.0f-%4.0f  %s"
          % (ad, e[:,1].max(), eg[:,1].max(), e[:,1].min(), e[:,0].min(), e[:,0].max(),
             "OK" if dip <= 1300 else "BAND ALTI!"))

print("\n3) DONUK KARE TARAMASI (0,5 sn adim, 3B bandi y 850-1290)")
onceki = None; onceki_t = None; en_az = None
for i in range(int((55-4)/0.5)+1):
    t = 4.0 + i*0.5
    im = np.asarray(s3.kare_tepki3b(t), dtype=np.int16)[850:1290]
    if onceki is not None:
        f = int((np.abs(im-onceki).max(axis=2) > 10).sum())
        if en_az is None or f < en_az[0]: en_az = (f, onceki_t, t)
        if f < 1200:
            print("   !! t=%.1f ile %.1f neredeyse AYNI: %d piksel" % (onceki_t, t, f))
    onceki, onceki_t = im, t
print("   en az ardisik fark: %d piksel (t=%.1f -> %.1f)" % en_az)
