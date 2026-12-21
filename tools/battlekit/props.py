"""The ruined sea-bridge and the wrecks at Gullmarch Strand. Original designs.

  python props.py <out dir>

Pieces share two tiling materials, sea-worn masonry and grey timber, with shade, algae and silt in vertex colour.
Bridge pieces join on a 24 m bay: put a pier at every bay and a span between two piers. Origins sit on the sand.
"""
import sys, os, json
from kit import *

FINE = .6 if '--hero' in sys.argv else 1.0; DECK, BAY, HALF = 11.0, 24.0, 3.6      # road height, pier spacing, half the road's width

def stone_mesh(V, tris, seed=0):
    v, f = V.mesh(); v, f = reduce(v, f, tris); t = v[f]; fn = nrm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])); ax = np.abs(fn * [1, .9, 1]).argmax(1); cor = f.reshape(-1); A3 = np.repeat(ax, 3); key = cor * 3 + A3; uq, first, inv = np.unique(key, return_index=True, return_inverse=True); vi, a = cor[first], A3[first]; p = v[vi]
    uv = np.where((a == 0)[:, None], p[:, [2, 1]], np.where((a == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]])) / 4.0; uv[:, 1] *= -1; g = V.grad(p, V.vox * 1.3); fn_s = smooth_normals(p, inv.reshape(-1, 3)); n = nrm(g * .55 + fn_s * .75); ao = np.ones(len(p))
    for d, k in ((.35, .4), (1.0, .4), (2.4, .4)): ao -= k * sat((d - np.minimum(V.at(p + g * d), d)) / d) * .8
    N = noise(p + seed, .22, 4); wet = sstep(4.6, 2.4, p[:, 1] + 3 * (N - .5)); weed = sstep(3.0, 1.0, p[:, 1] + 3.5 * (N - .5)) * sstep(.42, .55, noise(p + 8, .9, 3)); c = np.ones((len(p), 3)) * mix(.72, 1, noise(p + 3, .5, 3))[:, None]; c = mix(c, A(.50, .47, .42), wet[:, None]); c = mix(c, A(.26, .33, .13), (.85 * weed)[:, None]); c = mix(c, A(.62, .66, .42), (sstep(.55, .75, noise(p + 50, .8, 3)) * sstep(.4, .9, n[:, 1]) * .6)[:, None]); c *= ao.clip(.2, 1)[:, None]
    M = Mesh(); M.add(p, n, uv, inv.reshape(-1, 3), 0); M.color = c; return M

def whole(V):
    """Drop anything a cut left hanging in the air."""
    from scipy.ndimage import label
    l, n = label(V.d < 0); big = np.bincount(l.ravel())[1:].argmax() + 1; V.d[(l > 0) & (l != big)] = .5; return V

def plank(pts, ups, w, t, u0):
    """Square-edged timber: w across, t thick, grain along its length."""
    pts, ups = np.array(pts, float), np.array(ups, float); T = nrm(np.gradient(pts, axis=0)); S_ = nrm(np.cross(T, ups)); U = np.cross(S_, T); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))] / 3; m = len(pts); P, N, UV, F = [], [], [], []; o = 0
    for a, b, n, ln in ((S_ * t + U * w, S_ * t - U * w, S_, w), (S_ * t - U * w, -S_ * t - U * w, -U, t), (-S_ * t - U * w, -S_ * t + U * w, -S_, w), (-S_ * t + U * w, S_ * t + U * w, U, t)):
        P += [pts + a, pts + b]; N += [n, n]; UV += [np.c_[np.full(m, u0), s], np.c_[np.full(m, u0 + ln), s]]; i = np.arange(m - 1) + o; F += [np.c_[i, i + m, i + 1], np.c_[i + 1, i + m, i + m + 1]]; o += 2 * m
    for e, sg in ((0, -1), (m - 1, 1)): c = [pts[e] + S_[e] * t * x + U[e] * w * y for x, y in ((1, 1), (1, -1), (-1, -1), (-1, 1))]; P.append(np.array(c)); N.append(np.tile(T[e] * sg, (4, 1))); UV.append(np.array([[u0, 0], [u0 + w, 0], [u0 + w, t], [u0, t]])); F.append(np.array([[o, o + 1, o + 2], [o, o + 2, o + 3]])); o += 4
    P, N, UV, F = map(np.concatenate, (P, N, UV, F)); fl = np.einsum('ij,ij->i', np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), N[F[:, 0]]) < 0; F[fl] = F[fl][:, ::-1]; return P, N, UV, F

def bites(V, pts, k=.12):
    for c, r in pts: V.ell(c, r, k, op='cut')

def pier(broken=False):
    h = DECK + 1.1; V = Volume((-6.6, -1.5, -4.6), (6.6, h + .6, 4.6), .15 * FINE); V.box((0, 3.2, 0), (4.1, 5.0, 2.1), .08); V.box((0, .1, 0), (5.0, 1.0, 2.7), .12)
    for s in (1, -1): V.box((s * 4.0, 2.4, 0), (1.5, 4.2, 1.5), .1, rot=np.array([[.7071, 0, .7071], [0, 1, 0], [-.7071, 0, .7071]])); V.ell((s * 4.0, 6.4, 0), (1.9, 1.2, 1.9), .1)      # cutwaters against the tide
    V.box((0, 7.75, 0), (4.4, .2, 2.4), .06); V.box((0, 9.4, 0), (3.9, 1.7, 1.9), .06); V.box((0, DECK - .15, 0), (4.0, .3, 3.4), .05)
    for s in (1, -1): V.box((s * 3.75, DECK + .6, 0), (.28, .62, 3.4), .06)
    r = np.random.default_rng(4); bites(V, [((s * 4.2, y, z), r.uniform(.25, .6, 3)) for s in (1, -1) for y, z in ((10.9, 1.8), (7.4, -2.2), (3.0, 1.9), (5.5, -1.5))])
    if broken: Rm = np.array([[.94, -.34, 0], [.34, .94, 0], [0, 0, 1]]); V.box(A(-.4, 9.3, 0) + Rm[:, 1] * 6, (12, 6, 12), .05, .25, rot=Rm, op='cut'); [V.box((0, 12.3, s * 4.4), (6, 2.2, 2.1), .05, .2, op='cut') for s in (1, -1)]; bites(V, [((r.uniform(-4, 4), r.uniform(7.6, 10), r.uniform(-2.5, 2.5)), r.uniform(.6, 1.5, 3)) for _ in range(12)], .2)
    return V

def span(broken=0):
    L = BAY / 2 - 1.7; V = Volume((-5, 2, -L - .8), (5, DECK + 2.2, L + .8), .15 * FINE); V.box((0, 7.6, 0), (HALF, 3.4, L + .3), .05)
    Z = (V.lo[2] + V.vox * np.arange(V.n[2]))[None, None]; Y = (V.lo[1] + V.vox * np.arange(V.n[1]))[None, :, None]; X = np.abs(V.lo[0] + V.vox * np.arange(V.n[0]))[:, None, None]; R = 9.3; arch = np.hypot(Z, (Y - 1.1) * 1.06) - R; ring = np.maximum(np.maximum(np.abs(arch - .35) - .35, X - HALF - .14), 4 - Y - 1.6); V.d = np.minimum(np.maximum(V.d, -arch), np.maximum(ring, np.abs(Z) - L - .3)).astype(np.float32)      # barrel vault with a proud ring of voussoirs
    V.box((0, DECK - .15, 0), (HALF + .25, .2, L + .3), .05)
    for s in (1, -1): V.box((s * (HALF - .05), DECK + .6, 0), (.26, .62, L + .3), .05); [V.box((s * (HALF - .05), DECK + .75, z_), (.34, .8, .3), .05) for z_ in (-7.5, -2.5, 2.5, 7.5)]
    r = np.random.default_rng(9 + broken); bites(V, [((s * 3.7, DECK + 1.1, r.uniform(-9, 9)), r.uniform(.35, 1.2, 3)) for s in (1, -1) for _ in range(4)])
    if broken: V.box((0, 8, L + 1.5 - 3.0), (8, 8, 8.2), .05, .2, rot=np.array([[1, 0, 0], [0, .94, -.34], [0, .34, .94]]), op='cut'); bites(V, [((x, r.uniform(8.5, 11.6), r.uniform(-5.6, -3.2)), (r.uniform(.5, 1.1), r.uniform(.5, 1.3), r.uniform(.6, 1.5))) for x in np.linspace(-3.6, 3.6, 9)], .15)
    return V

def rubble(seed, n=9, ext=3.4):
    r = np.random.default_rng(seed); V = Volume((-ext - 1.6, -1.2, -ext - 1.6), (ext + 1.6, 3.4, ext + 1.6), .09 * FINE)
    for i in range(n):
        q = r.normal(size=4); q /= np.linalg.norm(q); x, y, z, w = q; Rm = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]); a, d = r.uniform(0, 6.28), ext * math.sqrt(r.uniform(0, 1)); h = A(r.uniform(.45, 1.1), r.uniform(.3, .6), r.uniform(.4, .8)); V.box((math.cos(a) * d, r.uniform(-.1, .7) * (1.3 - d / ext), math.sin(a) * d), h, .08, .03, Rm)
    return V

def wreck(L, B, H, seed, planked):
    """Clinker-built hull lying in the sand: keel, ribs and whatever planking the sea has left."""
    r = np.random.default_rng(seed); M = Mesh(); cols = []
    def beam(pts, w, t, up, sides=4):
        u0 = r.uniform(0, 1)
        if sides > 4: pts = np.array(pts, float); p, n, u, f, _ = tube(pts, np.full(len(pts), w), 12, (u0, 0, u0 + .5, np.linalg.norm(pts[-1] - pts[0]) / 3), up=up)
        else: p, n, u, f = plank(pts, up if np.ndim(up) == 2 else [up] * len(pts), w, t, u0)
        M.add(p, n, u, f, 0); k = r.uniform(.6, 1.05); N = noise(p, .6, 3); cols.append(mix(np.ones((len(p), 3)) * k, A(.24, .27, .15), (sstep(1.2, .1, p[:, 1] + 1.2 * (N - .5)) * .8)[:, None]))
    half = lambda z: B * max(0., 1 - abs(z / (L * .52)) ** 2.6) ** .75; sheer = lambda z: H * (1 + .62 * abs(z / (L * .5)) ** 2.6); keel = lambda z: .55 * H * max(0, abs(z / (L * .5)) - .72) ** 1.5 * 5
    def sec(z, a): b, y0, y1 = half(z), keel(z), sheer(z); return A(b * math.sin(a * math.pi / 2) ** .62, y0 + (y1 - y0) * (1 - math.cos(a * math.pi / 2)) ** .9, z)
    zs = np.linspace(-L * .5, L * .5, 15); beam([(0, keel(z) - .1, z) for z in zs] + [(0, sheer(L * .5) + .9, L * .56)], .17, .22, (1, 0, 0)); beam([(0, keel(-L * .5), -L * .5), (0, sheer(L * .5) * .8, -L * .54)], .16, .2, (1, 0, 0))
    for z in np.arange(-L * .44, L * .45, .72):
        for s in (1, -1): top = float(np.clip(r.normal(.95 if s > 0 else .72, .16), .3, 1.06)); beam([sec(z, a) * A(s, 1, 1) * A(.97, 1, 1) + A(0, r.normal(0, .008), 0) for a in np.linspace(.02, top, 7)], .085, .10, (0, 0, 1))
    for s in (1, -1):
        for i in range(9):
            a = .10 + i * .098; z0 = -L * .47; keep = planked if s > 0 else planked * .72
            while z0 < L * .46:
                ln = r.uniform(2.2, 4.6); z1 = min(z0 + ln, L * .47)
                if r.random() < keep * (1.15 - .06 * i) and z1 - z0 > .8: zz = np.linspace(z0, z1, 8); m_ = A(s, 1, 1); tg = [nrm((sec(z, min(a + .05, 1)) - sec(z, a - .05)) * m_) for z in zz]; spring = r.random() ** 5 * .35; beam([sec(z, min(a, 1)) * m_ * A(1.03, 1, 1) + A(s * spring * q * q, 0, 0) for z, q in zip(zz, np.linspace(0, 1, 8))], .5 * np.linalg.norm(sec((z0 + z1) / 2, a + .055) - sec((z0 + z1) / 2, a - .055)), .022, tg)
                z0 = z1 + .02
    for z in np.arange(-L * .3, L * .34, 2.1):
        if r.random() < .6: y = mix(keel(z), sheer(z), .62); b = half(z) * .93; beam([(-b, y, z), (0, y + .05, z), (b * r.uniform(.2, 1), y, z)], .1, .12, (0, 0, 1))
    beam([(0, .1, .6), (.15, 2.4, .45), (.4, 4.6 * H / 1.8, .2)], .17, .17, (0, 0, 1), 7); beam([(B * 1.2, .12, -2), (B * 1.9, .2, 2.5), (B * 2.3, .16, 6)], .13, .13, (0, 1, 0), 7)
    # heel it over and sink it
    c, s = math.cos(.24), math.sin(.24); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(.05), -math.sin(.05)], [0, math.sin(.05), math.cos(.05)]]); M.p = [p @ R.T - A(0, .38 * H, 0) for p in M.p]; M.n = [n @ R.T for n in M.n]; M.color = np.concatenate(cols); return M

def tiles(sz=1024):
    """Seamless masonry (4 m tile) and weathered timber."""
    y, x = np.meshgrid(np.arange(sz) / sz, np.arange(sz) / sz, indexing='ij'); T = 2 * np.pi
    def tn(f, o=5, ax=1., seed=0):      # periodic noise: sums of random waves
        r = np.random.default_rng(seed); F = np.fft.fft2(r.normal(size=(sz, sz))); ky, kx = np.meshgrid(np.fft.fftfreq(sz) * sz, np.fft.fftfreq(sz) * sz, indexing='ij'); k = np.hypot(kx, ky * ax); a = np.where(k > 0, 1 / np.maximum(k, f) ** 1.7, 0) * (k > f * .4); z = np.fft.ifft2(F * a).real; return (z / z.std()) * .16 + .5
    rows = 9; r = np.random.default_rng(2); X, Y = x + .006 * (tn(5, seed=1) - .5) * 4, (y + .005 * (tn(5, seed=2) - .5) * 4) % 1; ri = np.floor(Y * rows).astype(int) % rows; edge = np.zeros_like(x); bid = np.zeros_like(x); dist = np.full_like(x, 9.)
    for i in range(rows):
        cuts = np.sort((np.cumsum(r.uniform(.16, .31, 5)) + r.random()) % 1); m = ri == i; xx = X[m] % 1; j = np.searchsorted(cuts, xx) % 5; lo = np.where(xx < cuts[0], cuts[-1] - 1, cuts[(j - 1) % 5]); lo = np.where(xx >= cuts[-1], cuts[-1], lo); hi = np.where(xx >= cuts[-1], cuts[0] + 1, cuts[j]); fy = Y[m] * rows % 1; dist[m] = np.minimum(np.minimum(xx - lo, hi - xx), np.minimum(fy, 1 - fy) / rows); bid[m] = i * 5 + j
    tb = r.random(rows * 5 + 5); big, fine, pit = tn(3, seed=3), tn(30, seed=4), tn(70, seed=5); d = dist + .006 * (fine - .5) * 1.5; b = sstep(.001, .013, d); B_ = tb[bid.astype(int)]; h = b * (1 + .35 * B_) * 9 + 7 * (fine - .5) + 3 * (pit - .5) + 9 * (big - .5) - 6 * sstep(.66, .8, tn(18, seed=6)); c = mix(A(.20, .185, .16), A(.43, .40, .345), sat(B_ * .8 + .5 * (big - .2))[..., None]) * mix(.62, 1.25, sat(fine))[..., None]; c = mix(A(.085, .078, .066), c, sat(b + .1)[..., None]); c = mix(c, A(.52, .50, .44), (sstep(.62, .78, tn(8, seed=8)) * .45)[..., None]); ro = np.clip(.86 - .2 * (fine - .5), .5, 1)
    def fin(c, h, ro): h = h * sz / 1024; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2; n = nrm(np.stack([-gx, gy, np.ones_like(h) * 1.2], -1)); s8 = ((1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055).clip(0, 1) * 255).astype(np.uint8); o = np.stack([np.ones_like(ro), ro, 0 * ro], -1); return img_bytes(s8, 87), img_bytes(((n * .5 + .5) * 255).astype(np.uint8), 87), img_bytes((o * 255).astype(np.uint8), 85)
    g = tn(40, ax=.07, seed=11); g2 = tn(110, ax=.03, seed=12); crack = sstep(.70, .80, tn(26, ax=.05, seed=13)); w = mix(A(.12, .095, .07), A(.40, .36, .30), sat(g)[..., None]) * mix(.7, 1.2, sat(g2))[..., None] * mix(1, .3, crack)[..., None]; return fin(c, h, ro), fin(w.transpose(1, 0, 2), (9 * g + 5 * g2 - 9 * crack).T, np.clip(.88 - .15 * g, .5, 1).T)      # grain runs along v

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); HI = '--hero' in sys.argv; st, wd = tiles(4096 if HI else 1024); mats = [dict(name='masonry', color=st[0], normal=st[1], orm=st[2]), dict(name='timber', color=wd[0], normal=wd[1], orm=wd[2])]; info = []
    def save(name, make, mi, lods):
        lods = (40000, *lods) if HI and lods[0] else lods
        ms = [(f'lod{i}', make(t), 0) for i, t in enumerate(lods)]; write_glb(os.path.join(out, name + '.glb'), ms, materials=[mats[mi]]); info.append(dict(file=name + '.glb', triangles={n: m.tris() for n, m, _ in ms})); print(name, info[-1]['triangles'], flush=True)
    for name, V, lods in (('bridge_pier', pier(), (5000, 900)), ('bridge_pier_broken', pier(True), (5000, 900)), ('bridge_span', span(), (6000, 1000)), ('bridge_span_broken', span(1), (5000, 900)), ('rubble_a', rubble(1), (2200, 350)), ('rubble_b', rubble(5, 5, 2.0), (1300, 220))): save(name, lambda t, V=V if 'rubble' in name else whole(V): stone_mesh(V, t), 0, lods)
    save('wreck_long', lambda t: wreck(19, 2.5, 1.9, 3, .86), 1, (0,)); save('wreck_ribs', lambda t: wreck(13, 2.1, 1.7, 8, .34), 1, (0,)); json.dump(info, open(os.path.join(out, 'props.json'), 'w'), indent=1)
