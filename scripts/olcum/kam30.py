import sys, math; sys.path.insert(0,"scripts")
from uc_boyut import Kamera
G, Y, x0 = 1080, 1920, 2.0
# 50 km/h: tepki 13.89 + fren 13.78 = 27.67 m  -> 3B bu olaya bakiyor
ZL = [0.0, 6.95, 13.89, 20.78, 27.67, 40.0]
def ekran(H, D, hz, fov):
    k = Kamera([x0,H,-D],[x0,0.0,hz],G,Y,fov=fov)
    kn = k.kameraya([[x0,0.0,z] for z in ZL])
    if min(kn[:,2]) < 0.3: return None
    return [v[1] for v in k.ekrana(kn)]
en=[]
for H in (3,4,5,6,7,8,9,10):
    for D in (6,8,10,12,14,17):
        for hz in (4,6,8,11,14,18,23,30):
            for fov in range(28, 58, 2):
                y = ekran(H,D,hz,fov)
                if y is None: continue
                if not all(y[i] > y[i+1] for i in range(len(y)-1)): continue
                if not (1240 <= y[0] <= 1296): continue   # motor temas noktasi bandin dibinde
                if not (430 <= y[4] <= 560): continue      # 27,67 m tehlike noktasi
                if y[2] < 700 or y[2] > 900: continue      # 13,89 m tepki sonu ortada
                puan = abs(y[0]-1275) + abs(y[4]-480) + 0.5*abs(y[2]-800)
                en.append((puan,H,D,hz,fov,[round(v) for v in y]))
en.sort()
for e in en[:6]:
    p,H,D,hz,fov,y = e
    print(f"puan={p:6.1f} H={H} D={D} hedef_z={hz} fov={fov}  ", list(zip(ZL,y)))
print("toplam", len(en))
