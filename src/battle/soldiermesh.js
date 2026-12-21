// Soldiers built in code: jointed bodies at three levels of detail. Each vertex carries the limb it belongs to and what it is made of;
// crowd.js bends the limbs in the vertex shader.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { BLADE, SPEAR, BOW } from './armies.js';

export const P = { torso: 0, head: 1, uaL: 2, faL: 3, uaR: 4, faR: 5, thL: 6, shL: 7, thR: 8, shR: 9, cape: 10 };
export const M = { cloth: 0, trim: 1, steel: 2, leather: 3, skin: 4, wood: 5, iron: 6, gold: 7, shield: 8, mail: 9, hair: 10 };

export class Kit {
  constructor() { this.parts = []; }
  add(g, part, mat, m) {
    if (g.index === null) { const n = g.attributes.position.count; g.setIndex([...Array(n).keys()]); }
    if (m) g.applyMatrix4(m); const n = g.attributes.position.count;
    g.setAttribute('part', new THREE.BufferAttribute(new Float32Array(n).fill(part), 1)); g.setAttribute('mat', new THREE.BufferAttribute(new Float32Array(n).fill(mat), 1));
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv', 'part', 'mat'].includes(k)) g.deleteAttribute(k);
    this.parts.push(g); return this;
  }
  // stacked elliptical rings: [y, rx, rz, zOffset]
  rings(list, part, mat, seg = 10, x = 0, z = 0, cap = true) {
    const pos = [], uv = [], idx = [], R = list.length;
    for (let j = 0; j < R; j++) { const [y, rx, rz, oz = 0] = list[j]; for (let i = 0; i <= seg; i++) { const a = i / seg * Math.PI * 2; pos.push(x + Math.sin(a) * rx, y, z + oz + Math.cos(a) * rz); uv.push(i / seg, j / (R - 1)); } }
    const up = list[R - 1][0] > list[0][0];
    for (let j = 0; j < R - 1; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + 1, c = a + seg + 1, d = c + 1; if (up) idx.push(a, b, c, b, d, c); else idx.push(a, c, b, b, c, d); }
    if (cap) for (const [j, top] of [[0, !up], [R - 1, up]]) { const k = pos.length / 3; pos.push(x, list[j][0], z + (list[j][3] || 0)); uv.push(0.5, 0.5); for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i; if (top) idx.push(k, a, a + 1); else idx.push(k, a + 1, a); } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals(); return this.add(g, part, mat);
  }
  // tapered rod between two points
  rod(a, b, r0, r1, part, mat, seg = 7) {
    const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), g = new THREE.CylinderGeometry(r1, r0, d.length(), seg, 1);
    return this.add(g, part, mat, new THREE.Matrix4().compose(A.add(B).multiplyScalar(0.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), new THREE.Vector3(1, 1, 1)));
  }
  ball(p, r, part, mat, sx = 1, sy = 1, sz = 1, seg = 9) { return this.add(new THREE.SphereGeometry(r, seg, Math.max(4, seg * 0.7 | 0)), part, mat, new THREE.Matrix4().compose(new THREE.Vector3(...p), new THREE.Quaternion(), new THREE.Vector3(sx, sy, sz))); }
  box(p, s, part, mat, rot = [0, 0, 0]) { return this.add(new THREE.BoxGeometry(...s), part, mat, new THREE.Matrix4().compose(new THREE.Vector3(...p), new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot)), new THREE.Vector3(1, 1, 1))); }
  build() { const g = mergeGeometries(this.parts); g.computeBoundingSphere(); return g; }
}

function shieldFace(k, side, seg, rows) {      // Wardens carry tall teardrops, the Levy broad rounds
  const pos = [], uv = [], idx = [], cx = 0.30, cy = 0.98, z0 = 0.10;
  if (side === 0) for (let j = 0; j <= rows; j++) { const v = j / rows, w = v < 0.45 ? Math.sqrt(1 - Math.pow(1 - v / 0.45, 2)) * 0.27 : 0.27 * Math.cos((v - 0.45) / 0.55 * 1.5); for (let i = 0; i <= seg; i++) { const u = i / seg * 2 - 1; pos.push(cx + u * w, cy + 0.46 - v * 1.02, z0 + 0.06 - u * u * 0.09); uv.push(u * w / 0.27 * 0.5 + 0.5, 1 - v); } }
  else for (let j = 0; j <= rows; j++) { const r = Math.max(0.001, j / rows); for (let i = 0; i <= seg; i++) { const a = -i / seg * Math.PI * 2; pos.push(cx + Math.cos(a) * r * 0.36, cy + Math.sin(a) * r * 0.36, z0 + 0.09 * (1 - r * r)); uv.push(0.5 + Math.cos(a) * r * 0.5, 0.5 + Math.sin(a) * r * 0.5); } }
  for (let j = 0; j < rows; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + 1, c = a + seg + 1, d = c + 1; idx.push(a, c, b, b, c, d, a, b, c, b, d, c); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx.filter((_, i) => (i / 3 | 0) % 4 < 2)); g.computeVertexNormals(); k.add(g, P.faL, M.shield);
}
function arms(k, type, lod) {
  const s = lod === 2 ? 3 : lod ? 5 : 8, hx = -0.27;
  if (type === BLADE) { k.box([hx, 0.90, 0.46], [lod ? 0.05 : 0.045, 0.012, 0.76], P.faR, M.steel); if (lod < 2) { k.box([hx, 0.90, 0.075], [0.035, 0.2, 0.03], P.faR, M.iron); k.rod([hx, 0.9, -0.09], [hx, 0.9, 0.07], 0.016, 0.016, P.faR, M.leather, s); k.ball([hx, 0.9, -0.1], 0.028, P.faR, M.gold, 1, 1, 1, 5); } if (!lod) k.box([hx, 0.90, 0.87], [0.03, 0.01, 0.07], P.faR, M.steel); }
  else if (type === SPEAR) { k.rod([hx, 0.9, -0.95], [hx, 0.9, 1.75], 0.017, 0.015, P.faR, M.wood, s); k.rod([hx, 0.9, 1.72], [hx, 0.9, 2.06], lod ? 0.04 : 0.036, 0.002, P.faR, M.steel, lod ? 3 : 4); if (!lod) k.rod([hx, 0.9, 1.6], [hx, 0.9, 1.74], 0.024, 0.024, P.faR, M.iron); }
  else { const x = 0.27, n = lod ? 4 : 10; let q = null; for (let i = 0; i <= n; i++) { const t = i / n * 2 - 1, p = [x, 0.86 - 0.30 * (1 - t * t) + 0.22, t * 0.86]; if (q) k.rod(q, p, 0.016, 0.014, P.faL, M.wood, lod ? 3 : 6); q = p; } if (!lod) k.rod([x, 1.08, -0.86], [x, 1.08, 0.86], 0.003, 0.003, P.faL, M.trim, 3); if (lod < 2) k.rod([-0.08, 0.98, -0.17], [0.10, 1.52, -0.19], 0.055, 0.065, P.torso, M.leather, s); }
}
export function soldier(side, type, lod, hero = null) {
  const k = new Kit(), bow = type === BOW;
  if (lod === 3) {      // a figure a few pixels tall: legs, coat, head, weapon
    k.rings([[0.0, 0.10, 0.07], [0.7, 0.16, 0.11]], P.torso, M.leather, 4, 0, 0, false); k.rings([[0.7, 0.24, 0.16], [1.48, 0.23, 0.14]], P.torso, M.cloth, 4, 0, 0, false); k.rings([[1.48, 0.12, 0.12], [1.84, 0.04, 0.04]], P.head, bow ? M.leather : M.steel, 4, 0, 0, false);
    if (type === SPEAR) k.rod([-0.27, 0.9, -0.95], [-0.27, 0.9, 2.0], 0.03, 0.02, P.faR, M.wood, 3); if (type === BLADE) shieldFace(k, side, side ? 5 : 1, 1); return k.build();
  }
  if (lod === 2) {
    k.rings([[0.72, 0.21, 0.17], [1.0, 0.17, 0.13], [1.46, 0.22, 0.14]], P.torso, M.cloth, 5); k.rings([[1.5, 0.09, 0.1], [1.66, 0.12, 0.13], [1.82, 0.03, 0.03]], P.head, bow ? M.leather : M.steel, 4, 0, 0, false);
    for (const [x, a, b, u, f] of [[0.1, P.thL, P.shL, P.uaL, P.faL], [-0.1, P.thR, P.shR, P.uaR, P.faR]]) { k.rod([x, 0.82, 0], [x, 0, 0], 0.075, 0.06, a, M.leather, 3); k.rod([x * 2.5, 1.45, 0], [x * 2.7, 0.9, 0], 0.055, 0.045, u, M.mail, 3); void b; void f; }
    arms(k, type, 2); if (type === BLADE) shieldFace(k, side, side ? 6 : 1, side ? 1 : 3); return k.build();
  }
  const s = lod ? 6 : 14, L = !lod;
  // body: mail shirt under a belted surcoat with a flared skirt
  k.rings(L ? [[0.62, 0.235, 0.20], [0.78, 0.215, 0.175], [0.93, 0.18, 0.138], [1.0, 0.17, 0.128], [1.12, 0.185, 0.14], [1.28, 0.205, 0.15, 0.012], [1.40, 0.20, 0.135], [1.475, 0.13, 0.10]] : [[0.62, 0.235, 0.20], [0.98, 0.17, 0.13], [1.28, 0.205, 0.15], [1.475, 0.13, 0.10]], P.torso, M.cloth, s);
  k.rings([[0.955, 0.188, 0.146], [1.005, 0.182, 0.14]], P.torso, M.leather, s, 0, 0, false);
  k.rings([[1.45, 0.075, 0.075], [1.56, 0.062, 0.066]], P.torso, M.mail, L ? 10 : 5);
  if (L) { k.box([0, 0.98, 0.15], [0.05, 0.045, 0.02], P.torso, M.gold); k.box([0.17, 0.9, 0.05], [0.07, 0.11, 0.09], P.torso, M.leather); k.rings([[1.38, 0.19, 0.14], [1.44, 0.17, 0.125], [1.5, 0.09, 0.09]], P.torso, bow ? M.leather : M.mail, 14); }
  // head and helm
  k.ball([0, 1.645, 0.005], 0.1, P.head, M.skin, 0.86, 1.15, 1, L ? 14 : 6);
  if (L) { k.box([0, 1.632, 0.105], [0.022, 0.045, 0.03], P.head, M.skin, [0.3, 0, 0]); k.ball([0, 1.565, 0.05], 0.055, P.head, M.hair, 0.95, 0.75, 0.8, 8); }
  if (hero) { k.ball([0, 1.675, -0.02], 0.107, P.head, M.hair, 0.95, 1.08, 1.02, 14); k.rings([[1.3, 0.05, 0.02, -0.13], [1.45, 0.085, 0.04, -0.12], [1.62, 0.09, 0.05, -0.08]], P.head, M.hair, 10); k.rings([[1.675, 0.099, 0.112], [1.70, 0.1, 0.114]], P.head, M.gold, 16, 0, -0.005, false); }
  else if (bow) k.rings(side ? [[1.68, 0.2, 0.21], [1.70, 0.11, 0.125], [1.80, 0.07, 0.08], [1.82, 0.01, 0.01]] : [[1.46, 0.125, 0.12, -0.02], [1.6, 0.115, 0.11, -0.04], [1.72, 0.115, 0.13, -0.01], [1.80, 0.06, 0.07, -0.03], [1.83, 0.01, 0.01, -0.06]], P.head, side ? M.leather : M.cloth, s, 0, 0, false);
  else if (side === 0) { k.rings([[1.675, 0.112, 0.128], [1.74, 0.106, 0.12], [1.82, 0.066, 0.075], [1.88, 0.01, 0.012]], P.head, M.steel, s, 0, 0, false); k.rings([[1.47, 0.125, 0.115], [1.58, 0.105, 0.105, -0.02], [1.69, 0.108, 0.115, -0.012]], P.head, M.mail, s, 0, -0.018, false); if (L) { k.box([0, 1.65, 0.128], [0.02, 0.1, 0.012], P.head, M.steel); k.rings([[1.67, 0.117, 0.133], [1.695, 0.115, 0.131]], P.head, M.gold, 14, 0, 0, false); } }
  else { k.rings([[1.70, 0.19, 0.205], [1.715, 0.112, 0.128], [1.78, 0.10, 0.115], [1.835, 0.055, 0.062], [1.85, 0.005, 0.005]], P.head, M.iron, s, 0, 0, false); if (L) k.box([0, 1.79, 0], [0.012, 0.1, 0.2], P.head, M.iron); }
  // limbs
  for (const q of [1, -1]) {
    const x = 0.225 * q, ua = q > 0 ? P.uaL : P.uaR, fa = q > 0 ? P.faL : P.faR, th = q > 0 ? P.thL : P.thR, sh = q > 0 ? P.shL : P.shR, lx = 0.098 * q, z = lod ? 5 : 10;
    k.rings([[1.13, 0.05, 0.053], [1.3, 0.061, 0.064], [1.44, 0.068, 0.072], [1.485, 0.03, 0.03]], ua, bow ? M.trim : M.mail, z, x);
    if (L && !bow) k.rings([[1.33, 0.092, 0.095], [1.41, 0.088, 0.092], [1.475, 0.06, 0.065], [1.51, 0.01, 0.01]], ua, side ? M.leather : M.steel, 12, x + 0.012 * q, 0, false);
    k.rings([[0.94, 0.036, 0.038], [1.06, 0.049, 0.05], [1.18, 0.05, 0.053]], fa, M.leather, z, x + 0.03 * q); k.ball([x + 0.038 * q, 0.90, 0.005], 0.043, fa, hero ? M.leather : M.skin, 0.75, 1.15, 1, lod ? 4 : 8);
    k.rings([[0.46, 0.058, 0.064], [0.62, 0.075, 0.08], [0.88, 0.088, 0.095]], th, M.trim, z, lx); k.rings([[0.075, 0.046, 0.052], [0.28, 0.062, 0.068, -0.01], [0.42, 0.058, 0.063], [0.51, 0.056, 0.06]], sh, M.leather, z, lx);
    k.rings([[0.0, 0.052, 0.125, 0.05], [0.05, 0.052, 0.12, 0.045], [0.10, 0.045, 0.055, 0.0]], sh, M.leather, z, lx); if (L && side === 0 && !bow) k.ball([lx, 0.49, 0.045], 0.056, sh, M.steel, 1, 1.15, 0.7, 8);
  }
  arms(k, type, lod); if (type === BLADE || (hero && hero.kind === 'blade')) { shieldFace(k, side, side ? (L ? 24 : 9) : (L ? 8 : 3), L ? 10 : 3); k.ball([0.30, 0.98, side ? 0.19 : 0.16], 0.06, P.faL, M.iron, 1, 1, 0.55, L ? 10 : 5); }
  if (hero) {      // a cloak that swings behind
    const g = new THREE.PlaneGeometry(0.62, 1.12, 30, 14); const a = g.attributes.position; for (let i = 0; i < a.count; i++) { const x = a.getX(i), v = 0.5 - a.getY(i) / 1.12, w = 0.62 + v * 0.55; a.setXYZ(i, x * w, 1.47 - v * 1.12, -0.15 - v * 0.12 - Math.cos(x * 5) * 0.03 + Math.sin(x * 21) * 0.05 * v - Math.sin(x * 47 + v * 3) * 0.018 * v); }
    g.computeVertexNormals(); k.add(g, P.cape, M.cloth); k.ball([0.13, 1.46, 0.1], 0.03, P.torso, M.gold, 1, 1, 0.6, 8); k.ball([-0.13, 1.46, 0.1], 0.03, P.torso, M.gold, 1, 1, 0.6, 8);
  }
  return k.build();
}
