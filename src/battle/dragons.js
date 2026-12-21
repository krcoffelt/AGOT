// Kittiwake, slim and pale with a forked tail, and Old Furrow, broad and rust-brown with ploughshare horns. Both are built and animated in code.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { heightAt, FIELD, BRIDGE } from './ground.js';
import { HAZE, shared } from './shaders.js';

export const BREEDS = [
  { name: 'Kittiwake', girth: 0.82, neck: 9.2, tail: 14, span: 18.5, chord: 7.0, horn: 0, skin: [0.50, 0.55, 0.57], belly: [0.80, 0.78, 0.70], web: [0.34, 0.47, 0.51], fire: [0.55, 0.85, 1.25] },
  { name: 'Old Furrow', girth: 1.24, neck: 7.2, tail: 12, span: 17, chord: 8.8, horn: 1, skin: [0.165, 0.072, 0.036], belly: [0.42, 0.27, 0.13], web: [0.27, 0.085, 0.04], fire: [1.35, 0.62, 0.2] },
];
// tube along a list of [x, y, z, rx, ry]
function tube(pts, seg, tag) {
  const pos = [], idx = [], k = []; pts.forEach(([x, y, z, rx, ry]) => { for (let i = 0; i <= seg; i++) { const a = i / seg * 6.28318, c = Math.cos(a), s = Math.sin(a); pos.push(x + s * rx, y + c * ry * (c < 0 ? 0.92 : 1.06), z); k.push(tag); } });
  for (let j = 0; j < pts.length - 1; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + 1, c = a + seg + 1, d = c + 1; idx.push(a, b, c, b, d, c); } return geo(pos, idx, k);
}
function geo(pos, idx, k) { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('kind', new THREE.Float32BufferAttribute(k, 1)); g.setIndex(idx); g.computeVertexNormals(); return g; }
function spike(x, y, z, dx, dy, dz, r, tag = 2, seg = 6, bend = 0) {
  const n = 5, A = new THREE.Vector3(dx, dy, dz), L = A.length(); A.normalize(); const U = Math.abs(A.y) > 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 1, 0), R = U.clone().cross(A).normalize(), V = A.clone().cross(R), pos = [], idx = [], k = [];
  for (let j = 0; j <= n; j++) { const t = j / n, w = r * (1 - t) + 0.004; for (let i = 0; i <= seg; i++) { const a = i / seg * 6.28318, p = A.clone().multiplyScalar(t * L).addScaledVector(R, Math.cos(a) * w).addScaledVector(V, Math.sin(a) * w + bend * t * t); pos.push(x + p.x, y + p.y, z + p.z); k.push(tag); } }
  for (let j = 0; j < n; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + 1, c = a + seg + 1, d = c + 1; idx.push(a, b, c, b, d, c); } return geo(pos, idx, k);
}
function build(B) {
  const G = [], g = B.girth, spine = [], N = 46, lerp = (a, b, t) => a + (b - a) * t;
  // chest at the origin, +z forward. The neck rises, the tail trails.
  for (let i = 0; i <= N; i++) {
    const t = i / N, z = lerp(-4.5 - B.tail, 3.4 + B.neck, t); let r, y = 0;
    if (z < -4.5) { const u = (z + 4.5) / -B.tail; r = lerp(0.88, 0.07, Math.pow(u, 0.72)); y = -0.25 - u * 0.4; } else if (z < 3.4) { const u = (z + 4.5) / 7.9; r = lerp(0.88, 0.86, u) + Math.sin(u * Math.PI) * 0.72; y = -0.25 + u * 0.4; } else { const u = (z - 3.4) / B.neck; r = lerp(0.86, 0.43, Math.pow(u, 0.6)); y = 0.15 + u * u * (3 - 2 * u) * 2.1; } spine.push([0, y, z, r * g, r * g * 1.06]);
  }
  G.push(tube(spine, 22, 0)); const hz = 3.4 + B.neck, hy = 2.25, h = Math.sqrt(g);
  // head: long skull, open under-jaw, brow, horns
  G.push(tube([[0, hy, hz - 0.6, 0.42, 0.44], [0, hy + 0.12, hz + 0.2, 0.62, 0.52], [0, hy + 0.13, hz + 0.9, 0.55, 0.42], [0, hy + 0.02, hz + 1.7, 0.36, 0.27], [0, hy - 0.03, hz + 2.4, 0.29, 0.21], [0, hy - 0.06, hz + 2.75, 0.10, 0.08]].map(([x, y, z, a, b]) => [x, y, z, a * h, b * h]), 14, 0));
  G.push(tube([[0, hy - 0.3, hz + 0.1, 0.42, 0.2], [0, hy - 0.52, hz + 1.1, 0.33, 0.13], [0, hy - 0.68, hz + 2.1, 0.2, 0.09], [0, hy - 0.7, hz + 2.45, 0.05, 0.03]].map(([x, y, z, a, b]) => [x, y, z, a * h, b * h]), 10, 1));
  for (const s of [1, -1]) {
    const e = new THREE.SphereGeometry(0.11 * h, 10, 8); e.translate(s * 0.45 * h, hy + 0.27, hz + 0.95); e.deleteAttribute('uv'); e.setAttribute('kind', new THREE.Float32BufferAttribute(new Float32Array(e.attributes.position.count).fill(4), 1)); G.push(e); G.push(spike(s * 0.38 * h, hy + 0.45, hz + 1.25, s * 0.12, 0.12, -0.95, 0.12, 2));
    if (B.horn) { G.push(spike(s * 0.5, hy + 0.4, hz + 0.25, s * 1.7, -0.5, 0.35, 0.3, 2, 9, 0.95)); G.push(spike(s * 0.42, hy + 0.1, hz - 0.2, s * 0.9, -0.5, -0.4, 0.17, 2, 7, 0.3)); }
    else for (let i = 0; i < 4; i++) G.push(spike(s * (0.12 + i * 0.12), hy + 0.42 - i * 0.12, hz + 0.1 - i * 0.12, s * (0.12 + i * 0.22), 0.75 - i * 0.2, -2.6 + i * 0.35, 0.1, 2, 6, -0.3));
    for (let i = 0; i < 7; i++) { G.push(spike(s * 0.27 * h * (1 - i * 0.06), hy - 0.18, hz + 1.1 + i * 0.22, 0, -0.17, 0.03, 0.035, 5, 4)); G.push(spike(s * 0.24 * h * (1 - i * 0.07), hy - 0.5 - i * 0.025, hz + 1.1 + i * 0.19, 0, 0.15, 0.03, 0.03, 5, 4)); }
    // hind legs tucked in flight
    G.push(tube([[s * 0.95 * g, -0.5, -2.4, 0.62, 0.8], [s * 1.15 * g, -1.05, -3.4, 0.5, 0.55], [s * 1.12 * g, -1.45, -4.4, 0.27, 0.29], [s * 1.08 * g, -1.35, -5.6, 0.19, 0.19], [s * 1.05 * g, -1.5, -6.3, 0.23, 0.14]].reverse(), 10, 0)); for (let c = -1; c <= 1; c++) G.push(spike(s * 1.05 * g + c * 0.17, -1.5, -6.2, c * 0.12, -0.35, -0.75, 0.085, 2, 5));
  }
  // back ridge: a low sail for one, ploughshare plates for the other
  spine.forEach(([, y, z, , r], i) => { if (i < 3 || i > N - 1 || (z > -2.0 && z < 1.4)) return; const k = B.horn ? 0.85 : 0.42; G.push(spike(0, y + r * 0.94, z, 0, k * (0.5 + r * 0.6), -0.55 * k - 0.2, 0.12 + 0.09 * B.horn, 2, 4)); });
  if (!B.horn) for (const s of [1, -1]) G.push(geo([0, -0.65, -4.5 - B.tail + 2.6, s * 0.4, -0.62, -4.5 - B.tail + 1.2, s * 2.2, -0.6, -4.5 - B.tail - 2.4, s * 0.25, -0.65, -4.5 - B.tail - 0.4], s > 0 ? [0, 2, 1, 0, 3, 2] : [0, 1, 2, 0, 2, 3], [3, 3, 3, 3])); else for (const s of [1, -1, 0]) G.push(spike(0, -0.65, -4.5 - B.tail + 0.4, s * 0.9, 0.5 * (s ? 0 : 1), -1.1, 0.15, 2, 5));
  // wings: an arm, four fingers and the skin between. wing.x is distance from the shoulder.
  const S = B.span, C = B.chord, sh = [0.9 * g, 0.75, 1.9], FN = 5;
  const lead = (u) => (u < 0.36 ? u / 0.36 * 1.7 : 1.7 - Math.pow((u - 0.36) / 0.64, 1.7) * 6.0), trail = (u) => { const rib = Math.abs(Math.sin(u * Math.PI * FN)), q = Math.pow(1 - u, 0.62); return lead(u) - (C * q + 0.12) * (1 - rib * 0.17) - 0.1; };
  for (const s of [1, -1]) {
    const pos = [], idx = [], k = [], U = 60, V = 12; for (let i = 0; i <= U; i++) for (let j = 0; j <= V; j++) { const u = i / U, v = j / V, z = lerp(lead(u), trail(u), v); pos.push(s * (sh[0] + u * S), sh[1] - Math.sin(v * Math.PI) * 0.55 * (0.45 + 0.55 * Math.abs(Math.sin(u * Math.PI * FN))) + 0.25 * Math.sin(u * 3.1), sh[2] + z); k.push(3); }
    for (let i = 0; i < U; i++) for (let j = 0; j < V; j++) { const a = i * (V + 1) + j, b = a + 1, c = a + V + 1, d = c + 1; if (s > 0) idx.push(a, c, b, b, c, d); else idx.push(a, b, c, b, d, c); } G.push(geo(pos, idx, k));
    const bone = (f, r0, r1, n, tag = 0) => { const pos = [], idx = [], k = [], seg = 7; for (let j = 0; j <= n; j++) { const t = j / n, [x, y, z] = f(t), r = lerp(r0, r1, t); for (let i = 0; i <= seg; i++) { const a = i / seg * 6.283; pos.push(x, y + Math.cos(a) * r, z + Math.sin(a) * r); k.push(tag); } } for (let j = 0; j < n; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + 1, c = a + seg + 1, d = c + 1; if (s > 0) idx.push(a, c, b, b, c, d); else idx.push(a, b, c, b, d, c); } G.push(geo(pos, idx, k)); };
    bone((t) => [s * (sh[0] - 0.4 + t * (S + 0.4)), sh[1] + 0.05 + 0.25 * Math.sin(t * 3.1), sh[2] + lead(t)], 0.40 * g, 0.05, 30);
    for (let q = 1; q < FN; q++) bone((t) => { const a = 0.36 + 0.02 * q, b = q / FN < 0.36 ? q / FN : q / FN, u = lerp(q === 1 ? 0.16 : a, b, Math.pow(t, 0.75)); return [s * (sh[0] + u * S), sh[1] + 0.03 + 0.25 * Math.sin(u * 3.1) - 0.1 * t, sh[2] + lerp(lead(u), trail(u), t)]; }, 0.13 * g, 0.03, 14);
    G.push(spike(s * (sh[0] + 0.36 * S), sh[1] + 0.3, sh[2] + 1.7, s * 0.2, 0.35, 0.95, 0.12, 2, 5));
  }
  // saddle and rider
  const cap = (a, b, r0, r1, tag) => { const A = new THREE.Vector3(...a), D = new THREE.Vector3(...b).sub(A), q = new THREE.CylinderGeometry(r1, r0, D.length(), 9, 1); q.applyMatrix4(new THREE.Matrix4().compose(A.clone().addScaledVector(D, 0.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), D.clone().normalize()), new THREE.Vector3(1, 1, 1))); q.deleteAttribute('uv'); q.setAttribute('kind', new THREE.Float32BufferAttribute(new Float32Array(q.attributes.position.count).fill(tag), 1)); G.push(q); }, ty = 1.0 * g + 0.75, z = 0.4;
  cap([0, ty - 0.35, z - 0.7], [0, ty - 0.3, z + 0.8], 0.42, 0.36, 6); cap([0, ty, z], [0, ty + 0.62, z + 0.12], 0.17, 0.23, 7); cap([0, ty + 0.66, z + 0.13], [0, ty + 0.98, z + 0.17], 0.115, 0.1, 8); for (const s of [1, -1]) { cap([s * 0.12, ty, z], [s * 0.62, ty - 0.28, z + 0.45], 0.12, 0.09, 6); cap([s * 0.62, ty - 0.28, z + 0.45], [s * 0.68, ty - 0.8, z + 0.2], 0.085, 0.07, 6); cap([s * 0.23, ty + 0.55, z + 0.1], [s * 0.26, ty + 0.28, z + 0.42], 0.065, 0.055, 7); cap([s * 0.26, ty + 0.28, z + 0.42], [s * 0.1, ty + 0.22, z + 0.8], 0.055, 0.045, 6); }
  const m = mergeGeometries(G.map(q => { q = q.index ? q : q; for (const a of Object.keys(q.attributes)) if (!['position', 'normal', 'kind'].includes(a)) q.deleteAttribute(a); return q; })); m.userData = { mouth: new THREE.Vector3(0, hy - 0.35, hz + 2.6), sx: sh[0] }; return m;
}
export class Drake {
  constructor(scene, side) {
    this.side = side; this.B = BREEDS[side]; const geo = build(this.B); this.mouthL = geo.userData.mouth;
    this.u = { uTime: shared.uTime, uNoise: shared.uNoise, uSunD: shared.uSun, uFlap: { value: 0 }, uAmp: { value: 0.5 }, uSx: { value: geo.userData.sx }, uTurn: { value: new THREE.Vector2() }, uSkin: { value: new THREE.Vector3(...this.B.skin) }, uBelly: { value: new THREE.Vector3(...this.B.belly) }, uWeb: { value: new THREE.Vector3(...this.B.web) }, uGlow: { value: 0 }, uFire: { value: new THREE.Vector3(...this.B.fire) } };
    const bend = `attribute float kind; uniform float uFlap, uAmp, uSx, uTime; uniform vec2 uTurn; varying float vK; varying vec3 vL, vWP;
      vec3 bend(vec3 p){ float r = abs(p.x) - uSx * 0.95; if (r > 0.0 && (p.z > -7.5) && (p.y > -0.9) && p.z < 5.2) { float s = sign(p.x), u = r / 18.0, a = uAmp * (sin(uFlap - u * 1.25) * (0.42 + 0.62 * u) + 0.13), b = a * (0.55 + 0.45 * u); float y = p.y + 0.0; p.x = s * (uSx * 0.95 + r * cos(b)); p.y = y + r * sin(b); p.z += -r * 0.05 * cos(uFlap - u); }
        else { float f = max(p.z - 3.0, 0.0), t = max(-4.0 - p.z, 0.0); p.x += uTurn.x * f * f * 0.022 + uTurn.x * t * t * 0.013 + sin(uTime * 1.6 + p.z * 0.33) * (0.0016 * t * t + 0.0012 * f * f); p.y += uTurn.y * f * f * 0.016 - uTurn.y * t * t * 0.006 + sin(uFlap + 0.9) * 0.0022 * (t * t) - sin(uFlap) * 0.002 * f * f; } p.y -= sin(uFlap - 0.5) * 0.42 * uAmp; return p; }`;
    const m = this.mat = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 0.6 }); m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, this.u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + bend).replace('#include <beginnormal_vertex>', 'vec3 objectNormal; { vec3 up = abs(normal.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0), t = normalize(cross(up, normal)), b = cross(normal, t); vec3 o = bend(position); objectNormal = normalize(cross(bend(position + t * 0.02) - o, bend(position + b * 0.02) - o)); }')
        .replace('#include <begin_vertex>', 'vec3 transformed = bend(position); vK = kind; vL = position; vWP = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n uniform sampler2D uNoise; uniform vec3 uSunD, uSkin, uBelly, uWeb, uFire; uniform float uGlow; varying float vK; varying vec3 vL, vWP; vec2 hx(vec2 p){ return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5); }' + HAZE)
        .replace('#include <color_fragment>', `int k = int(vK + 0.5); vec2 q = vec2(atan(vL.x, vL.y) * 9.0, vL.z * 6.0); vec4 n = texture2D(uNoise, vL.xz * 0.07 + vL.y * 0.03), n2 = texture2D(uNoise, vL.zx * 0.41 + vL.y * 0.2); float ro = 0.62, me = 0.0, scale = 0.0; vec3 c, em = vec3(0.0);
          if (k == 0 || k == 1) { vec2 g = floor(q), f = fract(q); float d1 = 9.0, d2 = 9.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 o = vec2(float(x), float(y)); float d = length(o + 0.5 + (hx(g + o) - 0.5) * 0.6 - f); if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d; } scale = smoothstep(0.02, 0.2, d2 - d1); float under = smoothstep(0.15, -0.55, vL.y - (vL.z > 3.4 ? (vL.z - 3.4) * 0.2 : 0.0)); under *= step(-9.0, vL.z); c = mix(uSkin * (0.62 + 0.75 * n.r), uBelly * (0.7 + 0.45 * n2.r), under * 0.8); c = mix(c, uWeb, smoothstep(0.52, 0.7, n.g) * 0.4 * (1.0 - under)); c *= 0.66 + 0.38 * scale; ro = 0.70 - 0.24 * scale; if (k == 1) c = mix(c, vec3(0.25, 0.05, 0.04), 0.35); em = uFire * uGlow * smoothstep(3.5, 11.0, vL.z) * under * 1.6 * (0.4 + n2.g); }
          else if (k == 2) { c = mix(vec3(0.055, 0.045, 0.04), vec3(0.34, 0.29, 0.22), n2.r); ro = 0.38; }
          else if (k == 3) { float ve = texture2D(uNoise, vec2(vL.x * 0.05, vL.z * 0.32)).g, v2 = abs(texture2D(uNoise, vL.xz * 0.13).r - 0.5); c = uWeb * (0.5 + 0.8 * n.r) * (0.75 + 0.5 * ve); c = mix(c, uSkin * 0.55, smoothstep(0.05, 0.0, v2) * 0.6); ro = 0.66; float th = max(dot(normalize(vWP - cameraPosition), uSunD), 0.0); em = c * vec3(3.0, 1.75, 0.9) * (0.16 + pow(th, 3.0) * 1.35); }
          else if (k == 4) { c = vec3(0.02); ro = 0.08; em = uFire * 0.8; } else if (k == 5) { c = vec3(0.75, 0.68, 0.52); ro = 0.4; } else if (k == 6) { c = vec3(0.075, 0.042, 0.024); } else if (k == 7) c = uSkin.b > 0.3 ? vec3(0.05, 0.21, 0.22) : vec3(0.36, 0.13, 0.04); else { c = vec3(0.45, 0.45, 0.46); me = 0.9; ro = 0.35; } diffuseColor.rgb = c;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = ro;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = me;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += em;').replace('#include <normal_fragment_maps>', 'normal = normalize(normal + vec3(n2.r - 0.5, n2.g - 0.5, 0.0) * 0.5);')
        .replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.rgb = haze(gl_FragColor.rgb, vWP, cameraPosition, uSunD);');
    };
    m.customProgramCacheKey = () => 'drake'; const d = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); d.onBeforeCompile = (s) => { Object.assign(s.uniforms, this.u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + bend).replace('#include <begin_vertex>', 'vec3 transformed = bend(position); vK = kind; vL = position; vWP = transformed;'); }; d.customProgramCacheKey = () => 'drakeD';
    this.mesh = new THREE.Mesh(geo, m); this.mesh.customDepthMaterial = d; this.mesh.castShadow = true; this.mesh.frustumCulled = false; this.mesh.rotation.order = 'YXZ'; scene.add(this.mesh);
    this.pos = this.mesh.position; this.vel = new THREE.Vector3(); this.mouth = new THREE.Vector3(); this.aim = new THREE.Vector3(); this.hit = new THREE.Vector3(); this.reset();
  }
  reset() { const d = this.side ? 1 : -1; this.pos.set(d * 420, 95, -60 + d * 60); this.yaw = d > 0 ? -Math.PI / 2 : Math.PI / 2; this.pitch = 0; this.roll = 0; this.speed = 30; this.hp = this.max = 100 * (this.side ? 1.35 : 1); this.fuel = 1; this.breathing = false; this.down = 0; this.flap = 0; this.think = 0; this.goal = new THREE.Vector3(); this.mode = 'wait'; this.fireTick = 0; this.yawRate = 0; }
  forward(out) { return out.set(Math.sin(this.yaw) * Math.cos(this.pitch), Math.sin(this.pitch), Math.cos(this.yaw) * Math.cos(this.pitch)); }
  // wantYaw / wantPitch in radians, throttle 0..1, breathe: boolean
  fly(dt, wantYaw, wantPitch, throttle, breathe, spec, battle, fx, mine) {
    const u = this.u; if (this.down > 0) { this.down -= dt; this.yaw += dt * 0.5; this.pitch += (0.32 - this.pitch) * dt; throttle = 1; breathe = false; if (this.down <= 0) { this.hp = this.max * 0.7; } if (this.pos.y > 190) this.pitch = 0; }
    else { let dy = Math.atan2(Math.sin(wantYaw - this.yaw), Math.cos(wantYaw - this.yaw)); const rate = 0.95 * spec.turn, want = Math.max(-rate, Math.min(rate, dy * 2.2)); this.yawRate += (want - this.yawRate) * Math.min(1, dt * 3.2); this.yaw += this.yawRate * dt; this.pitch += (Math.max(-0.95, Math.min(0.8, wantPitch)) - this.pitch) * Math.min(1, dt * 2.0 * spec.turn); }
    const target = (17 + throttle * 34) * spec.speed - Math.sin(this.pitch) * 15; this.speed += (target - this.speed) * Math.min(1, dt * 0.9); this.roll += (-this.yawRate * 0.95 - this.roll) * Math.min(1, dt * 3.5);
    this.forward(this.vel).multiplyScalar(this.speed); this.pos.addScaledVector(this.vel, dt);
    let floor = Math.max(heightAt(this.pos.x, this.pos.z), -1) + 7; if (Math.abs(this.pos.x) < 9 && this.pos.z > BRIDGE.z0 && this.pos.z < BRIDGE.z1) floor = Math.max(floor, BRIDGE.deck + 5); if (this.pos.y < floor) { this.pos.y += (floor - this.pos.y) * Math.min(1, dt * 9); if (this.pitch < 0) this.pitch *= 1 - Math.min(1, dt * 6); }
    this.pos.y = Math.min(this.pos.y, 330); this.pos.x = Math.max(-FIELD.HX + 60, Math.min(FIELD.HX - 60, this.pos.x)); this.pos.z = Math.max(-FIELD.HZ + 40, Math.min(FIELD.HZ + 200, this.pos.z));
    const beat = Math.max(0, this.pitch) * 2.6 + throttle * 0.75 + 0.18; this.flap += dt * (2.0 + beat * 2.9); u.uFlap.value = this.flap; u.uAmp.value += (Math.min(1, 0.26 + beat * 0.52) - u.uAmp.value) * Math.min(1, dt * 2); u.uTurn.value.set(this.yawRate * 0.9, -this.pitch * 0.5);
    this.mesh.rotation.set(-this.pitch, this.yaw, this.roll); this.mesh.updateMatrixWorld(); this.mouth.copy(this.mouthL).applyMatrix4(this.mesh.matrixWorld);
    this.breathing = breathe && this.fuel > (this.breathing ? 0 : 0.12); this.fuel = Math.max(0, Math.min(1, this.fuel + (this.breathing ? -0.21 / spec.breath : 0.095) * dt)); u.uGlow.value += ((this.breathing ? 1 : 0) - u.uGlow.value) * Math.min(1, dt * 7);
    if (this.breathing) this._breathe(dt, battle, fx, mine);
    if (this.down <= 0) { let foes = 0; if (this.pos.y - heightAt(this.pos.x, this.pos.z) < 62) battle.near(this.pos.x, this.pos.z, 50, (k) => { if (battle.side[k] !== this.side && battle.type[k] === 2) foes++; }); if (foes) this.harm(foes * 0.011 * dt); }
  }
  // the breath leaves along this.aim and burns where it meets the ground
  _breathe(dt, battle, fx, mine) {
    const a = this.aim, m = this.mouth; let L = 95; for (let s = 4; s <= 95; s += 3) { const y = m.y + a.y * s - 0.0016 * s * s; if (y < Math.max(battle.tide, heightAt(m.x + a.x * s, m.z + a.z * s)) + 0.4) { L = s; this.landed = true; break; } this.landed = false; }
    this.hit.copy(a).multiplyScalar(L).add(m); this.hit.y = Math.max(battle.tide, heightAt(this.hit.x, this.hit.z)); fx.breath(m, a, this.vel, L, this.B.fire, dt); this.fireTick -= dt;
    if (this.landed && this.fireTick <= 0) { this.fireTick = 0.09; const h = this.hit; this.lastKills = battle.burn(h.x, h.z, 5.2, 0.55, this.side, mine); battle.burn(h.x + a.x * 5, h.z + a.z * 5, 4, 0.4, this.side, mine); fx.ground(h.x, h.y, h.z, this.B.fire); }
  }
  harm(d) { if (this.down > 0) return; this.hp -= d; if (this.hp <= 0) { this.hp = 0; this.down = 14; } }
  // the other rider: circles, picks a company, makes a burning pass and climbs away
  pilot(dt, battle, foe, spec, fx, foeIsPlayer) {
    this.think -= dt; const p = this.pos, to = _v.copy(this.goal).sub(p), flat = Math.hypot(to.x, to.z);
    if (this.mode === 'wait') { this.goal.set((this.side ? 1 : -1) * 330 + Math.sin(battle.time * 0.18) * 150, 105, Math.cos(battle.time * 0.18) * 190 - 40); if (battle.time > 48 + this.side * 9) this.mode = 'climb'; }
    else if (this.mode === 'climb') { if (this.think <= 0 || flat < 40) { const c = battle.units.filter(U => U.side !== this.side && U.state < 2 && U.alive > 50); if (c.length) { if (foe && foe.down <= 0 && Math.random() < (foeIsPlayer ? 0.35 : 0.2)) { this.mode = 'duel'; this.think = 11; } else { this.prey = c[(Math.random() * c.length) | 0]; this.mode = 'dive'; this.think = 15; } } else this.think = 5; } }
    else if (this.mode === 'dive') { const U = this.prey; this.goal.set(U.cx, heightAt(U.cx, U.cz) + 17, U.cz); if (flat < 24 || this.think <= 0) this.mode = 'away'; }
    else if (this.mode === 'duel') { this.goal.copy(foe.pos).addScaledVector(foe.vel, 0.4); if (this.think <= 0 || foe.down > 0) this.mode = 'away'; }
    if (this.mode === 'away') { const a = Math.random() * 6.28; this.goal.set(Math.max(-600, Math.min(600, p.x + Math.sin(a) * 260)), 95 + Math.random() * 50, Math.max(-420, Math.min(420, p.z + Math.cos(a) * 260))); this.mode = 'climb'; this.think = 8; }
    to.copy(this.goal).sub(p); const d = to.length(), yaw = Math.atan2(to.x, to.z), pitch = Math.atan2(to.y, Math.hypot(to.x, to.z)); this.forward(_f); const ahead = _f.dot(to) / (d || 1); let fire = false;
    if (this.mode === 'dive') { fire = d < 88 && ahead > 0.72; this.aim.copy(to).setY(to.y - 15).normalize(); } else if (this.mode === 'duel') { fire = d < 75 && ahead > 0.9; this.aim.copy(to).normalize(); } else this.aim.copy(_f);
    this.fly(dt, yaw, pitch, this.mode === 'dive' ? 0.75 : 0.55, fire, spec, battle, fx, false); if (this.breathing && foe) this.scald(foe, dt);
  }
  scald(foe, dt) { _v.copy(foe.pos).sub(this.mouth); const d = _v.length(); if (d < 85 && _v.dot(this.aim) / d > 0.965) { foe.harm(21 * dt); return true; } return false; }
}
const _v = new THREE.Vector3(), _f = new THREE.Vector3();
