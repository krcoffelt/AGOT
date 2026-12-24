"""Hair as real strands: brows, lashes, down, beards, and scalp styles that follow the skull and end in braids."""
from face import *


def material_mix(name, shades, rough=.30):
    """shades: [(share, melanin, redness)] or, for hair with no warmth left in it, [(share, (r, g, b))] -> [(share, material)]"""
    out = []
    for i, (w, m, *r) in enumerate(shades):
        x = hair_mat(f'{name}{i}', .5 if r == [] else m, r[0] if r else 0, rough, .5)
        if not r: b = next(n for n in x.node_tree.nodes if n.type == 'BSDF_HAIR_PRINCIPLED'); b.parametrization = 'COLOR'; b.inputs['Color'].default_value = (*m, 1)
        out.append((w, x))
    return out


def lay(name, q, mats, rng, r=(.000048, .00007), key=None, tip=.00001):
    """Curves in several colours. key (one value per strand, 0..1) keeps neighbouring strands alike, so grey comes in streaks."""
    u = rng.uniform(0, 1, len(q)); u = u if key is None else sat(.45 * u + .55 * key); order = np.argsort(np.argsort(u)) / max(1, len(q)); lo = 0.; tot = sum(w for w, _ in mats)
    for i, (w, m) in enumerate(mats):
        hi = lo + w / tot; pick = (order >= lo) & (order < hi + 1e-9 * (i == len(mats) - 1) + 0); lo = hi
        if pick.any(): curves(f'{name}{i}', None, B(q[pick]), rng.uniform(*r, pick.sum()), tip, m)


# ------------------------------------------------------------------ face hair
def brows(s, mats):
    X, Y, Z = s.v.T; ax = np.abs(X); b = s.look.get('brow', {}); lift, thick, dens = b.get('lift', 0), b.get('thick', 1.), b.get('density', 1.)
    crest = lambda x: EYE + .0180 + lift + .0050 * (1 - (x - .30) ** 2) - .0030 * sstep(.35, 1, x) - b.get('frown', 0) * sstep(0, -1, x)
    bx = (ax - .0320) / .0215; w = .0044 * thick * (1 - .60 * sstep(-.3, 1, bx)); m = bell(Y - crest(bx), w) * sstep(1.08, .86, np.abs(bx)) * sstep(.05, .07, Z) * (np.abs(s.scar) < .0002)
    n = int(1500 * dens * s.hair); p, nn, _ = scatter(s.v, s.f, m ** 1.5, n, s.rng); sg = np.sign(p[:, 0]); x = (np.abs(p[:, 0]) - .032) / .0215
    d = nrm(nn * .30 + np.c_[sg * (.30 + .65 * sstep(-1, -.35, x)), .95 - 1.15 * sstep(-1., .05, x) - .3 * np.sign(p[:, 1] - crest(x)) * sstep(-.7, 0, x), 0 * x]); L = s.rng.uniform(.0055, .0105, n) * (1 - .3 * sstep(.3, 1, x)) * b.get('length', 1.)
    lay('brow', grow(p - nn * .0004, nn, d, L, 7, s.rng, grav=.15, wob=.3, clump=.3, clumpn=9), mats, s.rng, (.000055, .00008))


def lashes(s, mat, upper=170, length=1.):
    for k, (c, R) in s.eye.items():
        near = np.where((np.linalg.norm(s.v - c, axis=1) < R + .0022) & (s.v[:, 2] > c[2] + .002))[0]
        for up in (1, -1):
            b = near[(s.v[near, 1] - c[1]) * up > -.0035]; root = []
            for x in np.linspace(c[0] - R * .82, c[0] + R * .82, 46):
                h = b[np.abs(s.v[b, 0] - x) < .0007]
                if len(h) < 3: continue
                r = np.linalg.norm(s.v[h] - c, axis=1); h = h[r < r.min() + .0011]; root.append(s.v[h[np.argmin(s.v[h, 1] * up)]])
            if len(root) < 5: continue
            root = np.array(root); m = upper if up > 0 else upper // 2; t = np.sort(s.rng.uniform(0, len(root) - 1.01, m)); i = t.astype(int); q0 = root[i] * (1 - (t - i))[:, None] + root[i + 1] * (t - i)[:, None]
            d = nrm(np.c_[(q0[:, 0] - c[0]) / R * .75 + .25 * k * (up > 0), np.full(m, -.05 * up), np.ones(m)]); L = length * (s.rng.uniform(.0062, .0092, m) if up > 0 else s.rng.uniform(.0032, .0052, m)); q = np.zeros((m, 7, 3)); q[:, 0] = q0
            for z in range(1, 7): d = nrm(d + A(0, .24 * up, 0) + s.rng.normal(0, .03, (m, 3))); q[:, z] = q[:, z - 1] + d * (L / 6)[:, None]
            curves('lash', None, B(q), .000045, .000006, mat)


def down(s, mat, n=20000):
    fr = sstep(.02, .06, s.v[:, 2]); p, nn, _ = scatter(s.v, s.f, fr * (1 - s.lip) * (1 - s.socket * .8) * (s.v[:, 1] > 1.5) + 1e-9, int(n * s.hair), s.rng)
    curves('down', None, B(grow(p, nn, nrm(nn * .6 + A(0, -.7, 0) + np.c_[p[:, 0] * 8, 0 * p[:, 0], 0 * p[:, 0]]), s.rng.uniform(.0008, .0022, len(p)), 4, s.rng)), .0000085, .000004, mat)


# ------------------------------------------------------------------ scalp
class Scalp:
    """The skull as a radius for every direction, so strands can be combed over it."""
    C = A(0, 1.690, -.004)

    def __init__(s, face, cover=None):
        s.F = face; from mathutils.bvhtree import BVHTree; from mathutils import Vector
        t = BVHTree.FromPolygons(face.v.tolist(), face.f.tolist()); s.nb, s.na = 60, 120; el = np.linspace(-np.pi / 2, np.pi / 2, s.nb); az = np.arange(s.na) / s.na * 2 * np.pi; R = np.zeros((s.nb, s.na))
        for i, e in enumerate(el):
            for j, a in enumerate(az): d = A(np.cos(e) * np.sin(a), np.sin(e), np.cos(e) * np.cos(a)); h = t.ray_cast(Vector(s.C), Vector(d), .3); R[i, j] = h[3] if h[0] is not None else np.nan
        for i in range(s.nb):
            ok = ~np.isnan(R[i]); R[i] = np.interp(az, az[ok], R[i][ok], period=2 * np.pi) if ok.any() else np.nan
        ok = ~np.isnan(R[:, 0]); R[~ok] = R[ok][0]; s.R = gaussian_filter(R, (1.6, 1.6), mode=('nearest', 'wrap'))

    def rad(s, d):
        e = (np.arcsin(np.clip(d[..., 1], -1, 1)) / np.pi + .5) * (s.nb - 1); a = (np.arctan2(d[..., 0], d[..., 2]) / (2 * np.pi) % 1) * s.na
        i = np.clip(e.astype(int), 0, s.nb - 2); fe = e - i; j = a.astype(int) % s.na; k = (j + 1) % s.na; fa = a - np.floor(a); R = s.R
        return (R[i, j] * (1 - fa) + R[i, k] * fa) * (1 - fe) + (R[i + 1, j] * (1 - fa) + R[i + 1, k] * fa) * fe

    def comb(s, p, gather, k=18, body=.012, via=None, seed=0, spread=.007, tight=1.0):
        """Strands from roots p over the skull to a gather point. via(d0) may return a direction to bend each path through."""
        rng = np.random.default_rng(seed); n = len(p); d0 = nrm(p - s.C); g = np.broadcast_to(gather, (n, 3)); dg = nrm(g - s.C); t = np.linspace(0, 1, k)[None, :, None]
        if via is None: ang = np.arccos(np.clip((d0 * dg).sum(1), -1, 1))[:, None, None]; d = (np.sin((1 - t) * ang) * d0[:, None] + np.sin(t * ang) * dg[:, None]) / np.maximum(np.sin(ang), 1e-3)
        else: m = nrm(via(d0)); d = (1 - t) ** 2 * d0[:, None] + 2 * t * (1 - t) * m[:, None] * 1.15 + t ** 2 * dg[:, None]
        d = nrm(d); r = s.rad(d); lay_ = rng.uniform(0, 1, n) ** .7; side = nrm(np.cross(d0, dg)); lane = (p * side).sum(1); ridge = noise(np.c_[p[:, 0] * 1.0, p[:, 1], p[:, 2]] + seed, 85, 2)
        rise = np.minimum(1, t[..., 0] * 5) ** .7; off = .0008 + body * rise * (.25 + .75 * lay_[:, None]) * (1 + .55 * ridge[:, None]) ; end = np.linalg.norm(g - s.C, axis=1)[:, None]; tail = sstep(.72, 1., t[..., 0])
        q = s.C + d * ((r + off) * (1 - tail) + end * tail)[..., None]; j = rng.normal(0, 1, (n, 3)); j -= dg * (j * dg).sum(1, keepdims=True); q = q + j[:, None] * spread * tail[..., None] * .55
        w = rng.normal(0, 1, (n, 3)); ph = rng.uniform(0, 6.28, (n, 1)); q += (w[:, None] * np.sin(ph + t[..., 0] * 7)[..., None]) * .0011 * rise[..., None] * tight
        # neighbours cling into locks
        c = rng.choice(n, max(1, n // 45), False); own = c[cKDTree(p[c]).query(p)[1]]; cl = (t ** .8) * rng.uniform(.25, .80, (n, 1, 1)) * (1 - tail[..., None]); q = q * (1 - cl) + (q[own] + (rng.normal(0, .0011, (n, 3)))[:, None]) * cl
        # and locks part from each other: each sits a little higher, lower or to one side of the next
        g2 = rng.choice(n, max(1, n // 260), False); lock = cKDTree(p[g2]).query(p)[1]; high, slip = rng.normal(0, 1, len(g2))[lock][:, None], rng.normal(0, 1, len(g2))[lock][:, None]; swell = (np.sin(np.pi * np.clip(t[..., 0] * 1.15, 0, 1)) * tight ** .5); q = q + d * (swell * high * body * .16)[..., None] + side[:, None] * (swell * slip * .0032)[..., None]; q += (q[g2[lock]] - q) * (.38 * swell)[..., None]
        q[:, 0] = p - d0 * .0008; return q


def frame_along(C, out):
    T = nrm(np.gradient(C, axis=0)); N = nrm(out - T * (out * T).sum(1, keepdims=True)); return T, N, np.cross(T, N)


def braid(C, out, R, mats, core, rng, n=1500, pitch=4.6, loose=.10, name='braid', phase=0.):
    """Three locks woven along centreline C (m,3) with outward normals; R (m,) is the half width."""
    m = len(C); T, N, S = frame_along(C, out); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; ph = np.r_[0, np.cumsum(2 * np.pi * np.diff(L) / (pitch * (R[1:] + R[:-1]) / 2))] + phase
    for j in range(3):
        f = ph + j * 2 * np.pi / 3; X, Y = .56 * R * np.sin(f), .40 * R * np.sin(2 * f); c = C + S * X[:, None] + N * Y[:, None]; t, nn, ss = frame_along(c, N)
        a = rng.uniform(0, 2 * np.pi, n); r = np.sqrt(rng.uniform(.25, 1, n)); tw = .35 * np.sin(np.linspace(0, m * .15, m)); ca, sa = np.cos(a[:, None] + tw), np.sin(a[:, None] + tw); w = .50 * R * (1 + .07 * rng.normal(size=(n, 1))); wob = noise(np.c_[np.repeat(a * 3, m), np.tile(L * 40, n), np.repeat(r * 5, m)], 1.4, 2).reshape(n, m)
        q = c[None] + ss[None] * (ca * r[:, None] * w * .92 * (1 + loose * wob))[..., None] + nn[None] * (sa * r[:, None] * w * .74 * (1 + loose * wob))[..., None]; stray = rng.uniform(0, 1, n) < .035; q[stray] += (nn[None] * (np.abs(wob[stray]) * R * .55)[..., None] + ss[None] * (wob[stray] * R * .5)[..., None])
        lay(f'{name}{j}_', q, mats, rng, (.00005, .00007), key=np.full(n, rng.uniform(.2, .8)), tip=.00004)
        sweep(f'{name}core{j}', c, nn, np.array([np.c_[np.cos(np.arange(10) / 10 * 2 * np.pi) * x * .42, np.sin(np.arange(10) / 10 * 2 * np.pi) * x * .33] for x in R]), core)
    return C[-1], T[-1], N[-1]


def cord(c, T, N, r, mat, turns=5, wire=.0017, name='tie'):
    """Cord wound round the hair at c."""
    S = np.cross(T, N); a = np.linspace(0, turns * 2 * np.pi, turns * 28); o = S * np.cos(a)[:, None] * 1.08 + N * np.sin(a)[:, None] * .92; sweep(name, c + o * r + T * ((a / (2 * np.pi) - turns / 2) * wire * 1.75)[:, None], o, circ(wire, 9), mat)


def tuft(c, T, N, R, L, mats, rng, n=1400, name='tuft'):
    """The loose end below the tie."""
    S = np.cross(T, N); a, r = rng.uniform(0, 6.28, n), np.sqrt(rng.uniform(0, 1, n)); u = np.linspace(0, 1, 12)[None, :, None]; ln = L * rng.uniform(.45, 1., (n, 1, 1)); e = (S * np.cos(a)[:, None] + N * np.sin(a)[:, None] * .8) * (r * R)[:, None]; bulge = .62 + .75 * np.sin(np.minimum(u * 1.9, np.pi * .75)) * (1 - .55 * u)
    q = c + T * (u * ln) + e[:, None] * bulge + rng.normal(0, .0016, (n, 1, 3)) * u ** 2 + A(0, -.010, 0) * u ** 2; lay(name, q, mats, rng, (.00005, .00007))


def strays(s, sc, roots, L, dirs, mats, k=16, grav=1.6, wob=.5, name='stray', clump=.35):
    q = grow(roots, nrm(roots - sc.C), nrm(dirs), L, k, s.rng, grav=grav, wob=wob, clump=clump, clumpn=12); d = q - sc.C; r = np.linalg.norm(d, axis=2); u = d / r[..., None]; low = q[..., 1] < 1.62; need = sc.rad(u) + .0022; q = np.where(((r < need) & ~low)[..., None], sc.C + u * need[..., None], q); lay(name, q, mats, s.rng, (.00004, .00006))


def chest_front(y): return np.interp(y, [1.10, 1.25, 1.33, 1.40, 1.45, 1.50, 1.56], [.190, .195, .190, .165, .125, .070, .030])


def long_beard(s, mats, n=52000, chin=.21, cheek=.045, moustache=.075, reach=chest_front):
    """A full beard lying on the chest: long at the chin, shorter up the cheeks, moustache falling over it."""
    X, Y, Z = s.v.T; ax = np.abs(X); m = s.mouth; mask = s.beard_mask(); must = bell(X, .036) * sstep(m + .005, m + .010, Y) * sstep(m + .027, m + .019, Y) * sstep(.075, .088, Z); soul = 1 - .45 * bell(ax - .018, .006) * bell(Y - m + .012, .006)
    p, nn, _ = scatter(s.v, s.f, np.clip(mask - must, 0, 1) * soul, int(n * s.hair), s.rng); ctr = bell(p[:, 0], .044) * sstep(m + .010, m - .022, p[:, 1]); L = (cheek + (chin - cheek) * ctr ** .8) * s.rng.uniform(.45, 1.08, len(p)); d = nrm(nn * .55 + np.c_[-p[:, 0] * 5, -.75 + 0 * p[:, 0], .10 + .25 * ctr])
    q = grow(p - nn * .0006, nn, d, L, 18, s.rng, grav=2.0, wob=.55, clump=.90, clumpn=95); wave = np.linspace(0, 1, 18)[None] ** 1.3; lock = noise(p * A(1, .35, 1) + 13, 55, 2); L *= .62 + .85 * lock; ph = noise(p + 4, 45, 2) * 9; q[..., 0] += .009 * np.sin(wave * 13 + ph[:, None]) * wave * (L / chin)[:, None]; q[..., 0] *= 1 - .22 * wave * ctr[:, None]
    need = reach(q[..., 1]) + .012 + .020 * s.rng.uniform(0, 1, (len(p), 1)); k = .010; low = sstep(1.60, 1.50, q[..., 1]); q[..., 2] += low * (k * np.logaddexp(q[..., 2] / k, need / k) - q[..., 2]); lay('beard', q, mats, s.rng, (.00005, .000085), key=sat(.5 + 1.2 * noise(p + 9, 30, 2) - .5 * ctr))
    whiskers(s, mats, moustache)


def long_hair(s, sc, mats, n=30000, body=.007, fall=.10, part=1.30, seed=3):
    """Loose hair combed off the brow, tucked behind the face and falling past the collar."""
    h = s.hairline(); rng = s.rng; p, nn, _ = scatter(s.v, s.f, sstep(-.006, .018, h) ** 1.4 * (.55 + .45 * sstep(-.3, .3, noise(s.v, 40, 2))), int(n * s.hair), rng); a = np.arctan2(p[:, 0], p[:, 2] + .01); a = np.where(np.abs(p[:, 0]) < .012, a + rng.normal(0, .5, len(p)), a); a = np.sign(a) * (part + (np.pi - part) * np.clip(np.abs(a) / np.pi, 0, 1) ** .9); r = rng.uniform(.098, .120, len(p)); g = np.stack([np.sin(a) * r, 1.535 + rng.normal(0, .008, len(p)), np.cos(a) * r * .95 - .022], -1)
    over = lambda d: nrm(d * A(1.1, .5, .3) + np.c_[.55 * np.sin(a), .02 + 0 * a, -.35 + .25 * np.cos(a)]); q = sc.comb(p, g, k=16, body=body, via=over, seed=seed, spread=.008); d = nrm(q[:, -1] - q[:, -2] + A(0, -.02, 0)); lock = noise(p + 21, 32, 2); L = fall * rng.uniform(.4, 1.1, len(p)) * (.6 + .9 * lock); w = grow(q[:, -1], nn, d, L, 10, rng, grav=2.0, wob=1.1, clump=.72, clumpn=60); t = np.linspace(0, 1, 16)[None]; q[..., 0] += .007 * np.sin(t * 8 + lock[:, None] * 14) * t; q[..., 2] += .006 * np.sin(t * 7 + lock[:, None] * 19) * t; w += q[:, -1:] - w[:, :1]
    lie = .112 + .55 * np.maximum(1.50 - w[..., 1], 0); f = np.hypot(w[..., 0], w[..., 2] + .025); k = np.maximum(1, lie / np.maximum(f, 1e-3)); w[..., 0] *= k; w[..., 2] = (w[..., 2] + .025) * k - .025; lay('comb', np.concatenate([q, w[:, 1:]], 1), mats, rng, (.00005, .00008), key=sat(.5 + 1.1 * noise(p + 5, 24, 2)))


def whiskers(s, mats, length, n=5200):
    """A moustache falling to either side of the mouth."""
    X, Y, Z = s.v.T; m = s.mouth; must = bell(X, .036) * sstep(m + .005, m + .010, Y) * sstep(m + .027, m + .019, Y) * sstep(.075, .088, Z)
    p, nn, _ = scatter(s.v, s.f, must, int(n * s.hair), s.rng); sg = np.sign(p[:, 0]); far = np.abs(p[:, 0]) / .03; q = grow(p - nn * .0006, nn, nrm(nn * .55 + np.c_[sg * (.14 + .9 * far), -.65 + 0 * far, 0 * far]), length * s.rng.uniform(.5, 1.05, len(p)), 14, s.rng, grav=1.7, wob=.4, clump=.6, clumpn=30); lay('moust', q, mats, s.rng, (.00005, .00008))
