"""The eight playable characters: real faces and hands, layered clothing, simulated cloaks, 4K textures.

  python heroes.py <out dir> <name ...> [--quick]

Each file holds lod0..lod3, split by material: skin, outfit, hair (hair is alpha-masked). Same 17 bones and clip names as
the soldiers; the two riders also get a Ride clip. Needs the public-domain human data described in people.py.
"""
import sys, os, json, math, time
from kit import *
from scipy.ndimage import gaussian_filter, map_coordinates
import soldiers as sol, people as pe
from soldiers import SH, EL, WR, HA, HI, KN, AN, TO, ARMY, emblem
from dragons import lod
from cast import CAST

QUICK = '--quick' in sys.argv
VOX, SIZE, TRIS = (.008, 2048, 24000) if QUICK else (.005, 4096, 46000)
LO, HI_ = (-.72, -.02, -.34), (.72, 1.86, .34)
BODY, CLOAK, GEARQ, EXTRA = (0, 0, .66), (.665, .0, .335, .655), (.66, .66, .34), (0, .665, .655, .335)      # atlas areas
to8 = lambda x: (x.clip(0, 1) * 255 + .5).astype(np.uint8); srgb = lambda x: np.where(x < .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055); unsrgb = lambda x: np.where(x < .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
dirA = nrm(EL - SH); dirB = nrm(WR - EL)

# colours are linear
TEAL, BONE, BRONZE, STEEL_, IRON, DARK = (.020, .088, .098), (.46, .41, .32), (.40, .235, .085), (.42, .43, .44), (.20, .195, .19), (.028, .024, .022)
RUST, OCHRE, HIDE, TAN = (.165, .040, .019), (.36, .20, .055), (.075, .040, .022), (.125, .070, .036)
KIT = {}      # name -> list of (material, type, colour) and a dressing function; filled below


# ------------------------------------------------------------------ clothing volumes
class Fit:
    """A person's body as a distance grid, and garments cut from offsets of it."""
    def __init__(self, P):
        q = pe.skin_faces(); f = P['fv'][q]; v, t, _, w = pe.subdivide(P['p'], f, P['fuv'][q], P['w'], 1); self.bv, self.bw, self.bn = v, w, smooth_normals(v, t)
        B = Volume(LO, HI_, VOX); g = np.stack(np.meshgrid(*[LO[i] + VOX * np.arange(B.n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3).astype(np.float32); self.tree = cKDTree(v)
        d, ix = self.tree.query(g, distance_upper_bound=.13, workers=-1); ok = np.isfinite(d); s = np.full(len(g), .13); s[ok] = d[ok] * np.sign(((g[ok] - v[ix[ok]]) * self.bn[ix[ok]]).sum(1)); far = ~ok
        # cells far from the skin: inside the trunk or outside
        from scipy.ndimage import label
        L, n = label((far | (d > .09)).reshape(B.n)); out = L[0, 0, 0]; s[far & (L.ravel() != out)] = -.13; s[far & (L.ravel() == out)] = .13; B.d = gaussian_filter(s.reshape(B.n).astype(np.float32), .7)
        self.solid = np.full(tuple(B.n), 9., np.float32); self.B, self.mats, self.g = B, {}, [g[:, i].reshape(B.n) for i in range(3)]; self.soft = Volume(LO, HI_, VOX); self.soft.d = np.minimum(gaussian_filter(B.d, .027 / VOX), B.d - .001)
        x, y, z = self.g; ax = np.abs(x); self.arm = (ax > .185 + (1.38 - y) * .37) & (y < 1.52) & (y > .7); self.th = np.arctan2(x, z)
        self.along = np.where((ax - EL[0]) * dirA[0] + (y - EL[1]) * dirA[1] < 0, ((ax - SH[0]) * dirA[0] + (y - SH[1]) * dirA[1] + (z - SH[2]) * dirA[2]) / np.linalg.norm(EL - SH), 1 + ((ax - EL[0]) * dirB[0] + (y - EL[1]) * dirB[1] + (z - EL[2]) * dirB[2]) / np.linalg.norm(WR - EL))
        P_ = np.stack([a.ravel() for a in self.g], 1); self.n1 = noise(P_ * [1, .35, 1] + 5, 11, 3).reshape(B.n) - .5; self.n2 = noise(P_ + 31, 9, 3).reshape(B.n) - .5
        sx = np.stack([self.along.ravel() * 3.4, np.arctan2(z.ravel() + .01, ax.ravel() - SH[0]) * .25, np.sign(x).ravel()], 1); self.n3 = noise(sx, 2.6, 3).reshape(B.n) - .5
    def v(self, m):
        if m not in self.mats: self.mats[m] = Volume(LO, HI_, VOX)
        return self.mats[m]
    def put(self, m, d, k=.008): V = self.v(m); a = V.d; h = np.maximum(k - np.abs(a - d), 0) / k; V.d = (np.minimum(a, d) - h * h * k * .25).astype(np.float32)
    def coat(self, m, t, top=1.46, bottom=.96, sleeve=0., folds=.004, base='soft', neck=.0, cuff=0):
        """Fitted garment t metres off the body. sleeve: 0 none, 1 to the elbow, 2 to the wrist."""
        x, y, z = self.g; d = (self.soft if base == 'soft' else self.B).d - t + folds * np.where(self.arm, self.n3 * 2.6, self.n1 * 1.6); d = np.maximum(d, np.maximum(y - top, bottom - y)); L = .28
        d = np.where(self.arm, np.maximum(d, (self.along - (sleeve if sleeve else .10)) * L), d); d = np.where(~self.arm & (y < 1.02) & (np.abs(x) > .30), 9, d); self.put(m, d)
    def sleeves(self, m, a, b, t, folds=.004, k=.01, side=0, flare=0.):
        x = self.g[0]; d = (self.B if folds < .002 else self.soft).d - t - flare * sat(self.along - a) + folds * self.n3 * 2.6; d = np.where(self.arm & (self.along < 2.25), np.maximum(d, np.maximum(self.along - b, a - self.along) * .27), 9)
        if side: d = np.where(x * side > 0, d, 9)
        self.put(m, d, k)
    def skirt(self, m, y0, y1, r0, r1, z=.76, amp=.10, n=9, seed=0., slit=None, thick=.011, back=0., ragged=0.):
        """Hanging cloth from the waist, folded by its own fullness and hollow underneath."""
        x, y, zz = self.g; t = sat((y0 - y) / (y0 - y1)); a = mix(r0, r1, t ** .85); th = self.th; w = np.sin(n * th + seed + 1.7 * np.sin(2 * th + seed * 2) + 1.2 * self.n1) * .6 + np.sin((n * 2 - 3) * th + seed * 3 + 2 * self.n2) * .4; a = a * (1 + amp * t ** 1.2 * w); d = (np.hypot(x / a, (zz + back * t) / (a * z)) - 1) * a * z * 1.08
        under = np.minimum.reduce([v.d for v in self.mats.values()]) - .009 if self.mats else 9; d = np.where((y > y1 + .02) & (y > .62), np.minimum(d, np.where(self.arm, 9, under)), d) if not slit or len(slit) < 3 else d
        self.solid = np.minimum(self.solid, np.where(self.arm, 9, np.maximum(d, np.maximum(y - y0, y1 - y))))
        d = np.where(y < y0 - .06, np.maximum(d, -d - thick), d); d = np.maximum(d, np.maximum(y - y0, y1 + ragged * self.n2 * 2 - y))
        if slit: [d.__setitem__(slice(None), np.maximum(d, .007 + .030 * t - np.abs(((th - s + np.pi) % (2 * np.pi) - np.pi)) * a - 9 * (y > y0 - .18))) for s in slit]
        self.put(m, np.where(self.arm, 9, d))
    def trousers(self, m, t=.012, bottom=.12): x, y, z = self.g; self.put(m, np.where(self.arm, 9, np.maximum((self.soft.d * .4 + self.B.d * .6) - t + .012 * self.n2 * sstep(1, .4, y), np.maximum(y - 1.02, bottom - y))))
    def boots(self, m, top=.42, t=.010, cuff=0.):
        x, y, z = self.g; d = (self.soft.d * .5 + self.B.d * .5) - t - cuff * sstep(top - .07, top - .055, y) + .006 * self.n2 * sstep(.05, .15, y); V = self.v(m); self.put(m, np.where(self.arm, 9, np.maximum(d, y - top)))
        for s in (1, -1): c = AN * A(s, 1, 1); V.box(c + A(.006 * s, -.082, .062), (.048, .012, .135), .012, .012); V.ell(c + A(.004 * s, -.055, .115), (.045, .038, .075), .03)
    def belt(self, m, y=1.03, h=.022, t=.03, buckle=None, tilt=0.):
        x, yy, z = self.g; q = np.abs(yy - y - tilt * x) - h; d = np.maximum(self.skirt_d(y, t), q); self.put(m, np.where(self.arm, 9, d), .004)
        if buckle: f = self.front(y, t); self.v(buckle).box((0, y, f + .004), (.028, .030, .006), .004, .004); self.v(buckle).box((0, y, f + .004), (.016, .018, .03), .003, .003, op='cut'); self.v(buckle).box((.004, y, f + .008), (.022, .003, .003), .002, .003)
    def skirt_d(self, y, t): return np.minimum.reduce([v.d for v in [self.soft, *self.mats.values()]]) - t * .22
    def front(self, y, t, x=0.):
        U = np.minimum.reduce([v.d for v in self.mats.values()]); i, j = [int(round((c - LO[k]) / VOX)) for k, c in ((0, x), (1, y))]; k = np.flatnonzero(U[i, j] < 0); return LO[2] + VOX * k.max() if len(k) else .12
    def strap(self, m, a, b, w=.020, t=.009):
        """A strap across the chest following whatever is worn below, from a to b (x, y) with a little thickness."""
        x, y, z = self.g; U = np.minimum.reduce([v.d for v in self.mats.values()]); a, b = A(*a), A(*b); n = nrm(A(-(b - a)[1], (b - a)[0])); q = np.abs((x - a[0]) * n[0] + (y - a[1]) * n[1]) - w; e = nrm(b - a); s = (x - a[0]) * e[0] + (y - a[1]) * e[1]; d = np.maximum(np.maximum(U - t, q), np.maximum(-s, s - np.linalg.norm(b - a))); self.put(m, np.where(self.arm, 9, d), .003)
    def pauldron(self, m, trim=None, side=0, r=(.098, .080, .104), lames=3):
        for s in ((1, -1) if not side else (side,)):
            for i in range(lames): c = SH * A(s, 1, 1) + dirA * A(s, 1, 1) * (.02 + .044 * i) + A(0, .016 - .002 * i, 0); V = Volume(LO, HI_, VOX); q = A(*r) * (1 - .06 * i); V.ell(c, q, .002); V.ell(c - A(0, .010, 0), q - .008, .002, op='cut'); V.box(c - A(-.10 * s, .10 + .012, 0), (.24, .10, .2), .002, .002, rot=None, op='cut'); self.put(m, V.d, .002)
            if trim: c = SH * A(s, 1, 1) + A(.012 * s, .1, 0)
    def union(self): U = Volume(LO, HI_, VOX); U.d = np.minimum.reduce([v.d for v in self.mats.values()]); return U


# ------------------------------------------------------------------ the eight outfits: (materials, builder)
def fleece(F, m, amp=.016): V = F.v(m); n = F.n2 * .8 + F.n1 * .4; V.d = (V.d + amp * n).astype(np.float32)
def neckwrap(F, m, y=1.50, r=.080, h=.030, turns=3, seed=0.):
    for i in range(turns):
        a = np.linspace(0, 2 * np.pi, 25); yy = y + (i - (turns - 1) / 2) * h * 1.05 + .010 * np.sin(a + i * 2 + seed) - .012 * np.cos(a); rr = r + .006 * np.sin(3 * a + i + seed) + .005 * (turns - i); F.v(m).path([((rr_ * math.sin(t) * 1.08, y_, rr_ * math.cos(t) * 1.02 - .008), h * .62) for t, y_, rr_ in zip(a, yy, rr)], .012)
    V = F.v(m); V.d = (V.d + .0040 * np.sin(F.g[1] * 2 * np.pi / .027 + 2.2 * F.th + 10 * F.n1) * (V.d < .03) + .012 * F.n2 * (V.d < .03)).astype(np.float32)

def marr(F):
    F.trousers('wool'); F.boots('leather', .47, cuff=.006); F.coat('mail', .012, 1.505, .98, 1.12, .003); F.skirt('mail', 1.02, .60, .172, .205, amp=.05); F.coat('teal', .024, 1.43, .98, 0, .007); F.skirt('teal', 1.03, .47, .186, .262, amp=.13, n=8, slit=(0, math.pi)); F.belt('leather', 1.045, .026, .03, 'bronze'); F.sleeves('steel', 1.18, 1.93, .015, 0); F.sleeves('bronze', 1.16, 1.21, .019, 0); F.sleeves('bronze', 1.90, 1.95, .018, 0)
    F.pauldron('steel', lames=4); x, y, z = F.g; F.put('steel', np.maximum(F.soft.d - .034, np.maximum(np.abs(y - 1.448 + .25 * np.abs(z) * (z > 0)) - .028, np.abs(x) - .145))); neckwrap(F, 'linen', 1.500, .078, .026, 2)
def teck(F):
    F.trousers('wool'); F.boots('leather', .44, cuff=.01); F.coat('mail', .012, 1.505, .98, 1.25, .003); F.skirt('mail', 1.02, .64, .165, .195, amp=.05); F.coat('seal', .026, 1.45, .98, .42, .008); F.skirt('seal', 1.03, .74, .180, .222, amp=.09, n=7, slit=(.5,), seed=1.); F.belt('teal', 1.04, .042, .035); F.belt('leather', 1.035, .016, .045, 'bone'); F.sleeves('wool2', .95, 1.6, .012, .006); F.sleeves('leather', 1.42, 1.95, .013, .0); neckwrap(F, 'teal', 1.485, .080, .020, 2)
    for i, y in enumerate((1.36, 1.27, 1.18, 1.11)): f = F.front(y, 0, .035); F.v('bone').cone((.012, y, f + .004), (.060, y + .006, f + .003), .006, .006, .003)
def hood(F, m):
    """A deep hood and shoulder cape: one even shell with the face cut out of it."""
    x, y, z = F.g; H = Volume(LO, HI_, VOX); H.ell((0, 1.672, -.016), (.122, .150, .146), .02); H.cone((0, 1.73, -.10), (0, 1.60, -.165), .055, .035, .06); H.cone((0, 1.40, -.02), (0, 1.55, -.02), .165, .108, .05); H.ell((0, 1.425, -.01), (.220, .07, .15), .05); d = gaussian_filter(H.d + .010 * F.n1, 1.0)
    O = Volume(LO, HI_, VOX); O.ell((0, 1.662, .150), (.088, .118, .125), .02); O.cone((0, 1.545, .10), (0, 1.60, .15), .040, .06, .04); s_ = np.maximum(d, -(d + .013)); k = .012; h = np.maximum(k - np.abs(s_ + O.d), 0) / k; F.put(m, np.maximum(s_, -O.d) + h * h * k * .25)
def quill(F):
    F.trousers('wool'); F.boots('leather', .50, cuff=.004); F.coat('quilt', .020, 1.505, .98, 1.95, .006); F.skirt('quilt', 1.03, .66, .172, .222, amp=.10, n=7, slit=(0,), seed=.6); F.belt('leather', 1.04, .020, .03, 'bronze'); F.belt('leather', .985, .013, .05, None, .25); hood(F, 'wax'); F.sleeves('leather', 1.18, 1.93, .024, .0, side=1); F.strap('leather', (-.16, 1.42), (.17, 1.06), .014)
def sallow(F):
    F.trousers('leather2', .014); F.boots('leather', .49, cuff=.012); F.coat('quilt', .028, 1.505, .98, 1.95, .008); F.skirt('quilt', 1.03, .50, .185, .270, amp=.10, n=7, slit=(0, math.pi), seed=2.); F.belt('leather', 1.05, .030, .035, 'bronze'); neckwrap(F, 'teal', 1.505, .092, .030, 3); F.strap('leather', (-.15, 1.43), (.16, 1.07), .017); F.strap('leather', (.15, 1.43), (-.16, 1.07), .017); f = F.front(1.255, 0); F.v('bronze').ell((0, 1.255, f), (.030, .030, .010), .003); F.sleeves('leather', 1.35, 1.95, .032, .002, flare=.012)
    F.v('teal').path([((-.055, 1.47, .10), .028), ((-.075, 1.38, .150), .030), ((-.070, 1.27, .165), .034), ((-.078, 1.17, .160), .030)], .015)
def roe(F):
    F.trousers('wool'); F.boots('leather', .45, cuff=.008); F.coat('quilt', .026, 1.505, .98, 1.75, .007); F.skirt('quilt', 1.03, .60, .195, .255, amp=.08, n=8, slit=(0,)); F.coat('leather', .040, 1.36, 1.0, 0, .005); F.skirt('leather', 1.02, .80, .205, .235, amp=.05, slit=(.7, -.7, 2.2, -2.2), seed=1.4); F.belt('ochre', 1.06, .040, .035); F.belt('leather', 1.045, .020, .05, 'iron'); F.pauldron('iron', side=-1, lames=4, r=(.106, .088, .112)); F.pauldron('iron', side=1, lames=2); F.sleeves('leather', 1.22, 1.93, .020, .0); F.sleeves('iron', 1.32, 1.36, .025, 0); F.sleeves('iron', 1.74, 1.78, .024, 0)
    neckwrap(F, 'ochre', 1.505, .098, .030, 2); F.strap('leather', (.16, 1.42), (-.18, 1.08), .020)
    for x in (-.09, -.045, 0, .045, .09):
        for y in (1.32, 1.24, 1.16): F.v('iron').ell((x, y, F.front(y, 0, x) + .001), (.0095, .0095, .006), .003)
def thatch(F):
    F.trousers('wool'); F.boots('leather', .40, cuff=.004); F.coat('quilt', .018, 1.505, .98, 1.9, .006); F.skirt('quilt', 1.03, .66, .170, .222, amp=.10, n=7, slit=(0,), seed=.3); F.coat('leather', .030, 1.42, .98, .16, .005); F.skirt('leather', 1.02, .80, .182, .205, amp=.05, slit=(1.57, -1.57)); F.belt('leather2', 1.04, .020, .03, 'iron'); neckwrap(F, 'rust', 1.49, .086, .026, 2, 1.); F.sleeves('iron', 1.30, 1.90, .018, 0); F.strap('leather2', (-.16, 1.42), (.16, 1.07), .013)
    T = Volume(LO, HI_, VOX); th = F.th; T.ell((0, 1.735, -.012), (.110, .098, .124), .01); T.box((0, 1.60, 0), (.4, .125, .4), .001, .004, op='cut'); I = Volume(LO, HI_, VOX); I.ell((0, 1.725, -.012), (.101, .090, .115), .01); T.d = np.maximum(T.d, -I.d); x, y, z = F.g; r = np.hypot(x / .205, (z + .010) / .222); brim = np.maximum(np.abs(y - 1.735 + .042 * r ** 2 - .006 * np.cos(2 * th)) - .0075, np.maximum((r - 1) * .2, (.50 - r) * .2)); F.put('iron', np.minimum(T.d, brim), .012); F.v('leather2').path([((.092 * s, 1.72, .0), .004) for s in (1,)] + [((.078, 1.62, .035), .004), ((.035, 1.557, .062), .004), ((-.035, 1.557, .062), .004), ((-.078, 1.62, .035), .004), ((-.092, 1.72, 0), .004)], .003)
def ames(F):
    F.trousers('wool'); F.boots('leather', .38, cuff=.01); F.coat('patch', .022, 1.505, .98, 1.88, .009); F.skirt('patch', 1.03, .56, .168, .262, amp=.13, n=8, slit=(0,), seed=1.1, ragged=.03); F.belt('leather', 1.045, .017, .03, 'iron'); F.belt('leather', .99, .011, .05, None, -.22); neckwrap(F, 'ochre', 1.485, .080, .024, 2, 2.); F.sleeves('leather', 1.25, 1.92, .022, .0, side=1); F.strap('leather', (-.15, 1.42), (.17, 1.05), .012)
    x, y, z = F.g; F.put('leather', np.where(F.arm, 9, np.maximum(F.soft.d - .036, np.maximum(1.385 - y - .10 * z, y - 1.45))))
def oster(F):
    F.trousers('leather2', .016); F.boots('leather', .48, cuff=.0); F.coat('leather', .030, 1.505, .98, 1.95, .006); F.skirt('leather', 1.03, .52, .205, .285, amp=.09, n=7, slit=(0, math.pi), seed=2.4); F.coat('fleece', .050, 1.45, 1.10, .14, .006); F.belt('leather2', 1.055, .036, .035, 'iron'); F.strap('leather2', (-.17, 1.43), (.18, 1.08), .020); F.strap('leather2', (.17, 1.43), (-.18, 1.08), .020); F.sleeves('leather2', 1.30, 1.93, .034, .002, flare=.012)
    neckwrap(F, 'fleece', 1.480, .108, .042, 2); x, y, z = F.g; F.put('fleece', np.where(F.arm, 9, np.maximum(F.soft.d - .058, np.maximum(1.40 - y, y - 1.47)))); d = np.where(F.arm, 9, np.maximum((F.soft.d * .5 + F.B.d * .5) - .030, np.abs(y - .47) - .035)); F.put('fleece', d); fleece(F, 'fleece'); f = F.front(1.26, 0); F.v('iron').ell((0, 1.26, f), (.036, .036, .010), .003)

W_, L_ = ('wool', (.040, .037, .034)), ('leather', HIDE)
KIT.update(
    marr=(marr, dict(wool=W_, leather=L_, mail=('mail', None), linen=('wool', (.34, .30, .235)), teal=('wool', TEAL), bronze=('plate', BRONZE), steel=('plate', STEEL_)), dict(color=TEAL, trim=BONE, type='wool', width=1.0, length=1.24, tatter=.02)),
    teck=(teck, dict(wool=('wool', (.055, .050, .045)), wool2=('wool', (.30, .27, .22)), leather=L_, mail=('mail', None), seal=('seal', (.060, .056, .055)), teal=('wool', TEAL), bone=('bone', BONE)), dict(color=(.052, .049, .049), trim=None, type='seal', width=.95, length=1.02, tatter=.04)),
    quill=(quill, dict(wool=('wool', (.050, .045, .032)), leather=('leather', TAN), quilt=('quilt', (.030, .082, .080)), bronze=('plate', BRONZE), wax=('wax', (.020, .040, .036))), dict(color=(.020, .040, .036), trim=None, type='wax', width=.92, length=1.10, tatter=.02)),
    sallow=(sallow, dict(leather=('leather', (.105, .056, .030)), leather2=('leather', (.050, .036, .027)), quilt=('quilt', (.33, .285, .21)), teal=('wool', (.024, .115, .125)), bronze=('plate', BRONZE)), dict(color=TEAL, trim=BONE, type='wool', width=.85, length=.92, tatter=.02)),
    roe=(roe, dict(wool=('wool', (.055, .040, .030)), leather=L_, quilt=('quilt', RUST), ochre=('wool', OCHRE), iron=('plate', IRON)), dict(color=(.115, .034, .018), trim=OCHRE, type='wool', width=1.0, length=1.16, tatter=.06)),
    thatch=(thatch, dict(wool=('wool', (.050, .040, .030)), leather=('leather', (.105, .055, .028)), leather2=L_, quilt=('quilt', OCHRE), rust=('wool', RUST), iron=('plate', IRON)), dict(color=(.105, .062, .028), trim=None, type='wool', width=.92, length=1.05, tatter=.10)),
    ames=(ames, dict(wool=('wool', (.060, .047, .034)), leather=('leather', TAN), patch=('patch', (.145, .072, .034)), ochre=('wool', OCHRE), iron=('plate', IRON)), dict(color=(.050, .042, .037), trim=None, type='wool', width=.85, length=.86, tatter=.12)),
    oster=(oster, dict(leather=('leather', (.095, .046, .024)), leather2=L_, fleece=('fleece', (.40, .33, .235)), iron=('plate', IRON)), dict(color=(.13, .038, .020), trim=None, type='wool', width=1.0, length=1.08, tatter=.05)))


# ------------------------------------------------------------------ surface detail by cloth type
def grain(ty, s, t, p, dark):
    """Height (metres) and a 0..1 cavity value for a cloth type at pattern coordinates s (round) and t (along)."""
    n = noise
    if ty == 'mail': r = np.sin(s * 2 * np.pi / .0105 + (np.floor(t / .0078) % 2) * np.pi) * np.sin(t * np.pi / .0078); q = np.abs(r) ** .7; return .0024 * q + .0025 * n(p, 9, 2), q
    if ty == 'quilt': c = np.abs(np.sin(s * np.pi / .040)); st = np.abs(np.sin(t * np.pi / .006)); q = np.sqrt(c); return .0048 * q + .0034 * n(p * [1, .6, 1], 30, 2) + .0004 * st * (c < .12) + .0004 * np.sin(s * 5200) * np.sin(t * 5200), sat(q * 1.7)
    if ty == 'plate': return .0016 * n(p, 13, 3) + .0004 * n(p, 90, 2), np.ones(len(p))
    if ty == 'leather': a = n(p, 60, 3); b = np.abs(n(p + 3, 24, 3) - .5) * 2; return .0009 * a + .0028 * sat(b * 4) + .003 * n(p, 8, 2), sat(b * 5 + .15)
    if ty == 'seal': h = n(np.stack([s, t * .16, 0 * s], 1), 260, 3); return .0012 * h + .005 * n(p, 9, 2), mix(.5, 1, h)
    if ty == 'fleece': c = n(p, 62, 3); return .010 * c + .006 * n(p, 24, 2), sat((c - .22) * 2.2)
    if ty == 'wax': return .0045 * n(p * [1, .45, 1], 16, 3) + .0006 * n(p, 85, 2), np.ones(len(p))
    if ty == 'bone': return .0006 * n(p, 80, 2), np.ones(len(p))
    f = .0035 * n(p * [1, .5, 1], 15, 3) + .0009 * n(p, 110, 2); w = .5 + .25 * np.sin((s + t) * 2 * np.pi / .0032) + .25 * np.sin((s - t) * 2 * np.pi / .0032); return f + .0004 * w, mix(.7, 1, w)      # wool and patches

def coords(p):
    """Pattern coordinates that run round and along whichever limb a point is on."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; arm = (x > .185 + (1.38 - y) * .37) & (y < 1.52) & (y > .7); lo = y < EL[1]; o = np.where(lo[:, None], EL, SH); d = np.where(lo[:, None], dirB, dirA); q = np.stack([x, y, z], 1) - o; al = (q * d).sum(1); r = q - al[:, None] * d; e2 = np.cross(d, A(0, 0, 1.)); th = np.arctan2(r[:, 2], (r * nrm(e2)).sum(1))
    leg = ~arm & (y < .62); thl = np.arctan2(p[:, 0] - np.sign(p[:, 0]) * .115, z); return np.where(arm, th * .055, np.where(leg, thl * .065, np.arctan2(p[:, 0], z) * .165)), np.where(arm, al, y), arm

def dress_color(ty, col, p, s, t, cav, n1, n2, n3, edge, hero):
    c = np.tile(A(*(col or (.19, .19, .195))), (len(p), 1)); ro = np.full(len(p), .86); me = np.zeros(len(p)); c *= mix(.66, 1.3, n1)[:, None] * mix(.86, 1.14, n3)[:, None]
    if ty == 'mail': c *= mix(.30, 1.35, cav)[:, None]; ro[:] = .42 + .2 * n2; me[:] = .9; r = sstep(.55, .75, n1); c = mix(c, A(.15, .065, .03), (.5 * r)[:, None]); me -= .5 * r
    elif ty == 'quilt': c *= mix(.55, 1.05, cav)[:, None]; w = sstep(.55, .8, cav) * sstep(.5, .7, n2); c = mix(c, c * 1.35 + .012, w[:, None]); ro[:] = .9
    elif ty == 'plate': c = np.tile(A(*col), (len(p), 1)) * mix(.75, 1.12, n1)[:, None]; me[:] = 1; ro = mix(.26, .52, n2); r = sstep(.52, .72, n1 * .5 + n2 * .5) * (.85 if hero in ('roe', 'thatch', 'ames', 'oster') else .35); c = mix(c, A(.13, .050, .022), (r * .8)[:, None]); me -= .7 * r; ro += .3 * r; c = mix(c, np.minimum(c * 1.5 + .05, .8), (sat(edge) * .7)[:, None]); ro -= .1 * sat(edge)
    elif ty == 'leather': c *= mix(.55, 1.1, cav)[:, None]; w = sat(edge) * .8; c = mix(c, c * 2.0 + .015, w[:, None]); ro = mix(.42, .72, n2)
    elif ty == 'seal': c *= mix(.45, 1.5, cav)[:, None]; sp = sstep(.60, .66, noise(p, 34, 2)); c = mix(c, c * 2.3, (sp * .6)[:, None]); ro = mix(.34, .55, n2)
    elif ty == 'fleece': c *= mix(.38, 1.15, cav)[:, None]; ro[:] = .97
    elif ty == 'wax': ro = mix(.34, .60, n2); w = sat(edge); c = mix(c, c * 2.2 + .01, (.5 * w)[:, None])
    elif ty == 'bone': c = np.tile(A(*col), (len(p), 1)) * mix(.7, 1.1, n2)[:, None]; ro[:] = .5
    elif ty == 'patch':
        q = np.stack([np.floor(s / .085 + .35 * np.floor(t / .10)), np.floor(t / .10)], 1); h = (np.sin(q[:, 0] * 127.1 + q[:, 1] * 311.7) * 43758.5) % 1; fx, fy = (s / .085 + .35 * np.floor(t / .10)) % 1, (t / .10) % 1; on = h > .52; e = np.minimum(np.minimum(fx, 1 - fx) * .085, np.minimum(fy, 1 - fy) * .10); pal = np.array([RUST, OCHRE, (.06, .055, .05), (.10, .085, .045), (.24, .17, .10)]); pc = pal[(h * 997 % 5).astype(int)] * .8; on2 = on & (e > .006); c[on2] = (pc * mix(.66, 1.3, n1)[:, None])[on2]; st = on & (np.abs(e - .009) < .0011) & (np.sin((s + t) * 2 * np.pi / .011) > -.2); c[st] = A(.34, .29, .20); c[on & (np.abs(e - .006) < .0012)] *= .35
    else: c *= mix(.72, 1.05, cav)[:, None]; w = sat(edge) * .5; c = mix(c, c * 1.6 + .01, w[:, None])
    return c, ro, me


def bake(p, n, T, B, height, ao, c, ro, me, e=.0009):
    t1 = nrm(np.cross(n, A(.31, .9, .27))); t2 = np.cross(n, t1); h = height(p); d1, d2 = (height(p + t1 * e) - h) / e, (height(p + t2 * e) - h) / e; l = np.minimum(1, 1.1 / np.maximum(np.hypot(d1, d2), 1e-6)); return nrm(n - (d1 * l)[:, None] * t1 - (d2 * l)[:, None] * t2)

def paint_outfit(F, U, p, n, hero, spec):
    ms = list(F.mats); D = np.stack([F.mats[m].at(p) for m in ms], 1); mid = D.argmin(1); s, t, arm = coords(p); n1, n2, n3 = noise(p, 3.2, 4), noise(p + 9, 15, 3), noise(p + 21, 75, 2); edge = (U.at(p - n * .012) + .012) / .006 - .25 + (n2 - .5); c = np.zeros((len(p), 3)); ro = np.zeros(len(p)); me = np.zeros(len(p)); W = CAST[hero]['army'] == 'wardens'
    def height(q):
        s, t, _ = coords(q); h = np.zeros(len(q))
        for i, m in enumerate(ms):
            k = mid == i
            if k.any(): h[k] = grain(spec[m][0], s[k], t[k], q[k], 0)[0]
        return h
    for i, m in enumerate(ms):
        k = mid == i
        if not k.any(): continue
        ty, col = spec[m]; cav = grain(ty, s[k], t[k], p[k], 0)[1]; c[k], ro[k], me[k] = dress_color(ty, col, p[k], s[k], t[k], cav, n1[k], n2[k], n3[k], edge[k], hero)
        if hero == 'marr' and m == 'teal': b = emblem('wardens', p[k, 0] / .125, (p[k, 1] - 1.255) / .125) * (p[k, 2] > 0); c[k] = mix(c[k], A(*BONE) * mix(.7, 1.1, n2[k])[:, None] * mix(.8, 1, cav)[:, None], (b * (1 - .5 * sstep(.55, .7, n2[k])))[:, None]); hem = sstep(.012, .009, np.abs(p[k, 1] - .515)) + sstep(.004, .002, np.abs(p[k, 1] - .54)); c[k] = mix(c[k], A(*BONE) * .8, sat(hem * (p[k, 1] < .6))[:, None])
        if hero == 'roe' and m == 'quilt': hem = sstep(.012, .009, np.abs(p[k, 1] - .64)); c[k] = mix(c[k], A(*OCHRE) * .8, (hem * ~arm[k])[:, None])
    mud = sstep(.80, .02, p[:, 1] + .5 * (n1 - .5) + .15 * (n2 - .5)); c = mix(c, A(.115, .085, .058) * mix(.7, 1.2, n3)[:, None], (mud * .85)[:, None]); ro = mix(ro, .62 + .25 * n2, mud * .7); me *= 1 - .85 * mud; damp = sstep(.35, .05, p[:, 1]); c *= mix(1, .7, damp)[:, None]; return c, ro.clip(.05, 1), me.clip(0, 1), height


# ------------------------------------------------------------------ cloak, dropped on the body by Blender's cloth solver
def cloak(v, f, sp, seed, U):
    import bpy
    nu, nv = (44, 50) if QUICK else (76, 92); W, L = sp['width'], sp['length']; sc = bpy.context.scene; cv, cf = reduce(v, f, 9000); from kit import _obj
    body = _obj(cv, cf); body.modifiers.new('c', 'COLLISION'); body.collision.thickness_outer = .010; body.collision.cloth_friction = 12
    ph = np.linspace(-1, 1, nu) * 2.0; top = np.stack([(.165 + .02 * W) * np.sin(ph), 1.485 - .030 * np.abs(np.sin(ph)) + .012 * np.cos(ph), -.022 - .118 * np.cos(ph)], 1); out = np.stack([np.sin(ph) * .62 * W, 0 * ph, -np.cos(ph) * .9], 1); t = np.linspace(0, 1, nv)[:, None, None] * L; rng = np.random.default_rng(seed)
    g = top[None] + out[None] * t * .78 + nrm(out)[None] * (.030 * np.sin(ph * 11 + seed) + .018 * np.sin(ph * 19))[None, :, None] * np.minimum(t / .3, 1) + A(0, -1, 0) * t * .80 + A(0, .035, 0) * np.sin(np.minimum(t / .16, 1) * np.pi) + (noise(np.stack(np.meshgrid(np.arange(nv) / 9, np.arange(nu) / 7, [seed], indexing='ij'), -1).reshape(-1, 3), 1, 2).reshape(nv, nu, 1) - .5) * A(0, 0, .05) * np.minimum(t / .2, 1)
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu - 1), indexing='ij'); q = np.stack([i * nu + j, i * nu + j + 1, (i + 1) * nu + j + 1, (i + 1) * nu + j], -1).reshape(-1, 4); o = _obj(g.reshape(-1, 3), q); vg = o.vertex_groups.new(name='pin'); vg.add(list(range(nu)), 1.0, 'REPLACE'); vg.add(list(range(nu, nu * 3)), .25, 'REPLACE')
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; s.quality = 7; s.mass = .35; s.air_damping = 2.5; s.tension_stiffness = s.compression_stiffness = 18; s.shear_stiffness = 6; s.bending_stiffness = 0.35 if sp['type'] == 'wool' else 1.0; s.vertex_group_mass = 'pin'; m.collision_settings.distance_min = .008; m.collision_settings.use_self_collision = False; N = 34 if QUICK else 52; m.point_cache.frame_start = 1; m.point_cache.frame_end = N; sc.frame_start = 1; sc.frame_end = N
    for k in range(1, N + 1): sc.frame_set(k)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; r = np.empty(nu * nv * 3); e.vertices.foreach_get('co', r); r = r.reshape(-1, 3)[:, [0, 2, 1]] * [1, 1, -1]; sc.frame_set(1); bpy.data.objects.remove(o); bpy.data.objects.remove(body)
    G = r.reshape(nv, nu, 3); G = gaussian_filter(G, (.4, .4, 0)); u = np.linspace(-1, 1, nu)[None]; tt = np.linspace(0, 1, nv)[:, None]; nq = noise(np.stack([(u + 0 * tt).ravel() * 2, (tt + 0 * u).ravel() * .8, np.full(nu * nv, seed * 1.)], 1), 1.3, 2).reshape(nv, nu) - .5
    w = np.sin(u * 15 + seed + 5 * nq) + .45 * np.sin(u * 27 + 2 * seed + 7 * nq); gn = nrm(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); gn *= np.sign((gn * (G - A(0, 0, .3))).sum()); G = G + gn * (.017 * (np.abs(w + .25) ** .8 * np.sign(w + .25)) * sstep(.02, .45, tt) * (.6 + .6 * tt))[..., None]      # hanging folds, deepening towards the hem
    for k_ in range(9): G = gaussian_filter(G, (1.0, 1.0, 0)) if k_ in (3, 6) else G; q = G.reshape(-1, 3); d = U.at(q); push = (.020 - d).clip(0, .06); G = (q + U.grad(q, .012) * push[:, None]).reshape(nv, nu, 3)
    return G

def cloak_mesh(G, F, rig, sp, seed, step=1):
    G = G[::step, ::step] if step > 1 else G; nv, nu = G.shape[:2]; u, t = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv)); rag = sp['tatter'] * (noise(np.stack([u.ravel() * 9, 0 * u.ravel() + seed, 0 * u.ravel()], 1), 2, 3).reshape(u.shape) - .55); i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu - 1), indexing='ij'); q = (i * nu + j).ravel(); f = np.concatenate([np.stack([q, q + 1, q + nu], 1), np.stack([q + 1, q + nu + 1, q + nu], 1)])
    p = G.reshape(-1, 3).copy(); last = (t > .93).ravel(); p[last, 1] += (np.maximum(rag, 0) * (t - .93) / .07).ravel()[last]; n = smooth_normals(p, f); c = p.mean(0) - A(0, 0, -.6)
    if ((p - c) * n).sum() < 0: f = f[:, ::-1]; n = -n
    uv = np.stack([CLOAK[0] + .004 + u.ravel() * (CLOAK[2] - .008), CLOAK[1] + .004 + t.ravel() * (CLOAK[3] - .008)], 1); W = np.zeros((len(p), 17)); y = p[:, 1]; ch = sstep(1.05, 1.42, y); hp = (1 - ch); lg = .42 * sstep(.95, .35, y); W[:, rig['chest']] = ch; W[:, rig['spine']] = hp * .35 * sstep(.7, 1.1, y); W[:, rig['hips']] = hp - W[:, rig['spine']]; sd = sat(.5 + p[:, 0] / .3); W[:, rig['legAL']] = lg * sd * W[:, rig['hips']]; W[:, rig['legAR']] = lg * (1 - sd) * W[:, rig['hips']]; W[:, rig['hips']] *= 1 - lg
    ed = np.concatenate([np.arange(nu), np.arange(nu) + (nv - 1) * nu, np.arange(nv) * nu, np.arange(nv) * nu + nu - 1]); return p, n, uv, f, W / W.sum(1, keepdims=True)

def paint_cloak(sz, sp, G, hero):
    w, h = int(CLOAK[2] * sz), int(CLOAK[3] * sz); gy, gx = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 1, w), indexing='ij'); s, t = gx.ravel() * 1.5 * sp['width'], gy.ravel() * sp['length']; p = np.stack([s, t, 0 * s], 1); n1, n2, n3 = noise(p + 40, 3.2, 4), noise(p + 9, 15, 3), noise(p, 75, 2); ty = sp['type']; hh, cav = grain(ty, s, t, p, 0); c, ro, me = dress_color(ty, sp['color'], p, s, t, cav, n1, n2, n3, n2 * 0 + .15 * (n2 > .62), hero); e = np.minimum(np.minimum(gx, 1 - gx) * 1.5 * sp['width'], (1 - gy) * sp['length']).ravel()
    if sp['trim']:
        band = sstep(.062, .060, e) * sstep(.018, .020, e); W = CAST[hero]['army'] == 'wardens'; v = np.where(np.minimum(gx, 1 - gx).ravel() * 1.5 * sp['width'] < (1 - gy).ravel() * sp['length'], t, s); a = (e - .04) / .02; k = np.abs(((v / .05) % 1) * 2 - 1); pat = (np.abs(np.abs(a) - k) < .22) | (np.abs(np.abs(a) - 1) < .10) if W else (np.abs(((v + a * .012) / .022) % 1 - .5) < .22) & (np.abs(a) < .8) | (np.abs(np.abs(a) - 1) < .12); q = band * pat * (1 - .7 * sstep(.52, .70, n2)); c = mix(c, A(*sp['trim']) * mix(.65, 1.05, n1)[:, None] * mix(.8, 1, cav)[:, None], q[:, None]); hh = hh + .0009 * q
    if hero in ('marr', 'roe'):
        X, Y = (gx.ravel() - .5) * 1.5 * sp['width'] / .20, -(t - .52) / .20; b = emblem(CAST[hero]['army'], X, Y) * (1 - .75 * sstep(.50, .68, n2 * .6 + n1 * .4)); c = mix(c, A(*(sp['trim'])) * mix(.6, .95, n1)[:, None] * mix(.8, 1, cav)[:, None], (.9 * b)[:, None])
    wet = sstep(.60, 1.0, gy.ravel() + .35 * (n1 - .5) + .10 * (n2 - .5)); c = mix(c, A(.105, .078, .054) * mix(.7, 1.2, n3)[:, None], (wet * .85)[:, None]); ro = mix(ro, .7, wet * .6); c *= mix(.72, 1, sstep(0, .03, gy.ravel()))[:, None]
    H = hh.reshape(h, w); px = 1.5 * sp['width'] / w; py = sp['length'] / h; dy, dx = np.gradient(H); nn = nrm(np.stack([-dx / px, dy / py, np.ones_like(H)], -1)); orm = np.stack([mix(.75, 1, cav), ro, me], 1).reshape(h, w, 3); return c.reshape(h, w, 3), nn, orm


# ------------------------------------------------------------------ skin
def skin_part(P, r, size):
    """Head, neck and hands: geometry with a layout that gives the face most of the texture, and its paint."""
    import scipy.sparse as sp
    a = pe.pack('base.pack')[1]; body = pe.skin_faces(); fi = np.flatnonzero(body); fv, uvi = P['fv'], a['faceUVs'].reshape(-1, 4).astype(int); nU = uvi.max() + 1; _, isl = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(fi) * 3), (uvi[fi, :3].ravel(), uvi[fi, 1:].ravel())), shape=(nU, nU)), directed=False); island = np.full(len(fv), -1); island[fi] = isl[uvi[fi, 0]]
    c = P['p'][fv].mean(1); hand = body & ((P['w'][fv][:, :, [7, 13]] if False else P['w'][:, [i for i, j in enumerate(sol.JOINTS) if j[0].startswith('hand')]][fv]).sum((1, 2)) > 1.2); headtop = body & (c[:, 1] > 1.70); hid = np.bincount(island[headtop]).argmax(); keep = body & (((c[:, 1] > 1.40) & (np.abs(c[:, 0]) < .16)) | hand); dst = np.zeros((len(fv), 4, 2)); fuv = P['fuv']
    def place(m, x, y, w, h, flipless=True):
        q = fuv[m].reshape(-1, 2); lo, hi = q.min(0), q.max(0); s = min(w / (hi - lo)[0], h / (hi - lo)[1]); dst[m] = np.stack([x + (fuv[m][..., 0] - lo[0]) * s, y + (hi[1] - fuv[m][..., 1]) * s], -1); return s
    place(keep & (island == hid), .003, .003, .56, .994); L = keep & hand & (c[:, 0] > 0); R = keep & hand & (c[:, 0] < 0); place(L, .575, .003, .42, .30); place(R, .575, .31, .42, .30); rest = keep & ~hand & (island != hid); big = [k for k in np.unique(island[rest])]; y0 = .62
    for k, i in enumerate(sorted(big, key=lambda i: -(rest & (island == i)).sum())[:6]): place(rest & (island == i), .575 + (k % 3) * .14, y0 + (k // 3) * .10, .13, .09)
    pack_uv = np.concatenate([dst, fuv], -1); used = keep; v, f, uv, W = pe.subdivide(P['p'], fv[used], dst[used], P['w'], 1); _, _, uvs, _ = pe.subdivide(P['p'], fv[used], fuv[used], P['w'], 1); N = smooth_normals_welded(v, f)
    m, T, (p, n, ou) = raster(uv, [v[f], N[f], uvs], size); n = nrm(n)
    def tex(name): im = pe.picture(name); return unsrgb(np.stack([map_coordinates(im[..., k], [(1 - ou[:, 1]) * im.shape[0] - .5, ou[:, 0] * im.shape[1] - .5], order=1, mode='nearest') for k in range(3)], 1)), im
    c, im = tex(f"skin_{r['skin']}.jpg"); lum = im.mean(-1); hp = lum - gaussian_filter(lum, 9)
    if r['skin2']: c2, im2 = tex(f"skin_{r['skin2'][0]}.jpg"); c = mix(c, c2, r['skin2'][1]); hp = hp + r['skin2'][1] * (im2.mean(-1) - gaussian_filter(im2.mean(-1), 9)) * .7
    hpv = map_coordinates(hp, [(1 - ou[:, 1]) * hp.shape[0] - .5, ou[:, 0] * hp.shape[1] - .5], order=1, mode='nearest'); c = c * A(*r['tone']) * .82; n1, n2, n3 = noise(p + 3, 14, 3), noise(p + 8, 60, 3), noise(p, 420, 2); X, Y, Z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; face = (Z > .02) & (Y > 1.52) & (Y < 1.76); ro = mix(.44, .60, n2); wt = r['weather']; g = lambda x, y, sx, sy: np.exp(-((X - x) / sx) ** 2 - ((Y - y) / sy) ** 2) * face
    flush = sat(g(.040, 1.638, .020, .018) + 1.1 * g(0, 1.632, .012, .014) + .4 * g(0, 1.715, .05, .02)); c *= mix(np.ones(3), A(1.10, .80, .76), (wt * .8 * flush * mix(.6, 1.3, n1))[:, None]); c *= mix(1 - .16 * wt, 1 + .10 * wt, n1)[:, None] * mix(.93, 1.07, n2)[:, None] * mix(.95, 1.05, n3)[:, None]
    sock = g(.031, 1.664, .017, .013); c *= mix(np.ones(3), A(.80, .72, .74), (.45 * wt * sock)[:, None]); h_extra = np.zeros(len(p)); bm = beard_mask(p)
    if r.get('stubble'): sp_ = sstep(.50, .62, noise(p, 620, 1)); c *= mix(np.ones(3), A(.52, .52, .55), (r['stubble'] * bm * mix(.45, 1, sp_))[:, None])
    if r.get('beard'): b = bm * (chin_only(p) if r['beard'].get('only_chin') else 1); c = mix(c, A(*r['beard']['color']) * .55, (.75 * b)[:, None])
    if r.get('freckles'): fr = sstep(.60, .70, noise(p + 5, 430, 2)) * sat(g(.03, 1.640, .035, .022) + .5 * g(0, 1.70, .06, .03) + .25); c *= mix(np.ones(3), A(.72, .55, .44), (.7 * fr * r['freckles'])[:, None])
    def scar_d(q):
        d = np.full(len(q), 9.)
        for a_, b_ in r.get('scars', []): a_, b_ = A(*a_), A(*b_); ab = b_ - a_; w = q[:, :2] - a_; t = sat((w @ ab) / (ab @ ab)); d = np.minimum(d, np.linalg.norm(w - t[:, None] * ab + .10 * np.linalg.norm(ab) * np.sin(t * 7)[:, None], axis=1) + 9 * (q[:, 2] < .02) + .0016 * np.abs(t - .5) * 2)
        return d
    sd = scar_d(p); c = mix(c, A(.46, .235, .19), (.7 * sstep(.0036, .0010, sd))[:, None])
    if r['hair']: sc = sstep(1.70, 1.76, Y + .10 * (Z < .02) + .05 * sstep(.03, -.02, Z)); dark = c.mean(1) < .12; hair_ = sat((.17 - c.mean(1)) / .08) * ((Y > 1.70) | (Z < .01)) * (Y > 1.56) * (n[:, 0] ** 2 < 2); c = mix(c, A(*r['hair_color']) * mix(.5, .9, n3)[:, None], (hair_ * (r['skin'].find('african') < 0))[:, None])
    dirt = sstep(.55, .75, noise(p + 13, 9, 4)) * .35 * wt; c = mix(c, A(.12, .088, .062), dirt[:, None]); ro += .15 * dirt; nail = 0; hd = Y < 1.2; c[hd] *= mix(.70, 1.0, n1[hd])[:, None]; lips = g(0, 1.606, .024, .008); ro -= .10 * lips; ro -= .07 * g(0, 1.655, .012, .03)
    pore = lambda q: .00016 * noise(q, 520, 2) + .00010 * noise(q, 1300, 1) + .00022 * noise(q * [1, 2.2, 1], 95, 2) * (.4 + .6 * wt) - .0011 * sstep(.0036, .0006, scar_d(q)) + .0004 * sstep(.0065, .0036, scar_d(q)); wn = bake(p, n, None, None, pore, None, None, None, None, .0005)
    if r.get('glove'):
        k = Y < 1.25; q = p[k]; cr = np.abs(noise(q + 3, 55, 3) - .5) * 2; c[k] = A(*r['glove']) * mix(.55, 1.25, n1[k])[:, None] * mix(.55, 1.1, sat(cr * 5 + .2))[:, None]; ro[k] = mix(.48, .75, n2[k]); hpv[k] = 0; lh = lambda q: .0009 * noise(q, 160, 3) + .0022 * sat(np.abs(noise(q + 3, 55, 3) - .5) * 8); wn[k] = bake(q, n[k], None, None, lh, None, None, None, None, .0007)
    TT, BB = tangents(v[f], uv); tn = to_tangent(wn, n, TT[T], BB[T]); full = lambda x: (lambda q: (q.__setitem__(m, x), q)[1])(np.zeros((size, size, 3), np.float32)); H = full(np.repeat(hpv[:, None], 3, 1))[..., 0]; H = gaussian_filter(H, size / 4096 * .9) * (.75 + .5 * wt) * 15 * size / 4096; gy, gx = np.gradient(H); tn = nrm(tn + np.stack([-gx[m], gy[m], 0 * gx[m]], -1).clip(-.7, .7)); ao = sat(.62 + .38 * sat((c.mean(1) / np.maximum(gaussian_filter(c.mean(1), 1), 1e-3))))
    C, NN, O = [fill(full(x), m) for x in (c, tn, np.stack([ao, ro.clip(.2, 1), 0 * ro], 1))]
    # eyes: their own corner, glossy
    ev, efv, euv, _ = pe.proxy(P, 'eyes_high-poly'); es = size // 5; from PIL import Image
    eye = pe.picture(r['eyes']); ei = np.asarray(Image.fromarray(to8(eye[..., :3])).resize((es, es), Image.LANCZOS), np.float32) / 255; ei = unsrgb(ei) * A(.50, .45, .43); x0 = int(.78 * size); y0_ = size - es - 4; C[y0_:y0_ + es, x0:x0 + es] = ei; NN[y0_:y0_ + es, x0:x0 + es] = (0, 0, 1); O[y0_:y0_ + es, x0:x0 + es] = (1, .07, 0); et = np.concatenate([efv[:, [0, 1, 2]], efv[:, [0, 2, 3]]]); eu = np.concatenate([euv[:, [0, 1, 2]], euv[:, [0, 2, 3]]]); eu = np.stack([(x0 + eu[..., 0] * es) / size, (y0_ + (1 - eu[..., 1]) * es) / size], -1); good = (et[:, 0] != et[:, 1]) & (et[:, 1] != et[:, 2]) & (et[:, 0] != et[:, 2]); al = eye[..., 3]; q = euv; inr = np.concatenate([np.stack([al[((1 - euv[:, k, 1]) * (al.shape[0] - 1)).astype(int), (euv[:, k, 0] * (al.shape[1] - 1)).astype(int)] for k in t], 1) for t in ((0, 1, 2), (0, 2, 3))]).mean(1) > .5; good &= inr; et, eu = et[good], eu[good]; eN = smooth_normals_welded(ev, et)
    c0 = ev[ev[:, 0] > 0].mean(0); eN = np.where(((ev - c0 * np.stack([np.sign(ev[:, 0]), 1 + 0 * ev[:, 0], 1 + 0 * ev[:, 0]], 1)) * eN).sum(1, keepdims=True) < 0, -eN, eN); ew = np.zeros((len(ev), 17)); ew[:, 4] = 1
    return (v, f, uv, N, W), (ev, et, eu, eN, ew), (C, NN, O)

def smooth_normals_welded(v, f): k, ix = np.unique(np.round(v * 2e5).astype(int), axis=0, return_inverse=True); ix = ix.ravel(); n = smooth_normals(v[np.unique(ix, return_index=True)[1]], ix[f]); return n[ix]
def beard_mask(p):
    X, Y, Z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; line = 1.628 + .55 * np.maximum(X - .050, 0) + .010 * (X < .012); m = sstep(line + .004, line - .006, Y) * sstep(-.022, .0, Z) * sstep(1.505, 1.53, Y); lips = np.exp(-((X / .028) ** 2 + ((Y - 1.6035) / .0095) ** 2) ** 2) * (Z > .06); return m * (1 - sat(lips * 1.5)) * (1 - .9 * sstep(.030, .044, X) * sstep(1.605, 1.62, Y) * (X < .056))
def chin_only(p): return sstep(.040, .026, np.abs(p[:, 0])) * (p[:, 2] > .03)


# ------------------------------------------------------------------ hair, brows, lashes, beard: alpha-masked cards
HS = 2048
def hair_part(P, r, S, hero):
    from PIL import Image
    im = np.zeros((HS, HS, 4), np.float32); parts = []; hw = np.eye(17)[4]
    def region(tex, x, y, w, h, tint, gain=1., keep=.35, gamma=1.):
        t = pe.picture(tex); X, Y, Wd, Ht = [int(v * HS) for v in (x, y, w, h)]; q = np.asarray(Image.fromarray(to8(t)).resize((Wd, Ht), Image.LANCZOS), np.float32) / 255; L = q[..., :3].mean(-1); a = q[..., 3]; L0 = np.average(L, weights=a + 1e-3); im[Y:Y + Ht, X:X + Wd, :3] = A(*tint) * (keep + (1 - keep) * (L / max(L0, 1e-3)).clip(0, 2.6) ** gamma)[..., None] * gain; im[Y:Y + Ht, X:X + Wd, 3] = a
    def card(name, x, y, w, h, cull=None, push=0., wt=None):
        v, q, uv, _ = pe.proxy(P, name); t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); u = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]); g = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
        if cull is not None: g &= ~cull(v)[t].any(1)
        t, u = t[g], u[g]; N = smooth_normals_welded(v, t); c0 = A(0, 1.68, -.01); N = nrm(N * np.sign(((v - c0) * N).sum(1, keepdims=True) + 1e-9) * .5 + nrm(v - c0) * .5); W = np.tile(hw, (len(v), 1))
        if wt is not None: W = wt(v)
        parts.append((v + N * push, t, np.stack([x + u[..., 0] * w, y + (1 - u[..., 1]) * h], -1), N, W))
    dn = lambda v: (lambda W, c: (W.__setitem__((slice(None), 4), 1 - c), W.__setitem__((slice(None), 2), c), W)[2])(np.zeros((len(v), 17)), sstep(1.56, 1.42, v[:, 1]))      # long hair follows the back below the neck
    if r['hair']:
        h = r['hair']; tx = [n for n in (f'hair_{h}_dye.png', f'hair_{h}.png')]; region(tx[1], 0, 0, .75, .75, r['hair_color'], .55, .25, .6); al = im[:int(.75 * HS), :int(.75 * HS), 3]; al[:] = np.where(al > .98, 1, sat(al * 1.25)); cull = dict(thatch=lambda v: v[:, 1] > 1.715, quill=lambda v: (v[:, 1] > 1.765) | (v[:, 2] < .0) | (np.abs(v[:, 0]) > .096)).get(hero); card('hair_' + h, 0, 0, .75, .75, cull, .001, dn)
    region(f"eyebrows_{r['brow']}.png", .76, 0, .24, .24, r['brow_color'], 1, .6); card('eyebrows_' + r['brow'], .76, 0, .24, .24, push=.0004); region('eyelashes_eyelashes01.png', .76, .25, .24, .24, (.02, .015, .012), 1, 1); card('eyelashes_eyelashes01', .76, .25, .24, .24)
    if r.get('beard') or r['hair']:
        b = r.get('beard') or dict(color=(.1, .1, .1)); rng = np.random.default_rng(3); w_, h_ = int(.24 * HS), int(.49 * HS); a = np.zeros((h_, w_)); sh = np.zeros((h_, w_)); yy = np.linspace(0, 1, h_)
        for k in range(4):      # four clumps of strands, thinning to the tips
            for _ in range(170): x0 = rng.normal(.5, .20); x1 = .5 + (x0 - .5) * rng.uniform(.1, .9) + rng.normal(0, .06); end = rng.uniform(.55, 1); br = rng.uniform(.45, 1.35); x = (mix(x0, x1, yy ** 1.4) + .02 * np.sin(yy * rng.uniform(4, 11) + rng.uniform(0, 6))) * w_ / 4 + k * w_ / 4; wd = 1.5 * (1 - (yy / end) ** 3).clip(0, 1); rw = np.flatnonzero(yy < end); [(a.__setitem__((rw, (x[rw].astype(int) + d).clip(k * w_ // 4, (k + 1) * w_ // 4 - 1)), np.maximum(a[rw, (x[rw].astype(int) + d).clip(k * w_ // 4, (k + 1) * w_ // 4 - 1)], sat(wd[rw] - abs(d) + .8))), sh.__setitem__((rw, (x[rw].astype(int) + d).clip(k * w_ // 4, (k + 1) * w_ // 4 - 1)), br)) for d in (-1, 0, 1)]
        X0, Y0 = int(.76 * HS), int(.505 * HS); grey = b.get('grey', 0); base = A(*b['color']) * .55 * sh[..., None]; base = mix(base, A(.15, .142, .13) * sh[..., None], ((sh * 7.7 % 1) < grey)[..., None] * 1.) if grey else base; im[Y0:Y0 + h_, X0:X0 + w_, :3] = base; im[Y0:Y0 + h_, X0:X0 + w_, 3] = a
        if r['hair']:      # loose strands over the sculpted hair, combed the way its texture runs
            hy, hx = int(.24 * HS), int(.24 * HS); st = np.asarray(Image.fromarray(to8(np.stack([a, (sh / 1.6).clip(0, 1), a], -1))).resize((hx, hy), Image.LANCZOS), np.float32) / 255; Y1, X1 = int(.755 * HS), 0; im[Y1:Y1 + hy, :hx, :3] = A(*r['hair_color']) * .62 * (st[..., 1:2] * 1.6); im[Y1:Y1 + hy, :hx, 3] = st[..., 0]; parts += strands(parts[0], im[:int(.75 * HS), :int(.75 * HS), :3].mean(-1), np.random.default_rng(6), 700 if QUICK else 1600)
    if r.get('beard'):
        v, f, uv, N, W = S; tri = v[f]; ar = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1); n = int(2600 if not b.get('only_chin') else 700); n = n // 3 if QUICK else n; ix = rng.choice(len(f), n * 7, p=ar / ar.sum() * 0 + (ar * (tri.mean(1)[:, 1] > 1.5) * (tri.mean(1)[:, 1] < 1.70)) / (ar * (tri.mean(1)[:, 1] > 1.5) * (tri.mean(1)[:, 1] < 1.70)).sum()); bc = rng.dirichlet((1, 1, 1), len(ix)); q = (tri[ix] * bc[..., None]).sum(1); nn = nrm((N[f[ix]] * bc[..., None]).sum(1)); mk = beard_mask(q) * (chin_only(q) if b.get('only_chin') else 1); ok = (mk > rng.uniform(.25, .7, len(q))) & (q[:, 2] > -.01) & (nn[:, 2] > -.75); q, nn = q[ok][:n], nn[ok][:n]; ch = sstep(.045, .0, np.abs(q[:, 0])) * sstep(1.615, 1.58, q[:, 1]); mo = (q[:, 1] > 1.604) & (np.abs(q[:, 0]) < .045); Ln = mix(b['len'], b['chin'], ch) * rng.uniform(.7, 1.15, len(q)); Ln *= mix(.25, 1, sstep(.0, .028, 1.632 + .55 * np.maximum(np.abs(q[:, 0]) - .050, 0) - q[:, 1])); Ln[mo] = np.minimum(b['len'], .030) * b['moustache'] * rng.uniform(.8, 1.1, mo.sum()); g = nrm(A(0, -1, .10) + np.stack([np.where(mo, np.sign(q[:, 0]) * .9, -q[:, 0] * 3.5), 0 * Ln, .15 * (1 - ch)], 1)); g[~mo] = nrm(g[~mo] + rng.normal(0, .12, (int((~mo).sum()), 3))); K = 5; t = np.linspace(0, 1, K); w = .0045 + .0035 * rng.random(len(q)); w[mo] *= .6; w *= .45 if b.get('only_chin') else 1
        d0 = nrm(nn * .62 + g * .75); path = q[:, None] - nn[:, None] * .0015 + Ln[:, None, None] * (d0[:, None] * (t - .5 * t ** 2)[None, :, None] + g[:, None] * (.5 * t ** 2)[None, :, None]); side = nrm(np.cross(g, nn) + rng.normal(0, .30, (len(q), 3))); wdt = (w[:, None] * (1 - .55 * t[None])); V = np.stack([path - side[:, None] * wdt[..., None], path + side[:, None] * wdt[..., None]], 2).reshape(-1, 3); k = rng.integers(0, 4, len(q)); U = np.stack([np.stack([.76 + .24 * (k[:, None] + s) / 4 + 0 * t, np.broadcast_to(.505 + .49 * t, (len(q), K))], -1) for s in (.04, .96)], 2).reshape(-1, 2); o = (np.arange(len(q)) * K * 2)[:, None] + (np.arange(K - 1) * 2)[None]; o = o.ravel(); F = np.concatenate([np.stack([o, o + 1, o + 2], 1), np.stack([o + 1, o + 3, o + 2], 1)]); NV = np.repeat(nrm(nn + .35 * g * 0 + A(0, .1, .2)), K * 2, 0); parts.append((V, F, U[F], NV, np.tile(hw, (len(V), 1))))
    m = im[..., 3] > .02; rgb = fill(im[..., :3], m); lum = rgb.mean(-1) / np.maximum(gaussian_filter(rgb.mean(-1), 12), 1e-4); hgt = gaussian_filter(lum, .8) * 1.1; gy, gx = np.gradient(hgt); nm = nrm(np.stack([-gx.clip(-.8, .8), gy.clip(-.8, .8), np.ones_like(gx)], -1)); return parts, np.concatenate([srgb(rgb.clip(0, 1)), im[..., 3:]], -1), nm

def strands(part, L_, rng, n):
    v, f, uv, N, W = part; tri = v[f]; e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]; a1, a2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; du, dv = np.stack([a1[:, 0], a2[:, 0]], 1), np.stack([a1[:, 1], a2[:, 1]], 1); det = du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]; Pu, Pv = (e1 * dv[:, 1:] - e2 * du[:, 1:]) / det, (e2 * du[:, :1] - e1 * dv[:, :1]) / det
    Lg = gaussian_filter(L_, 1.2); gy, gx = np.gradient(Lg); g_ = lambda a: gaussian_filter(a, 14); xx, yy, xy = g_(gx * gx), g_(gy * gy), g_(gx * gy); an = .5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2; mu = uv.mean(1); px = [(mu[:, k] * HS).astype(int).clip(0, L_.shape[1 - k] - 1) for k in (0, 1)]; an = an[px[1], px[0]]; T = nrm(Pu * np.cos(an)[:, None] + Pv * np.sin(an)[:, None])      # the way the painted strands run
    crown = A(0, 1.79, -.04); c = tri.mean(1); T *= np.sign((T * (c - crown)).sum(1) + 1e-9)[:, None]; ar = np.linalg.norm(np.cross(e1, e2), axis=1) * (c[:, 1] > 1.56); ix = rng.choice(len(f), n, p=ar / ar.sum()); bc = rng.dirichlet((1, 1, 1), n); q = (tri[ix] * bc[..., None]).sum(1); nn = nrm((N[f[ix]] * bc[..., None]).sum(1)); g = T[ix]; bad = np.linalg.norm(g, axis=1) < .5; g[bad] = A(0, -1, 0); g = nrm(g + rng.normal(0, .10, (n, 3)) + A(0, -.15, 0)); L = rng.uniform(.030, .060, n); K = 5; t = np.linspace(0, 1, K); lift = rng.uniform(.0008, .0045, n)
    path = q[:, None] + g[:, None] * (L[:, None] * (t - .45))[..., None] + nn[:, None] * ((lift[:, None] * (.25 + .75 * np.sin(t * np.pi * .8)) - .35 * L[:, None] ** 2 * (2 * t - 1) ** 2 / .1))[..., None]; side = nrm(np.cross(g, nn) + rng.normal(0, .12, (n, 3))); w = rng.uniform(.0016, .0040, n)[:, None] * (1 - .3 * t[None]); V = np.stack([path - side[:, None] * w[..., None], path + side[:, None] * w[..., None]], 2).reshape(-1, 3); k = rng.integers(0, 4, n); U = np.stack([np.stack([.24 * (k[:, None] + s) / 4 + 0 * t, np.broadcast_to(.757 + .236 * t, (n, K))], -1) for s in (.04, .96)], 2).reshape(-1, 2); o = ((np.arange(n) * K * 2)[:, None] + (np.arange(K - 1) * 2)[None]).ravel(); F = np.concatenate([np.stack([o, o + 1, o + 2], 1), np.stack([o + 1, o + 3, o + 2], 1)]); hw = np.zeros((len(V), 17)); hw[:, 4] = 1; return [(V, F, U[F], np.repeat(nn, K * 2, 0), hw)]

def _add(M, part):
    v, f, uv, N, W = part; key = np.c_[f.reshape(-1), np.round(uv.reshape(-1, 2) * 32768)]; _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); vi = f.reshape(-1)[first]; J, w = top4(W[vi], list(range(W.shape[1])), W.shape[1]); M.add(v[vi], N[vi], uv.reshape(-1, 2)[first], inv.reshape(-1, 3), J, w)
def cut(part, tris):
    v, f, uv, N, W = part
    if len(f) <= tris: return part
    u, ix = np.unique(f, return_inverse=True); fv, ff, fu = lod(v[u], ix.reshape(-1, 3), uv, tris, False); k = cKDTree(v).query(fv)[1]; return fv, ff, fu, N[k], W[k]
def thin(part, frac, grow, seed=1):
    """Fewer, wider hair pieces: keep a share of the connected cards."""
    import scipy.sparse as sp
    v, f, uv, N, W = part; n, l = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(f) * 2), (f[:, :2].T.ravel(), f[:, 1:].T.ravel())), shape=(len(v),) * 2), directed=False)
    if n < 60: return cut(part, max(60, int(len(f) * frac)))
    c = np.random.default_rng(seed).random(n) < frac; keep = c[l[f[:, 0]]]; cen = np.stack([np.bincount(l, v[:, i]) / np.bincount(l) for i in range(3)], 1); return cen[l] + (v - cen[l]) * grow, f[keep], uv[keep], N, W


# ------------------------------------------------------------------ carried things
STRIPS = ('rope', 'feather', 'bronze', 'glow', 'reed', 'leather', 'steel', 'bone')
def strip(n): i = STRIPS.index(n); x, y, w, h = EXTRA; return x + (i + .06) * w / 8, y + .01, x + (i + .94) * w / 8, y + h - .01
def paint_strips(sz):
    x0, y0, w, h = [int(v * sz) for v in EXTRA]; y, x = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 8, w, endpoint=False), indexing='ij'); k = np.floor(x).astype(int); fx = x % 1; q = np.stack([x.ravel(), y.ravel() * 3, 0 * x.ravel()], 1); n1, n2, n3 = [noise(q * s, f, 3).reshape(h, w) for s, f in (((1, 1, 1), 4, ), ((6, 1, 1), 5), ((1, 1, 1), 40))]; c = np.zeros((h, w, 3)); ro = np.full((h, w), .8); me = np.zeros((h, w)); H = np.zeros((h, w)); on = lambda n: k == STRIPS.index(n)
    def fillin(n, col, hh, r=.8, m=0.): o = on(n); c[o] = (A(*col) * (np.broadcast_to(mix(.55, 1.25, n1), hh.shape) * mix(.6, 1.1, sat(hh)))[..., None])[o]; H[o] = hh[o]; ro[o] = np.broadcast_to(r, hh.shape)[o]; me[o] = m
    tw = np.abs(np.sin((fx * 2 + y * 46) * np.pi)); fillin('rope', (.27, .20, .12), tw); vane = np.abs(np.sin((y * 90 + np.abs(fx - .5) * 26) * np.pi)) * .5 + .5; fillin('feather', (.020, .021, .026), np.where(np.abs(fx - .5) < .03, 1.4, vane), .42); fillin('bronze', BRONZE, .6 + .5 * n3, .30 + .3 * n2, 1.); fillin('glow', (.95, .52, .16), .9 + 0 * n1, .4); c[on('glow')] = (A(.95, .55, .18) * mix(.7, 1.1, n1)[..., None])[on('glow')]; fillin('reed', (.30, .24, .11), np.abs(np.sin(fx * 7 * np.pi)) ** .5 * mix(.7, 1, n2)); fillin('leather', HIDE, .5 + .6 * n3 * n1 * 2, .6); fillin('steel', STEEL_, .7 + .4 * n3, .3 + .25 * n2, 1.); fillin('bone', BONE, .7 + .4 * n2, .5)
    H *= sz / 1100; gy, gx = np.gradient(H); return c, nrm(np.stack([-gx, gy, np.ones_like(H)], -1)), np.stack([mix(.5, 1, sat(H * 1.2)), ro, me], -1)

def extras_mesh(hero, M, rig, F, d=1.):
    n = lambda k: max(3, int(round(k * d)))
    def tb(p, r, j, s, sides=8, **k): p, no, u, f, _ = tube(p, r, n(sides), strip(s), **k); M.add(p, no, u, f, rig[j])
    def coil(c, r, j, turns=4, s='rope', th=.007, ax=0):
        a = np.linspace(0, 2 * np.pi * turns, n(18) * turns); o = np.linspace(-turns * th * .8, turns * th * .8, len(a)); P = np.stack([o, np.cos(a) * r * 1.35, np.sin(a) * r], 1); tb(c + P, np.full(len(a), th), j, s, 5, up=(1, 0, 0))
    c = HA * A(-1, 1, 1) + A(0, 0, .014)
    if hero == 'marr':
        q = A(.215, .90, .05); [tb([q + A(math.cos(a) * r, y, math.sin(a) * r) for y, r in ((-.055, .032), (.045, .026))], [.0035, .0035], 'hips', 'bronze', 4) for a in np.arange(6) * math.pi / 3]; tb([q + A(0, y, 0) for y in (-.070, -.062, -.056, -.055)], [.030, .040, .040, .002], 'hips', 'bronze', 12); tb([q + A(0, y, 0) for y in (.043, .046, .060, .085, .092)], [.004, .036, .034, .012, .008], 'hips', 'bronze', 12); tb([q + A(0, y, 0) for y in (-.055, -.02, .02, .045)], [.021, .025, .023, .015], 'hips', 'glow', 10); a = np.linspace(0, 2 * np.pi, n(12) + 1); tb([q + A(math.cos(t) * .016, .106 + math.sin(t) * .016, 0) for t in a], np.full(len(a), .003), 'hips', 'bronze', 4, up=(0, 0, 1))
    if hero == 'teck':
        for i, z in enumerate((1.60, 1.52, 1.44)):
            for s in (1, -1): tb([c + A(0, 0, z), c + A(.002, s * .034, z - .045), c + A(.002, s * .050, z - .085)], [.007, .006, .0008], 'handR', 'steel', 5, flat=.5)
        a = np.linspace(0, 2 * np.pi * 5, n(60)); tb([c + A(math.cos(t) * .019, math.sin(t) * .019, 1.28 + .008 * t / 2) for t in a], np.full(len(a), .0045), 'handR', 'rope', 5, up=(0, 0, 1)); coil(A(-.235, .93, .02), .060, 'hips', 5)
    if hero == 'thatch': tb([c + A(0, -.085, 1.50), c + A(0, -.07, 1.485), c + A(0, .07, 1.485), c + A(0, .085, 1.50)], [.004, .009, .009, .004], 'handR', 'steel', 8); a = np.linspace(0, 2 * np.pi * 6, n(70)); tb([c + A(math.cos(t) * .018, math.sin(t) * .018, 1.36 + .008 * t / 2.6) for t in a], np.full(len(a), .004), 'handR', 'leather', 4, up=(0, 0, 1))
    if hero in ('quill', 'ames'):
        b, e = A(-.02, 1.12, -.225), A(.13, 1.56, -.245); e2 = nrm(e - b); at = lambda t: mix(b, e, t); wv = 'reed' if hero == 'quill' else 'leather'; tb([at(0), at(.01), at(.5), at(.98), at(1), at(.97)], [.01, .046, .052, .056, .050, .040], 'chest', wv, 16); [tb([at(t - .018), at(t + .018)], [.057, .057], 'chest', 'leather' if hero == 'quill' else 'rope', 16) for t in (.08, .90)]; rng = np.random.default_rng(4)
        for i in range(n(11)): o = A(*rng.uniform(-.030, .030, 3)); q0, q1 = at(.8) + o, at(1.22) + o * 1.5 + A(0, rng.uniform(-.02, .03), 0); tb([q0, q1], [.0035, .0035], 'chest', 'reed', 4); [tb([mix(q0, q1, .74), mix(q0, q1, .80), mix(q0, q1, .95), mix(q0, q1, .97)], [.004, .016, .013, .002], 'chest', 'feather' if hero == 'ames' else 'bone', 4, flat=.12, up=u) for u in ((1, 0, 0), (0, 0, 1))]
    if hero == 'ames':
        rng = np.random.default_rng(9)
        for a in np.linspace(-2.6, 2.6, n(34)):
            for row in range(2): r0 = .115 + .035 * row; o = A(math.sin(a) * r0 * 1.25, 1.475 - .035 * row - .015 * abs(math.sin(a)), math.cos(a) * r0 * .92 - .01); dr = nrm(A(math.sin(a + rng.normal(0, .18)), -.62 + rng.normal(0, .15), math.cos(a) * .85)); L = rng.uniform(.085, .13); pts = [o + dr * L * t + A(0, -.02 * t * t, 0) for t in (0, .15, .55, .9, 1)]; tb(pts, [.003, .012, .015, .008, .001], 'chest', 'feather', 6, flat=.14, up=nrm(A(math.sin(a), 1.2, math.cos(a))))
    if hero in ('sallow', 'oster'):
        s = 1 if hero == 'sallow' else -1; b = A(.20 * s, 1.02, .06); dn = nrm(A(.16 * s, -1, -.28)); tb([b - dn * .11, b - dn * .10, b - dn * .015, b - dn * .01], [.010, .014, .012, .010], 'hips', 'bone', 8); tb([b - dn * .008, b + dn * .006], [.026, .026], 'hips', 'bronze' if s > 0 else 'steel', 8, flat=.5); tb([b, b + dn * .02, b + dn * .24, b + dn * .27, b + dn * .28], [.018, .021, .014, .010, .002], 'hips', 'leather', 8, flat=.55); coil(A(-.22 * s, .95, .03), .050, 'hips', 4, 'leather', .006)


# ------------------------------------------------------------------ one hero, start to finish
def build(hero, out):
    T0 = time.time(); say = lambda *a: print(f'[{hero} {time.time() - T0:4.0f}s]', *a, flush=True); r = CAST[hero]; dress, spec, csp = KIT[hero]; rig = Rig(); [rig.add(*j) for j in sol.JOINTS]; P = pe.person(r); F = Fit(P); dress(F); F.mats = {m: v for m, v in F.mats.items() if (v.d < 0).any()}; U = F.union(); say('dressed', list(F.mats))
    v, f = U.mesh(); v, f = _big(v, f); v, f = reduce(v, f, TRIS); Uf = Volume(LO, HI_, VOX); Uf.d = np.minimum(U.d, F.solid).astype(np.float32); G = cloak(*_big(*Uf.mesh()), csp, len(hero), Uf); del Uf; say('cloak'); uv = unwrap(v, f, None, .004, 66); uv = np.stack([BODY[0] + uv[..., 0] * BODY[2], BODY[1] + (1 - uv[..., 1]) * BODY[2]], -1); N = U.grad(v, .010); x, y = np.abs(v[:, 0]), v[:, 1]; k, ix = F.tree.query(v, k=6); w = 1 / np.maximum(k, .004) ** 2; W = (F.bw[ix] * w[..., None]).sum(1); W /= W.sum(1, keepdims=True)
    arm = (x > .185 + (1.38 - y) * .37) & (y < 1.52) & (y > .7); ia = [rig[j] for j in ('armBL', 'handL', 'armBR', 'handR')]; low = ~arm & (y < 1.30); W[np.ix_(low, ia)] = 0; W[low & (W.sum(1) < 1e-4), rig['hips']] = 1; sk = ~arm & (y < 1.0) & (y > .45) & (np.hypot(x, v[:, 2]) > .13 + .02 * (y > .9)); t = sstep(1.0, .55, y) * .70; sd = sat(.5 + v[:, 0] / .22); W[sk] = 0; W[sk, rig['hips']] = 1 - t[sk]; W[sk, rig['legAL']] = (t * sd)[sk]; W[sk, rig['legAR']] = (t * (1 - sd))[sk]; W = smooth_w(W / W.sum(1, keepdims=True).clip(1e-6), f, 3); W /= W.sum(1, keepdims=True)
    m, T, (p, n) = raster(uv, [v[f], N[f]], SIZE); n = nrm(n); say('raster', len(p)); col = np.zeros((SIZE, SIZE, 3), np.float32); nm = np.zeros_like(col); nm[..., 2] = 1; orm = np.ones_like(col); orm[..., 2] = 0; TT, BB = tangents(v[f], uv); vals = [np.zeros((len(p), 3), np.float32) for _ in range(3)]
    for a in range(0, len(p), 900000):
        s = slice(a, a + 900000); q, nn = p[s], n[s]
        for _ in range(3): q = q - (U.at(q) * .9)[:, None].clip(-.012, .012) * U.grad(q, .008)
        n2 = U.grad(q, .007); b = (n2 * nn).sum(1) < .3; n2[b] = nn[b]; c, ro, me, hf = paint_outfit(F, U, q, n2, hero, spec); wn = bake(q, n2, None, None, hf, None, None, None, None); tn = to_tangent(wn, nn, TT[T[s]], BB[T[s]]); ao = np.ones(len(q))
        for d_, k_ in ((.012, .35), (.04, .5), (.10, .45)): ao -= k_ * sat((d_ - np.minimum(U.at(q + n2 * d_), d_)) / d_) * .75
        ao = np.clip(ao, .12, 1); vals[0][s] = c * mix(.42, 1, ao)[:, None]; vals[1][s] = tn; vals[2][s] = np.stack([ao, ro, me], -1)
    b = int(BODY[2] * SIZE)
    for tgt, val in zip((col, nm, orm), vals): full = np.zeros((SIZE, SIZE, 3), np.float32); full[m] = val; tgt[:b, :b] = fill(full[:b, :b], m[:b, :b])
    say('outfit painted')
    def lay(area, maps): x0, y0 = int(area[0] * SIZE), int(area[1] * SIZE); [t.__setitem__((slice(y0, y0 + a.shape[0]), slice(x0, x0 + a.shape[1])), a[:SIZE - y0, :SIZE - x0]) for t, a in zip((col, nm, orm), maps)]
    lay(CLOAK, paint_cloak(SIZE, csp, G, hero)); lay(EXTRA, paint_strips(SIZE)); g = int(GEARQ[2] * SIZE); lay(GEARQ, sol.paint_gear(ARMY[r['army']], r['army'], g)); uvq = lambda x, y: (GEARQ[0] + x * GEARQ[2], GEARQ[1] + y * GEARQ[2])
    S, E, stex = skin_part(P, r, SIZE); say('skin'); hp, him, hn = hair_part(P, r, S, hero); say('hair'); sv, sf, su, sN, sW = S; hide = (U.at(sv) < -.0045) & (sv[:, 1] < 1.60); ok = ~hide[sf].all(1); S = sv, sf[ok], su[ok], sN, sW; kd = r['kind']; shield = hero in ('marr', 'roe'); meshes = []; tri = {}; body = (v, f, uv, N, W); full = len(f)
    for i, (bt, st, et, ct, hf_, hg, gd) in enumerate(((None, None, None, 1, 1, 1, 3.0), (15000, 7000, 400, 2, .5, 1.35, 1.2), (3600, 1500, 60, 4, .10, 2.4, .6), (900, 260, 0, 8, .035, 3.0, .28))):
        O = Mesh(); _add(O, cut(body, bt) if bt else body); cp, cn, cu, cf, cw = cloak_mesh(G, F, rig, csp, len(hero), ct); J, ww = top4(cw, list(range(17)), 17); O.add(cp, cn, cu, cf, J, ww); O.add(cp - cn * .006, -cn, cu, cf[:, ::-1], J, ww); sol.gear(r['army'], 'none' if kd == 'rider' else kd, O, rig, uvq, gd, shield); extras_mesh(hero, O, rig, F, min(1.6, gd)) if i < 3 else None
        K = Mesh(); _add(K, cut(S, st) if st else S); et != 0 and _add(K, cut(E, et) if et else E); Hm = Mesh(); [_add(Hm, thin(q, hf_, hg) if i else q) for q in hp if i < 3 or len(q[1]) > 800]; meshes += [(f'lod{i}_outfit', O, 0), (f'lod{i}_skin', K, 1)] + ([(f'lod{i}_hair', Hm, 2)] if Hm.p else []); tri[f'lod{i}'] = O.tris() + K.tris() + (Hm.tris() if Hm.p else 0)
    enc = lambda n_: to8(n_ * .5 + .5); tx = dict(outfit=(img_bytes(to8(srgb(col)), 92), img_bytes(enc(nm), 92), img_bytes(to8(orm), 90)), skin=(img_bytes(to8(srgb(stex[0])), 92), img_bytes(enc(stex[1]), 92), img_bytes(to8(stex[2]), 90)), hair=(img_bytes(to8(him), fmt='PNG'), img_bytes(enc(hn), 90))); mats = [dict(name='outfit', color=tx['outfit'][0], normal=tx['outfit'][1], orm=tx['outfit'][2], metal=1), dict(name='skin', color=tx['skin'][0], normal=tx['skin'][1], orm=tx['skin'][2], metal=1), dict(name='hair', color=tx['hair'][0], normal=tx['hair'][1], rough=.62, metal=0, double=True, mask=True)]
    clips = sol.clips_for('swordsman' if kd == 'rider' else kd, rig, kd == 'spearman', kd == 'rider'); fn = f'hero_{hero}.glb'; write_glb(os.path.join(out, fn), meshes, rig, clips, mats); json.dump(dict(file=fn, character=r['name'], army=r['army'], triangles=tri, joints=17, clips=[c[0] for c in clips], walkSpeed=1.45, runSpeed=3.9), open(os.path.join(out, f'hero_{hero}.json'), 'w'), indent=1); say(tri)

def _big(v, f):
    """Drop crumbs left by cutting volumes."""
    import scipy.sparse as sp
    n, l = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(f) * 2), (f[:, :2].T.ravel(), f[:, 1:].T.ravel())), shape=(len(v),) * 2), directed=False); c = np.bincount(l[f[:, 0]], minlength=n); k = c[l[f[:, 0]]] > 40; u, ix = np.unique(f[k], return_inverse=True); return v[u], ix.reshape(-1, 3)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for h in [a for a in sys.argv[2:] if a in CAST] or list(CAST): build(h, out)
