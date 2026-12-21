// Draws the armies. Each frame every visible soldier is sorted into near, middle or far detail and written to one instance buffer per
// kind; the vertex shader does all the walking, striking and falling.
import * as THREE from 'three';
import { soldier } from './soldiermesh.js';
import { HAZE, shared, SUN } from './shaders.js';

const POSE = /* glsl */`
attribute float part; attribute float mat; attribute vec4 iA; attribute vec4 iB; attribute vec4 iC;
varying float vMat; varying vec3 vWP; varying float vSeed; varying float vY; varying vec2 vU; varying float vHurt;
uniform float uTime; uniform float uSide;
vec3 rx(vec3 p, float a){ float s = sin(a), c = cos(a); return vec3(p.x, p.y * c - p.z * s, p.y * s + p.z * c); }
vec3 rz(vec3 p, float a){ float s = sin(a), c = cos(a); return vec3(p.x * c - p.y * s, p.x * s + p.y * c, p.z); }
vec3 ry(vec3 p, float a){ float s = sin(a), c = cos(a); return vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c); }
// iA: position, yaw. iB: stride phase, stride amount, attack 0..1, fallen 0..1. iC: seed, readiness, guard, hurt
void posed(inout vec3 p, inout vec3 n){
  float ph = iB.x, mv = iB.y, at = iB.z, dead = iB.w, rd = iC.y, seed = iC.x, guard = iC.z; int q = int(part + 0.5);
  float idle = sin(uTime * 1.7 + seed * 40.0) * (1.0 - mv);
  float wind = smoothstep(0.0, 0.38, at) * (1.0 - smoothstep(0.42, 0.56, at)), hit = smoothstep(0.42, 0.56, at) * (1.0 - smoothstep(0.7, 1.0, at)), limp = smoothstep(0.0, 0.6, dead);
  float st = sin(ph) * mv;
  if (q >= 6 && q <= 9) {
    float s = q < 8 ? 1.0 : -1.0, sw = sin(ph) * s, kn = max(0.0, cos(ph) * s) * 1.25 * mv + 0.12 * rd;
    float hip = -sw * 0.72 * mv - 0.12 * rd * s - hit * 0.32 * s; kn = mix(kn, seed * 1.1, limp); hip = mix(hip, (fract(seed * 7.0 + s * 0.3) - 0.6) * 0.9, limp);
    if (q == 7 || q == 9) { p.yz -= vec2(0.49, 0.0); p = rx(p, kn); n = rx(n, kn); p.yz += vec2(0.49, 0.0); }
    p.y -= 0.9; p = rx(p, hip); n = rx(n, hip); p.y += 0.9;
  } else if (q >= 2 && q <= 5) {
    bool left = q < 4; float s = left ? 1.0 : -1.0, sh, el, roll = 0.0;
    #if KIND == 0
      if (left) { sh = mix(0.25 * st, -0.55, max(rd, 0.45)); el = mix(-0.5, -0.95, rd); sh = mix(sh, -1.05, guard); el = mix(el, -0.85, guard); roll = -0.12; }
      else { sh = mix(-0.15 - 0.4 * st, -0.45, rd); el = mix(-0.55, -1.25, rd); sh = mix(sh, -2.75, wind); el = mix(el, -0.9, wind); sh = mix(sh, -0.75, hit); el = mix(el, 0.1, hit); roll = 0.3 * wind + 0.25 * hit; }
    #elif KIND == 1
      if (left) { sh = mix(0.35 * st, -0.75, rd); el = mix(-0.35, -0.95, rd); roll = -0.38 * rd; }
      else { sh = mix(-0.25, 0.42, rd); el = mix(-1.28, -0.55, rd); sh = mix(sh, 0.95, wind); el = mix(el, -1.05, wind); sh = mix(sh, -0.95, hit); el = mix(el, 0.85, hit); sh = mix(sh, -0.3, guard); el = mix(el, -0.6, guard); roll = 0.12; }
    #else
      float draw = smoothstep(0.0, 0.2, at) * (1.0 - smoothstep(0.75, 1.0, at)); draw = max(draw, guard);
      if (left) { sh = mix(0.3 * st - 0.1, -1.62, draw); el = mix(-0.3, 0.02, draw); }
      else { sh = mix(-0.3 * st - 0.1, -1.55, draw); el = mix(-0.35, -2.1, draw); roll = 0.35 * draw; }
    #endif
    sh += idle * 0.025; sh = mix(sh, -0.6 - seed * 1.6, limp); el = mix(el, -0.3, limp); roll = mix(roll, -s * 0.9, limp);
    if (q == 3 || q == 5) { p.y -= 1.17; p = rx(p, el); n = rx(n, el); p.y += 1.17; }
    vec3 c = vec3(0.21 * s, 1.44, 0.0); p -= c; p = rx(p, sh); n = rx(n, sh); p = rz(p, roll); n = rz(n, roll); p += c;
  } else if (q == 1) { float a = ry(vec3(sin(uTime * 0.6 + seed * 50.0) * 0.35 * (1.0 - rd), 0.0, 0.0), 0.0).x; p.y -= 1.52; p = ry(p, a); n = ry(n, a); p = rx(p, limp * 0.4); p.y += 1.52; }
  else if (q == 10) { float v = clamp((1.47 - p.y) / 1.12, 0.0, 1.0); p.z -= v * v * (0.12 + 0.62 * mv) + sin(uTime * 5.0 - v * 5.0 + p.x * 4.0) * 0.05 * v * (0.4 + mv); p.y += v * v * 0.22 * mv; }
  if (q < 6 || q == 10) {      // the trunk leans into the run and turns with the blow
    float tw = 0.13 * st + 0.45 * wind * (1.0 - guard) - 0.55 * hit, le = 0.09 * rd + 0.17 * mv + 0.2 * hit; if (q == 0 && p.y < 0.95) { le *= 0.35; tw *= 0.4; p.z += st * 0.06 * sign(p.x); }
    p.y -= 0.95; p = ry(p, tw); n = ry(n, tw); p = rx(p, le); n = rx(n, le); p.y += 0.95;
  }
  p.y += (abs(cos(ph)) * 0.05 - 0.03) * mv - rd * 0.025 * (1.0 - limp);
  if (dead > 0.0) { float e = dead * dead * (3.0 - 2.0 * dead), w = (seed > 0.45 ? 1.5 : -1.5) * e; p = rx(p, w); n = rx(n, w); p = ry(p, (seed - 0.5) * 2.0 * e); n = ry(n, (seed - 0.5) * 2.0 * e); p.y += 0.11 * e; }
  float hgt = 0.95 + fract(seed * 13.7) * 0.11; p *= hgt; vY = p.y; p = ry(p, iA.w); n = ry(n, iA.w);
}`;
const PAINT = /* glsl */`
varying float vMat; varying vec3 vWP; varying float vSeed; varying float vY; varying vec2 vU; varying float vHurt; uniform float uSide; uniform vec3 uSunD; uniform float uTide; uniform sampler2D uNoise;
vec3 dye(out float rough, out float metal){
  int m = int(vMat + 0.5); float v = fract(vSeed * 91.7), w = fract(vSeed * 37.3); metal = 0.0; rough = 0.88; vec3 c;
  vec3 A = uSide < 0.5 ? mix(vec3(0.020, 0.072, 0.082), vec3(0.052, 0.125, 0.128), v) : mix(vec3(0.150, 0.042, 0.022), vec3(0.205, 0.095, 0.038), v);
  vec3 B = uSide < 0.5 ? mix(vec3(0.46, 0.43, 0.35), vec3(0.30, 0.29, 0.26), w) : mix(vec3(0.13, 0.095, 0.055), vec3(0.23, 0.17, 0.09), w);
  if (m == 0) c = A; else if (m == 1) c = B;
  else if (m == 2) { c = vec3(0.42, 0.43, 0.45) * (0.75 + 0.4 * v); metal = 0.92; rough = 0.36 + w * 0.22; } else if (m == 3) c = mix(vec3(0.085, 0.05, 0.03), vec3(0.17, 0.10, 0.055), v);
  else if (m == 4) c = mix(vec3(0.55, 0.33, 0.23), vec3(0.17, 0.085, 0.05), w * w); else if (m == 5) c = vec3(0.21, 0.13, 0.07);
  else if (m == 6) { c = vec3(0.20, 0.19, 0.185); metal = 0.85; rough = 0.52; } else if (m == 7) { c = vec3(0.85, 0.57, 0.22); metal = 0.95; rough = 0.32; }
  else if (m == 9) { c = vec3(0.30, 0.31, 0.33); metal = 0.7; rough = 0.55; float k = sin(vWP.y * 420.0) * sin((vWP.x + vWP.z) * 420.0); c *= 1.0 + 0.45 * k * smoothstep(9.0, 2.0, distance(vWP, cameraPosition)); }
  else if (m == 10) c = mix(vec3(0.018, 0.012, 0.010), vec3(0.11, 0.055, 0.025), v);
  else { vec2 p = vU * 2.0 - 1.0; c = A * 1.25; rough = 0.7;
    if (uSide < 0.5) { float lamp = max(abs(p.x) * 1.7 + abs(p.y - 0.12) * 1.15, 0.0), ring = abs(length((p - vec2(0.0, 0.62)) * vec2(1.6, 1.0)) - 0.14); c = mix(c, vec3(0.50, 0.46, 0.36), step(lamp, 0.52)); c = mix(c, vec3(0.62, 0.32, 0.08), step(lamp, 0.24)); c = mix(c, vec3(0.50, 0.46, 0.36), step(ring, 0.05)); }
    else { float r = length(p), f = abs(fract((p.y + 0.35 * p.x * p.x) * 1.9 + 0.5) - 0.5); c = mix(c, vec3(0.46, 0.33, 0.15), step(f, 0.13) * step(r, 0.74)); c = mix(c, vec3(0.08, 0.06, 0.05), step(0.88, r)); } }
  float d = texture2D(uNoise, vWP.xz * 0.9 + vec2(vWP.y, vSeed) * 1.3).g, weave = texture2D(uNoise, vec2(vWP.x + vWP.z, vWP.y) * 5.0).r; c *= (0.55 + 0.75 * d) * (0.75 + 0.5 * weave);
  float mud = smoothstep(0.75, 0.0, vY + (d - 0.5) * 0.7); c = mix(c, vec3(0.115, 0.088, 0.062), mud * 0.75); metal *= 1.0 - mud * 0.8;
  float wet = smoothstep(0.25, 0.0, vWP.y - uTide); c *= 1.0 - 0.45 * wet; rough = mix(rough, 0.35, wet); return c;
}`;
function material(kind, side) {
  const m = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, envMapIntensity: 1 }); m.defines = { ...m.defines, KIND: kind };
  const uni = { uTime: shared.uTime, uSide: { value: side }, uSunD: shared.uSun, uTide: shared.uTide, uNoise: shared.uNoise };
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, uni);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + POSE)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = normal; vec3 pz = position; posed(pz, objectNormal); vMat = mat; vSeed = iC.x; vU = uv; vHurt = iC.w;')
      .replace('#include <begin_vertex>', 'vec3 transformed = pz + iA.xyz; vWP = transformed;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + PAINT + HAZE)
      .replace('#include <color_fragment>', 'float sR, sM; diffuseColor.rgb = dye(sR, sM);').replace('#include <roughnessmap_fragment>', 'float roughnessFactor = sR;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = sM;')
      .replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.rgb = clamp(gl_FragColor.rgb, 0.0, 6.0); gl_FragColor.rgb += vHurt * vec3(0.5, 0.05, 0.02); gl_FragColor.rgb = haze(gl_FragColor.rgb, vWP, cameraPosition, uSunD);');
  };
  m.customProgramCacheKey = () => 'soldier' + kind;
  const d = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); d.defines = { KIND: kind };
  d.onBeforeCompile = (s) => { Object.assign(s.uniforms, uni); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + POSE).replace('#include <begin_vertex>', 'vec3 pn = normal; vec3 transformed = position; posed(transformed, pn); transformed += iA.xyz;'); };
  d.customProgramCacheKey = () => 'soldierD' + kind; return [m, d];
}
class Batch {
  constructor(geo, mats, cap, shadow) {
    this.cap = cap; this.n = 0; const g = this.geo = new THREE.InstancedBufferGeometry(); g.index = geo.index; for (const k in geo.attributes) g.setAttribute(k, geo.attributes[k]);
    this.data = new Float32Array(cap * 12); this.buf = new THREE.InstancedInterleavedBuffer(this.data, 12); this.buf.setUsage(THREE.DynamicDrawUsage);
    ['iA', 'iB', 'iC'].forEach((k, i) => g.setAttribute(k, new THREE.InterleavedBufferAttribute(this.buf, 4, i * 4)));
    this.mesh = new THREE.Mesh(g, mats[0]); this.mesh.customDepthMaterial = mats[1]; this.mesh.frustumCulled = false; this.mesh.castShadow = shadow; this.mesh.receiveShadow = true;
  }
  flush() { this.geo.instanceCount = this.n; this.mesh.visible = this.n > 0; if (this.n) { this.buf.clearUpdateRanges(); this.buf.addUpdateRange(0, this.n * 12); this.buf.needsUpdate = true; } }
}
export class Crowd {
  constructor(scene, sim) {
    this.sim = sim; this.batches = []; this.detail = 1; const caps = [140, 1700, sim.n, sim.n];
    this.mats = [0, 1].map(s => [0, 1, 2].map(t => material(t, s)));
    for (let s = 0; s < 2; s++) for (let t = 0; t < 3; t++) for (let l = 0; l < 4; l++) { const b = new Batch(soldier(s, t, l), this.mats[s][t], Math.min(caps[l], sim.n), l < 2); this.batches.push(b); scene.add(b.mesh); }
    // far soldiers get a long painted shadow instead of a real one
    const q = new THREE.InstancedBufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, -1, 0, 1, 1, 0, 1], 3)); q.setIndex([0, 2, 1, 1, 2, 3]);
    this.sh = new Float32Array(sim.n * 4); this.shA = new THREE.InstancedBufferAttribute(this.sh, 4); this.shA.setUsage(THREE.DynamicDrawUsage); q.setAttribute('iS', this.shA);
    const sm = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, uniforms: { uSun: { value: SUN } },
      vertexShader: 'attribute vec4 iS; uniform vec3 uSun; varying vec2 vP; varying float vF; void main(){ vP = position.xz; vec2 d = -normalize(uSun.xz), r = vec2(d.y, -d.x); float L = iS.w * 1.75 * length(uSun.xz) / uSun.y; vec2 o = d * position.z * L + r * position.x * 0.27; vec4 v = viewMatrix * vec4(iS.xyz + vec3(o.x, 0.07, o.y), 1.0); vF = smoothstep(900.0, 250.0, -v.z); gl_Position = projectionMatrix * v; }',
      fragmentShader: 'varying vec2 vP; varying float vF; void main(){ gl_FragColor = vec4(0.03, 0.035, 0.05, clamp(0.5 * vF * (1.0 - vP.x * vP.x) * (1.0 - vP.y * 0.75), 0.0, 0.5)); }' });
    this.shadow = new THREE.Mesh(q, sm); this.shadow.frustumCulled = false; this.shadow.renderOrder = 1; scene.add(this.shadow); this.shN = 0;
    this._f = new THREE.Frustum(); this._m = new THREE.Matrix4(); this.shown = [0, 0, 0];
  }
  setHero(scene, hero) {
    if (this.hero) { scene.remove(this.hero.mesh); this.hero = null; } if (!hero || hero.kind === 'rider') return;
    const t = { blade: 0, spear: 1, bow: 2 }[hero.kind]; this.hero = new Batch(soldier(hero.side, t, 0, hero), this.mats[hero.side][t], 1, true); scene.add(this.hero.mesh);
  }
  update(camera, heroPose) {
    const s = this.sim, B = this.batches, cp = camera.position; for (const b of B) b.n = 0; this.shN = 0;
    this._f.setFromProjectionMatrix(this._m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)); const pl = this._f.planes;
    const n0 = 20 * this.detail, n1 = 78 * this.detail, n2 = 260 * this.detail, d0 = n0 * n0, d1 = n1 * n1, d2 = n2 * n2; const { x, y, z, yaw, phase, amp, atk, dead, seed, ready, side, type, out } = s;
    for (let i = 0; i < s.count; i++) {
      if (out[i]) continue; const X = x[i], Y = y[i], Z = z[i]; let vis = true, dx = X - cp.x, dy = Y - cp.y, dz = Z - cp.z; const d = dx * dx + dy * dy + dz * dz;
      const pad = d < d1 ? 9 : 2.5; for (let p = 0; p < 5; p++) { const P = pl[p], n = P.normal; if (n.x * X + n.y * (Y + 1) + n.z * Z + P.constant < -pad) { vis = false; break; } } if (!vis) continue;
      const base = side[i] * 12 + type[i] * 4; let b = d < d0 ? B[base]  : d < d1 ? B[base + 1] : d < d2 ? B[base + 2] : B[base + 3]; if (b.n >= b.cap) b = b === B[base] ? B[base + 1] : B[base + 2]; if (b.n >= b.cap) b = B[base + 2];
      const o = b.n++ * 12, a = b.data; a[o] = X; a[o + 1] = Y; a[o + 2] = Z; a[o + 3] = yaw[i]; a[o + 4] = phase[i]; a[o + 5] = amp[i]; a[o + 6] = atk[i]; a[o + 7] = dead[i]; a[o + 8] = seed[i]; a[o + 9] = ready[i]; a[o + 10] = 0; a[o + 11] = 0;
      if ((b === B[base + 2] || b === B[base + 3]) && d < 810000 && Y > s.tide) { const k = this.shN++ * 4; this.sh[k] = X; this.sh[k + 1] = Y; this.sh[k + 2] = Z; this.sh[k + 3] = 1 - dead[i] * 0.85; }
    }
    this.shown = [0, 1, 2, 3].map(l => B.reduce((a, b, i) => a + (i % 4 === l ? b.n : 0), 0)); for (const b of B) b.flush();
    this.shadow.geometry.instanceCount = this.shN; this.shadow.visible = this.shN > 0; if (this.shN) { this.shA.clearUpdateRanges(); this.shA.addUpdateRange(0, this.shN * 4); this.shA.needsUpdate = true; }
    if (this.hero) { this.hero.n = heroPose ? 1 : 0; if (heroPose) this.hero.data.set(heroPose); this.hero.flush(); }
  }
}
