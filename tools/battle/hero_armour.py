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
CELLS = dict(red=(0, 0), grey=(1, 0), green=(2, 0), vine=(3, 0), linen=(0, 1), wine=(1, 1), quilt=(2, 1), black=(3, 1))
DYES = dict(red=(.092, .0095, .0125), grey=(.029, .028, .028), green=(.017, .043, .020), vine=(.017, .043, .020),
            linen=(.42, .38, .30), wine=(.085, .012, .018), quilt=(.040, .058, .026), black=(.014, .014, .016))


def cell_uv(cell, s, t):
    """Texture coordinates inside a cell. s and t count cells and are folded back and forth, so that cloth may be long."""
    fold = lambda x: np.abs((np.asarray(x) % 2) - 1) * .96 + .02
    c, r = CELLS[cell]
    return np.stack(np.broadcast_arrays((c + fold(s)) / 4, (r + fold(t)) / 4), -1)


def paint_cloth(size=2048):
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    n = size // 4
    rng = np.random.default_rng(5)
    colour = np.full((size, size, 3), .02)
    height, rough = np.zeros((size, size)), np.full((size, size), .86)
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
        colour[s], height[s] = base, h
    gy, gx = np.gradient(height)
    k = np.stack([-gx * .10, gy * .10, np.ones_like(gx)], -1)
    k = k / np.linalg.norm(k, axis=-1, keepdims=True)
    srgb = np.where(colour <= .0031308, colour * 12.92, 1.055 * np.maximum(colour, 1e-6) ** (1 / 2.4) - .055)
    art = os.path.join(HERE, '..', '..', 'unreal', 'Strand', 'Art', 'Textures')
    byte = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    byte(srgb).save(os.path.join(art, 'T_HeroCloth_BaseColor.jpg'), quality=91, subsampling=0)
    byte(k * .5 + .5).save(os.path.join(art, 'T_HeroCloth_Normal.jpg'), quality=91, subsampling=0)
    byte(np.stack([np.ones_like(rough), rough, 0 * rough], -1)).save(os.path.join(art, 'T_HeroCloth_ORM.jpg'), quality=91, subsampling=0)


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


def stand_collar(m, cell):
    """A high stiff collar, open at the throat, with a woven edge."""
    a = np.linspace(.30, tau - .30, 49)
    n = np.stack([np.sin(a), np.zeros(49), np.cos(a)], -1)
    part = .020 * np.exp(-((np.minimum(a, tau - a) - .30) / .25) ** 2)
    base = lambda y, r: n * np.array([1, 1, .98]) * (r + part * (y - 1.49) / .09)[:, None] + Y * (y - .020 * np.maximum(np.cos(a), 0) ** 2 * ((y - 1.47) / .1))[:, None] - .010 * Z
    ys = np.linspace(1.485, 1.590, 9)
    r = np.interp(ys, [1.485, 1.52, 1.59], [.118, .096, .094])
    q = np.linspace(.42, .03, 9)[:, None]
    begin = len(m.vertices)
    m.panel([base(y, k) for y, k in zip(ys, r)] + [base(1.592, .090)], n, (0, 0, 1, 1), cell_uv(cell, a[None] / 1.6, 1 + np.r_[q, [[.02]]]))
    m.panel([base(y, k - .005) for y, k in zip(ys, r)], -n, (0, 0, 1, 1), cell_uv('green', a[None] / 1.6, q * 2))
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


def finish(name, m, dress):
    v, f = SA.data(m)
    f = np.asarray(f).reshape(-1, 3)
    smesh.write(f'hero_{name}_armour', v, f)
    print('armour', len(v), 'points', len(f), 'triangles')
    if dress:
        v, f = SA.data(dress)
        f = np.asarray(f).reshape(-1, 3)
        smesh.write(f'hero_{name}_dress', v, f)
        print('dress', len(v), 'points', len(f), 'triangles')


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
