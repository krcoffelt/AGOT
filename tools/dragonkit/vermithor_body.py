"""Vermithor's body, legs, wings and tail. python vermithor_body.py OUT.npz [vox]   (world space: feet on y = 0, facing +z)"""
import sys, time; from sculpt import *; import vermithor_head as bh
T0 = time.time(); say = lambda *a: print(f'[body {time.time() - T0:5.1f}s]', *a, flush=True)
H0 = A(0, 5.45, 5.60); HS = bh.HS                                    # where the head's own origin sits, and its size
SEAM = H0[2] + HS * bh.SEAM                                         # the head piece takes over in front of this
SIZE = 1.6                                                          # he is modelled 24 m long and worn at this size: about 38 m
g = lambda x, s: np.exp(-(x / s) ** 2)
SPINE = [(H0[2] + HS * q[2], H0[1] + HS * q[1], HS * r) for q, r in bh.NECK] + [(2.35, 5.12, .60), (1.55, 4.96, .80), (.65, 4.80, 1.04), (-.4, 4.72, 1.04), (-1.5, 4.76, .86), (-2.5, 4.80, .78), (-3.6, 4.74, .62), (-5.2, 4.55, .49), (-7.2, 4.30, .385), (-9.4, 4.10, .305), (-11.6, 4.05, .235), (-13.6, 4.16, .170), (-15.2, 4.33, .110), (-16.3, 4.50, .045)]
LEG = [(A(.50, 4.55, -2.35), .66), (A(1.12, 3.20, -1.20), .40), (A(1.18, 1.45, -2.60), .190), (A(1.20, .33, -1.95), .20)]
TOES = [[(1.20, .28, -1.85), (.95, .27, -1.22), (.74, .17, -.66)], [(1.24, .28, -1.85), (1.28, .28, -1.12), (1.32, .17, -.46)], [(1.30, .28, -1.85), (1.66, .26, -1.30), (1.92, .16, -.80)], [(1.14, .32, -2.08), (1.04, .25, -2.55), (.98, .15, -2.90)]]
SH, EL, WR = A(.92, 5.22, .95), A(3.35, 5.95, -.30), A(6.95, 6.10, 1.55)
TIPS = [A(16.2, 4.75, 3.1), A(16.6, 4.85, -.9), A(14.2, 4.95, -4.9), A(10.8, 5.0, -7.3), A(7.3, 5.0, -6.9)]; NF = len(TIPS)
BOW = [A(.3, .75, .95), A(.4, .80, .55), A(.35, .75, .1), A(.2, .70, -.05), A(.05, .60, -.1)]          # how each finger curves on the way
ROOT = A(.50, 4.72, -4.10)                                            # the wing skin ends on the flank here
def finger(k, n=60): m = lambda t: mix(WR, TIPS[k], t) + BOW[k] * np.sin(np.pi * t) ** .9 * [1, 1, 1]; return m(np.linspace(0, 1, n)[:, None])
def flank(n=60): return catmull([WR - A(.1, 0, .12), mix(WR, EL, .5) + A(0, -.05, -.10), EL + A(-.05, -.08, -.14), mix(EL, SH, .5) + A(0, -.12, -.24), A(1.20, 4.98, -.95), A(.92, 4.88, -2.5), ROOT], 40)

def volume(vox):
    V = Volume((-6 * vox, -.1, -16.9), (7.8, 6.9, 4.9), vox); body = [q for q in SPINE if q[0] < 2.6]; V.path([((0, y, z), r) for z, y, r in SPINE], .22)
    V.path([((.36 * r, y + .42 * r, z), r * .50) for z, y, r in SPINE[:-3]], .16); V.path([((.50 * r, y - .25 * r, z), r * .45) for z, y, r in SPINE[:-3]], .16)     # long back muscles, underside
    V.ell((0, 4.28, .65), (.80, 1.10, 1.75), .6); V.ell((.42, 4.36, .70), (.52, .94, 1.4), .3); V.cone((0, 3.42, .9), (0, 4.05, -1.6), .34, .55, .5); V.cone((0, 4.55, 2.5), (0, 3.95, 1.3), .50, .60, .5)               # a deep keeled chest tucked up to the waist
    V.path([((.30, 5.06, 2.6), .30), ((.52, 4.75, 1.9), .38), ((.62, 4.5, 1.3), .40)], .25)                                                              # neck roots into the breast
    for i, z in enumerate(np.linspace(-.1, -1.9, 8)): V.path([(A(.55, 5.42, z + .12), .06), (A(1.02 - .03 * i, 4.75, z), .065), (A(.80 - .05 * i, 4.0 + .04 * i, z + .2), .05)], .10)       # ribs under the hide
    V.ell((.72, 5.28, .75), (.62, .52, .95), .3); V.ell((.85, 5.10, -.35), (.42, .50, .95), .3); V.path([((.55, 5.55, 1.2), .20), ((.60, 5.52, -.6), .18)], .2)            # shoulder blade, back of the wing
    # wing arm: bone, then the muscles and cords that move it
    V.path([(SH, .50), (mix(SH, EL, .5), .36), (EL, .27)], .25); V.cone(SH + A(.25, .22, .05), mix(SH, EL, .75) + A(0, .16, .06), .40, .15, .16); V.cone(SH + A(.3, -.28, -.12), mix(SH, EL, .8) + A(0, -.13, -.12), .36, .13, .16); V.cone(SH + A(.1, .05, .55), mix(SH, EL, .65) + A(0, .02, .22), .34, .12, .18); V.ell(EL + A(.02, .06, -.12), (.26, .24, .29), .12)
    V.path([(EL, .25), (mix(EL, WR, .3), .27), (WR, .17)], .14); V.cone(mix(EL, WR, .05) + A(0, .10, .10), mix(EL, WR, .72) + A(0, .07, .06), .19, .065, .08); V.cone(mix(EL, WR, .05) + A(0, -.10, .02), mix(EL, WR, .8) + A(0, -.06, 0), .18, .06, .08); V.cone(mix(EL, WR, .03) + A(0, .02, -.14), mix(EL, WR, .6) + A(0, 0, -.10), .16, .06, .08); V.ell(WR, (.25, .21, .27), .12)
    V.path([(WR + A(0, .04, .1), .16), (WR + A(-.10, .08, .50), .12), (WR + A(-.08, -.04, .80), .085)], .07)                                             # thumb
    (h, r0), (k, r1), (a, r2), (f, r3) = LEG; V.path([(h, r0), (mix(h, k, .5), .60), (k, r1)], .28); V.cone(h + A(.12, .0, .45), k + A(-.02, .25, .16), .62, .32, .2); V.cone(h + A(.12, -.1, -.55), k + A(.02, -.05, -.32), .58, .26, .2); V.cone(h + A(.30, .0, -.05), k + A(.12, .3, -.05), .50, .24, .2); V.ell(k + A(.02, .02, .12), (.31, .33, .33), .12)
    V.path([(k, .41), (mix(k, a, .32), .42), (mix(k, a, .70), .25), (a, r2 * 1.15)], .14); V.cone(mix(k, a, .08) + A(.02, .08, -.22), mix(k, a, .62) + A(0, .08, -.14), .33, .11, .1); V.cone(mix(k, a, .1) + A(.05, .0, .14), mix(k, a, .7) + A(.03, 0, .08), .24, .09, .09); V.cone(mix(k, a, .6) + A(0, .05, -.18), a + A(0, .16, -.18), .10, .10, .08); V.ell(a + A(0, .10, -.08), (.18, .22, .24), .09); V.cone(a, f, .20, .22, .1)
    V.cone(a + A(.05, 0, .1), f + A(.05, .05, .2), .07, .07, .05); V.ell(f + A(.02, -.02, .12), (.30, .20, .36), .13)
    for t in TOES:
        p = [A(*q) for q in t]; V.path([(p[0], .165), (p[1], .135), (p[2], .105)], .07); V.ell(p[1], (.16, .155, .16), .05); V.ell(mix(p[0], p[1], .5), (.145, .145, .17), .05); V.ell(p[2] + A(0, .04, 0), (.125, .13, .14), .05); V.ell(p[2] - A(0, .05, .1), (.13, .10, .18), .05); V.ell(p[1] - A(0, .10, .1), (.14, .10, .20), .05)
    return V

def claws(P, W):
    for i, t in enumerate(TOES): p = [A(*q) for q in t]; d = nrm((p[2] - p[1]) * [1, 0, 1]); q, f, s = horn_mesh([p[2] - d * .12 + A(0, .03, 0), p[2] + d * .16 + A(0, .09, 0), p[2] + d * .42 + A(0, -.02, 0), p[2] + d * .56 + A(0, -.19, 0)], [.092, .098, .058, .006], 40, .012, ring=.03, ribs=.07, flat=.8, seed=i, chip=.14); P.both(q, f, s, .1 * i)
    b = WR + A(-.05, -.05, .85); q, f, s = horn_mesh([b + A(0, 0, -.14), b + A(.02, .03, .16), b + A(.05, -.10, .46), b + A(.07, -.38, .62)], [.085, .09, .055, .006], 40, .012, ring=.04, ribs=.07, flat=.8, seed=9, chip=.12); P.both(q, f, s, .5)
    for k in range(NF): d = nrm(TIPS[k] - finger(k)[-6]); q, f, s = horn_mesh([TIPS[k] - d * .15, TIPS[k] + d * .12, TIPS[k] + d * .32 + A(0, -.05, -.05)], [.04, .034, .004], 24, .012, ribs=.05, seed=k); W.add(q, f, s, k / 8)

def top(z): sp = np.array(SPINE)[::-1]; return np.interp(z, sp[:, 0], sp[:, 1] + sp[:, 2] * .96)

def crest():
    """Dark spines down the whole back with leathery web slung between them, tall on the neck and again along the tail."""
    P = Parts(); wv, wf, wh, wo, c = [], [], [], [], 0; rng = np.random.default_rng(12); z = [H0[2] - .30 * HS]
    while z[-1] > -15.9: z.append(z[-1] - np.interp(z[-1], [-16, -9, -3, 1, 5.5], [.24, .34, .42, .40, .27]) * rng.uniform(.88, 1.12))
    z = np.array(z); L = np.interp(z, [-16.2, -14.5, -12, -8, -4.5, -1, .6, 1.4, 3.2, 4.8, 5.6], [.20, .55, .52, .30, .26, .22, .20, .36, .78, .82, .45]) * rng.uniform(.86, 1.14, len(z)); lean = np.interp(z, [-16, -10, 0, 5.5], [.95, .85, 1.1, .80]) + rng.normal(0, .06, len(z)); roots, ends = [], []
    for i, (a, l) in enumerate(zip(z, L)):
        side = rng.normal(0, .035); r0 = A(0, top(a) - .05, a); d = nrm(A(side, 1, -lean[i])); e = r0 + d * l; w = .030 + .055 * l; q, f, s = horn_mesh([r0 - d * .12, r0 + d * l * .35 + A(0, .02, .02), r0 + d * l * .72, e + A(0, .0, -.10 * l)], [w * 1.25, w, w * .55, .004], 20, max(.012, l / 34), ring=.03, ribs=.14, flat=.7, seed=i, chip=.10); P.add(q, f, s, rng.random()); roots.append(r0); ends.append(e)
    for i in range(len(z) - 1):
        n, m = 26, 16; t, u = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); web = np.interp(z[i], [-16, -12, -7, -3, 1, 2, 5.5], [.80, .80, .45, .22, .15, .70, .80]); R = mix(roots[i], roots[i + 1], t[..., None]); R[..., 1] = top(R[..., 2]) - .05; E = mix(mix(roots[i], ends[i], .97), mix(roots[i + 1], ends[i + 1], .97), t[..., None]); h = web * (1 - .52 * np.sin(np.pi * t) ** .8 - .06 * (noise(np.stack([t * 9, 0 * t + i, 0 * t], -1).reshape(-1, 3), 1., 3).reshape(t.shape) - .3)); h = np.maximum(h, mix(0, .9, np.exp(-(np.minimum(t, 1 - t) / .06) ** 2))) if web > .4 else h
        p = R + (E - R) * (u * h)[..., None]; p[..., 0] += np.sin(np.pi * t) * u * .05 * np.sin(i * 2.1) + .012 * np.sin(t * 19 + u * 3) * np.sin(np.pi * t); j, k = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij'); q = (j * m + k).ravel(); wv.append(p.reshape(-1, 3)); wf.append(np.stack([q, q + 1, q + m + 1, q + m], 1) + c); wh.append(np.stack([u, t, 0 * t + z[i]], -1).reshape(-1, 3)); wo.append(R.reshape(-1, 3)); c += n * m
    return P, np.concatenate(wv), np.concatenate(wf), np.concatenate(wh), np.concatenate(wo)

def plates(S):
    """Spikes in ragged ranks: beside the crest, over the shoulders, breast and thighs, and down the tail."""
    P = Parts(); R = []; v, n = S.v, S.n; X, Y, Z = v.T; ax = np.abs(X); sg = np.sign(X); sp = np.array(SPINE)[::-1]; cy, cr = np.interp(Z, sp[:, 0], sp[:, 1]), np.interp(Z, sp[:, 0], sp[:, 2]); u = np.arctan2(ax, Y - cy); on = (ax < cr * 1.35) & (Y > cy - 1.6 * cr); one = np.ones(len(v))
    back = np.stack([sg * .12, 0 * X, 0 * X - 1], 1); near = Z > SEAM - .1
    for k, (a, l, w) in enumerate([(.42, .40, .085), (.85, .27, .066)]): S.scatter(P, on & ~near & (np.abs(u - a) < .13) & (Z > -14.5), l * np.interp(Z, [-14, -8, 0, 4], [.5, .9, 1.05, 1.0]), w * np.interp(Z, [-14, -8, 0, 4], [.5, .85, 1.1, 1.0]), back, .50, 2.5, 20 + k, R)
    S.scatter(P, on & ~near & (u > 1.0) & (u < 2.3) & (Z > 1.6), one * .24, one * .046, back, .55, 5.5, 23, R); S.scatter(P, on & (u > 1.2) & (u < 1.75) & (Z < -3.8) & (Z > -15), .16 * np.interp(Z, [-15, -4], [.7, 1.]), one * .048, back, .6, 4.0, 24, R)
    br = (Y < 4.35) & (Y > 2.9) & (Z > .1) & (Z < 2.0) & (ax < 1.1); S.scatter(P, br, np.interp(Y, [3., 3.6, 4.35], [.40, .34, .14]), np.interp(Y, [3., 3.6, 4.35], [.100, .086, .050]), np.stack([sg * .12, 0 * X - .55, 0 * X - 1], 1), .34, 1.3, 25, R)                        # shaggy breast
    S.scatter(P, (ax > .55) & (ax < 1.7) & (Y > 5.25) & (Z > .2) & (Z < 1.7), one * .30, one * .076, np.stack([sg * .7, 0 * X, 0 * X - 1], 1), .45, 2.0, 26, R)                                                       # shoulders
    S.scatter(P, (ax > .95) & (Y > 2.6) & (Y < 4.5) & (Z < -.6) & (Z > -2.6) & (np.abs(n[:, 0]) > .5), one * .24, one * .064, np.stack([sg * .1, 0 * X - .7, 0 * X - 1], 1), .4, 3.4, 27, R)
    S.scatter(P, (ax > .8) & (Y > 1.5) & (Y < 3.0) & (n[:, 2] < -.4), one * .28, one * .052, np.stack([sg * .1, 0 * X - 1, 0 * X - .8], 1), .5, 4.5, 28, R)
    d = nrm(WR - EL); S.scatter(P, (ax > 1.8) & (ax < 6.8) & (n[:, 1] > .35) & (Y > 5), one * .18, one * .050, np.stack([sg * 1, 0 * X, 0 * X - .5], 1), .35, 4.2, 29, R)
    for i, a in enumerate((EL + A(-.02, .05, -.32),)): S.row(P, [a, a + A(.02, 0, -.02)], 2, .50, .09, 1.3, flow=(-.1, 0, -1), seed=12, roots=R, thick=.7)
    return P, np.array(R)

def digits():
    """The wing fingers: knuckled bone and tendon under tight scaled skin. Left side only; also returns finger number and distance along."""
    v, f, s, k_, c0 = [], [], [], [], 0
    for k in range(NF):
        c = finger(k, 24); t = np.linspace(0, 1, 24); r = (.120 * (1 - t) ** .8 + .024) * (1 + .38 * g(t - .40, .03) + .34 * g(t - .73, .024) + .45 * g(t, .06))
        q, h, u = horn_mesh(c, r, 72, .018, ribs=.10, flat=.80, seed=k); v.append(q); f.append(h + c0); s.append(u); k_.append(np.full(len(q), k)); c0 += len(q)
    v, f, s, k_ = map(np.concatenate, (v, f, s, k_)); n = smooth_normals(v, f); T = np.stack([nrm(np.gradient(finger(k, 200), axis=0)) for k in range(NF)])[k_, (s * 199).astype(int)]
    size = mix(.075, .036, s) * np.exp(1.1 * (noise(v, 1.3, 2) - .5)); h, own, edge, sd = scales(v, n, size, T, seed=9, lift=.25, dome=.26, groove=.17, irregular=.5); n1 = smooth_normals(v + n * h[:, None], f); c, _ = bh.paint(v - H0, n1, 0 * s, sd['rnd'][own], edge, 0 * s + 1, 0 * s, .10); return v + n * h[:, None], f, c * mix(1., .8, s)[:, None], edge, s, k_

def membrane(res=.022):
    """Wing skin between fingers and flank, one sheet per gap, slack, creased, veined and torn. Returns arrays with u (along), t (across), panel."""
    out = []; rng = np.random.default_rng(6); edges = [finger(k, 400) for k in range(NF)] + [flank()]
    for k in range(NF):
        a, b = edges[k], edges[k + 1]; res_ = lambda c, n: np.stack([np.interp(np.linspace(0, 1, n), np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))] / np.linalg.norm(np.diff(c, axis=0), axis=1).sum(), c[:, i]) for i in range(3)], 1)
        ns = int(9.5 / res); a, b = res_(a, 1200), res_(b, 1200); nt = int(max(np.linalg.norm(a - b, axis=1).max(), 3.) / res); s = np.linspace(.012, 1, ns)[:, None]; t = np.linspace(0, 1, nt)[None]; sc = [.13, .15, .16, .17, .30][k]
        se = s * (1 - sc * np.sin(np.pi * t) ** .72 * s ** 1.5); ia = lambda c, x: np.stack([np.interp(x, np.linspace(0, 1, 1200), c[:, i]) for i in range(3)], -1); p = ia(a, se) * (1 - t[..., None]) + ia(b, se) * t[..., None]
        T = np.broadcast_to(t, se.shape); S_ = np.broadcast_to(s, se.shape); w = np.sin(np.pi * T); q = p.reshape(-1, 3); wid = np.linalg.norm(ia(a, se) - ia(b, se), axis=-1); sag = -.085 * wid * w ** .9
        qq = np.stack([T, S_, 0 * T], -1).reshape(-1, 3); fold = np.sin(T * np.pi * (5 + 2 * (k == 4)) + 3.4 * noise(qq * [3, 2.2, 1] + k, 1., 2).reshape(T.shape)) * w * .030 * np.minimum(wid, 1.6) * (1.1 - .5 * S_); fine = (noise(qq * [30, 5, 1] + 3 * k, 1., 4).reshape(T.shape) - .5) * .040 * sstep(0, .06, w); cross = (noise(qq * [5, 34, 1] + 7 * k + .15 * np.sin(qq[:, :1] * 12), 1., 4).reshape(T.shape) - .5) * .045 * sstep(0, .1, w) * sstep(1.0, .3, S_); fine = fine + cross; pucker = (noise(q * 6., 1., 4).reshape(T.shape) - .5) * .030
        y = sag + (fold + fine) * sstep(.02, .15, S_) + pucker; p = p + np.stack([0 * y, y, 0 * y], -1); hole = np.zeros(T.shape, bool); ed = (1 - S_) * wid.max()       # tears bite in from the trailing edge
        nz = noise(np.stack([T * 9, 0 * T + k * 5, 0 * T], -1).reshape(-1, 3), 1., 3).reshape(T.shape); hole |= ed < .8 * sstep(.66, .78, nz) * w ** .3 + .06 * noise(q, 5., 3).reshape(T.shape)
        for _ in range(0): t0, s0, L, W = rng.uniform(.2, .8), rng.uniform(.45, .88), rng.uniform(.3, .7), rng.uniform(.03, .06); x = (T - t0) * wid; z = (S_ - s0) * 8; hole |= (x / W) ** 2 + (z / L) ** 2 < (.1 + 1.8 * noise(q + 9, 3.5, 4).reshape(T.shape)) ** 2
        n, m = T.shape; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij'); i0 = i * m + j; f = np.stack([i0, i0 + 1, i0 + m + 1, i0 + m], -1).reshape(-1, 4); f = f[~hole.ravel()[f].any(1)]
        from scipy.ndimage import distance_transform_edt; rim = distance_transform_edt(~np.pad(hole, ((0, 1), (0, 0)), constant_values=True))[:-1] * res
        out.append((p.reshape(-1, 3), f, S_.ravel(), T.ravel(), np.full(T.size, k), rim.ravel(), (wid * np.minimum(T, 1 - T)).ravel()))
    # the small sail in front of the elbow
    n, m = 260, 90; s = np.linspace(0, 1, n)[:, None]; t = np.linspace(0, 1, m)[None]; arm = catmull([SH + A(.1, .1, .4), mix(SH, EL, .5) + A(0, .05, .25), EL + A(0, .05, .2), mix(EL, WR, .5) + A(0, .03, .15), WR + A(-.05, 0, .1)], 40); lead = catmull([A(.55, 5.35, 2.7), A(1.7, 5.62, 2.05), A(3.5, 5.90, 1.48), A(5.4, 6.05, 1.52), WR + A(-.1, .02, .22)], 40); ia = lambda c, x: np.stack([np.interp(x, np.linspace(0, 1, len(c)), c[:, i]) for i in range(3)], -1)
    p = ia(arm, s) * (1 - t[..., None]) + ia(lead, s) * t[..., None]; w = np.sin(np.pi * t) * np.sin(np.pi * s); p[..., 1] += -.16 * w + .02 * np.sin(s * 44 + 3 * t) * w + (noise(p.reshape(-1, 3), 6., 3).reshape(n, m) - .5) * .03; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij'); i0 = i * m + j
    S_, T = np.broadcast_to(s, (n, m)), np.broadcast_to(t, (n, m)); out.append((p.reshape(-1, 3), np.stack([i0, i0 + m, i0 + m + 1, i0 + 1], -1).reshape(-1, 4), S_.ravel(), T.ravel(), np.full(n * m, NF), ((1 - T) * 1.).ravel(), (np.minimum(T, 1 - T) * 1.).ravel()))
    c = np.cumsum([0] + [len(o[0]) for o in out]); return [np.concatenate([o[i] + (c[j] if i == 1 else 0) for j, o in enumerate(out)]) for i in range(7)]

def build(out, vox=.05):
    V = volume(vox); v, f = extract(V); v = relax(v, f, 2, .5); say('sculpt', len(v)); v, f = split(v, f); v = relax(v, f, 2, .5); n = smooth_normals(v, f); X, Y, Z = v.T; ax = np.abs(X); say('fine mesh', len(v), round(float(np.linalg.norm(v[f[:4000, 0]] - v[f[:4000, 1]], axis=1).mean()), 4))
    vh = v - H0; sp = np.array(SPINE)[::-1]; cy, cr = np.interp(Z, sp[:, 0], sp[:, 1]), np.interp(Z, sp[:, 0], sp[:, 2]); arm = sstep(1.05, 1.7, ax) * (Y > 4.6); leg = sstep(4.2, 3.5, Y + .5 * (ax < .6)) * (Z < -.35) * (ax > .25); torso = (1 - arm) * (1 - leg)
    belly = sstep(.0, -.55, n[:, 1]) * sstep(.85, .45, ax / cr / 1.05) * torso * sstep(-15, -9, Z)
    fl = np.zeros_like(v) + A(0, 0, -1.); out_ = nrm(np.where((ax < EL[0])[:, None], EL - SH, WR - EL)) * np.c_[np.sign(X), 0 * X + 1, 0 * X + 1]; fl = mix(fl, nrm(out_ + A(0, 0, -.35)), arm[:, None]); fl = mix(fl, np.zeros_like(v) + A(0, -1, -.25), leg[:, None])
    d = (noise(vh + 7, .5, 2) - .5) * .06 + (noise(vh + 3, 1.8, 3) - .5) * .030; al = np.where(arm > .5, ax * 1., np.where(leg > .5, Y, Z)); ro = noise(np.stack([al * 5.5, X * .7 + Y * .5, Z * .5 + Y * .4], 1), 1., 4); rid = 1 - np.abs(ro - .5) * 4; d += (rid.clip(0) ** 2 * .022 - .008) * (.35 + .65 * np.maximum(arm, leg)); C = np.zeros(len(v)); L = np.stack([ax, Y, Z], 1); rng = np.random.default_rng(2); say('folds')
    for k in range(26):
        z = 3.9 - k * .15 + rng.normal(0, .03); w = np.interp(z, sp[:, 0], sp[:, 2]); y0 = np.interp(z, sp[:, 0], sp[:, 1]); C += crease(v, [(1.05 * w * np.sin(t), y0 + w * np.cos(t), z + .14 * np.sin(2 * t + k)) for t in np.linspace(-2.2, 2.2, 9)], .016, .026, seed=k)
    fr = lambda p, q, w, m, dp: [crease(L, [p + (q - p) * i / 4 + A(*rng.normal(0, .05, 3)) for i in range(5)] + 0 * A(0, 0, 0), dp, w, seed=20 + i_) for i_ in range(m)]
    for i in range(7): C += crease(L, [A(.8, 5.0 - .14 * i, 1.6 - .08 * i), A(1.05, 4.95 - .18 * i, .9 - .1 * i), A(1.15, 4.85 - .2 * i, .1 - .1 * i), A(1.0, 4.7 - .2 * i, -.7)], .026, .035, seed=40 + i)       # wing pit
    for i in range(7): a = LEG[0][0]; C += crease(L, [A(.7, 4.0 - .1 * i, -1.1 - .06 * i), A(1.1, 4.2 - .16 * i, -1.5 - .1 * i), A(1.35, 4.1 - .2 * i, -2.1), A(1.2, 3.7 - .2 * i, -2.8)], .026, .035, seed=50 + i)     # groin and thigh
    for j, (p, rad) in enumerate([(LEG[1][0], .42), (LEG[2][0], .24), (EL, .33), (WR, .26)]):
        for i in range(5): t = np.linspace(0, 6.28, 9); o = (i - 2) * rad * .22; e1, e2, e3 = [(A(1, 0, 0), A(0, .75, -.66), A(0, .66, .75)), (A(1, 0, 0), A(0, .1, 1), A(0, 1, 0)), (A(0, 1, 0), A(0, 0, 1), A(1, 0, 0)), (A(0, 1, 0), A(0, 0, 1), A(1, 0, 0))][j]; C += crease(L, [p + rad * (np.cos(q) * e1 + np.sin(q) * e2) + e3 * (o + .03 * np.sin(q * 3 + i)) for q in t], .020, .024, seed=60 + 5 * j + i)
    sc = sum(crease(v, p, .03, .032, ridge=.4, seed=80 + i, wob=.05) for i, p in enumerate([[(1.05, 5.1, -1.0), (1.05, 4.6, -1.3), (.8, 4.0, -1.6)], [(1.05, 5.1, -.75), (1.08, 4.6, -1.0), (.85, 3.95, -1.25)], [(-.45, 5.5, 2.9), (-.62, 5.1, 2.7), (-.5, 4.75, 2.5)], [(1.45, 3.9, -1.5), (1.6, 3.4, -1.8), (1.4, 2.9, -2.0)]]))
    v1 = v + n * (d * (1 - .5 * arm) + C)[:, None]; n1 = smooth_normals(v1, f); say('scales next')
    size = np.full(len(v), .105); size = mix(size, .085, arm); size = mix(size, .088, leg); size = mix(size, .072, sstep(1.0, .4, Y) * leg); size = size * np.clip(cr / .75, .5, 1.) ** (torso * .8); size = mix(size, .055, sstep(2.4, 3.6, Z) * torso); size = size * np.exp(1.1 * (noise(vh + 17, .9, 3) - .5)) * (1 + .5 * sstep(.6, .72, noise(vh + 21, 1.3, 2))) * (1 - .35 * sat(-C * 35)); size = np.maximum(size, .036)
    h, own, edge, sd = scales(v1, n1, size, fl, seed=5, lift=.20, dome=.24, groove=.17, irregular=.45, stretch=1.5); say('scales', len(sd['p']))
    wv = vh[:, 2] + .06 * np.cos(X * 2.2) + .04 * (noise(vh, 2.2, 2) - .5); x = (-wv / .155) % 1; band = .030 * x ** .8 * sstep(1, .93, x) + .02 * (noise(vh * [1, 1, 5], 4, 3) - .5); scar = sat(-sc * 40) + .5 * sat(sc * 30); keep = (1 - .45 * belly) * (1 - .92 * sat(scar)); D = h * keep + band * belly + sc
    D *= 1 + .5 * sstep(1.3, .5, Y) * leg; PP, pr = plates(Skin_(v1, f, n1)); say('plates', len(pr)); pd, pi = cKDTree(pr[:, :3]).query(v1); D += np.exp(-((pd / pr[pi, 3] - .85) / .35) ** 2) * pr[pi, 3] * .16
    r = sd['rnd'][own]; c, metal = bh.paint(vh, n1, belly, r, edge, keep, C, .12 * (1 - leg) - .05 * leg, .35 * sstep(1.6, .3, Y) * leg); bx = sstep(.90, .99, x) + sstep(.10, .0, x); c = mix(c, c * .35, (sat(bx) * belly)[:, None]); c = mix(c, A(.21, .14, .09), (sat(scar * 1.2) * .6)[:, None]); c = mix(c, A(.030, .022, .017), (sstep(2.2, .4, Y) * leg * .75)[:, None])
    # under the head piece the neck sinks out of sight, scale by scale
    seam = SEAM + HS * .5 * (noise(vh / HS * [1, 1, 0] + 3, 1.6, 2) - .5); under = sd['p'][own][:, 2] > seam + .035; D -= .05 * sstep(.0, .25, relax(under.astype(float), f, 2)); v2 = v1 + n1 * D[:, None]; ff = f[v[f][:, :, 2].max(1) < SEAM + .6]
    CP, WP = Parts(), Parts(); claws(CP, WP); KP, wv_, wf_, wh_, wo_ = crest(); dv, df, dc, de, ds, dk = digits(); mv, mf, ms, mt, mk, mr, mw = membrane(); say('membrane', len(mv))
    o = dict(v=v2, f=ff, col=np.clip(c, 0, 1), wet=np.zeros(len(v)), edge=mix(1., edge, keep), mv=mv, mf=mf, ms=ms, mt=mt, mk=mk, mr=mr, mw=mw, metal=metal, xv=wv_, xf=wf_, xh=wh_, xo=wo_, dv=dv, df=df, dc=dc, de=de, ds=ds, dk=dk)
    for k, P in (('claw', CP), ('tipclaw', WP), ('plate', PP), ('crest', KP)): o[k + '_v'], o[k + '_f'], o[k + '_s'], o[k + '_r'], o[k + '_o'] = P.get()
    np.savez(out, **{k: (a.astype(np.float32) if a.dtype.kind == 'f' else a.astype(np.int32)) for k, a in o.items()}); say('saved')
Skin_ = bh.Skin
if __name__ == '__main__': build(sys.argv[1], *(float(x) for x in sys.argv[2:3]))
