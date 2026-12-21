// Every soldier on the field, simulated one by one. Pure JavaScript over typed arrays: no rendering, no DOM.
// Soldiers think in four staggered slices and move every frame, so the cost per frame stays flat.
import { ARMIES, BLADE, SPEAR, BOW } from './armies.js';
import { FIELD, POINTS, TIDE, rng, heightAt, tideAt, shoreZ, pierPush } from './ground.js';

export const FORM = 0, MELEE = 1, ROUT = 2, GONE = 3;
const CELL = 2.5, GX = Math.ceil(FIELD.W / CELL), GZ = Math.ceil(FIELD.D / CELL), SLICES = 4;
const REACH = [1.75, 2.75, 1.6], PERIOD = [1.9, 2.3, 2.4], SWING = 0.75;
export const ARROWS = 3000, GRAV = 9.8;
const START_X = 190, BREAK = 0.35;

export class Battle {
  constructor({ seed = 7, scale = 1 } = {}) {
    this.rand = rng(seed); this.time = 0; this.tide = TIDE.low; this.over = null; this.frame = 0;
    this.units = []; const men = ARMIES.map(a => Math.round(a.men * scale / 150) * 150);
    this.count = men[0] + men[1]; this.player = this.count;           // the last slot is the player's own body
    const n = this.n = this.count + 1;
    for (const k of ['x', 'y', 'z', 'vx', 'vz', 'dx', 'dz', 'yaw', 'hp', 'cool', 'atk', 'dead', 'phase', 'amp', 'ready', 'seed']) this[k] = new Float32Array(n);
    this.side = new Uint8Array(n); this.type = new Uint8Array(n); this.out = new Uint8Array(n);      // out: 1 when not on the field
    this.unit = new Int32Array(n).fill(-1); this.slot = new Int32Array(n); this.target = new Int32Array(n).fill(-1); this.struck = new Uint8Array(n);
    this.head = new Int32Array(GX * GZ); this.next = new Int32Array(n);
    this.initial = men; this.alive = [...men]; this.fielded = [...men]; this.drain = [0, 0]; this.resolve = [100, 100]; this.kills = 0;
    this.points = POINTS.map(p => ({ ...p, y: heightAt(p.x, p.z), hold: 0, owner: -1 }));      // hold runs from -1 (Wardens) to 1 (Levy)
    this.events = []; this.onPlayerHit = null;
    const a = this.arrows = {}; for (const k of ['x', 'y', 'z', 'vx', 'vy', 'vz', 'dmg']) a[k] = new Float32Array(ARROWS);
    a.on = new Uint8Array(ARROWS); a.side = new Uint8Array(ARROWS); a.mine = new Uint8Array(ARROWS); a.next = 0;
    this._muster(men);
    this.out[this.player] = 1; this.hp[this.player] = 1;
    this._grid(); this._census();
  }
  _muster(men) {
    let i = 0; const r = this.rand;
    for (let s = 0; s < 2; s++) {
      const A = ARMIES[s], count = men[s] / 150, types = [];
      const nb = Math.round(count * A.mix[2]), ns = Math.round(count * A.mix[1]);
      for (let k = 0; k < count - nb; k++) types.push(k % 5 < Math.round(5 * ns / (count - nb)) ? SPEAR : BLADE);
      for (let k = 0; k < nb; k++) types.push(BOW);
      const per = Math.ceil(count / 3);
      for (let u = 0; u < count; u++) {
        const type = types[u], bows = type === BOW, row = bows ? 1 : Math.floor(u / per) * 2, inRow = bows ? u - (count - nb) : u % per, of = bows ? nb : Math.min(per, count - nb - Math.floor(u / per) * per);
        const cz = ((inRow + 0.5) / of - 0.5) * Math.min(680, of * 29) - 15, cx = -A.dir * (START_X + row * 24 + r() * 4);
        const U = { id: this.units.length, side: s, type, men: 150, alive: 150, cols: 15, gx: cx, gz: cz, cx, cz, yaw: A.dir > 0 ? Math.PI / 2 : -Math.PI / 2, state: FORM, foe: -1, dist: 999, morale: 1, delay: row * 9 + r() * 4, order: null, until: 0, sx: 0, sz: 0, sn: 0 };
        this.units.push(U);
        for (let m = 0; m < 150; m++, i++) {
          this.side[i] = s; this.type[i] = type; this.unit[i] = U.id; this.slot[i] = m; this.hp[i] = 1; this.seed[i] = r(); this.phase[i] = r() * 6.28; this.cool[i] = r() * 3; this.yaw[i] = U.yaw;
          const p = this._slot(U, m); this.x[i] = p.x + (r() - 0.5) * 0.4; this.z[i] = p.z + (r() - 0.5) * 0.4; this.y[i] = heightAt(this.x[i], this.z[i]);
        }
      }
    }
  }
  _slot(U, m) {
    const f = ((m / U.cols) | 0) * 1.5 - 6.5, l = ((m % U.cols) - (U.cols - 1) / 2) * 1.45, s = Math.sin(U.yaw), c = Math.cos(U.yaw);
    _s.x = U.gx - s * f + c * l; _s.z = U.gz - c * f - s * l; return _s;
  }
  _grid() {
    const { head, next, x, z, out, dead, n } = this; head.fill(-1);
    for (let i = 0; i < n; i++) { if (out[i] || dead[i] > 0) continue; const c = this._cell(x[i], z[i]); next[i] = head[c]; head[c] = i; }
  }
  _cell(x, z) { let i = ((x + FIELD.HX) / CELL) | 0, j = ((z + FIELD.HZ) / CELL) | 0; i = i < 0 ? 0 : i >= GX ? GX - 1 : i; j = j < 0 ? 0 : j >= GZ ? GZ - 1 : j; return j * GX + i; }
  // call fn(i, distSq) for every living body within r of (x, z)
  near(x, z, r, fn) {
    const i0 = Math.max(0, ((x - r + FIELD.HX) / CELL) | 0), i1 = Math.min(GX - 1, ((x + r + FIELD.HX) / CELL) | 0), j0 = Math.max(0, ((z - r + FIELD.HZ) / CELL) | 0), j1 = Math.min(GZ - 1, ((z + r + FIELD.HZ) / CELL) | 0), rr = r * r;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) for (let k = this.head[j * GX + i]; k >= 0; k = this.next[k]) { if (this.dead[k] > 0) continue; const a = this.x[k] - x, b = this.z[k] - z, d = a * a + b * b; if (d <= rr) fn(k, d); }
  }
  nearestFoe(x, z, side, r) { let best = -1, bd = 1e9; this.near(x, z, r, (k, d) => { if (this.side[k] !== side && d < bd) { bd = d; best = k; } }); return best; }

  // ------------------------------------------------------------------ harm
  hurt(i, dmg, byPlayer = false) {
    if (this.dead[i] > 0 || this.out[i]) return false;
    if (i === this.player) { if (this.onPlayerHit) this.onPlayerHit(dmg); return false; }
    this.hp[i] -= dmg; if (this.hp[i] > 0) return false;
    this.dead[i] = 0.001; this.atk[i] = 0; this.vx[i] *= 0.3; this.vz[i] *= 0.3; this.alive[this.side[i]]--;
    const U = this.units[this.unit[i]]; U.alive--; U.morale -= 0.0072 / ARMIES[U.side].grit; if (byPlayer) this.kills++;
    return true;
  }
  arc(x, z, yaw, range, half, dmg, side, push = 2.5) {
    let hits = 0, kills = 0; const s = Math.sin(yaw), c = Math.cos(yaw);
    this.near(x, z, range, (k, d) => {
      if (this.side[k] === side || k === this.player) return; const l = Math.sqrt(d) || 0.01, a = (this.x[k] - x) / l, b = (this.z[k] - z) / l;
      if (a * s + b * c < Math.cos(half) && l > 0.9) return;
      hits++; this.vx[k] += a * push; this.vz[k] += b * push; this.cool[k] = Math.max(this.cool[k], 0.8); this.atk[k] = 0;
      if (this.hurt(k, dmg, true)) kills++;
    });
    return { hits, kills };
  }
  burn(x, z, r, dmg, side, byPlayer) {
    let kills = 0; const shaken = new Set();
    this.near(x, z, r, (k) => { if (this.side[k] === side) return; if (k !== this.player) shaken.add(this.unit[k]); if (this.hurt(k, k === this.player ? dmg * 0.5 : dmg, byPlayer)) kills++; });
    for (const u of shaken) this.units[u].morale -= 0.006 / ARMIES[this.units[u].side].grit;
    return kills;
  }
  shoot(x, y, z, vx, vy, vz, side, dmg, mine = false) {
    const a = this.arrows, i = a.next; a.next = (i + 1) % ARROWS;
    a.x[i] = x; a.y[i] = y; a.z[i] = z; a.vx[i] = vx; a.vy[i] = vy; a.vz[i] = vz; a.side[i] = side; a.dmg[i] = dmg; a.mine[i] = mine ? 1 : 0; a.on[i] = 1;
  }
  _arrows(dt) {
    const a = this.arrows, self = this;
    for (let i = 0; i < ARROWS; i++) {
      if (!a.on[i]) continue;
      a.vy[i] -= GRAV * dt; a.x[i] += a.vx[i] * dt; a.y[i] += a.vy[i] * dt; a.z[i] += a.vz[i] * dt;
      const g = heightAt(a.x[i], a.z[i]), over = a.y[i] - g; if (over > 2) continue;
      let hit = -1, bd = a.mine[i] ? 0.75 : 0.5;
      this.near(a.x[i], a.z[i], 1.1, (k, d) => { if (self.side[k] !== a.side[i] && d < bd) { bd = d; hit = k; } });
      if (hit >= 0) { a.on[i] = 0; const killed = (a.mine[i] || this.rand() < 0.07) && this.hurt(hit, a.dmg[i], !!a.mine[i]); if (a.mine[i]) this.events.push({ t: 'mine', x: a.x[i], y: a.y[i], z: a.z[i], killed }); continue; }
      if (over <= 0) { a.on[i] = 0; this.events.push({ t: 'stick', x: a.x[i], y: g, z: a.z[i], vx: a.vx[i], vy: a.vy[i], vz: a.vz[i] }); }
    }
  }

  // ------------------------------------------------------------------ units
  _census() {
    for (const U of this.units) { U.sx = U.sz = U.sn = 0; }
    for (let i = 0; i < this.count; i++) { if (this.dead[i] > 0 || this.out[i]) continue; const U = this.units[this.unit[i]]; U.sx += this.x[i]; U.sz += this.z[i]; U.sn++; }
    this.fielded[0] = this.fielded[1] = 0;
    for (const U of this.units) { if (U.sn) { U.cx = U.sx / U.sn; U.cz = U.sz / U.sn; } else U.state = GONE; if (U.state < ROUT) this.fielded[U.side] += U.sn; }
  }
  _command(U, dt) {
    if (U.state === GONE) return; const A = ARMIES[U.side], r = this.rand;
    if (U.state === ROUT) {
      if (Math.abs(U.cx) > 520 && U.alive > 60 && !U.rallied) { U.rallied = true; U.morale = 0.4; U.state = FORM; U.gx = U.cx; U.gz = U.cz; }
      return;
    }
    if (U.morale <= 0 || U.alive < 22) { U.state = ROUT; for (const V of this.units) if (V.side === U.side && V !== U && Math.hypot(V.cx - U.cx, V.cz - U.cz) < 60) V.morale -= 0.025 / A.grit; this.events.push({ t: 'rout', x: U.cx, z: U.cz, side: U.side }); return; }
    U.morale = Math.min(1, U.morale + (U.state === FORM ? 0.012 : 0.002) * dt);
    if (this.time < U.delay) return;
    if (U.order && this.time > U.until) U.order = null;
    let best = null, score = 1e9;
    for (const V of this.units) {
      if (V.side === U.side || V.state >= ROUT) continue; const d = Math.hypot(V.cx - U.cx, V.cz - U.cz);
      const s = d + Math.abs(V.cz - U.cz) * 0.9 + (U.type === BOW ? 0 : (V.claim || 0) * 14) + (U.foe === V.id ? -12 : 0); if (s < score) { score = s; best = V; }
    }
    if (!best) { U.foe = -1; U.state = FORM; return; }
    if (U.foe !== best.id) { if (U.foe >= 0) this.units[U.foe].claim--; U.foe = best.id; best.claim = (best.claim || 0) + 1; }
    const dx = best.cx - U.cx, dz = best.cz - U.cz, d = U.dist = Math.hypot(dx, dz) || 1;
    const was = U.state, holdOrder = U.order === 'hold' || U.order === 'follow';
    U.state = d < (U.type === BOW ? 13 : was === MELEE ? 34 : 24) ? MELEE : FORM;
    if (U.state === MELEE) { U.gx = U.cx; U.gz = U.cz; if (was === FORM && U.type !== BOW) this.events.push({ t: 'charge', x: U.cx, z: U.cz, side: U.side }); return; }
    let tx = best.cx, tz = best.cz, speed = d < 75 || U.order === 'charge' ? 3.7 : 2.0;
    if (U.order === 'follow') { tx = this.x[this.player]; tz = this.z[this.player]; speed = 4; if (Math.hypot(tx - U.gx, tz - U.gz) < 14) speed = 0; }
    else if (U.order === 'hold' || (U.type === BOW && d < 145)) speed = 0;
    const face = Math.atan2(dx, dz); let da = face - U.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); U.yaw += Math.max(-0.5 * dt, Math.min(0.5 * dt, da));
    if (speed && (holdOrder || Math.hypot(U.gx - U.cx, U.gz - U.cz) < 13)) { const l = Math.hypot(tx - U.gx, tz - U.gz) || 1; U.gx += (tx - U.gx) / l * speed * dt; U.gz += (tz - U.gz) / l * speed * dt; }
    U.gz = Math.min(U.gz, shoreZ(this.tide) - 10); U.speed = speed;
    void r;
  }
  order(kind, side, x, z, r = 110, secs = 45) { let n = 0; for (const U of this.units) if (U.side === side && U.state < ROUT && Math.hypot(U.cx - x, U.cz - z) < r) { U.order = kind; U.until = this.time + secs; if (kind === 'charge') U.morale = Math.min(1, U.morale + 0.12); n++; } return n; }

  // ------------------------------------------------------------------ soldiers
  _think(i, dt) {
    const U = this.units[this.unit[i]], x = this.x[i], z = this.z[i], side = this.side[i], type = this.type[i]; let dx = 0, dz = 0;
    const wade = this.tide - this.y[i], slow = wade > 0.35 ? Math.max(0.35, 1 - wade * 0.55) : 1;
    if (wade > 1.55) { this.hurt(i, 0.12 * dt * 4); }
    this.cool[i] -= dt;
    if (U.state === ROUT) {
      dx = -ARMIES[side].dir * 4.1; dz = (z > 100 ? -1.2 : 0) + (this.seed[i] - 0.5); this.target[i] = -1; this.ready[i] = 0;
      if (Math.abs(x) > 860) { this.out[i] = 1; return; }
    } else {
      let foe = this.target[i];
      const engaged = U.state === MELEE || U.dist < 45;
      if (foe >= 0 && (this.dead[foe] > 0 || this.out[foe] || (this.x[foe] - x) ** 2 + (this.z[foe] - z) ** 2 > 60)) foe = -1;
      if (foe < 0 && (engaged || ((this.frame + i) & 15) < SLICES)) foe = this.nearestFoe(x, z, side, engaged ? 5.5 : 3);
      this.target[i] = foe;
      this.ready[i] += ((engaged ? 1 : 0) - this.ready[i]) * Math.min(1, dt * 3);
      if (foe >= 0) {
        const a = this.x[foe] - x, b = this.z[foe] - z, l = Math.hypot(a, b) || 0.01, reach = REACH[type]; this._face(i, Math.atan2(a, b), dt * 7);
        if (l > reach * 0.85) { const s = type === BOW ? 0 : Math.min(2.9, (l - reach * 0.7) * 3); dx = a / l * s; dz = b / l * s; }
        else if (l < reach * 0.45) { dx = -a / l * 0.7; dz = -b / l * 0.7; }
        if (l < reach && this.cool[i] <= 0 && this.atk[i] === 0) { this.atk[i] = 0.001; this.struck[i] = 0; this.cool[i] = PERIOD[type] * (0.75 + this.rand() * 0.6); }
      } else if (U.state === MELEE && U.type !== BOW) {
        const V = this.units[U.foe], a = V.cx + (this.seed[i] - 0.5) * 22 - x, b = V.cz + ((this.slot[i] % 15) - 7) * 1.4 - z, l = Math.hypot(a, b) || 1; dx = a / l * 2.3; dz = b / l * 2.3; this._face(i, Math.atan2(a, b), dt * 5);
      } else {
        const p = this._slot(U, this.slot[i]), a = p.x - x, b = p.z - z, l = Math.hypot(a, b);
        if (l > 0.35) { const s = Math.min(l * 1.3, (U.speed || 0) + 1.6); dx = a / l * s; dz = b / l * s; }
        this._face(i, l > 2.5 ? Math.atan2(a, b) : U.yaw, dt * 4);
        if (type === BOW && U.foe >= 0 && U.dist < 165 && U.dist > 13 && this.cool[i] <= 0 && this.time >= U.delay) this._loose(i, U);
      }
    }
    // nobody stands inside anybody else
    const c = this._cell(x, z);
    for (let oj = -1; oj <= 1; oj++) for (let oi = -1; oi <= 1; oi++) {
      const cc = c + oj * GX + oi; if (cc < 0 || cc >= this.head.length) continue;
      for (let k = this.head[cc]; k >= 0; k = this.next[k]) { if (k === i) continue; const a = x - this.x[k], b = z - this.z[k], d = a * a + b * b; if (d > 0.8 || d === 0) continue; const l = Math.sqrt(d), f = (0.9 - l) * 3.4 / l; dx += a * f; dz += b * f; }
    }
    const l = Math.hypot(dx, dz), m = 4.6 * slow; if (l > m) { dx *= m / l; dz *= m / l; } else { dx *= slow; dz *= slow; }
    this.dx[i] = dx; this.dz[i] = dz;
    if (U.state === ROUT) this._face(i, Math.atan2(dx, dz), dt * 6);
  }
  _face(i, yaw, k) { let d = yaw - this.yaw[i]; d = Math.atan2(Math.sin(d), Math.cos(d)); this.yaw[i] += d * Math.min(1, k); }
  _loose(i, U) {
    const V = this.units[U.foe], r = this.rand; this.cool[i] = 6.5 + r() * 4; this.atk[i] = 0.001; this.struck[i] = 1;
    const T0 = U.dist / 36, tx = V.cx + (r() - 0.5) * 24, tz = V.cz + (r() - 0.5) * 26, x = this.x[i], y = this.y[i] + 1.6, z = this.z[i], dy = heightAt(tx, tz) - y;
    this.shoot(x, y, z, (tx - x) / T0, dy / T0 + GRAV * T0 / 2, (tz - z) / T0, this.side[i], 0.55);
  }
  _strike(i) {
    const t = this.target[i]; if (t < 0 || this.dead[t] > 0) return; const l = Math.hypot(this.x[t] - this.x[i], this.z[t] - this.z[i]); if (l > REACH[this.type[i]] * 1.25) return;
    if (this.rand() < 0.03) this.events.push({ t: 'clash', x: this.x[t], y: this.y[t] + 1.3, z: this.z[t] });
    if (t === this.player) { if (this.rand() < 0.6) this.hurt(t, 0.09 + this.rand() * 0.05); return; }
    if (this.rand() < 0.015 * ARMIES[this.side[i]].grit) this.hurt(t, 0.3 + this.rand() * 0.45);
  }

  step(dt) {
    dt = Math.min(dt, 0.05); this.time += dt; this.frame++; this.tide = tideAt(this.time);
    this._grid(); const F = this.frame;
    for (let u = F % 15; u < this.units.length; u += 15) this._command(this.units[u], dt * 15);
    if (F % 15 === 0) { this._census(); this._points(dt * 15); }
    const { x, z, y, vx, vz, dx, dz, atk, dead, out, phase, amp } = this, k = 1 - Math.exp(-dt * 7);
    for (let i = F % SLICES; i < this.count; i += SLICES) if (dead[i] === 0 && !out[i]) this._think(i, dt * SLICES);
    for (let i = 0; i < this.count; i++) {
      if (out[i]) continue;
      if (dead[i] > 0) { if (dead[i] < 1) dead[i] = Math.min(1, dead[i] + dt * 1.6); continue; }
      vx[i] += (dx[i] - vx[i]) * k; vz[i] += (dz[i] - vz[i]) * k; const sp = Math.hypot(vx[i], vz[i]);
      if (sp > 0.05) {
        x[i] += vx[i] * dt; z[i] += vz[i] * dt; if (x[i] < 9 && x[i] > -9) { const p = pierPush(x[i], z[i], 0.35); if (p) { x[i] = p.x; z[i] = p.z; } }
        y[i] = heightAt(x[i], z[i]); phase[i] += sp * dt * 2.5;
      }
      amp[i] += (Math.min(1, sp / 3.4) - amp[i]) * Math.min(1, dt * 8);
      if (atk[i] > 0) { atk[i] += dt / SWING; if (atk[i] > 0.5 && !this.struck[i]) { this.struck[i] = 1; this._strike(i); } if (atk[i] >= 1) atk[i] = 0; }
    }
    this._arrows(dt);
  }
  _points(dt) {
    for (const p of this.points) {
      const c = [0, 0]; this.near(p.x, p.z, p.r, (k) => { c[this.side[k]]++; }); const sum = c[0] + c[1]; p.count = c;
      if (sum > 20) p.hold = Math.max(-1, Math.min(1, p.hold + (c[1] - c[0]) / sum * dt * 0.09));
      p.under = this.tide - p.y > 0.7; const was = p.owner; p.owner = p.hold < -0.5 ? 0 : p.hold > 0.5 ? 1 : p.owner;
      if (p.owner !== was) this.events.push({ t: 'point', name: p.name, side: p.owner });
      if (p.owner >= 0 && !p.under) this.drain[1 - p.owner] += dt * 0.022;
    }
    for (let s = 0; s < 2; s++) this.resolve[s] = Math.max(0, Math.min(100, (this.fielded[s] / this.initial[s] - BREAK) / (1 - BREAK) * 100 - this.drain[s]));
    if (this.over === null && (this.resolve[0] <= 0 || this.resolve[1] <= 0 || this.time > TIDE.full + 60)) this.over = this.resolve[0] >= this.resolve[1] ? 0 : 1;
  }
}
const _s = { x: 0, z: 0 };
