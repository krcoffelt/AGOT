"""The brute's head and the front of the neck: broad, blunt, scarred, one horn broken off. python brute_head.py OUT.npz [vox]"""
import sys, time; from sculpt import *
T0 = time.time(); say = lambda *a: print(f'[head {time.time() - T0:5.1f}s]', *a, flush=True)
JAW = (-.02, .12, .36)                                             # hinge y, z and how far the mouth hangs open at rest
EYE, ER = A(.655, .665, 1.16), .125                                 # eyeball middle and radius
LOOK = nrm(A(.86, .10, .50))
def jaw(p, a=JAW[2]): p = np.asarray(p, float); y, z = p[..., 1] - JAW[0], p[..., 2] - JAW[1]; c, s = np.cos(a), np.sin(a); return np.stack([p[..., 0], JAW[0] + y * c - z * s, JAW[1] + z * c + y * s], -1)

UP = [(-.55, [(0, .92), (.36, .86), (.62, .55), (.72, .15), (.62, -.25), (.3, -.35), (0, -.36)]),
      (.10, [(0, 1.00), (.42, .99), (.74, .66), (.86, .24), (.76, -.06), (.4, -.10), (0, -.08)]),
      (.70, [(0, .99), (.44, 1.03), (.72, .70), (.84, .26), (.75, -.05), (.52, -.02), (0, .10)]),
      (1.15, [(0, .90), (.42, .97), (.60, .62), (.755, .23), (.69, -.07), (.50, .00), (0, .14)]),
      (1.70, [(0, .74), (.27, .74), (.45, .49), (.60, .19), (.585, -.04), (.43, .03), (0, .16)]),
      (2.20, [(0, .69), (.24, .67), (.42, .45), (.545, .17), (.54, -.10), (.40, .00), (0, .13)]),
      (2.68, [(0, .74), (.26, .70), (.44, .45), (.53, .15), (.515, -.15), (.37, -.02), (0, .08)]),
      (2.98, [(0, .66), (.24, .62), (.41, .40), (.48, .13), (.45, -.13), (.32, -.03), (0, .03)]),
      (3.14, [(0, .50), (.18, .47), (.32, .32), (.37, .12), (.34, -.07), (.24, .00), (0, .03)]),
      (3.24, [(0, .34), (.10, .33), (.19, .25), (.22, .13), (.19, .03), (.12, .05), (0, .06)]),
      (3.28, [(0, .22), (.03, .22), (.06, .19), (.07, .16), (.06, .12), (.03, .11), (0, .11)])]
LO = [(-.10, [(0, -.30), (.4, -.25), (.64, -.12), (.70, -.35), (.58, -.66), (.3, -.76), (0, -.78)]),
      (.35, [(0, -.28), (.46, -.22), (.70, -.10), (.76, -.35), (.61, -.65), (.3, -.76), (0, -.78)]),
      (1.0, [(0, -.30), (.42, -.24), (.61, -.11), (.67, -.31), (.53, -.55), (.25, -.64), (0, -.66)]),
      (1.8, [(0, -.28), (.34, -.22), (.49, -.09), (.54, -.27), (.43, -.49), (.2, -.56), (0, -.57)]),
      (2.45, [(0, -.24), (.33, -.18), (.48, -.05), (.53, -.23), (.43, -.46), (.2, -.55), (0, -.56)]),
      (2.88, [(0, -.17), (.24, -.13), (.41, -.05), (.45, -.21), (.35, -.41), (.16, -.49), (0, -.50)]),
      (3.06, [(0, -.14), (.17, -.11), (.30, -.06), (.34, -.20), (.26, -.36), (.12, -.42), (0, -.43)]),
      (3.18, [(0, -.14), (.09, -.13), (.16, -.11), (.18, -.19), (.14, -.28), (.07, -.31), (0, -.32)]),
      (3.22, [(0, -.18), (.03, -.18), (.05, -.18), (.06, -.21), (.05, -.24), (.02, -.25), (0, -.25)])]
NECK = [(A(0, .28, -.35), .66), (A(0, .20, -1.1), .73), (A(0, .02, -2.0), .82), (A(0, -.25, -3.0), .93), (A(0, -.55, -4.0), 1.06)]

def volume(vox):
    V = Volume((-6 * vox, -2.35, -4.0), (1.45, 1.55, 3.45), vox); j = lambda p: jaw(p)
    V.path(NECK, .25)
    for (a, r), (b, q) in zip(NECK[:-1], NECK[1:]): V.cone(a + A(.30, .40, 0) * r, b + A(.30, .40, 0) * q, r * .48, q * .48, .22); V.cone(a + A(.55, -.15, 0) * r, b + A(.55, -.15, 0) * q, r * .42, q * .42, .22)
    loft(V, UP, .16); H = Volume((-6 * vox, -2.35, -4.0), (1.45, 1.55, 3.45), vox); loft(H, LO, .02, turn=JAW); 
    H.cone(j((.60, -.38, -.05)), j((.61, -.36, .9)), .14, .11, .15)                                    # the jaw's lower edge
    for s, r in ((.45, .085), (1.0, .075), (1.6, .07), (2.2, .075), (2.6, .08), (2.85, .075)): H.ell(j((np.interp(s, [.45, 1, 1.8, 2.45, 2.85], [.70, .60, .485, .475, .40]), -.12, s)), (.075, .06, .19), .10)
    H.ell(j((.17, -.50, 2.78)), (.17, .13, .2), .1); H.ell(j((.42, -.17, 2.52)), (.13, .13, .17), .12)   # chin boss and the swelling that roots the tusk
    # skull features go on before the jaw joins
    V.path([(A(.30, .80, 1.95), .06), (A(.43, .90, 1.62), .11), (A(.60, .935, 1.30), .135), (A(.69, .92, .95), .14), (A(.70, .84, .55), .13)], .24)    # brow
    V.path([(A(.42, .86, 1.45), .14), (A(.52, .84, .9), .2)], .2); V.ell(EYE - LOOK * .10, (.25, .235, .27), .16)                                    # flesh round the eye
    V.path([(A(.58, .36, 1.62), .09), (A(.745, .37, 1.20), .10), (A(.86, .36, .75), .13), (A(.92, .28, .25), .15)], .13)        # cheekbone
    V.ell((.30, .97, .28), (.26, .13, .5), .15); V.ell((.62, .93, .05), (.26, .24, .30), .15)                                  # crown, horn root
    V.path([(A(.17, .76, 1.75), .05), (A(.27, .745, 2.2), .06), (A(.27, .765, 2.6), .075)], .08)                              # nasal ridges
    V.ell((.27, .62, 2.86), (.19, .15, .22), .10); V.ell((0, .74, 2.62), (.16, .12, .26), .10)                                  # nostril and nose boss
    for z in np.linspace(.75, 3.0, 9): V.ell((np.interp(z, [.7, 1.15, 1.7, 2.2, 2.68, 3.0], [.76, .70, .595, .545, .52, .45]), -.035 - .05 * np.exp(-((z - 2.6) / .3) ** 2), z), (.07, .075, .15), .09)     # lips swell over each big tooth
    V.ell((.80, .62, .42), (.13, .17, .22), .16, op='cut'); V.ell((.63, .50, 1.68), (.09, .08, .28), .18, op='cut')              # temple, hollow before the eye
    V.ell(EYE + LOOK * .10, (.19, .150, .19), .06, op='cut')                                                                     # socket
    V._merge((slice(None),) * 3, H.d, .035, 'add')
    V.ell(j((.74, -.12, .18)), (.20, .46, .40), .22); V.ell((.80, .06, .05), (.17, .40, .42), .22)                               # jaw muscle, over the hinge
    V.ell((.60, -.24, .60), (.085, .26, .26), .16)                                                                            # skin at the corner of the mouth
    V.cone((.40, -.55, -1.1), (.40, -.72, .45), .42, .24, .3); V.cone((0, -.55, -1.0), (0, -.86, .6), .42, .22, .3)                # throat
    # eyelids: a skin shell over the ball, with the opening cut out of it
    V.ell(EYE, (ER + .032,) * 3, .05); u = nrm(np.cross(A(0, 1, 0), LOOK)); up = np.cross(LOOK, u); R = np.stack([u, up, LOOK]); R = np.stack([u, nrm(up + .0 * u), LOOK])
    c = EYE + LOOK * ER; tilt = .34; u2 = u * np.cos(tilt) + up * np.sin(tilt); up2 = np.cross(LOOK, u2); V.ell(c - up2 * .004, (.112, .056, .13), .018, rot=np.stack([u2, up2, LOOK]).T if False else np.stack([u2, up2, LOOK], 1), op='cut')
    V.ell(EYE, (ER + .003,) * 3, .006, op='cut')
    N = A(.335, .575, 2.995); V.ell(N, (.055, .062, .115), .05, op='cut'); V.ell(N - A(.05, .02, .10), (.05, .05, .12), .04, op='cut')      # nostril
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
        x, z = arc(WU if up else WL, .95 if up else 1.0, 3.225 if up else 3.15, 17 if up else 16, 5 + up)
        for i, (a, b) in enumerate(zip(x, z)):
            for sd in (1, -1):
                wave = .5 + .5 * np.sin(i * 1.15 + (0 if up else 2.1)); L = (.085 + .15 * wave ** 1.4 + .05 * sstep(1.9, 2.7, b)) * rng.uniform(.82, 1.15); r = .026 + .16 * L
                if rng.random() < .10: L *= .45                                                      # snapped
                y = YU(b) + .035 if up else YL(b) - .05; o = nrm(A(a / .5 * .9, 0, .15 + 1.6 * sstep(2.95, 3.2, b))); dn = A(0, -1 if up else 1, 0); q0 = A(a, y, b); lean = rng.normal(0, .07, 3)
                pts = np.array([q0 - dn * L * .35, q0 + dn * L * .25 + o * L * .10, q0 + dn * L * .7 + o * L * .10 + A(0, 0, -.05) * L, q0 + dn * L * 1.05 + A(0, 0, -.22) * L]) ; pts[1:] += lean * L * np.array([.2, .6, 1.])[:, None]
                if not up: pts = jaw(pts); q0 = jaw(q0)
                q, f, t = horn_mesh(pts, [r, r * .95, r * .62, r * .10], 20, L / 22, ribs=.05, flat=.82, seed=i + sd, chip=.10); q = q * [sd, 1, 1]; P.add(q, f if sd > 0 else f[:, ::-1], t, rng.random()); roots.append((*(q0 * [sd, 1, 1]), r))
    for sd in (1, -1):
        pts = jaw(np.array([(.40, -.24, 2.50), (.50, -.10, 2.55), (.585, .10, 2.60), (.60, .32, 2.54), (.565, .50 if sd > 0 else .40, 2.44)]))
        q, f, t = horn_mesh(pts, [.075, .078, .066, .042, .008 if sd > 0 else .03], 40, .008, ribs=.05, flat=.9, seed=9 + sd, chip=.12); P.add(q * [sd, 1, 1], f if sd > 0 else f[:, ::-1], t, .5); roots.append((*(jaw(A(.50, -.12, 2.55)) * [sd, 1, 1]), .085))
    return P, np.array(roots)

def horns():
    P = Parts(); path = np.array([(.42, .80, .16), (.78, .98, .0), (1.16, 1.09, -.24), (1.52, 1.20, -.46), (1.80, 1.42, -.54), (1.96, 1.75, -.42), (1.97, 2.08, -.14)]); r = np.array([.25, .255, .225, .185, .14, .085, .012])
    q, f, t = horn_mesh(path, r, 160, .010, ring=.10, ringn=26, ribs=.05, flat=1.12, seed=1, chip=.10); P.add(q, f, t, .2)
    # the right horn lost its outer half long ago: a splintered, weathered stump
    q, f, t = horn_mesh(path[:4], r[:4], 160, .010, ring=.10, ringn=14, ribs=.06, flat=1.12, seed=2, chip=.16, tip=False); e = path[3]; ax = nrm(path[3] - path[2]); along = (q - e) @ ax; cut = -.10 + .30 * (noise(np.stack([q @ nrm(np.cross(ax, A(0, 1, 0))) * 5, q @ A(0, 1, 0) * 5, 0 * along], 1) + 4, 1., 3) - .5) + .10 * (noise(q * [9, 9, 2], 1.6, 2) - .5)
    rad = np.linalg.norm(q - e - along[:, None] * ax, axis=1); over = np.maximum(along - cut + .12 * (rad / .185) ** 2 * 0, 0); q = q - over[:, None] * ax; c = e + ax * -.15; P.add(q * [-1, 1, 1], f[:, ::-1], np.minimum(t * .55, .6), .8)
    for i, (a, b, c_, rr) in enumerate([((.80, .34, -.02), (1.12, .36, -.38), (1.30, .50, -.74), .115), ((.84, .02, -.02), (1.12, -.06, -.36), (1.30, -.02, -.70), .10), ((.78, -.32, .02), (1.0, -.46, -.28), (1.14, -.50, -.58), .085)]):
        q, f, t = horn_mesh([a, b, c_], [rr, rr * .72, .01], 64, .009, ring=.07, ringn=12, ribs=.06, flat=1.15, seed=11 + i, chip=.12); P.both(q, f, t, .3 + .2 * i)
    return P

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

def plates(S):
    P = Parts(); R = []; r = lambda *a, **k: S.row(P, *a, roots=R, **k)
    r([(.52, 1.0, 1.52), (.68, 1.02, 1.2), (.80, .98, .85), (.80, .88, .5)], 9, (.10, .20, .17), (.055, .085, .075), .75, flow=(.35, .5, -1), seed=1)       # brow
    r([(.42, 1.02, 1.45), (.50, 1.08, 1.1), (.52, 1.1, .7)], 6, (.07, .12, .12), (.045, .07, .07), .5, flow=(.1, .2, -1), seed=2)
    r([(.70, .46, 1.45), (.84, .47, 1.05), (.93, .46, .65), (.98, .42, .3)], 8, (.07, .13, .19), (.045, .065, .09), .45, flow=(.2, .05, -1), seed=3)      # cheekbone
    for k, (y0, y1, z) in enumerate([(.55, -.55, .28), (.62, -.66, .08), (.66, -.72, -.14)]): r([(.95, y0, z), (1.0, (y0 + y1) / 2 + .05, z + .02), (.90, y1, z + .10)], 8 + k, (.16, .24, .17), (.075, .10, .08), .30 + .10 * k, flow=(.25, -.12, -1), seed=4 + k)   # cheek fan
    J = lambda p: tuple(jaw(p)); r([J((.70, -.52, .25)), J((.60, -.50, 1.0)), J((.50, -.44, 1.8)), J((.46, -.40, 2.4))], 13, (.17, .12, .07), (.075, .06, .04), .45, flow=(.25, -.45, -1), seed=8)   # jaw edge
    r([J((.40, -.66, .4)), J((.30, -.64, 1.2)), J((.20, -.56, 2.0)), J((.16, -.54, 2.7))], 10, (.16, .12, .14), (.06, .05, .055), .8, flow=(.1, -.7, -1), seed=9)       # beard of spikes
    r([(.24, .80, 1.7), (.27, .80, 2.1), (.26, .82, 2.6)], 7, (.06, .08, .12), (.045, .055, .075), .5, flow=(.05, .1, -1), seed=10)                             # nose
    S.row(P, [(0, .86, 2.62), (0, .78, 2.1), (0, .84, 1.6), (0, 1.0, 1.0), (0, 1.04, .4)], 12, (.16, .08, .15), (.09, .055, .08), .65, seed=11, both=False, roots=R)       # middle of the face
    S.row(P, [(0, 1.0, .1), (0, .95, -1.0), (0, .85, -2.2), (0, .70, -3.6)], 13, (.22, .42, .55), (.10, .16, .20), .95, seed=12, both=False, roots=R, thick=.34)             # crest down the neck
    for k, (x, y, w, l) in enumerate([(.34, .95, .11, .24), (.62, .72, .11, .22), (.84, .40, .10, .20)]): r([(x, y, -.55), (x * 1.08, y - .06, -1.5), (x * 1.2, y - .16, -2.5), (x * 1.35, y - .32, -3.6)], 11 - k, (l * .9, l * 1.2, l * 1.4), (w * .85, w * 1.1, w * 1.3), .34, seed=20 + k)
    return P, np.array(R)

def keep_front(P, z):
    Q = Parts(); [Q.add(q, f - c, s, r[0]) for q, f, s, r, c in zip(P.v, P.f, P.s, P.r, np.cumsum([0] + [len(q) for q in P.v])) if q[0, 2] > z]; return Q

def tongue():
    n, m = 90, 40; s = np.linspace(0, 1, n); a = np.arange(m) / m * 2 * np.pi; z = .25 + 2.35 * s; w = .30 * (1 - .35 * s) * np.sqrt(np.clip(1 - ((s - .15).clip(0) / .85) ** 5, 0, 1)) + .004; h = .10 * (1 - .4 * s) * np.sqrt(np.clip(1 - s ** 8, 0, 1)) + .003; y = -.245 + .06 * np.sin(s * 2.6) + .05 * s ** 3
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
    belly = sstep(.10, -.55, n[:, 1] + .0) * sstep(-.10, -.8, Z) * sstep(.62, .42, ax / (.72 - .12 * Z.clip(-4, 0))); 
    d = (noise(v + 7, 1.1, 2) - .5) * .05 + (noise(v + 3, 4.5, 3) - .5) * .018 * (1 - inside)
    eye = np.linalg.norm(np.stack([ax, Y, Z], 1) - EYE, axis=1); L = np.stack([ax, Y, Z], 1); u = nrm(np.cross(A(0, 1, 0), LOOK)); E = lambda a, b, c=0.: tuple(EYE + u * a + A(0, 1, 0) * b + LOOK * (ER * .8 + c))
    C = np.zeros(len(v))
    for k, (pts, dp, w) in enumerate([([E(-.24, -.05), E(-.13, -.135), E(.02, -.165), E(.17, -.12), E(.26, -.0)], .020, .016), ([E(-.28, -.10), E(-.14, -.20), E(.04, -.235), E(.22, -.18), E(.32, -.05)], .018, .018), ([E(-.20, .06), E(-.08, .125), E(.07, .15), E(.20, .10)], .016, .014), ([E(.17, .02), E(.27, .05), E(.40, .03)], .014, .014), ([E(.16, -.04), E(.28, -.06), E(.42, -.14)], .014, .014), ([E(-.17, -.02), E(-.30, -.09), E(-.46, -.20)], .016, .018),
        ([(.50, .52, 2.62), (.56, .36, 2.45), (.60, .26, 2.15), (.63, .20, 1.8)], .022, .026), ([(.42, .42, 3.02), (.52, .30, 2.8), (.57, .20, 2.55)], .018, .02), ([(.60, .40, 2.0), (.66, .30, 1.7), (.75, .22, 1.35), (.84, .16, 1.0)], .024, .028), ([(.78, .10, 1.05), (.82, .04, .8), (.84, -.08, .62), (.80, -.26, .55)], .026, .026), ([(.86, .10, .85), (.90, .0, .62), (.90, -.2, .45), (.84, -.42, .42)], .022, .026), ([(.92, .16, .62), (.96, .0, .40), (.94, -.25, .28)], .018, .024),
        ([(.44, .62, 2.55), (.48, .56, 2.35), (.50, .5, 2.05)], .016, .02), ([(.12, .80, 1.95), (.22, .84, 1.75), (.34, .9, 1.62)], .02, .022), ([(.10, .83, 1.78), (.2, .88, 1.6), (.3, .96, 1.45)], .02, .022)]): C += crease(L, pts, dp * 1.7, w * 1.15, seed=k)
    rng = np.random.default_rng(8)
    for k in range(16): z = -.5 - k * .21 + rng.normal(0, .04); w = .75 - .1 * z; C += crease(v, [(w * np.sin(t) * 1.05, .15 + .1 * z + w * np.cos(t), z + .10 * np.sin(t * 2 + k) + rng.normal(0, .02)) for t in np.linspace(-2.1, 2.1, 9)], .020, .035, seed=30 + k)      # folds round the neck
    # scars: two claw marks across the left cheek and snout, one through the right brow
    sc = np.zeros(len(v))
    for k, (pts, dp, w) in enumerate([([(.30, .80, 2.25), (.48, .56, 2.05), (.60, .30, 1.82), (.66, .08, 1.66)], .034, .022), ([(.24, .80, 2.02), (.46, .60, 1.84), (.62, .34, 1.62), (.72, .10, 1.46)], .038, .026), ([(.40, .72, 1.70), (.60, .42, 1.46), (.74, .16, 1.28)], .026, .018), ([(-.30, 1.05, 1.5), (-.56, 1.02, 1.36), (-.74, .84, 1.22)], .034, .024), ([(-.62, .5, 1.1), (-.80, .3, 1.0), (-.84, .05, .92)], .03, .022), ([(.80, .5, -1.0), (.86, .1, -1.3), (.74, -.3, -1.5)], .04, .035)]): sc += crease(v, pts, dp, w, ridge=.5, seed=60 + k, wob=.05)
    v1 = v + n * ((d + C) * (1 - inside * .7))[:, None]
    # ---- scales
    rim = sstep(.30, .16, eye); lipd = np.where(q[:, 1] > ql[:, 1] * 0 + jaw(np.c_[0 * X, 0 * X - .05, Z.clip(0, 3.2)])[:, 1] * .5, np.abs(Y - YU(Z.clip(0, 3.2)) - .03), np.abs(lj[:, 1] - YL(lj[:, 2].clip(0, 3.1)) + .02)); lipn = sstep(.16, .03, lipd) * sstep(.55, .8, Z) * (1 - inside)
    top = sstep(.55, .95, n[:, 1]) * sstep(.55, .9, Y); size = mix(.072, .115, top); size = mix(size, .060, sstep(1.7, 2.5, Z)); size = mix(size, .105, sstep(.2, -.6, Z)); size = mix(size, .034, rim); size = mix(size, .046, lipn * .8); size = size * (1 - .45 * sstep(.35, .5, np.clip(-C * 40, 0, 1))); size = mix(size, .060, sstep(-.0, -.5, n[:, 1]) * sstep(-.3, .2, Z))
    big_ = sstep(.60, .72, noise(v + 21, 2.4, 2)); bridge = g(ax - .12, .16) * sstep(.5, .85, n[:, 1]) * sstep(1.3, 1.7, Z); cheek = g(Y - .22, .16) * g(Z - 1.75, .55) * sstep(.3, .6, np.abs(n[:, 0]))
    size = size * np.exp(1.5 * (noise(v + 17, 1.7, 3) - .5)) * (1 + .75 * big_ * (1 - rim)) * (1 + .8 * bridge) * (1 + .45 * cheek * (1 - lipn)); size = np.maximum(mix(size, .150 * np.exp(1.2 * (noise(v + 17, .9, 3) - .5)), sstep(-1.0, -2.3, Z)), .026)
    flow = np.stack([np.sign(X) * .25 * sstep(1.4, .4, Z), -.25 * sstep(.8, .2, Y) * sstep(1.8, .6, Z) + .0 * X, -np.ones(len(v))], 1); n1 = smooth_normals(v1, f)
    h, own, edge, sd = scales(v1, n1, size, flow, seed=2, lift=.27, dome=.27, groove=.17, irregular=.5); say('scales', len(sd['p']))
    # broad overlapping bands under the throat
    wv = Z + .06 * np.cos(X * 3.2) + .03 * (noise(v, 2.2, 2) - .5); bw = .20; x = (-wv / bw) % 1; band = .055 * (x ** .8) * sstep(1, .93, x) + .010 * (noise(v * [1, 1, 7], 5, 3) - .5); bid = np.floor(-wv / bw)
    rug = (np.sin(Z * 34 + 2.5 * np.cos(X * 5)) * .012 * sstep(0, .1, Y + .02) + (noise(v, 14, 3) - .5) * .022) * inside
    scar = sat(-sc * 70) + .25 * sat(sc * 90); keep = (1 - inside) * (1 - belly) * (1 - .92 * sat(scar)); D = h * keep + band * belly * (1 - inside) + rug + sc * (1 - inside)
    gd, gi = cKDTree(tr[:, :3]).query(v1); gum = np.exp(-(gd / (tr[gi, 3] * 2.1)) ** 2); D += gum * tr[gi, 3] * .55 * sstep(.15, .6, inside + .55 * g(lipd, .10))
    S = Skin(v1, f, n1); PP, pr = plates(S); say('plates', len(pr)); pd, pi = cKDTree(pr[:, :3]).query(v1); coll = np.exp(-((pd / pr[pi, 3] - .85) / .35) ** 2); D += coll * pr[pi, 3] * .16 * (1 - inside)       # skin swells round each plate
    v2 = v1 + n1 * D[:, None]; say('relief')
    # ---- colour, painted on the vertices; fine grain is added when it is rendered
    r = sd['rnd'][own]; big = noise(v + 11, .9, 4); mid = noise(v + 5, 3.2, 4); up = sstep(-.35, .75, n1[:, 1] * .75 + (Y - .3) * .35 + (big - .5) * 1.5)
    c = mix(A(.255, .150, .090), A(.140, .046, .027), sat(up + (mid - .5) * .8)[:, None]); c = mix(c, A(.040, .026, .024), sstep(.36, .78, up + (mid - .5) * 1.3)[:, None] * .95); stripe = sstep(.56, .66, noise(v * [1, 1, 2.6] + 9, 1.5, 3)) * sstep(-.5, .2, n1[:, 1]); c = mix(c, A(.034, .022, .021), stripe[:, None] * .7)
    c = mix(c, A(.42, .30, .185) * (.72 + .5 * mid[:, None]), belly[:, None]); c = mix(c, A(.105, .050, .040), (lipn * .75)[:, None]); c = mix(c, A(.060, .034, .030), (rim * .8)[:, None])
    ash = sstep(.54, .68, noise(v + 41, 1.3, 5)) * (1 - belly); c = mix(c, A(.20, .165, .135), ash[:, None] * .55); c = mix(c, A(.050, .030, .027), (sstep(1.9, 3.0, Z) * sstep(-.2, .5, n1[:, 1] + (mid - .5)) * .75)[:, None]); odd = (r[:, 2] > .93) * 1.; c = mix(c, c * 2.1 + .02, odd[:, None] * .5)
    c = c * (1 + .62 * (r[:, :1] - .5)) * (1 + (r[:, 1:2] - .5) * A(.16, .0, -.12)); c = mix(c, c * 1.55 + .018, (sstep(.35, 1, edge) * .35 * keep)[:, None]); c = mix(c, c * A(.30, .26, .26), (sstep(.22, .0, edge) * .85 * keep)[:, None])
    bx = sstep(.90, .99, x) + sstep(.10, .0, x); c = mix(c, c * .28, (sat(bx) * belly)[:, None]); c = mix(c, c * .45, sat(-C * 28)[:, None] * .7)
    c = c * .88; c = mix(c, A(.42, .26, .205), (sat(scar * 1.3) * .9 * (1 - inside))[:, None]); c = mix(c, A(.16, .06, .05), (sat(-sc * 60 - .9) * .6)[:, None])
    m = mix(A(.24, .075, .070), A(.085, .030, .034), sstep(.7, -.1, Z)[:, None]) * (.7 + .6 * mid[:, None]); c = mix(c, m, sstep(.25, .75, inside)[:, None]); c = mix(c, A(.30, .115, .105), (gum * sstep(.12, .5, inside + .4 * g(lipd, .07)))[:, None] * .8)
    wet = np.maximum(sstep(.3, .8, inside), sstep(.02, .0, np.abs(eye - ER) - .03)); tv, tf = tongue()
    cut = sd['p'][own][:, 2] < -2.45 + .5 * (noise((v + A(0, 5.35, 5.55)) * [1, 1, 0] + 3, 1.1, 2) - .5)      # hands over to the body, scale by scale
    o = dict(v=v2, f=f[~cut[f].any(1)], col=np.clip(c, 0, 1), wet=wet, edge=mix(1., edge, keep), scar=sat(scar), tv=tv, tf=tf, inside=inside)
    PP = keep_front(PP, -2.45)
    for k, P in (('teeth', TP), ('horn', HP), ('plate', PP)): o[k + '_v'], o[k + '_f'], o[k + '_s'], o[k + '_r'], o[k + '_o'] = P.get()
    np.savez(out, **{k: (a.astype(np.float32) if a.dtype.kind == 'f' else a.astype(np.int32)) for k, a in o.items()}); say('saved', {k: a.shape for k, a in o.items() if k.endswith('v')})

if __name__ == '__main__': build(sys.argv[1], *(float(x) for x in sys.argv[2:3]), *(int(x) for x in sys.argv[3:4]))
