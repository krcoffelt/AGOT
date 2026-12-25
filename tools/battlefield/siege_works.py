"""What the nine-phase siege is fought with: ladders, walkways, the ram, the wall engine, screens, the lined ditch and the houses round the market.

Made with the rest by siege_town.py. Metres, y up, +z towards the town. DrawSiege in StrandAssault.inl places each one, and the rules in
Core/StrandSiege.cpp know where it is, so sizes that men stand on or climb must stay: the ladder's rungs, the walk's top at 0, the steps' rise.
"""
import numpy as np
from clutter import grid
from pieces import A, BACK, CLOTH, GRASS, IRON, STONE, WOOD, Piece, barrel, core, fbm3, heading, leaf, noise3, normals, sat, spill, step, turn, wheel
from tumbleton import litter_straw, painted, panel, tiled

CHEAP = dict(fine=4, skip=BACK)
HIDE = A(.17, .085, .048)


def rope(s, at, axis, R, turns=4, thick=.028):
    """Cord wound round a joint."""
    q = np.linspace(0, 6.2832 * turns, 14 * turns); Q = turn((1, 0, 0), np.pi / 2) if axis == 2 else turn((0, 0, 1), np.pi / 2) if axis == 0 else np.eye(3)
    s.bar(A(*at) + np.stack([np.cos(q) * R, (q / q[-1] - .5) * turns * thick * 1.05, np.sin(q) * R], 1) @ Q.T, thick, thick, CLOTH, sides=5, seg=.05, rough=.001, tone=A(.5, .4, .25))


def hide(s, x0, x1, y0, y1, z, face=-1, seed=1):
    """A raw ox hide nailed over timber against fire, wet and sagging between its nails."""
    n, m = max(12, int((x1 - x0) * 16)), max(12, int((y1 - y0) * 16)); u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); w = np.stack([u * 5 + seed * 7, v * 5, u * 0], 2)
    edge = .05 * fbm3(w * 1.7, 3); x = x0 + (x1 - x0) * u + edge * np.sign(u - .5) * (np.abs(u - .5) > .45); y = y1 - (y1 - y0) * v - .07 * np.abs(np.sin(u * np.pi * 3)) * (v > .9) - edge * (v > .95)
    P = np.stack([x, y, z + face * (.045 + .035 * np.abs(np.sin(u * np.pi * 3)) * np.sin(v * 3) + .02 * noise3(w * 2))], 2).reshape(-1, 3); F = grid(n, m); N = normals(P, F)
    if N[:, 2].mean() * face < 0: F, N = F[:, ::-1], -N
    s.add(P, np.stack([u, v], 2).reshape(-1, 2), F, CLOTH, (HIDE * (1 + .5 * fbm3(w, 3))[..., None] * (1 - .35 * step(.7, 1., v))[..., None]).reshape(-1, 3), N=N)
    for q in np.linspace(x0 + .06, x1 - .06, 5): s.lathe([(.022, 0), (.001, .02)], IRON, .5, 6, (q, y1 - .05, z + face * .055), turn((1, 0, 0), face * np.pi / 2))


def planks(s, x0, x1, low, high, z, wide=.22, thick=.05, loops=(), tone=(.5, .95), jag=.05):
    """Upright boards. loops: where a slit is left to shoot through, as (x, bottom, top)."""
    r = s.r; x = x0
    while x < x1 - .05:
        w = min(wide * r.uniform(.8, 1.2), x1 - x); c = x + w / 2; h = (high(c) if callable(high) else high) + r.normal(0, .02); t = r.uniform(*tone); at = [q for q in loops if abs(q[0] - c) < w / 2 + .03]
        for a, b in (((low, at[0][1]), (at[0][2], h)) if at else ((low, h),)): b - a > .05 and s.bar([(c, a, z + r.normal(0, .005)), (c + r.normal(0, .006), b, z)], w - .012, thick, up=(0, 0, 1), sides=8, tone=t, jag=(0, jag), rough=.007)
        x += w


def ladder():
    """Two poles and 28 lashed rungs, .36 m apart, lying along +z. The game raises it about its foot, and Core/StrandClimb.h puts hands and boots on these very rungs."""
    s = Piece(401); r = s.r
    for q in (-1, 1):
        s.bar([(q * .53, .05, -.25), (q * .515, .07 + r.normal(0, .02), 3.4), (q * .51, .05, 7), (q * .5, .06, 10.15)], .125, .125, square=2.2, sides=14, rough=.012, tone=r.uniform(.7, .9), taper=(1.1, .85))
        s.bar([(q * .53, .05, -.42), (q * .53, .05, -.1)], .14, .14, IRON, square=2, sides=10, taper=(.1, 1), tone=.45); s.bar([(q * .5, .06, 10.05), (q * .5, .16, 10.4), (q * .5, -.12, 10.62)], .05, .06, IRON, sides=6, seg=.06, tone=.45)
    for i in range(28):
        z = .36 * i; s.bar([(-.6, .07, z + r.normal(0, .008)), (.6, .07 + r.normal(0, .008), z + r.normal(0, .008))], .062, .066, up=(0, 0, 1), square=2.4, sides=9, rough=.005, tone=r.uniform(.8, 1.2), jag=(.02, .02)); [rope(s, (q * .515, .07, z), 2, .078, 3, .02) for q in (-1, 1)]
    return s


def steps():
    """Timber stairs of 40 treads from the yard up to the wall walk, on a stone foot. They climb towards -z."""
    s = Piece(402); r = s.r; at = lambda i: (-17 * (i + .5) / 40, .2 * i + .2)
    for i in range(40):
        z, y = at(i); s.bar([(-2.04, y - .03, z), (2.04, y - .03 + r.normal(0, .004), z)], .5, .065, sides=8, tone=r.uniform(.55, 1.05), rough=.007); i > 7 and s.bar([(-1.95, y - .14, z + .2), (1.95, y - .14, z + .2)], .03, .17, up=(0, 0, 1), sides=6, tone=.5)
    leaf(s, (2, 0), (2, -3.6), -.4, 1.5, .4, (1, 0), lambda u, y: .2 * int(u / .425) + .1 - y, wear=.035, **CHEAP); leaf(s, (-2, -3.6), (-2, 0), -.4, 1.5, .4, (-1, 0), lambda u, y: .2 * int((3.6 - u) / .425) + .1 - y, wear=.035, **CHEAP); core(s, (0, .1, -2.4), (1.8, .6, 1.2))
    for q in (-1, 1):
        s.bar([(q * 1.9, -.05, .1), (q * 1.9, 7.75, -16.6)], .16, .34, tone=.55, rough=.012); s.bar([(q * 1.98, 1.12, .1), (q * 1.98, 9.0, -16.8)], .1, .12, tone=.8, sides=8); s.bar([(q * 1.98, .62, .1), (q * 1.98, 8.5, -16.8)], .06, .1, tone=.7, sides=8)
        for i in range(0, 40, 4): z, y = at(i); s.bar([(q * 1.98, y - .3, z), (q * 1.98, y + 1.12, z)], .13, .13, up=(0, 0, 1), sides=8, tone=r.uniform(.5, .8))
        for i in (14, 22, 30, 38):
            z, y = at(i); s.bar([(q * 1.85, -.4, z), (q * 1.85, y - .25, z)], .24, .24, up=(0, 0, 1), tone=.6, rough=.014); i > 14 and s.bar([(q * 1.85, .4, z + 3.0), (q * 1.85, y - .6, z)], .13, .15, tone=.5)
    for i in (14, 22, 30, 38): z, y = at(i); s.bar([(-1.85, y - .4, z), (1.85, y - .4, z)], .2, .22, tone=.55); s.bar([(-1.85, .3, z), (1.85, y - .6, z)], .11, .14, up=(0, 0, 1), tone=.5)
    return s


def walk():
    """142 m of boarded walk behind the parapet, on posts and brackets, with a rail on the town side. Its top is at 0."""
    s = Piece(403); r = s.r
    for x in np.arange(-70.75, 71, .5):
        near = -14 < x < 14 or -21 < x < -16; z0 = 0. if near else -4.; j = .02 * r.random(); s.bar([(x, -.03, z0 + j), (x + r.normal(0, .006), -.03 + r.normal(0, .006), 4. - .04 * r.random())], .505, .06, sides=6, seg=1.1, tone=r.uniform(.5, .95), rough=.006, jag=(.01, .03))
    for z in (.15, 1.9, 3.7): s.bar([(-71, -.2, z), (71, -.2, z)], .2, .27, tone=.5, sides=8, seg=.8)
    for a, b in ((-71, -21), (-16, -14), (14, 71)): s.bar([(a, -.2, -2.2), (b, -.2, -2.2)], .2, .27, tone=.5, sides=8, seg=.8)
    for x in range(-69, 71, 3):
        if abs(x) <= 4 or abs(x + 18) <= 2: continue
        s.bar([(x, -8.3, 3.65), (x, -.3, 3.65)], .3, .3, up=(0, 0, 1), sides=10, seg=.5, tone=r.uniform(.5, .75), rough=.016); s.bar([(x - 1.35, -.42, 3.65), (x + 1.35, -.42, 3.65)], .26, .2, sides=8, tone=.6); [s.bar([(x, -1.9, 3.65), (x + q * 1.15, -.5, 3.65)], .13, .15, up=(0, 0, 1), sides=8, tone=.55) for q in (-1, 1)]; s.bar([(x, -2.3, 3.6), (x, -.4, 1.8)], .13, .15, up=(1, 0, 0), sides=8, tone=.55); s.block((x, -8.15, 3.65), (.34, .22, .34), heading(r.random()), .04)
        if abs(abs(x) - 27) > 2.6: s.bar([(x, -.3, 3.92), (x, 1.08, 3.92)], .11, .11, up=(0, 0, 1), sides=8, tone=.65)
    for a, b in ((-70.5, -29.2), (-24.8, -4), (4, 24.8), (29.2, 70.5)): [s.bar([(a, y, 3.95), (b, y + r.normal(0, .02), 3.95)], .07, h, sides=8, seg=.6, tone=t) for y, h, t in ((1.04, .11, .9), (.55, .13, .7), (.06, .16, .55))]
    return s


def ram():
    """The great ram: an iron-headed oak slung on chains under a steep roof of wet hides, on six wheels. It strikes towards +z."""
    s = Piece(404); r = s.r
    for q in (-1, 1):
        s.bar([(q * 1.32, .7, -3.6), (q * 1.32, .7, 3.6)], .28, .34, tone=.6, rough=.014); [wheel(s, .58, (q * 1.62, .58, z), heading(np.pi / 2)) for z in (-2.5, 0, 2.5)]
        for z in (-3.2, -1.1, 1.1, 3.2): s.bar([(q * 1.29, .8, z), (q * 1.24, 2.6, z)], .2, .22, up=(0, 0, 1), tone=.6); s.bar([(q * 1.24, 2.55, z), (0, 3.55, z)], .16, .18, up=(0, 0, 1), tone=.55); s.bar([(q * 1.3, 1.7, z), (q * .6, 3.0, z)], .1, .12, up=(0, 0, 1), tone=.5)
        s.bar([(q * 1.24, 2.62, -3.6), (q * 1.24, 2.62, 3.6)], .18, .2, tone=.6)
        for k in range(8): t = (k + .5) / 8; s.bar([(q * (1.62 * (1 - t) + .05), 2.4 + 1.24 * t, -3.7), (q * (1.62 * (1 - t) + .05), 2.4 + 1.24 * t + r.normal(0, .01), 3.7)], .235, .045, up=(q * .62, .78, 0), sides=6, seg=.5, tone=r.uniform(.4, .75), jag=(.05, .05))
        h = Piece(440 + q); [hide(h, a, a + 1.5, -.95, .82, 0, 1, int(5 + a * 3)) for a in (-3.6, -2.15, -.7, .75, 2.2)]; g = np.arctan2(1.24, 1.62); s.join(h, heading(q * np.pi / 2) @ turn((1, 0, 0), -(np.pi / 2 - g)), (q * .86, 3.05, 0))
    [s.bar([(-1.3, .72, z), (1.3, .72, z)], .22, .22, tone=.55) for z in (-3.4, 0, 3.4)]; s.bar([(0, 3.62, -3.75), (0, 3.62, 3.75)], .16, .2, tone=.6)
    s.bar([(0, 1.5, -4.), (.02, 1.52, 1), (0, 1.5, 5.5)], .54, .54, square=2.2, sides=20, rough=.025, tone=.75, taper=(.85, 1.05)); s.bar([(0, 1.5, 5.3), (0, 1.5, 5.9), (0, 1.5, 6.15)], .62, .62, IRON, square=2.6, sides=16, seg=.1, taper=(1.05, .7), tone=.4); [s.bar([(0, 1.5, z), (0, 1.5, z + .12)], .6, .6, IRON, square=2, sides=18, tone=.45) for z in (4.7, 3.6, 2.4, -.2, -2.4)]
    for z in (-2., 2.):
        for q in (-1, 1):
            for k in range(13): t = k / 12; c = A(q * (.34 - .28 * t), 1.55 + 1.95 * t, z); g = np.linspace(0, 6.2832, 11); u = A(1, 0, 0) if k % 2 else A(0, 0, 1); s.bar(c + np.outer(np.cos(g) * .05, u) + np.outer(np.sin(g) * .1, A(0, 1, 0)), .026, .026, IRON, sides=5, seg=.03, rough=.001, tone=.5)
        g = np.linspace(0, 6.2832, 19); s.bar(np.stack([np.cos(g) * .33, 1.51 + np.sin(g) * .31, g * 0 + z], 1), .09, .05, IRON, sides=6, seg=.08, tone=.45)
    return s


def ballista():
    """The wall engine: a great bolt-thrower on an oak stand that a man can swing round. It aims at -z, and its top stays below a man's eye."""
    s = Piece(405); r = s.r
    s.bar([(0, -.02, 0), (0, 1.12, 0)], .36, .36, up=(0, 0, 1), sides=12, tone=.65, rough=.016); s.bar([(-.85, .1, .1), (.85, .1, .1)], .22, .2, tone=.55); s.bar([(0, .1, -.75), (0, .1, 1.05)], .22, .2, tone=.55); [s.bar([(x * .72, .15, z * .72), (x * .12, .86, z * .12)], .12, .14, tone=.6) for x, z in ((-1, 0), (1, 0), (0, 1.1), (0, -1))]; [s.bar([(0, y, 0), (0, y + .07, 0)], .4, .4, IRON, up=(0, 0, 1), sides=12, tone=.45) for y in (.86, 1.04)]
    s.bar([(0, 1.12, 0), (0, 1.24, 0)], .5, .5, IRON, up=(0, 0, 1), square=2, sides=18, tone=.4)
    for x in (-.115, .115): s.bar([(x, 1.36, -1.25), (x, 1.36, 1.75)], .1, .24, tone=.75, rough=.008)
    s.bar([(0, 1.3, -1.2), (0, 1.3, 1.72)], .15, .1, tone=.5); s.bar([(0, 1.47, -1.1), (0, 1.47, .8)], .13, .07, tone=1.05)
    # the frame that holds the two twisted skeins
    for y in (1.02, 1.83): s.bar([(-.72, y, -.85), (0, y, -.9), (.72, y, -.85)], .34, .13, tone=.6, rough=.01); s.bar([(-.74, y, -.85), (.74, y, -.85)], .37, .035, IRON, sides=6, tone=.42)
    for q in (-1, 1):
        for x in (.2, .7): s.bar([(q * x, 1.02, -.85), (q * x, 1.83, -.85)], .1, .3, up=(0, 0, 1), tone=.65)
        for k in range(11): a = 6.2832 * k / 11; s.bar([(q * .45 + np.cos(a) * .085, .98, -.85 + np.sin(a) * .085), (q * .45 + np.cos(a + .55) * .05, 1.42, -.85 + np.sin(a + .55) * .05), (q * .45 + np.cos(a + 1.1) * .085, 1.88, -.85 + np.sin(a + 1.1) * .085)], .034, .034, CLOTH, up=(1, 0, 0), sides=5, seg=.09, rough=.001, tone=A(.62, .5, .32))
        for y in (.92, 1.9): s.lathe([(.06, -.03), (.15, -.03), (.15, .03), (.06, .03)], IRON, A(.75, .6, .4), 16, (q * .45, y, -.85)); s.bar([(q * .45 - .17, y, -.85), (q * .45 + .17, y, -.85)], .04, .04, IRON, sides=6, tone=.45)
        s.bar([(q * .42, 1.44, -.85), (q * 1.1, 1.45, -.72), (q * 1.72, 1.45, -.38)], .1, .13, tone=.95, taper=(1.1, .55), rough=.006, seg=.12); s.bar([(q * 1.7, 1.45, -.38), (q * .5, 1.46, .4), (0, 1.47, .72)], .026, .026, CLOTH, sides=6, seg=.2, rough=.001, tone=A(.6, .5, .34))
        g = np.linspace(0, 6.2832, 9)[:-1]; [s.bar([(q * .19, 1.36, 1.45), (q * .19, 1.36 + np.sin(a) * .34, 1.45 + np.cos(a) * .34)], .035, .035, sides=6, tone=.8) for a in g[::2]]; s.lathe([(.02, 0), (.085, 0), (.085, .05), (.02, .05)], IRON, .45, 12, (q * .15, 1.36, 1.45), turn((0, 0, 1), -q * np.pi / 2))
    s.bar([(-.2, 1.36, 1.45), (.2, 1.36, 1.45)], .12, .12, up=(0, 1, 0), square=2, sides=12, tone=.7); rope(s, (0, 1.36, 1.45), 0, .075, 6); s.bar([(0, 1.45, 1.36), (0, 1.5, .8)], .024, .024, CLOTH, sides=5, tone=A(.55, .44, .28)); s.block((0, 1.5, .78), (.07, .05, .1), slot=IRON, tone=.5)
    s.bar([(0, 1.535, .7), (0, 1.535, -1.5)], .045, .045, square=2, sides=8, tone=1.1); s.bar([(0, 1.535, -1.48), (0, 1.535, -1.82)], .1, .035, IRON, sides=6, square=1.4, taper=(1., .05), tone=.55)
    for k in range(7): x = .95 + .09 * (k % 4); y = .1 + .08 * (k // 4); s.bar([(x, y, -.4 + r.normal(0, .05)), (x, y, 1.5)], .05, .05, square=2, sides=7, tone=r.uniform(.8, 1.1)); s.bar([(x, y, -.4), (x, y, -.68)], .09, .03, IRON, sides=6, taper=(1, .05), tone=.55)      # spare bolts
    return s


def screen(seed):
    """A timber screen that heightens the parapet: loopholed boards on props, with wet hides against fire arrows. The enemy is at -z."""
    s = Piece(seed); r = s.r; top = lambda x: 1.72 + .1 * np.sin(x * 2.3 + seed)
    planks(s, -2.55, 2.55, 0, top, 0, loops=((-1.5, .95, 1.4), (.02, .95, 1.4), (1.55, .95, 1.4)))
    for y in (.35, 1.52): s.bar([(-2.6, y, .07), (2.6, y + r.normal(0, .02), .07)], .08, .15, tone=.6)
    for x in (-2.2, 0, 2.2): s.bar([(x, -.05, .15), (x, 1.62, .15)], .13, .13, up=(0, 0, 1), sides=8, tone=.6); s.bar([(x, 1.35, .17), (x, 0, 1.1)], .1, .12, up=(1, 0, 0), sides=8, tone=.55); s.bar([(x, .04, .1), (x, .04, 1.25)], .14, .08, tone=.5)
    hide(s, -2.45, -1.7, .1, 1.62, -.03, -1, seed); hide(s, -1.2, -.25, .2, .92, -.03, -1, seed + 1); hide(s, .3, 1.3, .15, 1.66, -.03, -1, seed + 2)
    for _ in range(7): x, y = r.uniform(-2.3, 2.3), r.uniform(.3, 1.4); d = A(r.normal(0, .12), r.uniform(.15, .5), -1.); d /= np.linalg.norm(d); p = A(x, y, -.05); s.bar([p, p + d * .62], .012, .012, square=2, sides=5, tone=1.2); [s.bar([p + d * .5, p + d * .62], .055, .004, CLOTH, up=u, sides=5, tone=A(.75, .7, .6)) for u in ((1, 0, 0), (0, 1, 0))]      # arrows that struck
    return s


def mantlet():
    """A shield on wheels, six metres wide, that a file of men pushes ahead of it. The enemy is at +z."""
    s = Piece(408); r = s.r; o = Piece(409); planks(o, -3., 3., 0, lambda x: 2.4 - .1 * abs(np.sin(x * 1.7)), 0, .3, .07, loops=((-2., 1.35, 1.72), (0., 1.35, 1.72), (2., 1.35, 1.72)))
    for y in (.4, 1.1, 2.05): o.bar([(-3.05, y, -.09), (3.05, y, -.09)], .1, .2, tone=.6)
    for x in (-2.95, 2.95): o.bar([(x, 0, .02), (x, 2.3, .02)], .1, .13, IRON, up=(0, 0, 1), sides=6, tone=.42)
    [hide(o, a, a + w, b, 2.3, .04, 1, k + 60) for k, (a, w, b) in enumerate(((-2.85, 1.1, .5), (-1.6, 1.2, .9), (.35, 1.2, .35), (1.75, 1.05, .8)))]; s.join(o, turn((1, 0, 0), -.2), (0, .22, .1))
    for x in (-2.5, 0, 2.5): s.bar([(x, .5, -.1), (x, .55, -2.3)], .14, .16, tone=.6); s.bar([(x, 2.2, -.45), (x, .6, -1.9)], .11, .13, up=(1, 0, 0), tone=.55)
    s.bar([(-3.1, .5, -1.1), (3.1, .5, -1.1)], .13, .13, tone=.6); [wheel(s, .5, (x, .5, -1.1), heading(np.pi / 2)) for x in (-2.95, 2.95)]; s.bar([(-2.8, .98, -2.2), (2.8, .98, -2.2)], .09, .09, square=2, sides=8, tone=.9); [s.bar([(x, .5, -2.2), (x, 1., -2.2)], .09, .09, up=(0, 0, 1), sides=8) for x in (-2.5, 0, 2.5)]
    return s


def ditch(seed, way=99.):
    """14 m of the fire ditch along x. The ground itself is cut 1.7 m deep and 8 m wide about z = 1 (Shape in Core/StrandTown.cpp); this fills it with
    faggots, pitch and pointed stakes, and strews the spoil bank behind it with stones. Heights are from the middle of the cut's lip.
    way: where a banked field way crosses it, laid with hurdles."""
    s = Piece(seed); r = s.r; floor = lambda z: -1.7 * max(0., 1 - abs(z - 1.) / 4); clear = lambda x: abs(x - way) > 4.2
    for _ in range(26):      # bundles of brushwood, black with pitch
        x, z = r.uniform(-6.6, 6.6), 1 + r.normal(0, .75); y = floor(z) + r.uniform(.1, .45); a = r.normal(0, .7); d = A(np.cos(a), r.normal(0, .08), np.sin(a) * .6); L = r.uniform(.6, 1.0); u = A(-d[2], 0, d[0]); t = r.uniform(.3, .75)
        if not clear(x): continue
        for _ in range(13): q = u * r.normal(0, .11) + A(0, 1, 0) * r.normal(0, .1); s.bar([A(x, y, z) + q - d * L * r.uniform(.8, 1.1), A(x, y, z) + q * 1.1 + d * L * r.uniform(.8, 1.15)], .035, .035, square=2, sides=5, seg=.4, tone=t * r.uniform(.7, 1.3), rough=.006, jag=(.05, .05))
        [s.bar([A(x, y, z) + d * k + u * np.cos(g) * .22 + A(0, 1, 0) * np.sin(g) * .2 for g in np.linspace(0, 6.2832, 11)], .035, .03, CLOTH, sides=5, seg=.1, tone=A(.4, .32, .2)) for k in (-L * .4, L * .4)]
    x = -6.8
    while x < 6.9:
        if not clear(x): x += .4; continue
        z = 3.1 + r.normal(0, .25); b = A(x, floor(z) - .4, z); s.bar([b, b + A(r.normal(0, .12), 1.75, -1.25)], .12, .12, square=2, sides=9, rough=.012, tone=r.uniform(.6, 1.)); s.bar([b + A(0, 1.74, -1.245), b + A(0, 2.05, -1.48)], .12, .12, square=2, sides=9, taper=(1, .05), tone=1.5); x += r.uniform(.5, 1.)
    bank = lambda z: floor(z) + .55 * max(0., 1 - abs(z - 9) / 4)
    for _ in range(420):
        x, z = r.uniform(-7, 7), r.choice([-3.4, 5.6, 8.6]) + r.normal(0, .8)
        if not clear(x): continue
        k = .035 + .1 * r.random() ** 2.5; s.block((x, bank(z) + k * .1, z), r.uniform(.5, 1.3, 3) * k * A(1.2, .8, 1.2), turn(r.normal(size=3), 2), .09, 5, tone=r.uniform(.35, .7) * A(.8, .68, .5))      # clods and stones from the digging
    if way < 9:
        for z in np.arange(-3.2, 5.4, .23): s.bar([(way - 1.7 + r.normal(0, .12), .03, z), (way, .05 + r.normal(0, .01), z + r.normal(0, .03)), (way + 1.7 + r.normal(0, .12), .03, z)], .13, .09, square=2, sides=7, tone=r.uniform(.4, .8), jag=(.05, .05))      # poles laid side by side against the mud
    return s


def beam():
    """The bar of the town gate: one squared oak, shod and strapped with iron."""
    s = Piece(415); s.bar([(-3.68, .2, 0), (3.68, .2, 0)], .44, .4, sides=16, rough=.02, tone=.65); [s.bar([(x - .1, .2, 0), (x + .1, .2, 0)], .48, .44, IRON, sides=16, tone=.42) for x in (-3.5, -2.2, -.8, .8, 2.2, 3.5)]; [s.bar(np.stack([x + np.cos(g) * .13, .5 + np.sin(g) * .13, g * 0], 1), .035, .035, IRON, sides=6, seg=.06, tone=.5) for x in (-1.5, 1.5) for g in [np.linspace(0, 6.2832, 15)]]; return s


def barricade():
    """What a street throws across itself in a hurry: a cart on its side, doors, benches, barrels and beams."""
    s = Piece(416); r = s.r; o = Piece(417); [o.bar([(x, 0, -1.3), (x, 0, 1.3)], .22, .05, sides=6, tone=r.uniform(.5, .9)) for x in np.arange(-.6, .7, .23)]; [o.bar([(q * .6, -.1, -1.4), (q * .6, -.1, 2.2)], .1, .12, tone=.7) for q in (-1, 1)]; [wheel(o, .55, (q * .82, -.12, 0), heading(np.pi / 2)) for q in (-1, 1)]; s.join(o, heading(np.pi / 2) @ turn((0, 0, 1), 1.32), (.2, .72, 0))
    for q in (-2.3, 2.1): d = Piece(int(420 + q)); planks(d, -.55, .55, 0, 1.95, 0, .21); [d.bar([(-.55, y, .05), (.55, y, .05)], .05, .14, tone=.6) for y in (.3, 1.6)]; s.join(d, heading(r.normal(0, .25)) @ turn((1, 0, 0), r.uniform(-.35, -.15)), (q, 0, -.35))
    [s.bar([(a, y, z), (b, y2, z2)], .26, .24, tone=r.uniform(.5, .8), rough=.02, jag=(.1, .1)) for a, y, z, b, y2, z2 in ((-3., .15, .5, 1.6, .3, .7), (-1.2, .95, .35, 3.1, .5, .3), (-2.8, 1.25, -.05, .9, 1.62, .1), (-.4, .2, -.7, 2.9, .2, -.5))]
    barrel(s, (-2.9, .45, .2), np.eye(3)); barrel(s, (2.95, .45, .1), np.eye(3), .95); barrel(s, (-1.3, .32, .95), turn((1, 0, .3), 1.57)); [s.block((r.uniform(-2.4, 2.4), .2 + .35 * (k % 2), .75 + r.normal(0, .15)), r.uniform(.2, .34, 3) * A(1.2, .6, 1), heading(r.random() * 3), .05, 7, A(.6, .49, .34) * r.uniform(.75, 1.1), CLOTH) for k in range(9)]
    [s.bar([(x, 1.28, -.2), (x, 1.28, -.2 + .01), (x + 1.3, 1.36, .1)], .34, .05, tone=.8) for x in (.7,)]; litter_straw(s, 200, 2.6); return s


def bolt():
    """A bolt of the wall engine, as long as two men. Its head is at +z."""
    s = Piece(418); s.bar([(0, 0, -1.55), (0, 0, 1.4)], .1, .1, square=2, sides=12, rough=.003, tone=.9, taper=(.85, 1.1)); s.bar([(0, 0, 1.3), (0, 0, 1.55), (0, 0, 2.)], .2, .07, IRON, square=1.4, sides=8, seg=.08, taper=(1.1, .04), tone=.6); s.bar([(0, 0, 1.2), (0, 0, 1.42)], .125, .125, IRON, square=2, sides=12, tone=.45); [s.bar([(0, 0, -1.5), (0, 0, -.95)], .36, .012, WOOD, up=u, sides=6, square=3, taper=(1, .5), tone=1.2) for u in ((1, 0, 0), (0, 1, 0))]; return s


def refuge():
    """The stone storehouse where the families shelter: 12 m square under a slate roof, its wide door towards the wall at -z."""
    s = Piece(419); r = s.r; W, H = 6., 4.9
    leaf(s, (W, -W), (-W, -W), -2.5, H, .55, (0, -1), None, [(W, -1., 1.75, 4.9), (2.2, 2.2, .3, 1.2), (9.8, 2.2, .3, 1.2)], wear=.035, **CHEAP); leaf(s, (-W, W), (W, W), -2.5, H, .55, (0, 1), None, [(u, 2.4, .16, 1.4) for u in (2.5, 6, 9.5)], wear=.035, **CHEAP)
    for q in (-1, 1): a, b = (q * W, W), (q * W, -W); a, b = (a, b) if q > 0 else (b, a); leaf(s, a, b, -2.5, H, .55, (q, 0), None, [(u, 2.4, .16, 1.4) for u in (2.5, 6, 9.5)], wear=.035, **CHEAP); panel(s, (q * (W - .56), -.2, q * W * .98), (0, 0, -q * 1.96 * W), (0, H, 0), .42, STONE, .02, .5); [s.block((q * (W + .3), y, z), (.36 - .05 * k, .52, .42), wear=.045) for z in (-4.2, 0, 4.2) for k, y in enumerate((-.3, .7, 1.7, 2.7))]
    panel(s, (W * .98, -.2, W - .56), (-1.96 * W, 0, 0), (0, H, 0), .42, STONE, .02, .5)
    for q in (-1, 1): leaf(s, (-1.85, -W - .05) if q < 0 else (1.85, -W + 1.), (-1.85, -W + 1.) if q < 0 else (1.85, -W - .05), -.4, 3.9, .4, (-q, 0), wear=.035, **CHEAP); d = Piece(430 + q); planks(d, 0, 1.75, .05, 3.7, 0, .24, .08); [d.bar([(0, y, .06), (1.6, y, .06)], .03, .14, IRON, sides=6, tone=.42) for y in (.5, 3.1)]; s.join(d, heading((np.pi + .5) if q > 0 else -.5), (q * 1.8, 0, -W - .1))
    s.bar([(-2.3, 4.08, -W - .02), (2.3, 4.08, -W - .02)], .62, .36, tone=.55, rough=.02)
    for z in np.arange(-W + .8, W, 1.7): s.bar([(-W + .3, H - .1, z), (W - .3, H - .1, z)], .26, .3, tone=.5, rough=.016)
    for x in np.arange(-W + .4, W - .2, .42): s.bar([(x, .01, -W + .4), (x, .01, W - .5)], .41, .05, sides=6, seg=1.5, tone=r.uniform(.4, .7))
    tiled(s, 12.2, W, H, 3.6, A(.4, .42, .47), .45, .03)
    for q in (-1, 1): F = np.array([[0, 1, 2]]) if q > 0 else np.array([[1, 0, 2]]); P = np.array([(-W, H, q * (W - .3)), (W, H, q * (W - .3)), (0, H + 3.55, q * (W - .3))], float); s.add(P, P[:, :2], F, STONE, .75); s.bar([(-W, H, q * W), (W, H, q * W)], .4, .3, tone=.5); [s.bar([(x, H, q * W), (x, H + 3.5 * (1 - abs(x) / W), q * W)], .22, .22, up=(0, 0, 1), tone=.5) for x in (-3, -1.5, 0, 1.5, 3)]
    for p in ((-4.6, .45, 4.6), (-3.9, .45, 4.9), (4.7, .45, 4.5)): barrel(s, p, np.eye(3))
    litter_straw(s, 700, 5.); return s


def quartered(u, v):
    """The attackers' standard: russet and black quarters round a gold lozenge, hemmed with gold."""
    x, y = (u - .5) * 2, (v - .5) * 2; C = np.where(((x > 0) ^ (y > 0))[..., None], A(.42, .09, .05), A(.07, .055, .06)); z = np.abs(x) * 1.0 + np.abs(y) * .8; C = np.where((np.abs(z - .5) < .07)[..., None], A(1.1, .68, .16), C); C = np.where((z < .26)[..., None], A(1.1, .68, .16), C); return np.where(((np.abs(y) > .9) | (np.abs(x) > .93))[..., None], A(1., .62, .15), C)
