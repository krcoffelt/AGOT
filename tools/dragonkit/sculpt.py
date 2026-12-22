"""Sculpting tools for the dragons: lofted volumes, brush strokes and real scale-by-scale relief.

Model space is metres, x = left, y = up, z = forward (the battlekit convention).
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'battlekit'))
import numpy as np, numba as nb
from kit import A, nrm, sat, sstep, mix, Volume, catmull, noise, flake, smooth_normals
from scipy.spatial import cKDTree
from scipy.interpolate import PchipInterpolator


@nb.njit(parallel=True, fastmath=True, cache=True)
def _poly_slices(X, Y, P):
    """Signed distance of every (x, y) to the closed outline P[k] of its own slice k."""
    nx, ny, nz, m = len(X), len(Y), P.shape[0], P.shape[1]; out = np.empty((nx, ny, nz), np.float32)
    for k in nb.prange(nz):
        for i in range(nx):
            for j in range(ny):
                x, y = X[i], Y[j]; best = 1e9; inside = False
                for a in range(m):
                    ax, ay = P[k, a, 0], P[k, a, 1]; b = a + 1 if a + 1 < m else 0; bx, by = P[k, b, 0], P[k, b, 1]
                    ex, ey, wx, wy = bx - ax, by - ay, x - ax, y - ay; L = ex * ex + ey * ey + 1e-12
                    t = min(1., max(0., (wx * ex + wy * ey) / L)); dx, dy = wx - ex * t, wy - ey * t; d = dx * dx + dy * dy
                    if d < best: best = d
                    if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: inside = not inside
                out[i, j, k] = -np.sqrt(best) if inside else np.sqrt(best)
    return out


def loft(V, stations, k=.1, op='add', turn=None, per=6):
    """Fuse a lofted form into V. stations: [(z, [(x, y) from the top middle round to the bottom middle])], left half only.
    turn: (pivot y, pivot z, angle) swings the finished form about the x axis (used to open the jaw)."""
    z = A(*[s[0] for s in stations]); C = np.array([s[1] for s in stations], float)
    ax = [V.lo[i] + V.vox * np.arange(V.n[i]) for i in range(3)]
    zz = np.arange(z[0], z[-1] + 1e-6, V.vox); S = PchipInterpolator(z, C, axis=0)(zz); half = np.stack([catmull(np.c_[s, 0 * s[:, 0]], per)[:, :2] for s in S])
    P = np.concatenate([half, half[:, -2:0:-1] * [-1, 1]], 1); lo = min(P[..., 1].min() - .5, V.lo[1] - 2.); hi = max(P[..., 1].max() + .5, V.lo[1] + V.vox * V.n[1] + 2.)
    yy = np.arange(lo, hi, V.vox); D = _poly_slices(ax[0], yy, P)
    X, Y, Z = np.meshgrid(*ax, indexing='ij', sparse=True)
    if turn: py, pz, a = turn; c, s = np.cos(a), np.sin(a); Y, Z = Y - py, Z - pz; Y, Z = py + Y * c + Z * s, pz - Y * s + Z * c
    from scipy.ndimage import map_coordinates
    Xb, Yb, Zb = np.broadcast_arrays((X - ax[0][0]) / V.vox, (Y - lo) / V.vox, (Z - zz[0]) / V.vox)
    d = map_coordinates(D, np.stack([Xb, Yb, np.clip(Zb, 0, len(zz) - 1)]).astype(np.float32), order=1, mode='nearest')
    over = np.maximum(np.maximum(-Zb, Zb - (len(zz) - 1)), 0) * V.vox; d = np.where(over > 0, np.sqrt(np.maximum(d, 0) ** 2 + over ** 2), np.maximum(d, np.maximum(-Zb, Zb - (len(zz) - 1)) * V.vox)).astype(np.float32)
    V._merge((slice(None),) * 3, d, k, op)


def extract(V, half=True):
    """Mesh of the volume; with half, the left side is mirrored so both sides start identical."""
    from skimage.measure import marching_cubes
    d = V.d
    if half:      # the grid starts a few cells right of the middle: rebuild those cells from the left
        i0 = int(round(-V.lo[0] / V.vox)); assert abs(i0 * V.vox + V.lo[0]) < 1e-6; L = d[i0:]; d = np.concatenate([L[:0:-1], L]); lo = V.lo.copy(); lo[0] = -(len(L) - 1) * V.vox
    else: lo = V.lo
    d = np.pad(d, 1, constant_values=1.); v, f, _, _ = marching_cubes(d, 0); v = (v - 1) * V.vox + lo; f = f.astype(np.int64)
    if V._flip(v, f): f = f[:, ::-1]
    return v, f


def split(v, f, extra=()):
    """One round of midpoint subdivision."""
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); key = e[:, 0] * len(v) + e[:, 1]; u, inv = np.unique(key, return_inverse=True); a, b = u // len(v), u % len(v)
    m = inv.reshape(3, -1).T + len(v); g = np.concatenate([np.stack([f[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], f[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], f[:, 2]], 1), m])
    return (np.concatenate([v, (v[a] + v[b]) / 2]), g, *[np.concatenate([x, (x[a] + x[b]) / 2]) for x in extra])


def relax(x, f, it=1, w=.5):
    """Average a per-vertex value (or the positions) with its neighbours."""
    n = len(x); e = f[:, [0, 1, 1, 2, 2, 0, 1, 0, 2, 1, 0, 2]].reshape(-1, 2); cnt = np.bincount(e[:, 0], minlength=n).clip(1).astype(np.float32); y = x.reshape(n, -1).astype(np.float64)
    for _ in range(it): y = (1 - w) * y + w * np.stack([np.bincount(e[:, 0], y[e[:, 1], c], n) for c in range(y.shape[1])], 1) / cnt[:, None]
    return y.reshape(x.shape)


def crease(p, pts, depth, width, ridge=.45, seed=0, taper=.6, wob=.25):
    """A pressed fold along a 3D polyline: displacement along the normal (negative in the fold, a soft roll beside it)."""
    c = catmull(pts, 12); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; t = np.linspace(0, L[-1], max(20, int(L[-1] / (width * .25)))); c = np.stack([np.interp(t, L, c[:, i]) for i in range(3)], 1)
    c = c + (np.stack([noise(c + 31 * q + seed, .8 / width / 6, 2) for q in range(3)], 1) - .5) * width * 2 * wob * 2
    d, i = cKDTree(c).query(p, distance_upper_bound=width * 5); ok = np.isfinite(d); o = np.zeros(len(p)); s = i[ok] / (len(c) - 1); tp = np.sin(np.pi * np.clip(s * .96 + .02, 0, 1)) ** taper
    w = width * (.75 + .5 * noise(p[ok] + seed, 1 / width / 8, 2)); x = d[ok] / w; o[ok] = depth * tp * (-np.exp(-x * x * 1.3) + ridge * np.exp(-(x - 1.9) ** 2 * 1.1)); return o


def darts(p, rad, seed=0):
    """Random points no closer together than rad, which may vary over the surface."""
    t = cKDTree(p); alive = np.ones(len(p), bool); keep = []
    for i in np.random.default_rng(seed).permutation(len(p)):
        if alive[i]: keep.append(i); alive[t.query_ball_point(p[i], rad[i])] = False
    return np.array(keep, int)


def scales(p, n, size, flow, stretch=1.35, lift=.35, dome=.30, groove=.16, seed=0, irregular=.35, k=8):
    """Tile the surface with individual scales.

    p, n: vertices and normals; size: wanted scale width at each vertex (metres); flow: direction the scales point (towards
    the tail). Returns relief (metres along the normal), the scale each vertex belongs to, its edge distance 0..1 and seeds.
    lift raises the trailing edge so rows overlap like shingles; dome rounds each one; groove is the depth between them.
    """
    rng = np.random.default_rng(seed); fl = nrm(flow - n * (flow * n).sum(1, keepdims=True)); sd = np.cross(n, fl)
    s2 = size * (1 + irregular * (noise(p + 5 + seed, 2.2, 2) - .5) * 2 + irregular * rng.normal(0, .18, len(p)))
    ix = darts(p, s2 * .74, seed); sp, ss, sf, sb, sn = p[ix], s2[ix], fl[ix], sd[ix], n[ix]; st = stretch * np.exp(rng.normal(0, .12, len(ix)))
    d, q = cKDTree(sp).query(p, k=k, workers=-1); D = np.empty_like(d)
    for j in range(k): r = p - sp[q[:, j]]; a, b, c = (r * sf[q[:, j]]).sum(1), (r * sb[q[:, j]]).sum(1), (r * sn[q[:, j]]).sum(1); D[:, j] = np.sqrt((a / st[q[:, j]]) ** 2 + (b * np.sqrt(st[q[:, j]])) ** 2 + (c * .7) ** 2) / ss[q[:, j]]
    o = np.argsort(D, 1)[:, :2]; i0 = np.arange(len(p)); d1, d2 = D[i0, o[:, 0]], D[i0, o[:, 1]]; own = q[i0, o[:, 0]]
    edge = sat((d2 - d1) * 1.6); r = p - sp[own]; along = ((r * sf[own]).sum(1) / ss[own] / st[own]).clip(-1, 1); across = ((r * sb[own]).sum(1) / ss[own]).clip(-1, 1)
    body = sstep(0, .30, edge); h = ss[own] * (dome * (1 - (1 - edge) ** 2.2) * .5 + lift * (along * .5) * body + groove * (body - 1) + .05 * np.exp(-(across / .13) ** 2) * body)
    return h, own, edge, dict(p=sp, n=sn, s=ss, f=sf, rnd=rng.random((len(ix), 3)))


def horn_mesh(path, radii, nu=64, step=None, ring=0., ringn=20, ribs=0., flat=1., keel=0., up=(0, 1, 0), seed=0, chip=0., tip=True):
    """A horn, spike, claw or tooth: swept, ringed, ribbed, chipped. Returns vertices, faces and s (0 root .. 1 tip)."""
    c = catmull(np.c_[path, radii], 24); P, R = c[:, :3], c[:, 3]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; step = step or L[-1] / 60; m = max(8, int(L[-1] / step)); t = np.linspace(0, L[-1], m)
    P = np.stack([np.interp(t, L, P[:, i]) for i in range(3)], 1); R = np.maximum(np.interp(t, L, R), 1e-4); T = nrm(np.gradient(P, axis=0)); S = np.empty_like(T); S[0] = nrm(np.cross(T[0], nrm(A(*up))) + 1e-9)
    for i in range(1, m): S[i] = nrm(S[i - 1] - T[i] * (S[i - 1] @ T[i]))
    U = np.cross(S, T); a = np.arange(nu) / nu * 2 * np.pi; s = t / t[-1]; ca, sa = np.cos(a), np.sin(a); g = P[:, None] + (S[:, None] * ca[None, :, None] * flat + U[:, None] * sa[None, :, None]) * R[:, None, None]
    q = g.reshape(-1, 3); nn = nrm(g - P[:, None]).reshape(-1, 3); rr = np.repeat(R, nu); sv = np.repeat(s, nu); av = np.tile(a, m); d = np.zeros(len(q))
    if ring: x = (sv + .012 * (noise(q + seed, 3 / max(radii), 2) - .5)).clip(0) ** .8 * ringn; fr = x % 1; amp = .5 + noise(np.c_[np.floor(x), 0 * x, 0 * x] * .37 + seed, 1, 1); d += rr * ring * amp * (np.minimum(fr / .75, (1 - fr) / .25) - .5) * sstep(1, .72, sv)
    if ribs: d += rr * ribs * (noise(np.stack([ca[None] * 3 + 0 * s[:, None], sa[None] * 3 + 0 * s[:, None], s[:, None] * 1.4 + 0 * ca[None]], -1).reshape(-1, 3) * 1.9 + seed, 1, 3) - .5) * 2
    if keel: d += rr * keel * np.exp(-(((av - np.pi / 2 + np.pi) % (2 * np.pi) - np.pi) / .35) ** 2)
    if chip: x = noise(q + seed * 3.1, .9 / max(radii), 3); d -= rr * chip * sstep(.60, .70, x)
    q = q + nn * d[:, None]; i = np.arange(m - 1)[:, None] * nu; j = np.arange(nu); a0, b0, c0, d0 = i + j, i + (j + 1) % nu, i + nu + (j + 1) % nu, i + nu + j
    f = np.concatenate([np.stack([a0, b0, c0], -1).reshape(-1, 3), np.stack([a0, c0, d0], -1).reshape(-1, 3)]); k = len(q); q = np.vstack([q, P[-1] + T[-1] * R[-1] * (.6 if tip else 0)]); e = (m - 1) * nu
    f = np.concatenate([f, np.stack([e + j, e + (j + 1) % nu, np.full(nu, k)], -1)]); sv = np.r_[sv, 1.]
    if np.einsum('ij,ij->', np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), np.vstack([nn, T[-1]])[f[:, 0]]) < 0: f = f[:, ::-1]
    return q, f, sv


class Parts:
    """Collects separate solid pieces of one material into a single mesh with per-vertex s and a random value."""
    def __init__(s): s.v, s.f, s.s, s.r, s.o, s.c = [], [], [], [], [], 0
    def add(s, q, f, t, r): s.v.append(q); s.f.append(f + s.c); s.s.append(t); s.r.append(np.full(len(q), r)); s.o.append(np.tile(q[t <= max(t.min(), .04) + 1e-6].mean(0), (len(q), 1))); s.c += len(q)      # o: the piece's root, so it can ride the skin as one solid
    def both(s, q, f, t, r, wob=None): s.add(q, f, t, r); s.add(q * [-1, 1, 1], f[:, ::-1], t, (r * 7.13 + .31) % 1)
    def get(s): return np.concatenate(s.v), np.concatenate(s.f), np.concatenate(s.s), np.concatenate(s.r), np.concatenate(s.o)
