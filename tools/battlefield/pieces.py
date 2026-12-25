"""Builds what stands on the strand: ruins laid stone by stone, wrecks, engines, stakes, wagons, rocks, wreckage and grass.

  python pieces.py <out dir> [name ...]          needs numpy

Metres, y up, standing on the origin. Written as .sprop files, which StrandPieces.cpp turns into Nanite meshes in the editor.
Every stone and timber is real geometry; the tiling surfaces from surfaces.py lie on top, and vertex colour carries each one's tone.
"""
import os, sys, struct, zlib
import numpy as np

STONE, WOOD, IRON, CLOTH, GRASS, PLASTER, THATCH, GLOW, LEAF = range(9); SLOTS = ['Stone', 'Wood', 'Iron', 'Cloth', 'Grass', 'Plaster', 'Thatch', 'Glow', 'Leaf']; TILE = [4.0, 2.0, 1.0, 1.0, 1.0, 2.5, 2.0, 1.0, 1.0]
BACK = ((2, -1),)      # the hidden side of a facing stone
A = lambda *v: np.array(v, float)
sat = lambda x: np.clip(x, 0, 1)
def step(a, b, x): t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

def noise3(p, seed=0):
    i = np.floor(p).astype(np.int64); f = p - i; f = f * f * (3 - 2 * f); out = 0
    for c in range(8):
        o = A(c & 1, c >> 1 & 1, c >> 2 & 1).astype(np.int64); q = (i + o).astype(np.uint32); h = q[..., 0] * np.uint32(374761393) ^ q[..., 1] * np.uint32(668265263) ^ q[..., 2] * np.uint32(2147483647) ^ np.uint32(seed * 7919 + 13); h = (h ^ h >> 15) * np.uint32(0x2C1B3C6D); h = (h ^ h >> 12) * np.uint32(0x297A2D39); h ^= h >> 15
        out = out + h / 2 ** 32 * np.prod(np.where(o, f, 1 - f), -1)
    return out * 2 - 1
def fbm3(p, n=4, seed=0): return sum(noise3(p * 2.03 ** k + k * 5.3, seed + k) * .5 ** k for k in range(n)) / (2 - .5 ** (n - 1))
def turn(ax, a): ax = unit(A(*ax)); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K
def heading(a): return turn((0, 1, 0), a)

def normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); _, w = np.unique(np.round(P * 4000).astype(np.int64), axis=0, return_inverse=True); w = w.ravel(); s = np.zeros((w.max() + 1, 3))
    for k in range(3): np.add.at(s, w[F[:, k]], n)
    return unit(s[w])

class Piece:
    def __init__(s, seed=1): s.r = np.random.default_rng(seed); s.parts = []; s.n = 0
    def add(s, P, UV, F, slot, tone, N=None, R=None, at=None):
        N = normals(P, F) if N is None else N
        if R is not None: P, N = P @ R.T, N @ R.T
        if at is not None: P = P + at
        tone = np.broadcast_to(tone, (len(P), 3)) if np.ndim(tone) else np.full((len(P), 3), tone); s.parts.append((P, N, UV / TILE[slot], tone, F, slot)); s.n += len(F); return s
    def join(s, o, R=np.eye(3), at=(0, 0, 0)):
        for P, N, UV, C, F, k in o.parts: s.parts.append((P @ R.T + A(*at), N @ R.T, UV, C, F, k)); s.n += len(F)
        return s
    def block(s, at, half, R=np.eye(3), wear=.02, fine=5, tone=None, slot=STONE, skip=(), sag=0.):
        """One dressed stone: rounded edges, a worn face and the odd knocked-off corner."""
        half = A(*half); e = min(.035 + wear, half.min() * .6); t = {4: A(-1, -.84, .84, 1), 5: A(-1, -.86, 0, .86, 1), 7: A(-1, -.9, -.45, 0, .45, .9, 1), 11: np.r_[-1, -.93, np.linspace(-.75, .75, 7), .93, 1]}[fine]; m = len(t); g = np.stack(np.meshgrid(t, t, indexing='ij'), -1).reshape(-1, 2); i = (np.arange(m - 1)[:, None] * m + np.arange(m - 1)).ravel(); q = np.r_[np.c_[i, i + m, i + 1], np.c_[i + 1, i + m, i + m + 1]]; Ps, Us, Fs = [], [], []; off = s.r.random(2) * 4; o = 0
        for ax in range(3):
            for sg in (-1, 1):
                if (ax, sg) in skip: continue
                p = np.empty((m * m, 3)); a, b = (ax + 1) % 3, (ax + 2) % 3; p[:, ax] = sg; p[:, a], p[:, b] = g[:, 0], g[:, 1]; p *= half; u, v = (2, 1) if ax == 0 else (0, 2) if ax == 1 else (0, 1); Us.append(p[:, [u, v]] + off); Ps.append(p); Fs.append((q if sg > 0 else q[:, ::-1]) + o); o += m * m
        P = np.concatenate(Ps); inner = np.clip(P, -(half - e), half - e); d = P - inner; P = inner + unit(d) * e * (np.abs(d).max(1) > 1e-9)[:, None]; w = s.r.random(3) * 99; nz = fbm3(P * 3.1 + w, 3); P = P * (1 + 0) + unit(d) * (nz * wear * 1.4)[:, None]
        if s.r.random() < .16 + wear * 3: c = s.r.choice([-1, 1], 3) * half; k = np.linalg.norm((P - c) / (half * s.r.uniform(.5, .9)), axis=1); P += (-c * .32) * step(1, .25, k)[:, None]
        P[:, 1] += sag * noise3(P * .6 + w); tone = s.r.uniform(.72, 1.18) * A(1, s.r.uniform(.96, 1.01), s.r.uniform(.88, 1.0)) if tone is None else tone; return s.add(P, np.concatenate(Us), np.concatenate(Fs), slot, tone * (1 - .25 * sat(-nz))[:, None], R=R, at=A(*at))
    def bar(s, path, w, h, slot=WOOD, up=(0, 1, 0), rough=.012, tone=None, sides=10, seg=.22, jag=(0, 0), taper=(1, 1), square=5.):
        """A timber along a path: w wide, h deep. jag leaves an end splintered."""
        path = np.array(path, float); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; n = max(3, int(L[-1] / seg) + 1); z = np.linspace(0, L[-1], n); c = np.stack([np.interp(z, L, path[:, k]) for k in range(3)], 1)
        if len(path) > 2:
            for _ in range(3): c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
        T = unit(np.gradient(c, axis=0)); S = unit(np.cross(np.broadcast_to(A(*up), T.shape), T) + 1e-6); U = np.cross(T, S); a = np.linspace(0, 2 * np.pi, sides + 1); ca, sa = np.cos(a), np.sin(a); k = (np.abs(ca) ** square + np.abs(sa) ** square) ** (-1 / square); x, y = ca * k * w / 2, sa * k * h / 2; tp = np.interp(z, [0, L[-1]], taper)[:, None]; W = s.r.random(3) * 50; off = s.r.random(2) * 2
        P = c[:, None] + S[:, None] * (x * tp)[..., None] + U[:, None] * (y * tp)[..., None]; O = S[:, None] * x[None, :, None] + U[:, None] * y[None, :, None]; q = np.concatenate([np.broadcast_to(z[:, None, None] * .7, P.shape[:2] + (1,)), np.broadcast_to((np.c_[ca, sa] * 1.7)[None], P.shape[:2] + (2,))], 2) + W; P = P + unit(O) * (fbm3(q, 3) * rough)[..., None]
        for e, j in ((0, jag[0]), (-1, jag[1])):
            if j: J = j * (np.abs(noise3(np.c_[ca * 3, sa * 3, np.full(len(a), W[0] + e)])) * 1.6 + .15 * s.r.random(len(a))); J[-1] = J[0]; P[e] += T[e] * (J * (1 if e else -1))[:, None]; P[e] = c[e] + T[e] * ((P[e] - c[e]) @ T[e])[:, None] + (P[e] - c[e] - T[e] * ((P[e] - c[e]) @ T[e])[:, None]) * .72
        m = len(a); peri = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]; UV = np.stack([np.broadcast_to(z[:, None], (n, m)), np.broadcast_to(peri[None], (n, m))], 2) + off; i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); F = np.r_[np.c_[i, i + m, i + 1], np.c_[i + 1, i + m, i + m + 1]][:, ::-1]; tone = s.r.uniform(.65, 1.2) if tone is None else tone; s.add(P.reshape(-1, 3), UV.reshape(-1, 2), F, slot, tone)
        for e, f in ((0, 1), (-1, 0)): R_ = P[e]; mid = R_[:-1].mean(0) - T[e] * (jag[e] * .55 if jag[e] else 0) * (1 if e else -1); V = np.r_[R_, [mid]]; j = np.arange(m - 1); G = np.c_[j, j + 1, np.full(m - 1, m)]; s.add(V, np.r_[np.c_[x, y], [[0, 0]]] + off, G if f else G[:, ::-1], slot, np.multiply(tone, .8))
        return s
    def lathe(s, prof, slot, tone=1., n=32, at=(0, 0, 0), R=np.eye(3), dent=0., span=2 * np.pi):
        prof = np.array(prof, float); a = np.linspace(0, span, n + 1); P = np.stack([prof[:, None, 0] * np.cos(a), np.broadcast_to(prof[:, None, 1], (len(prof), n + 1)), prof[:, None, 0] * np.sin(a)], 2)
        if dent: P = P * (1 + dent * fbm3(P * 3 + 7, 3)[..., None])
        m = n + 1; i = (np.arange(len(prof) - 1)[:, None] * m + np.arange(n)).ravel(); F = np.r_[np.c_[i, i + m, i + 1], np.c_[i + 1, i + m, i + m + 1]]; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]; UV = np.stack([np.broadcast_to(a * prof[:, 0].max(), P.shape[:2]), np.broadcast_to(l[:, None], P.shape[:2])], 2); return s.add(P.reshape(-1, 3), UV.reshape(-1, 2), F, slot, tone, R=R, at=A(*at))
    def save(s, out, name):
        order = sorted(range(len(s.parts)), key=lambda k: s.parts[k][5]); o = 0; P, N, U, C, F, S = [], [], [], [], [], []
        for k in order: p, n, u, c, f, slot = s.parts[k]; P.append(p); N.append(n); U.append(u); C.append(c); F.append(f + o); S.append(np.full(len(f), slot)); o += len(p)
        P, N, U, C, F, S = map(np.concatenate, (P, N, U, C, F, S)); lo, hi = P.min(0), P.max(0); q = np.round((P - lo) / np.maximum(hi - lo, 1e-6) * 65535).astype('<u2'); keep = np.array([(q[F[:, a]] != q[F[:, b]]).any(1) for a, b in ((0, 1), (1, 2), (0, 2))]).all(0); F, S = F[keep], S[keep]; used = [k for k in range(len(SLOTS)) if (S == k).any()]
        # each column stored as differences, which pack far smaller
        d = lambda a: np.diff(a, axis=0, prepend=a[:1] * 0).T; body = d(q).astype('<u2').tobytes() + np.round(N * 127).astype('i1').T.tobytes() + d(np.round((U - np.floor(U.min(0))) * 2048).astype('<i4')).astype('<i4').tobytes() + np.round(sat(C / 2) * 255).astype('u1').T.tobytes() + d(F.astype('<i4')).astype('<i4').tobytes() + b''.join(struct.pack('<2I', k, int((S == k).sum())) for k in used)
        z = zlib.compress(body, 9); open(os.path.join(out, name + '.sprop'), 'wb').write(b'SPRP' + struct.pack('<5I6f', len(P), len(F), len(used), len(body), len(z), *lo, *hi) + z); print(f'{name}: {len(F):,} triangles, {(hi - lo).round(1)} m, {len(z) / 1e6:.1f} MB', flush=True)
        return P, N, U, C, F, S

# ---------------------------------------------------------------- masonry
def core(s, at, half, R=np.eye(3)): s.block(at, half, R, wear=.03, fine=11, tone=A(.42, .39, .34))
SLIT = .2
def gape(y, sill, w, t):
    """Half the width to leave open at height y: straight sides, then, unless it is a slit, a round head with its ring of wedge stones."""
    if not sill < y: return 0.
    if w <= SLIT: return w if y < sill + t else 0.
    up = y - (sill + t - w); return w + .02 if up < 0 else np.sqrt(max(0., (w + .4) ** 2 - up * up))
def leaf(s, a, b, y0, y1, thick, out, top=None, holes=(), rows=None, size=(.5, 1.05), wear=.022, fine=5, hang=.12, skip=()):
    """A face of coursed stone from a to b (x, z), its outside towards `out`. top(u, y) is above 0 where the wall still stands; holes are (u, sill, half width, height) with round heads."""
    r = s.r; a, b, out = A(*a), A(*b), A(*out); L = np.linalg.norm(b - a); d = (b - a) / L; R = np.array([[d[0], 0, out[0]], [0, 1, 0], [d[1], 0, out[1]]]); R = R if np.linalg.det(R) > 0 else np.array([[-d[0], 0, out[0]], [0, 1, 0], [-d[1], 0, out[1]]]); y = y0
    while y < y1 - .05:
        h = min(r.uniform(.3, .46), y1 - y); h = y1 - y if y1 - y - h < .18 else h; u = -r.uniform(0, .5)
        while u < L:
            l = r.uniform(*size); u0, u1 = max(u, 0), min(u + l, L); u += l
            if u1 - u0 < .12: continue
            yc = y + h / 2; bits = [(u0, u1)]
            for k, q, w, t in holes:      # an opening is cut through the stones beside it, not left out with them
                v = gape(yc, q, w, t)
                if v > 0: bits = [(m, n) for a0, a1 in bits for m, n in ((a0, min(a1, k - v)), (max(a0, k + v), a1)) if n - m > .1]
            for u0, u1 in bits:
                c = (u0 + u1) / 2
                stand = 1. if top is None else top(c, yc)
                if stand < 0 or stand < .5 and r.random() < .4: continue
                loose = max(0, .4 - stand) * .25; j = r.normal(0, .009, 3) + r.normal(0, 1, 3) * loose * .12; p = a + d * c; Q = R @ turn(r.normal(size=3), r.normal(0, .008) + r.normal(0, .25) * loose); s.block((p[0] + out[0] * (j[2] - thick / 2), yc + j[1], p[1] + out[1] * (j[2] - thick / 2)), ((u1 - u0) / 2 - .008, h / 2 - .007, thick / 2 * r.uniform(.94, 1.06)), Q, wear, fine, skip=skip)
        y += h
    for k, q, w, t in holes:      # the ring of wedge stones round each head
        if w <= SLIT: continue
        n = max(7, int(np.pi * w / .3) | 1)
        for i in range(n):
            g = np.pi * (i + .5) / n; yc = q + t - w + np.sin(g) * (w + .2); c = k - np.cos(g) * (w + .2)
            if top is not None and top(c, yc) < 0: continue
            p = a + d * c; s.block((p[0] - out[0] * (thick / 2 - .03), yc, p[1] - out[1] * (thick / 2 - .03)), (np.pi * (w + .2) / n / 2 - .01, .22, thick / 2 + .02), R @ turn((0, 0, 1), (np.pi / 2 - g) * (1 if R[0, 0] * d[0] + R[2, 0] * d[1] > 0 else -1)), .02, 5)
def spill(s, count, reach, small, big, squash=.55, slot=STONE, inner=0.):
    """Fallen stone, heaped towards the middle."""
    r = s.r
    for _ in range(count): d, a = inner + (reach - inner) * r.random() ** .8, r.random() * 6.28; q = small + (big - small) * r.random() ** 2.4; s.block((np.cos(a) * d, q * .2 + (1 - d / reach) ** 1.5 * reach * .22 * r.random(), np.sin(a) * d), q * r.uniform(.5, 1, 3) * A(1, squash + .2, .8), turn(r.normal(size=3), r.uniform(0, 3) * (.3 + .7 * r.random())), .035, 5)

def tower():
    s = Piece(3); W, T = 4.5, .5; H = 17.5; r = s.r; side = [((-W, -W), (W, -W), (0, -1)), ((W, -W), (W, W), (1, 0)), ((W, W), (-W, W), (0, 1)), ((-W, W), (-W, -W), (-1, 0))]
    def standing(a, b):
        a, b = A(*a), A(*b); d = unit(b - a)
        def f(u, y): p = a + d * u; lim = 10.2 + 5.8 * step(-3.5, 4.2, -p[0] * .75 - p[1] * .6) + 1.5 * noise3(A(p[0] * .8, 3.3, p[1] * .8)) + 1.1 * noise3(A(p[0] * 2, 9.3, p[1] * 2)); return min(lim, H) - y
        return f
    for k, (a, b, out) in enumerate(side):
        top = standing(a, b); L = 2 * W; holes = [(W, 11.6, .78, 3.3)] + ([(W, .0, 1.05, 3.3)] if k == 0 else [(W, 5.6, .3, 1.7)]); leaf(s, a, b, 0, H, T, out, top, holes); i = lambda p: tuple(A(*p) * ((W - 1.35) / W)); q = (W - 1.35) / W; ia, ib = i(a), i(b); leaf(s, ia, ib, 0, H, .38, (-out[0], -out[1]), (lambda t: lambda u, y: t(u / q, y) - .3)(top), [(u * q, y, w * 1.05, h) for u, y, w, h in holes], wear=.03)
        # rubble between the two faces, seen where the wall is broken
        d = unit(A(*b) - A(*a)); o = A(*out)
        for u in np.arange(.35, L, .42):
            y = 0; lim = top(u, 0)
            for y in np.arange(max(0, lim - 2.6), lim - .1, .3):
                if not any(abs(u - k2) < w + .15 and s0 < y < s0 + t for k2, s0, w, t in holes): p = A(*a) + d * u - o * .82 + r.normal(0, .06, 2); s.block((p[0], y, p[1]), r.uniform(.14, .27, 3), turn(r.normal(size=3), 3 * r.random()), .035, 5, tone=r.uniform(.5, .85))
        for c in (.02, .985): p = A(*a) + d * L * c; [s.block((p[0] + o[0] * .22, y, p[1] + o[1] * .22), (.42, .3, .36) if (k % 2 == 0) else (.36, .3, .42), wear=.03) for y in np.arange(.3, 5.4, .62)]      # buttresses at the foot
        leaf(s, a, b, 5.0, 5.28, T + .22, out, top, size=(.8, 1.3)); leaf(s, a, b, 10.7, 10.98, T + .22, out, top, size=(.8, 1.3))
    for x in (-2.4, -.8, .8, 2.4): s.bar([(x, 5.3, -W + .8), (x + r.normal(0, .1), 5.3 - r.uniform(0, .5), r.uniform(-1.4, 2.8))], .24, .28, jag=(0, .5), tone=r.uniform(.4, .6))
    s.bar([(-3.4, 14.2, -1.9), (1.6, 13.7, -2.1)], .34, .38, jag=(0, .6), tone=.55); bell = [(.02, 1.32), (.2, 1.3), (.36, 1.22), (.43, 1.05), (.47, .75), (.54, .42), (.68, .16), (.82, .02), (.8, 0), (.74, .02), (.6, .2), (.46, .45), (.4, .8), (.3, 1.1), (.02, 1.16)]; s.lathe(bell, IRON, A(.62, .72, .52), 48, (5.7, .1, -3.2), turn((1, .2, 1), 1.25), .025)
    f = Piece(8); spill(f, 330, 5.6, .12, .55); s.join(f, at=(3.6, 0, 3.4)); f = Piece(9); spill(f, 190, 3.6, .1, .5); s.join(f, at=(-.2, 0, .3)); return s
def wall():
    s = Piece(6); top = lambda u, y: 1.1 + 2.2 * step(9.5, 2, u) + 1. * noise3(A(u * .9, 2.2, 5.)) - y; leaf(s, (-5.5, .55), (5.5, .55), 0, 4, .45, (0, 1), top, [(3.2, .9, .35, 1.4)]); leaf(s, (-5.5, -.55), (5.5, -.55), 0, 4, .45, (0, -1), top, [(3.2, .9, .35, 1.4)])
    for u in np.arange(.2, 11, .34): [s.block((u - 5.5, y, s.r.normal(0, .06)), s.r.uniform(.13, .25, 3), turn(s.r.normal(size=3), 2), .035, 5, tone=.7) for y in np.arange(max(.1, top(u, 0) - .9), max(.2, top(u, 0) - .05), .28) if not 2.7 < u < 3.7]
    f = Piece(12); spill(f, 120, 3.2, .1, .42); return s.join(f, at=(3.6, 0, .9))
def pier(broken=False):
    s = Piece(15 + broken); r = s.r; X, Z = 3.9, 2.0; lim = lambda x, z: (8.3 + 1.6 * noise3(A(x * .5, 1., z * .5)) + .5 * x) if broken else 99; top = lambda a, d: (lambda u, y: lim(*(A(*a) + A(*d) * u)) - y)
    for a, b, o in (((-X, -Z), (X, -Z), (0, -1)), ((X, Z), (-X, Z), (0, 1)), ((X, -Z), (X, Z), (1, 0)), ((-X, Z), (-X, -Z), (-1, 0))): d = unit(A(*b) - A(*a)); leaf(s, a, b, 1.2, 10.75, .5, o, top(a, d), size=(.6, 1.3), wear=.03); g = 1.16; leaf(s, A(*a) * g, A(*b) * g, -.9, 1.3, .7, o, size=(.8, 1.5), wear=.045)
    for sg in (-1, 1):      # cutwaters, turned to the tide
        tip = (sg * (X + 1.35), 0); leaf(s, (sg * X, -Z + .15), tip, .9, 6.3, .5, unit(A(sg * 1.85, -1.35)), size=(.5, 1.), wear=.04); leaf(s, tip, (sg * X, Z - .15), .9, 6.3, .5, unit(A(sg * 1.85, 1.35)), size=(.5, 1.), wear=.04)
        for i in range(5): f = i / 5; s.block((sg * (X + .55 - f * .5), 6.4 + i * .27, 0), (.75 * (1 - f) + .2, .16, 1.45 * (1 - f) + .2), wear=.05)
    core(s, (0, 4.1, 0), (X - .42, 4.2 if broken else 5.4, Z - .42)); core(s, (0, .2, 0), (X + .1, 1.0, Z + .1))
    if broken: f = Piece(4); spill(f, 90, 2.6, .12, .45); s.join(f, at=(.2, 7.7, 0)); f = Piece(5); spill(f, 160, 4.2, .15, .7, inner=1.5); s.join(f, at=(0, 0, 2.2))
    else: core(s, (0, 9.6, 0), (X - .4, 1.15, Z + .2)); deck(s, -Z - .3, Z + .3)
    return s
def deck(s, z0, z1, top=lambda x, z: 1.):
    r = s.r; z = z0
    while z < z1:
        d = min(r.uniform(.55, .85), z1 - z); x = -3.55
        while x < 3.5: w = r.uniform(.6, 1.1); w = min(w, 3.55 - x); c = (x + w / 2, z + d / 2); w > .1 and top(*c) > 0 and s.block((c[0], 10.86 + r.normal(0, .012), c[1]), (w / 2 - .008, .16, d / 2 - .008), turn(r.normal(size=3), r.normal(0, .01)), .025); x += w
        for sg in (-1, 1):
            if top(sg * 3.6, z + d / 2) > .25: s.block((sg * 3.62, 10.8, z + d / 2), (.42, .17, d / 2 - .006), wear=.03); r.random() < .8 and [s.block((sg * 3.68, 11.17 + .36 * k, z + d / 2), (.2, .175, d / 2 - .006), wear=.035) for k in range(2 if r.random() < .75 else 1)]
        z += d
def span(broken=False):
    """An arch between two piers, 2 m in from each bay line. Broken: a third of it still hangs from the pier behind."""
    s = Piece(25 + broken); r = s.r; L = 10.0; rise = 6.7; y0 = 3.6; arch = lambda z: y0 + rise * np.sqrt(np.maximum(0, 1 - (z / L) ** 2)); edge = lambda x: -4.6 + 1.5 * noise3(A(x * .7, 4.4, 1.)); top = lambda x, z: (edge(x) - z) if broken else 1.
    n = 33
    for i in range(n):      # the vault: rings of wedge stones, across the whole width
        g = np.pi * (i + .5) / n; z, y = -np.cos(g) * L, y0 + np.sin(g) * rise; nz, ny = -np.cos(g) / L, np.sin(g) / rise; l = np.hypot(nz, ny); nz, ny = nz / l, ny / l; wide = np.pi * np.hypot(np.sin(g) * L, np.cos(g) * rise) / n / 2; x = -3.75
        while x < 3.74:
            w = min(r.uniform(.7, 1.3), 3.75 - x); face = x < -3.7 or x + w > 3.7
            if w > .15 and top(x + w / 2, z) > 0: t = .36 if face else .3; s.block((x + w / 2, y + ny * t + r.normal(0, .01), z + nz * t), (w / 2 - .006, t, wide - .007), turn((1, 0, 0), np.arctan2(nz, ny)), .028)
            x += w
    for sg in (-1, 1):      # the walls above it
        y = y0
        while y < 10.6:
            h = min(r.uniform(.32, .46), 10.65 - y); z = -L
            while z < L:
                l = r.uniform(.55, 1.15); c = z + l / 2; z += l
                if y + h * .3 > arch(c) + .62 and y + h * .3 > arch(abs(c) - l * .3) + .62 and top(sg * 3.5, c) > 0: s.block((sg * 3.42 + r.normal(0, .008), y + h / 2, c), (.24, h / 2 - .007, l / 2 - .007), wear=.026)
            y += h
    zs = np.linspace(-L, L if not broken else -5.2, 26 if not broken else 7)
    for a, b in zip(zs[:-1], zs[1:]): c = (a + b) / 2; lo = max(arch(a), arch(b)) + .5; lo < 10.6 and s.block((0, (lo + 10.7) / 2, c), (3.2, (10.7 - lo) / 2, (b - a) / 2 + .03), wear=.05, fine=11 if broken else 5, tone=A(.42, .39, .34))
    deck(s, -L + .3, L - .3, top); return s
def rubble(seed): s = Piece(seed); spill(s, 230, 4.4, .12, .95); r = s.r; [s.block((r.uniform(-2.5, 2.5), r.uniform(.3, .8), r.uniform(-2.5, 2.5)), (r.uniform(.8, 1.4), .5, r.uniform(.6, 1.)), turn(r.normal(size=3), r.uniform(.2, 1.1)), .06, 11) for _ in range(4)]; return s

# ---------------------------------------------------------------- timber
def wreck(seed, L, B, H, planked):
    """A clinker hull settled into the sand and leaning, its low side open."""
    s = Piece(seed); r = s.r; half = lambda t: B / 2 * np.maximum(0, 1 - np.abs(t) ** 2.6) ** .75; sheer = lambda t: H * (1 + .75 * np.abs(t) ** 3); o = Piece(seed + 1); pt = lambda t, k, sg: (sg * half(t) * np.sin(k * 1.5) ** .75, sheer(t) * (1 - np.cos(k * 1.42)) / .85 + .55 * abs(t) ** 6 * H, t * L / 2)
    o.bar([(0, -.05 + H * 1.0 * abs(t) ** 7, t * L / 2) for t in np.linspace(-1, 1, 21)], .3, .42, tone=.6); [o.bar([(0, H * .5, sg * L * .485), (0, H * 1.3, sg * L * .515), (0, H * 2.25, sg * L * .55)], .26, .36, jag=(0, .4), tone=.7) for sg in (-1, 1)]
    for i, t in enumerate(np.linspace(-.9, .9, int(L / .62))):
        for sg in (-1, 1):
            k1 = r.uniform(.72, 1.12) if sg > 0 else r.uniform(.35, .95); o.bar([pt(t, k, sg) for k in np.linspace(.03, k1, 9)], .15, .19, up=(0, 0, 1), jag=(0, .28), tone=r.uniform(.6, 1.05), seg=.16)
    if planked:
        for sg in (1, -1):
            for q, k in enumerate(np.arange(.12, 1.02 if sg > 0 else .5, .083)):
                t = -.985
                while t < .98:
                    l = r.uniform(.2, .5); t2 = min(.985, t + l)
                    if r.random() < (.88 - .5 * (k > .8) - .25 * (sg < 0)) and t2 - t > .08: P = np.array([pt(x, k, sg) for x in np.linspace(t, t2, 9)]); C = np.array([pt(x, k + .05, sg) for x in np.linspace(t, t2, 9)]) - P; n = unit(np.cross(C[4], P[5] - P[4])) * sg; n = n if n[0] * sg > 0 else -n; o.bar(P + n * .12, .045, .27 * H / 1.5, up=unit(C[4]), jag=(.25 * (r.random() < .6), .3 * (r.random() < .6)), rough=.007, seg=.2)
                    t = t2 + .003
        for t in (-.45, .05, .4): w = half(t); o.bar([(-w * .9, H * .82, t * L / 2), (w * .9, H * .82, t * L / 2)], .2, .22, jag=(.3, 0), tone=.7)
        o.bar([(0, .1, .8), (.35, 2.6, 1.0), (.9, 5.8, 1.4)], .4, .4, square=2, sides=14, jag=(0, .8), taper=(1, .8), tone=.75); o.bar([(3.4, .1, -3.), (4.2, .25, 1.4), (4.7, .1, 4.6)], .27, .27, square=2, sides=12, jag=(.7, .3), tone=.8)
    s.join(o, turn((0, 0, 1), .24) @ turn((1, 0, 0), .045), (0, -.42, 0)); [s.bar([(r.uniform(-B, B), .03, z), (r.uniform(-B, B), .06, z + r.uniform(-1.6, 1.6))], .05, .22, up=(1, .2, 0), jag=(.3, .3), rough=.008) for z in r.uniform(-L * .5, L * .5, 14)]; return s
def stakes():
    s = Piece(31); r = s.r; z = -7.8
    while z < 7.8: a = r.normal(.0, .16); l = r.uniform(2.3, 3.1); g = .86 + r.normal(0, .1); b = A(0, -.4, z); e = b + l * A(-np.cos(g), np.sin(g), np.sin(a) * .5); d = r.uniform(.13, .19); s.bar([b, b + (e - b) * .87], d, d, square=2, sides=12, tone=r.uniform(.7, 1.15), rough=.014); s.bar([b + (e - b) * .865, e], d, d, square=2, sides=12, taper=(1, .06), tone=r.uniform(1.5, 1.9), rough=.006); z += r.uniform(.42, .72)
    for a, b in ((-8, -2.4), (-2.9, 3.1), (2.6, 8)): s.bar([(-.62, .62, a), (-.66, .68 + r.normal(0, .05), b)], .15, .15, square=2, sides=12)
    for k in np.linspace(-7, 7, 12): s.lathe([(.1 + .018 * np.cos(q), .018 * np.sin(q) + .03 * m) for m in range(3) for q in np.linspace(0, 6.28, 7)], CLOTH, A(.42, .33, .2), 14, (-.62, .62, k), turn((1, .4, 0), 1.4))
    return s
def wheel(s, R, at, Q, lost=0):
    o = Piece(int(R * 100) + lost); r = o.r; n = 10; a = np.linspace(0, 2 * np.pi * (1 - .17 * bool(lost)), 41); o.bar([(np.cos(q) * R, np.sin(q) * R, 0) for q in a], .085, .11, up=(0, 0, 1), sides=8, seg=.1, jag=(.1, .1) if lost else (0, 0)); o.bar([(np.cos(q) * (R + .062), np.sin(q) * (R + .062), 0) for q in a], .08, .014, IRON, up=(0, 0, 1), sides=8, seg=.1, rough=.002, tone=.6)
    for i in range(n): q = 6.283 * i / n; (lost and i in (8, 9)) or o.bar([(np.cos(q) * .08, np.sin(q) * .08, 0), (np.cos(q) * R * .97, np.sin(q) * R * .97, 0)], .05, .065, sides=8)
    o.lathe([(.001, -.17), (.08, -.17), (.115, -.07), (.12, .07), (.08, .17), (.001, .17)], WOOD, .8, 16, R=turn((1, 0, 0), np.pi / 2)); s.join(o, Q, at)
def wagon():
    s = Piece(41); r = s.r; o = Piece(42)
    for x in np.linspace(-.72, .72, 7): o.bar([(x, 0, -1.9), (x, 0, 1.9 - (r.random() < .3) * r.uniform(.4, 1.2))], .2, .05, jag=(0, .15), rough=.008)
    for x in (-.6, .6): o.bar([(x, -.12, -2.05), (x, -.12, 2.05)], .12, .14)
    for sg in (-1, 1):
        for y in (.18, .42, .66): (sg > 0 and y > .6) or o.bar([(sg * .88, y, -1.95), (sg * .92, y, r.uniform(.4, 1.9) if sg > 0 else 1.95)], .04, .2, jag=(0, .3))
        for z in (-1.85, -.6, .65, 1.85): o.bar([(sg * .82, -.1, z), (sg * .95, .82, z)], .07, .08, up=(0, 0, 1))
    for z in (-1.25, 1.25): o.bar([(-1.12, -.26, z), (1.12, -.26, z)], .12, .12)
    [o.bar([(x, -.15, 2.), (x * 1.1, .05, 3.3), (x * 1.15, -.35, 4.3)], .09, .1, square=2, jag=(0, .3 * (x > 0))) for x in (-.45, .45)]; q = turn((0, 0, 1), -.24) @ turn((1, 0, 0), .07); wheel(o, .62, (-1.08, -.26, -1.25), heading(1.57)); wheel(o, .62, (-1.08, -.26, 1.25), heading(1.57)); wheel(o, .62, (1.08, -.26, -1.25), heading(1.57), 1); s.join(o, q, (0, .78, 0)); wheel(s, .62, (1.9, .12, 1.5), turn((1, .1, 0), 1.45)); barrel(s, (.35, 1.02, -.9), q @ turn((0, 0, 1), 1.57)); barrel(s, (2.3, .28, -.7), turn((1, 0, .3), 1.57))
    for p in ((-.4, 1.02, .3), (.1, 1., .75), (-.35, 1.0, 1.)): s.lathe([(.01, .34), (.1, .33), (.2, .27), (.27, .12), (.27, -.05), (.2, -.14), (.01, -.16)], CLOTH, A(.55, .46, .32) * r.uniform(.7, 1.1), 28, p, q @ turn(r.normal(size=3), .4), .16)
    return s
def barrel(s, at, Q, k=1.):
    a = np.linspace(-1, 1, 9); s.lathe([(.001, -.4 * k), (.2 * k, -.4 * k), (.2 * k, -.44 * k)] + [(.215 * k + .065 * k * (1 - t * t), t * .44 * k) for t in a] + [(.2 * k, .44 * k), (.2 * k, .4 * k), (.001, .4 * k)], WOOD, .85, 28, at, Q, .006); [s.lathe([(q, y - .022), (q + .012, y - .022), (q + .012, y + .022), (q, y + .022)], IRON, .5, 28, at, Q) for y in (-.3 * k, -.13 * k, .13 * k, .3 * k) for q in [.216 * k + .065 * k * (1 - (y / .44 / k) ** 2)]]
def engine():
    """A stone-thrower: two frames, a long arm with a sling, and a box of rocks to swing it."""
    s = Piece(51); r = s.r; b = lambda p, q, w=.3, h=.32, **k: s.bar([p, q], w, h, **k); ax = 4.6
    for x in (-1.35, 1.35):
        b((x, .32, -4.1), (x, .32, 3.6), .36, .38); b((x, .45, -2.9), (x * .86, ax + .2, 0)); b((x, .45, 2.5), (x * .86, ax + .2, 0)); b((x, .45, 0), (x * .86, ax + .1, 0), .26, .26); b((x * .95, 2.2, -1.65), (x * .95, 2.2, 1.4), .2, .22); s.block((x * .86, ax + .25, 0), (.24, .2, .32), slot=IRON, tone=.5)
        b((x * 2.0, .3, 0), (x * .93, 2.6, 0), .2, .2); [s.lathe([(.12, -.05), (.2, -.05), (.2, .05), (.12, .05)], IRON, .55, 18, (x * .9, y, 0), np.eye(3)) for y in (3.2, 1.2)]
    for z in (-3.7, -1.2, 1.3, 3.2): b((-1.9 if abs(z) < 2 else -1.6, .34, z), (1.9 if abs(z) < 2 else 1.6, .34, z), .28, .28)
    s.bar([(-1.6, ax + .25, 0), (1.6, ax + .25, 0)], .2, .2, IRON, square=2, sides=14, tone=.5); g = 1.02; d = A(0, np.sin(g), -np.cos(g)); c = A(0, ax + .25, 0); s.bar([c - d * 1.9, c, c + d * 6.4], .42, .46, up=(1, 0, 0), taper=(1.1, .5)); [s.lathe([(.24 * w, -.05), (.27 * w, 0), (.24 * w, .05)], CLOTH, A(.4, .31, .19), 16, c + d * k, turn((1, 0, 0), g - np.pi / 2), 0) for k, w in ((-.9, 1.15), (.9, 1.1), (1.05, 1.1), (2.6, 1.), (4.2, .9))]
    p = c - d * 1.85
    for i in range(6): y = p[1] - .85 - i * .22; [s.bar([(-.95, y, p[2] + sz * .75), (.95, y, p[2] + sz * .75)], .06, .21, rough=.008) for sz in (-1, 1)]; [s.bar([(sx * .95, y, p[2] - .78), (sx * .95, y, p[2] + .78)], .06, .21, rough=.008) for sx in (-1, 1)]
    [b((sx * .3, p[1] + .1, p[2]), (sx * .8, p[1] - 2.1, p[2]), .1, .16, slot=IRON) for sx in (-1, 1)]; f = Piece(52); spill(f, 60, .85, .13, .3); s.join(f, at=(0, p[1] - 1.35, p[2])); s.block((0, p[1] - 2.1, p[2]), (.95, .05, .75), slot=WOOD, tone=.7); e = c + d * 6.4; [s.bar([e, e + A(x, -2.2, .7), e + A(x * 1.4, -4.4, 2.6)], .035, .035, CLOTH, square=2, sides=6, tone=A(.45, .35, .2)) for x in (-.05, .1)]
    for sg in (-1, 1): [wheel(s, .72, (sg * 1.78, .72, z), heading(1.57)) for z in (-2.9, 2.6)]
    f = Piece(53); [f.block((r.uniform(-.9, .9), .28 + .4 * (i > 8), r.uniform(-.9, .9)), r.uniform(.2, .32, 3), turn(r.normal(size=3), 2), .05, 7) for i in range(13)]; return s.join(f, at=(3.3, 0, 1.8))

# ---------------------------------------------------------------- rock
def rock(seed, size, tall, n=150):
    """Sea rock: a lump cut by joints and bedding, then worn. Flat-ish underneath and sunk a little."""
    r = np.random.default_rng(seed); s = Piece(seed); t = np.tan(np.linspace(-1, 1, n) * np.pi / 4); g = np.stack(np.meshgrid(t, t, indexing='ij'), -1).reshape(-1, 2); i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel(); q = np.r_[np.c_[i, i + n, i + 1], np.c_[i + 1, i + n, i + n + 1]]; Ds, Fs = [], []; o = 0
    for ax in range(3):
        for sg in (-1, 1):
            if ax == 1 and sg < 0: continue
            p = np.empty((n * n, 3)); p[:, ax] = sg; p[:, (ax + 1) % 3], p[:, (ax + 2) % 3] = g[:, 0], g[:, 1]; Ds.append(p); Fs.append((q if sg > 0 else q[:, ::-1]) + o); o += n * n
    D = unit(np.concatenate(Ds)); F = np.concatenate(Fs); planes = unit(r.normal(size=(15, 3)) * A(1, .55, 1)); dist = r.uniform(.62, 1.0, 15); rad = np.min(np.where(D @ planes.T > .05, dist / np.maximum(D @ planes.T, .05), 9), 1); rad = np.minimum(rad, 1.25); P = D * rad[:, None] * A(size, size * tall, size * .8); dip = turn((1, 0, .4), .22); w = r.random(3) * 60; Q = P @ dip.T; bed = Q[:, 1] / (.34 * size ** .5) + fbm3(Q * .7 + w, 3) * .8; fr = bed - np.floor(bed); ledge = (noise3(np.c_[np.floor(bed) * 7.7, Q[:, 0] * .3 + w[0], Q[:, 2] * .3])) * .10 + (fr ** 3) * .07 - np.exp(-(np.minimum(fr, 1 - fr) / .06) ** 2) * .05
    P += unit(D * A(1, .25, 1)) * (ledge * size ** .7)[:, None]; P += D * (fbm3(P * .8 / size ** .5 + w, 5) * .15 * size ** .8 + fbm3(P * 3.4 + w, 4) * .045 - np.abs(fbm3(P * 1.3 + w + 9, 3)) ** .5 * .06 * size ** .5 + .03)[:, None]; P[:, 1] -= size * tall * .22; N = normals(P, F); a = np.abs(N).argmax(1); UV = np.where((a == 0)[:, None], P[:, [2, 1]], np.where((a == 1)[:, None], P[:, [0, 2]], P[:, [0, 1]])); keep = P[F][:, :, 1].max(1) > -.6
    # split where the projection changes, so that no triangle smears the texture
    f = F[keep]; fa = a[f][:, 0]; key = f * 3 + fa[:, None]; uq, inv = np.unique(key, return_inverse=True); vi, va = uq // 3, uq % 3; p = P[vi]; UV = np.where((va == 0)[:, None], p[:, [2, 1]], np.where((va == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]])); cav = sat(.5 + 6 * (ledge[vi])); return s.add(p, UV, inv.reshape(-1, 3), STONE, np.c_[cav, cav, cav] * .45 + .6, N=N[vi])

def cobble(seed, shape=(.62, .36, .48), sharp=.8, n=15):
    """A sea-worn stone about a metre across, whole all round, so that it can lie any way up."""
    r = np.random.default_rng(seed); s = Piece(seed); t = np.tan(np.linspace(-1, 1, n) * np.pi / 4); g = np.stack(np.meshgrid(t, t, indexing='ij'), -1).reshape(-1, 2); i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel(); q = np.r_[np.c_[i, i + n, i + 1], np.c_[i + 1, i + n, i + n + 1]]; Ds, Us, Fs = [], [], []; o = 0
    for ax in range(3):
        for sg in (-1, 1): p = np.empty((n * n, 3)); p[:, ax] = sg; p[:, (ax + 1) % 3], p[:, (ax + 2) % 3] = g[:, 0], g[:, 1]; Ds.append(p); Us.append(g * .9 + r.random(2) * 9); Fs.append((q if sg > 0 else q[:, ::-1]) + o); o += n * n
    D = unit(np.concatenate(Ds)); planes = unit(r.normal(size=(9, 3))); rad = np.minimum(np.min(np.where(D @ planes.T > .05, r.uniform(.72, 1., 9) / np.maximum(D @ planes.T, .05), 9), 1), 1.05); w = r.random(3) * 60; P = D * (sharp * rad + 1 - sharp + fbm3(D * 1.6 + w, 3) * .14)[:, None] * A(*shape)
    return s.add(P, np.concatenate(Us), np.concatenate(Fs), STONE, A(1, .98, .94) * r.uniform(.8, 1.1))

# ---------------------------------------------------------------- what the fight leaves, and what grows
def shield(paint, split=False):
    s = Piece(61 + split); r = s.r; R = .44
    for i, x in enumerate(np.linspace(-R, R, 8)[:-1] + R / 7):
        h = np.sqrt(max(.0, R * R - x * x)); lost = split and i in (4, 5); s.bar([(x, 0, -h), (x, 0, h * (-.1 if lost else 1))], 2 * R / 7 - .003, .016, jag=(0, .16 * lost), rough=.002, tone=A(*paint) * r.uniform(.75, 1.15), sides=8, seg=.08)
    a = np.linspace(0, 6.283 * (.8 if split else 1), 60); s.bar([(np.cos(q) * R, 0, np.sin(q) * R) for q in a], .03, .026, CLOTH, tone=A(.24, .15, .09), sides=8, seg=.04, rough=.002); s.lathe([(.115, .012), (.1, .018), (.088, .02), (.075, .055), (.045, .078), (.001, .085)], IRON, .8, 24, dent=.03); s.bar([(-.3, -.02, 0), (.3, -.02, 0)], .035, .02, sides=8); return s
def spear(): s = Piece(66); s.bar([(0, .02, -1.05), (.01, .03, .55)], .034, .034, square=2, sides=10, jag=(.18, 0), rough=.002); s.bar([(.01, .03, .5), (.01, .03, .68)], .042, .042, IRON, square=2, sides=10, tone=.7, taper=(1, .5), rough=.001); s.bar([(.01, .03, .66), (.01, .03, .78), (.01, .03, 1.02)], .07, .012, IRON, square=1.6, sides=8, tone=.9, taper=(1, .04), rough=.001, seg=.05); return s
def helmet():
    """An iron cap knocked off its owner: beaten in on one side, open underneath, with a browband, a nose guard and mud where it lies."""
    s = Piece(67); n = 48; prof = np.array([(.118 * np.cos(q) ** .8, .185 * np.sin(q)) for q in np.linspace(0, np.pi / 2, 26)]); a = np.linspace(0, 2 * np.pi, n + 1); lie = turn((1, 0, .5), 1.25)
    def shell(grow):
        P = np.stack([prof[:, None, 0] * np.cos(a) * .94, np.broadcast_to(prof[:, None, 1], (len(prof), n + 1)), prof[:, None, 0] * np.sin(a) * 1.08], 2) * (1 + .03 * fbm3(np.stack([prof[:, None, 0] * np.cos(a), np.broadcast_to(prof[:, None, 1], (len(prof), n + 1)), prof[:, None, 0] * np.sin(a)], 2) * 9 + 7, 3)[..., None])
        up = lie.T @ A(0, 1, 0); side = np.cross(up, A(0, 1, 0))
        for c, wide, deep in ((up * .1 + A(0, .07, 0), .05, .036), (up * .06 + side * .07 + A(0, .11, 0), .032, .018), (up * .07 - side * .09 + A(0, .05, 0), .038, .02), (A(-.04, .16, .04), .03, .012)): P = P - unit(c) * (deep * np.exp(-(np.linalg.norm(P - c, axis=2) / wide) ** 2))[..., None]
        return P * grow
    def mud(P): Q = P @ lie.T; return step(-.1, .35, fbm3(Q * 13 + 3, 3) - Q[..., 1] * 5 + .1)
    m = n + 1; i = (np.arange(len(prof) - 1)[:, None] * m + np.arange(n)).ravel(); F = np.r_[np.c_[i, i + m, i + 1], np.c_[i + 1, i + m, i + m + 1]]; at = A(0, .09, 0)
    for grow, f, light in ((1., F, 1.), (.975, F[:, ::-1], .4)):
        P = shell(grow).reshape(-1, 3); k = mud(P)[:, None]; s.add(P, P[:, [0, 1]] + P[:, [2, 2]], f, IRON, A(.44, .44, .44) * light * (1 - k) + A(.22, .16, .11) * k, R=lie, at=at)
    rim = [(np.cos(q) * .109, .012, np.sin(q) * .125) for q in np.linspace(0, 2 * np.pi, 33)]; o = Piece(68); o.bar(rim, .008, .034, IRON, sides=8, seg=.03, rough=.002, tone=.4); o.bar([(0, .02, .132), (0, -.03, .142), (0, -.075, .14)], .026, .007, IRON, up=(0, 0, 1), sides=8, seg=.02, rough=.001, tone=.5); s.join(o, lie, at); return s
def sword(): s = Piece(68); s.bar([(0, -.18, 0), (0, .62, 0)], .05, .009, IRON, up=(0, 0, 1), square=1.5, sides=8, tone=1.05, taper=(.8, 1), rough=.0008); s.bar([(-.1, .63, 0), (.1, .63, 0)], .022, .024, IRON, sides=8, rough=.001, tone=.6); s.bar([(0, .64, 0), (0, .75, 0)], .028, .024, CLOTH, up=(0, 0, 1), square=2, sides=10, rough=.002, tone=A(.18, .11, .07)); s.lathe([(.001, 0), (.022, .005), (.028, .02), (.02, .036), (.001, .042)], IRON, .6, 14, (0, .75, 0)); return s
def standard(paint, seed):
    """A battle standard left leaning, its cloth torn."""
    s = Piece(seed); r = s.r; s.bar([(0, -.4, 0), (.05, 1.6, 0), (.02, 3.9, 0)], .05, .05, square=2, sides=10, rough=.003); s.bar([(.02, 3.72, -.04), (.02, 3.72, 1.25)], .032, .032, square=2, sides=8, rough=.002); n, m = 44, 60; u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); fold = np.sin(u * 17 + v * 2.2 + seed) * .055 + np.sin(u * 7 - v * 3) * .08; P = np.stack([.03 + fold * v ** .7 + .25 * v * v, 3.7 - v * 1.75 + .02 * np.sin(u * 30), .05 + u * 1.12 - .1 * v * np.sin(u * 5)], 2); hem = 1 - .5 * np.abs(noise3(np.stack([u * 7, u * 0 + seed, u * 0], 2))) - .22 * r.random(n)[:, None]; hole = noise3(np.stack([u * 5, v * 7, u * 0 + seed * 3.], 2)) > .62; ok = (v < hem) & ~hole; i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); o = ok.ravel(); q = i[o[i] & o[i + 1] & o[i + m] & o[i + m + 1]]; F = np.r_[np.c_[q, q + m, q + 1], np.c_[q + 1, q + m, q + m + 1]]
    band = np.where((np.abs(u - .5) < .1)[..., None], A(.62, .55, .4), A(*paint)) * (1 - .45 * v ** 2)[..., None]; p = P.reshape(-1, 3); N = normals(p, F); s.add(p, np.stack([u, v * 1.6], 2).reshape(-1, 2), F, CLOTH, band.reshape(-1, 3), N=N); s.add(p - N * .004, np.stack([u, v * 1.6], 2).reshape(-1, 2), F[:, ::-1], CLOTH, band.reshape(-1, 3) * .8, N=-N); return s
def driftwood(): s = Piece(71); r = s.r; s.bar([(-1.6, .1, 0), (-.5, .16, .12), (.6, .12, -.05), (1.7, .22, .2)], .3, .26, square=2, sides=16, rough=.05, jag=(.3, .35), taper=(1.1, .6), tone=1.25); [s.bar([(x, .16, 0), (x + d, .35, z * .5), (x + d * 1.7, .3 + r.uniform(-.1, .3), z)], .1, .09, square=2, sides=10, rough=.02, jag=(0, .15), taper=(1, .35), tone=1.2) for x, d, z in ((-.6, .3, .8), (.4, .45, -.8), (.9, .2, .5))]; return s
def tuft(seed, blades, height, spread, tones, wide=.007, droop=.7, heads=0):
    """A clump of real blades, thin enough to need no cut-out textures. Colour darkens towards the root."""
    s = Piece(seed); r = s.r; k = 6; t = np.linspace(0, 1, k); Ps, Ns, Cs, Fs, Us = [], [], [], [], []; o = 0
    for b in range(blades + heads):
        a, d = r.random() * 6.283, spread * np.sqrt(r.random()); h = height * r.uniform(.5, 1.15); lean = r.uniform(.1, 1.) * droop; head = b >= blades; dirn = A(np.cos(a), 0, np.sin(a)); wd = unit(A(-np.sin(a + r.normal(0, .5)), 0, np.cos(a + r.normal(0, .5)))); w = wide * r.uniform(.7, 1.3) * (1 - t ** 2.2 * .94) if not head else wide * np.interp(t, [0, .72, .78, .9, 1], [.45, .4, 2.6, 2.2, .3]); lean = lean * (.45 if head else 1)
        c = A(np.cos(a * 3) * d, -.05, np.sin(a * 3) * d) + dirn * (np.sin(lean * t ** 1.5) * h * t)[:, None] + A(0, 1, 0) * (np.cos(lean * t ** 1.5) * h * t * (1.12 if head else 1))[:, None]; n = unit(np.cross(wd, np.gradient(c, axis=0))); n = unit(n * np.sign(n[:, 1:2] + 1e-6) + A(0, .7, 0)); P = np.empty((k * 2, 3)); P[::2], P[1::2] = c - wd * w[:, None], c + wd * w[:, None]; Ps.append(P); Ns.append(np.repeat(n, 2, 0)); tone = A(.42, .33, .18) if head else tones[r.integers(len(tones))]; Cs.append(np.repeat(np.multiply(tone, r.uniform(.75, 1.25)) * (.35 + .75 * t)[:, None], 2, 0)); Us.append(np.c_[np.tile([0, 1], k), np.repeat(t, 2)]); i = np.arange(k - 1) * 2 + o; Fs.append(np.r_[np.c_[i, i + 1, i + 2], np.c_[i + 1, i + 3, i + 2]]); o += 2 * k
    return s.add(np.concatenate(Ps), np.concatenate(Us), np.concatenate(Fs), GRASS, np.concatenate(Cs), N=np.concatenate(Ns))
MARRAM = [A(.34, .36, .16), A(.45, .42, .2), A(.6, .5, .28), A(.27, .32, .13)]; SALT = [A(.24, .3, .11), A(.32, .34, .14), A(.42, .34, .17), A(.36, .2, .13)]
BLACK, RED, GREEN, SMOKE = (.1, .075, .075), (.42, .045, .04), (.17, .33, .2), (.46, .49, .5)      # the queen's men wear black and red, the king's green and smoke grey
MAKE = dict(tower=tower, wall=wall, pier=pier, pier_broken=lambda: pier(True), span=span, span_broken=lambda: span(True), rubble_a=lambda: rubble(17), rubble_b=lambda: rubble(18),
    wreck_long=lambda: wreck(21, 18, 5.0, 1.75, True), wreck_ribs=lambda: wreck(23, 10, 4.6, 1.5, False), stakes=stakes, wagon=wagon, engine=engine, barrel=lambda: (lambda s: (barrel(s, (0, .28, 0), turn((1, 0, .2), 1.57)), s)[1])(Piece(44)),
    cobble_a=lambda: cobble(71), cobble_b=lambda: cobble(72, (.5, .42, .46), .35), cobble_c=lambda: cobble(73, (.74, .2, .5), .9), cobble_d=lambda: cobble(74, (.42, .4, .6), 1.), cobble_e=lambda: cobble(75, (.7, .3, .36), .5), cobble_f=lambda: cobble(76, (.55, .5, .42), .95), rock_a=lambda: rock(1, 1, .75), rock_b=lambda: rock(2, 1, 1.15), rock_c=lambda: rock(3, 1, .55), rock_d=lambda: rock(7, 1, .95), shield_black=lambda: shield(BLACK), shield_green=lambda: shield(GREEN), shield_split=lambda: shield((.5, .42, .3), True), spear=spear, helmet=helmet, sword=sword,
    standard_black=lambda: standard(RED, 81), standard_green=lambda: standard(GREEN, 84), driftwood=driftwood, marram_a=lambda: tuft(91, 130, .95, .2, MARRAM, .0045, .8, 5), marram_b=lambda: tuft(92, 90, .7, .26, MARRAM, .0045, 1.05, 2), saltgrass=lambda: tuft(93, 150, .3, .24, SALT, .0035, .8), reeds=lambda: tuft(94, 70, 1.5, .3, [A(.42, .4, .2), A(.55, .46, .26), A(.33, .34, .15)], .009, .35, 16))
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for n in sys.argv[2:] or MAKE: MAKE[n]().save(out, n)
