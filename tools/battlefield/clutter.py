"""What makes the strand look lived on and fought over: ledges of rock, weedy boulders, beds of pebbles, plants, wrack, and what a battle drops.

  python clutter.py <out dir> [name ...]          needs numpy and scipy

Written like pieces.py, and from the same parts. Things that come by the hundred are made as patches a metre or two across, so that one instance lays down many.
"""
import os, sys
import numpy as np
from scipy.spatial import cKDTree
from pieces import A, CLOTH, GRASS, IRON, STONE, RED, SMOKE, WOOD, Piece, barrel, cobble, fbm3, heading, noise3, normals, rock, sat, step, tuft, turn, unit, wheel

PEBBLE = [A(.95, .93, .9), A(.7, .69, .7), A(1.1, .86, .7), A(1.05, .62, .48), A(.5, .52, .57), A(1.5, 1.45, 1.35), A(.85, .8, .6)]
WEED = [A(.17, .13, .045), A(.24, .17, .05), A(.11, .1, .04), A(.2, .22, .06)]; KELP = [A(.26, .15, .045), A(.17, .1, .035), A(.34, .22, .07)]
MUD = A(.46, .33, .23)

def grid(n, m): i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); return np.r_[np.c_[i, i + 1, i + m], np.c_[i + 1, i + m + 1, i + m]]
def flat_uv(s, P, F, tone, slot=STONE):
    """Lays the surface on from whichever side each triangle faces, splitting where that changes."""
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N = normals(P, F); a = np.abs(n).argmax(1); key = F * 3 + a[:, None]; u, inv = np.unique(key, return_inverse=True); v, k = u // 3, u % 3; p = P[v]
    return s.add(p, np.where((k == 0)[:, None], p[:, [2, 1]], np.where((k == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]])), inv.reshape(-1, 3), slot, tone[v], N=N[v])
def strap(s, path, wide, tone, slot=GRASS, frill=0., up=None):
    """A flat strip, for weed, leaves and rags. It does not sway: its UV stays at the root."""
    c = np.asarray(path, float); n = len(c); t = np.linspace(0, 1, n); T = unit(np.gradient(c, axis=0)); up = np.broadcast_to(A(0, 1, 0), c.shape) if up is None else up; S = unit(np.cross(T, up) + 1e-6); w = np.broadcast_to(wide, n) * (1 - t ** 4 * .9); U = np.cross(S, T); lift = frill * w[:, None] * s.r.normal(0, 1, (n, 2)); L, R = c - S * w[:, None] + U * lift[:, :1], c + S * w[:, None] + U * lift[:, 1:]
    P = np.stack([L, c + U * w[:, None] * .15, R], 1).reshape(-1, 3); F = grid(n, 3); N = np.repeat(unit(U * np.sign(U[:, 1:2] + 1e-6) + A(0, .4, 0)), 3, 0); return s.add(P, np.zeros((len(P), 2)), F, slot, np.repeat(np.multiply(tone, 1)[None] * (.7 + .5 * t)[:, None], 3, 0), N=N)
def drape(s, P, N, count, long, wide, below, tones):
    """Weed that grows on a rock and hangs down its sides."""
    tree = cKDTree(P); r = s.r; pick = np.flatnonzero((P[:, 1] < below) & (P[:, 1] > .02) & (N[:, 1] > -.2))
    for i in r.choice(pick, min(count, len(pick))):
        p = P[i]; path = [p]; drift = r.normal(0, .5, 3); L = long * r.uniform(.4, 1.3)
        for _ in range(8): n = N[tree.query(p)[1]]; d = A(0, -1, 0) + drift * A(1, 0, 1); d = unit(d - n * (d @ n)); p = p + d * L / 8; p = np.maximum(P[tree.query(p)[1]] * .6 + p * .4, A(-99, .01, -99)); path.append(p + n * .018)
        path[0] = P[i]; strap(s, path, wide * r.uniform(.6, 1.4), tones[r.integers(len(tones))] * r.uniform(.7, 1.5), frill=.25, up=np.array([N[tree.query(q)[1]] for q in path]))

# ---------------------------------------------------------------- rock
def reef(seed, L, W, H, dip=.2):
    """Beds of rock laid bare by the sea: tilted slabs, split by joints, each bed eaten back under the next."""
    s = Piece(seed); r = s.r; q = .05; n, m = int(L * 2.5 / q) + 1, int(W * 2.5 / q) + 1; x, z = np.meshgrid(np.linspace(-L * 1.25, L * 1.25, n), np.linspace(-W * 1.25, W * 1.25, m), indexing='ij'); w = r.random(3) * 60; at = lambda k, y=0.: np.stack([x * k, x * 0 + y, z * k], 2) + w
    body = 1 - np.sqrt((x / L) ** 2 + (z / W) ** 2) + fbm3(at(.42), 2) * .5 + fbm3(at(1.7), 2) * .07; tall = H * (.55 * step(-.05, .5, body) + .45 * step(.25, .95, body))
    a, b = turn((0, 1, 0), .35), 1.9; u, v = x * a[0, 0] + z * a[0, 2] + fbm3(at(.8, 5), 3) * .5, x * a[2, 0] + z * a[2, 2] + fbm3(at(.8, 9), 3) * .5; cu = np.floor(u / b); cv = np.floor(v / (b * .7) + cu * .37); fu, fv = u / b - cu, v / (b * .7) + cu * .37 - cv; joint = np.minimum(np.minimum(fu, 1 - fu) * b, np.minimum(fv, 1 - fv) * b * .7); each = noise3(np.stack([cu * 3.7, cv * 5.3, cu * 0], 2) + w)
    slope = u * dip; bed = .3; level = (tall + slope + each * .3) / bed; k = np.floor(level); fr = level - k; edge = np.clip((fr - .02) * 5, 0, 1); y = (k + edge * (1 - .12) + .12 * fr) * bed - slope - each * .3 * .4
    y = np.minimum(y, tall * 1.25 + .1) - .2 * np.exp(-(joint / .05) ** 2) * step(.1, .5, tall) - .12 * step(.16, .02, joint) + fbm3(at(2.2), 4) * .07 + fbm3(at(9), 3) * .018; y = np.where(body < -.12, -.6, y) ; y = y * step(-.25, .05, body) - .5 * (1 - step(-.25, .02, body))
    P = np.stack([x + fbm3(np.stack([x * .9, y * 3.2, z * .9], 2) + w, 3) * .16, y, z + fbm3(np.stack([x * .9, y * 3.2 + 40, z * .9], 2) + w, 3) * .16], 2).reshape(-1, 3); F = grid(n, m); F = F[P[F][:, :, 1].max(1) > -.22]; keep, inv = np.unique(F, return_inverse=True); P, F = P[keep], inv.reshape(-1, 3); N = normals(P, F)
    grey = .5 + .5 * sat((P[:, 1] + .1) / H) + .16 * noise3(np.c_[P[:, 0], np.floor((P[:, 1] + P[:, 0] * dip) / bed) * 3, P[:, 2]] * .8 + w); crack = np.exp(-(joint.ravel()[keep] / .07) ** 2); weedy = sat(step(.75 * H, .15 * H, P[:, 1] + .3 * fbm3(P * 1.7 + w, 3)) * step(-.15, .35, fbm3(P * 2.6 + w + 9, 3))); shell = step(.35, .5, fbm3(P * 5 + w, 3)) * step(.15, .4, P[:, 1]) * step(.8 * H, .5 * H, P[:, 1])
    C = (A(.93, .92, .9) * grey[:, None]) * (1 - .55 * crack[:, None]); C = C * (1 - weedy[:, None] * .75) + A(.24, .22, .09) * weedy[:, None] * .75; C = C * (1 - shell[:, None] * .5) + A(1.35, 1.32, 1.22) * shell[:, None] * .5; flat_uv(s, P, F, C); drape(s, P, N, int(L * W * 26), .34, .022, H * .45, WEED); return s
def boulder(seed, size, tall):
    """A sea boulder with weed round its foot and a crust of barnacles."""
    o = rock(seed, size, tall, 110); P, N, UV, C, F, k = o.parts[0]; w = o.r.random(3) * 50; H = P[:, 1].max(); b = step(.3, .5, fbm3(P * 7 + w, 3) + .3 * fbm3(P * 1.6 + w, 2)) * step(-.1, .2, P[:, 1]) * step(H * .85, H * .5, P[:, 1]); g = step(H * .5, H * .1, P[:, 1] + .25 * fbm3(P * 2 + w, 3)); C = C * (1 - .6 * g[:, None]) + A(.2, .19, .08) * .6 * g[:, None]; C = C * (1 - .55 * b[:, None]) + A(1.4, 1.36, 1.25) * .55 * b[:, None]
    o.parts[0] = (P + N * (b * .012)[:, None], N, UV, C, F, k); drape(o, P, N, int(170 * size), .4, .022, H * .55, WEED); return o
def small(s, at, size, tone, sink=.3, n=5, seed=None):
    c = cobble(int(s.r.integers(1, 400)) if seed is None else seed, tuple(s.r.uniform(.45, .95, 3) * A(1, .62, 1)), s.r.uniform(.2, .95), n); P, N, UV, _, F, k = c.parts[0]; R = heading(s.r.random() * 6.28) @ turn((1, 0, .3), s.r.normal(0, .3)); s.add(P * size @ R.T + A(*at) + A(0, size * (.3 - sink), 0), UV * size, F, STONE, np.multiply(tone, s.r.uniform(.6, 1.25)), N=N @ R.T); return s
def scree(seed):
    """Broken stone, big and sharp in the middle and small at the edges."""
    s = Piece(seed); r = s.r
    for i in range(95): d = np.sqrt(-np.log(1 - .96 * r.random())) * 1.05; a = r.random() * 6.28; q = np.clip(r.uniform(.12, .5) / (1 + d * 1.1), .06, .5) * (1.6 if i < 4 else 1); small(s, (np.cos(a) * d * 1.3, max(0, .24 - d * .16), np.sin(a) * d), q, A(1, .98, .94), r.uniform(.05, .4), 9 if q > .2 else 6)
    return s
def pebble_bed(seed, count, big):
    s = Piece(seed); r = s.r
    for _ in range(count): d = np.sqrt(r.random()) * 1.05 * r.uniform(.6, 1.1); a = r.random() * 6.28; q = .02 + big * r.random() ** 3.2; small(s, (np.cos(a) * d * 1.2, 0, np.sin(a) * d), q, PEBBLE[r.integers(len(PEBBLE))], r.uniform(.1, .5), 4 if q < .05 else 6)
    shells(s, 9, 1.); return s
def shells(s, count, reach):
    r = s.r
    for _ in range(count):
        q = r.uniform(.018, .042); g = np.linspace(-1.25, 1.25, 9); t = np.linspace(0, 1, 6); T, G = np.meshgrid(t, g, indexing='ij'); rib = 1 + .06 * np.cos(G * 14); P = np.stack([np.sin(G) * T * q * rib, np.sin(T * 2.6) * q * .34 * np.cos(G * .7), np.cos(G) * T * q * rib], 2).reshape(-1, 3); F = grid(6, 9); a = r.random() * 6.28; d = np.sqrt(r.random()) * reach; tone = [A(1.7, 1.62, 1.5), A(1.5, 1.2, 1.), A(.32, .34, .45)][r.integers(3)] * r.uniform(.8, 1.1); R = heading(a * 3) @ turn((1, 0, 0), r.normal(0, .3)); at = A(np.cos(a) * d, .004, np.sin(a) * d)
        s.add(P, P[:, [0, 2]], F, STONE, tone, R=R, at=at); s.add(P, P[:, [0, 2]], F[:, ::-1], STONE, tone * .8, R=R, at=at)

# ---------------------------------------------------------------- what grows, and what the tide leaves
def wrack(seed, L=1.5, W=.42, count=330):
    """A stretch of the tide line: weed in heaps, straw, sticks, shells and froth-bleached wood."""
    s = Piece(seed); r = s.r
    for _ in range(count):
        x = r.uniform(-1, 1) * L; z = r.normal(0, .5) * W * (1.1 - .5 * abs(x) / L) + .16 * np.sin(x * 2.2 + seed); a = r.random() * 6.28; b = r.normal(0, 2.4); l = r.uniform(.12, .42); t = np.linspace(0, 1, 7); g = a + b * t; heap = .11 * np.exp(-((z - .16 * np.sin(x * 2.2 + seed)) / W / .5) ** 2) * r.random(); kind = r.random(); tone = WEED[r.integers(4)] if kind < .66 else KELP[r.integers(3)] if kind < .85 else A(.62, .52, .33)
        c = np.c_[x + np.cumsum(np.cos(g)) * l / 7, heap + .012 + .02 * np.abs(np.sin(t * 7 + a)), z + np.cumsum(np.sin(g)) * l / 7]; strap(s, c, r.uniform(.006, .017) if kind < .85 else .003, tone * r.uniform(.7, 1.5), frill=.5 if kind < .85 else 0)
    for _ in range(9): x, z, a, l = r.uniform(-L, L), r.normal(0, .3) * W, r.normal(0, .7), r.uniform(.15, .6); s.bar([(x, .05, z), (x + np.cos(a) * l, .05 + r.uniform(0, .08), z + np.sin(a) * l)], .022, .02, square=2, sides=6, seg=.12, jag=(.03, .04), tone=r.uniform(.9, 1.5), rough=.004)
    shells(s, 14, W * 1.6); [small(s, (r.uniform(-L, L), 0, r.normal(0, .4)), r.uniform(.03, .08), PEBBLE[r.integers(7)], .3) for _ in range(16)]; return s
def kelp(seed):
    """Oarweed torn off and thrown up: a holdfast, a stalk and long leather straps."""
    s = Piece(seed); r = s.r; s.bar([(-.7, .04, 0), (-.3, .06, .08), (.05, .04, 0)], .035, .032, square=2, sides=8, tone=A(.42, .24, .1), rough=.004); [s.bar([(-.7, .04, 0), (-.78 - r.random() * .06, .03 + r.normal(0, .03), r.normal(0, .07))], .012, .012, square=2, sides=6, seg=.04, tone=A(.4, .25, .12)) for _ in range(14)]
    for _ in range(11): a = r.normal(0, .55); b = r.normal(0, 1.); l = r.uniform(.6, 1.35); t = np.linspace(0, 1, 16); g = a + b * t; strap(s, np.c_[.05 + np.cumsum(np.cos(g)) * l / 16, .02 + .035 * np.abs(np.sin(t * 9 + a * 5)) + .02 * r.random(), np.cumsum(np.sin(g)) * l / 16], np.interp(t, [0, .2, .7, 1], [.008, .035, .03, .01]) * r.uniform(.7, 1.3), KELP[r.integers(3)] * r.uniform(.7, 1.3), frill=.22)
    return s
def seakale(seed):
    """A rosette of thick, crinkled, grey-green leaves."""
    s = Piece(seed); r = s.r
    for i in range(26):
        a = i * 2.4 + r.normal(0, .2); l = r.uniform(.16, .36) * (1 - i / 70); up = .35 + i / 26 * .9; t, v = np.meshgrid(np.linspace(0, 1, 12), np.linspace(-1, 1, 11), indexing='ij'); wide = l * .42 * np.interp(t, [0, .3, .65, .9, 1], [.12, .3, 1, .8, .25]); rag = 1 + .16 * np.sin(t * 34 + v * 2 + a * 9) * np.abs(v); out = l * t * np.cos(up * (1 - .7 * t)); y = l * np.sin(up) * t * (1.25 - .95 * t) + .02 + wide * .35 * np.abs(v) ** 1.5 + .02 * l / .3 * np.sin(t * 25 + a) * np.abs(v) ** 2 * np.sign(v); side = v * wide * rag
        P = np.stack([np.cos(a) * out - np.sin(a) * side, y, np.sin(a) * out + np.cos(a) * side], 2).reshape(-1, 3); vein = np.exp(-(v.ravel() / .07) ** 2) + .4 * np.exp(-((((t * 6 - np.abs(v) * 1.2) % 1) - .5) / .1) ** 2).ravel(); base = [A(.34, .44, .3), A(.42, .5, .36), A(.5, .46, .24), A(.36, .28, .24)][min(3, int(r.random() ** 2 * 4))] * r.uniform(.8, 1.15); F = grid(12, 11); s.add(P, np.zeros((len(P), 2)), F, GRASS, base * (.75 + .3 * t.ravel())[:, None] * (1 + .35 * vein)[:, None])
    return s
def samphire(seed):
    """Jointed, fleshy stems that redden towards autumn, close to the mud."""
    s = Piece(seed); r = s.r
    for _ in range(46):
        a, d = r.random() * 6.28, .24 * np.sqrt(r.random()); h = r.uniform(.07, .17); p = A(np.cos(a) * d, -.01, np.sin(a) * d); lean = r.normal(0, .3, 2); tone = [A(.26, .36, .1), A(.4, .4, .12), A(.55, .2, .12), A(.45, .12, .1)][r.integers(4)] * r.uniform(.8, 1.2); top = p + A(lean[0] * h, h, lean[1] * h); s.bar([p, top], .0075, .0075, GRASS, up=(0, 0, 1), square=2, sides=5, seg=.05, rough=.001, tone=tone)
        for k in (.35, .55, .75): q = p + (top - p) * k; b = r.random() * 6.28; [s.bar([q, q + A(np.cos(b + e) * .4, .9, np.sin(b + e) * .4) * h * .42], .006, .006, GRASS, up=(0, 0, 1), square=2, sides=5, seg=.05, rough=.0008, tone=tone * 1.1) for e in (0, 3.14)]
    for k, (P, N, UV, C, F, slot) in enumerate(s.parts): s.parts[k] = (P, N, UV * 0, C, F, slot)
    return s
def docks(seed):
    """Dead stalks with seed heads, rust brown."""
    s = Piece(seed); r = s.r
    for _ in range(7):
        a, d = r.random() * 6.28, .16 * np.sqrt(r.random()); h = r.uniform(.5, 1.05); p = A(np.cos(a) * d, -.04, np.sin(a) * d); e = p + A(r.normal(0, .16), 1, r.normal(0, .16)) * h; tone = A(.42, .24, .13) * r.uniform(.7, 1.25); s.bar([p, (p + e) / 2 + r.normal(0, .02, 3), e], .009, .009, WOOD, up=(0, 0, 1), square=2, sides=6, seg=.12, tone=tone * 1.6, rough=.001)
        for k in range(26): t = r.uniform(.5, 1); q = p + (e - p) * t; b = r.random() * 6.28; strap(s, [q, q + A(np.cos(b) * .02, .02, np.sin(b) * .02), q + A(np.cos(b) * .045, .025, np.sin(b) * .045)], .008, tone * r.uniform(.8, 1.4))
        for _ in range(3): b = r.random() * 6.28; t = np.linspace(0, 1, 7); l = r.uniform(.14, .3); strap(s, np.c_[p[0] + np.cos(b) * l * t, .02 + .1 * np.sin(t * 2.6), p[2] + np.sin(b) * l * t], np.interp(t, [0, .5, 1], [.008, .035, .01]), A(.45, .3, .15) * r.uniform(.7, 1.2), frill=.35)
    return s
def drift(seed):
    """Sticks and small bleached wood, thrown together."""
    s = Piece(seed); r = s.r
    for i in range(22): l = r.uniform(.25, 1.3) * (1.5 if i < 3 else 1); q = r.uniform(.02, .06) * (2. if i < 3 else 1); a = r.normal(.3, .7); c = A(r.normal(0, .55), q * .6 + .1 * r.random() * (i > 5), r.normal(0, .3)); d = A(np.cos(a), r.normal(0, .06), np.sin(a)) * l / 2; k = A(0, r.uniform(0, .05), r.normal(0, .08)); s.bar([c - d, c + k, c + d], q, q * .9, square=2, sides=9, seg=.1, jag=(.06, .08), taper=(1.1, .6), rough=q * .16, tone=r.uniform(1.1, 1.9))
    return s

# ---------------------------------------------------------------- what the battle drops
def arrow(s, foot, way, tail, sunk=.09, whole=True):
    way = unit(A(*way)); foot = A(*foot); back = foot - way * (.7 if whole else s.r.uniform(.2, .45)); s.bar([foot + way * sunk, back], .0095, .0095, WOOD, up=(.3, .2, .9), square=2, sides=6, seg=.24, rough=.0004, tone=1.5, jag=(0, 0 if whole else .05)); side = unit(np.cross(way, A(.31, .2, .93))); other = np.cross(way, side)
    if not whole: return
    for k in range(3): q = side * np.cos(k * 2.094) + other * np.sin(k * 2.094); P = np.array([back + way * .015, back + way * .14, back + way * .115 + q * .02, back + way * .02 + q * .026]) + q * .004; F = np.array([[0, 1, 2], [0, 2, 3]]); s.add(P, np.zeros((4, 2)), F, CLOTH, tail); s.add(P, np.zeros((4, 2)), F[:, ::-1], CLOTH, tail)
def arrows(seed, count, tail):
    """A flight that came down together, so they all lean one way."""
    s = Piece(seed); r = s.r
    for _ in range(count):
        a, d = r.random() * 6.28, 1.5 * np.sqrt(r.random()); at = (np.cos(a) * d, 0, np.sin(a) * d)
        if r.random() < .76: arrow(s, at, (1, -r.uniform(.75, 1.7), r.normal(0, .12)), np.multiply(tail, r.uniform(.6, 1.1)), r.uniform(.05, .14), r.random() < .85)
        else: b = r.random() * 6.28; arrow(s, A(*at) + A(0, .012, 0), (np.cos(b), 0, np.sin(b)), np.multiply(tail, r.uniform(.5, 1)), 0, r.random() < .6)
    return s
def planks(seed, burnt=False):
    s = Piece(seed); r = s.r
    for i in range(12): l = r.uniform(.6, 2.6); a = r.normal(.2, .8); c = A(r.normal(0, .6), .04 + .045 * (i // 3) + .03 * r.random(), r.normal(0, .5)); d = A(np.cos(a), r.normal(0, .05), np.sin(a)) * l / 2; big = r.random() < .3; s.bar([c - d, c + d], .16 if big else r.uniform(.12, .24), .14 if big else .032, jag=(.22, .3), rough=.02 if burnt else .006, seg=.14, tone=A(.16, .155, .16) * r.uniform(.6, 1.5) if burnt else r.uniform(.55, 1.2))
    if burnt: [small(s, (r.normal(0, .7), 0, r.normal(0, .6)), r.uniform(.03, .1), A(.13, .13, .135), .1) for _ in range(60)]
    return s
def wheel_broken(): s = Piece(171); wheel(s, .62, (0, .1, 0), turn((1, .1, .2), 1.44), 1); r = s.r; [s.bar([(r.normal(0, .6), .03, r.normal(0, .6)), (r.normal(0, .8), .05, r.normal(0, .8))], .05, .06, jag=(.1, .16), sides=8, tone=.8) for _ in range(5)]; return s
def coil():
    s = Piece(172); t = np.linspace(0, 1, 260); a = t * 6.283 * 6.5; q = .3 - .1 * np.sin(t * 9) * t; c = np.c_[np.cos(a) * q, .02 + .035 * np.floor(t * 6.5) * (.6 + .4 * np.sin(a * 1.3)), np.sin(a) * q]; e = np.linspace(0, 1, 40); c = np.r_[c, c[-1] + np.c_[e * 1.3, -c[-1, 1] * sat(e * 5) + .015 * sat(e * 5), .3 * np.sin(e * 5)]]; s.bar(c, .034, .034, CLOTH, square=2, sides=9, seg=.035, rough=.003, tone=A(.5, .39, .25)); P, N, UV, C, F, k = s.parts[0]; lay = .72 + .4 * np.abs(np.sin((UV[:, 0] * 60 + UV[:, 1] * 30))); s.parts[0] = (P, N, UV, C * lay[:, None], F, k); return s
def cloak(seed, dye):
    """A cloak trodden into the mud, in folds, torn along the hem."""
    s = Piece(seed); r = s.r; n, m = 96, 84; u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); w = r.random(3) * 40; g = lambda k, o: fbm3(np.stack([u * k * .8 + v * k * .3, u * 0 + o, v * k * 1.6], 2) + w, 4); fold = np.abs(g(2.1, 3)) ** .7 * .11 + np.abs(g(4.6, 8)) * .045; pull = 1 - .22 * np.abs(g(1.4, 5)); edge = np.maximum(np.abs(u), np.abs(v)); hang = step(1., .82, edge); P = np.stack([u * .72 * pull + g(1.2, 11) * .16, fold * (.25 + .75 * hang) + .006, v * .56 * pull + g(1.2, 17) * .16], 2)
    ok = (edge < 1 - .34 * np.abs(noise3(np.stack([u * 5, v * 5, u * 0], 2) + w)) ** 1.4) & (noise3(np.stack([u * 4, v * 4, u * 0 + 9], 2) + w) < .68); F = grid(n, m); F = F[ok.ravel()[F].all(1)]; p = P.reshape(-1, 3); mud = step(.05, .4, fbm3(p * 4 + w, 3) + .16 - p[:, 1] * 3)[:, None]; C = A(*dye) * (.55 + 4.2 * p[:, 1:2]) * (1 - mud) + A(.12, .085, .055) * mud; N = normals(p, F); uv = np.stack([u, v], 2).reshape(-1, 2); s.add(p, uv, F, CLOTH, C, N=N); s.add(p - N * .004, uv, F[:, ::-1], CLOTH, C * .7, N=-N); return s
def clods(seed):
    """Mud thrown up by thousands of feet and hooves."""
    s = Piece(seed); r = s.r
    for _ in range(230): d = np.sqrt(r.random()) * 1.2; a = r.random() * 6.28; q = .02 + .1 * r.random() ** 3.6; small(s, (np.cos(a) * d, 0, np.sin(a) * d), q, MUD * r.uniform(.7, 1.1), r.uniform(.25, .6), 5 if q < .05 else 9)
    [strap(s, np.c_[x + np.linspace(0, np.cos(a) * .12, 4), [.01, .025, .02, .008], z + np.linspace(0, np.sin(a) * .12, 4)], .003, A(.5, .42, .22)) for x, z, a in r.uniform(-1, 1, (40, 3)) * A(1, 1, 3.14)]; return s
def shot():
    """A stone from an engine, cracked where it struck, in its own splinters."""
    s = Piece(181); r = s.r; c = cobble(5, (.3, .3, .3), .12, 26); P, N, UV, C, F, k = c.parts[0]; cut = np.maximum(0, P @ unit(A(.6, .5, .4)) - .2); P = P - unit(A(.6, .5, .4)) * (cut * .85)[:, None]; s.add(P, UV * .3, F, STONE, 1.05, at=A(0, .16, 0)); [small(s, (r.normal(0, .5), 0, r.normal(0, .5)), .03 + .13 * r.random() ** 2.5, A(1.15, 1.12, 1.05), .15, 5) for _ in range(46)]; return s
def crate():
    s = Piece(182); r = s.r; o = Piece(183); q = .42
    for ax in range(3):
        for sg in (-1, 1):
            if (ax, sg) == (1, 1): continue
            for k in np.linspace(-q, q, 6)[:-1] + q / 5:
                if r.random() < .16: continue
                a, b = [0., 0., 0.], [0., 0., 0.]; e, f = (ax + 1) % 3, (ax + 2) % 3; a[ax] = b[ax] = sg * q; a[e] = b[e] = k; a[f], b[f] = -q, q * (1 if r.random() < .8 else r.uniform(-.2, .7)); up = [0, 0, 0]; up[ax] = 1; o.bar([a, b], 2 * q / 5 - .008, .022, up=up, sides=8, jag=(0, .08), rough=.003, tone=r.uniform(.7, 1.2))
    [o.bar([(x, -q, z), (x, q, z)], .06, .06, up=(0, 0, 1), sides=8, tone=.8) for x in (-q, q) for z in (-q, q)]; s.join(o, turn((.4, 0, 1), .32), (0, .36, 0)); [s.bar([(r.normal(0, .8), .03, r.normal(0, .8)), (r.normal(0, .9), .04, r.normal(0, .9))], .14, .022, up=(0, 1, 0), jag=(.1, .1), rough=.003) for _ in range(4)]; return s

MAKE = dict(reef_a=lambda: reef(101, 4.6, 3., 1.5), reef_b=lambda: reef(102, 3.6, 2.6, 1., .2), reef_c=lambda: reef(103, 6., 3.4, 2., .13), boulder_a=lambda: boulder(5, 1., .8), boulder_b=lambda: boulder(8, 1., 1.05), boulder_c=lambda: boulder(11, 1., .6), scree_a=lambda: scree(111), scree_b=lambda: scree(112),
    pebbles_a=lambda: pebble_bed(121, 330, .1), pebbles_b=lambda: pebble_bed(122, 420, .055), pebbles_c=lambda: pebble_bed(123, 210, .15), wrack_a=lambda: wrack(131), wrack_b=lambda: wrack(132, 1.1, .6, 260), kelp=lambda: kelp(133), seakale_a=lambda: seakale(141), seakale_b=lambda: seakale(142), samphire=lambda: samphire(143), docks=lambda: docks(144), drift_a=lambda: drift(145), drift_b=lambda: drift(146),
    arrows_black=lambda: arrows(151, 17, A(.3, .1, .09)), arrows_green=lambda: arrows(152, 14, A(.55, .58, .52)), planks=lambda: planks(161), charred=lambda: planks(162, True), wheel_broken=wheel_broken, coil=coil, cloak_black=lambda: cloak(173, RED), cloak_green=lambda: cloak(174, SMOKE), cloak_dun=lambda: cloak(175, (.3, .24, .17)), clods_a=lambda: clods(176), clods_b=lambda: clods(177), shot=shot, crate=crate)
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for n in sys.argv[2:] or MAKE: MAKE[n]().save(out, n)
