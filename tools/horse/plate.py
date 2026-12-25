"""War armor of steel plates laced over mail: face, neck, breast and quarters, with straps, brass buckles and spikes."""
from tack import *


def war_mail(b):
    s = Piece(b, HEAD); x = np.array([1., 0, 0]); y = np.cross(FACE, x); y = y if y[2] > 0 else -y; top, low = at_head(0, .030, .085), at_head(0, .500, .085)

    def face(u, v):      # narrow between the eyes, broad over the brow and the nose
        c = top + (low - top) * v; a = (u - .5) * 2 * np.interp(v, [0, .16, .30, .44, .58, .8, 1], [1.30, 1.10, .74, .74, 1.30, 1.42, 1.15]); way = np.sin(a) * x + np.cos(a) * y
        p, n = b.inward(c, way, .25); n = unit(n * .4 + way * .6); return p + n * (.010 + .008 * np.cos(a) ** 6), n
    s.plate(np.array([[face(u, v)[0] for u in np.linspace(0, 1, 21)] for v in np.linspace(0, 1, 23)]), .005, STEEL, 1.6)
    for k in (0, 1): e = [face(k, v) for v in np.linspace(0, 1, 23)]; s.strap([p + n * .002 for p, n in e], [n for _, n in e], .010, .006, STEEL, at=.3)
    for v in (0., 1.): e = [face(u, v) for u in np.linspace(0, 1, 15)]; s.strap([p + n * .002 for p, n in e], [n for _, n in e], .014, .006, STEEL, at=.3)
    p, n = face(.5, .24); s.brass(lambda: s.stud(p, n, .030, .012, sides=14)); s.stud(p + n * .010, unit(n + [0, .15, 0]), .014, .150, sides=10, sharp=True)
    for k in (1, -1):
        for q, r in ((SIDE, .030), (at_head(.100, .205, .135), .026)): p, n = b.on(q * [k, 1, 1]); s.brass(lambda: (s.stud(p + n * .010, n, r * .55, .012, sides=12), s.ring(p + n * .010, np.cross(n, [0, 1, 0]), [0, 1, 0], r, .004, sides=16)))
        for v in np.linspace(.06, .94, 9): p, n = face(.5 + k * .465, v); s.brass(lambda: s.stud(p + n * .003, n, .0055, .005, sides=6))

    # neck: a curtain of mail to the throat, steel lames over the crest, and laces
    m = s.then(NECK); line = np.array([b.top(z) for z in np.linspace(.40, .900, 10)]); axis = [unit(line[min(i + 1, 9)] - line[max(i - 1, 0)]) for i in range(10)]; ups = [unit(np.cross(a, x)) * (1 if np.cross(a, x)[1] > 0 else -1) for a in axis]

    def wrap(f, g, gap): i = min(int(f), 8); t = f - i; c = line[i] * (1 - t) + line[i + 1] * t; u = unit(ups[i] * (1 - t) + ups[i + 1] * t); q = c - u * .13; way = np.sin(g) * x + np.cos(g) * u; p, _ = b.inward(q, way, .5); return p + unit(p - q) * gap, unit(p - q)
    for a, c in ((-2.55, -1.28), (-1.28, 0), (0, 1.28), (1.28, 2.55)):
        for lo, hi in ((0, 4.5), (4.5, 9)): m.plate(np.array([[wrap(f, g, .011)[0] for g in np.linspace(a, c, 9)] for f in np.linspace(lo, hi, 10)]), .004, SCALE, whole=True)
    for i in range(9):
        reach = np.interp(i / 9, [0, .5, 1], [1.45, 1.30, 1.15]); G = np.array([[wrap(np.clip(i + f, 0, 9), q * reach, .024 + .010 * (1 - f) + .012 * np.exp(-(q / .10) ** 2))[0] for q in np.linspace(-1, 1, 15)] for f in (-.10, .3, .7, 1.08)]); W = np.repeat(m.weights(((line[i] + line[i + 1]) / 2)[None]), 60, 0)
        m.plate(G, .004, STEEL, .9, W); e = G[0]; m.strap(e, e - (line[i] - ups[i] * .13), .010, .006, STEEL, W[:15], .5)
        for q in (1, 13): p = G[1, q]; o = unit(p - line[i] + ups[i] * .13); m.brass(lambda: m.stud(p + o * .002, o, .0085, .007, W[0], 6))
        if i % 2 == 0: p = G[1, 7]; m.brass(lambda: m.stud(p, ups[i], .017, .042, W[0], 8, True))
    for f in (1.2, 4.0, 6.8):
        for k in (1, -1): e = [wrap(f - .3 * (abs(g) - 1.2), g * k, .020) for g in np.linspace(1.18, 2.50, 9)]; m.strap([p for p, _ in e], [n for _, n in e], .026, .005); p, n = e[2]; m.buckle(p + n * .002, n, e[3][0] - e[1][0], .026)

    # breast: three broad plates edged in leather
    c = m.then(CHEST); f = skirt(b, 1.37, 1.04, -.50, np.pi + .50, .30, .060, .09); U = np.linspace(0, 1, 43)
    for a, e, out in ((0, 14, 0), (13, 29, .006), (28, 42, 0)): c.plate(np.array([[f(U[i], v)[0] + f(U[i], v)[1] * out for i in range(a, e + 1)] for v in np.linspace(0, 1, 11)]), .006, STEEL, .95)
    for v, wide in ((0., .040), (1., .046)): e = [f(u, v) for u in U]; c.strap([p + n * .008 for p, n in e], [n for _, n in e], wide, .009)
    for u in U[1:-1:2]:
        for v in (.13, .87): p, n = f(u, v); c.brass(lambda: c.stud(p + n * .006, n, .0085, .007, sides=6))
    for u in (.20, .345, .5, .655, .80): p, n = f(u, .52); c.brass(lambda: c.stud(p + n * .006, n, .026, .009, sides=12)); c.stud(p + n * .012, n, .015, .058, sharp=True)

    # quarters: a ridge plate and five lames a side, each over the next, hung on buckled straps
    r = c.then(RUMP); Z = np.linspace(-.335, -.80, 17); cuts = [.42, .80, 1.13, 1.44, 1.74, 2.02]

    def rump(z, a, gap): p, n = b.inward([0, 1.30, max(z, -.82)], [np.sin(a), np.cos(a), -.75 * max(0, (-.72 - z)) / .12]); return p + n * gap, n
    drape = lambda a: .046 + .030 * max(0, a - 1.2)
    r.plate(np.array([[rump(z, a, .040)[0] for a in np.linspace(-.46, .46, 13)] for z in Z]), .006, STEEL, .95)
    for k in (1, -1):
        for i in range(5):
            G = np.array([[rump(z, k * a, drape(a) - .012 - .004 * i - .006 * t)[0] for z in Z] for t, a in zip(np.linspace(0, 1, 5), np.linspace(cuts[i] - .05, cuts[i + 1], 5))]); r.plate(G, .005, STEEL, 1.1)
            for j in range(1, 16, 2): p, n = G[3, j], rump(Z[j], k * cuts[i + 1], 0)[1]; r.brass(lambda: r.stud(p + n * .001, n, .0078, .006, sides=6))
        for z in (-.44, -.66):
            e = [rump(z, k * a, drape(a)) for a in np.linspace(.30, 2.02, 15)]; r.strap([p for p, _ in e], [n for _, n in e], .034, .006)
            for j in (2, 7, 12): p, n = e[j]; r.buckle(p + n * .003, n, e[j + 1][0] - e[j - 1][0], .034)
        e = [rump(z, k * 2.02, .066) for z in Z]; r.strap([p for p, _ in e], [n for _, n in e], .040, .007)
        for z in (-.335, -.80): e = [rump(z, k * a, drape(a)) for a in np.linspace(0, 2.02, 17)]; r.strap([p for p, _ in e], [n for _, n in e], .036, .007)
    for z in np.linspace(-.37, -.76, 5): p, n = rump(z, 0, .040); r.brass(lambda: r.stud(p, n, .021, .055, sides=10, sharp=True))
    return r.done()
