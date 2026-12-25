"""What the people the player can be wear over the tunic of their army: armour of their own, and cloth of their own.

  python tools/battle/hero_armour.py jeyne      one or more names, separated by commas
  python tools/battle/hero_armour.py cloth      the cloth texture that all of them share

Writes Content/StrandData/hero_N_armour.smesh (material: the weapons' atlas T_Close) and hero_N_dress.smesh (material:
T_HeroCloth), where N is the number in Core/StrandHeroes.cpp. They follow the painted portraits in Content/Interface.
Same space and joints as soldier_armour.py.
"""
import os
import sys
from math import pi, tau

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "faces")]
import smesh
import soldier_armour as SA
from soldier_armour import X, Y, Z, unit, rivet, strip, links, HIDE, IRON, BRASS, STEEL, FORGED, POLISHED, BUFF, Weapon

CHEST, NECK = 2, 3


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ cloth texture: four cells across, drawn in the upper half
# and the lower left quarter, because the material reads the lower right quarter as the front of a shield
CELLS = dict(red=(0, 0), grey=(1, 0), green=(2, 0), vine=(3, 0), linen=(0, 1), wine=(1, 1), quilt=(2, 1), black=(3, 1),
             bronze=(0, 2), dark=(1, 2), dragon=(0, 3), gilt=(1, 3))
DYES = dict(red=(.092, .0095, .0125), grey=(.029, .028, .028), green=(.017, .043, .020), vine=(.017, .043, .020),
            linen=(.42, .38, .30), wine=(.085, .012, .018), quilt=(.040, .058, .026), black=(.014, .014, .016),
            bronze=(.33, .150, .062), dark=(.105, .108, .118), dragon=(.092, .0095, .0125), gilt=(.36, .20, .080))
METAL = ('bronze', 'dark', 'gilt')
# stand-ins for a cell of the cloth texture where soldier_armour.py wants a rectangle of the weapons' atlas; see sort_metals
TILE = {k: (10. + 2 * i, 0., 11. + 2 * i, 1.) for i, k in enumerate(METAL)}


def cell_uv(cell, s, t):
    """Texture coordinates inside a cell. s and t count cells and are folded back and forth, so that cloth may be long."""
    fold = lambda x: np.abs((np.asarray(x) % 2) - 1) * .96 + .02
    c, r = CELLS[cell]
    return np.stack(np.broadcast_arrays((c + fold(s)) / 4, (r + fold(t)) / 4), -1)


def dragon_thread(n):
    """A coiled dragon in gold thread, drawn as strokes that swell and taper."""
    from PIL import Image, ImageDraw
    from scipy.interpolate import PchipInterpolator
    k = 3
    im = Image.new('L', (n * k, n * k))
    d = ImageDraw.Draw(im)

    def stroke(points, wide):
        p = np.asarray(points, float)
        t = np.linspace(0, len(p) - 1, 160)
        q = PchipInterpolator(np.arange(len(p)), p)(t) * n * k
        w = np.interp(t, np.arange(len(p)), wide) * n * k
        for (px, py), r in zip(q, w): d.ellipse([px - r, py - r, px + r, py + r], fill=255)
    # body: from the tail in the middle, out and round, up into the neck
    a = np.linspace(-.6, 4.9, 13)
    r = np.linspace(.09, .27, 13)
    body = np.c_[.47 + r * np.cos(a), .60 + r * np.sin(a) * .85]
    stroke(body, np.linspace(.003, .021, 13))
    stroke([body[-1], (.60, .30), (.70, .22), (.80, .21), (.88, .26)], [.021, .021, .019, .021, .007])
    stroke([(.80, .23), (.85, .30), (.90, .32)], [.010, .008, .003])      # lower jaw
    stroke([(.78, .19), (.72, .13), (.64, .11)], [.009, .006, .002])      # horns
    stroke([(.80, .19), (.77, .12), (.71, .07)], [.007, .005, .002])
    root = (.55, .36)
    for tip, bend in (((.16, .07), (.36, .12)), ((.08, .22), (.32, .22)), ((.10, .38), (.33, .32))): stroke([root, bend, tip], [.010, .008, .002])
    for b, c, e in (((.16, .07), (.16, .15), (.08, .22)), ((.08, .22), (.13, .29), (.10, .38))): stroke([b, c, e], [.003, .005, .003])
    for i in range(2, 12):
        o = np.array([np.cos(a[i]), np.sin(a[i]) * .85])
        s = np.array([-o[1], o[0]])
        stroke([body[i] + o * .018, body[i] + o * .040 + .010 * s, body[i] + o * .058 + .024 * s], [.008, .005, .001])
    return np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255


def metal_cell(name, n, rng, x, y):
    """Hammered metal: shallow dents, bright rubbed places, soot and a little verdigris in the hollows."""
    from scipy.ndimage import gaussian_filter
    soft = lambda s: (lambda g: (g - g.mean()) / g.std())(gaussian_filter(rng.normal(size=(n, n)), s, mode='wrap'))
    dent, rub, soot = soft(11), sstep(.3, 1.9, soft(20) + .5 * soft(3)), sstep(.2, 1.7, soft(26) + .6 * soft(5))
    line = np.zeros((n, n))
    for k in range(70):
        a, (px, py) = rng.uniform(0, pi), rng.uniform(0, 1, 2)
        along, off = (x - px) * np.cos(a) + (y - py) * np.sin(a), (y - py) * np.cos(a) - (x - px) * np.sin(a)
        line = np.maximum(line, sstep(.0016, .0004, np.abs(off)) * sstep(.05, .02, np.abs(along)))
    base = np.array(DYES[name])[None, None] * (1 + .07 * dent + .10 * soft(2.))[..., None]
    base = base * (1 + .75 * rub)[..., None] * (1 - .62 * soot)[..., None] + .10 * line[..., None]
    height = .9 * dent - 2 * line
    if name != 'dark':
        green = sstep(1.5, 2.4, soft(16))[..., None]
        base = base * (1 - .5 * green) + .5 * green * np.array((.045, .085, .062))
    if name == 'gilt':
        # scrollwork cut into it
        wave = np.abs(np.sin(tau * 3 * x) * .22 + .5 - y)
        curl = np.abs(np.hypot((x * 6 + .5) % 1 - .5, (y - .5 - .20 * np.where(np.floor(x * 6 + .5) % 2, -1, 1)) * 6) / 6 - .045)
        cut = sstep(.016, .007, np.minimum(wave, curl))
        base *= (1 - .78 * cut)[..., None]
        height -= 9 * cut
    return base, height, np.clip(.44 - .13 * rub + .24 * soot + .03 * soft(2.), .25, .8), 1 - .45 * soot


def paint_cloth(size=2048):
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    n = size // 4
    rng = np.random.default_rng(5)
    colour = np.full((size, size, 3), .02)
    height, rough, metal = np.zeros((size, size)), np.full((size, size), .86), np.zeros((size, size))
    y, x = np.mgrid[0:n, 0:n] / n
    for name, (c, r) in CELLS.items():
        soft = lambda s: (lambda g: (g - g.mean()) / g.std())(gaussian_filter(rng.normal(size=(n, n)), s, mode='wrap'))
        blot, streak, fluff = soft(38), gaussian_filter(rng.normal(size=(n, n)), (30, 1.2), mode='wrap'), soft(1.6)
        streak /= streak.std()
        base = np.array(DYES[name])[None, None] * np.clip(1 + .16 * blot + .10 * streak + .10 * fluff, .45, 1.7)[..., None]
        # wear: threadbare places are paler, damp and dirt settle in others
        bare, dirt = sstep(1.1, 2.4, soft(14) + .4 * fluff), sstep(.9, 2.2, soft(30))
        base = base * (1 - .30 * bare[..., None]) + bare[..., None] * .30 * (base.mean() * .5 + np.array((.09, .075, .06)))
        base *= 1 - .45 * dirt[..., None] * np.array((.8, .9, 1.))
        h = .5 * soft(9) + .35 * fluff + .5 * streak
        if name == 'quilt':
            d = np.minimum(np.abs(((x + y) * 6) % 1 - .5), np.abs(((x - y) * 6) % 1 - .5)) * 2
            seam = np.minimum(np.abs(((x + y) * 6 + .5) % 1 - .5), np.abs(((x - y) * 6 + .5) % 1 - .5)) * 2
            h = h * .5 + 26 * np.sqrt(np.clip(seam, 0, 1))
            base *= (.45 + .75 * sstep(0, .25, seam))[..., None]
        if name == 'vine':
            # a woven border along one edge: a stem, leaves to either side, and a gold cord above and below
            stem = .10 + .012 * np.sin(x * tau * 4)
            gold = np.exp(-((y - stem) / .0045) ** 2)
            for k in range(24):
                cx, up = (k + .5) / 24, 1 if k % 2 else -1
                u, v = x - cx, (y - .10 - .012 * np.sin(cx * tau * 4)) * up
                a, b = .75 * u + .66 * v, -.66 * u + .75 * v
                gold = np.maximum(gold, sstep(1, .75, ((a - .020) / .020) ** 2 + (b / .0080) ** 2))
            for e in (.040, .160): gold = np.maximum(gold, np.exp(-((y - e) / .006) ** 2) * (.7 + .3 * np.sin(x * tau * 90 + y * 900)))
            gold *= .85 + .15 * np.clip(fluff, -2, 1)
            base = base * (1 - gold[..., None]) + gold[..., None] * np.array((.30, .19, .055)) * (1 + .25 * streak[..., None])
            h += 5 * gold
            rough[r * n:(r + 1) * n, c * n:(c + 1) * n] = .86 - .34 * gold
        s = np.s_[r * n:(r + 1) * n, c * n:(c + 1) * n]
        if name == 'dragon':
            thread = dragon_thread(n)
            base = base * (1 - thread[..., None]) + thread[..., None] * np.array((.33, .235, .125)) * (1 + .3 * np.sin((x + y) * 420))[..., None]
            h += 6 * thread
            rough[s] = .86 - .3 * thread
        if name in METAL: base, h, rough[s], metal[s] = metal_cell(name, n, rng, x, y)
        colour[s], height[s] = base, h
    gy, gx = np.gradient(height)
    k = np.stack([-gx * .10, gy * .10, np.ones_like(gx)], -1)
    k = k / np.linalg.norm(k, axis=-1, keepdims=True)
    srgb = np.where(colour <= .0031308, colour * 12.92, 1.055 * np.maximum(colour, 1e-6) ** (1 / 2.4) - .055)
    art = os.path.join(HERE, '..', '..', 'unreal', 'Strand', 'Art', 'Textures')
    byte = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    byte(srgb).save(os.path.join(art, 'T_HeroCloth_BaseColor.jpg'), quality=91, subsampling=0)
    byte(k * .5 + .5).save(os.path.join(art, 'T_HeroCloth_Normal.jpg'), quality=91, subsampling=0)
    byte(np.stack([np.ones_like(rough), rough, metal], -1)).save(os.path.join(art, 'T_HeroCloth_ORM.jpg'), quality=91, subsampling=0)


# ------------------------------------------------------------------ draping
class Under:
    """Everything a cloth lies on, seen from the neck outwards: for each direction, the highest point at each distance."""
    N, R = 144, np.linspace(.055, .36, 62)

    def __init__(self, parts):
        p = np.concatenate([v[f].mean(1) if q else v for v, f in parts for q in (0, 1)])[:, :3]
        p = p[(p[:, 1] > 1.02) & (p[:, 1] < 1.64)]
        a, r = np.arctan2(p[:, 0], p[:, 2] + .01), np.hypot(p[:, 0], p[:, 2] + .01)
        i, j = np.round(a / tau * self.N).astype(int) % self.N, np.round((r - self.R[0]) / (self.R[1] - self.R[0])).astype(int)
        ok = (j >= 0) & (j < len(self.R))
        top = np.full((self.N, len(self.R)), -1.)
        np.maximum.at(top, (i[ok], j[ok]), p[ok, 1])
        for _ in range(2): top = np.maximum(top, np.maximum(np.roll(top, 1, 0), np.roll(top, -1, 0)))
        self.top = top

    def line(self, k, start):
        """The taut line from a start (r, y) over everything and down, as points an even step apart."""
        y = self.top[k]
        ok = (y > 0) & (self.R > start[0])
        pts = [start] + list(zip(self.R[ok], y[ok]))
        # upper hull: cloth bridges hollows
        hull = []
        for q in pts:
            while len(hull) > 1 and (hull[-1][0] - hull[-2][0]) * (q[1] - hull[-2][1]) - (hull[-1][1] - hull[-2][1]) * (q[0] - hull[-2][0]) >= 0: hull.pop()
            hull.append(q)
        hull = np.array(hull)
        # it leaves the body where that falls away steeply, and hangs
        slope = np.diff(hull[:, 1]) / np.maximum(np.diff(hull[:, 0]), 1e-4)
        stop = np.flatnonzero(slope < -2.6)
        if len(stop): hull = hull[:stop[0] + 1]
        hull = np.concatenate([hull, [[hull[-1, 0] + .035, hull[-1, 1] - .60]]])
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(hull, axis=0), axis=1))]
        at = np.arange(0, .5, .004)
        return np.stack([np.interp(at, L, hull[:, 0]), np.interp(at, L, hull[:, 1])], 1)


def shawl(under, cell, length, folds=4.2, depth=.018, seed=1, neck=(.080, 1.560), lift=.010, rows=46, arms=0., dip=0., border=False):
    """A wide scarf wound round the neck. length(a) is how far it comes down in each direction, 0 being the front."""
    from scipy.ndimage import gaussian_filter, gaussian_filter1d
    rng = np.random.default_rng(seed)
    n = under.N
    lines = np.stack([under.line(k, neck) for k in range(n)])
    lines = gaussian_filter1d(lines, 2.2, axis=0, mode='wrap')
    lines = gaussian_filter1d(lines, 3., axis=1, mode='nearest')
    a = np.arange(n + 1) / n * tau
    lines = np.concatenate([lines, lines[:1]])
    signed = (a + pi) % tau - pi
    L = gaussian_filter1d(length(signed)[:-1], 2., mode='wrap')
    L = np.r_[L, L[0]]
    t = np.linspace(0, 1, rows)
    s = t[None] * L[:, None]
    at = np.arange(0, .5, .004)
    r = np.stack([np.interp(s[i], at, lines[i, :, 0]) for i in range(n + 1)])
    y = np.stack([np.interp(s[i], at, lines[i, :, 1]) for i in range(n + 1)])
    dr, dy = np.gradient(r, axis=1), np.gradient(y, axis=1)
    k = np.maximum(np.hypot(dr, dy), 1e-6)
    nr, ny = -dy / k, dr / k
    # folds run round the neck, drift down across the breast, and die out towards the hem
    wander = gaussian_filter(rng.normal(size=(n, rows)), (9, 5), mode=('wrap', 'nearest'))
    wander = np.concatenate([wander / wander.std(), wander[:1] / wander.std()])
    drift = .55 * np.sin(a + 1.9) + .30 * np.sin(2 * a + .4)
    phase = folds * (s / .16) + drift[:, None] + .30 * wander
    ridge = np.abs(np.sin(pi * phase)) ** .75
    small = np.abs(np.sin(pi * (2.3 * phase + .7 * np.sin(3 * a)[:, None] + .5 * wander)))
    size = depth * (1.15 - .75 * t)[None] * (1 + .35 * np.sin(a * 3 + 1.)[:, None])
    out = lift + size * ridge * 1.4 + .28 * size * small + .002 * wander
    out *= sstep(0, .10, t)[None] * .85 + .15
    r, y = r + nr * out, y + ny * out
    y -= dip * (np.exp(-(signed / .95) ** 2)[:, None]) * (1 - t[None]) ** 1.3      # lower at the throat, clear of the chin
    # the hem turns under
    r = np.concatenate([r, r[:, -1:] - .004, r[:, -1:] - .012], 1)
    y = np.concatenate([y, y[:, -1:] - .003, y[:, -1:] + .010], 1)
    p = np.stack([np.sin(a)[:, None] * r, y, np.cos(a)[:, None] * r - .01], -1).transpose(1, 0, 2)
    m = Weapon(CHEST)
    s2 = np.concatenate([s, s[:, -1:] + .004, s[:, -1:] + .015], 1).T
    outward = np.stack([np.sin(a), np.full(n + 1, .5), np.cos(a)], -1)[None]
    # with a border, the woven edge of the cell lies along the hem
    down = 1 + np.maximum(L[None] - s2, 0) / .34 if border else s2 / .16
    m.panel(p, np.broadcast_to(outward, p.shape), (0, 0, 1, 1), cell_uv(cell, a[None] / tau * 6, down))
    v = m.vertices[-1]
    shade = np.concatenate([.42 + .58 * sstep(0, .8, ridge), np.full((n + 1, 2), .4)], 1).T
    v[:, 16] = shade.ravel()
    # it turns with the neck at the top, and goes a little way with the arms where it lies on them
    high = sstep(1.535, 1.590, v[:, 1])
    arm = arms * sstep(.13, .25, np.abs(v[:, 0]))
    v[:, 8], v[:, 9], v[:, 10] = CHEST, NECK, np.where(v[:, 0] > 0, 5, 11)
    v[:, 12], v[:, 13], v[:, 14] = (1 - arm) * (1 - .7 * high), (1 - arm) * .7 * high, arm
    return m


def tail(m, under, cell, path, width, seed=2, rows=40, across=15, border=False):
    """The loose end of a scarf, hanging down from it."""
    rng = np.random.default_rng(seed)
    path = np.asarray(path, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    at = np.linspace(0, L[-1], rows)
    from scipy.interpolate import PchipInterpolator
    c = PchipInterpolator(L, path)(at)
    side = unit(np.cross(np.gradient(c, axis=0), c * (1, 0, 1)))
    out = unit(np.cross(side, np.gradient(c, axis=0)))
    out *= np.sign((out * c * (1, 0, 1)).sum(1, keepdims=True))
    x = np.linspace(-1, 1, across)
    wide = np.interp(at / L[-1], [0, .15, 1], [.55, .8, 1.]) * width / 2
    wave = .010 * np.cos(x[None] * 7 + at[:, None] * 6 + seed) * np.interp(at / L[-1], [0, 1], [.8, 1.2])[:, None]
    ragged = rng.uniform(-.012, .008, across) * sstep(.85, 1, at / L[-1])[:, None]
    p = c[:, None] + side[:, None] * (x[None] * wide[:, None])[..., None] + out[:, None] * wave[..., None] + Y * ragged[..., None]
    for face in (1, -1):
        m.panel(p + face * .0015 * out[:, None], face * out[:, None], (0, 0, 1, 1), cell_uv(cell, at[:, None] / .30, 1.01 + (x[None] + 1) * .095) if border else cell_uv(cell, x[None] * width * 3 + .5, at[:, None] / .16))
        v = m.vertices[-1]
        v[:, 16] = np.clip(.72 + 20 * (wave * face), .35, 1).ravel()


# ------------------------------------------------------------------ armour
def mail_collar(m, w, low=1.462, wide=.098, rows=11, count=70, stout=0.):
    """Mail that stands up round the neck and spreads over the collarbones."""
    m.joint = CHEST

    def hang(t, j, inside=0.):
        s = j / (rows - 1)
        front = np.maximum(np.cos(t), 0.) ** 2
        r = .070 + .010 * sstep(0, .35, s) + wide * sstep(.25, 1, s) + stout * sstep(.15, .7, s) - inside
        return np.sin(t)[:, None] * X * (r * (1 + .10 * s)) + np.cos(t)[:, None] * Z * (r * .94) + (1.566 - (1.566 - low) * s - .030 * front * s - .012 * front)[:, None] * Y - .006 * Z
    for j in range(rows):
        t = (np.arange(count) + .5 * (j % 2)) * tau / count
        normal = np.sin(t)[:, None] * X + np.cos(t)[:, None] * Z
        sideways = np.cos(t)[:, None] * X - np.sin(t)[:, None] * Z
        links(m, hang(t, j), .94 * sideways + (.342 if j % 2 else -.342) * normal, unit(np.broadcast_to(Y, normal.shape) - .55 * (j / rows) * normal), .0078, lambda i: STEEL if i % 4 == 0 else IRON)
        for v in m.vertices[-count:]:
            up = float(sstep(1.50, 1.57, v[:, 1].mean())) * .8
            v[:, 8:10], v[:, 12], v[:, 13] = (CHEST, NECK), 1 - up, up
    t = np.linspace(0, tau, 49)
    n = np.sin(t)[:, None] * X + np.cos(t)[:, None] * Z
    m.panel([hang(t, 0, -.001) + .010 * Y - .012 * n, hang(t, 0, .001) + .012 * Y] + [hang(t, j, .006) for j in np.linspace(0, rows - 1, 7)], n, HIDE)
    v = m.vertices[-1]
    up = sstep(1.50, 1.57, v[:, 1]) * .8
    v[:, 8:10], v[:, 12], v[:, 13] = (CHEST, NECK), 1 - up, up


def ridged_plate(m, cloth, shell, trim):
    """A plain, strong breastplate: a sharp ridge down the middle, an upper plate lapped over a belly plate, straps on top."""
    start = len(m.vertices)
    m.joint = CHEST
    a = np.linspace(-1.44, 1.44, 49)[:, None]
    n = X * np.sin(a) + Z * np.cos(a)

    def edge(t, off, low, upper):
        y = low + (upper - low) * t
        keel = .026 * np.exp(-np.abs(a) * 6.5) * np.clip((1.47 - y) / .10, .25, 1)
        breast = .017 * np.exp(-((np.abs(a) - .42) / .34) ** 2) * np.exp(-((y - 1.315) / .070) ** 2)
        waist = .006 * np.exp(-((y - 1.12) / .05) ** 2)
        return cloth(y, a, .009 + off) + n * (keel + breast - waist)
    throat = 1.436 - .040 * np.exp(-(a / .32) ** 2) - .165 * np.clip((np.abs(a) - .60) / .84, 0, 1) ** 1.35
    point = 1.155 + .050 * np.exp(-(np.abs(a) / .30)) + .018 * a ** 2
    belly = lambda t, off: edge(t, off, 1.078 + .010 * np.cos(2 * a), 1.262)
    chest = lambda t, off: edge(t, off + .006, point, throat)
    for at, rows in ((belly, 9), (chest, 13)):
        m.panel([at(0, -.012), at(.010, .003), at(.045, .001)] + [at(t, 0) for t in np.linspace(.1, .9, rows)] + [at(.955, .001), at(.99, .003), at(1, -.012)], n, shell)
        for t in ((.02,) if at is belly else (.018, .982)):
            m.panel([at(t - .012, .002), at(t - .006, .0065), at(t + .006, .0065), at(t + .012, .002)], n, trim)
    for i in (4, 9, 14, 19, 29, 34, 39, 44): rivet(m, chest(.055, .003)[i], n[i], .0046, POLISHED)
    for i in range(3, 47, 6): rivet(m, belly(.07, .003)[i], n[i], .0042, POLISHED)
    # shoulder straps with buckles, from the plate over the collarbones
    for s in (-1, 1):
        i = 24 + s * 13
        top = chest(.93, .006)[i]
        path = np.array([top - .055 * Y + .004 * n[i], top + .004 * n[i], top + np.array([s * .004, .040, -.022]), top + np.array([s * .006, .070, -.062])])
        ns = unit(np.array([n[i], n[i] + .3 * Y, n[i] + 1.2 * Y, n[i] + 4 * Y]))
        strip(m, path, .030, ns, HIDE, .0034)
        for e in (-1, 1):
            m.lathe(path[1] - .012 * Y + e * .0165 * X + .004 * n[i], Y, [(-.015, .0026), (.015, .0026)], BRASS, 6)
            m.lathe(path[1] + (-.012 + e * .0145) * Y + .004 * n[i], X, [(-.018, .0026), (.018, .0026)], BRASS, 6)
        rivet(m, path[0] + .003 * n[i], n[i], .0050, BRASS)
    for y in (1.15, 1.27):
        b = np.linspace(1.38, tau - 1.38, 25)[:, None]
        nb = X * np.sin(b) + Z * np.cos(b)
        m.panel([cloth(y + d, b, o) for d, o in ((-.014, .001), (-.012, .006), (.012, .006), (.014, .001))], nb, HIDE)
    SA.follow_spine(m, start)
    return np.concatenate([chest(t, .001) for t in np.linspace(.06, .95, 60)])


def baldric(m, cloth):
    """A strap from her right shoulder to the left hip, over the plate, with a square buckle."""
    start = len(m.vertices)
    t = np.linspace(0, 1, 15)
    a = np.interp(t, [0, 1], [-.72, .98])
    y = np.interp(t, [0, .5, 1], [1.425, 1.245, 1.080])
    n = X * np.sin(a)[:, None] + Z * np.cos(a)[:, None]
    p = cloth(y, a, .024 + .012 * np.exp(-(a / .25) ** 2) + .010 * np.exp(-((y - 1.31) / .07) ** 2))
    strip(m, p, .034, n, HIDE, .0040)
    d, j = unit(p[6] - p[4]), 5
    u = unit(np.cross(d, n[j]))
    for e in (-1, 1):
        m.lathe(p[j] + e * .021 * u + .005 * n[j], d, [(-.023, .0032), (.023, .0032)], BRASS, 6)
        m.lathe(p[j] + e * .021 * d + .005 * n[j], u, [(-.021, .0032), (.021, .0032)], BRASS, 6)
    for j in (2, 8, 10, 12): rivet(m, p[j] + .003 * n[j], n[j], .0038, BRASS)
    SA.follow_spine(m, start)


def surcoat(m, cloth, cell, seed, low=.972, off=.012, folds=(9, 23), deep=1., cloth_size=1., throat=.062):
    """A sleeveless tunic from the collarbones to below the belt, which gathers it in."""
    start = len(m.vertices)
    m.joint = CHEST
    rng = np.random.default_rng(seed)
    a = np.linspace(-pi, pi, 145)[:, None]
    n = X * np.sin(a) + Z * np.cos(a)
    side = np.abs(np.sin(a)) ** 2.2
    top = 1.462 - .110 * side - throat * np.exp(-(a / .75) ** 2)
    p1, p2, p3 = rng.uniform(0, tau, 3)
    rows, shade = [], []
    for t in np.linspace(0, 1, 34):
        y = low + (top - low) * t
        waist = np.exp(-((y - 1.045) / .030) ** 2)
        free = 1 - .85 * waist
        # folds fan out from the belt, and lean a little
        x = a + .25 * (y - 1.045)
        w1, w2 = np.abs(np.sin(folds[0] * x + p1 + 1.3 * np.sin(2 * a + p2))) ** .7, np.sin(folds[1] * x + p3 + 5 * y)
        far = np.exp(-np.abs(y - 1.045) / .16)
        drop = deep * ((.016 * far + .005) * (w1 - .4) + .0026 * w2)
        sag = .010 * np.exp(-((y - 1.095) / .022) ** 2)      # blouses over the belt
        rows.append(cloth(y, a, off * free - .007 * waist + drop * free + sag))
        shade.append(np.clip(.62 + .38 * w1 + .10 * w2, .3, 1) * (1 - .35 * waist))
    rows = [rows[0] - n * .010 + .004 * Y] + rows + [rows[-1] - n * .012 - .002 * Y]
    shade = [shade[0] * .4] + shade + [shade[-1] * .5]
    h = np.array([p_[0, 1] for p_ in rows])
    m.panel(rows, n, (0, 0, 1, 1), cell_uv(cell, a.T / tau * 7 / cloth_size, (np.arange(len(rows)) / len(rows) * 3.1 / cloth_size)[:, None]))
    SA.follow_spine(m, start)
    m.vertices[-1][:, 16] = np.array(shade).ravel()


def hood(m, cell, seed, lean=.10):
    """A hood drawn up over the back of the head, so that the hair at the brow shows. Its foot goes under a mantle."""
    rng = np.random.default_rng(seed)
    C = np.array([0, 1.668, -.030])
    arch = np.linspace(-1, 1, 81)
    a = arch * 2.55
    sweep = np.linspace(lean, pi / 2 - .02, 26)
    rows, normals = [], []
    for k, w in enumerate(sweep):
        s = k / 25
        a = arch * (2.55 + .55 * sstep(0, .5, s))      # closed at the nape
        d = np.stack([np.sin(a) * np.cos(w), np.cos(a) * np.cos(w), np.full(81, -np.sin(w))], -1)
        below = np.clip(-d[:, 1], 0, 1)
        r = np.stack([np.full(81, .124) - .012 * below, np.where(d[:, 1] > 0, .152, .150), np.full(81, .152)], -1)
        fold = .0050 * np.sin(5 * a + 3 * s + seed) * (.3 + s) + .0030 * np.sin(11 * a + 8 * s) * (.4 + .6 * below)
        fold = fold * (1 - sstep(.70, .97, s))
        slack = .016 * np.exp(-((s - .55) / .22) ** 2) * np.clip(d[:, 1], 0, 1)       # a soft peak behind the crown
        rows.append(C + d * r + unit(d / r) * (fold + slack)[:, None])
        normals.append(unit(d / r))
    rows, normals = np.array(rows), np.array(normals)
    shade = np.clip(.75 + .25 * np.sin(5 * a[None] + 3 * np.linspace(0, 1, 26)[:, None] + seed), .3, 1)
    uv = lambda n: cell_uv(cell, a[None] / 1.1, np.linspace(0, 1.6, n)[:, None])
    # a rolled edge, the outside, and the dark inside
    lip = [rows[0] - normals[0] * .012 + Z * .001, rows[0] + Z * .007 - normals[0] * .006, rows[0] + Z * .006]
    out = np.concatenate([lip, rows])
    begin = len(m.vertices)
    m.panel(out, np.concatenate([normals[:1] + Z, normals[:1] + Z, normals[:1] + Z, normals]), (0, 0, 1, 1), uv(29))
    m.vertices[-1][:, 16] = np.concatenate([np.full((3, 81), .7), shade]).ravel()
    m.panel(rows - normals * .012, -normals, (0, 0, 1, 1), uv(26))
    m.vertices[-1][:, 16] = .35
    for v in m.vertices[begin:]:
        low, head = sstep(1.560, 1.520, v[:, 1]), sstep(1.560, 1.610, v[:, 1])
        v[:, 8], v[:, 9], v[:, 10] = CHEST, 4, NECK
        v[:, 12], v[:, 13], v[:, 14] = low, head, np.maximum(0, 1 - low - head)


def laces(m, cloth, top=1.40, low=1.10, wide=.030, off=.010):
    """A jerkin closed down the front with crossed cord between two rolled edges."""
    start = len(m.vertices)
    y = np.linspace(low, top, 11)
    for s in (-1, 1):
        path = cloth(y, np.full(11, wide * 1.35 * s / .15), off)
        strip(m, path, .014, Z, HIDE, .0040)
        for j in range(11): rivet(m, path[j] + .003 * Z, Z, .0030, IRON)
    for i in range(10):
        for s in (-1, 1):
            p, q = cloth(y[i], wide * 1.35 * s / .15, off + .005), cloth(y[i + 1], -wide * 1.35 * s / .15, off + .005)
            d = q - p
            m.lathe(p, unit(d), [(0, .0021), (float(np.linalg.norm(d)), .0021)], BUFF, 6)
    SA.follow_spine(m, start)


def ragged_cap(m, side, cell, seed):
    """A torn piece of heavy cloth or hide over one shoulder, sewn to the tunic."""
    rng = np.random.default_rng(seed)
    arm = 5 if side > 0 else 11
    sh, el = np.array([.195 * side, 1.445, -.005]), np.array([.359293 * side, 1.218433, -.02])
    axis = unit(el - sh)
    outward = unit(np.cross(Z, axis)) * side
    outward *= np.sign(outward[1])
    a = np.linspace(-2.25, 2.25, 61)
    n = outward * np.cos(a)[:, None] + Z * np.sin(a)[:, None]
    hem = .150 + .022 * np.abs(np.sin(a * 2.3 + seed)) + rng.uniform(-.016, .012, 61)
    hem -= .05 * np.exp(-((a - .5) / .10) ** 2)
    rows, shade = [], []
    for t in np.linspace(0, 1, 18):
        d = -.115 + t * (hem + .115)
        r = np.interp(d, [-.115, -.09, -.05, 0, .06, .16], [.034, .073, .105, .117, .113, .108])
        fold = .005 * np.sin(a * 9 + 2 * t + seed) * t + .0035 * np.sin(a * 17 + 1.) * t
        rows.append(sh + axis * d[:, None] + n * (r + fold)[:, None])
        shade.append(np.clip(.8 + 45 * fold, .35, 1))
    rows.append(rows[-1] - .008 * n - .001 * axis)
    shade.append(shade[-1] * .4)
    m.joint = arm
    m.panel(rows, n - .3 * axis, (0, 0, 1, 1), cell_uv(cell, a[None] / 2.4, np.linspace(0, 1.6, 19)[:, None]))
    v = m.vertices[-1]
    v[:, 16] = np.array(shade).ravel()


def engrave(m, plate, lines, width=.0034):
    """Dark lines cut into a plate. plate is a cloud of points on it; lines are drawn from the front, in metres."""
    from scipy.interpolate import LinearNDInterpolator
    deep = LinearNDInterpolator(plate[:, :2], plate[:, 2])
    start = len(m.vertices)
    m.joint = CHEST
    for line in lines:
        p = np.asarray(line, float)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        at = np.linspace(0, L[-1], max(2, int(L[-1] / .006)))
        q = np.stack([np.interp(at, L, p[:, 0]), np.interp(at, L, p[:, 1])], 1)
        z = deep(q[:, 0], q[:, 1])
        if np.isnan(z).any(): continue
        c = np.c_[q, z + .0012]
        dx, dy = (deep(q[:, 0] + .004, q[:, 1]) - z) / .004, (deep(q[:, 0], q[:, 1] + .004) - z) / .004
        n = unit(np.nan_to_num(np.c_[-dx, -dy, np.ones(len(q))]))
        side = unit(np.cross(n, np.gradient(c, axis=0)))
        m.panel(np.stack([c - side * width / 2, c + side * width / 2], 1), n[:, None], (.800, .060, .815, .080))
        m.vertices[-1][:, 16] = .5
    SA.follow_spine(m, start)


def tower(x, y, h):
    """The Hightower: a stepped tower with its fire, between two lesser ones on a wall. h is its height."""
    box = lambda a, b, c, d: [(x + a * h, y + b * h), (x + a * h, y + d * h), (x + c * h, y + d * h), (x + c * h, y + b * h)]

    def teeth(a, b, top, n):
        w = (b - a) / (2 * n - 1)
        out = []
        for k in range(2 * n - 1):
            e = top + (.045 if k % 2 == 0 else 0)
            out += [(x + (a + k * w) * h, y + e * h), (x + (a + (k + 1) * w) * h, y + e * h)]
        return out
    lines = [box(-.12, .0, .12, .62), teeth(-.15, .15, .62, 4), box(-.08, .66, .08, .86), teeth(-.10, .10, .86, 3)]
    lines += [[(x - .03 * h, y + .91 * h), (x - .045 * h, y + .97 * h), (x, y + 1.08 * h), (x + .04 * h, y + .97 * h), (x + .03 * h, y + .91 * h)]]
    for s in (-1, 1):
        a, b = sorted((s * .30, s * .44))
        lines += [box(a, .0, b, .40), teeth(a - .02, b + .02, .40, 3), teeth(*sorted((s * .12, s * .30)), .24, 3), [(x + s * .37 * h, y + .20 * h), (x + s * .37 * h, y + .28 * h)]]
    lines += [[(x + .045 * h * np.cos(t), y + (.12 + .06 * np.sin(t)) * h) for t in np.linspace(pi, 0, 9)], [(x - .045 * h, y), (x - .045 * h, y + .12 * h)], [(x + .045 * h, y), (x + .045 * h, y + .12 * h)]]
    lines += [[(x, y + .34 * h), (x, y + .44 * h)], [(x, y + .72 * h), (x, y + .79 * h)], [(x - .52 * h, y), (x + .52 * h, y)]]
    return lines


def stand_collar(m, cell, inner='green', plain=False):
    """A high stiff collar, open at the throat, with a woven edge."""
    a = np.linspace(.30, tau - .30, 49)
    n = np.stack([np.sin(a), np.zeros(49), np.cos(a)], -1)
    part = .020 * np.exp(-((np.minimum(a, tau - a) - .30) / .25) ** 2)
    base = lambda y, r: n * np.array([1, 1, .98]) * (r + part * (y - 1.49) / .09)[:, None] + Y * (y - .020 * np.maximum(np.cos(a), 0) ** 2 * ((y - 1.47) / .1))[:, None] - .010 * Z
    ys = np.linspace(1.485, 1.590, 9)
    r = np.interp(ys, [1.485, 1.52, 1.59], [.118, .096, .094])
    q = np.linspace(.42, .03, 9)[:, None]
    begin = len(m.vertices)
    m.panel([base(y, k) for y, k in zip(ys, r)] + [base(1.592, .090)], n, (0, 0, 1, 1), cell_uv(cell, a[None] / 1.6, np.r_[q, [[.02]]] * 2.2 if plain else 1 + np.r_[q, [[.02]]]))
    m.panel([base(y, k - .005) for y, k in zip(ys, r)], -n, (0, 0, 1, 1), cell_uv(inner, a[None] / 1.6, q * 2))
    m.vertices[-1][:, 16] = .5
    for v in m.vertices[begin:]:
        up = .8 * sstep(1.52, 1.585, v[:, 1])
        v[:, 8], v[:, 9], v[:, 12], v[:, 13] = CHEST, NECK, 1 - up, up


def sleeve(m, side, cell, top=.10, end=.232, r=.099):
    """A short full sleeve below the shoulder plates, with a woven edge."""
    arm = 5 if side > 0 else 11
    sh, el = np.array([.195 * side, 1.445, -.005]), np.array([.359293 * side, 1.218433, -.02])
    axis = unit(el - sh)
    u = unit(np.cross(Z, axis))
    a = np.linspace(0, tau, 61)
    n = u * np.cos(a)[:, None] + np.cross(axis, u) * np.sin(a)[:, None]
    rows, shade, q = [], [], []
    for t in np.linspace(0, 1, 14):
        fold = .0060 * np.abs(np.sin(4.5 * a + .8 * t)) * (.3 + .7 * t)
        rows.append(sh + axis * (top + (end - top) * t) + n * (r - .012 * (1 - t) + fold)[:, None])
        shade.append(.55 + 70 * fold)
        q.append(.02 + (1 - t) * .40)
    rows += [rows[-1] - n * .006 + axis * .001, rows[-1] - n * .016 - axis * .012]
    m.joint = arm
    m.panel(rows, n, (0, 0, 1, 1), cell_uv(cell, a[None] / tau * 2, 1 + np.array(q + [.01, .0])[:, None]))
    m.vertices[-1][:, 16] = np.clip(np.array(shade + [shade[-1] * .6, shade[-1] * .3]), .25, 1).ravel()


def body_belt(m, cloth, y, off=.016, width=.036, buckle=.10):
    """A belt round the ribs over the coat, with a square buckle."""
    start = len(m.vertices)
    m.joint = CHEST
    a = np.linspace(-pi, pi, 61)[:, None]
    n = X * np.sin(a) + Z * np.cos(a)
    h = width / 2
    m.panel([cloth(y + d, a, off + o) for d, o in ((-h, -.012), (-h, .002), (-h + .003, .004), (h - .003, .004), (h, .002), (h, -.012))], n, HIDE)
    p = cloth(np.array([y]), np.array([buckle]), off + .007)[0]
    f = unit(p * (1, 0, 1))
    u = unit(np.cross(Y, f))
    for e in (-1, 1):
        m.lathe(p + e * .024 * u, Y, [(-.024, .0033), (.024, .0033)], BRASS, 6)
        m.lathe(p + e * .023 * Y, u, [(-.025, .0033), (.025, .0033)], BRASS, 6)
    m.lathe(p + .002 * f, u, [(-.024, .0024), (.012, .0024)], BRASS, 6)
    for k in range(1, 5):
        b = buckle + .17 + k * .11
        rivet(m, cloth(np.array([y]), np.array([b]), off + .005)[0], X * np.sin(b) + Z * np.cos(b), .0036, BRASS)
    SA.follow_spine(m, start)


def together(*parts):
    """Several cloths as one mesh."""
    out = Weapon(CHEST)
    for part in parts:
        for t in part.indices: out.indices.append(t + out.count)
        out.vertices += part.vertices
        out.count += part.count
    return out


def solid_of(m, coat, wide=.30):
    """What a cloth may lie on: the armour made so far, and the coat's trunk and shoulders."""
    v, f = SA.data(m)
    c = smesh.read(coat)[0]
    on = np.isin(c[:, 8].astype(int), (0, 1, 2, 5, 11)) & (np.abs(c[:, 0]) < wide)
    return [(v, np.asarray(f).reshape(-1, 3)), (c[on], np.zeros((0, 3), int))]


def pin(m, sheet, angle, y, r=.029):
    """A brooch on the outside of a cloth."""
    v = np.concatenate(sheet.vertices)
    near = v[(np.abs(np.arctan2(v[:, 0], v[:, 2]) - angle) < .10) & (np.abs(v[:, 1] - y) < .022)]
    p = near[np.argmax(np.hypot(near[:, 0], near[:, 2]))]
    n = unit(p[3:6] + .5 * Z)
    roundel(m, p[:3] + .007 * n, n, r)


def roundel(m, p, n, r=.026):
    """A cast brooch with a wheel of spokes."""
    n = unit(n)
    m.lathe(p, n, [(-.004, r * .9), (.002, r), (.0055, r * .93), (.0055, r * .80), (.003, r * .76), (.003, r * .30), (.007, r * .24), (.009, .0004)], POLISHED, 28)
    u = unit(np.cross(n, X))
    v = np.cross(n, u)
    for k in range(8):
        d = np.cos(k * tau / 8) * u + np.sin(k * tau / 8) * v
        m.lathe(p + .0035 * n + d * r * .25, d, [(0, .0016), (r * .54, .0022)], POLISHED, 5)


def linen(m, seed=4):
    """A strip of white linen knotted round his spear below the head, so that his men can find one another in the smoke."""
    kit = smesh.read('wardens_spearman_kit')[0]
    shaft = kit[(kit[:, 8] == 13) & (kit[:, 12] > .9)]
    middle = lambda z: np.array([*((shaft[np.abs(shaft[:, 2] - z) < .05, :2].min(0) + shaft[np.abs(shaft[:, 2] - z) < .05, :2].max(0)) / 2), z])
    b, e = middle(.75), middle(1.25)
    axis = unit(e - b)
    u = unit(np.cross(axis, Y))
    v = np.cross(u, axis)
    rng = np.random.default_rng(seed)
    a = np.linspace(0, tau, 25)[:, None]
    ring = u * np.cos(a) + v * np.sin(a)
    m.joint = 13
    begin = len(m.vertices)
    for k in range(5):
        lean = rng.uniform(-.010, .010)
        z = k * .012 - .024
        band = lambda d, r: e + ring * r + axis * (z + d + lean * np.cos(a + k))
        m.panel([band(-.010, .0165), band(-.006, .0225 + .001 * k), band(.004, .0230), band(.009, .0165)], ring, (0, 0, 1, 1), cell_uv('linen', a.T / 3, np.array([[0], [.05], [.12], [.17]]) + k * .3))
    knot = e + v * .026
    m.lathe(knot, u, [(-.017, .004), (-.012, .013), (.003, .015), (.013, .012), (.017, .004)], (0, .25, .25, .5), 12)
    for k, (turn, long) in enumerate(((-.5, .36), (.55, .27))):
        t = np.linspace(0, 1, 30)
        way = v * np.cos(turn) + u * np.sin(turn)
        c = knot - axis * (t * long)[:, None] + way * (.018 + .050 * np.sin(t * 2.6) + .014 * np.sin(t * 9 + k))[:, None]
        across = unit(np.cross(axis, way))
        x = np.linspace(-1, 1, 7)
        wide = np.interp(t, [0, .12, 1], [.008, .019, .024])
        twist = .8 * np.sin(t * 5 + k)
        s_ = across * np.cos(twist)[:, None] + way * np.sin(twist)[:, None]
        rag = rng.uniform(-.02, .012, 7) * sstep(.85, 1, t)[:, None]
        p = c[:, None] + s_[:, None] * (x[None] * wide[:, None])[..., None] - axis * rag[..., None]
        o = np.cross(s_, axis)
        for f in (1, -1): m.panel(p + f * .0008 * o[:, None], f * o[:, None], (0, 0, 1, 1), cell_uv('linen', x[None] * .12 + .4 + k * .3, t[:, None] * long / .16))
    for q in m.vertices[begin:]: q[:, 8], q[:, 12], q[:, 16] = 13, 1, .95


def scales(m, cloth, cell, edge, size=.036, low=1.085):
    """A coat of overlapping leaf-shaped scales, each with a ridge and a turned edge, from the collarbones to the belt."""
    start = len(m.vertices)
    m.joint = CHEST
    rng = np.random.default_rng(77)
    x = np.linspace(-1, 1, 7)
    t = np.array([0, .30, .55, .75, .90, .985, 1.])
    half = np.array([.80, .98, 1., .86, .58, .20, .02])
    for j in range(int((1.455 - low) / (size * .70)) + 1):
        y0 = low + j * size * .70 + size
        r = np.median(np.hypot(*cloth(np.full(24, y0 - size / 2), np.linspace(-pi, pi, 24))[:, [0, 2]].T))
        count = int(round(tau * r / (size * .80)))
        for i in range(count):
            a = (i + .5 * (j % 2)) * tau / count + rng.normal(0, .004) - pi
            b = np.abs(a)
            top = 1.440 - .034 * np.exp(-(a / .34) ** 2) - (.165 * np.clip((b - .62) / .84, 0, 1) ** 1.35 if b < 1.9 else .10 * np.clip((2.5 - b) / .6, 0, 1))
            if y0 > top + .012: continue
            n = X * np.sin(a) + Z * np.cos(a)
            u = X * np.cos(a) - Z * np.sin(a)
            c = cloth(y0 - t * size * 1.18, np.full(7, a), .0105 + .0105 * t + rng.normal(0, .0009))
            bulge = .0045 * (1 - np.abs(x)) + .0022 * (1 - x ** 2) - .0010 * (np.abs(x) > .9)
            p = c[:, None] + u * (x[None] * half[:, None] * size * .52)[..., None] + n * (bulge[None] * half[:, None])[..., None]
            u0, v0 = rng.uniform(0, .7, 2)
            m.panel(p, n, TILE[cell], np.stack(np.broadcast_arrays(u0 + .14 * (x[None] + 1), v0 + .28 * t[:, None]), -1))
            m.vertices[-1][:, 16] = np.interp(np.repeat(t, 7), [0, .30, .6, 1], [.25, .55, .95, 1.])
            # the rim catches the light
            rim = np.r_[p[2:-1, 0], p[-1:, 3], p[-2:1:-1, -1]]
            into = np.r_[p[2:-1, 1], p[-3:-2, 3], p[-2:1:-1, -2]]
            m.panel(np.stack([rim - n * .0018, rim + n * .0011, rim + n * .0011 + (into - rim) * .24]), n, TILE[edge],
                    np.stack(np.broadcast_arrays(u0 + .02 * np.arange(len(rim))[None], v0 + .02 * np.arange(3)[:, None]), -1))
    SA.follow_spine(m, start)


def sort_metals(m, dress):
    """Moves the parts made with a stand-in tile from the armour to the cloth's mesh, and gives them their true coordinates."""
    keep = Weapon(m.joint)
    base = 0
    for v, f in zip(m.vertices, m.indices):
        f = np.asarray(f) - base
        base += len(v)
        to = keep
        if v[:, 6].min() > 5:
            i = int((v[0, 6] - 9.5) // 2)
            v[:, 6:8] = cell_uv(METAL[i], v[:, 6] - 10 - 2 * i, v[:, 7])
            to = dress
        to.vertices.append(v)
        to.indices.append(f + to.count)
        to.count += len(v)
    return keep


def tube(m, path, radius, normal, tile, sides=8):
    """A round bar along a path; its radius may change on the way."""
    path = np.asarray(path, float)
    T = unit(np.gradient(path, axis=0))
    S = unit(np.cross(T, normal))
    N = np.cross(S, T)
    a = np.linspace(0, tau, sides + 1)
    ring = S[:, None] * np.cos(a)[None, :, None] + N[:, None] * np.sin(a)[None, :, None]
    m.panel(path[:, None] + ring * np.broadcast_to(radius, len(path))[:, None, None], ring, tile)


def ring_dragon(m, p, n, r=.036, tile=POLISHED):
    """A brooch: a dragon biting its own tail."""
    n = unit(n)
    u = unit(np.cross(n, X))
    v = np.cross(n, u)
    t = np.linspace(0, 1, 60)
    a = .3 + t * (tau - .25)
    way = lambda q: u * np.cos(q)[:, None] + v * np.sin(q)[:, None]
    fat = r * np.interp(t, [0, .5, .85, .92, .97, 1], [.05, .16, .17, .25, .20, .08])
    c = p + .008 * n + way(a) * r
    o = way(a)
    tube(m, c, fat, np.broadcast_to(n, c.shape), tile, 10)
    for k in range(6, 54, 4):
        d = unit(o[k] - .55 * unit(c[k + 1] - c[k - 1]) + .25 * n)
        m.lathe(c[k] + d * fat[k] * .7, d, [(0, r * .085), (r * .30, .0003)], tile, 6)
    for e in (-1, 1):      # horns
        d = unit(-unit(c[56] - c[53]) + .8 * o[55] + e * .5 * n)
        m.lathe(c[55] + d * fat[55] * .5, d, [(0, r * .08), (r * .55, .0003)], tile, 6)
    b = np.linspace(0, tau, 33)
    m.panel(np.stack([p + .002 * n + way(b) * r * k for k in (.72, 1.18)]), n, tile)


def chain(m, points, long=.054, wide=.038, wire=.0062, tile=BRASS):
    """Heavy oval links, every other one on edge."""
    points = np.asarray(points, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    count = int(L[-1] / (long - 2.3 * wire))
    get = lambda s: np.array([np.interp(s, L, points[:, k]) for k in range(3)])
    for i, s in enumerate((np.arange(count) + .5) / count * L[-1]):
        c, d = get(s), unit(get(min(s + .01, L[-1])) - get(max(s - .01, 0)))
        side = unit(np.cross(d, unit(c * (1, 0, 1) + .12 * Y)))
        n = np.cross(side, d)
        k = .30 if i % 2 else 1.25
        across, up = side * np.cos(k) + n * np.sin(k), n * np.cos(k) - side * np.sin(k)
        a = np.linspace(0, tau, 25)
        q = c + wire * 1.3 * n + d * (np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .8 * (long / 2 - wire))[:, None] + across * (np.sin(a) * (wide / 2 - wire))[:, None]
        tube(m, q, wire, np.broadcast_to(up, q.shape), tile)


def badge(m, sheet, cell, middle, wide, high):
    """An embroidered field on a shawl: the same surface, a hair's breadth further out. middle and wide are angles, high is a
    range of the shawl's rows."""
    n = Under.N + 1
    g = sheet.vertices[0].reshape(-1, n, 17)
    k = np.arange(int((middle - wide) / tau * (n - 1)), int((middle + wide) / tau * (n - 1)) + 1)
    j = np.arange(int(high[0] * 46), int(high[1] * 46))
    q = g[np.ix_(j, k % (n - 1))].copy()
    s, t = np.linspace(0, 1, len(k))[None], np.linspace(0, 1, len(j))[:, None]
    q[..., :3] += q[..., 3:6] * .0016
    q[..., 6:8] = np.stack(np.broadcast_arrays(CELLS[cell][0] + .02 + .96 * s, CELLS[cell][1] + .02 + .96 * t), -1) / 4
    w = len(k)
    a = np.arange(len(j) * w).reshape(len(j), w)[:-1, :-1].ravel()
    f = np.stack((a, a + 1, a + w, a + 1, a + w + 1, a + w), 1).reshape(-1, 3)
    q = q.reshape(-1, 17)
    if (np.cross(q[f[:, 1], :3] - q[f[:, 0], :3], q[f[:, 2], :3] - q[f[:, 0], :3]) * q[f[:, 0], 3:6]).sum() < 0: f = f[:, ::-1]
    m.vertices.append(q)
    m.indices.append(f + m.count)
    m.count += len(q)


MANTLE = 64      # five joints for a cloak in the wind, after the 64 that a head may use; only a dragon's rider has them


def cape(cell, seed, border=False, long=1.45):
    """The part of a rider's cloak that streams out behind the saddle. It is made in the saddle's space, one metre up.
    rider_seat.py gives the matrices of its joints: four for the loose cloth and a fifth for the shoulders."""
    m = Weapon(MANTLE)
    rng = np.random.default_rng(seed)
    p1, p2, p3 = rng.uniform(0, tau, 3)
    s, x = np.linspace(0, 1, 48)[:, None], np.linspace(-1, 1, 49)[None]
    half = .215 + .20 * sstep(0, .35, s) + .10 * s
    fold = (.012 + .040 * sstep(0, .5, s)) * (np.sin(9 * x + p1 + 1.4 * s) + .5 * np.sin(17 * x + p2 - 2 * s)) + .035 * s * np.sin(6 * s + 2.5 * x + p3)
    back = .165 + long * (.10 * s + .90 * s ** 1.18)
    y = .735 - .16 * sstep(0, .30, s) - .30 * s - .075 * np.abs(x) ** 2.2 * (1 - .4 * s)
    p = np.stack(np.broadcast_arrays(x * half * (1 - .05 * np.sin(5 * s + p2)), 1 + y + fold, -back + .055 * np.abs(x) ** 2 * (1 - s) + .5 * fold), -1)
    p[-1, :, 2] += .010 * rng.normal(size=49)
    # the woven border lies along the hem only: above it the plain part of the cell is folded back and forth
    up = (1 - s) * long / .34
    hem = 1 + np.where(up < .9, up, .9 - np.abs(((up - .9) / .65) % 2 - (((up - .9) / .65) % 2 > 1) * 2 * (((up - .9) / .65) % 2 - 1)) * .65)
    for face in (1, -1):
        m.panel(p + face * .0018 * Y, face * Y, (0, 0, 1, 1), cell_uv(cell, x * half / .30 + 3, hem if border else s * long / .37))
        v = m.vertices[-1]
        v[:, 16] = np.clip(.72 + face * 6 * np.broadcast_to(fold, p.shape[:2]), .35, 1).ravel()
        u = np.clip((-v[:, 2] - .43) * 3. / (long - .30), 0, 2.999)
        l = np.floor(u)
        loose = sstep(.165, .40, -v[:, 2])      # the first hand's breadth stays with the shoulders
        v[:, 8], v[:, 9], v[:, 10] = MANTLE + l, MANTLE + l + 1, MANTLE + 4
        v[:, 12], v[:, 13], v[:, 14] = loose * (1 - (u - l)), loose * (u - l), 1 - loose
    return m


def lap(m, cell, border=False):
    """The skirts of the coat, spread over a seated rider's thighs. Drawn in the saddle and taken back to the standing pose, so
    that the legs carry it."""
    import rider_seat as RS
    M = RS.seat()
    place = lambda j, q: M[j][:, :3] @ q + M[j][:, 3]
    side = {s: (place(j, RS.REST[8] * (s, 1, 1)), place(j, RS.REST[9] * (s, 1, 1))) for s, j in ((1, 8), (-1, 14))}
    rows, share = [], None
    t = np.linspace(-.12, .90, 26)
    for k in t:
        line = []
        for s in (1, -1):
            a, b = side[s]
            c, along = a + (b - a) * k, unit(b - a)
            up = unit(Y - along * along[1])
            out = np.cross(up, along) * 1.
            out *= np.sign(out[0] * s)
            r = np.interp(k, [-.12, .1, .9], [.150, .128, .104])
            q = np.linspace(-1.75, .55, 13)      # from the outside of the thigh over the top to the inside
            arc = c + r * (np.cos(q)[:, None] * up - np.sin(q)[:, None] * out)
            line.append(arc if s > 0 else arc[::-1])
        e, f = line[0][-1], line[1][0]
        w = np.linspace(0, 1, 13)[1:-1, None]
        span = e * (1 - w) + f * w - Y * np.sin(pi * w) * np.linalg.norm(e - f) * .22
        rows.append(np.concatenate([line[0], span, line[1]]))
    # between the knees it hangs down in front of the saddle
    for k in np.linspace(.1, 1, 10):
        e = np.linspace(0, 1, len(rows[25]))[:, None]
        rows.append(rows[25] + (np.array([0, -.25 * k, .035 * np.sin(k * 2.2)])) * sstep(.20, .32, e) * sstep(.80, .68, e))
    t = np.r_[t, .90 + .055 * np.arange(1, 11)]
    p = np.array(rows)
    u = np.linspace(0, 1, p.shape[1])[None]
    fold = .006 * np.sin(u * 40 + 2 * t[:, None]) * sstep(-.1, .4, t)[:, None]
    p[..., 1] += fold
    p[-1, :, 2] += .006 * np.random.default_rng(3).normal(size=p.shape[1])
    L = 1 + (t[-1] - t[:, None]) * .5 / .34
    for face in (1, -1):
        m.panel(p + face * .0015 * Y, face * (Y + .3 * Z), (0, 0, 1, 1), cell_uv(cell, u * 2.8, np.minimum(L, 1.98) if border else t[:, None] * 1.5 + .2))
        v = m.vertices[-1]
        v[:, 16] = np.clip(.78 + face * 22 * np.broadcast_to(fold, p.shape[:2]), .4, 1).ravel()
        left = np.broadcast_to(sstep(.72, .28, u), p.shape[:2]).ravel()
        high = np.broadcast_to(sstep(.12, -.12, t)[:, None], p.shape[:2]).ravel()
        v[:, 8], v[:, 9], v[:, 10] = 8, 14, 0
        v[:, 12], v[:, 13], v[:, 14] = left * (1 - high), (1 - left) * (1 - high), high
        for q in v:
            B = q[12] * M[8] + q[13] * M[14] + q[14] * M[0]
            q[:3] = np.linalg.solve(B[:, :3], q[:3] - B[:, 3])
            q[3:6] = unit(np.linalg.solve(B[:, :3], q[3:6]))
    return m


def riding_coat(name, coat):
    """The army's tunic without its skirt, which would stretch from knee to knee in the saddle; see lap."""
    v, f = smesh.read(coat)
    p = v[:, :3]
    skirt = (p[:, 1] < .93) & (p[:, 1] > .50) & (np.hypot(np.abs(p[:, 0]) - .108, p[:, 2]) > .098)
    f = f[~skirt[f].any(1)]
    # and whatever else would be drawn out far beyond its size
    import rider_seat as RS
    M = RS.seat()
    sat = np.einsum('nkij,nj,nk->ni', M[v[:, 8:12].astype(int)], np.c_[p, np.ones(len(p))], v[:, 12:16])
    size = lambda q: np.linalg.norm(q[f] - q[np.roll(f, 1, 1)], axis=2).max(1)
    f = f[(size(sat) < 2.6 * size(p)) | (p[f][:, :, 1].max(1) > 1.0)]
    used, back = np.unique(f, return_inverse=True)
    smesh.write(f'hero_{name}_coat', v[used], back.reshape(-1, 3))


def finish(name, m, dress, cloak=None):
    v, f = SA.data(m)
    f = np.asarray(f).reshape(-1, 3)
    smesh.write(f'hero_{name}_armour', v, f)
    print('armour', len(v), 'points', len(f), 'triangles')
    if dress:
        v, f = SA.data(dress)
        f = np.asarray(f).reshape(-1, 3)
        smesh.write(f'hero_{name}_dress', v, f)
        print('dress', len(v), 'points', len(f), 'triangles')
    if cloak:
        v, f = SA.data(cloak)
        smesh.write(f'hero_{name}_cape', v, np.asarray(f).reshape(-1, 3))


def with_fittings(shell, trim, work):
    """Runs work with one hero's metals in place of the armouries' choice."""
    usual = SA.fittings
    SA.fittings = lambda *_: (shell, trim)
    try: work()
    finally: SA.fittings = usual


def jeyne():
    """A sworn sword of the Footlys: strong plain plate over mail, a dark red scarf, no helmet."""
    army, kind = 'wardens', 'swordsman'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)

    def plates():
        for side in (-1, 1):
            SA.shoulder(m, side, True, kind, 2)
            SA.boots(m, side, True, kind, 0)
        mail_collar(m, True)
        ridged_plate(m, cloth, FORGED, POLISHED)
    with_fittings(FORGED, POLISHED, plates)
    baldric(m, cloth)
    SA.tassets(m, True, kind)
    SA.belt(m, True, kind, 0)
    SA.wear(m, 4100)
    v, f = SA.data(m)
    tunic = smesh.read(f'{army}_{kind}_tunic')
    torso = tunic[0][:, 8].astype(int) <= CHEST
    under = Under([(v, np.asarray(f).reshape(-1, 3)), (tunic[0][torso], np.zeros((0, 3), int))])
    # longest over the breast and her left shoulder, short on the sword arm's side
    dress = shawl(under, 'red', lambda a: .135 + .055 * np.exp(-((a - .75) / .75) ** 2) + .030 * np.exp(-(np.abs(np.abs(a) - pi) / .7) ** 2) - .030 * np.exp(-((a + 1.5) / .5) ** 2))
    tail(dress, under, 'red', [(.07, 1.50, -.165), (.085, 1.44, -.205), (.090, 1.33, -.215), (.095, 1.20, -.205), (.10, 1.08, -.215)], .15)
    finish(0, m, dress)


def pate():
    """Merryweather's spearman: a kettle hat, a hood of mail thrown round his neck, a wine-red tunic, one torn shoulder."""
    army, kind = 'wardens', 'spearman'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)

    def metal():
        SA.helm(m, True, kind, 0)
        SA.aventail(m, True, 0)
        mail_collar(m, True, 1.405, .112, 16, 86)
    with_fittings(FORGED, POLISHED, metal)
    with_fittings(IRON, STEEL, lambda: [SA.boots(m, side, True, kind, 2) for side in (-1, 1)])
    start = len(m.vertices)
    with_fittings(BUFF, HIDE, lambda: SA.shoulder(m, 1, False, kind, 2, True))
    joint = np.array([.195, 1.445, -.005])
    for v in m.vertices[start:]: v[:, :3] = joint + (v[:, :3] - joint) * 1.075      # over the steel cop of the tunic
    baldric(m, cloth)
    # a strap with a brooch on the other side
    start = len(m.vertices)
    y = np.linspace(1.44, 1.21, 9)
    path = cloth(y, np.linspace(-.62, -.50, 9), np.interp(y, [1.21, 1.3, 1.44], [.030, .036, .052]))
    n = unit(path * (1, 0, 1))
    strip(m, path, .022, n, HIDE, .0032)
    roundel(m, path[2] + .004 * n[2], n[2] + .15 * Y)
    SA.follow_spine(m, start)
    SA.belt(m, True, kind, 2)
    SA.wear(m, 4200)
    dress = Weapon(CHEST)
    surcoat(dress, cloth, 'red', 11)
    ragged_cap(dress, -1, 'grey', 3)
    linen(dress)
    finish(1, m, dress)


def ellyn():
    """A scout of the riverlords: a dark hooded mantle over a red scarf and a laced leather jerkin, belts crossed, quiver full."""
    army, kind = 'wardens', 'archer'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)
    SA.jack(m, True, 2, cloth)
    laces(m, cloth)
    with_fittings(BUFF, HIDE, lambda: [SA.boots(m, side, True, kind, 1) for side in (-1, 1)])
    baldric(m, cloth)
    SA.belt(m, True, kind, 1)
    SA.wear(m, 4300)
    solid = solid_of(m, f'{army}_{kind}_coat')
    scarf = shawl(Under(solid), 'red', lambda a: .150 + .060 * np.exp(-((a - .3) / .6) ** 2), seed=5, neck=(.074, 1.540), dip=.030)
    # open in front, where the brooch holds it, and longest over the shoulders
    mantle = shawl(Under(solid + [SA.data(scarf)]), 'grey', lambda a: .150 + .135 * sstep(.25, 1.1, np.abs(a - .12)), folds=2.6, depth=.017, seed=6, neck=(.104, 1.528), lift=.014, arms=.75, dip=.062)
    dress = together(scarf, mantle)
    hood(dress, 'grey', 2)
    tail(dress, None, 'red', [(.045, 1.43, .150), (.050, 1.38, .182), (.052, 1.31, .196), (.060, 1.24, .190)], .085, seed=7)
    pin(m, mantle, .10, 1.470)
    SA.quiver(m)
    finish(2, m, dress)


def gaemon():
    """Rider of Ashwing: black scales under a red cloak with the dragon on its shoulder, two crossed belts."""
    army, kind = 'wardens', 'swordsman'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)
    coat = Weapon(CHEST)
    surcoat(coat, cloth, 'black', 31, low=.93, off=.006, deep=.6)
    scales(m, cloth, 'dark', 'dark')
    with_fittings(TILE['dark'], TILE['dark'], lambda: [SA.boots(m, side, True, kind, 1) for side in (-1, 1)])
    baldric(m, cloth)
    body_belt(m, cloth, 1.115, off=.024, width=.034, buckle=-.35)
    SA.belt(m, True, kind, 1)
    # a studded strap over the breast, from shoulder to shoulder
    start = len(m.vertices)
    a = np.linspace(-.85, .75, 13)
    n = X * np.sin(a)[:, None] + Z * np.cos(a)[:, None]
    p = cloth(np.interp(a, [-.85, .75], [1.375, 1.435]), a, .030)
    strip(m, p, .030, n, HIDE, .0040)
    for i in range(1, 12, 2): rivet(m, p[i] + .003 * n[i], n[i], .0050, POLISHED)
    SA.follow_spine(m, start)
    m = sort_metals(m, coat)
    SA.wear(m, 4400)
    solid = solid_of(m, f'{army}_{kind}_tunic') + [SA.data(coat)]
    cloak = shawl(Under(solid), 'red', lambda a: .150 + .150 * sstep(.30, 1.2, np.abs(a - .02)), folds=2.8, depth=.018, seed=14, neck=(.106, 1.528), lift=.013, arms=.8, dip=.066)
    badge(cloak, cloak, 'dragon', 1.18, .42, (.42, .97))
    v = cloak.vertices[0]
    near = v[(np.abs(np.arctan2(v[:, 0], v[:, 2]) - .30) < .10) & (np.abs(v[:, 1] - 1.452) < .025)]
    q = near[np.argmax(np.hypot(near[:, 0], near[:, 2]))]
    ring_dragon(m, q[:3] + .016 * unit(q[3:6] + Z), unit(q[:3] * (1, 0, 1) + .25 * Y), .034)
    dress = together(coat, cloak)
    stand_collar(dress, 'black', 'black', True)
    for side in (-1, 1): sleeve(dress, side, 'black', .10, .262, .096)
    finish(3, m, dress, lap(cape('red', 5), 'black'))
    riding_coat(3, f'{army}_{kind}_tunic')


def aethan():
    """Rider of Cindermaw: bronze scales and etched bronze shoulders, a green cloak held by a heavy chain."""
    army, kind = 'levy', 'swordsman'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)
    coat = Weapon(CHEST)
    surcoat(coat, cloth, 'green', 41, low=.93, off=.006, deep=.6)
    scales(m, cloth, 'bronze', 'gilt')
    with_fittings(TILE['bronze'], TILE['gilt'], lambda: SA.collar(m, False, kind, 0))
    with_fittings(TILE['gilt'], TILE['bronze'], lambda: [SA.shoulder(m, side, True, kind, 1) for side in (-1, 1)])
    with_fittings(TILE['bronze'], TILE['gilt'], lambda: [SA.boots(m, side, True, kind, 0) for side in (-1, 1)])
    body_belt(m, cloth, 1.115, off=.024, width=.034)
    SA.belt(m, False, kind, 0)
    m = sort_metals(m, coat)
    SA.wear(m, 4800)
    solid = solid_of(m, f'{army}_{kind}_tunic', .22) + [SA.data(coat)]
    # thrown back over the shoulders, so that the bronze shows
    cloak = shawl(Under(solid), 'vine', lambda a: .050 + .055 * sstep(.35, 1.1, np.abs(a)) + .180 * sstep(1.5, 2.4, np.abs(a)), folds=2.6, depth=.015, seed=18, neck=(.108, 1.522), lift=.012, arms=.5, dip=.050, border=True)
    dress = together(coat, cloak)
    stand_collar(dress, 'gilt', 'green', True)
    a = np.linspace(-.80, .80, 25)
    chain(m, cloth(1.420 - .055 * np.cos(a / .80 * pi / 2) + .012 * a, a, .058 + .012 * np.cos(a * 2)))
    for e in (-1, 1):
        q = cloth(np.array([1.425 + .010 * e]), np.array([.84 * e]), .062)[0]
        roundel(m, q, unit(q * (1, 0, 1) + .4 * Y), .028)
    finish(7, m, dress, lap(cape('vine', 8, True), 'vine', True))
    riding_coat(7, f'{army}_{kind}_tunic')


def alys():
    """The Hightowers' guard: bright plate with the tower cut into it, green cloth with a woven gold edge."""
    army, kind = 'levy', 'swordsman'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)
    plate = []

    def plates():
        for side in (-1, 1):
            SA.shoulder(m, side, True, kind, 1)
            SA.boots(m, side, False, kind, 0)
        SA.collar(m, False, kind, 0)
        plate.append(ridged_plate(m, cloth, POLISHED, STEEL))
    with_fittings(STEEL, BRASS, plates)
    engrave(m, plate[0], tower(.066, 1.268, .118))
    SA.tassets(m, False, kind)
    SA.belt(m, False, kind, 0)
    SA.wear(m, 4500)
    dress = Weapon(CHEST)
    stand_collar(dress, 'vine')
    for side in (-1, 1): sleeve(dress, side, 'vine', .14, .250, .108)
    finish(4, m, dress)


def wat():
    """A bargeman who drills the levies: a quilted coat with two belts, mail round his neck, half a cloak on one shoulder."""
    army, kind = 'levy', 'spearman'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)
    with_fittings(IRON, STEEL, lambda: [SA.boots(m, side, False, kind, 2) for side in (-1, 1)])
    mail_collar(m, False, 1.425, .108, 15, 92, .026)
    SA.belt(m, False, kind, 0)
    for y in (1.175, 1.300): body_belt(m, cloth, y, off=.019)
    SA.wear(m, 4600)
    coat = Weapon(CHEST)
    surcoat(coat, cloth, 'quilt', 21, off=.013, deep=.35, cloth_size=1.7, throat=-.004)
    solid = solid_of(m, f'{army}_{kind}_tunic')
    cloak = shawl(Under(solid + [SA.data(coat)]), 'vine', lambda a: .135 + .185 * sstep(-.25, .75, np.where(a < -2.6, a + tau, a)) * sstep(3.9, 2.9, np.where(a < -2.6, a + tau, a)), folds=2.8, depth=.015, seed=9, neck=(.098, 1.535), lift=.012, arms=.8, dip=.05, border=True)
    dress = together(coat, cloak)
    tail(dress, None, 'vine', [(.105, 1.470, .150), (.112, 1.40, .196), (.112, 1.28, .210), (.108, 1.14, .200), (.110, 1.03, .214), (.115, .86, .222)], .085, seed=3, border=True)
    pin(m, cloak, .42, 1.470, .026)
    finish(5, m, dress)


def meg():
    """A bowyer of the Reach: a green mantle with a woven gold hem over a laced brown jerkin."""
    army, kind = 'levy', 'archer'
    m, cloth = Weapon(CHEST), SA.Cloth(army, kind)
    SA.jack(m, False, 2, cloth)
    laces(m, cloth)
    with_fittings(BUFF, HIDE, lambda: [(SA.boots(m, side, False, kind, 1), SA.shoulder(m, side, False, kind, 2, True)) for side in (-1, 1)])
    baldric(m, cloth)
    body_belt(m, cloth, 1.115, off=.008, width=.030)
    SA.belt(m, False, kind, 1)
    SA.wear(m, 4700)
    mantle = shawl(Under(solid_of(m, f'{army}_{kind}_coat')), 'vine', lambda a: .165 + .100 * sstep(.2, 1.2, np.abs(a + .15)), folds=3.0, depth=.016, seed=12, neck=(.090, 1.535), lift=.012, arms=.75, dip=.045, border=True)
    pin(m, mantle, -.16, 1.462, .027)
    SA.quiver(m)
    finish(6, m, mantle)


if __name__ == '__main__':
    for who in sys.argv[1].split(','): (paint_cloth if who == 'cloth' else globals()[who])()
