// Bolum 02 — Metal neden egilir, cam neden kirilir? (kenar dislokasyonu)
//
// DAYANAKLAR
//  - Kenar dislokasyonu = fazladan yarim atom duzlemi; cizgisel kusur
//    (Callister & Rethwisch Bol. 4; Hull & Bacon).
//  - Kayma, baglarin sirayla kopup yeniden kurulmasiyla ilerler; dislokasyon
//    yuzeye cikinca bir Burgers vektoru (b) kadar basamak kalir (Callister Bol. 7).
//  - Kusursuz kristalin teorik kayma dayanimi ~G/2pi mertebesindedir; saf tek
//    kristallerde olculen deger bunun 100 - 10 000 kat altindadir (Dieter,
//    Mechanical Metallurgy). Ekranda bu araligin alt ucu yazilir: "yuzlerce kat".
//  - Kristal olmayan camda oda sicakliginda dislokasyon kaymasi yoktur; gevrek
//    kirilir (Callister Bol. 12).
//
// SEMATIK OLANLAR
//  - Kafes basit kubik cizildi (gercek metaller YMK/HMK/SDH); amac yarim duzlemi
//    ve kaymayi okutmak.
//  - Atom yer degistirmesi u_x = (b/2pi) * atan2(y, x - x_d): izotrop elastik
//    kenar dislokasyonunun yalniz x bileseni. y bileseni cizilmedi.
//  - Cam tek tur atomdan duzensiz bir ag olarak cizildi (gercekte Si-O agi).
import { THREE, sahneKur, atomOrnekli, cubukOrnekli, atomKoy, cubukKoy, ornekBitir, rastgele,
  yorunge, kadrajKaydir, kar, gecis, pencere, yumusak, sinirla } from '../motor/temel.js';

export const SURE = 46;

const NX = 12, NUST = 4, NZ = 3;
const R_ATOM = 0.33, R_BAG = 0.05;
let S, kafes, atomO, bagO, siteler = [], baglar = [], caprazAlt = [], ustSira = [];
let oklar, isaret, hali, haliGeo, haliX0, cam, camAtomO, camBagO, camAtom = [], camBag = [];

const CELIK = new THREE.Color(0x9fb3c8), VURGU = new THREE.Color(0xffa62b), BAG = new THREE.Color(0xc9d6e2);
const GERGIN = new THREE.Color(0xff4530), CAMRENK = new THREE.Color(0x8fd6ea);

function okYap(ust) {
  const g = new THREE.Group();
  const m = new THREE.MeshStandardMaterial({ color: 0xffa62b, emissive: 0xff7a00, emissiveIntensity: 0.35, roughness: 0.5, transparent: true });
  const govde = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 2.6, 16), m);
  govde.rotation.z = Math.PI / 2;
  const uc = new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.7, 20), m);
  uc.rotation.z = -Math.PI / 2;
  uc.position.x = 1.6;
  g.add(govde, uc);
  g.userData.m = m;
  ust.add(g);
  return g;
}

export function kur(tuval) {
  S = sahneKur(tuval);
  // --- kristal ---
  kafes = new THREE.Group();
  S.sahne.add(kafes);
  const no = (i, j, k) => (i * 2 * NUST + (j + NUST)) * NZ + k;
  for (let i = 0; i < NX; i++) for (let j = -NUST; j < NUST; j++) for (let k = 0; k < NZ; k++)
    siteler.push({ x: i - (NX - 1) / 2, y: j + 0.5, z: k - (NZ - 1) / 2, ust: j >= 0, p: new THREE.Vector3() });
  for (let i = 0; i < NX; i++) for (let j = -NUST; j < NUST; j++) for (let k = 0; k < NZ; k++) {
    if (i + 1 < NX) baglar.push([no(i, j, k), no(i + 1, j, k)]);
    if (j + 1 < NUST && j !== -1) baglar.push([no(i, j, k), no(i, j + 1, k)]);
    if (k + 1 < NZ) baglar.push([no(i, j, k), no(i, j, k + 1)]);
    if (j === -1) caprazAlt.push(no(i, j, k));
    if (j === 0) ustSira.push(no(i, j, k));
  }
  atomO = atomOrnekli(kafes, siteler.length);
  bagO = cubukOrnekli(kafes, baglar.length + caprazAlt.length);
  oklar = [okYap(kafes), okYap(kafes)];
  oklar[0].position.set(0, NUST + 0.55, 0);
  oklar[1].position.set(0, -NUST - 0.55, 0);
  oklar[1].rotation.z = Math.PI;
  // ⊥ isareti: kayma duzleminde, kafesin onunde
  isaret = new THREE.Group();
  const im = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, depthTest: false });
  const sap = new THREE.Mesh(new THREE.BoxGeometry(0.2, 1.5, 0.2), im);
  sap.position.y = 0.75;
  sap.renderOrder = 5;
  const taban = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.2, 0.2), im);
  taban.renderOrder = 5;
  isaret.add(sap, taban);
  isaret.userData.m = im;
  kafes.add(isaret);

  // --- hali ---
  const tuvalH = document.createElement('canvas');
  tuvalH.width = 512; tuvalH.height = 64;
  const c = tuvalH.getContext('2d');
  for (let i = 0; i < 16; i++) { c.fillStyle = i % 2 ? '#8e2f25' : '#c8503c'; c.fillRect(i * 32, 0, 32, 64); }
  c.fillStyle = '#e8c27a'; c.fillRect(0, 0, 512, 7); c.fillRect(0, 57, 512, 7);
  const doku = new THREE.CanvasTexture(tuvalH);
  doku.colorSpace = THREE.SRGBColorSpace;
  haliGeo = new THREE.PlaneGeometry(11, 5.5, 160, 1);
  haliGeo.rotateX(-Math.PI / 2);
  haliX0 = Float32Array.from(haliGeo.attributes.position.array);
  hali = new THREE.Mesh(haliGeo, new THREE.MeshStandardMaterial({ map: doku, roughness: 0.95, metalness: 0, side: THREE.DoubleSide, transparent: true }));
  hali.position.y = -1.0;
  hali.scale.setScalar(1.02);
  S.sahne.add(hali);

  // --- cam: duzensiz ag ---
  cam = new THREE.Group();
  S.sahne.add(cam);
  const r = rastgele(7);
  for (let dene = 0; dene < 6000 && camAtom.length < 170; dene++) {
    const p = new THREE.Vector3((r() - 0.5) * 10.4, (r() - 0.5) * 6.6, (r() - 0.5) * 2.2);
    if (camAtom.every((a) => a.p0.distanceTo(p) > 0.82)) camAtom.push({ p0: p, p: p.clone(), yan: p.x > 0.55 * Math.sin(1.7 * p.y) ? 1 : -1 });
  }
  for (let a = 0; a < camAtom.length; a++) for (let b = a + 1; b < camAtom.length; b++)
    if (camAtom[a].p0.distanceTo(camAtom[b].p0) < 1.18) camBag.push([a, b]);
  camAtomO = atomOrnekli(cam, camAtom.length, 0.1, 0.18);
  camBagO = cubukOrnekli(cam, camBag.length);
}

// Dislokasyon cekirdeginin x konumu (kafes biriminde). +-30 = kristalin disinda.
function cekirdek(t) {
  if (t < 10.4) return -30;
  if (t < 12.6) return kar(-9, -2.5, gecis(t, 10.4, 12.6));       // sol yuzeyden girer
  if (t < 17.4) return -2.5;
  if (t < 24.4) {                                                  // bes adim, her biri 1 b
    const a = (t - 17.4) / 1.4, tam = Math.floor(a);
    return -2.5 + tam + yumusak((a - tam) / 0.75);
  }
  if (t < 27.2) return kar(2.5, 9, gecis(t, 24.4, 27.2));         // sag yuzeyden cikar
  return 30;
}

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _r = new THREE.Color();

export function kare(t) {
  const xd = cekirdek(t);
  // Kusursuz kristali blok halinde kaydirma denemesi: gidip geri gelir
  const blok = 0.3 * Math.sin(Math.PI * sinirla((t - 4.6) / 4.6)) ** 2 * (t < 9.2 ? 1 : 0);
  const icerde = pencere(xd, -6.2, 6.2, 0.6);

  for (const s of siteler) {
    const u = Math.abs(xd) >= 30 ? (xd > 0 ? (s.ust ? 0.5 : -0.5) : 0) : Math.atan2(s.y, s.x - xd) / (2 * Math.PI);
    s.p.set(s.x + u + (s.ust ? blok : 0), s.y, s.z);
  }
  siteler.forEach((s, i) => {
    const w = s.ust ? icerde * Math.exp(-(((s.p.x - xd) / 0.36) ** 2)) : 0;
    atomKoy(atomO, i, s.p, R_ATOM, _r.copy(CELIK).lerp(VURGU, w));
  });
  let n = 0;
  for (const [a, b] of baglar) cubukKoy(bagO, n++, siteler[a].p, siteler[b].p, R_BAG, BAG);
  // Kayma duzlemini gecen baglar: her alt atom en yakin ust atoma baglanir
  for (const a of caprazAlt) {
    let en = null, uz = 9;
    for (const b of ustSira) {
      if (siteler[b].z !== siteler[a].z) continue;
      const d = siteler[a].p.distanceTo(siteler[b].p);
      if (d < uz) { uz = d; en = b; }
    }
    const gerilme = sinirla((uz - 1) / 0.12);
    cubukKoy(bagO, n++, siteler[a].p, siteler[en].p, uz < 1.16 ? R_BAG * 1.25 : 0, _r.copy(BAG).lerp(GERGIN, gerilme));
  }
  ornekBitir(atomO); ornekBitir(bagO);

  const kafesGorun = 1 - gecis(t, 30.8, 31.4);
  atomO.material.opacity = kafesGorun;
  bagO.material.opacity = kafesGorun;
  kafes.visible = kafesGorun > 0.01;
  const kuvvet = Math.max(pencere(t, 4.4, 9.4, 0.4), pencere(t, 17.2, 27.4, 0.4)) * kafesGorun;
  for (const o of oklar) { o.userData.m.opacity = kuvvet; o.visible = kuvvet > 0.01; }
  isaret.position.set(xd, -0.1, 1.9);
  isaret.userData.m.opacity = icerde * pencere(t, 13.6, 27.4, 0.5);
  isaret.visible = isaret.userData.m.opacity > 0.01;

  // Hali: kirisik soldan saga yurur; arkasinda kalan kisim 0,5 birim ilerlemis olur
  const hg = pencere(t, 31.2, 36.4, 0.5);
  hali.visible = hg > 0.01;
  hali.material.opacity = hg;
  if (hali.visible) {
    const xc = kar(-6.5, 6.5, gecis(t, 32.0, 35.8));
    const p = haliGeo.attributes.position.array;
    for (let i = 0; i < p.length; i += 3) {
      const x = haliX0[i];
      p[i] = x + 0.5 * (1 - yumusak((x - xc) / 1.2 + 0.5));
      p[i + 1] = 0.85 * Math.exp(-(((x - xc) / 0.55) ** 2));
    }
    haliGeo.attributes.position.needsUpdate = true;
    haliGeo.computeVertexNormals();
  }

  // Cam: ortadan catlar
  const cg = pencere(t, 36.4, 42.4, 0.5);
  cam.visible = cg > 0.01;
  if (cam.visible) {
    const acik = gecis(t, 39.6, 41.6);
    camAtom.forEach((a, i) => {
      a.p.copy(a.p0); a.p.x += a.yan * acik * 0.75; a.p.y += a.yan * acik * 0.12;
      atomKoy(camAtomO, i, a.p, 0.3, CAMRENK);
    });
    camBag.forEach(([a, b], i) => {
      const kopuk = camAtom[a].yan !== camAtom[b].yan && acik > 0.06;
      cubukKoy(camBagO, i, camAtom[a].p, camAtom[b].p, kopuk ? 0 : R_BAG, BAG);
    });
    ornekBitir(camAtomO); ornekBitir(camBagO);
    camAtomO.material.opacity = cg; camBagO.material.opacity = cg;
  }

  // Kamera: kafes duzlemi okunsun diye onden bakar, hafifce salinir
  const egim = kar(0.12, 0.62, pencere(t, 30.6, 36.8, 0.8));
  yorunge(S.kamera, _a.set(0, 0, 0), 58, kar(0.42, 0.16 * Math.sin(t * 0.33), gecis(t, 2.4, 4.6)), egim);
  kadrajKaydir(S.kamera, kar(40, 165, gecis(t, 2.6, 4.2)));   // kancada kafes baslik altinda kalsin
  S.cizici.render(S.sahne, S.kamera);
  return { xd, blok };
}
