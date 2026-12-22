"""The brute's body, legs, wings and tail. python brute_body.py OUT.npz [vox]   (world space: feet on y = 0, facing +z)"""
import sys, time; from sculpt import *; import brute_head as bh
T0 = time.time(); say = lambda *a: print(f'[body {time.time() - T0:5.1f}s]', *a, flush=True)
H0 = A(0, 5.35, 5.55)                                             # where the head's own origin sits
SEAM = -2.45                                                        # the head piece takes over in front of this (head space z)
g = lambda x, s: np.exp(-(x / s) ** 2)
SPINE = [(5.20, 5.63, .66), (4.45, 5.55, .73), (3.55, 5.37, .82), (2.55, 5.10, .93), (1.60, 4.86, 1.10), (.5, 4.72, 1.42), (-.9, 4.58, 1.42), (-2.3, 4.55, 1.20), (-3.5, 4.52, 1.02), (-4.8, 4.32, .80), (-6.4, 3.95, .62), (-8.2, 3.55, .47), (-10., 3.30, .345), (-11.6, 3.25, .25), (-12.7, 3.35, .20)]
LEG = [(A(.72, 4.25, -2.85), .78), (A(1.45, 2.95, -1.75), .47), (A(1.52, 1.28, -3.05), .235), (A(1.52, .34, -2.35), .27)]
TOES = [[(1.52, .30, -2.2), (1.30, .30, -1.60), (1.12, .20, -1.08)], [(1.56, .30, -2.2), (1.62, .31, -1.50), (1.66, .20, -.90)], [(1.62, .30, -2.2), (1.98, .29, -1.68), (2.20, .19, -1.22)], [(1.46, .34, -2.5), (1.36, .28, -2.95), (1.30, .18, -3.25)]]
SH, EL, WR = A(1.12, 5.45, .75), A(4.05, 6.15, -.75), A(8.05, 6.35, 1.15)
TIPS = [A(17.0, 5.75, -.9), A(15.2, 5.45, -4.9), A(11.6, 5.25, -7.7), A(7.4, 5.10, -8.3)]
BOW = [A(.5, .35, .9), A(.9, .45, .55), A(.7, .45, .05), A(.35, .45, -.1)]          # how each finger curves on the way
ROOT = A(.80, 4.62, -4.35)                                            # the wing skin ends on the flank here
def finger(k, n=60): m = lambda t: mix(WR, TIPS[k], t) + BOW[k] * np.sin(np.pi * t) ** .9 * [1, 1, 1]; return m(np.linspace(0, 1, n)[:, None])
def flank(n=60): return catmull([WR - A(.1, 0, .12), mix(WR, EL, .5) + A(0, -.05, -.18), EL + A(-.05, -.08, -.28), mix(EL, SH, .55) + A(0, -.18, -.55), A(1.45, 4.95, -1.0), A(1.18, 4.75, -2.6), ROOT], 40)

def volume(vox):
    V = Volume((-6 * vox, -.1, -13.6), (8.75, 7.0, 4.6), vox); s = [((0, y, z), r) for z, y, r in SPINE]; V.path(s, .25)
    V.path([((.36 * r, y + .46 * r, z), r * .48) for z, y, r in SPINE[:-2]], .2); V.path([((.55 * r, y - .22 * r, z), r * .43) for z, y, r in SPINE[:-2]], .2)       # strong back muscles, broad underside
    V.ell((0, 4.10, .75), (1.12, 1.10, 1.65), .5); V.ell((.62, 4.25, .75), (.62, .95, 1.25), .35); V.ell((0, 3.95, -1.4), (1.05, .95, 1.6), .5)        # keel, breast, belly
    for i, z in enumerate(np.linspace(-.35, -2.2, 6)): V.path([(A(.75, 5.55, z + .15), .09), (A(1.22, 4.75, z), .10), (A(1.10, 3.95, z + .25), .085)], .16)       # ribs under the hide
    V.ell((1.0, 5.35, .55), (.72, .62, .95), .35); V.ell((1.05, 5.15, -.55), (.50, .60, 1.0), .35)                                                  # shoulder blade, back of the wing
    # wing arm: bone, then the muscles that move it
    V.path([(SH, .56), (mix(SH, EL, .5), .40), (EL, .33)], .25); V.cone(SH + A(.35, .25, .0), mix(SH, EL, .72) + A(0, .16, .05), .40, .20, .2); V.cone(SH + A(.4, -.30, -.1), mix(SH, EL, .75) + A(0, -.15, -.1), .36, .17, .2); V.ell(EL + A(.02, .08, -.12), (.32, .30, .32), .15)
    V.path([(EL, .31), (mix(EL, WR, .35), .33), (WR, .22)], .16); V.cone(mix(EL, WR, .06) + A(0, .12, .1), mix(EL, WR, .7) + A(0, .07, .05), .22, .10, .12); V.cone(mix(EL, WR, .05) + A(0, -.12, .02), mix(EL, WR, .75) + A(0, -.06, 0), .20, .09, .12); V.ell(WR, (.30, .25, .30), .14)
    V.path([(WR + A(0, .05, .1), .20), (WR + A(-.10, .10, .55), .15), (WR + A(-.05, -.05, .85), .10)], .08)                                              # thumb
    # legs
    (h, r0), (k, r1), (a, r2), (f, r3) = LEG; V.path([(h, r0), (mix(h, k, .5), .80), (k, r1 * 1.12)], .3); V.cone(h + A(.20, .1, .55), k + A(-.02, .25, .18), .74, .42, .3); V.cone(h + A(.16, -.1, -.65), k + A(.02, -.1, -.38), .68, .36, .3); V.ell(k + A(.03, .02, .12), (.36, .38, .36), .15)
    V.path([(k, .47), (mix(k, a, .35), .48), (mix(k, a, .72), .31), (a, r2 * 1.2)], .16); V.cone(mix(k, a, .1) + A(0, .1, -.25), mix(k, a, .6) + A(0, .1, -.14), .42, .22, .15); V.ell(a + A(0, .08, -.06), (.22, .25, .27), .1); V.cone(a, f, .28, .31, .12); V.ell(f + A(.02, .0, .12), (.36, .24, .38), .15)
    for t in TOES:
        p = [A(*q) for q in t]; V.path([(p[0], .19), (p[1], .165), (p[2], .13)], .09); V.ell(p[1], (.19, .18, .19), .06); V.ell(mix(p[0], p[1], .5), (.17, .17, .2), .06); V.ell(p[2] + A(0, .04, 0), (.15, .15, .16), .05); V.ell(p[2] - A(0, .06, .1), (.15, .11, .20), .06); V.ell(p[1] - A(0, .11, .1), (.16, .11, .22), .06)
    V.ell((0, 3.35, -12.85), (.30, .27, .62), .15)                                                                                                # the tail's knob
    return V

def claws(P, W):
    for i, t in enumerate(TOES): p = [A(*q) for q in t]; d = nrm((p[2] - p[1]) * [1, 0, 1]); q, f, s = horn_mesh([p[2] - d * .12 + A(0, .03, 0), p[2] + d * .16 + A(0, .09, 0), p[2] + d * .42 + A(0, -.02, 0), p[2] + d * .56 + A(0, -.19, 0)], [.105, .11, .066, .008], 40, .012, ring=.03, ribs=.07, flat=.8, seed=i, chip=.14); P.both(q, f, s, .1 * i)
    b = WR + A(-.05, -.05, .85); q, f, s = horn_mesh([b + A(0, 0, -.14), b + A(.02, .03, .16), b + A(.05, -.10, .46), b + A(.07, -.38, .62)], [.10, .105, .07, .008], 40, .012, ring=.04, ribs=.07, flat=.8, seed=9, chip=.12); P.both(q, f, s, .5)
    for k in range(4): d = nrm(TIPS[k] - finger(k)[-6]); q, f, s = horn_mesh([TIPS[k] - d * .15, TIPS[k] + d * .12, TIPS[k] + d * .32 + A(0, -.05, -.05)], [.05, .042, .005], 24, .012, ribs=.05, seed=k); W.add(q, f, s, k / 4)

def plates(S):
    P = Parts(); R = []; r = lambda *a, **k: S.row(P, *a, roots=R, **k); top = catmull([(0, y + r_ * .97, z) for z, y, r_ in SPINE], 6)
    S.row(P, top[top[:, 2] < H0[2] + SEAM], 42, (.62, .66, .26), (.23, .26, .10), .95, seed=1, both=False, roots=R, thick=.30)                               # crest
    for k, (u, L, W, n) in enumerate([(.42, .44, .20, 34), (.80, .38, .185, 32), (1.12, .30, .16, 27)]):
        l = np.array([(np.sin(u) * r_ * 1.15, y + np.cos(u) * r_ * 1.05, z) for z, y, r_ in SPINE[3:-2]]); r(l, n, (L, L * 1.05, L * .45), (W, W * 1.05, W * .42), .30, seed=3 + k)                      # rows of armour along the back
    r([(1.55, 3.9, -2.4), (1.95, 3.3, -1.9), (1.95, 2.9, -1.6)], 6, .30, .14, .35, flow=(.1, -.5, -1), seed=8); r([(1.6, 2.6, -1.45), (1.65, 2.0, -2.1), (1.65, 1.5, -2.7)], 8, .20, .10, .4, flow=(.1, -1, -.6), seed=9)
    a = [SH + A(.2, .75, 0), mix(SH, EL, .5) + A(0, .5, 0), EL + A(0, .38, 0), mix(EL, WR, .5) + A(0, .3, 0), WR + A(0, .26, 0)]; r(a, 26, (.38, .30, .18), (.17, .135, .085), .32, flow=(1, 0, -.35), seed=10); b = [q + A(0, -.12, .28) for q in a]; r(b, 26, (.30, .25, .15), (.145, .12, .075), .32, flow=(1, 0, -.35), seed=11)
    r([EL + A(0, .1, -.4), EL + A(-.05, .0, -.42)], 2, .55, .12, 1.4, flow=(-.2, 0, -1), seed=12)                                                            # elbow spurs
    rng = np.random.default_rng(4)
    for i in range(11):       # the knob bristles
        t = i / 11 * 6.283 + .3; z = -12.55 - .10 * (i % 3); d = nrm(A(np.cos(t), np.sin(t) + .15, -.75)); c = A(0, 3.35, z); L = .62 * rng.uniform(.7, 1.15); q, f, s = horn_mesh([c + d * .14, c + d * (.14 + L * .5), c + d * (.14 + L) + A(0, 0, -.12)], [.105, .075, .006], 40, .014, ring=.05, ribs=.09, seed=i, chip=.16); P.add(q, f, s, rng.random())
    return P, np.array(R)

def paint(v, n1, belly, r, edge, keep, C, lo=0.):
    """The brute's hide colours; v in head space, so head and body share one pattern."""
    X, Y, Z = v.T; big = noise(v + 11, .9, 4); mid = noise(v + 5, 3.2, 4); up = sstep(-.35, .75, n1[:, 1] * .85 + lo + (big - .5) * 1.5)
    c = mix(A(.255, .150, .090), A(.140, .046, .027), sat(up + (mid - .5) * .8)[:, None]); c = mix(c, A(.040, .026, .024), sstep(.30, .72, up + (mid - .5) * 1.3)[:, None] * .95)
    st = sstep(.56, .66, noise(v * [1, 1, 2.6] + 9, 1.5, 3)) * sstep(-.5, .2, n1[:, 1]); c = mix(c, A(.034, .022, .021), st[:, None] * .7); c = mix(c, A(.42, .30, .185) * (.72 + .5 * mid[:, None]), belly[:, None])
    ash = sstep(.54, .68, noise(v + 41, 1.3, 5)) * (1 - belly); c = mix(c, A(.20, .165, .135), ash[:, None] * .55); odd = (r[:, 2] > .93) * 1.; c = mix(c, c * 2.1 + .02, odd[:, None] * .5 * keep[:, None])
    c = c * (1 + .62 * (r[:, :1] - .5)) * (1 + (r[:, 1:2] - .5) * A(.16, .0, -.12)); c = mix(c, c * 1.55 + .018, (sstep(.35, 1, edge) * .35 * keep)[:, None]); c = mix(c, c * A(.30, .26, .26), (sstep(.22, .0, edge) * .85 * keep)[:, None]); return mix(c, c * .45, sat(-C * 18)[:, None] * .7)

def digits():
    """The wing fingers: knuckled bone and tendon under tight scaled skin. Left side only; also returns finger number and distance along."""
    v, f, s, k_, c0 = [], [], [], [], 0
    for k in range(4):
        c = finger(k, 24); t = np.linspace(0, 1, 24); r = (.175 * (1 - t) ** .75 + .036) * (1 + .50 * g(t - .40, .035) + .46 * g(t - .73, .028) + .25 * g(t, .05))
        q, h, u = horn_mesh(c, r, 72, .018, ribs=.10, flat=.80, seed=k); v.append(q); f.append(h + c0); s.append(u); k_.append(np.full(len(q), k)); c0 += len(q)
    v, f, s, k_ = map(np.concatenate, (v, f, s, k_)); n = smooth_normals(v, f); T = np.stack([nrm(np.gradient(finger(k, 200), axis=0)) for k in range(4)])[k_, (s * 199).astype(int)]
    size = mix(.105, .05, s) * np.exp(1.1 * (noise(v, 1.3, 2) - .5)); h, own, edge, sd = scales(v, n, size, T, seed=9, lift=.25, dome=.26, groove=.17, irregular=.5); n1 = smooth_normals(v + n * h[:, None], f); c = paint(v, n1, 0 * s, sd['rnd'][own], edge, 0 * s + 1, 0 * s, .25); return v + n * h[:, None], f, c * mix(.8, .55, s)[:, None], edge, s, k_

def membrane(res=.022):
    """Wing skin between fingers and flank, one sheet per gap, slack, creased, veined and torn. Returns arrays with u (along), t (across), panel."""
    out = []; rng = np.random.default_rng(6); edges = [finger(k, 400) for k in range(4)] + [flank()]
    for k in range(4):
        a, b = edges[k], edges[k + 1]; res_ = lambda c, n: np.stack([np.interp(np.linspace(0, 1, n), np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))] / np.linalg.norm(np.diff(c, axis=0), axis=1).sum(), c[:, i]) for i in range(3)], 1)
        ns = int(9.5 / res); nt = int([4.6, 4.8, 4.6, 8.5][k] / res); a, b = res_(a, 1200), res_(b, 1200); s = np.linspace(.012, 1, ns)[:, None]; t = np.linspace(0, 1, nt)[None]; sc = [.17, .19, .20, .26][k]
        se = s * (1 - sc * np.sin(np.pi * t) ** .72 * s ** 1.5); ia = lambda c, x: np.stack([np.interp(x, np.linspace(0, 1, 1200), c[:, i]) for i in range(3)], -1); p = ia(a, se) * (1 - t[..., None]) + ia(b, se) * t[..., None]
        T = np.broadcast_to(t, se.shape); S_ = np.broadcast_to(s, se.shape); w = np.sin(np.pi * T); q = p.reshape(-1, 3); wid = np.linalg.norm(ia(a, se) - ia(b, se), axis=-1); sag = -.085 * wid * w ** .9
        fold = np.sin(T * np.pi * (9 + 3 * k) + 2.4 * noise(np.stack([T * 3, S_ * 2.5, 0 * T + k], -1).reshape(-1, 3), 1., 2).reshape(T.shape) * 2) * w * .030 * np.minimum(wid, 1.6) * (1.15 - .5 * S_); fine = (noise(np.stack([T * 26 * (1 + .6 * (k == 3)), S_ * 3.2, 0 * T + 3 * k], -1).reshape(-1, 3), 1., 3).reshape(T.shape) - .5) * .05 * sstep(0, .06, w); pucker = (noise(q * [7, 7, 7], 1., 3).reshape(T.shape) - .5) * .028
        y = sag + (fold + fine) * sstep(.02, .15, S_) + pucker; p = p + np.stack([0 * y, y, 0 * y], -1); hole = np.zeros(T.shape, bool); ed = (1 - S_) * wid.max()       # tears bite in from the trailing edge
        nz = noise(np.stack([T * 9, 0 * T + k * 5, 0 * T], -1).reshape(-1, 3), 1., 3).reshape(T.shape); hole |= ed < .55 * sstep(.52, .72, nz) * w ** .3 * wid.max() * .22 + .05 * noise(q, 9., 2).reshape(T.shape)
        for _ in range([1, 2, 1, 2][k]): t0, s0, L, W = rng.uniform(.2, .8), rng.uniform(.45, .88), rng.uniform(.25, .8), rng.uniform(.04, .11); x = (T - t0) * wid; z = (S_ - s0) * 8; hole |= (x / W) ** 2 + (z / L) ** 2 < (.1 + 1.8 * noise(q + 9, 3.5, 4).reshape(T.shape)) ** 2
        n, m = T.shape; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij'); i0 = i * m + j; f = np.stack([i0, i0 + 1, i0 + m + 1, i0 + m], -1).reshape(-1, 4); f = f[~hole.ravel()[f].any(1)]
        from scipy.ndimage import distance_transform_edt; rim = distance_transform_edt(~np.pad(hole, ((0, 1), (0, 0)), constant_values=True))[:-1] * res
        out.append((p.reshape(-1, 3), f, S_.ravel(), T.ravel(), np.full(T.size, k), rim.ravel(), (wid * np.minimum(T, 1 - T)).ravel()))
    # the small sail in front of the elbow
    n, m = 260, 90; s = np.linspace(0, 1, n)[:, None]; t = np.linspace(0, 1, m)[None]; arm = catmull([SH + A(.1, .1, .4), mix(SH, EL, .5) + A(0, .05, .25), EL + A(0, .05, .2), mix(EL, WR, .5) + A(0, .03, .15), WR + A(-.05, 0, .1)], 40); lead = catmull([A(.95, 5.45, 2.2), A(2.6, 5.85, 1.45), A(4.6, 6.12, 1.02), A(6.6, 6.3, 1.12), WR + A(-.1, .02, .22)], 40); ia = lambda c, x: np.stack([np.interp(x, np.linspace(0, 1, len(c)), c[:, i]) for i in range(3)], -1)
    p = ia(arm, s) * (1 - t[..., None]) + ia(lead, s) * t[..., None]; w = np.sin(np.pi * t) * np.sin(np.pi * s); p[..., 1] += -.16 * w + .02 * np.sin(s * 44 + 3 * t) * w + (noise(p.reshape(-1, 3), 6., 3).reshape(n, m) - .5) * .03; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij'); i0 = i * m + j
    S_, T = np.broadcast_to(s, (n, m)), np.broadcast_to(t, (n, m)); out.append((p.reshape(-1, 3), np.stack([i0, i0 + m, i0 + m + 1, i0 + 1], -1).reshape(-1, 4), S_.ravel(), T.ravel(), np.full(n * m, 4), ((1 - T) * 1.).ravel(), (np.minimum(T, 1 - T) * 1.).ravel()))
    c = np.cumsum([0] + [len(o[0]) for o in out]); return [np.concatenate([o[i] + (c[j] if i == 1 else 0) for j, o in enumerate(out)]) for i in range(7)]

def build(out, vox=.05):
    V = volume(vox); v, f = extract(V); v = relax(v, f, 2, .5); say('sculpt', len(v)); v, f = split(v, f); v = relax(v, f, 2, .5); n = smooth_normals(v, f); X, Y, Z = v.T; ax = np.abs(X); say('fine mesh', len(v), round(float(np.linalg.norm(v[f[:4000, 0]] - v[f[:4000, 1]], axis=1).mean()), 4))
    vh = v - H0; sp = np.array(SPINE)[::-1]; cy, cr = np.interp(Z, sp[:, 0], sp[:, 1]), np.interp(Z, sp[:, 0], sp[:, 2]); arm = sstep(1.5, 2.2, ax) * (Y > 4.6); leg = sstep(.0, .3, np.where(Y < 3.9, 1.0, 0) * (ax > .5) * (Z < -.6) * 1. - sstep(.9, 1.15, 0)) * sstep(3.9, 3.4, Y + .6 * (ax < .8)); torso = (1 - arm) * (1 - leg)
    belly = sstep(.05, -.50, n[:, 1]) * sstep(.92, .60, ax / cr / 1.05) * torso * sstep(-12, -8, Z)
    ft = nrm(np.gradient(finger(3), axis=0))[0]; fl = np.zeros_like(v) + A(0, 0, -1.); out_ = nrm(np.where((ax < 4.05)[:, None], EL - SH, WR - EL)) * np.c_[np.sign(X), 0 * X + 1, 0 * X + 1]; fl = mix(fl, nrm(out_ + A(0, 0, -.35)), arm[:, None]); fl = mix(fl, np.zeros_like(v) + A(0, -1, -.25), leg[:, None])
    d = (noise(vh + 7, .5, 2) - .5) * .10 + (noise(vh + 3, 1.8, 3) - .5) * .045; C = np.zeros(len(v)); L = np.stack([ax, Y, Z], 1); rng = np.random.default_rng(2); say('folds')
    for k in range(9):
        z = 2.6 - k * .24; C += crease(v, [(1.2 * w * np.sin(t), cy_ + w * np.cos(t), z + .16 * np.sin(2 * t + k)) for t in np.linspace(-2, 2, 9) for w, cy_ in [(np.interp(z, sp[:, 0], sp[:, 2]), np.interp(z, sp[:, 0], sp[:, 1]))]], .035, .06, seed=k)
    fr = lambda p, q, w, m, dp: [crease(L, [p + (q - p) * i / 4 + A(*rng.normal(0, .05, 3)) for i in range(5)] + 0 * A(0, 0, 0), dp, w, seed=20 + i_) for i_ in range(m)]
    for i in range(7): C += crease(L, [A(1.1, 5.0 - .16 * i, 1.5 - .1 * i), A(1.55, 4.9 - .22 * i, .8 - .1 * i), A(1.7, 4.75 - .24 * i, 0 - .1 * i), A(1.5, 4.6 - .22 * i, -.8)], .045, .055, seed=40 + i)       # wing pit
    for i in range(7): a = LEG[0][0]; C += crease(L, [A(.9, 3.9 - .1 * i, -1.3 - .06 * i), A(1.4, 4.1 - .16 * i, -1.7 - .1 * i), A(1.75, 4.0 - .2 * i, -2.4), A(1.7, 3.6 - .2 * i, -3.1)], .04, .055, seed=50 + i)     # groin and thigh
    for j, (p, rad) in enumerate([(LEG[1][0], .5), (LEG[2][0], .3), (EL, .42), (WR, .33)]):
        for i in range(5): t = np.linspace(0, 6.28, 9); o = (i - 2) * rad * .22; e1, e2, e3 = [(A(1, 0, 0), A(0, .75, -.66), A(0, .66, .75)), (A(1, 0, 0), A(0, .1, 1), A(0, 1, 0)), (A(0, 1, 0), A(0, 0, 1), A(1, 0, 0)), (A(0, 1, 0), A(0, 0, 1), A(1, 0, 0))][j]; C += crease(L, [p + rad * (np.cos(q) * e1 + np.sin(q) * e2) + e3 * (o + .03 * np.sin(q * 3 + i)) for q in t], .03, .035, seed=60 + 5 * j + i)
    sc = sum(crease(v, p, .045, .07, ridge=.5, seed=80 + i, wob=.05) for i, p in enumerate([[(1.35, 5.0, -1.2), (1.45, 4.5, -1.5), (1.2, 3.9, -1.9)], [(1.35, 5.05, -.8), (1.5, 4.5, -1.1), (1.3, 3.85, -1.4)], [(-1.0, 5.6, 1.8), (-1.25, 5.1, 1.5), (-1.2, 4.5, 1.3)], [(1.5, 3.6, -1.6), (1.9, 3.2, -2.0), (1.8, 2.7, -2.1)]]))
    v1 = v + n * (d * (1 - .5 * arm) + C)[:, None]; n1 = smooth_normals(v1, f); say('scales next')
    size = np.full(len(v), .165); size = mix(size, .115, arm); size = mix(size, .12, leg); size = mix(size, .075, sstep(1.0, .4, Y) * leg); size = size * np.clip(cr / .95, .45, 1.) ** (torso * .8); size = mix(size, .115, sstep(2.2, 3.0, Z)); size = size * np.exp(1.3 * (noise(vh + 17, .9, 3) - .5)) * (1 + .5 * sstep(.6, .72, noise(vh + 21, 1.3, 2))) * (1 - .4 * sat(-C * 25)); size = np.maximum(size, .055)
    h, own, edge, sd = scales(v1, n1, size, fl, seed=5, lift=.27, dome=.27, groove=.17, irregular=.5); say('scales', len(sd['p']))
    wv = vh[:, 2] + .06 * np.cos(X * 2.2) + .04 * (noise(vh, 2.2, 2) - .5); x = (-wv / .30) % 1; band = .085 * x ** .8 * sstep(1, .93, x) + .02 * (noise(vh * [1, 1, 5], 4, 3) - .5); scar = sat(-sc * 40) + .5 * sat(sc * 30); keep = (1 - belly) * (1 - .92 * sat(scar)); D = h * keep + band * belly + sc
    PP, pr = plates(Skin_(v1, f, n1)); say('plates', len(pr)); pd, pi = cKDTree(pr[:, :3]).query(v1); D += np.exp(-((pd / pr[pi, 3] - .85) / .35) ** 2) * pr[pi, 3] * .16
    r = sd['rnd'][own]; c = paint(vh, n1, belly, r, edge, keep, C, .10 * (1 - leg) - .12 * leg); bx = sstep(.90, .99, x) + sstep(.10, .0, x); c = mix(c, c * .28, (sat(bx) * belly)[:, None]); c = c * .84; c = mix(c, A(.30, .175, .135), (sat(scar * 1.2) * .7)[:, None]); c = mix(c, A(.045, .028, .025), (sstep(2.4, .4, Y) * leg * .8)[:, None])
    # under the head piece the neck sinks out of sight, scale by scale
    seam = SEAM + .5 * (noise(v[:, :] * [1, 1, 0] + 3, 1.1, 2) - .5); under = sd['p'][own][:, 2] - H0[2] > seam + .06; D -= .10 * sstep(.0, .25, relax(under.astype(float), f, 2)); v2 = v1 + n1 * D[:, None]; ff = f[(v[f][:, :, 2].max(1) - H0[2]) < SEAM + 1.1]
    CP, WP = Parts(), Parts(); claws(CP, WP); dv, df, dc, de, ds, dk = digits(); mv, mf, ms, mt, mk, mr, mw = membrane(); say('membrane', len(mv))
    o = dict(v=v2, f=ff, col=np.clip(c, 0, 1), wet=np.zeros(len(v)), edge=mix(1., edge, keep), mv=mv, mf=mf, ms=ms, mt=mt, mk=mk, mr=mr, mw=mw, dv=dv, df=df, dc=dc, de=de, ds=ds, dk=dk)
    for k, P in (('claw', CP), ('tipclaw', WP), ('plate', PP)): o[k + '_v'], o[k + '_f'], o[k + '_s'], o[k + '_r'], o[k + '_o'] = P.get()
    np.savez(out, **{k: (a.astype(np.float32) if a.dtype.kind == 'f' else a.astype(np.int32)) for k, a in o.items()}); say('saved')
Skin_ = bh.Skin
if __name__ == '__main__': build(sys.argv[1], *(float(x) for x in sys.argv[2:3]))
