"""The walls, castle and houses that the siege is fought over, laid stone by stone. All our own designs.

  python siege_town.py <out dir> [name ...]          needs numpy and scipy

Each piece fits the solid shapes that Core/StrandTown.cpp gives it, so nothing is drawn that a man can walk through.
Metres, y up, on the piece's own origin. Walls, towers and the gate face the enemy along -z or +z as noted; houses have their street front at +z.
Big buildings are cut into lengths that StrandField.cpp repeats, which keeps the files small and the draws few.
"""
import os, sys
import numpy as np
import siege_works as W, woods
from clutter import crate, grid, strap
from pieces import A, BACK, CLOTH, GLOW, GRASS, IRON, PLASTER, STONE, THATCH, WOOD, Piece, barrel, core, fbm3, heading, leaf, noise3, normals, pier, rubble, sat, span, spill, step, tuft, turn, unit, wagon, stakes, wheel, SLIT
from tumbleton import LIMES, chimney, cone, drum, frame, gable, hedge, litter_straw, merlons, painted, panel, pavilion, ridge_tent, shingles_at, thatch, tiled, window

CHEAP = dict(fine=4, skip=BACK)      # facing stones: no hidden side, and a face that takes 18 triangles
LEAD = A(.05, .055, .065)
GREEN, BONE, SMOKE = A(.05, .13, .07), A(1.0, .98, .88), A(.2, .22, .24)


def weather(s, foot=0., damp=2.4):
    """Years of rain: streaks down the stone, green at the foot, whole patches lighter or darker."""
    for k, (P, N, U, C, F, slot) in enumerate(s.parts):
        if slot not in (STONE, PLASTER): continue
        x, y, z = P.T
        streak = noise3(np.stack([x * 1.9, y * .11, z * 1.9], 1), 5) * .5 + noise3(np.stack([x * 4.7, y * .2, z * 4.7], 1), 6) * .25
        broad = fbm3(P * .22 + 11, 3, 7)
        wet = step(damp, 0, y - foot + broad * 1.6 + streak)[:, None]
        tone = (1 + .3 * np.minimum(streak, .15) + .22 * broad)[:, None] * (1 + A(.05, 0, -.06) * (broad[:, None] * 2))
        s.parts[k] = (P, N, U, C * tone * (1 - wet * (1 - A(.56, .62, .46))), F, slot)
    return s


def quoins(s, x, z, y0, y1, out, high=.46, long=.62, short=.36, proud=.05):
    """Big squared stones up a corner, long and short by turns. out: which way the corner points, as signs of x and z."""
    y, k = y0, 0
    while y < y1 - .1:
        h = min(high * s.r.uniform(.92, 1.08), y1 - y); a, b = (long, short) if k % 2 else (short, long)
        s.block((x - out[0] * (a - proud), y + h / 2, z - out[1] * (b - proud)), (a, h / 2 - .008, b), wear=.03, fine=5, tone=s.r.uniform(.95, 1.25) * A(1, .98, .93)); y += h; k += 1


def ledge(s, a, b, y, out, proud=.16, high=.24):
    """A row of longer stones standing a little proud, to throw the rain off."""
    o = A(*out) * proud; leaf(s, A(*a) + o, A(*b) + o, y, y + high, .5, out, size=(.8, 1.4), wear=.028, **CHEAP)


def glazed(s, c, e, out, half, high, lit=False):
    """A pointed or round window's glass and lead, set back in its hole. c: middle of the sill."""
    c, e, out = A(*c), A(*e), A(*out); up = A(0, 1, 0)
    panel(s, c - e * half * 1.1 - out * .36, e * half * 2.2, up * high * 1.03, A(1.5, .82, .3) if lit else A(.05, .06, .075), GLOW if lit else IRON, .004, .4)
    for u in np.arange(-half, half + .01, half * 2 / max(2, round(half * 2 / .3))): s.bar([c + e * u - out * .33, c + e * u - out * .33 + up * high], .03, .03, IRON, up=out, sides=6, seg=2., tone=.35)
    for v in np.arange(.4, high, .52): s.bar([c - e * half - out * .33 + up * v, c + e * half - out * .33 + up * v], .03, .03, IRON, up=out, sides=6, seg=2., tone=.35)


# ---------------------------------------------------------------- the town's wall, 12.2 m of it along x. The enemy is at -z
def wall(seed, slits=(3.1, 9.1)):
    s = Piece(seed); r = s.r; h = 6.1; z = 1.15
    leaf(s, (-h, -z), (h, -z), .7, 6.8, .5, (0, -1), None, [(u, 3.2, .12, 1.3) for u in slits], size=(.5, 1.2), wear=.03, **CHEAP)
    leaf(s, (h, z), (-h, z), -3., 6.72, .45, (0, 1), size=(.5, 1.3), wear=.034, **CHEAP)
    for k in range(3): leaf(s, (-h, -1.4 + k * .09), (h, -1.4 + k * .09), -.65 + k * .45, -.2 + k * .45, .7, (0, -1), size=(.8, 1.6), wear=.045, **CHEAP)
    leaf(s, (-h, -1.42), (h, -1.42), -7., -.65, .7, (0, -1), size=(1., 1.9), wear=.05, **CHEAP)
    for sg in (-1, 1): leaf(s, (sg * .62, -1.6) if sg < 0 else (sg * .62, -1.1), (sg * .62, -1.1) if sg < 0 else (sg * .62, -1.6), -5., 5.2, .5, (sg, 0), size=(.4, .5), wear=.035, **CHEAP)
    leaf(s, (-.62, -1.62), (.62, -1.62), -5., 5.2, .5, (0, -1), size=(.5, 1.), wear=.035, **CHEAP)
    for k in range(4): s.block((0, 5.3 + k * .2, -1.32 + k * .1), (.7 - .02 * k, .14, .42), turn((1, 0, 0), -.35), .03)
    core(s, (0, -.1, 0), (h, 6.75, .78)); ledge(s, (-h, -z), (h, -z), 6.42, (0, -1)); x = -h
    while x < h:
        d = min(r.uniform(.6, 1.1), h - x); [s.block((x + d / 2, 6.74 + r.normal(0, .01), q), (d / 2 - .007, .1, .55), wear=.03, fine=4) for q in (-.6, .52)]; x += d
    leaf(s, (-h, -z), (h, -z), 6.8, 7.16, .46, (0, -1), size=(.6, 1.2), fine=4); leaf(s, (h, -z + .46), (-h, -z + .46), 6.8, 7.16, .2, (0, 1), size=(.6, 1.2), fine=4)
    s.top = 7.14; merlons(s, [(q, -z + .25, 0) for q in np.arange(-5, 6, 2.)], .86, (.54, .25)); return weather(s, -1.5)


def breach(seed):
    """What is left once the weak length has been beaten down: torn stubs, and a low spread of stone to climb over."""
    s = Piece(seed); r = s.r; h = 6.1
    def top(flip):
        def f(u, y): x = (u - h) * flip; return -.4 + 7.2 * step(3.5, 6.1, abs(x)) + 1.1 * noise3(A(x * .8, 2.2, 1.)) * step(2., 5., abs(x)) - y
        return f
    leaf(s, (-h, -1.15), (h, -1.15), -7., 6.8, .5, (0, -1), top(1), size=(.5, 1.2), wear=.035); leaf(s, (h, 1.15), (-h, 1.15), -3., 6.7, .45, (0, 1), top(-1), size=(.5, 1.2), wear=.035)
    for x in np.arange(-5.9, 6., .42):
        lim = top(1)(x + h, 0)
        for y in np.arange(-2., lim - .15, .42): s.block((x + r.normal(0, .05), y, r.normal(0, .2)), r.uniform(.24, .42, 3), turn(r.normal(size=3), 3 * r.random()), .04, 4, tone=r.uniform(.5, .8))
    f = Piece(seed + 1); spill(f, 330, 5.8, .1, .42, .4); f.parts = [(P * A(1.1, .42, .72), N, U, C, F, k) for P, N, U, C, F, k in f.parts]; s.join(f, at=(0, -.05, -.6))
    for x, a in ((-2.6, .5), (1.4, -.8), (3.2, 1.9)): s.block((x, .12, -1.6 + a), (r.uniform(.6, 1.), .34, .5), turn(r.normal(size=3), .5), .06, 7)
    return weather(s, -1.5)


def tower(seed, roof):
    """A wall tower, 11 m to its deck. Roofed ones have an open timber gallery under the slates."""
    s = Piece(seed); R, H = 3.95, 11.
    drum(s, R, .7, H, holes=[(g, q, .13, 1.4) for g in (-2.6, 1.57 + 1.57, 2.6, .6) for q in (3.4, 7.3)], **CHEAP)
    for k in range(3): drum(s, R + .34 - k * .1, -.65 + k * .45, -.2 + k * .45, wide=1.3, wear=.045, **CHEAP)
    drum(s, R + .36, -8., -.65, high=.6, wide=1.5, wear=.05, **CHEAP); drum(s, R + .14, 5.6, 5.86, wide=1.2, **CHEAP); drum(s, R + .1, H - .72, H - .5, wide=.7, high=.3, **CHEAP); drum(s, R + .24, H - .5, H, thick=.7, wide=1.1, **CHEAP)
    s.bar([(0, -8, 0), (0, H - .1, 0)], 2 * R - .9, 2 * R - .9, STONE, up=(0, 0, 1), square=2, sides=24, seg=3., tone=.35); n = 11
    for a in 6.2832 * np.arange(22) / 22: s.block((np.sin(a) * (R + .1), H - .95, np.cos(a) * (R + .1)), (.16, .22, .3), heading(a), .04, 4)
    drum(s, R + .22, H, H + .45, thick=.46, fine=4); s.top = H + .45; merlons(s, [(np.sin(a) * R, np.cos(a) * R, a) for a in 6.2832 * np.arange(n) / n], 1.05, (.62, .23)); s.bar([(0, H - .3, 0), (0, H, 0)], 2 * R - .3, 2 * R - .3, WOOD, up=(0, 0, 1), square=2, sides=24, tone=.6)
    if roof:
        for a in 6.2832 * np.arange(8) / 8: s.bar([(np.sin(a) * 3.35, H, np.cos(a) * 3.35), (np.sin(a) * 3.35, H + 2.75, np.cos(a) * 3.35)], .22, .22, up=(0, 0, 1), tone=.5); b = a + .3; s.bar([(np.sin(a) * 3.35, H + 1.8, np.cos(a) * 3.35), (np.sin(b) * 3.4, H + 2.65, np.cos(b) * 3.4)], .14, .14, tone=.5)
        ring = 6.2832 * np.arange(25) / 24; s.bar(np.stack([np.sin(ring) * 3.4, ring * 0 + H + 2.7, np.cos(ring) * 3.4], 1), .24, .24, tone=.5); cone(s, R + .75, H + 2.55, 5.9, lost=.02)
    return weather(s, -1.5)


# ---------------------------------------------------------------- the town gate. The enemy is at +z, and the road falls away to the market at -z
def vault(s, half, spring, z0, z1, rows=17, proud=.62):
    """The passage's round ceiling, ring by ring, with heavier rings of wedge stones at both mouths."""
    z = z0; k = 0
    while z < z1 - .05:
        d = min(s.r.uniform(.5, .75), z1 - z); end = z < z0 + .01 or z + d > z1 - .01; deep = proud if end else .4
        for i in range(rows):
            g = np.pi * (i + .5) / rows; big = 1.35 if end and i == rows // 2 else 1.; m = half + deep * big / 2
            s.block((np.cos(g) * m, spring + np.sin(g) * m, z + d / 2 + (np.sign(z + d / 2 - (z0 + z1) / 2) * .07 if end else 0)), (np.pi * m / rows / 2 - .008, deep * big / 2, d / 2 - .006), turn((0, 0, 1), g - np.pi / 2), .025, 5 if end else 4, tone=s.r.uniform(.9, 1.25) if end else s.r.uniform(.5, .75))
        z += d; k += 1


def flags(s, x0, x1, z0, z1, y=lambda z: 0., wide=(.5, .95), high=.2):
    """Paving, worn hollow along the middle by wheels."""
    z = z0
    while z < z1 - .05:
        d = min(s.r.uniform(.42, .7), z1 - z); x = x0
        while x < x1 - .05:
            w = min(s.r.uniform(*wide), x1 - x); c = x + w / 2; m = z + d / 2; tilt = np.arctan((y(m + .1) - y(m - .1)) / .2)
            s.block((c, y(m) - high + .02 + s.r.normal(0, .008) - .02 * np.exp(-((abs(c) - .85) / .3) ** 2), m), (w / 2 - .01, high, d / 2 - .01), turn((1, 0, 0), -tilt) @ turn(s.r.normal(size=3), s.r.normal(0, .012)), .04, 4, tone=s.r.uniform(.6, .95) * A(1, .96, .88)); x += w
        z += d


def gate():
    s = Piece(303); r = s.r; H, R, X = 13., 4.7, 8.
    behind = lambda sg: (lambda a, y: 1. if not (abs(np.cos(a)) < .72 and np.sin(a) * sg < -.3 and y < 10.4) else -1.)      # not where the gatehouse covers it
    for sg in (-1, 1):
        at = (sg * X, 0)
        drum(s, R, .7, H, at, holes=[(g, q, .13, 1.5) for g in (-.75, 0, .75) for q in (3.2, 8.2)], top=behind(sg), **CHEAP)
        for k in range(3): drum(s, R + .36 - k * .1, -.65 + k * .45, -.2 + k * .45, at, wide=1.4, wear=.045, **CHEAP)
        drum(s, R + .38, -10., -.65, at, high=.62, wide=1.6, wear=.05, **CHEAP); drum(s, R + .14, 6.6, 6.88, at, wide=1.2, top=behind(sg), **CHEAP); drum(s, R + .3, H - .5, H, at, .8, wide=1.1, **CHEAP)
        s.bar([(at[0], -10, 0), (at[0], H - .1, 0)], 2 * R - .9, 2 * R - .9, STONE, up=(0, 0, 1), square=2, sides=24, seg=3., tone=.35)
        for a in 6.2832 * np.arange(26) / 26: s.block((at[0] + np.sin(a) * (R + .12), H - .78, np.cos(a) * (R + .12)), (.17, .3, .34), heading(a), .04, 4)
        drum(s, R + .28, H, H + .42, at, thick=.46, fine=4); s.top = H + .42; merlons(s, [(at[0] + np.sin(a) * (R + .05), np.cos(a) * (R + .05), a) for a in 6.2832 * np.arange(13) / 13], 1.1, (.66, .23)); s.bar([(at[0], H - .3, 0), (at[0], H, 0)], 2 * R - .3, 2 * R - .3, WOOD, up=(0, 0, 1), square=2, sides=26, tone=.6)
    # the block between the towers, with a barrel-vaulted way through it
    half, spring, Z = 3.19, 4.26, 3.44; arch = [(6.4, -1., half, spring + half + 1.)]
    leaf(s, (-6.4, Z), (6.4, Z), -.6, 11.6, .55, (0, 1), None, arch + [(3.2, 8.5, .13, 1.4), (9.6, 8.5, .13, 1.4)], wear=.03, **CHEAP); leaf(s, (6.4, -Z), (-6.4, -Z), -.6, 11.6, .5, (0, -1), None, arch + [(u, 8.6, .42, 1.7) for u in (3.6, 6.4, 9.2)], wear=.03, **CHEAP)
    [glazed(s, (6.4 - u, 8.6, -Z), (1, 0, 0), (0, 0, -1), .42, 1.7, True) for u in (3.6, 6.4, 9.2)]
    for sg in (-1, 1): leaf(s, (sg * half, -Z) if sg < 0 else (sg * half, Z), (sg * half, Z) if sg < 0 else (sg * half, -Z), -.3, spring, .5, (-sg, 0), wear=.035, **CHEAP); core(s, (sg * 5.2, 5., 0), (1.55, 6.3, Z - .4)); s.block((sg * 3.5, spring - .1, Z - .2), (.5, .16, .42), wear=.03)
    vault(s, half, spring, -Z, Z); core(s, (0, 9.7, 0), (6.3, 1.6, Z - .4)); s.bar([(0, 8.05, -Z + .5), (0, 8.05, Z - .5)], 6., 1.0, STONE, up=(0, 1, 0), square=8, tone=.35)
    ledge(s, (-3.8, Z), (3.8, Z), 11.2, (0, 1)); ledge(s, (3.8, -Z), (-3.8, -Z), 11.2, (0, -1)); s.top = 11.6; merlons(s, [(q, Z - .25, 0) for q in (-2.7, -.9, .9, 2.7)] + [(q, -Z + .25, 0) for q in (-2.7, -.9, .9, 2.7)], 1.15, (.55, .24))
    for q in np.arange(-3.2, 3.3, 1.07): s.block((q, 10.7, Z + .2), (.2, .3, .42), wear=.04); s.block((q, 10.25, Z + .1), (.17, .2, .24), wear=.04)      # the brackets of the murder holes
    leaf(s, (-3.7, Z + .62), (3.7, Z + .62), 11.0, 12.1, .34, (0, 1), size=(.5, 1.), fine=4)
    for x in np.arange(-2.6, 2.7, .52): s.bar([(x, spring + 1.05 + np.sqrt(max(.1, half ** 2 - x * x)) * .55, 2.6), (x, spring + 4., 2.6)], .09, .09, IRON, up=(0, 0, 1), tone=.4, taper=(.25, 1))      # the grating, drawn up
    for q in (0, .55, 1.1): s.bar([(-2.6 + q * .5, spring + 2. + q, 2.6), (2.6 - q * .5, spring + 2. + q, 2.6)], .07, .07, IRON, tone=.4)
    # the paved ramp down to the market, and its low walls. Deck() in Core/StrandTown.cpp says how high it is
    down = lambda z: 0. if z > -4 else (z + 4) * .1833
    flags(s, -3.6, 3.6, -19., 9., down); core(s, (0, -5.2, 2.5), (3.4, 4.9, 6.5)); s.bar([(0, -4.4, -4), (0, -7.1, -19)], 6.8, 8.2, STONE, up=(0, 1, 0), square=9, tone=.4)
    for sg in (-1, 1):
        a, b = ((sg * 3.62, -19.), (sg * 3.62, -Z)); a, b = (b, a) if sg > 0 else (a, b); leaf(s, a, b, -10., -.1, .45, (sg, 0), lambda u, y, sg=sg: down(-Z - u if sg > 0 else -19. + u) - y + .05, wear=.035, **CHEAP)
        a, b = ((sg * 3.62, Z), (sg * 3.62, 9.)); a, b = (b, a) if sg > 0 else (a, b); leaf(s, a, b, -10., .0, .45, (sg, 0), wear=.035, **CHEAP); z = 3.95
        while z < 9.: d = min(r.uniform(.6, 1.), 9. - z); d > .15 and [s.block((sg * 3.62, .2 + .38 * k, z + d / 2), (.2, .185, d / 2 - .007), wear=.035, fine=4) for k in range(2)]; z += d
        for z in np.arange(-18., -3.6, 1.6): s.bar([(sg * 3.72, down(z) - .3, z), (sg * 3.72, down(z) + .95, z)], .14, .14, up=(0, 0, 1), sides=8, tone=.65)
        s.bar([(sg * 3.72, .86, -3.7), (sg * 3.72, .86 + down(-18.4), -18.4)], .1, .13, sides=8, tone=.7)
    return weather(s, -5.)


def leafs(wide, high, seed):
    """One leaf of a great door: two layers of oak, iron straps and rows of nails. Hung at the origin, reaching along +x."""
    s = Piece(seed); r = s.r; n = 9
    for k in range(n): w = wide / n; s.bar([((k + .5) * w, .03 * r.random(), .05), ((k + .5) * w, high - .04 * r.random(), .05)], w - .012, .1, up=(0, 0, 1), sides=8, tone=r.uniform(.45, .72))
    for y in np.arange(.2, high, high / 11): s.bar([(.04, y, -.06), (wide - .03, y, -.06)], .5 * high / 6.5, .07, up=(0, 0, 1), sides=6, tone=r.uniform(.4, .6))
    for y in (.5, high * .36, high * .68, high - .6):
        for z in (.115, -.12): s.bar([(0, y, z), (wide * .93, y, z)], .15, .025, IRON, up=(0, 0, 1), sides=6, rough=.003, tone=.42, taper=(1, .35))
        for x in np.arange(.2, wide * .9, .3): s.lathe([(.05, 0), (.036, .03), (.001, .045)], IRON, .5, 8, (x, y, .125), turn((1, 0, 0), np.pi / 2))
    s.bar([(.02, 0, 0), (.02, high, 0)], .24, .28, up=(0, 0, 1), tone=.45); g = np.linspace(0, 6.2832, 17); s.bar(np.stack([wide - .35 + np.cos(g) * .14, 1.5 + np.sin(g) * .14, g * 0 + .17], 1), .035, .035, IRON, sides=6, seg=.06, tone=.5); return s


def wreck(seed):
    s = Piece(seed); r = s.r
    for _ in range(38): p = A(r.uniform(-2.7, 2.7), .05 + .2 * r.random(), r.normal(0, 1.4)); a = r.random() * 6.28; l = r.uniform(.5, 1.7); s.bar([p, p + A(np.cos(a) * l, r.uniform(-.1, .25), np.sin(a) * l)], r.uniform(.14, .33), .09, jag=(.3, .3), up=(.2, 1, 0), tone=r.uniform(.3, .65))
    for _ in range(7): p = A(r.uniform(-2.4, 2.4), .12, r.normal(0, 1.2)); a = r.random() * 6.28; s.bar([p, p + A(np.cos(a), .04, np.sin(a)) * r.uniform(.5, 1.2)], .14, .025, IRON, sides=6, tone=.4)
    f = Piece(seed + 1); spill(f, 60, 2.8, .07, .26, .5); return s.join(f)


# ---------------------------------------------------------------- the castle, on the hill. Its gate faces +z
def castle_wall(seed):
    """10.6 m of the castle's own wall, along x. The outside is at +z."""
    s = Piece(seed); r = s.r; h, T, Y = 5.3, 1.35, 10.
    leaf(s, (-h, T), (h, T), .7, Y, .5, (0, 1), None, [(u, 4.6, .13, 1.6) for u in (2.7, 7.9)], size=(.55, 1.3), wear=.03, **CHEAP); leaf(s, (h, -T), (-h, -T), -1.5, Y, .45, (0, -1), size=(.5, 1.3), wear=.034, **CHEAP)
    for k in range(4): leaf(s, (-h, T + .42 - k * .1), (h, T + .42 - k * .1), -1.1 + k * .45, -.65 + k * .45, .7, (0, 1), size=(.8, 1.7), wear=.045, **CHEAP)
    leaf(s, (-h, T + .45), (h, T + .45), -6., -1.1, .7, (0, 1), size=(1., 1.9), wear=.05, **CHEAP); core(s, (0, 2.2, 0), (h, 7.7, T - .4)); ledge(s, (-h, T), (h, T), 6.9, (0, 1)); ledge(s, (-h, T), (h, T), Y - .3, (0, 1), .26, .3)
    for x in np.arange(-h + .33, h, .66): s.block((x, Y - .55, T + .12), (.15, .24, .3), wear=.04, fine=4)
    flags(s, -h, h, -T, T, lambda z: Y + .02, high=.09); leaf(s, (-h, T + .24), (h, T + .24), Y, Y + .4, .46, (0, 1), size=(.6, 1.2), fine=4); s.top = Y + .4; merlons(s, [(x, T, 0) for x in np.arange(-h + .53, h, 1.06 * 2)], 1., (.6, .23)); return weather(s, 0)


def castle_gate():
    """The middle of the castle's front, 22 m wide, with the way into the yard. Stands 20 m out along +z."""
    s = Piece(311); r = s.r; h, T, Y, Zc = 10.9, 1.4, 12.2, 20.; half, spring = 2.9, 4.12; arch = [(h, -1., half, spring + half + 1.)]; low = 10.
    face = lambda u, y: (Y if abs(u - h) < 5.4 else low) - y
    leaf(s, (-h, Zc + T), (h, Zc + T), .3, Y, .55, (0, 1), face, arch + [(u, 5., .13, 1.6) for u in (2.6, 19.2)] + [(u, 8.6, .4, 1.7) for u in (h - 2.6, h, h + 2.6)], size=(.55, 1.3), wear=.03, **CHEAP); leaf(s, (h, Zc - T), (-h, Zc - T), -1., Y, .5, (0, -1), face, arch, size=(.55, 1.3), wear=.034, **CHEAP)
    [glazed(s, (x, 8.6, Zc + T), (1, 0, 0), (0, 0, 1), .4, 1.7, x == 0) for x in (-2.6, 0, 2.6)]
    for sg in (-1, 1):
        a, b = (sg * half, Zc - T), (sg * half, Zc + T); a, b = (a, b) if sg < 0 else (b, a); leaf(s, a, b, -.3, spring, .5, (-sg, 0), wear=.035, **CHEAP); core(s, (sg * 7.2, 2.4, Zc), (3.7, 7.6, T - .4)); core(s, (sg * 4.4, 9., Zc), (.95, 3., T - .4)); s.block((sg * 3.2, spring - .1, Zc + T - .2), (.5, .16, .45), wear=.03)
        for k in range(4): a, b = sg * 3.5, sg * h; a, b = min(a, b), max(a, b); leaf(s, (a, Zc + T + .42 - k * .1), (b, Zc + T + .42 - k * .1), -1.1 + k * .45, -.65 + k * .45, .7, (0, 1), size=(.8, 1.7), wear=.045, **CHEAP)
        leaf(s, (min(sg * 3.5, sg * h), Zc + T + .45), (max(sg * 3.5, sg * h), Zc + T + .45), -6., -1.1, .7, (0, 1), size=(1., 1.9), wear=.05, **CHEAP)
        for x in (sg * 5.0,):      # buttresses either side of the door, stepping in as they rise
            for y0, y1, d in ((-1, 5.2, .85), (5.2, 9., .55), (9., 11.4, .3)): leaf(s, (x - .6, Zc + T + d), (x + .6, Zc + T + d), y0, y1, .6, (0, 1), size=(.5, 1.), wear=.03, **CHEAP); [leaf(s, (x + q * .6, Zc + T + (d if q > 0 else 0)), (x + q * .6, Zc + T + (0 if q > 0 else d)), y0, y1, .5, (q, 0), size=(.5, .9), wear=.03, **CHEAP) for q in (-1, 1)]; s.block((x, y1 + .1, Zc + T + d - .28), (.7, .12, .42), turn((1, 0, 0), .5), .03)
        quoins(s, sg * 5.45, Zc + T, 10., Y, (sg, 1)); quoins(s, sg * 5.45, Zc - T, 10., Y, (sg, -1)); leaf(s, (sg * 5.4, Zc + (T if sg > 0 else -T)), (sg * 5.4, Zc + (-T if sg > 0 else T)), low, Y, .5, (sg, 0), wear=.03, **CHEAP)
        a, b = min(sg * 5.4, sg * h), max(sg * 5.4, sg * h); leaf(s, (a, Zc + T + .1), (b, Zc + T + .1), low, low + .4, .46, (0, 1), size=(.6, 1.2), fine=4); s.top = low + .4; merlons(s, [(sg * q, Zc + T - .15, 0) for q in (6.4, 8.5, 10.4)], 1., (.6, .23))
    vault(s, half, spring, Zc - T, Zc + T, 15); core(s, (0, 9.9, Zc), (5., 2.2, T - .4)); ledge(s, (-5.5, Zc + T), (5.5, Zc + T), Y - .3, (0, 1), .26, .3); ledge(s, (-5.5, Zc + T), (5.5, Zc + T), 7.9, (0, 1)); flags(s, -h, h, Zc - T, Zc + T, lambda z: low + .02, high=.09)
    leaf(s, (-5.5, Zc + T + .2), (5.5, Zc + T + .2), Y, Y + .4, .46, (0, 1), fine=4); s.top = Y + .4; merlons(s, [(x, Zc + T, 0) for x in np.arange(-4.9, 5., 1.96)], 1.05, (.6, .23)); flags(s, -half, half, Zc - T - .5, Zc + T + 2.5, high=.12); return weather(s, 0)


def castle_tower(seed, R, H, roof, inside=None, base=-6.):
    """A round tower. inside(x, z): where the hall's walls hide it, so no stones are laid there."""
    s = Piece(seed); seen = None if inside is None else (lambda a, y: -1. if inside(np.sin(a) * (R - .3), np.cos(a) * (R - .3), y) else 1.); slits = [(g + .4 * (k % 2), q, .13, 1.5) for g in np.arange(-3., 3., 1.05) for k, q in enumerate(np.arange(4., H - 3, 4.6))]
    drum(s, R, .7, H, holes=slits, top=seen, wide=1., **CHEAP)
    for k in range(3): drum(s, R + .34 - k * .1, -.65 + k * .45, -.2 + k * .45, wide=1.4, wear=.045, top=seen, **CHEAP)
    drum(s, R + .36, base, -.65, high=.62, wide=1.6, wear=.05, top=seen, **CHEAP); [drum(s, R + .14, q, q + .26, wide=1.2, top=seen, **CHEAP) for q in np.arange(6.6, H - 4, 6.8)]; drum(s, R + .3, H - .5, H, thick=.8, wide=1.1, **CHEAP); n = int(R * 5.4)
    for a in 6.2832 * np.arange(n) / n: s.block((np.sin(a) * (R + .12), H - .78, np.cos(a) * (R + .12)), (.17, .3, .34), heading(a), .04, 4)
    s.bar([(0, base, 0), (0, H - .1, 0)], 2 * R - .9, 2 * R - .9, STONE, up=(0, 0, 1), square=2, sides=24, seg=3., tone=.35)
    if roof:
        drum(s, R + .26, H, H + 1.3, thick=.5, holes=[(a, H + .35, .13, .7) for a in 6.2832 * np.arange(12) / 12], **CHEAP); drum(s, R + .4, H + 1.3, H + 1.55, thick=.7, wide=1.1, **CHEAP); cone(s, R + .85, H + 1.5, R * 2.05, lost=.012)
        for a in (.5, 2.6, 4.7): q = R * .66; c = A(np.sin(a), 0, np.cos(a)); p = c * (R * .62) + A(0, H + 1.5 + R * .78, 0); s.bar([p, p + A(0, 1.1, 0)], .8, .9, up=c, square=9, sides=12, tone=.6); s.lathe([(.72, 0), (.02, 1.)], STONE, A(.34, .36, .42), 4, p + A(0, 1.05, 0), heading(a + .785)); panel(s, p + c * .47 - np.cross(c, A(0, 1, 0)) * .2 + A(0, .3, 0), np.cross(c, A(0, 1, 0)) * .4, A(0, .6, 0), LEAD, IRON, 0, .5)      # dormers
    else:
        n = int(R * 2.75); drum(s, R + .28, H, H + .42, thick=.46, fine=4); s.top = H + .42; merlons(s, [(np.sin(a) * (R + .05), np.cos(a) * (R + .05), a) for a in 6.2832 * np.arange(n) / n], 1.1, (.66, .23)); s.bar([(0, H - .3, 0), (0, H, 0)], 2 * R - .3, 2 * R - .3, WOOD, up=(0, 0, 1), square=2, sides=26, tone=.6)
    return weather(s, 0)


def hall_side(seed):
    """The great hall's long wall: 28 m along z, facing +x at x = 12.5. Five bays between buttresses, tall lights above, small ones below."""
    s = Piece(seed); X, L, H = 12.5, 28., 24.4; out = (1, 0); us = L / 2 + np.arange(-2, 3) * 4.1; tall = [(u, 14.6, .62, 5.6) for u in us]; small = [(u, 7.2, .34, 1.7) for u in us]
    leaf(s, (X, L / 2), (X, -L / 2), -1., H, .55, out, None, tall + small + [(us[3], .1, .8, 2.6)], size=(.55, 1.35), wear=.028, **CHEAP)
    [glazed(s, (X, y, L / 2 - u), (0, 0, 1), (1, 0, 0), w, t, (k + int(y)) % 3 == 0) for q in (tall, small) for k, (u, y, w, t) in enumerate(q)]; z = L / 2 - us[3]; [s.bar([(X - .3, .1, z + q), (X - .3, 2.7, z + q)], .24, .08, up=(1, 0, 0), sides=6, tone=.5) for q in np.arange(-.75, .8, .25)]
    for u, y, w, t in tall: s.block((X + .1, y - .16, L / 2 - u), (.4, .15, w + .35), wear=.03); s.bar([(X - .28, y, L / 2 - u), (X - .28, y + t - .1, L / 2 - u)], .16, .2, STONE, up=(1, 0, 0), tone=1.1)
    for z in np.arange(-2.5, 3, 1.) * 4.1:
        if abs(z) > 9: continue      # towers stand at the ends
        for y0, y1, d in ((-1, 7., 1.15), (7., 15., .8), (15., 22., .45)):
            leaf(s, (X + d, z + .55), (X + d, z - .55), y0, y1, .6, out, size=(.5, 1.), wear=.03, **CHEAP); [leaf(s, (X + (0 if q > 0 else d), z + q * .55), (X + (d if q > 0 else 0), z + q * .55), y0, y1, .5, (0, q), size=(.45, .9), wear=.03, **CHEAP) for q in (-1, 1)]; s.block((X + d - .3, y1 + .14, z), (.5, .13, .66), turn((0, 0, 1), -.55), .03)
    for y in (6.3, 13.6, H - .3): ledge(s, (X, L / 2), (X, -L / 2), y, out, .2, .28)
    for z in np.arange(-L / 2 + .3, L / 2, .8): s.block((X + .12, H - .62, z), (.32, .26, .17), wear=.04, fine=4)
    core(s, (X - .85, 11.5, 0), (.35, 12.4, L / 2)); return weather(s, 0)


def hall_end(seed):
    """The hall's end wall: 25 m along x, facing +z at z = 14, with the gable over it."""
    s = Piece(seed); r = s.r; Z, W, H, G = 14., 25., 24.4, 34.; h = W / 2; top = lambda u, y: 1. if y < H else (G + .5 - (G - H) * abs(u - h) / h) - y
    tall = [(u, 14.2, .55, 5.2) for u in (h - 5.6, h - 2.8, h, h + 2.8, h + 5.6)]; small = [(u, 7., .34, 1.8) for u in (h - 4.4, h, h + 4.4)]; rose = 27.2
    leaf(s, (-h, Z), (h, Z), -1., G + .4, .55, (0, 1), top, tall + small + [(h - 4.4, .1, .95, 3.), (h, rose - 1.5, 1.45, 2.95)], size=(.55, 1.35), wear=.028, **CHEAP); [glazed(s, (u - h, y, Z), (1, 0, 0), (0, 0, 1), w, t, k in (1, 2)) for q in (tall, small) for k, (u, y, w, t) in enumerate(q)]
    [s.bar([(-4.4 + q, .1, Z - .3), (-4.4 + q, 3., Z - .3)], .26, .08, up=(0, 0, 1), sides=6, tone=.5) for q in np.arange(-.85, .9, .28)]
    panel(s, (-1.5, rose - 1.6, Z - .4), (3., 0, 0), (0, 3.2, 0), A(1.5, .82, .3), GLOW, .004, .4); g = np.linspace(0, 6.2832, 33); s.bar(np.stack([np.cos(g) * .5, rose + np.sin(g) * .5, g * 0 + Z - .28], 1), .14, .2, STONE, up=(0, 0, 1), tone=1.1, seg=.12); [s.bar([(np.cos(a) * .5, rose + np.sin(a) * .5, Z - .28), (np.cos(a) * 1.5, rose + np.sin(a) * 1.5, Z - .28)], .13, .2, STONE, up=(0, 0, 1), tone=1.1) for a in 6.2832 * np.arange(10) / 10]
    for u, y, w, t in tall: s.block((u - h, y - .16, Z + .1), (w + .35, .15, .4), wear=.03); s.bar([(u - h, y, Z - .28), (u - h, y + t - .1, Z - .28)], .15, .2, STONE, up=(0, 0, 1), tone=1.1)
    for x in (-7.1, 7.1):
        for y0, y1, d in ((-1, 7., 1.05), (7., 15., .75), (15., 22.5, .45)): leaf(s, (x - .6, Z + d), (x + .6, Z + d), y0, y1, .6, (0, 1), size=(.5, 1.), wear=.03, **CHEAP); [leaf(s, (x + q * .6, Z + (d if q > 0 else 0)), (x + q * .6, Z + (0 if q > 0 else d)), y0, y1, .5, (q, 0), size=(.45, .9), wear=.03, **CHEAP) for q in (-1, 1)]; s.block((x, y1 + .14, Z + d - .3), (.72, .13, .5), turn((1, 0, 0), .55), .03)
    for y in (6.2, 13.2, H - .3): ledge(s, (-h, Z), (h, Z), y, (0, 1), .2, .28)
    n = 24
    for sg in (-1, 1):      # the coping up both sides of the gable, in steps
        for k in range(n): t = (k + .5) / n; s.block((sg * h * (1 - t), H + (G - H) * t + .55, Z - .32), (h / n * .98, .3, .5), wear=.035, fine=5)
    s.block((0, G + 1.1, Z - .3), (.42, .7, .42), wear=.03); s.lathe([(.4, 0), (.12, .5), (.2, .75), (.02, 1.5)], STONE, 1.1, 12, (0, G + 1.7, Z - .3)); core(s, (0, 11.5, Z - .95), (h - .4, 12.4, .35)); return weather(s, 0)


def hall_roof(seed):
    """Slates over the hall, with small dormers and a lantern on the ridge."""
    s = Piece(seed); tiled(s, 27., 12.4, 24.3, 9.5, (.36, .39, .45), .3, .012); 
    for sg in (-1, 1):
        for z in (-8., 0., 8.):
            x = sg * 7.6; y = 24.3 + 9.5 * (1 - 7.6 / 12.4); s.block((x + sg * .3, y + .7, z), (1.1, 1.1, .85), wear=.02, tone=A(.5, .42, .34), slot=WOOD); panel(s, (x + sg * 1.44, y + .3, z - .5 * sg), (0, 0, 1. * sg), (0, 1.1, 0), A(1.5, .82, .3) if z == 0 else LEAD, GLOW if z == 0 else IRON, 0, .5)
            d = Piece(seed + int(z) + 30 * sg + 60); tiled(d, 2.6, 1.05, 0, 1.15, (.36, .39, .45), .2, .02); s.join(d, heading(np.pi / 2), (x, y + 1.8, z))
    q = 33.6; [s.bar([(x, q - .6, z), (x, q + 2.4, z)], .2, .2, up=(0, 0, 1), sides=8, tone=.5) for x in (-.9, .9) for z in (-.9, .9)]; s.block((0, q + .2, 0), (1.05, .55, 1.05), wear=.02, tone=.5, slot=WOOD); s.lathe([(1.65, 0), (.9, .9), (.35, 2.2), (.05, 3.6), (.001, 4.4)], STONE, A(.34, .37, .43), 8, (0, q + 2.3, 0), heading(.3927)); return s


# ---------------------------------------------------------------- houses. Street front at +z, middle of the footprint at the origin
def stone_storey(s, h, d, y0, y1, glow):
    """A ground floor of rubble stone with squared corners, a wide door and shuttered windows."""
    r = s.r; n = int(d / 1.4)
    for a, b, o in (((-h, d), (h, d), (0, 1)), ((h, d), (h, -d), (1, 0)), ((h, -d), (-h, -d), (0, -1)), ((-h, -d), (-h, d), (-1, 0))):
        a, b = A(*a), A(*b); L = np.linalg.norm(b - a); e = (b - a) / L; front = o == (0, 1); door = L * .36 if front else None; us = [u for u in np.linspace(L * .18, L * .82, 3 if front else 2) if door is None or abs(u - door) > 1.35]
        leaf(s, a, b, -3., y1, .45, o, None, [(u, y0 + 1., .1999, 1.05) for u in us] + ([(door, y0 - 1., .62, 3.2)] if front else []), size=(.35, .85), wear=.035, **CHEAP)
        for u in us: p = a + e * u; window(s, (p[0] + o[0] * .02, y0 + 1., p[1] + o[1] * .02), (e[0], 0, e[1]), (o[0], 0, o[1]), .8, 1.05)
        if front: p = a + e * door; [s.bar([(p[0] + q, y0 - .1, p[1] - .22), (p[0] + q, y0 + 2.15, p[1] - .22)], .2, .06, up=(0, 0, 1), sides=6, tone=r.uniform(.5, .75)) for q in np.arange(-.5, .55, .205)]; s.block((p[0], y0 - .2, p[1] + .35), (.75, .1, .38), wear=.045)
    [quoins(s, x * h, z * d, -3., y1, (x, z), .4, .42, .24, .035) for x in (-1, 1) for z in (-1, 1)]; core(s, (0, (y1 - 3.2) / 2, 0), (h - .5, (y1 + 2.8) / 2, d - .5))


def home(seed, W, D, storeys, roof, lime=0, clay=(.95, .46, .3), cross=False, stone=False, pitch=1.2, glow=.3, jetty=.38, extras=()):
    """A town house. cross: the ridge runs along the street instead of end on to it. stone: a masonry ground floor."""
    s = Piece(seed); r = s.r; s.glow = glow; tone = LIMES[lime] * r.uniform(.72, .9); oak = r.uniform(.34, .55); steps = storeys - 1; h = W / 2; d = (D - jetty * steps) / 2; y = .5; high = [2.45, 2.3, 2.15]; front = d
    if stone: stone_storey(s, h, d, y, y + high[0], glow)
    else:
        for a, b, o in (((-h, d), (h, d), (0, 1)), ((h, d), (h, -d), (1, 0)), ((h, -d), (-h, -d), (0, -1)), ((-h, -d), (-h, d), (-1, 0))): leaf(s, A(*a) * 1.02, A(*b) * 1.02, -3., .42, .34, o, size=(.35, .85), wear=.04, **CHEAP)
    for f in range(storeys):
        if f or not stone:
            for a, b, o, isfront, door in (((-h, front), (h, front), (0, 1), True, f == 0), ((h, front), (h, -d), (1, 0), False, False), ((h, -d), (-h, -d), (0, -1), False, f == 0 and r.random() < .6), ((-h, -d), (-h, front), (-1, 0), False, False)): frame(s, a, b, y, high[f], o, isfront, tone, oak, 0., door)
        y += high[f]
        if f < steps:
            j = jetty; [s.bar([(x, y - .02, front - .6), (x, y + .02, front + j + .1)], .15, .17, tone=oak, sides=8) for x in np.linspace(-h + .15, h - .15, 7)]; [s.bar([(x, y - .62, front + .08), (x, y - .06, front + j - .02)], .12, .12, up=(1, 0, 0), tone=oak, sides=8) for x in (-h + .05, 0, h - .05)]; front += j; y += .12
        panel(s, (-h, y - .1, -d), (2 * h, 0, 0), (0, 0, d + front), .25, WOOD, 0, 2.)
    L, half = (W, (d + front) / 2) if cross else (d + front, h); rise = half * pitch; o = Piece(seed + 500); o.glow = glow
    thatch(o, L, half, y, rise) if roof == 'thatch' else tiled(o, L, half, y, rise, clay, lost=.03, slot=WOOD if roof == 'shake' else STONE)
    for sg in (-1, 1):
        gable(o, half, y, rise - .03, sg * L / 2, tone, oak, sg); window(o, (0, y + .35, sg * (L / 2 + .04)), (sg, 0, 0), (0, 0, sg), .72, .85)
        if roof != 'thatch': [o.bar([(q * (half + .28), y - .28 * rise / half, sg * (L / 2 + .3)), (0, y + rise, sg * (L / 2 + .3))], .05, .24, up=(0, 0, 1), tone=oak, sides=8) for q in (-1, 1)]
    chimney(o, half * .45, -L * .24, y + rise * .3, y + rise + .6)
    if cross and roof != 'thatch':      # a dormer over the street
        g = Piece(seed + 700); g.glow = 1.; w = .95; tiled(g, 2.4, w, 1.2, 1., clay, .16, .03, WOOD if roof == 'shake' else STONE); gable(g, w, 1.2, .97, 1.2, tone, oak, 1); [panel(g, (q * w, -.6, 1.2 if q > 0 else -1.2), (0, 0, -2.4 * q), (0, 1.8, 0), tone) for q in (-1, 1)]; panel(g, (-w, -.6, 1.2), (2 * w, 0, 0), (0, 1.8, 0), tone); window(g, (0, .3, 1.24), (1, 0, 0), (0, 0, 1), .9, .85); o.join(g, heading(-np.pi / 2), (-half * .52, y + rise * .36, L * .18))
    s.join(o, heading(np.pi / 2) if cross else np.eye(3), (0, 0, (front - d) / 2)); face = front if steps else d
    if 'sign' in extras: s.bar([(h * .55, 2.95, d), (h * .55, 3.0, d + 1.25)], .09, .09, tone=.5); s.bar([(h * .55, 2.35, d + .75), (h * .55, 2.88, d + .75)], .72, .05, up=(1, 0, 0), square=4, tone=A(.5, .2, .1)); [s.bar([(h * .55, 2.85, d + .75 + q), (h * .55, 2.98, d + .75 + q)], .02, .02, IRON, sides=5) for q in (-.25, .25)]
    if 'barrels' in extras: barrel(s, (-h * .72, .45, d + .42), np.eye(3)); barrel(s, (-h * .72 + .62, .45, d + .4), np.eye(3), .9); s.join(crate(), heading(.2), (h * .8, .02, d + .5))
    if 'logs' in extras: [s.bar([(h + .12 + .2 * (k % 4 % 2) + .1, .1 + .19 * (k // 4), z + (k % 4) * .02), (h + .12 + .2 * (k % 4 % 2) + .1, .1 + .19 * (k // 4), z + .5)], .19, .19, square=2, sides=8, tone=r.uniform(.6, 1.1)) for k in range(24) for z in np.arange(-d * .8, d * .3, .53)]
    if 'lean' in extras:      # a shed against the back
        q = -d - .1; [s.bar([(x, -1., q - 1.1), (x, 1.7, q - 1.1)], .14, .14, up=(0, 0, 1), sides=8, tone=.6) for x in (-h * .7, 0, h * .5)]; n = 26; x = np.linspace(-h * .8, h * .6, n); [shingles_at(s, np.stack([x + .1 * (k % 2), 0 * x + 1.55 + k * .16, 0 * x + q - 1.35 + k * .24], 1), np.tile(A(1., 0, 0), (n, 1)), np.tile(A(0, .16, .24), (n, 1)), .21, .42, A(.8, .66, .5), .05, WOOD) for k in range(6)]
    return weather(s, 0, 1.2)


def sept(seed):
    """The small sept by the market: eight-sided in rubble and dressed corners, with a slate spire and a seven-pointed star."""
    s = Piece(seed); r = s.r; R, H = 4.3, 7.; at = lambda k: (np.sin(k * np.pi / 4 + np.pi / 8) * R, np.cos(k * np.pi / 4 + np.pi / 8) * R)
    for k in range(8):
        a, b = at(k), at(k + 1); g = (k + 1) * np.pi / 4; out = (np.sin(g), np.cos(g)); L = np.hypot(b[0] - a[0], b[1] - a[1]); front = k == 7; b, a = (a, b); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); e = A(b[0] - a[0], 0, b[1] - a[1]) / L
        a, b = (b, a); leaf(s, a, b, -2.5, H, .5, out, None, [(L / 2, -1., .8, 4.0)] if front else [(L / 2, 2.2, .42, 3.1)], wear=.032, **CHEAP); ledge(s, a, b, 6.7, out); not front and glazed(s, (m[0], 2.2, m[1]), tuple(e), (out[0], 0, out[1]), .42, 3.1, k % 2 == 0)
        s.block((at(k)[0] * 1.03, 1.6, at(k)[1] * 1.03), (.42, 3.9, .42), heading(k * np.pi / 4 + np.pi / 8), .05, 11, 1.05)
        if front: d = Piece(seed + 9); [d.bar([(q, -.1, 0), (q, 2.95, 0)], .2, .07, up=(0, 0, 1), sides=8, tone=r.uniform(.4, .65)) for q in np.arange(-.72, .8, .205)]; [d.bar([(-.75, y, .05), (.75, y, .05)], .03, .12, IRON, sides=6, tone=.42) for y in (.5, 2.4)]; s.join(d, heading(g), (m[0] - out[0] * .25, 0, m[1] - out[1] * .25)); s.block((out[0] * (R + .3), -.14, out[1] * (R + .3)), (1.1, .16, .6), heading(g), .05)
    core(s, (0, 6.2, 0), (2.6, .7, 2.6)); cone(s, R + .35, H, 6.4); s.bar([(0, H + 6., 0), (0, H + 7.6, 0)], .07, .07, IRON, up=(0, 0, 1), tone=.6); [s.bar([(0, H + 7.6, 0), (np.sin(q) * .5, H + 7.6 + np.cos(q) * .5, 0)], .09, .05, IRON, up=(0, 0, 1), sides=6, taper=(1, .1), tone=A(1.1, .8, .35)) for q in 6.2832 * np.arange(7) / 7]
    return weather(s, 0, 1.6)


# ---------------------------------------------------------------- what war and work leave about
def hoarding(seed):
    """A timber gallery hung outside a wall's parapet, so men can shoot straight down. 6 m along x, hangs at -z; its floor is at 0."""
    s = Piece(seed); r = s.r; h = 3.
    for x in np.linspace(-h + .2, h - .2, 5): s.bar([(x, -.1, .7), (x, -.12, -1.55)], .18, .2, tone=.5); s.bar([(x, -1.4, -.05), (x, -.2, -1.2)], .13, .14, tone=.5); s.bar([(x, 0, -1.45), (x, 1.95, -1.45)], .14, .14, up=(0, 0, 1), tone=.5); s.bar([(x, 1.95, -1.45), (x, 2.5, .3)], .12, .14, tone=.5)
    [s.bar([(-h, .02, z), (h, .02, z)], .24, .05, sides=6, seg=.6, tone=r.uniform(.5, .85)) for z in np.arange(-1.35, -.2, .27)]
    for x in np.arange(-h + .1, h, .205): gap = abs((x + h) % 1.5 - .75) < .17; [s.bar([(x, a, -1.54), (x, b + r.normal(0, .03), -1.54)], .195, .035, up=(0, 0, 1), sides=6, tone=r.uniform(.5, .9), jag=(0, .04)) for a, b in (((-.15, .85), (1.35, 1.9)) if gap else ((-.15, 1.9),))]
    for k in range(9): x = np.arange(-h - .1, h + .1, .2) + .1 * (k % 2); shingles_at(s, np.stack([x, 0 * x + 1.85 + k * .075, 0 * x - 1.85 + k * .245], 1), np.tile(A(1., 0, 0), (len(x), 1)), np.tile(A(0, .075, .245), (len(x), 1)), .19, .4, A(.8, .68, .52), .04, WOOD)
    return s


def hightower(u, v):
    """The defenders' cloth: a pale beacon tower with a flame, on green."""
    x, y = (u - .5) * 2, v * 2.6 - .2; C = np.zeros(u.shape + (3,)) + GREEN; body = (np.abs(x) < .2 + .1 * step(1.2, 2., y)) & (y > .82) & (y < 2.); cap = (np.abs(x) < .33) & (y > .7) & (y < .9) & ~((np.abs((x * 4.7 + .5) % 1 - .5) > .3) & (y < .79)); foot = (np.abs(x) < .46) & (y > 1.96) & (y < 2.1); win = (np.abs(x) < .045) & ((np.abs(y - 1.15) < .08) | (np.abs(y - 1.55) < .08))
    C = np.where(((body | cap | foot) & ~win)[..., None], BONE, C)
    for q, h in ((-.17, .3), (0, .5), (.17, .34)): C = np.where(((np.abs(x - q - .05 * np.sin(y * 14 + q * 9)) < .085 * sat((y - .72 + h) / h * 1.5) * sat((.74 - y) / .1)) & (y < .73))[..., None], A(1.4, .62, .12), C)
    hem = (np.abs(x) > .9) | (v > .955); return np.where(hem[..., None], BONE * .8, C)
def banner(wide, tall, seed): s = Piece(seed); s.bar([(-wide / 2 - .15, .06, .1), (wide / 2 + .15, .06, .1)], .09, .09, tone=.5); [s.bar([(q * wide * .4, .06, .1), (q * wide * .4, .1, -.35)], .05, .05, IRON, sides=6) for q in (-1, 1)]; return painted(s, (0, 0, .06), wide, tall, hightower, (0, 1), seed, .22, 80)
def flag(seed, wide=3.4, tall=2., arms=hightower):
    """A long flag flying from a pole. Its cloth moves in the wind, held where it is tied."""
    s = Piece(seed); s.bar([(0, 0, 0), (0, 6.4, 0)], .12, .12, up=(1, 0, 0), square=2, sides=10, tone=.55); s.lathe([(.001, .5), (.05, .3), (.12, .12), (.05, 0)], IRON, A(1., .8, .4), 12, (0, 6.4, 0)); n, m = 90, 50; u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); split = .22 * step(.75, 1, u) * (1 - np.abs(v - .5) * 2); P = np.stack([.06 + u * wide, 6.2 - v * tall * (1 - .1 * u) - .35 * u * u, .16 * np.sin(u * 7 + v) * u], 2).reshape(-1, 3)
    F = grid(n, m); tear = (u > 1 - .28 * (1 - np.abs(v - .5) * 2) - .06 * np.abs(noise3(np.stack([v * 9, v * 0, v * 0 + seed], 2)))).ravel(); F = F[~tear[F].any(1)]; N = normals(P, F); C = arms(v, u * 1.05).reshape(-1, 3); uv = np.stack([u, v * tall], 2).reshape(-1, 2); s.add(P, uv, F, CLOTH, C, N=N); s.add(P - N * .004, uv, F[:, ::-1], CLOTH, C * .85, N=-N); return s


def cart(seed):
    """A two-wheeled hand cart loaded for the walls: sacks, a barrel and bundles of arrows."""
    s = Piece(seed); r = s.r; w = .62; [s.bar([(x, .72, -1.05), (x, .72, 1.05)], .2, .045, sides=6, tone=r.uniform(.6, .9)) for x in np.arange(-.52, .6, .21)]
    for q in (-1, 1): s.bar([(q * .56, .66, -1.1), (q * .5, .62, 2.35)], .09, .11, tone=.7); [s.bar([(q * w, y, -1.08), (q * w, y, 1.08)], .035, .17, up=(0, 1, 0), sides=6, tone=.8) for y in (.86, 1.06)]; [s.bar([(q * w, .6, z), (q * w, 1.2, z)], .07, .06, up=(0, 0, 1), sides=6) for z in (-1., 0, 1.)]; wheel(s, .56, (q * .82, .62, 0), heading(np.pi / 2))
    s.bar([(-.8, .62, 0), (.8, .62, 0)], .1, .1); s.bar([(-.55, .0, 1.5), (-.52, .64, 1.45)], .07, .07, tone=.7); barrel(s, (.1, 1.14, -.6), turn((.1, 0, 1), .2))
    for _ in range(6): p = A(r.uniform(-.3, .3), .98 + .14 * r.random(), r.uniform(-.1, .8)); s.block(p, r.uniform(.18, .32, 3) * A(1, .62, 1), turn(r.normal(size=3), r.random()), .05, 7, A(.62, .5, .34) * r.uniform(.75, 1.15), CLOTH)
    return s
def heap(seed):
    """Barrels, crates and sacks stacked against a wall."""
    s = Piece(seed); r = s.r; barrel(s, (-.95, .45, 0), np.eye(3)); barrel(s, (-.33, .45, .1), np.eye(3), .95); barrel(s, (-.62, 1.28, .05), np.eye(3), .85); s.join(crate(), heading(.15), (.5, 0, 0)); s.join(crate(), heading(-.25), (.58, .8, .02)) if seed % 2 else None; barrel(s, (1.45, .3, .15), turn((1, 0, .2), 1.57))
    for _ in range(5): s.block((r.uniform(.9, 1.7), .16 + .2 * r.random(), r.uniform(-.35, .1)), r.uniform(.2, .32, 3) * A(1.2, .6, 1), heading(r.random() * 3), .05, 7, A(.6, .49, .34) * r.uniform(.75, 1.1), CLOTH)
    litter_straw(s, 260, 1.7); return s
def cross():
    """The market cross: a worn shaft on round steps, seven-sided for the Seven."""
    s = Piece(371); r = s.r
    for k in range(4): drum(s, 1.72 - .36 * k, -.6 if k == 0 else .3 * k, .3 * (k + 1), thick=.55, high=1., wide=.8, wear=.06)
    s.bar([(0, 0, 0), (0, 1.18, 0)], 1.1, 1.1, STONE, up=(0, 0, 1), square=2, sides=14, tone=.7); s.lathe([(.001, 1.15), (.42, 1.15), (.42, 1.75), (.3, 1.95), (.24, 2.), (.17, 4.1), (.3, 4.22), (.34, 4.4), (.2, 4.5), (.001, 4.52)], STONE, .95, 7, dent=.04)
    star = 6.2832 * np.arange(7) / 7; [s.bar([(0, 4.95, 0), (np.sin(a) * .46, 4.95 + np.cos(a) * .46, 0)], .12, .14, STONE, up=(0, 0, 1), taper=(1, .3), tone=1.05) for a in star]; litter_straw(s, 200, 2.3, 1.7); return weather(s, 0, 1.2)
def basket(s, at, R=.24, H=.24):
    """A round withy basket. Returns the height of its rim."""
    r = s.r; k = 26; a = np.linspace(0, 2 * np.pi, k + 1)
    for j in range(9): y = H * (j + .5) / 9; q = R * (.8 + .2 * j / 8); s.bar(np.c_[at[0] + (q + .009 * (-1) ** (np.arange(k + 1) + j)) * np.cos(a), np.full(k + 1, at[1] + y), at[2] + (q + .009 * (-1) ** (np.arange(k + 1) + j)) * np.sin(a)], .02, .028, sides=5, seg=.055, rough=.002, tone=A(1.2, 1., .7) * r.uniform(.7, 1.05))
    s.lathe([(.001, .02), (R * .8, .02)], WOOD, .4, 20, at); return at[1] + H
def fill(s, at, R, size, tones, count):
    """Fruit, roots or loaves heaped in a basket."""
    r = s.r
    for _ in range(count): a, q = r.random() * 6.28, R * np.sqrt(r.random()); k = size * r.uniform(.8, 1.15); s.lathe([(.001, -k * .88), (k * .6, -k * .72), (k * .98, -k * .1), (k * .9, k * .4), (k * .45, k * .8), (.001, k * .66)], GRASS, A(*tones[r.integers(len(tones))]) * r.uniform(.75, 1.15), 9, (at[0] + q * np.cos(a), at[1] + (1 - (q / R) ** 2) * R * .38 + r.normal(0, .008), at[2] + q * np.sin(a)), turn((r.normal(), .2, r.normal()), r.uniform(0, 1.4)))
def stall(seed, dye, pale, goods):
    """A market stall. It fronts +z. The posts go on 1.4 m below its foot, because the market street slopes."""
    s = Piece(seed); r = s.r; HW, HD = 1.75, .95
    for x in (-HW, 0, HW):
        for z in (-HD, HD): x == 0 and z > 0 or s.bar([(x, -1.4, z), (x + r.normal(0, .02), 2.75 if z < 0 else 2.2, z)], .1, .1, up=(1, 0, 0), sides=10, tone=r.uniform(.5, .85), rough=.008)
    for z, y in ((-HD, 2.7), (HD, 2.15)): s.bar([(-HW - .15, y, z), (HW + .15, y, z)], .08, .08, tone=.6)
    [s.bar([(x, 2.72, -HD - .05), (x, 2.17, HD + .1)], .07, .07, tone=.6) for x in (-HW, HW)]
    # the counter, its apron of boards and a shelf underneath
    for z in np.arange(-.05, .95, .2): s.bar([(-HW - .08, .92 + r.normal(0, .004), z), (HW + .08, .92 + r.normal(0, .004), z)], .19, .045, sides=8, tone=r.uniform(.7, 1.15), rough=.005)
    for y in np.arange(.28, .9, .2): s.bar([(-HW, y, .98), (HW, y + r.normal(0, .012), .98)], .035, .185, sides=8, tone=r.uniform(.55, 1.), rough=.006)
    [s.bar([(x, -1., z), (x, .9, z)], .09, .09, up=(1, 0, 0), sides=8, tone=.6) for x in (-.9, .9) for z in (0, .8)]
    # sailcloth over the top, sagging between the rafters, its front edge cut into tongues
    n, m = 110, 64; u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, m), indexing='ij'); x = u * (HW + .22); roof = np.minimum(v / .8, 1); z = -HD - .22 + roof * (2 * HD + .5); y = 2.8 - .3 * roof * (2 * HD + .5) - .13 * (1 - u * u) * np.sin(roof * np.pi) - .012 * np.sin(x * 9 + v * 5) - .018 * fbm3(np.stack([x * 3, v * 4, x * 0 + seed], 2), 3); drop = sat((v - .8) / .2); tongue = .5 + .5 * np.abs(np.sin((x / (HW + .22) * 7 + .5) * np.pi)) ** .6; y = y - drop * .34 * tongue; z = z + drop * .03 * np.sin(x * 11 + seed)
    P = np.stack([x, y, z], 2).reshape(-1, 3); F = grid(n, m); N = normals(P, F); up = 1 if N[:, 1].mean() > 0 else -1; F = F if up > 0 else F[:, ::-1]; N = N * up
    band = (np.floor((x / (HW + .22) + 1) * 3.5) % 2)[..., None]; C = (np.asarray(dye) * band + np.asarray(pale) * (1 - band)) * (.82 + .3 * fbm3(np.stack([x * 2, z * 2, x * 0 + seed], 2), 3))[..., None]; C = C.reshape(-1, 3); uv = np.stack([x, v * 2.4], 2).reshape(-1, 2); s.add(P, uv, F, CLOTH, C, N=N); s.add(P - N * .005, uv, F[:, ::-1], CLOTH, C * .7, N=-N); goods(s); litter_straw(s, 160, 1.9); return s
def greens(s):
    """Apples, turnips, onions and cabbages, bread, and a ham under the roof."""
    r = s.r
    for x, z, R, size, tones, k in ((-1.4, .5, .25, .042, ((.55, .08, .04), (.5, .2, .05), (.42, .36, .08)), 95), (-.82, .55, .24, .05, ((.62, .52, .5), (.5, .3, .42)), 60), (-.25, .5, .25, .038, ((.5, .27, .09), (.42, .2, .07)), 105)): y = basket(s, (x, .945, z), R); fill(s, (x, y - .045, z), R * .92, size, tones, k)
    for _ in range(11): at = (r.uniform(.2, .8), 1.03 + .12 * (r.random() < .3), r.uniform(.25, .8)); [s.lathe([(.001, -.09), (.07 + .012 * j, -.06), (.09 + .008 * j, -.02), (.097 + .008 * j, .02), (.075, .062), (.04, .08), (.001, .07)], GRASS, A(.11, .2, .055) * (1.2 - .18 * j), 20, at, turn((r.normal(), r.normal(), r.normal()), r.random() * 6), .16) for j in range(3)]
    for k in range(9): s.lathe([(.001, 0), (.12, .015), (.14, .05), (.1, .1), (.001, .12)], CLOTH, A(.62, .37, .16) * r.uniform(.75, 1.15), 18, (1.05 + .27 * (k % 3), .945 + .1 * (k // 6), .28 + .25 * (k % 6 // 3)), dent=.09)
    for x in (-1.2, -.5, .9): s.bar([(x, 2.62, -.7), (x, 2.2, -.7)], .012, .012, GRASS, up=(1, 0, 0), tone=.4, sides=5); s.lathe([(.001, 0), (.03, -.02), (.05, -.12), (.1, -.27), (.09, -.36), (.001, -.42)], CLOTH, A(.42, .17, .09) * r.uniform(.8, 1.1), 14, (x, 2.22, -.7), dent=.12)
    for x in (-1.3, .2, .75): s.block((x, .22, -.45), (.3, .24, .22), heading(r.normal(0, .2)), .06, 7, A(.6, .49, .34) * r.uniform(.8, 1.1), CLOTH)
def cloths(s):
    """Bolts of cloth, pots and jugs, and lengths hung up to be seen."""
    r = s.r; dyes = ((.3, .04, .035), (.07, .1, .19), (.34, .22, .06), (.09, .15, .08), (.45, .4, .3), (.16, .07, .13))
    for k in range(11): row = k // 5; x, y, c = -1.42 + .26 * (k % 5) + .1 * row, 1.045 + .17 * row, A(*dyes[r.integers(6)]) * r.uniform(.8, 1.2); s.lathe([(.001, -.34), (.05, -.34), (.09, -.335), (.098, -.3), (.1, 0), (.098, .3), (.09, .335), (.05, .34), (.001, .34)], CLOTH, c, 20, (x, y, .45), turn((1, 0, 0), np.pi / 2), .05)
    for k in range(9): R, H = r.uniform(.07, .13), r.uniform(.2, .34); s.lathe([(.001, 0), (R * .6, 0), (R, H * .4), (R * .9, H * .65), (R * .45, H * .85), (R * .55, H), (R * .42, H), (R * .35, H * .84), (.001, H * .3)], PLASTER, A(.62, .32, .18) * r.uniform(.6, 1.15), 22, (.15 + .31 * (k % 5) + r.normal(0, .02), .945, .25 + .36 * (k // 5)))
    for x, c in ((-1.2, 0), (-.35, 1), (1.15, 2)): painted(s, (x, 2.66, -.86), .62, 1.55, lambda u, v, c=c: np.where((np.abs(v - .88) < .035)[..., None], A(.7, .6, .36), A(*dyes[c])), (0, 1), seed=c * 3 + 1, tear=.02)
    [s.block((x, .3, -.45), (.4, .26, .28), heading(a), .03, 7, A(.42, .3, .2) * k, WOOD) for x, a, k in ((-1.15, .1, 1.), (.25, -.15, .8), (1.2, .2, 1.1))]
def stood(broken):
    """A pier of the bridge. The rough heart of the wall shows on the faces that an arch has fallen from."""
    s = pier(broken); r = s.r
    if not broken:
        for sg in (-1, 1):
            for y in np.arange(8.55, 10.7, .42):
                x = -3.45
                while x < 3.4: w = min(r.uniform(.45, 1.05), 3.45 - x); w > .12 and r.random() < .93 and s.block((x + w / 2, y + r.normal(0, .02), sg * (2.2 + r.normal(0, .07))), (w / 2 - .01, r.uniform(.17, .205), r.uniform(.16, .28)), turn((0, 1, 0), r.normal(0, .07)), .05, tone=A(.62, .57, .49) * r.uniform(.75, 1.15)); x += w
    return weather(s, .5, 3.4)
def shed_logs(seed): s = Piece(seed); r = s.r; [s.bar([(x + .1 * (k % 2) + r.normal(0, .01), .1 + .18 * k, -.4), (x + .1 * (k % 2), .1 + .18 * k + r.normal(0, .01), .4 + r.normal(0, .04))], .2, .19, square=2, sides=8, tone=r.uniform(.6, 1.1)) for k in range(6) for x in np.arange(-1.3, 1.2, .205)]; [s.bar([(x, 0, z), (x, 1.35, z)], .08, .08, up=(0, 0, 1), sides=6) for x in (-1.42, 1.38) for z in (-.3, .3)]; return s
def fire(seed):
    """A camp fire: a ring of stones, charred logs, and a pot on three poles."""
    s = Piece(seed); r = s.r; [s.block((np.cos(a) * .62, .08, np.sin(a) * .62), r.uniform(.11, .19, 3), heading(a), .05, 5, tone=.55) for a in 6.2832 * np.arange(11) / 11]; [s.bar([(np.cos(a) * .5, .05, np.sin(a) * .5), (-np.cos(a + .3) * .1, .26, -np.sin(a + .3) * .1)], .11, .11, square=2, sides=8, tone=.13, jag=(.05, .1)) for a in 6.2832 * np.arange(7) / 7]; panel(s, (-.3, .07, .3), (.6, 0, 0), (0, 0, -.6), A(1.9, .7, .15), GLOW, .05, .1)
    top = A(0, 1.75, 0); [s.bar([(np.cos(a) * .95, 0, np.sin(a) * .95), top], .06, .06, square=2, sides=6, tone=.6) for a in (0., 2.1, 4.2)]; s.bar([top, (0, .95, 0)], .015, .015, IRON, sides=5); s.lathe([(.001, 0), (.18, .02), (.27, .15), (.28, .3), (.23, .42), (.26, .45), (.21, .44), (.2, .3), (.001, .1)], IRON, .3, 18, (0, .52, 0)); [s.bar([(x, .16, z), (x + dx, .16, z + dz)], .24, .24, square=2, sides=9, tone=.7) for x, z, dx, dz in ((-.8, 1.5, 1.7, .15), (1.5, -.9, .2, 1.6))]; return s


CLAY, SLATE, PALE, MOSSY = (.95, .46, .3), (.4, .42, .47), (.86, .6, .42), (.62, .5, .36)
# the footprints here are those of Home0 to Home5 in Core/StrandTown.cpp; a and b stand on the same one
MAKE = dict(
    wall_a=lambda: wall(301), wall_b=lambda: wall(302, (6.4, 11.)), breach=lambda: breach(305), tower_a=lambda: tower(307, True), tower_b=lambda: tower(308, False), gate=gate, gateleaf=lambda: leafs(3.12, 7.25, 309), keepleaf=lambda: leafs(2.88, 7.0, 310), wreck=lambda: wreck(312),
    castle_wall_a=lambda: castle_wall(313), castle_wall_b=lambda: castle_wall(314), castle_gate=castle_gate, castle_tower_deck=lambda: castle_tower(315, 5., 15., False), castle_tower_roof=lambda: castle_tower(316, 5., 18., True),
    hall_side=lambda: hall_side(321), hall_end=lambda: hall_end(322), hall_roof=lambda: hall_roof(323), hall_tower_deck=lambda: castle_tower(324, 4., 27., False, lambda x, z, y: x < .2 and z < 3.6 and y < 24.2), hall_tower_roof=lambda: castle_tower(325, 4.8, 31., True, lambda x, z, y: x < .2 and z < 1.7 and y < 24.2),
    home0a=lambda: home(331, 6.2, 9.2, 2, 'tile', 0, CLAY, extras=('barrels',)), home0b=lambda: home(332, 6.2, 9.2, 2, 'slate', 3, SLATE, stone=True, extras=('sign',)), home1a=lambda: home(333, 7.8, 8.2, 1, 'thatch', 3, cross=True, extras=('lean',)), home1b=lambda: home(334, 7.8, 8.2, 1, 'shake', 1, MOSSY, stone=True, cross=True, pitch=1.0, extras=('barrels',)),
    home2a=lambda: home(335, 5.8, 8.8, 3, 'tile', 1, PALE), home2b=lambda: home(336, 5.8, 8.8, 3, 'tile', 2, CLAY, stone=True, extras=('sign',)), home3a=lambda: home(337, 8.6, 8.4, 2, 'tile', 4, CLAY, cross=True, stone=True, pitch=1.05, extras=('sign', 'barrels')), home3b=lambda: home(338, 8.6, 8.4, 3, 'slate', 0, SLATE, cross=True, pitch=1.0),
    home4a=lambda: home(339, 6.6, 9.6, 2, 'thatch', 4, extras=('lean',)), home4b=lambda: home(340, 6.6, 9.6, 2, 'shake', 2, MOSSY, stone=True), home5a=lambda: home(341, 7.2, 7.6, 1, 'slate', 3, SLATE, stone=True, pitch=1.15, extras=('barrels',)), home5b=lambda: home(342, 7.2, 7.6, 2, 'tile', 1, PALE, cross=True, extras=('sign',)),
    hoarding=lambda: hoarding(351), banner_long=lambda: banner(1.7, 6.2, 352), banner_short=lambda: banner(1.9, 3.8, 353), flag=lambda: flag(354), cart=lambda: cart(355), heap_a=lambda: heap(356), heap_b=lambda: heap(357), logs=lambda: shed_logs(358), cross=cross, campfire=lambda: fire(359), stall_a=lambda: stall(371, (.36, .06, .045), (.6, .52, .38), greens), stall_b=lambda: stall(372, (.08, .13, .2), (.58, .52, .4), cloths),
    pier=lambda: stood(False), pier_broken=lambda: stood(True), span=lambda: weather(span(), .5, 3.4), span_broken=lambda: weather(span(True), .5, 3.4), rubble_a=lambda: weather(rubble(17), 0, 1.), rubble_b=lambda: weather(rubble(18), 0, 1.),
    hedge_a=lambda: hedge(281, count=15000, size=.17, bank=.6), hedge_b=lambda: hedge(282, count=15000, size=.17, bank=.7), reeds=lambda: tuft(94, 70, 1.5, .3, [A(.25, .27, .1), A(.38, .32, .16), A(.17, .22, .07), A(.3, .25, .12)], .009, .35, 16),
    tent_a=lambda: pavilion(361, (.3, .035, .035), (.1, .085, .08)), tent_b=lambda: ridge_tent(362, A(.82, .74, .58)), tent_c=lambda: ridge_tent(363, A(.6, .56, .46)), wagon=wagon, stakes=stakes,
    siege_ladder=W.ladder, siege_steps=W.steps, siege_walk=W.walk, siege_ram=W.ram, siege_engine=W.ballista, siege_screen=lambda: W.screen(406), siege_cover=W.mantlet, siege_ditch_a=lambda: W.ditch(410), siege_ditch_b=lambda: W.ditch(411), siege_ditch_west=lambda: W.ditch(412, 4.), siege_ditch_east=lambda: W.ditch(413, -4.), siege_beam=W.beam, siege_wreck=W.barricade, siege_bolt=W.bolt,
    siege_shelter=lambda: weather(W.refuge(), 0, 1.6), siege_inn=lambda: home(381, 10., 10., 3, 'tile', 2, CLAY, stone=True, extras=('sign', 'barrels')), siege_forge=lambda: home(382, 10., 11.6, 1, 'slate', 3, SLATE, stone=True, pitch=.95, extras=('barrels', 'logs')), siege_sept=lambda: sept(383), flag_black=lambda: flag(384, 3.0, 2., W.quartered),
    spruce_a=lambda: woods.spruce(431), spruce_b=lambda: woods.spruce(432, 19.5, 3.3, 19, 8, 2.2, .06), spruce_c=lambda: woods.spruce(433, 13., 3.5, 14, 9, .7, .02), broadleaf_a=lambda: woods.broadleaf(434), broadleaf_b=lambda: woods.broadleaf(435, 9., 5.2, 14, ((.33, .3, .08), (.27, .3, .095), (.38, .27, .075))), boulder_a=lambda: woods.boulder(441, .7), boulder_b=lambda: woods.boulder(442, .5), boulder_c=lambda: woods.boulder(443, .95))

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for n in sys.argv[2:] or MAKE: MAKE[n]().save(out, n)
