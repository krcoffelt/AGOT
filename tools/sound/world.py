"""Voices, the crowd, dragons, fire, sea and wind."""
import numpy as np
from scipy.signal import resample_poly
from synth import *

VOWELS = {'a': (760, 1220, 2550, 3500), 'e': (560, 1750, 2500, 3500), 'o': (500, 900, 2450, 3300), 'u': (340, 760, 2250, 3200)}


def resonate(x, freqs, widths, gains):
    """Parallel formants."""
    return sum(g * band(x, max(40, f - w / 2), f + w / 2, 1) for f, w, g in zip(freqs, widths, gains))


def buzz(r, pitch, rough=0.0):
    """A throat: pulses at a changing pitch, uneven from one to the next when rough."""
    phase = np.cumsum(pitch) / SR; k = np.floor(phase).astype(int); frac = phase - k; loud = 1 + rough * r.uniform(-1, 1, k[-1] + 2)[k]
    return (np.exp(-frac * 7) - 0.143) * loud


def shout(r, length=None, pitch=None, rise=1.0):
    """One man yelling: a strained throat through an open mouth that moves between two vowels."""
    n = length or r.uniform(0.45, 1.3); t = np.linspace(0, 1, int(n * SR)); f0 = pitch or r.uniform(170, 330)
    curve = f0 * (0.82 + 0.3 * np.sin(np.pi * np.clip(t * 1.15, 0, 1)) ** 0.7 * rise) * (1 + 0.02 * np.interp(t * n * 25, np.arange(int(n * 25) + 3), r.standard_normal(int(n * 25) + 3)))
    src = buzz(r, curve, r.uniform(0.25, 0.7)) + r.uniform(0.1, 0.3) * r.standard_normal(len(t)); size = r.uniform(0.92, 1.12); a, b = r.choice(list('aaeeoa'), 2)
    one, two = (resonate(src, np.array(VOWELS[v]) * size, (130, 160, 260, 400), (1, 0.8, 0.5, 0.35)) for v in (a, b)); out = one * (1 - t) + two * t
    env = np.minimum(1, t * n / 0.05) * np.minimum(1, (1 - t) * n / 0.16)
    return finish(np.tanh(out * env / np.std(out) * 0.8), 0.8)


def many(r, bank, length, per_second, far, spread=1.0):
    """A crowd made of single shouts. `far` 0 is among them, 1 is across the strand: quieter highs and more tail."""
    out = np.zeros(int((length + 2) * SR)); shifts = [(1, 1), (15, 16), (16, 15), (9, 10), (10, 9), (7, 8)]
    pool = [resample_poly(x, *shifts[i % 6]) for i, x in enumerate(bank * 3)]
    for _ in range(int(per_second * length)): place(out, pool[r.integers(len(pool))], r.uniform(0, length), r.uniform(0.15, 1) ** (1 + spread))
    if far: out = band(out, 90, 5200 * (1 - far) + 900 * far, 1); out = room(r, out, 1.6, 0.25 + 0.6 * far)
    return out[int(0.7 * SR):int((length + 0.7) * SR)]


def crowd_far(r, bank, length=24):
    """The roar: thousands of throats, with a low rumble of feet and shields under it."""
    x = many(r, bank, length + 2, 170, 0.75); x /= np.std(x); low = band(noise(r, length + 2), 45, 170); low *= wander(r, length + 2, 1.3, 0.5, 1) / np.std(low)
    y = x * wander(r, length + 2, 0.5, 0.75, 1) + 0.5 * low[:len(x)]
    return finish(loop(y, 2), 0.8, fade=0)


def fight_near(r, bank, metal, length=20):
    """A press of men at 20 to 60 metres: separate voices, blows and shields."""
    x = many(r, bank, length + 2, 9, 0.25, 1.6); x /= np.std(x); m = np.zeros(len(x) + 3 * SR)
    for _ in range(int(7 * (length + 2))): place(m, metal[r.integers(len(metal))], r.uniform(0, length + 1.5), r.uniform(0.1, 1) ** 2)
    m = band(m[:len(x)], 100, 6500, 1); return finish(loop(x + 0.9 * m / np.std(m), 2), 0.8, fade=0)


def march(r, steps, length=16):
    """A company on the move over wet sand, not quite in step, with harness moving on them."""
    out = np.zeros(int((length + 1) * SR)); men = [(r.uniform(0, 0.55), r.uniform(0.52, 0.58), r.uniform(0.2, 1)) for _ in range(45)]
    for off, beat, g in men:
        for k in range(int((length + 0.5) / beat)): place(out, steps[r.integers(len(steps))], off + k * beat + r.normal(0, 0.02) + 0.03, g)
    return finish(loop(band(out, 50, 7000, 1), 1), 0.7, fade=0)


# ---- dragons. Side 0 is Kittiwake, slender and shrill; side 1 is Old Furrow, broad and low.
def roar(r, old, length=None):
    n = length or (3.4 if old else 2.5); t = np.linspace(0, 1, int(n * SR)); arc = np.sin(np.pi * np.clip(t * 1.08, 0, 1) ** 0.55); f0 = (46 if old else 88) * (0.75 + 0.55 * arc)
    wob = 1 + 0.05 * np.interp(t * n * 18, np.arange(int(n * 18) + 3), r.standard_normal(int(n * 18) + 3)); src = buzz(r, f0 * wob, 0.9) + 0.6 * buzz(r, f0 * 1.51 * wob, 0.9) + 0.35 * r.standard_normal(len(t))
    k = 0.55 if old else 0.95; shut = resonate(src, np.array([330, 700, 1500, 2600]) * k, (120, 200, 400, 700), (1, 0.7, 0.4, 0.3)); wide = resonate(src, np.array([620, 1150, 2300, 3900]) * k, (160, 260, 500, 900), (1, 0.9, 0.7, 0.5)); x = shut * (1 - arc) + wide * arc; x /= np.std(x)
    grit = band(noise(r, n), 250, 4200) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * np.cumsum(f0 * 0.5 * wob) / SR))) ; x += 0.5 * arc * grit[:len(x)] / np.std(grit)
    if not old: x += 0.5 * arc ** 2 * np.sin(2 * np.pi * np.cumsum(1250 * (0.8 + 0.35 * arc) * wob) / SR + 2.5 * np.sin(2 * np.pi * np.cumsum(f0) / SR))      # the shriek on top
    sub = np.sin(2 * np.pi * np.cumsum(f0 * 0.75) / SR); x = (x + (0.9 if old else 0.35) * sub) * np.minimum(1, t * n / 0.12) * np.minimum(1, (1 - t) * n / 0.6)
    return finish(room(r, np.tanh(x * 0.8), 2.8, 0.45, 2600), 0.95, fade=0.3)


def flap(r, old):
    """A wing beat: a push of air, then the skin snapping taut."""
    n = 0.95 if old else 0.7; t = np.linspace(0, 1, int(n * SR)); push = np.exp(-((t - 0.32) / 0.15) ** 2); x = 3 * band(noise(r, n), 35, 160 if old else 220) * push + band(noise(r, n), 200, 1100) * push ** 2 * 0.9
    place(x, band(noise(r, 0.09), 250, 2600) * hit(0.09, 0.002, 0.06), n * r.uniform(0.42, 0.5), 0.9); return finish(x, 0.9, drive=0.5)


def breath(r, old, length=8):
    """Dragonfire while it pours: a deep torn roar with a fluttering edge."""
    n = length + 1; low = band(noise(r, n), 35, 240 if old else 340); mid = band(noise(r, n), 300, 1700); top = band(noise(r, n), 2200, 8000); f = wander(r, n, 24, 0.45, 1)
    x = 1.5 * low / np.std(low) * wander(r, n, 9, 0.6, 1) + 0.8 * mid / np.std(mid) * f + (0.18 if old else 0.3) * top / np.std(top) * f ** 2; return finish(loop(np.tanh(x * 0.6), 1), 0.9, fade=0)


def fire_start(r, old):
    n = 1.1; t = np.linspace(0, 1, int(n * SR)); x = band(noise(r, n), 30, 260) * 3 * hit(n, 0.05, 0.9) + band(noise(r, n), 300, 3500) * hit(n, 0.09, 0.7); s = seconds(n); x += 1.2 * np.sin(2 * np.pi * (38 * s + 9 * (1 - np.exp(-6 * s)))) * hit(n, 0.02, 0.8); return finish(x, 0.95, drive=0.8)


def burning(r, length=12):
    """Ground left alight: a soft bed and crackles."""
    n = length + 1; x = band(noise(r, n), 60, 500); x *= 0.25 * wander(r, n, 5, 0.5, 1) / np.std(x)
    for _ in range(int(26 * n)):
        d = r.uniform(0.002, 0.012); c = band(noise(r, d + 0.004), r.uniform(700, 3000)) * hit(d + 0.004, 0.0003, d); place(x, c, r.uniform(0, n - 0.1), r.pareto(2.2) * 0.35 + 0.05)
    return finish(loop(np.tanh(x), 1), 0.7, fade=0)


# ---- weather and sea
def wind(r, length=30):
    n = length + 3; x = noise(r, n); g = wander(r, n, 0.45, 0.2, 1); g2 = wander(r, n, 1.6, 0.7, 1); out = 1.2 * band(x, 60, 260) * g + sum(band(x, c * 0.9, c * 1.12) * np.exp(-((g * g2 - w) / 0.22) ** 2) * 0.9 for c, w in ((330, 0.3), (480, 0.5), (680, 0.7), (950, 0.9))); return finish(loop(out, 3), 0.6, fade=0)


def surf(r, length=36):
    """Long, low waves on a flat shore: each one gathers, breaks and drains away."""
    n = length + 4; out = 0.10 * band(noise(r, n), 60, 700); at = 0.0
    while at < n:
        d = r.uniform(5.5, 8.5); t = np.linspace(0, 1, int(d * SR)); x = noise(r, d)[:len(t)]; out_wave = band(x, 70, 500) * np.exp(-((t - 0.38) / 0.12) ** 2) * 1.6 + band(x, 400, 3800) * np.where(t < 0.4, np.exp(-((t - 0.4) / 0.09) ** 2), np.exp(-(t - 0.4) / 0.16)) * 0.8 + band(x, 3500, 9000) * np.where(t < 0.45, 0, np.exp(-(t - 0.45) / 0.2)) * np.minimum(1, np.maximum(0, t - 0.45) * 12) * 0.3; place(out, out_wave, at, r.uniform(0.5, 1)); at += r.uniform(3.2, 6)
    return finish(loop(out, 4), 0.7, fade=0)


def lapping(r, length=14):
    """Shallow water moving round legs and wrecks."""
    n = length + 1; x = 0.05 * band(noise(r, n), 300, 2500) * wander(r, n, 2, 0.3, 1)
    for _ in range(int(16 * n)): d = r.uniform(0.02, 0.07); t = seconds(d); f = r.uniform(300, 1300); place(x, np.sin(2 * np.pi * (f * t + f * r.uniform(1, 5) * t * t)) * hit(d, 0.004, d), r.uniform(0, n - 0.2), r.uniform(0.02, 0.22))
    return finish(loop(x, 1), 0.5, fade=0)


def horn(r, old, notes=None):
    """War horns: the Wardens blow a rising call on a long sea horn, the Levy one flat cow-horn blast."""
    notes = notes or ([(1.0, 1.9), (1.2, 0)] if old else [(1.0, 0.75), (1.5, 1.9)]); base = 116.5 if old else 146.8; out = np.zeros(int(4.2 * SR)); at = 0
    for k, d in notes:
        if not d: continue
        for v in range(3):
            t = seconds(d); f = base * k * (1 + 0.004 * (v - 1)) * (1 - 0.06 * np.exp(-t * 18)) * (1 + 0.004 * np.sin(2 * np.pi * 5 * t)); ph = 2 * np.pi * np.cumsum(f) / SR; swell = np.minimum(1, t / 0.14) * np.minimum(1, (d - t) / 0.12) * (0.75 + 0.25 * t / d)
            place(out, sum(np.sin(h * ph + v) * swell ** (1 + 0.22 * h) / h ** (0.75 if old else 1.0) for h in range(1, 15)), at + 0.012 * v)
        at += d - 0.03
    return finish(room(r, np.tanh(out * 0.5), 3.0, 0.5, 3000), 0.85, fade=0.2)
