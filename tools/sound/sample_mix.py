"""A 100 second listen to the siege of Tumbleton: the muster by the river, the charge, the ladders and the ram, Ashwing, then Cindermaw turning on the town. python3 tools/sound/sample_mix.py out.wav"""
import glob, os, sys
import numpy as np, soundfile as sf
from build import OUT
from synth import SR, band, rng

LEN = 100; mix = {k: np.zeros((LEN * SR, 2)) for k in ('world', 'music')}; r = rng(2026)
_cache = {}


def get(name):
    if name not in _cache:
        x = sf.read(glob.glob(os.path.join(OUT, name + '.*'))[0])[0]; _cache[name] = x if x.ndim == 2 else np.stack([x, x], 1)
    return _cache[name]


def curve(points, n=LEN * SR): t = np.arange(n) / SR; return np.interp(t, *zip(*points))[:, None]


def bed(name, points, bus='world', pan=0.0, start=0):
    x = get(name); n = LEN * SR; y = x[(np.arange(n) + int(start * SR)) % len(x)]; mix[bus] += y * curve(points) * gains(pan)


def gains(p): return np.array([np.cos((p + 1) * np.pi / 4), np.sin((p + 1) * np.pi / 4)]) * 1.414


def one(kind, at, loud, pan=0.0, far=0.0, count=None):
    """`far` in metres: quieter, duller and later, at the speed of sound."""
    names = sorted(glob.glob(os.path.join(OUT, kind + '_[0-9]*.*'))); x = get(os.path.splitext(os.path.basename(names[r.integers(len(names))]))[0] if names else kind) * loud
    if far > 15: x = band(x.T, None, max(700, 14000 / (1 + far / 45)), 1).T * 12 / (12 + far)
    i = int((at + far / 343) * SR); m = min(len(x), LEN * SR - i)
    if m > 0: mix['world'][i:i + m] += x[:m] * gains(pan)


def scene():
    # (time, loudness): the armies close at 22, the ladders go up at 38, Ashwing comes at 50, the gate falls at 60, Cindermaw turns at 63
    bed('wind', [(0, 0.4), (20, 0.3), (28, 0.1), (100, 0.15)]); bed('meadow', [(0, 0.9), (14, 0.7), (22, 0), (100, 0)]); bed('river', [(0, 0.5), (18, 0.35), (28, 0.08), (100, 0.1)], pan=0.5); bed('ford', [(0, 0.2), (20, 0.1), (28, 0), (100, 0)], pan=0.7)
    for k in range(4): one('bell', 2 + 3.4 * k, 6, -0.6, 200)
    for k in range(22): one('drum', 8 + 0.5 * k, 0.5 if k % 4 else 0.75, 0.25, 12)
    bed('march', [(0, 0), (7, 0), (16, 0.55), (20, 0.7), (24, 0.2), (27, 0), (100, 0)], pan=-0.15); bed('crowd_far', [(0, 0.02), (10, 0.05), (18, 0.16), (24, 0.5), (32, 0.4), (62, 0.35), (70, 0.5), (90, 0.4), (100, 0.05)])
    for i, p in ((1, -0.6), (2, 0.6), (3, 0.0)): bed(f'fight_near_{i}', [(0, 0), (24, 0), (28, 0.75), (48, 0.6), (53, 0.35), (62, 0.35), (68, 0.2), (86, 0.15), (92, 0), (100, 0)], pan=p, start=i * 5)
    one('horn_greens', 9, 4.5, 0.5, 260); one('horn_blacks', 13.5, 0.7, -0.3); one('horn_blacks', 20.2, 0.5, -0.2)
    for k in range(26): one('shout', 21.4 + r.exponential(1.4), r.uniform(0.15, 0.5), r.uniform(-1, 1), r.uniform(0, 60))
    for k in range(34): one('bow', 16.2 + abs(r.normal(0, 0.16)), r.uniform(0.15, 0.4), r.uniform(0.2, 0.9), r.uniform(30, 90))      # the Hightower archers
    for k in range(14): one('arrow_by', 18.6 + r.uniform(0, 1.1), r.uniform(0.3, 0.8), r.uniform(-1, 1)); one(('arrow_ground', 'arrow_wood')[k % 3 == 0], 18.8 + r.uniform(0, 1.3), r.uniform(0.4, 0.9), r.uniform(-1, 1), r.uniform(0, 14))
    t = 20.0
    while t < 26.4: one('step_grass' if t < 24 else 'step_mud', t, 0.7, 0.12 * (-1) ** int(t * 4)); one('mail', t, 0.16); t += 0.31      # your own run
    for at, what, g in ((26.6, 'swing', .5), (26.85, 'shield', 1), (27.9, 'swing', .5), (28.15, 'clash', .8), (28.9, 'clash', .6), (29.8, 'swing_heavy', .6), (30.1, 'armor', 1), (30.6, 'fall', .8), (32, 'clash_heavy', .9), (33.2, 'swing', .5), (33.45, 'flesh', .9), (34, 'fall', .8), (35.4, 'shield', 1), (35.9, 'shield', .8), (36.8, 'clash_heavy', .8),
                        (43.6, 'swing', .5), (43.85, 'shield', 1), (45, 'clash', .7), (45.6, 'swing_heavy', .6), (45.9, 'flesh', 1), (46.4, 'fall', .8), (47.6, 'clash_heavy', .9), (59.5, 'clash', .6), (60.6, 'shield', .8)): one(what, at, g * 0.8, r.uniform(-0.3, 0.3)); one('cry' if what == 'flesh' else 'grunt', at + 0.08, 0.4 if what in ('flesh', 'swing_heavy', 'armor') else 0, r.uniform(-0.4, 0.4), 3)
    one('horn_wolves', 36.4, 1.3, -0.5, 14); one('ladder_up', 38.6, 1.1, -0.5, 8); one('ladder_up', 41.3, 0.9, 0.6, 14); one('ladder_down', 44.4, 1.1, 0.5, 10)      # the Winter Wolves go for the wall
    for k in range(6): one('ram', 42 + 3.2 * k, 1.0, 0.15, 14)
    for k in range(14): one('rung', 40 + 0.42 * k, 0.6, -0.3, 3)
    for k in range(3): one('stones', 43 + 4.1 * k, 0.7, r.uniform(-0.6, 0.6), 8)
    for k in range(16): one('shout', 42 + r.exponential(0.8), r.uniform(0.3, 0.7), r.uniform(-1, 0.1), r.uniform(5, 40))
    one('roar_ashwing', 49.4, 2.2, 0.8, 120)      # Ashwing: small, quick, low overhead
    for k in range(13): at = 51 + k * 0.5; p = (at - 54) / 3; one('flap_ashwing', at, 0.8 / (0.55 + 1.6 * abs(p)), float(np.clip(-p, -0.9, 0.9)), abs(p) * 60)
    one('firestart_ashwing', 53.2, 1.0, 0.3); bed('breath_ashwing', [(0, 0), (53.3, 0), (53.6, 0.75), (55.6, 0.6), (56.2, 0), (100, 0)], pan=-0.1); one('roar_ashwing', 57, 1.0, -0.6, 30); bed('burning', [(0, 0), (54, 0), (55.5, 0.7), (72, 0.4), (100, 0.2)], pan=-0.3)
    one('roar_cindermaw', 62.5, 3.2, -0.5, 90); one('collapse', 60.4, 1.2, 0.1, 14); one('ram', 60.3, 1.2, 0.1, 14)      # the gate falls, and the betrayal
    for k in range(9): at = 64 + k * 1.08; p = (at - 68.3) / 4.3; one('flap_cindermaw', at, 1.0 / (0.55 + 1.6 * abs(p)), float(np.clip(p, -0.9, 0.9)), abs(p) * 70)
    one('firestart_cindermaw', 69.4, 1.1, -0.3); bed('breath_cindermaw', [(0, 0), (69.5, 0), (69.9, 0.8), (73, 0.7), (74, 0), (100, 0)], pan=-0.3); one('dragon_land', 84.6, 1.5, 0.3, 14)
    bed('town_fire', [(0, 0), (70, 0), (78, 0.5), (86, 0.7), (100, 0.5)], pan=-0.25); bed('bells', [(0, 0), (67, 0), (69, 0.3), (86, 0.28), (90, 0), (100, 0)], pan=-0.5)
    for at, p in ((77.6, -0.5), (82, 0.1), (89.6, -0.3)): one('collapse', at, 1.3, p, 25)
    for k in range(16): one(('cry', 'shout')[k % 2], 70 + r.exponential(2.5), r.uniform(0.2, 0.5), r.uniform(-0.8, 0.8), r.uniform(5, 40))
    one('dragon_step', 86.2, 1.2, 0.3, 12); one('dragon_step', 87.2, 1.2, 0.25, 12); one('dragon_bite', 88.2, 1.2, 0.2, 10); one('roar_cindermaw', 89.2, 1.1, 0.2, 20); one('horn_blacks', 94, 1.4, -0.4, 100)
    bed('music_calm', [(0, 0), (4, 0.75), (20, 0.7), (26, 0.35), (86, 0.35), (93, 0.7), (100, 0)], 'music'); bed('music_battle', [(0, 0), (15, 0), (22, 0.8), (84, 0.8), (92, 0), (100, 0)], 'music'); bed('music_peak', [(0, 0), (37, 0), (42, 0.8), (57, 0.6), (66, 0.85), (82, 0.85), (90, 0), (100, 0)], 'music')


if __name__ == '__main__':
    scene(); out = mix['world'] * 0.54 + mix['music'] * 0.72; env = np.abs(out).max(1); block = 480; peak = np.maximum.reduceat(env, np.arange(0, len(env), block)); peak = np.maximum.reduce([np.roll(peak, k) for k in range(-3, 4)])      # a look-ahead limiter
    g = np.minimum(1, 0.8 / np.maximum(peak, 1e-6)); hold = g.copy()
    for i in range(1, len(g)): hold[i] = min(g[i], hold[i - 1] + (1 - hold[i - 1]) * 0.05)
    g = np.interp(np.arange(len(out)), np.arange(len(g)) * block, hold)[:, None]; out = out * g; out[-SR * 3:] *= np.linspace(1, 0, SR * 3)[:, None]
    for k, v in mix.items(): print(k, 'rms by 6 s:', *[f'{20 * np.log10(np.std(v[i * SR:(i + 6) * SR]) + 1e-9):.0f}' for i in range(0, LEN, 6)])
    print('limited by up to', round(-20 * np.log10(hold.min()), 1), 'dB'); sf.write(sys.argv[1], out, SR)
