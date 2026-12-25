"""Armor and clothing shared by the eight playable characters, on top of the soldier's kit in tools/atelier."""
from face import *
import mats as M
from armor2 import Full, LOOK as LIGHT, strand
from armor import ang, TEAL, BONE

rope = lambda r, n, turns=.55, lobes=3, k=14: np.array([[(np.cos(a) * r * (1 + .16 * np.cos(lobes * a - i * turns)), np.sin(a) * r * (1 + .16 * np.cos(lobes * a - i * turns))) for a in np.arange(k) / k * 2 * np.pi] for i in range(n)])


def resample(P, n, closed=False):
    P = np.asarray(P, float); Q = np.r_[P, P[:1]] if closed else P; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; q = np.linspace(0, L[-1], n, endpoint=not closed); return np.stack([np.interp(q, L, Q[:, k]) for k in range(3)], 1)


def border(P, n, d=0.):
    """Closed loop (points, normals) running d metres inside the edge of a sheet, corners kept."""
    nv, nu = P.shape[:2]; rows = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))]; i0 = np.interp(d, rows, np.arange(nv)); i1 = np.interp(rows[-1] - d, rows, np.arange(nv))
    def at(i, frm, m):
        a = int(min(i, nv - 1.001)); f = i - a; row, nr = P[a] * (1 - f) + P[a + 1] * f, n[a] * (1 - f) + n[a + 1] * f; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(row, axis=0), axis=1))]; q = np.linspace(d, L[-1] - d, m) if frm is None else np.array([d if frm < 0 else L[-1] - d]); return np.stack([np.interp(q, L, row[:, k]) for k in range(3)], 1), np.stack([np.interp(q, L, nr[:, k]) for k in range(3)], 1)
    top, bot = at(i0, None, nu), at(i1, None, nu); si = np.linspace(i0, i1, nv)[1:-1]; R = [at(i, 1, 1) for i in si]; L_ = [at(i, -1, 1) for i in si[::-1]]
    p = np.concatenate([top[0]] + [r[0] for r in R] + [bot[0][::-1]] + [r[0] for r in L_]); q = np.concatenate([top[1]] + [r[1] for r in R] + [bot[1][::-1]] + [r[1] for r in L_]); return p, nrm(q)


class Gear(Full):
    """Everything is a method so each character lists what they wear."""

    def edge(s, name, P, n, steel, trim, r=.0036, inset=.0125, band=.0095, every=.045, roped=True, lift=.0022, closed=True):
        """A turned, roped rim with a riveted trim band inside it."""
        p, q = border(P, n); Ln = np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1).sum(); m = int(Ln / .0022); p = resample(p, m, True); q = nrm(resample(q, m, True)); q = nrm(np.stack([gaussian_filter1d(q[:, k], 3, mode='wrap') for k in range(3)], 1)); p = np.stack([gaussian_filter1d(p[:, k], 1.5, mode='wrap') for k in range(3)], 1)
        sweep(name + '_rim', p, q, rope(r, m) if roped else circ(r, 14), steel, closed=True)
        if not band: return
        p, q = border(P, n, inset); m = int(Ln / .004); p = resample(p, m, True); q = nrm(resample(q, m, True)); q = nrm(np.stack([gaussian_filter1d(q[:, k], 3, mode='wrap') for k in range(3)], 1)); p = np.stack([gaussian_filter1d(p[:, k], 2.0, mode='wrap') for k in range(3)], 1); sweep(name + '_band', p + q * (lift - .0006), q, rrect(band, .0017, .0007), trim, closed=True)
        t = nrm(np.roll(p, -1, 0) - np.roll(p, 1, 0)); sd = np.cross(t, q)
        for k in (-1, 1): sweep(name + '_bead', p + q * (lift + .0008) + sd * k * band * .43, q, circ(.00085, 7), trim, closed=True)
        j = np.arange(0, m, max(1, int(every / .004))); s.rivets(p[j] + q[j] * (lift + .0010), q[j], s.rb, .72, name)

    def shell(s, name, P, n, mat, thick=.0024):
        """A plate whose thickness goes inward, whatever way the grid winds."""
        g = sheet_n(P); flip = (g * n).sum() > 0; return gridmesh(name, P, mat, thick=thick, offset=-1 if flip else 1, flip=False, even=False)

    def hauberk(s, under_plate=True):
        """The soldier's mail coat; under a breastplate the hidden rings are left out so none can show through."""
        super().hauberk()
        if not under_plate: return
        o = bpy.data.objects['hauberk']; n = len(o.data.vertices); v = np.empty(n * 3, np.float32); o.data.vertices.foreach_get('co', v); y = v.reshape(-1, 3)[:, 2]; k = np.empty(n, np.float32); a = o.data.attributes['sc'].data; a.foreach_get('value', k); k[(y > 1.035) & (y < 1.31)] = 0; a.foreach_set('value', k)

    def flush(s): super().flush(); s.rb.hide_render = s.rs.hide_render = True

    # ---------------------------------------------------------------- torso
    def breastplate(s, rays=11, ridge=.010, y0=1.425, y1=1.062, off=.036):
        """Globose breast and back, fluted like light spreading from the lantern on the chest."""
        W = lambda y: np.interp(y, [1.06, 1.20, 1.27, 1.33, 1.39, 1.43], [1.50, 1.50, 1.40, 1.10, .86, .76]); s.cp = {}
        for sd, c0 in ((1, 0.), (-1, np.pi)):
            nu, ny = 300, 240; u = np.linspace(-1, 1, nu); y = np.linspace(y0 - (.030 if sd < 0 else 0), y1, ny); U, Y = np.meshgrid(u, y); D = U * W(Y); T = c0 + D; Y2 = Y - (.040 if sd > 0 else .016) * np.exp(-(U / .50) ** 2) * sstep(1.34, y0, Y); fade = sstep(0, .10, 1 - np.abs(U)) * sstep(y0, y0 - .03, Y) * sstep(y1, y1 + .035, Y)
            h = .014 * np.exp(-((Y - 1.285) / .085) ** 2) * np.cos(np.clip(D, -1.5, 1.5)) ** 2 - .007 * np.exp(-((Y - 1.105) / .026) ** 2) + .017 * sstep(1.098, y1, Y); px, py = D * .175, Y2 - 1.215; a = np.arctan2(px, py); d = np.hypot(px, py)
            if sd > 0: h += ridge * np.exp(-np.abs(D / .085) ** 1.4) * sstep(y1, 1.16, Y) * sstep(y0 + .02, y0 - .05, Y) + .0062 * (1 - 2 * np.abs(np.sin(a * rays / 2)) ** .8) * sstep(1.95, 1.65, np.abs(a)) * sstep(.055, .085, d) * fade
            else: h += -.007 * np.exp(-(D / .10) ** 2) * sstep(1.40, 1.30, Y) + .0026 * (1 - 2 * np.abs(np.sin(D * 6.5)) ** .8) * sstep(1.13, 1.20, Y) * fade
            P = s.tor(T, Y2, off + h); n = sheet_n(P); n *= np.sign((n * np.stack([np.sin(T), 0 * T, np.cos(T)], -1)).sum(-1, keepdims=True)); s.shell(f'plate{sd}', P, n, s.plate); s.edge(f'plate{sd}', P, n, s.plate, s.brass); s.cp[sd] = (P, n, u, y)
        c = s.tor(np.zeros(1), np.array([1.222]), off + .028)[0]; s.brooch(c + A(0, 0, .001), A(0, .02, 1.), .036)
        # side straps and the two broad straps over the shoulders
        for S in (1, -1):
            for yy in (1.13, 1.205):
                t = S * np.linspace(1.26, 1.88, 16); p = s.tor(t, 0 * t + yy, off + .0065); q = np.stack([np.sin(t), 0 * t, np.cos(t)], -1); s.strap(f'side{S}{yy}', p, q, .022, .0030); c = s.tor(np.array([S * 1.40]), np.array([yy]), off + .0085)[0]; s.buckle(c, A(np.cos(1.4) * S, 0, -np.sin(1.4)), A(np.sin(1.4) * S, 0, np.cos(1.4)), .022)
            F, fn = s.cp[1][:2]; K, kn = s.cp[-1][:2]; j = int(150 + S * 100); b = K[12, 150 + 100] if np.sign(K[12, 250][0]) == S else K[12, 50]; a = F[12, j]; mid = A(.5 * (a[0] + b[0]), 1.478, -.030)
            s.strap(f'should{S}', [F[34, j] + fn[34, j] * .003, a + fn[12, j] * .005, mix(a, mid, .55) + A(0, .006, .018), mid, mix(b, mid, .55) + A(0, .006, -.018), b + A(0, 0, -.006)], [fn[34, j], fn[12, j], A(0, .75, .65), A(0, 1, 0), A(0, .75, -.65), A(0, .1, -1)], .036, .0042); s.buckle(F[24, j] + fn[24, j] * .0070, A(0, -1, 0), fn[24, j], .036, sz=1.25)

    def fauld(s, off=.040, n=3):
        """Steel hoops under the waist and a pair of thigh plates on straps."""
        for h in range(n):
            y0 = 1.070 - h * .040; t = np.linspace(-1.46, 1.46, 190)
            for sd, c0 in ((1, 0.), (-1, np.pi)):
                T, Y = np.meshgrid(t + c0, np.linspace(y0, y0 - .054, 26)); f = (y0 - Y) / .054; P = s.tor(T, Y, off + .007 * h + .009 * f + .0025 * np.sin(np.pi * f) + .004 * np.exp(-np.abs(ang(T - c0) / .09) ** 1.4)); q = nrm(np.stack([np.sin(T), 0 * T + .12, np.cos(T)], -1)); s.shell(f'hoop{h}{sd}', P, q, s.plate); sweep(f'hoopr{h}{sd}', P[-1], q[-1], circ(.0030, 12), s.brass if h == n - 1 else s.plate); j = [6, 40, 78, 112, 150, 184]; s.rivets(P[6, j] + q[6, j] * .001, q[6, j], s.rb, .85, f'hp{h}{sd}')
        for S in (1, -1):
            for k in range(3):
                a, b = .925 - k * .070, .925 - k * .070 - .088; U, F = np.meshgrid(np.linspace(-1, 1, 90), np.linspace(0, 1, 44)); hw = .42 - .035 * k - .05 * F * (k == 2) - (.30 * np.clip((F - .55) / .45, 0, 1) ** 2.2 if k == 2 else 0); T = S * .60 + U * hw; Y = a + (b - a) * F; P = s.tor(T, Y, off + .030 + .005 * k + .006 * F + .004 * np.sin(np.pi * F) + .006 * np.exp(-np.abs(U / .16) ** 1.4)); q = nrm(np.stack([np.sin(T), 0 * T + .1, np.cos(T)], -1)); s.shell(f'tasset{S}{k}', P, q, s.plate); s.edge(f'tas{S}{k}', P, q, s.plate, s.brass, r=.0026, inset=.0085, band=.0060 if k == 2 else 0, every=.03, roped=k == 2)
                for x in (12, 45, 77): s.rivets([P[7, x] + q[7, x] * .001], [q[7, x]], s.rb, .85, f'tr{S}{k}{x}')
            for x in (-.22, .22): t = S * .60 + x + 0 * np.arange(7.); y = np.linspace(1.035, .905, 7); s.strap(f'tst{S}{x}', s.tor(t, y, np.linspace(off + .010, off + .040, 7)), np.stack([np.sin(t), 0 * t + .1, np.cos(t)], -1), .019, .0030, tip=False); c = s.tor(t[:1], np.array([.955]), off + .0395)[0]; s.buckle(c, A(0, -1, 0), A(np.sin(t[0]), .1, np.cos(t[0])), .019, sz=.9)

    def neck_surface(s):
        ys, th, R = s.b.ring(s.b.head_t, 1.44, 1.60, 34, 120, axis=lambda y: (0, np.interp(y, [1.44, 1.52, 1.62], [-.030, -.016, -.004])), sm=(2.5, 2.5)); s.hy, s.hR = ys, np.minimum(R, np.interp(ys, [1.44, 1.47, 1.50, 1.54], [.13, .105, .085, .080])[:, None])

    def gorget(s, top=1.535):
        """Articulated steel collar over a padded one."""
        s.neck_surface(); lie = s.shoulder_field(); axz = lambda y: np.interp(y, [1.40, 1.44, 1.52, 1.62], [-.034, -.030, -.016, -.004]); t = np.arange(180) / 180 * 2 * np.pi
        def col(T, Y, off, spread=0.): neck = bil(s.hy, s.hR, np.maximum(Y, 1.50), T % (2 * np.pi)); spread = spread * (1 - .30 * sstep(-.3, -1, np.cos(T))); r = neck + off + spread; return np.stack([np.sin(T) * r * 1.0, np.maximum(Y - .016 * np.cos(T), lie(np.sin(T) * r, np.cos(T) * r + axz(Y)) + .012 + .016 * sstep(.02, .06, off + spread) + .016 * sstep(.045, .08, off + spread)), np.cos(T) * r + axz(Y) + .020 * sstep(.035, .075, off + spread) * np.clip(np.cos(T), 0, 1)], -1)
        T, F = np.meshgrid(t, np.linspace(0, 1, 40)); pad = M.cloth('collar', s.pal['pad'], 1100, dirty=.6); ph = np.abs(np.sin(T * 17)) ** .55; P = col(T, top + .014 - .05 * F, .0085 + .0035 * ph + .004 * np.sin(np.pi * np.minimum(F * 3, 1)) - .007 * (1 - F) ** 8); gridmesh('collar', P, pad, thick=.005, wrap=True, offset=-1, flip=True, even=False)
        out = lambda T, up: nrm(np.stack([np.sin(T), 0 * T + up, np.cos(T)], -1))
        for k, (a, b, o0, o1) in enumerate(((top, top - .036, .0165, .0205), (top - .028, top - .062, .0205, .036), (top - .054, top - .114, .034, .098))):
            Y = a + (b - a) * F; bul = .0030 * np.sin(np.pi * F); P = col(T, Y, 0, mix(o0, o1, F ** (1.5 if k == 2 else 1.1)) + bul + .0045 * np.exp(-np.abs(ang(T) / .10) ** 1.4)); q = nrm(np.cross(np.roll(P, -1, 1) - np.roll(P, 1, 1), np.gradient(P, axis=0))); q *= np.sign((q * out(T, .2)).sum(-1, keepdims=True)); gridmesh(f'gorget{k}', P, s.plate, thick=.0022, wrap=True, offset=1 if (sheet_n(P, True) * q).sum() < 0 else -1, even=False)
            for e in ((0, -1) if k != 1 else (-1,)): sweep(f'gorgetr{k}{e}', P[e], q[e], rope(.0036, 180, .7) if (k, e) in ((0, 0), (2, -1)) else circ(.0022, 10), s.brass if (k, e) in ((0, 0), (2, -1)) else s.plate, closed=True)
            j = np.arange(9, 180, 18 if k < 2 else 12); i = 26 if k < 2 else 33; s.rivets(P[i, j] + q[i, j] * .0010, q[i, j], s.rb, .85, f'gor{k}')
        s.col = col

    # ---------------------------------------------------------------- arms
    def pauldrons(s, big='L', r0=.0965, lames=5):
        """Deep shoulder plates, fluted from the point of the shoulder; the shield side is larger and carries a neck guard."""
        for S, l in s.arm.items():
            sx = 1 if S == 'L' else -1; T0 = nrm(l.c[22] - l.c[0]); O0 = nrm(A(sx, .85, 0) - T0 * (A(sx, .85, 0) @ T0)); F0 = np.cross(T0, O0) * sx; F0 = F0 if F0[2] > 0 else -F0; C = l.c[0] + T0 * .004; hb = S == big; rr = r0 + .005 * hb
            pl = lambda th, q, r: C + T0 * q[..., None] + (O0 * np.cos(th)[..., None] + F0 * np.sin(th)[..., None]) * r[..., None]
            TH, PH = np.meshgrid(np.linspace(-1.80, 1.80, 200), np.linspace(-.98, 1.02, 120)); TT = TH * np.interp(PH, [-.98, -.4, .3, 1.0], [.66 + .10 * hb, .98, 1., .96]); f = sstep(-.95, -.55, PH) * sstep(1.0, .8, PH) * sstep(1.80, 1.55, np.abs(TH)); r = rr * np.cos(np.clip(PH, -1.4, .60)) ** .68; q = .090 * np.sin(PH) - .004; P = pl(TT, q, r + .0032 * (1 - 2 * np.abs(np.sin(TH * 4.5)) ** .8) * f + .004 * np.exp(-np.abs(TT / .09) ** 1.4)); n = sheet_n(P); n *= np.sign((n * (P - C)).sum(-1, keepdims=True)); s.shell('cop' + S, P, n, s.plate); s.edge('cop' + S, P, n, s.plate, s.brass, r=.0032, inset=.0110, band=.0080, every=.036)
            for m in range(lames):
                q0 = .056 + m * .030; TH, Q = np.meshgrid(np.linspace(-1.66 + .08 * m, 1.66 - .08 * m, 110), np.linspace(0, 1, 22)); r = rr + .001 - .0058 * m + .0070 * Q + .0025 * np.sin(np.pi * Q) + .0042 * np.exp(-np.abs(TH / .09) ** 1.4); P = pl(TH, q0 + Q * .041, r); n = nrm(P - (C + T0 * (q0 + Q * .041)[..., None])); s.shell(f'lame{S}{m}', P, n, s.plate, .0020); sweep(f'lrim{S}{m}', P[-1], n[-1], circ(.0026, 12) if m < lames - 1 else rope(.0034, 110, .8), s.plate if m < lames - 1 else s.brass); j = [6, -7]; s.rivets(P[8, j] + n[8, j] * .001, n[8, j], s.rb, .85, f'lm{S}{m}')
            if hb:                                                                          # the raised guard that turns a blow from the neck
                th = np.linspace(-1.15, 1.15, 120); U, V = np.meshgrid(th, np.linspace(0, 1, 30)); hgt = .062 * np.cos(U / 1.15 * np.pi / 2) ** .55; b = pl(U, 0 * U - .050, 0 * U + rr * .80); lean = nrm(A(-.30, 1., 0)); P = b + (lean * hgt[..., None] + (O0 * np.cos(U)[..., None] + F0 * np.sin(U)[..., None]) * (.010 * V ** 2)[..., None]) * V[..., None]; n = sheet_n(P); n *= np.sign((n * A(sx, 0, 0)).sum()); s.shell('haute' + S, P, n, s.plate); sweep('hauter' + S, P[-1], n[-1], rope(.0034, 120, .8), s.brass); j = np.arange(10, 112, 11); s.rivets(P[5, j] + n[5, j] * .001, n[5, j], s.rb, .85, 'hau' + S)
            t = np.linspace(1.42, 2 * np.pi - 1.42, 40); t = t if sx > 0 else -t; q = np.full(40, .175); s.strap('spst' + S, l.pt(t, q, .0285)[::3], l.dirs(t, q)[0][::3], .018, .0028, tip=False)

    def vambraces(s):
        """Closed steel forearms, winged elbows and flared cuffs over leather gloves."""
        for S, l in s.arm.items():
            fl = S == 'R'; a, b = l.len - .200, l.len - .030; t = np.arange(120) / 120 * 2 * np.pi; Q0 = np.linspace(a, b, 80); T, Q = np.meshgrid(t, Q0); f = (Q - a) / (b - a); r = np.maximum(l.rad(T, Q), 0) + .0270 + .0035 * (1 - f); r = gaussian_filter(r, (5, 6), mode=('nearest', 'wrap')) + .0032 * np.exp(-((f - 1) / .05) ** 2) + .003 * np.exp(-(f / .05) ** 2) + .0045 * np.exp(-np.abs(ang(T) / .12) ** 1.4); r += -.0014 * np.exp(-((np.abs(ang(T)) - 1.55) / .018) ** 2); P = l.pt(T, Q, r=r); d = l.dirs(T, Q)[0]; gridmesh('vamb' + S, P, s.plate, thick=.0022, wrap=True, flip=fl, offset=-1, even=False); s.vr = getattr(s, 'vr', {}); s.vr[S] = (Q0, r)
            for e in (0, -1): sweep(f'vambr{S}{e}', P[e], d[e], rope(.0032, 120, .8), s.brass, closed=True)
            for g in (.16, .84):
                i = int(g * 79); sweep(f'vambb{S}{g}', P[i] + d[i] * .0006, d[i], rrect(.0085, .0017, .0007), s.brass, closed=True); s.rivets(P[i, ::12] + d[i, ::12] * .0018, d[i, ::12], s.rb, .7, f'vb{S}{g}')
            for g in (.30, .68):
                q = np.full(90, a + (b - a) * g); th = np.linspace(-2.2, 2 * np.pi - 2.3, 90); p = l.pt(th, q, r=bil(Q0, r, q, th % (2 * np.pi)) + .0005); s.strap(f'brs{S}{g}', p[::3], l.dirs(th, q)[0][::3], .015, .0026, s.lea2, tip=False, n=160); i = 14; s.buckle(p[i] + l.dirs(th, q)[0][i] * .003, p[i + 1] - p[i - 1], l.dirs(th, q)[0][i], .015, sz=.8)
            # elbow: a pointed cap with a fan guarding the inside of the joint
            qe = np.linalg.norm(sol.EL - sol.SH); F = np.arctan2(*[l.dirs(np.array([x]), np.array([qe]))[0][0] @ A(0, 0, -1.) for x in (np.pi / 2, 0.)]); TH, PH = np.meshgrid(np.linspace(-1.75, 1.75, 120), np.linspace(-1, 1, 80)); q = qe + PH * .062; wing = .030 * np.exp(-(((np.abs(TH) - 1.45)) / .30) ** 2) * np.exp(-(PH / .62) ** 2) * (np.sign(TH) == (-1 if S == 'L' else 1)); r = np.interp(q, [qe - .07, qe, qe + .07], [.066, .064, .060]) + .020 * np.cos(PH * 1.45) * np.cos(TH * .75).clip(0) + .005 * np.exp(-np.abs(TH / .10) ** 1.4) + wing + .0018 * (1 - 2 * np.abs(np.sin(TH * 5)) ** .8) * sstep(1, .7, np.abs(PH)); P = l.pt(F + TH * (1 - .10 * PH ** 2), q, r=r); n = l.dirs(F + TH, q)[0]; s.shell('elbow' + S, P, n, s.plate); s.edge('elbow' + S, P, n, s.plate, s.brass, r=.0028, inset=.009, band=.0065, every=.034)
            # cuff
            q = np.linspace(l.len - .085, l.len + .018, 40); T, Q = np.meshgrid(t, q); f = (Q - q[0]) / (q[-1] - q[0]); r = bil(Q0, r_ := s.vr[S][1], np.clip(Q, a, b), T) * (1 - .10 * f) + .006 + .016 * (1 - f) ** 1.6; P = l.pt(T, Q, r=r); d = l.dirs(T, np.clip(Q, 0, l.len))[0]; gridmesh('gcuff' + S, P, s.lea, thick=.0032, wrap=True, flip=fl, offset=-1, even=False); sweep('gcuffr' + S, P[0], d[0], rrect(.011, .0070, .003, base=-.0040), s.lea2, closed=True); s.stitch(np.r_[P[4], P[4, :1]], np.r_[d[4], d[4, :1]], s.thr); s.stitch(np.r_[P[7], P[7, :1]], np.r_[d[7], d[7, :1]], s.thr)

    def padded_sleeves(s):
        """Quilted sleeves, creased at the elbow, stitched down every channel."""
        for S, l in s.arm.items():
            nch, k = 15, 14; q = np.linspace(.16, l.len + .002, 230); t = np.arange(nch * k) / (nch * k) * 2 * np.pi; T, Q = np.meshgrid(t, q); puff = np.abs(np.sin(T * nch / 2)) ** .55; el = np.exp(-((Q - .285) / .055) ** 2); inn = .5 + .5 * np.cos(T - (-np.pi / 2 if S == 'L' else np.pi / 2)); n1 = noise(np.stack([np.cos(T), Q * 9, np.sin(T)], -1).reshape(-1, 3), 1.6, 2).reshape(T.shape); n2 = noise(np.stack([np.cos(T) * .06, Q, np.sin(T) * .06], -1).reshape(-1, 3) + 3, 34, 3).reshape(T.shape)
            P = l.pt(T, Q, .013 + puff * .0055 + np.sin(Q * 210 + np.sin(T * 2 + Q * 31) * 1.6 + n1 * 2.5) * (.0014 + .0028 * el * inn) + n2 * .0045 - .006 * sstep(l.len - .045, l.len, Q)); d = l.dirs(T, Q)[0]; gridmesh('gamb_sl' + S, P, s.linen, thick=.004, wrap=True, offset=-1, flip=S == 'R'); [s.stitch(P[3:-3, c * k], d[3:-3, c * k], s.thr, .006, .0042, .0005) for c in range(nch)]

    def shoulder_field(s, reach=.27, cells=90):
        """Height of the body over the shoulders, so things can lie on them."""
        from mathutils import Vector
        g = np.linspace(-reach, reach, cells); X, Z = np.meshgrid(g, g); H = np.full(X.shape, np.nan); sel = ~np.isin(s.b.dom, ['head', 'handL', 'handR']); t = s.b.T(sel)
        for i in np.ndindex(X.shape): h = t.ray_cast(Vector((X[i], 1.56, Z[i])), Vector((0, -1, 0)), .6); H[i] = h[0][1] if h[0] is not None else np.nan
        H = np.where(np.isnan(H), 1.10, H); H = gaussian_filter(H, 1.5); return lambda x, z: _bilin(g, H, x, z)

    def mantle(s, reach=.215):
        """Mail collar spread over the shoulders, over a padded one."""
        f = s.shoulder_field(); ax = -.028
        def fn(u, v):
            t = u * 2 * np.pi; r0 = .068; r = r0 + v; x, z = np.sin(t) * r * 1.0, ax + np.cos(t) * r * (.92 - .25 * sstep(.10, .20, r)); y = f(x, z) - .012 * sstep(.2, .7, np.cos(t)); hang = 1.440 - 1.05 * np.maximum(r - .085, 0); return np.stack([x, np.maximum(y, hang) + .015 + .0016 * np.sin(t * 9 + v * 60), z], -1)
        s.sheets = getattr(s, 'sheets', {}); s.sheets['mantle'] = (fn, reach - .068); from armor import mail; mail('mantle', fn, reach - .068, s.mail, seed=7); T, Q = np.meshgrid(np.arange(140) / 140, np.linspace(0, reach - .070, 40)); P = fn(T, Q); P[..., 1] -= .0060; gridmesh('mantle_pad', P, M.cloth('mpad', s.pal['pad'], 1100, dirty=.7), thick=.004, wrap=True, offset=0, even=False)

    # ---------------------------------------------------------------- cloth
    def leg_collider(s, off=.03):
        b = s.b; t = np.arange(80) / 80 * 2 * np.pi; T, Y = np.meshgrid(t, np.linspace(1.12, .86, 14)); P = s.tor(T, Y, .046); V, F = [P.reshape(-1, 3)], [np.array([[i * 80 + j, i * 80 + (j + 1) % 80, (i + 1) * 80 + (j + 1) % 80, (i + 1) * 80 + j] for i in range(13) for j in range(80)])]; k = P.size // 3
        for S in 'LR': q = b.f[np.isin(b.dom, ['leg' + x + S for x in ('A', 'B')] + ['hips'])[b.f].all(1)]; u, inv = np.unique(q, return_inverse=True); n = smooth_normals(b.p, np.r_[q[:, :3], q[:, [0, 2, 3]]]); V.append(b.p[u] + n[u] * off); F.append(inv.reshape(-1, 4) + k); k += len(u)
        o = mesh('collider', B(np.concatenate(V)), np.concatenate(F)); o.hide_render = True; m = o.modifiers.new('c', 'COLLISION'); o.collision.thickness_outer = .004; o.collision.cloth_friction = 12; return o

    def coat_skirt(s, mat, bottom=.42, top=1.045, off=.030, folds=15, gap=.10, name='skirt', trim=None, flare=.42):
        """Long split skirts of a riding coat, draped over the legs."""
        nu, nv = 190, 56; t = np.linspace(gap, 2 * np.pi - gap, nu); v = np.linspace(0, 1, nv); T, F = np.meshgrid(t, v); Y = top - F * (top - bottom); g = (np.sin(T * folds + 1.3 * np.sin(T * 3)) * .6 + np.sin(T * folds * .5 + 2) * .4) * (.004 + .034 * F) * sstep(0, .12, F); P = s.tor(T, np.maximum(Y, .90), off + g + flare * np.maximum(top - .10 - Y, 0) * .5); P[..., 1] = Y
        s.leg_collider(); idx = np.arange(nu); P = s.drape(f'{s.who}_{name}', P, False, (np.r_[idx, idx + nu], np.ones(2 * nu)), 46, mass=.45, bend=2.2, stretch=25, quality=5); n = sheet_n(P); n *= np.sign((n * (P * [1, 0, 1])).sum(-1).mean()); gridmesh(name, P, mat, even=False, thick=.0050, offset=0, sub=1); s.fuzz(P, n, s.fz, 22000)
        for e in (P[:, 0], P[-1], P[:, -1][::-1]): m = nrm(np.stack([e[:, 0], 0 * e[:, 0], e[:, 2]], 1)); s.stitch(e + m * .003 + A(0, .010, 0) * (e is not None), m, s.thr, .007, .005, .0006)
        return P

    def clear_of_plate(s, P, off=.064):
        """Lift draped cloth off the collar, back plate, hoops and mail wherever it sank in, and carry the folds along."""
        x, y, z = P[..., 0], P[..., 1], P[..., 2]; t = np.arctan2(x, z); r = np.hypot(x, z); body = bil(s.ys, s.R, np.clip(y, .93, 1.45), t % (2 * np.pi)) + off + .022 * sstep(1.12, 1.0, y) + np.maximum(.93 - y, 0) * .17; need = np.maximum(body * (y < 1.45), np.interp(y, [1.36, 1.41, 1.455, 1.50, 1.52], [0, .196, .190, .152, .122])); need = np.maximum.accumulate(need * (z < 0), 0)      # it hangs from its widest point and never tucks in below
        push = np.where(z < 0, np.maximum(need - r, 0), 0) * sstep(.52, .72, y); push = np.maximum(push, gaussian_filter(push, (6, 5))); push[0] *= .5; lane = np.arange(P.shape[1]) / P.shape[1]; fold = .5 + .5 * np.sin(lane * 62 + 2.2 * np.sin(lane * 17)); P = P + np.stack([np.sin(t), 0 * t, np.cos(t)], -1) * push[..., None]
        # from the shoulder blades down it is a curtain, folded, not a second skin
        deep = np.interp(y, [.25, .60, .95, 1.25, 1.38, 1.45], [.345, .320, .290, .245, .200, .10]) + (.034 * fold ** 1.3 - .010) * sstep(1.42, .95, y); k = .02; P[..., 2] = -k * np.log(np.exp(-P[..., 2] / k) + np.exp(deep / k)); return P

    def draped_cloak(s, mat, L=1.32, collar=None, top=None):
        """Heavy cloak hung behind the shoulder plates from two badges."""
        nu, nv = 110, 105; u = np.linspace(-1, 1, nu); a = u * 1.95; top = np.stack([.168 * np.sin(np.clip(a, -1.62, 1.62)) - .010 * np.sign(u) * sstep(.83, 1, np.abs(u)), 1.512 - .026 * np.abs(np.sin(a)) - .030 * sstep(.75, 1., np.abs(u)), -.040 - .116 * np.cos(a)], -1) if top is None else top; F = np.linspace(0, 1, nv) ** 1.1; T, Q = np.meshgrid(u, F); back = sstep(.99, .70, np.abs(T)); fl = 1 + .62 * sstep(0, .16, Q) + .62 * Q; g = np.sin(T * 13 + 1.2 * np.sin(T * 3)) * (.003 + .030 * Q) * sstep(0, .10, Q); ease = sstep(0, .13, Q)
        P = np.stack([top[None, :, 0] * fl, top[None, :, 1] - Q * L, mix(top[None, :, 2], -.232 - .03 * np.cos(T * 1.5), ease) - Q * .16 + g], -1); idx = np.arange(nu); rows = np.arange(4, nv) * nu
        s.collider(.074, True); pins = np.r_[idx, rows, rows + nu - 1, rows + nu // 4, rows + 3 * nu // 4]; P = s.drape(f'{s.who}_cloak', P, False, (pins, np.r_[np.ones(nu), np.full(len(rows) * 2, .30), np.full(len(rows) * 2, .12)]), 56, mass=.42, bend=3.5, stretch=25, quality=5); P = s.clear_of_plate(P); n = sheet_n(P); gridmesh('cloak', P, mat, even=False, thick=.0050, offset=0, sub=1); s.fuzz(P, n, s.fz, 26000); s.fuzz(P, -n, s.fz, 26000, seed=3); s.cl = P
        # rolled collar along the top edge
        e = P[0]; m = nrm(np.gradient(e, axis=0)); o = nrm(np.stack([e[:, 0], 0 * e[:, 0] + .10, e[:, 2] + .02], 1)); rr = .011 + .003 * noise(e * 1.0, 40, 3); sweep('cloak_roll', e + A(0, .004, 0), o, np.array([circ(x, 16, .8) * [1, 1] for x in rr]), mat, sub=1); return P

    def chain(s, a, b, sag, mat, link=.0125, r=.0014):
        t = np.linspace(0, 1, 200); C = a + (b - a) * t[:, None] + A(0, -1, .10) * (sag * 4 * t * (1 - t))[:, None]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; n = int(L[-1] / (link * .74)); q = (np.arange(n) + .5) / n * L[-1]; p = np.stack([np.interp(q, L, C[:, k]) for k in range(3)], 1); T = nrm(np.gradient(p, axis=0)); N = nrm(A(0, .15, 1.) - T * (T @ A(0, .15, 1.))[:, None]); S = np.cross(T, N); al = np.where(np.arange(n) % 2, 1., 0.)[:, None] * 1.25 + .2; Z = N * np.cos(al) + S * np.sin(al); Y = np.cross(Z, T); a_ = np.arange(26) / 26 * 2 * np.pi; pr = proto('link', *_link(a_, link * .5, link * .34, r), mat); instances('chain', pr, p, np.stack([T, Y, Z], -1))

    def braid_path(s, side=1, end=1.27, off=.074):
        """From the nape, round the collar, over the armor and down the chest."""
        P = [(.016, 1.566, -.100), (.052 * side, 1.545, -.098), (.098 * side, 1.527, -.058), (.122 * side, 1.510, .000), (.118 * side, 1.488, .058)]
        for y, t in ((1.445, .62), (1.40, .56), (1.35, .50), (end, .45)): P.append(s.tor(np.array([t * side]), np.array([y]), off + .010 * (y > 1.42) + .014 * np.exp(-((y - 1.33) / .06) ** 2))[0])
        return P

    # ---------------------------------------------------------------- fur
    def fur(s, P, mats, count, length, lie, key=None, name='fur', k=8, stand=.62, clump=.85, seed=5, r=(.00007, .00013)):
        """Hair growing out of a sheet P (rows run the way the coat lies): long guard hairs over a dense short undercoat."""
        import hair as H
        rng = np.random.default_rng(seed); n = sheet_n(P); n *= np.sign((n * lie).sum()); down_ = nrm(np.gradient(P, axis=0) + 1e-9); nv, nu = P.shape[:2]; a = np.linalg.norm(np.cross(P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1]), axis=2).ravel(); a /= a.sum()
        for tag, m, L0, st in (('g', count, 1., stand), ('u', int(count * .8), .45, stand * 1.5)):
            q = rng.choice(len(a), m, p=a); i, j = q // (nu - 1), q % (nu - 1); x, y = rng.uniform(0, 1, (2, m, 1)); at = lambda V: (V[i, j] * (1 - x) + V[i, j + 1] * x) * (1 - y) + (V[i + 1, j] * (1 - x) + V[i + 1, j + 1] * x) * y
            p, nn, d = at(P), nrm(at(n)), at(down_); lk = noise(p * A(1, .6, 1) + 5, 34, 2); L = length(p) * L0 * rng.uniform(.55, 1.1, m) * (.75 + .6 * lk); side = np.cross(nn, d) * ((lk - .5) * 2.6)[:, None]; g = H.grow(p - nn * .001, nn, nrm(nn * st + d + side + rng.normal(0, .12, (m, 3))), L, k, rng, grav=.5, wob=.75, clump=clump, clumpn=44); H.lay(name + tag, g, mats, rng, r, key=None if key is None else sat(key(p) + .25 * (tag == 'u')))

    def hide(s, length, neck=.074, off=.048, nt=150, nv=90, gap=.36, body=.068):
        """A skin thrown over the shoulders: from the neck outward over whatever the body does, then straight down. length(t) is measured along it."""
        f = s.shoulder_field(.36, 120); ax = -.030; t = np.linspace(gap, 2 * np.pi - gap, nt); rs = np.linspace(neck, .335, 160); C = np.zeros((nv, nt, 3)); O = np.stack([np.sin(t), 0 * t, np.cos(t)], -1)
        for i, a in enumerate(t):
            x, z = np.sin(a) * rs, ax + np.cos(a) * rs * (.95 - .15 * abs(np.cos(a))); h = np.maximum(f(x, z) + off, 1.492 - 1.05 * np.maximum(rs - .085, 0)); h = np.minimum(h, 1.512 + .060 * sstep(.09, .20, rs)); e = next((q for q in range(20, 160) if h[q] < 1.450 - .150 * np.sin(a) ** 2), 159); y = np.linspace(h[e], h[e] - .95, 120)[1:]; r0 = np.hypot(x[e], z[e]); lim = bil(s.ys, s.R, np.clip(y, .93, 1.44), (np.arctan2(x[e], z[e]) % (2 * np.pi)) + 0 * y) + body + .075 * sstep(1.12, .78, y); R = np.maximum(r0, np.maximum.accumulate(np.minimum(lim, r0 + .16))) if abs(np.sin(a)) < .85 else r0 + 0 * y
            u = np.array([x[e], z[e]]) / r0; L = np.r_[np.c_[x[:e + 1], h[:e + 1], z[:e + 1]], np.c_[u[0] * R, y, u[1] * R]]; c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]; q = np.linspace(0, length(a), nv); C[:, i] = np.stack([np.interp(q, c, L[:, k]) for k in range(3)], -1)
        P = np.stack([gaussian_filter(C[..., k], (2.5, 4), mode='nearest') for k in range(3)], -1); low = sstep(1.42, 1.0, P[..., 1]); P += O[None] * ((.012 * np.sin(t * 11 + 1.5 * np.sin(t * 4)) + .008)[None] * low)[..., None]; return P

    # ---------------------------------------------------------------- hung from the belt
    def horn(s, t=-1.05, y=.93, off=.115, R=.135, r1=.034):
        """A great ox horn bound in iron, slung at the hip, mouth forward."""
        from mats import NT; k = NT('horn'); p = k.n('TexCoord').outputs['Object']; b = k.n('BsdfPrincipled', i={'Base Color': k.ramp(k.noise(26, 5, .65, p), [(.30, (.028, .018, .011)), (.52, (.11, .068, .036)), (.72, (.30, .215, .125))]), 'Roughness': .34, 'Coat Weight': .25}); k.put(b.inputs['Normal'], k.bump(k.noise(240, 4, .7, p), .25, .0006)); k.put(k.out.inputs[0], b)
        c = s.tor(np.array([t]), np.array([y]), off)[0]; n = A(np.sin(t), 0, np.cos(t)); f = nrm(np.cross(A(0, 1, 0), n)); f = f if f[2] > 0 else -f; a = np.linspace(-2.75, .15, 170); u = np.linspace(0, 1, 170); pt = c + f * (np.cos(a) * R)[:, None] + A(0, 1, 0) * (np.sin(a) * R)[:, None] + n * (.030 * np.sin(u * 3))[:, None]; rad = .0085 + (r1 - .0085) * u ** 1.25; rad *= 1 + .02 * noise(np.c_[u * 9, 0 * u, 0 * u], 1.5, 3); N = np.tile(n, (170, 1)); ring = lambda q, k_=40: np.array([circ(x, k_, .94) for x in q])
        sweep('horn', pt, N, ring(rad), k.m, capz=False); sweep('horn_in', pt[60:], N[60:], ring(rad[60:] * .86), s.dark, capz=False)
        for i0, i1, g in ((0, 10, .0030), (62, 70, .0020), (112, 120, .0020), (158, 170, .0024)): j = np.arange(i0, i1); sweep('horn_band', pt[j], N[j], ring(rad[j] + g), s.steel)
        for i in (66, 116): q = pt[i]; s.strap(f'horn_st{i}', [q + A(0, .034 if i > 100 else .024, 0), q + A(0, .06, 0) - n * .010, s.tor(np.array([t + (.16 if i > 100 else -.10)]), np.array([1.05]), .060)[0]], [n, n, n], .013, .003, s.lea2, tip=False)

    def lamp(s, t=-1.18, y=.985, off=.092, h=.125):
        """A working storm lantern in brass, still lit."""
        c = s.tor(np.array([t]), np.array([y]), off)[0]; ring = lambda r, z0, z1, k=28: None; a = np.arange(40) / 40 * 2 * np.pi
        def lathe(name, prof, mat, **k): P = np.array([[c + A(np.sin(x) * r, z, np.cos(x) * r) for x in a] for r, z in prof]); gridmesh(name, P, mat, wrap=True, flip=True, **k)
        R = .034; zb = -h - .035; lathe('lamp_base', [(1e-4, zb), (R * .9, zb), (R * 1.08, zb + .003), (R * 1.08, zb + .009), (R * .92, zb + .012), (R * .86, zb + .020), (R * .55, zb + .022), (1e-4, zb + .022)], s.brass); zt = zb + h * .74
        lathe('lamp_cap', [(R * .80, zt - .001), (R * 1.12, zt), (R * 1.14, zt + .003), (R * .95, zt + .008), (R * .55, zt + .017), (R * .42, zt + .019), (R * .42, zt + .024), (R * .52, zt + .026), (R * .30, zt + .032), (1e-4, zt + .034)], s.brass)
        g = NT('lampglass'); g.put(g.out.inputs[0], g.n('BsdfPrincipled', i={'Base Color': (.95, .97, .93), 'Roughness': .06, 'Transmission Weight': 1., 'IOR': 1.2})); lathe('lamp_glass', [(R * .74, zb + .021), (R * .80, zb + .035), (R * .80, zt - .012), (R * .74, zt)], g.m)
        f = NT('flame'); f.put(f.out.inputs[0], f.n('Emission', i={'Color': (1., .42, .10), 'Strength': 26.})); lathe('lamp_flame', [(1e-4, zb + .026), (.0045, zb + .032), (.0058, zb + .038), (.0040, zb + .048), (.0015, zb + .058), (1e-4, zb + .063)], f.m); lathe('lamp_wick', [(.0020, zb + .020), (.0020, zb + .028), (1e-4, zb + .028)], s.dark)
        for x in np.arange(4) / 4 * 2 * np.pi + .4: o = A(np.sin(x), 0, np.cos(x)); sweep('lamp_post', np.array([c + o * R * .98 + A(0, z, 0) for z in np.linspace(zb + .008, zt + .002, 5)]), np.tile(o, (5, 1)), circ(.0022, 10), s.brass)
        for z in (.33, .66): x = a; sweep('lamp_guard', np.array([c + A(np.sin(q) * R, mix(zb + .02, zt, z), np.cos(q) * R) for q in x]), np.stack([np.sin(x), 0 * x, np.cos(x)], -1), circ(.0013, 8), s.brass, closed=True)
        d = nrm(A(np.cos(t), 0, -np.sin(t))); x = np.linspace(0, 2 * np.pi, 30, endpoint=False); sweep('lamp_ring', c + A(0, zt + .046, 0) + d * (np.sin(x) * .013)[:, None] + A(0, 1, 0) * (np.cos(x) * .013)[:, None], np.tile(np.cross(d, A(0, 1, 0)), (30, 1)), circ(.0018, 10), s.brass, closed=True)
        n = A(np.sin(t), 0, np.cos(t)); s.strap('lampst', [c + A(0, zt + .058, 0) + n * -.004, c + A(0, zt + .10, 0) - n * .012, s.tor(np.array([t]), np.array([1.055]), .062)[0]], [n, n, n], .016, .0030, s.lea2, tip=False)
        l = bpy.data.lights.new('lamp', 'POINT'); l.energy = .55; l.color = (1., .50, .18); l.shadow_soft_size = .008; o = bpy.data.objects.new('lamp_light', l); o.location = B(c + A(0, zb + .042, 0)); bpy.context.scene.collection.objects.link(o)

    def scabbard(s, L=.86):
        a = s.tor(np.array([1.42]), np.array([1.02]), .080)[0]; d = nrm(A(.06, -.80, -.56)); c = a + d * np.linspace(-.02, L, 90)[:, None]; n = nrm(A(1, .05, .1) - d * (A(1, .05, .1) @ d)); w = np.interp(np.linspace(0, 1, 90), [0, .8, .97, 1], [.0315, .0230, .0150, .004]); pr = np.array([np.c_[np.sign(np.cos(q := np.arange(28) / 28 * 2 * np.pi)) * np.abs(np.cos(q)) ** .9 * x, np.sin(q) * min(.0095, x * .5)] for x in w]); sweep('scab', c, np.tile(n, (90, 1)), pr, s.lea2); j = np.arange(0, 9); sweep('scab_throat', c[j], np.tile(n, (9, 1)), pr[j] * 1.13, s.brass); j = np.arange(74, 90); sweep('scab_chape', c[j], np.tile(n, (16, 1)), pr[j] * 1.14, s.brass)
        for z in (14, 30): sweep('scab_band', c[z - 3:z + 3], np.tile(n, (6, 1)), pr[z] * 1.16, s.brass); s.strap(f'scabst{z}', [c[z] + n * .012, c[z] + A(.012, .05, .02), s.tor(np.array([1.15 + .5 * (z > 20)]), np.array([1.055]), .062)[0]], [n, n, n], .018, .003, s.lea2, tip=False)

    # ---------------------------------------------------------------- legs and feet
    def hose(s, color=(.050, .040, .032)):
        """Woollen hose, wrinkled behind the knee."""
        mat = M.cloth('hose', color, 900, dirty=.8, twill=True, hem=.25); s.legs_ = {}
        for S, sx in (('L', 1), ('R', -1)):
            m = A(sx, 1, 1); l = s.legs_[S] = Limb(s.b, s.b.leg_t[S], [sol.HI * m, sol.KN * m, sol.AN * m], A(sx, 0, 0)); l.R = np.minimum(l.R, .105); t = np.arange(80) / 80 * 2 * np.pi; T, Q = np.meshgrid(t, np.linspace(.10, .56, 150)); w = np.sin(Q * 150 + np.sin(T * 2 + Q * 25) * 2) * (.0016 + .003 * np.exp(-((Q - .43) / .07) ** 2)); gridmesh('hose' + S, l.pt(T, Q, .008 + w), mat, thick=.003, wrap=True, flip=S == 'R')

    def greaves(s, off=.034):
        """Hose, winged knee caps and ridged shin plates, buckled behind."""
        s.hose()
        for S, l in s.legs_.items():
            F = np.pi / 2 * (-1 if S == 'L' else 1); F = F if l.dirs(np.array([F]), np.array([.6]))[0][0][2] > 0 else -F; end = l.len - .050; TH, Q = np.meshgrid(np.linspace(-1.50, 1.50, 130), np.linspace(.520, end, 130)); f = (Q - .520) / (end - .520); r = gaussian_filter(l.rad(F + TH, Q), 6) + off + .0065 * np.exp(-np.abs(TH / .12) ** 1.4) + .005 * np.exp(-((f - 1) / .05) ** 2) + .0014 * (1 - 2 * np.abs(np.sin(TH * 5)) ** .8) * sstep(.35, .1, f) * sstep(0, .05, f); P = l.pt(F + TH * (1 - .12 * f), Q, r=r); n = l.dirs(F + TH, Q)[0]; s.shell('greave' + S, P, n, s.plate); s.edge('greave' + S, P, n, s.plate, s.brass, r=.0028, inset=.0095, band=.0065)
            for q0 in (.60, .75): th = np.linspace(F + 1.35, F + 2 * np.pi - 1.35, 40); q = 0 * th + q0; p = l.pt(th, q, off - .004); d = l.dirs(th, q)[0]; s.strap(f'gst{S}{q0}', p[::3], d[::3], .020, .003, tip=False); s.buckle(p[8] + d[8] * .0035, p[9] - p[7], d[8], .020)
            TH, PH = np.meshgrid(np.linspace(-1.50, 1.50, 120), np.linspace(-1, 1, 90)); q = .437 + PH * .078; wing = .026 * np.exp(-((np.abs(TH) - 1.30) / .26) ** 2) * np.exp(-(PH / .55) ** 2) * (np.sign(TH) * F < 0); r = gaussian_filter(l.rad(F + TH, q), 4) + off - .002 + .022 * np.cos(PH * 1.45) * np.cos(TH * .8) + .005 * np.exp(-np.abs(TH / .10) ** 1.4) + wing; P = l.pt(F + TH * (1 - .16 * PH ** 2), q, r=r); n = l.dirs(F + TH, q)[0]; s.shell('knee' + S, P, n, s.plate); s.edge('knee' + S, P, n, s.plate, s.brass, r=.0028, inset=.009, band=.0065, every=.034)

    def tall_boots(s, top=.47, mat=None, slim=1., strap=(.135,), turn=True):
        """Boots built like boots: shaft and vamp in one bent tube, creased at the ankle and toe, on a welted sole with a stacked heel."""
        mat = mat or s.bootl
        for S, sx in (('L', 1), ('R', -1)):
            yaw = .10 * sx; F = A(np.sin(yaw), 0, np.cos(yaw)); X = A(np.cos(yaw), 0, -np.sin(yaw)); an = sol.AN * A(sx, 1, 1); kn = sol.KN * A(sx, 1, 1); g0 = A(an[0], 0, an[2])
            # path from the calf down through the ankle and out to the toe; each ring has a width, a front and a back reach
            key = [  # along-foot z, height, tilt (0 level ring, 1 upright ring), half width, front/top reach, back/bottom reach
                (None, top, 0, .066, .064, .070), (None, .36, 0, .064, .061, .072), (None, .26, 0, .056, .054, .060), (None, .175, .02, .046, .050, .054), (.004, .125, .12, .0425, .053, .064), (.014, .100, .32, .0410, .050, .088), (.024, .088, .47, .0405, .047, .116), (.036, .076, .62, .0410, .043, .112), (.070, .060, .84, .0415, .033, .058), (.108, .047, .97, .0450, .026, .045), (.142, .040, 1, .0475, .0225, .038), (.172, .036, 1, .0455, .020, .034), (.198, .033, 1, .0385, .0175, .031), (.215, .030, 1, .0270, .0135, .027), (.2235, .028, 1, .0150, .0080, .016), (.2265, .027, 1, .0004, .0004, .0004)]
            c = []; 
            for z, y, *_ in key: c.append(g0 + F * z + A(0, y, 0) if z is not None else mix(an, kn, (y - an[1]) / (kn[1] - an[1])) + A(0, 0, .002))
            K = np.array([[*p, *k[2:]] for p, k in zip(c, key)]); K[:4, 4:] *= np.array([slim, slim, slim, mix(1, slim, .4)])[:, None]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(K[:, :3], axis=0), axis=1))]; from scipy.interpolate import PchipInterpolator; m, nt = 230, 110; q = np.linspace(0, L[-1], m); q = L[-1] * (1 - (1 - q / L[-1]) ** 1.25); I = PchipInterpolator(L, K, axis=0)(q); th = np.arange(nt) / nt * 2 * np.pi; ct, st = np.cos(th), np.sin(th); P = np.zeros((m, nt, 3)); N = P.copy()
            for i in range(m):
                tilt = I[i, 3] * np.pi / 2; up = F * np.cos(tilt) + A(0, 1, 0) * np.sin(tilt); w, fr, bk = I[i, 4:]; sq = 1.06 if I[i, 3] > .5 else 1.; a = np.sign(st) * np.abs(st) ** (1 / sq); P[i] = I[i, :3] + X * (a * w)[:, None] + up * (np.where(ct > 0, ct * fr, ct * bk))[:, None]; N[i] = nrm(X * (a / w)[:, None] + up * np.where(ct > 0, ct / fr, ct / bk)[:, None])
            y = P[..., 1]; along = (P - g0) @ F; front = np.clip(ct, 0, 1)[None] * np.ones((m, 1)); nz = noise((P + N * 0).reshape(-1, 3) + (3 if sx > 0 else 9), 26, 4).reshape(m, nt)
            ank = np.exp(-((y - .150) / .050) ** 2) * (along < .09); toe = np.exp(-((along - .118) / .024) ** 2) * front * (y > .035); soft = sstep(.17, .30, y)
            w1 = np.sin(y * 175 + np.sin(th * 2 + 1)[None] * 1.7 + nz * 3.6); w2 = np.sin(along * 330 + nz * 4 + np.sin(th * 3)[None] * .6); d = .0052 * ank * np.sign(w1) * np.abs(w1) ** .75 + .0021 * toe * w2 + soft * (.0045 * nz + .0024 * np.sin(y * 62 + np.cos(th + sx)[None] * 2 + nz * 4)) + .0012 * noise(P.reshape(-1, 3), 80, 3).reshape(m, nt); d += .0016 * sstep(.166, .163, along) * 0 + .0018 * sstep(.158, .1605, along) * (y < .09)      # toe cap
            d *= np.minimum(1, np.arange(m)[::-1] / 14.)[:, None]; P = P + N * d[..., None]; solet = lambda z: .012 + .013 * sstep(.045, .020, z); fl = solet((P - g0) @ F); low = P[..., 1] < fl; P[..., 1] = np.where(low, fl - .0005, P[..., 1]); n = sheet_n(P, True); n *= np.sign((n * N).sum()); gridmesh('boot' + S, P, mat, thick=.0035, wrap=True, offset=-1 if (sheet_n(P, True) * N).sum() > 0 else 1, even=False)
            # sole, heel and welt from the footprint
            z = np.linspace(-.071, .226, 90); half = lambda z, sd: np.interp(z, [-.0720, -.067, -.053, -.02, .03, .075, .115, .145, .175, .200, .216, .226], [.004, .018, .029, .034, .0325, .0375, .0465 if sd * sx > 0 else .0440, .0480 if sd * sx > 0 else .0435, .0445 if sd * sx > 0 else .0390, .0360 if sd * sx > 0 else .0310, .0225, .003]); pt = np.r_[np.c_[half(z, 1), z], np.c_[-half(z, -1), z][::-1]]; pt = np.stack([gaussian_filter1d(pt[:, k], 1.6, mode='wrap') for k in (0, 1)], 1); W3 = lambda k, y: g0 + X * (pt[:, :1] * k) + F * ((pt[:, 1:] - .07) * k + .07) + A(0, 1, 0) * np.broadcast_to(np.asarray(y, float).reshape(-1, 1), (len(pt), 1)); s0 = solet(pt[:, 1])
            gridmesh('sole' + S, np.array([W3(.02, s0 - .008), W3(1.03, s0 - .0085), W3(1.075, s0 - .0070), W3(1.075, s0 - .0008), W3(1.06, s0 + .0006), W3(.80, s0 + .0008)]), s.sole, wrap=True); hz = np.linspace(-.0715, .012, 40); hp = np.r_[np.c_[half(hz, 1), hz], np.c_[-half(hz, -1), hz][::-1]]
            for k in range(3): V = lambda q, y: g0 + X * hp[:, :1] * q + F * (hp[:, 1:] + .03) * q - F * .03 + A(0, y, 0); y0 = .0002 + k * .0056; gridmesh('heel' + S, np.array([V(.02, y0), V(1.045, y0), V(1.06, y0 + .001), V(1.06, y0 + .0044), V(1.045, y0 + .0054), V(.02, y0 + .0054)]), s.sole, wrap=True)
            wl = W3(1.030, s0 + .0012); s.stitch(np.r_[wl, wl[:1]], np.tile(A(0, 1., 0), (len(wl) + 1, 1)), s.thr, .0062, .0045, .0007)
            # seams: up the back, along the toe cap, and a turned cuff
            r0, i1 = n[..., :], int(np.argmin(np.abs(I[:, 1] - .10))); b = nt // 2
            for db in (-1, 1): s.stitch(P[4:i1:3, b + db], n[4:i1:3, b + db], s.thr, .0055, .004)
            i2 = [int(np.argmin(np.abs(along[:, 0] - x) + (y[:, 0] > .1))) for x in (.155, .1505)]
            for i in i2: k = np.r_[np.arange(b + 22, nt), np.arange(0, b - 21)]; k = k[P[i, k, 1] > .024]; s.stitch(P[i, k], n[i, k], s.thr, .0048, .0036)
            if turn:
                f = np.linspace(0, 1, 26); cf = np.array([P[2] * 1 + n[2] * (.0035 + .006 * np.sin(np.pi * min(1, q * 2)) * (q < .5) + .0045 * (q >= .5) + .003 * nz[:1].T * q) + A(0, .006 * np.sin(np.pi * min(1, q * 2)) - .070 * q, 0) for q in f]); gridmesh('bootcuff' + S, cf, s.lea, thick=.0030, wrap=True, offset=0, even=False); s.stitch(cf[-3], n[2], s.thr); s.stitch(cf[-5], n[2], s.thr)
            for yy in strap:
                i = int(np.argmin(np.abs(I[:, 1] - yy))); a = np.r_[np.arange(8, nt), np.arange(0, 11)]; ring = gaussian_filter1d(P[i], 3, axis=0, mode='wrap') + n[i] * .0045; s.strap(f'bst{S}{yy}', ring[a][::4], n[i][a][::4], .019, .0032, tip=False, n=170); j = nt // 4 if sx > 0 else 3 * nt // 4; s.buckle(ring[j] + n[i, j] * .0036, ring[(j + 1) % nt] - ring[j - 1], n[i, j], .019)


def _bilin(g, H, x, z):
    n = len(g); a = np.clip((x - g[0]) / (g[-1] - g[0]) * (n - 1), 0, n - 1.001); b = np.clip((z - g[0]) / (g[-1] - g[0]) * (n - 1), 0, n - 1.001); i, j = b.astype(int), a.astype(int); fb, fa = b - i, a - j; return (H[i, j] * (1 - fa) + H[i, j + 1] * fa) * (1 - fb) + (H[i + 1, j] * (1 - fa) + H[i + 1, j + 1] * fa) * fb


def _link(a, L, W, r):
    k = 8; b = np.arange(k) / k * 2 * np.pi; c = np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .8 * L, np.sin(a) * W, 0 * a], -1); t = nrm(np.roll(c, -1, 0) - np.roll(c, 1, 0)); n = np.cross(t, A(0, 0, 1.)); P = c[:, None] + n[:, None] * (np.cos(b) * r)[None, :, None] + A(0, 0, 1.) * (np.sin(b) * r)[None, :, None]; m = len(a); f = [[i * k + j, ((i + 1) % m) * k + j, ((i + 1) % m) * k + (j + 1) % k, i * k + (j + 1) % k] for i in range(m) for j in range(k)]; return P.reshape(-1, 3), f
