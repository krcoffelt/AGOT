"""Vermithor's head and upper neck: a long weathered wedge under a mane of spikes. python vermithor_head.py OUT.npz [vox]

Head space is sculpted about 3.2 units long and worn at HS of that size."""
HS = .62
SEAM = -2.45                                                        # behind this the body takes over
import sys, time; from sculpt import *
T0 = time.time(); say = lambda *a: print(f'[head {time.time() - T0:5.1f}s]', *a, flush=True)
JAW = (-.02, .12, .36)                                             # hinge y, z and how far the mouth hangs open at rest
EYE, ER = A(.475, .515, 1.30), .098                                 # eyeball middle and radius
LOOK = nrm(A(.86, .10, .50))
def jaw(p, a=JAW[2]): p = np.asarray(p, float); y, z = p[..., 1] - JAW[0], p[..., 2] - JAW[1]; c, s = np.cos(a), np.sin(a); return np.stack([p[..., 0], JAW[0] + y * c - z * s, JAW[1] + z * c + y * s], -1)

UP = [(-.55, [(0, .84), (.30, .78), (.56, .50), (.66, .12), (.58, -.26), (.3, -.36), (0, -.36)]),
      (.10, [(0, .93), (.34, .90), (.64, .62), (.80, .22), (.71, -.08), (.4, -.10), (0, -.08)]),
      (.70, [(0, .86), (.31, .85), (.54, .60), (.675, .24), (.61, -.05), (.43, -.02), (0, .10)]),
      (1.15, [(0, .74), (.26, .74), (.44, .53), (.56, .21), (.515, -.06), (.37, .00), (0, .13)]),
      (1.70, [(0, .60), (.17, .59), (.32, .42), (.425, .17), (.415, -.05), (.30, .02), (0, .14)]),
      (2.20, [(0, .505), (.145, .49), (.265, .34), (.345, .14), (.34, -.065), (.24, .00), (0, .11)]),
      (2.68, [(0, .445), (.14, .43), (.235, .30), (.29, .12), (.28, -.085), (.195, -.01), (0, .07)]),
      (2.98, [(0, .37), (.125, .355), (.205, .25), (.24, .10), (.225, -.085), (.155, -.02), (0, .03)]),
      (3.14, [(0, .27), (.095, .26), (.16, .19), (.185, .08), (.17, -.04), (.11, .00), (0, .02)]),
      (3.24, [(0, .18), (.055, .175), (.095, .14), (.11, .075), (.095, .01), (.06, .03), (0, .03)]),
      (3.28, [(0, .13), (.02, .13), (.035, .115), (.04, .09), (.035, .07), (.02, .065), (0, .065)])]
LO = [(-.10, [(0, -.28), (.36, -.24), (.58, -.12), (.65, -.33), (.54, -.62), (.28, -.72), (0, -.74)]),
      (.35, [(0, -.26), (.40, -.21), (.61, -.10), (.67, -.33), (.54, -.60), (.27, -.70), (0, -.72)]),
      (1.0, [(0, -.24), (.35, -.19), (.50, -.09), (.55, -.27), (.44, -.47), (.21, -.55), (0, -.57)]),
      (1.8, [(0, -.20), (.24, -.16), (.36, -.07), (.40, -.21), (.32, -.36), (.15, -.42), (0, -.43)]),
      (2.45, [(0, -.17), (.19, -.14), (.285, -.05), (.32, -.17), (.255, -.31), (.12, -.37), (0, -.38)]),
      (2.88, [(0, -.13), (.14, -.11), (.22, -.05), (.245, -.15), (.19, -.27), (.09, -.33), (0, -.34)]),
      (3.05, [(0, -.11), (.10, -.10), (.16, -.06), (.18, -.14), (.14, -.24), (.07, -.28), (0, -.29)]),
      (3.15, [(0, -.12), (.05, -.12), (.08, -.10), (.09, -.14), (.07, -.19), (.03, -.21), (0, -.21)])]
NECK = [(A(0, .26, -.35), .62), (A(0, .18, -1.1), .64), (A(0, .04, -2.0), .66), (A(0, -.10, -3.0), .70), (A(0, -.26, -4.0), .76)]

def volume(vox):
    V = Volume((-6 * vox, -2.35, -4.0), (1.25, 1.35, 3.45), vox); j = lambda p: jaw(p)
    V.path(NECK, .25)
    for (a, r), (b, q) in zip(NECK[:-1], NECK[1:]): V.cone(a + A(.30, .40, 0) * r, b + A(.30, .40, 0) * q, r * .48, q * .48, .22); V.cone(a + A(.55, -.15, 0) * r, b + A(.55, -.15, 0) * q, r * .42, q * .42, .22)
    loft(V, UP, .16); H = Volume((-6 * vox, -2.35, -4.0), (1.25, 1.35, 3.45), vox); loft(H, LO, .02, turn=JAW); 
    H.cone(j((.53, -.36, -.05)), j((.50, -.32, .9)), .13, .09, .15)                                    # the jaw's lower edge
    lip = lambda z: np.interp(z, [.45, 1, 1.8, 2.45, 2.88], [.60, .50, .36, .285, .22])
    for s in np.linspace(.6, 2.9, 11): H.ell(j((lip(s) + .005, -.09, s)), (.045, .04, .12), .07)
    H.ell(j((.09, -.33, 2.8)), (.10, .08, .16), .08)
    # skull features go on before the jaw joins
    V.path([(A(.17, .60, 2.05), .04), (A(.29, .66, 1.72), .07), (A(.42, .705, 1.42), .095), (A(.52, .72, 1.08), .10), (A(.58, .72, .6), .10)], .11)     # brow, a hard shelf over the eye
    V.path([(A(.33, .62, 1.55), .10), (A(.38, .60, .95), .16)], .15); V.ell(EYE - LOOK * .08, (.20, .19, .23), .13)
    V.path([(A(.41, .28, 1.75), .06), (A(.53, .30, 1.32), .07), (A(.67, .32, .85), .10), (A(.76, .28, .3), .13)], .11)            # cheekbone
    V.ell((.24, .86, .30), (.20, .10, .5), .14); V.ell((.44, .80, .22), (.20, .19, .30), .13)                                  # crown, horn root
    V.path([(A(.07, .58, 1.85), .045), (A(.10, .49, 2.35), .045), (A(.11, .43, 2.75), .05)], .07)                              # nasal ridges
    V.ell((.165, .315, 2.93), (.095, .085, .15), .07)                                                                         # nostril swelling
    for z in np.linspace(.8, 3.05, 12): V.ell((np.interp(z, [s[0] for s in UP], [s[1][4][0] for s in UP]) + .012, -.045, z), (.04, .045, .11), .06)
    V.ell((.66, .60, .52), (.11, .13, .20), .14, op='cut'); V.ell((.475, .40, 1.72), (.055, .06, .28), .12, op='cut')              # temple, hollow before the eye
    V.ell(EYE + LOOK * .085, (.155, .118, .15), .05, op='cut')                                                                    # socket
    V._merge((slice(None),) * 3, H.d, .035, 'add')
    V.ell(j((.65, -.12, .16)), (.16, .40, .36), .20); V.ell((.70, .05, .05), (.15, .36, .38), .20)                               # jaw muscle, over the hinge
    V.ell((.53, -.21, .58), (.07, .23, .24), .14)                                                                             # skin at the corner of the mouth
    V.cone((.32, -.45, -1.1), (.36, -.64, .40), .30, .18, .28); V.cone((0, -.45, -1.0), (0, -.78, .55), .34, .18, .28)                # throat
    # eyelids: a skin shell over the ball, with the opening cut out of it
    V.ell(EYE, (ER + .026,) * 3, .04); u = nrm(np.cross(A(0, 1, 0), LOOK)); up = np.cross(LOOK, u); R = np.stack([u, up, LOOK]); R = np.stack([u, nrm(up + .0 * u), LOOK])
    c = EYE + LOOK * ER; tilt = .34; u2 = u * np.cos(tilt) + up * np.sin(tilt); up2 = np.cross(LOOK, u2); V.ell(c - up2 * .006, (.092, .043, .11), .015, rot=np.stack([u2, up2, LOOK]).T if False else np.stack([u2, up2, LOOK], 1), op='cut')
    V.ell(EYE, (ER + .003,) * 3, .006, op='cut')
    N = A(.225, .325, 2.965); V.ell(N, (.032, .034, .085), .03, op='cut'); V.ell(N - A(.03, .01, .07), (.03, .028, .085), .025, op='cut')      # nostril
    return V


WU = lambda z: np.interp(z, [s[0] for s in UP], [(s[1][4][0] + s[1][5][0]) / 2 for s in UP])          # tooth line, half width
YU = lambda z: np.interp(z, [s[0] for s in UP], [s[1][4][1] for s in UP])
WL = lambda z: np.interp(z, [s[0] for s in LO], [(s[1][2][0] * .62 + s[1][1][0] * .38) for s in LO])
YL = lambda z: np.interp(z, [s[0] for s in LO], [s[1][2][1] for s in LO])
OUT = lambda z: np.interp(z, [s[0] for s in UP], [s[1][4][0] for s in UP])
g = lambda x, s: np.exp(-(x / s) ** 2)

def arc(W, z0, z1, n, seed):
    """n evenly spaced spots along the left half of a tooth row, from the back to the middle of the front."""
    z = np.linspace(z0, z1, 400); x = W(z); L = np.r_[0, np.cumsum(np.hypot(np.diff(z), np.diff(x)))]; rng = np.random.default_rng(seed); t = (np.arange(n) + .5 + rng.uniform(-.16, .16, n)) / n * L[-1]
    return np.interp(t, L, x), np.interp(t, L, z)

def teeth():
    """Big and small teeth in waves, like a crocodile's; the lower tusks stand outside the lip."""
    P = Parts(); roots = []; rng = np.random.default_rng(3)
    for up in (1, 0):
        x, z = arc(WU if up else WL, .95 if up else 1.0, 3.225 if up else 3.15, 23 if up else 21, 5 + up)
        for i, (a, b) in enumerate(zip(x, z)):
            for sd in (1, -1):
                wave = .5 + .5 * np.sin(i * 1.9 + (0 if up else 2.1)); L = (.075 + .10 * wave ** 1.4 + .05 * sstep(1.9, 2.7, b)) * rng.uniform(.82, 1.15); r = .018 + .13 * L
                if rng.random() < .10: L *= .45                                                      # snapped
                y = YU(b) + .035 if up else YL(b) - .05; o = nrm(A(a / .5 * .9, 0, .15 + 1.6 * sstep(2.95, 3.2, b))); dn = A(0, -1 if up else 1, 0); q0 = A(a, y, b); lean = rng.normal(0, .07, 3)
                pts = np.array([q0 - dn * L * .35, q0 + dn * L * .25 + o * L * .10, q0 + dn * L * .7 + o * L * .10 + A(0, 0, -.05) * L, q0 + dn * L * 1.05 + A(0, 0, -.22) * L]) ; pts[1:] += lean * L * np.array([.2, .6, 1.])[:, None]
                if not up: pts = jaw(pts); q0 = jaw(q0)
                q, f, t = horn_mesh(pts, [r, r * .95, r * .62, r * .10], 20, L / 22, ribs=.05, flat=.82, seed=i + sd, chip=.10); q = q * [sd, 1, 1]; P.add(q, f if sd > 0 else f[:, ::-1], t, rng.random()); roots.append((*(q0 * [sd, 1, 1]), r))
    return P, np.array(roots)

def horns():
    """Two great horns laid back along the neck and smaller pairs below them."""
    P = Parts(); path = np.array([(.40, .72, .55), (.52, .92, .02), (.72, 1.22, -.66), (.96, 1.46, -1.42), (1.17, 1.66, -2.20), (1.28, 2.06, -2.92)]); r = np.array([.19, .235, .205, .155, .090, .008]); k = dict(ring=.030, ringn=44, ribs=.16, chip=.10)
    q, f, t = horn_mesh(path, r, 160, .010, flat=.92, seed=1, **k); P.add(q, f, t, .2)
    path[-1] += A(.02, -.10, .30); path[-2] += A(.03, -.02, .02); k['chip'] = .16; q, f, t = horn_mesh(path, r * A(1, 1.02, 1, .98, .85, 3.), 160, .010, flat=.92, seed=6, **k); P.add(q * [-1, 1, 1], f[:, ::-1], t * .9, .7)      # the right one is worn blunt
    for i, (pts, rr) in enumerate([([(.62, .52, .42), (.84, .62, -.12), (1.12, .70, -.88), (1.32, .96, -1.58)], .145), ([(.72, .22, .20), (.93, .20, -.22), (1.14, .18, -.80), (1.24, .28, -1.30)], .105), ([(.66, -.22, .10), (.84, -.34, -.24), (.98, -.40, -.62)], .075), ([(.52, -.52, .10), (.64, -.72, -.18), (.72, -.84, -.50)], .06)]):
        q, f, t = horn_mesh(pts, np.array([1., 1., .62, .06] if len(pts) == 4 else [1., .75, .07]) * rr, 72, .009, ring=.03, ringn=20, ribs=.14, seed=11 + i, chip=.10); P.both(q, f, t, .3 + .15 * i)
    return P

def paint(v, n1, belly, r, edge, keep, C, lo=0., hoar=0.):
    """Vermithor's hide: dark old bronze that brightens where scales rub, a breath of green in the hollows, hoary where he has greyed.
    v in metres about the head joint, so head and body share one pattern. Returns colour and how metallic each spot looks."""
    big, mid, fin = noise(v + 11, .55, 4), noise(v + 5, 2.6, 4), noise(v + 31, 9., 3); up = sstep(-.45, .70, n1[:, 1] * .9 + lo + (big - .5) * 1.4); q = lambda x: np.asarray(x)[..., None]
    c = mix(A(.100, .061, .030), A(.054, .034, .018), q(sat(up + (mid - .5) * .7))); c = mix(c, A(.017, .013, .010), q(sstep(.36, .80, up + (mid - .5) * 1.2) * .93)); st = sstep(.55, .66, noise(v * [1, .8, 2.4] + 9, 1.1, 4)) * sstep(-.6, .2, n1[:, 1]); c = mix(c, A(.022, .016, .012), q(st * .75))
    c = mix(c, A(.150, .104, .058) * q(.65 + .6 * mid), q(belly * .85)); oc = sstep(.56, .70, noise(v + 41, .9, 5)) * (1 - belly); c = mix(c, A(.115, .062, .026), q(oc * .5)); gr = sstep(.56, .72, noise(v + 77, 1.3, 5)); c = mix(c, A(.040, .052, .038), q(gr * (.25 + .55 * sstep(.5, .1, edge)) * keep))
    c = mix(c, A(.165, .145, .118), q(sat(hoar) * (.35 + .65 * sstep(.40, .62, fin * .5 + mid * .5)) * .75)); odd = (r[:, 2] > .90) * 1.; c = mix(c, c * 2. + A(.015, .009, .003), q(odd * .45 * keep)); c = c * (1 + .75 * (r[:, :1] - .5)) * (1 + (r[:, 1:2] - .5) * A(.18, .0, -.16))
    rub = sstep(.45, 1., edge) * keep * sstep(.42, .66, mid * .6 + r[:, 0] * .4); c = mix(c, c * 1.6 + A(.070, .042, .016), q(rub * .55)); c = mix(c, c * .30, q(sstep(.24, .0, edge) * .8 * keep)); c = mix(c, c * .40, q(sat(-C * 22) * .75)); return c, sat(.18 + .75 * rub) * keep * (1 - .7 * belly) * (1 - .8 * sat(hoar))

class Skin:
    def __init__(s, v, f, n): s.v, s.n, s.T = v, n, cKDTree(v)
    def row(s, P, line, count, L, W, lift=.45, thick=.36, seed=0, both=True, flow=(0, 0, -1), keel=.75, curl=.25, roots=None):
        """Overlapping keeled plates along a line on the skin. L, W: length and half width, each a number or (start, middle, end)."""
        rng = np.random.default_rng(seed); c = catmull(line, 16); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; pick = lambda x, t: np.interp(t, [0, .5, 1], x) if np.ndim(x) else x
        for i in range(count):
            t = (i + .5 + rng.uniform(-.15, .15)) / count; p = np.array([np.interp(t * l[-1], l, c[:, k]) for k in range(3)])
            for sd in ((1, -1) if both else (1,)):
                j = s.T.query(p * [sd, 1, 1])[1]; q, n = s.v[j], s.n[j]; fl = A(*flow) * [sd, 1, 1]; fl = nrm(fl - n * (fl @ n)); a, w = pick(L, t) * 1.3 * rng.uniform(.75, 1.25), pick(W, t) * .92 * rng.uniform(.82, 1.15); d = nrm(fl + n * lift * rng.uniform(.8, 1.2) + rng.normal(0, .06, 3))
                pts = [q - n * w * .7 - fl * a * .18, q + n * w * .12 + d * a * .22, q + n * w * .2 + d * a * .62 - n * curl * a * .06, q + n * w * .1 + d * a - n * curl * a * .22]
                m, f, tt = horn_mesh(pts, [w * thick * .9, w * thick * 1.06, w * thick * .74, w * .02], 36, a / 40, ring=.05, ringn=11, ribs=.13, flat=1 / thick, keel=keel, up=n, seed=i * 3 + sd + seed, chip=.14); P.add(m, f, tt, rng.random())
                if roots is not None: roots.append((*q, w))
    def scatter(s, P, mask, L, W, flow, lift=.5, space=1.25, seed=0, roots=None, keel=.6, thick=.55, curl=.22):
        """Spikes strewn over a region instead of ruled in rows. mask, L, W, flow, lift: a value for every vertex."""
        rng = np.random.default_rng(seed); ix = np.flatnonzero(mask); ix = ix[darts(s.v[ix], (W * space)[ix], seed)]
        for i in ix:
            q, n = s.v[i], s.n[i]; fl = flow[i]; fl = nrm(fl - n * (fl @ n)); a = L[i] * np.exp(rng.normal(0, .20)); w = W[i] * np.exp(rng.normal(0, .12)); lf = (lift[i] if np.ndim(lift) else lift) * rng.uniform(.75, 1.3); d = nrm(fl + n * lf + rng.normal(0, .07, 3))
            pts = [q - n * w * .8 - fl * a * .12, q + n * w * .1 + d * a * .22, q + n * w * .1 + d * a * .62 - n * curl * a * .05, q + d * a - n * curl * a * .22]
            m, f, tt = horn_mesh(pts, [w * thick * 1.05, w * thick, w * thick * .60, w * .015], 16, a / 18, ring=.03, ringn=8, ribs=.14, flat=1 / thick, keel=keel, up=n, seed=int(i) % 997, chip=.10); P.add(m, f, tt, rng.random())
            if roots is not None: roots.append((*q, w))

def spikes(S, inside, eye):
    """The mane: small scales behind the eye that lengthen into spikes round the back of the skull and jaw."""
    P = Parts(); R = []; v = S.v; X, Y, Z = v.T; ax = np.abs(X); sg = np.sign(X); lj = jaw(v, -JAW[2])
    fan = np.stack([sg * .32, (Y - .12) * .75, 0 * X - 1], 1); out = inside < .15
    b = sstep(1.12, -.15, Z + .25 * (Y < .1)); corner = (np.abs(Y + .20 + .1 * (Z - .6)) < .20) & (Z > .42)
    m = out & (Z > -.38) & (Z < 1.12 - .25 * (Y < .1)) & (ax > .30 - .1 * b) & (eye > .235) & ~corner & (Y > -.85) & (lj[:, 1] < 9); m &= ~((Y > .1) & (Y < .42) & (Z > .85)); m &= ~((lj[:, 2] > .30) & (lj[:, 1] > -.52) & (Y < -.05))        # nothing grows on the lower lip
    S.scatter(P, m, mix(.10, .58, b ** 1.3), mix(.040, .112, b), fan, mix(.35, .58, b), 1.12, 1, R)
    jl = out & (lj[:, 2] > .55) & (lj[:, 2] < 2.6) & (S.n[:, 1] < -.10) & (np.abs(lj[:, 1] + .53 - .06 * lj[:, 2]) < .09) & (ax > .12); S.scatter(P, jl, mix(.24, .08, sstep(.6, 2.6, lj[:, 2])), mix(.055, .030, sstep(.6, 2.6, lj[:, 2])), np.stack([sg * .3, 0 * X - .55, 0 * X - 1], 1), .5, 1.5, 2, R)           # along the jaw
    br = out & (Y > .2) & (Z > 1.02) & (Z < 2.15) & (S.n[:, 1] > .25) & (np.abs(ax - np.interp(Z, [1., 1.42, 1.72, 2.1], [.55, .43, .29, .16])) < .055); S.scatter(P, br, mix(.22, .07, sstep(1.0, 2.1, Z)), mix(.060, .030, sstep(1.0, 2.1, Z)), np.stack([sg * .30, 0 * X + .1, 0 * X - 1], 1), .55, 1.15, 3, R)            # brow
    S.row(P, [(0, .47, 2.5), (0, .60, 1.8), (0, .78, 1.1), (0, .92, .4), (0, .92, -.2)], 15, (.05, .10, .24), (.022, .035, .055), .8, seed=11, both=False, roots=R, thick=.5)       # middle of the face
    nk = out & (Z < -.45) & (S.n[:, 1] < .55) & (S.n[:, 1] > -.75); S.scatter(P, nk, np.full(len(v), .30), np.full(len(v), .055), np.stack([sg * .1, 0 * X, 0 * X - 1], 1), .55, 6., 5, R)
    return P, np.array(R)

def keep_front(P, z):
    Q = Parts(); [Q.add(q, f - c, s, r[0]) for q, f, s, r, c in zip(P.v, P.f, P.s, P.r, np.cumsum([0] + [len(q) for q in P.v])) if q[0, 2] > z]; return Q

def tongue():
    n, m = 90, 40; s = np.linspace(0, 1, n); a = np.arange(m) / m * 2 * np.pi; z = .25 + 2.3 * s; w = .24 * (1 - .45 * s) * np.sqrt(np.clip(1 - ((s - .15).clip(0) / .85) ** 5, 0, 1)) + .004; h = .10 * (1 - .4 * s) * np.sqrt(np.clip(1 - s ** 8, 0, 1)) + .003; y = -.21 + .06 * np.sin(s * 2.6) + .05 * s ** 3
    x = w[:, None] * np.cos(a); Y = y[:, None] + h[:, None] * np.sin(a) - .035 * np.exp(-(x / .035) ** 2) * (np.sin(a) > 0) * np.sin(np.pi * s.clip(0, .95))[:, None]; p = np.stack([x, Y, np.repeat(z[:, None], m, 1)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij'); q = (i * m + j).ravel(); r = (i * m + (j + 1) % m).ravel(); f = np.concatenate([np.stack([q, q + m, r], 1), np.stack([r, q + m, r + m], 1)])
    p, f = split(p, f); p, f = split(p, f); nn = smooth_normals(p, f); 
    if (nn[:, 1] * (p[:, 1] - np.interp(p[:, 2], z, y))).sum() < 0: f = f[:, ::-1]; nn = -nn
    p = p + nn * ((noise(p, 26, 2) - .5) * .012 + (noise(p * [1, 1, .4], 9, 2) - .5) * .02)[:, None]; return jaw(p), f

def build(out, vox=.016, rounds=1):
    V = volume(vox); v, f = extract(V); v = relax(v, f, 2, .5); say('sculpt', len(v)); n = smooth_normals(v, f)
    TP, tr = teeth(); HP = horns(); say('teeth, horns')
    for _ in range(rounds): v, f = split(v, f)
    v = relax(v, f, 2, .5); n = smooth_normals(v, f); X, Y, Z = v.T; ax = np.abs(X); say('fine mesh', len(v), 'edge', round(float(np.linalg.norm(v[f[:4000, 0]] - v[f[:4000, 1]], axis=1).mean()), 4))
    # a head is never mirror-true: push it about gently, then lay in folds before the scales grow over them
    lj = jaw(v, -JAW[2]); q = v + n * .05; ql = jaw(q, -JAW[2]); cav = (np.abs(q[:, 0]) < np.minimum(OUT(q[:, 2]), .72) - .045) & (q[:, 1] < .19) & (ql[:, 1] > -.33) & (q[:, 2] > -.35) & (q[:, 1] > -1.25) & (np.where(ql[:, 2] > 0, ql[:, 2], 0) < 3.16) & (q[:, 2] < 3.2); inside = relax(cav.astype(float), f, 14)
    belly = sstep(.10, -.55, n[:, 1] + .0) * sstep(-.10, -.8, Z) * sstep(.50, .30, ax / .66); 
    d = (noise(v + 7, 1.1, 2) - .5) * .035 + (noise(v + 3, 4.5, 3) - .5) * .018 * (1 - inside)
    eye = np.linalg.norm(np.stack([ax, Y, Z], 1) - EYE, axis=1); L = np.stack([ax, Y, Z], 1); u = nrm(np.cross(A(0, 1, 0), LOOK)); E = lambda a, b, c=0.: tuple(EYE + u * a + A(0, 1, 0) * b + LOOK * (ER * .8 + c))
    C = np.zeros(len(v))
    for k, (pts, dp, w) in enumerate([([E(-.24, -.05), E(-.13, -.135), E(.02, -.165), E(.17, -.12), E(.26, -.0)], .020, .016), ([E(-.28, -.10), E(-.14, -.20), E(.04, -.235), E(.22, -.18), E(.32, -.05)], .018, .018), ([E(-.20, .06), E(-.08, .125), E(.07, .15), E(.20, .10)], .016, .014), ([E(.17, .02), E(.27, .05), E(.40, .03)], .014, .014), ([E(.16, -.04), E(.28, -.06), E(.42, -.14)], .014, .014), ([E(-.17, -.02), E(-.30, -.09), E(-.46, -.20)], .016, .018),
        ([(.27, .27, 2.72), (.33, .22, 2.45), (.38, .20, 2.15), (.42, .18, 1.85)], .013, .018), ([(.36, .32, 2.1), (.43, .28, 1.8), (.52, .22, 1.45), (.62, .18, 1.1)], .014, .02), ([(.24, .42, 2.45), (.31, .36, 2.2), (.37, .32, 1.95)], .010, .015),
        ([(.60, .08, 1.0), (.64, .02, .78), (.66, -.10, .60), (.62, -.26, .54)], .018, .02), ([(.68, .08, .82), (.71, -.02, .60), (.70, -.2, .45), (.65, -.4, .42)], .016, .02), ([(.08, .60, 1.9), (.15, .63, 1.75), (.24, .66, 1.62)], .012, .015), ([(.08, .63, 1.75), (.15, .67, 1.6), (.22, .70, 1.45)], .012, .015)]): C += crease(L, pts, dp * 1.7, w * 1.15, seed=k)
    rng = np.random.default_rng(8)
    for k in range(24): z = -.55 - k * .14 + rng.normal(0, .03); w = .67 - .02 * z; C += crease(v, [(w * np.sin(t) * 1.02, .15 + .1 * z + w * np.cos(t), z + .10 * np.sin(t * 2 + k) + rng.normal(0, .02)) for t in np.linspace(-2.1, 2.1, 9)], .014, .022, seed=30 + k)      # folds round the neck
    # scars: two claw marks across the left cheek and snout, one through the right brow
    sc = np.zeros(len(v))
    for k, (pts, dp, w) in enumerate([([(.12, .56, 2.12), (.28, .44, 1.98), (.40, .24, 1.84), (.45, .06, 1.74)], .020, .015), ([(.10, .60, 1.96), (.27, .50, 1.82), (.42, .28, 1.66), (.49, .06, 1.54)], .022, .017), ([(-.20, .74, 1.62), (-.42, .74, 1.45), (-.56, .52, 1.30), (-.60, .28, 1.2)], .022, .017), ([(.62, .5, -1.0), (.66, .1, -1.25), (.58, -.3, -1.45)], .026, .024)]): sc += crease(v, pts, dp, w, ridge=.5, seed=60 + k, wob=.05)
    v1 = v + n * ((d + C) * (1 - inside * .7))[:, None]
    # ---- scales
    rim = sstep(.30, .16, eye); lipd = np.where(q[:, 1] > ql[:, 1] * 0 + jaw(np.c_[0 * X, 0 * X - .05, Z.clip(0, 3.2)])[:, 1] * .5, np.abs(Y - YU(Z.clip(0, 3.2)) - .03), np.abs(lj[:, 1] - YL(lj[:, 2].clip(0, 3.1)) + .02)); lipn = sstep(.16, .03, lipd) * sstep(.55, .8, Z) * (1 - inside)
    big_ = sstep(.60, .72, noise(v + 21, 2.4, 2)); bridge = g(ax, .13) * sstep(.4, .8, n[:, 1]) * sstep(1.1, 1.6, Z); size = np.full(len(v), .058); size = mix(size, .044, sstep(1.7, 2.6, Z)); size = mix(size, .085, sstep(.4, -.4, Z)); size = mix(size, .024, rim); size = mix(size, .032, lipn * .8); size = size * (1 - .4 * np.clip(-C * 50, 0, 1))
    size = size * np.exp(1.2 * (noise(v + 17, 1.7, 3) - .5)) * (1 + .5 * big_ * (1 - rim)) * (1 + .9 * bridge); size = np.maximum(size, .021)
    flow = np.stack([np.sign(X) * .25 * sstep(1.4, .4, Z), -.25 * sstep(.8, .2, Y) * sstep(1.8, .6, Z) + .0 * X, -np.ones(len(v))], 1); n1 = smooth_normals(v1, f)
    h, own, edge, sd = scales(v1, n1, size, flow, seed=2, lift=.20, dome=.24, groove=.17, irregular=.45, stretch=1.5); say('scales', len(sd['p']))
    # broad overlapping bands under the throat
    wv = Z + .06 * np.cos(X * 3.2) + .03 * (noise(v, 2.2, 2) - .5); bw = .15; x = (-wv / bw) % 1; band = .022 * (x ** .8) * sstep(1, .93, x) + .010 * (noise(v * [1, 1, 7], 5, 3) - .5); bid = np.floor(-wv / bw)
    rug = (np.sin(Z * 34 + 2.5 * np.cos(X * 5)) * .012 * sstep(0, .1, Y + .02) + (noise(v, 14, 3) - .5) * .022) * inside
    scar = sat(-sc * 70) + .25 * sat(sc * 90); keep = (1 - inside) * (1 - .45 * belly) * (1 - .92 * sat(scar)); D = h * keep + band * belly * (1 - inside) + rug + sc * (1 - inside)
    gd, gi = cKDTree(tr[:, :3]).query(v1); gum = np.exp(-(gd / (tr[gi, 3] * 2.1)) ** 2); D += gum * tr[gi, 3] * .55 * sstep(.15, .6, inside + .55 * g(lipd, .10))
    S = Skin(v1, f, n1); PP, pr = spikes(S, inside, eye); say('plates', len(pr)); pd, pi = cKDTree(pr[:, :3]).query(v1); coll = np.exp(-((pd / pr[pi, 3] - .85) / .35) ** 2); D += coll * pr[pi, 3] * .16 * (1 - inside)       # skin swells round each plate
    v2 = v1 + n1 * D[:, None]; say('relief')
    # ---- colour, painted on the vertices; fine grain is added when it is rendered
    r = sd['rnd'][own]; vw = v * HS; mid = noise(v + 5, 3.2, 4); hoar = sat(sstep(1.5, 3.0, Z) * .55 + .5 * g(lj[:, 1] + .4, .25) * sstep(.3, 1.2, Z) + .7 * sstep(.35, .1, eye) * (Y > EYE[1])); c, metal = paint(vw, n1, belly, r, edge, keep, C * 1.6, (Y - .3) * .30, hoar); c = mix(c, c * .55, (lipn * .5)[:, None]); c = mix(c, A(.030, .021, .016), (rim * .75)[:, None])
    bx = sstep(.90, .99, x) + sstep(.10, .0, x); c = mix(c, c * .35, (sat(bx) * belly)[:, None]); c = mix(c, A(.27, .185, .125), (sat(scar * 1.3) * .8 * (1 - inside))[:, None]); c = mix(c, A(.09, .04, .03), (sat(-sc * 60 - .7) * .6)[:, None]); metal = metal * (1 - sat(inside * 3)) * (1 - sat(scar))
    m = mix(A(.24, .075, .070), A(.085, .030, .034), sstep(.7, -.1, Z)[:, None]) * (.7 + .6 * mid[:, None]); c = mix(c, m, sstep(.25, .75, inside)[:, None]); c = mix(c, A(.30, .115, .105), (gum * sstep(.12, .5, inside + .4 * g(lipd, .07)))[:, None] * .8)
    wet = np.maximum(sstep(.3, .8, inside), sstep(.02, .0, np.abs(eye - ER) - .03)); tv, tf = tongue()
    cut = sd['p'][own][:, 2] < SEAM + .5 * (noise(v * [1, 1, 0] + 3, 1.6, 2) - .5)      # hands over to the body, scale by scale
    o = dict(v=v2, f=f[~cut[f].any(1)], col=np.clip(c, 0, 1), wet=wet, metal=metal, edge=mix(1., edge, keep), scar=sat(scar), tv=tv, tf=tf, inside=inside)
    PP = keep_front(PP, SEAM)
    for k, P in (('teeth', TP), ('horn', HP), ('plate', PP)): o[k + '_v'], o[k + '_f'], o[k + '_s'], o[k + '_r'], o[k + '_o'] = P.get()
    np.savez(out, **{k: (a.astype(np.float32) if a.dtype.kind == 'f' else a.astype(np.int32)) for k, a in o.items()}); say('saved', {k: a.shape for k, a in o.items() if k.endswith('v')})

if __name__ == '__main__': build(sys.argv[1], *(float(x) for x in sys.argv[2:3]), *(int(x) for x in sys.argv[3:4]))
