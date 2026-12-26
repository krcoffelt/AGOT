"""Roadside verges for Tumbleton: worn banks, wet grass, a broken hedge, roots and wall weeds.

  python town_verges.py OUT_DIR [name ...]          needs numpy

Metres, y up, ground at y=0, length along x, the road towards +z. Soil and roots carry on below the ground so that
a piece can meet an uneven lane. Vertex colour is pigment only.

The kit has no surface for soil. Stone grows moss on level ground, which would ring every bank with green, so soil has the
Cloth slot to itself: matte, coloured by vertex, and free to be swapped for the lane's own mud. Its UVs stay at one point,
which keeps the weave from showing.
"""
import os
import sys
import numpy as np
from pieces import A, CLOTH, GRASS, STONE, WOOD, Piece, cobble, fbm3, noise3, normals, step, unit

UP = A(0, 1, 0)
SEEN = A(0, .55, .83)                                         # towards someone standing in the lane
SINK = .08                                                      # how far the soil carries on below the ground
DRY, DAMP, CLAY = A(.222, .163, .106), A(.160, .122, .086), A(.272, .184, .110)
TURF = A([.21, .27, .075], [.27, .32, .09], [.34, .35, .12], [.45, .40, .18], [.17, .23, .065])
WET = A([.15, .23, .07], [.20, .28, .08], [.25, .31, .10], [.36, .33, .14])
DOCK = A([.18, .29, .08], [.23, .33, .09], [.30, .33, .10], [.30, .25, .09])
THORN = A([.15, .25, .060], [.18, .27, .060], [.24, .31, .075], [.12, .20, .055], [.31, .29, .085])
NETTLE = A([.15, .26, .075], [.19, .31, .085], [.24, .34, .10])
STRAW = A([.52, .43, .24], [.60, .50, .30], [.43, .34, .19])
BARK = A(.62, .53, .43)
FLAT = lambda x, z: np.zeros(np.broadcast(x, z).shape)


def noise(x, z, rate, seed, octaves=3):
    x, z = np.broadcast_arrays(x, z)
    p = np.stack([x * rate, np.full(x.shape, seed * 3.7), z * rate], -1)
    return fbm3(p.reshape(-1, 3), octaves, seed).reshape(x.shape)


def flat_dir(angle):
    """A level direction, turning from the road (0) towards +x."""
    return np.stack([np.sin(angle), np.zeros(np.shape(angle)), np.cos(angle)], -1)


# ---------------------------------------------------------------- soil
def soil(s, height, half, cell, cut=None):
    """Skin a height function, with rows drawn together at a cut. Cells that lie wholly at the buried floor are left out."""
    nx, nz = (int(np.ceil(2 * h / cell)) + 1 for h in half)
    x, z = np.meshgrid(np.linspace(-half[0], half[0], nx), np.linspace(-half[1], half[1], nz), indexing='ij')
    if cut is not None:
        z = z - .038 * np.tanh((z - cut(x) - .018) / .05)
    y = np.maximum(height(x, z), -SINK)
    p = np.stack([x, y, z], -1).reshape(-1, 3)
    i = (np.arange(nx - 1)[:, None] * nz + np.arange(nz - 1)).ravel()
    quads = np.c_[i, i + 1, i + nz + 1, i + nz]
    quads = quads[(p[quads, 1] > -SINK + 1e-6).any(1)]
    f = np.r_[quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]
    used, f = np.unique(f, return_inverse=True)
    p, f = p[used], f.reshape(-1, 3)
    n = normals(p, f)
    # Damp at the foot, dry on top, raw clay where the face is steep.
    # Crumbs push out along the normal, so that a steep face breaks up as well as a level one. The buried floor stays put.
    p = p + n * ((.0042 * fbm3(p * 70, 2, 9) + .0085 * fbm3(p * 26, 2, 10)) * step(-SINK, -SINK + .03, p[:, 1]))[:, None]
    n = normals(p, f)
    broad, fine, grain = fbm3(p * 3.1, 3, 5), fbm3(p * 33, 3, 6), s.r.normal(0, 1, len(p))
    dry = step(.0, .13, p[:, 1] + .05 * broad)[:, None]
    raw = step(.80, .45, n[:, 1] + .12 * broad)[:, None]
    tone = DAMP * (1 - dry) + DRY * dry
    tone = (tone * (1 - .65 * raw) + CLAY * .65 * raw) * (1 + .24 * broad + .42 * fine + .10 * grain)[:, None]
    s.add(p, np.zeros((len(p), 2)), f, CLOTH, tone, N=n)


def stone(s, at, shape, seed, turned=0.):
    """A small worn stone, bedded about a third of its height."""
    p, n, uv, c, f, slot = cobble(seed, shape, .75, 6).parts[0]
    r = np.array([[np.cos(turned), 0, np.sin(turned)], [0, 1, 0], [-np.sin(turned), 0, np.cos(turned)]])
    p, n = p @ r.T + A(*at) + UP * shape[1] * .35, n @ r.T
    tone = A(1.02, .92, .77) * s.r.uniform(.72, 1.18) * (1 + .12 * noise3(p * 60, seed))[:, None]
    s.add(p, p[:, [0, 2]] - p[:, [1, 1]], f, STONE, tone, N=n)


def clod(s, at, size, height=FLAT):
    """A lump fallen from the bank, half sunk where it stopped."""
    p, n, uv, c, f, slot = cobble(int(s.r.integers(1 << 30)), size * s.r.uniform(.7, 1.15, 3) * A(1, .72, 1), .9, 6 if size > .015 else 4).parts[0]
    p = p * (1 + .13 * noise3(p / size * 1.9, 3))[:, None] + A(at[0], float(height(*at)) + size * .22, at[1])
    s.add(p, np.zeros((len(p), 2)), f, CLOTH, (DRY * .6 + DAMP * .4) * s.r.uniform(.85, 1.2) * (1 + .2 * noise3(p * 70, 4))[:, None])


# ---------------------------------------------------------------- wood
def limb(s, path, radii, tone=BARK, sides=7, seg=.035, rough=.13, snapped=False, grain=1., even=2, tall=1.):
    """A round, knotty limb whose thickness follows radii, deeper than it is wide where tall is above 1. Both ends are closed; a snapped end shows pale splinters."""
    path, radii = np.array(path, float), np.array(radii, float)
    walk = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    n = max(3, int(np.ceil(walk[-1] / seg)) + 1)
    d = np.linspace(0, walk[-1], n)
    c = np.stack([np.interp(d, walk, path[:, k]) for k in range(3)], 1)
    rad = np.interp(d, walk, np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(radii)), radii))
    for _ in range(even if len(path) > 2 else 0):
        c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
    along = unit(np.gradient(c, axis=0))
    side = np.empty_like(along)
    v = np.cross(along[0], A(.31, .27, .91))
    for k in range(n):                                          # carry one frame along, so the limb does not twist
        v = v - along[k] * (v @ along[k])
        side[k] = v = unit(v)
    other = np.cross(along, side)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    a[-1] = 0
    out = side[:, None] * np.cos(a)[None, :, None] + other[:, None] * np.sin(a)[None, :, None]
    knots = 1 + rough * fbm3((c[:, None] * 9 + out * 1.1) + len(s.parts) * 1.7, 2)
    p = out * (rad[:, None] * knots)[..., None]
    p[..., 1] *= np.interp(d, np.linspace(0, walk[-1], np.size(tall)), np.ravel(tall))[:, None]
    p += c[:, None]
    if snapped:
        p[-1] += along[-1] * (rad[-1] * 2.6 * np.abs(noise3(np.c_[np.cos(a), np.sin(a), a * 0 + len(s.parts)] * 2.3)))[:, None]
    m = sides + 1
    i = (np.arange(n - 1)[:, None] * m + np.arange(sides)).ravel()
    f = np.r_[np.c_[i, i + 1, i + m], np.c_[i + 1, i + m + 1, i + m]]
    around = np.linspace(0, 2 * np.pi, m) * rad.mean()
    uv = np.stack([np.broadcast_to(d[:, None], (n, m)), np.broadcast_to(around, (n, m))], -1) * grain + s.r.random(2)
    ends = np.r_[c[:1] - along[:1] * rad[0] * .5, c[-1:] + along[-1:] * rad[-1] * (.2 if snapped else .9)]
    j, last = np.arange(sides), (n - 1) * m
    caps = np.c_[j + 1, j, np.full(sides, n * m)], np.c_[last + j, last + j + 1, np.full(sides, n * m + 1)]
    facing = np.r_[out.reshape(-1, 3), -along[:1], along[-1:]]      # analytic, since the finest twigs are too thin to weld
    p, uv = np.r_[p.reshape(-1, 3), ends], np.r_[uv.reshape(-1, 2), uv[0, :1], uv[-1, :1]]
    tone = np.broadcast_to(np.multiply(tone, 1.), (3,)) * s.r.uniform(.85, 1.15)
    if snapped:
        s.add(p, uv, np.r_[f, caps[0]], WOOD, tone, N=facing)
        s.add(np.r_[p[last:last + m], ends[1:]], uv[np.r_[last:last + m, len(uv) - 1]],
              np.c_[j, j + 1, np.full(sides, m)], WOOD, A(1.35, 1.17, .86), N=np.repeat(along[-1:], m + 1, 0))
    else:
        s.add(p, uv, np.r_[f, *caps], WOOD, tone, N=facing)
    return c, rad


def thorns(s, bases, out, length):
    """Three-sided spines, pushed a little into the wood they grow from."""
    n = len(bases)
    a = unit(np.cross(out, s.r.normal(size=(n, 3))))
    b = np.cross(out, a)
    ring = [a * np.cos(t) + b * np.sin(t) for t in np.arange(3) * 2 * np.pi / 3]
    p = np.stack([bases - out * .003 + q * .0021 for q in ring] + [bases + out * np.reshape(length, (-1, 1))], 1)
    f = np.array([[0, 1, 3], [1, 2, 3], [2, 0, 3]]) + np.arange(n)[:, None, None] * 4
    s.add(p.reshape(-1, 3), p.reshape(-1, 3)[:, :2], f.reshape(-1, 3), WOOD, A(.80, .62, .44),
          N=np.stack(ring + [out], 1).reshape(-1, 3))


# ---------------------------------------------------------------- leaves
def foliage(s, p, uv, f, tone, n):
    """Thin growth. The surface is two-sided and turns the normal over on the back, so each front must agree with its normal."""
    p, n = p.reshape(-1, 3), n.reshape(-1, 3)
    a, b, c = p[f].transpose(1, 0, 2)
    back = (np.cross(b - a, c - a) * n[f].sum(1)).sum(1) < 0
    s.add(p, uv, np.where(back[:, None], f[:, ::-1], f), GRASS, tone.reshape(-1, 3), N=n)


def grass(s, x, z, angle, length, lean, bend, tones, wide=.0035, ground=FLAT, rows=5):
    """Real blades. lean is the angle from upright at the root, bend is what the tip adds. No blade passes through ground."""
    r = s.r
    x, z = np.atleast_1d(x), np.atleast_1d(z)
    n = len(x)
    angle, length, lean, bend = (np.broadcast_to(v, n) for v in (angle, length, lean, bend))
    t = np.linspace(0, 1, rows)
    tilt = lean[:, None] + bend[:, None] * t ** 1.3
    hop = length[:, None] / (rows - 1)
    reach = np.cumsum(np.c_[np.zeros(n), (np.sin(tilt[:, 1:]) + np.sin(tilt[:, :-1])) / 2 * hop], 1)
    rise = np.cumsum(np.c_[np.zeros(n), (np.cos(tilt[:, 1:]) + np.cos(tilt[:, :-1])) / 2 * hop], 1)
    d = flat_dir(angle)
    c = np.stack([x, ground(x, z) - .012, z], -1)[:, None] + d[:, None] * reach[..., None] + UP * rise[..., None]
    c[:, 1:, 1] = np.maximum(c[:, 1:, 1], ground(c[:, 1:, 0], c[:, 1:, 2]) + .003 + .004 * r.random((n, 1)))
    side = flat_dir(angle + np.pi / 2 + r.normal(0, .45, n))
    w = wide * r.uniform(.7, 1.35, n)[:, None] * (1 - t ** 2.3 * .93)
    p = np.stack([c - side[:, None] * w[..., None], c + side[:, None] * w[..., None]], 2)
    face = unit(np.cross(side[:, None], np.gradient(c, axis=1)))
    face = unit(face * np.where((face @ SEEN).mean(1) < 0, -1, 1)[:, None, None] + UP * .7)
    i = (np.arange(n)[:, None] * 2 * rows + np.arange(rows - 1) * 2).ravel()
    tone = tones[r.integers(len(tones), size=n)] * r.uniform(.78, 1.24, (n, 1))
    # The sheath is paler and browner than the blade.
    root = (1 - t)[None, :, None] ** 2 * .55
    tone = tone[:, None] * (1 - root) + (tone[:, None] * .45 + A(.17, .15, .075)) * root
    foliage(s, p, np.c_[np.tile([0, 1], n * rows), np.repeat(np.tile(t, n), 2)],
            np.r_[np.c_[i, i + 1, i + 2], np.c_[i + 1, i + 3, i + 2]],
            np.repeat(tone.reshape(-1, 3), 2, 0), np.repeat(face.reshape(-1, 3), 2, 0))


def leaflets(s, base, along, over, length, wide, tones, fold=.16, plain=False):
    """Small leaves, folded on the midrib. along is the way each grows and over the way its top faces. Plain ones save two triangles."""
    r, n = s.r, len(base)
    along = unit(along)
    side = unit(np.cross(over, along))
    over = np.cross(along, side)
    length = np.broadcast_to(length, n)[:, None, None] * r.uniform(.72, 1.25, (n, 1, 1))
    if plain:       # root, one side, tip, other side, midrib
        t, w, lift = A(0, .55, 1, .55, .5), A(0, .5, 0, -.5, 0), A(0, 1, -.4, 1, 0)
    else:           # two shoulders on each side
        t, w, lift = A(0, .30, .66, 1, .66, .30, .5), A(0, .5, .32, 0, -.32, -.5, 0), A(0, 1, .6, -.5, .6, 1, 0)
    m = len(t)
    p = base[:, None] + length * (t[:, None] * along[:, None] + (w * wide)[:, None] * side[:, None] + (lift * fold)[:, None] * over[:, None])
    j = np.arange(m - 1)
    f = np.c_[j, (j + 1) % (m - 1), np.full(m - 1, m - 1)] + np.arange(n)[:, None, None] * m
    tone = tones[r.integers(len(tones), size=n)] * r.uniform(.74, 1.28, (n, 1))
    foliage(s, p, np.tile(np.c_[t, w], (n, 1)), f.reshape(-1, 3), tone[:, None] * (.92 + .2 * t)[None, :, None],
            np.repeat(unit(over + .45 * UP), m, 0))


def broadleaf(s, x, z, angle, length, wide, lean, bend, tones=DOCK, ground=FLAT):
    """One dock leaf: a stalk, a rippled blade with a sunken midrib, and a tip that droops to the mud."""
    r, rows = s.r, 12
    t = np.linspace(0, 1, rows)
    tilt = lean + bend * t ** 1.2
    hop = length / (rows - 1)
    reach = np.r_[0, np.cumsum(np.sin((tilt[1:] + tilt[:-1]) / 2) * hop)]
    rise = np.r_[0, np.cumsum(np.cos((tilt[1:] + tilt[:-1]) / 2) * hop)]
    d, side = flat_dir(angle), flat_dir(angle + np.pi / 2)
    c = A(x, float(ground(x, z)) - .015, z) + d * reach[:, None] + UP * rise[:, None]
    over = unit(np.cross(d * np.sin(tilt)[:, None] + UP * np.cos(tilt)[:, None], side))
    over = over * np.where(over[:, 1:2] < 0, -1, 1)
    q = np.clip((t - .16) / .84, 0, 1)                          # past the stalk
    w = wide * np.maximum(.05 * (1 - t), 1.62 * q ** .55 * (1 - q) ** .72 * (1 + .07 * np.sin(q * 31 + r.uniform(0, 6))))
    ripple = .13 * wide * np.sin(t * 17 + r.uniform(0, 6)) * np.sin(np.pi * t)
    across = A(-1, -.55, 0, .55, 1)
    p = c[:, None] + side * (w[:, None] * across)[..., None]
    p = p + over[:, None] * (w[:, None] * A(.12, .24, 0, .24, .12) + ripple[:, None] * A(1, .2, 0, -.2, -1))[..., None]
    p[1:, :, 1] = np.maximum(p[1:, :, 1], ground(p[1:, :, 0], p[1:, :, 2]) + .004)
    i = (np.arange(rows - 1)[:, None] * 5 + np.arange(4)).ravel()
    f = np.r_[np.c_[i, i + 1, i + 5], np.c_[i + 1, i + 6, i + 5]]
    p = p.reshape(-1, 3)
    n = normals(p, f)
    n = unit(n * np.where(n[:, 1:2] < 0, -1, 1) + .35 * UP)
    tone = tones[r.integers(len(tones))] * r.uniform(.82, 1.2)
    vein = np.tile(A(.95, 1.03, 1.22, 1.03, .95), rows)[:, None]
    red = np.repeat(step(.32, .05, t), 5)[:, None] * .7
    foliage(s, p, np.c_[np.tile(across, rows), np.repeat(t, 5)], f, tone * vein * (1 - red) + A(.33, .19, .10) * red, n)


def rosette(s, x, z, count, length, ground=FLAT, face=0., spread=np.pi, low=.7):
    """A dock plant. face and spread turn its leaves away from a wall or towards the lane."""
    for k in range(count):
        a = face + spread * (2 * (k + .5) / count - 1) + s.r.normal(0, .16)
        size = length * s.r.uniform(.62, 1.1)
        broadleaf(s, x + .012 * np.sin(a), z + .012 * np.cos(a), a, size, size * s.r.uniform(.13, .19),
                  low + s.r.normal(0, .12), s.r.uniform(.6, 1.15), ground=ground)


# ---------------------------------------------------------------- the six pieces
def bank_low_a():
    """The bank has slumped: a bitten scarp, fallen soil at its foot, and roots left hanging out of the cut."""
    s = Piece(1201)
    r = s.r
    bite = lambda x: np.exp(-((x + .26) / .30) ** 2) + .55 * np.exp(-((x - .55) / .17) ** 2)
    cut = lambda x: .115 - .16 * bite(x) + .035 * noise(x, 0 * x, 5., 12)

    def height(x, z):
        ragged = 1 + .09 * noise(x, z, 4.2, 11)
        round_ = ((np.abs(x) / (1.06 * ragged)) ** 3 + (np.abs(z + .01) / (.355 * ragged)) ** 2.6) ** (1 / 2.8)
        body = step(1., .42, round_)
        crest = (.172 + .035 * np.sin(x * 2.3 + 1.9) + .02 * noise(x, z, 3., 13)) * step(1.06, .35, np.abs(x) + .06 * noise(x, 0 * x, 6., 18))
        edge = cut(x) + .007 * noise(x, z, 19., 14) + .016 * noise(x, z, 7., 19)
        fallen = step(edge - .012, edge + .034, z)              # 0 on the turf, 1 below the scarp
        toe = .040 * bite(x) * np.exp(-((z - .20) / .085) ** 2)
        lower = crest * (.44 - .14 * bite(x)) + toe
        lumps = .010 * noise(x, z, 17., 15) * (.4 + fallen) + .004 * noise(x, z, 55., 16, 2)
        return (crest * (1 - fallen) + lower * fallen) * body + lumps * step(1.08, .8, round_) - SINK * step(.93, 1.10, round_)

    soil(s, height, (1.14, .43), .0105, cut)
    #     start  sideways run  thick
    for x0, dx, run, thick in ((-.60, .13, .17, .0075), (-.47, -.05, .13, .0050), (-.41, .30, .20, .0120), (-.24, -.16, .19, .0080), (-.17, .07, .22, .0060), (-.05, .24, .14, .0095),
                               (.02, -.10, .16, .0055), (.41, .21, .13, .0090), (.60, -.09, .16, .0060), (.67, .10, .11, .0048)):
        t = np.linspace(0, 1, 13)
        w = thick * (1.15 - .85 * t)
        x = x0 + dx * t ** 1.2 + .013 * np.sin(t * 11 + x0 * 40) * t
        z = cut(A(x0))[0] - .035 + run * t + .012 * np.sin(t * 8 + x0 * 25)
        # It lies along the cut, stands off a little on the way down, and goes back into the soil at both ends.
        y = height(x, z) + w * .35 + .011 * np.exp(-((t - .42) / .16) ** 2) - .035 * step(.12, 0, t) - .022 * step(.82, 1, t)
        c, _ = limb(s, np.c_[x, y, z], w, BARK * A(1.0, .88, .74), 6, .014, .25, grain=3., even=1)
        for k in r.integers(2, len(c) - 4, 2):                  # hair roots
            q = np.linspace(0, 1, 5)
            hx, hz = c[k, 0] + r.normal(0, .05) * q, c[k, 2] + r.uniform(.02, .06) * q
            hy = height(hx, hz) + .001
            hy[0], hy[-1] = c[k, 1], hy[-1] - .008
            limb(s, np.c_[hx, hy, hz], [.0021, .0016, .0008], BARK * A(1.15, .95, .72), 3, .014, 0, even=0)
    for _ in range(80):
        x = r.choice([-.26, .55], p=[.72, .28]) + r.normal(0, .23)
        clod(s, (x, r.uniform(.13, .34)), .005 + .026 * r.random() ** 4, height)
    # Turf holds the top and back, and trails over the lip.
    x, z = r.uniform(-1.04, 1.04, 8600), r.uniform(-.35, .2, 8600)
    keep = (z < cut(x) - .008) & (height(x, z) > .004) & (noise(x, z, 5.5, 17) + .58 > r.random(len(x)) * .84)
    x, z = x[keep], z[keep]
    lip = step(.09, .0, cut(x) - z)
    angle = np.where(r.random(len(x)) < .35 + .6 * lip, r.normal(0, .65, len(x)), r.uniform(-np.pi, np.pi, len(x)))
    grass(s, x, z, angle, r.uniform(.035, .088, len(x)) * (1 + .25 * lip), r.uniform(.35, .95, len(x)) + .2 * lip,
          r.uniform(.5, 1.3, len(x)) + .5 * lip, TURF, .0033, height, 4)
    return s


def bank_low_b():
    """A lower, broader bank with a trodden dip across it, small stones and grass pressed flat along the lane."""
    s = Piece(1202)
    r = s.r
    path = lambda x, z: np.exp(-((x - .22 - .35 * z) / .17) ** 2)

    def height(x, z):
        ragged = 1 + .12 * noise(x, z, 3.7, 21)
        round_ = ((np.abs(x) / (.86 * ragged)) ** 2.6 + (np.abs(z) / (.325 * ragged)) ** 2.3) ** (1 / 2.5)
        body = step(1., .18, round_)
        crest = .128 + .022 * np.sin(x * 4.1 - .7) + .018 * noise(x, z, 4., 23)
        crest = crest * (1 - .52 * path(x, z)) - .030 * step(-.02, .07, z) * step(.24, .12, z)     # scraped by hubs along the road side
        lumps = .008 * noise(x, z, 14., 25) + .0035 * noise(x, z, 52., 26, 2)
        return crest * body + lumps * step(1.08, .8, round_) - SINK * step(.92, 1.10, round_)

    soil(s, height, (.97, .37), .0105)
    placed = []
    for k in range(400):
        big = len(placed) < 7
        size = r.uniform(.026, .043) if big else r.uniform(.008, .021)
        x, z = r.uniform(-.72, .72), r.uniform(-.16, .27)
        if height(x, z) < .006 or any(np.hypot(x - a, z - b) < size + c for a, b, c in placed):
            continue
        stone(s, (x, float(height(x, z)), z), size * A(r.uniform(.95, 1.3), r.uniform(.55, .8), r.uniform(.7, 1.)), 1300 + k, r.uniform(0, 6.28))
        placed.append((x, z, size))
        if len(placed) == 34:
            break
    for _ in range(60):
        clod(s, (r.uniform(-.8, .8), r.uniform(.05, .32)), .004 + .012 * r.random() ** 2, height)
    x, z = r.uniform(-.84, .84, 6800), r.uniform(-.33, .25, 6800)
    keep = (height(x, z) > .004) & (noise(x, z, 4.6, 27) + .46 - 1.5 * step(-.05, .2, z) * .45 > r.random(len(x)) * .62)
    for a, b, c in placed:
        keep &= np.hypot(x - a, z - b) > c * .9
    keep &= r.random(len(x)) > .62 * path(x, z)
    x, z = x[keep], z[keep]
    pressed = step(-.2, .02, z + .5 * path(x, z) * .4)
    angle = np.where(r.random(len(x)) < pressed, np.pi / 2 + r.normal(0, .42, len(x)), r.uniform(-np.pi, np.pi, len(x)))
    grass(s, x, z, angle, r.uniform(.045, .115, len(x)), .45 + .85 * pressed + r.normal(0, .13, len(x)),
          r.uniform(.5, 1.1, len(x)), np.r_[TURF, STRAW[2:]], .0034, height, 4)
    return s


def ditch_tuft():
    """Long grass laid over by water towards +x and the lane, with dock leaves resting on the mud."""
    s = Piece(1203)
    r = s.r
    for x, z, blades, long_, turn_ in ((-.13, -.05, 150, .46, 1.05), (.06, .03, 105, .37, .55), (-.03, -.13, 85, .52, 1.55), (.19, -.09, 48, .29, 2.0)):
        d, a = .062 * np.sqrt(r.random(blades)), r.uniform(-np.pi, np.pi, blades)
        angle = np.where(r.random(blades) < .8, turn_ + r.normal(0, .55, blades), a)
        size = long_ * r.uniform(.45, 1.08, blades)
        grass(s, x + d * np.sin(a), z + d * np.cos(a), angle, size, r.uniform(.05, .6, blades),
              r.uniform(.95, 2.2, blades), WET, .0044, rows=7)
    a = r.uniform(-np.pi, np.pi, 90)
    grass(s, r.normal(0, .15, 90), r.normal(-.03, .085, 90), a, r.uniform(.05, .13, 90), .5, .9, WET, .0032)
    rosette(s, .10, .125, 6, .23, face=.3, spread=2.1, low=.95)
    rosette(s, -.21, .085, 4, .19, face=-.5, spread=1.5, low=1.05)
    grass(s, r.normal(-.05, .05, 7), r.normal(-.06, .03, 7), r.normal(1.1, .5, 7), r.uniform(.34, .46, 7), .12, .85, STRAW, .0024, rows=7)
    return s


def thorn_gap():
    """Two ragged ends of an old thorn hedge. Whatever broke through left snapped stems, a fallen bough and bent shoots."""
    s = Piece(1204)
    r = s.r
    nodes, ways, spines, points = [], [], [], []

    def dress(c, start, every, count):
        """Leaves in small bunches, and a spine at most of them."""
        d = unit(np.gradient(c, axis=0))
        walk = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        for q in np.arange(start * walk[-1], walk[-1], every):
            at, way = A(*(np.interp(q, walk, c[:, k]) for k in range(3))), unit(A(*(np.interp(q, walk, d[:, k]) for k in range(3))))
            for _ in range(count):
                nodes.append(at)
                ways.append(way * .5 + r.normal(0, .62, 3) + UP * .18)
            if r.random() < .30:
                spines.append(at)
                points.append(unit(np.cross(way, r.normal(size=3))))

    def shoot(root, way, length, width, leafy, depth):
        """One branch, wandering, then the twigs that leave it."""
        way = unit(way)
        path, p = [root], root
        for _ in range(3):
            inward = -np.sign(p[0]) * 5 * max(0, abs(p[0]) - 1.28)     # keep the outer ends square, to meet the next hedge
            way = unit(way + r.normal(0, .23, 3) + UP * .07 + A(inward, 0, 0))
            p = p + way * length / 3
            path.append(p)
        c, _ = limb(s, path, [width, width * .8, width * .55, width * .28], sides=5 if depth else 3, seg=.09, rough=.1)
        if not depth:
            dress(c, .08, .028, leafy)
            return
        dress(c, .5, .05, leafy)
        for t in np.linspace(.2, .97, 5):
            k = int(t * (len(c) - 1))
            shoot(c[k], way * .45 + r.normal(0, .75, 3) + UP * .15, length * r.uniform(.36, .62), width * .42, leafy, depth - 1)

    #      x      z     height  lean towards the gap, broken
    stems = [(-1.30, .05, 1.62, .02, 0), (-1.21, -.10, 1.40, -.05, 0), (-1.12, .09, 1.52, .10, 0), (-1.02, -.05, 1.66, .02, 0), (-.93, .10, 1.22, .12, 0), (-.84, -.08, 1.30, .06, 0), (-.77, .05, .86, .26, 1), (-.64, -.05, .46, .42, 1),
             (.42, .05, .34, -.60, 1), (.55, -.08, .74, -.20, 1), (.67, .07, .98, -.10, 0), (.79, -.06, .80, .14, 0), (.90, .09, 1.22, -.08, 0), (1.02, -.07, 1.38, .03, 0), (1.10, .06, 1.24, -.12, 0), (1.19, -.09, 1.40, .05, 0), (1.27, .08, 1.55, -.04, 0), (1.32, -.03, 1.30, .02, 0)]
    for x, z, high, lean, broken in stems:
        root = A(x, -.12, z)
        way, path, p = unit(A(lean, 1, r.normal(0, .12))), [root], root
        for _ in range(5):
            way = unit(way + r.normal(0, .25, 3) * A(1, 0, 1) + (A(x * .94, 0, z) - p) * A(1.3, 0, .9))
            p = p + way * (high + .10) / 5
            path.append(p)
        width = r.uniform(.013, .024)
        c, _ = limb(s, path, [width * 1.35, width, width * .82, width * (.75 if broken else .34)], sides=8, seg=.06, rough=.2, snapped=bool(broken))
        count = max(2, int(round(high * (5. if broken else 8.))))
        for k in range(count):
            q = .16 + .82 * (k + r.random() * .6) / count
            a = k * 2.4 + r.normal(0, .35)
            shoot(c[int(q * (len(c) - 1))], A(np.sin(a) * .85, r.uniform(.15, .85), np.cos(a) * .8), r.uniform(.22, .37) * (1.15 - .4 * q), width * .40, 1 if broken else 3, 1)
        if not broken:
            shoot(c[-2], way, .22, width * .4, 3, 1)
    # In the gap: cropped stumps, a bough on the ground and shoots coming back from the root.
    for x, z, high, lean in ((-.45, .04, .15, .25), (-.17, -.05, .085, -.1), (.13, .06, .13, .5)):
        limb(s, [(x, -.1, z), (x + lean * .03, high * .5, z), (x + lean * .12, high, z + .015)], [.026, .021, .018], sides=8, seg=.03, rough=.25, snapped=True)
        for a in r.uniform(-np.pi, np.pi, 2):
            shoot(A(x, .01, z), flat_dir(a) + UP * .9, r.uniform(.12, .2), .0045, 2, 0)
    bough = [(-.50, .008, .27), (-.22, .009, .20), (.08, .005, .24), (.33, .003, .15)]
    c, _ = limb(s, bough, [.016, .014, .010, .005], sides=6, seg=.05, rough=.2)
    for k, a in zip((3, 5, 8, 10, 12), (.6, 2.3, .9, 2.6, 1.2)):
        k = min(k, len(c) - 1)
        shoot(c[k], flat_dir(np.array(a)) + UP * .16, r.uniform(.13, .22), .0055, 1, 0)
    nodes, ways = np.array(nodes), np.array(ways)
    ways[nodes[:, 1] < .05] += UP * .8
    out = unit(r.normal(0, .45, nodes.shape) + A(0, .75, 0) + A(0, 0, 4.) * (nodes + A(0, 0, .17)))        # tops face up and out, mostly to the lane
    leaflets(s, nodes, ways, out, .060, .74, THORN, plain=True)
    thorns(s, np.array(spines), np.array(points), r.uniform(.013, .027, len(spines)))
    x, z = r.uniform(-1.4, 1.4, 430), r.normal(0, .14, 430)
    keep = np.abs(x + .05) > r.uniform(.05, .55, 430)
    grass(s, x[keep], z[keep], r.uniform(-np.pi, np.pi, keep.sum()), r.uniform(.06, .2, keep.sum()), r.uniform(.1, .7, keep.sum()), r.uniform(.4, 1.2, keep.sum()), TURF, .0034)
    return s


OPEN = .30                                                      # clear radius of the root skirt


def root_skirt():
    """Roots bared by feet and rain, round an open middle where the trunk of an existing tree goes."""
    s = Piece(1205)
    r = s.r
    lines = []                                                  # centre lines, for the soil packed beside them

    def root(start, angle, reach, thick, high, swing, sides, forks):
        """From the trunk, or from a parent root, out along the ground and under it at the tip."""
        t = np.linspace(0, 1, 15)
        w = thick * (1 - .82 * t ** .5) * (np.interp(t, [0, .07, .18], [.42, .80, 1]) if forks > 0 or thick > .03 else 1)      # shoulders round into the trunk
        a = angle + swing * t ** 1.2 + (.20 * np.sin(t * 7.5 + angle * 5) + .09 * np.sin(t * 17 + angle * 3)) * t ** .5
        hop = np.stack([np.sin(a), np.cos(a)], 1) * reach / 14
        x, z = start[0] + np.r_[0, np.cumsum(hop[1:, 0])], start[1] + np.r_[0, np.cumsum(hop[1:, 1])]
        y = (high - w) * (1 - t) ** 3.2 + w * (.12 + .55 * np.sin(t * 9 + angle * 4) * step(0, .3, t)) - .085 * step(.70, 1., t)
        c, w = limb(s, np.c_[x, y, z], w, BARK * A(1.02, .97, .90), sides, .026, .30, grain=2.6, even=1, tall=np.linspace(1.45 if forks > 1 else 1., .8, 6))
        lines.append(np.c_[c, w])
        for k in range(forks):
            i = int((.22 + .30 * k + r.uniform(0, .09)) * (len(c) - 1))
            d = c[i + 1] - c[i]
            sign = 1 if (k % 2 == 0) == (swing < 0) else -1
            root(c[i, [0, 2]], np.arctan2(d[0], d[2]) + sign * r.uniform(.42, .70), reach * r.uniform(.36, .52) * (1 - .3 * k), w[i] * .66, c[i, 1] + w[i] * .55, sign * r.uniform(.1, .5), 7, forks - 1 if k == 0 else 0)

    #     angle  reach  thick  height at the trunk
    for a, reach, thick, high in ((.10, .52, .066, .19), (.52, .34, .036, .10), (.93, .86, .084, .26), (1.38, .40, .040, .09), (1.80, .56, .058, .16), (2.20, .30, .030, .08), (2.55, .92, .080, .23), (3.02, .42, .042, .12),
                                  (3.45, .66, .070, .21), (3.95, .36, .034, .09), (4.35, .50, .056, .14), (4.80, .90, .088, .27), (5.25, .38, .038, .10), (5.68, .68, .062, .18)):
        out = OPEN + thick * .85
        root((out * np.sin(a), out * np.cos(a)), a, reach, thick, high, r.uniform(-.55, .55), 10, 2 if thick > .06 else 1 if thick > .05 else 0)
    spine = np.concatenate(lines)

    def height(x, z):
        """Soil gathers in a fillet beside each root and falls away under the lane between them."""
        shape = np.shape(x)
        q = np.stack([np.ravel(x), np.ravel(z)], 1)
        best = np.full(len(q), -1.)
        for cx, cy, cz, w in spine[::2]:
            d = np.hypot(q[:, 0] - cx, q[:, 1] - cz)
            best = np.maximum(best, (max(cy, 0) * .68 + .012) * np.exp(-(d / (1.1 * w + .028)) ** 2))
        away = np.hypot(q[:, 0], q[:, 1])
        y = best.reshape(shape) * 1.05 - .014 + .014 * noise(x, z, 13., 31) + .005 * noise(x, z, 40., 32, 2)
        return y - 2 * SINK * (step(OPEN + .03, OPEN - .01, away.reshape(shape)) + step(.010, -.012, y))

    soil(s, height, (1.5, 1.5), .016)
    a, d = r.uniform(-np.pi, np.pi, 1700), r.uniform(OPEN + .06, 1.15, 1700)
    x, z = d * np.sin(a), d * np.cos(a)
    near = np.min(np.hypot(x[:, None] - spine[None, :, 0], z[:, None] - spine[None, :, 2]) - spine[None, :, 3] * 1.1, 1)
    keep = (near > .004) & (near < .06) & (z < .3) & (noise(x, z, 4., 33) > -.12)
    n = keep.sum()
    grass(s, x[keep], z[keep], a[keep] + r.normal(0, .8, n), r.uniform(.04, .11, n), r.uniform(.2, .9, n), r.uniform(.5, 1.2, n), TURF, .0031,
          lambda x, z: np.maximum(height(x, z), 0))
    return s


def yard_weeds():
    """What nobody pulls up: nettles, dock and rough grass, uneven along the wall behind them (-z)."""
    s = Piece(1206)
    r = s.r
    for x, z, high in ((-.66, -.09, .30), (-.58, -.14, .41), (-.50, -.07, .36), (-.44, -.13, .27), (-.71, -.15, .21), (-.62, -.05, .19), (-.53, -.16, .33), (-.47, -.03, .15), (.36, -.13, .29), (.43, -.09, .22), (.29, -.10, .17), (.40, -.04, .13)):
        path = [(x, -.04, z), (x + r.normal(0, .012), high * .5, z + r.uniform(0, .02)), (x + r.normal(0, .035), high, z + r.uniform(.01, .06))]
        c, _ = limb(s, path, [.0042, .0034, .0016], A(.75, .92, .42), 4, .05, .05)
        walk = np.linspace(.16, 1, max(4, int(high / .042)))
        for k, t in enumerate(walk):                            # pairs, each at right angles to the last
            at = A(*(np.interp(t, np.linspace(0, 1, len(c)), c[:, j]) for j in range(3)))
            a = k * np.pi / 2 + x * 9 + A(0, np.pi) + r.normal(0, .22, 2)
            d = flat_dir(a)
            leaflets(s, np.repeat(at[None], 2, 0), d + UP * (.55 * t - .30), np.repeat(UP[None], 2, 0) + d * .2, .088 * (1.15 - .62 * t), .60, NETTLE)
    rosette(s, -.16, -.05, 7, .22, face=.1, spread=1.9, low=.62)
    rosette(s, .66, -.09, 5, .17, face=-.2, spread=1.7, low=.75)
    for x, z, blades, long_, tones in ((-.34, -.10, 120, .23, TURF), (.05, -.12, 170, .27, TURF), (.16, -.06, 80, .15, TURF), (.54, -.13, 130, .20, TURF), (.76, -.11, 75, .13, TURF), (-.80, -.10, 95, .16, TURF), (-.24, -.14, 60, .17, TURF), (-.60, -.02, 60, .10, TURF), (.44, .00, 55, .09, TURF), (.03, -.13, 16, .34, STRAW)):
        a, d = r.uniform(-np.pi, np.pi, blades), .045 * np.sqrt(r.random(blades))
        angle = np.where(np.cos(a) < -.2, a * .45, a)           # nothing grows back into the wall
        grass(s, x + 1.5 * d * np.sin(a), z + d * np.cos(a), angle, long_ * r.uniform(.45, 1.08, blades), r.uniform(.05, .5, blades), r.uniform(.5, 1.5, blades), tones, .0036)
    # Creeping leaves break up the front edge.
    for x in (-.52, -.27, .22, .47):
        end = A(x + r.uniform(-.16, .16), .006, r.uniform(.07, .15))
        c, _ = limb(s, [(x, -.02, -.06), (x + r.normal(0, .03), .012, 0), end], [.0028, .0024, .0012], A(.45, .42, .24), 3, .03, 0)
        base = np.repeat(c[1:], 2, 0) + UP * .004
        a = np.tile([-1.3, 1.3], len(c) - 1) + r.normal(0, .3, len(base))
        leaflets(s, base, flat_dir(a) + UP * .32, np.repeat(UP[None], len(base), 0), .034, 1.25, DOCK[:3], .08)
    return s


#           maker       longest, deepest, lowest and highest above the ground
MAKE = dict(bank_low_a=(bank_low_a, (1.5, 2.5), .80, (.10, .28)), bank_low_b=(bank_low_b, (1.5, 2.5), .80, (.10, .28)), ditch_tuft=(ditch_tuft, (.5, 1.1), .9, (.15, .45)),
            thorn_gap=(thorn_gap, (2.8, 3.6), 1.5, (1.3, 2.0)), root_skirt=(root_skirt, (1.8, 3.0), 3.0, (.18, .40)), yard_weeds=(yard_weeds, (1.4, 2.2), .6, (.25, .50)))


def build(name):
    make, length, depth, high = MAKE[name]
    s = make()
    p = np.concatenate([part[0] for part in s.parts])
    lo, hi = p.min(0), p.max(0)
    if name != 'root_skirt':                                    # that one is centred on its trunk instead
        move = -(lo + hi) / 2 * A(1, 0, 1)
        s.parts = [(q + move, *rest) for q, *rest in s.parts]
    size = hi - lo
    assert length[0] <= size[0] <= length[1] and size[2] < depth and high[0] <= hi[1] <= high[1] and lo[1] < 0, (name, lo, hi)
    for q, n, uv, tone, f, slot in s.parts:
        assert all(np.isfinite(v).all() for v in (q, n, uv, tone)), f'{name}: a value is not finite'
        assert f.min() >= 0 and f.max() < len(q), f'{name}: a triangle points past its vertices'
        assert np.abs(np.linalg.norm(n, axis=1) - 1).max() < 1e-3, f'{name}: a normal is not of unit length'
    if name == 'root_skirt':
        bare = np.hypot(p[:, 0], p[:, 2])[p[:, 1] > 0].min()
        assert bare > OPEN - .06, f'the middle is only {bare:.2f} m clear'
    return s


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    names = sys.argv[2:] or list(MAKE)
    unknown = [n for n in names if n not in MAKE]
    if unknown:
        sys.exit(f"unknown: {', '.join(unknown)}. Choose from {', '.join(MAKE)}")
    os.makedirs(sys.argv[1], exist_ok=True)
    for name in names:
        build(name).save(sys.argv[1], name)
