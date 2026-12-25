"""The arms of both armies. Each function builds one item into a Forge; ITEMS at the end lists them all.

Origins and directions follow the agreement with the people who make the soldiers: hand weapons have the grip centre at the
origin with the blade or shaft along +y and the edge along +z; shields have the grip bar at the origin, face +z, top +y.
"""
from forge import *


def lathe(F, name, centre, axis, profile, mat, k=(48, 14, 8, 5, 4), start=None, **kw):
    """turned shapes: profile is (distance along axis, radius)"""
    axis = unit(np.asarray(axis, float)); x = unit(np.cross(axis, start if start is not None else (A(0, 0, 1) if abs(axis[2]) < .9 else A(1, 0, 0)))); y = np.cross(axis, x); a = np.arange(F.n(*k)) / F.n(*k) * TAU; ring = x * np.cos(a)[:, None] + y * np.sin(a)[:, None]
    F.tube(name, [np.asarray(centre, float) + axis * d + ring * r for d, r in profile], mat, **kw)
def thin(F, prof, *keep):
    """drop profile points at lighter levels: keep gives how many to leave at 0, 1, 2, 3"""
    if F.full:
        p = np.array(prof, float); t = np.linspace(0, len(p) - 1, (len(p) - 1) * 6 + 1); i = np.minimum(t.astype(int), len(p) - 2); return p[i] + (p[i + 1] - p[i]) * (t - i)[:, None]
    m = keep[min(F.level, len(keep) - 1)]; return [prof[q] for q in np.unique(np.linspace(0, len(prof) - 1, min(m, len(prof))).round().astype(int))]
def tapered_tip(s, start, power=.5): return np.clip(1 - np.clip((s - start) / (1 - start), 0, 1) ** 2, 0, 1) ** power


# ------------------------------------------------------------------ swords
def cross_guard(F, y, reach, r, mat, rise=.010, flare=1.55, k=8, oval=.9):
    z = np.linspace(-reach, reach, F.n(60, 9, 5, 3, 2)); t = np.abs(z / reach); w = r * (1 + (flare - 1) * t ** 3)
    F.sweep('guard', np.c_[0 * z, y + rise * t ** 2, z], A(0, 1, 0), np.array([bar_section(q * 2 * (1.15 - .15 * a), q * 2 * oval, F.n(28, 8, 4)) for q, a in zip(w, t)]), mat, last=2)
    if F.full: s = np.linspace(-1, 1, 30); F.sweep('guard_block', np.c_[0 * s, y + s * r * 1.02, 0 * s], A(0, 0, 1), np.array([bar_section(r * 2.9, r * 3.4, 28) * (1 - .12 * q ** 4) for q in s]), mat)
def wound_grip(F, y0, y1, r, mat, cord=.0042, risers=(), deep=1.16):
    g = lambda y: np.c_[r(y) , r(y) * deep] if callable(r) else np.c_[0 * y + r, 0 * y + r * deep]
    F.binding('grip', y0, y1, g, mat, cord, .75)
    for q, y in enumerate(risers):
        if F.full: a = np.linspace(0, TAU, 60, endpoint=False); w = g(np.array([y]))[0] + cord * .8; F.sweep(f'riser{q}', np.c_[np.cos(a) * w[0], 0 * a + y, np.sin(a) * w[1]], np.c_[np.cos(a), 0 * a, np.sin(a)], round_section(.0024, 10), mat, closed=True)
def warden_sword(F, v=0):
    L, w = ((.80, .0255), (.84, .0245), (.72, .029))[v]; tip = .90
    F.blade('blade', .070, L, lambda s: w * (1 - .40 * s ** 1.4) * tapered_tip(s, tip), lambda s: w * (1 - .40 * s ** 1.4) * tapered_tip(s, tip), lambda s: .0029 * (1 - .42 * s) * (.12 + .88 * tapered_tip(s, tip, .8)), 'steel', fuller=(0, .30 if v < 2 else .42, .0016, (.68, .55, .80)[v]), nicks=(11, 6, 17)[v], seed=v, tip=tip)
    cross_guard(F, .064, (.098, .108, .080)[v], (.0060, .0052, .0068)[v], 'steel' if v < 2 else 'iron', (.012, -.006, .0)[v], (1.6, 1.2, 1.35)[v])
    grip = lambda y: .0132 + .0022 * np.cos((y - .003) / .115 * np.pi); wound_grip(F, -.053, .057, grip, 'leather', .0040, (-.045, .003, .050)); 
    if F.level < 1: [lathe(F, f'ferrule{q}', (0, y, 0), (0, 1, 0), [(-.0035, .0158), (-.0025, .0172), (.0025, .0172), (.0035, .0158)], 'brass') for q, y in enumerate((-.0545, .0565))]
    if v == 0:                                                          # wheel pommel with a raised, engraved face
        p = [(-.0125, .009), (-.0122, .0125), (-.0090, .0145), (-.0085, .0215), (-.0055, .0245), (.0055, .0245), (.0085, .0215), (.0090, .0145), (.0122, .0125), (.0125, .009)]; lathe(F, 'pommel', (0, -.0785, 0), (1, 0, 0), thin(F, p, 6, 4, 3, 2), 'brass')
    elif v == 1:                                                        # three lobes, like a wave breaking
        for q, (z, r) in enumerate(((-.0165, .0125), (0, .0165), (.0165, .0125))): p = [(np.sin(a) * r * .72, np.cos(a) * r) for a in np.linspace(-1.4, 1.4, 9)]; lathe(F, f'pommel{q}', (0, -.077 - .004 * (q == 1), z), (1, 0, 0), thin(F, p, 5, 3, 2), 'brass')
        z = np.linspace(-.027, .027, F.n(30, 5, 3)); F.sweep('pommel_bar', np.c_[0 * z, -.0615 + 1.5 * z * z, z], A(0, 1, 0), bar_section(.017, .008, F.n(24, 6, 4)), 'brass', last=1)
    else: p = [(-.022 * np.cos(a), .0235 * np.sin(a) ** .8) for a in np.linspace(.25, np.pi - .25, 11)]; lathe(F, 'pommel', (0, -.0785, 0), (0, 1, 0), thin(F, p, 6, 4, 3, 2), 'iron', k=(8, 8, 6, 4, 4))
    if F.full: lathe(F, 'peen', (0, -.1035, 0), (0, -1, 0), [(-.002, .0042), (.0005, .004), (.002, .0026)], 'iron')
def levy_blade(F, v=0):
    """the Levy's broad cutter: half sword, half brush knife"""
    L, wide, clip = ((.655, .020, .80), (.60, .012, .92), (.63, .026, .70))[v]
    front = lambda s: .019 + wide * smooth(.15, .82, s) - (.019 + wide) * .62 * smooth(.88, 1., s) ** 2; back = lambda s: .0165 + .002 * smooth(.3, .8, s) - (.0165 + .002 + (.019 + wide) * .37) * np.clip((s - clip) / (1 - clip), 0, 1) ** (1.5 if v != 1 else 2.6)
    F.blade('blade', .062, L, front, back, lambda s: (.0036 - .0014 * s) * (1 - .75 * smooth(.93, 1, s)), 'forged', single=True, bevel=.13, nicks=16, seed=30 + v, curve=(lambda s: -.030 * s ** 2) if v == 1 else None, tip=.86, fuller=(-.62, .13, .0011, .72) if v != 2 else None)
    z = np.linspace(-1, 1, F.n(60, 8, 4, 2)); line = np.c_[0 * z, .058 + (.022 * np.abs(z) ** 2.2 * np.sign(z) if v == 0 else 0 * z), z * (.062 if v == 0 else .048)]; F.sweep('guard', line, A(0, 1, 0), np.array([bar_section(.019 * (1 - .35 * abs(q)), .0085, F.n(24, 6, 4)) for q in z]), 'iron', last=2)
    y = np.linspace(-.066, .054, F.n(90, 7, 4, 2)); t = (y + .066) / .120; beak = .010 * smooth(.25, 0, t); wz = .0165 + .0022 * np.sin(np.pi * t) ** 2 + beak; k = F.n(30, 8, 6, 4)
    if v < 2:
        F.tube('grip', [np.c_[(p := bar_section(.031 - .002 * abs(a - .5), 2 * b, k))[:, 0], np.repeat(q, k), p[:, 1] + c] for q, a, b, c in zip(y, t, wz, beak * .9)], 'grip_wood', hand=np.repeat(smooth(0, .2, t)[:, None], k, 1), last=2)
        if F.full: F.tube('tang', [np.c_[(p := bar_section(.0316, .0036, 24))[:, 0] * 0 + p[:, 0], np.repeat(q, 24), p[:, 1]] for q in y], 'iron')
        for sx in (1, -1): F.domes(f'pin{sx}', [(sx * .0148, q, .002) for q in (-.046, -.004, .038)], A(sx, 0, 0), .0042, .0022, 'iron')
    else: F.binding('grip', -.058, .050, lambda y: np.c_[0 * y + .0140, 0 * y + .0165], 'rag', .0105, .42); lathe(F, 'pommel', (0, -.070, 0), (0, 1, 0), thin(F, [(-.014, .008), (-.012, .017), (-.002, .0205), (.008, .018), (.013, .012)], 5, 3, 2), 'iron')


# ------------------------------------------------------------------ axes and staff weapons
def axe_head(F, y, eye, reach, top, beard, mat, thick=.0205, bulge=.016, rise=.010, poll=.024, edge_at=.80, seed=0):
    """forged round the haft and drawn out to a bearded edge"""
    s = np.linspace(0, 1, F.n(150, 11, 6, 3, 2)); s = np.unique(np.r_[s, edge_at] if F.level in (-1, 0) else s); k = F.n(72, 12, 8, 6, 4); z = -poll - .003 + (reach + poll + .003) * s; e = smooth(.32, 1, s)
    hi = np.interp(s, [0, .1, .28, .42], [.022, .027, .026, .021]) + (top - .021) * e ** 1.5 + rise * e; lo = np.interp(s, [0, .1, .28, .42], [.022, .030, .029, .022]) + (beard - .022) * smooth(.40, .98, s) ** 1.25
    h = np.interp(s, [0, .07, .16, .30, .46, edge_at, 1], [thick * .80, thick * .95, thick, thick * .82, .0105, .0042, .0003]); R = []
    for a, b, c, d, q in zip(z, hi, lo, h, s): p = bar_section(2, 2, k); yy = np.clip(p[:, 1], -1, 1); R.append(np.c_[p[:, 0] * d, y + np.where(yy > 0, yy * b, yy * c), a + bulge * (1 - yy ** 2) * q ** 3 + eye])
    F.tube('head', R, mat, fine=1.5, edge=np.repeat(smooth(edge_at - .06, edge_at + .04, s)[:, None], k, 1))
    if F.full:
        for sx in (1, -1): F.domes(f'stamp{sx}', [(sx * .0085, y + .004, .052 + eye)], A(sx, 0, 0), .0040, .0006, mat)
def levy_axe(F, v=0):
    y = .50; top = (.036, .062, .022)[v]; beard = (.100, .066, .122)[v]; bend = lambda s: .012 * np.sin(s * np.pi) - .014 * smooth(.25, 0, s); r = lambda s: .0148 + .0026 * smooth(.14, 0, s) + .0012 * smooth(.8, 1, s)
    F.shaft('haft', -.165, .548, r, 'haft', bend, 1.20, (240, 9, 5, 3, 2), grips=(0, -.07), seed=v)
    axe_head(F, y, .006, (.118, .128, .100)[v], top, beard, 'forged', seed=v)
    if F.full: F.sweep('wedge', [(0, .545, -.013), (0, .5512, -.002), (0, .5505, .016)], A(0, 1, 0), bar_section(.0045, .004, 12), 'iron')
    ax = lambda q: np.c_[0 * q, bend((q + .165) / .713)]; rr = lambda q: np.c_[r((q + .165) / .713), r((q + .165) / .713) * 1.2]
    F.binding('lash', .425, .462, rr, 'cord', .0036, .8, ax)
    if v != 1: F.binding('wrap', -.060, .052, rr, 'leather' if v == 0 else 'rag', .0085 if v == 0 else .013, .34, ax)
def socket(F, name, y0, y1, r0, r1, mat, k=(44, 10, 6, 4, 3)):
    p = [(0, r0 * 1.10), (.004, r0 * 1.13), (.010, r0 * 1.10), (.013, r0 * 1.02), ((y1 - y0) * .6, (r0 + r1) / 2), (y1 - y0, r1)]; lathe(F, name, (0, y0, 0), (0, 1, 0), thin(F, p, 4, 3, 2, 2), mat, k)
def spear_blade(F, y0, L, w, thick, mat, belly=.30, seed=0, nicks=6, base=.42):
    shape = lambda s: w * (base + (1 - base) * np.sin(np.clip(s / belly, 0, 1) * np.pi / 2) ** 1.6) * np.where(s > belly, np.clip(1 - (np.maximum(s - belly, 0) / (1 - belly)) ** 1.75, 0, 1), 1)
    F.blade('blade', y0, L, shape, shape, lambda s: thick * (1 - .72 * s ** .9), mat, fuller=(0, .13, -thick * .30, 1.2), bevel=.22, nicks=nicks, seed=seed, steps=(420, 11, 6, 4, 3), fine=1.8)
def warden_spear(F, v=0):
    F.shaft('haft', -.875, 1.222, lambda s: .0160 - .0014 * s, 'haft', None, 1., grips=(0, .60), seed=5 + v)
    socket(F, 'socket', 1.215, 1.345, .0158, .0088, 'steel'); spear_blade(F, 1.325, .225, (.024, .018)[v], .0066, 'steel', (.30, .16)[v], v)
    lathe(F, 'collar', (0, 1.205, 0), (0, 1, 0), thin(F, [(-.012, .0150), (-.010, .0195), (-.004, .0205), (0, .0185), (.004, .0205), (.010, .0195), (.012, .0165)], 4, 3, 2), 'brass', last=2)
    if F.level < 1:                                                     # langets run down the shaft so the head can't be hewn off
        for sx in (1, -1):
            y = np.linspace(1.02, 1.215, F.n(40, 3)); F.sweep(f'langet{sx}', np.c_[0 * y + sx * .0148, y, 0 * y], A(sx, 0, 0), np.array([bar_section(.0125 * (1 - .5 * smooth(1.045, 1.02, q)), .0032, F.n(20, 4)) for q in y]), 'steel'); F.domes(f'langet_pin{sx}', [(sx * .0162, q, 0) for q in (1.045, 1.11, 1.175)], A(sx, 0, 0), .0036, .0020, 'brass')
    lathe(F, 'butt', (0, -.95, 0), (0, 1, 0), thin(F, [(0, .0012), (.012, .0055), (.050, .0100), (.056, .0165), (.062, .0175), (.090, .0172), (.094, .0160)], 5, 4, 3, 2), 'iron'); F.binding('wrap', -.075, .075, .0158, 'leather', .0062, .5)
def levy_spear(F, v=0):
    crook = lambda s: .007 * np.sin(s * 7) * s; F.shaft('haft', -.85, 1.052 if v == 0 else 1.008, lambda s: .0163 - .0010 * s + .0008 * np.sin(s * 23), 'haft', crook, 1., (300, 10, 4, 2, 2), rough=.030, grips=(0, .60), seed=11 + v)
    if v == 0:                                                          # boar spear: broad leaf and stopping lugs
        socket(F, 'socket', 1.045, 1.155, .0168, .0095, 'forged'); spear_blade(F, 1.140, .210, .031, .0062, 'forged', .34, 9, 9)
        z = np.linspace(-1, 1, F.n(50, 7, 3)); F.sweep('lugs', np.c_[0 * z, 1.092 + .016 * np.abs(z) ** 1.5, z * .056], A(0, 1, 0), np.array([bar_section(.011 * (1 - .35 * abs(q)), .013 * (1 - .45 * abs(q)), F.n(24, 6, 4)) for q in z]), 'forged', last=1)
    elif v == 1:                                                        # hedge bill: a hook, a chopping edge and a spike
        socket(F, 'socket', 1.00, 1.11, .0168, .011, 'forged'); F.blade('blade', 1.09, .20, lambda s: .020 + .026 * np.sin(np.clip(s * 1.25, 0, 1) * np.pi) ** .8 + .004 - .018 * smooth(.8, 1, s), lambda s: .014 - .005 * s, lambda s: .0046 - .0016 * s, 'forged', single=True, bevel=.16, nicks=8, seed=40, steps=(320, 11, 6, 4, 3))
        t = np.linspace(0, 1, F.n(80, 9, 5, 3, 2)); hook = np.c_[0 * t, 1.262 + .070 * np.sin(t * 2.5), .020 + .082 * (1 - np.cos(t * 2.3)) / 1.67]; F.sweep('hook', hook, A(1, 0, 0), np.array([bar_section(.026 * (1 - .9 * q), .0068 * (1 - .75 * q), F.n(24, 6, 4)) for q in t]), 'forged'); F.blade('spike', 1.275, .100, lambda s: .008 * (1 - s) + .0004, lambda s: .008 * (1 - s) + .0004, lambda s: .005 * (1 - .8 * s), 'forged', bevel=.3, steps=(80, 4, 3, 2, 2))
    else:                                                               # a hayfork straightened for war
        socket(F, 'socket', 1.00, 1.10, .0168, .012, 'forged')
        for sx in (1, -1): t = np.linspace(0, 1, F.n(110, 10, 6, 4, 3)); F.sweep(f'tine{sx}', np.c_[0 * t, 1.088 + .262 * t ** 1.1, sx * .044 * np.sin(np.clip(t * 3.1, 0, 1) * np.pi / 2) * (1 + .1 * t)], A(1, 0, 0), np.array([round_section(.0068 * (1 - .82 * q ** 2.2), F.n(20, 6, 4, 3)) for q in t]), 'forged')
    lathe(F, 'butt', (0, -.858, 0), (0, 1, 0), thin(F, [(0, .012), (.003, .0168), (.034, .0178), (.036, .0165)], 4, 3, 2), 'iron', last=1); F.binding('lash', 1.000 if v == 0 else .955, 1.040 if v == 0 else .995, .0160, 'cord', .0034, .8, lambda q: np.c_[0 * q, crook((q + .85) / (1.902 if v == 0 else 1.858))]); F.binding('wrap', -.07, .08, .0163, 'rag' if v else 'cord', .012 if v else .0038, .4 if v else .8)


# ------------------------------------------------------------------ shields
class Board:
    """an outline given by its top and bottom edge over x, its planks and its curve"""
    def __init__(s, half, top, bottom, dish, planks, mid=0.): s.half, s.top, s.bottom, s.dish, s.planks, s.mid = half, top, bottom, dish, planks, mid
    def loop(s, n, inset=0.):
        x = s.half * np.sin(np.linspace(-np.pi / 2, np.pi / 2, 600)); p = np.r_[np.c_[x, s.top(x)], np.c_[x[::-1], s.bottom(x[::-1])]]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1))]; q = np.linspace(0, L[-1], n, endpoint=False); p = np.r_[p, p[:1]]; e = np.stack([np.interp(q, L, p[:, k]) for k in (0, 1)], 1)
        if inset: t = unit(np.roll(e, -1, 0) - np.roll(e, 1, 0)); e = e + np.c_[t[:, 1], -t[:, 0]] * inset
        return e
def lift(b, xy, dz=0.): xy = np.asarray(xy, float); return np.c_[xy, b.dish(xy[:, 0], xy[:, 1]) + dz]
def bowed(b, x, y, e=1e-3): return unit(np.stack([-(b.dish(x + e, y) - b.dish(x - e, y)) / (2 * e), -(b.dish(x, y + e) - b.dish(x, y - e)) / (2 * e), 1 + 0 * x], -1))
def boards(F, b, thick=.009, gap=.0011, seed=0, uneven=.0008):
    """planks standing side by side: separate timbers in the full model, one curved panel in the game"""
    rng = np.random.default_rng(seed); cuts = np.linspace(-b.half, b.half, b.planks + 1); cuts[1:-1] += rng.normal(0, .06, b.planks - 1) * (cuts[1] - cuts[0])
    if F.full:
        t = np.sin(np.linspace(-np.pi / 2, np.pi / 2, 150))
        for q, (x0, x1) in enumerate(zip(cuts, cuts[1:])):
            ends = [0 if q == 0 else gap / 2, 0 if q == b.planks - 1 else gap / 2]; m = 40; f = (np.arange(m) + .5) / m; u = np.r_[f, [1, 1, 1], f[::-1], [0, 0, 0]]; e = np.r_[np.ones(m), [.6, 0, -.6], -np.ones(m), [-.6, 0, .6]]; x = x0 + ends[0] + (x1 - x0 - sum(ends)) * u
            corner = np.minimum(u, 1 - u) * (x1 - x0); e = np.where(np.abs(e) == 1, e * (1 - .22 * np.exp(-corner / .0012)), e); up, dz, cup = rng.normal(0, uneven), rng.uniform(.05, .95), rng.normal(0, .0008); T, B_ = b.top(x), b.bottom(x)
            R = [np.c_[x, (y := np.where(a > 0, B_ + (T - B_) * (a + 1) / 2, B_ + (T - B_) * (a + 1) / 2)), b.dish(x, y) + thick * (e - 1) / 2 + up + cup * (2 * u - 1) ** 2 * 2 - .0012 * smooth(.985, 1, abs(a)) * np.sign(e)] for a in t]
            F.tube(f'plank{q}', R, 'face', plank=dz, face=np.repeat((e > 0).astype(float)[None], len(t), 0), edge=np.array([np.maximum(smooth(.80, 1, abs(a)), smooth(.80, 1, np.abs(x) / b.half)) for a in t]))
        return
    n, k = F.n(0, 11, 7, 4, 2), F.n(0, 13, 9, 5, 5); x = b.half * np.sin(np.linspace(-np.pi / 2, np.pi / 2, k)) * .9995; t = np.sin(np.linspace(-np.pi / 2, np.pi / 2, n)); T, B_ = b.top(x), b.bottom(x); Y = B_ + (T - B_) * (t[:, None] + 1) / 2; X = np.repeat(x[None], n, 0); Z = b.dish(X, Y); hh = b.top(0 * x[:1])[0] - b.bottom(0 * x[:1])[0]
    plan = np.stack([X / (2 * b.half) + .5, (Y - b.mid) / hh + .5], -1); F.sheet('front', np.stack([X, Y, Z], -1), 'face', (2 * b.half, hh), plan=plan); F.sheet('back', np.stack([X, Y, Z - thick], -1), 'face', (2 * b.half, hh), flip=True, plan=plan * [-1, 1] + [1, 0], fine=.62)
def hide_rim(F, b, mat='leather', w=.030, thick=.017, seam='thread'):
    n = F.n(320, 36, 22, 12, 8); e = lift(b, b.loop(n), -.0045); F.sweep('rim', e, A(0, 0, 1), bar_section(w, thick, F.n(28, 6, 4, 3)) , mat, closed=True, fine=.8)
    if F.full:
        for side in (1, -1): p = lift(b, b.loop(400, .0118), .0040 if side > 0 else -.0128); F.stitches(f'seam{side}', np.r_[p, p[:1]], A(0, 0, side), seam, .011, .0078, .0010)
def iron_rim(F, b, pieces, seed=0, w=.024):
    """strips of iron nailed over the edge, some lost"""
    rng = np.random.default_rng(seed); loop = lift(b, b.loop(720), -.0045); n = len(loop)
    for q, (a0, a1) in enumerate(pieces):
        i = np.linspace(a0, a1, F.n(90, 9, 5, 3)) * n; p = np.stack([np.interp(i % n, np.arange(n + 1), np.r_[loop[:, k], loop[:1, k]]) for k in range(3)], 1); F.sweep(f'strip{q}', p, A(0, 0, 1), bar_section(w, .0142, F.n(28, 6, 4)), 'iron', fine=.8, last=1)
        m = max(2, int((a1 - a0) * 17)); j = np.linspace(a0 + .012, a1 - .012, m) * n; g = lift(b, b.loop(720, .0085), .0024); F.domes(f'strip_nail{q}', np.stack([np.interp(j % n, np.arange(n), g[:, k]) for k in range(3)], 1), A(0, 0, 1), .0042, .0024, 'iron')
def boss(F, b, r, h, mat, nail='brass', cone=0., nails=8):
    a = np.linspace(0, np.pi / 2, 14); bowl = [(.005 + h * (np.sin(q) if not cone else (1 - cone) * np.sin(q) + cone * (1 - np.cos(q))), r * .74 * (np.cos(q) if not cone else np.cos(q) ** (1 + cone))) for q in a[:-1]]; z = float(b.dish(np.zeros(1), np.zeros(1))[0])
    drop = z - float(b.dish(A(r), A(0))[0]); prof = [(-drop - .001, r), (-drop + .0016, r * .995), (.0028 - drop * .5, r * .84), (.0042, r * .77)] + bowl; lathe(F, 'boss', (0, 0, z), (0, 0, 1), thin(F, prof, 9, 6, 4, 3), mat, (90, 16, 9, 6, 4), fine=1.2)
    q = np.arange(nails) / nails * TAU + .2; F.domes('boss_nail', np.c_[np.sin(q) * r * .89, np.cos(q) * r * .89, 0 * q + z - drop * .8 + .0018], A(0, 0, 1), .0068, .0044, nail, big=True)
def hand_bar(F, b, thick, half=.17, mat='grip_wood', wrap='leather'):
    x = np.linspace(-1, 1, F.n(120, 9, 5, 3, 2)); z = np.where(np.abs(x) < .36, 0, (b.dish(x * half, 0 * x) - thick - .009) * smooth(.32, .85, np.abs(x))); w = .0155 + .0065 * smooth(.45, .9, np.abs(x)); F.sweep('bar', np.c_[x * half, 0 * x, z], A(0, 0, -1), np.array([round_section(q, F.n(30, 8, 5, 3), 1. - .42 * smooth(.45, .9, abs(a))) for q, a in zip(w, x)]), mat, hand=np.exp(-(x / .45) ** 4), last=2)
    if F.full:                                                          # leather wound where the fist goes
        a = np.linspace(0, 13 * TAU, 13 * 36); t = a / a[-1] * 2 - 1; r = .0168; F.sweep('bar_wrap', np.c_[t * .054, np.cos(a) * r, np.sin(a) * r], np.c_[0 * a, np.cos(a), np.sin(a)], bar_section(.0092, .0026, 14), wrap)
    for sx in (-1, 1): e = sx * half * .90; F.domes(f'bar_nail{sx}', [(e, 0, float(b.dish(A(e), A(0))[0]) + .0010)], A(0, 0, 1), .0062, .0034, 'iron', big=True)
def battens(F, b, thick, heights, half, mat='wood_strip', w=.030):
    for q, y in enumerate(heights):
        x = np.linspace(-half, half, F.n(50, 5, 3)); F.sweep(f'batten{q}', np.c_[x, 0 * x + y, b.dish(x, 0 * x + y) - thick - .0045], A(0, 0, -1), bar_section(w, .010, F.n(28, 4)), mat, last=1, plank=.2 + .5 * q); k = np.linspace(-half * .9, half * .9, 6)
        F.domes(f'clench{q}', np.c_[k, 0 * k + y, b.dish(k, 0 * k + y) - thick - .0092], A(0, 0, -1), .0036, .0014, 'iron'); F.domes(f'batten_nail{q}', np.c_[k, 0 * k + y, b.dish(k, 0 * k + y) + .0006], A(0, 0, 1), .0048, .0026, 'iron')
def arm_strap(F, b, thick, y, half=.075, sag=.075, w=.036, tilt=0.):
    """a loop of leather for the forearm, behind the board"""
    t = np.linspace(0, 1, F.n(80, 9, 5, 3)); x = half * 1.35 * np.cos(np.pi * t); z0 = b.dish(x, 0 * x + y) - thick - .0015; line = np.c_[x, y + tilt * x, z0 - sag * np.sin(np.pi * t) ** .8]; o = np.c_[-np.cos(np.pi * t) * .0 + x / half, 0 * t, -np.sin(np.pi * t) * 1.2 - .02]
    F.sweep('arm_strap', line, unit(o), bar_section(w, .0042, F.n(24, 4)), 'leather', last=1)
    for sx in (-1, 1): F.domes(f'strap_nail{sx}', [(sx * half * 1.30, y + g + tilt * sx * half, float(b.dish(A(sx * half * 1.3), A(y))[0]) + .0010) for g in (-.009, .009)], A(0, 0, 1), .0058, .0034, 'brass')

def warden_round(F, v=0):
    R = .398; c = lambda x: np.sqrt(np.maximum(R * R - x * x, 0)); b = Board(R, c, lambda x: -c(x), lambda x, y: .052 - .048 * (x * x + y * y) / R ** 2, 8); boards(F, b, seed=v); hide_rim(F, b); boss(F, b, .100, .058, 'boss_iron'); hand_bar(F, b, .009, .20); battens(F, b, .009, (.20, -.20), .30)
def warden_kite(F, v=0):
    W, T, D = .305, .415, .635; top = lambda x: T - .115 * np.abs(x / W) ** 2.2 - .0 * x; bottom = lambda x: -D + (D + .16) * np.clip(np.abs(x / W), 0, 1) ** 1.62
    b = Board(W, top, bottom, lambda x, y: .050 - .070 * (x / W) ** 2, 6, (T - D) / 2); boards(F, b, seed=20 + v); hide_rim(F, b, w=.026); hand_bar(F, b, .009, .16); arm_strap(F, b, .009, -.215); battens(F, b, .009, (.24,), .235)
    q = A(-.085, .085); F.domes('stud', np.concatenate([np.c_[q, 0 * q + y, b.dish(q, 0 * q) + .001] for y in (.24,)]), A(0, 0, 1), .0085, .0055, 'brass', big=True)
def levy_round(F, v=0):
    R = .368; rng = np.random.default_rng(60 + v); notch = [(rng.uniform(-.27, .27), rng.uniform(.008, .026), rng.uniform(.004, .014), rng.random() < .75) for _ in range(5 + 2 * v)]
    def edge(x, up):
        y = np.sqrt(np.maximum(R * R - x * x, 0))
        if F.level < 1: y = y + .0022 * np.sin(x * 41 + v) - sum(d * np.clip(1 - np.abs(x - c) / w, 0, 1) for c, d, w, t in notch if t == up)
        return y if up else -y
    b = Board(R, lambda x: edge(x, True), lambda x: edge(x, False), lambda x, y: .050 - .022 * (x * x + y * y) / R ** 2, (6, 5, 7, 6)[v], 0); boards(F, b, .012, .0024, 60 + v, .0016)
    iron_rim(F, b, ([(.02, .16), (.36, .52), (.70, .83)], [(.10, .30), (.60, .74)], [(.0, .12), (.25, .37), (.5, .62), (.75, .87)], [(.42, .62)])[v], v); boss(F, b, .088, .066, 'boss_black', 'iron', .55, 5 + v % 2); hand_bar(F, b, .012, .19, wrap='cord_flat'); battens(F, b, .012, (.19, -.185), .27, w=.044)
def levy_board(F, v=0):
    W, H = .258, .398; f = lambda x: H - .012 * np.sin(x * 9 + v) - .020 * (x / W) ** 2; b = Board(W, f, lambda x: -H + .010 * np.sin(x * 14 + 2 * v), lambda x, y: .046 - .022 * (x / W) ** 2, 5, 0); boards(F, b, .013, .0026, 80 + v, .0018); hand_bar(F, b, .013, .19, wrap='cord_flat'); battens(F, b, .013, (.27, -.27), .235, w=.046)
    for q, y in enumerate((.27, -.27)):                                 # iron straps from a cart, nailed straight through
        x = np.linspace(-W * .985, W * .985, F.n(60, 7, 4, 2)); F.sweep(f'band{q}', np.c_[x, 0 * x + y, b.dish(x, 0 * x) + .0014], A(0, 0, 1), bar_section(.034, .0036, F.n(24, 4)), 'iron', last=2); k = np.linspace(-.88, .88, 7) * W; F.domes(f'band_nail{q}', np.c_[k, 0 * k + y, b.dish(k, 0 * k) + .0032], A(0, 0, 1), .0062, .0040, 'iron', square=True)


# ------------------------------------------------------------------ bows, arrows and quivers
def bow(F, half, brace, wide, deep, recurve, mat, wrap, nock, seed=0, oval=1.):
    """held at the origin, shot toward +z, string at z = -brace. Limbs bend from just outside the grip"""
    t = np.linspace(-1, 1, F.n(260, 23, 13, 7, 5)); a = np.abs(t); bend = smooth(.03, .30, a) * a ** 1.7; z = -(brace + .012 + recurve) * bend / bend.max() + recurve * 2.2 * smooth(.80, 1.02, a) ** 1.4 * .86; k = F.n(36, 8, 5, 4, 3); rng = np.random.default_rng(seed); rough = np.interp(t, np.linspace(-1, 1, 30), rng.normal(0, .02, 30)) if F.full else 0 * t
    w = wide * (1 - .66 * a ** 1.8) * (1 + rough); d = deep * (1 - .58 * a ** 1.5); y = t * half; F.tube('stave', [np.c_[(p := bar_section(2 * q, 2 * e, k))[:, 0], np.repeat(b, k), p[:, 1] * np.where(p[:, 1] < 0, 1.1, .85) + c] for q, e, b, c in zip(w, d, y, z)], mat, hand=np.exp(-(y / .09) ** 4), fine=.9)
    at = lambda q: np.c_[0 * q, np.interp(q, y, z)]; rr = lambda q: np.c_[np.interp(q, y, w), np.interp(q, y, d) * 1.02]; F.binding('grip', -.056, .056, rr, wrap, .0052, .5, at)
    if F.level < 1:
        for sx in (1, -1): F.binding(f'whip{sx}', *sorted((sx * half * .60, sx * half * .60 + sx * .022)), rr, 'thread', .0016, .8, at)
        for sx in (1, -1): e = A(0, sx * half, z[-1] if sx > 0 else z[0]); dr = unit(e - A(0, sx * half * .97, np.interp(sx * half * .97, y, z))); lathe(F, f'nock{sx}', e - dr * .012, dr, thin(F, [(0, w[0] * 1.10), (.004, w[0] * 1.2), (.016, w[0] * .92), (.020, w[0] * 1.02), (.036, .0018)], 4), nock, (24, 6))
    tip = np.interp(half * .985, y, z); n = F.n(80, 5, 3, 3, 2); q = np.linspace(-1, 1, n); F.sweep('string', np.c_[0 * q, q * half * .985, -brace + (tip + brace) * np.abs(q) ** (9 if F.full else 4)], A(1, 0, 0), round_section(.0015, F.n(10, 3, 3)), 'string', last=2)
    F.line = (y, z, half, brace)
    if F.full: F.binding('serving', -.055, .055, .0015, 'thread', .0010, .9, lambda q: np.c_[0 * q, 0 * q - brace])
def drawn(F, reach=.70):
    """the bow just built, now at full draw: the limbs bend, more toward the tips, until the string reaches the nock at z = -reach"""
    y, z, half, brace = F.line; a = np.linspace(0, half, 200); L = half * .985; pulled = []
    def bent(rest, big): t = big * smooth(.04, 1., a / half); d = np.diff(np.c_[a, rest], axis=0); c, s = np.cos(t[1:]), np.sin(t[1:]); return np.r_[[[0, rest[0]]], np.cumsum(np.c_[d[:, 0] * c + d[:, 1] * s, d[:, 1] * c - d[:, 0] * s], 0) + [0, rest[0]]], t
    for f in (1, -1):
        rest = np.interp(a * f, y, z); lo, hi = 0., 2.
        for _ in range(30): m = (lo + hi) / 2; p = bent(rest, m)[0][-1]; lo, hi = (m, hi) if np.hypot(p[0], p[1] + reach) > np.hypot(L, rest[-1] + brace) else (lo, m)
        pulled.append((f, rest, *bent(rest, lo)))
    for p in F.parts:
        v, new = p['v'], p['v'].copy(); q = np.abs(v[:, 1])
        for f, rest, line, t in pulled:
            m = (v[:, 1] >= 0) if f > 0 else (v[:, 1] < 0)
            if p['name'].startswith(('string', 'serving')): g = q / L; new[m] = np.c_[v[:, 0], f * g * line[-1, 0], -reach + g * (line[-1, 1] + reach) + v[:, 2] + brace - (rest[-1] + brace) * g ** 4][m]
            else: Y, Z, w = (np.interp(q, a, k) for k in (line[:, 0], line[:, 1], t)); off, past = v[:, 2] - np.interp(q, a, rest), np.maximum(q - half, 0); new[m] = np.c_[v[:, 0], f * (Y + off * np.sin(w) + past * np.cos(w)), Z + off * np.cos(w) - past * np.sin(w)][m]
        p['v'] = new
def warden_bow(F, v=0): bow(F, .90, .170, .0165, .0150, (0., .018)[v], 'yew', 'leather', 'horn', v)
def levy_bow(F, v=0): bow(F, .725, .170, (.0195, .0175)[v], .0125, (.030, .046)[v], 'hill_ash', ('rag', 'cord')[v], 'horn', 5 + v)
def arrow(F, v=0, base=A(0, 0, 0), roll=0., only_tail=False, tag=''):
    """nock at the origin, point along +y; v 0 has a narrow point, 1 a broad one"""
    L = .20 if only_tail else .728; y = np.linspace(0, L, F.n(30, 3, 2)); k = F.n(16, 5, 3, 3); F.sweep(tag + 'shaft', base + np.c_[0 * y, y, 0 * y], A(0, 0, 1), round_section(.0042, k), 'arrow_wood', fine=.7)
    n = F.n(26, 4, 3, 2); t = np.linspace(0, 1, n); m = F.n(8, 2); rng = np.random.default_rng(int(roll * 100) + 3)
    for q in range(3 if F.level < 2 else 2):                            # goose feather, a little ragged
        a = roll + q * TAU / (3 if F.level < 2 else 4); d = A(np.sin(a), 0, np.cos(a)); h = .0135 * smooth(0, .10, t) * (1 - .82 * t ** 1.8); h = h * (1 + (rng.normal(0, .07, n) if F.full else 0)); r = np.linspace(0, 1, m); s = np.cross(d, A(0, 1, 0)); P = base + A(0, .024, 0) + d * (.0036 + h[:, None] * r)[..., None] + A(0, 1, 0) * (t[:, None] * .125 - .014 * r)[..., None] + s * (.0016 * r ** 2 * np.sin(t[:, None] * 9 + q))[..., None]
        F.sheet(f'{tag}vane{q}', P, 'feather', fine=1.4, both=True)
    if only_tail: return
    if v == 0: lathe(F, 'point', base + A(0, .706, 0), (0, 1, 0), thin(F, [(0, .0052), (.018, .0046), (.024, .0056), (.056, .0006)], 3, 2), 'forged', (20, 4, 3))
    else: lathe(F, 'point', base + A(0, .706, 0), (0, 1, 0), thin(F, [(0, .0052), (.022, .0040)], 2), 'forged', (20, 4, 3)); F.blade('barb', .718, .045, lambda s: .0125 * (1 - s) ** .8 + .0002, lambda s: .0125 * (1 - s) ** .8 + .0002, lambda s: .0014 * (1 - .6 * s), 'forged', bevel=.3, steps=(60, 4, 3, 2))
def quiver(F, v=0, levy=False):
    """hangs at the right hip, mouth up; the belt meets it at the origin"""
    c = A(-.052, 0, 0); y0, y1 = (-.40, .125) if not levy else (-.36, .11); n = F.n(150, 6, 4, 3, 2); y = np.linspace(y0, y1, n); t = (y - y0) / (y1 - y0); k = F.n(80, 12, 8, 5, 4); a = np.arange(k) / k * TAU; r = .038 + .016 * t ** .8; r = r * np.where(t < .03, .82, 1); fold = (1 + (.035 * np.sin(a * 3 + 5)[None] * (1 + np.sin(t * 9))[:, None] + .03 * np.sin(a * 7)[None] * np.sin(t * 17 + 1)[:, None] if levy and F.full else 0)) * r[:, None]
    F.tube('case', np.stack([c[0] + np.cos(a) * fold * .80, np.repeat(y[:, None], k, 1), c[2] + np.sin(a) * fold * 1.12], -1), 'canvas' if levy else 'leather')
    ring = lambda q, dy, g=1.: np.stack([c[0] + np.cos(q) * (.038 + .016 * ((dy - y0) / (y1 - y0)) ** .8) * .80 * g, 0 * q + dy, np.sin(q) * (.038 + .016 * ((dy - y0) / (y1 - y0)) ** .8) * 1.12 * g], 1); q = np.arange(F.n(80, 12, 8)) / F.n(80, 12, 8) * TAU; o = np.c_[np.cos(q), 0 * q, np.sin(q)]
    for i, (dy, w, m) in enumerate(((y1 - .003, .016, 'brass' if not levy else 'cord_flat'), (.0, .026, 'leather'), (y0 + .035, .020, 'brass' if not levy else 'leather'))): F.sweep(f'band{i}', ring(q, dy, 1.015), o, bar_section(w, .0045, F.n(20, 4)), m, closed=True, last=1)
    if F.full: s = np.linspace(y0 + .05, y1 - .02, 200); F.stitches('seam', np.concatenate([ring(np.array([0.35]), d, 1.01) for d in s]), A(1, 0, .35), 'thread', .010, .007, .0009)
    x = np.linspace(-1, 1, F.n(50, 5, 3)); F.sweep('hanger', np.c_[-.004 + .006 * (1 - x ** 2), .016 + .028 * x, .030 * x], A(1, 0, 0), bar_section(.022, .0035, F.n(20, 4)), 'leather', last=1); rng = np.random.default_rng(3 + v)
    for i in range(F.n(15, 11, 7, 4, 3)): g = rng.random() * TAU; rad = np.sqrt(rng.random()) * .7; tail(F, c + A(np.cos(g) * .040 * rad, y1 - .05, np.sin(g) * .056 * rad), rng.uniform(.165, .225), rng.normal(0, .05, 2), rng.random() * 6, f'a{i}_')
def tail(F, foot, up, lean, roll, tag):
    """the feathered end of an arrow standing in a quiver, nock up"""
    G = Forge(F.level); arrow(G, 0, A(0, 0, 0), roll, True, tag); y = unit(A(lean[0], 1, lean[1])); x = unit(np.cross(y, A(0, 0, 1))); z = np.cross(x, y); R = np.stack([x, -y, -z], 0)
    for p in G.parts: p['v'] = p['v'] @ R + foot + y * up; F.parts.append(p)
def warden_quiver(F, v=0): quiver(F, v)
def levy_quiver(F, v=0): quiver(F, v, True)


# ------------------------------------------------------------------ horns, banners and standards
def horn(F, v=0, levy=False):
    """a war horn, mouthpiece at the origin side, bell forward (+z) and up"""
    n = F.n(220, 14, 8, 5); t = np.linspace(0, 1, n); a = -.45 + t * (2.05 if not levy else 1.5); R = .235 if not levy else .19; line = np.c_[.035 * np.sin(t * 2.2) * (1 if levy else .3), R * (1 - np.cos(a)) , R * np.sin(a) + .10]; line -= line[0]; r = .0080 + (.043 if not levy else .040) * t ** 1.55; rng = np.random.default_rng(v); r = r * (1 + (np.interp(t, np.linspace(0, 1, 40), rng.normal(0, .012, 40)) if F.full else 0)); k = F.n(48, 10, 7, 5)
    F.sweep('horn', line, A(1, 0, 0), np.array([round_section(q, k, .93) for q in r]), 'horn', caps=False)
    inner = line[::-1][: max(3, n // 3)]; F.sweep('bore', inner, A(1, 0, 0), np.array([round_section(q * .90, k, .93)[::-1] for q in r[::-1][: len(inner)]]), 'horn', last=1, inside=True); F.sweep('lip', np.array([line[-1] - (line[-1] - line[-2]) * .4, line[-1] + unit(line[-1] - line[-2]) * .002]), A(1, 0, 0), round_section(r[-1] * .97, k, .93), 'horn', last=2)
    m = 'iron' if levy else 'brass'
    for i, (c, w) in enumerate(((.012, .012), (.42, .010), (.70, .008), (.965, .022)) if not levy else ((.02, .010), (.60, .007))):
        g = np.linspace(-1, 1, F.n(24, 3, 2)) * w + 0; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; s = np.clip(c * L[-1] + g, 0, L[-1]); P = np.stack([np.interp(s, L, line[:, j]) for j in range(3)], 1); rr = np.interp(s, L, r); F.sweep(f'mount{i}', P, A(1, 0, 0), np.array([round_section(q * 1.03 + .0018 + (.0012 * np.cos(h / w * 9) if F.full else 0), k, .93) for q, h in zip(rr, g)]), m, last=2)
    i0, i1 = int(n * .10), int(n * .72); c = np.linspace(0, 1, F.n(120, 9, 5)); p0, p1 = line[i0], line[i1]; F.sweep('sling', p0 + (p1 - p0) * c[:, None] + A(0, -1, 0) * (.17 * np.sin(np.pi * c) ** .8)[:, None], A(1, 0, 0), bar_section(.012, .003, F.n(16, 4)), 'cord_flat' if levy else 'leather', last=1)
def warden_horn(F, v=0): horn(F, v)
def levy_horn(F, v=0): horn(F, v, True)
def cloth(F, name, w, h, folds, mat, mid=0., hem=None):
    """a hanging or flying cloth: folds(u, v) -> point, u across 0..1, v down 0..1; its texture is laid flat"""
    n, k = F.n(260, 20, 10, 5, 3), F.n(200, 14, 8, 5, 3); u, v = np.meshgrid(np.linspace(0, 1, k), np.linspace(0, 1, n)); v = v * (hem(u) if hem else 1); P = folds(u, v); F.sheet(name, P, mat, (w, h), plan=np.stack([u, 1 - v], -1), flip=True, fine=.5)
def spear_finial(F, y, s, mat):
    """a leaf blade at the head of a banner pole"""
    socket(F, 'head_socket', y - .05, y + .07, .0175, .0105, mat); n = len(F.parts); spear_blade(F, y + .055, .16 * s, .020 * s, .0062, mat, .32, 72, 5); F.parts[n]['name'] = 'head_blade'; moved(F, n, np.array([[0., 0, 1], [0, 1, 0], [-1, 0, 0]]))      # its flat faces the way the cloth does
def warden_banner(F, v=0):
    """the pole is held at the origin. 0 a company's hanging banner, 1 the army standard"""
    top = (2.35, 3.0)[v]; W, H = ((.72, 1.45), (1.10, 2.10))[v]; F.shaft('haft', -1.0, top, lambda s: .0175 - .0015 * s, 'haft', None, 1., (260, 8, 4, 2, 2), grips=(0, .5), seed=71); lathe(F, 'butt', (0, -1.06, 0), (0, 1, 0), thin(F, [(0, .002), (.05, .012), (.056, .0185), (.12, .0185)], 4, 3, 2), 'iron'); spear_finial(F, top, (1., 1.35)[v], 'steel'); y = top - .10; zb = .030
    x = np.linspace(-1, 1, F.n(60, 5, 3, 2)); F.sweep('yard', np.c_[x * (W / 2 + .05), y + .006 * x ** 2, 0 * x + zb], A(0, 1, 0), round_section(.0115, F.n(24, 6, 4)), 'haft', plank=.4)
    for sx in (1, -1): lathe(F, f'yard_end{sx}', (sx * (W / 2 + .045), y + .006, zb), (sx, 0, 0), thin(F, [(0, .013), (.004, .0165), (.016, .0175), (.026, .012), (.030, .003)], 4, 3), 'brass', last=1)
    F.binding('yard_lash', y - .022, y + .022, .018, 'cord', .0042); rng = np.random.default_rng(8 + v); ph = rng.random(6) * 6
    def fall(u, q): g = q ** .75; z = zb + .014 + .018 * np.sin(u * 17 + ph[0]) * (1 - .6 * q) * .6 + g * (.075 * np.sin(u * 10.5 + ph[1] + q * 1.1 + .5 * np.sin(q * 3)) + .034 * np.sin(u * 23 + ph[2] - q * 2.0 + 1.2 * u)) + .05 * q ** 2 * np.sin(q * 3 + ph[3]); X = (u - .5) * W * (1 - .10 * g); rest = .024 - 6. * np.maximum(np.abs(X) - .02, 0) ** 1.2; z = np.log(np.exp(z / .008) + np.exp(rest / .008)) * .008; return np.stack([X + .010 * g * np.sin(q * 6 + ph[4]), y - .014 - q * H * (1 - .012 * np.sin(u * 3.1)) - .010 * np.abs(np.sin(u * np.pi * 7)) * (1 - q) ** 6, z], -1)
    cloth(F, 'cloth', W, H, fall, 'cloth')
    if F.level < 1:
        for i in range(8): c = (i / 7 - .5) * (W - .05); a = np.linspace(0, TAU, F.n(40, 8), endpoint=False); F.sweep(f'loop{i}', np.c_[0 * a + c, y - .004 + np.cos(a) * .020, zb + np.sin(a) * .0150], np.c_[0 * a, np.cos(a), np.sin(a)], bar_section(.030, .0024, F.n(14, 4)), 'cloth_plain', closed=True)
def levy_banner(F, v=0):
    """a flag tied to a crooked pole: 0 a company's, 1 a lord's"""
    top = (2.45, 3.05)[v]; W, H = ((1.25, .85), (1.75, 1.20))[v]; crook = lambda s: .016 * np.sin(s * 6.) * s; F.shaft('haft', -1.0, top, lambda s: .0185 - .0025 * s + .0009 * np.sin(s * 31), 'haft', crook, 1., (300, 12, 6, 3, 2), rough=.035, grips=(0, .5), seed=81 + v); rng = np.random.default_rng(18 + v); ph = rng.random(8) * 6; Y = top - (.12, .42)[v]; z0 = crook(.95)
    def fly(u, q): sag = .42 * u ** 1.5; x = .012 + W * (u * (1 - .10 * u)) * .93; return np.stack([x, Y - q * H * (1 - .05 * u) - sag * W * .42 - .03 * u * np.sin(u * 7 + ph[0]), z0 + u ** .8 * (.13 * np.sin(u * 9.5 + q * 1.6 + ph[1]) + .050 * np.sin(u * 19 - q * 3.0 + ph[2] + np.sin(q * 4))) + .012 * np.sin(q * 15 + ph[3]) * u], -1)
    cloth(F, 'cloth', W, H, fly, 'cloth')
    for i in range(5): c = Y - (i + .5) / 5 * H; F.binding(f'tie{i}', c - .010, c + .010, .0172, 'cord', .0042, .8, lambda q: np.c_[0 * q, 0 * q + z0])
    spear_finial(F, top, (.9, 1.5)[v], 'forged')
def levy_maul(F, v=0):
    """a fencing mallet bound in iron, for men with nothing better"""
    F.shaft('haft', -.17, .60, lambda s: .0150 + .0020 * smooth(.1, 0, s), 'haft', None, 1.12, (220, 7, 4, 2, 2), grips=(0,), seed=44); p = [(-.085, .046), (-.080, .054), (0, .0585), (.080, .054), (.085, .046)]; lathe(F, 'head', (0, .535, 0), (0, 0, 1), thin(F, p, 5, 4, 3, 2), 'grip_wood', (60, 10, 7, 5, 4), plank=.3)
    for sx in (1, -1): lathe(F, f'hoop{sx}', (0, .535, sx * .061), (0, 0, 1), thin(F, [(-.012, .0545), (-.011, .0595), (.011, .0580), (.012, .0530)], 4, 3), 'iron', (60, 10, 7), last=1); F.domes(f'stud{sx}', [(np.cos(a) * .026, .535 + np.sin(a) * .026, sx * .0852) for a in np.arange(5) * TAU / 5], A(0, 0, sx), .0085, .0060, 'iron', square=True)
    F.binding('wrap', -.06, .06, lambda y: np.c_[0 * y + .0152, 0 * y + .0170], 'rag', .012, .4)

# ------------------------------------------------------------------ the eight playable characters' own arms
def moved(F, start, turn=None, by=(0, 0, 0)):
    """shift (and turn) everything added since part number start"""
    for p in F.parts[start:]: p['v'] = (p['v'] @ np.asarray(turn).T if turn is not None else p['v']) + np.asarray(by, float)
def round_board(F, R, planks, thick, curve, seed, gap=.0011, uneven=.0008): c = lambda x: np.sqrt(np.maximum(R * R - x * x, 0)); b = Board(R, c, lambda x: -c(x), curve, planks); boards(F, b, thick, gap, seed, uneven); return b
def dustin_sword(F, v=0):
    """Lord Roderick Dustin: an old, broad northern sword with a plain iron hilt"""
    tip = .86; w = lambda s: (.0325 - .006 * s) * np.clip(1 - np.clip((s - tip) / (1 - tip), 0, 1) ** 1.35, 0, 1); F.blade('blade', .068, .78, w, w, lambda s: (.0038 - .0014 * s) * (1 - .8 * smooth(.92, 1, s)), 'forged', fuller=(0, .50, .0014, .66), nicks=26, seed=107, tip=tip, bevel=.20); z = np.linspace(-1, 1, F.n(60, 7, 4, 2)); F.sweep('guard', np.c_[0 * z, .062 + .010 * np.abs(z) ** 3, z * .080], A(0, 1, 0), np.array([bar_section(.021 - .005 * abs(q), .0130, F.n(28, 6, 4)) for q in z]), 'iron', last=2); wound_grip(F, -.056, .055, .0142, 'leather', .0060)
    lathe(F, 'pommel', (0, -.070, 0), (0, 1, 0), thin(F, [(-.020, .004), (-.016, .0135), (-.006, .0205), (.004, .0215), (.011, .0185), (.013, .012)], 6, 4, 3, 2), 'iron', k=(48, 12, 8, 5, 4))
def dustin_shield(F, v=0):
    """a battered round shield, iron all round its edge"""
    R = .405; b = round_board(F, R, 6, .013, lambda x, y: .052 - .026 * (x * x + y * y) / R ** 2, 108, .0022, .0014); iron_rim(F, b, [(.005, .245), (.255, .495), (.505, .745), (.755, .995)], 108, .034); boss(F, b, .094, .062, 'boss_black', 'iron', .35, 6); hand_bar(F, b, .013, .20, wrap='cord_flat'); battens(F, b, .013, (.21, -.21), .30, w=.046)
def long_blade(F, L, wide, narrow, fuller, seed, nicks, mat='smoky'): tip = .91; w = lambda s: wide * (1 - narrow * s ** 1.5) * tapered_tip(s, tip); F.blade('blade', .072, L, w, w, lambda s: .0031 * (1 - .42 * s) * (.12 + .88 * tapered_tip(s, tip, .8)), mat, fuller=fuller, nicks=nicks, seed=seed, tip=tip)
def vigilance(F, v=0):
    """Lord Ormund Hightower's Vigilance: dark, rippled steel. The guard's ends and the pommel are little stepped towers"""
    long_blade(F, .85, .0268, .38, (0, .24, .0016, .62), 101, 3); cross_guard(F, .065, .106, .0060, 'silvered', .004, 1.1); wound_grip(F, -.053, .058, lambda y: .0134 + .0022 * np.cos((y - .003) / .115 * np.pi), 'grey_leather', .0040, (-.045, -.02, .028, .050))
    steps = lambda s: [(0, .0100 * s), (.006 * s, .0165 * s), (.010 * s, .0165 * s), (.011 * s, .0140 * s), (.024 * s, .0132 * s), (.0245 * s, .0152 * s), (.028 * s, .0152 * s), (.029 * s, .0110 * s), (.040 * s, .0104 * s), (.0405 * s, .0126 * s), (.044 * s, .0126 * s), (.045 * s, .0060 * s), (.047 * s, .0015 * s)]
    lathe(F, 'pommel', (0, -.056, 0), (0, -1, 0), thin(F, steps(1.), 13, 5, 3, 2), 'silvered', k=(8, 8, 8, 5, 4))
    if F.level < 1: [lathe(F, f'end{sx}', (0, .068, sx * .101), (0, 0, sx), thin(F, steps(.55), 7), 'silvered', k=(8, 8)) for sx in (1, -1)]; F.domes('flame', [(sx * .0085, .066, 0) for sx in (1, -1)], [(1, 0, 0), (-1, 0, 0)], .0055, .0030, 'copper')
def orphan_maker(F, v=0):
    """Ser Jon Roxton's Orphan-Maker: a hand-and-a-half sword of dark, rippled steel, gold rings about the hilt"""
    long_blade(F, .94, .0272, .46, (0, .30, .0016, .46), 111, 2); cross_guard(F, .065, .122, .0056, 'silvered', -.014, 1.3); wound_grip(F, -.118, .058, lambda y: .0136 + .0018 * np.cos((y + .03) / .18 * np.pi), 'blue_leather', .0040, (-.03,))
    for q, y in enumerate((-.116, -.030, .055)): lathe(F, f'ring{q}', (0, y, 0), (0, 1, 0), [(-.0035, .0165), (-.002, .0190), (.002, .0190), (.0035, .0165)], 'brass', (48, 12, 6), last=1)
    a = np.linspace(0, TAU, F.n(90, 14, 8, 5, 4), endpoint=False); [F.sweep(f'pommel{q}', np.c_[np.sin(a) * .0165 * abs(q), -.143 + np.cos(a) * .0165, np.sin(a) * .0165 * (1 - abs(q))], np.c_[np.sin(a) * abs(q), np.cos(a), np.sin(a) * (1 - abs(q))], round_section(.0050, F.n(18, 6, 4, 3)), 'brass', closed=True) for q in (0, 1)]
def bryndon_axe(F, v=0):
    """Ser Bryndon Hightower's longaxe, for two hands: right at the origin, left from 0.35 to 0.45 m up the shaft"""
    r = lambda s: .0158 + .0014 * smooth(.08, 0, s) + .0008 * smooth(.9, 1, s); T = 1.76; F.shaft('haft', -.42, 1.34, r, 'ash_dark', None, 1.16, (300, 9, 5, 3, 2), grips=(0, .40), seed=110); axe_head(F, 1.250, 0., .185, .092, .150, 'steel', .0225, .026, .022, .032, .80, 110); rr = lambda q: np.c_[r((q + .42) / T), r((q + .42) / T) * 1.16]
    k = np.linspace(0, 1, F.n(40, 5, 3, 2)); F.sweep('back_spike', np.c_[0 * k, 1.253 - .010 * k ** 1.6, -.030 - .085 * k], A(1, 0, 0), np.array([bar_section(.032 * (1 - .93 * q), .026 * (1 - .92 * q), F.n(24, 6, 4, 3)) for q in k]), 'steel'); F.blade('top_spike', 1.335, .150, lambda s: .0100 * (1 - s) + .0004, lambda s: .0100 * (1 - s) + .0004, lambda s: .0070 * (1 - .9 * s), 'steel', bevel=.3, steps=(80, 5, 3, 2)); lathe(F, 'top', (0, 1.300, 0), (0, 1, 0), thin(F, [(0, .0185), (.030, .0185), (.045, .0110)], 3, 2), 'steel', (40, 8, 6), last=1)
    for sx in (1, -1): y = np.linspace(.78, 1.21, F.n(50, 3)); F.sweep(f'langet{sx}', np.c_[0 * y + sx * .0168, y, 0 * y], A(sx, 0, 0), np.array([bar_section(.016 * (1 - .5 * smooth(.81, .78, q)), .0036, F.n(20, 4)) for q in y]), 'steel', last=1); F.domes(f'langet_pin{sx}', [(sx * .0186, q, 0) for q in (.82, .94, 1.06, 1.17)], A(sx, 0, 0), .0044, .0026, 'brass')
    F.binding('wrap', -.10, .10, rr, 'grey_leather', .0075, .4); F.binding('wrap2', .30, .50, rr, 'grey_leather', .0075, .4); F.binding('tie', .70, .74, rr, 'green_cord', .0040, .8); lathe(F, 'butt', (0, -.455, 0), (0, 1, 0), thin(F, [(0, .003), (.022, .012), (.028, .0185), (.055, .0180)], 4, 3, 2), 'steel')
def rivers_bow(F, v=0):
    """Red Robb Rivers's longbow: dark-stringed yew with raven feathers and a scarlet binding"""
    bow(F, .95, .170, .0172, .0158, .004, 'yew', 'leather', 'horn', 104); [F.binding(f'tape{q}', a, b, lambda y: np.c_[0 * y + .0172, 0 * y + .0156], 'scarlet_cord', .0032, .8, lambda q: np.c_[0 * q, 0 * q - .004]) for q, (a, b) in enumerate(((.060, .078), (-.078, -.060)))]; charm(F, (.0, -.20, -.008), 3, 1.05)
def vyne_bow(F, v=0):
    """Harlon Vyne's longbow: the Hightower archers' pattern, bound in grey and green"""
    bow(F, .94, .170, .0168, .0152, .010, 'yew', 'grey_leather', 'horn', 105); [F.binding(f'tape{q}', a, b, lambda y: np.c_[0 * y + .0168, 0 * y + .0150], 'green_cord', .0032, .8, lambda q: np.c_[0 * q, 0 * q - .005]) for q, (a, b) in enumerate(((.060, .086), (-.086, -.060)))]
def charm(F, at, count, size):
    n = len(F.parts)
    for i in range(count):
        s = np.linspace(0, 1, F.n(40, 5, 3, 2)); u = np.linspace(-1, 1, F.n(13, 3, 2)); w = .013 * size * np.sin(np.pi * np.clip(s * .93 + .07, 0, 1)) ** .6; y = -.035 - (.10 + .015 * i) * size * s; F.sheet(f'plume{i}', np.stack([(.014 + .020 * s ** 2)[:, None] + .004 * u ** 2, np.repeat(y[:, None], len(u), 1) - .010 * np.abs(u), w[:, None] * u + ((i - (count - 1) / 2) * (.006 + .045 * s))[:, None]], -1), 'plume', fine=1.4, last=2, both=True); F.sweep(f'thong{i}', [(.012, .004, 0), (.016, -.02, (i - 1) * .004), (.0145, -.040, (i - (count - 1) / 2) * .007)], A(1, 0, 0), round_section(.0013, F.n(8, 3)), 'leather', last=0)
    moved(F, n, by=at)
def hugh_hammer(F, v=0):
    """Hugh Hammer's warhammer: a smith's work and too heavy for most men. A square striking face, a stout spike behind"""
    r = lambda s: .0175 + .0020 * smooth(.08, 0, s); F.shaft('haft', -.24, .80, r, 'ash_dark', None, 1.14, (260, 8, 5, 3, 2), grips=(0, .30), seed=112); rr = lambda q: np.c_[r((q + .24) / 1.04), r((q + .24) / 1.04) * 1.14]; Y = .735
    prof = [(-.052, .040, .042), (-.040, .046, .049), (.030, .046, .049), (.046, .033, .036), (.060, .036, .040), (.110, .043, .047), (.128, .048, .052), (.134, .048, .052), (.139, .043, .047)]; m = (9, 9, 5, 3, 2)[F.level + 1]
    if F.full: p = np.array(prof); q = np.linspace(0, 1, 90); prof = np.c_[[np.interp(q, np.linspace(0, 1, len(p)), p[:, i]) for i in range(3)]].T
    else: prof = [prof[i] for i in np.unique(np.linspace(0, len(prof) - 1, m).round().astype(int))]
    k = F.n(64, 12, 8, 4); F.tube('head', [np.c_[(s := bar_section(2 * a, 2 * b, k))[:, 0], Y + s[:, 1], np.repeat(z, k)] for z, a, b in prof], 'forged', fine=1.3, edge=np.array([np.repeat(float(z > .127), k) for z, _, _ in prof]))
    t = np.linspace(0, 1, F.n(60, 6, 4, 2)); F.sweep('back_spike', np.c_[0 * t, Y - .030 * t ** 2, -.048 - .120 * t], A(1, 0, 0), np.array([bar_section(.056 * (1 - .95 * q ** .9), .056 * (1 - .95 * q ** .9), F.n(32, 6, 4, 3)) for q in t]), 'forged')
    for sx in (1, -1): y = np.linspace(.42, .69, F.n(50, 3)); F.sweep(f'strap{sx}', np.c_[0 * y + sx * .0188, y, 0 * y], A(sx, 0, 0), bar_section(.022, .0048, F.n(20, 4)), 'iron', last=1); F.domes(f'strap_pin{sx}', [(sx * .0212, q, 0) for q in (.45, .55, .65)], A(sx, 0, 0), .0062, .0040, 'iron')
    F.binding('wrap', -.12, .10, rr, 'leather', .0100, .36); F.binding('wrap2', .24, .37, rr, 'leather', .0100, .36); lathe(F, 'cap', (0, .795, 0), (0, 1, 0), thin(F, [(-.012, .024), (.004, .024), (.012, .015), (.014, .004)], 4, 3, 2), 'iron', last=2); lathe(F, 'butt', (0, -.262, 0), (0, 1, 0), thin(F, [(0, .010), (.004, .0225), (.030, .0225), (.034, .0200)], 4, 3, 2), 'iron')
def daeron_sword(F, v=0):
    """Prince Daeron: a slim rider's sword, blue-black at the hilt with copper wings for a guard"""
    long_blade(F, .80, .0225, .40, (0, .26, .0015, .60), 113, 2, 'steel')
    for sx in (1, -1):
        t = np.linspace(0, 1, F.n(70, 8, 4, 2)); F.sweep(f'wing{sx}', np.c_[0 * t, .064 + .030 * t ** 2.2, sx * (.004 + .092 * t)], A(1, 0, 0), np.array([bar_section(.0135 * (1 - .75 * q ** 1.5), .0110 * (1 - .55 * q), F.n(24, 6, 4)) for q in t]), 'copper', last=2)
        if F.level < 1: [F.sweep(f'rib{sx}{i}', np.c_[0 * t, .062 - (.010 + .004 * i) * np.sin(t * 1.6), sx * (.014 + .016 * i + .030 * t)], A(1, 0, 0), np.array([bar_section(.0062 * (1 - .85 * q), .0070 * (1 - .6 * q), F.n(16, 4)) for q in t]), 'copper') for i in range(3)]
    wound_grip(F, -.053, .056, lambda y: .0128 + .0020 * np.cos((y - .003) / .115 * np.pi), 'blue_leather', .0034, (-.045, .048)); lathe(F, 'pommel', (0, -.056, 0), (0, -1, 0), thin(F, [(0, .0105), (.003, .0150), (.010, .0165), (.020, .0135), (.034, .0070), (.044, .0012)], 6, 4, 3, 2), 'copper', k=(48, 10, 6, 4, 4))
def pate_spear(F, v=0):
    """Ser Pate of Longleaf's spear: a knight's, long in the blade, on a dark ash shaft"""
    F.shaft('haft', -.95, 1.13, lambda s: .0164 - .0010 * s, 'ash_dark', None, 1., (420, 9, 4, 2, 2), grips=(0, .62), seed=109); socket(F, 'socket', 1.11, 1.23, .0164, .0092, 'steel'); spear_blade(F, 1.215, .300, .0245, .0068, 'steel', .20, 109, 9); z = np.linspace(-1, 1, F.n(50, 7, 3)); F.sweep('wings', np.c_[0 * z, 1.172 + .020 * np.abs(z) ** 1.6, z * .052], A(1, 0, 0), np.array([bar_section(.017 * (1 - .60 * abs(q)), .0100 * (1 - .4 * abs(q)), F.n(22, 6, 4)) for q in z]), 'steel', last=2)
    for sx in (1, -1): y = np.linspace(.90, 1.115, F.n(40, 3)); F.sweep(f'langet{sx}', np.c_[0 * y + sx * .0156, y, 0 * y], A(sx, 0, 0), bar_section(.0135, .0034, F.n(20, 4)), 'steel', last=0); F.domes(f'langet_pin{sx}', [(sx * .0174, q, 0) for q in (.92, 1.0, 1.08)], A(sx, 0, 0), .0038, .0022, 'brass')
    F.binding('lash', .80, .87, .0156, 'red_cord', .0036); F.binding('wrap', -.09, .09, .0164, 'leather', .0075, .4); lathe(F, 'butt', (0, -.985, 0), (0, 1, 0), thin(F, [(0, .003), (.030, .013), (.036, .0178), (.066, .0172)], 4, 3, 2), 'steel')
def levy_mace(F, v=0):
    """an iron-spiked mace, as the northmen carry"""
    F.shaft('haft', -.17, .50, lambda s: .0152 + .0022 * smooth(.1, 0, s) + .0040 * smooth(.7, 1, s), 'haft', None, 1.10, (220, 7, 4, 2, 2), grips=(0,), seed=45 + v); Y = .505; lathe(F, 'head', (0, Y, 0), (0, 1, 0), thin(F, [(-.052, .021), (-.048, .027), (-.030, .037), (0, .043), (.030, .037), (.046, .022), (.050, .004)], 7, 5, 4, 3), 'forged', (60, 12, 8, 6, 5))
    rows = ((-.026, 6, .5, -.45), (.004, 6, 0., 0.), (.030, 5, .3, .65)) if F.level < 2 else ((.002, 6, 0., 0.),); q = 0
    for h, n, off, up in rows:
        for i in range(n): a = (i + off) / n * TAU; d = unit(A(np.sin(a), up, np.cos(a))); base = A(0, Y + h, 0) + d * A(1, 0, 1) * .030 + A(0, d[1] * .006, 0); lathe(F, f'spike{q}', base, d, thin(F, [(0, .0090), (.010, .0080), (.0385, .0006)], 3, 2), 'forged', (14, 5, 4, 3, 3), last=2); q += 1
    F.binding('wrap', -.075, .06, lambda y: np.c_[0 * y + .0156, 0 * y + .0172], ('leather', 'rag')[v], (.0085, .012)[v], .4); lathe(F, 'collar', (0, .452, 0), (0, 1, 0), thin(F, [(-.010, .0185), (-.006, .0225), (.004, .0225), (.008, .0205)], 4, 3), 'iron', last=1)

ITEMS = dict(warden_sword=(warden_sword, 3), levy_blade=(levy_blade, 3), levy_axe=(levy_axe, 3), levy_maul=(levy_maul, 1), levy_mace=(levy_mace, 2), warden_spear=(warden_spear, 2), levy_spear=(levy_spear, 3), warden_round=(warden_round, 4), warden_kite=(warden_kite, 4), levy_round=(levy_round, 4), levy_board=(levy_board, 4),
             warden_bow=(warden_bow, 2), levy_bow=(levy_bow, 2), arrow=(arrow, 2), warden_quiver=(warden_quiver, 1), levy_quiver=(levy_quiver, 1), warden_horn=(warden_horn, 1), levy_horn=(levy_horn, 1), warden_banner=(warden_banner, 2), levy_banner=(levy_banner, 2),
             dustin_sword=(dustin_sword, 1), dustin_shield=(dustin_shield, 1), vigilance=(vigilance, 1), bryndon_axe=(bryndon_axe, 1), rivers_bow=(rivers_bow, 1), hugh_hammer=(hugh_hammer, 1), daeron_sword=(daeron_sword, 1), pate_spear=(pate_spear, 1), vyne_bow=(vyne_bow, 1), orphan_maker=(orphan_maker, 1))
