// Ortak 3B temel: sahne, isik, atom/kenar yardimcilari, zaman egrileri.
// Her bolum bunu kullanir; bolum dosyasi yalnizca "ne zaman ne gorunur"u anlatir.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export { THREE };

export const G = 1080, Y = 1920;

export const sinirla = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const kar = (a, b, t) => a + (b - a) * t;
export const yumusak = (t) => { t = sinirla(t); return t * t * (3 - 2 * t); };
// t, [a,b] araliginda 0'dan 1'e yumusak gecer
export const gecis = (t, a, b) => yumusak((t - a) / (b - a));
// [a,b] araliginda gorunur; kenarlarda f saniyelik giris/cikis
export const pencere = (t, a, b, f = 0.45) =>
  Math.min(gecis(t, a, a + f), 1 - gecis(t, b - f, b));

export function sahneKur(tuval) {
  const cizici = new THREE.WebGLRenderer({ canvas: tuval, antialias: true, alpha: true, preserveDrawingBuffer: true });
  cizici.setSize(G, Y, false);
  cizici.setPixelRatio(1);
  cizici.toneMapping = THREE.ACESFilmicToneMapping;
  cizici.toneMappingExposure = 1.05;
  const sahne = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(cizici);
  sahne.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  sahne.environmentIntensity = 0.75;
  const anahtar = new THREE.DirectionalLight(0xffffff, 2.2);
  anahtar.position.set(4, 7, 5);
  sahne.add(anahtar);
  const dolgu = new THREE.DirectionalLight(0x8fb4ff, 0.7);
  dolgu.position.set(-5, 2, -3);
  sahne.add(dolgu);
  const kamera = new THREE.PerspectiveCamera(26, G / Y, 0.1, 200);
  return { cizici, sahne, kamera };
}

const KURE = new THREE.SphereGeometry(1, 48, 32);
const SILINDIR = new THREE.CylinderGeometry(1, 1, 1, 20, 1, true);

export function atomYap(sahne, renk = 0x9fb3c8) {
  const m = new THREE.MeshStandardMaterial({ color: renk, metalness: 0.85, roughness: 0.32, transparent: true });
  const a = new THREE.Mesh(KURE, m);
  sahne.add(a);
  return a;
}

export function cubukYap(sahne, renk = 0xe8eef5, opak = 1) {
  const m = new THREE.MeshStandardMaterial({ color: renk, metalness: 0.2, roughness: 0.6, transparent: true, opacity: opak });
  const c = new THREE.Mesh(SILINDIR, m);
  sahne.add(c);
  return c;
}

const _y = new THREE.Vector3(0, 1, 0), _d = new THREE.Vector3();
// Silindiri p ile q noktalari arasina gerer
export function cubukGer(c, p, q, r) {
  _d.subVectors(q, p);
  const boy = _d.length();
  c.position.copy(p).addScaledVector(_d, 0.5);
  c.quaternion.setFromUnitVectors(_y, _d.normalize());
  c.scale.set(r, boy, r);
}

// Kamerayi hedef cevresinde yorungeye oturtur (aci radyan, yukseklik acisi radyan)
export function yorunge(kamera, hedef, uzaklik, aci, egim) {
  kamera.position.set(
    hedef.x + uzaklik * Math.cos(egim) * Math.sin(aci),
    hedef.y + uzaklik * Math.sin(egim),
    hedef.z + uzaklik * Math.cos(egim) * Math.cos(aci));
  kamera.lookAt(hedef);
}

// Dikey karede kafes merkezi ekranin ortasindan yukari/asagi kaydirilir (piksel)
export function kadrajKaydir(kamera, dyPiksel) {
  kamera.setViewOffset(G, Y, 0, dyPiksel, G, Y);
}

// --- Ornekli (instanced) cizim: yuzlerce atom/bag icin tek cizim cagrisi ---
const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _s = new THREE.Vector3(), _p = new THREE.Vector3();
export function atomOrnekli(ust, adet, metal = 0.85, puruz = 0.32) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: metal, roughness: puruz, transparent: true });
  const o = new THREE.InstancedMesh(KURE, m, adet);
  o.frustumCulled = false;
  ust.add(o);
  return o;
}
export function cubukOrnekli(ust, adet) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: 0.2, roughness: 0.6, transparent: true });
  const o = new THREE.InstancedMesh(SILINDIR, m, adet);
  o.frustumCulled = false;
  ust.add(o);
  return o;
}
export function atomKoy(o, i, p, r, renk) {
  _q.identity(); _s.setScalar(r);
  o.setMatrixAt(i, _m.compose(p, _q, _s));
  if (renk) o.setColorAt(i, renk);
}
// r = 0 verilirse cubuk gorunmez olur
export function cubukKoy(o, i, p, q, r, renk) {
  _d.subVectors(q, p);
  const boy = _d.length();
  _p.copy(p).addScaledVector(_d, 0.5);
  _q.setFromUnitVectors(_y, _d.normalize());
  _s.set(r, boy, r);
  o.setMatrixAt(i, _m.compose(_p, _q, _s));
  if (renk) o.setColorAt(i, renk);
}
export function ornekBitir(o, adet) {
  if (adet !== undefined) o.count = adet;
  o.instanceMatrix.needsUpdate = true;
  if (o.instanceColor) o.instanceColor.needsUpdate = true;
}
// Tekrarlanabilir rastgele sayi (her render ayni sahne)
export function rastgele(tohum) {
  let a = tohum >>> 0;
  return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
