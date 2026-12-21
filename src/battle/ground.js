// The battlefield as pure numbers: heights, tide, bridge piers and objectives. No rendering, so the simulation can run in Node.
export const FIELD = { W: 2400, D: 1600, HX: 1200, HZ: 800 };
export const BRIDGE = { x: 0, z0: -440, z1: 620, step: 22, pier: 3.4, deck: 15 };
// arches that have fallen in, by pier index
export const FALLEN = new Set([-9, -8, -1, 0, 1, 9, 10, 11, 17, 21, 22, 24]);
export const POINTS = [
  { id: 'mound', name: 'Bell Mound', x: -10, z: -230, r: 55 },
  { id: 'span', name: 'Broken Span', x: 0, z: 0, r: 50 },
  { id: 'wrecks', name: 'The Wrecks', x: 30, z: 215, r: 55 },
];
export const TIDE = { low: -1.5, high: 1.35, start: 60, full: 780 };

export function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const hash = (i, j) => { let h = Math.imul(i, 374761393) + Math.imul(j, 668265263); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
function noise(x, z) {
  const i = Math.floor(x), j = Math.floor(z), u = x - i, v = z - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
  return (hash(i, j) * (1 - a) + hash(i + 1, j) * a) * (1 - b) + (hash(i, j + 1) * (1 - a) + hash(i + 1, j + 1) * a) * b;
}
const fbm = (x, z, o = 4) => { let s = 0, a = 0.5; for (let k = 0; k < o; k++) { s += a * noise(x, z); x = x * 2.03 + 17.1; z = z * 2.03 + 9.7; a *= 0.5; } return s; };

const SLOPE = 0.0075, MID = 2.2;
export function rawHeight(x, z) {
  let h = MID - z * SLOPE;
  h += (fbm(x * 0.012, z * 0.012, 3) - 0.44) * 1.1;
  // tidal creeks wind down the flat to the sea
  for (const [cx, amp, ph] of [[-175, 38, 0.4], [190, 46, 2.1], [-560, 60, 1.2], [610, 52, 3.3]]) {
    const d = Math.abs(x - cx - Math.sin(z * 0.011 + ph) * amp - Math.sin(z * 0.031) * 9);
    h -= 1.0 * (1 - smooth(4, 20, d)) * smooth(-260, 60, z);
  }
  const m = POINTS[0], md = Math.hypot(x - m.x + 45, z - m.z); h += 6.5 * (1 - smooth(8, 85, md));
  const dune = smooth(-400, -560, z); h += dune * (5 + 26 * Math.pow(fbm(x * 0.0065 + 3, z * 0.009, 4), 1.5));
  h += smooth(880, 1180, Math.abs(x)) * (6 + 46 * fbm(x * 0.006, z * 0.006 + 40, 4)) * smooth(520, 200, z);
  h -= smooth(540, 780, z) * 9;
  return h;
}
const CELL = 4, NX = FIELD.W / CELL + 1, NZ = FIELD.D / CELL + 1;
export const HGRID = { data: new Float32Array(NX * NZ), NX, NZ, CELL };
for (let j = 0; j < NZ; j++) for (let i = 0; i < NX; i++) HGRID.data[j * NX + i] = rawHeight(i * CELL - FIELD.HX, j * CELL - FIELD.HZ);
export function heightAt(x, z) {
  let u = (x + FIELD.HX) / CELL, v = (z + FIELD.HZ) / CELL;
  u = u < 0 ? 0 : u > NX - 1.001 ? NX - 1.001 : u; v = v < 0 ? 0 : v > NZ - 1.001 ? NZ - 1.001 : v;
  const i = u | 0, j = v | 0, a = u - i, b = v - j, k = j * NX + i, d = HGRID.data;
  return (d[k] * (1 - a) + d[k + 1] * a) * (1 - b) + (d[k + NX] * (1 - a) + d[k + NX + 1] * a) * b;
}
export const tideAt = (t) => TIDE.low + (TIDE.high - TIDE.low) * smooth(TIDE.start, TIDE.full, t);
// the furthest seaward line (z) on which men can still stand and fight
export const shoreZ = (tide) => (MID - tide + 0.45) / SLOPE;
export const pierExists = (k) => { const z = k * BRIDGE.step; return z >= BRIDGE.z0 && z <= BRIDGE.z1; };
// push a point out of the nearest bridge pier; returns null when it is clear
const _p = { x: 0, z: 0 };
export function pierPush(x, z, r) {
  if (x > 9 || x < -9) return null;
  const k = Math.round(z / BRIDGE.step); if (!pierExists(k)) return null;
  const hx = 4.6 + r, hz = 2.6 + r, dx = x - BRIDGE.x, dz = z - k * BRIDGE.step;
  const ox = hx - Math.abs(dx), oz = hz - Math.abs(dz); if (ox <= 0 || oz <= 0) return null;
  _p.x = x; _p.z = z; if (ox < oz) _p.x += dx < 0 ? -ox : ox; else _p.z += dz < 0 ? -oz : oz;
  return _p;
}
