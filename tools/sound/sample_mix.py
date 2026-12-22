"""An 84 second listen: dawn, the horns, the charge, the press of men, a dragon's pass. python3 tools/sound/sample_mix.py out.wav"""
import glob, os, sys
import numpy as np, soundfile as sf
from build import OUT
from synth import SR, band, rng

LEN = 84; mix = {k: np.zeros((LEN * SR, 2)) for k in ('world', 'music')}; r = rng(2026)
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
    bed('wind', [(0, 0.55), (20, 0.4), (30, 0.12), (74, 0.12), (84, 0.5)]); bed('surf', [(0, 0.75), (18, 0.45), (30, 0.1), (72, 0.1), (84, 0.6)], pan=0.35); bed('lapping', [(0, 0.35), (20, 0.15), (28, 0), (84, 0)], pan=-0.3)
    bed('march', [(0, 0), (9, 0), (19, 0.55), (22, 0.7), (25, 0.2), (28, 0), (84, 0)], pan=-0.15); bed('crowd_far', [(0, 0.02), (10, 0.05), (20, 0.16), (25, 0.5), (32, 0.4), (54, 0.4), (60, 0.55), (74, 0.3), (84, 0.05)])
    for i, p in ((1, -0.6), (2, 0.6), (3, 0.0)): bed(f'fight_near_{i}', [(0, 0), (26, 0), (30, 0.75), (52, 0.65), (57, 0.35), (70, 0.4), (80, 0), (84, 0)], pan=p, start=i * 5)
    one('horn_wardens', 8, 0.5, -0.3); one('horn_wardens', 9.2, 1.2, -0.7, 180); one('horn_levy', 13, 4.5, 0.5, 260); one('horn_wardens', 21.2, 0.5, -0.2)
    for k in range(26): one('shout', 22.4 + r.exponential(1.4), r.uniform(0.15, 0.5), r.uniform(-1, 1), r.uniform(0, 60))      # the charge
    for k in range(34): one('bow', 17.6 + abs(r.normal(0, 0.16)), r.uniform(0.15, 0.4), r.uniform(-0.9, -0.2), r.uniform(5, 50))      # a volley out, and one back
    for k in range(12): one('arrow_by', 20 + r.uniform(0, 1.1), r.uniform(0.3, 0.8), r.uniform(-1, 1)); one(('arrow_sand', 'arrow_wood')[k % 3 == 0], 20.2 + r.uniform(0, 1.3), r.uniform(0.4, 0.9), r.uniform(-1, 1), r.uniform(0, 14))
    t = 23.0
    while t < 28.6: one('step_mud' if t < 26 else 'step_water', t, 0.7, 0.12 * (-1) ** int(t * 4)); one('mail', t, 0.16); t += 0.31      # your own run
    for at, what, g in ((29, 'swing', .5), (29.25, 'shield', 1), (30.3, 'swing', .5), (30.55, 'clash', .8), (31.2, 'clash', .6), (32, 'swing_heavy', .6), (32.3, 'armor', 1), (32.8, 'fall', .8), (34.1, 'clash_heavy', .9), (34.8, 'swing', .5), (35.05, 'flesh', .9), (35.6, 'fall', .8), (37, 'shield', 1), (37.5, 'shield', .8), (38.1, 'swing_heavy', .6), (38.4, 'clash_heavy', .9),
                        (40, 'clash', .7), (40.5, 'clash', .7), (41.1, 'armor', 1), (41.7, 'fall', .8), (43.6, 'swing', .5), (43.85, 'shield', 1), (45, 'clash', .7), (45.6, 'swing_heavy', .6), (45.9, 'flesh', 1), (46.4, 'fall', .8), (66, 'clash', .6), (67.2, 'shield', .8), (68.5, 'clash_heavy', .8)): one(what, at, g * 0.8, r.uniform(-0.3, 0.3)); one('cry' if what == 'flesh' else 'grunt', at + 0.08, 0.4 if what in ('flesh', 'swing_heavy', 'armor') else 0, r.uniform(-0.4, 0.4), 3)
    one('roar_rust', 49, 3.0, -0.8, 240)      # Old Furrow comes in from the left and burns past
    for k in range(12): at = 51 + k * 0.82; p = (at - 55.4) / 4.4; one('flap_rust', at, 1.0 / (0.55 + 1.6 * abs(p)) * 0.7, float(np.clip(p, -0.9, 0.9)), abs(p) * 70)
    one('firestart_rust', 54.6, 1.0, -0.4); bed('breath_rust', [(0, 0), (54.7, 0), (55.1, 0.75), (57.6, 0.6), (58.4, 0), (84, 0)], pan=0.1); bed('burning', [(0, 0), (55.5, 0), (57, 0.8), (72, 0.5), (84, 0.25)], pan=0.3); one('roar_rust', 58.8, 0.85, 0.6, 20); one('roar_pale', 63.2, 2.6, -0.6, 200)
    for k in range(14): one(('cry', 'shout')[k % 2], 55.4 + r.exponential(1.0), r.uniform(0.2, 0.5), r.uniform(-0.8, 0.8), r.uniform(5, 40))
    one('horn_wardens', 72.5, 2.2, -0.4, 150)
    bed('music_calm', [(0, 0), (4, 0.75), (22, 0.7), (28, 0.35), (70, 0.35), (78, 0.7), (84, 0)], 'music'); bed('music_battle', [(0, 0), (17, 0), (24, 0.8), (70, 0.8), (77, 0), (84, 0)], 'music'); bed('music_peak', [(0, 0), (44, 0), (50, 0.85), (68, 0.85), (75, 0), (84, 0)], 'music')


if __name__ == '__main__':
    scene(); out = mix['world'] * 0.54 + mix['music'] * 0.72; env = np.abs(out).max(1); block = 480; peak = np.maximum.reduceat(env, np.arange(0, len(env), block)); peak = np.maximum.reduce([np.roll(peak, k) for k in range(-3, 4)])      # a look-ahead limiter
    g = np.minimum(1, 0.8 / np.maximum(peak, 1e-6)); hold = g.copy()
    for i in range(1, len(g)): hold[i] = min(g[i], hold[i - 1] + (1 - hold[i - 1]) * 0.05)
    g = np.interp(np.arange(len(out)), np.arange(len(g)) * block, hold)[:, None]; out = out * g; out[-SR * 3:] *= np.linspace(1, 0, SR * 3)[:, None]
    for k, v in mix.items(): print(k, 'rms by 6 s:', *[f'{20 * np.log10(np.std(v[i * SR:(i + 6) * SR]) + 1e-9):.0f}' for i in range(0, LEN, 6)])
    print('limited by up to', round(-20 * np.log10(hold.min()), 1), 'dB'); sf.write(sys.argv[1], out, SR)
