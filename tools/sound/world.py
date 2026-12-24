"""Sounds made from nothing: layers for the dragons and their fire, wind, shallow water, horns and arrows in the ground."""
import numpy as np
from synth import *

def resonate(x, freqs, widths, gains):
    """Parallel formants."""
    return sum(g * band(x, max(40, f - w / 2), f + w / 2, 1) for f, w, g in zip(freqs, widths, gains))


def buzz(r, pitch, rough=0.0):
    """A throat: pulses at a changing pitch, uneven from one to the next when rough."""
    phase = np.cumsum(pitch) / SR; k = np.floor(phase).astype(int); frac = phase - k; loud = 1 + rough * r.uniform(-1, 1, k[-1] + 2)[k]
    return (np.exp(-frac * 7) - 0.143) * loud


# ---- dragons. Tessarion is small and quick, Silverwing clear and sorrowful, Vermithor very old and deep.
# pitch: of the voice, in Hz; mouth: how small the throat is; long: a roar in seconds; shriek and sub: how much is above and below the voice; wing: seconds to a beat; air: how high its wings and fire sound
DRAGONS = {'tessarion': dict(pitch=132, mouth=1.35, long=1.7, shriek=0.75, sub=0.15, wing=0.5, air=1.45), 'silverwing': dict(pitch=70, mouth=0.8, long=3.1, shriek=0.3, sub=0.5, wing=0.8, air=0.95), 'vermithor': dict(pitch=39, mouth=0.48, long=4.2, shriek=0, sub=1.0, wing=1.05, air=0.7)}


def roar(r, who):
    d = DRAGONS[who]; n = d['long']; t = np.linspace(0, 1, int(n * SR)); arc = np.sin(np.pi * np.clip(t * 1.08, 0, 1) ** 0.55); f0 = d['pitch'] * (0.75 + 0.55 * arc)
    wob = 1 + 0.05 * np.interp(t * n * 18, np.arange(int(n * 18) + 3), r.standard_normal(int(n * 18) + 3)); src = buzz(r, f0 * wob, 0.9) + 0.6 * buzz(r, f0 * 1.51 * wob, 0.9) + 0.35 * r.standard_normal(len(t))
    k = d['mouth']; shut = resonate(src, np.array([330, 700, 1500, 2600]) * k, (120, 200, 400, 700), (1, 0.7, 0.4, 0.3)); wide = resonate(src, np.array([620, 1150, 2300, 3900]) * k, (160, 260, 500, 900), (1, 0.9, 0.7, 0.5)); x = shut * (1 - arc) + wide * arc; x /= np.std(x)
    grit = band(noise(r, n), 250, 4200) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * np.cumsum(f0 * 0.5 * wob) / SR))); x += 0.5 * arc * grit[:len(x)] / np.std(grit)
    x += d['shriek'] * arc ** 2 * np.sin(2 * np.pi * np.cumsum(1150 * k * (0.8 + 0.35 * arc) * wob) / SR + 2.5 * np.sin(2 * np.pi * np.cumsum(f0) / SR))
    x = (x + d['sub'] * np.sin(2 * np.pi * np.cumsum(f0 * 0.75) / SR)) * np.minimum(1, t * n / 0.12) * np.minimum(1, (1 - t) * n / 0.6)
    return finish(room(r, np.tanh(x * 0.8), 2.8, 0.45, 2600), 0.95, fade=0.3)


def flap(r, who):
    """A wing beat: a push of air, then the skin snapping taut."""
    d = DRAGONS[who]; n, a = d['wing'], d['air']; t = np.linspace(0, 1, int(n * SR)); push = np.exp(-((t - 0.32) / 0.15) ** 2); x = 3 * band(noise(r, n), 35, 200 * a) * push + band(noise(r, n), 200 * a, 1100 * a) * push ** 2 * 0.9
    place(x, band(noise(r, 0.09), 250 * a, 2600 * a) * hit(0.09, 0.002, 0.06), n * r.uniform(0.42, 0.5), 0.9); return finish(x, 0.9, drive=0.5)


def breath(r, who, length=8):
    """Dragonfire while it pours: a deep torn roar with a fluttering edge."""
    a = DRAGONS[who]['air']; n = length + 1; low = band(noise(r, n), 35, 300 * a); mid = band(noise(r, n), 300 * a, 1800 * a); top = band(noise(r, n), 2300, 8000); f = wander(r, n, 24 * a, 0.45, 1)
    x = 1.5 * low / np.std(low) * wander(r, n, 9 * a, 0.6, 1) + 0.8 * mid / np.std(mid) * f + 0.27 * a * top / np.std(top) * f ** 2; return finish(loop(np.tanh(x * 0.6), 1), 0.9, fade=0)


def fire_start(r, who):
    a = DRAGONS[who]['air']; n = 1.1; x = band(noise(r, n), 30, 290 * a) * 3 * hit(n, 0.05, 0.9) + band(noise(r, n), 300 * a, 3500) * hit(n, 0.09, 0.7); s = seconds(n); x += 1.2 * np.sin(2 * np.pi * (42 * a * s + 9 * (1 - np.exp(-6 * s)))) * hit(n, 0.02, 0.8); return finish(x, 0.95, drive=0.8)


# ---- weather and water
def wind(r, length=30):
    n = length + 3; x = noise(r, n); g = wander(r, n, 0.45, 0.2, 1); g2 = wander(r, n, 1.6, 0.7, 1); out = 1.2 * band(x, 60, 260) * g + sum(band(x, c * 0.9, c * 1.12) * np.exp(-((g * g2 - w) / 0.22) ** 2) * 0.9 for c, w in ((330, 0.3), (480, 0.5), (680, 0.7), (950, 0.9))); return finish(loop(out, 3), 0.6, fade=0)


def wading(r, length=14):
    """Shallow water moving round legs."""
    n = length + 1; x = 0.05 * band(noise(r, n), 300, 2500) * wander(r, n, 2, 0.3, 1)
    for _ in range(int(16 * n)): d = r.uniform(0.02, 0.07); t = seconds(d); f = r.uniform(300, 1300); place(x, np.sin(2 * np.pi * (f * t + f * r.uniform(1, 5) * t * t)) * hit(d, 0.004, d), r.uniform(0, n - 0.2), r.uniform(0.02, 0.22))
    return finish(loop(x, 1), 0.5, fade=0)


def stick(r):
    """An arrow landing in soft ground."""
    out = np.zeros(int(0.45 * SR)); place(out, band(noise(r, 0.08), 150, 700) * hit(0.08, 0.0008, 0.05), 0, 2)
    f = r.uniform(170, 240); t = seconds(0.4); place(out, np.sin(2 * np.pi * f * t) * np.sin(2 * np.pi * 27 * t) * hit(0.4, 0.002, 0.25), 0.004, 0.2)
    return finish(out, 0.75)


HORNS = {'blacks': (146.8, 1.0, 0, [(1.0, 0.75), (1.5, 1.9)]), 'greens': (116.5, 0.75, 0, [(1.0, 1.9)]), 'dustin': (73.4, 0.55, 0.35, [(1.0, 0.32), (1.0, 0.32), (1.5, 0.9), (1.335, 2.3)])}


def horn(r, who):
    """War horns, all in the key of the score. The blacks blow a rising call and the greens one flat blast; Lord Dustin's is an old northern warhorn, an octave down and torn at the edges."""
    base, dull, rough, notes = HORNS[who]; out = np.zeros(int(5.2 * SR)); at = 0
    for k, d in notes:
        for v in range(3):
            t = seconds(d); f = base * k * (1 + 0.004 * (v - 1)) * (1 - 0.06 * np.exp(-t * 18)) * (1 + 0.004 * np.sin(2 * np.pi * 5 * t)); ph = 2 * np.pi * np.cumsum(f) / SR; swell = np.minimum(1, t / min(0.14, d / 3)) * np.minimum(1, (d - t) / 0.12) * (0.75 + 0.25 * t / d); lip = 1 + rough * band(noise(r, d + 0.01), 20, 70)[:len(t)] / 0.05 * 0.05
            place(out, sum(np.sin(h * ph + v) * swell ** (1 + 0.22 * h) / h ** dull for h in range(1, 15)) * lip, at + 0.012 * v)
        at += d - 0.03
    return finish(room(r, np.tanh(out * 0.5), 3.0, 0.5, 3000), 0.85, fade=0.2)
