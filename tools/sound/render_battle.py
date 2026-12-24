"""Plays back what the game would sound like, from a run of the battle without Unreal:
    unreal/Strand/Tests/sound_test 90 cues.txt     python3 tools/sound/render_battle.py cues.txt out.wav [first second] [last second]
"""
import bisect, sys
from collections import defaultdict
import numpy as np, soundfile as sf
from sample_mix import gains, get
from synth import SR, band, rng

lines = [l.split() for l in open(sys.argv[1])]; T0, T1 = (float(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((3, 0.0), (4, 1e9))); T1 = min(T1, max(float(l[1]) for l in lines)); N = int((T1 - T0) * SR); out = np.zeros((N, 2)); r = rng(1)
ears = [tuple(map(float, l[1:])) for l in lines if l[0] == 'E']; when = [e[0] for e in ears]


def heard(t, p, inner, fall):
    """Loudness, pan and distance, as the game's attenuation has them."""
    _, x, y, z, yaw = ears[min(len(ears) - 1, bisect.bisect(when, t))]; d = np.array(p) - (x, y, z); m = np.sqrt(d @ d); f = np.clip((m - inner) / max(fall, 1e-6), 0, 1); right = (-d[0] * np.cos(yaw) + d[2] * np.sin(yaw)) / max(m, 1e-3)
    return (0.0 if f >= 1 else 10 ** (-50 * f / 20)), right * min(1, m / inner), f


for l in lines:
    if l[0] != 'C': continue
    t, name, count, x, y, z, loud, pitch, delay, mine, inner, fall = float(l[1]), l[2], int(l[3]), *map(float, l[4:13]); at = t + delay - T0
    if not 0 <= at < T1 - T0: continue
    g, pan, f = (1, 0, 0) if mine else heard(t, (x, y, z), inner, fall)
    if g * loud < 0.004: continue
    s = get(f'{name}_{r.integers(count) + 1}' if count else name); s = s[(np.arange(int(len(s) / pitch) - 1) * pitch).astype(int)] * loud * g
    if f > 0.05: s = band(s.T, None, 20000 * (1400 / 20000) ** f, 1).T
    i = int(at * SR); m = min(len(s), N - i); out[i:i + m] += s[:m] * gains(pan)
beds = defaultdict(list)
for l in lines:
    if l[0] == 'B': beds[l[2], l[3]].append((float(l[1]), float(l[4]), *map(float, l[5:10])))
for (k, name), rows in beds.items():
    if max(q[1] for q in rows) < 0.005: continue
    placed = lines and rows[0][6] > 0; g = []
    for q in rows: a, p, _ = heard(q[0], q[2:5], q[5], q[6]) if placed else (1, 0, 0); g.append(gains(p) * a * q[1])
    t = np.arange(N) / SR + T0; g = np.array(g); times = [q[0] for q in rows]; s = get(name); s = s[(np.arange(N) + int(T0 * SR)) % len(s)]; out += s * np.stack([np.interp(t, times, g[:, c]) for c in (0, 1)], 1) * (0.8 if name.startswith('music') else 1)
    print(f'{name:14s} {k:>2s} {20 * np.log10(np.std(s) * np.sqrt((g ** 2).mean()) + 1e-9):6.1f} dB')
print('whole', round(20 * np.log10(np.std(out)), 1), 'dB, peak', round(float(np.abs(out).max()), 2)); sf.write(sys.argv[2], np.tanh(out * 0.6), SR)
