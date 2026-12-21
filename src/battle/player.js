// The person you play: on foot with sword, spear or bow, or in the saddle of a dragon.
import * as THREE from 'three';
import { heightAt, pierPush, FIELD } from './ground.js';
import { GRAV } from './sim.js';
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), damp = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt));
export class Player {
  constructor(game, hero) {
    const s = this.sim = game.sim; this.game = game; this.hero = hero; this.side = hero.side; this.i = s.player; this.hp = hero.hp; this.stam = 1; this.atk = 0; this.combo = 0; this.dodge = 0; this.hurtT = 0; this.sinceHit = 9; this.kills = 0; this.falls = 0; this.draw = 0; this.shake = 0; this.dead = 0; this.phase = 0; this.amp = 0; this.guard = 0; this.vx = this.vz = 0; this.fallT = 0;
    this.yaw = this.camYaw = this.side ? -Math.PI / 2 : Math.PI / 2; this.camPitch = -0.2; this.pose = new Float32Array(12); this.cam = new THREE.Vector3(); this.zoom = 0; this.rider = hero.kind === 'rider'; s.kills = 0;
    if (this.rider) { this.drake = game.drakes[this.side]; this.drake.reset(); this.camYaw = this.drake.yaw; this.first = true; } else { this.spawn(); s.onPlayerHit = (d) => this.struck(d); }
  }
  spawn() {
    const s = this.sim, mine = s.units.filter(u => u.side === this.side && u.state < 2 && u.alive > 40), front = mine.sort((a, b) => (this.side ? a.cx - b.cx : b.cx - a.cx)).slice(0, 8).sort((a, b) => Math.abs(a.cz) - Math.abs(b.cz))[0]; const d = this.side ? 1 : -1;
    this.x = front ? front.cx - d * 11 : d * 200; this.z = front ? front.cz : 0; this.hp = this.hero.hp; this.dead = 0; this.first = true; s.out[this.i] = 0; s.dead[this.i] = 0; s.side[this.i] = this.side; this.sync();
  }
  sync() { const s = this.sim, i = this.i; this.y = heightAt(this.x, this.z); s.x[i] = this.x; s.y[i] = this.y; s.z[i] = this.z; }
  struck(d) {
    if (this.dead || this.dodge > 0.25) return; const g = this.game; if (this.guard > 0.5 && this.stam > 0.05) { this.stam = Math.max(0, this.stam - 0.075); d *= this.hero.kind === 'blade' ? 0.08 : 0.35; g.sound.clash(1); g.fx.sparks(this.x + Math.sin(this.yaw) * 0.7, this.y + 1.3, this.z + Math.cos(this.yaw) * 0.7); this.shake = Math.max(this.shake, 0.12); }
    this.hp -= d * 100; this.sinceHit = 0; this.hurtT = Math.min(1, this.hurtT + d * 4); this.shake = Math.max(this.shake, d * 2); if (d > 0.04) g.sound.thud(); if (this.hp <= 0) { this.hp = 0; this.dead = 0.001; this.falls++; this.sim.out[this.i] = 1; this.sim.drain[this.side] += 2.5; this.fallT = 5; g.hud.fallen(); }
  }
  update(dt, inp) {
    this.shake = Math.max(0, this.shake - dt * 1.6); this.hurtT = Math.max(0, this.hurtT - dt * 1.3); const m = inp.look(); const sens = 0.0022 * (1 - this.zoom * 0.5); this.camYaw -= m.x * sens; this.camPitch = Math.max(-1.2, Math.min(this.rider ? 0.9 : 0.75, this.camPitch - m.y * sens)); this.kills = this.sim.kills;
    if (this.rider) return this.ride(dt, inp); const s = this.sim, H = this.hero, g = this.game;
    if (this.dead) { this.dead = Math.min(1, this.dead + dt * 1.5); this.fallT -= dt; if (this.fallT <= 0) this.spawn(); this.write(); return; }
    this.sinceHit += dt; if (this.sinceHit > 6) this.hp = Math.min(H.hp, this.hp + dt * 7); const f = inp.axis('KeyW', 'KeyS'), r = inp.axis('KeyD', 'KeyA'), moving = f || r, bow = H.kind === 'bow'; const block = inp.rmb && !bow && this.atk === 0; this.guard = damp(this.guard, block || (bow && this.draw > 0) ? 1 : 0, 14, dt); this.zoom = damp(this.zoom, bow && (inp.rmb || this.draw > 0) ? 1 : 0, 8, dt);
    const sprint = inp.down('ShiftLeft') && moving && this.stam > 0.02 && !block && !this.draw; this.stam = Math.max(0, Math.min(1, this.stam + dt * (sprint ? -0.13 : block ? 0.05 : 0.24)));
    const sy = Math.sin(this.camYaw), cy = Math.cos(this.camYaw); let wx = sy * f - cy * r, wz = cy * f + sy * r; const l = Math.hypot(wx, wz) || 1; wx /= l; wz /= l;
    if (inp.hit('Space') && this.dodge <= 0 && this.stam > 0.2) { this.dodge = 0.5; this.stam -= 0.2; this.dx = moving ? wx : -sy; this.dz = moving ? wz : -cy; }
    let sp = moving ? H.speed * (sprint ? 1.45 : block || this.draw ? 0.45 : this.atk ? 0.5 : 0.85) : 0; const wade = s.tide - this.y; if (wade > 0.3) sp *= Math.max(0.35, 1 - (wade - 0.3) * 0.5); if (wade > 1.6) this.struck(dt * 0.15); let tx = wx * sp, tz = wz * sp; if (this.dodge > 0) { this.dodge -= dt; tx = this.dx * 9.5; tz = this.dz * 9.5; }
    this.vx = damp(this.vx, tx, 11, dt); this.vz = damp(this.vz, tz, 11, dt); this.x += this.vx * dt; this.z += this.vz * dt;
    s.near(this.x, this.z, 0.8, (k, d) => { if (k === this.i || d < 1e-5) return; const q = Math.sqrt(d), p = (0.75 - q) / q; if (p > 0) { this.x += (this.x - s.x[k]) * p * 0.35; this.z += (this.z - s.z[k]) * p * 0.35; s.vx[k] -= (this.x - s.x[k]) * p * 2; s.vz[k] -= (this.z - s.z[k]) * p * 2; } });
    const pp = pierPush(this.x, this.z, 0.4); if (pp) { this.x = pp.x; this.z = pp.z; } this.x = Math.max(-FIELD.HX + 90, Math.min(FIELD.HX - 90, this.x)); this.z = Math.max(-FIELD.HZ + 150, Math.min(560, this.z)); this.sync();
    const v = Math.hypot(this.vx, this.vz); this.phase += v * dt * 2.15; this.amp = damp(this.amp, Math.min(1, v / 5), 10, dt); const face = this.atk || block || this.draw || (bow && inp.rmb) ? this.camYaw : v > 0.5 ? Math.atan2(this.vx, this.vz) : this.yaw; this.yaw += wrap(face - this.yaw) * (1 - Math.exp(-13 * dt));
    if (bow) this.shoot(dt, inp); else this.strike(dt, inp);
    if (inp.hit('KeyF')) this.command('follow', 'Form on me'); if (inp.hit('KeyQ')) this.command('charge', 'Charge'); if (inp.hit('KeyE')) this.command('hold', 'Hold the line'); this.write();
    void g;
  }
  command(kind, text) { const n = this.sim.order(kind, this.side, this.x, this.z); this.game.sound.horn(kind === 'charge' ? 1.2 : 0.9); this.game.hud.say(n ? `${text}: ${n} ${n === 1 ? 'company answers' : 'companies answer'}` : 'No company close enough to hear you'); }
  strike(dt, inp) {
    const H = this.hero; if (this.atk > 0) { const was = this.atk; this.atk += dt / H.swing; if (was < 0.48 && this.atk >= 0.48) { const heavy = this.combo === 2 ? 1.5 : 1, r = this.sim.arc(this.x, this.z, this.camYaw, H.range * (heavy > 1 ? 1.12 : 1), H.arc * (heavy > 1 && H.kind === 'blade' ? 1.35 : 1), H.dmg * heavy, this.side, 3 * heavy); this.hitDrake(4.5, 7); if (r.hits) { this.shake = Math.max(this.shake, 0.1 + 0.05 * r.hits); this.game.sound.clash(1); this.game.hud.mark(r.kills); this.game.freeze = 0.035; } } if (this.atk >= 1) this.atk = 0; if (this.atk === 0) this.rest = 0.45; return; }
    this.rest = (this.rest || 0) - dt; if (this.rest <= 0) this.combo = 0; if (inp.lmb && this.stam > 0.06 && this.dodge <= 0) { this.combo = this.rest > 0 ? (this.combo + 1) % 3 : 0; this.atk = 0.001; this.stam -= 0.055; this.vx += Math.sin(this.camYaw) * 3; this.vz += Math.cos(this.camYaw) * 3; this.game.sound.swish(); }
  }
  shoot(dt, inp) {
    const H = this.hero; this.wait = (this.wait || 0) - dt; if (inp.lmb && this.wait <= 0) { if (!this.draw) this.game.sound.creak(); this.draw = Math.min(1, this.draw + dt / H.swing); this.atk = 0.3; } else if (this.draw > 0) {
      const p = this.draw; this.draw = 0; this.atk = 0; if (p < 0.25) return; this.wait = 0.25; const c = this.game.camera, d = new THREE.Vector3(); c.getWorldDirection(d); const o = new THREE.Vector3(this.x + Math.sin(this.camYaw) * 0.7, this.y + 1.55, this.z + Math.cos(this.camYaw) * 0.7), v = 34 + p * 56; let R = 120; for (let q = 6; q < 220; q += 3) { const Y = c.position.y + d.y * q; if (Y < heightAt(c.position.x + d.x * q, c.position.z + d.z * q) + 0.6) { R = q; break; } }
      const t = c.position.clone().addScaledVector(d, R).sub(o); t.normalize(); this.sim.shoot(o.x, o.y, o.z, t.x * v, t.y * v + GRAV * R / v * 0.35, t.z * v, this.side, H.dmg * (0.4 + 0.6 * p), true); this.game.sound.loose(); this.shake = 0.05; const E = this.game.drakes[1 - this.side], w = E.pos.clone().sub(o), D = w.length(); if (D < 190 && w.dot(d) / D > Math.cos(Math.min(0.2, 5 / D))) { E.harm(9 * p); this.game.hud.mark(0); }
    }
  }
  hitDrake(r, d) { const E = this.game.drakes[1 - this.side]; if (Math.hypot(E.pos.x - this.x, E.pos.z - this.z) < r + 4 && E.pos.y - this.y < 7) E.harm(d); }
  ride(dt, inp) {
    const D = this.drake, g = this.game, thr = inp.down('ShiftLeft') ? 1.35 : inp.down('KeyW') ? 0.9 : inp.down('KeyS') ? 0.05 : 0.5; const turn = inp.axis('KeyA', 'KeyD'); this.camYaw += turn * dt * 0.9; const c = g.camera; c.getWorldDirection(D.aim); D.aim.y -= 0.03; D.aim.normalize();
    // breath goes where the reticle points, whatever the head is doing
    let R = 140; for (let q = 20; q < 160; q += 3) if (c.position.y + D.aim.y * q < Math.max(this.sim.tide, heightAt(c.position.x + D.aim.x * q, c.position.z + D.aim.z * q))) { R = q; break; } D.aim.multiplyScalar(R).add(c.position).sub(D.mouth).normalize();
    const k0 = this.sim.kills; D.fly(dt, this.camYaw, this.camPitch + 0.10, thr, inp.lmb || inp.down('Space'), this.hero, this.sim, g.fx, true); if (D.breathing) { this.shake = Math.max(this.shake, 0.07); if (this.sim.kills > k0) g.hud.mark(1); if (D.scald(g.drakes[1 - this.side], dt)) g.hud.mark(0); }
    if (D.hp < (this.lastHp ?? D.hp) - 0.02) this.hurtT = Math.min(0.5, this.hurtT + dt * 1.6); this.lastHp = D.hp; if (D.down > 0 && !this.wasDown) { this.falls++; g.hud.say(`${D.B.name} is hurt and pulls out of the fight. Hold on.`); this.sim.drain[this.side] += 3; } this.wasDown = D.down > 0; g.sound.breath(D.breathing); this.x = D.pos.x; this.y = D.pos.y; this.z = D.pos.z;
  }
  write() { const p = this.pose, a = this.hero.kind === 'bow' ? (this.draw > 0 ? 0.3 : 0) : this.atk; p[0] = this.x; p[1] = this.y; p[2] = this.z; p[3] = this.yaw; p[4] = this.phase; p[5] = this.amp; p[6] = a; p[7] = this.dead; p[8] = 0.42; p[9] = this.sinceHit < 8 || this.atk ? 1 : 0.55; p[10] = this.guard; p[11] = this.hurtT * 0.25; }
  camera(dt, cam) {
    const s = Math.sin(this.camYaw), c = Math.cos(this.camYaw), cp = Math.cos(this.camPitch), sp = Math.sin(this.camPitch), j = () => (Math.random() - 0.5) * this.shake * (this.rider ? 1.4 : 0.32);
    if (this.rider) { const D = this.drake, b = 27 + D.speed * 0.13; _t.set(D.pos.x - s * cp * b, D.pos.y - sp * b + 7.2, D.pos.z - c * cp * b); this.first ? this.cam.copy(_t) : this.cam.lerp(_t, 1 - Math.exp(-9 * dt)); this.cam.y = Math.max(this.cam.y, heightAt(this.cam.x, this.cam.z) + 2, this.sim.tide + 2); cam.position.copy(this.cam); cam.fov = damp(cam.fov, 58 + D.speed * 0.22, 4, dt); }
    else { const b = 4.7 - this.zoom * 2.7, o = 0.62 + this.zoom * 0.12, h = 2.15 - this.zoom * 0.3; _t.set(this.x - s * cp * b - c * o, this.y + h - sp * b, this.z - c * cp * b + s * o); this.first ? this.cam.copy(_t) : this.cam.lerp(_t, 1 - Math.exp(-22 * dt)); this.cam.y = Math.max(this.cam.y, heightAt(this.cam.x, this.cam.z) + 0.35); const q = pierPush(this.cam.x, this.cam.z, 0.3); if (q) { this.cam.x = q.x; this.cam.z = q.z; } cam.position.copy(this.cam); cam.fov = damp(cam.fov, 62 - this.zoom * 22 + (this.amp > 0.95 ? 3 : 0), 8, dt); }
    this.first = false; cam.position.x += j(); cam.position.y += j(); cam.lookAt(_l.set(cam.position.x + s * cp, cam.position.y + sp, cam.position.z + c * cp)); cam.updateProjectionMatrix();
  }
}
const _t = new THREE.Vector3(), _l = new THREE.Vector3();
