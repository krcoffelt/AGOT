"""Weapons, armor, arrows and footsteps. Every function takes a seeded generator, so each variation is repeatable."""
import functools
import numpy as np
from scipy.signal import resample
from synth import *


@functools.lru_cache(None)
def steel():
    """Real struck steel (anvil and brake drums, CC0) to lay under the made ring."""
    from score import drum
    S = 'Idiophones/Struck Idiophones/'; return [x.mean(1)[:SR] for p in ('Anvil/*_v[23]_*.wav', 'Brake Drum/*Hammer*.wav') for x in drum(S + p)]


def struck(r, faster, decay):
    x = steel()[r.integers(len(steel()))]; y = resample(x, int(len(x) / faster)); return y * hit(len(y) / SR + 1e-9, 0.0001, decay)[:len(y)] / np.max(np.abs(y))


def clash(r, heavy=0.5):
    """Blade on blade: a hard click, two bars ringing, and a scrape as they part."""
    n = 1.5; out = np.zeros(int(n * SR)); base = r.uniform(520, 900) * (1.15 - 0.4 * heavy)
    for b in (base, base * r.uniform(1.12, 1.4)):
        ratio = np.array([1, 2.76, 5.4, 8.93, 13.3, 18.6]) * r.uniform(0.97, 1.03, 6)
        out += modes(r, n, b * ratio, 0.9 / (1 + 0.35 * np.arange(6)) * r.uniform(0.6, 1.2, 6), np.array([0.35, 0.8, 1, 0.8, 0.5, 0.3]) * r.uniform(0.5, 1, 6))
    place(out, band(noise(r, 0.03), 2500) * hit(0.03, 0.0003, 0.012), 0, 2.2)
    place(out, band(noise(r, 0.12), 180, 900) * hit(0.12, 0.001, 0.06), 0, 1.6 * heavy)
    out *= 0.5
    for k in range(2): place(out, struck(r, r.uniform(1.25, 2.1) * (1.1 - 0.35 * heavy), r.uniform(0.35, 0.8)), 0.006 * k, 1.5)
    s = r.uniform(0.1, 0.25); scrape = band(noise(r, s), 3000, 9000) * np.hanning(int(s * SR)) * wander(r, s, 90, 0.2, 1)
    place(out, scrape, 0.02, 0.5)
    return finish(room(r, out, 0.9, 0.12), drive=0.8)


def shield(r):
    """A blow on a planked shield: wood knock, low body, rim rattle."""
    n = 0.7; f = r.uniform(120, 180)
    out = modes(r, n, f * np.array([1, 1.72, 2.6, 3.9, 5.7, 8.1]), [0.22, 0.16, 0.12, 0.08, 0.06, 0.04], [1.2, 1, 0.8, 0.6, 0.45, 0.3], 0.02)
    place(out, band(noise(r, 0.05), 600, 5000) * hit(0.05, 0.0005, 0.02), 0, 0.9)
    place(out, modes(r, 0.3, r.uniform(1800, 4200, 5), [0.12] * 5, [0.1] * 5), 0.004)
    return finish(room(r, out, 0.6, 0.1), drive=1.2)


def mail(r, amount=60, length=0.4):
    """Rings of mail shaken together: many tiny bright ticks."""
    out = np.zeros(int((length + 0.1) * SR))
    for _ in range(amount):
        f = r.uniform(3500, 11000); tick = modes(r, 0.05, [f, f * 1.53], [0.025, 0.015], [1, 0.6])
        place(out, tick, length * r.beta(1.4, 3), r.uniform(0.1, 1) ** 2)
    return out


def armor(r):
    """Steel into mail and padding: a dull thud under a burst of rings."""
    out = np.zeros(int(0.7 * SR)); place(out, mail(r, 90, 0.25), 0, 0.5)
    place(out, band(noise(r, 0.25), 60, 420) * hit(0.25, 0.001, 0.12), 0, 3.0)
    place(out, modes(r, 0.4, r.uniform(700, 2600, 5), [0.18] * 5, [0.35] * 5), 0); place(out, struck(r, r.uniform(0.8, 1.2), 0.16), 0, 1.1)
    return finish(room(r, out, 0.6, 0.08), drive=1.0)


def flesh(r):
    """A blow that gets through: heavy, short and wet, with no gore in it."""
    out = np.zeros(int(0.5 * SR)); t = seconds(0.2)
    place(out, np.sin(2 * np.pi * (55 * t + 5 * (1 - np.exp(-t * 30)))) * hit(0.2, 0.001, 0.16), 0, 1.3)
    place(out, band(noise(r, 0.18), 200, 1500) * hit(0.18, 0.002, 0.08), 0, 1.8)
    for _ in range(12): place(out, band(noise(r, 0.012), 700, 3500) * np.hanning(int(0.012 * SR)), r.uniform(0.01, 0.13), r.uniform(0.3, 1.0))
    return finish(out, drive=0.8)


def swing(r, heavy=0.5):
    """Air over a blade: noise in a band that rises and falls with its speed."""
    n = 0.32 + 0.16 * heavy; x = noise(r, n); t = np.linspace(0, 1, len(x)); speed = np.exp(-((t - 0.5) / 0.17) ** 2); out = np.zeros_like(x)
    for k, c in enumerate(np.geomspace(350, 3800 - 1400 * heavy, 7)): out += band(x, c * 0.8, c * 1.25) * np.exp(-((speed - k / 6) / 0.28) ** 2)
    return finish(out * speed, 0.7)


def fall(r):
    """A man in harness going down on wet sand."""
    out = np.zeros(int(1.1 * SR))
    for at, g in ((0, 0.6), (r.uniform(0.12, 0.2), 1), (r.uniform(0.3, 0.42), 0.45)):
        place(out, band(noise(r, 0.3), 45, 300) * hit(0.3, 0.004, 0.18), at, 3 * g); place(out, band(noise(r, 0.2), 500, 2500) * hit(0.2, 0.005, 0.12), at, 0.5 * g); place(out, mail(r, 45, 0.3), at, 0.4 * g)
    return finish(out, drive=0.6)


def bow(r):
    """The string's slap and the limbs' low thump."""
    f = r.uniform(95, 135); out = modes(r, 0.5, f * np.array([1, 2, 3, 4.1, 5.2]), [0.2, 0.14, 0.1, 0.07, 0.05], [1, 0.7, 0.5, 0.3, 0.2], 0.01)
    place(out, band(noise(r, 0.04), 900, 6000) * hit(0.04, 0.0005, 0.018), 0, 0.9); place(out, band(noise(r, 0.25), 1500, 5000) * hit(0.25, 0.01, 0.16), 0.01, 0.15)
    return finish(out, 0.8)


def whistle(r):
    """An arrow going past: fletching hiss that drops in pitch as it passes."""
    n = 0.7; x = noise(r, n); t = np.linspace(-1, 1, len(x)); near = 1 / (1 + (t / 0.12) ** 2); before = 1 / (1 + np.exp(t / 0.05))
    out = (band(x, 2600, 5200) * before + band(x, 1700, 3600) * (1 - before)) * near * (1 + 0.5 * np.sin(2 * np.pi * r.uniform(60, 90) * seconds(n)))
    return finish(out, 0.6)


def stick(r, wood=False):
    """An arrow landing in sand, or in a shield."""
    out = np.zeros(int(0.45 * SR)); place(out, band(noise(r, 0.08), 150, 1800 if wood else 700) * hit(0.08, 0.0008, 0.05), 0, 2)
    f = r.uniform(170, 240); t = seconds(0.4); place(out, np.sin(2 * np.pi * f * t) * np.sin(2 * np.pi * 27 * t) * hit(0.4, 0.002, 0.25), 0.004, 0.7 if wood else 0.2)
    return finish(out, 0.75)


def step(r, ground):
    """One boot on 'sand', 'mud' or 'water'."""
    out = np.zeros(int(0.6 * SR)); heel, toe = 0, r.uniform(0.07, 0.11)
    if ground == 'sand':
        for at, g in ((heel, 1), (toe, 0.7)): place(out, band(noise(r, 0.14), 300, 3800) * hit(0.14, 0.012, 0.1) * wander(r, 0.14, 160, 0.3, 1), at, g)
        place(out, band(noise(r, 0.1), 50, 200) * hit(0.1, 0.003, 0.07), 0, 2.5)
    elif ground == 'mud':
        place(out, band(noise(r, 0.16), 60, 500) * hit(0.16, 0.006, 0.12), 0, 2.4); t = seconds(0.16)      # the pull of the boot coming free
        place(out, np.sin(2 * np.pi * np.cumsum(180 + 520 * (t / 0.16) ** 2) / SR) * np.hanning(len(t)) * wander(r, 0.16, 120, 0, 1), 0.2, 0.7)
        for _ in range(16): place(out, band(noise(r, 0.01), 500, 2600) * np.hanning(int(0.01 * SR)), r.uniform(0.02, 0.36), r.uniform(0.3, 1.2))
    else:
        place(out, band(noise(r, 0.35), 400, 6500) * hit(0.35, 0.02, 0.3) * wander(r, 0.35, 70, 0.3, 1), 0, 1); place(out, band(noise(r, 0.15), 80, 350) * hit(0.15, 0.005, 0.1), 0, 1.8)
        for _ in range(26):      # drops: short sines that rise as each bubble closes
            t = seconds(0.03); f = r.uniform(700, 2600); place(out, np.sin(2 * np.pi * (f * t + f * 6 * t * t)) * hit(0.03, 0.001, 0.025), r.uniform(0.04, 0.5), r.uniform(0.05, 0.4))
    return finish(out, 0.7)


SOUNDS = {'clash': (clash, 8), 'clash_heavy': (lambda r: clash(r, 1.0), 5), 'shield': (shield, 7), 'armor': (armor, 7), 'flesh': (flesh, 6), 'swing': (swing, 6), 'swing_heavy': (lambda r: swing(r, 1.0), 4),
          'fall': (fall, 6), 'mail': (lambda r: finish(mail(r, 40, 0.3), 0.6), 6), 'bow': (bow, 5), 'arrow_by': (whistle, 6), 'arrow_sand': (stick, 5), 'arrow_wood': (lambda r: stick(r, True), 5),
          'step_sand': (lambda r: step(r, 'sand'), 8), 'step_mud': (lambda r: step(r, 'mud'), 8), 'step_water': (lambda r: step(r, 'water'), 8)}
