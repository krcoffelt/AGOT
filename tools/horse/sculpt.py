"""Our own horse, sculpted from anatomy: profiles for trunk, neck, head and legs, then muscle, bone and tendon on top.

Everything is a signed distance in metres (negative inside), left half only (x >= 0), Y up, facing +Z.
A destrier of 16 hands: withers 1.62 m, girth .75 m deep, head .64 m long, neck carried high.
`field(x, y, z)` works on any arrays that broadcast together, so the same sculpture gives the mesh and its normal map.
"""
import numpy as np

A = np.array


def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def smax(a, b, k): return -smin(-a, -b, k)


class Loft:
    """Sections are lines in the side view: front (or top) point, back (or bottom) point, then the middle's x, the half
    width, where the widest point lies from front to back, and how square the front and back halves are."""
    def __init__(s, rows, n=240):
        r = A([[*a, *b, xc, hw, mid, pf, pb] for a, b, xc, hw, mid, pf, pb in rows], float); d = np.r_[0, np.cumsum(np.hypot(*(np.diff((r[:, :2] + r[:, 2:4]) / 2, axis=0).T)))]; s.k = d / d[-1]
        t = np.linspace(0, 1, n); s.r = np.stack([pchip(s.k, r[:, i], t) for i in range(r.shape[1])], 1); s.n = n
        s.lo = s.r[:, :4].reshape(-1, 2).min(0) - .1; s.hi = s.r[:, :4].reshape(-1, 2).max(0) + .1; s.xmax = (s.r[:, 4] + s.r[:, 5]).max() + .1

    def flat(s, z, y):
        """For points in the side view: the section's values, the place along it, and the distance past its end."""
        P = np.stack([np.ravel(z), np.ravel(y)], -1).astype(np.float32); a, b = s.r[:, :2], s.r[:, 2:4]; v = b - a; L = np.hypot(*v.T); u = v / L[:, None]; m = u[:, ::-1] * [1, -1]
        c = (a + b) / 2; go = np.gradient(c, axis=0); m *= np.sign((m * go).sum(1))[:, None]; out = np.empty((len(P), 5 + 3), np.float32)
        for i in range(0, len(P), 60000):
            p = P[i:i + 60000].astype(np.float32); al = p @ u.T.astype(np.float32) - (a * u).sum(1); of = p @ m.T.astype(np.float32) - (a * m).sum(1); over = np.maximum(np.abs(al - L / 2) - L / 2, 0); cost = of * of + over * over; j = np.argmin(cost, 1); q = np.arange(len(p)); o = of[q, j]
            w = np.exp(-np.minimum((cost - cost[q, j][:, None]) / .010 ** 2, 60)); w /= w.sum(1, keepdims=True)      # neighbouring sections share the skin where they crowd together
            out[i:i + 60000] = np.stack([*(w @ s.r[:, k] for k in range(4, 9)), (al * w).sum(1), w @ L, np.where(((j == 0) & (o < 0)) | ((j == s.n - 1) & (o > 0)), np.abs(o), 0)], 1)
        return [out[:, k].reshape(np.shape(z)) for k in range(8)]

    def __call__(s, x, y, z):      # scattered points read the side view from a fine table
        from scipy.ndimage import map_coordinates, spline_filter
        if not hasattr(s, 'table'): gz, gy = np.arange(s.lo[0], s.hi[0] + .01, .002), np.arange(s.lo[1], s.hi[1] + .01, .002); s.table = [spline_filter(a.astype(np.float64)).astype(np.float32) for a in s.flat(*np.meshgrid(gz, gy, indexing='ij'))]
        at = np.stack([(z - s.lo[0]) / .002, (y - s.lo[1]) / .002]); return section(x, *(map_coordinates(t, at, order=3, prefilter=False, mode='nearest') for t in s.table[:7]), np.maximum(map_coordinates(s.table[7], at, order=1, mode='nearest'), 0))


def pchip(x, y, t):      # monotone cubic: no overshoot between the sections
    h = np.diff(x); m = np.diff(y) / h; d = np.zeros_like(y); d[0], d[-1] = m[0], m[-1]
    for i in range(1, len(y) - 1):
        if m[i - 1] * m[i] > 0: a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; d[i] = (a + b) / (a / m[i - 1] + b / m[i])
    i = np.clip(np.searchsorted(x, t, 'right') - 1, 0, len(h) - 1); f = (t - x[i]) / h[i]
    return y[i] * (1 + 2 * f) * (1 - f) ** 2 + d[i] * h[i] * f * (1 - f) ** 2 + y[i + 1] * f * f * (3 - 2 * f) + d[i + 1] * h[i] * f * f * (f - 1)


# the head has its own frame: s runs down the face from the poll, t from the face towards the throat
POLL = A([0, 2.015, .975]); S = A([0, -.857, .515]); T = A([0, -.515, -.857])
def head(x, s, t): return POLL + A([x, 0, 0]) + S * s + T * t
def face(s, t): p = head(0, s, t); return (p[2], p[1])


TRUNK = Loft([((z, a), (z, b), 0, w, m, pt, pb) for z, a, b, w, m, pt, pb in (
    (-.86, 1.540, 1.07, .190, .5, 2.1, 2), (-.74, 1.598, 1.03, .255, .48, 2.1, 2.1), (-.58, 1.622, 1.00, .278, .47, 2.05, 2.1), (-.44, 1.605, .965, .272, .49, 1.95, 2.1),
    (-.28, 1.568, .925, .282, .54, 1.95, 2.1), (-.10, 1.545, .890, .298, .56, 1.95, 2.1), (.06, 1.545, .868, .296, .57, 1.9, 2.1), (.20, 1.575, .860, .272, .60, 1.75, 2.1), (.32, 1.617, .866, .240, .64, 1.55, 2.1), (.44, 1.622, .885, .222, .66, 1.6, 2.1), (.56, 1.575, .930, .208, .62, 1.8, 2.1), (.67, 1.480, 1.005, .182, .58, 2, 2.1))])
NECK = Loft([(a, b, 0, w, m, pt, pb) for a, b, w, m, pt, pb in (
    ((.20, 1.560), (.72, 1.050), .150, .62, 1.8, 2), ((.33, 1.628), (.775, 1.150), .168, .62, 1.75, 2), ((.44, 1.712), (.795, 1.270), .152, .62, 1.75, 2), ((.55, 1.825), (.808, 1.400), .127, .60, 1.8, 2), ((.66, 1.925), (.828, 1.520), .104, .58, 1.85, 2), ((.77, 1.992), (.853, 1.620), .086, .55, 1.9, 2), ((.875, 2.022), (.885, 1.695), .074, .50, 2, 2), ((.950, 2.022), (.925, 1.760), .064, .5, 2, 2))])
HEAD = Loft([(face(s, a), face(s, b), 0, w, m, pf, pb) for s, a, b, w, m, pf, pb in (
    (-.035, .035, .120, .035, .5, 2, 2), (0, .010, .175, .064, .45, 2.1, 2), (.05, -.004, .225, .078, .38, 2.3, 2), (.11, -.014, .262, .088, .32, 2.5, 1.9), (.18, -.018, .280, .096, .28, 2.7, 1.8), (.25, -.013, .272, .089, .30, 2.6, 1.8), (.32, -.002, .240, .073, .34, 2.4, 1.8),
    (.40, .009, .197, .058, .40, 2.3, 1.9), (.48, .015, .168, .050, .45, 2.2, 2), (.55, .016, .156, .050, .45, 2.2, 2.1), (.60, .026, .143, .047, .48, 2.2, 2.2), (.632, .044, .126, .036, .5, 2.2, 2.2), (.648, .066, .104, .016, .5, 2, 2))])
FORE = Loft([(a, b, x, w * 1.08, m, 2.1, pb) for a, b, x, w, m, pb in (
    ((.640, 1.13), (.300, 1.03), .150, .070, .5, 2), ((.606, 1.01), (.330, .965), .156, .078, .45, 2), ((.580, .90), (.362, .895), .160, .071, .42, 2), ((.553, .78), (.386, .78), .159, .059, .42, 2), ((.530, .66), (.405, .665), .156, .048, .45, 2.1), ((.517, .575), (.414, .585), .154, .0445, .48, 2.3), ((.521, .525), (.410, .530), .153, .0480, .46, 2.5), ((.517, .470), (.414, .472), .152, .0470, .46, 2.5), ((.500, .425), (.416, .425), .151, .0385, .47, 2.4),
    ((.491, .350), (.417, .350), .150, .0315, .48, 2.3), ((.489, .275), (.414, .270), .150, .0310, .48, 2.3), ((.494, .215), (.402, .200), .150, .0355, .48, 2.3), ((.504, .172), (.393, .146), .150, .0405, .47, 2.3), ((.526, .134), (.424, .105), .150, .0355, .48, 2.2), ((.546, .100), (.444, .074), .150, .0400, .5, 2.2), ((.553, .080), (.448, .050), .150, .0400, .5, 2.2))])
HIND = Loft([(a, b, x, w * 1.08, m, 2.1, pb) for a, b, x, w, m, pb in (
    ((-.50, 1.50), (-.80, 1.52), .08, .040, .5, 2), ((-.42, 1.40), (-.885, 1.45), .115, .095, .5, 2), ((-.36, 1.25), (-.925, 1.32), .138, .118, .5, 2), ((-.325, 1.11), (-.935, 1.18), .155, .118, .5, 2), ((-.335, .985), (-.885, 1.055), .165, .102, .47, 2), ((-.405, .875), (-.825, .955), .160, .080, .45, 2), ((-.525, .765), (-.812, .850), .152, .0605, .45, 2), ((-.650, .688), (-.858, .770), .146, .0470, .46, 2), ((-.732, .636), (-.910, .702), .142, .0425, .46, 2.1), ((-.772, .588), (-.934, .640), .140, .0465, .44, 2.3), ((-.793, .525), (-.930, .545), .139, .0440, .44, 2.4), ((-.806, .450), (-.909, .450), .138, .0360, .46, 2.3),
    ((-.812, .360), (-.899, .355), .137, .0320, .47, 2.3), ((-.812, .270), (-.901, .262), .136, .0325, .47, 2.3), ((-.804, .205), (-.912, .185), .135, .0375, .47, 2.3), ((-.795, .168), (-.913, .140), .135, .0405, .47, 2.3), ((-.770, .134), (-.878, .102), .135, .0350, .48, 2.2), ((-.750, .100), (-.855, .072), .135, .0390, .5, 2.2), ((-.744, .080), (-.851, .050), .135, .0390, .5, 2.2))])
def hoof(z0, x, k): return Loft([((z0 + f, y1), (z0 + b, y2), x, w, m, p, p) for f, y1, b, y2, w, m, p in ((.000, .100, -.108, .070, .0445 * k, .52, 2.1), (.004, .090, -.112, .058, .0485 * k, .52, 2.15), (.024, .045, -.112, .028, .0570 * k, .54, 2.25), (.046, .0, -.108, .0, .0650 * k, .56, 2.35), (.050, -.01, -.108, -.01, .0650 * k, .56, 2.35))])
HOOF_F, HOOF_H = hoof(.551, .150, 1.), hoof(-.747, .135, .95)


class Blob:
    """An ellipsoid (r is three radii along its own axes) or a limb between two points with two thicknesses."""
    def __init__(s, c, r, k, sign=1, axis=None, turn=None):
        s.c, s.r, s.k, s.sign = A(c, float), A(r, float), k, sign; s.M = np.eye(3) if turn is None else turn
        if axis is not None:      # the second radius runs along this axis
            y = A(axis, float) / np.linalg.norm(axis); x = np.cross(y, [0, 0, 1.] if abs(y[2]) < .9 else [0, 1., 0]); x /= np.linalg.norm(x); s.M = np.stack([x, y, np.cross(x, y)])
        s.reach = np.sqrt(((s.M * s.r[:, None]) ** 2).sum(0)) + k
    def box(s): return s.c - s.reach, s.c + s.reach
    def __call__(s, x, y, z):
        p = [x - s.c[0], y - s.c[1], z - s.c[2]]; q = [sum(s.M[i, j] * p[j] for j in range(3)) / s.r[i] for i in range(3)]; a = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2); b = np.sqrt((q[0] / s.r[0]) ** 2 + (q[1] / s.r[1]) ** 2 + (q[2] / s.r[2]) ** 2); return a * (a - 1) / np.maximum(b, 1e-6)


class Rope:
    """A muscle, tendon, bone edge or groove along points (x, y, z, radius)."""
    def __init__(s, points, k, sign=1): p = A(points, float); s.p, s.r, s.k, s.sign = p[:, :3], p[:, 3], k, sign
    def box(s): m = s.r.max() + s.k; return s.p.min(0) - m, s.p.max(0) + m
    def __call__(s, x, y, z):
        best = None
        for a, b, r0, r1 in zip(s.p[:-1], s.p[1:], s.r[:-1], s.r[1:]):
            v = b - a; h = np.clip(((x - a[0]) * v[0] + (y - a[1]) * v[1] + (z - a[2]) * v[2]) / (v @ v), 0, 1); d = np.sqrt((x - a[0] - h * v[0]) ** 2 + (y - a[1] - h * v[1]) ** 2 + (z - a[2] - h * v[2]) ** 2) - (r0 + (r1 - r0) * h); best = d if best is None else np.minimum(best, d)
        return best


class Mark:
    """A soft ridge (amount > 0) or groove drawn on the side view, or on the side of the face when `face` is set."""
    def __init__(s, points, wide, amount, side=0, x0=0., face=False): s.p, s.w, s.a, s.side, s.x0, s.face = A(points, float), wide, amount, side, x0, face
    def box(s):
        m = 2.6 * s.w; p = A([head(0, *q) for q in s.p])[:, [2, 1]] if s.face else s.p; return A([-1, p[:, 1].min() - m, p[:, 0].min() - m]), A([1, p[:, 1].max() + m, p[:, 0].max() + m])
    def __call__(s, x, y, z):
        if s.face: a, b = (y - POLL[1]) * S[1] + (z - POLL[2]) * S[2], (y - POLL[1]) * T[1] + (z - POLL[2]) * T[2]
        else: a, b = z, y
        best = None
        for p, q in zip(s.p[:-1], s.p[1:]):
            v = q - p; h = np.clip(((a - p[0]) * v[0] + (b - p[1]) * v[1]) / (v @ v), 0, 1); d = (a - p[0] - h * v[0]) ** 2 + (b - p[1] - h * v[1]) ** 2; best = d if best is None else np.minimum(best, d)
        k = s.a * np.exp(-best / s.w ** 2)
        return k if not s.side else k / (1 + np.exp(np.clip(-(x - s.x0) * s.side / .006, -40, 40)))


def H(x, s, t): return tuple(head(x, s, t))
def HR(*rows): return [(*head(x, s, t), r) for x, s, t, r in rows]
FRAME = np.stack([A([1., 0, 0]), S, T])      # head axes: x, along the face, towards the throat
def tilt(a, M=FRAME): c, s = np.cos(a), np.sin(a); return A([[1, 0, 0], [0, c, s], [0, -s, c]]) @ M
EYE = head(.0750, .200, .038); EYE_R = .0280

MUSCLES = [
    # hindquarters: gluteals, hamstrings, thigh, stifle, gaskin
    Blob((.125, 1.475, -.560), (.140, .125, .235), .06), Blob((.180, 1.255, -.730), (.092, .240, .130), .05, axis=(0, 1, .10)), Blob((.105, 1.245, -.850), (.080, .230, .060), .06, axis=(.12, 1, .10)),
    Blob((.186, 1.140, -.480), (.078, .200, .115), .06, axis=(0, 1, .25)), Blob((.192, .985, -.395), (.044, .060, .052), .06), Blob((.172, .880, -.575), (.058, .140, .082), .04, axis=(0, 1, .75)), Blob((.158, .900, -.740), (.052, .130, .066), .04, axis=(0, 1, .22)),
    Blob((0, 1.350, -.835), (.165, .195, .095), .07), Rope([(0, 1.500, -.860, .046), (0, 1.460, -.950, .033), (0, 1.360, -1.000, .027), (0, 1.240, -1.020, .017)], .03),      # dock of the tail
    # shoulder and breast
    Blob((.150, 1.360, .480), (.066, .230, .105), .07, axis=(0, 1, -.62)), Blob((.186, 1.145, .450), (.064, .175, .130), .05, axis=(0, 1, .35)), Blob((.160, 1.000, .372), (.050, .080, .058), .05), Blob((.142, 1.165, .665), (.082, .110, .085), .06), Blob((.078, 1.120, .715), (.072, .130, .080), .035, axis=(.12, 1, .10)), Blob((.095, .985, .600), (.080, .080, .115), .05), Blob((0, 1.225, .665), (.165, .175, .125), .08),
    # neck: the long muscle from poll to shoulder
    Rope([(.050, 1.850, .915, .030), (.074, 1.660, .835, .046), (.104, 1.450, .750, .056), (.132, 1.270, .690, .060)], .06),
    # forearm, elbow and knee
    Blob((.186, .865, .515), (.036, .130, .050), .03, axis=(-.08, 1, .10)), Blob((.192, .855, .432), (.034, .125, .044), .03, axis=(-.10, 1, -.06)), Blob((.163, .955, .328), (.034, .050, .038), .035),
    Blob((.153, .537, .497), (.040, .023, .025), .016), Blob((.153, .488, .496), (.038, .019, .022), .016), Blob((.166, .543, .408), (.013, .026, .014), .02), Blob((.184, .572, .468), (.014, .020, .022), .02), Blob((.122, .572, .468), (.014, .020, .022), .02),
    # hock: its point and the inner and outer knobs
    Rope([(.150, .900, -.775, .004), (.141, .720, -.880, .010), (.140, .645, -.921, .017), (.140, .560, -.918, .015)], .024), Blob((.176, .622, -.835), (.015, .034, .028), .022), Blob((.104, .612, -.830), (.016, .036, .030), .022), Blob((.140, .560, -.800), (.030, .036, .018), .02),
]
for x, bone, cord in ((.150, .467, .423), (.136, -.837, -.892)):
    for side in (1, -1): MUSCLES.append(Blob((x + side * .032, .170, bone - .012), (.013, .024, .026), .018))
    MUSCLES.append(Blob((x, .140, cord - .010), (.022, .026, .018), .022))
MARKS = [
    # shoulder blade, triceps and the hollows around them
    Mark([(.35, 1.54), (.50, 1.38), (.62, 1.25)], .020, .005), Mark([(.45, 1.62), (.60, 1.44), (.70, 1.27)], .030, -.010), Mark([(.27, 1.50), (.262, 1.30), (.28, 1.10), (.30, .98)], .036, -.012), Mark([(.36, 1.01), (.48, .99), (.59, 1.06)], .022, -.006), Mark([(.45, 1.35), (.53, 1.18), (.60, 1.09)], .020, -.006), Mark([(.36, 1.30), (.42, 1.12)], .016, -.004),
    # neck: jugular groove, the two long muscles, the crest
    Mark([(.925, 1.70), (.880, 1.56), (.845, 1.42), (.815, 1.28)], .022, -.012), Mark([(.85, 1.88), (.75, 1.68), (.66, 1.50), (.56, 1.38)], .030, -.007), Mark([(.84, 1.955), (.68, 1.845), (.50, 1.67)], .030, -.007),
    # barrel: edge of the ribs, flank, point of hip
    Mark([(.02, .92), (-.18, 1.01), (-.32, 1.17), (-.34, 1.30)], .040, -.006), Mark([(-.43, 1.40), (-.395, 1.26)], .055, -.016), Mark([(-.44, 1.14), (-.345, 1.02)], .030, .010), Mark([(-.400, 1.475), (-.375, 1.455)], .036, .013), Mark([(-.42, 1.43), (-.55, 1.33)], .04, -.005),
    # hindquarters and gaskin
    Mark([(-.80, 1.47), (-.845, 1.28), (-.80, 1.06), (-.72, .94)], .019, -.010), Mark([(-.54, 1.38), (-.60, 1.20), (-.54, 1.02)], .030, -.008), Mark([(-.66, 1.30), (-.70, 1.12), (-.65, .98)], .022, -.004), Mark([(-.56, .98), (-.66, .86), (-.745, .75)], .015, -.006, 1, .14), Mark([(-.785, .855), (-.845, .76), (-.882, .69)], .014, -.014),
    # forearm and the tendons of the lower legs
    Mark([(.478, .94), (.468, .74), (.465, .61)], .012, -.006, 1, .16), Mark([(.425, .93), (.427, .64)], .012, -.005), Mark([(.447, .455), (.446, .33), (.445, .20)], .0085, -.0065), Mark([(-.864, .52), (-.866, .36), (-.866, .20)], .0085, -.0065), Mark([(.560, .098), (.450, .070)], .007, .0035), Mark([(-.738, .098), (-.846, .070)], .007, .0035),
] + [Mark([(.14 - .062 * i, 1.40), (.10 - .066 * i, 1.22), (.09 - .070 * i, 1.02 + .008 * i)], .016, -.0016) for i in range(6)]
def on(points, wide, amount): return Mark(points, wide, amount, 0, 0, True)
def bow(p): p = A(p, float); t = np.linspace(0, 1, 9); k = np.linspace(0, 1, len(p)); q = np.stack([pchip(k, p[:, i], t) for i in (0, 1)], 1); return q + (np.sin(t * 21 + p[0, 0] * 50) * .006 * np.sin(np.pi * t))[:, None] * [.6, 1]      # veins wander
# too fine for the mesh; they go into the normal map
VEINS = [Mark(bow(p), .0075, .0009) for p in ([(.30, 1.02), (.12, 1.035), (-.08, 1.09), (-.24, 1.16)], [(.12, 1.035), (.02, 1.10), (-.10, 1.17)], [(.02, .985), (-.14, 1.03), (-.27, 1.11)], [(.62, 1.05), (.55, 1.13), (.51, 1.24)], [(.55, 1.13), (.47, 1.09), (.42, 1.10)], [(-.45, 1.05), (-.52, .97), (-.61, .90), (-.68, .80)], [(-.52, .97), (-.60, 1.03), (-.64, 1.10)], [(-.50, 1.30), (-.56, 1.20), (-.55, 1.10)])]
VEINS += [Mark(bow(p), .0055, .0009) for p in ([(.505, .98), (.485, .84), (.455, .72), (.450, .58)], [(.485, .84), (.44, .78), (.42, .69)], [(.452, .44), (.449, .32), (.440, .22)], [(-.80, .56), (-.852, .46), (-.860, .32), (-.858, .22)])]
VEINS += [on(bow(p), .0034, .0012) for p in ([(.285, .068), (.34, .085), (.375, .115), (.395, .160)], [(.34, .085), (.40, .080), (.46, .095)], [(.23, .15), (.27, .175), (.29, .225)], [(.16, .10), (.21, .12), (.235, .16)], [(.42, .03), (.47, .045), (.52, .045)])] + [on([(.505 - .010 * i, .100 + .004 * i), (.500 - .012 * i, .120), (.515 - .012 * i, .142)], .0032, -.0016) for i in range(3)] + [on([(.180 + .001 * i, .012 - .007 * i), (.205, .004 - .007 * i), (.232, .014 - .005 * i)], .0024, -.0014) for i in range(3)]
FACE = [Blob(H(.056, .185, .180), (.036, .108, .094), .02, turn=tilt(.1)), Rope(HR((.030, .06, .008, .012), (.055, .12, .0, .012), (.076, .170, .008, .013)), .035), Blob(H(.036, .560, .055), (.023, .050, .034), .035), Blob(H(.014, .598, .066), (.032, .034, .034), .035), Blob(H(.010, .575, .136), (.030, .044, .021), .035)]
SOFT = .68
SOFT = .68
def bow(p): p = A(p, float); t = np.linspace(0, 1, 9); k = np.linspace(0, 1, len(p)); q = np.stack([pchip(k, p[:, i], t) for i in (0, 1)], 1); return q + (np.sin(t * 21 + p[0, 0] * 50) * .006 * np.sin(np.pi * t))[:, None] * [.6, 1]      # veins wander
# too fine for the mesh; they go into the normal map
VEINS = [Mark(bow(p), .0075, .0009) for p in ([(.30, 1.02), (.12, 1.035), (-.08, 1.09), (-.24, 1.16)], [(.12, 1.035), (.02, 1.10), (-.10, 1.17)], [(.02, .985), (-.14, 1.03), (-.27, 1.11)], [(.62, 1.05), (.55, 1.13), (.51, 1.24)], [(.55, 1.13), (.47, 1.09), (.42, 1.10)], [(-.45, 1.05), (-.52, .97), (-.61, .90), (-.68, .80)], [(-.52, .97), (-.60, 1.03), (-.64, 1.10)], [(-.50, 1.30), (-.56, 1.20), (-.55, 1.10)])]
VEINS += [Mark(bow(p), .0055, .0009) for p in ([(.505, .98), (.485, .84), (.455, .72), (.450, .58)], [(.485, .84), (.44, .78), (.42, .69)], [(.452, .44), (.449, .32), (.440, .22)], [(-.80, .56), (-.852, .46), (-.860, .32), (-.858, .22)])] + [Mark([(.285 + .016 * i, 1.045 - .004 * i), (.300 + .014 * i, .985), (.33 + .012 * i, .945 + .003 * i)], .0045, -.0022) for i in range(5)]
VEINS += [on(bow(p), .0034, .0012) for p in ([(.285, .068), (.34, .085), (.375, .115), (.395, .160)], [(.34, .085), (.40, .080), (.46, .095)], [(.23, .15), (.27, .175), (.29, .225)], [(.16, .10), (.21, .12), (.235, .16)], [(.42, .03), (.47, .045), (.52, .045)])] + [on([(.505 - .010 * i, .100 + .004 * i), (.500 - .012 * i, .120), (.515 - .012 * i, .142)], .0032, -.0016) for i in range(3)] + [on([(.180 + .001 * i, .012 - .007 * i), (.205, .004 - .007 * i), (.232, .014 - .005 * i)], .0024, -.0014) for i in range(3)]
FACE_MARKS = [on([(.245, .086), (.32, .092), (.390, .094)], .009, .006), on([(.245, .115), (.300, .155), (.300, .215), (.245, .272)], .014, -.006), on([(.29, .045), (.42, .052), (.50, .058)], .018, -.006), on([(.110, .046), (.135, .046)], .020, -.011), on([(.33, .150), (.45, .130)], .016, -.006),
    on([(.675, .112), (.62, .110), (.575, .113), (.528, .120)], .0035, -.0050), on([(.526, .110), (.517, .121), (.527, .131)], .005, .002), on([(.245, .062), (.33, .073), (.395, .108), (.43, .155)], .0045, .0022), on([(.33, .073), (.42, .070), (.50, .078)], .004, .0018)]
EARS = Blob(H(.047, .010, .050), (.036, .046, .040), .04)      # the mound an ear grows from
LIDS = [Blob(EYE + A([.003, 0, 0]), (.031, .040, .032), .018, turn=tilt(-.42)), Rope(HR((.0850, .160, .046, .006), (.0940, .176, .0255, .0095), (.0960, .203, .0140, .0085), (.0880, .236, .0175, .004)), .012)]
SLIT = Blob(EYE + A([.022, .001, .005]), (.036, .0300, .0168), .006, -1, turn=tilt(-.45))
NOSTRIL = [Blob(H(.0480, .578, .052), (.018, .034, .026), .014, turn=tilt(-.5)), Blob(H(.058, .583, .054), (.032, .0235, .0110), .010, -1, turn=tilt(-.62)), Blob(H(.052, .562, .064), (.020, .012, .009), .008, -1, turn=tilt(-1.2))]
# ears
EAR0 = head(.047, .004, .042); EARD = A([.20, .955, .10]); EARD /= np.linalg.norm(EARD); FACING = A([.58, 0, .80]); FACING -= EARD * (FACING @ EARD); FACING /= np.linalg.norm(FACING); EARM = np.stack([np.cross(EARD, FACING), EARD, FACING])


def ear(rows=16, back=13, inner=10):
    """The left ear as its own shell: a tube at the root that opens into a curved leaf, its hollow forward and out."""
    P, long = [], .168
    for i in range(rows):
        u = -.20 + 1.20 * i / (rows - 1); v = max(u, 0); w = np.interp(v, np.linspace(0, 1, 9), [.0270, .0280, .0318, .0350, .0352, .0322, .0262, .0172, .0040]); w += .010 * np.exp(-(v / .05) ** 2); reach = np.interp(v, [0, .10, .30, .7, 1], [2.95, 2.6, 2.05, 1.75, 1.5]); thick = np.interp(v, [0, .5, .9, 1], [.0050, .0036, .0020, .0004])
        o, q = np.linspace(-reach, reach, back), np.linspace(reach * .96, -reach * .96, inner); flat = np.interp(v, [0, .3, 1], [.95, .86, .80]); A2 = np.r_[w * np.sin(o), (w - thick) * np.sin(q)]; F2 = np.r_[-w * flat * np.cos(o), -(w - thick) * flat * np.cos(q) + thick * .2]
        P.append(EAR0 + np.outer(A2 - .010 * v ** 3, EARM[0]) + EARD * (u * long) + np.outer(F2 + .014 * v ** 2 - .008 * np.sin(np.pi * v), FACING))
    P = np.array(P); k = back + inner; F = [[i * k + j, (i + 1) * k + j, (i + 1) * k + (j + 1) % k, i * k + (j + 1) % k] for i in range(rows - 1) for j in range(k)]; return P.reshape(-1, 3), F, np.array([(f[0] % k) >= back - 1 and (f[0] % k) < k - 1 for f in F])


SHORT, FROM, TO = .075, .10, -.34      # the profiles were drawn a hand too long; this closes the back up
def stretch(z): return np.where(z > FROM, z, np.where(z < TO + SHORT, z - SHORT, FROM + (z - FROM) * (FROM - TO) / (FROM - TO - SHORT)))
def shrink(z): z = np.asarray(z, float); return np.where(z > FROM, z, np.where(z < TO, z + SHORT, FROM + (z - FROM) * (FROM - TO - SHORT) / (FROM - TO)))


def field(x, y, z, fine=False):
    """Signed distance of the skin. x may be negative: the horse is symmetrical."""
    x, y, z = np.broadcast_arrays(np.sqrt(np.asarray(x, np.float32) ** 2 + 1.6e-5), np.asarray(y, np.float32), np.asarray(stretch(np.asarray(z)), np.float32)); grid = x.ndim == 3; d = np.full(x.shape, .5, np.float32)
    def window(lo, hi):
        if grid: c = [slice(*np.searchsorted(g, [l, h])) for g, l, h in zip((x[:, 0, 0], y[0, :, 0], z[0, 0, :]), lo, hi)]; return tuple(c)
        return (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1]) & (z >= lo[2]) & (z <= hi[2])
    def add(f, lo, hi, k, sign=1):
        w = window(lo, hi); X, Y, Z = x[w], y[w], z[w]
        if X.size: v = f(X, Y, Z); d[w] = smin(d[w], v, k) if sign > 0 else smax(d[w], -v, k)
    def loft(L, k):
        def f(X, Y, Z):
            if not grid: return L(X, Y, Z)
            xc, hw, mid, pf, pb, a, l, past = L.flat(Z[0], Y[0]); return section(X, xc, hw, mid, pf, pb, a, l, past)
        add(f, (-1, L.lo[1], L.lo[0]), (L.xmax, L.hi[1], L.hi[0]), k)
    loft(TRUNK, .01); loft(NECK, .10); loft(HIND, .06); loft(FORE, .05)
    for m in MUSCLES: add(m, *m.box(), m.k, m.sign)
    def mark(m):
        w = window(*m.box()); X = x[w]
        if X.size: d[w] -= m(X, y[w], z[w])
    for m in MARKS: m.a *= SOFT; mark(m); m.a /= SOFT
    loft(HEAD, .030)
    for m in FACE + [EARS]: add(m, *m.box(), m.k, m.sign)
    for m in FACE_MARKS: mark(m)
    for m in VEINS if fine else (): mark(m)
    for m in LIDS + [SLIT] + NOSTRIL: add(m, *m.box(), m.k, m.sign)
    for h in (HOOF_F, HOOF_H): loft(h, .004)
    return np.maximum(d, -y)


def section(x, xc, hw, mid, pf, pb, a, L, past):
    w = a - mid * L; front = w < 0; half = np.where(front, mid * L, (1 - mid) * L); u = np.abs(w) / half; p = np.where(front, pf, pb); q = np.abs(x - xc) / hw; f = np.maximum((u ** p + q ** p) ** (1 / p), 1e-2); r = np.sqrt(w * w + (x - xc) ** 2); d = r - r / f; d = np.where(f < .05, -np.minimum(hw, half) * .9, d); e = np.maximum(d, 0); return np.where(past > 0, np.sqrt(e * e + past * past), d)


def mesh(step=.005, lo=(-.02, -.02, -1.06), hi=(.40, 2.26, 1.40)):
    from skimage.measure import marching_cubes
    g = [np.arange(a, b, step, dtype=np.float32) for a, b in zip(lo, hi)]; F = field(g[0][:, None, None], g[1][None, :, None], g[2][None, None, :]); v, t, n, _ = marching_cubes(F, 0, spacing=(step,) * 3); return v + lo, t[:, ::-1], F


if __name__ == '__main__':
    import sys, time
    t = time.time(); v, f, F = mesh(float(sys.argv[2]) if len(sys.argv) > 2 else .006); np.savez(sys.argv[1], v=v, t=f, eye=EYE); print(len(v), len(f), round(time.time() - t, 1), 's')
