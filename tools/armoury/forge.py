"""Shape tools for the armoury.

Item space: metres, x to the side, y along the blade, shaft or shield height, z toward the cutting edge or shield face.
Every shape is a function sampled more or less finely, so the full model and each game detail level come from the same
description and share one texture layout. Level -1 is the full model used for pictures and baking; 0 to 3 are for the game.
"""
import math
import bpy
import numpy as np

A = lambda *v: np.array(v, float)
TAU = 2 * np.pi


def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def to_blender(v): v = np.asarray(v, float); return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)
def spline(points, n):
    """n points evenly spaced along a smooth curve through the given ones"""
    from scipy.interpolate import CubicSpline
    p = np.asarray(points, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .5)]
    q = CubicSpline(d, p)(np.linspace(0, d[-1], 400)); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    return np.stack([np.interp(np.linspace(0, L[-1], n), L, q[:, k]) for k in range(q.shape[1])], 1)


# ------------------------------------------------------------------ cross-sections, all (k, 2)
def round_section(r, k, flat=1.):
    a = np.arange(k) / k * TAU; return np.c_[np.cos(a) * r, np.sin(a) * r * flat]
def bar_section(w, h, k):
    """a rectangle with softened corners, the same number of points whatever its size"""
    a = (np.arange(k) + .5) / k * TAU; c, s = np.cos(a), np.sin(a); p = 7.
    r = (np.abs(c) ** p + np.abs(s) ** p) ** (-1 / p); return np.c_[c * r * w / 2, s * r * h / 2]


class Forge:
    def __init__(self, level=-1):
        self.level = level; self.parts = []

    def n(self, *counts):
        """how many steps to use at this level: full, 0, 1, 2, 3 (the last one given is kept for lighter levels)"""
        return counts[min(self.level + 1, len(counts) - 1)]
    @property
    def full(self): return self.level < 0

    def add(self, name, v, faces, uv, size, mat, fine=1., last=3, **attrs):
        """uv is per face corner in 0..1 over an island of size (w, h) metres. fine is texture density, last the lightest level that has it"""
        if self.level > last: return
        self.parts.append(dict(name=name, v=np.asarray(v, float), faces=faces, uv=np.asarray(uv, float).reshape(-1, 2), size=size, mat=mat, fine=fine, attrs=attrs))

    def tube(self, name, rings, mat, around=None, closed=False, caps=True, fine=1., last=3, inside=False, **attrs):
        """a skin over rings (n, k, 3). around: 0..1 position of each ring point in the texture. inside: seen from within, like the bore of a horn"""
        P = np.asarray(rings, float); n, k = P.shape[:2]; around = np.arange(k) / k if around is None else np.asarray(around)
        Q = np.r_[P, P[:1]] if closed else P; out = Q - Q.mean(1, keepdims=True); turn = np.cross(np.roll(Q, -1, 1)[:-1] - Q[:-1], Q[1:] - Q[:-1]); face = (out + np.roll(out, -1, 1))[:-1] + (out + np.roll(out, -1, 1))[1:]; wrong = ((turn * face).sum() < 0) != inside      # faces must look outward whichever way the ring runs
        around = np.r_[around, 1.]; mid = P.mean(1); m = n if closed else n - 1
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[mid, mid[:1]] if closed else mid, axis=0), axis=1))]; along = L / max(L[-1], 1e-9)
        i = np.arange(m)[:, None]; j = np.arange(k); i2 = (i + 1) % n; j2 = (j + 1) % k
        f = np.stack([i * k + j, i * k + j2, i2 * k + j2, i2 * k + j], -1).reshape(-1, 4)
        J, I = np.broadcast_to(j, (m, k)), np.broadcast_to(i, (m, k))
        uv = np.stack([np.stack([around[J], along[I]], -1), np.stack([around[J + 1], along[I]], -1), np.stack([around[J + 1], along[I + 1]], -1), np.stack([around[J], along[I + 1]], -1)], -2)
        girth = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).sum(1).max(); at = {q: np.broadcast_to(np.asarray(a, float), (n, k)).ravel() if np.ndim(a) != 1 else np.repeat(a, k) for q, a in attrs.items()}
        if wrong: f, uv = f[:, ::-1], uv.reshape(-1, 4, 2)[:, ::-1]
        self.add(name, P.reshape(-1, 3), f.tolist(), uv, (girth, L[-1]), mat, fine, last, **at)
        if caps and not closed:
            for tag, r, back in (('_foot', 0, True), ('_head', n - 1, False)):
                ring = P[r]; w = np.linalg.norm(ring - ring.mean(0), axis=1).max() * 2
                if w < .0015: continue
                normal = unit(np.cross(ring[k // 3] - ring[0], ring[2 * k // 3] - ring[0])); s = unit(ring[0] - ring.mean(0)); t = np.cross(normal, s); q = ring - ring.mean(0); away = ring.mean(0) - mid[1 if back else n - 2]; faces = np.cross(ring, np.roll(ring, -1, 0)).sum(0) - 0; order = np.arange(k)[::-1] if faces @ away < 0 else np.arange(k)
                self.add(name + tag, ring[order], [list(range(k))], (np.c_[q @ s, q @ t] / w + .5)[order], (w, w), mat, fine, last, **{q_: a.reshape(n, k)[r][order] for q_, a in at.items()})

    def sweep(self, name, line, out, section, mat, **kw):
        """a section (k, 2) or one per point (n, k, 2), in (side, out), carried along a line"""
        line = np.asarray(line, float); n = len(line); out = np.broadcast_to(np.asarray(out, float), (n, 3)); closed = kw.get('closed')
        t = unit(np.roll(line, -1, 0) - np.roll(line, 1, 0)) if closed else unit(np.gradient(line, axis=0)); s = unit(np.cross(t, out)); o = np.cross(s, t)
        section = np.asarray(section, float); section = section if section.ndim == 3 else np.repeat(section[None], n, 0)
        self.tube(name, line[:, None] + s[:, None] * section[..., :1] + o[:, None] * section[..., 1:], mat, **kw)

    def sheet(self, name, P, mat, size=None, flip=False, plan=None, fine=1., last=3, both=False, **attrs):
        """an open grid (n, k, 3). plan (n, k, 2) sets its texture place in 0..1"""
        P = np.asarray(P, float); n, k = P.shape[:2]; i, j = np.meshgrid(np.arange(n - 1), np.arange(k - 1), indexing='ij'); c = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]; c = c[::-1] if flip else c
        if plan is None:
            U = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[n // 2], axis=0), axis=1))]; V = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, k // 2], axis=0), axis=1))]; size = size or (U[-1], V[-1]); plan = np.stack(np.meshgrid(U / U[-1], V / V[-1]), -1)
        if both and not self.full: n_ = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))); self.sheet(name + '_under', P + n_ * (.0004 if flip else -.0004), mat, size, not flip, plan, fine, last, **attrs)      # the game draws one side only
        self.add(name, P.reshape(-1, 3), np.stack([a * k + b for a, b in c], -1).reshape(-1, 4).tolist(), np.stack([plan[a, b] for a, b in c], -2), size, mat, fine, last, **{q: np.broadcast_to(a, (n, k)).ravel() for q, a in attrs.items()})

    def domes(self, name, at, out, r, h, mat, big=False, square=False):
        """rivet and nail heads. Only big ones become real shapes in the game model; the rest are baked"""
        if not self.full and not (big and self.level == 0): return
        at, out = np.atleast_2d(at), unit(np.atleast_2d(out)); out = np.broadcast_to(out, at.shape); k = self.n(18, 6); rng = np.random.default_rng(len(at) + int(r * 1e6))
        for q, (p, o) in enumerate(zip(at, out)):
            x = unit(np.cross(o, A(.21, .13, .97))); y = np.cross(o, x); tilt = rng.normal(0, .05, 2) if self.full else (0, 0); o2 = unit(o + x * tilt[0] + y * tilt[1])
            prof = [(1, -.0012), (1.02, .1 * h), (.94, .5 * h), (.66, .86 * h), (.3, h)] if self.full else [(1, 0), (.7, .8 * h)]
            a = np.arange(k) / k * TAU + rng.random(); w = (np.abs(np.cos(a)) ** 6 + np.abs(np.sin(a)) ** 6) ** (-1 / 6) if square else 1. + (rng.normal(0, .03, k) if self.full else 0)
            self.tube(f'{name}{q}', [p + o2 * z + (x * np.cos(a)[:, None] + y * np.sin(a)[:, None]) * (r * f_ * (w if z >= 0 else 1) * np.ones(k))[:, None] for f_, z in prof], mat, last=0)

    def stitches(self, name, line, out, mat, step=.007, length=.005, r=.0006):
        if not self.full: return
        line = np.asarray(line, float); out = np.broadcast_to(np.asarray(out, float), line.shape); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; rng = np.random.default_rng(len(line))
        for q, c in enumerate(np.arange(step / 2, L[-1], step)):
            g = c + np.linspace(-.5, .5, 7) * length * rng.uniform(.85, 1.1); p = np.stack([np.interp(g, L, line[:, a]) for a in range(3)], 1); o = np.stack([np.interp(g, L, out[:, a]) for a in range(3)], 1)
            self.sweep(f'{name}{q}', p + o * (r * 1.3 * (1 - np.linspace(-1, 1, 7) ** 4) - r * .5)[:, None], o, round_section(r, 6), mat, caps=False)

    def binding(self, name, y0, y1, r, mat, cord=.0035, flat=.8, axis=None, turns=None):
        """cord or thong wound round a shaft, tail tucked under. axis(y) -> (x, z) centre and r(y) its half thickness (x, z)"""
        turns = turns or max(2, int((y1 - y0) / (cord * 1.02))); axis = axis or (lambda y: np.zeros((len(y), 2))); rr = r if callable(r) else lambda y: np.c_[0 * y + r, 0 * y + r]
        if self.full:
            a = np.linspace(0, turns * TAU, turns * 36); y = y0 + (y1 - y0) * a / a[-1]; w = np.random.default_rng(turns).normal(0, 1, turns + 2); y = y + np.interp(a / TAU, np.arange(turns + 2), w) * cord * .06
            c, q = axis(y), rr(y) + cord * .30; o = np.c_[np.cos(a) / q[:, 0], 0 * a, np.sin(a) / q[:, 1]]
            self.sweep(name, np.c_[c[:, 0] + np.cos(a) * q[:, 0], y, c[:, 1] + np.sin(a) * q[:, 1]], unit(o), round_section(cord / 2, 10, flat), mat)
        else:
            y = np.linspace(y0, y1, self.n(0, 4, 2)); k = self.n(0, 10, 6, 4, 3); a = np.arange(k) / k * TAU; c, q = axis(y), rr(y) + cord * .62
            self.tube(name, np.stack([c[:, :1] + np.cos(a) * q[:, :1], np.repeat(y[:, None], k, 1), c[:, 1:] + np.sin(a) * q[:, 1:]], -1), mat, last=1)

    # -------------------------------------------------------------- weapons
    def shaft(self, name, y0, y1, r, mat, bend=None, oval=1., steps=(260, 8, 4, 2, 2), sides=(40, 12, 8, 4, 3), rough=.012, seed=0, grips=(), **kw):
        """a wooden haft. r(s) half thickness across x for s 0..1, oval widens it along z, bend(s) -> z offset"""
        s = np.linspace(0, 1, self.n(*steps)); k = self.n(*sides); a = np.arange(k) / k * TAU; y = y0 + (y1 - y0) * s; rng = np.random.default_rng(seed); r = r if callable(r) else (lambda s, r=r: r + 0 * s)
        w = np.ones((len(s), k)); off = np.zeros((len(s), 2))
        if self.full:                                                   # drawknife facets and a branch that was never quite straight
            for q in range(5): w += rough * rng.normal() * np.cos((q + 2) * a + rng.random() * 6)[None] * (1 + .6 * np.sin(s * rng.uniform(4, 18) + rng.random() * 6))[:, None]
        off[:, 1] = bend(s) if bend else 0; R = r(s)[:, None] * w; hand = np.zeros(len(s))
        for g in grips: hand = np.maximum(hand, np.exp(-((y - g) / .075) ** 4))
        self.tube(name, np.stack([off[:, :1] + np.cos(a) * R, np.repeat(y[:, None], k, 1), off[:, 1:] + np.sin(a) * R * oval], -1), mat, hand=hand, **kw)

    def blade(self, name, y0, length, front, back, thick, mat, fuller=None, single=False, curve=None, bevel=.16, nicks=0, seed=0, steps=(520, 16, 9, 4, 3), tip=None, fine=1.6, last=3, across=None):
        """a forged blade along +y. front(s), back(s): how far the metal reaches along +z and -z; thick(s): half thickness"""
        n = self.n(*steps); s = np.linspace(0, 1, n) if tip is None else np.unique(np.r_[np.linspace(0, tip, max(2, int(n * .7))), np.linspace(tip, 1, max(2, int(n * .34)))]); rng = np.random.default_rng(seed)
        lv = across or [None, [-1, -.84, -.3, .3, .84, 1], [-1, -.5, .5, 1], [-1, 0, 1], [-1, 1]][min(self.level + 1, 4)]; u = np.linspace(-1, 1, 45) if self.full else np.array(lv, float)
        if single and not self.full: u = np.array([[-1, -.2, 1 - bevel * 2, 1], [-1, 1 - bevel * 2, 1], [-1, 1], [-1, 1]][self.level], float)
        F, K, T = front(s), back(s), thick(s)
        if self.full:                                                   # hits taken on the edge, deeper toward the striking part
            for _ in range(nicks):
                c, d, wd = rng.uniform(.22, .93), rng.uniform(.0005, .0022), rng.uniform(.0012, .0045); cut = d * np.clip(1 - np.abs((s - c) * length / wd), 0, 1); side = single or rng.random() < .5
                if side: F = F - cut * (F > .004)
                else: K = K - cut * (K > .004)
            F = F + .0002 * np.interp(s, np.linspace(0, 1, 90), rng.normal(0, 1, 90)) * (F > .004)
        b = bevel * 2 if single else bevel
        if single: h = np.where(u < -.9, .72 + .28 * np.sqrt(np.clip(1 - ((-.9 - u) / .1) ** 2, 0, 1)), 1.) * (1 - .55 * smooth(-.7, 1 - b, u)); h = np.where(u > 1 - b, .45 * (1 - u) / b, h)
        else: v = np.abs(u); h = 1 - .62 * (v / (1 - b)) ** 1.8; h = np.where(v > 1 - b, .38 * (1 - v) / b, h)
        H = np.maximum(h, .02)[None] * T[:, None]
        if fuller: at, width, depth, end = fuller; H = H - depth * np.exp(-((u - at) / width) ** 4)[None] * smooth(end, end - .10, s)[:, None] * smooth(-.01, .03, s)[:, None] * (T / T[0])[:, None]
        z = -K[:, None] + (F + K)[:, None] * (u + 1) / 2 + (curve(s) if curve else 0 * s)[:, None]; y = np.repeat((y0 + s * length)[:, None], len(u), 1); ends = slice(None) if single else slice(1, None)
        top = np.stack([H, y, z], -1); under = np.stack([-H, y, z], -1)[:, ::-1][:, 1:(None if single else -1)]
        rings = np.concatenate([top, under], 1); d = (u + 1) / 4; around = np.r_[d, (1 - d)[::-1][1:(None if single else -1)]]
        e = smooth(1 - b * 1.5, 1 - b * .5, u if single else np.abs(u)); edge = np.r_[e, e[::-1][1:(None if single else -1)]]
        self.tube(name, rings, mat, around=around, fine=fine, last=last, edge=np.repeat(edge[None], len(s), 0))
        return s

    # -------------------------------------------------------------- hand over to Blender
    def objects(self, materials, only=None):
        """one Blender object per material (keeps scenes small), or per part for baking"""
        made = []; groups = {}
        for p in self.parts: groups.setdefault(p['mat'], []).append(p)
        for mat, ps in groups.items():
            o = join(ps, mat); o.data.materials.append(materials(mat)) if materials else None; made.append(o)
        return made


def join(parts, name, place=None):
    """one mesh from many parts; place maps a part name to its rectangle (x, y, w, h) in the texture"""
    V, faces, UV, base = [], [], [], 0; attrs = {}
    for p in parts:
        V.append(p['v']); faces += [[q + base for q in f] for f in p['faces']]; base += len(p['v']); uv = p['uv']
        if place: x, y, w, h = place[p['name']]; uv = uv * [w, h] + [x, y]
        UV.append(uv)
        for q in ('edge', 'hand', 'plank', 'face'): attrs.setdefault(q, []).append(np.asarray(p['attrs'].get(q, np.zeros(len(p['v']))), float))
    me = bpy.data.meshes.new(name); me.from_pydata(to_blender(np.concatenate(V)).tolist(), [], faces); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate(UV).astype(np.float32).ravel())
    if any('uv2' in p for p in parts): me.uv_layers.new(name='Arms').data.foreach_set('uv', np.concatenate([p.get('uv2', 0 * p['uv']) for p in parts]).astype(np.float32).ravel()); me.uv_layers.active_index = 0
    for q, a in attrs.items(): me.attributes.new(q, 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate(a).astype(np.float32))
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def triangles(parts): return sum(len(f) - 2 for p in parts for f in p['faces'])
