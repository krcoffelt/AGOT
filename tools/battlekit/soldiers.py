"""Soldiers of the two armies at Gullmarch Strand: a swordsman, a spearman and an archer each. Original designs.

  python soldiers.py <out dir> [wardens|levy]

Merrow Wardens: teal and bone, tall helms with a bronze brow, mail and long surcoats, a lantern badge.
Harrow Levy: rust and ochre, broad iron hats, quilted coats and hoods, three ploughed furrows.
One 2K atlas and one skeleton per army. Each soldier: lod0 about 3,000 triangles, lod1 about 400, lod2 about 60.
"""
import sys, os, json, math, time
from kit import *
from dragons import lod

ARMY = dict(
    wardens=dict(cloth=(.022, .098, .108), cloth2=(.50, .45, .35), pad=(.27, .235, .175), leather=(.085, .05, .03), metal=(.40, .41, .42), trim=(.42, .25, .09), hair=(.10, .06, .035), skin=(.52, .32, .23)),
    levy=dict(cloth=(.175, .046, .022), cloth2=(.36, .215, .06), pad=(.25, .16, .065), leather=(.075, .042, .024), metal=(.24, .235, .23), trim=(.20, .18, .17), hair=(.17, .08, .035), skin=(.50, .30, .21)))
MATS = ['skin', 'hair', 'cloth', 'cloth2', 'pad', 'leather', 'mail', 'metal', 'trim']
JOINTS = [('hips', None, (0, 1.0, 0)), ('spine', 'hips', (0, 1.12, 0)), ('chest', 'spine', (0, 1.28, 0)), ('neck', 'chest', (0, 1.5, 0)), ('head', 'neck', (0, 1.59, .01))]
SH, EL, WR, HA = A(.195, 1.445, -.005), A(.285, 1.18, -.02), A(.35, .945, .015), A(.372, .865, .025)
SPREAD = .30; _t = lambda p: SH + np.array([[math.cos(SPREAD), -math.sin(SPREAD), 0], [math.sin(SPREAD), math.cos(SPREAD), 0], [0, 0, 1]]) @ (p - SH); EL, WR, HA = _t(EL), _t(WR), _t(HA)      # arms held clear of the body at bind; every clip lowers them again
HI, KN, AN, TO = A(.1, .95, 0), A(.115, .52, .015), A(.12, .095, -.02), A(.13, .035, .15)
for s_, k_ in ((1, 'L'), (-1, 'R')):
    m_ = A(s_, 1, 1); JOINTS += [('armA' + k_, 'chest', SH * m_), ('armB' + k_, 'armA' + k_, EL * m_), ('hand' + k_, 'armB' + k_, WR * m_), ('legA' + k_, 'hips', HI * m_), ('legB' + k_, 'legA' + k_, KN * m_), ('foot' + k_, 'legB' + k_, AN * m_)]

VOX, TRIS, GEAR, LODS = .0095, 3000, 1.0, ((400, .4), (60, .25))      # --hero swaps these for the Unreal set

def body(army, kind):
    W = army == 'wardens'; g = {m: Volume((-.62, -.03, -.42), (.62, 2.12, .42), VOX) for m in MATS}; both = lambda f: [f(A(s, 1, 1)) for s in (1, -1)]; sk, hr, cl, c2, pd, le, ml, mt, tr = [g[m] for m in MATS]
    # face
    sk.ell((0, 1.675, .006), (.072, .1, .09), .02); sk.ell((0, 1.612, .034), (.049, .046, .058), .03); sk.ell((0, 1.575, .076), (.021, .016, .018), .025); sk.cone((0, 1.44, -.01), (0, 1.58, 0), .056, .052, .03)
    sk.cone((0, 1.682, .094), (0, 1.644, .111), .0075, .0115, .010); sk.ell((0, 1.640, .108), (.012, .0085, .011), .006)
    both(lambda m: (sk.ell(A(.011, 1.638, .102) * m, (.0065, .006, .009), .004), sk.cone(A(.012, 1.690, .096) * m, A(.046, 1.687, .076) * m, .0085, .008, .012), sk.ell(A(.044, 1.645, .066) * m, (.017, .014, .02), .018), sk.ell(A(.031, 1.667, .102) * m, (.015, .0095, .013), .010, op='cut'), sk.ell(A(.031, 1.667, .0835) * m, (.0122, .0115, .0122), .002), sk.cone(A(.019, 1.6745, .0935) * m, A(.043, 1.6735, .086) * m, .003, .003, .004), sk.cone(A(.040, 1.60, .058) * m, A(.054, 1.64, .02) * m, .013, .014, .02)))
    sk.ell((0, 1.6155, .0905), (.021, .0045, .010), .005); sk.ell((0, 1.6055, .0885), (.018, .0055, .010), .005)
    both(lambda m: (sk.ell(HA * m + A(0, .012, .006), (.026, .036, .04), .015), *[sk.path([(HA * m + A(.004 * m[0], -.012 - .004 * abs(q - 1.4), -.022 + q * .019), .0095), (HA * m + A(-.016 * m[0], -.035, -.018 + q * .018), .009), (HA * m + A(-.036 * m[0], -.022, -.014 + q * .017), .008)], .004) for q in range(4)], sk.path([(HA * m + A(-.012 * m[0], .016, .036), .012), (HA * m + A(-.034 * m[0], -.004, .044), .009)], .01)))      # a fist closed on whatever it holds
    if kind != 'archer' or not W:
        both(lambda m: (hr.path([(A(.003, 1.6255, .1005) * m, .006), (A(.024, 1.617, .092) * m, .0055), (A(.034, 1.597, .080) * m, .004)], .004), hr.path([(A(.0, 1.583, .083) * m, .015), (A(.030, 1.592, .068) * m, .013), (A(.052, 1.625, .035) * m, .010), (A(.060, 1.665, .015) * m, .007)], .012)))
        if kind == 'spearman': hr.path([((0, 1.585, .078), .022), ((0, 1.55, .086), .019), ((0, 1.51, .09), .007)], .02)
    # torso and skirts
    torso = lambda v, r=0., top=1.44: (v.ell((0, 1.31, 0), (.175 + r, .20, .118 + r), .05), v.ell((0, 1.1, .005), (.155 + r, .16, .112 + r), .05), v.cone((-.12, 1.405, -.012), (.12, 1.405, -.012), .072 + r, .072 + r, .05))
    def skirt(v, y0, y1, r0, r1, z=.78):
        for i in range(7): t = i / 6; v.ell((0, mix(y0, y1, t), 0), (mix(r0, r1, t), .075, mix(r0, r1, t) * z), .04)
        v.box((0, y1 - .13, 0), (.5, .1, .4), .001, .008, op='cut')
    sleeve = lambda v, a, b, ra, rb: both(lambda m: v.path([(mix(SH, EL, a) * m, ra), (mix(SH, EL, 1) * m if b > 1 else mix(SH, EL, b) * m, mix(ra, rb, .6)), *([(mix(EL, WR, b - 1) * m, rb)] if b > 1 else [])], .03))
    if W:
        torso(ml, .0); sleeve(ml, 0, 1.25, .078, .056); skirt(ml, 1.02, .66, .150, .185); torso(cl, .013); skirt(cl, 1.0, .56 if kind != 'archer' else .74, .17, .235); sleeve(pd, .8, 1.95, .055, .043)
        if kind == 'archer': g['cloth'].d = np.minimum(cl.d, 9); torso(le, .02); le.box((0, 1.5, 0), (.4, .07, .3), .01, .02, op='cut')
        # surcoat hem in bone, bronze-browed helm over a mail coif
        hem = np.maximum(cl.d - .004, 0); y = cl.lo[1] + cl.vox * np.arange(cl.n[1]); lowy = .56 if kind != 'archer' else .74; c2.d = np.where(((y > lowy - .1) & (y < lowy + .045))[None, :, None], cl.d - .003, 9).astype(np.float32)
        ml.ell((0, 1.655, -.012), (.099, .125, .106), .02); ml.cone((0, 1.44, -.005), (0, 1.56, -.005), .125, .085, .05); ml.ell((0, 1.655, .115), (.056, .082, .07), .012, op='cut')
        if kind == 'archer': c2.ell((0, 1.7, -.012), (.108, .095, .115), .02); c2.box((0, 1.6, 0), (.3, .075, .3), .01, .01, op='cut'); c2.ell((0, 1.44, .02), (.13, .055, .115), .03)
        else:
            mt.path([((0, 1.715, -.008), .112), ((0, 1.80, -.014), .088), ((0, 1.90, -.03), .04), ((0, 1.955, -.045), .012)], .05); mt.box((0, 1.60, 0), (.3, .09, .3), .001, .005, op='cut'); tr.ell((0, 1.713, -.008), (.121, .024, .124), .01); tr.box((0, 1.67, .114), (.011, .042, .007), .004, .008); tr.cone((0, 1.71, .118), (0, 1.95, -.035), .011, .006, .008)
            both(lambda m: (mt.ell(SH * m + A(.012 * m[0], .02, 0), (.092, .075, .095), .02), mt.ell(SH * m + A(.03 * m[0], -.035, 0), (.082, .065, .088), .012), mt.path([(mix(EL, WR, .25) * m, .055), (mix(EL, WR, .95) * m, .047)], .02), le.ell(HA * m + A(0, .002, .008), (.038, .053, .05), .015)))
    else:
        torso(pd, .022); sleeve(pd, 0, 1.92, .078, .052); skirt(pd, 1.02, .68 if kind != 'swordsman' else .62, .178, .222)
        cl.cone((0, 1.45, -.005), (0, 1.53, 0), .15, .088, .04); cl.ell((0, 1.42, 0), (.225, .075, .15), .04); cl.ell((0, 1.655, -.02), (.097, .118, .105), .03); cl.ell((0, 1.655, .112), (.06, .085, .075), .012, op='cut')            # hood and shoulder cape
        if kind == 'swordsman': torso(ml, .03, 0); skirt(ml, 1.04, .82, .185, .212); sleeve(ml, 0, .75, .098, .09); both(lambda m: (le.path([(mix(EL, WR, .2) * m, .062), (mix(EL, WR, .95) * m, .052)], .02), le.ell(HA * m + A(0, .002, .008), (.038, .053, .05), .015)))
        if kind == 'spearman': c2.ell((0, 1.24, .02), (.12, .26, .128), .02); c2.box((0, .82, .152), (.105, .16, .022), .01, .03); c2.box((0, 1.52, 0), (.4, .08, .3), .01, .02, op='cut')
        if kind != 'archer': mt.ell((0, 1.735, -.012), (.112, .085, .118), .02); mt.box((0, 1.64, 0), (.3, .08, .3), .001, .004, op='cut'); mt.ell((0, 1.722, -.008), (.188, .011, .198), .025); tr.ell((0, 1.742, -.012), (.115, .01, .12), .005); tr.cone((0, 1.81, -.012), (0, 1.83, -.012), .012, .008, .01)
        else: cl.cone((0, 1.75, -.06), (0, 1.62, -.17), .055, .02, .05)
    # legs, boots
    both(lambda m: (pd.path([(HI * m, .082), (mix(HI, KN, .5) * m, .079), (KN * m, .062)], .03), pd.path([(KN * m, .062), (mix(KN, AN, .35) * m + A(0, 0, -.018), .061), (AN * m, .045)], .03), le.path([(mix(KN, AN, .28) * m + A(0, 0, -.012), .068), (mix(KN, AN, .5) * m + A(0, 0, -.012), .064), (AN * m, .052)], .02), le.path([(AN * m + A(0, -.045, -.02), .046), (TO * m + A(0, .012, -.03), .045), (TO * m + A(0, .004, .035), .034)], .03), le.cone(mix(KN, AN, .28) * m + A(0, 0, -.012), mix(KN, AN, .31) * m + A(0, 0, -.012), .074, .074, .01)))
    if kind == 'swordsman': both(lambda m: (mt.ell(KN * m + A(0, 0, .035), (.062, .07, .055), .02), mt.path([(mix(KN, AN, .2) * m + A(0, 0, .012), .062), (mix(KN, AN, .85) * m + A(0, 0, .004), .05)], .02)))
    def folds(v, y0, y1, amp, n, seed):
        x, y, z = [v.lo[i] + v.vox * np.arange(v.n[i]) for i in range(3)]; X, Y, Z = np.meshgrid(x, y, z, indexing='ij', sparse=True); a = np.arctan2(X, Z); w = sstep(y0, y1, Y) * (np.hypot(X, Z) > .1); v.d += (amp * w * (np.sin(n * a + 1.7 * np.sin(2 * a + seed) + 1.2 * (Y - y1)) + .45 * np.sin(2.3 * n * a + seed + 3 * Y))).astype(np.float32) * (v.d < 1)
    folds(cl, .98, .62, .013, 9, 1.0) if W else (folds(pd, .96, .7, .010, 7, 2.0), folds(c2, .96, .7, .010, 7, 2.0)); folds(ml, .98, .62, .013, 9, 1.0) if W else folds(ml, .98, .7, .010, 7, 2.0)
    if W: hem_ = (cl.lo[1] + cl.vox * np.arange(cl.n[1])); lowy = .56 if kind != 'archer' else .74; keep = c2.d.copy(); band = ((hem_ > lowy - .1) & (hem_ < lowy + .045))[None, :, None]; c2.d = np.where(band, cl.d - .003, np.where(hem_[None, :, None] < 1.0, 9, keep)).astype(np.float32)
    # belt, straps, pouches
    le.ell((0, 1.045, .003), (.187 + .016 * (not W), .024, .142 + .016 * (not W)), .005); tr.box((0, 1.045, .146 + .014 * (not W)), (.024, .022, .007), .004, .004); le.box((-.15, .985, .1), (.036, .042, .024), .014, .012); le.box((.12, .99, -.125), (.045, .035, .025), .014, .012)
    if kind == 'archer':
        q = lambda t: mix(A(-.13, 1.08, -.19), A(.10, 1.5, -.19), t); le.cone(q(0), q(1), .045, .058, .01); [le.cone(mix(A(.15, 1.44, -.09), A(-.17, 1.08, .06), t), mix(A(.15, 1.44, -.09), A(-.17, 1.08, .06), t + .2), .012, .012, .005) for t in np.arange(0, 1, .2)]
        both(lambda m: le.path([(mix(EL, WR, .3) * m, .053), (mix(EL, WR, .92) * m, .048)], .02))
    return g

def gear(army, kind, M, rig, uvq, d=1.0, shield=True):
    """Weapons and shields, built directly. uvq maps the gear quarter of the atlas (0..1) to atlas coordinates."""
    n = lambda k: max(3, int(round(k * d))); rect = lambda x0, y0, x1, y1: (*uvq(x0, y0), *uvq(x1, y1)); WOOD, STEEL, GRIP, FL = rect(.01, .76, .24, .99), rect(.26, .76, .49, .99), rect(.51, .76, .74, .99), rect(.76, .76, .99, .99); H = lambda s: HA * A(s, 1, 1) + A(0, 0, .014)
    def tb(p, r, j, R, sides=6, **k): p, no, u, f, _ = tube(p, r, n(sides), R, **k); M.add(p, no, u, f, rig[j])
    if kind == 'swordsman':
        c = H(-1); up = A(0, .22, 1) / math.hypot(.22, 1); at = lambda t: c + up * t; L = .86 if army == 'wardens' else .74; side = A(0, 1, -.22) / math.hypot(.22, 1); w = .027 if army == 'wardens' else .034
        tb([at(-.11), at(.07)], [.014, .015], 'handR', GRIP, 6); tb([at(-.135), at(-.1)], [.022, .02], 'handR', STEEL, 5) if d > .5 else None; tb([at(.08) - side * .1, at(.08) + side * .1], [.012, .012], 'handR', STEEL, 4, up=(1, 0, 0)) if d > .3 else None
        ts = [.08, .08 + L * .8, .08 + L]; ws = [w, w * .74, .003]; p, no, uv, f = [], [], [], []       # a diamond-section blade with hard edges
        for k in range(4):
            a, b = [(0, 1), (1, 0), (0, -1), (-1, 0)][k], [(0, 1), (1, 0), (0, -1), (-1, 0)][(k + 1) % 4]; o = len(p)
            for t, ww in zip(ts, ws):
                for q in (a, b): p.append(at(t) + side * q[1] * ww + A(1, 0, 0) * q[0] * .0055 * ww / w); uv.append((mix(STEEL[0], STEEL[2], (.05 if q[1] else .5)), mix(STEEL[1], STEEL[3], (t - .08) / L)))
            nn = nrm(A(1, 0, 0) * (a[0] + b[0]) + side * (a[1] + b[1]) * .22); no += [nn] * 6; f += [[o, o + 1, o + 2], [o + 1, o + 3, o + 2], [o + 2, o + 3, o + 4], [o + 3, o + 5, o + 4]]
        p, f = np.array(p), np.array(f); fl = np.einsum('ij,ij->i', np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), np.array(no)[f[:, 0]]) < 0; f[fl] = f[fl][:, ::-1]; M.add(p, np.array(no), np.array(uv), f, rig['handR'])
    if kind == 'spearman':
        c = H(-1); tb([c + A(0, 0, z) for z in np.linspace(-1.0, 1.55, 3 if d > .5 else 2)], [.016, .017, .014] if d > .5 else [.017, .014], 'handR', WOOD, 6); tb([c + A(0, 0, z) for z in ((1.5, 1.6, 1.7, 1.9) if d > .3 else (1.5, 1.68, 1.9))], [.016, .015, .04, .002] if d > .3 else [.016, .04, .002], 'handR', STEEL, 4, flat=.32 if army == 'wardens' else .45)
        if army == 'levy' and d > .5: tb([c + A(0, -.01, 1.52), c + A(0, -.13, 1.62), c + A(0, -.17, 1.72)], [.012, .012, .002], 'handR', STEEL, 4)
    if kind == 'archer':
        c = H(1); hs = .74 if army == 'wardens' else .62; z = np.linspace(-1, 1, max(3, int(9 * d) | 1)); pts = [c + A(0, .17 * t * t - .02 - .05 * (abs(t) > .95), hs * t) for t in z]; tb(pts, .016 * (1 - .62 * np.abs(z)), 'handL', WOOD, 5); tb([pts[0], pts[-1]], [.0022, .0022], 'handL', FL, 3) if d > .3 else None
        if d > .3:
            for i in range(6): b0 = A(.10 + .018 * math.cos(i * 1.05), 1.48, -.19 + .024 * math.sin(i * 1.05)); e = nrm(A(.23, .42, 0)); tb([b0, b0 + e * .16], [.004, .004], 'chest', WOOD, 3); tb([b0 + e * .06, b0 + e * .15], [.016, .013], 'chest', FL, 3, flat=.3)
    if kind != 'archer' and shield:
        c = mix(EL, WR, .72) + A(.075, 0, .0); W = army == 'wardens'; k = n(22) if d > .5 else (8 if d > .3 else 5); a = np.arange(k) / k * 2 * np.pi
        if W and kind == 'swordsman' or W: rx = lambda q: .27 * np.cos(q); X = .27 * np.cos(a) * np.where(np.sin(a) < 0, np.maximum(1 + .9 * np.sin(a), .12) ** .45, 1); Y = np.where(np.sin(a) < 0, .52, .3) * np.sin(a)
        else: X, Y = .37 * np.cos(a), .37 * np.sin(a)
        bulge = lambda x, y: .075 * (1 - (x / .37) ** 2 - .4 * (y / .45) ** 2); rings = (1, .62) if d > .5 else (1,); P, U = [], []; ax = nrm(WR - EL)        # in bind the board faces outwards along the arm
        up_, out, fw = -ax, None, A(0, 0, 1); out = nrm(np.cross(up_, fw)); out = out if out[0] > 0 else -out; fw = nrm(np.cross(out, up_)); fw = fw if fw[2] > 0 else -fw
        # the board's own up runs along the forearm's forward side, so a raised arm carries it upright
        Uax, Rax = fw, ax; pos = lambda x, y, z: c + Rax * x + Uax * y + out * z
        for r in rings: P += [pos(x * r, y * r, bulge(x * r, y * r)) for x, y in zip(X, Y)]; U += [uvq(.25 + x * r / .80 * .5 * 1.2, .375 - y * r / 1.12 * .72) for x, y in zip(X, Y)]
        P.append(pos(0, 0, bulge(0, 0))); U.append(uvq(.25, .375)); F = []
        for i in range(k):
            j = (i + 1) % k; o = 0
            for _ in rings[1:]: F += [[i, j, k + i], [j, k + j, k + i]]; o = k
            F.append([o + i, o + j, len(P) - 1])
        P = np.array(P); F = np.array(F); s = np.dot(np.cross(P[F[0, 1]] - P[F[0, 0]], P[F[0, 2]] - P[F[0, 0]]), out); F = F if s > 0 else F[:, ::-1]; N_ = smooth_normals(P, F); M.add(P, N_, np.array(U), F, rig['armBL']); Ub = np.array(U) + A(*uvq(.5, 0)) - A(*uvq(0, 0)); M.add(P - out * .014, -N_, Ub, F[:, ::-1], rig['armBL'])
        if d > .5:
            Q = np.array([pos(x, y, bulge(x, y) - .006) for x, y in zip(np.r_[X, X[0]], np.r_[Y, Y[0]])]); p, no, u, f, _ = tube(Q, np.full(len(Q), .013), 4, STEEL if W else GRIP, up=out); M.add(p, no, u, f, rig['armBL']); bs = pos(0, .02, bulge(0, 0)); tb([bs - out * .005, bs + out * .035, bs + out * .055], [.075, .055, .004], 'armBL', STEEL, 10)

def paint_body(g, vol, p, n, S, army, kind):
    D = np.stack([g[m].at(p) for m in MATS], 1); D[:, MATS.index('trim')] -= .003; D[:, MATS.index('metal')] -= .002; mid = D.argmin(1); N1, N2, N3 = noise(p, 3, 4), noise(p + 9, 14, 3), noise(p + 21, 70, 2); base = np.array([S.get(m, S['metal']) for m in MATS]); c = base[mid].copy(); ro = np.full(len(p), .85); me = np.zeros(len(p)); is_ = lambda m: mid == MATS.index(m); th = np.arctan2(p[:, 0], p[:, 2]); rad = np.hypot(p[:, 0], p[:, 2])
    def height(p):
        th = np.arctan2(p[:, 0], p[:, 2]); D = np.stack([g[m].at(p) for m in MATS], 1); D[:, MATS.index('trim')] -= .003; D[:, MATS.index('metal')] -= .002; mid = D.argmin(1); h = .0012 * noise(p, 40, 3); arm = (np.abs(p[:, 0]) > .215) & (p[:, 1] > .85); x = np.where(arm, p[:, 2], th * .16)
        ml = mid == MATS.index('mail'); q = np.sin(x * 2 * np.pi / .0115 + (np.floor(p[:, 1] / .0085) % 2) * np.pi) * np.sin(p[:, 1] * np.pi / .0085) ; h = np.where(ml, .0022 * np.abs(q) + .004 * noise(p, 7, 2), h); pd = mid == MATS.index('pad'); torso_ = p[:, 1] > .55; qx = np.abs(np.sin(np.where(arm, p[:, 1] * 1.0, th * .17) * np.pi / .034)); h = np.where(pd & torso_, .007 * np.sqrt(qx) + .003 * noise(p, 18, 2), np.where(pd, .009 * noise(p * [1, 2.2, 1], 9, 3), h))
        for m, a in (('cloth', .012), ('cloth2', .009)): fold = noise(np.stack([th * 1.4, p[:, 1] * .55, 0 * th], 1), 5, 3); h = np.where(mid == MATS.index(m), a * (fold + .5 * noise(p, 12, 2)) + .0016 * noise(p, 55, 2), h)
        h = np.where(mid == MATS.index('leather'), .003 * noise(p, 30, 4), h); h = np.where((mid == MATS.index('metal')), .0035 * noise(p, 16, 3), h); return np.where(mid == MATS.index('hair'), .006 * noise(p * [3, .45, 3], 42, 2), h)
    c *= mix(.62, 1.35, N1)[:, None] * mix(.8, 1.2, N3)[:, None]; h = height(p)
    ml, mt, tr, le, pd, sk = map(is_, ('mail', 'metal', 'trim', 'leather', 'pad', 'skin')); c[ml] = A(.20, .20, .205) * mix(.35, 1.4, sat((h[ml] - .001) / .004))[:, None] * mix(.7, 1.2, N1[ml])[:, None]; ro[ml] = .46; me[ml] = .85; me[mt] = me[tr] = 1; rust = sstep(.52, .72, N1 * .6 + N2 * .4) * (.9 if army == 'levy' else .35); ro[mt | tr] = mix(.30, .62, N2)[mt | tr] + .25 * rust[mt | tr]; both_ = mt | tr; c[both_] = mix(c[both_], A(.16, .062, .028), (rust[both_] * .75)[:, None]); me[both_] *= 1 - .6 * rust[both_]; ro[le] = mix(.5, .8, N2[le])
    qx = np.abs(np.sin(np.where((np.abs(p[:, 0]) > .215) & (p[:, 1] > .85), p[:, 1], th * .17) * np.pi / .034)); c[pd & (p[:, 1] > .55)] *= mix(.45, 1.05, sat(qx * 2.2))[pd & (p[:, 1] > .55)][:, None]; c[pd & (p[:, 1] < .7)] *= .62
    # face: eyes, lips, flush, stubble
    e = np.minimum(np.linalg.norm(p - A(.03, 1.668, .098), axis=1), np.linalg.norm(p - A(-.03, 1.668, .098), axis=1)); ex = np.minimum(np.hypot(p[:, 0] - .03, p[:, 1] - 1.668), np.hypot(p[:, 0] + .03, p[:, 1] - 1.668)); fr = sk & (p[:, 2] > .08); ax_, ay_ = np.abs(np.abs(p[:, 0]) - .031), p[:, 1] - 1.6672; lid = .0052 * np.sqrt(sat(1 - (ax_ / .0125) ** 2)); wh = fr & (np.abs(ay_) < lid); c[wh] = A(.36, .32, .28); c[wh & (ex < .0052)] = A(.05, .04, .028); c[fr & (np.abs(ay_ - lid) < .0016) & (ax_ < .0135)] *= .3; ro[wh] = .25; soc = np.exp(-(e / .02) ** 2); c[sk & ~wh] *= mix(1, .68, soc[sk & ~wh])[:, None]; brow = fr & (np.abs(p[:, 1] - 1.688 + .15 * np.abs(np.abs(p[:, 0]) - .03)) < .0055) & (np.abs(np.abs(p[:, 0]) - .031) < .021); c[brow] = (c * .35 + A(*S['hair']) * .5)[brow]; lp = np.exp(-((p[:, 1] - 1.6105) / .008) ** 2 - (p[:, 0] / .022) ** 2) * fr; c = mix(c, A(.30, .11, .09), (.7 * lp)[:, None]); ro[sk] = np.minimum(ro[sk], .55); c[sk] *= mix(.82, 1.1, N2[sk])[:, None]; flush = (np.exp(-((np.abs(p[:, 0]) - .042) / .018) ** 2 - ((p[:, 1] - 1.642) / .018) ** 2) + np.exp(-(p[:, 0] / .014) ** 2 - ((p[:, 1] - 1.642) / .012) ** 2)) * sk * (p[:, 2] > .03); c *= mix(np.ones(3), A(1.12, .80, .76), (.8 * flush.clip(0, 1))[:, None]); dirt = sstep(.52, .7, N1) * sk; c = mix(c, A(.16, .11, .075), (.35 * dirt)[:, None])
    # badge on the surcoat, wet and muddy hems
    if army == 'wardens' and kind != 'archer': b = emblem(army, p[:, 0] / .13, (p[:, 1] - 1.27) / .13); on = is_('cloth') & (p[:, 2] > 0); c = mix(c, A(*S['cloth2']) * mix(.75, 1.1, N2)[:, None], (b * on)[:, None])
    if army == 'levy' and kind == 'spearman': b = emblem(army, p[:, 0] / .11, (p[:, 1] - 1.26) / .11); on = is_('cloth2') & (p[:, 2] > 0); c = mix(c, A(*S['cloth']) * .8, (b * on)[:, None])
    mud = sstep(.85, .1, p[:, 1] + .5 * (N1 - .5) + .15 * (N2 - .5)); c = mix(c, A(.135, .10, .07) * mix(.7, 1.2, N3)[:, None], (mud * .8)[:, None]); ro = mix(ro, .55 + .3 * N2, mud * .7); me *= 1 - .8 * mud; return c, ro, me, height

def emblem(army, x, y):
    """1 where the badge is painted. Lantern for the Wardens, three furrows for the Levy. x, y in -1..1."""
    if army == 'levy': w = [np.abs(y + .12 * np.sin(x * 3.2) + o - .28 * x) for o in (-.52, 0, .52)]; return np.maximum.reduce([sstep(.15, .11, q) for q in w]) * sstep(.98, .92, np.hypot(x, y))
    b = lambda cx, cy, hx, hy: sstep(.02, -.02, np.maximum(np.abs(x - cx) - hx, np.abs(y - cy) - hy)); taper = sstep(.02, -.02, np.maximum(np.abs(x) - (.42 - .16 * y), np.abs(y + .08) - .44)); pane = np.maximum(b(-.17, -.08, .11, .30), b(.17, -.08, .11, .30)); ring = sstep(.05, .02, np.abs(np.hypot(x, y - .70) - .15)); roof = sstep(.02, -.02, np.maximum(np.abs(x) - (.62 - 1.35 * (y - .30)), np.maximum(.36 - y, y - .58))); rays = sum(sstep(.045, .02, np.abs(x * math.sin(a) - (y + .08) * math.cos(a))) * (x * math.cos(a) + (y + .08) * math.sin(a) > .62) * (x * math.cos(a) + (y + .08) * math.sin(a) < .92) for a in (0, math.pi, .42, -.42, math.pi - .42, math.pi + .42)); return np.clip(taper * (1 - pane) + ring + roof + b(0, -.60, .52, .07) + rays, 0, 1)

def paint_gear(S, army, sz):
    """The gear quarter: shield face and back above, wood, steel, grip and fletching strips below."""
    y, x = np.meshgrid((np.arange(sz) + .5) / sz, (np.arange(sz) + .5) / sz, indexing='ij'); q = np.stack([x * 6, y * 6, 0 * x], -1).reshape(-1, 3); nz = lambda s, f, o=4: noise(q * s, f, o).reshape(sz, sz); N1, N2, G = nz([1, 1, 1], 1, 4), nz([1, 1, 1], 7, 3), nz([9, .55, 1], 2, 4); c = np.zeros((sz, sz, 3)); ro = np.full((sz, sz), .8); me = np.zeros((sz, sz)); h = np.zeros((sz, sz)); W = army == 'wardens'
    front = (y < .75) & (x < .5); back = (y < .75) & (x >= .5); X = (np.where(front, x, x - .5) - .25) / .6 * .8 / .5 * .5 * 2 / (.27 if W else .37) * .5; X = (np.where(front, x, x - .5) - .25) * .80 / .6; Y = -(y - .375) * 1.12 / .72; plank = np.abs(((X / .095) % 1) - .5) * 2; wood = A(.20, .115, .06) * mix(.5, 1.4, G)[..., None]
    paint = np.broadcast_to(A(*S['cloth']) * 1.25, c.shape); em = emblem(army, X / (.2 if W else .31), (Y - (.06 if W else 0)) / (.2 if W else .31)); paint = mix(paint, A(*S['cloth2']) * 1.1, em[..., None]); r = np.hypot(X / .27, np.where(Y < 0, Y / .52, Y / .3)) if W else np.hypot(X, Y) / .37; 
    if W: paint = mix(paint, A(*S['cloth2']), ((np.abs(X) < .012) * (Y < -.17) * 1.)[..., None])
    wear = sstep(.60, .74, N1 * .55 + N2 * .45 + .22 * sstep(.8, 1.0, r)); scr = sstep(.80, .83, nz([.5, 11, 1], 2, 3)) * .8; w_ = np.maximum(wear, scr); f = mix(paint * mix(.7, 1.2, N1)[..., None] * mix(.85, 1.1, G)[..., None], wood * 1.3, w_[..., None]) * mix(.5, 1, sstep(.96, .86, plank))[..., None]; c = np.where(front[..., None], f, c); c = np.where(back[..., None], wood * mix(.4, 1, sstep(.96, .84, plank))[..., None], c); strap = back & (np.abs(Y) < .03); c[strap] = A(*S['leather']) * 1.4
    h = np.where(y < .75, 3 * G + 5 * sstep(.96, .84, plank) - 2.5 * w_, h); lo = y >= .75; k = np.floor(x * 4); wd, st, gr, fl = [lo & (k == i) for i in range(4)]; c[wd] = (A(.23, .14, .075) * mix(.55, 1.35, G)[..., None])[wd]; h[wd] = 5 * G[wd]; s2 = A(*S['metal']) * mix(.65, 1.2, N2)[..., None]; rs = sstep(.55, .75, N1 * .5 + N2 * .5) * (.2 if W else .7); s2 = mix(s2, A(.16, .062, .028), rs[..., None]); c[st] = s2[st]; me[st] = (1 - .6 * rs)[st]; ro[st] = (.24 + .3 * N2 + .3 * rs)[st]; wrap = np.abs(np.sin((y * 1.0 + x * .35) * 150)); c[gr] = (A(*S['leather']) * 1.5 * mix(.4, 1.1, wrap)[..., None])[gr]; h[gr] = 4 * wrap[gr]; c[fl] = (A(*S['cloth2']) * mix(.5, 1.1, np.abs(np.sin(y * 300 + np.abs(x * 4 % 1 - .5) * 30)))[..., None])[fl]
    h *= sz / 1024; gy, gx = np.gradient(h); return c, nrm(np.stack([-gx, gy, np.ones_like(h)], -1)), np.stack([np.ones_like(h), ro, me], -1)

def clips_for(kind, rig, two=False, ride=False):
    TAU = 2 * math.pi; ss = lambda a, b, x: float(sstep(a, b, x)); FPS = 15
    def base(p, x, w=0., br=0.):
        a = TAU * x; p['hips'] = rot(0, .10 * w * math.sin(a), .03 * w * math.sin(a)); p['spine'] = rot(.05 * w + .015 * br, -.08 * w * math.sin(a)); p['chest'] = rot(.03 * w - .02 * br, -.10 * w * math.sin(a)); p['neck'] = rot(-.03 * w); p['head'] = rot(-.03 * w, .06 * w * math.sin(a))
    def stand(p, spread=.07, lead=.0):
        for s, k in ((1, 'L'), (-1, 'R')): p['legA' + k] = rot(-.10 * (1 + 2 * lead * s) , 0, s * spread); p['legB' + k] = rot(.18 + .1 * lead * (s < 0)); p['foot' + k] = rot(-.08 + lead * .15 * s, 0, -s * spread)
    def step(p, x, amp):
        for s, k, o in ((1, 'L', 0), (-1, 'R', .5)): q = (x + o) % 1; th = -amp * math.cos(TAU * q); kn = .12 + amp * 1.5 * max(0, -math.sin(TAU * q)) ** 1.3; p['legA' + k] = rot(th - .06, 0, s * .02); p['legB' + k] = rot(kn); p['foot' + k] = rot(-th * .45 - kn * .30 + .05)
    def arms(p, sw=0., x=0.):
        a = TAU * x; z = lambda s: -.16 * s
        if kind == 'archer': p['armAL'] = rot(-.35 + sw * math.cos(a) * .3, 0, z(1)); p['armBL'] = rot(-.75, .3, 0); p['armAR'] = rot(.05 - sw * math.cos(a), 0, z(-1)); p['armBR'] = rot(-.35 - .3 * sw)
        else:
            p['armAL'] = rot(-.42 + .1 * sw * math.cos(a), .0, .10); p['armBL'] = rot(-1.12, -1.05, 0)
            if kind == 'spearman': p['armAR'] = rot(-.12 - .15 * sw * math.cos(a), 0, z(-1)); p['armBR'] = rot(-1.38, .28 if two else 0, .12)
            else: p['armAR'] = rot(-.05 - .5 * sw * math.cos(a), 0, z(-1)); p['armBR'] = rot(-.75, .1, 0); p['handR'] = rot(-.15)
    def idle(x): p = {}; b = math.sin(TAU * x); base(p, x, 0, b); stand(p, .06, .3); arms(p); p['head'] = rot(.02 * b, .18 * math.sin(TAU * x) ** 3); return p, (0, -.018 + .003 * b, 0)
    def walk(x): p = {}; base(p, x, 1); step(p, x, .46); arms(p, .5, x); return p, (0, -.035 + .022 * math.cos(2 * TAU * x + .3), 0)
    def run(x): p = {}; base(p, x, 1.6); p['spine'] = rot(.22, -.14 * math.sin(TAU * x)); p['head'] = rot(-.18); step(p, x, .82); arms(p, .9, x); return p, (0, -.055 + .045 * math.cos(2 * TAU * x + .5), 0)
    def attack(x):
        p = {}; base(p, 0); w, h = ss(0, .32, x) * (1 - ss(.36, .52, x)), ss(.34, .5, x) * (1 - ss(.66, 1, x)); stand(p, .10, .4 + 1.6 * h); arms(p)
        if kind == 'swordsman': p['armAR'] = rot(-.05 * (1 - w - h) - 2.35 * w - 1.05 * h, 0, .16 * (1 - h) + .35 * h); p['armBR'] = rot(-.75 * (1 - w - h) - 1.25 * w - .22 * h); p['handR'] = rot(-.15 - .5 * w + .85 * h); p['chest'] = rot(-.10 * w + .22 * h, -.35 * w + .42 * h); p['spine'] = rot(-.06 * w + .16 * h, -.15 * w + .2 * h)
        elif kind == 'spearman': l = max(w, h); p['armAR'] = rot(-.12 * (1 - l) + .55 * w - 1.02 * h, 0, .16); p['armBR'] = rot(-1.38 * (1 - l) - 1.1 * w - .55 * h, 0, .12 * (1 - l)); p['handR'] = rot(.1 * (1 - l) + .55 * w + 1.57 * h if l < .99 else .55 * w + 1.57 * h); p['chest'] = rot(.12 * h, -.32 * w + .38 * h); p['spine'] = rot(.05 * w + .2 * h, -.12 * w + .2 * h)
        else: return shoot(x)
        return p, (0, -.02 - .07 * h, .0 + .16 * h)
    BL = {k: nrm(b - a) for k, a, b in (('armAL', SH, EL), ('armBL', EL, WR))}; BL.update({k[:-1] + 'R': d * A(-1, 1, 1) for k, d in list(BL.items())}); qr = lambda q, v: qmul(qmul(q, np.r_[v, 0]), q * A(-1, -1, -1, 1))[:3]; inv = lambda q: q * A(-1, -1, -1, 1)
    def fk(p, j):
        ch = []; i = rig[j]
        while i >= 0: ch.append(i); i = rig.par[i]
        q, x = rot(), A(0, 0, 0)
        for i in ch[::-1]: x = x + qr(q, rig.pos[i] - (rig.pos[rig.par[i]] if rig.par[i] >= 0 else 0)); q = qmul(q, p.get(rig.names[i], rot()))
        return x, q
    def between(a, b): h = np.r_[np.cross(a, b), 1 + a @ b]; return h / np.linalg.norm(h)
    def slerp(a, b, t): b = b if a @ b >= 0 else -b; q = a * (1 - t) + b * t; return q / np.linalg.norm(q)
    def point(p, j, d, t):       # swing a limb bone so it lies along d in the soldier's own space
        q = fk(p, rig.names[rig.par[rig[j]]])[1]; p[j] = slerp(p.get(j, rot()), between(BL[j], nrm(qr(inv(q), nrm(d)))), t)
    def reach(p, side, to, hint, t):
        s = fk(p, 'armA' + side)[0]; a, b = np.linalg.norm(EL - SH), np.linalg.norm(HA - EL); v = to - s; L = min(np.linalg.norm(v), (a + b) * .995); v = nrm(v); k = (a * a + L * L - b * b) / (2 * L); hp = nrm(hint - v * (hint @ v)); e = s + v * k + hp * math.sqrt(max(a * a - k * k, 0)); point(p, 'armA' + side, e - s, t); point(p, 'armB' + side, s + v * L - fk(p, 'armB' + side)[0], t)
    def shoot(x):
        p = {}; r_ = ss(0, .2, x) * (1 - ss(.84, 1, x)); dr = ss(.26, .56, x) * (1 - ss(.665, .69, x)); fol = ss(.665, .70, x) * (1 - ss(.74, .84, x)); base(p, 0); stand(p, .13, .5); arms(p); lower = {'armAL': rot(0, 0, -SPREAD), 'armAR': rot(0, 0, SPREAD)}; [p.__setitem__(k, qmul(p[k], q)) for k, q in lower.items()]
        p['hips'] = rot(0, -.45 * r_); p['spine'] = rot(-.03 * dr, -.35 * r_); p['chest'] = rot(-.02 * dr, -.42 * r_); p['neck'] = rot(0, .5 * r_); p['head'] = rot(.04 * dr, .68 * r_); p['legAL'] = rot(-.2 * r_ - .08, .2 * r_, .09 + .05 * r_); p['legAR'] = rot(.16 * r_ - .08, -.25 * r_, -.09 - .05 * r_)
        point(p, 'armAL', A(.10, .02, 1), r_); point(p, 'armBL', A(.0, .03, 1), r_); q = fk(p, 'armBL')[1]; M = A(1, 0, 0), A(0, 0, -1), A(0, 1, 0)      # limbs upright, string towards the archer
        full = np.array([-.70710678, 0, 0, .70710678]); p['handL'] = slerp(rot(), qmul(inv(q), full), r_); h = fk(p, 'handL')[0]; face = fk(p, 'head')[0] + A(-.03, .0, .06); grip = h + A(0, .0, -.16); reach(p, 'R', mix(grip, face, dr) + A(-.05, .03, -.10) * fol, A(-.75, .25, -.6), r_); return p, (0, -.03 * r_, 0)
    def block(x): p = {}; e = math.sin(math.pi * x) ** .5 if x < 1 else 0; base(p, 0); stand(p, .10, .8); arms(p); p['armAL'] = rot(-.42 - .75 * e, 0, .10 + .1 * e); p['armBL'] = rot(-1.12 - .25 * e, -1.05, 0); p['spine'] = rot(.12 * e); p['head'] = rot(.08 * e); return p, (0, -.03 - .06 * e, 0)
    def hit(x): p = {}; e = math.sin(math.pi * min(1, x * 1.6)) ** 2 if x < .625 else 0; base(p, 0); stand(p, .10, .3 - .8 * e); arms(p); p['chest'] = rot(-.24 * e, .30 * e); p['spine'] = rot(-.16 * e, .15 * e); p['head'] = rot(.22 * e, -.25 * e, .12 * e); p['armAR'] = rot(-.05 + .35 * e, 0, .16 - .35 * e); return p, (0, -.02 - .05 * e, -.14 * e)
    def die(x): p = {}; e = ss(.05, .75, x); k = ss(0, .35, x); base(p, 0); arms(p); p['hips'] = rot(-1.45 * e, .25 * e, 0); p['spine'] = rot(-.12 * k * (1 - e) + .05 * e); p['head'] = rot(-.2 * e, .5 * e); p['armAR'] = rot(-.3 * k, 0, -.9 * e); p['armAL'] = rot(-.42 * (1 - e), 0, .10 + .7 * e); p['armBL'] = rot(-1.12 * (1 - e) - .3 * e, -1.05 * (1 - e)); p['armBR'] = rot(-.4); p['legAL'] = rot(-.7 * k * (1 - e) - .25 * e, 0, .12 * e); p['legBL'] = rot(1.2 * k * (1 - e) + .5 * e); p['legAR'] = rot(-.5 * k * (1 - e), 0, -.15 * e); p['legBR'] = rot(1.0 * k * (1 - e) + .1 * e); return p, (0, -.30 * k * (1 - e) - .85 * e, -.35 * e)
    def cheer(x): p = {}; a = TAU * x; base(p, 0); stand(p, .12, .2); arms(p); p['armAR' if kind != 'archer' else 'armAL'] = rot(-2.45 + .28 * math.sin(2 * a), 0, .1 if kind != 'archer' else -.1); p['armBR' if kind != 'archer' else 'armBL'] = rot(-.35 + .25 * math.sin(2 * a + .6)); p['chest'] = rot(-.10); p['head'] = rot(-.18, .1 * math.sin(a)); return p, (0, .0 + .025 * abs(math.sin(2 * a)), 0)
    def ride_(x): p = {}; b = math.sin(TAU * x); base(p, 0, 0, b); p['spine'] = rot(.20 + .03 * b); p['chest'] = rot(.10 - .02 * b); p['neck'] = rot(-.10); p['head'] = rot(-.16 - .02 * b, .10 * math.sin(TAU * x)); [p.update({'legA' + k: rot(-1.18, 0, s * .50), 'legB' + k: rot(1.35), 'foot' + k: rot(-.18), 'armA' + k: rot(-.62 + .03 * b, 0, -.16 * s), 'armB' + k: rot(-.85 - .04 * b, -.45 * s, 0)}) for s, k in ((1, 'L'), (-1, 'R'))]; return p, (0, .012 * b, 0)
    def grip_two(p):
        """No shield: the left hand takes the shaft ahead of the right."""
        h, q = fk(p, 'handR'); d = qr(q, A(0, 0, 1)); h = h + qr(q, sol_HA_R); s = fk(p, 'armAL')[0]; far = lambda t: np.linalg.norm(h + d * t - s) - .95 * (np.linalg.norm(EL - SH) + np.linalg.norm(HA - EL)); ts = [t for t in np.linspace(-.42, .46, 45) if abs(t) > .15]; good = [t for t in ts if far(t) <= 0]; reach(p, 'L', h + d * (max(good) if good else min(ts, key=far)), A(.75, -.45, -.1), 1); r = fk(p, 'armBL')[1]; p['handL'] = between(A(0, 0, 1), nrm(qr(inv(r), d)))
    sol_HA_R = (HA - WR) * A(-1, 1, 1); out = []
    def level(p, up, fwd):
        """Turn the spear hand so the shaft stands upright, or points forward in a thrust, whatever the arm is doing."""
        q = rot()
        for n in ('hips', 'spine', 'chest', 'armAR', 'armBR'): q = qmul(q, p.get(n, rot()))
        d = nrm(up * (1 - fwd) + A(-.02, -.03, 1) * fwd); v = qmul(qmul(q * A(-1, -1, -1, 1), np.r_[d, 0]), q)[:3]; h = np.r_[np.cross([0, 0, 1.], v), 1 + v[2]]; p['handR'] = h / np.linalg.norm(h)
    drop = {'armAL': rot(0, 0, -SPREAD), 'armAR': rot(0, 0, SPREAD)}
    for nm, dur, fn, loop in (('Idle', 3, idle, 1), ('Walk', 1.05, walk, 1), ('Run', .7, run, 1), ('Attack', 2.4 if kind == 'archer' else 1.15, attack, 0), ('Block', .8, block, 0), ('Hit', .6, hit, 0), ('Death', 1.5, die, 0), ('Cheer', 1.6, cheer, 1), *([('Ride', 2.4, ride_, 1)] if ride else [])):
        n = int(round(dur * FPS)); t = np.linspace(0, dur, n + 1); R = {k: [] for k in rig.names}; T = []
        for i in range(n + 1): p, o = fn((i / n) % 1 if loop else i / n); (kind == 'archer' and nm == 'Attack') or p.update({k: qmul(p.get(k, rot()), q) for k, q in drop.items()}); x_ = i / n; level(p, A(-.05, 1, .10), ss(.05, .3, x_) * (1 - ss(.7, 1, x_)) if nm == 'Attack' else 0) if kind == 'spearman' and nm != 'Death' else None; grip_two(p) if two and nm not in ('Death', 'Cheer') else None; [R[k].append(p.get(k, rot())) for k in rig.names]; T.append(rig.pos[0] + A(*o))
        out.append((nm, t, {k: v for k, v in R.items() if max(1 - abs(q[3]) for q in v) > 1e-6}, dict(hips=T)))
    return out

def main(v, f):
    """Faces of the pieces large enough to matter at a distance."""
    import scipy.sparse as sp
    n, l = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(f) * 2), (f[:, [0, 1]].T.ravel(), f[:, [1, 2]].T.ravel())), shape=(len(v),) * 2), directed=False); c = np.bincount(l[f[:, 0]], minlength=n); return c[l[f[:, 0]]] > .04 * len(f)
def compact(v, f): u, i = np.unique(f, return_inverse=True); return v[u], i.reshape(-1, 3)

def build(army, out, size=2048):
    T0 = time.time(); S = ARMY[army]; rig = Rig(); [rig.add(*j) for j in JOINTS]; P = lambda n: rig.pos[rig[n]]; half = size // 2; col = np.zeros((size, size, 3)); nm = np.zeros((size, size, 3)); nm[..., 2] = 1; orm = np.ones((size, size, 3)) * [1, .8, 0]; models = {}; info = []
    for qi, kind in enumerate(('swordsman', 'spearman', 'archer')):
        ox, oy = (qi % 2) * .5, (qi // 2) * .5; g = body(army, kind); U = Volume((-.62, -.03, -.42), (.62, 2.12, .42), VOX); U.d = np.minimum.reduce([v.d for v in g.values()]); hv, hf = U.mesh(); gm = Mesh(); gear(army, kind, gm, rig, lambda x, y: (0, 0), GEAR); v, f = reduce(hv, hf, TRIS - gm.tris()); fc = v[f].mean(1); boost = np.where((fc[:, 1] > 1.55) & (fc[:, 2] > -.02), 1.7, 1.0); uv = unwrap(v, f, boost, .008, 66); uv = np.stack([uv[..., 0] * .5 + ox, (1 - uv[..., 1]) * .5 + oy], -1); N = U.grad(v, .014)
        segs = [('hips', P('hips') + A(0, -.05, 0), P('spine'), .15), ('spine', P('spine'), P('chest'), .15), ('chest', P('chest'), P('neck') - A(0, .06, 0), .17), ('neck', P('neck'), P('head'), .07), ('head', P('head') + A(0, .03, 0), A(0, 1.8, 0), .1)]
        for s, k in ((1, 'L'), (-1, 'R')): m = A(s, 1, 1); segs += [('armA' + k, SH * m, EL * m, .075), ('armB' + k, EL * m, WR * m, .055), ('hand' + k, WR * m, (HA + A(0, -.03, 0)) * m, .045), ('legA' + k, HI * m, KN * m, .09), ('legB' + k, KN * m, AN * m, .06), ('foot' + k, AN * m, TO * m, .05)]
        def weigh(v):
            al = np.ones((len(v), len(segs)), bool); y, x = v[:, 1], v[:, 0]; arm = (np.abs(x) > mix(.215, .155, sstep(1.27, 1.39, y))) & (y > 1.0) | (np.abs(x) > .38) & (y > .75)
            for i, (n_, *_r) in enumerate(segs):
                if n_[:3] in ('arm', 'han'): al[:, i] = arm & (x * (1 if n_[-1] == 'L' else -1) > 0)
                elif n_[:3] in ('leg', 'foo'): al[:, i] = ~arm & (x * (1 if n_[-1] == 'L' else -1) > -.03) & (y < 1.02)
                else: al[:, i] = ~arm | (n_ == 'chest') & (y > 1.33)
            al[(y > 1.58)] = False; al[y > 1.58, 4] = True; b = ~al.any(1); al[b] = True; W, js = seg_weights(v, [(rig[n_], a, b_, r) for n_, a, b_, r in segs], 5, al); F = np.zeros((len(v), len(rig.names))); np.add.at(F.T, np.array(js), W.T); sk = ~arm & (y < 1.02) & (y > .5) & (np.hypot(x, v[:, 2]) > .15); t = sstep(1.0, .6, y) * .72; sd = sat(.5 + x / .22); F[sk] = 0; F[sk, rig['hips']] = 1 - t[sk]; F[sk, rig['legAL']] = (t * sd)[sk]; F[sk, rig['legAR']] = (t * (1 - sd))[sk]; return F / F.sum(1, keepdims=True)
        W = smooth_w(weigh(v), f, 2); m, T, (p, n) = raster(uv, [v[f], N[f]], size); n = nrm(n)
        for _ in range(3): p = p - (U.at(p) * .9)[:, None].clip(-.012, .012) * U.grad(p, .012)
        n2 = U.grad(p, .011); b = (n2 * n).sum(1) < .35; n2[b] = n[b]; c, ro, me, hf_ = paint_body(g, U, p, n2, S, army, kind); t1 = nrm(np.cross(n2, A(.31, .9, .27))); t2 = np.cross(n2, t1); e = .0012; h = hf_(p); d1 = (hf_(p + t1 * e) - h) / e; d2 = (hf_(p + t2 * e) - h) / e; l = np.minimum(1, .9 / np.maximum(np.hypot(d1, d2), 1e-6)); wn = nrm(n2 - (d1 * l)[:, None] * t1 - (d2 * l)[:, None] * t2); TT, BB = tangents(v[f], uv); tn = to_tangent(wn, n, TT[T], BB[T]); ao = np.ones(len(p))
        for d_, k_ in ((.015, .4), (.05, .5), (.12, .45)): ao -= k_ * sat((d_ - np.minimum(U.at(p + n2 * d_), d_)) / d_) * .75
        ao = np.clip(ao, .12, 1); c = c * mix(.42, 1, ao)[:, None]; sl = (slice(int(oy * size), int(oy * size) + half), slice(int(ox * size), int(ox * size) + half)); M_ = m[sl]
        for tgt, val in ((col, c), (nm, tn), (orm, np.stack([ao, ro, me], -1))): full = np.zeros((size, size, 3)); full[m] = val; tgt[sl] = fill(full[sl], M_)
        models[kind] = (v, f, uv, N, W); print(f'[{army} {time.time() - T0:4.0f}s] {kind}', len(f), flush=True)
    a, b, c = paint_gear(S, army, half); col[half:, half:], nm[half:, half:], orm[half:, half:] = a, b, c; s8 = lambda x: ((1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055).clip(0, 1) * 255 + .5).astype(np.uint8); lin = lambda x: (x.clip(0, 1) * 255 + .5).astype(np.uint8); tx = [img_bytes(s8(col), 88), img_bytes(lin(nm * .5 + .5), 88), img_bytes(lin(orm), 86)]; mat = [dict(name=army, color=tx[0], normal=tx[1], orm=tx[2], metal=1)]; uvq = lambda x, y: (.5 + x * .5, .5 + y * .5)
    for kind, (v, f, uv, N, W) in models.items():
        ms = []; tri = {}
        for i, (cnt, d) in enumerate(((None, GEAR), *LODS)):
            gm = Mesh(); gear(army, kind, gm, rig, uvq, d)
            if cnt: big = np.ones(len(f), bool) if cnt > 1000 else main(v, f); fv, ff, fu = lod(*compact(v, f[big]), uv[big], max(cnt - gm.tris(), 30), False); ix = cKDTree(v).query(fv)[1]; fN, fW = N[ix], W[ix]
            else: fv, ff, fu, fN, fW = v, f, uv, N, W
            key = np.c_[ff.reshape(-1), np.round(fu.reshape(-1, 2) * 16384)]; _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); vi = ff.reshape(-1)[first]; J, w = top4(fW[vi], list(range(len(rig.names))), len(rig.names)); M = Mesh(); M.add(fv[vi], fN[vi], fu.reshape(-1, 2)[first], inv.reshape(-1, 3), J, w); gm = Mesh(); gear(army, kind, M, rig, uvq, d); ms.append((f'lod{i}', M, 0)); tri[f'lod{i}'] = M.tris()
        fn = f'{army}_{kind}.glb'; write_glb(os.path.join(out, fn), ms, rig, clips_for(kind, rig), [dict(name=army)]); info.append(dict(file=fn, atlas=[f'{army}_color.jpg', f'{army}_normal.jpg', f'{army}_orm.jpg'], triangles=tri, joints=len(rig.names), clips=['Idle', 'Walk', 'Run', 'Attack', 'Block', 'Hit', 'Death', 'Cheer'], walkSpeed=1.45, runSpeed=3.9)); print(kind, tri, flush=True)
    for n_, b_ in zip(('color', 'normal', 'orm'), tx): open(os.path.join(out, f'{army}_{n_}.jpg'), 'wb').write(b_)
    json.dump(info, open(os.path.join(out, army + '.json'), 'w'), indent=1)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if '--hero' in sys.argv: VOX, TRIS, GEAR, LODS = .0065, 26000, 2.2, ((3000, 1.0), (400, .4), (60, .25))
    for a in [x for x in sys.argv[2:] if x in ARMY] or list(ARMY): build(a, out, 4096 if '--hero' in sys.argv else 2048)
