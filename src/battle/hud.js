// Menu, battle display, pause and result screens.
import { ARMIES, HEROES } from './armies.js';
import { FIELD, shoreZ, BRIDGE } from './ground.js';
const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; };
const FOOT = '<kbd>W A S D</kbd> move<br><kbd>Shift</kbd> run<br><kbd>Space</kbd> dodge<br><kbd>Q</kbd> order a charge<br><kbd>F</kbd> form on me<br><kbd>E</kbd> hold the line<br><kbd>Esc</kbd> pause';
const KEYS = { blade: '<kbd>Left click</kbd> strike<br><kbd>Right click</kbd> block<br>' + FOOT, spear: '<kbd>Left click</kbd> thrust<br><kbd>Right click</kbd> guard<br>' + FOOT, bow: '<kbd>Hold left click</kbd> draw, release to loose<br><kbd>Right click</kbd> aim<br>' + FOOT, rider: '<kbd>Mouse</kbd> steer<br><kbd>Left click</kbd> dragonfire<br><kbd>W</kbd> faster<br><kbd>S</kbd> slower<br><kbd>Shift</kbd> surge<br><kbd>Esc</kbd> pause' };
const cv = (s) => `var(--${s === 0 ? 'w' : 'l'})`;
export class Hud {
  constructor(game) {
    this.g = game; this.root = document.getElementById('hud'); this.side = 0; this.hero = HEROES[0];
    this.menu = h(`<section class="menu"><header><h1>The Battle of Gullmarch Strand</h1><p class="lede"></p></header><div class="sides" role="group" aria-label="Choose a side"></div><div class="people" role="group" aria-label="Choose who to fight as"></div>
      <div class="go"><button class="start">Join the battle</button><label>Graphics<select><option value="auto">Hold 60 fps</option><option value="best">Best picture</option><option value="light">Older computer</option></select></label><a href="/">Back to free flight</a></div></section>`);
    this.menu.querySelector('.start').onclick = () => game.begin(this.hero); const sel = this.menu.querySelector('select'); sel.value = game.gfx; sel.onchange = () => game.graphics(sel.value);
    this.play = h(`<section class="play" hidden><div class="fps"></div><div class="top"><div class="army" style="--c:var(--w)"><span><b>Wardens</b><em></em></span><div class="bar"><i></i></div></div><div class="clock"></div><div class="army r" style="--c:var(--l)"><span><b>Levy</b><em></em></span><div class="bar"><i></i></div></div></div><div class="pts"></div><div class="keys"></div><div class="dot"></div><div class="say" role="status"></div>
      <div class="self"><b></b><span></span><div class="bar hp"><i></i></div><div class="bar st"><i></i></div></div><canvas class="map" width="460" height="308"></canvas></section>`);
    this.mid = h('<section class="mid" hidden></section>'); this.root.append(this.menu, this.play, this.mid); this.$ = (q) => this.play.querySelector(q); this.arms = [...this.play.querySelectorAll('.army')]; this.t = 0; this.pick();
  }
  pick(side = this.side, hero = null) {
    this.side = side; this.hero = hero || HEROES.find(x => x.side === side && x.kind === this.hero.kind); const S = this.menu.querySelector('.sides'), P = this.menu.querySelector('.people'); this.menu.querySelector('.lede').textContent = ARMIES[side].story;
    S.replaceChildren(...ARMIES.map((a, i) => { const b = h(`<button class="side" style="--c:${cv(i)}" aria-pressed="${i === side}"><em>${a.men.toLocaleString('en')} soldiers</em><b>${a.name}</b><p>${a.line}</p></button>`); b.onclick = () => this.pick(i); return b; }));
    P.replaceChildren(...HEROES.filter(x => x.side === side).map(x => { const b = h(`<button class="who" style="--c:${cv(side)}" aria-pressed="${x === this.hero}"><b>${x.name}</b><i>${x.role}. ${x.arms}</i><p>${x.text}</p></button>`); b.onclick = () => this.pick(side, x); return b; })); this.g.preview(this.hero);
  }
  show(state) { this.menu.hidden = state !== 'menu'; this.play.hidden = state === 'menu'; if (state === 'play') { this.mid.hidden = true; this.$('.keys').innerHTML = KEYS[this.hero.kind]; this.$('.self b').textContent = this.hero.name; } if (state === 'menu') this.mid.hidden = true; }
  dialog(title, text, buttons) { this.mid.replaceChildren(h(`<h2>${title}</h2>`), h(`<p>${text}</p>`), h('<div></div>')); buttons.forEach(([label, fn], i) => { const b = h(`<button class="${i ? 'alt' : 'start'}">${label}</button>`); b.onclick = fn; this.mid.lastChild.append(b); }); this.mid.hidden = false; this.mid.querySelector('button').focus(); }
  pause() { this.dialog('Paused', 'The tide is still rising.', [['Return to the battle', () => this.g.resume()], ['Leave the field', () => this.g.toMenu()]]); }
  result(sim, p) {
    const won = sim.over === p.side, me = ARMIES[p.side], lost = sim.initial.map((n, i) => n - sim.alive[i]);
    this.dialog(won ? 'The strand is yours' : 'The strand is lost', `${ARMIES[sim.over].name} hold Gullmarch after ${Math.round(sim.time / 60)} minutes. The Wardens lost ${lost[0].toLocaleString('en')} and the Levy ${lost[1].toLocaleString('en')}. ${p.hero.name} of the ${me.short} accounted for ${p.kills} and fell ${p.falls === 1 ? 'once' : p.falls + ' times'}.`, [['Fight again', () => this.g.begin(p.hero)], ['Choose another fighter', () => this.g.toMenu()]]);
  }
  say(t, s = 2.6) { const e = this.$('.say'); e.textContent = t; e.classList.add('on'); clearTimeout(this.sT); this.sT = setTimeout(() => e.classList.remove('on'), s * 1000); }
  fallen() { this.say('You have fallen. Another takes up your arms.', 4.4); }
  mark(kill) { const d = this.$('.dot'); d.className = 'dot'; void d.offsetWidth; d.className = 'dot hit' + (kill ? ' kill' : ''); }
  update(dt, sim, p, fps) {
    this.t -= dt; if (this.t > 0) return; this.t = 0.12; this.arms.forEach((a, i) => { a.querySelector('em').textContent = sim.fielded[i].toLocaleString('en'); a.querySelector('i').style.transform = `scaleX(${sim.resolve[i] / 100})`; });
    const T = sim.time, near = sim.tide > 0.9 ? 'high water' : sim.tide > -1.2 ? 'tide rising' : 'low water'; this.$('.clock').innerHTML = `${Math.floor(T / 60)}:${String(Math.floor(T % 60)).padStart(2, '0')}<small>${near}</small>`;
    this.$('.pts').innerHTML = sim.points.map(q => `<span style="--c:${q.owner < 0 ? '#cfc6b4' : cv(q.owner)}">${q.name}${q.under ? ' (flooded)' : ''}</span>`).join(''); this.$('.fps').textContent = `${Math.round(fps)} fps`;
    const hp = p.rider ? p.drake.hp / p.drake.max : p.hp / p.hero.hp, st = p.rider ? p.drake.fuel : p.stam; this.$('.hp i').style.transform = `scaleX(${Math.max(0, hp)})`; this.$('.st i').style.transform = `scaleX(${st})`; this.$('.self span').textContent = `${p.kills} felled`; this.map(sim, p);
  }
  map(sim, p) {
    const c = this.$('.map'), x = c.getContext('2d'), W = c.width, H = c.height, w = 1150, hh = 770, X = (v) => (v / w + 0.5) * W, Z = (v) => ((v + 0) / hh + 0.5) * H; x.fillStyle = 'rgba(98,82,60,.9)'; x.fillRect(0, 0, W, H); x.fillStyle = 'rgba(82,86,48,.9)'; x.fillRect(0, 0, W, Math.max(0, Z(-345))); x.fillStyle = 'rgba(40,78,84,.95)'; const s = Z(shoreZ(sim.tide) - 60); x.fillRect(0, s, W, H - s); x.fillStyle = '#d3c7ae'; x.fillRect(X(BRIDGE.x) - 2, 0, 4, H);
    for (const q of sim.points) { x.strokeStyle = q.owner < 0 ? '#efe6d3' : q.owner ? '#e8935a' : '#5fc4c4'; x.lineWidth = 3; x.beginPath(); x.arc(X(q.x), Z(q.z), 17, 0, 7); x.stroke(); }
    for (const U of sim.units) { if (U.state === 3) continue; x.globalAlpha = U.state === 2 ? 0.35 : 0.45 + 0.55 * U.alive / 150; x.fillStyle = U.side ? '#f0914f' : '#66d6d4'; x.fillRect(X(U.cx) - 3.5, Z(U.cz) - 5, 7, 10); } x.globalAlpha = 1; for (const D of this.g.drakes) { x.fillStyle = D.side ? '#ffb27a' : '#c6ffff'; x.beginPath(); x.arc(X(D.pos.x), Z(D.pos.z), 5.5, 0, 7); x.fill(); x.strokeStyle = '#111'; x.lineWidth = 2; x.stroke(); }
    x.save(); x.translate(X(p.x), Z(p.z)); x.rotate(-p.camYaw + Math.PI); x.fillStyle = '#fff'; x.strokeStyle = '#000'; x.lineWidth = 2; x.beginPath(); x.moveTo(0, -12); x.lineTo(8, 9); x.lineTo(0, 4); x.lineTo(-8, 9); x.closePath(); x.fill(); x.stroke(); x.restore(); void FIELD;
  }
}
