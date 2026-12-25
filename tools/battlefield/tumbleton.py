"""Tumbleton and the country round it: the town's wall, gate and houses, the mill, farms, camp, trees, hedges, hay and grass. All our own designs.

  python tumbleton.py <out dir> [name ...]          needs numpy and scipy

Written like pieces.py, and from the same parts. The street side of a house, and the outside of a wall, face +z for houses and +x for walls.
"""
import os, sys
import numpy as np
from clutter import grid, small, strap
from pieces import A, CLOTH, GLOW, GRASS, IRON, PLASTER, STONE, THATCH, WOOD, Piece, barrel, core, fbm3, heading, leaf, noise3, normals, sat, spill, step, turn, unit, wheel

CHAR = A(.13, .125, .13)
# ---------------------------------------------------------------- the town's wall
def drum(s, R, y0, y1, at=(0, 0), thick=.5, high=.46, wide=.95, holes=(), wear=.028, top=None, fine=5, skip=()):
    """A round tower's face, course by course. holes: (angle, sill, half width, height)."""
    r = s.r; y = y0
    while y < y1 - .05:
        h = min(r.uniform(high * .8, high * 1.15), y1 - y); n = int(2 * np.pi * R / (wide * r.uniform(.85, 1.15))); a0 = r.random() * 6.28
        edge = a0 + 6.2832 * (np.arange(n) + r.uniform(-.16, .16, n)) / n; edge = np.r_[edge, edge[0] + 6.2832]; yc = y + h / 2
        for i in range(n):
            bits = [(edge[i], edge[i + 1])]
            for g, q, w, t in holes:
                if q < yc < q + t: v = w / R; g = g + 6.2832 * np.round((sum(bits[0]) / 2 - g) / 6.2832) if bits else g; bits = [(m, k) for b0, b1 in bits for m, k in ((b0, min(b1, g - v)), (max(b0, g + v), b1)) if (k - m) * R > .1]
            for b0, b1 in bits:
                a = (b0 + b1) / 2; c = (a + np.pi) % (2 * np.pi) - np.pi
                if top is not None and top(c, yc) < 0: continue
                s.block((at[0] + np.sin(a) * (R - thick / 2 + r.normal(0, .008)), yc, at[1] + np.cos(a) * (R - thick / 2)), (R * (b1 - b0) / 2 - .008, h / 2 - .007, thick / 2), heading(a), wear, fine, skip=skip)
        y += h
def merlons(s, spots, high=1.15, half=(.62, .24)):
    """Blocks of the parapet: (x, z, heading) of each. Some have lost their tops."""
    for x, z, a in spots:
        k = 3 if s.r.random() < .88 else 1
        for i in range(k): s.block((x, s.top + (i + .5) * high / 3, z), (half[0] * (1 if i % 2 else .98), high / 6 - .006, half[1]), heading(a), .03, 5)
        if k == 3: s.block((x, s.top + high + .06, z), (half[0] + .05, .07, half[1] + .06), heading(a), .03)
def curtain(seed, L=24., H=8., door=None):
    """A length of wall along z, with a sloping foot, slits, a walk along the top and a parapet towards the enemy."""
    s = Piece(seed); r = s.r; h = L / 2; T = 1.5; slits = [(u, 3.4, .13, 1.25) for u in (4., 12., 20.) if door is None or abs(u - 12) > .1]; holes = slits + ([(12., -.4, door[0], door[1])] if door else [])
    leaf(s, (T, -h), (T, h), .9, H, .5, (1, 0), None, holes, size=(.55, 1.25)); leaf(s, (-T, h), (-T, -h), -.8, H, .45, (-1, 0), None, [(L - u, q, w, t) for u, q, w, t in holes[len(slits):]], size=(.6, 1.4)); lo = [(12., -1.2, door[0], door[1] + .8)] if door else []
    for k in range(4): leaf(s, (T + .62 - k * .15, -h), (T + .62 - k * .15, h), -1.2 + k * .55, -.62 + k * .55, .7, (1, 0), None, lo, size=(.8, 1.5), wear=.04)
    leaf(s, (T + .12, -h), (T + .12, h), H - .3, H - .04, .7, (1, 0), size=(.8, 1.4)); y = (H - .6) / 2
    if door: [core(s, (0, y, z), (T - .45, y + .5, (h - door[0]) / 2)) for z in (-(h + door[0]) / 2, (h + door[0]) / 2)]; core(s, (0, (H + door[1]) / 2, 0), (T - .45, (H - door[1]) / 2 - .25, door[0]))
    else: core(s, (0, y, 0), (T - .45, y + .5, h))
    z = -h
    while z < h: d = min(r.uniform(.6, 1.), h - z); [s.block((x + r.normal(0, .01), H - .06 + r.normal(0, .01), z + d / 2), (.48, .1, d / 2 - .007), wear=.03) for x in (-1.05, -.1, .85)]; z += d
    leaf(s, (T, -h), (T, h), H, H + .85, .48, (1, 0), size=(.6, 1.2)); s.top = H + .85; merlons(s, [(T - .24, z, np.pi / 2) for z in np.arange(-h + 1., h - .5, 2.)]); [s.bar([(-T, H + .9, z), (-T, H + .9, z + 2.9)], .1, .11, tone=.8) for z in np.arange(-h, h - 1, 3.)]; [s.bar([(-T, H - .1, z), (-T, H + 1.0, z)], .12, .12, up=(0, 0, 1), tone=.75) for z in np.arange(-h, h, 3.)]
    return s
def cone(s, R, y, high, at=(0, 0), tone=(.34, .36, .42), lost=.008):
    """A pointed roof in rows of slates."""
    rows = int(np.hypot(R, high) / .24)
    for k in range(rows):
        t = k / rows; q = R * (1 - t) + .02; n = max(5, int(6.2832 * q / .27)); a = 6.2832 * (np.arange(n) + (k % 2) * .5) / n; shingles_at(s, np.stack([at[0] + np.sin(a) * q, np.full(n, y + high * t), at[1] + np.cos(a) * q], 1), np.stack([np.cos(a), 0 * a, -np.sin(a)], 1), np.stack([-np.sin(a) * R, np.full(n, high), -np.cos(a) * R], 1), 6.2832 * q / n * .97, .36, tone, lost)
    s.lathe([(R * .985, y - .02), (.05, y + high * .985)], WOOD, .28, 40, (at[0], 0, at[1])); s.lathe([(.04, y + high * .98), (R * .97, y - .03)], WOOD, .28, 40, (at[0], 0, at[1])); s.lathe([(.3, y + high - .55), (.1, y + high + .1), (.03, y + high + .9), (.001, y + high + 1.1)], IRON, .4, 12, (at[0], 0, at[1]))
def shingles_at(s, P, U, V, wide, long, tone, lost=.03, slot=STONE, thick=.022):
    """Overlapping slates, tiles or shakes: each a thin wedge. P: the middle of its lower edge; U across, V up the slope."""
    r = s.r; keep = r.random(len(P)) > lost; P, U, V = P[keep], unit(U[keep]), unit(V[keep]); n = len(P); N = unit(np.cross(V, U)); N = N * np.sign(N[:, 1:2] + 1e-9); w = (np.broadcast_to(wide, keep.shape)[keep] / 2 * r.uniform(.9, 1., n))[:, None]; V = unit(V + U * r.normal(0, .035, (n, 1))); lift = r.uniform(.012, .035, n)[:, None]; l = long * r.uniform(.93, 1.05, (n, 1)); q = np.stack([P - U * w + N * lift, P + U * w + N * lift, P + U * w + V * l, P - U * w + V * l], 1); top = q + N[:, None] * thick; B = np.concatenate([q, top], 1)
    F = np.array([[4, 5, 6], [4, 6, 7], [0, 4, 7], [0, 7, 3], [1, 2, 6], [1, 6, 5], [0, 1, 5], [0, 5, 4]]); a = B[0]; f = F[0]; flip = np.dot(np.cross(a[f[1]] - a[f[0]], a[f[2]] - a[f[0]]), N[0]) < 0; F = F[:, ::-1] if flip else F; X = B[:, F].reshape(-1, 3); G = np.arange(len(X)).reshape(-1, 3); nn = np.repeat(unit(np.cross(X[1::3] - X[::3], X[2::3] - X[::3])), 3, 0)
    uv = np.stack([np.einsum('ij,ij->i', X, np.repeat(U, 24, 0)), np.einsum('ij,ij->i', X, np.repeat(V, 24, 0))], 1) + np.repeat(r.random((n, 2)) * 3, 24, 0); s.add(X, uv, G, slot, np.repeat(np.multiply(tone, 1)[None] * r.uniform(.62, 1.35, (n, 1)) * r.uniform(.93, 1.07, (n, 3)), 24, 0), N=nn)
def tower_round(seed, roof):
    s = Piece(seed); r = s.r; R = 3.7; H = 11.6; drum(s, R, .6, H, holes=[(g, q, .14, 1.3) for g in (.5, 1.57, 2.6) for q in (3.2, 7.4)]); [drum(s, R + .6 - k * .15, -1.2 + k * .5, -.68 + k * .5, wide=1.2, wear=.04) for k in range(4)]; drum(s, R + .16, H - .3, H, thick=.7, wide=1.1); s.bar([(0, -1, 0), (0, H - .4, 0)], 6.2, 6.2, STONE, up=(0, 0, 1), square=2, sides=24, seg=2., tone=.35)
    drum(s, R + .1, H, H + .8); s.top = H + .8; n = 10; merlons(s, [(np.sin(a) * (R - .14), np.cos(a) * (R - .14), a) for a in 6.2832 * np.arange(n) / n], 1.2, (.6, .24)); s.bar([(0, H - .35, 0), (0, H - .02, 0)], 6.9, 6.9, WOOD, up=(0, 0, 1), square=2, sides=24, tone=.6)
    if roof: [s.bar([(np.sin(a) * 3.1, H, np.cos(a) * 3.1), (np.sin(a) * 3.1, H + 2.7, np.cos(a) * 3.1)], .2, .2, up=(0, 0, 1), tone=.55) for a in 6.2832 * np.arange(8) / 8]; cone(s, R + .55, H + 2.5, 5.2)
    return s
def painted(s, at, wide, tall, colour, face=(1, 0), seed=0, tear=.25, dense=34):
    """Hanging cloth, painted by colour(u, v), with u and v from 0 to 1. Hangs along the wall whose outside is `face`."""
    n, m = max(24, int(wide * dense)), max(36, int(tall * dense)); u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); f = A(face[0], 0, face[1]); d = A(face[1], 0, -face[0]); ph = u * wide * 12 + .9 * np.sin(u * wide * 3.1 + seed) + v * .8 + seed; lap = np.sin(ph) + .28 * np.sin(2 * ph + 1.1) + .35 * np.sin(u * wide * 5.3 - v * 2.2 + seed); deep = .3 + .7 * step(0, .55, v); fold = lap * .062 * deep + .03 + .05 * np.sin(v * tall * .8 + seed) * v
    P = A(*at) + d * ((u - .5) * wide * (1 - .07 * np.sin(v * 2.4)) + .035 * np.cos(ph) * deep)[..., None] - A(0, 1, 0) * (v * tall)[..., None] + f * (fold + .06)[..., None]; low = 1 - tear * np.abs(noise3(np.stack([u * 6 * wide, u * 0 + seed, u * 0], 2))) ** .8; ok = (v < low).ravel(); F = grid(n, m); F = F[ok[F].all(1)]; p = P.reshape(-1, 3); N = normals(p, F); C = colour(u, v).reshape(-1, 3) * (.8 + .2 * lap * deep).reshape(-1, 1) * (1 - .3 * v.reshape(-1, 1) ** 3); uv = np.stack([u * wide, v * tall], 2).reshape(-1, 2) * 0 + np.stack([u * 0, v * tall], 2).reshape(-1, 2); s.add(p, uv, F, CLOTH, C, N=N); s.add(p - N * .004, uv, F[:, ::-1], CLOTH, C * .8, N=-N); return s
def caltrops(u, v):
    """House Footly: silver caltrops scattered on black."""
    C = np.zeros(u.shape + (3,)) + A(.022, .021, .024)
    for i in range(5):
        for j in range(8):
            x, y = (u - (i + .5 + .5 * (j % 2)) / 5) * 1.6, (v - (j + .5) / 8) * 4.4; a = np.arctan2(y, x) + i; d = np.hypot(x, y); C = np.where((d < .025 + .085 * np.abs(np.cos(a * 1.5)) ** 6)[..., None], A(.62, .64, .68), C)
    return C
def hightower(u, v):
    """House Hightower: a white tower, topped with flames, on smoke grey."""
    x, y = (u - .5) * 2, v * 2.4 - .1; C = np.zeros(u.shape + (3,)) + A(.3, .33, .36); body = (np.abs(x) < .2 + .1 * step(1.2, 2., y)) & (y > .82) & (y < 2.0); cap = (np.abs(x) < .32) & (y > .72) & (y < .88) & ~((np.abs((x * 4.7 + .5) % 1 - .5) > .3) & (y < .78)); foot = (np.abs(x) < .46) & (y > 1.96) & (y < 2.08); win = (np.abs(x) < .045) & ((np.abs(y - 1.15) < .08) | (np.abs(y - 1.55) < .08)); C = np.where(((body | cap | foot) & ~win)[..., None], A(1.25, 1.24, 1.18), C)
    for q, h in ((-.17, .3), (0, .5), (.17, .34)): C = np.where(((np.abs(x - q - .05 * np.sin(y * 14 + q * 9)) < .085 * sat((y - .72 + h) / h * 1.5) * sat((.74 - y) / .1)) & (y < .73))[..., None], A(1.5, .62, .12), C)
    return C
def gatehouse():
    s = Piece(203); r = s.r; H = 12.8; R = 3.5
    for sg in (-1, 1): at = (1.4, sg * 6.4); drum(s, R, .6, H, at, holes=[(g, q, .14, 1.3) for g in (.6, 1.57, 2.5) for q in (3.2, 8.2)]); [drum(s, R + .6 - k * .15, -1.2 + k * .5, -.68 + k * .5, at, wide=1.2, wear=.04) for k in range(4)]; drum(s, R + .16, H - .3, H, at, .7, wide=1.1); s.bar([(at[0], -1, at[1]), (at[0], H - .1, at[1])], 5.8, 5.8, STONE, up=(0, 0, 1), square=2, sides=24, seg=2., tone=.35); drum(s, R + .1, H, H + .8, at); s.top = H + .8; merlons(s, [(at[0] + np.sin(a) * (R - .14), at[1] + np.cos(a) * (R - .14), a) for a in 6.2832 * np.arange(10) / 10], 1.2, (.55, .24)); cone(s, R + .5, H + 2.4, 5.4, at); [s.bar([(at[0] + np.sin(a) * 2.9, H, at[1] + np.cos(a) * 2.9), (at[0] + np.sin(a) * 2.9, H + 2.6, at[1] + np.cos(a) * 2.9)], .2, .2, up=(0, 0, 1), tone=.55) for a in 6.2832 * np.arange(8) / 8]
    arch = [(3.6, -.5, 1.9, 5.)]; leaf(s, (2.4, -3.6), (2.4, 3.6), -.8, 10.4, .6, (1, 0), None, arch); leaf(s, (-3.4, 3.6), (-3.4, -3.6), -.8, 10.4, .5, (-1, 0), None, arch); [core(s, (-.5, 2.2, sg * 2.8), (2.7, 3.2, .85)) for sg in (-1, 1)]; core(s, (-.5, 7.6, 0), (2.7, 2.8, 3.5)); s.top = 10.4; merlons(s, [(2.1, z, np.pi / 2) for z in (-2.4, -.8, .8, 2.4)])
    for z in np.arange(-1.82, 1.9, .28): s.bar([(1.35, -.5, z), (1.35, 4.6, z)], .27, .12, up=(1, 0, 0), tone=r.uniform(.5, .8), rough=.008)
    [s.bar([(1.44, y, -1.85), (1.44, y, 1.85)], .13, .03, IRON, up=(1, 0, 0), tone=.45) for y in (.4, 1.6, 2.8, 3.9)]; [s.lathe([(.055, 0), (.04, .035), (.001, .05)], IRON, .5, 8, (1.46, y, z), turn((0, 0, 1), -1.57)) for y in (.4, 1.6, 2.8, 3.9) for z in np.arange(-1.7, 1.8, .28)]
    for z in np.arange(-1.7, 1.8, .42): s.bar([(1.95, 3.5, z), (1.95, 5.6, z)], .07, .07, IRON, up=(1, 0, 0), tone=.4, taper=(.3, 1))
    for y in (3.9, 4.3, 4.7): s.bar([(1.95, y, -1.8), (1.95, y, 1.8)], .06, .06, IRON, tone=.4)
    painted(s, (2.52, 9.6, 0), 1.7, 3.4, caltrops, seed=2); [painted(s, (5.05, 10.8, sg * 6.4), 1.5, 4.6, caltrops, seed=3 + sg) for sg in (-1, 1)]; return s
def postern():
    s = curtain(204, door=(.72, 2.5)); o = Piece(205); [o.bar([(0, 0, z), (0, 2.35, z)], .2, .07, up=(1, 0, 0), tone=.7) for z in np.arange(.1, 1.4, .205)]; [o.bar([(.05, y, .02), (.05, y, 1.3)], .08, .02, IRON, up=(1, 0, 0), tone=.45) for y in (.4, 1.9)]; return s.join(o, heading(1.15), (1.62, -.35, -.7))      # standing open: the Winter Wolves have gone out by it

# ---------------------------------------------------------------- houses
def panel(s, o, du, dv, tone, slot=PLASTER, bulge=.012, cell=.16):
    """A patch of limewashed daub, not quite flat."""
    o, du, dv = A(*o), A(*du), A(*dv); n, m = max(2, int(np.linalg.norm(du) / cell) + 1), max(2, int(np.linalg.norm(dv) / cell) + 1); u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); N = unit(np.cross(du, dv)); P = (o + du * u[..., None] + dv * v[..., None]).reshape(-1, 3); w = s.r.random(3) * 40; P = P + N * (fbm3(P * 1.6 + w, 3) * bulge)[:, None]; F = grid(n, m); F = F if np.dot(np.cross(P[F[0, 1]] - P[F[0, 0]], P[F[0, 2]] - P[F[0, 0]]), N) > 0 else F[:, ::-1]; e = unit(du); f = unit(dv); C = np.multiply(tone, 1) * (1 + .1 * fbm3(P * .9 + w, 3))[:, None]; return s.add(P, np.stack([P @ e, P @ f], 1) + s.r.random(2) * 2, F, slot, C)
def window(s, c, e, out, wide, high, lit=None):
    lit = s.r.random() < getattr(s, 'glow', 0) if lit is None else lit
    c, e, out = A(*c), A(*e), A(*out); up = A(0, 1, 0); panel(s, c - e * wide / 2 - out * .09, e * wide, up * high, A(.035, .035, .04) if not lit else A(1.9, 1.1, .4), GLOW if lit else WOOD, 0, .5)
    for a in (-1, 1): s.bar([c + e * a * wide / 2, c + e * a * wide / 2 + up * high], .07, .12, up=out, sides=8, tone=.55)
    for y in (0, high): s.bar([c - e * (wide / 2 + .05) + up * y, c + e * (wide / 2 + .05) + up * y], .1, .14, up=out, sides=8, tone=.55)
    for a in np.linspace(-.5, .5, 4)[1:-1]: s.bar([c + e * a * wide - out * .04, c + e * a * wide - out * .04 + up * high], .035, .035, up=out, sides=6, tone=.5)
    for a in (-1, 1):
        g = s.r.uniform(.1, 1.2) if s.r.random() < .8 else 2.6; q = e * a * np.cos(g) + out * np.sin(g); h = c + e * a * (wide / 2 + .04) + out * .05; tone = s.r.uniform(.55, .95); [s.bar([h + q * (k + .5) * wide / 8 - up * .02, h + q * (k + .5) * wide / 8 + up * (high + .02)], wide / 8 - .006, .024, up=np.cross(q, up), sides=6, tone=tone) for k in range(4)]; [s.bar([h + up * y, h + q * wide / 2 + up * y], .06, .035, up=np.cross(q, up), sides=6, tone=tone * .8) for y in (.12, high - .12)]
def frame(s, a, b, y, high, out, front, tone, oak, burnt=0., door=False):
    """One storey's wall, from a to b: oak posts and rails, limewash between, with windows, doors and braces."""
    r = s.r; a, b = A(a[0], y, a[1]), A(b[0], y, b[1]); L = np.linalg.norm(b - a); e = (b - a) / L; out = A(out[0], 0, out[1]); up = A(0, 1, 0); n = max(2, int(round(L / 1.45))); w = L / n; way = n // 2 if door else -1; gone = lambda k: burnt and r.random() < burnt
    for k in range(n + 1): lost = gone(k) and 0 < k < n; s.bar([a + e * k * w, a + e * k * w + up * high * (r.uniform(.3, .8) if lost else 1)], .2, .2, up=out, jag=(0, .3 if lost else 0), tone=oak * r.uniform(.75, 1.2), rough=.008, sides=8)
    for q in (0, high): s.bar([a - e * .08 + up * q + out * .02, b + e * .08 + up * q + out * .02], .2, .22, up=out, tone=oak * r.uniform(.8, 1.15), rough=.008, sides=8)
    for k in range(n):
        p = a + e * k * w; mid = high * r.uniform(.42, .5); isdoor = k == way; win = not isdoor and r.random() < (.62 if front else .24)
        if isdoor:
            lintel = 2.05; [s.bar([p + e * (.1 + (i + .5) * (w - .2) / 6) - out * .05, p + e * (.1 + (i + .5) * (w - .2) / 6) - out * .05 + up * lintel], (w - .2) / 6 - .005, .05, up=out, sides=6, tone=r.uniform(.5, .75)) for i in range(6)]; [s.bar([p + e * .12 + up * q, p + e * (w - .12) + up * q], .06, .02, IRON, up=out, sides=6, tone=.4) for q in (.4, 1.6)]; s.bar([p + up * lintel, p + e * w + up * lintel], .16, .2, up=out, sides=8, tone=oak); panel(s, p + up * lintel, e * w, up * (high - lintel), tone); s.block(p + e * w / 2 + out * .35 - up * .1, (w * .55, .1, .3), wear=.04); continue
        s.bar([p + up * mid, p + e * w + up * mid], .14, .15, up=out, tone=oak, rough=.007, sides=8)
        if gone(k): continue
        if win: ww, wh = w * .62, high - mid - .5; c = p + e * w / 2 + up * (mid + .12); panel(s, p + up * mid, e * (w - ww) / 2, up * (high - mid), tone); panel(s, p + e * (w + ww) / 2 + up * mid, e * (w - ww) / 2, up * (high - mid), tone); panel(s, p + e * (w - ww) / 2 + up * (mid + .12 + wh), e * ww, up * (high - mid - .12 - wh), tone); panel(s, p + e * (w - ww) / 2 + up * mid, e * ww, up * .12, tone); window(s, c, e, out, ww, wh)
        else: panel(s, p + up * mid, e * w, up * (high - mid), tone)
        panel(s, p, e * w, up * mid, tone)
        if not win and r.random() < .55: f = r.random() < .5; s.bar([p + e * (w if f else 0) + up * .1, p + e * (0 if f else w) + up * (high if r.random() < .5 else mid)], .14, .13, up=out, tone=oak, rough=.007, sides=8)
def thatch(s, L, half, y, rise, burnt=False, over=.45):
    """A thick straw roof along z, combed downwards, ragged at the eaves and humped where it has been mended."""
    r = s.r; n, m = int((L + 2 * over) / .11), int(np.hypot(half + over, rise) * 2 / .1); z, t = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); Z = z * (L / 2 + over); k = (half + over) / half; w = r.random(3) * 50; q = lambda f, a=1.: fbm3(np.stack([Z * f, t * f * 4 * a, t * 0], 2) + w, 3); X = t * half * k; Y = y + rise - np.sqrt(t * t + .004) * rise * k; nrm = unit(np.stack([np.sign(t) * rise * sat(np.abs(t) * 9), np.full_like(t, half), t * 0], 2)); th = .34 + q(.5) * .16 + np.abs(noise3(np.stack([Z * 16, t * 3, t * 0], 2) + w)) * .035 + .09 * np.exp(-(t / .07) ** 2); O = np.stack([X, Y, Z + z * .05 * q(2.)], 2)
    edge = step(1., .955, np.abs(t)) ** .5 * step(1., .985, np.abs(z)) ** .5; T = O + nrm * (th * (.25 + .75 * edge))[..., None] - A(0, 1, 0) * (.12 * (np.abs(noise3(np.stack([Z * 9, np.sign(t), t * 0], 2) + w)) * step(.93, 1., np.abs(t))))[..., None]; ladder = (np.abs(np.abs(t) - .13) < .012) | (np.abs(np.abs(t) - .045) < .01)
    P = T.reshape(-1, 3); F = grid(n, m); F = F if np.cross(P[F[0, 1]] - P[F[0, 0]], P[F[0, 2]] - P[F[0, 0]])[1] > 0 else F[:, ::-1]; C = (A(.82, .76, .62) * (1 + .3 * q(.7) + .16 * q(4., 3.))[..., None] * np.where(ladder, .6, 1.)[..., None]); moss = step(.05, .4, q(1.1))[..., None] * .5; C = C * (1 - moss) + A(.38, .44, .2) * moss; s.add(P, np.stack([Z, np.abs(t) * np.hypot(half * k, rise * k)], 2).reshape(-1, 2), F, THATCH, C.reshape(-1, 3)); U = O.reshape(-1, 3); s.add(U, np.stack([Z, t * half], 2).reshape(-1, 2), F[:, ::-1], THATCH, .4)
    for a in (-1, 1): e = np.stack([T[0 if a < 0 else -1], O[0 if a < 0 else -1]], 1).reshape(-1, 3); G = grid(m, 2); G = G if (np.cross(e[G[m, 1]] - e[G[m, 0]], e[G[m, 2]] - e[G[m, 0]])[2] * a) > 0 else G[:, ::-1]; s.add(e, e[:, [0, 1]], G, THATCH, .7)
    for a in (0, m - 1): e = np.stack([T[:, a], O[:, a]], 1).reshape(-1, 3); G = grid(n, 2); g = np.cross(e[G[n, 1]] - e[G[n, 0]], e[G[n, 2]] - e[G[n, 0]]); G = G if g[0] * (1 if a else -1) > 0 or abs(g[0]) < 1e-6 else G[:, ::-1]; s.add(e, e[:, [2, 1]], G, THATCH, .62)
def tiled(s, L, half, y, rise, tone, over=.35, lost=.02, slot=STONE):
    for sg in (-1, 1):
        k = (half + over) / half; run = np.hypot(half * k, rise * k); rows = int(run / .23); cols = int((L + 2 * over) / .2); v, u = np.meshgrid(np.arange(rows) / rows, np.arange(cols), indexing='ij'); z = ((u + .5 * (np.arange(rows)[:, None] % 2)) / cols - .5) * (L + 2 * over); sag = .07 * np.sin((z / L + .5) * np.pi) * (1 - np.abs(v - .5)); P = np.stack([sg * half * k * (1 - v), y + rise - rise * k * (1 - v) - sag, z], 2).reshape(-1, 3); n = len(P); shingles_at(s, P, np.tile(A(0, 0, 1), (n, 1)), np.tile(A(-sg * half, rise, 0), (n, 1)), .19, .34, tone, lost, slot); d = A(-sg * half * .985, rise * .985, 0); panel(s, (sg * half * k * .99, y + rise - rise * k - .02, -L / 2 - over * .9), (0, 0, L + 1.8 * over), d * k, .3, WOOD, 0, 1.)
    for z in np.arange(-L / 2 - over, L / 2 + over, .36): s.lathe([(.13, 0), (.15, .4)], slot, np.multiply(tone, s.r.uniform(.7, 1.2)), 10, (0, y + rise - .04, z), turn((1, 0, 0), np.pi / 2), span=np.pi * 2)
def gable(s, half, y, rise, z, tone, oak, sg):
    """The triangle under a roof's end."""
    n = 9; x = np.linspace(-half, half, n * 2 + 1); top = y + rise * (1 - np.abs(x) / half); P = np.r_[np.c_[x, np.full(len(x), y), np.full(len(x), z)], np.c_[x, top, np.full(len(x), z)]]; F = np.array([[i, i + 1, i + 1 + len(x)] for i in range(len(x) - 1)] + [[i, i + 1 + len(x), i + len(x)] for i in range(len(x) - 1)]); F = F if sg > 0 else F[:, ::-1]; s.add(P, P[:, :2], F, PLASTER, tone); o = (0, 0, sg)
    [s.bar([(q, y, z), (q, y + rise * (1 - abs(q) / half) - .08, z)], .16, .16, up=o, tone=oak, sides=8) for q in np.linspace(-half, half, max(3, int(half * 1.4) * 2 + 1))[1:-1]]; [s.bar([(-a * half, y, z + sg * .03), (0, y + rise, z + sg * .03)], .17, .22, up=o, tone=oak, sides=8) for a in (-1, 1)]; q = y + rise * .45; s.bar([(-half * .55, q, z), (half * .55, q, z)], .16, .17, up=o, tone=oak, sides=8)
def chimney(s, x, z, y0, y1): [s.block((x + s.r.normal(0, .01), y, z), (.42, .14, .36), wear=.035) for y in np.arange(y0, y1, .29)]; s.block((x, y1, z), (.52, .08, .46), wear=.03); s.lathe([(.14, 0), (.17, .3), (.13, .32), (.1, .02)], STONE, A(1., .55, .4), 12, (x, y1 + .05, z))
LIMES = [A(1.0, .96, .86), A(1.0, .88, .66), A(.98, .78, .62), A(.84, .8, .74), A(1.04, 1.0, .94)]
def house(seed, W=6.2, D=9., storeys=2, roof='tile', burnt=0., lime=0, clay=(.95, .46, .3)):
    """A town house, end on to the street, each floor stepping out over the one below."""
    s = Piece(seed); r = s.r; tone = LIMES[lime] if not burnt else LIMES[lime] * .42; oak = r.uniform(.38, .6) if not burnt else .17; h, d = W / 2, D / 2
    for a, b, o in (((-h, d), (h, d), (0, 1)), ((h, d), (h, -d), (1, 0)), ((h, -d), (-h, -d), (0, -1)), ((-h, -d), (-h, d), (-1, 0))): leaf(s, A(*a) * 1.02, A(*b) * 1.02, -.8, .42, .34, o, size=(.35, .75), wear=.035)
    y = .5; front = d; high = [2.45, 2.3, 2.15]
    for f in range(storeys):
        if burnt and f == storeys - 1 and storeys > 1: B = min(.85, burnt * 1.6)
        else: B = burnt
        frame(s, (-h, front), (h, front), y, high[f], (0, 1), True, tone, oak, B, f == 0); frame(s, (h, front), (h, -d), y, high[f], (1, 0), False, tone, oak, B); frame(s, (h, -d), (-h, -d), y, high[f], (0, -1), False, tone, oak, B, f == 0 and r.random() < .5); frame(s, (-h, -d), (-h, front), y, high[f], (-1, 0), False, tone, oak, B); y += high[f]
        if f < storeys - 1:
            j = .42; [s.bar([(x, y - .02, front - .6), (x, y + .02, front + j + .1)], .15, .17, tone=oak, sides=8) for x in np.linspace(-h + .15, h - .15, 7)]; [s.bar([(x, y - .62, front + .08), (x, y - .06, front + j - .02)], .12, .12, up=(1, 0, 0), tone=oak, sides=8) for x in (-h + .05, 0, h - .05)]; front += j; y += .12
        if not burnt: panel(s, (-h, y - .1, -d), (2 * h, 0, 0), (0, 0, d + front), .25, WOOD, 0, 2.)
    L = d + front; mid = (front - d) / 2; rise = h * r.uniform(1.12, 1.35); o = Piece(seed + 500)
    if burnt:
        for z in np.arange(-L / 2, L / 2, .75):
            for sg in (-1, 1): c = r.uniform(.25, 1.05); c < 1 and r.random() < .85 and o.bar([(sg * h, y, z), (sg * h * (1 - c), y + rise * c, z + r.normal(0, .06))], .13, .16, up=(0, 0, 1), jag=(0, .4), tone=.15, rough=.02)
        o.bar([(0, y + rise, -L / 2), (.05, y + rise - .2, L * .1)], .16, .2, jag=(0, .6), tone=.14, rough=.02); [o.bar([(r.uniform(-h, h) * .8, r.uniform(.4, 1.), r.uniform(-L, L) * .4), (r.uniform(-h, h), r.uniform(.6, 2.6), r.uniform(-L, L) * .45)], .15, .16, jag=(.2, .4), tone=.14, rough=.02) for _ in range(16)]; f = Piece(seed + 700); spill(f, 90, min(h, d) * .95, .08, .34, slot=PLASTER); f.parts = [(P, N, U, C * .3, F, k) for P, N, U, C, F, k in f.parts]; s.join(f, at=(0, .3, 0))
    else:
        (thatch(o, L, h, y, rise) if roof == 'thatch' else tiled(o, L, h, y, rise, clay)); [gable(o, h, y, rise - .03, sg * L / 2, tone, oak, sg) for sg in (-1, 1)]; window(o, (0, y + .35, L / 2 + .04), (1, 0, 0), (0, 0, 1), .72, .85); chimney(o, h * .5, -L * .22, y + rise * .3, y + rise + .55)
        for sg in (-1, 1): [o.bar([(q * (h + .28), y - .28 * rise / h, sg * (L / 2 + .3)), (0, y + rise, sg * (L / 2 + .3))], .05, .24, up=(0, 0, 1), tone=oak, sides=8) for q in (-1, 1)] if roof != 'thatch' else None
    s.join(o, at=(0, 0, mid)); return s
def barn(seed, burnt):
    """A long boarded barn, its great doors half open."""
    s = Piece(seed); r = s.r; h, d, H = 3.2, 6.4, 3.; ok = .8 if not burnt else .16
    for a, b, o in (((-h, d), (h, d), (0, 1)), ((h, d), (h, -d), (1, 0)), ((h, -d), (-h, -d), (0, -1)), ((-h, -d), (-h, d), (-1, 0))):
        leaf(s, A(*a) * 1.02, A(*b) * 1.02, -.8, .4, .34, o, size=(.35, .75), wear=.035); a, b = A(*a), A(*b); L = np.linalg.norm(b - a); e = (b - a) / L
        for u in np.arange(.11, L, .225):
            p = a + e * u; gate = o[1] == 1 and abs(u - L / 2) < 1.3
            if gate or r.random() < (.45 if burnt else .02): continue
            t = H * (r.uniform(.25, 1) if burnt else 1); s.bar([(p[0], .4, p[1]), (p[0], .4 + t, p[1])], .215, .035, up=(o[0], 0, o[1]), jag=(0, .3 if burnt else 0), sides=6, tone=ok * r.uniform(.7, 1.3), rough=.01 if burnt else .004)
        for u in np.arange(0, L + .1, L / 4 if L > 8 else L / 2): p = a + e * u; s.bar([(p[0], .3, p[1]), (p[0], H + .4, p[1])], .24, .24, up=(o[0], 0, o[1]), sides=8, tone=ok * .8)
        s.bar([(a[0], H + .4, a[1]), (b[0], H + .4, b[1])], .22, .24, sides=8, tone=ok * .8, jag=(.2, .4) if burnt else (0, 0))
    if burnt:
        for z in np.linspace(-d, d, 12):
            for sg in (-1, 1): c = r.uniform(.3, 1.05); r.random() < .8 and s.bar([(sg * h, H + .4, z), (sg * h * (1 - c), H + .4 + 3.6 * c, z + r.normal(0, .08))], .15, .18, up=(0, 0, 1), jag=(0, .4), tone=.15, rough=.02)
        [s.bar([(r.uniform(-h, h) * .9, .1, r.uniform(-d, d) * .9), (r.uniform(-h, h), r.uniform(.2, 1.6), r.uniform(-d, d))], .16, .17, jag=(.3, .4), tone=.14, rough=.02) for _ in range(26)]
    else: thatch(s, 2 * d, h, H + .45, 3.6); [gable(s, h, H + .4, 3.55, sg * d, LIMES[3], ok * .7, sg) for sg in (-1, 1)]
    return s
def windmill():
    """A post mill: a boarded house balanced on one great post, turned to the wind by the tail beam."""
    s = Piece(241); r = s.r; [s.block((np.cos(a) * 2.9, .1, np.sin(a) * 2.9), (.55, .75, .5), heading(-a), .05, 7) for a in (0, 1.571, 3.142, 4.712)]; [s.bar([(-3.1 * c, 1.0 + .3 * q, -3.1 * d), (3.1 * c, 1.0 + .3 * q, 3.1 * d)], .36, .36, tone=.6) for q, (c, d) in enumerate(((1, 0), (0, 1)))]; s.bar([(0, .9, 0), (0, 5.2, 0)], .72, .72, up=(0, 0, 1), sides=12, tone=.6); [s.bar([(np.cos(a) * 2.6, 1.15, np.sin(a) * 2.6), (np.cos(a) * .3, 3.7, np.sin(a) * .3)], .28, .28, tone=.6) for a in (0, 1.571, 3.142, 4.712)]
    o = Piece(242); hx, hz, y0, y1 = 2.5, 1.75, 0., 5.0
    for e, p, out, L in ((A(1, 0, 0), A(-hx, 0, hz), A(0, 0, 1), 2 * hx), (A(-1, 0, 0), A(hx, 0, -hz), A(0, 0, -1), 2 * hx), (A(0, 0, -1), A(hx, 0, hz), A(1, 0, 0), 2 * hz), (A(0, 0, 1), A(-hx, 0, -hz), A(-1, 0, 0), 2 * hz)):
        for y in np.arange(y0, y1, .2): r.random() > .015 and o.bar([p + A(0, y, 0) + out * .02 - e * .03, p + e * (L + .03) + A(0, y + r.normal(0, .008), 0) + out * .02], .035, .225, up=(0, 1, 0), sides=6, seg=.7, tone=r.uniform(.75, 1.35), rough=.004)
        o.bar([p, p + A(0, y1, 0)], .2, .2, up=out, tone=.7)
    t = Piece(243); tiled(t, 2 * hx, hz + .1, y1, 1.9, (1.25, 1.1, .92), .3, .03, WOOD); [gable(t, hz, y1, 1.8, sg * hx, A(.5, .42, .32), .6, sg) for sg in (-1, 1)]; o.join(t, heading(np.pi / 2)); window(o, (.6, 2.9, hz + .06), (1, 0, 0), (0, 0, 1), .6, .8); window(o, (-hx - .06, 3., .1), (0, 0, 1), (-1, 0, 0), .6, .8)
    hub = A(hx + .75, 4.55, 0); o.bar([(hx - 1.5, 4.45, 0), hub + A(.2, 0, 0)], .5, .5, up=(0, 0, 1), square=2, sides=14, tone=.55)
    for k in range(4):
        a = .42 + k * np.pi / 2; d = A(0, np.sin(a), np.cos(a)); q = A(0, np.cos(a), -np.sin(a)); f = A(1, 0, 0); at = hub + f * (.1 if k % 2 else -.12); o.bar([at, at + d * 7.6], .2, .24, up=f, tone=.7, taper=(1.1, .5)); lost = k == 2; end = 5.2 if lost else 7.4
        for t in np.arange(1.5, end, .42): r.random() > (.3 if lost else .04) and o.bar([at + d * t - q * .28, at + d * t + q * 1.55 + f * .1 * (1 - t / 8)], .045, .045, up=f, sides=6, tone=r.uniform(.7, 1.1), jag=(0, .06))
        for u in (-.25, .6, 1.5): o.bar([at + d * 1.4 + q * u, at + d * end + q * u], .045, .05, up=f, sides=6, tone=.85, jag=(0, .1))
        if not lost: g = Piece(250 + k); painted(g, (0, 0, 0), 1.45, 5.2, lambda u, v: np.zeros(u.shape + (3,)) + A(.92, .86, .72), seed=k, tear=.5); M = np.stack([f, d * -1 * -1 * 0 - d * -1, np.cross(f, d)], 1); o.join(g, np.stack([f, -d, np.cross(f, -d)], 1), at + d * 1.6 + q * .72 + f * .05)
    o.bar([(-hx, .3, 0), (-hx - 3., -1.5, .1), (-hx - 6., -3.3, .1)], .2, .22, tone=.7); [o.bar([(-hx - .2 - i * .42, -.12 - i * .27, -.45), (-hx - .2 - i * .42, -.12 - i * .27, .45)], .22, .05, sides=6, tone=.9) for i in range(13)]; [o.bar([(-hx, 0, z), (-hx - 5.6, -3.6, z)], .07, .2, tone=.8) for z in (-.48, .48)]; s.join(o, heading(.0), (0, 3.7, 0)); return s
def keep():
    """The castle's great tower: small and stout, older than the town."""
    s = Piece(231); r = s.r; W, H = 7.5, 19.; sides = (((-W, W), (W, W), (0, 1)), ((W, W), (W, -W), (1, 0)), ((W, -W), (-W, -W), (0, -1)), ((-W, -W), (-W, W), (-1, 0)))
    for k, (a, b, o) in enumerate(sides):
        holes = [(u, q, .3, 1.9) for u in (3.6, 7.5, 11.4) for q in (6.4, 12.)] + ([(7.5, -.4, 1.1, 3.4)] if k == 1 else []); leaf(s, a, b, -1.4, H, .55, o, None, holes, size=(.7, 1.5), wear=.03); [leaf(s, A(*a) * q, A(*b) * q, y, y + .34, .6, o, size=(.9, 1.6)) for q, y in ((1.02, 5.2), (1.02, 11.), (1.03, H - .4))]
        d = unit(A(*b) - A(*a)); n = A(*o); s.top = H + .8; leaf(s, a, b, H, H + .8, .5, o, size=(.7, 1.3)); merlons(s, [tuple(A(*a) + d * u - n * .25) + (np.arctan2(o[0], o[1]),) for u in np.arange(1., 2 * W, 1.86)])
        for u in (0., 5.5, 9.5, 15.): p = A(*a) + d * u + n * .25; [s.block((p[0], y, p[1]), (.6, .42, .42), heading(np.arctan2(o[0], o[1])), .035) for y in np.arange(-1.2, H - .6, .86)]
    core(s, (0, H / 2 - .6, 0), (W - .5, H / 2, W - .5)); t = Piece(232); tiled(t, 12., 5.6, 0, 4.4, (.34, .36, .42), .2); [gable(t, 5.6, 0, 4.3, sg * 6., LIMES[3], .5, sg) for sg in (-1, 1)]; s.join(t, at=(0, H + .1, 0)); [drum(s, 2.1, -1., H + 4., (x, z), .45, wide=.8) for x, z in ((-W, -W),)]; cone(s, 2.6, H + 4., 4.6, (-W, -W)); s.bar([(-W, -1, -W), (-W, H + 3.9, -W)], 3.2, 3.2, STONE, up=(0, 0, 1), square=2, sides=16, seg=3, tone=.35); painted(s, (W + .05, 16.6, 0), 2.4, 6.4, caltrops, seed=9); return s
def sept():
    """The town's sept: seven-sided, for the Seven, under a slate spire."""
    s = Piece(235); R = 6.4; H = 7.2
    for k in range(7):
        a, b = (6.2832 * (k + q) / 7 for q in (-.5, .5)); p, q = (A(np.sin(g) * R, np.cos(g) * R) for g in (a, b)); m = (a + b) / 2; o = (np.sin(m), np.cos(m)); L = np.linalg.norm(q - p); leaf(s, p, q, -.8, H, .5, o, None, [(L / 2, 0 if k == 0 else 2.2, .95 if k == 0 else .55, 3.2 if k == 0 else 3.4)], size=(.5, 1.1)); leaf(s, p * 1.03, q * 1.03, H - .3, H, .6, o, size=(.8, 1.3)); [s.block((p[0] * 1.05, y, p[1] * 1.05), (.5, .3, .6), heading(a), .03) for y in np.arange(-.6, H - .8, .62)]
    s.bar([(0, -.5, 0), (0, H - .1, 0)], 11.2, 11.2, STONE, up=(0, 0, 1), square=2, sides=7, seg=3., tone=.16); cone(s, R + .5, H, 11.); return s

# ---------------------------------------------------------------- the camp
def _canvas(s, p, u, v, tone, reverse=False):
    """Cut each gore separately so the dye stops at the raised seams."""
    f = grid(*p.shape[:2])
    if reverse:
        f = f[:, ::-1]
    p = p.reshape(-1, 3)
    uv = np.stack([u, v], -1).reshape(-1, 2)
    n = normals(p, f)
    stain = fbm3(p * 2.7, 3)
    dirt = step(.48 + .22 * stain, .01, p[:, 1])
    c = np.broadcast_to(tone, (*u.shape, 3)).reshape(-1, 3)
    c = c * (1 + .24 * stain)[:, None] * (1 - dirt[:, None] * A(.48, .55, .63))
    s.add(p, uv, f, CLOTH, c, N=n)
    s.add(p - n * .003, uv, f[:, ::-1], CLOTH, c * .43, N=-n)


def _guy(s, start, offset):
    foot = start * A(1, 0, 1) + offset
    lean = unit(offset) * .065
    knot = foot + A(0, .125, 0)
    s.bar([foot - lean - A(0, .1, 0), knot + lean * .5 + A(0, .09, 0)],
          .053, .053, up=(1, 0, 0), sides=6, square=2, rough=.005, tone=.78)
    cord = A(.61, .46, .27)
    mid = (start + knot) * .5 - A(0, .035, 0)
    s.bar([start, mid, knot], .018, .018, CLOTH, sides=5, square=2, rough=.001, tone=cord)
    s.bar([knot - A(0, .021, 0), knot + A(0, .021, 0)], .068, .068, CLOTH,
          up=(1, 0, 0), sides=7, square=2, rough=.002, tone=cord)


def _streamer(s, x, green):
    u, v = np.meshgrid(np.linspace(0, 1, 41), np.linspace(0, 1, 9))
    t = u * (1 - .21 * (1 - abs(v * 2 - 1)) * u)
    wave = np.sin(9 * t + .5 * v + x)
    p = np.stack([x + 1.75 * t, 4.81 - .36 * v * (1 - .57 * t) - .22 * t + .09 * wave * t,
                  t * (.18 * wave + .27)], -1)
    _canvas(s, p, 1.75 * t, v * .36, np.where((abs(v - .5) < .17)[..., None],
                                              A(1.12, .74, .23), green), True)


def pavilion(seed, a, b):
    """A two-mast striped marquee, or a shorter single-mast bell tent."""
    s = Piece(seed)
    command = seed not in (253, 363)
    if seed == 361:  # The siege catalogue still passes the old red livery.
        a, b = (.048, .235, .155), (1.12, 1.04, .84)
    green, linen = A(*a), A(*b)
    span, radius, eave, peak = (.88, 1.94, 2.15, 4.24) if command else (0., 1.45, 1.34, 2.17)
    gold = A(.96, .61, .19)
    # Two semicircular ends joined by straight bays. Each bay runs from
    # the ridge to the eaves, with a separate skirt and pointed valance.
    bays = []
    for sign in (1, -1):
        if span:
            bays.append((sign, None))
        for j in range(5):
            bays.append((sign, j))
    for i, (sign, j) in enumerate(bays):
        def section(u):
            if j is None:
                return sign * span * (2 * u - 1), u * 0, sign + u * 0
            angle = (j + u) * np.pi / 5
            return sign * span, sign * np.sin(angle), sign * np.cos(angle)

        def surface(u, v, layer):
            center, dx, dz = section(u)
            sag = np.sin(np.pi * u) ** .85
            ripple = np.sin(17 * u + 2 * v + i) + .45 * np.sin(33 * u - 3 * v)
            if layer == 'roof':
                r = .034 + (radius - .034) * v - .063 * sag * v
                y = eave + (peak - eave) * (1 - v) ** 1.55
                y -= sag * (.045 * v + .084 * np.sin(np.pi * v))
                if j is None:
                    y -= .64 * sag * (1 - v) ** 2
                y += .024 * sag * ripple * np.sin(np.pi * v)
            elif layer == 'wall':
                r = radius - .095 + .32 * v ** 1.8 + sag * (.044 * ripple - .095)
                y = eave + .04 - (eave + .065) * v - .05 * sag * (1 - v)
            else:
                r = radius - .063 * sag + .025 * v
                tooth = 1 - abs((u * 4 % 1) * 2 - 1)
                y = eave - .045 * sag - v * (.092 + tooth * (.21 if command else .155))
            return np.stack([center + r * dx, y, r * dz], -1)

        width = 2 * span if j is None else radius * np.pi / 5
        dye = (green if command and i % 2 else linen) * s.r.uniform(.94, 1.04)
        u, v = np.meshgrid(np.linspace(0, 1, 17), np.linspace(0, 1, 19))
        roof = surface(u, v, 'roof')
        _canvas(s, roof, u * width, v * 2.8, dye, True)
        s.bar(roof[:, 0], .023, .023, CLOTH, rough=.001, tone=dye * .68,
              square=2, sides=5, seg=.12, up=(1, 0, 1))
        if i != 0:
            wall = surface(u, v, 'wall')
            _canvas(s, wall, u * width, v * eave, dye * (.73 + .16 * step(0, .22, v))[..., None], True)
        else:
            # Draw both door leaves aside, gathering the fabric at waist height.
            for side in (0, 1):
                extent = .42 - .27 * step(0, .61, v) + .09 * v ** 4
                w = side + (1 - 2 * side) * u * extent
                flap = surface(w, v, 'wall')
                flap[..., 2] += .045 * np.sin(u * 16) * u
                _canvas(s, flap, u * width * .42, v * eave, linen * .82, not side)
                s.bar(flap[:, -1], .034, .034, CLOTH, up=(1, 0, 0), tone=gold,
                      rough=.001, sides=5, square=2, seg=.08)
        u, v = np.meshgrid(np.linspace(0, 1, 17), [0, .16, .31, .9, 1])
        border = np.where(((v == .16) | (v == 1))[..., None], gold, green)
        _canvas(s, surface(u, v, 'trim'), u * width, v * .28, border, True)
        _, dx, dz = section(0.)
        _guy(s, roof[-1, 0], A(dx, 0, dz) * (1.28 if command else .66))

    for x in sorted({-span, span}):
        top = 4.89 if command else 2.24
        s.bar([(x, -.05, 0), (x, top, 0)], .093, .093, up=(1, 0, 0), square=2, sides=9, tone=.76)
        s.lathe([(.125, -.115), (.077, -.01), (.049, .036)], CLOTH, green, 18, (x, peak, 0))
        s.lathe([(.045, -.04), (.062, .005), (.006, .088)], IRON, gold, 12, (x, top, 0))
        if command:
            _streamer(s, x, green)
    if command:
        u, v = np.meshgrid(np.linspace(0, 1, 17), [-1, 0, 1])
        ridge = np.stack([span * (2 * u - 1), peak - .64 * np.sin(np.pi * u) ** .85
                          + .018 * (1 - abs(v)), .034 * v], -1)
        _canvas(s, ridge, 2 * span * u, .034 * v, green, True)
        return s
    return Piece(seed).join(s, heading(-np.pi / 10))


def ridge_tent(seed, tone):
    """Pale field canvas stretched over a ridge line and two poles."""
    if seed in (253, 363):
        return pavilion(seed, (.76, .47, .14), tone * 1.54)
    s = Piece(seed)
    L, W, H = 2.3, 1.5, 1.95
    linen = np.multiply(tone, 1.21)
    binding = A(.67, .41, .17)
    for side in (-1, 1):
        z, t = np.meshgrid(np.linspace(-1, 1, 65), np.linspace(0, 1, 25))
        # Fan wrinkles out from each peg. The ridge sags between the poles.
        fan = (z + 1) * 2 + .14 * (1 - t) * np.sin(8 * z + side)
        slack = np.sin(np.pi * fan) ** 2
        fold = .039 * np.sin(6 * np.pi * fan + t) + .022 * np.sin(10 * np.pi * fan - t)
        pull = (fold - .075 * slack) * t * (1 - z ** 8)
        x = side * (W * t - .075 * np.sin(t * np.pi) + pull)
        y = (H - .19 * (1 - z * z)) * (1 - t) + .12 * t + .04 * slack * t
        roof = np.stack([x, y, L * z], -1)
        _canvas(s, roof, L * z, t * 2.4, linen, side < 0)
        for k in range(0, 65, 16):
            s.bar(roof[:, k], .024, .024, CLOTH, rough=.001, tone=binding if k in (0, 64) else linen * .76,
                  sides=5, square=2, seg=.11)
            _guy(s, roof[-1, k], A(side * .56, 0, 0))
        skirt = np.stack([roof[-1], roof[-1] + A(side * .06, -.2, 0)])
        _canvas(s, skirt, z[:2] * L, t[:2] * 4, linen * .72, side < 0)

        # Closed rear panel, parted leaves under the front overhang.
        u, v = np.meshgrid(np.linspace(0, 1, 21), np.linspace(.004, 1, 25))
        for end in (-1, 1):
            gap = 0 if end < 0 else .51 * step(.04, .69, v)
            outer = W * v - .075 * np.sin(v * np.pi)
            x = side * outer * (gap + u * (1 - gap))
            y = H * (1 - v) - .03 * v + .15 * v * u
            z = end * (L + .054 * np.sin(15 * u + 2 * v) * (1 - u) * v)
            _canvas(s, np.stack([x, y, z], -1), u * W, v * H, linen * .81, side == end)
        s.bar([(0, -.04, side * (L - .04)), (0, H + .12, side * L)],
              .079, .079, up=(1, 0, 0), square=2, sides=8, tone=.78)
        _guy(s, A(0, H + .045, side * L), A(0, 0, side * 1.46))
    return s

def great_standard(seed, paint):
    s = Piece(seed); s.bar([(0, -.8, 0), (0, 3.6, .02), (0, 7.8, 0)], .13, .13, up=(1, 0, 0), square=2, sides=12, tone=.6); s.bar([(0, 7.3, -1.25), (0, 7.3, 1.25)], .07, .07, square=2, sides=8, tone=.6); s.lathe([(.001, .55), (.05, .3), (.13, .12), (.06, 0)], IRON, A(1., .8, .4), 12, (0, 7.8, 0)); painted(s, (0, 7.28, 0), 2.4, 3.6, paint, seed=seed, tear=.16); [s.block((np.cos(a) * .4, .05, np.sin(a) * .4), (.25, .2, .22), heading(a), .05) for a in np.arange(0, 6.2, .9)]; return s

# ---------------------------------------------------------------- trees, hedges, hay and grass
def leaves(s, P, size, tones, out=None, shade=None):
    """Two-triangle leaves, each its own way round, brighter towards the outside of the crown."""
    r = s.r; n = len(P); d = unit(r.normal(size=(n, 3)) + (0 if out is None else out * 1.2) + A(0, -.35, 0)); w = unit(np.cross(d, r.normal(size=(n, 3)))); l = size * r.uniform(.6, 1.35, (n, 1)); N = np.cross(w, d); N = unit(N * np.sign(N[:, 1:2] + 1e-6) + (0 if out is None else out) * .8 + A(0, .4, 0)); X = np.stack([P, P + d * l * .5 + w * l * .3, P + d * l, P + d * l * .5 - w * l * .3], 1).reshape(-1, 3); k = np.arange(n)[:, None] * 4; F = np.r_[k + [[0, 1, 2]], k + [[0, 2, 3]]]; C = np.asarray(tones)[r.integers(len(tones), size=n)] * r.uniform(.7, 1.3, (n, 1)) * (1 if shade is None else shade[:, None]); s.add(X, np.zeros((len(X), 2)), F, GRASS, np.repeat(C, 4, 0), N=np.repeat(N, 4, 0))
def limb(s, p, d, l, q, depth, tips, droop=0.):
    r = s.r; n = max(3, int(l / .45)); path = [p]; e = d
    for _ in range(n): e = unit(e + r.normal(0, .13, 3) + A(0, .05 - droop, 0)); path.append(path[-1] + e * l / n)
    s.bar(path, q * 2, q * 2, up=(.3, .2, 1), square=2, sides=5 if q < .04 else 8 if q < .12 else 14, seg=.35 if q < .1 else .22, taper=(1, .5 if depth else .25), rough=q * .22, tone=A(.62, .57, .5) * r.uniform(.8, 1.15))
    if depth == 0: tips.extend(path[1:]); return
    for k in range(r.integers(2, 4) + (depth > 2)): i = r.integers(max(1, n // 2), n + 1); a = unit(np.cross(e, r.normal(size=3))); g = r.uniform(.45, .95); limb(s, path[i], unit(e * np.cos(g) + a * np.sin(g) + A(0, .12, 0)), l * r.uniform(.58, .8), q * r.uniform(.42, .58), depth - 1, tips, droop)
    limb(s, path[-1], e, l * .72, q * .5, depth - 1, tips, droop)
def oak(seed, high=4.6, girth=.56, count=62000, tones=((.17, .23, .05), (.23, .27, .06), (.34, .31, .07), (.46, .33, .07))):
    s = Piece(seed); r = s.r; tips = []; limb(s, A(0, -.4, 0), A(.05, 1, .03), high, girth, 5, tips); [s.bar([(np.cos(a) * .15, .5, np.sin(a) * .15), (np.cos(a) * girth * 1.4, .1, np.sin(a) * girth * 1.4), (np.cos(a) * girth * 2.6, -.25, np.sin(a) * girth * 2.6)], girth * .8, girth * .7, up=(0, 1, 0), square=2, sides=9, taper=(1, .35), rough=.05, tone=A(.6, .56, .5)) for a in np.arange(0, 6.2, 1.05) + r.normal(0, .15, 6)]
    T = np.array(tips); c = T.mean(0); at = T[r.integers(len(T), size=count)]; P = at + r.normal(0, .3, (count, 3)); d = (P - c) / np.maximum(np.abs(T - c).max(0), 1); q = np.linalg.norm(d, axis=1); leaves(s, P, .17, tones, unit(P - c), .55 + .6 * sat(q)); return s
def willow(seed, count=1150):
    s = Piece(seed); r = s.r; tips = []; limb(s, A(0, -.4, 0), A(.12, 1, -.05), 3.6, .46, 4, tips); T = np.array(tips); c = T.mean(0)
    for _ in range(count):
        p = T[r.integers(len(T))] + r.normal(0, .15, 3); out = unit((p - c) * A(1, 0, 1) + r.normal(0, .3, 3) * A(1, 0, 1)); l = min(p[1] - .5, r.uniform(1.8, 5.6))
        if l < .6: continue
        t = np.linspace(0, 1, 9)[:, None]; path = p + out * l * .32 * np.sqrt(t) - A(0, 1, 0) * l * t ** 1.4; s.bar(path, .012, .012, GRASS, up=(1, 0, .2), square=2, sides=3, seg=.6, rough=.001, tone=A(.38, .36, .14)); m = int(l * 17); u = r.random(m); Q = np.stack([np.interp(u, t[:, 0], path[:, k]) for k in range(3)], 1); d = unit(r.normal(0, .5, (m, 3)) + A(0, -1.1, 0)); w = unit(np.cross(d, r.normal(size=(m, 3)))); g = r.uniform(.07, .15, (m, 1)); X = np.stack([Q, Q + d * g * .5 + w * .009, Q + d * g, Q + d * g * .5 - w * .009], 1).reshape(-1, 3); k = np.arange(m)[:, None] * 4; s.add(X, np.zeros((len(X), 2)), np.r_[k + [[0, 1, 2]], k + [[0, 2, 3]]], GRASS, np.repeat(A(.3, .36, .13)[None] * r.uniform(.65, 1.4, (m, 1)), 4, 0), N=np.repeat(unit(out + A(0, .6, 0) + r.normal(0, .3, (m, 3))), 4, 0))
    for k, (P, N, U, C, F, slot) in enumerate(s.parts): s.parts[k] = (P, N, U * 0 if slot == GRASS else U, C, F, slot)
    return s
def hedge(seed, L=18., W=.75, H=1.8, count=26000, size=.075, bank=0.):
    """A thorn hedge along z. bank: how high the old earth bank is that it grows on, stony and grassed over."""
    s = Piece(seed); r = s.r; top = lambda z: H * (.82 + .3 * fbm3(np.stack([z * .5, z * 0 + seed, z * 0], -1), 3))
    for z in np.arange(-L / 2, L / 2, .34): p = A(r.normal(0, .12), -.1, z + r.normal(0, .1)); [s.bar([p, p + A(r.normal(0, .14), .7, r.normal(0, .2)), p + A(r.normal(0, .42), r.uniform(1.1, 1.75), r.normal(0, .4))], .035, .035, up=(1, 0, 0), square=2, sides=5, seg=.3, taper=(1.2, .4), rough=.004, tone=A(.6, .52, .44)) for _ in range(2)]
    z = r.uniform(-L / 2, L / 2, count); a = r.uniform(0, np.pi, count); q = 1 - .45 * r.random(count) ** 2.2; h = top(z); w = W * (1 + .25 * noise3(np.stack([z * .8, a, a * 0 + seed], 1))); P = np.stack([np.cos(a) * q * w, .16 + (h - .2) * np.clip(np.sin(a) ** .6 * q, 0, 1.1), z], 1); out = unit(np.stack([np.cos(a), np.sin(a) * .8, a * 0], 1)); gap = noise3(np.stack([z * .45, z * 0 + seed * 3., z * 0], 1)) > .62; keep = ~gap | (r.random(count) < .3); leaves(s, P[keep], size, ((.13, .2, .05), (.18, .25, .06), (.24, .26, .07), (.36, .2, .07)), out[keep], (.45 + .65 * q[keep] * (.5 + .5 * np.sin(a[keep])))); berries = P[r.choice(count, 240)]; [s.lathe([(.001, -.007), (.008, 0), (.001, .007)], GRASS, A(.75, .1, .06), 5, p + unit(p * A(1, .3, 0)) * .04) for p in berries[:140]]
    if not bank: return s
    o = Piece(seed + 40); o.join(s, at=(0, bank - .12, 0)); m, n = 25, int(L / .22); u, v = np.meshgrid(np.linspace(-1, 1, m), np.linspace(-L / 2 - .5, L / 2 + .5, n), indexing='ij'); w = np.stack([u * 2.2, v, v * 0 + seed], 2); wide = 1.95 + .35 * fbm3(np.stack([v * .35, v * 0 + seed, v * 0], 2), 2); y = bank * (1 - u * u) ** .8 * (1 + .35 * fbm3(w * .9, 3)) * step(L / 2 + .5, L / 2 - 1.2, np.abs(v)) + .05 * noise3(w * 3.1) - .28 * np.abs(u) ** 6
    P = np.stack([u * wide, y, v], 2).reshape(-1, 3); F = grid(m, n); F = F if np.cross(P[F[0, 1]] - P[F[0, 0]], P[F[0, 2]] - P[F[0, 0]])[1] > 0 else F[:, ::-1]; turf = step(-.15, .3, fbm3(w * .8 + 3, 3))[..., None]; o.add(P, P[:, [0, 2]], F, GRASS, ((A(.17, .13, .085) * (1 - turf) + A(.13, .155, .05) * turf) * (1 + .5 * noise3(w * 4.))[..., None]).reshape(-1, 3))
    for _ in range(330):      # rough grass over it, longest where the scythe cannot reach
        k = r.integers(m * n); q = P[k]; h = r.uniform(.18, .5); g = r.random() * 6.28; [o.bar([q - A(0, .04, 0), q + A(np.cos(g + j) * h * .25, h * .75, np.sin(g + j) * h * .25), q + A(np.cos(g + j) * h * .55, h, np.sin(g + j) * h * .55)], .022, .006, GRASS, sides=4, seg=.3, taper=(1, .1), rough=.0, tone=A(*(((.2, .24, .07), (.32, .29, .1), (.16, .21, .06))[int(k + j * 2) % 3])) * r.uniform(.8, 1.2)) for j in np.arange(5) * 1.26]
    for _ in range(34): k = r.integers(m * n); o.block(P[k] - A(0, .03, 0), r.uniform(.07, .2, 3) * A(1.2, .7, 1.2), heading(r.random() * 6), .04, 5, r.uniform(.45, .8))
    return o
def rick(seed):
    """A hayrick, thatched against the rain and pulled about on one side."""
    s = Piece(seed); r = s.r; prof = np.array([(1.7, 0), (1.82, .5), (1.95, 1.2), (2.02, 1.7), (1.8, 2.1), (1.3, 2.6), (.7, 3.05), (.2, 3.4), (.01, 3.5)]); t = np.linspace(0, 6.2832, 97); k = np.linspace(0, 8, 46); T, K = np.meshgrid(t, k); R = np.interp(K, range(9), prof[:, 0]); Y = np.interp(K, range(9), prof[:, 1]); w = r.random(3) * 40; b = fbm3(np.stack([np.cos(T) * 1.8, Y * 1.2, np.sin(T) * 1.8], 2) + w, 4); hair = noise3(np.stack([np.cos(T) * 22, Y * 3, np.sin(T) * 22], 2) + w); R = R * (1 + .16 * b + .02 * hair) - .45 * np.exp(-((T - 2) / .5) ** 2 - ((Y - .9) / .6) ** 2); P = np.stack([np.cos(T) * R, Y, np.sin(T) * R], 2).reshape(-1, 3); F = grid(46, 97); F = F if np.cross(P[F[2000, 1]] - P[F[2000, 0]], P[F[2000, 2]] - P[F[2000, 0]]) @ (P[F[2000, 0]] * A(1, 0, 1)) > 0 else F[:, ::-1]; s.add(P, np.stack([T * 1.9, Y], 2).reshape(-1, 2), F, THATCH, (A(1., .88, .6) * (1 + .25 * b)[..., None]).reshape(-1, 3))
    for _ in range(1500): i = r.integers(len(P)); p = P[i]; o = unit(p * A(1, .2, 1) + 1e-6); d = unit(r.normal(0, .6, 3) + o * .5 + A(0, -.7, 0)); strap(s, [p, p + d * .12, p + d * .22 + A(0, -.05, 0)], .0035, A(.75, .6, .32) * r.uniform(.6, 1.2))
    litter_straw(s, 500, 2.9, 1.6); s.bar([(0, 3.2, 0), (0, 4.1, 0)], .07, .07, up=(1, 0, 0), square=2, sides=6, tone=.8); return s
def blades(s, count, reach, high, tones, wide=.0045, droop=.8, bare=None, root=.35, square=False):
    """Grass as real blades, thick enough at the root to hide the ground. Vectorised: five points along each."""
    r = s.r; a = r.random(count) * 6.2832; d = reach * np.sqrt(r.random(count)); x, z = (np.cos(a) * d, np.sin(a) * d) if not square else (r.uniform(-reach, reach, count), r.uniform(-reach, reach, count)); clump = fbm3(np.stack([x * 2.6, x * 0 + s.n % 97, z * 2.6], 1), 3); keep = r.random(count) < sat(.75 + clump * .9); x, z, clump = x[keep], z[keep], clump[keep]; n = len(x); k = 5; t = np.linspace(0, 1, k); g = r.random(n) * 6.2832; h = high * r.uniform(.45, 1.15, n) * (1 + .5 * clump); lean = r.uniform(.12, 1., n) * droop; f = g + np.pi / 2 + r.normal(0, .5, n); L = lean[:, None] * t ** 1.4; c = np.stack([x[:, None] + np.cos(g)[:, None] * np.sin(L) * h[:, None] * t, -.03 + np.cos(L) * h[:, None] * t, z[:, None] + np.sin(g)[:, None] * np.sin(L) * h[:, None] * t], 2); wd = np.stack([np.cos(f), 0 * f, np.sin(f)], 1)[:, None] * (wide * r.uniform(.7, 1.3, n)[:, None] * (1 - t ** 2.4 * .92))[..., None]; X = np.stack([c - wd, c + wd], 2).reshape(-1, 3); N = np.stack([np.cos(g) * .5, 0 * g + .9, np.sin(g) * .5], 1); i = (np.arange(n)[:, None] * 2 * k + np.arange(k - 1) * 2).ravel(); F = np.r_[np.c_[i, i + 1, i + 2], np.c_[i + 1, i + 3, i + 2]]; C = (np.asarray(tones)[r.integers(len(tones), size=n)] * r.uniform(.72, 1.28, (n, 1)))[:, None] * (root + (1.1 - root) * t)[None, :, None]; s.add(X, np.stack([np.tile([0, 1], n * k), np.repeat(np.tile(t, n), 2)], 1), F, GRASS, np.repeat(C.reshape(-1, 3), 2, 0), N=np.repeat(N, 2 * k, 0)); return c[:, -1], h
MEADOW = [(.2, .27, .07), (.26, .32, .08), (.33, .36, .11), (.46, .42, .18), (.16, .23, .06)]; STRAW = [(.7, .55, .27), (.8, .65, .36), (.58, .44, .2)]
def heads(s, tips, tone, size=.006, long=.05):
    r = s.r
    for p in tips: d = unit(r.normal(0, .25, 3) + A(0, 1, 0)); s.bar([p - d * long * .4, p + d * long * .6], size * 2, size * 2, GRASS, up=(1, 0, 0), square=2, sides=4, seg=.03, rough=.001, tone=np.multiply(tone, r.uniform(.8, 1.2)), taper=(1, .3))
def grassy(seed, count, high, reach=.95, seedheads=0, tones=MEADOW, droop=.85, wide=.0045):
    s = Piece(seed); blades(s, count, reach, high, tones, wide, droop)
    if seedheads: tips, h = blades(s, seedheads, reach, high * 1.7, [(.5, .42, .2), (.42, .38, .16)], .0022, .4); heads(s, tips, (.52, .4, .22))
    for k, (P, N, U, C, F, slot) in enumerate(s.parts): s.parts[k] = (P, N, U if U[:, 1].max() > .5 and k < 2 else U * 0 + A(0, .9), C, F, slot)
    return s
def flower(s, p, size, petals, tone, eye):
    r = s.r; n = unit(r.normal(0, .35, 3) + A(0, 1, 0)); e = unit(np.cross(n, A(1, .1, .2))); f = np.cross(n, e); X, F, C = [p + n * .002], [], [np.multiply(eye, 1)]
    for k in range(petals): a = 6.2832 * k / petals; o = [e * np.cos(a + q) + f * np.sin(a + q) for q in (-.33, 0, .33)]; b = len(X); X += [p + o[0] * size * .8, p + o[1] * size + n * size * .15, p + o[2] * size * .8]; C += [np.multiply(tone, .9)] * 3; F += [[0, b, b + 1], [0, b + 1, b + 2]]
    s.add(np.array(X), np.zeros((len(X), 2)) + A(0, .9), np.array(F), GRASS, np.array(C), N=np.tile(n, (len(X), 1)))
def flowers(seed, kinds):
    """Grass with wild flowers standing in it: (how many, petals, size, colour, eye)."""
    s = grassy(seed, 1100, .3)
    for count, petals, size, tone, eye in kinds: tips, h = blades(s, count, .9, .42, [(.2, .28, .08)], .002, .4); s.parts[-1] = s.parts[-1]; [flower(s, p, size * s.r.uniform(.8, 1.2), petals, tone, eye) for p in tips]
    return s
def stubble(seed):
    """Cut straw standing in its rows, with what the rakes left."""
    s = Piece(seed); r = s.r; P = []
    for z in np.arange(-.9, .95, .16): x = np.arange(-.98, .98, .035); P.append(np.c_[x + r.normal(0, .012, len(x)), x * 0 - .02, np.full(len(x), z) + r.normal(0, .012, len(x))])
    P = np.concatenate(P); P = P[r.random(len(P)) < .85]; n = len(P); 
    for _ in range(3): q = P + r.normal(0, .009, (n, 3)) * A(1, 0, 1); e = q + np.stack([r.normal(0, .022, n), r.uniform(.07, .17, n), r.normal(0, .022, n)], 1); a = r.random(n) * 3.14; w = np.stack([np.cos(a), 0 * a, np.sin(a)], 1) * .0028; X = np.stack([q - w, q + w, e + w, e - w], 1).reshape(-1, 3); k = np.arange(n)[:, None] * 4; C = np.repeat(np.asarray(STRAW)[r.integers(3, size=n)] * r.uniform(.7, 1.2, (n, 1)), 4, 0) * np.tile([.55, .55, 1.05, 1.05], n)[:, None]; s.add(X, np.zeros((len(X), 2)), np.r_[k + [[0, 1, 2]], k + [[0, 2, 3]]], GRASS, C, N=np.tile(unit(A(.2, 1, .1)), (len(X), 1)))
    litter_straw(s, 420, 1., 1.); return s
def litter_straw(s, count, reach, inner=0., heap=.02):
    r = s.r; a = r.random(count) * 6.2832; d = np.sqrt(r.random(count)) * (reach - inner * .6) + inner * .6; g = r.random(count) * 6.2832; l = r.uniform(.08, .26, count); y = .006 + heap * r.random(count); p = np.stack([np.cos(a) * d, y, np.sin(a) * d], 1); e = np.stack([np.cos(g) * l, r.normal(0, .02, count), np.sin(g) * l], 1); w = np.stack([-np.sin(g), 0 * g, np.cos(g)], 1) * .0028; X = np.stack([p - w, p + e - w, p + e + w, p + w], 1).reshape(-1, 3); k = np.arange(count)[:, None] * 4; s.add(X, np.zeros((len(X), 2)), np.r_[k + [[0, 1, 2]], k + [[0, 2, 3]], k + [[0, 2, 1]], k + [[0, 3, 2]]], GRASS, np.repeat(np.asarray(STRAW)[r.integers(3, size=count)] * r.uniform(.6, 1.2, (count, 1)), 4, 0), N=np.tile(A(0, 1, 0), (len(X), 1)))
def hay(seed):
    """A row of raked hay, still lying."""
    s = Piece(seed); r = s.r; n, m = 60, 26; x, t = np.meshgrid(np.linspace(-1.3, 1.3, n), np.linspace(-1, 1, m), indexing='ij'); w = r.random(3) * 30; H = .26 * (1 - t ** 2) ** .8 * (1 + .6 * fbm3(np.stack([x * 1.7, t, x * 0], 2) + w, 3)) + .03 * noise3(np.stack([x * 14, t * 9, x * 0], 2) + w); P = np.stack([x, H - .03, t * .48 * (1 + .3 * fbm3(np.stack([x * 1.2, t * 0, x * 0 + 5], 2) + w, 2))], 2).reshape(-1, 3); F = grid(n, m); F = F if np.cross(P[F[700, 1]] - P[F[700, 0]], P[F[700, 2]] - P[F[700, 0]])[1] > 0 else F[:, ::-1]; s.add(P, P[:, [0, 2]], F, THATCH, A(1., .86, .58))
    i = r.integers(len(P), size=1500); g = r.random(1500) * 6.28; q = P[i] + A(0, .012, 0); e = np.stack([np.cos(g), r.normal(.12, .25, 1500), np.sin(g)], 1) * r.uniform(.08, .24, (1500, 1)); v = np.stack([-np.sin(g), 0 * g, np.cos(g)], 1) * .003; X = np.stack([q - v, q + e - v, q + e + v, q + v], 1).reshape(-1, 3); k = np.arange(1500)[:, None] * 4; s.add(X, np.zeros((len(X), 2)), np.r_[k + [[0, 1, 2]], k + [[0, 2, 3]], k + [[0, 2, 1]], k + [[0, 3, 2]]], GRASS, np.repeat(np.asarray(STRAW)[r.integers(3, size=1500)] * r.uniform(.65, 1.2, (1500, 1)), 4, 0), N=np.tile(A(0, 1, 0), (len(X), 1))); litter_straw(s, 320, 1.4); return s
def fence(seed):
    s = Piece(seed); r = s.r; [s.bar([(0, -.4, z), (r.normal(0, .04), 1.2 + r.normal(0, .05), z)], .13, .12, up=(0, 0, 1), tone=r.uniform(.8, 1.2), rough=.012) for z in np.arange(-3.6, 3.7, 1.8)]
    for y in (.4, .75, 1.08):
        for z in np.arange(-3.6, 3.5, 1.8): r.random() > .12 and s.bar([(.09, y + r.normal(0, .03), z - .12), (.09, y + r.normal(0, .05), z + 1.92)], .045, .12, up=(0, 1, 0), sides=8, tone=r.uniform(.8, 1.3), rough=.008, jag=(.05, .06))
    return s
def stall():
    s = Piece(261); r = s.r; [s.bar([(x, 0, z), (x, 2.3 if z > 0 else 2.7, z)], .08, .08, up=(1, 0, 0), sides=8) for x in (-1.3, 1.3) for z in (-.8, .8)]; [s.bar([(-1.35, .85, z), (1.35, .85, z)], .24, .04, sides=6) for z in np.arange(-.1, .8, .25)]; g = Piece(262); painted(g, (0, 0, 0), 3., 2., lambda u, v: np.where(((u * 8) % 2 < 1)[..., None], A(.62, .12, .1), A(.95, .88, .72)), seed=1, tear=.1); s.join(g, turn((0, 0, 1), 0) @ heading(-np.pi / 2) @ turn((0, 0, 1), 1.35), (0, 2.75, -.95)); barrel(s, (1.8, .44, .3), np.eye(3)); barrel(s, (-1.9, .28, .6), turn((1, 0, .3), 1.57)); return s

CLAY, SLATE, PALE = (.95, .46, .3), (.4, .42, .47), (.86, .6, .42)
MAKE = dict(townwall=lambda: curtain(201), walltower_a=lambda: tower_round(207, True), walltower_b=lambda: tower_round(208, False), gate=gatehouse, postern=postern, keep=keep, sept=sept, windmill=windmill,
    house_a=lambda: house(211, 6.2, 9., 2, 'tile', lime=0, clay=CLAY), house_b=lambda: house(212, 5.6, 8., 3, 'tile', lime=1, clay=PALE), house_c=lambda: house(213, 7., 8.4, 1, 'thatch', lime=3), house_d=lambda: house(214, 6.6, 9.6, 2, 'thatch', lime=4), house_e=lambda: house(215, 7.6, 10.5, 3, 'tile', lime=2, clay=SLATE), house_f=lambda: house(216, 5.4, 7.4, 2, 'tile', lime=0, clay=SLATE), house_burnt=lambda: house(217, 6.2, 9., 2, burnt=.45),
    farm_burnt_a=lambda: house(221, 6.4, 11., 1, burnt=.35, lime=3), farm_burnt_b=lambda: house(222, 6.4, 11., 2, burnt=.55, lime=0), barn_burnt=lambda: barn(223, True), barn=lambda: barn(224, False), tent_a=lambda: pavilion(251, (.5, .54, .57), (1.15, 1.13, 1.05)), tent_b=lambda: ridge_tent(252, A(.95, .88, .72)), tent_c=lambda: ridge_tent(253, A(.62, .64, .6)), standard_hightower=lambda: great_standard(255, hightower),
    oak_a=lambda: oak(271), oak_b=lambda: oak(272, 3.6, .44, 46000, ((.3, .28, .06), (.48, .35, .07), (.55, .3, .06), (.24, .26, .06))), willow=lambda: willow(273), hedge_a=lambda: hedge(281), hedge_b=lambda: hedge(282), rick=lambda: rick(283), fence=lambda: fence(284), stall=stall,
    meadow_a=lambda: grassy(291, 1900, .34, seedheads=60), meadow_b=lambda: grassy(292, 1700, .26, seedheads=16), meadow_c=lambda: grassy(293, 1500, .48, seedheads=110, tones=MEADOW[2:4] + [(.6, .5, .26), (.3, .32, .1)]), pasture=lambda: grassy(294, 2300, .13, droop=1.1), flowers_a=lambda: flowers(295, [(26, 5, .012, (1.5, 1.2, .1), (.8, .5, .05)), (16, 8, .014, (1.5, 1.5, 1.45), (1.2, .9, .1))]), flowers_b=lambda: flowers(296, [(20, 4, .024, (1.15, .13, .06), (.05, .04, .05)), (18, 6, .014, (.42, .4, 1.1), (.3, .25, .6))]), stubble=lambda: stubble(297), hay=lambda: hay(298))
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for n in sys.argv[2:] or MAKE: MAKE[n]().save(out, n)
