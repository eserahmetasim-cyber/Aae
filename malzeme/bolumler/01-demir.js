// Bolum 01 — Isitinca kuculen metal: demirde HMK -> YMK (912 C)
//
// SAYILAR (hepsi asagida turetilir ya da kaynagi yazilir):
//  HMK: hucrede 2 atom, koordinasyon 8, ADF = pi*sqrt(3)/8 = 0,680
//  YMK: hucrede 4 atom, koordinasyon 12, ADF = pi/(3*sqrt(2)) = 0,740
//  alfa -> gama 912 C (Callister & Rethwisch, Bol. 9, Fe-Fe3C diyagrami)
//  912 C'de kafes parametreleri (olcum): a_HMK ~ 0,2904 nm, a_YMK ~ 0,3647 nm
//   atom basina hacim: 0,2904^3/2 = 0,012245 ; 0,3647^3/4 = 0,012127 nm^3
//   fark = -%0,96  -> ekranda "yaklasik %1"
//  C cozunurlugu: ferrit en cok %0,022 (727 C), ostenit en cok %2,14 (1147 C)
//
// Atomlarin HMK konumundan YMK konumuna ekrandaki gecisi SEMATIKTIR:
// bire bir eslesme icin Bain karsiligi kullanildi (xy x0,888, z x1,256).
// Isitmadaki gercek donusum cekirdeklenme + buyume ile olur; ekranda
// mekanizma iddia edilmez, yalnizca "yeniden dizilir" denir.
import { THREE, sahneKur, atomYap, cubukYap, cubukGer, yorunge, kadrajKaydir,
  kar, gecis, pencere, sinirla } from '../motor/temel.js';

export const SURE = 45;

const A_HMK = 0.2904, A_YMK = 0.3647;
const SXY = (A_YMK / Math.SQRT2) / A_HMK;   // 0,888
const SZ = A_YMK / A_HMK;                   // 1,256
const R_CUBUK = 0.2;                        // top-cubuk gosterimde atom yaricapi (a biriminde)
const R_HMK = Math.sqrt(3) / 4;             // degen kureler: 0,433 a
const R_YMK = (Math.SQRT2 / 4) * SZ;        // 0,354 a_YMK = 0,444 a_HMK

let S, atomlar = [], kenarHMK = [], kenarYMK = [], baglar = [];
const anahtar = (p) => p.join(',');

// kristal (x,y,z) -> three (x, z, y): kristalin z ekseni ekranda dikey
function konum(p, d, olcek) {
  const sx = kar(1, SXY, d) * olcek, sz = kar(1, SZ, d) * olcek;
  return new THREE.Vector3(p[0] * sx, p[2] * sz, p[1] * sx);
}

const HMK_KOSE = [];
for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) HMK_KOSE.push([x, y, z]);
const HMK_MERKEZ = [0.5, 0.5, 0.5];
const YMK_KOSE = [];
for (const z of [0, 1]) YMK_KOSE.push([0, 0, z], [1, 1, z], [2, 0, z], [1, -1, z]);
const YMK_YUZ = [[1, 0, 0], [1, 0, 1], [0.5, 0.5, 0.5], [1.5, 0.5, 0.5], [0.5, -0.5, 0.5], [1.5, -0.5, 0.5]];

function kupKenarlari(koseler, uz2) {
  const k = [];
  for (let i = 0; i < koseler.length; i++) for (let j = i + 1; j < koseler.length; j++) {
    const d2 = koseler[i].reduce((s, v, n) => s + (v - koseler[j][n]) ** 2, 0);
    if (Math.abs(d2 - uz2) < 1e-6 || Math.abs(d2 - 1) < 1e-6 && uz2 === 2 && koseler[i][2] !== koseler[j][2]) k.push([koseler[i], koseler[j]]);
  }
  return k;
}

export function kur(tuval) {
  S = sahneKur(tuval);
  const hmkSet = new Set(HMK_KOSE.concat([HMK_MERKEZ]).map(anahtar));
  const ymkSet = new Set(YMK_KOSE.concat(YMK_YUZ).map(anahtar));
  const ekle = (p) => {
    const m = atomYap(S.sahne);
    atomlar.push({ p, m, hmk: hmkSet.has(anahtar(p)), ymk: ymkSet.has(anahtar(p)),
      hmkOzel: anahtar(p) === anahtar(HMK_MERKEZ), ymkOzel: YMK_YUZ.some((q) => anahtar(q) === anahtar(p)) });
  };
  for (let i = -1; i <= 3; i++) for (let j = -2; j <= 2; j++) for (let k = -1; k <= 2; k++) ekle([i, j, k]);
  for (let i = -1; i <= 2; i++) for (let j = -2; j <= 1; j++) for (let k = -1; k <= 1; k++) ekle([i + 0.5, j + 0.5, k + 0.5]);
  for (const [p, q] of kupKenarlari(HMK_KOSE, 1)) kenarHMK.push({ p, q, m: cubukYap(S.sahne) });
  // YMK kupunun kenarlari: tabanda kosegen komsular (uzaklik^2 = 2), dikeyde 1
  for (const [p, q] of kupKenarlari(YMK_KOSE, 2)) kenarYMK.push({ p, q, m: cubukYap(S.sahne) });
  for (const q of HMK_KOSE) baglar.push({ p: HMK_MERKEZ, q, m: cubukYap(S.sahne, 0xffb347) });
}

const CELIK = new THREE.Color(0x9fb3c8), ILIK = new THREE.Color(0x7d5a50), SICAK = new THREE.Color(0xff7a2e), KOR = new THREE.Color(0xff3a00);
const VURGU = new THREE.Color(0xffa62b), VURGU_SICAK = new THREE.Color(0xfff1b8);

// Zaman cizelgesi (saniye)
export function durum(t) {
  const d = gecis(t, 17.0, 20.0);                      // 0 = HMK, 1 = YMK
  const sicak = t < 11 ? 20 : t < 16.5 ? kar(20, 912, gecis(t, 11, 16.5)) : 912;
  const isi = (sicak - 20) / 892;                      // 0..1
  const hmkOdak = pencere(t, 3.6, 16.6, 0.7);          // HMK hucresi vurgulu
  const ymkOdak = pencere(t, 20.2, 41.5, 0.7);         // YMK hucresi vurgulu
  const hmkDeg = pencere(t, 7.6, 10.8, 0.6);           // degen kureler (HMK)
  const ymkDeg = pencere(t, 24.8, 28.6, 0.6);          // degen kureler (YMK)
  const hayalet = 1 - Math.max(pencere(t, 4.2, 12.0, 0.8), pencere(t, 21.0, 41.5, 0.8));
  return { d, sicak, isi, hmkOdak, ymkOdak, hmkDeg, ymkDeg, hayalet };
}

export function kare(t) {
  const u = durum(t);
  // isil genlesme: 20 -> 912 C arasinda dogrusal ~%1,3 (alfa ~14,5e-6 /K)
  const olcek = 1 + 0.013 * u.isi;
  // celik grisi -> koyu kizil -> turuncu (isinan celigin gercek renk sirasi)
  const renkTaban = u.isi < 0.5 ? CELIK.clone().lerp(ILIK, u.isi * 2) : ILIK.clone().lerp(SICAK, (u.isi - 0.5) * 2 * 0.9);
  const renkVurgu = VURGU.clone().lerp(VURGU_SICAK, u.isi);
  for (const a of atomlar) {
    a.m.position.copy(konum(a.p, u.d, olcek));
    const odak = Math.max(a.hmk ? u.hmkOdak : 0, a.ymk ? u.ymkOdak : 0);
    let r = kar(0.13, R_CUBUK, odak);
    if (a.hmk) r = kar(r, R_HMK, u.hmkDeg);
    if (a.ymk) r = kar(r, R_YMK, u.ymkDeg);
    a.m.scale.setScalar(r * olcek);
    const gorun = Math.max(odak, u.hayalet * 0.4);
    a.m.material.opacity = gorun;
    a.m.visible = gorun > 0.01;
    a.m.material.depthWrite = gorun > 0.6;
    const ozel = Math.max(a.hmkOzel ? u.hmkOdak : 0, a.ymkOzel ? u.ymkOdak : 0);
    a.m.material.color.copy(renkTaban).lerp(renkVurgu, ozel * 0.95);
    a.m.material.emissive.copy(KOR);
    a.m.material.emissiveIntensity = (0.42 + 0.25 * ozel) * u.isi * u.isi;
  }
  const ger = (liste, gorun, r) => {
    for (const k of liste) {
      cubukGer(k.m, konum(k.p, u.d, olcek), konum(k.q, u.d, olcek), r);
      k.m.material.opacity = gorun;
      k.m.visible = gorun > 0.01;
    }
  };
  ger(kenarHMK, u.hmkOdak * 0.9, 0.018);
  ger(kenarYMK, u.ymkOdak * 0.9, 0.018);
  ger(baglar, pencere(t, 5.6, 7.8, 0.5) * 0.95, 0.03);

  // Kamera: once HMK hucresinin, sonra YMK hucresinin merkezine bakar
  const g = gecis(t, 16.8, 21.0);
  const hedef = konum([1, 0, 0.5], u.d, olcek).lerp(konum([0.5, 0.5, 0.5], u.d, olcek), gecis(t, 2.6, 4.6)).lerp(konum([1, 0, 0.5], u.d, olcek), g);
  // Uzaklik, hucrenin 470-1130 px bandina sigmasi icin secildi (4158/D piksel/birim)
  const hmkUzak = kar(kar(8.6, 11.5, gecis(t, 2.8, 5.0)), 14.2, u.hmkDeg);
  const ymkUzak = kar(13.6, 16.8, u.ymkDeg);
  const uzak = kar(hmkUzak, ymkUzak, gecis(t, 19.6, 21.6));
  yorunge(S.kamera, hedef, uzak, 0.55 + t * 0.085, 0.36);
  kadrajKaydir(S.kamera, 165);                          // kafes merkezi ~795 px'e
  S.cizici.render(S.sahne, S.kamera);
  return u;
}
