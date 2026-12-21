// GLSL and textures shared by the ground, sea, sky and crowd.
import * as THREE from 'three';
import { rng } from './ground.js';

export const SUN = new THREE.Vector3(-0.62, 0.225, 0.73).normalize();
export const shared = { uTime: { value: 0 }, uTide: { value: -1.5 }, uNoise: { value: null }, uHeight: { value: null }, uSun: { value: SUN } };

// tileable value noise, four independent octave stacks in RGBA
export function makeNoise(size = 256) {
  const r = rng(11), out = new Uint8Array(size * size * 4), acc = new Float32Array(size * size);
  for (let ch = 0; ch < 4; ch++) {
    acc.fill(0); let amp = 0.5, sum = 0;
    for (let cells = ch === 3 ? 32 : 4 << (ch > 1 ? 1 : 0); cells <= size / 2; cells *= 2) {
      const g = new Float32Array(cells * cells).map(() => r()), st = cells / size; sum += amp;
      for (let y = 0; y < size; y++) { const v = y * st, j = v | 0, b = v - j, bb = b * b * (3 - 2 * b), j1 = (j + 1) % cells; for (let x = 0; x < size; x++) { const u = x * st, i = u | 0, a = u - i, aa = a * a * (3 - 2 * a), i1 = (i + 1) % cells; acc[y * size + x] += amp * ((g[j * cells + i] * (1 - aa) + g[j * cells + i1] * aa) * (1 - bb) + (g[j1 * cells + i] * (1 - aa) + g[j1 * cells + i1] * aa) * bb); } }
      amp *= 0.55;
    }
    for (let k = 0; k < acc.length; k++) out[k * 4 + ch] = Math.max(0, Math.min(255, acc[k] / sum * 255));
  }
  const t = new THREE.DataTexture(out, size, size, THREE.RGBAFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}

export const SKY = /* glsl */`
uniform sampler2D uNoise; uniform vec3 uSun; uniform float uTime;
vec3 skyBase(vec3 d){
  float h = max(d.y, 0.0), s = max(dot(d, uSun), 0.0);
  vec3 zen = vec3(0.085, 0.17, 0.33), hor = mix(vec3(0.42, 0.45, 0.50), vec3(1.05, 0.66, 0.36), pow(s * 0.5 + 0.5, 3.0));
  vec3 c = mix(hor, zen, 1.0 - exp(-h * 4.2));
  return c + vec3(1.0, 0.52, 0.2) * (pow(s, 7.0) * 0.4 + pow(s, 90.0) * 1.1);
}
vec4 clouds(vec3 d){
  if (d.y < 0.015) return vec4(0.0);
  vec2 p = d.xz / (d.y + 0.11) * 0.075 + vec2(uTime * 0.0006, uTime * 0.0002);
  float w = texture2D(uNoise, p * 0.7).g, n = texture2D(uNoise, p + w * 0.12).r * 0.62 + texture2D(uNoise, p * 3.7 + w * 0.2).g * 0.26 + texture2D(uNoise, p * 11.0).b * 0.12;
  float a = smoothstep(0.47, 0.70, n);
  float lit = texture2D(uNoise, p + uSun.xz * 0.018 + w * 0.12).r * 0.62 + 0.18;
  float s = max(dot(d, uSun), 0.0), edge = clamp((n - lit) * 3.2 + 0.55, 0.0, 1.0);
  vec3 c = mix(vec3(0.20, 0.215, 0.27), vec3(1.12, 0.80, 0.56), edge) + vec3(1.3, 0.62, 0.24) * pow(s, 9.0) * (1.0 - a * 0.75);
  return vec4(c, a * smoothstep(0.015, 0.13, d.y) * 0.93);
}
`;

// one shared exponential haze that warms toward the sun
export const HAZE = /* glsl */`
vec3 haze(vec3 col, vec3 wp, vec3 cam, vec3 sun){
  vec3 v = wp - cam; float l = length(v); v /= max(l, 0.001);
  float f = 1.0 - exp(-pow(l * 0.00075, 1.25) * mix(1.0, 0.55, clamp(wp.y / 90.0, 0.0, 1.0)));
  float s = max(dot(v, sun), 0.0);
  return mix(col, mix(vec3(0.44, 0.45, 0.48), vec3(1.0, 0.64, 0.36), pow(s, 3.0)) * 0.86, f);
}`;
// patch a standard material so it uses the same haze as everything else
export function hazed(mat, extra) {
  mat.fog = false;
  mat.onBeforeCompile = (s) => {
    s.uniforms.uSunD = shared.uSun; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP; uniform vec3 uSunD;' + HAZE).replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.rgb = haze(gl_FragColor.rgb, vWP, cameraPosition, uSunD);');
    if (extra) extra(s);
    if (!s.vertexShader.includes('vWP =')) s.vertexShader = s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
      vec4 wpH = vec4(transformed, 1.0);
      #ifdef USE_INSTANCING
      wpH = instanceMatrix * wpH;
      #endif
      vWP = (modelMatrix * wpH).xyz;`);
  };
  return mat;
}
