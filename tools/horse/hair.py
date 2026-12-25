"""Grow the mane, forelock and tail as strand cards, weigh them, and paint their strands.

python hair.py SKIN.npz OUTDIR adds the mane and tail to SKIN.npz and writes T_HorseHair.png (grey strands, alpha).
"""
import sys
import numpy as np
from rig import *

COLUMNS = 8


def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Skin:
    """The body as something hair can lie on."""
    def __init__(s, d):
        from scipy.spatial import cKDTree
        s.v, s.n, s.w = d['body0_v'], d['body0_n'], d['body0_w']; s.tree = cKDTree(s.v)
        import sculpt; z = np.arange(.20, 1.02, .02); y = np.arange(1.3, 2.12, .001); s.crest = np.array([(a, y[np.where(sculpt.field(0 * y, y, 0 * y + a) < 0)[0].max()]) for a in z]).T
    def top(s, z): return np.array([0, np.interp(z, *s.crest), z])
    def push(s, p, gap):
        _, i = s.tree.query(p, 5); n = unit(s.n[i].mean(0)); far = ((p - s.v[i]) * s.n[i]).sum(1).mean(); return (p + n * (gap - far) if far < gap else p), n
    def near(s, p): i = s.tree.query(p, 3)[1]; return s.v[i].mean(0), unit(s.n[i].mean(0))
    def weights(s, p):
        d, i = s.tree.query(p, 6); w = 1 / (d ** 2 + 1e-4); w /= w.sum(1, keepdims=True); return (s.w[i] * w[..., None]).sum(1)


class Cards:
    def __init__(s): s.v, s.n, s.uv, s.t, s.f, s.root = [], [], [], [], [], []
    def add(s, line, out, wide, column, twist=0., taper=.55):
        """line: points from root to tip. out: the direction away from the horse at each. wide: metres across."""
        k = len(line); f = np.linspace(0, 1, k); along = unit(np.gradient(line, axis=0)); side = unit(np.cross(along, out)); face = unit(np.cross(side, along)); a = twist * f[:, None]; side, face = side * np.cos(a) + face * np.sin(a), face * np.cos(a) - side * np.sin(a)
        w = wide * (.62 + .38 * np.sin(np.pi * np.clip(f * 1.15, 0, 1))) * (1 - (1 - taper) * f ** 2); at = sum(map(len, s.v))
        rows = np.stack([line - side * w[:, None] / 2, line + face * w[:, None] * .10, line + side * w[:, None] / 2], 1)
        s.v.append(rows.reshape(-1, 3)); s.n.append(unit(np.stack([face - .45 * side, face, face + .45 * side], 1) + .5 * out[:, None]).reshape(-1, 3))
        s.uv.append(np.stack([np.broadcast_to((column + np.array([.03, .5, .97])) / COLUMNS, (k, 3)), np.repeat(1 - f[:, None], 3, 1)], -1).reshape(-1, 2)); s.f.append(np.repeat(f, 3)); s.root.append(np.repeat(line[:1], 3 * k, 0))
        q = at + np.arange(k - 1)[:, None] * 3
        s.t += [np.c_[q, q + 1, q + 3], np.c_[q + 1, q + 4, q + 3], np.c_[q + 1, q + 2, q + 4], np.c_[q + 2, q + 5, q + 4]]
    def done(s): return np.concatenate(s.v), np.concatenate(s.n), np.concatenate(s.uv), np.concatenate(s.t).astype(np.uint32), np.concatenate(s.f), np.concatenate(s.root)


def fall(skin, p, way, length, steps, gap, weight, r, wave):
    line, outs = [p], []; way = unit(way); step = length / steps; bend = r.normal(0, 1, 3) * wave
    for i in range(steps):
        way = unit(way + np.array([0, -weight, 0]) + bend * np.sin(i * 1.3 + 6 * r.random())); q, n = skin.push(line[-1] + way * step, gap); q = line[-1] + unit(q - line[-1]) * step; way = unit(q - line[-1]) * .7 + way * .3; line.append(q); outs.append(n)
    return np.array(line), unit(np.array([outs[0]] + outs))


# the colour the grey strands are multiplied by, for each coat
TINTS = dict(Bay=(.022, .017, .015), DarkBay=(.018, .014, .013), Black=(.018, .016, .016), Grey=(.24, .235, .23), White=(.44, .41, .36), Chestnut=(.18, .075, .032), RoughBay=(.030, .021, .017), IronGrey=(.050, .047, .047), FleaGrey=(.040, .037, .037), DraftGrey=(.62, .55, .43), Dun=(.026, .019, .015), Palomino=(.60, .49, .31))
# how each build wears its hair: length, fullness, wave, share falling to the right, width of a lock; then the tail's length and wave
STYLES = dict(Long=dict(long=1., full=1., wave=1., right=.80, tail=1., curl=1.), Short=dict(long=.40, full=.80, wave=.6, right=.92, tail=.86, curl=.6), Wild=dict(long=1.18, full=1.15, wave=1.7, right=.55, tail=1.12, curl=1.8), Thin=dict(long=.72, full=.60, wave=1.2, right=.86, tail=1., curl=1.1))


def mane(skin, keep, style, seed=4):
    o = STYLES[style]; keep_, keep = keep, keep * o['full']
    r = np.random.default_rng(seed); c = Cards(); n = int(900 * keep); fat = keep_ ** -.62; steps = 6 if keep_ == 1 else 4 if keep_ > .3 else 3
    for i in range(n):
        u = (i + r.random()) / n; z = .40 + .52 * u; right = r.random() < o['right']; s = -1 if right else 1; layer = r.random(); long = (.31 + .20 * np.sin(np.pi * min(1, u * 1.15 + .1))) * r.uniform(.55, 1.28) * (1 if right else .8) * o['long']
        p = skin.top(z) + [s * r.uniform(-.006, .012), -.006, 0]; line, out = fall(skin, p, [s * (.85 + .3 * r.random()), .34 - .24 * layer, r.normal(-.05, .20)], long, steps, .005 + .020 * layer, .58 if o['long'] > .5 else .30, r, .13 * o['wave'])
        c.add(line, out, r.uniform(.014, .036) * fat, r.integers(COLUMNS), r.normal(0, .7), .62)
    m = int(34 * max(keep, .3)); fat = max(1, .8 * fat)
    for i in range(m):      # the forelock falls between the ears, down the forehead
        a = r.uniform(-1, 1); p = skin.top(.925 + .055 * r.random()) + [a * .026, -.004, 0]; line, out = fall(skin, p, [a * .30 + r.normal(0, .08), .16, 1.], r.uniform(.20, .36), steps, .005 + .016 * r.random(), .42, r, .08); c.add(line, out, r.uniform(.030, .05) * fat, r.integers(COLUMNS), r.normal(0, .3))
    return c.done()


def tail(skin, keep, style, seed=9):
    o = STYLES[style]; r = np.random.default_rng(seed); c = Cards(); n = int(170 * keep); fat = keep ** -.62; steps = 9 if keep == 1 else 6 if keep > .3 else 4
    J = REST[[ID['tail%d' % i] for i in (1, 2, 3, 4)]]; dock = np.array([[0, 1.475, -.860], [0, 1.43, -.900], [0, 1.33, -.930], [0, 1.23, -.945]])
    for i in range(n):
        u = r.random() ** 1.3; a = r.uniform(-np.pi, np.pi); k = u * 3; j = min(int(k), 2); p = dock[j] * (1 - k + j) + dock[j + 1] * (k - j); ring = np.array([np.sin(a), 0, -np.cos(a)]); rad = .034 - .012 * u
        end = r.uniform(.30, .55) if r.random() < .75 else r.uniform(.55, .85); f = np.linspace(0, 1, steps + 1)[:, None]; belly = np.sin(np.pi * np.clip(f, 0, 1) ** .75) * r.uniform(.03, .10) * (1 if ring[2] < 0 else .5)
        end = p[1] - (p[1] - end) * o['tail']; end = max(end, .16)
        y = p[1] + (end - p[1]) * f; lag = -.055 * np.sin(np.pi * np.clip(f, 0, 1)) - .02 * f; line = np.c_[p[0] + ring[0] * (rad + belly) * [1.], y, p[2] + ring[2] * (rad + belly) + lag]
        line[:, 0] += (.012 * o['curl'] * np.sin((3 + 2 * o['curl']) * f[:, 0] + 6 * r.random()) * f[:, 0]); line[:, 2] += .016 * o['curl'] * np.sin((3 + 2 * o['curl']) * f[:, 0] + 6 * r.random()) * f[:, 0]; line[1, 1] += .03 * (1 - u)
        c.add(line, unit(np.repeat(ring[None] + [0, .15, 0], steps + 1, 0)), r.uniform(.05, .085) * fat, r.integers(COLUMNS), r.normal(0, .5), .6)
    return c.done()


def feather(skin, keep, seed=12):
    """The long hair a heavy horse carries from the back of the knee and hock down over the hoof."""
    r = np.random.default_rng(seed); c = Cards(); fat = keep ** -.6
    for x, bone, back in ((.150, .447, .415), (.136, float(shrink(-.855)), float(shrink(-.895)))):
        for s in (1, -1):
            for i in range(int(260 * keep)):
                high = r.random() ** 1.5; a = r.normal(np.pi, 1.0) if high > .25 else r.uniform(0, 2 * np.pi); y = .125 + .235 * high; ring = np.array([np.sin(a), 0, np.cos(a)])      # a = pi is behind
                p, n = skin.near(np.array([s * x, y, bone + .035 * (y < .16)]) + ring * .09); long = r.uniform(.10, .17) * (1.1 - .3 * high); line, out = fall(skin, p, n * .55 + np.array([0, -.9, 0]), long, 4 if keep > .3 else 2, .004 + .016 * r.random(), .55, r, .10); line[:, 1] = np.maximum(line[:, 1], .006); c.add(line, out, r.uniform(.014, .026) * fat, r.integers(COLUMNS), r.normal(0, .3), .30)
    return c.done()


def weigh(skin, v, f, root, kind):
    W = np.zeros((len(v), N))
    if kind == 'tail':
        k = [ID['tail%d' % i] for i in (1, 2, 3, 4)]; y = REST[k, 1]; j = np.clip((y[None] > v[:, 1:2]).sum(1) - 1, 0, 2); t = np.clip((y[j] - v[:, 1]) / (y[j] - y[j + 1]), 0, 1); t = t * t * (3 - 2 * t); a = np.arange(len(v)); k = np.array(k); W[a, k[j]] = 1 - t; W[a, k[j + 1]] = t; return W
    if kind == 'feather': return skin.weights(root)
    W = skin.weights(root); hang = .92 * f ** 1.25; W *= 1 - hang[:, None]; front = root[:, 2] > .922; kz = np.array([REST[ID[n], 2] for n in ('mane1', 'mane2', 'mane3')]); a = np.exp(-((kz - root[:, 2:3]) / .13) ** 2); a /= a.sum(1, keepdims=True)
    W[front, ID['forelock']] += hang[front]
    for j, n in enumerate(('mane1', 'mane2', 'mane3')): W[~front, ID[n]] += (hang * a[:, j])[~front]
    return W


def four(W):
    j = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, j, 1); return j.astype(np.float32), (w / w.sum(1, keepdims=True)).astype(np.float32)


def paint(path, size=2048, over=2):
    """Strands gathered into locks: dense at the root, thinning to separate tips."""
    import cv2
    r = np.random.default_rng(1); S = size * over; tone = np.zeros((S, S), np.float32); alpha = np.zeros((S, S), np.uint8); col = S // COLUMNS; y = np.linspace(0, 1, 40)
    for c in range(COLUMNS):
        locks = r.uniform(.22, .78, 2 + c % 3); T = np.zeros((S, col), np.float32); A = np.zeros((S, col), np.uint8)
        for i in range(330 - 22 * c):
            a = r.uniform(.07, .93); b = locks[r.integers(len(locks))] + r.normal(0, .11 + .018 * c); pull = r.uniform(.35, .95) * y ** 1.3; x = a * (1 - pull) + b * pull + .012 * np.sin(y * r.uniform(5, 16) + r.uniform(0, 6)); x = np.clip(x, .03, .97); end = 1 - .62 * r.random() ** 2.3 if i > 25 else 1.
            q = np.stack([x * col, y * end * S], -1); g = float(np.clip(r.normal(.62, .24), .12, 1.)); wide = int(r.integers(2, 5))
            for m in range(39):
                k = max(1, round(wide * (1 - .65 * m / 39))); p0, p1 = tuple(map(int, q[m])), tuple(map(int, q[m + 1])); cv2.line(T, p0, p1, g * (.78 + .22 * min(1, m / 9)), k, cv2.LINE_AA); cv2.line(A, p0, p1, 255, k, cv2.LINE_AA)
        tone[:, c * col:(c + 1) * col] = T; alpha[:, c * col:(c + 1) * col] = A
    a = cv2.resize(alpha.astype(np.float32) / 255, (size, size), interpolation=cv2.INTER_AREA); t = cv2.resize(tone, (size, size), interpolation=cv2.INTER_AREA) / np.maximum(a, 1e-3)
    from scipy import ndimage as nd
    at = nd.distance_transform_edt(a < .5, return_distances=False, return_indices=True); t = np.clip(t[at[0], at[1]], 0, 1); a = np.clip(a * 1.25, 0, 1); cv2.imwrite(path, (np.dstack([t, t, t, a]) * 255).round().astype(np.uint8))


def dress(d, style, feathered=False):
    """Grow a build's hair and add it to its meshes: maneN and tailN; the feather goes with the tail."""
    skin = Skin(d); [d.pop(k) for k in list(d) if k.startswith(('mane', 'tail'))]
    for lod, keep in enumerate((1, .42, .14)):
        for kind, grown in (('mane', [('mane', mane(skin, keep, style))]), ('tail', [('tail', tail(skin, keep, style))] + ([('feather', feather(skin, keep))] if feathered else []))):
            at = 0; parts = []
            for what, (v, n, uv, t, f, root) in grown: parts.append((v, n, uv, t + at, weigh(skin, v, f, root, what))); at += len(v)
            for k, a in zip('v n uv t w'.split(), zip(*parts)): d[f'{kind}{lod}_{k}'] = np.concatenate(a)
            print(style, kind, lod, len(d[f'{kind}{lod}_t']), 'triangles')


if __name__ == '__main__':
    d = dict(np.load(sys.argv[1])); dress(d, 'Long'); np.savez_compressed(sys.argv[1], **d); paint(sys.argv[2] + '/T_HorseHair.png')
