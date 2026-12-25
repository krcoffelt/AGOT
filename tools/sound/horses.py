"""Hooves, snorts, neighs, saddle leather and the rider's whistle. The voices are real horses: CC0 clips from Freesound, listed in recordings.csv.

    python3 fetch.py /tmp/fsd/clips && python3 horses.py
"""
import numpy as np
from recorded import CLIPS, Pool, cuts, speed, tight
from synth import *

CLICK = Pool('345656', 250, longest=.12); CLOMP = Pool('343165', 60, longest=.45); BLOW = Pool('397236 400702', 90); LEATHER = Pool('97167', 500, longest=1.7)
NEIGH = (('149024', 1.2, 2.2, 1.), ('347036', 1.8, 2.6, 1.), ('385947', 2., 2.6, .96), ('398091', 1.5, 2.4, 1.), ('149024', 1.2, 2.2, .86))      # clip, shortest and longest whinny in it, and how fast to play it


def hoof(r):
    """Half a ton through one hoof into packed earth: a push of air, the dull body of the ground, and grit."""
    out = np.zeros(int(.42 * SR)); f = r.uniform(58, 82); t = seconds(.3); place(out, np.sin(2 * np.pi * (f * t + 26 * (1 - np.exp(-t * 32)) / 32 * 2)) * hit(.3, .002, .085)[:len(t)], 0, 1.5)
    place(out, band(noise(r, .16), 90, 420) * hit(.16, .0015, .05), 0, 2.4); place(out, tight(CLOMP.pick(r, .72, .92), .2), .002, .55); place(out, tight(CLICK.pick(r, .7, .95), .08), .001, r.uniform(.08, .22))
    for _ in range(9): place(out, band(noise(r, .012), 900, 5000) * hit(.012, .0004, .006), r.uniform(.01, .16), r.uniform(.05, .22))
    return finish(out, .9, drive=.8, fade=.03)


def snort(r): return finish(room(r, tight(BLOW.pick(r, .86, 1.05), .9, .1), .4, .05), .85)


def neigh(k):
    def make(r): i, a, b, s = NEIGH[k]; x = max((c for c in cuts(i, 260) if a <= len(c) / SR), key=lambda c: -abs(len(c) / SR - b)); return finish(room(r, speed(tight(x, b, .25), s), 1.1, .10), .9)
    return make


def saddle(r):
    """Leather takes the rider's weight, and a buckle ticks."""
    out = np.zeros(int(.5 * SR)); x = LEATHER.pick(r, .75, 1.); n = int(.32 * SR); a = r.integers(max(1, len(x) - n)); y = x[a:a + n]; place(out, y * np.hanning(len(y)), 0, 1.)
    b = r.uniform(.4, .6); g = r.uniform(170, 260); t = seconds(b * .5); place(out, band(np.sign(np.sin(2 * np.pi * np.cumsum(g * (1 + .3 * t / t[-1]) * (1 + .05 * wander(r, b * .5, 60)[:len(t)])) / SR)), 500, 2600) * np.hanning(len(t)), .02, .10)
    place(out, modes(r, .1, r.uniform(2600, 5200) * np.array([1, 1.7]), [.04, .02], [1, .5]), r.uniform(.05, .3), .15); return finish(out, .8)


def whistle(r):
    """Two notes through the teeth, the second rising."""
    out = np.zeros(int(1.1 * SR))
    for at, long, a, b in ((0, .22, 1750, 1500), (.30, .55, 1480, 2350)):
        t = seconds(long); u = t / long; f = a + (b - a) * u ** 1.6 + 14 * np.sin(2 * np.pi * 6.5 * t); e = np.minimum(1, u * 14) * np.minimum(1, (1 - u) * 7); p = np.cumsum(f) / SR; place(out, (np.sin(2 * np.pi * p) + .06 * np.sin(4 * np.pi * p) + .10 * band(noise(r, long), 1200, 5000)[:len(t)]) * e, at, .7)
    return finish(room(r, out, .8, .10), .8, fade=.1)


SOUNDS = {'hoof': (hoof, 10), 'horse_snort': (snort, 5), 'saddle': (saddle, 6), 'whistle': (whistle, 2)}

if __name__ == '__main__':
    import build
    for name, (make, count) in SOUNDS.items(): print(name, [build.save(f'{name}_{i + 1}', make(build.seed(f'{name}{i}'))) for i in range(count)][-1])
    for i in range(len(NEIGH)): print(build.save(f'horse_neigh_{i + 1}', neigh(i)(build.seed(f'neigh{i}'))))
