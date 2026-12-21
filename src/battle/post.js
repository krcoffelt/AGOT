// HDR picture finishing: bloom, light shafts, filmic tone curve and grade.
import * as THREE from 'three';
const VS = 'varying vec2 vU; void main(){ vU = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }';
export class Post {
  constructor(r) {
    this.r = r; this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); this.scene = new THREE.Scene(); const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)); this.quad = new THREE.Mesh(g); this.quad.frustumCulled = false; this.scene.add(this.quad);
    const M = (fs, u) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: 'varying vec2 vU;' + fs, uniforms: u, depthTest: false, depthWrite: false }), T = () => ({ value: null });
    this.down = M('uniform sampler2D t; uniform vec2 px; uniform float first; void main(){ vec3 c = vec3(0.0); for (int i = 0; i < 4; i++) { vec2 o = vec2(float(i & 1), float(i >> 1)) * 2.0 - 1.0; vec3 s = clamp(texture2D(t, vU + o * px).rgb, 0.0, 24.0); if (first > 0.5) { float l = max(s.r, max(s.g, s.b)); s *= smoothstep(0.85, 2.2, l) / (1.0 + l * 0.06); } c += s; } gl_FragColor = vec4(c * 0.25, 1.0); }', { t: T(), px: { value: new THREE.Vector2() }, first: { value: 0 } });
    this.up = M('uniform sampler2D t; uniform vec2 px; void main(){ vec3 c = texture2D(t, vU).rgb * 4.0; for (int i = 0; i < 4; i++) { vec2 o = vec2(float(i & 1), float(i >> 1)) * 2.0 - 1.0; c += texture2D(t, vU + o * px).rgb * 2.0; c += texture2D(t, vU + (i < 2 ? vec2(o.x * 2.0, 0.0) : vec2(0.0, o.x * 2.0)) * px).rgb; } gl_FragColor = vec4(c / 16.0, 1.0); }', { t: T(), px: { value: new THREE.Vector2() } }); this.up.blending = THREE.AdditiveBlending; this.up.transparent = true;
    this.shaft = M('uniform sampler2D t; uniform vec3 s; void main(){ vec3 c = vec3(0.0); vec2 d = (s.xy - vU) / 26.0, p = vU; float w = 1.0; for (int i = 0; i < 26; i++) { c += min(texture2D(t, p).rgb, vec3(3.0)) * w; w *= 0.945; p += d; } gl_FragColor = vec4(c / 26.0 * s.z, 1.0); }', { t: T(), s: { value: new THREE.Vector3() } });
    this.fin = M(`uniform sampler2D t, b, g; uniform float time, hurt, fade; vec3 aces(vec3 x){ return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
      void main(){ vec3 c = texture2D(t, vU).rgb; c += texture2D(b, vU).rgb * 0.11 + texture2D(g, vU).rgb * vec3(1.0, 0.8, 0.6) * 0.5; c *= 0.92; c = aces(c); float l = dot(c, vec3(0.2126, 0.7152, 0.0722)); c = mix(vec3(l), c, 0.96); c = mix(c, c * c * (3.0 - 2.0 * c), 0.35); c += (vec3(0.0, 0.012, 0.022) * (1.0 - l) - vec3(0.0, 0.0, 0.012) * l); vec2 q = vU - 0.5; float v = dot(q, q); c *= 1.0 - v * 0.75; c = mix(c, vec3(0.35, 0.02, 0.01), clamp(hurt * smoothstep(0.08, 0.42, v), 0.0, 0.8));
      c = pow(max(c, 0.0), vec3(1.0 / 2.2)); c += (fract(sin(dot(gl_FragCoord.xy + fract(time) * 61.0, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 0.022; gl_FragColor = vec4(c * fade, 1.0); }`, { t: T(), b: T(), g: T(), time: { value: 0 }, hurt: { value: 0 }, fade: { value: 1 } });
    this.sun = new THREE.Vector3(); this.mips = [];
  }
  size(w, h, msaa) {
    for (const t of [this.main, this.sh, ...this.mips]) if (t) t.dispose(); const o = { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter };
    this.main = new THREE.WebGLRenderTarget(w, h, { ...o, depthBuffer: true, samples: msaa }); this.mips = []; for (let i = 1; i < 7; i++) this.mips.push(new THREE.WebGLRenderTarget(Math.max(2, w >> i), Math.max(2, h >> i), o)); this.sh = new THREE.WebGLRenderTarget(Math.max(2, w >> 2), Math.max(2, h >> 2), o);
  }
  pass(m, out, clear = true) { this.quad.material = m; this.r.setRenderTarget(out); const a = this.r.autoClear; this.r.autoClear = clear; this.r.render(this.scene, this.cam); this.r.autoClear = a; }
  render(scene, cam, sunDir, time, hurt, fade) {
    const r = this.r; r.setRenderTarget(this.main); r.render(scene, cam); this.calls = r.info.render.calls; this.tris = r.info.render.triangles; let src = this.main;
    this.mips.forEach((m, i) => { this.down.uniforms.t.value = src.texture; this.down.uniforms.px.value.set(0.5 / src.width, 0.5 / src.height).multiplyScalar(2); this.down.uniforms.first.value = i ? 0 : 1; this.pass(this.down, m); src = m; });
    this.sun.copy(cam.position).addScaledVector(sunDir, 1000).project(cam); const on = this.sun.z < 1 ? Math.max(0, 1 - Math.max(Math.abs(this.sun.x), Math.abs(this.sun.y)) / 1.7) : 0;
    this.shaft.uniforms.t.value = this.mips[1].texture; this.shaft.uniforms.s.value.set(this.sun.x * 0.5 + 0.5, this.sun.y * 0.5 + 0.5, on); this.pass(this.shaft, this.sh);
    for (let i = this.mips.length - 1; i > 0; i--) { this.up.uniforms.t.value = this.mips[i].texture; this.up.uniforms.px.value.set(1 / this.mips[i].width, 1 / this.mips[i].height); this.pass(this.up, this.mips[i - 1], false); }
    const u = this.fin.uniforms; u.t.value = this.main.texture; u.b.value = this.mips[0].texture; u.g.value = this.sh.texture; u.time.value = time; u.hurt.value = hurt; u.fade.value = fade; this.pass(this.fin, null);
  }
}
