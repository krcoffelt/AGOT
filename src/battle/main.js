// The Battle of Gullmarch Strand: start-up, the frame loop and the governor that defends 60 frames per second.
import * as THREE from 'three';
import { Battle } from './sim.js';
import { HEROES } from './armies.js';
import { heightAt } from './ground.js';
import { shared, SUN } from './shaders.js';
import { buildScene, Standards } from './scene.js';
import { Crowd } from './crowd.js';
import { Drake } from './dragons.js';
import { Effects } from './effects.js';
import { Post } from './post.js';
import { Player } from './player.js';
import { Sound } from './sound.js';
import { Hud } from './hud.js';

const canvas = document.getElementById('view'), Q = new URLSearchParams(location.search);
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', stencil: false, preserveDrawingBuffer: Q.has('shot') });
renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.info.autoReset = false;
const GFX = { auto: { q: 1, min: 0.55, maxH: 1440, msaa: 4 }, best: { q: 1, min: 1, maxH: 2160, msaa: 4 }, light: { q: 0.7, min: 0.45, maxH: 900, msaa: 0 } };

class Input {
  constructor() {
    this.k = new Set(); this.p = new Set(); this.mx = this.my = 0; this.lmb = this.rmb = false;
    addEventListener('keydown', (e) => { if (e.target.closest?.('select, button, a')) return; if (!e.repeat) this.p.add(e.code); this.k.add(e.code); if (e.code === 'Space') e.preventDefault(); }); addEventListener('keyup', (e) => this.k.delete(e.code)); addEventListener('blur', () => this.clear());
    addEventListener('mousemove', (e) => { if (document.pointerLockElement) { this.mx += Math.max(-200, Math.min(200, e.movementX)); this.my += Math.max(-200, Math.min(200, e.movementY)); } });
    addEventListener('mousedown', (e) => { if (!document.pointerLockElement) return; if (e.button === 0) this.lmb = true; if (e.button === 2) this.rmb = true; }); addEventListener('mouseup', (e) => { if (e.button === 0) this.lmb = false; if (e.button === 2) this.rmb = false; }); addEventListener('contextmenu', (e) => e.preventDefault());
  }
  clear() { this.k.clear(); this.p.clear(); this.lmb = this.rmb = false; } down(c) { return this.k.has(c); } hit(c) { return this.p.has(c); } axis(a, b) { return (this.k.has(a) ? 1 : 0) - (this.k.has(b) ? 1 : 0); } look() { const m = { x: this.mx, y: this.my }; this.mx = this.my = 0; return m; }
}
class Game {
  constructor() {
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(58, 1, 0.12, 5000); this.post = new Post(renderer); this.sound = new Sound(); this.input = new Input(); this.state = 'menu'; this.freeze = 0; this.fade = 0; this.mt = 0; this.fps = 60; this.clock = 0;
    try { this.gfx = GFX[localStorage.getItem('strand.gfx')] ? localStorage.getItem('strand.gfx') : 'auto'; } catch { this.gfx = 'auto'; } this.q = GFX[this.gfx].q; this.world = buildScene(renderer, this.scene); this.fx = new Effects(this.scene); this.drakes = [0, 1].map(s => new Drake(this.scene, s)); this.muster(); this.hud = new Hud(this); this.resize(); addEventListener('resize', () => this.resize());
    document.addEventListener('pointerlockchange', () => { if (!document.pointerLockElement && this.state === 'play') this.pauseNow(); }); canvas.addEventListener('click', () => { if (this.state === 'play' && !document.pointerLockElement) this.lock(); });
  }
  muster() {      // a fresh field, reusing the meshes
    this.sim = new Battle({ seed: (Math.random() * 1e9) | 0 }); if (!this.crowd) { this.crowd = new Crowd(this.scene, this.sim); this.flags = new Standards(this.scene, this.sim); } this.crowd.sim = this.sim; this.flags.sim = this.sim; this.flags.d.fill(0); this.fx.st = this.fx.sn = 0; this.fx.fires.length = 0; this.fx.list.length = 0; for (const d of this.drakes) d.reset();
  }
  graphics(v) { this.gfx = v; try { localStorage.setItem('strand.gfx', v); } catch { /* not remembered */ } this.q = GFX[v].q; this.crowd.detail = v === 'light' ? 0.6 : 1; this.resize(); }
  resize() { const G = GFX[this.gfx], d = Math.min(devicePixelRatio || 1, 2); let h = Math.min(innerHeight * d, G.maxH) * this.q, w = h * innerWidth / innerHeight; w = Math.max(320, w | 0); h = Math.max(200, h | 0); renderer.setSize(w, h, false); this.post.size(w, h, G.msaa); this.camera.aspect = innerWidth / innerHeight; this.camera.updateProjectionMatrix(); }
  lock() { try { const p = canvas.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch { /* the canvas click asks again */ } }
  preview(hero) { this.picked = hero; }
  begin(hero) { this.muster(); this.sound.start(); this.player = new Player(this, hero); this.crowd.setHero(this.scene, hero); this.state = 'play'; this.hud.hero = hero; this.hud.show('play'); this.fade = 0; this.input.clear(); document.activeElement?.blur(); this.lock(); this.hud.say(hero.kind === 'rider' ? 'Ride with the first charge' : 'Advance with your line', 4); this.sound.horn(1, 0.16); }
  pauseNow() { if (this.state !== 'play') return; this.state = 'paused'; this.input.clear(); this.hud.pause(); this.sound.c?.suspend(); }
  resume() { this.state = 'play'; this.hud.show('play'); this.sound.c?.resume(); document.activeElement?.blur(); this.lock(); }
  toMenu() { this.state = 'menu'; document.exitPointerLock?.(); this.player = null; this.crowd.setHero(this.scene, null); this.muster(); this.hud.show('menu'); this.hud.pick(); this.sound.c?.resume(); this.sound.breath?.(false); this.fade = 0; }
  update(dt) {
    this.clock += dt; shared.uTime.value = this.clock; this.fade = Math.min(1, this.fade + dt * 1.2); const S = this.sim;
    if (this.state === 'menu') {
      this.mt += dt; const a = this.mt * 0.035, c = this.camera; S.frame++; c.fov = 46; c.position.set(-262 + Math.sin(a) * 26, heightAt(-262, 30) + 6.2 + Math.sin(a * 0.7) * 1.4, -78 + Math.cos(a) * 20); c.lookAt(-120, 13, 62); c.updateProjectionMatrix(); this.fly(dt, -1); this.world.follow(_p.set(-205, 3, -18));
    } else if (this.state !== 'paused') {
      let k = dt; if (this.freeze > 0) { this.freeze -= dt; k = dt * 0.15; } S.step(k); const P = this.player; if (this.state === 'play') P.update(k, this.input); else P.write(); this.fly(k, P.rider && this.state === 'play' ? P.side : -1); P.camera(dt, this.camera); this.world.follow(P.rider ? _p.set(P.x + Math.sin(P.camYaw) * 40, heightAt(P.x, P.z), P.z + Math.cos(P.camYaw) * 40) : _p.set(P.x + Math.sin(P.camYaw) * 38, P.y, P.z + Math.cos(P.camYaw) * 38)); this.events(P, dt); this.hud.update(dt, S, P, this.fps);
      if (S.over !== null && this.state === 'play') { this.state = 'over'; this.sound.horn(S.over === P.side ? 1.3 : 0.75, 0.2); this.sound.breath(false); document.exitPointerLock?.(); this.hud.result(S, P); }
    }
    shared.uTide.value = S.tide; this.world.water.position.y = S.tide; this.flags.update(); this.input.p.clear();
  }
  fly(dt, skip) { const P = this.player; this.drakes.forEach((d, s) => { if (s !== skip) d.pilot(dt, this.sim, this.drakes[1 - s], HEROES.find(x => x.side === s && x.kind === 'rider'), this.fx, skip === 1 - s); }); void P; }
  events(P, dt) {
    const S = this.sim, near = (e) => Math.hypot(e.x - P.x, e.z - P.z); for (const e of S.events) {
      if (e.t === 'stick') this.fx.stick(e); else if (e.t === 'clash') { if (near(e) < 45) { this.fx.sparks(e.x, e.y, e.z); if (near(e) < 14) this.sound.clash(0.4); } } else if (e.t === 'mine') this.hud.mark(e.killed); else if (e.t === 'charge') { if (near(e) < 200 && this.clock - (this.hornT || 0) > 7) { this.hornT = this.clock; this.sound.horn(e.side ? 0.84 : 1.12, 0.07); } } else if (e.t === 'point') this.hud.say(`${e.side ? 'The Levy take' : 'The Wardens take'} ${e.name.replace(/^The /, 'the ')}`); else if (e.t === 'rout' && near(e) < 90) this.hud.say(e.side === P.side ? 'One of your companies is breaking' : 'They are breaking');
    } S.events.length = 0;
    this.nt = (this.nt || 0) - dt; if (this.nt < 0) { this.nt = 0.16; let n = 0; S.near(P.x, P.z, 32, (k) => { if (S.target[k] >= 0) n++; }); this.sound.mix(Math.min(1, n / 190), P.rider ? P.y : 0); for (let i = 0; i < 7; i++) { const U = S.units[(Math.random() * S.units.length) | 0]; if (U.state !== 1) continue; const x = U.cx + (Math.random() - 0.5) * 18, z = U.cz + (Math.random() - 0.5) * 18; this.fx.dust(x, z, 2, heightAt(x, z) < S.tide); } }
  }
  draw(dt) {
    const c = this.camera; c.updateMatrixWorld(); this.fx.update(this.state === 'paused' ? 0 : dt, this.sim, c); const P = this.player; this.crowd.update(c, P && !P.rider ? P.pose : null); renderer.info.reset(); this.post.render(this.scene, c, SUN, this.clock, P ? P.hurtT + (P.rider ? 0 : Math.max(0, 0.35 - P.hp / P.hero.hp)) : 0, this.fade);
  }
  // resolution first, then crowd detail: whatever it takes to stay inside a 60 fps frame
  govern(ms) {
    this.fps += (1000 / ms - this.fps) * 0.05; if (this.gfx === 'best' || ms > 250 || document.hidden) return; const g = this.gv ||= { t: 0, n: 0, bad: 0, good: 0, cap: 1, hold: 0 }; g.t += ms; g.n++; g.hold -= ms; if (g.t < 700) return; const a = g.t / g.n; g.t = g.n = 0; const G = GFX[this.gfx];
    if (a > 17.6) { g.good = 0; if (++g.bad >= 2) { g.bad = 0; if (this.q > G.min + 0.01) { g.cap = this.q; g.hold = 45000; this.q = Math.max(G.min, this.q - (a > 24 ? 0.15 : 0.07)); this.resize(); } else this.crowd.detail = Math.max(0.35, this.crowd.detail - 0.12); } }
    else { g.bad = 0; if (++g.good > 10) { g.good = 0; const top = g.hold > 0 ? g.cap - 0.05 : G.q; if (this.crowd.detail < 0.99) this.crowd.detail = Math.min(1, this.crowd.detail + 0.1); else if (this.q < top - 0.01) { this.q = Math.min(top, this.q + 0.05); this.resize(); } } }
  }
}
const _p = new THREE.Vector3(), game = window.battle = new Game(); game.T = THREE; game.renderer = renderer; let last = performance.now();
if (!Q.has('shot')) renderer.setAnimationLoop((now) => { const ms = now - last; last = now; if (ms <= 0) return; game.govern(ms); const dt = Math.min(ms / 1000, 0.05); game.update(dt); game.draw(dt); });
document.getElementById('boot').classList.add('off');
