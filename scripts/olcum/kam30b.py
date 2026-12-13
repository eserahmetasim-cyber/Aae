import sys, math; sys.path.insert(0,"scripts")
from uc_boyut import Kamera
G, Y, x0 = 1080, 1920, 2.0
PANEL_ALT = 846.0
ZL = [0.0, 13.89, 27.67, 46.45, 69.64]
def olc(H, D, hz, fov):
    k = Kamera([x0,H,-D],[x0,0.0,hz],G,Y,fov=fov)
    p = [[x0,0.0,z] for z in ZL] + [[x0,1.937,0.0]] + [[x0+1.0,0.0,27.67]]
    kn = k.kameraya(p)
    if min(kn[:,2]) < 0.3: return None
    e = k.ekrana(kn)
    return [v[1] for v in e[:5]], e[5][1], e[6][0]
en=[]
for H in (8,10,12,14,17,20,24,28):
    for D in (8,11,14,18,22,27,33):
        for hz in (2,4,6,9,12,16,21,27):
            for fov in range(26, 62, 2):
                r = olc(H,D,hz,fov)
                if r is None: continue
                y, kask, sagx = r
                if not all(y[i] > y[i+1] for i in range(len(y)-1)): continue
                if not (1230 <= y[0] <= 1295): continue      # temas noktasi
                if not (kask > PANEL_ALT + 24): continue     # kask panelin ALTINDA
                if not (880 <= y[2] <= 985): continue        # 27,67 m panelin altinda
                if not (y[3] > PANEL_ALT + 10): continue     # 46,45 m de gorunur
                if not (y[4] > 330): continue                # 69,6 m bantta
                if sagx - 540 < 40: continue                 # yanal olcek olmesin
                puan = abs(y[0]-1270) + abs(y[2]-930) + abs(y[3]-880) + max(0, 900-kask)
                en.append((puan,H,D,hz,fov,[round(v) for v in y],round(kask),round(sagx)))
en.sort()
for e in en[:8]:
    p,H,D,hz,fov,y,kask,sagx = e
    print(f"puan={p:6.1f} H={H:2} D={D:2} hedef_z={hz:2} fov={fov}  y={y} kask={kask} 1m_yanal={sagx-540}px")
print("toplam", len(en))
