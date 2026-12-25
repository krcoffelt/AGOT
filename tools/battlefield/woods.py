"""The woods on the ridges and the stones in the meadow. Made with the rest by siege_town.py; metres, y up.

A conifer's boughs are whole drooping fans that overlap from whorl to whorl, not loose sprays, so that Nanite can make them coarser far away
without holes opening in the crown. Colours are five times the leaf's own reflectance; M_KitLeaf divides them again.
"""
import numpy as np
from pieces import A, LEAF, WOOD, Piece, fbm3, noise3, rock, unit


def spruce(seed, high=17., reach=3.7, whorls=17, boughs=9, bare=1.4, gaps=.03):
    s = Piece(seed); r = s.r; bend = r.normal(0, .35, 2); stem = lambda y: A(bend[0] * (y / high) ** 2, y, bend[1] * (y / high) ** 2)
    s.bar([stem(y) for y in (-1.5, high * .3, high * .65, high * .97)], .36, .36, up=(1, 0, 0), square=2, sides=7, seg=1.6, taper=(1., .12), tone=.4, rough=.03)
    Ps, Ns, Cs, Fs = [], [], [], []; o = 0; m = 9
    for w in range(whorls):
        t = w / (whorls - 1); y = bare + (high - bare - .55) * t ** .93; R = reach * (1 - t) ** .74 * (.72 if w == 0 else 1.) + .3; n = max(5, int(boughs * (1 - .35 * t)))
        for b in range(n):
            if r.random() < gaps: continue
            a = 6.2832 * (b + r.uniform(-.28, .28)) / n + w * 2.4; D = R * r.uniform(.78, 1.16); out, side = A(np.cos(a), 0, np.sin(a)), A(-np.sin(a), 0, np.cos(a)); rise, fall = .2 + .5 * t + r.normal(0, .07), r.uniform(.62, .92) * (1 - .5 * t)
            q = np.linspace(0, 1, m); mid = stem(y) + np.outer(q * D, out) + np.outer(D * (rise * q - fall * q ** 1.9), A(0, 1, 0)); half = D * (.36 if n > 6 else .48) * np.sin(np.pi * np.clip(q, .04, .985) ** .72) * np.where(np.arange(m) % 2, 1.2, .72) + .05; hang = half * (.5 + .3 * r.random()) + .12
            shade = r.uniform(.78, 1.2) * (.62 + .5 * t)
            # the twigs: slender lances off both sides of the bough and out of its tip, which give the crown its feathered edge
            g = 26; v = r.uniform(.14, 1., g); h = np.where(np.arange(g) % 2, 1., -1.); c = np.stack([np.interp(v, q, mid[:, k]) for k in range(3)], 1); wide = np.interp(v, q, half); long = (wide * r.uniform(1., 1.7, g) + .12)[:, None]
            away = unit(side * h[:, None] * (1.15 - .75 * v[:, None]) + out * (.35 + .8 * v[:, None]) - A(0, 1, 0) * r.uniform(.3, .75, (g, 1))); flat = unit(np.cross(away, A(0, 1, 0)) + r.normal(0, .35, (g, 3))); w2 = np.minimum(long * .17, .17); a0 = c + away * long * .12
            P = np.stack([a0, a0 + away * long * .5 - flat * w2, a0 + away * long * .5 + flat * w2, a0 + away * long - A(0, 1, 0) * long * .14], 1).reshape(-1, 3); k = np.arange(g)[:, None] * 4; Ps.append(P); Fs.append(np.r_[k + [[0, 1, 2]], k + [[1, 3, 2]]] + o); o += len(P)
            Ns.append(unit(np.repeat(away * .7, 4, 0) + A(0, .55, 0))); Cs.append((A(.155, .29, .14) * shade * r.uniform(.75, 1.3, (g, 1, 1)) * (.35 + .75 * v[:, None, None]) * np.array([.55, .95, .95, 1.35])[None, :, None]).reshape(-1, 3))
            for sg in (-1, 1):      # the closed fan under them: a long tooth and a short one by turns
                inner = mid + side * (sg * half * .45)[:, None] - A(0, 1, 0) * (hang * .26)[:, None]; outer = mid + side * (sg * half)[:, None] - A(0, 1, 0) * hang[:, None] + out * (half * .3)[:, None]
                P = np.stack([mid, inner, outer], 1).reshape(-1, 3); k = np.arange(m - 1)[:, None] * 3; F = np.r_[k + [[0, 3, 1]], k + [[3, 4, 1]], k + [[1, 4, 2]], k + [[4, 5, 2]]]; F = F if sg < 0 else F[:, ::-1]
                N = unit(np.repeat(out[None] * .55 + A(0, .62, 0), len(P), 0) + np.tile(np.stack([side * 0, side * sg * .4, side * sg * .75]), (m, 1))); deep = np.repeat(.2 + .8 * q ** .8, 3) * np.tile([.72, .9, 1.15], m); tint = shade * .8
                Ps.append(P); Ns.append(N); Cs.append(A(.155, .29, .14)[None] * (deep * tint)[:, None] * (1 + np.outer(np.repeat(q, 3) ** 3, A(.5, .22, .1)))); Fs.append(F + o); o += len(P)
    top = stem(high - 1.); a = np.linspace(0, 6.2832, 7)[:-1]; P = np.r_[[top + A(0, 1.25, 0)], top + np.stack([np.cos(a) * .15, a * 0 - .2, np.sin(a) * .15], 1)]; Ps.append(P); Ns.append(unit(np.r_[[A(0, 1, 0)], np.stack([np.cos(a), a * 0 + .5, np.sin(a)], 1)])); Cs.append(np.tile(A(.15, .26, .12), (7, 1))); Fs.append(np.array([[0, 1 + (i + 1) % 6, 1 + i] for i in range(6)]) + o)
    P = np.concatenate(Ps); return s.add(P, P[:, [0, 1]] * .1, np.concatenate(Fs), LEAF, np.concatenate(Cs), N=np.concatenate(Ns))


def broadleaf(seed, high=11., wide=4.6, lumps=19, tones=((.27, .32, .1), (.36, .33, .1), (.22, .3, .11))):
    """An oak or lime seen from afar: masses of leaf, each ragged at its edge, with shade between them."""
    s = Piece(seed); r = s.r; s.bar([(0, -1.5, 0), (.1, high * .3, .1), (.1, high * .6, 0)], .62, .62, up=(1, 0, 0), square=2, sides=8, seg=1., taper=(1.1, .5), tone=.5, rough=.05); n, m = 22, 13; Ps, Ns, Cs, Fs = [], [], [], []; o = 0
    for k in range(lumps):
        f = (k + .5) / lumps; y = high * (.2 + .66 * f); q = wide * .62 * np.sqrt(max(.05, 1 - ((f - .38) / .72) ** 2)); a = k * 2.4 + r.normal(0, .3); c = A(np.cos(a) * q * r.uniform(.5, 1), y, np.sin(a) * q * r.uniform(.5, 1)); R = wide * r.uniform(.3, .46) * (1.1 - .35 * f)
        u, v = np.meshgrid(np.linspace(0, 6.2832, n), np.linspace(0, np.pi, m), indexing='ij'); d = np.stack([np.cos(u) * np.sin(v), np.cos(v), np.sin(u) * np.sin(v)], 2); g = .8 + .42 * fbm3(d * 2.1 + k * 7, 3) + .24 * noise3(d * 6.5 + k); P = (c + d * (R * g)[..., None] * A(1.1, .82, 1.1)).reshape(-1, 3); i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); F = np.r_[np.c_[i, i + m, i + 1], np.c_[i + 1, i + m, i + m + 1]]
        F = F if np.einsum('ij,ij->i', np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), P[F].mean(1) - c).mean() > 0 else F[:, ::-1]
        lit = (.35 + .65 * np.clip(d[..., 1] * .6 + .55, 0, 1)) * np.clip(g * 1.3 - .25, .3, 1.3); Ps.append(P); Ns.append(unit(d.reshape(-1, 3) + A(0, .25, 0))); Cs.append((A(*tones[r.integers(len(tones))]) * r.uniform(.8, 1.15) * lit[..., None]).reshape(-1, 3)); Fs.append(F + o); o += len(P)
        j = 900; e = unit(r.normal(size=(j, 3)) + A(0, .3, 0)); p = c + e * R * r.uniform(.8, 1.16, (j, 1)) * A(1.1, .85, 1.1); w = unit(np.cross(e, r.normal(size=(j, 3)))); h = unit(e * .7 + r.normal(size=(j, 3)) * .6); z = r.uniform(.12, .3, (j, 1)); P = np.stack([p - w * z * .6, p + h * z, p + w * z * .6], 1).reshape(-1, 3); Ps.append(P); Ns.append(unit(np.repeat(e, 3, 0) + A(0, .25, 0))); Cs.append(np.repeat(A(*tones[r.integers(len(tones))]) * r.uniform(.7, 1.3, (j, 1)), 3, 0)); Fs.append(np.arange(j * 3).reshape(-1, 3) + o); o += j * 3
    P = np.concatenate(Ps); return s.add(P, P[:, [0, 1]] * .1, np.concatenate(Fs), LEAF, np.concatenate(Cs), N=np.concatenate(Ns))


def boulder(seed, tall):
    """A field stone, weathered darker than the walls."""
    s = rock(seed, 1, tall, 46); s.parts = [(p, n, u, c * A(.6, .58, .52), f, k) for p, n, u, c, f, k in s.parts]; return s
