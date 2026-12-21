// The strand itself: ground, sea, sky, the broken sea-bridge, wrecks, dune grass and the standards of every company.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FIELD, BRIDGE, FALLEN, HGRID, POINTS, heightAt, rawHeight, pierExists, rng } from './ground.js';
import { SKY, HAZE, SUN, shared, hazed, makeNoise } from './shaders.js';

export function buildScene(renderer, scene) {
  shared.uNoise.value = makeNoise();
  const ht = new THREE.DataTexture(HGRID.data, HGRID.NX, HGRID.NZ, THREE.RedFormat, THREE.FloatType); ht.minFilter = ht.magFilter = THREE.NearestFilter; ht.needsUpdate = true; shared.uHeight.value = ht;
  const sky = new THREE.Mesh(new THREE.SphereGeometry(4200, 48, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { uNoise: shared.uNoise, uSun: shared.uSun, uTime: shared.uTime },
    vertexShader: 'varying vec3 vD; void main(){ vD = position; gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); }',
    fragmentShader: SKY + 'varying vec3 vD; void main(){ vec3 d = normalize(vD); vec3 c = skyBase(d); vec4 k = clouds(d); c = mix(c, k.rgb, k.a); c += vec3(24.0, 15.0, 7.5) * smoothstep(0.99985, 0.99994, dot(d, uSun)) * (1.0 - k.a * 0.92); gl_FragColor = vec4(c, 1.0); }' }));
  sky.frustumCulled = false; sky.renderOrder = -10; scene.add(sky);
  const es = new THREE.Scene(), sky2 = sky.clone(); es.add(sky2); const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(es, 0, 1, 6000).texture; scene.environmentIntensity = 0.75;
  const sun = new THREE.DirectionalLight(new THREE.Color(1.0, 0.70, 0.43), 5.2); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.06; scene.add(sun, sun.target);
  const S = sun.shadow.camera; S.left = S.bottom = -75; S.right = S.top = 75; S.near = 10; S.far = 520;
  terrain(scene); const water = sea(scene); bridge(scene); wrecks(scene); const grass = dunegrass(scene);
  return {
    sun, water,
    follow(p) {      // the shadow box moves with the player in whole texels, so edges do not crawl
      const s = 150 / 2048, x = Math.round(p.x / s) * s, y = p.y, z = Math.round(p.z / s) * s; sun.target.position.set(x, y, z); sun.position.set(x, y, z).addScaledVector(SUN, 260); grass.update(p);
    },
  };
}

function terrain(scene) {
  const nx = 400, nz = 266, g = new THREE.PlaneGeometry(FIELD.W, FIELD.D, nx, nz); g.rotateX(-Math.PI / 2); const p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, rawHeight(p.getX(i), p.getZ(i))); g.computeVertexNormals();
  const m = hazed(new THREE.MeshStandardMaterial({ roughness: 1 }), (s) => {
    Object.assign(s.uniforms, { uNoise: shared.uNoise, uTide: shared.uTide });
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      uniform sampler2D uNoise; uniform float uTide; float gWet; vec2 normalFine; const mat2 T1 = mat2(0.80, 0.60, -0.60, 0.80), T2 = mat2(0.39, -0.92, 0.92, 0.39);
      float ripple(vec2 p){ vec2 w = texture2D(uNoise, p * 0.021).rg; float a = texture2D(uNoise, p * 0.006).b; return sin((p.y * 0.8 + p.x * 0.35 + w.x * 9.0 + w.y * 4.0) * 7.5) * smoothstep(0.32, 0.62, a); }
      float bump(vec2 q){ return ripple(q) * 0.5 + texture2D(uNoise, T1 * q * 0.47).r * 2.0 + texture2D(uNoise, T2 * q * 0.13).g * 4.5; }`)
      .replace('#include <color_fragment>', `
      vec4 n0 = texture2D(uNoise, vWP.xz * 0.004), n1 = texture2D(uNoise, T2 * vWP.xz * 0.043), n2 = texture2D(uNoise, T1 * vWP.xz * 0.47), n3 = texture2D(uNoise, T2 * vWP.xz * 1.7); float dist = distance(vWP, cameraPosition);
      float hi = vWP.y + (n1.r - 0.5) * 1.6 + (n0.g - 0.5) * 2.0; gWet = smoothstep(uTide + 2.6, uTide + 0.25, vWP.y + (n1.g - 0.5) * 1.3 + (n0.r - 0.5) * 1.6);
      vec3 sand = mix(vec3(0.40, 0.315, 0.215), vec3(0.29, 0.235, 0.17), n0.r) * (0.76 + 0.48 * n1.g) * (0.78 + 0.44 * n2.r) * (0.8 + 0.4 * mix(0.5, n3.r, smoothstep(30.0, 4.0, distance(vWP, cameraPosition))));
      float field = smoothstep(330.0, 120.0, abs(vWP.x)) * smoothstep(420.0, 300.0, abs(vWP.z)); sand = mix(sand, vec3(0.175, 0.135, 0.092) * (0.7 + 0.6 * n1.b), field * smoothstep(0.36, 0.62, n1.r * 0.6 + n0.b * 0.45));
      vec3 turf = mix(vec3(0.105, 0.115, 0.038), vec3(0.235, 0.195, 0.075), n1.r) * (0.65 + 0.7 * n2.g); float gr = smoothstep(7.2, 10.5, hi); sand = mix(sand, turf, gr);
      float steep = smoothstep(0.80, 0.62, normalize(vNormal * mat3(viewMatrix)).y); sand = mix(sand, vec3(0.20, 0.175, 0.15) * (0.6 + 0.8 * n1.b), steep * smoothstep(5.0, 14.0, vWP.y));
      gWet *= 1.0 - gr; diffuseColor.rgb = sand * mix(1.0, 0.42, gWet);`)
      .replace('#include <roughnessmap_fragment>', 'float pool = smoothstep(0.50, 0.60, n1.b * 0.55 + n0.g * 0.45) * gWet; float roughnessFactor = mix(0.95, 0.5, gWet); roughnessFactor = mix(roughnessFactor, 0.16, pool); diffuseColor.rgb *= 1.0 - pool * 0.45;')
      .replace('#include <normal_fragment_maps>', `
      { float e = 0.09, k = (1.0 - pool) * smoothstep(75.0, 6.0, dist); vec2 q = vWP.xz; float a = bump(q), bx = bump(q + vec2(e, 0.0)), bz = bump(q + vec2(0.0, e)); normalFine = (vec2(n3.r, n3.g) - 0.5) * 0.5 * smoothstep(16.0, 2.0, dist);
        vec3 wn = normalize(vNormal * mat3(viewMatrix)); wn = normalize(wn + (vec3(a - bx, 0.0, a - bz) * 0.55 + vec3(normalFine.x, 0.0, normalFine.y)) * k); wn = normalize(mix(wn, vec3(0.0, 1.0, 0.0), pool)); normal = normalize((viewMatrix * vec4(wn, 0.0)).xyz); }`);
  });
  const t = new THREE.Mesh(g, m); t.receiveShadow = true; scene.add(t);
}

function sea(scene) {
  const g = new THREE.PlaneGeometry(9000, 9000, 1, 1); g.rotateX(-Math.PI / 2);
  const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { ...shared, uGrid: { value: new THREE.Vector4(FIELD.HX, FIELD.HZ, HGRID.CELL, 0) } },
    vertexShader: 'varying vec3 vWP; void main(){ vWP = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vWP, 1.0); }',
    fragmentShader: SKY + HAZE + /* glsl */`varying vec3 vWP; uniform sampler2D uHeight; uniform vec4 uGrid;
      float bed(vec2 p){ if (abs(p.x) > uGrid.x || abs(p.y) > uGrid.y) return -9.0; vec2 q = (p + uGrid.xy) / uGrid.z, f = fract(q); ivec2 i = ivec2(floor(q)), mx = textureSize(uHeight, 0) - 1;
        #define H(a, b) texelFetch(uHeight, min(i + ivec2(a, b), mx), 0).r
        return mix(mix(H(0, 0), H(1, 0), f.x), mix(H(0, 1), H(1, 1), f.x), f.y); }
      vec2 wav(vec2 p, float s, vec2 v){ vec4 a = texture2D(uNoise, p * s + v * uTime); return a.rg - 0.5; }
      void main(){
        float depth = vWP.y - bed(vWP.xz); if (depth <= 0.0) discard; float dist = distance(vWP, cameraPosition), calm = smoothstep(0.0, 1.6, depth);
        vec2 n = wav(vWP.xz, 0.011, vec2(0.004, -0.006)) * 0.9 + wav(vWP.zx * 1.07, 0.047, vec2(-0.011, -0.017)) * 0.7 * smoothstep(900.0, 150.0, dist) + wav(vWP.xz, 0.19, vec2(0.03, -0.042)) * 0.5 * smoothstep(400.0, 40.0, dist);
        n *= smoothstep(2600.0, 60.0, dist); vec3 N = normalize(vec3(n.x * 0.34 * (0.3 + 0.7 * calm), 1.0, n.y * 0.34 * (0.3 + 0.7 * calm))), V = normalize(cameraPosition - vWP), R = reflect(-V, N); R.y = abs(R.y) + 0.01;
        float F = 0.02 + 0.98 * pow(1.0 - max(dot(N, V), 0.0), 5.0); vec4 cl = clouds(R); vec3 sky = mix(skyBase(R), cl.rgb, cl.a * 0.8);
        float sp = pow(max(dot(normalize(R), uSun), 0.0), 420.0) * 16.0 + pow(max(dot(normalize(R), uSun), 0.0), 60.0) * 0.8;
        vec3 body = mix(vec3(0.19, 0.17, 0.115), vec3(0.018, 0.062, 0.068), smoothstep(0.1, 3.5, depth)); vec3 c = mix(body, sky, F) + vec3(1.0, 0.66, 0.36) * sp;
        float fn = texture2D(uNoise, vWP.xz * 0.13 + n * 0.25).b, line = sin(depth * 7.0 - uTime * 0.9 + texture2D(uNoise, vWP.xz * 0.012).r * 9.0);
        float foam = smoothstep(0.30, 0.0, depth) * smoothstep(0.34, 0.6, fn) + smoothstep(0.82, 1.0, line) * smoothstep(1.7, 0.2, depth) * smoothstep(0.42, 0.62, fn) * 0.8;
        c = mix(c, vec3(0.86, 0.78, 0.68), clamp(foam, 0.0, 0.85)); float a = clamp(smoothstep(0.0, 1.7, depth) * 0.86 + F * 0.75 + foam, 0.0, 1.0) * smoothstep(0.0, 0.06, depth);
        gl_FragColor = vec4(haze(c, vWP, cameraPosition, uSun), a); }` });
  const w = new THREE.Mesh(g, m); w.frustumCulled = false; w.renderOrder = 2; scene.add(w); return w;
}

// coursed masonry drawn from world position, so every stone lines up with no textures to download
function stone(tint = [0.33, 0.295, 0.25]) {
  return hazed(new THREE.MeshStandardMaterial({ roughness: 0.93, side: THREE.DoubleSide }), (s) => {
    Object.assign(s.uniforms, { uNoise: shared.uNoise, uTide: shared.uTide });
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D uNoise; uniform float uTide;')
      .replace('#include <color_fragment>', `vec3 wn = normalize(vNormal * mat3(viewMatrix)); vec3 an = abs(wn); vec2 q = an.y > 0.75 ? vWP.xz : an.x > an.z ? vWP.zy : vWP.xy; float row = floor(q.y / 0.42); vec2 br = vec2(q.x / 0.86 + mod(row, 2.0) * 0.5 + fract(sin(row * 12.9) * 43.7) * 0.3, q.y / 0.42), id = floor(br), f = fract(br);
        float h = fract(sin(dot(id, vec2(127.1, 311.7))) * 43758.5); vec4 n = texture2D(uNoise, q * 0.11), n2 = texture2D(uNoise, q * 0.9); float jo = min(min(f.x, 1.0 - f.x) * 0.86, min(f.y, 1.0 - f.y) * 0.42); float joint = smoothstep(0.03, 0.006, jo + (n2.r - 0.5) * 0.03);
        vec3 c = vec3(${tint}) * (0.68 + 0.5 * h) * (0.6 + 0.8 * n.r) * (0.82 + 0.36 * n2.g); c *= 1.0 - 0.5 * joint; float streak = texture2D(uNoise, vec2(q.x * 0.35, q.y * 0.03)).g; c *= 0.72 + 0.56 * streak;
        c = mix(c, vec3(0.11, 0.115, 0.045), smoothstep(0.35, 0.95, wn.y) * smoothstep(0.38, 0.58, n.g)); float sea = smoothstep(4.6, 2.2, vWP.y + n.b * 1.6); c = mix(c, vec3(0.040, 0.048, 0.026), sea * 0.82); diffuseColor.rgb = c;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(0.94, 0.48, sea);')
      .replace('#include <normal_fragment_maps>', 'normal = normalize(normal + (viewMatrix * vec4(vec3(n2.r - 0.5, (n2.g - 0.5) + (f.y < 0.5 ? -joint : joint) * 0.5, n2.b - 0.5) * 0.75, 0.0)).xyz * smoothstep(120.0, 8.0, distance(vWP, cameraPosition)));');
  });
}
function rough(g, amt, seed) {      // break the straight edges
  const p = g.attributes.position, h = (x, y, z) => { const s = Math.sin(x * 12.98 + y * 78.23 + z * 37.7 + seed) * 43758.5; return s - Math.floor(s) - 0.5; };
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i); p.setXYZ(i, x + h(x, y, z) * amt, y + h(y, z, x) * amt, z + h(z, x, y) * amt); } g.computeVertexNormals(); return g;
}
function bridge(scene) {
  const G = [], r = rng(5), W = 7.2, D = BRIDGE.deck, st = BRIDGE.step, half = st / 2, pier = 2.2, R = half - pier;
  const put = (g, x, y, z, e) => { if (e) g.rotateX(e[0]).rotateY(e[1]).rotateZ(e[2]); g.translate(x, y, z); G.push(g.index ? g.toNonIndexed() : g); };
  for (let k = Math.ceil(BRIDGE.z0 / st); k * st <= BRIDGE.z1; k++) {
    if (!pierExists(k)) continue; const z = k * st, y0 = heightAt(0, z) - 2.5, L = !FALLEN.has(k - 1), N = !FALLEN.has(k), top = L || N ? D - 0.6 : 5 + r() * 6; 
    put(rough(new THREE.BoxGeometry(W, top - y0, pier * 2, 4, 8, 3), 0.16, k), 0, (top + y0) / 2, z);
    for (const s of [1, -1]) {      // pointed cutwaters
      const h = Math.min(top - 2, 9.5) - y0, c = new THREE.CylinderGeometry(0.4, 2.15, h, 5, 6); c.scale(0.95, 1, 1); put(rough(c, 0.14, k + s), s * (W / 2 + 0.2), y0 + h / 2, z);
    }
    if (N) {      // the arch from this pier to the next, with spandrel walls and a parapet missing its teeth
      const sh = new THREE.Shape(); sh.moveTo(-half, D); sh.lineTo(-half, D - 1.2 - R * 0.86 - 0.2); sh.lineTo(-R, D - 1.2 - R * 0.86 - 0.2); for (let i = 0; i <= 18; i++) { const a = Math.PI - i / 18 * Math.PI; sh.lineTo(Math.cos(a) * R, D - 1.2 - R * 0.86 + Math.sin(a) * R * 0.86); } sh.lineTo(half, D - 1.2 - R * 0.86 - 0.2); sh.lineTo(half, D); sh.lineTo(-half, D);
      const g = new THREE.ExtrudeGeometry(sh, { depth: W, bevelEnabled: false, curveSegments: 1 }); g.rotateY(-Math.PI / 2); g.translate(W / 2, 0, z + half); G.push(g);
      for (const s of [1, -1]) for (let i = 0; i < 11; i++) if (r() > 0.24) put(rough(new THREE.BoxGeometry(0.6, 1.0 + r() * 0.5, 1.7, 1, 1, 2), 0.12, i + k), s * (W / 2 - 0.3), D + 0.55, z + 1 + i * 2);
      put(new THREE.BoxGeometry(W + 0.5, 0.35, st), 0, D - 0.1, z + half);
      // ring stones round each arch
      for (const s of [1, -1]) for (let i = 0; i < 15; i++) { const a = (i + 0.5) / 15 * Math.PI; put(rough(new THREE.BoxGeometry(0.4, 1.0, 1.65), 0.07, i), s * (W / 2 + 0.05), D - 1.2 - R * 0.86 + Math.sin(a) * (R * 0.86 + 0.4), z + half + Math.cos(a) * (R + 0.4), [Math.atan2(Math.cos(a), Math.sin(a)), 0, 0]); }
    } else for (let i = 0; i < 26; i++) { const s = 0.5 + r() * r() * 2.6, x = (r() - 0.5) * 17, zz = z + 3 + r() * (st - 6); if (Math.abs(x) < 9) put(rough(new THREE.BoxGeometry(s * 1.4, s, s * 1.1, 2, 2, 2), 0.2 * s, i), x, heightAt(x, zz) + s * 0.15, zz, [r() * 0.9, r() * 3, r() * 0.9]); }
  }
  const g = mergeGeometries(G.map(q => { for (const k of Object.keys(q.attributes)) if (k !== 'position' && k !== 'normal') q.deleteAttribute(k); return q; })); const m = new THREE.Mesh(g, stone()); m.castShadow = m.receiveShadow = true; scene.add(m);
  // the drowned bell that gives the mound its name
  const p = POINTS[0], bx = p.x - 45, by = heightAt(bx, p.z), prof = [[0, 3.1], [0.5, 3.05], [0.85, 2.7], [1.05, 1.7], [1.35, 0.7], [1.75, 0.12], [1.85, 0]].map(q => new THREE.Vector2(...q));
  const bell = new THREE.Mesh(new THREE.LatheGeometry(prof, 32), hazed(new THREE.MeshStandardMaterial({ color: 0x3f5f4c, metalness: 0.75, roughness: 0.5, side: THREE.DoubleSide }))); bell.position.set(bx, by - 0.5, p.z); bell.rotation.set(0.35, 0, 0.42); bell.scale.setScalar(1.5); bell.castShadow = true; scene.add(bell);
}
function wrecks(scene) {
  const G = [], r = rng(9), rod = (a, b, w) => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), g = new THREE.BoxGeometry(w, d.length() * 1.06, w * 1.3); g.applyMatrix4(new THREE.Matrix4().compose(A.add(B).multiplyScalar(0.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), new THREE.Vector3(1, 1, 1))); return g; };
  for (const [x, z, yaw, L, tilt] of [[52, 218, 0.5, 30, 0.25], [-48, 262, 2.2, 24, -0.4], [118, 300, 1.2, 34, 0.3], [-150, 330, 0.1, 26, 0.5], [330, 240, 2.6, 28, -0.3], [-420, 290, 1.0, 32, 0.2]]) {
    const gs = [rod([0, 0, -L / 2], [0, 0, L / 2], 0.6), rod([0, 0, L / 2], [0, 5.4, L / 2 + 3.4], 0.5)], n = Math.round(L / 1.6);
    for (let i = 0; i < n; i++) { const t = i / (n - 1) * 2 - 1, w = 3.9 * Math.sqrt(1 - Math.pow(Math.abs(t), 2.6)) + 0.3; for (const s of [1, -1]) { const keep = r() < 0.15 ? 0.35 : 0.65 + r() * 0.35; let q = [0, 0, t * L / 2]; for (let k = 1; k <= 7; k++) { const a = k / 7 * keep * 1.75, p = [s * Math.sin(Math.min(a, 1.75)) * w, (1 - Math.cos(a)) * 3.1, t * L / 2]; gs.push(rod(q, p, 0.24)); q = p; } } }
    for (const s of [1, -1]) for (let row = 0; row < 7; row++) for (let i = 0; i < n - 2; i++) { if (r() < 0.32 + row * 0.07) continue; const a = 0.35 + row * 0.17, f = (j) => { const t = j / (n - 1) * 2 - 1, w = 3.9 * Math.sqrt(1 - Math.pow(Math.abs(t), 2.6)) + 0.42; return [s * Math.sin(a) * w, (1 - Math.cos(a)) * 3.15, t * L / 2]; }; const b = rod(f(i), f(i + 1.05), 0.09); b.translate(0, 0, 0); gs.push(b); gs.push(rod(f(i).map((v, q) => v + (q === 1 ? 0.2 : 0)), f(i + 1.05).map((v, q) => v + (q === 1 ? 0.2 : 0)), 0.1)); }
    if (L > 27) gs.push(rod([0, 0.4, -2], [2.4, 11 + r() * 5, -4], 0.42));
    const g = mergeGeometries(gs); g.rotateZ(tilt); g.rotateY(yaw); g.translate(x, heightAt(x, z) - 0.7, z); G.push(g);
  }
  const m = hazed(new THREE.MeshStandardMaterial({ roughness: 0.9 }), (s) => { s.uniforms.uNoise = shared.uNoise; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D uNoise;').replace('#include <color_fragment>', 'float n = texture2D(uNoise, vec2(vWP.x + vWP.z, vWP.y * 5.0) * 0.16).g, n2 = texture2D(uNoise, vWP.xz * 0.5 + vWP.y).r; diffuseColor.rgb = mix(vec3(0.045, 0.034, 0.024), vec3(0.17, 0.145, 0.115), n) * (0.6 + 0.8 * n2);'); });
  const w = new THREE.Mesh(mergeGeometries(G), m); w.castShadow = w.receiveShadow = true; scene.add(w);
}

function dunegrass(scene) {
  const N = 16000, S = 110, g = new THREE.InstancedBufferGeometry(), pos = [], idx = [];
  for (let b = 0; b < 3; b++) { const a = b * 2.1, dx = Math.cos(a), dz = Math.sin(a), k = pos.length / 3; for (let j = 0; j <= 3; j++) { const t = j / 3, w = 0.028 * (1 - t) + 0.002, l = t * t * 0.38; for (const s of [-1, 1]) pos.push(dx * l - dz * w * s + dx * 0.05, t * 0.8, dz * l + dx * w * s + dz * 0.05); } for (let j = 0; j < 3; j++) { const i = k + j * 2; idx.push(i, i + 1, i + 2, i + 1, i + 3, i + 2); } }
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); const r = rng(3), o = new Float32Array(N * 4); for (let i = 0; i < N; i++) { o[i * 4] = r() * S; o[i * 4 + 1] = r() * S; o[i * 4 + 2] = r() * 6.28; o[i * 4 + 3] = 0.6 + r() * 0.8; } g.setAttribute('iG', new THREE.InstancedBufferAttribute(o, 4)); g.instanceCount = N;
  const u = { uC: { value: new THREE.Vector3() }, uHeight: shared.uHeight, uTime: shared.uTime, uSun: shared.uSun, uNoise: shared.uNoise };
  const m = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: u, vertexShader: `attribute vec4 iG; uniform vec3 uC; uniform sampler2D uHeight, uNoise; uniform float uTime; varying vec3 vWP; varying float vT, vR;
      float bed(vec2 p){ vec2 q = (p + vec2(${FIELD.HX}.0, ${FIELD.HZ}.0)) / ${HGRID.CELL}.0, f = fract(q); ivec2 i = clamp(ivec2(floor(q)), ivec2(0), textureSize(uHeight, 0) - 2); return mix(mix(texelFetch(uHeight, i, 0).r, texelFetch(uHeight, i + ivec2(1, 0), 0).r, f.x), mix(texelFetch(uHeight, i + ivec2(0, 1), 0).r, texelFetch(uHeight, i + ivec2(1, 1), 0).r, f.x), f.y); }
      void main(){ vec2 c = uC.xz + mod(iG.xy - uC.xz, ${S}.0) - ${S / 2}.0; float h = bed(c), n = texture2D(uNoise, c * 0.02).r; float k = smoothstep(6.2, 8.6, h + (n - 0.5) * 6.0) * smoothstep(${S / 2}.0, ${S * 0.36}, distance(c, uC.xz)) * iG.w * step(0.4, n + iG.w * 0.12);
        float a = iG.z, s = sin(a), q = cos(a); vec3 p = vec3(position.x * q + position.z * s, position.y, -position.x * s + position.z * q) * vec3(1.0, 1.0, 1.0) * k; float w = texture2D(uNoise, c * 0.012 + uTime * 0.035).g - 0.35; p.xz += vec2(0.55, 0.2) * w * position.y * position.y * k; vWP = vec3(c.x, h, c.y) + p; vT = position.y / 0.8; vR = iG.w; gl_Position = projectionMatrix * viewMatrix * vec4(vWP, 1.0); }`,
    fragmentShader: HAZE + 'uniform vec3 uSun; varying vec3 vWP; varying float vT, vR; void main(){ vec3 c = mix(vec3(0.06, 0.065, 0.02), mix(vec3(0.34, 0.27, 0.10), vec3(0.20, 0.21, 0.07), vR - 0.5), vT); float b = pow(max(dot(normalize(vWP - cameraPosition), uSun), 0.0), 4.0); c *= 1.0 + vec3(2.2, 1.4, 0.6) * b * vT; gl_FragColor = vec4(haze(c * 1.35, vWP, cameraPosition, uSun), 1.0); }' });
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; scene.add(mesh); return { update(p) { u.uC.value.copy(p); mesh.visible = p.z < -230 || Math.abs(p.x) > 760; } };
}

// one standard for each company: a pole and a cloth that streams in the wind
export class Standards {
  constructor(scene, sim) {
    this.sim = sim; const n = sim.units.length, g = new THREE.InstancedBufferGeometry(), cloth = new THREE.PlaneGeometry(1.5, 2.1, 10, 12); cloth.translate(0.8, 3.35, 0); const pole = new THREE.CylinderGeometry(0.03, 0.035, 4.6, 6); pole.translate(0, 2.3, 0); const tip = new THREE.ConeGeometry(0.07, 0.3, 6); tip.translate(0, 4.7, 0);
    for (const [q, v] of [[cloth, 1], [pole, 0], [tip, 0]]) q.setAttribute('kind', new THREE.Float32BufferAttribute(new Float32Array(q.attributes.position.count).fill(v), 1)); const merged = mergeGeometries([cloth, pole, tip]); g.index = merged.index; for (const k in merged.attributes) g.setAttribute(k, merged.attributes[k]);
    this.d = new Float32Array(n * 4); this.a = new THREE.InstancedBufferAttribute(this.d, 4); this.a.setUsage(THREE.DynamicDrawUsage); g.setAttribute('iF', this.a); g.instanceCount = n;
    const m = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: shared, vertexShader: 'attribute float kind; attribute vec4 iF; uniform float uTime; varying vec2 vU; varying float vK, vS, vL; varying vec3 vWP; void main(){ vec3 p = position; float t = p.x / 1.55; float ph = uTime * 4.2 + iF.x * 0.7 + iF.z; if (kind > 0.5) { p.z += (sin(t * 5.0 - ph) * 0.24 + sin(t * 9.0 - ph * 1.7 + p.y) * 0.08) * t; p.y -= t * t * 0.18; vL = cos(t * 5.0 - ph) * t; } else vL = 0.0; vU = uv; vK = kind; vS = iF.w; vWP = p + iF.xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vWP, 1.0); if (iF.w < -0.5) gl_Position = vec4(2.0, 2.0, 2.0, 1.0); }',
      fragmentShader: HAZE + `uniform vec3 uSun; uniform sampler2D uNoise; varying vec2 vU; varying float vK, vS, vL; varying vec3 vWP; void main(){ vec2 p = vU * 2.0 - 1.0; p.y *= 1.4; vec3 c = vS < 0.5 ? vec3(0.045, 0.20, 0.21) : vec3(0.36, 0.11, 0.035);
        if (vK > 0.5) { if (vU.x > 0.80 + 0.17 * abs(sin(vU.y * 9.42))) discard;
          if (vS < 0.5) { vec2 q = p - vec2(-0.12, -0.1); float lamp = abs(q.x) * 1.7 + abs(q.y) * 0.95; c = mix(c, vec3(0.78, 0.72, 0.56), step(lamp, 0.62)); c = mix(c, vec3(1.0, 0.56, 0.14), step(lamp, 0.3)); c = mix(c, vec3(0.78, 0.72, 0.56), step(abs(length((q - vec2(0.0, 0.78)) * vec2(1.2, 1.0)) - 0.17), 0.045)); }
          else { vec2 q = p - vec2(-0.12, 0.0); float f = abs(fract((q.y + 0.4 * q.x * q.x) * 1.5 + 0.5) - 0.5); c = mix(c, vec3(0.78, 0.58, 0.27), step(f, 0.13) * step(abs(q.y + 0.4 * q.x * q.x), 0.98) * step(abs(q.x), 0.66)); }
          float n = texture2D(uNoise, vU * 1.3 + vS).g; c *= (0.6 + 0.7 * n) * (1.0 + vL * 0.45); vec3 V = normalize(vWP - cameraPosition); c *= vec3(1.75, 1.35, 1.0) + vec3(2.0, 1.2, 0.6) * pow(max(dot(V, uSun), 0.0), 3.0); }
        else c = vec3(0.17, 0.11, 0.065); gl_FragColor = vec4(haze(c, vWP, cameraPosition, uSun), 1.0); }` });
    this.mesh = new THREE.Mesh(g, m); this.mesh.frustumCulled = false; scene.add(this.mesh);
  }
  update() { this.sim.units.forEach((U, i) => { const o = i * 4, k = this._k = 0.06, up = U.state < 2; this.d[o] += (U.cx - this.d[o]) * (this.d[o] ? k : 1); this.d[o + 2] += (U.cz - this.d[o + 2]) * (this.d[o + 2] ? k : 1); this.d[o + 1] = heightAt(this.d[o], this.d[o + 2]); this.d[o + 3] = up ? U.side : -1; }); this.a.needsUpdate = true; }
}
