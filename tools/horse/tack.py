"""Build saddle, bridle and horse armor on the horse's own surface. python tack.py SKIN.npz OUTDIR (needs bpy)

Adds saddle, bridle, reins, chamfron, crinet, peytral and crupper to SKIN.npz, and paints T_HorseTack_*.png.
The texture has four quarters: steel (its last tenth brass), leather (tooled, then plain, then a stitched strap), cloth, and the
set's own: scales, silver knotwork or mail. +X is the horse's left.
"""
import sys
import bpy, numpy as np
import sculpt
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rig import *
from hair import Skin, unit

STEEL, LEATHER, CLOTH, SCALE = (0, .5), (.5, .5), (0, 0), (.5, 0)


class Body(Skin):
    def __init__(s, d): super().__init__(d); s.t = BVHTree.FromPolygons(s.v.tolist(), d['body1_t'].tolist() if len(s.v) == len(d['body1_v']) else d['body0_t'].tolist())
    def ray(s, a, way):
        """The first skin met going from a, and its normal."""
        p, n, *_ = s.t.ray_cast(Vector(a), Vector(way)); return (None, None) if p is None else (np.array(p), np.array(n))
    def inward(s, centre, way, far=.8):
        way = unit(np.asarray(way, float)); p, n = s.ray(np.asarray(centre) + way * far, -way); return (np.asarray(centre) + way * .02, way) if p is None else (p, n)
    def on(s, p): q, n, *_ = s.t.find_nearest(Vector(p)); return np.array(q), np.array(n)


class Piece:
    def __init__(s, body, keep, fade=1.):
        """keep: the joints this piece may follow and how much."""
        s.b, s.keep, s.v, s.n, s.uv, s.t, s.w, s.count = body, keep, [], [], [], [], [], 0
    def weights(s, p):
        W = s.b.weights(p); g = np.zeros(N)
        for k, a in s.keep.items():
            for i, n in enumerate(NAMES):
                if n == k or n[:-2] == k: g[i] = a
        W = W * g + 1e-6 * (g == 1); return W / W.sum(1, keepdims=True)
    def put(s, v, n, uv, t, w): s.v.append(v); s.n.append(n); s.uv.append(uv); s.t.append(np.asarray(t) + s.count); s.w.append(w); s.count += len(v)
    def grid(s, P, uv, w=None, flip=False):
        """P: rows x columns x 3, faces outward when columns x rows does."""
        a, b, _ = P.shape; n = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))) * (-1 if flip else 1); i = np.arange(a * b).reshape(a, b); q = [i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]]
        t = np.concatenate([np.stack([q[0], q[1], q[2]], -1).reshape(-1, 3), np.stack([q[0], q[2], q[3]], -1).reshape(-1, 3)]); t = t if flip else t      # wound to match n below
        f = np.cross(P.reshape(-1, 3)[t[:, 1]] - P.reshape(-1, 3)[t[:, 0]], P.reshape(-1, 3)[t[:, 2]] - P.reshape(-1, 3)[t[:, 0]]); wrong = (f * n.reshape(-1, 3)[t].sum(1)).sum(1) < 0; t[wrong] = t[wrong][:, ::-1]
        v = P.reshape(-1, 3); s.put(v, n.reshape(-1, 3), uv.reshape(-1, 2), t, s.weights(v) if w is None else w)
    def plate(s, P, thick, part, size=1., w=None, whole=False, back=True):
        """A sheet of real thickness. P is the outer face."""
        a, b, _ = P.shape; n = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))); c = P.reshape(-1, 3).mean(0); inside = s.b.on(c)[0]
        if (n * (P - inside)).sum() < 0: P = P[:, ::-1]; n = -n[:, ::-1]
        run = lambda axis: np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=axis), axis=2).mean(1 - axis))]
        U, V = np.meshgrid(run(1), run(0)); U, V = (U / U.max(), V / V.max()) if whole else (U * size, V * size); across = .86 if part is STEEL else .57 if part is LEATHER else .976; uv = np.stack([part[0] + .5 * (.012 + across * np.clip(U, 0, 1)), part[1] + .5 * (.012 + .976 * np.clip(V, 0, 1))], -1); W = None if w is None else w
        s.grid(P, uv, W); Q = P - n * thick
        if back: s.grid(Q, uv, W, True)
        edge = lambda X: np.concatenate([X[0], X[1:, -1], X[-1, -2::-1], X[-2:0:-1, 0], X[:1, 0]])
        e, g, u = edge(P), edge(Q), edge(uv); mid = P.reshape(-1, 3).mean(0); o = unit(e - g); side = unit(np.cross(np.gradient(e, axis=0), o)); side *= np.sign((side * (e - mid)).sum(1).mean() or 1); k = len(e); v = np.concatenate([e, g]); i = np.arange(k - 1); t = np.concatenate([np.c_[i, i + 1, i + k], np.c_[i + 1, i + k + 1, i + k]]); nn = np.concatenate([side, side])
        f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); wrong = (f * nn[t].sum(1)).sum(1) < 0; t[wrong] = t[wrong][:, ::-1]; s.put(v, nn, np.concatenate([u, u]), t, s.weights(v) if W is None else np.concatenate([edge(W.reshape(a, b, -1))] * 2))
    def strap(s, path, out, wide, thick=.005, part=LEATHER, w=None, at=.1, closed=False):
        """A band along a path. out: away from the horse at each point."""
        path, out = np.asarray(path, float), unit(np.asarray(out, float)); along = np.gradient(path, axis=0)
        if closed: along[0] = along[-1] = path[1] - path[-2]
        along = unit(along); side = unit(np.cross(along, out)); out = np.cross(side, along); k = len(path); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; h = wide / 2
        ring = [(-h, 0), (-h, thick), (h, thick), (h, 0)]; W = s.weights(path) if w is None else w
        for (a, b), (c, e) in zip(ring[:3], ring[1:]):
            P = np.stack([path + side * a + out * b, path + side * c + out * e], 1); u = (np.array([.905, .985]) if a != c else np.array([.86, .87])) if part is LEATHER else at + np.array([0, .02 if a == c else wide * 1.2]); uv = np.stack([np.broadcast_to(part[0] + .5 * u, (k, 2)), np.repeat(part[1] + .5 * (.02 + (d[:, None] * .9) % .95), 2, 1)], -1); n = np.cross(P[1:, 1] - P[1:, 0], np.diff(P[:, 0], axis=0)).mean(0); want = side * np.sign(a) if a == c else out; s.grid(P, uv, np.repeat(W, 2, 0), bool((np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))[:, 0] * want).sum() < 0))
    def ring(s, c, a, b, r, thick, part=STEEL, w=None, sides=14, tube=6, tall=1.):
        """A torus around c in the plane of a and b."""
        a, b = unit(np.asarray(a, float)), unit(np.asarray(b, float)); n = np.cross(a, b); u = np.linspace(0, 2 * np.pi, sides + 1); q = np.linspace(0, 2 * np.pi, tube + 1); o = np.cos(u)[:, None] * a + np.sin(u)[:, None] * b * tall
        P = np.asarray(c) + o[:, None] * r + (np.cos(q)[None, :, None] * o[:, None] + np.sin(q)[None, :, None] * n) * thick; uv = np.stack(np.broadcast_arrays(part[0] + .05 + q[None] * .02, part[1] + .05 + u[:, None] * .05), -1); v = P.reshape(-1, 3); C = np.repeat((np.asarray(c) + o * r)[:, None], tube + 1, 1); nn = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); s.grid(P, uv, s.weights(np.repeat(np.asarray(c, float)[None], len(v), 0)) if w is None else np.repeat(w[None], len(v), 0), bool((nn * (P - C)).sum() < 0))
    def then(s, keep): o = Piece(s.b, keep); o.v, o.n, o.uv, o.t, o.w, o.count = s.v, s.n, s.uv, s.t, s.w, s.count; return o      # go on with a piece that follows other joints
    def brass(s, make):      # whatever make() adds is brass
        k = len(s.uv); make()
        for i in range(k, len(s.uv)): s.uv[i] = np.stack([.4565 + .036 * (.5 - .5 * np.cos(s.uv[i][:, 0] * 25)), .5 + (s.uv[i][:, 1] * 2) % .48], -1)
    def stud(s, p, n, r, tall, w=None, sides=8, sharp=False):
        """A rivet, or a cone when sharp."""
        n = unit(n); a = unit(np.cross(n, [.3, 1, .2])); b = np.cross(n, a); q = np.linspace(0, 2 * np.pi, sides + 1); rows = [(1, 0), (.62, .16), (.40, .30), (.32, .42), (.001, 1)] if sharp else [(1, 0), (.75, .7), (.001, 1)]
        P = np.array([p + (np.cos(q)[:, None] * a + np.sin(q)[:, None] * b) * r * x + n * tall * h for x, h in rows]); uv = np.stack(np.broadcast_arrays(.05 + np.arange(len(rows))[:, None] * .02, .55 + q[None] * .02), -1); nn = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); W = s.weights(np.asarray(p, float)[None]) if w is None else w[None]
        s.grid(P, uv, np.repeat(W, P.shape[0] * P.shape[1], 0), bool((nn[0] * (P[0] - p)).sum() < 0))
    def buckle(s, p, n, along, wide, w=None):
        """A square brass frame with its tongue across a strap."""
        n, along = unit(n), unit(along); side = np.cross(n, along); c = p + n * .008; h = wide * .66; t = wide * .55; W = np.repeat(s.weights(p[None]) if w is None else w[None], 5, 0)
        def make(): s.strap([c + side * h + along * t, c - side * h + along * t, c - side * h - along * t, c + side * h - along * t, c + side * h + along * t], [n] * 5, .0065, .004, STEEL, W, closed=True); s.strap([c - along * t, c + along * t * 1.1], [n] * 2, .005, .006, STEEL, W[:2])
        s.brass(make)
    def scale(s, p, n, down, wide, tall, tilt=.16, seed=0.):
        """One overlapping plate: a leaf with a raised spine, rigid on the skin beneath its root."""
        n = unit(n); down = unit(down - n * (down @ n)); right = np.cross(down, n); lift = down * np.cos(tilt) + n * np.sin(tilt); up = np.cross(right, lift); up *= np.sign(up @ n)
        k = np.array([(-.5, 0), (-.5, .55), (-.30, .86), (0, 1.02), (.30, .86), (.5, .55), (.5, 0), (0, 0), (0, .5)]); high = np.array([0, 0, 0, .05, 0, 0, 0, .16, .17]) * wide; v = p + k[:, :1] * wide * right + k[:, 1:] * tall * lift + high[:, None] * up
        nn = unit(up + right * (k[:, :1] * .9) + lift * (.35 * (k[:, 1:] > .8))); uv = np.array(SCALE) + .5 * (np.array([.04, .04]) + np.array([.92, .90]) * np.stack([k[:, 0] + .5, 1 - k[:, 1] * .97], -1)); uv = np.array(SCALE) + ((uv - SCALE) * .5 + .25 * np.array([int(seed * 4) % 2, int(seed * 4) // 2]))
        t = [(7, 0, 1), (7, 1, 8), (8, 1, 2), (8, 2, 3), (8, 3, 4), (8, 4, 5), (7, 8, 5), (7, 5, 6)]; t = np.array(t); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); wrong = f @ up < 0; t[wrong] = t[wrong][:, ::-1]; s.put(v, nn, uv, t, np.repeat(s.weights(np.asarray(p)[None]), 9, 0))
    def scales(s, surface, rows, wide, tall, gap=.004, inside=lambda u, v: True, seed=2):
        """surface(u, v) gives a point and normal for u across and v down, both 0 to 1."""
        r = np.random.default_rng(seed)
        for i in range(rows):
            v = i / rows; a = np.array([surface(u, v)[0] for u in np.linspace(0, 1, 60)]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]; count = max(2, int(d[-1] / (wide * .93)))
            for j in range(count + i % 2):
                u = np.interp((j + (.5 if i % 2 == 0 else 0.)) / count * d[-1], d, np.linspace(0, 1, 60))
                if not inside(u, v): continue
                p, n = surface(u, v); q = surface(u, min(v + .04, 1.02))[0]; s.scale(p + n * gap, n, q - p, wide * r.uniform(.98, 1.06), tall, .13, r.random())
    def done(s): return dict(v=np.concatenate(s.v), n=np.concatenate(s.n), uv=np.concatenate(s.uv), t=np.concatenate(s.t).astype(np.uint32), w=np.concatenate(s.w))


def curve(points, k):
    """A smooth line through the points."""
    p = np.asarray(points, float); q = np.r_[p[:1] * 2 - p[1:2], p, p[-1:] * 2 - p[-2:-1]]; out = []
    for t in np.linspace(0, len(p) - 1, k):
        i = min(int(t), len(p) - 2); f = t - i; a, b, c, d = q[i:i + 4]; out.append(.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return np.array(out)


def around(body, z, a, centre=1.22, gap=0.):      # a: from straight up, positive to the left
    p, n = body.inward([0, centre, z], [np.sin(a), np.cos(a), 0]); return p + n * gap, n


RUMP = {'pelvis': 1., 'loin': .6, 'femur': .45}
BACK = {'chest': 1., 'loin': 1., 'withers': .6}


def saddle(b):
    s = Piece(b, BACK)
    def sheet(z0, z1, low, gap, nz, na, lift=0.):
        P = np.zeros((nz, na, 3))
        for i, z in enumerate(np.linspace(z0, z1, nz)):
            for j, a in enumerate(np.linspace(-1, 1, na)): P[i, j] = around(b, z, a * low, gap=gap + lift * (1 - abs(a)))[0]
        for _ in range(2): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4      # cloth bridges the hollows of the back
        return P
    s.plate(sheet(-.39, .25, 1.98, .012, 14, 27), .006, CLOTH, whole=True)
    s.plate(sheet(-.23, .19, 1.80, .024, 9, 21), .007, LEATHER, .9)
    # the war saddle: a deep seat between a tall cantle and a pommel
    nz, na = 19, 15; Z = np.linspace(-.305, .205, nz); P = np.zeros((nz, na, 3)); f = np.linspace(0, 1, nz)
    h = np.interp(f, [0, .05, .16, .32, .55, .74, .88, .96, 1], [.10, .200, .150, .075, .052, .075, .150, .165, .08]); wide = np.interp(f, [0, .2, .5, .8, 1], [.21, .195, .150, .125, .10])
    for i, z in enumerate(Z):
        top = around(b, z, 0)[0][1]
        for j, a in enumerate(np.linspace(-1, 1, na)):
            x = a * wide[i]; under = b.ray([x, 2.6, z], [0, -1, 0])[0]; y = max(top + h[i] - (.030 + h[i] * .72) * abs(a) ** 2.6, under[1] + .022); P[i, j] = [x, y, z - .035 * (1 - a * a) * (f[i] < .2) * (1 - f[i] * 5) + .03 * (1 - a * a) * (f[i] > .85)]
    s.plate(P, .035, LEATHER, .9)
    for i, r in ((1, .012), (nz - 2, .011)): q = P[i]; k = len(q); s.strap(q + [0, .002, 0], np.repeat([[0, 1., 0]], k, 0), .020, r, STEEL, at=.4)
    ring = [around(b, .19, a, 1.2, .007) for a in np.linspace(1.70, 2 * np.pi - 1.70, 26)]; s.strap([p for p, _ in ring], [n for _, n in ring], .075, .006, at=.55)
    for k in (1, -1):      # leathers and irons hang where the rider's feet will be
        hip = around(b, .01, k * 1.12, gap=.034); line = curve([hip[0], [k * .352, 1.22, .035], [k * .362, 1.04, .075], [k * .366, .930, .098]], 9); s.strap(line, np.repeat([[k, .05, 0]], 9, 0), .030, .005, at=.7)
        c = np.array([k * .366, .850, .100]); w = s.weights(line[:1])[0]; u = np.linspace(-.12, np.pi + .12, 11); arch = c + np.stack([np.cos(u) * .062, np.sin(u) * .078, 0 * u], -1) + [0, -.028, 0]; s.strap(arch, np.stack([np.cos(u), np.sin(u), 0 * u], -1), .020, .006, STEEL, np.repeat(w[None], 11, 0), .3); s.strap([c + [-.064, -.036, 0], c + [0, -.038, 0], c + [.064, -.036, 0]], [[0, 1, 0]] * 3, .055, .008, STEEL, np.repeat(w[None], 3, 0), .2)
    s = s.then({'chest': 1., 'withers': 1., 'scapula': .7, 'humerus': .35, 'neck1': .5})      # breastplate, with a brass at the middle
    band = [b.inward([0, 1.235 - .065 * np.sin(a) ** 2, .30], [np.cos(a), 0, np.sin(a) * 1.]) for a in np.linspace(-.42, np.pi + .42, 33)]; s.strap([p + n * .008 for p, n in band], [n for _, n in band], .044, .006); p, n = band[16]; s.brass(lambda: (s.stud(p + n * .012, n, .034, .010, sides=14), s.ring(p + n * .015, np.cross(n, [0, 1, 0]), [0, 1, 0], .036, .004)))
    for i in (6, 26): p, n = band[i]; s.buckle(p + n * .010, n, band[i + 1][0] - band[i - 1][0], .044)
    for k in (1, -1):
        top, low = around(b, .20, k * .55)[0], band[4 if k > 0 else 28][0]; line = [b.on(p) for p in curve([low, (low + top) / 2 + [k * .05, 0, 0], top], 9)]; s.strap([p + n * .008 for p, n in line], [n for _, n in line], .026, .005)
    s = s.then(RUMP); hip = lambda y, a: b.inward([0, y, -.60], [np.sin(a), 0, np.cos(a)], 1.2)      # and the straps over the rump that keep it all from sliding forward
    breech = [hip(1.255 - .02 * np.cos(a * 2), a) for a in np.linspace(.62, 2 * np.pi - .62, 41)]; s.strap([p + n * .008 for p, n in breech], [n for _, n in breech], .040, .006)
    for k in (1, -1):
        for z0, z1 in ((-.40, -.50), (-.62, -.70)):
            line = [b.on(p) for p in curve([around(b, z0, 0)[0], around(b, (z0 + z1) / 2, k * .75, 1.2)[0], [k * .30, 1.255, z1]], 13)]; s.strap([p + n * .009 for p, n in line], [n for _, n in line], .024, .005); p, n = line[-1]; s.brass(lambda: s.ring(p + n * .014, np.cross(n, [0, 1, 0]), [0, 1, 0], .026, .0045)); p, n = line[7]; s.buckle(p + n * .010, n, line[8][0] - line[6][0], .024)
    dock = [b.on(p) for p in curve([around(b, z, 0)[0] for z in (-.33, -.50, -.66, -.80)], 12)]; s.strap([p + n * .010 for p, n in dock], [n for _, n in dock], .030, .005); p, n = dock[5]; s.brass(lambda: s.stud(p + n * .014, n, .024, .010, sides=12))
    return s.done()


FACE, at_head = sculpt.S, sculpt.head      # poll to muzzle


def halter(b, s, c, wide, steps=25, gap=.005, part=LEATHER, tip=FACE, start=0., stop=2 * np.pi, at=.1):
    x = np.array([1., 0, 0]); y = np.cross(tip, x); ring = [b.inward(c, np.sin(a) * x + np.cos(a) * y, .22) for a in np.linspace(start, stop, steps)]; P = np.array([p + n * gap for p, n in ring]); s.strap(P, [p - c for p in P], wide, .004, part, at=at, closed=stop - start > 6.2); return P


HEAD = {'head': 1., 'jaw': 0., 'neck3': 0.}
MOUTH = at_head(.050, .525, .118)
SIDE = at_head(.100, .115, .070)      # where browband, cheek and throat straps meet


def bridle(b):
    s = Piece(b, HEAD); halter(b, s, at_head(0, .43, .10), .026)
    other = SIDE * [-1, 1, 1]; behind = np.array([.062, 1.985, .905]); poll = curve([b.on(SIDE)[0], b.on(behind)[0], b.on([0, 2.05, .900])[0], b.on(behind * [-1, 1, 1])[0], b.on(other)[0]], 15); N_ = [b.on(p)[1] for p in poll]; s.strap([b.on(p)[0] + b.on(p)[1] * .006 for p in poll], N_, .024, .004, at=.2)
    halter(b, s, at_head(0, .115, .085), .024, 17, start=np.pi - 1.62, stop=np.pi + 1.62, at=.3)
    for k in (1, -1):
        bit = b.on(MOUTH * [k, 1, 1]); line = curve([b.on(SIDE * [k, 1, 1])[0], b.on(at_head(k * .100, .26, .115))[0], b.on(at_head(k * .07, .41, .115))[0], bit[0]], 12); q = [b.on(p) for p in line]; s.strap([p + n * .006 for p, n in q], [n for _, n in q], .020, .004, at=.4)
        o = bit[1]; side = unit(np.cross(o, [0, 1, 0])); s.ring(bit[0] + o * .012, side, np.cross(side, o), .030, .0045)
        for p in (line[0], line[8]): q, n = b.on(p); a = unit(np.cross(n, [0, 1, 0])); s.ring(q + n * .010, a, np.cross(a, n), .010, .004, sides=8)
        throat = [b.on(SIDE * [k, 1, 1])[0], b.on(at_head(k * .095, .13, .17))[0], b.on(at_head(k * .06, .175, .27))[0], b.on(at_head(k * .01, .185, .30))[0]]; q = [b.on(p) for p in curve(throat, 7)]; s.strap([p + n * .008 for p, n in q], [n for _, n in q], .016, .004, at=.5)
    return s.done()


HAND = np.array([.055, 1.855, .400])


def reins(b):
    s = Piece(b, HEAD)
    for k in (1, -1):
        a = b.on(MOUTH * [k, 1, 1]); a = a[0] + a[1] * .02 + [0, -.02, -.02]; line = curve([a, [k * .145, 1.545, 1.00], [k * .165, 1.660, .75], [k * .115, 1.775, .54], HAND * [k, 1, 1]], 22); f = np.linspace(0, 1, 22)
        W = np.zeros((22, N))
        for n, c in (('head', 0), ('neck3', .30), ('neck2', .52), ('neck1', .74), ('chest', 1.)): W[:, ID[n]] = np.exp(-((f - c) / .13) ** 2)
        W[0] = 0; W[0, ID['head']] = 1; W[-2:] = 0; W[-2:, ID['chest']] = 1; W /= W.sum(1, keepdims=True); s.strap(line, np.stack([np.full(22, k), 0 * f, 0 * f], -1), .018, .004, w=W, at=.6)
    return s.done()


def chamfron(b, lord=False):
    """Scales over the face, round grates over the eyes and a comb of spikes, as in the pictures."""
    s = Piece(b, HEAD); eyes = np.array([sculpt.EYE, sculpt.EYE * [-1, 1, 1]]); x = np.array([1., 0, 0]); y = np.cross(FACE, x); y = y if y[2] > 0 else -y; top, low = at_head(0, .045, .085), at_head(0, .455, .085)
    def face(u, v):
        c = top + (low - top) * v; a = (u - .5) * 2 * np.interp(v, [0, .35, .7, 1], [1.45, 1.75, 1.55, 1.25]); p, n = b.inward(c, np.sin(a) * x + np.cos(a) * y, .25); p2, n2 = p, unit(n * .4 + .6 * (np.sin(a) * x + np.cos(a) * y)); return p2 + n2 * (.014 + .006 * np.cos(a) ** 2), n2
    P = np.array([[face(u, v)[0] for u in np.linspace(0, 1, 17)] for v in np.linspace(0, 1, 14)]); s.plate(P, .005, SCALE if lord else LEATHER, .9, whole=lord)
    far = lambda p: min(np.linalg.norm(p - e) for e in eyes)
    if not lord: s.scales(face, 15, .034, .046, inside=lambda u, v: far(face(u, v + .03)[0]) > .056 and v < .97)
    rim = [face(u, 1.) for u in np.linspace(0, 1, 15)]; s.strap([p + n * .004 for p, n in rim], [n for _, n in rim], .020, .007, STEEL, at=.3)
    for k in (0, 1): rim = [face(k, v) for v in np.linspace(0, 1, 13)]; s.strap([p + n * .003 for p, n in rim], [n for _, n in rim], .016, .007, STEEL, at=.35)
    for e in eyes:
        o = unit(np.array([np.sign(e[0]) * .88, .14, .44])); a = unit(np.cross([0, 1., 0], o)); c = np.cross(o, a); at = e + o * .046
        for r, h, t in ((.050, -.012, .007), (.034, .008, .0035), (.017, .017, .003)): s.ring(at + o * h, a, c, r, t, sides=18)
        for q in np.arange(8) * np.pi / 4: d = np.cos(q) * a + np.sin(q) * c; s.strap([at + d * .050 - o * .012, at + d * .034 + o * .008, at + d * .016 + o * .017, at + d * .002 + o * .019], [o] * 4, .006, .004, STEEL)
    for i, v in enumerate(() if lord else np.linspace(.02, .30, 5)):      # the comb
        p, n = face(.5, v); tall = .085 - .010 * i; n = unit(n + [0, .5, 0]); base = .009; d = unit(low - top); q = [p + n * .012 + base * (np.cos(a) * x + np.sin(a) * d) for a in np.linspace(0, 2 * np.pi, 7)]; tip = p + n * tall + d * -.02; G = np.stack([np.array(q), np.array([(g * .45 + tip * .55) for g in q]), np.repeat(tip[None], 7, 0)], 0); G[1] = (p + n * .012) * .45 + tip * .55 + (np.array(q) - p - n * .012) * .55
        uv = np.broadcast_to(np.array([.1, .7]), (3, 7, 2)) + np.stack(np.meshgrid(np.linspace(0, .03, 7), np.linspace(0, .06, 3)), -1); C = np.repeat(((p + n * .012)[None] + np.linspace(0, 1, 3)[:, None] * (tip - p))[:, None], 7, 1); nn = np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)); s.grid(G, uv, flip=bool((nn[:2] * (G - C)[:2]).sum() < 0))
    return s.done()


NECK = {'neck1': 1., 'neck2': 1., 'neck3': 1., 'withers': 1., 'head': .3}


def crinet(b, lord=False):
    """Steel lames down the crest, each lapping the next."""
    s = Piece(b, NECK); count = 9; line = np.array([b.top(z) for z in np.linspace(.40, .885, count + 1)])
    for i in range(count):
        a, c = line[i], line[i + 1]; along = unit(c - a); up = unit(np.cross(along, [1., 0, 0])); up = up if up[1] > 0 else -up; reach = np.interp(i / count, [0, .5, 1], [1.95, 1.75, 1.45]); G = np.zeros((4, 15, 3))
        for r, f in enumerate((-.14, .25, .70, 1.10)):
            m = a + (c - a) * f - up * .13
            for j, q in enumerate(np.linspace(-1, 1, 15)):
                g = q * reach; p, n = b.inward(m, np.sin(g) * np.array([1., 0, 0]) + np.cos(g) * up, .4); G[r, j] = p + unit(p - m) * (.026 + .014 * (1 - f) - .006 * r / 3 + .012 * np.exp(-(q / .10) ** 2))
        W = np.repeat(s.weights(((a + c) / 2)[None]), 60, 0); s.plate(G, .004, SCALE if lord else STEEL, .9, W, whole=lord)
        e = G[0]; s.strap(e, e - (a - up * .13), .012, .006, STEEL, np.repeat(W[:1], 15, 0), .5)
        for q in (2, 7, 12): p = G[1, q]; o = unit(p - a + up * .13); t = unit(np.cross(o, along)); s.ring(p + o * .001, t, along, .005, .004, sides=6, tube=5, w=W[0])
    return s.done()


CHEST = {'withers': 1., 'chest': 1., 'neck1': .4, 'scapula': .75, 'humerus': .45}


def skirt(b, y0, y1, a0, a1, centre, flare, point=0.):
    def f(u, v):
        a = a0 + (a1 - a0) * u; drop = point * np.sin(np.pi * np.clip(u, 0, 1)) ** 3; y = y0 + (y1 - y0 - drop) * v; way = np.array([np.cos(a), 0, np.sin(a)]); p, n = b.inward([0, max(y, .98 if centre > 0 else 1.06), centre], way); best = p @ way
        for back in (.06, .12, .2):      # hang from the widest line above instead of tucking under
            if y + back < y0: best = max(best, (b.inward([0, max(y + back, .98), centre], way)[0] - [0, 0, centre]) @ way + centre * way[2])
        q = np.array([0, y, 0]) + way * best; q[2] += centre * (1 - way[2] ** 2); q[0] -= centre * way[2] * way[0]; o = unit(way + n * [.35, 0, .35]); return q + o * (.016 + flare * v ** 1.3), o
    return f


def panels(s, P, count, thick):
    """One broad sheet cut into upright plates with steel edges, each carrying the whole pattern."""
    k = np.linspace(0, P.shape[1] - 1, count + 1).round().astype(int)
    for a, c in zip(k[:-1], k[1:]): s.plate(P[:, a:c + 1], thick, SCALE, whole=True)
    for a in k[1:-1]: e = P[:, a]; n = np.array([s.b.on(p)[1] for p in e]); s.strap(e + n * .002, n, .014, .006, STEEL, at=.4)


def peytral(b, lord=False):
    s = Piece(b, CHEST); f = skirt(b, 1.40, 1.02, -.50, np.pi + .50, .30, .075, .10)
    P = np.array([[f(u, v)[0] for u in np.linspace(0, 1, 41)] for v in np.linspace(0, 1, 11)])
    if lord: panels(s, P, 6, .006)
    else: s.plate(P, .006, LEATHER, .55); s.scales(f, 9, .062, .072, inside=lambda u, v: .02 < u < .98)
    for v, wide in ((0., .034), (1., .040)): e = [f(u, v) for u in np.linspace(0, 1, 41)]; s.strap([p + n * .003 for p, n in e], [n for _, n in e], wide, .010, STEEL, at=.3)
    for u in (0, 1): e = [f(u, v) for v in np.linspace(0, 1, 9)]; s.strap([p + n * .003 for p, n in e], [n for _, n in e], .030, .010, STEEL, at=.4)
    return s.done()


def crupper(b, lord=False):
    """Three broad boiled-leather lames with steel edges over the hindquarters."""
    s = Piece(b, RUMP); Z = [-.335, -.50, -.65, -.80]
    for i in range(3):
        G = np.zeros((6, 31, 3))
        for r, f in enumerate(np.linspace(-.12 if i else 0, 1, 6)):
            z = Z[i] + (Z[i + 1] - Z[i]) * f; c = 1.30
            for j, q in enumerate(np.linspace(-1, 1, 31)):
                a = q * (1.98 - .10 * i * (1 - abs(q))); p, n = b.inward([0, c, max(z, -.82)], [np.sin(a), np.cos(a), -.75 * max(0, (-.74 - z)) / .12]); G[r, j] = p + unit(n + [0, 0, 0]) * (.018 + .008 * (2 - i) + .035 * max(0, abs(q) - .6))
        for _ in range(2): G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4
        if lord: panels(s, G, 6, .006)
        else: s.plate(G, .006, LEATHER, .6)
        for e, wide in ((G[-1], .024), (G[:, 0], .024), (G[:, -1], .024)): s.strap(e, e - [0, 1.25, float(np.mean(e[:, 2])) + .1], wide, .007, STEEL, at=.3)
        for q in range(3, 28, 4): p = G[3, q]; o = b.on(p)[1]; t = unit(np.cross(o, [0, 0, 1.])); s.ring(p + o * .001, t, np.cross(o, t), .009, .006, sides=8, tube=5)
    return s.done()


def interlace(H):
    """Our own knotwork: round links threaded by two crossing ribbons, cut through so that the cloth beneath shows. Returns cover and height."""
    y, x = (np.mgrid[0:H, 0:H].astype(np.float32) + .5) / H; q = 3; a, b = x * q, y * q; ribbon = lambda d, w: np.clip(1 - (np.abs(d) / w) ** 2, 0, 1) ** .5
    u, v = (a + b) % 1 - .5, (a - b) % 1 - .5; wave = .10 * np.sin(2 * np.pi * (a - b)), .10 * np.sin(2 * np.pi * (a + b)); d1, d2 = u + wave[0], v + wave[1]; over = np.where(((np.floor(a + b) + np.floor(a - b)) % 2) == 0, 1., .55)
    r = np.hypot((a % 1) - .5, (b % 1) - .5); h1, h2, h3 = ribbon(d1, .150) * over, ribbon(d2, .150) * (1.55 - over), ribbon(r - .33, .075) * (.55 + .45 * (np.sin(4 * np.arctan2((b % 1) - .5, (a % 1) - .5)) > 0)); boss = ribbon(r, .085) * 1.1
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)); frame = ribbon(edge - .022, .026) * 1.2; h = np.maximum.reduce([h1, h2, h3, boss, frame]); return np.clip(h / .22, 0, 1), h


SETS = {'Blacks': ((.150, .012, .010), (.018, .016, .017), False), 'Plate': ((.075, .0085, .007), (.085, .045, .020), 'mail'), 'Greens': ((.016, .062, .027), (.30, .20, .07), True)}      # cloth, its border, and whether the armor is pierced silver


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def paint(folder, name, size=2048):
    import cv2
    dye, border, pierced = SETS[name]
    Q = [cv2.IMWRITE_JPEG_QUALITY, 93]; r = np.random.default_rng(7); H = size // 2; Y, X = np.mgrid[0:H, 0:H].astype(np.float32) / H
    def fog(s, n=H): k = np.fft.fftfreq(n); a = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) * np.exp(-2 * (np.pi * s) ** 2 * (k[:, None] ** 2 + k[None] ** 2))).real.astype(np.float32); return (a - a.mean()) / a.std()
    big, mid, small, grit = fog(60), fog(14), fog(3), fog(.9)
    def lines(n, bright, long):
        a = np.zeros((H, H), np.float32)
        for _ in range(n): p = r.random(2) * H; q = r.uniform(0, np.pi); d = np.array([np.cos(q), np.sin(q)]) * r.uniform(.2, 1) * long; cv2.line(a, tuple(map(int, p)), tuple(map(int, p + d)), float(r.uniform(.3, 1) * bright), 1, cv2.LINE_AA)
        return a
    scr = lines(1500, 1, 90)
    def part(c, rough, metal, h): return np.clip(c, 0, 1), np.clip(rough, .08, 1), np.broadcast_to(np.float32(metal), (H, H)), h
    dent = cv2.GaussianBlur(np.maximum(mid, 0), (0, 0), 5); steel = part((np.array([.150, .152, .160]) * (1 + .16 * big + .10 * mid + .05 * small)[..., None] + scr[..., None] * .10) * (1 - .55 * np.clip(small * .5 + mid * .6 - 1.1, 0, 1))[..., None], .44 + .05 * big + .06 * mid + .04 * small - .08 * scr, .95, .16 * dent + .06 * small + .05 * grit - .25 * scr)
    # hide: tooled scrolls on the first part of the page, plain in the middle, a stitched strap at the end; and brass beside the steel
    cell = np.abs(small) ** .6; vine = fog(11); curl = np.abs(np.sin(vine * 3.2 + 1.6 * np.sin(X * 80) * np.sin(Y * 80))); tool = np.where(X < .59, smooth(.10, .34, curl), 1.); strip = X > .89; u = (X - .905) / .08; stitch = strip * np.exp(-((np.minimum(np.abs(u - .14), np.abs(u - .86))) / .035) ** 2) * (np.sin(Y * H * .42) > -.35); rim = strip * smooth(.10, .02, np.minimum(u, 1 - u)); worn = np.clip(.5 * big + .5 * mid - .5, 0, 1)
    leather = part(np.array([.052, .0245, .0125]) * ((1 + .25 * big + .20 * mid + .10 * grit) * (.42 + .58 * tool) * (1 - .45 * rim))[..., None] + np.array([.085, .046, .022]) * (worn * tool)[..., None] + np.array([.20, .15, .09]) * stitch[..., None] * .8, .50 + .07 * mid - .05 * cell + .12 * (1 - tool), 0, .30 * cell + .10 * grit + .3 * mid + 3.2 * tool + 1.2 * stitch - 1.5 * rim)
    strip = X > .895; steel = (np.where(strip[..., None], np.array([.42, .265, .085]) * np.clip(.75 + .22 * big + .20 * mid + .08 * small, .25, 1.3)[..., None], steel[0]), np.where(strip, .34 + .07 * mid, steel[1]), steel[2], np.where(strip, .3 * mid, steel[3]))
    n = fog(22); n = n + n[:, ::-1]; n = n + n[::-1]; n = n / n.std(); damask = smooth(.10, .28, np.abs(np.sin(n * 2.6))) * smooth(-.4, .3, np.sin(n * 1.3 + 1))      # a mirrored flowing figure for the cloth
    q = 9; d1, d2 = np.abs(((X + Y) * q) % 1 - .5), np.abs(((X - Y) * q) % 1 - .5); quilt = np.minimum(.5 - d1, .5 - d2) * 2; seam = np.exp(-(np.minimum(.5 - d1, .5 - d2) / .018) ** 2); weave = np.sin(X * H * np.pi / 2) * np.sin(Y * H * np.pi / 2)
    edge = np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y)); trim = (edge < .055); line = np.exp(-((edge - .068) / .004) ** 2) + np.exp(-((edge - .082) / .003) ** 2)
    c = np.array(dye) * (1 + .10 * big + .10 * mid + .08 * weave + .06 * grit)[..., None]; c = c * (1 - .45 * seam[..., None]) if pierced != 'mail' else c * (.50 + 1.15 * damask)[..., None] + np.array([.05, .028, .008]) * (damask * (np.sin(n * 5) > .55))[..., None]; c = np.where(trim[..., None], np.array(border) * (1 + .1 * mid + .08 * weave)[..., None], c); c = c * (1 - .6 * np.clip(line, 0, 1))[..., None]; cloth = part(c, .82 + .05 * mid, 0, np.where(trim, .5, (.8 * damask if pierced == 'mail' else 1.5 * np.sqrt(np.clip(quilt, 0, 1)))) + .08 * weave + .1 * mid)
    y, x = Y * 2 % 1, X * 2 % 1; ed = np.minimum(np.minimum(x, 1 - x) * 1.1, np.minimum(y, 1 - y)); wear = np.exp(-(np.maximum(ed - .04, 0) / .035) ** 2) * np.clip(.65 + .25 * mid, 0, 1); shade = .45 + .55 * np.clip((y - .0) * 1.5, 0, 1)
    scale = part((np.array([.070, .072, .080]) * (1 + .22 * big + .16 * mid + .06 * small)[..., None] * shade[..., None] + wear[..., None] * np.array([.17, .17, .17]) + scr[..., None] * .06), .40 + .07 * mid - .10 * wear, .95, .4 * dent + .06 * small - .1 * scr)
    if pierced == 'mail':      # rows of linked rings
        k = 15; yy, xx = Y * k, X * k; h = np.zeros((H, H), np.float32)
        for a, c, lean in ((0, 0, 1), (.5, .5, 1), (.5, 0, -1), (0, .5, -1)): dx, dy = (xx + a) % 1 - .5, (yy + c) % 1 - .5; d = np.hypot(dx, dy); h = np.maximum(h, np.clip(1 - ((d - .37) / .13) ** 2, 0, 1) ** .5 * (.75 + .5 * lean * dx))
        scale = part(np.array([.155, .150, .145]) * (np.clip(h, 0, 1) ** 1.9 * (1 + .2 * big + .12 * mid))[..., None] + .004, .42 + .05 * mid, .9 * (h > .1), 5 * h); steel = (np.where(X[..., None] > .895, steel[0], np.clip(steel[0] * 1.7, 0, 1)), *steel[1:])
    elif pierced:      # silver knotwork over the green
        cover, hi = interlace(H); k = cover[..., None]; gild = np.clip(hi - 1.05, 0, .1)[..., None] * 10; silver = np.array([.50, .49, .46]) * (1 - gild) + np.array([.60, .40, .14]) * gild; grime = np.clip(.35 + .75 * hi, .3, 1)[..., None]
        scale = part(silver * grime * (1 + .10 * big + .06 * mid)[..., None] * k + np.array(dye) * .55 * (1 + .1 * weave)[..., None] * (1 - k), .30 * cover + .85 * (1 - cover) + .05 * mid, cover * .96, 9 * hi + .1 * mid); steel = (np.where(X[..., None] > .895, steel[0], np.clip(steel[0] * 2.3, 0, 1)), *steel[1:])
    top, low = [np.concatenate([steel[i], leather[i]], 1) for i in range(4)], [np.concatenate([cloth[i], scale[i]], 1) for i in range(4)]; col, rough, metal, h = [np.concatenate([a, b], 0) for a, b in zip(top, low)]
    lin = np.where(col < .0031308, col * 12.92, 1.055 * np.maximum(col, 1e-6) ** (1 / 2.4) - .055); cv2.imwrite(f'{folder}/T_Horse{name}_BaseColor.jpg', (lin * 255).round().astype(np.uint8)[..., ::-1], Q)
    h = h.astype(np.float32); gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(h, cv2.CV_32F, 0, 1) / 8; n = np.stack([-gx * 1.6, -gy * 1.6, np.ones_like(h)], -1); n = unit(n); cv2.imwrite(f'{folder}/T_Horse{name}_Normal.jpg', ((n + 1) * 127.5).round().astype(np.uint8)[..., ::-1], Q); cv2.imwrite(f'{folder}/T_Horse{name}_ORM.jpg', np.stack([metal * 255, rough * 255, np.full_like(h, 255)], -1).astype(np.uint8), Q)


OUTFITS = {'harness': ((saddle, False), (bridle, False), (reins, False)), 'scales': ((chamfron, False), (crinet, False), (peytral, False), (crupper, False)), 'silver': ((chamfron, True), (crinet, True), (peytral, True), (crupper, True)), 'plate': None}


def thin(o, ratio):
    """The same tack with fewer triangles, for horses further off."""
    from scipy.spatial import cKDTree
    m = bpy.data.meshes.new('t'); m.from_pydata(o['v'].tolist(), [], o['t'].tolist()); q = m.uv_layers.new(); q.data.foreach_set('uv', o['uv'][o['t'].ravel()].astype(np.float32).ravel()); x = bpy.data.objects.new('t', m); bpy.context.scene.collection.objects.link(x)
    x.modifiers.new('d', 'DECIMATE').ratio = ratio; m = x.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); m.calc_loop_triangles(); v = np.array([p.co for p in m.vertices]); loops = np.array([t.loops for t in m.loop_triangles]); vi = np.array([l.vertex_index for l in m.loops]); uv = np.array([p.uv for p in m.uv_layers[0].data])
    key = np.c_[vi, np.round(uv * 8192)]; _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); vi, t = vi[first], inv.ravel()[loops]; p = v[vi]; near = cKDTree(o['v']).query(p)[1]
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); n = np.zeros_like(p); [np.add.at(n, t[:, k], f) for k in range(3)]; return dict(v=p, n=unit(n + 1e-12), uv=uv[first], t=t.astype(np.uint32), w=o['w'][near])


if __name__ == '__main__':
    d = dict(np.load(sys.argv[1])); b = Body(d); bpy.ops.wm.read_factory_settings(use_empty=True)
    from plate import war_mail
    for name, pieces in OUTFITS.items():
        parts = [make(b, True) if lord else make(b) for make, lord in pieces] if pieces else [war_mail(b)]; at = np.cumsum([0] + [len(p['v']) for p in parts]); full = {k: np.concatenate([p[k] + (at[i] if k == 't' else 0) for i, p in enumerate(parts)]) for k in 'v n uv t w'.split()}; full['t'] = full['t'].astype(np.uint32)
        for lod, o in enumerate((full, thin(full, .30), thin(full, .08))):
            for a, v in o.items(): d[f'{name}{lod}_{a}'] = v
            print(name, lod, len(o['v']), 'vertices', len(o['t']), 'triangles')
    np.savez_compressed(sys.argv[1], **d); [paint(sys.argv[2], k) for k in SETS]
