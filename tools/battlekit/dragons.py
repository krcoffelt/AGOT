"""The two dragons of Gullmarch Strand, original designs, modelled, rigged, animated and painted from scratch.

  python dragons.py <out dir> [pale|rust] [--size 2048] [--tris 30000] [--hero]

pale: the Wardens' mount. Slim, heron-necked, a webbed sail from nape to shoulders, a fan at the tail.
rust: the Levy's mount. Broad and low, armoured back plates, a ram's brow, tusked jaw, a studded club tail.
Both stand on four legs, face +Z and have their origin on the ground between the feet.
"""
import sys, os, json, math, time
from kit import *

SPEC = dict(
    pale=dict(
        spine=[(-14.6, 2.5, .05), (-12.4, 2.1, .13), (-10, 2.0, .22), (-7.4, 2.3, .36), (-4.9, 2.95, .56), (-2.6, 3.5, .84), (-.7, 3.55, .84), (1.3, 3.65, 1.04), (2.9, 4.15, .84), (4.2, 5.05, .6), (5.3, 6.2, .47), (6.3, 7.2, .42), (7.3, 7.75, .4), (8.2, 7.85, .4)],
        bulk=1.0, chest=(1.06, 1.35, 1.75), leg=1.0, wing=1.0, scale=.15, headL=2.55, headW=.8, neck0=2.4,
        back=(.36, .41, .40), mid=(.66, .65, .58), belly=(.86, .81, .70), mark=(.13, .29, .31), horn=((.18, .17, .16), (.72, .67, .56)), mem=((.62, .50, .42), (.24, .15, .13)), mouth=(.42, .16, .17), eye=(.95, .72, .18), clubs=0),
    rust=dict(
        spine=[(-10.8, 1.5, .5), (-10, 1.5, .52), (-9, 1.55, .36), (-7.2, 1.85, .5), (-5.2, 2.45, .8), (-3, 3.15, 1.24), (-.9, 3.3, 1.42), (1.3, 3.5, 1.62), (2.9, 3.85, 1.32), (4.1, 4.3, 1.02), (5.1, 4.65, .86), (6.0, 4.75, .8)],
        bulk=1.42, chest=(1.72, 1.7, 2.0), leg=1.36, wing=1.02, scale=.2, headL=2.95, headW=1.18, neck0=2.7,
        back=(.135, .062, .038), mid=(.30, .135, .062), belly=(.55, .36, .19), mark=(.05, .035, .032), horn=((.075, .06, .05), (.46, .37, .25)), mem=((.40, .165, .075), (.12, .04, .025)), mouth=(.36, .10, .09), eye=(.92, .36, .05), clubs=1),
)
# atlas strips along the bottom (v grows downwards): keratin, bare skin, tooth, eye
BODY_H = .9
R_HORN, R_SKIN, R_TOOTH, R_EYE = (.004, .908, .30, .996), (.31, .908, .62, .996), (.63, .908, .76, .996), (.77, .908, .858, .996)


def build(kind, out, size=2048, tris=16000, tag=''):
    T0 = time.time(); S = SPEC[kind]; bk, L, HW = S['bulk'], S['leg'], S['headW']; say = lambda *a: print(f'[{kind}{tag} {time.time() - T0:5.0f}s]', *a, flush=True)
    sp = catmull(S['spine'], 6); hb = sp[-1]; HL = S['headL']; pale = kind == 'pale'
    # ---------------------------------------------------------------- landmarks (left side)
    fl = [A(.62 * bk, 3.15, 1.75), A(1.12 * bk, 2.0, .85), A(1.1 * bk, .82, 1.5), A(1.1 * bk, .24, 1.95)]
    hl = [A(.55 * bk, 3.2, -2.5), A(1.12 * bk, 2.05, -1.55), A(1.08 * bk, .95, -2.95), A(1.08 * bk, .24, -2.4)]
    top = 4.42 if pale else 4.72; WS = A(.72 * bk, top, 1.35); w = S['wing']; WE = WS + A(3.0, .75, -1.15) * w; WW = WE + A(3.7, -.15, 1.75) * w
    tips = [WW + A(*v) * w for v in ((7.4, -.35, -1.5), (6.0, -.35, -5.6), (3.2, -.35, -7.9), (-.2, -.35, -8.1))]; mids = [mix(WW, t, .46) + A(.25, .22, .35) for t in tips]
    H0 = A(0, hb[1], hb[0]); hp = lambda x, y, t: H0 + A(x * HW, y * HW, t * HL)      # head frame: t runs 0 (nape) to 1 (snout)
    eye = hp(.52, .30, .43) if pale else hp(.50, .27, .44); er = .105 if pale else .10
    # ---------------------------------------------------------------- volume
    vox = .04 if tag else .05; V = Volume((-.25, -.1, min(sp[:, 0]) - .8), (WW[0] + .6, max(hb[1] + 1.4, 6.3), hb[0] + HL + .4), vox)
    V.path([((0, y, z), r) for z, y, r in sp], .1)
    c = S['chest']; V.ell((0, 3.5, 1.1), c, .4); V.ell((0, 3.0, 1.4), (c[0] * .62, c[1] * .8, c[2] * .85), .3)            # rib cage, keel
    V.ell((.42 * bk, 3.45, -2.4), (.62 * bk, .85 * bk ** .5, 1.15), .35); V.ell((0, 3.15 + .2 * (not pale), -.8), (.86 * bk, .9 * bk, 1.7), .4)      # haunch, belly
    V.ell(WS + A(-.25 * bk, -.35, -.25), (.62 * bk, .72, 1.15), .3); V.ell((.5 * bk, 3.25, 1.85), (.55 * bk, .85, .8), .3)                            # wing root, breast
    lk = lambda p, r, k=.16: V.path([(q, x * L) for q, x in zip(p, r)], k)
    lk([fl[0], mix(fl[0], fl[1], .5), fl[1]], [.52, .46, .27]); lk([fl[1], mix(fl[1], fl[2], .35) + A(0, 0, -.06), fl[2]], [.27, .29, .16]); lk([fl[2], fl[3]], [.17, .2])
    lk([hl[0], mix(hl[0], hl[1], .5) + A(0, .05, -.1), hl[1]], [.66, .58, .31]); lk([hl[1], mix(hl[1], hl[2], .3) + A(0, 0, -.1), hl[2]], [.31, .31, .15]); lk([hl[2], hl[3]], [.16, .2])
    toes = []
    for q, bone in ((fl[3], 'f'), (hl[3], 'h')):
        for ang, ln in ((-.62, .5), (-.2, .62), (.22, .62), (.66, .5), (2.9, .34)):
            d = A(math.sin(ang), 0, math.cos(ang)); a = q + A(0, .02, 0); m = a + d * ln * .55 * L + A(0, .07, 0); e = a + d * ln * L + A(0, -.1, 0); V.path([(a, .15 * L), (m, .125 * L), (e, .1 * L)], .07); toes.append((e, d, bone))
    V.path([(WS, .42 * bk ** .6), (mix(WS, WE, .4) + A(0, .05, 0), .36 * bk ** .5), (WE, .2)], .2); V.path([(WE, .2), (mix(WE, WW, .3) + A(0, 0, -.05), .21), (WW, .13)], .1); V.ell(WW, (.2, .16, .22), .08)
    # ------------- skull: cranium, muzzle, brow, cheek; then the mouth line is cut and the jaw built apart
    n0 = V.d.copy()
    if pale:
        V.ell(hp(0, .18, .2), (.56 * HW, .5 * HW, .30 * HL), .2); V.path([(hp(0, .16, .35), .43 * HW), (hp(0, .06, .7), .27 * HW), (hp(0, .0, .95), .19 * HW)], .15); V.path([(hp(.16, .1, .5), .2 * HW), (hp(.13, .04, .92), .17 * HW)], .1)
        V.path([(hp(.32, .52, .28), .12 * HW), (hp(.42, .53, .42), .13 * HW), (hp(.3, .36, .6), .08 * HW)], .1); V.ell(hp(.42, -.02, .2), (.24 * HW, .34 * HW, .17 * HL), .15); V.ell(hp(0, .27, .82), (.1 * HW, .1 * HW, .2 * HL), .12)
        V.ell(hp(.17, .16, .945), (.09, .08, .15), .05)
    else:
        V.ell(hp(0, .2, .2), (.62 * HW, .5 * HW, .27 * HL), .22); V.path([(hp(0, .16, .36), .47 * HW), (hp(0, .08, .68), .37 * HW), (hp(0, .0, .93), .25 * HW)], .18); V.path([(hp(.26, .06, .5), .26 * HW), (hp(.22, -.02, .93), .17 * HW)], .12)
        V.path([(hp(.16, .44, .62), .10 * HW), (hp(.42, .50, .47), .115 * HW), (hp(.60, .54, .33), .13 * HW), (hp(.62, .42, .18), .13 * HW)], .1); V.ell(hp(.5, -.02, .2), (.28 * HW, .4 * HW, .17 * HL), .18); V.ell(hp(0, .33, .74), (.15 * HW, .12 * HW, .22 * HL), .14); V.path([(hp(.55, .1, .47), .09 * HW), (hp(.36, .1, .72), .07 * HW)], .1)
        V.ell(hp(.2, .2, .92), (.12, .09, .15), .06)
    V.ell(eye + A(.10, .0, .02), (er * 1.5, er * 1.12, er * 1.6), .05, op='cut'); V.ell(hp(.23 if pale else .28, .19 if pale else .21, .985), (.06, .045, .09), .03, op='cut')
    lip = lambda t: -.13 - .05 * math.sin(t * 9)       # the lip line, in head widths
    J = Volume(V.lo, V.lo + (V.n - 1) * vox, vox); jw = .8 if pale else 1.0
    J.path([(hp(.36, -.18, .16), .22 * HW * jw), (hp(.30, -.28, .45), .17 * HW * jw), (hp(.14, -.25, .93), .125 * HW * jw)], .1); J.path([(hp(0, -.28, .3), .2 * HW), (hp(0, -.28, .92), .14 * HW)], .15); J.ell(hp(.3, -.22, .22), (.24 * HW, .27 * HW, .16 * HL), .12)
    if not pale: J.ell(hp(0, -.34, .88), (.2 * HW, .15 * HW, .12 * HL), .12)
    zz = (V.lo[2] + vox * np.arange(V.n[2]) - H0[2]) / HL; yy = (V.lo[1] + vox * np.arange(V.n[1]) - H0[1]) / HW; Lip = np.array([lip(t) for t in np.clip(zz, 0, 1)])
    plane = ((yy[:, None] - Lip[None]) * HW).astype(np.float32); inm = (zz > .24)[None] & np.ones_like(plane, bool)
    ram = sstep(.2, .32, zz)[None] * .035; J.d = np.maximum(J.d, (plane + ram)[None])                                               # jaw stays under the lip line
    cut = np.where(zz[None] > .2, -(plane - .0) , -9).astype(np.float32) - (1 - sstep(.2, .3, zz)[None]) * .4; V.d = np.where(V.d < 8, np.maximum(V.d, np.where(n0 < .02, -9, cut[None])), V.d)
    say('volume', V.n)
    # ---------------------------------------------------------------- mesh, reduce, unwrap
    v, f = V.mesh(); jv, jf = J.mesh(); hv = v; say('raw', len(f), len(jf)); v, f = reduce(v, f, int(tris * .92), True); jv, jf = reduce(jv, jf, int(tris * .08), True)
    nb = len(v); isj = np.r_[np.zeros(len(f), bool), np.ones(len(jf), bool)]; v = np.vstack([v, jv]); f = np.vstack([f, jf + nb]); vj = np.arange(len(v)) >= nb
    fc = v[f].mean(1); headf = fc[:, 2] > hb[0] - .1; boost = np.where(headf, 1.7, np.where((fc[:, 2] > 3) & (fc[:, 0] < 2), 1.25, 1.0)); uv = unwrap(v, f, boost); uv = np.stack([uv[..., 0], (1 - uv[..., 1]) * BODY_H], -1); say('unwrapped', len(f))
    def snap(p, vol, it=3):
        for _ in range(it): p = p - (vol.at(p) * .9)[:, None].clip(-.05, .05) * vol.grad(p)
        return p
    sm = lambda p, j: np.where(j[:, None], J.grad(p, .06), V.grad(p, .06)); N = sm(v, vj); N[v[:, 0] < 1e-3, 0] = 0; N = nrm(N)
    # ---------------------------------------------------------------- skeleton
    rig = Rig(); Sp = lambda z: A(0, np.interp(z, sp[:, 0], sp[:, 1]), z); rig.add('root', None, Sp(-.6)); rig.add('hips', 'root', Sp(-1.4)); rig.add('chest', 'root', Sp(.2)); segs = []
    zt = np.linspace(-3.1, S['spine'][0][0], 10)[:-1]; pn = 'hips'
    for i, z in enumerate(zt): pn = f'tail{i}'; rig.add(pn, 'hips' if i == 0 else f'tail{i - 1}', Sp(z))
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(sp[:, :2], axis=0), axis=1))]; a0 = np.interp(S['neck0'], sp[:, 0], arc)
    for i in range(6): z = np.interp(a0 + (arc[-1] - a0) * i / 6, arc, sp[:, 0]); rig.add(f'neck{i}', 'chest' if i == 0 else f'neck{i - 1}', Sp(z))
    rig.add('head', 'neck5', H0); rig.add('jaw', 'head', hp(0, -.12, .17))
    for s, k in ((1, 'L'), (-1, 'R')):
        M = A(s, 1, 1)
        for nm, q, par in (('fleg', fl, 'chest'), ('hleg', hl, 'hips')):
            for i, x in enumerate(('A', 'B', 'C')): rig.add(nm + x + k, par if i == 0 else nm + 'AB'[i - 1] + k, q[i] * M)
        rig.add('armA' + k, 'chest', WS * M); rig.add('armB' + k, 'armA' + k, WE * M); rig.add('hand' + k, 'armB' + k, WW * M)
        for i in range(4): rig.add(f'fin{i}a{k}', 'hand' + k, WW * M); rig.add(f'fin{i}b{k}', f'fin{i}a{k}', mids[i] * M)
    P = lambda n: rig.pos[rig[n]]; rr = lambda z: float(np.interp(z, sp[:, 0], sp[:, 2]))
    trunk = [('hips', P('tail0'), P('root'), 1.0 * bk), ('chest', P('chest'), P('neck0'), 1.05 * bk), ('root', P('hips') * .3 + P('root') * .7, P('chest'), .9 * bk)] + [(f'tail{i}', P(f'tail{i}'), P(f'tail{i + 1}') if i < 8 else Sp(S['spine'][0][0]), max(rr(zt[i]), .15)) for i in range(9)] \
        + [(f'neck{i}', P(f'neck{i}'), P(f'neck{i + 1}') if i < 5 else H0, rr(P(f'neck{i}')[2])) for i in range(6)] + [('head', H0 + A(0, 0, .15), hp(0, 0, 1), .6 * HW)]
    limb = [('flegAL', fl[0], fl[1], .42 * L), ('flegBL', fl[1], fl[2], .26 * L), ('flegCL', fl[2], fl[3] + A(0, 0, .5), .24 * L), ('hlegAL', hl[0], hl[1], .52 * L), ('hlegBL', hl[1], hl[2], .28 * L), ('hlegCL', hl[2], hl[3] + A(0, 0, .5), .24 * L), ('armAL', WS, WE, .36), ('armBL', WE, WW, .22), ('handL', WW, WW + A(.3, 0, 0), .2)]
    segs = [(rig[n], a, b, r) for n, a, b, r in trunk + limb]; nT = len(trunk)
    def weigh(p, j=None):
        al = np.ones((len(p), len(segs)), bool); hx = p[:, 2] > hb[0] + .05; al[hx, :] = False; al[hx, nT - 1] = True; al[hx, nT - 2] = p[hx, 2] < hb[0] + .3
        low = p[:, 1] < 2.5; al[low & (p[:, 2] > -.4), :nT] = False; al[low & (p[:, 2] <= -.4) & (p[:, 2] > -4) & (p[:, 0] > .45 * bk), :nT] = False
        fr = p[:, 2] > -.4; al[fr, nT + 3:nT + 6] = False; al[~fr, nT:nT + 3] = False; al[p[:, 1] < WS[1] - .9, nT + 6:] = False; al[(p[:, 2] < -3.4) & (p[:, 0] < .4), nT:] = False
        bad = ~al.any(1); al[bad] = True; W, js = seg_weights(p, segs, 4.0, al); full = np.zeros((len(p), len(rig.names))); np.add.at(full.T, np.array(js), W.T)
        if j is not None: full[j] = 0; full[j, rig['jaw']] = 1
        return full / full.sum(1, keepdims=True)
    W = weigh(v, vj); Ws = smooth_w(W, f[~isj], 7); W = np.where(vj[:, None], W, Ws)
    def pick(full): J_ = np.argsort(-full, 1)[:, :4]; w_ = np.take_along_axis(full, J_, 1); w_[w_ < .02] = 0; return J_, w_ / w_.sum(1, keepdims=True)
    names = rig.names; flip = np.array([names.index(n[:-1] + {'L': 'R', 'R': 'L'}[n[-1]]) if n[-1] in 'LR' and n[:-1] + 'L' in names else i for i, n in enumerate(names)])
    # ---------------------------------------------------------------- scales
    rng = np.random.default_rng(3); fr_ = v[f]; ar = np.linalg.norm(np.cross(fr_[:, 1] - fr_[:, 0], fr_[:, 2] - fr_[:, 0]), axis=1); n_c = 260000; tr = rng.choice(len(f), n_c, p=ar / ar.sum()); b = rng.dirichlet((1, 1, 1), n_c); cand = np.einsum('ij,ijk->ik', b, fr_[tr]); cj = isj[tr]
    allseg = [(a, b_, r) for _, a, b_, r in segs]
    def region(p):
        D = np.stack([np.linalg.norm(p - a - sat(((p - a) @ (b_ - a)) / ((b_ - a) @ (b_ - a)))[:, None] * (b_ - a), axis=1) / r for a, b_, r in allseg], 1); return D.argmin(1)
    axes = np.stack([nrm(b_ - a) for a, b_, _ in allseg]); axes[3:12] *= 1; ax_head = [nT - 1]
    flowdir = axes.copy(); flowdir[0] = A(0, 0, -1); flowdir[1] = A(0, -.1, -1); flowdir[2] = A(0, 0, -1); flowdir[12:18] *= -1; flowdir[nT - 1] *= -1; flowdir = nrm(flowdir)
    def scale_r(p):
        zc = p[:, 2]; r = S['scale'] * (.62 + .5 * noise(p, .35, 2)); hd = sstep(hb[0] - .6, hb[0] + .5, zc); r = r * mix(1, .52, hd); r = r * mix(1, .62, sstep(2.6, 1.0, p[:, 1]) * (p[:, 0] > .5)); r = r * mix(1, .6, sstep(-6, -12, zc)); r = r * mix(1, .7, sstep(1.4 * bk, 3.2, p[:, 0]) * (p[:, 1] > 3.6))
        return np.maximum(r, .045)
    keep = flake(cand, scale_r(cand) * .92, 1); C = cand[keep]; Cr = scale_r(C); Cf = flowdir[region(C)]; tree = cKDTree(C); say('scales', len(C))
    zd, yd = sp[:, 0], sp[:, 1]; arcs = np.r_[0, np.cumsum(np.hypot(np.diff(zd), np.diff(yd)))]; fine = np.linspace(0, arcs[-1], 1500); ztree = cKDTree(np.stack([np.interp(fine, arcs, yd), np.interp(fine, arcs, zd)], 1)); tang = nrm(np.gradient(np.stack([np.interp(fine, arcs, yd), np.interp(fine, arcs, zd)], 1), axis=0))
    def belly(p):          # 1 on the underside of trunk, neck and tail; also arc length and height above the spine line, in radii
        _, i = ztree.query(p[:, 1:], workers=-1); t = tang[i]; dy = (p[:, 1] - np.interp(fine[i], arcs, yd)) * t[:, 1] - (p[:, 2] - np.interp(fine[i], arcs, zd)) * t[:, 0]; r = np.interp(fine[i], arcs, sp[:, 2]); u = dy / np.maximum(np.hypot(p[:, 0], dy), .02)
        on = (np.hypot(p[:, 0], dy) < r * 1.75 + .25) & (p[:, 2] < hb[0] + .1); return sstep(-.62, -.8, u) * on * sstep(2.0, 2.5, p[:, 1] + (p[:, 2] < -4.5) * 3), fine[i], u, r
    def height(p, full=False):
        K = 7; d, i = tree.query(p, k=K, workers=-1); D = p[:, None] - C[i]; al = (D * Cf[i]).sum(-1); r = Cr[i]; q = (np.sum(D * D, -1) - .42 * (al + .1 * r) ** 2) / (r * r); e = 1 - .62 * q + .38 * al / r; o = np.argsort(-e, 1)[:, :2]; e1 = np.take_along_axis(e, o[:, :1], 1)[:, 0]; e2 = np.take_along_axis(e, o[:, 1:2], 1)[:, 0]; gap = sat((e1 - e2) * 3.2); cid = np.take_along_axis(i, o[:, :1], 1)[:, 0]
        h = Cr[cid] * (.17 * sat(e1) + .13 * np.sqrt(gap)); hs = h; bl, s, u, rs = belly(p); pl = .34 * bk ** .6 * np.clip(rs / .8, .35, 1.1).mean(); x = (s / pl) % 1; edge = np.minimum(sstep(0, .1, x), sstep(1, .93, x)); hb_ = .05 * edge * (.55 + .45 * (1 - x)); h = mix(h, hb_, bl)
        wr = noise(p, 2.2, 3); h = h + .05 * (wr - .5) + .006 * noise(p, 16, 2)
        if not full: return h
        return h, cid, mix(gap, edge, bl), bl, u, s
    # ---------------------------------------------------------------- paint
    def paint(size):
        att = [v[f], N[f], np.repeat(isj[:, None, None], 3, 1).astype(float)]; m, T, (p, n, jm) = raster(uv, att, size); jm = jm[:, 0] > .5; n = nrm(n); say('texels', len(p)); p2 = p.copy()
        for vol, sel in ((V, ~jm), (J, jm)): p2[sel] = snap(p[sel], vol)
        n2 = np.empty_like(n); n2[~jm] = V.grad(p2[~jm], .05); n2[jm] = J.grad(p2[jm], .05); bad = (n2 * n).sum(1) < .3; n2[bad] = n[bad]
        t1 = nrm(np.cross(n2, A(.31, .9, .27))); t2 = np.cross(n2, t1); e = .006; h, cid, gap, bl, u, s = height(p2, True); d1 = (height(p2 + t1 * e) - h) / e; d2 = (height(p2 + t2 * e) - h) / e
        g_ = np.hypot(d1, d2); lim = np.minimum(1, 1.1 / np.maximum(g_, 1e-6)); wn = nrm(n2 - (d1 * lim)[:, None] * t1 - (d2 * lim)[:, None] * t2); TT, BB = tangents(v[f], uv); tn = to_tangent(wn, n, TT[T], BB[T])
        ao = np.ones(len(p)); 
        for dist, k in ((.08, .5), (.25, .5), (.6, .45)): dd = np.where(jm, J.at(p2 + n2 * dist), V.at(p2 + n2 * dist)); ao -= k * sat((dist - np.minimum(dd, dist)) / dist) * .6
        ao = np.clip(ao, .15, 1)
        # colour: back to belly, broken by noise, with bands, pale scale rims and dirt in the seams
        N1, N2, N3 = noise(p2, .55, 4), noise(p2 + 31, 2.4, 3), noise(p2 + 77, 9, 2); up = sat(.5 + .62 * n2[:, 1] + .9 * (N1 - .5)); c = mix(A(*S['belly']), A(*S['mid']), sstep(.1, .5, up)[:, None]); c = mix(c, A(*S['back']), sstep(.48, .92, up)[:, None])
        band = np.sin(s * (1.5 if pale else 1.15) + 5 * N1 + 1.1 * np.abs(p2[:, 0])); trunkish = sstep(2.6, 1.2, p2[:, 0]) * (1 - bl); c = mix(c, A(*S['mark']), (sstep(.25, .75, band) * sstep(.4, .8, up) * trunkish * (.75 if pale else .6))[:, None])
        head = sstep(hb[0] - .3, hb[0] + .4, p2[:, 2]) * (p2[:, 0] < 1.5); hh = (p2[:, 1] - H0[1]) / HW; tt = (p2[:, 2] - H0[2]) / HL; stripe = np.exp(-((hh - .27 - .25 * (.43 - tt)) / .13) ** 2) * sstep(.8, .3, tt); c = mix(c, A(*S['mark']), (head * stripe * .8)[:, None])
        tint = rng.random(len(C)); tv = tint[cid]; c = c * mix(.84, 1.16, tv)[:, None]; c = mix(c, c * A(1.12, .98, .8), (sstep(.7, .95, (tv * 7.31) % 1) * .8)[:, None])
        c = c * mix(.62 if pale else .45, 1.05, sstep(0, .5, gap))[:, None] * mix(.75, 1.2, N3)[:, None]; rim = sstep(.35, .6, gap) * sstep(1.0, .7, gap); c = c + (rim * .07 * (.4 + up))[:, None] * A(*S['belly']); c = mix(c, A(*S['belly']) * mix(.55, 1.05, N2)[:, None] * mix(.5, 1, sstep(0, .6, gap))[:, None], (bl * .85)[:, None])
        mud = sstep(1.3, .15, p2[:, 1] + .5 * (N2 - .5)); c = mix(c, A(.16, .125, .09) * mix(.6, 1.2, N3)[:, None], (mud * .7)[:, None]); c = c * mix(.45, 1, ao)[:, None]
        # inside of the mouth: faces along the lip cut
        ly = (p2[:, 1] - H0[1]) / HW - np.array([lip(t) for t in np.linspace(0, 1, 257)])[(sat(tt) * 256).astype(int)]; mouth = head * (tt > .22) * sstep(.55, .85, np.where(jm, n2[:, 1], -n2[:, 1])) * (np.abs(ly) < .16); c = mix(c, A(*S['mouth']) * mix(.6, 1.2, N3)[:, None], mouth[:, None]); lipr = head * (tt > .25) * np.exp(-(ly / .05) ** 2) * (1 - mouth); c = c * mix(1, .45, lipr)[:, None]
        sock = np.exp(-(np.linalg.norm(p2 - eye, axis=1) / (er * 1.9)) ** 4); c = c * mix(1, .3, sock)[:, None]
        ro = np.clip(.60 + .16 * (N2 - .5) - .16 * sstep(.4, .9, gap) + .2 * (1 - sstep(0, .4, gap)) + .12 * mud - .3 * mouth, .22, .95)
        col = np.zeros((size, size, 3)); nm = np.zeros((size, size, 3)); nm[..., 2] = 1; orm = np.zeros((size, size, 3)); col[m] = c; nm[m] = tn; orm[m] = np.stack([ao, ro, 0 * ro], -1); col, nm, orm = fill(col, m), fill(nm, m), fill(orm, m)
        def rect(R, fn):
            x0, y0, x1, y1 = [int(round(q * size)) for q in (R[0] - .003, R[1] - .003, R[2] + .003, R[3] + .003)]; gx, gy = np.meshgrid((np.arange(x0, min(x1, size)) / size - R[0]) / (R[2] - R[0]), (np.arange(y0, min(y1, size)) / size - R[1]) / (R[3] - R[1])); q = np.stack([np.cos(gx * 6.283) * .6, np.sin(gx * 6.283) * .6, gy * 5], -1); c_, h_, r_ = fn(gx, gy, q.reshape(-1, 3), gx.shape); sl = (slice(y0, y0 + gx.shape[0]), slice(x0, x0 + gx.shape[1])); col[sl] = c_; gyy, gxx = np.gradient(h_); nn = nrm(np.stack([-gxx, gyy, np.ones_like(h_)], -1)); nm[sl] = nn; orm[sl] = np.stack([np.ones_like(h_), r_, h_ * 0], -1)
        px = size / 2048
        def horn(x, y, q, sh): n_ = noise(q * [2, 2, .5], 3, 4).reshape(sh); ring = np.sin(y * 95 + 5 * n_) * (1 - y); a, b_ = map(lambda k: A(*k), S['horn']); c_ = mix(a, b_, sstep(.15, .95, y + .35 * (n_ - .5))[..., None]) * mix(.7, 1.25, n_)[..., None] * (1 + .12 * ring)[..., None]; return c_, (ring * 1.2 + 3 * n_) * px, .42 + .25 * n_
        def skin(x, y, q, sh): n_ = noise(q, 5, 4).reshape(sh); c_ = mix(A(*S['mid']) * .55, A(*S['back']), sstep(.1, .9, y)[..., None]) * mix(.6, 1.35, n_)[..., None]; return c_, (7 * n_ + .5 * np.sin(y * 140 + 8 * n_)) * px, .6 + .2 * n_
        def tooth(x, y, q, sh): n_ = noise(q, 4, 3).reshape(sh); return mix(A(.24, .16, .09), A(.78, .72, .58), sstep(0, .55, y)[..., None]) * mix(.8, 1.1, n_)[..., None], 2 * n_ * px, .28 + .2 * n_
        def iris(x, y, q, sh):
            X, Y = x * 2 - 1, y * 2 - 1; r = np.hypot(X, Y); an = np.arctan2(Y, X); fib = noise(np.stack([np.cos(an) * 3, np.sin(an) * 3, r * 1.5], -1).reshape(-1, 3), 3, 3).reshape(sh); c_ = A(*S['eye']) * mix(.35, 1.5, fib)[..., None] * mix(1.25, .3, sstep(.15, .62, r))[..., None]; c_ = mix(c_, A(.012, .01, .01), np.maximum(sstep(.62, .72, r), sstep(1.12, .9, (X / .11) ** 2 + (Y / .52) ** 2))[..., None]); return c_, r * 0, r * 0 + .08
        for R, fn in ((R_HORN, horn), (R_SKIN, skin), (R_TOOTH, tooth), (R_EYE, iris)): rect(R, fn)
        s8 = lambda x: (np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055).clip(0, 1) * 255 + .5).astype(np.uint8); lin = lambda x: ((x).clip(0, 1) * 255 + .5).astype(np.uint8); return s8(col), lin(nm * .5 + .5), lin(orm)
    # ---------------------------------------------------------------- horns, teeth, claws, fingers, eyes
    def assemble(v, f, uv, N, W, detail):
        M = Mesh(); fl_, i_ = np.unique(np.c_[f.reshape(-1), np.round(uv.reshape(-1, 2) * 16384)], axis=0, return_index=True)[0:2]; key = np.c_[f.reshape(-1), np.round(uv.reshape(-1, 2) * 16384)]; uq, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); vi = f.reshape(-1)[first]; j4, w4 = pick(W[vi]); uu = uv.reshape(-1, 2)[first]; F = inv.reshape(-1, 3)
        M.add(v[vi], N[vi], uu, F, j4, w4); p, n, u_, F2 = mirror(v[vi], N[vi], uu, F); M.add(p, n, u_, F2, flip[j4], w4)
        def piece(pts, rad, joint, R, sides=6, both=True, **kw):
            sides = max(3, int(sides * detail)); p, n, u_, F, ring = tube(pts, rad, sides, R, **kw); j = rig[joint] if isinstance(joint, str) else joint; M.add(p, n, u_, F, j)
            if both: p, n, u_, F = mirror(p, n, u_, F); M.add(p, n, u_, F, flip[j])
        def horn(base, d, ln, r, joint, bend=(0, 0, 0), seg=8, R=R_HORN, both=True, **kw):
            seg = max(2, int(seg * detail)); t = np.linspace(0, 1, seg + 1)[:, None]; pts = A(*base) + nrm(A(*d)) * ln * t + A(*bend) * ln * t * t; piece(pts, r * (1 - t[:, 0] ** 1.5 * .97), joint, R, both=both, **kw)
        surf = lambda z: Sp(z) + A(0, float(np.interp(z, sp[:, 0], sp[:, 2])), 0)
        def on(p0, d): p = A(*p0); d = nrm(A(*d)); ts = np.linspace(0, 2.6, 60); q = p + d * ts[:, None]; s_ = V.at(q); i = np.argmax(s_ > 0); return q[max(i - 1, 0)]
        def bone_at(z): c_ = [n_ for n_ in names if n_[:4] in ('neck', 'tail')] + ['hips', 'chest', 'root']; return ('chest' if -.2 < z <= S['neck0'] else 'hips' if -3.1 < z <= -.2 else min((n_ for n_ in c_ if n_[:4] == ('neck' if z > 0 else 'tail')), key=lambda n_: (0 if (rig.pos[rig[n_]][2] <= z if z > 0 else rig.pos[rig[n_]][2] >= z) else 99) + abs(rig.pos[rig[n_]][2] - z)))
        if pale:
            horn(hp(.3, .5, .1), (.22, .30, -1), 2.1, .13, 'head', (.05, .16, 0), 10, sides=8); horn(hp(.45, .28, .06), (.42, .05, -1), 1.15, .085, 'head', (.05, .12, 0)); horn(hp(.5, .02, .1), (.5, -.12, -1), .7, .06, 'head', (0, .1, 0)); horn(hp(.24, -.42, .3), (.12, -.55, -.8), .42, .04, 'jaw', (0, -.1, -.2), 5)
        else:
            horn(hp(.50, .52, .2), (.85, .35, -.35), 1.75, .25, 'head', (-.1, -.12, 1.0), 12, sides=9); horn(hp(.58, .3, .08), (.7, .1, -.9), 1.0, .15, 'head', (.05, .1, -.1)); horn(hp(0, .36, .82), (0, 1, .12), .62, .19, 'head', (0, 0, -.35), 7, both=False, sides=8); horn(hp(0, .42, .62), (0, 1, -.1), .34, .13, 'head', (0, 0, -.3), 5, both=False)
            horn(hp(.24, -.2, .86), (.45, .55, .5), .62, .085, 'jaw', (-.12, .5, -.1), 8); horn(hp(.42, -.36, .32), (.8, -.35, -.5), .55, .09, 'jaw', (0, .1, -.3)); horn(hp(.36, -.4, .5), (.7, -.5, -.4), .42, .07, 'jaw', (0, .1, -.3), 5)
        nt = 13 if pale else 11
        for i in range(nt):
            t = .36 + .58 * i / (nt - 1); a = abs(math.sin(i * 2.4 + 1)); fang = math.exp(-((t - .86) / .06) ** 2) + .5 * math.exp(-((t - .6) / .05) ** 2); wx = (mix(.40, .21, sat((t - .36) / .58)) if pale else mix(.56, .30, sat((t - .36) / .58)))
            horn(hp(wx, lip(t) + .06, t), (.12, -1, .02), (.10 + .06 * a + .15 * fang) * (1 if pale else 1.35), .026 + .014 * fang, 'head', (0, 0, -.25), 4, R_TOOTH, sides=5); horn(hp(wx * .8, lip(t) - .07, t + .02), (.08, 1, .02), (.09 + .05 * a + .08 * fang) * (1 if pale else 1.3), .024 + .01 * fang, 'jaw', (0, 0, -.2), 4, R_TOOTH, sides=5)
        piece([hp(0, -.2, .25), hp(0, -.15, .5), hp(0, -.13, .72), hp(0, -.17, .84)], [.13 * HW, .12 * HW, .08 * HW, .01], 'jaw', R_SKIN, both=False, up=(1, 0, 0), flat=1.0)
        for e_, d, bn in toes: horn(e_ + A(0, .05, 0) - d * .08, d + A(0, .12, 0), .42 * L ** .7, .085 * L, bn + 'legCL', (0, -.55, 0), 6)
        horn(WW + A(0, .05, .1), (.2, .25, 1), .7, .1, 'handL', (0, -.5, 0), 6)
        # wing fingers
        for i in range(4):
            t = np.linspace(0, 1, max(4, int(13 * detail)) if detail > .5 else 5); pts = np.array([(1 - q) ** 2 * WW + 2 * q * (1 - q) * (2 * mids[i] - .5 * (WW + tips[i])) + q * q * tips[i] for q in t]); rad = np.interp(t, [0, .1, .44, .5, .56, .97, 1], [.115, .085, .062, .085, .055, .025, .004]) * (1 if pale else 1.25); p, n, u_, F, ring = tube(pts, rad, max(3, int(6 * detail)), R_SKIN); wb = sstep(.36, .6, t[ring]); wh = sstep(.12, 0, t[ring]) * .5
            j4_ = np.tile([rig['handL'], rig[f'fin{i}aL'], rig[f'fin{i}bL'], 0], (len(p), 1)); w4_ = np.stack([wh, 1 - wh - wb, wb, 0 * wb], 1); M.add(p, n, u_, F, j4_, w4_); q = mirror(p, n, u_, F); M.add(*q, flip[j4_], w4_)
        # back: sail spines for the pale one, armour plates for the rust one
        if pale:
            for z, h in SAIL: b0 = surf(z) - A(0, .08, 0); horn(b0, (0, 1, -.55), h, .045, bone_at(z), (0, 0, -.2), 6, both=False, sides=5)
            for z in np.arange(1.2, -11.5, -.5): h = .16 + .16 * sstep(-12, 0, z); horn(surf(z) - A(0, .05, 0), (0, .8, -1), h * 1.5, h * .3, bone_at(z), (0, 0, -.2), 3, both=False, sides=4)
            for x, h in FAN: horn(Sp(-14.1), (x, .06, -1), h, .045, 'tail8', (0, .05, 0), 5, both=x > 0, sides=5)
        else:
            for row, (ang, sz) in enumerate(((0.22, 1.0), (.62, .85), (1.02, .62))):
                for z in np.arange(4.9, -9.0, -.78):
                    z = z - .39 * (row % 2); r = float(np.interp(z, sp[:, 0], sp[:, 2])); 
                    if (row > 0 and z > 4.2) or (abs(z - .9) < 1.3 and row > 0): continue
                    if .2 < z < 2.0: continue                       # the rider sits here
                    d = A(math.sin(ang), math.cos(ang), 0); b0 = on(Sp(z), d) - d * .1; h = (.34 + .5 * r / 1.6) * sz; pts = b0 + np.outer(np.linspace(0, 1, 5), (d * .75 + A(0, .1, -.95)) * h); piece(pts, h * A(.46, .5, .4, .2, .01), bone_at(z), R_HORN, sides=6, flat=1.0 if row else .75, up=np.cross(d, [0, 0, 1.]) if row else (1, 0, 0))
            for i in range(9): a = i * 2.4; d = A(math.cos(a), math.sin(a), .35 * math.sin(a * 2.2)); horn(Sp(-10.4 + .3 * math.sin(a * 1.7)) + d * .38, d, .5, .13, 'tail8', (0, 0, -.2), 4, both=False)
        # eyes: a dome whose uv looks straight at the pupil
        fw = nrm(A(1, .12, .42)); a_, b_ = nrm(np.cross([0, 1, 0], fw)), None; b_ = np.cross(fw, a_); nr = max(2, int(6 * detail)); th = np.linspace(0, 1.75, nr + 1); k = max(6, int(14 * detail)); ph = np.arange(k + 1) / k * 2 * np.pi; X = np.sin(th)[:, None] * np.cos(ph); Y = np.sin(th)[:, None] * np.sin(ph); Z = np.cos(th)[:, None] * np.ones(k + 1); n = X[..., None] * a_ + Y[..., None] * b_ + Z[..., None] * fw; p = eye + n * er; rad = (th / 1.75)[:, None] * .98
        u_ = np.stack([mix(R_EYE[0], R_EYE[2], .5 + .5 * rad * np.cos(ph)), mix(R_EYE[1], R_EYE[3], .5 - .5 * rad * np.sin(ph))], -1); i, j = np.meshgrid(np.arange(nr), np.arange(k), indexing='ij'); q = (i * (k + 1) + j).ravel(); F = np.concatenate([np.stack([q, q + k + 1, q + 1], 1), np.stack([q + 1, q + k + 1, q + k + 2], 1)]); p, n, u_ = p.reshape(-1, 3), n.reshape(-1, 3), u_.reshape(-1, 2)
        if np.einsum('ij,ij->i', np.cross(p[F[:, 1]] - p[F[:, 0]], p[F[:, 2]] - p[F[:, 0]]), n[F[:, 0]] + n[F[:, 2]]).sum() < 0: F = F[:, ::-1]
        M.add(p, n, u_, F, rig['head']); M.add(*mirror(p, n, u_, F), rig['head']); return M
    SAIL = [(z, .35 + 1.25 * math.sin(math.pi * sat((8.1 - z) / 6.6)) ** .8) for z in np.linspace(7.9, 1.9, 11)]; FAN = [(0, 1.9), (.35, 1.8), (.75, 1.45)]
    # ---------------------------------------------------------------- wing skin
    def skins(detail):
        M = Mesh(); nu, nv = max(3, int(9 * detail)), max(5, int(18 * detail)); q3 = lambda i, t: (1 - t) ** 2 * WW + 2 * t * (1 - t) * (2 * mids[i] - .5 * (WW + tips[i])) + t * t * tips[i]; hd_, fa, fb = rig['handL'], [rig[f'fin{i}aL'] for i in range(4)], [rig[f'fin{i}bL'] for i in range(4)]; nj = len(names)
        def fw_(i, t): w_ = np.zeros(nj); b_ = float(sstep(.36, .6, t)); h_ = float(sstep(.12, 0, t)) * .5; w_[hd_] += h_; w_[fa[i]] += 1 - h_ - b_; w_[fb[i]] += b_; return w_
        def sheet(fn, uvr, nu=nu, nv=nv, both=True):
            g = [[fn(a / nu, b_ / nv) for a in range(nu + 1)] for b_ in range(nv + 1)]; p = np.array([[x[0] for x in r] for r in g]).reshape(-1, 3); w_ = np.array([[x[1] for x in r] for r in g]).reshape(-1, nj); uu = np.array([[(mix(uvr[0], uvr[2], a / nu), mix(uvr[1], uvr[3], b_ / nv)) for a in range(nu + 1)] for b_ in range(nv + 1)]).reshape(-1, 2)
            i, j = np.meshgrid(np.arange(nv), np.arange(nu), indexing='ij'); q = (i * (nu + 1) + j).ravel(); F = np.concatenate([np.stack([q, q + 1, q + nu + 1], 1), np.stack([q + 1, q + nu + 2, q + nu + 1], 1)]); n = smooth_normals(p, F)
            if n[:, 1].sum() < 0: F = F[:, ::-1]; n = -n
            j4, w4 = pick(w_ / w_.sum(1, keepdims=True)); M.add(p, n, uu, F, j4, w4)
            if both: a, b_, c_, d = mirror(p, n, uu, F); M.add(a, b_, c_, d, flip[j4], w4)
        for k in range(3):
            def fn(a, t, k=k): t2 = t * (1 - .2 * math.sin(math.pi * a) * t * t) + .004; p = mix(q3(k, t2), q3(k + 1, t2), a) + A(0, .38 * math.sin(math.pi * a) * t * (1 - .3 * t), 0); return p, fw_(k, t2) * (1 - a) + fw_(k + 1, t2) * a
            sheet(fn, (k / 5 + .004, .004, (k + 1) / 5 - .004, .996))
        def arm(t):                      # elbow edge of the inner panel: shoulder → elbow → wrist → last fingertip
            w_ = np.zeros(nj); l = np.r_[0, np.cumsum([np.linalg.norm(WE - WS), np.linalg.norm(WW - WE), np.linalg.norm(tips[3] - WW)])]; d = t * l[-1]
            if d < l[1]: q = d / l[1]; e = float(sstep(.8, 1, q)) * .5; w_[rig['armAL']] = 1 - e; w_[rig['armBL']] = e; return mix(WS, WE, q), w_
            if d < l[2]: q = (d - l[1]) / (l[2] - l[1]); e = float(sstep(.2, 0, q)) * .5; g = float(sstep(.8, 1, q)) * .5; w_[rig['armAL']] = e; w_[rig['armBL']] = 1 - e - g; w_[hd_] = g; return mix(WE, WW, q), w_
            q = (d - l[2]) / (l[3] - l[2]); return q3(3, q), fw_(3, q)
        FA, FB = A(.62 * bk, top - .45, .6), A(.62 * bk, 3.35, -3.6)
        def inner(a, t):
            t2 = t * (1 - .13 * math.sin(math.pi * a) * t); p, w_ = arm(t2); g = mix(FA, FB, t2); g[0] = max(.25, float(np.interp(g[2], sp[:, 0], sp[:, 2])) * .82); wb_ = np.zeros(nj); z = g[2]; h_ = float(sstep(.4, -1.6, z)); wb_[rig['chest']] = 1 - h_; wb_[rig['hips']] = h_; ea = a * a * (3 - 2 * a); return mix(p, g, a) + A(0, .4 * math.sin(math.pi * a) * t, 0), w_ * (1 - ea) + wb_ * ea
        sheet(inner, (.604, .004, .796, .996), nu + 2, nv + 4)
        def lead(a, t):
            w_ = np.zeros(nj); d1, d2 = np.linalg.norm(WE - WS), np.linalg.norm(WW - WE); d = t * (d1 + d2); q = d / d1 if d < d1 else (d - d1) / d2; p = mix(WS, WE, q) if d < d1 else mix(WE, WW, q); e = float(sstep(.55, 1, q)) * .5 if d < d1 else .5 + .5 * float(sstep(0, .45, q)); w_[rig['armAL']] = 1 - e; w_[rig['armBL']] = e; f0 = mix(A(.55 * bk, top - .3, 2.5), WW, t); wl = np.zeros(nj); wl[rig['chest']] = (1 - t); wl[rig['armBL']] = t; return mix(p, mix(p, f0, .34), a), w_ * (1 - a) + wl * a
        sheet(lead, (.804, .004, .896, .55), max(2, nu // 2), nv)
        if pale:
            zs = [z for z, _ in SAIL]; hs = [h for _, h in SAIL]
            def sail(a, t): z = float(np.interp(t, np.linspace(0, 1, 11), zs)); h = float(np.interp(t, np.linspace(0, 1, 11), hs)) * (1 - .16 * abs(math.sin(math.pi * t * 10))); b0 = Sp(z) + A(0, rr(z) - .1, 0); w_ = weigh(Sp(z)[None])[0]; return b0 + A(0, 1, -.55) / 1.141 * h * a + A(0, 0, -.2) * h * a * a, w_
            sheet(sail, (.904, .56, .996, .996), max(2, nu // 3), 20 if detail > .5 else 10, both=False)
            tl = np.zeros(nj); tl[rig['tail8']] = 1
            def fan(a, t): x = mix(-.75, .75, a); h = float(np.interp(abs(x), [0, .35, .75], [1.9, 1.8, 1.45])) * (1 - .14 * abs(math.sin(math.pi * a * 4))) * t; d = A(x, .06, -1); return Sp(-14.1) + d / np.linalg.norm(d) * h + A(0, .05 * h * t, 0), tl
            sheet(fan, (.904, .004, .996, .55), 8 if detail > .4 else 4, 4, both=False)
        return M
    def paint_skin(sz):
        y, x = np.meshgrid(np.arange(sz) / sz, np.arange(sz) / sz, indexing='ij'); pan = np.floor(x * 5); u = x * 5 % 1; q = np.stack([x * 14, y * 9, pan * 3.1], -1).reshape(-1, 3); n1 = noise(q, .8, 4).reshape(sz, sz); n2 = noise(q + 9, 5, 4).reshape(sz, sz); n3 = noise(q * [3, .7, 1] + 40, 3, 3).reshape(sz, sz)
        vein = np.zeros((sz, sz)); wob = (n1 - .5) * .22 + (n2 - .5) * .035      # vessels leave the finger bones and fork towards the trailing edge
        for k, (cnt, wd, amt) in enumerate(((5, .0105, 1), (9, .0065, .75), (17, .0042, .55))):
            for side in (0, 1):
                a_ = u if side == 0 else 1 - u; ph = (y + wob * (1 + .4 * k) - a_ * (.62 - .12 * k) + .13 * k) * cnt; dist = np.abs(ph % 1 - .5) / cnt; reach = sstep(.62 - .08 * k, .1, a_ + .25 * (n1 - .5)); taper = mix(1.0, .35, sat(a_ * 1.7)); vein = np.maximum(vein, np.exp(-(dist / (wd * taper)) ** 2) * amt * reach)
        a, b_ = A(*S['mem'][0]), A(*S['mem'][1]); edge = sstep(.09, 0, np.minimum(u, 1 - u)); t = sat(edge * .8 + sstep(.6, 1.0, y + .3 * (n1 - .5)) * .4 + vein * .34); c = mix(a, b_, t[..., None]) * mix(.7, 1.2, n2)[..., None] * mix(.82, 1.15, n1)[..., None]; c = mix(c, A(*S['mark']), (sstep(.58, .76, n1) * .3)[..., None]); wr = noise(q * [6, .8, 1] + 17, 2.2, 3).reshape(sz, sz); h = (vein * 1.6 + wr * 7 + n2 * 2.5 + n3 * 2 + edge * 3) * sz / 1024; gy, gx = np.gradient(h); nn = nrm(np.stack([-gx, gy, np.ones_like(h) * 1.6], -1)); s8 = lambda x: ((1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055).clip(0, 1) * 255).astype(np.uint8)
        return s8(c), ((nn * .5 + .5) * 255).astype(np.uint8)
    # ---------------------------------------------------------------- clips
    FPS = 20
    def clip(name, dur, fn, loop=True):
        t = np.arange(int(round(dur * FPS)) + 1) / FPS; R = {}; Tn = []
        for x in t: pose, off = fn(x / dur % 1 if loop else x / dur); [R.setdefault(k, []).append(pose.get(k, rot())) for k in names]; Tn.append(rig.pos[0] + A(*off))
        R = {k: v_ for k, v_ in R.items() if np.ptp(np.array(v_), axis=0).max() > 1e-4 or abs(v_[0][3]) < .99999}; return name, t, R, {'root': Tn}
    def wings(pose, fold, el=0., sweep=0., fe=0., he=0., tip=0., twist=0., lag=0.):
        for s, k in ((1, 'L'), (-1, 'R')):
            r_ = lambda x, y, z: rot(x, s * y, s * z)
            pose['armA' + k] = r_(mix(twist, -.15, fold), mix(sweep, 1.02, fold), mix(el, .34, fold)); pose['armB' + k] = r_(0, mix(fe, -2.35, fold), mix(tip * .5, -.12, fold)); pose['hand' + k] = r_(mix(0, .1, fold), mix(he, 2.35, fold), mix(tip * .7, -.32, fold)); ca = (0, .62, 1.02, 1.42)
            for i in range(4): cl = -ca[i] * mix(.06 * lag, .9, fold) + .05 * fold * i; pose[f'fin{i}a{k}'] = r_(0, cl, mix(tip, .02 * i, fold)); pose[f'fin{i}b{k}'] = r_(0, cl * .06, mix(tip * .9, 0, fold))
    def legs(pose, tuck, ph=None, amp=0.):
        for s, k, o in ((1, 'L', 0), (-1, 'R', .5)):
            for nm, a, off in (('fleg', (1.15, -1.7, 1.2), .0), ('hleg', (1.25, -.75, 1.35), .5)):
                g = ph; sw = lf = 0.
                if g is not None: q = (g + o + off * .5 + (.25 if nm == 'fleg' else 0)) % 1; sw = mix(1, -1, q / .62) if q < .62 else mix(-1, 1, float(sstep(0, 1, (q - .62) / .38))); lf = math.sin(math.pi * (q - .62) / .38) if q > .62 else 0
                pose[nm + 'A' + k] = rot(a[0] * tuck - sw * amp * .34 - lf * amp * .12); pose[nm + 'B' + k] = rot(a[1] * tuck + (-1 if nm == 'fleg' else 1) * lf * amp * .6); pose[nm + 'C' + k] = rot(a[2] * tuck + sw * amp * .34 + (1.0 if nm == 'fleg' else -.55) * lf * amp * .6)
    TAU = 2 * math.pi
    def chainp(pose, neck=0., head=0., yaw=0., tail=0., tyaw=0., wave=0., ph=0.):
        for i in range(6): pose[f'neck{i}'] = rot(neck * (1 if i < 3 else -.55) + wave * .02 * math.sin(ph - i * .5), yaw / 6, 0)
        pose['head'] = rot(head, yaw * .2, 0)
        for i in range(9): pose[f'tail{i}'] = rot(tail * (.5 if i > 4 else 1) + wave * .025 * math.sin(ph - 1 - i * .5), tyaw * math.sin(ph - i * .55) * (.4 + i * .09), 0)
    fly_neck, fly_head = (.17, -.05) if pale else (.03, .0)
    def idle(x): p = {}; a = TAU * x; wings(p, 1 + .01 * math.sin(a)); legs(p, 0); chainp(p, -.03 + .012 * math.sin(a), .10 + .03 * math.sin(a + 1), .28 * math.sin(a) * abs(math.sin(a)), .01, .11, 1, a); p['chest'] = rot(.012 * math.sin(a)); p['jaw'] = rot(.03 + .02 * math.sin(a * 2)); return p, (0, .025 * math.sin(a), 0)
    def walk(x): p = {}; a = TAU * x; wings(p, 1 + .015 * math.sin(2 * a)); legs(p, 0, x, 1.0); chainp(p, .02 + .02 * math.sin(2 * a), .02 - .03 * math.sin(2 * a), .1 * math.sin(a), .0, .14, 1.2, a); p['chest'] = rot(.02 * math.sin(2 * a), .05 * math.sin(a), .03 * math.sin(a)); p['hips'] = rot(0, -.06 * math.sin(a), -.03 * math.sin(a)); p['jaw'] = rot(.04); return p, (0, .05 * math.cos(2 * a) - .06, 0)
    def fly(x, amp=1.):
        p = {}; a = TAU * x; up_ = max(0, -math.sin(a)); wings(p, 0, .12 + .62 * amp * math.cos(a), .06 + .16 * amp * math.sin(a) + .2 * amp * up_, -.5 * amp * up_, .6 * amp * up_, .3 * amp * math.cos(a - .95) , .22 * amp * -math.sin(a), 6 * amp * up_); legs(p, 1); chainp(p, fly_neck - .02 * amp * math.sin(a), fly_head, 0, .03, .05, 1.6 * amp + .5, a); p['jaw'] = rot(.03); p['chest'] = rot(.03 * amp * math.sin(a)); return p, (0, -.38 * amp * math.cos(a - .5), 0)
    def glide(x): return fly(x, .07)
    def breathe(x): p, o = fly(x, .55); chainp(p, fly_neck + .03, fly_head + .16, .10 * math.sin(TAU * x), .03, .05, .8, TAU * x); p['head'] = rot(fly_head - .1); p['jaw'] = rot(.62 + .04 * math.sin(TAU * 3 * x)); return p, o
    def dive(x): p, o = fly(x, .03); a = TAU * x; wings(p, .52, el=-.05, sweep=.35, tip=.02 * math.sin(3 * a)); legs(p, 1); chainp(p, fly_neck + .02, fly_head + .06, 0, -.01, .02, .4, a); return p, (0, .05 * math.sin(a), 0)
    def land(x):       # flare, reach for the ground, take the weight, fold
        p = {}; fl_, dn, fo = float(sstep(0, .3, x) * (1 - sstep(.45, .7, x))), float(sstep(.3, .6, x)), float(sstep(.62, 1, x)); b_ = math.cos(TAU * x * 2.2) * (1 - fo); wings(p, fo, .30 + .5 * b_ * (1 - dn * .5), .05 - .15 * fl_, 0, .1 * (1 - b_), .2 * b_, -.35 * fl_); squat = float(sstep(.5, .62, x) * (1 - sstep(.66, .95, x))); legs(p, (1 - dn) + .22 * squat); chainp(p, mix(fly_neck, -.03, dn), mix(fly_head, .10, dn) + .2 * fl_, 0, .03 * (1 - dn), .08, 1, TAU * x); p['root'] = rot(-.42 * fl_); return p, (0, 1.9 * (1 - dn) ** 2 - .28 * squat, 0)
    def bite(x): p = {}; wings(p, 1 - .28 * math.sin(math.pi * x)); legs(p, 0); b_ = float(sstep(0, .32, x) * (1 - sstep(.34, .5, x))); l = float(sstep(.34, .5, x) * (1 - sstep(.62, 1, x))); chainp(p, -.13 * b_ + (.24 if pale else .13) * l, .12 * b_ - .45 * l, 0, 0, .1, 1, TAU * x); p['jaw'] = rot(.04 + .7 * b_ + .6 * l * (1 - float(sstep(.5, .56, x)))); p['chest'] = rot(-.10 * b_ + .13 * l); return p, (0, -.12 * l, -.35 * b_ + .8 * l * (1 if pale else .7))
    def roar(x): p = {}; e = float(sstep(0, .22, x) * (1 - sstep(.78, 1, x))); wings(p, 1 - .62 * e, el=.55, tip=.1 * math.sin(20 * x)); legs(p, 0); chainp(p, -.09 * e, .12 - .42 * e, .16 * math.sin(TAU * 1.5 * x) * e, .02, .12, 1, TAU * x); p['jaw'] = rot(.04 + .72 * e + .03 * e * math.sin(60 * x)); p['chest'] = rot(-.13 * e); return p, (0, 0, 0)
    def die(x): p = {}; e = float(sstep(.05, .8, x)); wings(p, 1 - .55 * float(sstep(0, .5, x)), el=-.05 - .3 * e, tip=-.1 * e); legs(p, .8 * e); chainp(p, .10 * e if not pale else .20 * e, .35 * e, .7 * e, .06 * e, .1 * (1 - e), 1 - e, TAU * x); p['root'] = rot(0, 0, .28 * e); p['jaw'] = rot(.5 * e); return p, (0, -(2.25 if pale else 1.85) * e, 0)
    clips = [clip('Idle', 5, idle), clip('Walk', 1.8, walk), clip('Fly', 1.3 if pale else 1.7, fly), clip('Glide', 4, glide), clip('Dive', 2, dive), clip('Land', 2.4, land, False), clip('Breathe', 1.4, breathe), clip('Bite', 1.5, bite, False), clip('Roar', 3, roar, False), clip('Death', 3, die, False)]
    # ---------------------------------------------------------------- write
    ta = [img_bytes(x, 88) for x in paint(size)]; sk = [img_bytes(x, 86) for x in paint_skin(size // 2)]; say('painted'); base = f'dragon_{kind}{tag}'
    mats = [dict(name='hide', color=ta[0], normal=ta[1], orm=ta[2]), dict(name='wingskin', color=sk[0], normal=sk[1], rough=.62, double=True)]
    LV = [(assemble(v, f, uv, N, W, 1.0), skins(1.0))]; info = {}
    for i, (body, mem) in enumerate(LV): info[f'lod{i}'] = body.tris() + mem.tris()
    write_glb(os.path.join(out, base + '.glb'), [('hide', LV[0][0], 0), ('wingskin', LV[0][1], 1)], rig, clips, mats, dict(eye=eye.tolist(), mouth=hp(0, -.15, .95).tolist(), saddle=(Sp(1.25 if pale else 1.1) + A(0, rr(1.2) + (.32 if pale else .1), 0)).tolist()))
    if not tag:             # far versions share the skeleton and clip names; same atlas, so they carry no textures of their own
        for i, (n_, d) in enumerate(((tris // 4, .5), (tris // 16, .34)), 1):
            import bpy
            fv, ff, fu = lod(v, f, uv, n_); fN = N[cKDTree(v).query(fv)[1]]; fW = W[cKDTree(v).query(fv)[1]]; b_, m_ = assemble(fv, ff, fu, fN, fW, d), skins(d); info[f'lod{i}'] = b_.tris() + m_.tris(); write_glb(os.path.join(out, f'{base}_lod{i}.glb'), [('hide', b_, 0), ('wingskin', m_, 1)], rig)
    say('done', info, len(names), 'joints'); return dict(file=base + '.glb', triangles=info, joints=len(names), clips=[c_[0] for c_ in clips], materials=['hide', 'wingskin'])

def lod(v, f, uv, tris, half=True):
    """Reduce while keeping the atlas: Blender's collapse carries the uv layer along."""
    import bpy
    from kit import _obj, _read
    o = _obj(v, f); L = o.data.uv_layers.new(name='u'); L.data.foreach_set('uv', uv.reshape(-1)); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, tris / len(f)); m.use_collapse_triangulate = True
    if half: g = o.vertex_groups.new(name='edge'); g.add(np.flatnonzero(v[:, 0] < 1e-3).tolist(), 1, 'ADD'); m.vertex_group = 'edge'; m.invert_vertex_group = True      # the mirror edge stays put
    bpy.ops.object.modifier_apply(modifier='d'); r = _read(o); bpy.data.objects.remove(o); return r

if __name__ == '__main__':
    a = sys.argv[1:]; out = a[0]; os.makedirs(out, exist_ok=True); opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
    for k in [x for x in a[1:] if x in SPEC] or list(SPEC): r = build(k, out, opt('--size', 2048), opt('--tris', 16000), '_hero' if '--hero' in a else ''); json.dump(r, open(os.path.join(out, r['file'][:-4] + '.json'), 'w'), indent=1)
